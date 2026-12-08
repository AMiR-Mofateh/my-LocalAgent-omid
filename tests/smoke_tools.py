"""Smoke test for the agent tools — no Ollama or personal files needed.

Run:  python tests/smoke_tools.py
"""
import asyncio
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from local_agent.config import settings_store  # noqa: E402
from local_agent.jalali import gregorian_to_jalali, jalali_to_gregorian  # noqa: E402
from local_agent.pdf_translate import _ranges, parse_pages, should_translate  # noqa: E402
from local_agent.tools import ToolContext, execute  # noqa: E402

SRT = """1
00:00:01,000 --> 00:00:03,000
Hey, how you doin'?

2
00:00:04,000 --> 00:00:06,500
We were on a break!
"""


async def main() -> None:
    assert gregorian_to_jalali(2026, 12, 8) == (1405, 9, 17)
    assert jalali_to_gregorian(1405, 1, 1) == (2026, 3, 21)
    assert jalali_to_gregorian(1403, 12, 30) == (2025, 3, 20)
    assert parse_pages("1-3, 7", 10) == [0, 1, 2, 6] and _ranges([1, 2, 3, 7]) == "1-3,7"
    assert should_translate("The SDLC Process") and not should_translate("3 of 41")

    with tempfile.TemporaryDirectory() as folder:
        settings = settings_store.get()
        settings.allowed_folders = [folder]
        context = ToolContext(settings=settings)
        episode = Path(folder) / "Show.S01E01.en.srt"
        episode.write_text(SRT, encoding="utf-8")
        with zipfile.ZipFile(Path(folder) / "subs.zip", "w") as bundle:
            bundle.writestr("Show - 1x02 - Pilot.srt", SRT)

        checks = {
            "calculate": ({"expression": "(3.5*12)^2 / sqrt(7) + comb(10, 3)"}, "786.72"),
            "convert_date": ({"date": "1405/10/01"}, "2026-12-22"),
            "find_files": ({"pattern": "S01E02", "folder": folder}, "subs.zip::"),
            "read_subtitles": ({"path": str(episode)}, "We were on a break!"),
        }
        for name, (args, expected) in checks.items():
            output = await execute(name, args, context)
            assert expected in output.content, f"{name}: {output.content[:200]}"
            print(f"ok  {name}")
        blocked = await execute("read_file", {"path": "C:/Windows/win.ini"}, context)
        assert "outside the allowed folders" in blocked.content
        print("ok  sandbox blocks paths outside allowed folders")
    print("all tool checks passed")


asyncio.run(main())
