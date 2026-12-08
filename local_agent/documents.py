"""Text extraction for documents: PDF (with OCR fallback), DOCX, PPTX, subtitles, HTML, text and code."""
from __future__ import annotations

import re
import threading
from pathlib import Path
from typing import Callable

TEXT_EXTENSIONS = {
    ".txt", ".md", ".markdown", ".csv", ".json", ".yaml", ".yml", ".toml", ".ini", ".log",
    ".py", ".js", ".ts", ".jsx", ".tsx", ".html", ".htm", ".css", ".java", ".c", ".h", ".cpp",
    ".hpp", ".cs", ".go", ".rs", ".php", ".rb", ".kt", ".swift", ".sql", ".sh", ".bat", ".ps1",
    ".tex", ".xml", ".srt", ".vtt",
}
DOCUMENT_EXTENSIONS = {".pdf", ".docx", ".pptx"} | TEXT_EXTENSIONS
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}

_ocr_engine = None
_ocr_lock = threading.Lock()


def read_text_file(path: Path, limit: int | None = None) -> str:
    with path.open("rb") as handle:
        raw = handle.read() if limit is None else handle.read(limit)
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16", errors="replace")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        if limit is not None and error.start >= len(raw) - 4:  # a multi-byte character was cut by the limit
            return raw[: error.start].decode("utf-8-sig", errors="replace")
        return raw.decode("cp1256", errors="replace")  # common for Persian subtitles / old Windows files


def _ocr(page) -> str:
    """OCR a PyMuPDF page with RapidOCR (optional dependency)."""
    global _ocr_engine
    with _ocr_lock:
        if _ocr_engine is None:
            try:
                from rapidocr_onnxruntime import RapidOCR
            except ImportError:
                _ocr_engine = False
            else:
                _ocr_engine = RapidOCR()
        if not _ocr_engine:
            return ""
        pixmap = page.get_pixmap(dpi=150)
        result, _ = _ocr_engine(pixmap.tobytes("png"))
    return "\n".join(line[1] for line in result) if result else ""


SRT_TIME = re.compile(r"(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})\s*-->\s*(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})")
TAGS = re.compile(r"<[^>]+>|\{[^}]*\}")


def parse_subtitles(text: str) -> list[dict]:
    """Parse SRT/VTT text into [{start, end, text}] with times in seconds."""
    entries: list[dict] = []
    for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n").replace("\r", "\n")):
        lines = [line.strip() for line in block.strip().split("\n") if line.strip()]
        for index, line in enumerate(lines):
            match = SRT_TIME.search(line)
            if not match:
                continue
            g = [int(x) for x in match.groups()]
            start = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000
            end = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
            content = " ".join(TAGS.sub("", part) for part in lines[index + 1:]).strip()
            if content:
                entries.append({"start": start, "end": end, "text": content})
            break
    return entries


def format_timestamp(seconds: float) -> str:
    seconds = int(seconds)
    return f"{seconds // 3600:02d}:{seconds % 3600 // 60:02d}:{seconds % 60:02d}"


def detect_language(text: str) -> str:
    """Rough script-based language guess: 'Persian' (Arabic script) or 'English' (Latin)."""
    arabic = len(re.findall(r"[\u0600-\u06FF]", text))
    latin = len(re.findall(r"[A-Za-z]", text))
    if arabic + latin < 20:
        return "unknown"
    return "Persian" if arabic > latin else "English"


def subtitle_language(path: Path) -> str:
    entries = parse_subtitles(read_text_file(path, limit=60_000))
    return detect_language(" ".join(entry["text"] for entry in entries[5:120]))


def extract_pages(path: Path, progress: Callable[[str], None] | None = None) -> list[str]:
    """Return the text of a document split into pages (slides for PPTX, a single page for text files)."""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        import pymupdf

        pages = []
        with pymupdf.open(path) as document:
            total = len(document)
            for number, page in enumerate(document, start=1):
                text = page.get_text().strip()
                if len(text) < 30:
                    if progress:
                        progress(f"OCR page {number}/{total}")
                    text = _ocr(page).strip() or text
                elif progress and number % 10 == 0:
                    progress(f"Reading page {number}/{total}")
                pages.append(text)
        return pages
    if suffix == ".docx":
        from docx import Document

        document = Document(str(path))
        parts = [paragraph.text for paragraph in document.paragraphs]
        for table in document.tables:
            for row in table.rows:
                parts.append(" | ".join(cell.text.strip() for cell in row.cells))
        return _split_long("\n".join(parts))
    if suffix == ".pptx":
        from pptx import Presentation

        slides = []
        for slide in Presentation(str(path)).slides:
            texts = [shape.text_frame.text for shape in slide.shapes if getattr(shape, "has_text_frame", False)]
            if slide.has_notes_slide and slide.notes_slide.notes_text_frame is not None:
                texts.append("Notes: " + slide.notes_slide.notes_text_frame.text)
            slides.append("\n".join(t for t in texts if t.strip()))
        return slides
    if suffix in (".srt", ".vtt"):
        entries = parse_subtitles(read_text_file(path))
        return _split_long("\n".join(f"[{format_timestamp(e['start'])}] {e['text']}" for e in entries))
    if suffix in (".html", ".htm"):
        return _split_long(html_to_text(read_text_file(path)))
    return _split_long(read_text_file(path))


def _split_long(text: str, page_chars: int = 4000) -> list[str]:
    """Give long plain-text files virtual 'pages' so they can be cited and read in parts."""
    text = text.strip()
    if len(text) <= page_chars:
        return [text]
    pages, current = [], []
    size = 0
    for paragraph in text.split("\n"):
        if size + len(paragraph) > page_chars and current:
            pages.append("\n".join(current))
            current, size = [], 0
        current.append(paragraph)
        size += len(paragraph) + 1
    if current:
        pages.append("\n".join(current))
    return pages


def html_to_text(html: str) -> str:
    from lxml import html as lxml_html

    try:
        tree = lxml_html.fromstring(html)
    except Exception:
        return re.sub(r"<[^>]+>", " ", html)
    for element in tree.xpath("//script|//style|//noscript|//svg|//nav|//footer|//header|//form|//aside"):
        element.drop_tree()
    main = tree.xpath("//article") or tree.xpath("//main") or [tree]
    blocks = []
    for node in main[0].iter("h1", "h2", "h3", "h4", "p", "li", "pre", "td", "blockquote"):
        content = " ".join(node.text_content().split())
        if len(content) > 1:
            prefix = "#" * int(node.tag[1]) + " " if node.tag in ("h1", "h2", "h3", "h4") else ("- " if node.tag == "li" else "")
            blocks.append(prefix + content)
    text = "\n".join(blocks)
    if len(text) < 200:
        text = " ".join(main[0].text_content().split())
    return text


def chunk_pages(pages: list[str], size: int = 900, overlap: int = 150) -> list[tuple[int, str]]:
    """Split page texts into overlapping chunks, preferring sentence boundaries. Returns (page, text)."""
    chunks: list[tuple[int, str]] = []
    for page_number, raw in enumerate(pages, start=1):
        text = re.sub(r"[ \t]+", " ", raw)
        text = re.sub(r"\n{2,}", "\n", text).strip()
        if not text:
            continue
        start = 0
        while start < len(text):
            end = min(len(text), start + size)
            if end < len(text):
                window = text[start:end]
                cut = max(window.rfind(". "), window.rfind("\n"), window.rfind("؟ "), window.rfind("? "), window.rfind("! "))
                if cut > size * 0.5:
                    end = start + cut + 1
            piece = text[start:end].strip()
            if len(piece) > 20:
                chunks.append((page_number, piece))
            if end >= len(text):
                break
            start = max(end - overlap, start + 1)
    return chunks
