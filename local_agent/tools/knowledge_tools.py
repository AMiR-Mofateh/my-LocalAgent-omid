"""Tools that search and read the local knowledge base."""
from __future__ import annotations

from pathlib import Path

from ..knowledge import knowledge
from . import ToolContext, ToolOutput, tool
from .files import resolve_path


def hits_to_output(hits: list[dict]) -> ToolOutput:
    """Format search hits for the model (with citations) and for the UI (source chips)."""
    blocks = [f"[{i}] {hit['name']} — page {hit['page']}\n{hit['text']}" for i, hit in enumerate(hits, start=1)]
    sources = [
        {"name": hit["name"], "page": hit["page"], "path": hit["path"], "score": hit["similarity"], "snippet": hit["text"][:220]}
        for hit in hits
    ]
    return ToolOutput(
        "Passages from the user's documents (cite them as (document, page); ignore passages that are not relevant):\n\n"
        + "\n\n".join(blocks),
        display={"kind": "sources", "items": sources},
    )


@tool(
    "search_knowledge",
    "Search the user's indexed documents (course slides, lecture notes, books, papers, notes) and return the most "
    "relevant passages with document name and page. Use this FIRST for any question about the user's courses, "
    "study material or files they uploaded. Works with English or Persian queries.",
    group="knowledge",
    params={
        "query": {"type": "string", "description": "What to look for, e.g. 'responsibilities of the Scrum Master'"},
        "document": {"type": "string", "description": "Optional: only search inside this document (file name)"},
        "collection": {"type": "string", "description": "Optional: only search this collection (course/folder name)"},
        "top_k": {"type": "integer", "description": "Number of passages to return (default 5, max 10)"},
    },
    required=["query"],
    icon="search",
    label="Searching knowledge",
)
def search_knowledge(ctx: ToolContext, query: str, document: str = "", collection: str = "", top_k: int = 5) -> ToolOutput:
    if knowledge.stats()["documents"] == 0:
        return ToolOutput(
            "The knowledge base is empty. Tell the user to add documents in the Knowledge panel "
            "(drag & drop files or index a folder), or use index_folder if they gave you a folder path."
        )
    doc_ids = None
    if document:
        found = knowledge.find_document(document)
        if not found:
            names = ", ".join(d["name"] for d in knowledge.documents()[:30])
            return ToolOutput(f"No indexed document matches '{document}'. Indexed documents: {names}")
        doc_ids = [found["id"]]
    hits = knowledge.search(query, top_k=max(1, min(int(top_k or 5), 10)), doc_ids=doc_ids, collection=collection or None)
    if not hits:
        return ToolOutput("No relevant passages found. Try different keywords (or English terms).")
    return hits_to_output(hits)


@tool(
    "list_documents",
    "List all documents in the user's knowledge base with their collection, number of pages and chunks.",
    group="knowledge",
    icon="library",
    label="Listing documents",
)
def list_documents(ctx: ToolContext) -> str:
    docs = knowledge.documents()
    if not docs:
        return "The knowledge base is empty."
    lines = [f"- {d['name']} (collection: {d['collection']}, {d['pages']} pages)" for d in docs[:200]]
    return f"{len(docs)} documents:\n" + "\n".join(lines)


@tool(
    "read_document",
    "Read the full text of specific pages of an indexed document. Use it to summarize a chapter, build a quiz, or "
    "when search results are not enough. Reads at most 6 pages per call.",
    group="knowledge",
    params={
        "document": {"type": "string", "description": "Document file name (or part of it)"},
        "start_page": {"type": "integer", "description": "First page to read (default 1)"},
        "end_page": {"type": "integer", "description": "Last page to read (default start_page + 2)"},
    },
    required=["document"],
    icon="book",
    label="Reading document",
)
def read_document(ctx: ToolContext, document: str, start_page: int = 1, end_page: int | None = None) -> str:
    found = knowledge.find_document(document)
    if not found:
        names = ", ".join(d["name"] for d in knowledge.documents()[:30]) or "(none)"
        return f"No indexed document matches '{document}'. Indexed documents: {names}"
    start = max(1, int(start_page or 1))
    end = min(int(end_page or start + 2), start + 5, found["pages"])
    pages = knowledge.read_pages(found["id"], start, end)
    if not pages:
        return f"'{found['name']}' has {found['pages']} pages; nothing found in pages {start}-{end}."
    body = "\n\n".join(f"--- Page {number} ---\n{text[:5000]}" for number, text in pages)
    more = f"\n\n(The document has {found['pages']} pages. Continue with start_page={end + 1}.)" if end < found["pages"] else ""
    return f"{found['name']} — pages {start}-{end} of {found['pages']}:\n\n{body}{more}"


@tool(
    "index_folder",
    "Add a file or folder from the user's computer to the knowledge base so it can be searched later. "
    "Indexing runs in the background (PDFs, DOCX, PPTX, TXT/MD, subtitles, code).",
    group="knowledge",
    params={
        "path": {"type": "string", "description": "Absolute path of a file or folder, e.g. D:\\Courses\\OS"},
        "collection": {"type": "string", "description": "Optional collection name, e.g. 'Operating Systems'"},
    },
    required=["path"],
    icon="database",
    label="Indexing",
)
def index_folder(ctx: ToolContext, path: str, collection: str = "") -> str:
    target = resolve_path(ctx, path)
    job = knowledge.start_job(str(target), collection or None)
    files = knowledge.collect_files(Path(target))
    return (
        f"Started indexing {len(files)} file(s) from {target} into collection '{job['collection']}'. "
        "Progress is visible in the Knowledge panel; searching works as soon as files finish."
    )
