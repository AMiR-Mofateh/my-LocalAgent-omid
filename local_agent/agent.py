"""The agent loop: streams model output, executes tool calls (with approvals) and persists the conversation."""
from __future__ import annotations

import asyncio
import base64
import json
import re
import time
import uuid
from pathlib import Path
from typing import AsyncIterator

from .config import DATA_DIR, settings_store
from .knowledge import knowledge
from .llm import OllamaError, ollama
from .prompts import MODES, build_system_prompt
from .storage import storage
from .tools import REGISTRY, ToolContext, execute, prepare_arguments, schemas
from .tools.knowledge_tools import hits_to_output

IMAGES_DIR = DATA_DIR / "images"
IMAGES_DIR.mkdir(parents=True, exist_ok=True)

PENDING_APPROVALS: dict[str, asyncio.Future] = {}
ACTIVE_RUNS: dict[str, "AgentRun"] = {}
APPROVAL_TIMEOUT = 300
# Automatic retrieval thresholds (bge-m3 cosine similarity: relevant ≈ 0.5-0.7, unrelated ≈ 0.3-0.48).
AUTO_RETRIEVAL_THRESHOLDS = {"study": 0.45, "assistant": 0.55, "english": 0.55, "writer": 0.55}

# "Let me run it now…" without an actual tool call (small models sometimes stop there).
INTENT_PATTERN = re.compile(
    r"(?i)(let me|let's|i(?:'ll| will)|i am going to|i'm going to)\s+(?:now\s+|first\s+)?"
    r"(?:run|perform|execute|calculate|compute|search|look up|create|generate|plot|use|call|check|read|open|find|add|save)"
    r"|(?:الان|اکنون|بذار|بگذارید|حالا)[^.\n]{0,40}(?:اجرا|جستجو|محاسبه|بررسی|ذخیره|اضافه)[^.\n]{0,10}(?:می‌کنم|میکنم|کنم)"
)

# Per-turn limits for tools that change state (protects against small-model loops).
TOOL_CALL_LIMITS = {"create_flashcards": 3, "add_task": 8, "remember": 5, "write_file": 4, "run_python": 4, "web_search": 4}

# Small models sometimes *say* they saved something without calling the tool. These patterns catch
# such claims in the final answer so the agent can be asked to actually run the tool.
CLAIM_PATTERNS = {
    "create_flashcards": re.compile(
        r"(?i)(I(?:'ve| have)? (?:created|made|added|saved)[^.\n]{0,60}flash ?cards?"
        r"|flash ?cards?[^.\n]{0,40}(?:have been|were|are) (?:created|added|saved)"
        r"|فلش ?کارت[^.\n]{0,40}(?:ساختم|ایجاد کردم|اضافه کردم|ذخیره کردم|ساخته شد))"
    ),
    "add_task": re.compile(
        r"(?i)(I(?:'ve| have)? (?:added|scheduled|saved|put)[^.\n]{0,60}(?:planner|task list|reminder|calendar)"
        r"|(?:added|saved) (?:it |this )?to your (?:planner|tasks|calendar)"
        r"|(?:برنامه|تسک|لیست کار|یادآور|پلنر)[^.\n]{0,30}(?:اضافه کردم|ذخیره کردم|ثبت کردم|اضافه شد))"
    ),
    "remember": re.compile(
        r"(?i)(I(?:'ve| have) (?:saved|stored|noted)[^.\n]{0,40}memory|saved (?:it |this )?to (?:my )?memory"
        r"|به خاطر سپردم|(?:در|به) حافظه[^.\n]{0,20}(?:ذخیره|ثبت) (?:کردم|شد))"
    ),
    "write_file": re.compile(
        r"(?i)(I(?:'ve| have)? (?:saved|written|created)[^.\n]{0,40}(?:to|as|in) (?:a |the )?file"
        r"|فایل[^.\n]{0,40}(?:ذخیره کردم|ساختم|ایجاد کردم))"
    ),
}


def save_image(data_url: str) -> str:
    """Store a base64 data-URL image and return its file name."""
    header, _, encoded = data_url.partition(",")
    extension = "png"
    match = re.search(r"image/(\w+)", header)
    if match:
        extension = {"jpeg": "jpg"}.get(match.group(1), match.group(1))
    name = f"{uuid.uuid4().hex[:12]}.{extension}"
    (IMAGES_DIR / name).write_bytes(base64.b64decode(encoded or header))
    return name


def _estimate_tokens(text: str) -> int:
    return len(text) // 3 + 4


def _message_tokens(message: dict) -> int:
    total = _estimate_tokens(message.get("content") or "")
    if message.get("tool_calls"):
        total += _estimate_tokens(json.dumps(message["tool_calls"], ensure_ascii=False))
    total += 800 * len(message.get("images") or [])
    return total


def build_history(rows: list[dict], images_for_last: int = 2) -> list[dict]:
    """Convert stored rows to Ollama messages. Only the most recent user images are re-sent."""
    image_turns = [i for i, row in enumerate(rows) if row["role"] == "user" and row.get("images")]
    keep_images = set(image_turns[-images_for_last:])
    messages: list[dict] = []
    for index, row in enumerate(rows):
        if row["role"] == "user":
            message = {"role": "user", "content": row["content"]}
            if row.get("images"):
                if index in keep_images:
                    encoded = []
                    for name in row["images"]:
                        path = IMAGES_DIR / name
                        if path.exists():
                            encoded.append(base64.b64encode(path.read_bytes()).decode())
                    if encoded:
                        message["images"] = encoded
                else:
                    message["content"] += f"\n[{len(row['images'])} image(s) were attached earlier]"
            messages.append(message)
        elif row["role"] == "assistant":
            message = {"role": "assistant", "content": row["content"] or ""}
            if row.get("tool_calls"):
                message["tool_calls"] = [{"function": call["function"]} for call in row["tool_calls"]]
            messages.append(message)
        elif row["role"] == "tool":
            messages.append({"role": "tool", "content": row["content"], "tool_name": row.get("tool_name") or ""})
    return messages


def fit_to_context(system: dict, history: list[dict], budget: int) -> list[dict]:
    """Drop the oldest whole turns (and shorten old tool results) until the prompt fits the budget."""
    turns: list[list[dict]] = []
    for message in history:
        if message["role"] == "user" or not turns:
            turns.append([message])
        else:
            turns[-1].append(message)
    for turn in turns[:-1]:  # old tool outputs are rarely needed verbatim
        for message in turn:
            if message["role"] == "tool" and len(message["content"]) > 1500:
                message["content"] = message["content"][:1500] + "\n[...truncated]"

    def size() -> int:
        return _message_tokens(system) + sum(_message_tokens(m) for turn in turns for m in turn)

    while len(turns) > 1 and size() > budget:
        turns.pop(0)
    # A single turn can still be too big (long documents, web pages): shorten its older tool results.
    current_tools = [m for m in turns[-1] if m["role"] == "tool"][:-1]
    for message in sorted(current_tools, key=lambda m: len(m["content"]), reverse=True):
        if size() <= budget:
            break
        message["content"] = message["content"][:2500] + "\n[...truncated to fit the context window]"
    return [system] + [m for turn in turns for m in turn]


class AgentRun:
    def __init__(
        self,
        conversation_id: str | None,
        text: str,
        images: list[str] | None = None,
        mode: str = "assistant",
        model: str | None = None,
        think: bool | str | None = None,
        regenerate: bool = False,
    ):
        self.id = uuid.uuid4().hex[:10]
        self.conversation_id = conversation_id
        self.text = text.strip()
        self.images = images or []
        self.mode = mode if mode in MODES else "assistant"
        self.settings = settings_store.get()
        self.model = model or self.settings.chat_model
        self.think = think
        self.regenerate = regenerate
        self.cancelled = False
        self._pending: set[str] = set()
        self._approved = False

    def cancel(self) -> None:
        self.cancelled = True
        for call_id in list(self._pending):
            future = PENDING_APPROVALS.get(call_id)
            if future and not future.done():
                future.set_result(False)

    async def _approval(self, call_id: str, name: str, args: dict) -> AsyncIterator[dict]:
        future = asyncio.get_running_loop().create_future()
        PENDING_APPROVALS[call_id] = future
        self._pending.add(call_id)
        yield {"type": "approval", "id": call_id, "name": name, "args": args}
        try:
            approved = await asyncio.wait_for(asyncio.shield(future), APPROVAL_TIMEOUT)
        except asyncio.TimeoutError:
            approved = False
        finally:
            PENDING_APPROVALS.pop(call_id, None)
            self._pending.discard(call_id)
        self._approved = approved

    async def events(self) -> AsyncIterator[dict]:
        ACTIVE_RUNS[self.id] = self
        try:
            async for event in self._run():
                yield event
        except OllamaError as error:
            message = str(error)
            if "not found" in message and "model" in message:
                message += f" — download it with: ollama pull {self.model}"
            yield {"type": "error", "message": message}
        except Exception as error:  # surface unexpected failures to the UI
            yield {"type": "error", "message": f"{type(error).__name__}: {error}"}
        finally:
            ACTIVE_RUNS.pop(self.id, None)

    async def _run(self) -> AsyncIterator[dict]:
        settings = self.settings
        conversation = storage.get_conversation(self.conversation_id) if self.conversation_id else None
        if conversation is None:
            conversation = storage.create_conversation(self.mode, self.model)
            self.conversation_id = conversation["id"]
        storage.update_conversation(self.conversation_id, mode=self.mode, model=self.model)

        if self.regenerate:
            rows = storage.messages(self.conversation_id)
            last_user = max((row["id"] for row in rows if row["role"] == "user"), default=None)
            if last_user is None:
                raise ValueError("Nothing to regenerate.")
            self.text = next(row["content"] for row in rows if row["id"] == last_user)
            storage.delete_messages_from(self.conversation_id, last_user + 1)
        else:
            if not self.text and not self.images:
                raise ValueError("Empty message.")
            image_names = [save_image(data) for data in self.images]
            storage.add_message(self.conversation_id, "user", self.text, images=image_names or None)

        notice = await self._resolve_model()
        yield {"type": "start", "conversation_id": self.conversation_id, "run_id": self.id, "model": self.model}
        if notice:
            yield {"type": "notice", "message": notice}

        capabilities = await ollama.capabilities(self.model)
        rows = storage.messages(self.conversation_id)
        has_images = any(row.get("images") for row in rows[-1:])
        if has_images and "vision" not in capabilities:
            yield {"type": "notice", "message": f"{self.model} cannot see images — switch to a vision model (e.g. qwen3.5)."}

        groups = MODES[self.mode]["groups"]
        tools = schemas(groups, settings.web_enabled) if "tools" in capabilities else []
        think = self.think if self.think is not None else settings.think
        think_param = think if "thinking" in capabilities else None
        system = {"role": "system", "content": build_system_prompt(self.mode, self.model, settings.user_name, settings.about_me)}
        tools_tokens = _estimate_tokens(json.dumps(tools, ensure_ascii=False)) if tools else 0
        budget = settings.num_ctx - tools_tokens - 2048
        options = {"num_ctx": settings.num_ctx, "temperature": settings.temperature}
        context = ToolContext(settings=settings, conversation_id=self.conversation_id)

        totals = {"eval_count": 0, "eval_duration": 0, "prompt_eval_count": 0, "prompt_eval_duration": 0, "load_duration": 0}
        started = time.perf_counter()
        first_token_at: float | None = None
        final_text = ""
        called: set[str] = set()          # tools that ran successfully in this run
        extra_messages: list[dict] = []   # in-run instructions (not stored in the chat)
        nudges = 0
        available = {schema["function"]["name"] for schema in tools}
        seen_calls: dict[str, str] = {}      # identical calls are answered from memory instead of re-run
        call_counts: dict[str, int] = {}
        force_answer = False

        async for event in self._auto_retrieve(groups):
            yield event

        for step in range(settings.max_steps + 1):
            if self.cancelled:
                break
            history = build_history(storage.messages(self.conversation_id))
            messages = fit_to_context(system, history, budget) + extra_messages
            last_step = step == settings.max_steps or force_answer
            if last_step:
                messages.append({"role": "user", "content": "(System: tool budget reached. Answer now with the information you have.)"})

            content, thinking, tool_calls = "", "", []
            async for chunk in ollama.chat_stream(
                self.model,
                messages,
                tools=None if last_step else tools,
                think=think_param,
                options=options,
                keep_alive=settings.keep_alive,
            ):
                if self.cancelled:
                    break
                message = chunk.get("message") or {}
                if message.get("thinking"):
                    thinking += message["thinking"]
                    yield {"type": "thinking", "delta": message["thinking"]}
                if message.get("content"):
                    if first_token_at is None:
                        first_token_at = time.perf_counter()
                    content += message["content"]
                    yield {"type": "token", "delta": message["content"]}
                if message.get("tool_calls"):
                    tool_calls.extend(message["tool_calls"])
                if chunk.get("done"):
                    for key in totals:
                        totals[key] += chunk.get(key) or 0

            stored_calls = [{"function": {"name": c["function"]["name"], "arguments": c["function"].get("arguments") or {}}} for c in tool_calls]
            meta = {"model": self.model, "step": step}
            storage.add_message(
                self.conversation_id, "assistant", content, thinking=thinking or None,
                tool_calls=stored_calls or None, meta=meta,
            )
            final_text = content or final_text
            if self.cancelled:
                break
            if not stored_calls:
                missing = [
                    name for name, pattern in CLAIM_PATTERNS.items()
                    if name in available and name not in called and pattern.search(content)
                ]
                promised = bool(tools) and bool(INTENT_PATTERN.search(content[-400:]))
                if (missing or promised) and nudges < 2 and not last_step:
                    nudges += 1
                    if missing:
                        instruction = (
                            f"(Automatic check: your answer says you used {missing[0]}, but that tool was never called, "
                            f"so nothing was saved. Call {missing[0]} now with the right arguments, then confirm in one sentence.)"
                        )
                        notice = f"Check: the answer mentioned {missing[0]} but it was not run yet — running it now."
                    else:
                        instruction = (
                            "(Automatic check: you said you would use a tool but did not call it. Call the right tool now "
                            "instead of describing it, then give the final answer.)"
                        )
                        notice = "Continuing: the model announced an action — running it now."
                    extra_messages = [{"role": "user", "content": instruction}]
                    yield {"type": "notice", "message": notice}
                    continue
                break

            for call in stored_calls:
                if self.cancelled:
                    break
                name = call["function"]["name"]
                call_id = uuid.uuid4().hex[:8]
                spec = REGISTRY.get(name)
                args, error = prepare_arguments(spec, call["function"]["arguments"]) if spec else ({}, None)
                yield {"type": "tool_call", "id": call_id, "name": name, "args": args,
                       "label": spec.label if spec else name, "icon": spec.icon if spec else "wrench"}

                signature = name + json.dumps(args, sort_keys=True, ensure_ascii=False)
                call_counts[name] = call_counts.get(name, 0) + 1
                limit = TOOL_CALL_LIMITS.get(name, 6)
                if spec is None:
                    output_text, display = f"Error: unknown tool '{name}'.", None
                elif signature in seen_calls or call_counts[name] > limit:
                    previous = seen_calls.get(signature, "")
                    output_text = (
                        f"Skipped: {name} was already called {'with these exact arguments' if previous else f'{limit} times'} "
                        f"in this turn{(' (result: ' + previous[:200] + ')') if previous else ''}. Do not call it again — "
                        "answer the user now with what you have."
                    )
                    display = {"duplicate": True}
                    force_answer = True
                elif error:
                    output_text, display = f"Error: {error} Check the tool schema and call it again.", None
                else:
                    approved = True
                    if spec.approval and not settings.auto_approve:
                        self._approved = False
                        async for event in self._approval(call_id, name, args):
                            yield event
                        approved = self._approved
                    if not approved:
                        output_text, display = "The user declined this action. Do not retry it; continue without it.", {"declined": True}
                    else:
                        result = await execute(name, args, context)
                        output_text, display = result.content, result.display
                        if not output_text.startswith("Error"):
                            called.add(name)
                        seen_calls[signature] = output_text
                storage.add_message(
                    self.conversation_id, "tool", output_text, tool_name=name,
                    meta={"args": args, "display": display, "call_id": call_id},
                )
                yield {"type": "tool_result", "id": call_id, "name": name, "ok": not output_text.startswith("Error"),
                       "preview": output_text[:1200], "display": display}

        elapsed = time.perf_counter() - started
        stats = {
            "model": self.model,
            "tokens": totals["eval_count"],
            "tokens_per_second": round(totals["eval_count"] / (totals["eval_duration"] / 1e9), 1) if totals["eval_duration"] else None,
            "prompt_tokens": totals["prompt_eval_count"],
            "prompt_per_second": round(totals["prompt_eval_count"] / (totals["prompt_eval_duration"] / 1e9)) if totals["prompt_eval_duration"] else None,
            "load_seconds": round(totals["load_duration"] / 1e9, 2),
            "first_token_seconds": round(first_token_at - started, 2) if first_token_at else None,
            "total_seconds": round(elapsed, 2),
            "cancelled": self.cancelled,
        }
        rows = storage.messages(self.conversation_id)
        for row in reversed(rows):
            if row["role"] == "assistant":
                meta = row.get("meta") or {}
                meta["stats"] = stats
                storage.update_message_meta(row["id"], meta)
                break

        if conversation["title"] == "New chat" and not self.regenerate:
            title = await self._make_title(think_param is not None)
            storage.update_conversation(self.conversation_id, title=title)
            yield {"type": "title", "conversation_id": self.conversation_id, "title": title}
        yield {"type": "done", "stats": stats, "conversation_id": self.conversation_id}

    async def _make_title(self, supports_thinking: bool) -> str:
        fallback = " ".join(self.text.split()[:6])[:60] or "Image chat"
        if not self.text:
            return fallback
        try:
            kwargs = {"options": {"num_predict": 24, "temperature": 0.2, "num_ctx": self.settings.num_ctx},
                      "keep_alive": self.settings.keep_alive}
            if supports_thinking:
                kwargs["think"] = False
            response = await asyncio.wait_for(
                ollama.chat(
                    self.model,
                    [{"role": "user", "content": "Write a short title (2-6 words, no quotes, no emoji, same language as the "
                      f"message) for a chat that starts with this message:\n\n{self.text[:600]}"}],
                    **kwargs,
                ),
                timeout=20,
            )
            title = (response.get("message") or {}).get("content", "")
            title = re.sub(r"<think>.*?</think>", "", title, flags=re.S).strip().strip('"\'#*').split("\n")[0]
            return title[:70] or fallback
        except Exception:
            return fallback

    async def _resolve_model(self) -> str | None:
        """Use the requested model if installed, otherwise fall back to an installed tool-capable model."""
        try:
            installed = [m["name"] for m in await ollama.list_models()]
        except Exception:
            return None
        names = set(installed) | {name.removesuffix(":latest") for name in installed}
        if self.model in names:
            return None
        requested = self.model
        candidates = [self.settings.chat_model, self.settings.fast_model] + installed
        for candidate in candidates:
            if candidate in names and "tools" in await ollama.capabilities(candidate):
                self.model = candidate
                return f"{requested} is not installed yet — using {candidate}. (Settings → Download a model)"
        return None

    async def _auto_retrieve(self, groups: set[str]) -> AsyncIterator[dict]:
        """Search the knowledge base before the first model call when the question matches the user's documents.

        Small local models often skip the search tool, so retrieval is done for them and stored as a normal
        search_knowledge call + result, which keeps the history consistent and shows sources in the UI.
        """
        query = self.text.strip()
        threshold = AUTO_RETRIEVAL_THRESHOLDS.get(self.mode)
        if threshold is None or "knowledge" not in groups or len(query) < 8 or knowledge.stats()["documents"] == 0:
            return
        try:
            hits = await asyncio.to_thread(knowledge.search, query, 6)
        except Exception:
            return
        if not hits:
            return
        best = max(hit["similarity"] for hit in hits)
        if best < threshold:
            return
        hits = [hit for hit in hits if hit["similarity"] >= max(threshold, best - 0.12)][:5]
        arguments = {"query": query[:300]}
        call_id = uuid.uuid4().hex[:8]
        spec = REGISTRY["search_knowledge"]
        storage.add_message(
            self.conversation_id, "assistant", "",
            tool_calls=[{"function": {"name": "search_knowledge", "arguments": arguments}}],
            meta={"model": self.model, "auto": True},
        )
        yield {"type": "tool_call", "id": call_id, "name": "search_knowledge", "args": arguments,
               "label": spec.label, "icon": spec.icon, "auto": True}
        output = hits_to_output(hits)
        storage.add_message(
            self.conversation_id, "tool", output.content, tool_name="search_knowledge",
            meta={"args": arguments, "display": output.display, "call_id": call_id, "auto": True},
        )
        yield {"type": "tool_result", "id": call_id, "name": "search_knowledge", "ok": True,
               "preview": output.content[:1200], "display": output.display}


def resolve_approval(call_id: str, approved: bool) -> bool:
    future = PENDING_APPROVALS.get(call_id)
    if future and not future.done():
        future.set_result(approved)
        return True
    return False
