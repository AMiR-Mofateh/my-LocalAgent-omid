"""Fallback model downloader for networks where `ollama pull` stalls.

Fetches the manifest and blobs straight from registry.ollama.ai with parallel, resumable HTTP range
requests, verifies every blob's sha256 and installs them into Ollama's model store, exactly where
`ollama pull` would put them.
"""
from __future__ import annotations

import hashlib
import json
import os
import queue
import threading
import time
import urllib.request
from pathlib import Path
from typing import Callable

REGISTRY = "https://registry.ollama.ai/v2"
HEADERS = {"User-Agent": "local-agent-fetch/1.0"}


def models_dir() -> Path:
    configured = os.environ.get("OLLAMA_MODELS")
    return Path(configured) if configured else Path.home() / ".ollama" / "models"


def _get(url: str, headers: dict | None = None) -> bytes:
    last_error: Exception | None = None
    for attempt in range(1, 8):
        try:
            request = urllib.request.Request(url, headers={**HEADERS, **(headers or {})})
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.read()
        except Exception as error:  # flaky networks: retry with backoff
            last_error = error
            time.sleep(3 * attempt)
    raise RuntimeError(f"failed to fetch {url}: {last_error}")


CHUNK = 16 << 20  # small work units keep every connection busy until the very end


def _download_chunk(url: str, start: int, end: int) -> bytes:
    """Download bytes [start, end], resuming inside the chunk after network hiccups."""
    data = bytearray()
    attempt = 0
    while start + len(data) <= end:
        try:
            request = urllib.request.Request(url, headers={**HEADERS, "Range": f"bytes={start + len(data)}-{end}"})
            with urllib.request.urlopen(request, timeout=30) as response:
                while chunk := response.read(256 * 1024):
                    data.extend(chunk)
        except Exception:
            attempt += 1
            time.sleep(min(15, attempt))
    return bytes(data[: end - start + 1])


def _fetch_blob(repository: str, digest: str, size: int, tmp: Path, log: Callable[[str], None], connections: int) -> Path:
    name = digest.replace(":", "-")
    verified = tmp / f"{name}.verified"
    if verified.exists() and verified.stat().st_size == size:
        return verified
    url = f"{REGISTRY}/{repository}/blobs/{digest}"
    partial = tmp / f"{name}.partial"
    state_file = tmp / f"{name}.chunks.json"
    done: set[int] = set()
    if partial.exists() and partial.stat().st_size == size and state_file.exists():
        done = set(json.loads(state_file.read_text()))
    else:
        with partial.open("wb") as handle:
            handle.truncate(size)
    total_chunks = -(-size // CHUNK)
    work: queue.Queue[int] = queue.Queue()
    for index in range(total_chunks):
        if index not in done:
            work.put(index)
    lock = threading.Lock()
    progress = {"bytes": sum(min(CHUNK, size - i * CHUNK) for i in done), "finished": False}

    def worker() -> None:
        with partial.open("r+b") as out:
            while True:
                try:
                    index = work.get_nowait()
                except queue.Empty:
                    return
                start = index * CHUNK
                data = _download_chunk(url, start, min(size, start + CHUNK) - 1)
                with lock:
                    out.seek(start)
                    out.write(data)
                    out.flush()
                    done.add(index)
                    progress["bytes"] += len(data)
                    state_file.write_text(json.dumps(sorted(done)))

    def reporter() -> None:
        previous = (time.time(), progress["bytes"])
        while not progress["finished"]:
            time.sleep(10)
            now, current = time.time(), progress["bytes"]
            speed = (current - previous[1]) / max(now - previous[0], 1e-6) / 1e6
            previous = (now, current)
            if not progress["finished"]:
                log(f"  {digest[7:19]} {current / size * 100:5.1f}% of {size / 1e9:.2f} GB at {speed:.1f} MB/s")

    threading.Thread(target=reporter, daemon=True).start()
    threads = [threading.Thread(target=worker) for _ in range(min(connections, work.qsize()) or 1)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    progress["finished"] = True

    checksum = hashlib.sha256()
    with partial.open("rb") as handle:
        while block := handle.read(8 << 20):
            checksum.update(block)
    if f"sha256:{checksum.hexdigest()}" != digest:
        partial.unlink(missing_ok=True)
        state_file.unlink(missing_ok=True)
        raise RuntimeError(f"checksum mismatch for {digest}; please run again")
    os.replace(partial, verified)
    state_file.unlink(missing_ok=True)
    return verified


def fetch_model(name: str, store: Path | None = None, log: Callable[[str], None] = print, connections: int = 16) -> None:
    store = store or models_dir()
    model, _, tag = name.partition(":")
    tag = tag or "latest"
    repository = model if "/" in model else f"library/{model}"
    manifest_bytes = _get(
        f"{REGISTRY}/{repository}/manifests/{tag}",
        headers={"Accept": "application/vnd.docker.distribution.manifest.v2+json"},
    )
    manifest = json.loads(manifest_bytes)
    layers = [manifest["config"], *manifest["layers"]]
    log(f"{name}: {len(layers)} files, {sum(layer['size'] for layer in layers) / 1e9:.2f} GB → {store}")
    blobs = store / "blobs"
    blobs.mkdir(parents=True, exist_ok=True)
    tmp = store / "local-agent-downloads"
    tmp.mkdir(exist_ok=True)
    ready = []
    for layer in sorted(layers, key=lambda layer: layer["size"]):
        target = blobs / layer["digest"].replace(":", "-")
        if target.exists() and target.stat().st_size == layer["size"]:
            continue
        ready.append((_fetch_blob(repository, layer["digest"], layer["size"], tmp, log, connections), target))
    # Install all blobs together with the manifest so Ollama never prunes half-installed models.
    for source, target in ready:
        os.replace(source, target)
    manifest_path = store / "manifests" / "registry.ollama.ai" / repository / tag
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_bytes(manifest_bytes)
    log(f"{name}: installed ✓")
