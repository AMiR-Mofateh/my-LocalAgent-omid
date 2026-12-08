"""Tool: start a background PDF → Persian translation that keeps the original layout and images."""
from __future__ import annotations

from pathlib import Path

from ..knowledge import knowledge
from ..pdf_translate import translations
from . import ToolContext, ToolOutput, tool
from .files import resolve_path


@tool(
    "translate_pdf",
    "Make a Persian version of a PDF (course slides, papers, books): text is translated in place while the "
    "original layout, images, figures and diagrams are kept. Scanned PDFs are OCR'd. Runs in the background; "
    "the user follows progress and opens the result in the Translate panel.",
    group="files",
    params={
        "path": {"type": "string", "description": "PDF path, or the file name of a document in the knowledge base"},
        "pages": {"type": "string", "description": "Optional page range, e.g. '1-10' or '3,5,7' (default: all pages)"},
        "bilingual": {"type": "boolean", "description": "Put each original page next to its translation (default false)"},
        "fast": {"type": "boolean", "description": "Use the fast model: about twice as quick, slightly lower quality"},
    },
    required=["path"],
    icon="languages",
    label="Translating PDF",
)
def translate_pdf(ctx: ToolContext, path: str, pages: str = "", bilingual: bool = False, fast: bool = False) -> ToolOutput:
    document = knowledge.find_document(path)
    if document and document["path"].lower().endswith(".pdf"):
        target = Path(document["path"])
    else:
        target = resolve_path(ctx, path)
    if target.suffix.lower() != ".pdf" or not target.exists():
        return ToolOutput(f"'{path}' is not an existing PDF. Use find_files or list_documents to get the exact path.")
    job = translations.start(str(target), pages, fast, bilingual)
    minutes = max(1, round(job["total"] * (8 if fast else 15) / 60))
    return ToolOutput(
        f"Started translating '{target.name}' ({job['total']} page(s)) into Persian with {job['model']}. "
        f"It runs in the background and takes roughly {minutes} minute(s). The result will be saved as "
        f"{job['output']}. Tell the user they can watch progress and open the file in the Translate panel.",
        display={"kind": "translate", "job": job["id"]},
    )
