<div align="center">

<img src="local_agent/static/logo.svg" width="96" alt="Omid logo" />

# Omid · امید

### Offline Mind, Infinite Dreams

**Omid** (Persian for *hope*) is a private, tool-using AI agent that runs **100% on your own laptop**.
It chats with your course slides, translates whole PDFs into Persian while keeping every image, listens to your voice,
searches the web, runs Python, plans your exams and coaches your English — no cloud, no API keys, nothing leaves your machine.

![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)
![Ollama](https://img.shields.io/badge/runs%20on-Ollama-000000)
![GPU](https://img.shields.io/badge/8%20GB%20GPU-friendly-76b900)
![Persian](https://img.shields.io/badge/Persian%20%2F%20English-RTL%20ready-f472b6)
![License](https://img.shields.io/badge/license-MIT-8b5cf6)

<img src="docs/home.png" alt="Omid home screen" width="900" />

</div>

---

## ✨ Features

| | |
|---|---|
| 🧠 **Real agent loop** | Plans, calls tools, reads the results and keeps going — with live tool cards, approvals for risky actions and guards that stop small models from looping or claiming actions they never ran. |
| 📚 **Chat with your documents** | Hybrid search (multilingual vectors + BM25, fused with RRF) over PDF, DOCX, PPTX, TXT/MD, subtitles and code. Scanned PDFs are OCR'd. Answers cite *(document, page)*; relevant passages are retrieved automatically. |
| 🌐➡️🇮🇷 **PDF → Persian translator** | A Persian version of any PDF: text is translated in place (right-to-left, Vazirmatn) while images, figures, diagrams and the layout stay exactly as they are. Scanned slides are OCR'd and their backgrounds rebuilt seamlessly; text inside photos is left untouched. Optional bilingual output. |
| 🎙️ **Voice input** | Click the mic and speak Persian or English — transcribed offline by Whisper large-v3-turbo on the GPU in about half a second (CPU fallback). |
| 🌍 **Web research** | Keyless web search (Bing → DuckDuckGo) that also reads the top pages, plus page/PDF extraction. |
| 🐍 **Code runner** | Python for math, data and charts — figures appear right in the chat (asks for approval first). |
| 🗓️ **Planner** | Tasks, exams and deadlines with days-left badges; understands Persian (Jalali) dates like `1405/10/10`. |
| 🃏 **Flashcards** | The agent builds decks; review them with a spaced-repetition (SM-2) flip-card trainer and text-to-speech. |
| 🇬🇧 **English coach** | Grammar fixes, idioms and slang; reads `.srt` subtitles — even inside `.zip` files — and aligns English/Persian lines automatically (handles 23.976 ↔ 25 fps drift). |
| 🧷 **Long-term memory** | Remembers durable facts about you across chats. |
| 🖼️ **Vision** | Paste or drop images — answered by a local vision model. |
| 🎭 **Modes** | Assistant · Study tutor · English coach · Writer (SOPs, emails to professors) · Coder. |
| ⚡ **Fast on a laptop** | Tuned for 8 GB GPUs: the model stays 100 % on the GPU, embeddings run on the CPU, models stay warm, prompt prefix caching. |
| 🔒 **Private & safe** | Everything is local; file access is limited to the workspace and folders you allow. |

Plus: streaming Markdown with syntax highlighting and LaTeX, automatic RTL for Persian, deep-thinking toggle, slash commands
(`/quiz`, `/fix`, `/email`, …), chat search/pin/export, dark & light themes and a terminal mode.

<p align="center"><img src="docs/translate.png" alt="A PDF page translated into Persian with figures and layout kept" width="900" /></p>

<p align="center">
  <img src="docs/chat.png" alt="Omid writes and runs Python; the plot appears in the chat" width="49%" />
  <img src="docs/flashcards.png" alt="Spaced-repetition flashcards made from TV subtitles" width="49%" />
</p>

## 🚀 Quick start (Windows)

1. Install **[Ollama](https://ollama.com/download)** and **[Python 3.10+](https://www.python.org/downloads/)**.
2. Download this repository and double-click **`setup.bat`** — it creates a virtual environment, installs everything,
   downloads the best models for your GPU and builds the `omid` model.
3. Double-click **`start.bat`** — your browser opens at <http://localhost:8765>.

### macOS / Linux

```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt -r requirements-ocr.txt -r requirements-voice.txt
python -m local_agent pull                       # recommended models for this machine
ollama create omid -f models/Omid.Modelfile      # optional: the Omid persona for any Ollama app
python -m local_agent                            # starts the web app
```

## 🤖 Models

The models are **not stored in this repository** (each is 1–7 GB; GitHub allows 100 MB per file). They are downloaded
from their official sources by `setup.bat` / `python -m local_agent pull`, and `models/*.Modelfile` turns them into
**`omid`** and **`omid-fast`** — so you can also `ollama run omid` in a terminal or use it from any Ollama app.

| GPU VRAM | Smart model | Fast model | Notes |
|---|---|---|---|
| 16 GB+ | `gemma4:12b` | `qwen3.5:9b` | 12B models at full GPU speed |
| **8 GB** | **`qwen3.5:9b`** (`omid`) | **`qwen3.5:4b`** (`omid-fast`) | ~55 / ~90 tokens/s on an RTX 5070 Laptop GPU |
| 6 GB | `qwen3.5:4b` | `qwen3.5:2b` | |
| CPU only | `qwen3.5:2b` | `qwen3.5:0.8b` | |

Embeddings: `bge-m3` (multilingual). Speech: Whisper `large-v3-turbo`. `python -m local_agent doctor` shows what fits your machine.

## ⚡ Performance tips (8 GB GPUs)

Set these environment variables for Ollama, then restart it:

| Variable | Value | Why |
|---|---|---|
| `OLLAMA_FLASH_ATTENTION` | `1` | faster attention, less memory |
| `OLLAMA_KV_CACHE_TYPE` | `q8_0` | halves the KV cache |
| `OLLAMA_NUM_PARALLEL` | `1` | single user → no wasted cache slots |
| `LLAMA_ARG_FIT_TARGET` | `512` | lets the model fit 100 % on the GPU instead of leaving a layer on the CPU (≈ +40 % tokens/s) |

## 🖥️ Command line

```text
python -m local_agent serve [--port 8765] [--no-browser]   web app (default)
python -m local_agent chat [--mode study]                  chat in the terminal
python -m local_agent translate paper.pdf --pages 1-10      Persian version of a PDF (--bilingual, --fast)
python -m local_agent index "D:\Courses\OS" --collection OS  add documents to the knowledge base
python -m local_agent pull [models…] [--builtin]            download models
python -m local_agent doctor                               check GPU, Ollama, models, OCR and voice
```

> **Restricted or filtered networks:** if `ollama pull` stalls, `local_agent pull` switches to a built-in downloader that
> fetches the model from the Ollama registry with parallel, resumable range requests, verifies every file's SHA-256 and
> installs it into Ollama's model folder.

## 🧰 Tools

| Group | Tools |
|---|---|
| Knowledge | `search_knowledge`, `read_document`, `list_documents`, `index_folder` |
| Translation | `translate_pdf` |
| Web | `web_search`, `open_url` |
| Files | `list_folder`, `read_file`, `find_files`, `write_file` 🔒 |
| Code & math | `run_python` 🔒, `calculate` |
| Time | `get_datetime`, `convert_date` (Gregorian ↔ Jalali) |
| Memory | `remember`, `forget` |
| Planner | `add_task`, `list_tasks`, `complete_task` |
| Flashcards | `create_flashcards`, `list_flashcard_decks` |
| English | `read_subtitles` |

🔒 = asks for your approval (configurable). Adding a tool is one decorated function — see `local_agent/tools/`.

## 🏗️ How it works

```
Browser UI (vanilla JS, offline)  ──NDJSON stream──►  FastAPI server
                                                        │
   ┌──────────────────────┬─────────────────────────────┼───────────────────────────┐
   ▼                      ▼                             ▼                           ▼
Agent loop (agent.py)   Knowledge base (SQLite)   PDF translator              Speech (Whisper)
prompt + memory +       pages · chunks · FTS5     PyMuPDF redaction +         faster-whisper,
auto-retrieval → model  float32 vectors (numpy)   RTL typesetting, OCR +      GPU int8 / CPU
→ tools → approvals     reciprocal-rank fusion    background reconstruction   fallback
   │
   ▼
Ollama  /api/chat (stream, tools, think)  ·  /api/embed (bge-m3 on CPU)
```

```
local_agent/
├── agent.py          agent loop, approvals, guards, context trimming, auto-retrieval
├── server.py         REST + streaming API, serves the UI
├── pdf_translate.py  PDF → Persian with layout, images and backgrounds preserved
├── speech.py         offline Whisper speech-to-text (GPU / CPU)
├── knowledge.py      hybrid search index + background indexing jobs
├── documents.py      PDF/DOCX/PPTX/SRT/HTML extraction, OCR, chunking
├── storage.py        chats, memories, tasks, flashcards (SQLite)
├── prompts.py        system prompt and modes
├── jalali.py         Persian calendar
├── model_fetch.py    resumable model downloader
├── tools/            one module per tool group
└── static/           index.html · app.css · app.js · vendored libraries
models/               Omid.Modelfile, Omid-Fast.Modelfile
```

All personal data lives in `data/` (chats, index, settings) and `workspace/` (your files) — both are git-ignored.

## 🗺️ Roadmap

- [x] Voice input with a local Whisper model
- [x] PDF → Persian translation that keeps the layout
- [ ] Translate Word/PowerPoint files the same way
- [ ] MCP (Model Context Protocol) tool servers
- [ ] Re-ranking model for even better retrieval
- [ ] Desktop notifications for planner tasks
- [ ] Packaged installer

## 📄 License

[MIT](LICENSE). Third-party components and their licenses are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

<div align="center"><sub>Made with امید — hope — on a laptop. 🌅</sub></div>
