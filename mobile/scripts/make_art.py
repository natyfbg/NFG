"""Writes the app's drawings from the website's: `python mobile/scripts/make_art.py`.

- src/art/body.ts: the front and back figures (men and women) from backend/bodymap_paths.py,
  each region with the muscles it stands for, so the app can colour any muscle itself.
- src/art/icons.ts: the icons listed below, from backend/templates/icons, plus the logo mark.

Run it again after changing those files or adding an icon here.
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

import bodymap  # noqa: E402
import bodymap_paths as art  # noqa: E402

OUT = ROOT / "mobile" / "src" / "art"
ICONS = """arrow-counterclockwise arrow-left-right arrow-right box-arrow-right check-lg chevron-down
chevron-left chevron-right clock-history grid grid-fill house-door house-door-fill journal-check
person-circle play-fill plus-lg dash-lg search stopwatch trophy x-lg youtube wifi-off
box-arrow-up lock trash3 circle-half calendar-week-fill egg-fried pie-chart pencil clock eye
volume-up""".split()
HEAD = "// Written by scripts/make_art.py. Don't edit by hand.\n"


def body() -> str:
    views = {
        "mf": ("front", art.FRONT),
        "mb": ("back", art.BACK),
        "ff": ("front", art.FEMALE_FRONT),
        "fb": ("back", art.FEMALE_BACK),
    }
    out = {}
    for key, (view, regions) in views.items():
        out[key] = [
            {
                "m": bodymap.REGION_MUSCLES.get((view, r["slug"]), []),
                "d": "".join(r["paths"]),
            }
            for r in regions
        ]
    data = json.dumps(out, separators=(",", ":"))
    kind = "Record<'mf' | 'mb' | 'ff' | 'fb', { m: string[]; d: string }[]>"
    return f"{HEAD}export const BODY: {kind} = {data};\n"


def icon(path: Path) -> dict:
    svg = path.read_text(encoding="utf-8")
    return {
        "v": re.search(r'viewBox="([^"]+)"', svg).group(1),
        "p": [
            {"d": d, "e": "evenodd" in tag}
            for tag, d in re.findall(r'(<path[^>]*?)\bd="([^"]+)"[^>]*>', svg)
        ],
    }


def icons() -> str:
    out = {n: icon(ROOT / "backend" / "templates" / "icons" / f"{n}.svg") for n in ICONS}
    out["mark"] = icon(ROOT / "mobile" / "assets" / "mark.svg")
    data = json.dumps(out, indent=1)
    return (
        f"{HEAD}export const ICONS = {data} as const satisfies Record<\n"
        "  string,\n  { v: string; p: readonly { d: string; e: boolean }[] }\n>;\n"
        "export type IconName = keyof typeof ICONS;\n"
    )


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "body.ts").write_text(body(), encoding="utf-8")
    (OUT / "icons.ts").write_text(icons(), encoding="utf-8")
    print(
        "body.ts", (OUT / "body.ts").stat().st_size, "icons.ts", (OUT / "icons.ts").stat().st_size
    )
