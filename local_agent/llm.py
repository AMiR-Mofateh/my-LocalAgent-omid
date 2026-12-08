"""Thin client for the native Ollama REST API (streaming chat, embeddings, model management)."""
from __future__ import annotations

import json
import time
from typing import Any, AsyncIterator

import httpx

from .config import settings_store


class OllamaError(RuntimeError):
    pass


def _base_url() -> str:
    return settings_store.get().ollama_url.rstrip("/")


def _raise_for_status(response: httpx.Response, body: str | None = None) -> None:
    if response.status_code >= 400:
        detail = body if body is not None else response.text
        try:
            detail = json.loads(detail).get("error", detail)
        except (ValueError, AttributeError):
            pass
        raise OllamaError(f"Ollama {response.status_code}: {detail}")


class Ollama:
    """Async client used by the web server and the agent loop."""

    def __init__(self) -> None:
        self._client = httpx.AsyncClient(timeout=httpx.Timeout(600.0, connect=5.0), trust_env=False)  # never proxy localhost
        self._show_cache: dict[str, tuple[float, dict]] = {}

    async def close(self) -> None:
        await self._client.aclose()

    async def version(self) -> str | None:
        try:
            response = await self._client.get(f"{_base_url()}/api/version", timeout=3.0)
            return response.json().get("version")
        except (httpx.HTTPError, ValueError):
            return None

    async def list_models(self) -> list[dict]:
        response = await self._client.get(f"{_base_url()}/api/tags", timeout=10.0)
        _raise_for_status(response)
        return response.json().get("models", [])

    async def running(self) -> list[dict]:
        response = await self._client.get(f"{_base_url()}/api/ps", timeout=5.0)
        _raise_for_status(response)
        return response.json().get("models", [])

    async def show(self, model: str) -> dict:
        cached = self._show_cache.get(model)
        if cached and time.time() - cached[0] < 300:
            return cached[1]
        response = await self._client.post(f"{_base_url()}/api/show", json={"model": model}, timeout=15.0)
        _raise_for_status(response)
        info = response.json()
        slim = {
            "capabilities": info.get("capabilities", []),
            "details": info.get("details", {}),
            "context_length": next(
                (v for k, v in (info.get("model_info") or {}).items() if k.endswith(".context_length")),
                None,
            ),
        }
        self._show_cache[model] = (time.time(), slim)
        return slim

    async def capabilities(self, model: str) -> set[str]:
        try:
            return set((await self.show(model)).get("capabilities", []))
        except (OllamaError, httpx.HTTPError):
            return {"completion"}

    async def chat_stream(
        self,
        model: str,
        messages: list[dict],
        tools: list[dict] | None = None,
        think: bool | str | None = None,
        options: dict | None = None,
        keep_alive: str | None = None,
    ) -> AsyncIterator[dict]:
        payload: dict[str, Any] = {"model": model, "messages": messages, "stream": True}
        if tools:
            payload["tools"] = tools
        if think is not None:
            payload["think"] = think
        if options:
            payload["options"] = options
        if keep_alive:
            payload["keep_alive"] = keep_alive
        async with self._client.stream("POST", f"{_base_url()}/api/chat", json=payload) as response:
            if response.status_code >= 400:
                body = (await response.aread()).decode("utf-8", errors="replace")
                _raise_for_status(response, body)
            async for line in response.aiter_lines():
                if not line.strip():
                    continue
                chunk = json.loads(line)
                if "error" in chunk:
                    raise OllamaError(chunk["error"])
                yield chunk

    async def chat(self, model: str, messages: list[dict], **kwargs: Any) -> dict:
        payload = {"model": model, "messages": messages, "stream": False, **kwargs}
        response = await self._client.post(f"{_base_url()}/api/chat", json=payload)
        _raise_for_status(response)
        return response.json()

    async def preload(self, model: str, keep_alive: str, num_ctx: int) -> None:
        """Load a model into memory so the first real message is instant."""
        payload = {"model": model, "messages": [], "keep_alive": keep_alive, "options": {"num_ctx": num_ctx}}
        response = await self._client.post(f"{_base_url()}/api/chat", json=payload)
        _raise_for_status(response)

    async def unload(self, model: str) -> None:
        await self._client.post(f"{_base_url()}/api/chat", json={"model": model, "messages": [], "keep_alive": 0})

    async def embed(self, texts: list[str]) -> list[list[float]]:
        return await _async_embed(self._client, texts)

    async def pull(self, model: str) -> AsyncIterator[dict]:
        async with self._client.stream(
            "POST", f"{_base_url()}/api/pull", json={"model": model, "stream": True}, timeout=None
        ) as response:
            if response.status_code >= 400:
                body = (await response.aread()).decode("utf-8", errors="replace")
                _raise_for_status(response, body)
            async for line in response.aiter_lines():
                if line.strip():
                    yield json.loads(line)


def _embed_payload(texts: list[str]) -> dict:
    settings = settings_store.get()
    payload: dict[str, Any] = {"model": settings.embed_model, "input": texts, "truncate": True, "keep_alive": "10m"}
    if settings.embed_on_cpu:
        payload["options"] = {"num_gpu": 0}
    return payload


async def _async_embed(client: httpx.AsyncClient, texts: list[str]) -> list[list[float]]:
    response = await client.post(f"{_base_url()}/api/embed", json=_embed_payload(texts), timeout=300.0)
    _raise_for_status(response)
    return response.json()["embeddings"]


def embed_sync(texts: list[str]) -> list[list[float]]:
    """Blocking embeddings call, used by the background indexer thread and the CLI."""
    with httpx.Client(timeout=600.0, trust_env=False) as client:
        response = client.post(f"{_base_url()}/api/embed", json=_embed_payload(texts))
        _raise_for_status(response)
        return response.json()["embeddings"]


ollama = Ollama()
