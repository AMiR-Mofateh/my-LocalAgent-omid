"""Offline speech-to-text with Whisper (faster-whisper / CTranslate2).

Uses the NVIDIA GPU when there is enough free VRAM (≈0.3 s per sentence) and falls back to the CPU (int8).
The model is loaded (and warmed up) when the user starts recording, and unloaded after 10 idle minutes so the
VRAM goes back to the chat model.
"""
from __future__ import annotations

import glob
import io
import os
import shutil
import subprocess
import sys
import threading
import time
import wave

import numpy as np

from .config import DATA_DIR, settings_store

MODELS_DIR = DATA_DIR / "models" / "whisper"
IDLE_UNLOAD_SECONDS = 10 * 60
MIN_FREE_VRAM_MB = 1100   # Whisper turbo int8 needs ~950 MB next to the chat model
PERSIAN_PROMPT = "سلام. این یک متن فارسی با نگارش و نشانه‌گذاری درست است."


def _add_cuda_dll_dirs() -> None:
    """Windows: make cuBLAS/cuDNN visible to CTranslate2 (pip nvidia-* wheels, CUDA toolkit or Ollama's copy)."""
    if os.name != "nt":
        return
    candidates = glob.glob(os.path.join(sys.prefix, "Lib", "site-packages", "nvidia", "*", "bin"))
    if os.environ.get("CUDA_PATH"):
        candidates.append(os.path.join(os.environ["CUDA_PATH"], "bin"))
    ollama = shutil.which("ollama") or os.path.expandvars(r"%LOCALAPPDATA%\Programs\Ollama\ollama.exe")
    candidates.append(os.path.join(os.path.dirname(ollama), "lib", "ollama", "cuda_v12"))
    for directory in candidates:
        if os.path.isdir(directory):
            try:
                os.add_dll_directory(directory)
            except OSError:
                continue
            os.environ["PATH"] = directory + os.pathsep + os.environ.get("PATH", "")


def _free_vram_mb() -> int | None:
    try:
        output = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=4, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout.strip().splitlines()
        return int(output[0]) if output else None
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


_add_cuda_dll_dirs()  # must happen before ctranslate2 is imported anywhere


class SpeechToText:
    def __init__(self) -> None:
        self._model = None
        self._key: tuple[str, str] | None = None
        self._lock = threading.Lock()
        self._last_used = 0.0
        self.status = "idle"   # idle | loading | ready | error
        self.device = None
        self.error = ""
        threading.Thread(target=self._idle_watch, daemon=True).start()

    @staticmethod
    def available() -> bool:
        try:
            import faster_whisper  # noqa: F401
        except ImportError:
            return False
        return True

    def _pick_device(self) -> str:
        wanted = settings_store.get().speech_device
        if wanted == "cpu":
            return "cpu"
        _add_cuda_dll_dirs()
        try:
            import ctranslate2

            if ctranslate2.get_cuda_device_count() < 1:
                return "cpu"
        except Exception:
            return "cpu"
        free = _free_vram_mb()
        if wanted == "auto" and free is not None and free < MIN_FREE_VRAM_MB:
            return "cpu"  # keep the chat model 100% on the GPU
        return "cuda"

    def _load(self):
        settings = settings_store.get()
        key = (settings.speech_model, settings.speech_device)
        if self._model is not None and self._key == key:
            return self._model  # never re-pick the device for a loaded model (its own VRAM use would flip it)
        name = settings.speech_model
        device = self._pick_device()
        from faster_whisper import WhisperModel

        self.status, self.error = "loading", ""
        MODELS_DIR.mkdir(parents=True, exist_ok=True)
        try:
            if device == "cuda":
                try:
                    model = WhisperModel(name, device="cuda", compute_type="int8_float16", download_root=str(MODELS_DIR))
                    silence = np.zeros(16000, dtype=np.float32)
                    list(model.transcribe(silence, language="en", beam_size=1)[0])  # compile GPU kernels now
                except Exception as error:  # missing CUDA libraries, out of memory, ...
                    self.error = f"GPU unavailable ({error}); using CPU"
                    device = "cpu"
            if device == "cpu":
                threads = max(4, min(8, (os.cpu_count() or 8) // 2))
                model = WhisperModel(name, device="cpu", compute_type="int8", cpu_threads=threads,
                                     download_root=str(MODELS_DIR))
        except Exception as error:
            self.status, self.error = "error", str(error)
            raise
        self._model, self._key, self.device = model, key, device
        self.status = "ready"
        self._last_used = time.time()
        return model

    def preload(self) -> None:
        with self._lock:
            self._load()

    def preload_async(self) -> None:
        if self.status not in ("loading",) and self.available():
            threading.Thread(target=self._safe_preload, daemon=True).start()

    def _safe_preload(self) -> None:
        try:
            self.preload()
        except Exception:
            pass

    def transcribe(self, audio: np.ndarray, language: str | None = None) -> dict:
        language = None if not language or language == "auto" else language
        with self._lock:
            model = self._load()
            started = time.perf_counter()
            segments, info = model.transcribe(
                audio,
                language=language,
                beam_size=5 if self.device == "cuda" else 1,
                vad_filter=True,
                vad_parameters={"min_silence_duration_ms": 400},
                condition_on_previous_text=False,
                initial_prompt=PERSIAN_PROMPT if language == "fa" else None,
            )
            text = " ".join(segment.text.strip() for segment in segments).strip()
            self._last_used = time.time()
        return {
            "text": text,
            "language": info.language,
            "language_probability": round(float(info.language_probability), 2),
            "duration": round(float(info.duration), 2),
            "seconds": round(time.perf_counter() - started, 2),
            "device": self.device,
        }

    def unload(self) -> None:
        with self._lock:
            self._model, self._key, self.device = None, None, None
            self.status = "idle"

    def _idle_watch(self) -> None:
        while True:
            time.sleep(30)
            if self._model is not None and time.time() - self._last_used > IDLE_UNLOAD_SECONDS:
                self.unload()


def wav_to_array(data: bytes) -> np.ndarray:
    """Decode a PCM WAV (as sent by the browser recorder) into mono float32 at 16 kHz."""
    with wave.open(io.BytesIO(data)) as reader:
        channels, width, rate = reader.getnchannels(), reader.getsampwidth(), reader.getframerate()
        frames = reader.readframes(reader.getnframes())
    if width == 2:
        audio = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
    elif width == 4:
        audio = np.frombuffer(frames, dtype=np.int32).astype(np.float32) / 2147483648.0
    else:
        audio = (np.frombuffer(frames, dtype=np.uint8).astype(np.float32) - 128) / 128.0
    if channels > 1:
        audio = audio.reshape(-1, channels).mean(axis=1)
    if rate != 16000 and len(audio):
        target = int(len(audio) * 16000 / rate)
        audio = np.interp(np.linspace(0, len(audio) - 1, target), np.arange(len(audio)), audio).astype(np.float32)
    return audio


speech = SpeechToText()
