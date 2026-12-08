"""File tools, sandboxed to the workspace plus folders the user explicitly allows in Settings."""
from __future__ import annotations

import fnmatch
import os
import re
import time
import zipfile
from pathlib import Path

from ..config import WORKSPACE
from ..documents import DOCUMENT_EXTENSIONS, IMAGE_EXTENSIONS, extract_pages, read_text_file, subtitle_language
from . import ToolContext, ToolOutput, tool

SKIP = {"node_modules", ".git", "venv", ".venv", "__pycache__", "site-packages"}


def allowed_roots(ctx: ToolContext) -> list[Path]:
    roots = [WORKSPACE]
    for folder in ctx.settings.allowed_folders:
        try:
            roots.append(Path(folder).expanduser().resolve())
        except OSError:
            pass
    return roots


def resolve_path(ctx: ToolContext, path: str | None) -> Path:
    """Resolve a user/model supplied path and make sure it lies inside an allowed folder."""
    raw = (path or "").strip().strip('"').strip("'")
    candidate = Path(raw).expanduser() if raw else WORKSPACE
    if not candidate.is_absolute():
        candidate = WORKSPACE / candidate
    candidate = candidate.resolve()
    for root in allowed_roots(ctx):
        if candidate == root or root in candidate.parents:
            return candidate
    roots = ", ".join(str(r) for r in allowed_roots(ctx))
    raise PermissionError(
        f"'{candidate}' is outside the allowed folders ({roots}). "
        "The user can allow more folders in Settings → Allowed folders."
    )


ARCHIVE_SEPARATOR = "::"


def split_archive_path(path: str) -> tuple[str, str | None]:
    """'D:\\subs.zip::S10E01.srt' -> ('D:\\subs.zip', 'S10E01.srt')."""
    if ARCHIVE_SEPARATOR in path:
        archive, member = path.split(ARCHIVE_SEPARATOR, 1)
        return archive, member.strip()
    return path, None


def read_archive_member(ctx: ToolContext, path: str) -> tuple[str, bytes]:
    """Read one file from inside a .zip archive located in an allowed folder."""
    archive, member = split_archive_path(path)
    zip_path = resolve_path(ctx, archive)
    with zipfile.ZipFile(zip_path) as bundle:
        names = bundle.namelist()
        match = member if member in names else next((n for n in names if n.lower().endswith(member.lower())), None)
        if match is None:
            raise FileNotFoundError(f"'{member}' is not inside {zip_path.name}. It contains: {', '.join(names[:20])}")
        return match, bundle.read(match)


def _size(num: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if num < 1024:
            return f"{num:.0f} {unit}"
        num /= 1024
    return f"{num:.1f} TB"


@tool(
    "list_folder",
    "List files and sub-folders in a folder. Without a path it lists the workspace. Also shows which folders are accessible.",
    group="files",
    params={"path": {"type": "string", "description": "Folder path (absolute, or relative to the workspace)"}},
    icon="folder",
    label="Listing folder",
)
def list_folder(ctx: ToolContext, path: str = "") -> str:
    folder = resolve_path(ctx, path)
    if not folder.is_dir():
        return f"Not a folder: {folder}"
    entries = sorted(folder.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
    lines = []
    for entry in entries[:300]:
        if entry.is_dir():
            lines.append(f"[DIR]  {entry.name}")
        else:
            try:
                lines.append(f"       {entry.name}  ({_size(entry.stat().st_size)})")
            except OSError:
                lines.append(f"       {entry.name}")
    roots = "\n".join(f"  - {r}" for r in allowed_roots(ctx))
    extra = f"\n... and {len(entries) - 300} more" if len(entries) > 300 else ""
    return f"{folder} ({len(entries)} items):\n" + ("\n".join(lines) or "(empty)") + extra + f"\n\nAccessible folders:\n{roots}"


@tool(
    "read_file",
    "Read a file: text, code, Markdown, CSV, PDF, DOCX, PPTX or subtitles. Long files are returned in parts; "
    "use 'offset' to continue reading.",
    group="files",
    params={
        "path": {"type": "string", "description": "File path (absolute, or relative to the workspace)"},
        "offset": {"type": "integer", "description": "Character offset to start from (default 0)"},
    },
    required=["path"],
    icon="file",
    label="Reading file",
)
def read_file(ctx: ToolContext, path: str, offset: int = 0) -> str:
    if ARCHIVE_SEPARATOR in path:
        name, data = read_archive_member(ctx, path)
        text = data.decode("utf-8-sig", errors="replace")
        return f"{path} ({len(text)} characters):\n\n{text[max(0, int(offset or 0)):max(0, int(offset or 0)) + 12000]}"
    file = resolve_path(ctx, path)
    if not file.is_file():
        return f"File not found: {file}"
    suffix = file.suffix.lower()
    if suffix in IMAGE_EXTENSIONS:
        return "This is an image. Ask the user to attach it to the chat so a vision model can look at it."
    if suffix in (".pdf", ".docx", ".pptx", ".srt", ".vtt"):
        pages = extract_pages(file)
        text = "\n\n".join(f"--- Page {i} ---\n{p}" for i, p in enumerate(pages, start=1))
    elif suffix in DOCUMENT_EXTENSIONS or file.stat().st_size < 2_000_000:
        text = read_text_file(file, limit=4_000_000)
    else:
        return f"{file.name} is a binary or very large file ({_size(file.stat().st_size)}); it cannot be read as text."
    offset = max(0, int(offset or 0))
    window = 12000
    part = text[offset:offset + window]
    more = f"\n\n[... {len(text) - offset - window} more characters. Call read_file with offset={offset + window}]" if len(text) > offset + window else ""
    return f"{file} ({len(text)} characters):\n\n{part}{more}"


@tool(
    "write_file",
    "Create or overwrite a text file (notes, summaries, code, Markdown, CSV). Relative paths are saved in the "
    "workspace. Needs the user's approval.",
    group="files",
    params={
        "path": {"type": "string", "description": "File path, e.g. 'notes/os-summary.md'"},
        "content": {"type": "string", "description": "Full text content of the file"},
        "append": {"type": "boolean", "description": "Append instead of overwrite (default false)"},
    },
    required=["path", "content"],
    approval=True,
    icon="save",
    label="Writing file",
)
def write_file(ctx: ToolContext, path: str, content: str, append: bool = False) -> ToolOutput:
    file = resolve_path(ctx, path)
    file.parent.mkdir(parents=True, exist_ok=True)
    with file.open("a" if append else "w", encoding="utf-8") as handle:
        handle.write(content)
    return ToolOutput(
        f"{'Appended to' if append else 'Wrote'} {file} ({len(content)} characters).",
        display={"kind": "file", "path": str(file)},
    )


@tool(
    "find_files",
    "Find files by name pattern (glob) inside the workspace or an allowed folder, searching sub-folders and inside "
    ".zip archives (results look like 'archive.zip::file.srt' and can be passed to read_file/read_subtitles). "
    "Subtitle results show their language. Example patterns: '*.pdf', '*S10E01*.srt', '*scrum*'.",
    group="files",
    params={
        "pattern": {"type": "string", "description": "Glob pattern matched against file names (case-insensitive)"},
        "folder": {"type": "string", "description": "Folder to search (default: all accessible folders)"},
    },
    required=["pattern"],
    icon="search",
    label="Finding files",
)
def find_files(ctx: ToolContext, pattern: str, folder: str = "") -> str:
    roots = [resolve_path(ctx, folder)] if folder else allowed_roots(ctx)
    pattern = pattern.strip() or "*"
    if not any(ch in pattern for ch in "*?["):
        pattern = f"*{pattern}*"
    elif not pattern.startswith("*"):
        pattern = f"*{pattern}"  # match anywhere in the name ('S10E01*.srt' finds 'Friends.S10E01.720p.srt')
    pattern = pattern.lower()
    patterns = [pattern]
    episode = re.search(r"s(\d{1,2})e(\d{1,2})", pattern)
    if episode:  # TV naming schemes differ: S10E01 vs 10x01
        season, number = int(episode.group(1)), int(episode.group(2))
        patterns.append(pattern.replace(episode.group(0), f"{season}x{number:02d}"))

    def matches_any(name: str) -> bool:
        return any(fnmatch.fnmatch(name, candidate) for candidate in patterns)

    matches: list[str] = []
    deadline = time.time() + 8
    for root in roots:
        for current, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if d not in SKIP and not d.startswith(".")]
            for name in files:
                if matches_any(name.lower()):
                    matches.append(os.path.join(current, name))
                elif name.lower().endswith(".zip"):
                    archive = os.path.join(current, name)
                    try:
                        if os.path.getsize(archive) < 500_000_000:
                            with zipfile.ZipFile(archive) as bundle:
                                for member in bundle.namelist():
                                    if matches_any(member.lower().rsplit("/", 1)[-1]):
                                        matches.append(f"{archive}{ARCHIVE_SEPARATOR}{member}")
                    except (OSError, zipfile.BadZipFile):
                        pass
                if len(matches) >= 60:
                    break
            if len(matches) >= 60 or time.time() > deadline:
                break
    if not matches:
        return f"No files matching '{pattern}' in: " + ", ".join(str(r) for r in roots)
    lines = []
    for match in matches:
        if match.lower().endswith((".srt", ".vtt")):
            try:
                if ARCHIVE_SEPARATOR in match:
                    from ..documents import detect_language

                    _, data = read_archive_member(ctx, match)
                    language = detect_language(data[:60_000].decode("utf-8-sig", errors="replace"))
                else:
                    language = subtitle_language(Path(match))
                match += f"   [{language} subtitles]"
            except (OSError, zipfile.BadZipFile, FileNotFoundError):
                pass
        lines.append(match)
    lines.sort(key=lambda line: 0 if "[English subtitles]" in line else 1)  # originals first for language learners
    return f"{len(matches)} match(es){' (truncated)' if len(matches) >= 60 else ''}:\n" + "\n".join(lines)
