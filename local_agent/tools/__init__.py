"""Tool registry: tools declare a JSON schema, a group and whether they need user approval."""
from __future__ import annotations

import asyncio
import inspect
import json
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from ..config import Settings


@dataclass
class ToolOutput:
    content: str                      # what the model sees
    display: dict | None = None       # optional rich data for the UI (sources, images, ...)


@dataclass
class ToolContext:
    settings: Settings
    conversation_id: str | None = None


@dataclass
class ToolSpec:
    name: str
    label: str
    description: str
    parameters: dict
    func: Callable[..., Any]
    group: str
    icon: str = "wrench"
    approval: bool = False

    def schema(self) -> dict:
        return {
            "type": "function",
            "function": {"name": self.name, "description": self.description, "parameters": self.parameters},
        }


REGISTRY: dict[str, ToolSpec] = {}

GROUPS = {
    "knowledge": "Search and read your indexed documents",
    "web": "Search the internet and open web pages",
    "files": "Browse, read and write files in allowed folders",
    "math": "Exact calculator",
    "code": "Run Python code (plots, data, math)",
    "time": "Date, time and Persian (Jalali) calendar",
    "memory": "Long-term memory about you",
    "planner": "Tasks, exams and deadlines",
    "flashcards": "Spaced-repetition flashcards",
    "english": "Subtitles and language practice",
}


def tool(
    name: str,
    description: str,
    group: str,
    params: dict[str, dict] | None = None,
    required: list[str] | None = None,
    approval: bool = False,
    icon: str = "wrench",
    label: str | None = None,
):
    """Register a function as an agent tool. `params` maps argument names to JSON-schema fragments."""

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        REGISTRY[name] = ToolSpec(
            name=name,
            label=label or name.replace("_", " ").capitalize(),
            description=description,
            parameters={"type": "object", "properties": params or {}, "required": required or []},
            func=func,
            group=group,
            icon=icon,
            approval=approval,
        )
        return func

    return decorator


def schemas(groups: set[str], web_enabled: bool = True) -> list[dict]:
    return [
        spec.schema()
        for spec in REGISTRY.values()
        if spec.group in groups and (web_enabled or spec.group != "web")
    ]


def _coerce(value: Any, schema: dict) -> Any:
    kind = schema.get("type")
    try:
        if kind == "integer" and not isinstance(value, bool):
            return int(float(value))
        if kind == "number" and not isinstance(value, bool):
            return float(value)
        if kind == "boolean" and isinstance(value, str):
            return value.strip().lower() in ("true", "1", "yes")
        if kind == "array" and isinstance(value, str):
            parsed = json.loads(value)
            return parsed if isinstance(parsed, list) else [parsed]
        if kind == "string" and not isinstance(value, str):
            return json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else str(value)
    except (TypeError, ValueError):
        return value
    return value


def prepare_arguments(spec: ToolSpec, arguments: Any) -> tuple[dict, str | None]:
    """Validate and coerce model-provided arguments. Returns (args, error_message)."""
    if isinstance(arguments, str):
        try:
            arguments = json.loads(arguments) if arguments.strip() else {}
        except json.JSONDecodeError:
            return {}, "Arguments were not valid JSON."
    if not isinstance(arguments, dict):
        arguments = {}
    properties = spec.parameters.get("properties", {})
    clean = {key: _coerce(value, properties[key]) for key, value in arguments.items() if key in properties and value is not None}
    missing = [key for key in spec.parameters.get("required", []) if key not in clean or clean[key] in ("", [])]
    if missing:
        return clean, f"Missing required argument(s): {', '.join(missing)}."
    return clean, None


async def execute(name: str, arguments: dict, context: ToolContext) -> ToolOutput:
    spec = REGISTRY.get(name)
    if spec is None:
        return ToolOutput(f"Error: unknown tool '{name}'. Available tools: {', '.join(REGISTRY)}")
    started = time.perf_counter()
    try:
        if inspect.iscoroutinefunction(spec.func):
            result = await spec.func(context, **arguments)
        else:
            result = await asyncio.to_thread(spec.func, context, **arguments)
    except TypeError as error:
        return ToolOutput(f"Error: bad arguments for {name}: {error}")
    except Exception as error:  # tools report failures to the model instead of crashing the run
        return ToolOutput(f"Error while running {name}: {type(error).__name__}: {error}")
    output = result if isinstance(result, ToolOutput) else ToolOutput(str(result))
    output.display = {**(output.display or {}), "ms": round((time.perf_counter() - started) * 1000)}
    return output


def load_all() -> None:
    """Import tool modules so they register themselves."""
    from . import compute, english, files, knowledge_tools, personal, translate, web  # noqa: F401


load_all()
