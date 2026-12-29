"""Writes the page of sources for the phone: `python mobile/scripts/make_sources.py`.

src/art/sources.ts from backend/sources.py, so the app and the website say the same, also with
no signal. A test (backend/tests/test_sources.py) says when it has to run again.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "mobile" / "src" / "art" / "sources.ts"
sys.path.insert(0, str(ROOT / "backend"))

HEAD = """// Written by scripts/make_sources.py. Don't edit by hand.
export type Source = { title: string; text: string; links: { name: string; url: string }[] };

"""


def text() -> str:
    import sources

    def put(value):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("'", "’")

    return (
        HEAD
        + f"export const TITLE = {put(sources.TITLE)};\n"
        + f"export const LEAD = {put(sources.LEAD)};\n"
        + f"export const CARE_TITLE = {put(sources.CARE_TITLE)};\n"
        + f"export const CARE = {put(sources.CARE)};\n"
        + "export const SOURCES: { title: string; items: Source[] }[] = "
        + put(sources.sections())
        + ";\n"
    )


if __name__ == "__main__":
    OUT.write_text(text(), encoding="utf-8")
    print(f"Wrote {OUT.relative_to(ROOT)}")
