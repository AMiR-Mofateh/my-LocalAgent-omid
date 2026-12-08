"""Command line: `python -m local_agent [serve|chat|index|doctor]`."""
from __future__ import annotations

import argparse
import asyncio
import json
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

import httpx

from . import APP_NAME, __version__
from .config import settings_store


def ollama_online() -> bool:
    try:
        return httpx.get(f"{settings_store.get().ollama_url}/api/version", timeout=2, trust_env=False).status_code == 200
    except httpx.HTTPError:
        return False


def ensure_ollama() -> bool:
    """Start the Ollama server if it is installed but not running."""
    if ollama_online():
        return True
    executable = shutil.which("ollama")
    if not executable:
        print("Ollama is not installed. Get it from https://ollama.com/download")
        return False
    print("Starting Ollama…")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
    subprocess.Popen([executable, "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags)
    for _ in range(30):
        time.sleep(0.5)
        if ollama_online():
            return True
    print("Ollama did not start in time.")
    return False


def serve(host: str, port: int, open_browser: bool) -> None:
    import uvicorn

    ensure_ollama()
    url = f"http://{'localhost' if host in ('127.0.0.1', '0.0.0.0') else host}:{port}"
    print(f"\n  {APP_NAME} v{__version__}  →  {url}\n")
    if open_browser:
        threading.Timer(1.5, lambda: webbrowser.open(url)).start()
    uvicorn.run("local_agent.server:app", host=host, port=port, log_level="warning")


def chat(mode: str, model: str | None) -> None:
    from rich.console import Console
    from rich.markdown import Markdown

    from .agent import AgentRun
    from .llm import ollama

    console = Console()
    if not ensure_ollama():
        return
    conversation_id = None
    console.print(f"[bold magenta]{APP_NAME}[/] — mode [cyan]{mode}[/], model [cyan]{model or settings_store.get().chat_model}[/]. "
                  "Type /exit to quit, /new for a new chat.\n")

    async def turn(text: str) -> str | None:
        nonlocal conversation_id
        run = AgentRun(conversation_id, text, mode=mode, model=model)
        answer = ""
        async for event in run.events():
            kind = event["type"]
            if kind == "start":
                conversation_id = event["conversation_id"]
            elif kind == "token":
                answer += event["delta"]
            elif kind == "tool_call":
                console.print(f"  [dim]⚙ {event['label']}… {event['args']}[/]")
            elif kind == "approval":
                ok = console.input(f"  [yellow]Allow {event['name']}?[/] [y/N] ").strip().lower() == "y"
                from .agent import resolve_approval

                resolve_approval(event["id"], ok)
            elif kind == "tool_result":
                console.print(f"  [dim]{'✓' if event['ok'] else '✗'} {event['name']}[/]")
            elif kind == "error":
                console.print(f"[red]{event['message']}[/]")
            elif kind == "done":
                stats = event["stats"]
                console.print(Markdown(answer or "_(no answer)_"))
                console.print(f"[dim]{stats.get('tokens_per_second') or '-'} tok/s · {stats['total_seconds']} s[/]\n")
        return conversation_id

    async def loop() -> None:
        nonlocal conversation_id
        while True:
            try:
                text = await asyncio.to_thread(console.input, "[bold green]You ›[/] ")
            except (EOFError, KeyboardInterrupt):
                break
            if text.strip() in ("/exit", "/quit"):
                break
            if text.strip() == "/new":
                conversation_id = None
                console.print("[dim]New conversation.[/]")
                continue
            if text.strip():
                await turn(text)
        await ollama.close()

    asyncio.run(loop())


def index(path: str, collection: str | None) -> None:
    from .knowledge import knowledge

    if not ensure_ollama():
        return
    target = Path(path).expanduser().resolve()
    files = knowledge.collect_files(target)
    print(f"Indexing {len(files)} file(s) from {target}")
    for number, file in enumerate(files, start=1):
        started = time.time()
        try:
            result = knowledge.index_file(file, collection or (target.name if target.is_dir() else "General"),
                                          progress=lambda message: print(f"    {message}", end="\r"))
        except Exception as error:
            result = {"status": "error", "reason": str(error)}
        print(f"[{number}/{len(files)}] {file.name}: {result['status']} {result.get('chunks', '')} "
              f"{result.get('reason', '')} ({time.time() - started:.1f}s)".ljust(100))


def translate(path: str, pages: str, bilingual: bool, fast: bool) -> None:
    from .pdf_translate import translations

    if not ensure_ollama():
        return
    job = translations.start(str(Path(path).expanduser().resolve()), pages, fast, bilingual)
    print(f"Translating {job['name']} ({job['total']} pages) with {job['model']} → {job['output']}")
    while job["status"] in ("queued", "running"):
        time.sleep(1)
        eta = f", ~{job['eta_seconds']}s left" if job.get("eta_seconds") else ""
        print(f"  {job['done']}/{job['total']} {job['message']}{eta}".ljust(90), end="\r")
    print(f"\n{job['status']}: {job['message']} ({job.get('seconds', '?')}s)\n{job['output']}")


def doctor() -> None:
    from .system import gpu_status, ram_status, recommend_models

    settings = settings_store.get()
    print(f"{APP_NAME} v{__version__} — Python {sys.version.split()[0]}")
    gpu, ram = gpu_status(), ram_status()
    print(f"GPU : {gpu['name']} ({gpu['vram_total_mb']} MB VRAM)" if gpu else "GPU : no NVIDIA GPU detected")
    print(f"RAM : {ram['total_mb']} MB" if ram else "RAM : unknown")
    online = ensure_ollama()
    print(f"Ollama: {'online' if online else 'OFFLINE'}")
    if online:
        names = {m["name"] for m in httpx.get(f"{settings.ollama_url}/api/tags", trust_env=False).json().get("models", [])}
        for role, name in (("chat", settings.chat_model), ("fast", settings.fast_model), ("embeddings", settings.embed_model)):
            present = name in names or f"{name}:latest" in names
            print(f"  {role:<10} {name:<18} {'✓ installed' if present else '✗ missing → ollama pull ' + name}")
    recommendation = recommend_models(gpu["vram_total_mb"] if gpu else None)
    print(f"Recommended for this machine: smart={recommendation['smart']}, fast={recommendation['fast']}. {recommendation['note']}")
    from .speech import SpeechToText

    print(f"Voice input: {'faster-whisper installed (' + settings.speech_model + ')' if SpeechToText.available() else 'not installed → pip install -r requirements-voice.txt'}")
    try:
        import rapidocr_onnxruntime  # noqa: F401
        print("OCR for scanned PDFs: available")
    except ImportError:
        print("OCR for scanned PDFs: not installed → pip install -r requirements-ocr.txt")


def _pull_with_ollama(name: str, stall_seconds: int = 90) -> bool:
    """Pull through Ollama; returns False if the download stalls (common on filtered networks)."""
    url = f"{settings_store.get().ollama_url}/api/pull"
    best, last_progress, last_print = 0, time.time(), 0.0
    try:
        with httpx.stream("POST", url, json={"model": name, "stream": True}, timeout=httpx.Timeout(30, read=stall_seconds), trust_env=False) as response:
            for line in response.iter_lines():
                if not line.strip():
                    continue
                event = json.loads(line)
                if "error" in event:
                    print(f"  {event['error']}")
                    return False
                if event.get("status") == "success":
                    print(f"{name}: installed ✓")
                    return True
                completed, total = event.get("completed") or 0, event.get("total") or 0
                if completed > best:
                    best, last_progress = completed, time.time()
                if time.time() - last_progress > stall_seconds:
                    return False
                if total and time.time() - last_print > 5:
                    print(f"  {event.get('status', '')[:24]} {completed / total * 100:5.1f}% of {total / 1e9:.2f} GB")
                    last_print = time.time()
    except httpx.HTTPError:
        return False
    return False


def pull(models: list[str], builtin: bool) -> None:
    from .model_fetch import fetch_model

    if not builtin and not ensure_ollama():
        return
    for name in models:
        if builtin or not _pull_with_ollama(name):
            if not builtin:
                print("Ollama's download stalled — switching to the built-in resumable downloader…")
            fetch_model(name)


def main() -> None:
    parser = argparse.ArgumentParser(prog="local_agent", description=f"{APP_NAME}: a private AI agent on your own PC")
    sub = parser.add_subparsers(dest="command")
    serve_parser = sub.add_parser("serve", help="start the web app (default)")
    serve_parser.add_argument("--host", default="127.0.0.1")
    serve_parser.add_argument("--port", type=int, default=8765)
    serve_parser.add_argument("--no-browser", action="store_true")
    chat_parser = sub.add_parser("chat", help="chat in the terminal")
    chat_parser.add_argument("--mode", default="assistant")
    chat_parser.add_argument("--model")
    index_parser = sub.add_parser("index", help="add a file or folder to the knowledge base")
    index_parser.add_argument("path")
    index_parser.add_argument("--collection")
    sub.add_parser("doctor", help="check Ollama, models and hardware")
    translate_parser = sub.add_parser("translate", help="make a Persian version of a PDF (keeps images and layout)")
    translate_parser.add_argument("path")
    translate_parser.add_argument("--pages", default="", help="e.g. 1-10,15 (default: all)")
    translate_parser.add_argument("--bilingual", action="store_true", help="original page + translation side by side")
    translate_parser.add_argument("--fast", action="store_true", help="use the fast model")
    pull_parser = sub.add_parser("pull", help="download models (falls back to a resumable downloader if `ollama pull` stalls)")
    pull_parser.add_argument("models", nargs="*", help="model names; default: the recommended models for this PC")
    pull_parser.add_argument("--builtin", action="store_true", help="skip Ollama and use the built-in downloader directly")
    args = parser.parse_args()

    if args.command == "chat":
        chat(args.mode, args.model)
    elif args.command == "index":
        index(args.path, args.collection)
    elif args.command == "doctor":
        doctor()
    elif args.command == "translate":
        translate(args.path, args.pages, args.bilingual, args.fast)
    elif args.command == "pull":
        from .system import gpu_status, recommend_models

        models = args.models
        if not models:
            gpu = gpu_status()
            recommendation = recommend_models(gpu["vram_total_mb"] if gpu else None)
            models = [recommendation["smart"], recommendation["fast"], settings_store.get().embed_model]
        pull(models, args.builtin)
    else:
        serve(getattr(args, "host", "127.0.0.1"), getattr(args, "port", 8765), not getattr(args, "no_browser", False))


if __name__ == "__main__":
    main()
