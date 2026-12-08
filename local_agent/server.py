"""FastAPI web server: REST + streaming chat API and the single-page UI."""
from __future__ import annotations

import asyncio
import json
import shutil
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import APP_NAME, __version__
from .agent import ACTIVE_RUNS, IMAGES_DIR, AgentRun, resolve_approval
from .config import ARTIFACTS, STATIC_DIR, UPLOADS, WORKSPACE, settings_store
from .documents import DOCUMENT_EXTENSIONS
from .jalali import jalali_string, parse_date
from .knowledge import knowledge
from .pdf_translate import translations
from .speech import speech, wav_to_array
from .llm import OllamaError, ollama
from .prompts import MODES
from .storage import storage
from .system import gpu_status, ram_status, recommend_models
from .tools import GROUPS, REGISTRY


async def _warm_up() -> None:
    """Preload the chat model (and the embedding model) so the first answer starts instantly."""
    settings = settings_store.get()
    try:
        if not await ollama.version():
            return
        installed = {m["name"] for m in await ollama.list_models()}
        installed |= {name.removesuffix(":latest") for name in installed}
        model = next((m for m in (settings.chat_model, settings.fast_model) if m in installed), None)
        if model:
            await ollama.preload(model, settings.keep_alive, settings.num_ctx)
        if knowledge.stats()["documents"]:
            await ollama.embed(["warm-up"])
    except Exception:
        pass


@asynccontextmanager
async def lifespan(app: FastAPI):
    warm = asyncio.create_task(_warm_up())
    yield
    warm.cancel()
    await ollama.close()


app = FastAPI(title=APP_NAME, version=__version__, lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/artifacts/{name}")
async def artifact(name: str) -> FileResponse:
    path = (ARTIFACTS / name).resolve()
    if ARTIFACTS not in path.parents or not path.exists():
        raise HTTPException(404)
    return FileResponse(path)


@app.get("/images/{name}")
async def image(name: str) -> FileResponse:
    path = (IMAGES_DIR / name).resolve()
    if IMAGES_DIR.resolve() not in path.parents or not path.exists():
        raise HTTPException(404)
    return FileResponse(path)


# ------------------------------------------------------------------ status
@app.get("/api/status")
async def status() -> dict:
    version = await ollama.version()
    running = []
    if version:
        try:
            running = [
                {"name": m["name"], "size_vram": m.get("size_vram", 0), "size": m.get("size", 0),
                 "context": m.get("context_length"), "expires_at": m.get("expires_at")}
                for m in await ollama.running()
            ]
        except OllamaError:
            pass
    gpu = await asyncio.to_thread(gpu_status)
    return {
        "app": {"name": APP_NAME, "version": __version__},
        "ollama": {"online": version is not None, "version": version},
        "running": running,
        "gpu": gpu,
        "ram": ram_status(),
        "knowledge": knowledge.stats(),
        "recommended": recommend_models(gpu["vram_total_mb"] if gpu else None),
    }


@app.get("/api/meta")
async def meta() -> dict:
    return {
        "modes": [{"id": key, "label": m["label"], "description": m["description"], "groups": sorted(m["groups"])} for key, m in MODES.items()],
        "groups": GROUPS,
        "tools": [{"name": s.name, "label": s.label, "icon": s.icon, "group": s.group, "approval": s.approval, "description": s.description} for s in REGISTRY.values()],
    }


class OpenRequest(BaseModel):
    path: str


@app.post("/api/open")
async def open_local(body: OpenRequest) -> dict:
    """Open a local file with its default application (only indexed documents or allowed folders)."""
    import os
    import subprocess
    import sys

    from .tools import ToolContext
    from .tools.files import resolve_path

    target = Path(body.path)
    indexed = {d["path"] for d in knowledge.documents()}
    if str(target) not in indexed:
        try:
            target = resolve_path(ToolContext(settings=settings_store.get()), body.path)
        except PermissionError as error:
            raise HTTPException(403, str(error))
    if not target.exists():
        raise HTTPException(404, "File not found")
    if sys.platform == "win32":
        os.startfile(str(target))  # noqa: S606 - local desktop app
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(target)])
    return {"ok": True}


@app.get("/api/models")
async def models() -> dict:
    try:
        installed = await ollama.list_models()
    except Exception as error:
        return {"models": [], "error": str(error)}
    result = []
    for model in installed:
        info = await ollama.show(model["name"])
        result.append({
            "name": model["name"],
            "size": model.get("size", 0),
            "family": (model.get("details") or {}).get("family"),
            "parameters": (model.get("details") or {}).get("parameter_size"),
            "quantization": (model.get("details") or {}).get("quantization_level"),
            "capabilities": info.get("capabilities", []),
            "context_length": info.get("context_length"),
        })
    return {"models": result}


class PullRequest(BaseModel):
    name: str


@app.post("/api/models/pull")
async def pull_model(body: PullRequest) -> StreamingResponse:
    async def stream():
        try:
            async for event in ollama.pull(body.name):
                yield json.dumps(event) + "\n"
        except Exception as error:
            yield json.dumps({"error": str(error)}) + "\n"
    return StreamingResponse(stream(), media_type="application/x-ndjson")


# ---------------------------------------------------------------- settings
@app.get("/api/settings")
async def get_settings() -> dict:
    return settings_store.as_dict()


@app.put("/api/settings")
async def put_settings(changes: dict) -> dict:
    before = settings_store.get().chat_model
    settings = settings_store.update(changes)
    if settings.chat_model != before:
        asyncio.create_task(_warm_up())
    return settings_store.as_dict()


# ------------------------------------------------------------ conversations
@app.get("/api/conversations")
async def list_conversations(q: str = "") -> list[dict]:
    return storage.list_conversations(q)


@app.get("/api/conversations/{conversation_id}")
async def get_conversation(conversation_id: str) -> dict:
    conversation = storage.get_conversation(conversation_id)
    if not conversation:
        raise HTTPException(404, "Conversation not found")
    return {"conversation": conversation, "messages": storage.messages(conversation_id)}


@app.patch("/api/conversations/{conversation_id}")
async def update_conversation(conversation_id: str, changes: dict) -> dict:
    storage.update_conversation(conversation_id, **changes)
    return storage.get_conversation(conversation_id) or {}


@app.delete("/api/conversations/{conversation_id}")
async def delete_conversation(conversation_id: str) -> dict:
    storage.delete_conversation(conversation_id)
    return {"ok": True}


@app.get("/api/conversations/{conversation_id}/export")
async def export_conversation(conversation_id: str):
    conversation = storage.get_conversation(conversation_id)
    if not conversation:
        raise HTTPException(404)
    lines = [f"# {conversation['title']}\n"]
    for message in storage.messages(conversation_id):
        if message["role"] == "user":
            lines.append(f"**You:** {message['content']}\n")
        elif message["role"] == "assistant" and message["content"].strip():
            lines.append(f"**{APP_NAME}:** {message['content']}\n")
        elif message["role"] == "tool":
            lines.append(f"> 🔧 `{message['tool_name']}`\n")
    from fastapi.responses import PlainTextResponse

    return PlainTextResponse(
        "\n".join(lines),
        media_type="text/markdown",
        headers={"Content-Disposition": f'attachment; filename="chat-{conversation_id}.md"'},
    )


# --------------------------------------------------------------------- chat
class ChatRequest(BaseModel):
    conversation_id: str | None = None
    message: str = ""
    images: list[str] = []
    mode: str = "assistant"
    model: str | None = None
    think: bool | str | None = None
    regenerate: bool = False


@app.post("/api/chat")
async def chat(body: ChatRequest) -> StreamingResponse:
    run = AgentRun(body.conversation_id, body.message, body.images, body.mode, body.model, body.think, body.regenerate)

    async def stream():
        try:
            async for event in run.events():
                yield json.dumps(event, ensure_ascii=False) + "\n"
        finally:
            run.cancel()  # client went away (or run finished): release any pending approval

    return StreamingResponse(stream(), media_type="application/x-ndjson", headers={"X-Accel-Buffering": "no"})


@app.post("/api/runs/{run_id}/stop")
async def stop_run(run_id: str) -> dict:
    run = ACTIVE_RUNS.get(run_id)
    if run:
        run.cancel()
    return {"ok": run is not None}


class ApprovalRequest(BaseModel):
    approve: bool


@app.post("/api/approvals/{call_id}")
async def approve(call_id: str, body: ApprovalRequest) -> dict:
    return {"ok": resolve_approval(call_id, body.approve)}


# ---------------------------------------------------------------- knowledge
@app.get("/api/knowledge")
async def knowledge_overview() -> dict:
    return {"documents": knowledge.documents(), "jobs": sorted(knowledge.jobs.values(), key=lambda j: -j["started_at"])[:20], "stats": knowledge.stats()}


class IndexRequest(BaseModel):
    path: str
    collection: str | None = None
    force: bool = False


@app.post("/api/knowledge/index")
async def index_path(body: IndexRequest) -> dict:
    try:
        return knowledge.start_job(body.path, body.collection or None, body.force)
    except FileNotFoundError as error:
        raise HTTPException(404, str(error))


@app.post("/api/knowledge/upload")
async def upload(files: list[UploadFile] = File(...), collection: str = Form("Uploads")) -> dict:
    batch = UPLOADS / uuid.uuid4().hex[:6]
    batch.mkdir(parents=True, exist_ok=True)
    saved = 0
    for upload_file in files:
        name = Path(upload_file.filename or "file").name
        if Path(name).suffix.lower() not in DOCUMENT_EXTENSIONS:
            continue
        with (batch / name).open("wb") as out:
            shutil.copyfileobj(upload_file.file, out)
        saved += 1
    if not saved:
        raise HTTPException(400, "No supported files (PDF, DOCX, PPTX, TXT, MD, SRT, code...).")
    return knowledge.start_job(str(batch), collection or "Uploads")


@app.delete("/api/knowledge/{doc_id}")
async def delete_document(doc_id: int) -> dict:
    knowledge.delete_document(doc_id)
    return {"ok": True}


class SearchRequest(BaseModel):
    query: str
    top_k: int = 5


@app.post("/api/knowledge/search")
async def search_knowledge(body: SearchRequest) -> list[dict]:
    return await asyncio.to_thread(knowledge.search, body.query, body.top_k)


# ------------------------------------------------------------------- memory
class MemoryRequest(BaseModel):
    content: str
    category: str = "other"


@app.get("/api/memories")
async def memories() -> list[dict]:
    return storage.list_memories()


@app.post("/api/memories")
async def add_memory(body: MemoryRequest) -> dict:
    return storage.add_memory(body.content, body.category)


@app.delete("/api/memories/{memory_id}")
async def delete_memory(memory_id: int) -> dict:
    return {"ok": storage.delete_memory(memory_id)}


# -------------------------------------------------------------------- tasks
class TaskRequest(BaseModel):
    title: str | None = None
    due: str | None = None
    notes: str | None = None
    done: bool | None = None


def _decorate(task: dict) -> dict:
    parsed = parse_date(task["due"]) if task.get("due") else None
    if parsed:
        from datetime import date

        task["days_left"] = (parsed - date.today()).days
        task["jalali"] = jalali_string(parsed).split(" (")[0]
    return task


@app.get("/api/tasks")
async def tasks(include_done: bool = True) -> list[dict]:
    return [_decorate(task) for task in storage.list_tasks(include_done)]


@app.post("/api/tasks")
async def add_task(body: TaskRequest) -> dict:
    from .tools.personal import _normalize_due

    if not body.title:
        raise HTTPException(400, "Title required")
    return _decorate(storage.add_task(body.title, _normalize_due(body.due), body.notes or ""))


@app.patch("/api/tasks/{task_id}")
async def update_task(task_id: int, body: TaskRequest) -> dict:
    changes = {k: v for k, v in body.model_dump().items() if v is not None}
    task = storage.update_task(task_id, **changes)
    if not task:
        raise HTTPException(404)
    return _decorate(task)


@app.delete("/api/tasks/{task_id}")
async def delete_task(task_id: int) -> dict:
    return {"ok": storage.delete_task(task_id)}


# --------------------------------------------------------------- flashcards
class CardRequest(BaseModel):
    deck: str
    front: str
    back: str
    example: str = ""


class ReviewRequest(BaseModel):
    grade: int


@app.get("/api/decks")
async def decks() -> list[dict]:
    return storage.decks()


@app.get("/api/decks/{deck}/cards")
async def deck_cards(deck: str) -> list[dict]:
    return storage.cards(deck)


@app.delete("/api/decks/{deck}")
async def delete_deck(deck: str) -> dict:
    return {"deleted": storage.delete_deck(deck)}


@app.get("/api/cards/due")
async def due_cards(deck: str | None = None) -> list[dict]:
    return storage.due_cards(deck)


@app.post("/api/cards")
async def add_card(body: CardRequest) -> dict:
    card = storage.add_card(body.deck, body.front, body.back, body.example)
    if not card:
        raise HTTPException(409, "Duplicate card")
    return card


@app.post("/api/cards/{card_id}/review")
async def review_card(card_id: int, body: ReviewRequest) -> dict:
    result = storage.review_card(card_id, max(0, min(3, body.grade)))
    if not result:
        raise HTTPException(404)
    return result


@app.delete("/api/cards/{card_id}")
async def delete_card(card_id: int) -> dict:
    return {"ok": storage.delete_card(card_id)}


# -------------------------------------------------------------- translation
class TranslateRequest(BaseModel):
    path: str
    pages: str = ""
    fast: bool = False
    bilingual: bool = False


def _allowed_pdf(path: str) -> Path:
    from .tools import ToolContext
    from .tools.files import resolve_path

    indexed = {d["path"] for d in knowledge.documents()}
    if path in indexed:
        return Path(path)
    try:
        return resolve_path(ToolContext(settings=settings_store.get()), path)
    except PermissionError as error:
        raise HTTPException(403, str(error))


@app.get("/api/translate")
async def translation_jobs() -> dict:
    pdfs = [{"name": d["name"], "path": d["path"], "pages": d["pages"]} for d in knowledge.documents() if d["path"].lower().endswith(".pdf")]
    return {"jobs": translations.public(), "pdfs": pdfs}


@app.post("/api/translate")
async def start_translation(body: TranslateRequest) -> dict:
    target = _allowed_pdf(body.path)
    try:
        return translations.start(str(target), body.pages, body.fast, body.bilingual)
    except (FileNotFoundError, ValueError) as error:
        raise HTTPException(400, str(error))


@app.post("/api/translate/upload")
async def upload_and_translate(file: UploadFile = File(...), pages: str = Form(""), fast: bool = Form(False),
                               bilingual: bool = Form(False)) -> dict:
    name = Path(file.filename or "document.pdf").name
    if not name.lower().endswith(".pdf"):
        raise HTTPException(400, "Please upload a PDF file.")
    folder = UPLOADS / "translate"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / name
    with target.open("wb") as out:
        shutil.copyfileobj(file.file, out)
    try:
        return translations.start(str(target), pages, fast, bilingual)
    except (FileNotFoundError, ValueError) as error:
        raise HTTPException(400, str(error))


@app.post("/api/translate/{job_id}/cancel")
async def cancel_translation(job_id: str) -> dict:
    return {"ok": translations.cancel(job_id)}


@app.get("/api/translate/{job_id}/file")
async def translated_file(job_id: str) -> FileResponse:
    job = translations.jobs.get(job_id)
    if not job or not Path(job["output"]).exists():
        raise HTTPException(404)
    return FileResponse(job["output"], media_type="application/pdf", filename=Path(job["output"]).name)


@app.get("/api/translate/{job_id}/preview")
async def translation_preview(job_id: str, which: str = "translated", page: int = 0, width: int = 360):
    """PNG thumbnail of the first translated page (or the same page of the original)."""
    import pymupdf
    from fastapi.responses import Response

    job = translations.jobs.get(job_id)
    if not job:
        raise HTTPException(404)

    def render() -> bytes:
        if which == "original":
            path, index = job["source"], job["pages"][min(page, len(job["pages"]) - 1)] - 1
        else:
            path = job["output"]
            index = page * 2 + 1 if job["bilingual"] else page
        with pymupdf.open(path) as document:
            target = document[min(index, len(document) - 1)]
            zoom = width / target.rect.width
            return target.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom)).tobytes("png")

    if which != "original" and not Path(job["output"]).exists():
        raise HTTPException(404, "Not ready yet")
    return Response(await asyncio.to_thread(render), media_type="image/png", headers={"Cache-Control": "no-store"})


# ------------------------------------------------------------------- speech
@app.get("/api/speech")
async def speech_status() -> dict:
    return {"available": speech.available(), "status": speech.status, "device": speech.device, "error": speech.error}


@app.post("/api/speech/preload")
async def speech_preload() -> dict:
    """Called when the user presses the mic button: the model loads while they speak."""
    if speech.available():
        speech.preload_async()
    return {"status": speech.status}


@app.post("/api/transcribe")
async def transcribe(request: Request, language: str | None = None) -> dict:
    if not speech.available():
        raise HTTPException(501, "Voice input needs faster-whisper: pip install -r requirements-voice.txt")
    data = await request.body()
    if len(data) < 2000:
        raise HTTPException(400, "Recording is empty.")
    audio = wav_to_array(data)
    if len(audio) < 16000 * 0.3:
        return {"text": "", "language": None, "duration": 0}
    return await asyncio.to_thread(speech.transcribe, audio, language or settings_store.get().speech_language)


@app.exception_handler(OllamaError)
async def ollama_error(_: Request, error: OllamaError) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=502)


__all__ = ["app", "WORKSPACE"]
