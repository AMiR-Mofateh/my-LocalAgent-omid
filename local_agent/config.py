"""Paths and user settings (persisted to data/settings.json)."""
from __future__ import annotations

import json
import os
import threading
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("LOCAL_AGENT_DATA", ROOT / "data")).resolve()
WORKSPACE = Path(os.environ.get("LOCAL_AGENT_WORKSPACE", ROOT / "workspace")).resolve()
UPLOADS = WORKSPACE / "uploads"
ARTIFACTS = DATA_DIR / "artifacts"
SETTINGS_FILE = DATA_DIR / "settings.json"
STATIC_DIR = Path(__file__).resolve().parent / "static"

for _directory in (DATA_DIR, WORKSPACE, UPLOADS, ARTIFACTS):
    _directory.mkdir(parents=True, exist_ok=True)


@dataclass
class Settings:
    # Ollama connection and models
    ollama_url: str = "http://127.0.0.1:11434"
    chat_model: str = "qwen3.5:9b"        # "Smart" model: best quality that still fits 8 GB VRAM
    fast_model: str = "qwen3.5:4b"        # "Fast" model: roughly 2x the tokens/s
    embed_model: str = "bge-m3"           # multilingual (English + Persian) embeddings
    embed_on_cpu: bool = True             # keep VRAM free for the chat model
    # Generation
    num_ctx: int = 24576                  # qwen3.5 hybrid attention: 24K costs only ~0.2 GB extra VRAM
    temperature: float = 0.6
    think: bool = False                   # deep thinking is opt-in per message from the UI
    keep_alive: str = "30m"
    max_steps: int = 8
    # Behaviour
    auto_approve: bool = False            # ask before running code or writing files
    web_enabled: bool = True
    allowed_folders: list[str] = field(default_factory=list)
    user_name: str = ""
    about_me: str = ""
    # Voice input (offline Whisper on the CPU)
    speech_model: str = "large-v3-turbo"  # best accuracy for Persian; "small" is faster
    speech_language: str = "auto"         # auto | fa | en
    speech_device: str = "auto"           # auto (GPU if enough free VRAM) | cuda | cpu
    voice_auto_send: bool = False


class SettingsStore:
    def __init__(self, path: Path = SETTINGS_FILE):
        self.path = path
        self._lock = threading.Lock()
        self.settings = self._load()

    def _load(self) -> Settings:
        settings = Settings()
        if self.path.exists():
            try:
                saved = json.loads(self.path.read_text(encoding="utf-8"))
                known = {f.name for f in fields(Settings)}
                for key, value in saved.items():
                    if key in known:
                        setattr(settings, key, value)
            except (OSError, json.JSONDecodeError):
                pass
        return settings

    def get(self) -> Settings:
        return self.settings

    def as_dict(self) -> dict:
        return asdict(self.settings)

    def update(self, changes: dict) -> Settings:
        with self._lock:
            defaults = Settings()
            for f in fields(Settings):
                if f.name not in changes:
                    continue
                value = changes[f.name]
                expected = type(getattr(defaults, f.name))
                if expected is bool:
                    value = bool(value)
                elif expected is int:
                    value = int(value)
                elif expected is float:
                    value = float(value)
                elif expected is list:
                    value = [str(v).strip() for v in (value or []) if str(v).strip()]
                else:
                    value = str(value).strip()
                setattr(self.settings, f.name, value)
            self.settings.num_ctx = max(2048, min(self.settings.num_ctx, 131072))
            self.settings.max_steps = max(1, min(self.settings.max_steps, 20))
            self.settings.temperature = max(0.0, min(self.settings.temperature, 2.0))
            self.path.write_text(json.dumps(asdict(self.settings), indent=2, ensure_ascii=False), encoding="utf-8")
            return self.settings


settings_store = SettingsStore()
