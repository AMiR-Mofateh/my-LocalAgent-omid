"""Translate PDFs into Persian while keeping the original layout, images and graphics.

Digital pages: the original text is removed with redactions that do not touch images or vector graphics,
then the Persian translation is typeset (right-to-left, Vazirmatn font) into the same boxes.
Scanned pages: text lines are found with OCR, covered with the surrounding background colour and the
translation is written on top — pictures, diagrams and photos stay exactly as they were.
"""
from __future__ import annotations

import html
import json
import re
import statistics
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import httpx
import numpy as np
import pymupdf

from .config import DATA_DIR, WORKSPACE, settings_store

FONTS_DIR = Path(__file__).resolve().parent / "assets" / "fonts"
OUTPUT_DIR = WORKSPACE / "translations"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

FONT_CSS = (
    "@font-face {font-family: fa; src: url(Vazirmatn-Regular.ttf);} "
    "@font-face {font-family: fa; src: url(Vazirmatn-Bold.ttf); font-weight: bold;} "
)
SYSTEM_PROMPT = (
    "You are a professional translator of university course material and academic texts. Translate every "
    "segment from {source} into fluent, natural, accurate Persian (Farsi).\n"
    "Rules:\n"
    "- Keep technical terms, acronyms, names, code, formulas, numbers, units, URLs and citations like [12] in their "
    "original form (e.g. Scrum Master, Sprint, TCP, O(n log n)). For an important term you may write the Persian "
    "word followed by the English term in parentheses.\n"
    "- Translate the meaning completely, but do not add notes, explanations or extra sentences.\n"
    "- Silently fix obvious OCR mistakes such as missing spaces between words.\n"
    "- Each segment is independent: translate exactly its own text. Never move words or sentences from one "
    "segment into another, even when a sentence seems to continue in the next segment.\n"
    'Return JSON: {{"translations": [{{"id": <id>, "fa": "<Persian translation>"}}, ...]}} with one item for every input id.'
)
RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "translations": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"id": {"type": "integer"}, "fa": {"type": "string"}},
                "required": ["id", "fa"],
            },
        }
    },
    "required": ["translations"],
}
BATCH_CHARS = 1800
BATCH_ITEMS = 24

_ocr_engine = None
_ocr_lock = threading.Lock()


@dataclass
class Segment:
    rect: pymupdf.Rect
    text: str
    size: float
    color: tuple[float, float, float]
    bold: bool = False
    align: str = "right"
    lines: list[pymupdf.Rect] = field(default_factory=list)
    background: tuple[float, float, float] | None = None   # set for OCR segments (covered before writing)
    patch: bytes | None = None                              # rebuilt background image under the text
    cover: pymupdf.Rect | None = None                       # PDF area covered by `patch`
    box: pymupdf.Rect | None = None                         # where the translation is written
    translation: str = ""


# ------------------------------------------------------------------ helpers
def _rgb(value: int) -> tuple[float, float, float]:
    return ((value >> 16) & 255) / 255, ((value >> 8) & 255) / 255, (value & 255) / 255


def _hex(color: tuple[float, float, float]) -> str:
    return "#" + "".join(f"{max(0, min(255, round(c * 255))):02x}" for c in color)


def should_translate(text: str) -> bool:
    letters = re.findall(r"[A-Za-z]", text)
    if len(letters) < 3:
        return False  # numbers, bullets, page numbers, symbols
    stripped = text.strip()
    if re.fullmatch(r"(https?://|www\.)\S+|\S+@\S+\.\S+", stripped):
        return False
    if re.search(r"[\u0600-\u06FF]", stripped) and len(re.findall(r"[\u0600-\u06FF]", stripped)) > len(letters):
        return False  # already Persian/Arabic
    return True


def _ranges(numbers: list[int]) -> str:
    """[1, 2, 3, 7] -> '1-3,7' (used in output file names)."""
    parts, start, previous = [], None, None
    for number in sorted(numbers) + [None]:
        if start is None:
            start = previous = number
        elif number is not None and number == previous + 1:
            previous = number
        else:
            parts.append(f"{start}-{previous}" if previous != start else f"{start}")
            start = previous = number
    return ",".join(parts)


def parse_pages(spec: str | None, count: int) -> list[int]:
    """'1-3, 7' -> [0, 1, 2, 6] (0-based). Empty means all pages."""
    if not spec or not spec.strip():
        return list(range(count))
    pages: set[int] = set()
    for part in re.split(r"[,\s]+", spec.strip()):
        if not part:
            continue
        match = re.fullmatch(r"(\d+)\s*-\s*(\d+)", part)
        if match:
            start, end = int(match.group(1)), int(match.group(2))
            pages.update(range(min(start, end), max(start, end) + 1))
        elif part.isdigit():
            pages.add(int(part))
    return sorted(p - 1 for p in pages if 1 <= p <= count)


# ------------------------------------------------------------ digital pages
@dataclass
class _Line:
    rect: pymupdf.Rect
    text: str
    size: float
    color: tuple[float, float, float]
    bold: bool


def _page_lines(page: pymupdf.Page) -> list[_Line]:
    """Horizontal text lines in content-stream (reading) order."""
    data = page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT)
    lines: list[_Line] = []
    for block in data["blocks"]:
        if block.get("type") != 0:
            continue
        for line in block["lines"]:
            spans = [span for span in line["spans"] if span["text"].strip()]
            if not spans or abs(line["dir"][0] - 1) > 0.01:
                continue
            main = max(spans, key=lambda span: len(span["text"]))
            weighted = [span["size"] for span in spans for _ in range(max(1, len(span["text"]) // 6))]
            bold_chars = sum(len(s["text"]) for s in spans if s["flags"] & 16 or "bold" in s["font"].lower())
            current = _Line(
                rect=pymupdf.Rect(line["bbox"]),
                text="".join(span["text"] for span in line["spans"]).strip(),
                size=statistics.median(weighted),
                color=_rgb(main["color"]),
                bold=bold_chars > 0.6 * sum(len(s["text"]) for s in spans),
            )
            previous = lines[-1] if lines else None
            same_row = (
                previous is not None
                and abs(previous.rect.y0 - current.rect.y0) < previous.rect.height * 0.35
                and abs(previous.rect.y1 - current.rect.y1) < previous.rect.height * 0.35
                and 0 <= current.rect.x0 - previous.rect.x1 < 4 * max(previous.size, current.size)
            )
            if same_row:  # e.g. "Fig. 1" + caption, or a label split from its text
                previous.text = f"{previous.text} {current.text}"
                previous.rect |= current.rect
                previous.bold = previous.bold and current.bold
            else:
                lines.append(current)
    return lines


BULLET = re.compile(r"^\s*([•●▪◦○■□➢►✓\-–*]|\(?\d{1,2}[.)]|\(?[a-z][.)])\s")


def _separators(page: pymupdf.Page) -> list[tuple[float, float, float]]:
    """Horizontal rules / box edges (y, x0, x1) — text on both sides of one belongs to different items."""
    rules: list[tuple[float, float, float]] = []
    try:
        drawings = page.get_drawings()
    except Exception:
        return rules
    if len(drawings) > 4000:
        return rules
    for path in drawings:
        for item in path["items"]:
            if item[0] == "l" and abs(item[1].y - item[2].y) < 1:
                rules.append((item[1].y, min(item[1].x, item[2].x), max(item[1].x, item[2].x)))
            elif item[0] == "re":
                rect = item[1]
                if rect.width > 8:
                    rules.append((rect.y0, rect.x0, rect.x1))
                    rules.append((rect.y1, rect.x0, rect.x1))
    return rules


def _continues(paragraph: list[_Line], line: _Line, rules: list[tuple[float, float, float]]) -> bool:
    """Does `line` continue the paragraph (same column/size, directly below, previous line not finished)?"""
    last = paragraph[-1]
    if abs(line.size - last.size) > max(0.6, last.size * 0.08) or BULLET.match(line.text):
        return False
    gap = line.rect.y0 - last.rect.y1
    if not (-last.rect.height * 0.4 <= gap <= last.rect.height * 0.9):
        return False
    if len(paragraph) >= 2:  # line spacing must match the paragraph's own spacing
        gaps = [b.rect.y0 - a.rect.y1 for a, b in zip(paragraph, paragraph[1:])]
        if gap > statistics.median(gaps) + max(1.5, last.rect.height * 0.25):
            return False
    x_left = max(min(l.rect.x0 for l in paragraph), line.rect.x0)
    x_right = min(max(l.rect.x1 for l in paragraph), line.rect.x1)
    if any(last.rect.y1 - 1 <= y <= line.rect.y0 + 1 and x0 < x_right and x1 > x_left for y, x0, x1 in rules):
        return False  # a drawn line/box edge separates them
    left = min(l.rect.x0 for l in paragraph)
    right = max(l.rect.x1 for l in paragraph)
    overlap = min(line.rect.x1, right) - max(line.rect.x0, left)
    if overlap < 0.5 * min(line.rect.width, right - left):
        return False
    if line.bold != last.bold:
        heading = len(paragraph) == 1 and len(last.text) < 60  # short bold title above body text
        if heading or last.text.rstrip().endswith((".", ":", "?", "!")):
            return False
    column_right = max([l.rect.x1 for l in paragraph] + [line.rect.x1])
    words = line.text.split()
    next_word = (len(words[0]) + 1) * 0.5 * last.size if words else 0
    finished = column_right - last.rect.x1 > next_word + last.size  # the next word would have fitted: real break
    return not finished


def digital_segments(page: pymupdf.Page) -> list[Segment]:
    lines = _page_lines(page)
    width = page.rect.width
    rules = _separators(page)
    paragraphs: list[list[_Line]] = []
    for line in lines:
        if paragraphs and _continues(paragraphs[-1], line, rules):
            paragraphs[-1].append(line)
            continue
        paragraphs.append([line])

    segments: list[Segment] = []
    for paragraph in paragraphs:
        parts: list[str] = []
        for line in paragraph:
            if parts and parts[-1].endswith("-") and line.text[:1].islower():
                parts[-1] = parts[-1][:-1] + line.text  # re-join hyphenated words
            else:
                parts.append(line.text)
        text = " ".join(parts)
        if not should_translate(text):
            continue
        rect = pymupdf.Rect(paragraph[0].rect)
        for line in paragraph[1:]:
            rect |= line.rect
        longest = max(paragraph, key=lambda l: len(l.text))
        centered = abs(rect.x0 - (width - rect.x1)) < width * 0.06 and rect.width < width * 0.8 and len(paragraph) <= 3
        segments.append(Segment(
            rect=rect,
            text=text,
            size=statistics.median(l.size for l in paragraph),
            color=longest.color,
            bold=sum(l.bold for l in paragraph) > len(paragraph) / 2,
            align="center" if centered else ("justify" if len(paragraph) >= 3 else "right"),
            lines=[l.rect for l in paragraph],
        ))
    return segments


def needs_ocr(page: pymupdf.Page) -> bool:
    return len(page.get_text().strip()) < 30 and bool(page.get_images())


# -------------------------------------------------------------- scanned pages
def _ocr_engine_instance():
    global _ocr_engine
    if _ocr_engine is None:
        from rapidocr_onnxruntime import RapidOCR

        _ocr_engine = RapidOCR()
    return _ocr_engine


def ocr_segments(page: pymupdf.Page, dpi: int = 200) -> list[Segment]:
    pixmap = page.get_pixmap(dpi=dpi)
    pixels = np.frombuffer(pixmap.samples, dtype=np.uint8).reshape(pixmap.height, pixmap.width, pixmap.n)[:, :, :3]
    with _ocr_lock:
        result, _ = _ocr_engine_instance()(pixmap.tobytes("png"))
    if not result:
        return []
    scale = 72 / dpi
    lines = []
    for box, text, score in result:
        if float(score) < 0.5 or not text.strip():
            continue
        xs, ys = [p[0] for p in box], [p[1] for p in box]
        lines.append((pymupdf.Rect(min(xs) * scale, min(ys) * scale, max(xs) * scale, max(ys) * scale), text.strip()))
    rows: list[dict] = []
    for rect, text in sorted(lines, key=lambda item: (item[0].y0 + item[0].y1) / 2):
        for row in rows:  # OCR often splits one line ("Why" + "Build Systems?") into separate boxes
            box = row["rect"]
            overlap = min(box.y1, rect.y1) - max(box.y0, rect.y0)
            gap = max(rect.x0 - box.x1, box.x0 - rect.x1)
            if overlap > 0.6 * min(box.height, rect.height) and gap < 2.2 * max(box.height, rect.height):
                row["items"].append((rect, text))
                row["rect"] = box | rect
                break
        else:
            rows.append({"rect": pymupdf.Rect(rect), "items": [(rect, text)]})
    lines = [(row["rect"], " ".join(t for _, t in sorted(row["items"], key=lambda item: item[0].x0))) for row in rows]
    lines.sort(key=lambda item: (round(item[0].y0 / 4), item[0].x0))

    # Group OCR lines into paragraphs (same column, similar height, small vertical gap).
    groups: list[list[tuple[pymupdf.Rect, str]]] = []
    for rect, text in lines:
        if groups:
            last_rect = groups[-1][-1][0]
            height = last_rect.height
            gap = rect.y0 - last_rect.y1
            same_column = rect.x0 < last_rect.x1 and rect.x1 > last_rect.x0
            similar = 0.7 < rect.height / max(height, 1) < 1.4
            bullet = bool(re.match(r"^\s*([•●▪◦○■□➢►\-–*]|\d+[.)]|[a-z][.)])\s", text))
            if -height * 0.3 < gap < height * 0.45 and same_column and similar and not bullet:
                groups[-1].append((rect, text))
                continue
        groups.append([(rect, text)])

    segments = []
    height_px, width_px = pixels.shape[:2]
    for group in groups:
        text = " ".join(item[1] for item in group)
        if not should_translate(text):
            continue
        rect = pymupdf.Rect(group[0][0])
        for item in group[1:]:
            rect |= item[0]
        x0, y0 = max(0, int(rect.x0 / scale) - 4), max(0, int(rect.y0 / scale) - 4)
        x1, y1 = min(width_px, int(rect.x1 / scale) + 4), min(height_px, int(rect.y1 / scale) + 4)
        region = pixels[y0:y1, x0:x1].reshape(-1, 3).astype(np.float32)
        ring = np.concatenate([
            pixels[y0:y0 + 3, x0:x1].reshape(-1, 3), pixels[max(y1 - 3, y0):y1, x0:x1].reshape(-1, 3),
            pixels[y0:y1, x0:x0 + 3].reshape(-1, 3), pixels[y0:y1, max(x1 - 3, x0):x1].reshape(-1, 3),
        ]).astype(np.float32)
        background = np.median(ring, axis=0) if len(ring) else np.array([255, 255, 255], dtype=np.float32)
        if _textured(pixels, x0, y0, x1, y1):
            continue  # text on a photo or a busy picture: keep the original image as it is
        distance = np.linalg.norm(region - background, axis=1) if len(region) else np.zeros(1)
        ink = region[distance > np.percentile(distance, 85)] if len(region) else region
        text_color = np.median(ink, axis=0) if len(ink) else np.array([0, 0, 0], dtype=np.float32)
        line_height = statistics.median(item[0].height for item in group)
        width = page.rect.width
        centered = abs(rect.x0 - (width - rect.x1)) < width * 0.06 and rect.width < width * 0.8 and len(group) <= 2
        segments.append(Segment(
            rect=rect,
            text=text,
            size=max(6.0, line_height * 0.84),
            color=tuple(float(c) / 255 for c in text_color),
            align="center" if centered else "right",
            lines=[item[0] for item in group],
            background=tuple(float(c) / 255 for c in background),
            patch=_background_patch(pixels, x0, y0, x1, y1),
            cover=pymupdf.Rect(x0 * scale, y0 * scale, x1 * scale, y1 * scale),
        ))
    return segments


def _residual_cover(page: pymupdf.Page, segments: list[Segment], dpi: int = 150) -> None:
    """Text baked into images survives redaction; rebuild the background where old text is still visible."""
    image_rects = [pymupdf.Rect(info["bbox"]) for info in page.get_image_info()]
    candidates = [s for s in segments if any(s.rect.intersects(r) for r in image_rects)]
    if not candidates:
        return
    pixmap = page.get_pixmap(dpi=dpi)
    pixels = np.frombuffer(pixmap.samples, dtype=np.uint8).reshape(pixmap.height, pixmap.width, pixmap.n)[:, :, :3]
    scale = 72 / dpi
    height, width = pixels.shape[:2]
    for segment in candidates:
        x0, y0 = max(0, int(segment.rect.x0 / scale) - 3), max(0, int(segment.rect.y0 / scale) - 3)
        x1, y1 = min(width, int(segment.rect.x1 / scale) + 3), min(height, int(segment.rect.y1 / scale) + 3)
        region = pixels[y0:y1, x0:x1].reshape(-1, 3).astype(np.float32)
        sides = [
            pixels[y0:y0 + 2, x0:x1].reshape(-1, 3), pixels[max(y0, y1 - 2):y1, x0:x1].reshape(-1, 3),
            pixels[y0:y1, x0:x0 + 2].reshape(-1, 3), pixels[y0:y1, max(x0, x1 - 2):x1].reshape(-1, 3),
        ]
        if not len(region) or any(not len(side) for side in sides) or _textured(pixels, x0, y0, x1, y1):
            continue  # the surroundings are busy (shape edges, photos): leave untouched
        ring = np.concatenate(sides).astype(np.float32)
        background = np.median(ring, axis=0)
        side_colors = [np.median(side.astype(np.float32), axis=0) for side in sides]
        if max(float(np.linalg.norm(color - background)) for color in side_colors) > 30:
            continue  # the box crosses an edge (e.g. a label sticking out of a circle): leave untouched
        residual = float(np.mean(np.linalg.norm(region - background, axis=1) > 60))
        if 0.01 < residual < 0.45:  # looks like leftover text, not a photo or a filled shape
            segment.patch = _background_patch(pixels, x0, y0, x1, y1)
            segment.cover = pymupdf.Rect(x0 * scale, y0 * scale, x1 * scale, y1 * scale)


def _textured(pixels: np.ndarray, x0: int, y0: int, x1: int, y1: int, limit: float = 26.0) -> bool:
    """True when the border around a box is busy (photo, shape edge) rather than plain or a smooth gradient."""
    sides = [pixels[y0:y0 + 3, x0:x1], pixels[max(y0, y1 - 3):y1, x0:x1], pixels[y0:y1, x0:x0 + 3], pixels[y0:y1, max(x0, x1 - 3):x1]]
    for side in sides:
        if not side.size:
            continue
        values = side.reshape(-1, 3).astype(np.float32)
        if side.shape[0] > side.shape[1]:  # vertical side: compare neighbours along it (gradients change slowly)
            steps = np.linalg.norm(np.diff(side.mean(axis=1).astype(np.float32), axis=0), axis=1)
        else:
            steps = np.linalg.norm(np.diff(side.mean(axis=0).astype(np.float32), axis=0), axis=1)
        spread = np.percentile(np.linalg.norm(values - np.median(values, axis=0), axis=1), 75)
        if (len(steps) and np.percentile(steps, 90) > limit) or (side.shape[0] <= side.shape[1] and spread > limit * 1.6):
            return True
    return False


def _smooth(values: np.ndarray, window: int = 9) -> np.ndarray:
    """Running median along the first axis (removes text strokes that touch the sampling ring)."""
    if len(values) < 3:
        return values
    half = window // 2
    padded = np.pad(values, ((half, half), (0, 0)), mode="edge")
    return np.stack([np.median(padded[i:i + window], axis=0) for i in range(len(values))])


def _background_patch(pixels: np.ndarray, x0: int, y0: int, x1: int, y1: int) -> bytes | None:
    """Rebuild the background under a text box from its borders (Coons blend), so gradients look natural."""
    height, width = pixels.shape[:2]
    if x1 - x0 < 4 or y1 - y0 < 4:
        return None
    band = 3
    top = pixels[max(0, y0 - band):max(1, y0), x0:x1].astype(np.float32)
    bottom = pixels[min(height - 1, y1):min(height, y1 + band), x0:x1].astype(np.float32)
    left = pixels[y0:y1, max(0, x0 - band):max(1, x0)].astype(np.float32)
    right = pixels[y0:y1, min(width - 1, x1):min(width, x1 + band)].astype(np.float32)
    if not (top.size and bottom.size and left.size and right.size):
        return None
    top, bottom = _smooth(np.median(top, axis=0)), _smooth(np.median(bottom, axis=0))
    left, right = _smooth(np.median(left, axis=1)), _smooth(np.median(right, axis=1))
    rows, cols = y1 - y0, x1 - x0
    v = np.linspace(0, 1, rows)[:, None, None]
    u = np.linspace(0, 1, cols)[None, :, None]
    patch = ((1 - v) * top[None, :, :] + v * bottom[None, :, :] + (1 - u) * left[:, None, :] + u * right[:, None, :]) / 2
    image = pymupdf.Pixmap(pymupdf.csRGB, cols, rows, np.clip(patch, 0, 255).astype(np.uint8).tobytes(), False)
    return image.tobytes("png")


# --------------------------------------------------------------- translation
def _chat(model: str, messages: list[dict], schema: dict | None) -> str:
    settings = settings_store.get()
    payload: dict = {
        "model": model,
        "messages": messages,
        "stream": False,
        "think": False,
        "options": {"num_ctx": settings.num_ctx, "temperature": 0.2},
        "keep_alive": settings.keep_alive,
    }
    if schema:
        payload["format"] = schema
    with httpx.Client(timeout=600, trust_env=False) as client:
        response = client.post(f"{settings.ollama_url.rstrip('/')}/api/chat", json=payload)
        if response.status_code == 400 and "think" in response.text:
            payload.pop("think")  # models without a thinking switch
            response = client.post(f"{settings.ollama_url.rstrip('/')}/api/chat", json=payload)
        response.raise_for_status()
        return response.json()["message"]["content"]


def translate_texts(texts: list[str], model: str, source: str = "English") -> list[str]:
    """Translate a batch of segments in one structured-output call; retries one by one if items are missing."""
    system = {"role": "system", "content": SYSTEM_PROMPT.format(source=source)}
    request = {"role": "user", "content": json.dumps(
        {"segments": [{"id": index, "text": text} for index, text in enumerate(texts)]}, ensure_ascii=False)}
    results: dict[int, str] = {}
    try:
        data = json.loads(_chat(model, [system, request], RESPONSE_SCHEMA))
        for item in data.get("translations", []):
            if isinstance(item, dict) and isinstance(item.get("id"), int) and str(item.get("fa", "")).strip():
                results[item["id"]] = str(item["fa"]).strip()
    except (json.JSONDecodeError, httpx.HTTPError, KeyError):
        pass
    for index, text in enumerate(texts):
        translated = results.get(index, "")
        ratio = len(translated) / max(len(text), 1)
        if translated and not (0.35 <= ratio <= 2.8) and len(texts) > 1:
            results.pop(index)  # length mismatch: probably shifted between segments, redo alone
        if index not in results:
            try:
                single = _chat(model, [system, {"role": "user", "content": json.dumps(
                    {"segments": [{"id": 0, "text": text}]}, ensure_ascii=False)}], RESPONSE_SCHEMA)
                results[index] = str(json.loads(single)["translations"][0]["fa"]).strip()
            except Exception:
                results[index] = ""  # keep the original text for this segment
    return [results.get(index, "") for index in range(len(texts))]


def translate_segments(segments: list[Segment], model: str, source: str = "English") -> None:
    batch: list[Segment] = []
    size = 0
    for segment in segments + [None]:
        if segment is None or (batch and (size + len(segment.text) > BATCH_CHARS or len(batch) >= BATCH_ITEMS)):
            if batch:
                for item, translated in zip(batch, translate_texts([s.text for s in batch], model, source)):
                    item.translation = translated
            batch, size = [], 0
        if segment is not None:
            batch.append(segment)
            size += len(segment.text)


# ----------------------------------------------------------------- rendering
def _layout(page: pymupdf.Page, segments: list[Segment]) -> None:
    """Give each translation a natural right-to-left box: aligned to its column's right edge."""
    if not segments:
        return
    for segment in segments:
        if segment.align == "center" and any(
            other is not segment and abs(other.rect.x0 - segment.rect.x0) < 2 * segment.size for other in segments
        ):
            segment.align = "right"  # shares an indent with other items: part of a list, not a centred title
    margin = max(18.0, min(s.rect.x0 for s in segments))
    page_right = page.rect.width - margin
    for segment in segments:
        rect = pymupdf.Rect(segment.rect)
        same_column = [
            other for other in segments
            if min(other.rect.x1, rect.x1) - max(other.rect.x0, rect.x0) > 0.3 * min(other.rect.width, rect.width)
        ]
        column_right = max(other.rect.x1 for other in same_column)
        blockers = [
            other.rect.x0 for other in segments
            if other is not segment and other.rect.x0 >= rect.x1 - 1
            and min(other.rect.y1, rect.y1) - max(other.rect.y0, rect.y0) > 0
        ]
        limit = min([page_right] + [x - 6 for x in blockers])
        if segment.align == "center":
            half = max(rect.width, min(limit, page.rect.width - margin) - margin) / 2
            middle = (rect.x0 + rect.x1) / 2
            half = min(half, middle - margin, page.rect.width - margin - middle)
            rect.x0, rect.x1 = min(rect.x0, middle - half), max(rect.x1, middle + half)
        else:
            rect.x1 = max(rect.x1, min(column_right, limit))
        segment.box = rect


def _write(page: pymupdf.Page, segment: Segment, archive: pymupdf.Archive) -> None:
    rect = pymupdf.Rect(segment.box or segment.rect)
    rect.x0 -= 1
    rect.x1 += 1
    rect.y1 += max(2.0, segment.size * 0.35)  # Persian glyphs need a little more vertical room
    weight = "bold" if segment.bold else "normal"
    css = FONT_CSS + (
        f"* {{font-family: fa; font-size: {segment.size * 0.95:.1f}px; font-weight: {weight}; "
        f"color: {_hex(segment.color)}; line-height: 1.32; margin: 0; padding: 0;}}"
    )
    body = html.escape(segment.translation).replace("\n", "<br/>")
    markup = f'<div dir="rtl" style="text-align:{segment.align}">{body}</div>'
    spare, _ = page.insert_htmlbox(rect, markup, css=css, archive=archive, scale_low=0.3)
    if spare < 0:  # still too long: allow the text to use more height below the box
        bigger = pymupdf.Rect(rect.x0, rect.y0, rect.x1, min(page.rect.y1, rect.y1 + rect.height * 0.6))
        page.insert_htmlbox(bigger, markup, css=css, archive=archive, scale_low=0.2)


def render_translation(page: pymupdf.Page, segments: list[Segment], archive: pymupdf.Archive) -> int:
    done = [segment for segment in segments if segment.translation]
    digital = [segment for segment in done if segment.background is None]
    for segment in digital:
        for line in segment.lines:
            area = pymupdf.Rect(line.x0, line.y0 + 0.4, line.x1, line.y1 - 0.4)
            page.add_redact_annot(area, fill=False, cross_out=False)
    if digital:
        page.apply_redactions(
            images=pymupdf.PDF_REDACT_IMAGE_NONE,
            graphics=pymupdf.PDF_REDACT_LINE_ART_NONE,
            text=pymupdf.PDF_REDACT_TEXT_REMOVE,
        )
        _residual_cover(page, digital)
    _layout(page, done)
    for segment in done:
        if segment.patch and segment.cover is not None:
            page.insert_image(segment.cover, stream=segment.patch, overlay=True)
        elif segment.background is not None:
            cover = pymupdf.Rect(segment.rect.x0 - 1.4, segment.rect.y0 - 1.4, segment.rect.x1 + 1.4, segment.rect.y1 + 1.4)
            page.draw_rect(cover, color=None, fill=segment.background, overlay=True)
        _write(page, segment, archive)
    return len(done)


def _prune_unused_images(document: pymupdf.Document) -> None:
    """Some PDFs share one resource dictionary between all pages; keep only the images each page shows."""
    for page in document:
        try:
            used = {info["xref"] for info in page.get_image_info(xrefs=True) if info.get("xref")}
            kind, value = document.xref_get_key(page.xref, "Resources")
            if kind == "xref":  # shared object: give this page its own copy first
                document.xref_set_key(page.xref, "Resources", document.xref_object(int(value.split()[0]), compressed=True))
            kind, value = document.xref_get_key(page.xref, "Resources/XObject")
            if kind == "xref":
                value = document.xref_object(int(value.split()[0]), compressed=True)
            elif kind != "dict":
                continue
            kept = []
            for name, xref in re.findall(r"/([^\s/<>\[\]()]+)\s+(\d+)\s+0\s+R", value):
                if document.xref_get_key(int(xref), "Subtype")[1] != "/Image" or int(xref) in used:
                    kept.append(f"/{name} {xref} 0 R")
            document.xref_set_key(page.xref, "Resources/XObject", "<<" + " ".join(kept) + ">>")
        except Exception:
            continue


# ---------------------------------------------------------------------- jobs
HISTORY_FILE = DATA_DIR / "translations.json"


class TranslationJobs:
    def __init__(self) -> None:
        self.jobs: dict[str, dict] = {}
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="pdf-translate")
        try:  # finished translations stay listed after a restart
            for job in json.loads(HISTORY_FILE.read_text(encoding="utf-8")):
                if Path(job.get("output", "")).exists():
                    job["cancel"] = False
                    self.jobs[job["id"]] = job
        except (OSError, ValueError):
            pass

    def _save_history(self) -> None:
        done = [
            {k: v for k, v in job.items() if k != "cancel"}
            for job in sorted(self.jobs.values(), key=lambda j: -j["started_at"])
            if job["status"] in ("finished", "cancelled") and Path(job["output"]).exists()
        ][:30]
        try:
            HISTORY_FILE.write_text(json.dumps(done, ensure_ascii=False, indent=1), encoding="utf-8")
        except OSError:
            pass

    def start(self, source: str, pages: str = "", fast: bool = False, bilingual: bool = False) -> dict:
        path = Path(source)
        if not path.exists() or path.suffix.lower() != ".pdf":
            raise FileNotFoundError(f"PDF not found: {source}")
        settings = settings_store.get()
        with pymupdf.open(path) as document:
            page_count = len(document)
        selected = parse_pages(pages, page_count)
        if not selected:
            raise ValueError("No valid pages selected.")
        suffix = ".fa-en.pdf" if bilingual else ".fa.pdf"
        label = "" if len(selected) == page_count else f" (p{_ranges([p + 1 for p in selected])})"
        output = OUTPUT_DIR / f"{path.stem}{label}{suffix}"
        counter = 2
        while output.exists() and any(j["output"] == str(output) for j in self.jobs.values() if j["status"] in ("queued", "running")):
            output = OUTPUT_DIR / f"{path.stem} ({counter}){suffix}"
            counter += 1
        job = {
            "id": uuid.uuid4().hex[:8],
            "source": str(path),
            "name": path.name,
            "output": str(output),
            "pages": [p + 1 for p in selected],
            "total": len(selected),
            "done": 0,
            "segments": 0,
            "ocr_pages": 0,
            "model": settings.fast_model if fast else settings.chat_model,
            "bilingual": bilingual,
            "status": "queued",
            "message": "Waiting…",
            "started_at": time.time(),
            "eta_seconds": None,
            "cancel": False,
        }
        self.jobs[job["id"]] = job
        self._executor.submit(self._run, job)
        return job

    def cancel(self, job_id: str) -> bool:
        job = self.jobs.get(job_id)
        if job and job["status"] in ("queued", "running"):
            job["cancel"] = True
            return True
        return False

    def public(self) -> list[dict]:
        return [
            {k: v for k, v in job.items() if k != "cancel"}
            for job in sorted(self.jobs.values(), key=lambda j: -j["started_at"])[:20]
        ]

    def _run(self, job: dict) -> None:
        job["status"] = "running"
        archive = pymupdf.Archive(str(FONTS_DIR))
        started = time.time()
        try:
            source = pymupdf.open(job["source"])
            target = pymupdf.open(job["source"])
            page_total = len(source)
            for index, number in enumerate(job["pages"]):
                if job["cancel"]:
                    job.update(status="cancelled", message=f"Cancelled after {index} page(s)")
                    break
                page = target[number - 1]
                job["message"] = f"Page {number}: reading"
                if needs_ocr(page):
                    job["message"] = f"Page {number}: OCR (scanned page)"
                    segments = ocr_segments(page)
                    job["ocr_pages"] += 1
                else:
                    segments = digital_segments(page)
                job["message"] = f"Page {number}: translating {len(segments)} block(s)"
                translate_segments(segments, job["model"])
                job["segments"] += render_translation(page, segments, archive)
                job["done"] = index + 1
                elapsed = time.time() - started
                job["eta_seconds"] = round(elapsed / job["done"] * (job["total"] - job["done"]))
            if job["status"] == "running" or job["done"]:
                keep = [number - 1 for number in job["pages"][: job["done"]]]
                if job["bilingual"]:
                    output = pymupdf.open()
                    for number in keep:
                        output.insert_pdf(source, from_page=number, to_page=number)
                        output.insert_pdf(target, from_page=number, to_page=number)
                else:
                    target.select(keep)
                    output = target
                catalog = output.pdf_catalog()
                for key in ("StructTreeRoot", "MarkInfo"):  # old accessibility tags point at removed pages
                    output.xref_set_key(catalog, key, "null")
                if len(output) < page_total:
                    _prune_unused_images(output)
                try:
                    output.subset_fonts()
                except Exception:
                    pass
                try:
                    output.save(job["output"], garbage=4, deflate=True)
                except Exception:  # e.g. the previous result is open in a PDF viewer
                    stem = Path(job["output"])
                    job["output"] = str(stem.with_name(f"{stem.stem.removesuffix('.fa').removesuffix('.fa-en')} "
                                                      f"{time.strftime('%H%M%S')}{''.join(stem.suffixes[-2:])}"))
                    output.save(job["output"], garbage=4, deflate=True)
                if job["status"] == "running":
                    job.update(status="finished", message=f"Translated {job['done']} page(s), {job['segments']} text blocks")
            source.close()
            target.close()
        except Exception as error:  # report instead of crashing the worker
            job.update(status="error", message=f"{type(error).__name__}: {error}"[:300])
        job["finished_at"] = time.time()
        job["seconds"] = round(time.time() - started, 1)
        self._save_history()


translations = TranslationJobs()
