# Third-party notices

Omid bundles these open-source components so the UI works fully offline:

| Component | Location | License |
|---|---|---|
| [marked](https://github.com/markedjs/marked) | `local_agent/static/vendor/marked.umd.js` | MIT |
| [DOMPurify](https://github.com/cure53/DOMPurify) | `local_agent/static/vendor/purify.min.js` | Apache-2.0 or MPL-2.0 |
| [highlight.js](https://github.com/highlightjs/highlight.js) | `local_agent/static/vendor/highlight/` | BSD-3-Clause |
| [KaTeX](https://github.com/KaTeX/KaTeX) (+ fonts) | `local_agent/static/vendor/katex/` | MIT |
| [Vazirmatn](https://github.com/rastikerdar/vazirmatn) font | `local_agent/assets/fonts/` | SIL Open Font License 1.1 (`Vazirmatn-OFL.txt`) |

AI models are **not** included in this repository. They are downloaded from their official sources on first setup:
Qwen 3.5 (via the Ollama library), bge-m3 (via the Ollama library) and Whisper large-v3-turbo (via Hugging Face) —
each under its own license.

The page shown in `docs/translate.png` is from *“Convolutional Neural Networks: A Survey”*, Computers 2023, 12, 151
(MDPI), published under CC BY 4.0.
