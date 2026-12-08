"""Language-learning tools: read subtitle files (SRT/VTT) by time range or phrase, optionally bilingual."""
from __future__ import annotations

import bisect
import re

from ..documents import detect_language, format_timestamp, parse_subtitles, read_text_file, subtitle_language
from . import ToolContext, tool
from .files import ARCHIVE_SEPARATOR, read_archive_member, resolve_path


def _seconds(value: str | None) -> float | None:
    if not value:
        return None
    parts = [float(p) for p in re.findall(r"\d+(?:\.\d+)?", value)]
    if not parts:
        return None
    while len(parts) < 3:
        parts.insert(0, 0.0)
    hours, minutes, seconds = parts[-3:]
    return hours * 3600 + minutes * 60 + seconds


def _sync_mapping(entries: list[dict], translations: list[dict]) -> tuple[float, float]:
    """Find (ratio, offset) so that translation_time ≈ ratio * time + offset.

    Subtitle releases differ by a constant shift and often by frame rate (23.976 vs 25 fps), so a few common
    speed ratios are tried with shifts of ±12 s; the mapping that aligns the most lines wins.
    """
    middles = sorted((t["start"] + t["end"]) / 2 for t in translations)
    step = max(1, len(entries) // 200)
    sample = [(e["start"] + e["end"]) / 2 for e in entries[::step]]
    best = (1.0, 0.0, -1)
    for ratio in (1.0, 23.976 / 25, 25 / 23.976, 24 / 25, 25 / 24):
        for shift in range(-120, 121):
            offset = shift / 10
            hits = 0
            for middle in sample:
                target = middle * ratio + offset
                index = bisect.bisect_left(middles, target)
                nearest = min((abs(middles[i] - target) for i in (index - 1, index) if 0 <= i < len(middles)), default=9)
                hits += nearest < 0.5
            if hits > best[2]:
                best = (ratio, offset, hits)
    return best[0], best[1]


EPISODE = re.compile(r"(?i)s(\d{1,2})\s*e(\d{1,2})|(?<!\d)(\d{1,2})x(\d{2})(?!\d)")


def _episode_code(name: str) -> tuple[int, int] | None:
    match = EPISODE.search(name)
    if not match:
        return None
    season, episode = (match.group(1), match.group(2)) if match.group(1) else (match.group(3), match.group(4))
    return int(season), int(episode)


def _english_counterpart(ctx: ToolContext, name: str) -> str | None:
    """Find an English subtitle for the same episode anywhere in the allowed folders (zip archives included)."""
    code = _episode_code(name)
    if not code:
        return None
    from .files import find_files

    listing = find_files(ctx, f"*S{code[0]:02d}E{code[1]:02d}*")
    for line in listing.splitlines():
        if "[English subtitles]" in line:
            return line.split("   [")[0]
    return None


def _load(ctx: ToolContext, path: str) -> tuple[str, list[dict], object]:
    """Return (display name, entries, folder or None) for a subtitle file or a zip member."""
    if ARCHIVE_SEPARATOR in path:
        name, data = read_archive_member(ctx, path)
        text = data.decode("utf-8-sig", errors="replace")
        if text.count("\ufffd") > 20:
            text = data.decode("cp1256", errors="replace")
        return name.rsplit("/", 1)[-1], parse_subtitles(text), None
    file = resolve_path(ctx, path)
    return file.name, parse_subtitles(read_text_file(file)), file


@tool(
    "read_subtitles",
    "Read dialogue from a subtitle file (.srt/.vtt), e.g. an episode of Friends, to explain phrases, idioms, "
    "slang and grammar, or to make vocabulary flashcards. Filter by time range and/or a phrase. If a second "
    "subtitle file in another language is given, lines are paired by timestamp (bilingual view).",
    group="english",
    params={
        "path": {"type": "string", "description": "Path of the .srt/.vtt file (use find_files to locate it)"},
        "start": {"type": "string", "description": "Optional start time, e.g. '00:05:00' or '5:00'"},
        "end": {"type": "string", "description": "Optional end time, e.g. '00:10:00'"},
        "search": {"type": "string", "description": "Optional phrase to find (shows matching lines with context)"},
        "translation_path": {"type": "string", "description": "Optional second subtitle file (e.g. Persian) to pair with"},
    },
    required=["path"],
    icon="subtitles",
    label="Reading subtitles",
)
def read_subtitles(ctx: ToolContext, path: str, start: str = "", end: str = "", search: str = "", translation_path: str = "") -> str:
    display_name, entries, file = _load(ctx, path)
    if not entries:
        return f"No subtitle lines found in {display_name}."
    begin, finish = _seconds(start), _seconds(end)
    selected = [
        index for index, entry in enumerate(entries)
        if (begin is None or entry["end"] >= begin) and (finish is None or entry["start"] <= finish)
    ]
    if search:
        needle = search.lower()
        hits = [i for i in selected if needle in entries[i]["text"].lower()]
        if not hits:
            return f"'{search}' not found in {display_name} (in the selected range)."
        around = sorted({j for i in hits for j in range(max(0, i - 2), min(len(entries), i + 3))})
        selected = around
    max_lines = 120
    truncated = len(selected) > max_lines
    selected = selected[:max_lines]

    translations: list[dict] = []
    if translation_path:
        translations = _load(ctx, translation_path)[1]

    ratio, offset = _sync_mapping(entries, translations) if translations else (1.0, 0.0)
    middles = [(t["start"] + t["end"]) / 2 for t in translations]

    def translation_for(entry: dict) -> str:
        middle = (entry["start"] + entry["end"]) / 2 * ratio + offset
        index = bisect.bisect_left(middles, middle)
        candidates = [i for i in (index - 1, index) if 0 <= i < len(middles)]
        if not candidates:
            return ""
        best = min(candidates, key=lambda i: abs(middles[i] - middle))
        return translations[best]["text"] if abs(middles[best] - middle) < 1.5 else ""

    lines = []
    for index in selected:
        entry = entries[index]
        line = f"[{format_timestamp(entry['start'])}] {entry['text']}"
        if translations:
            paired = translation_for(entry)
            if paired:
                line += f"\n           ↳ {paired}"
        lines.append(line)
    language = detect_language(" ".join(entry["text"] for entry in entries[5:120]))
    header = (
        f"{display_name}: {len(entries)} lines, {language}, duration {format_timestamp(entries[-1]['end'])}. "
        f"Showing {len(lines)} line(s){' (truncated, narrow the time range)' if truncated else ''}:"
    )
    if language == "Persian" and not translation_path:
        english = []
        if file is not None:
            for sibling in sorted(file.parent.glob("*.srt")):
                if sibling != file and subtitle_language(sibling) == "English":
                    english.append(str(sibling))
        counterpart = english[0] if english else _english_counterpart(ctx, display_name if file is None else file.name)
        if counterpart:
            header = (
                "NOTE: this file is a PERSIAN translation. The original English subtitles of the same episode are here: "
                f"{counterpart}\nCall read_subtitles with that path (and pass this Persian file as translation_path "
                "for a bilingual view) before teaching any English lines.\n" + header
            )
        else:
            header = (
                "IMPORTANT: this file is only a PERSIAN translation and no English subtitle file was found next to it. "
                "The original English lines are NOT available — do NOT invent or reconstruct English dialogue. Tell the "
                "user, offer to work from the Persian lines, or suggest adding English .srt files (find_files also "
                "searches inside .zip archives).\n" + header
            )
    return header + "\n" + "\n".join(lines)
