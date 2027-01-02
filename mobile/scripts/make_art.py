"""Writes the app's drawings from the website's: `python mobile/scripts/make_art.py`.

- src/art/body.ts: the front and back figures (men and women) from backend/bodymap_paths.py,
  each region with the muscles it stands for, so the app can colour any muscle itself.
- src/art/mixer.ts: the muscle groups (backend/taxonomy.py) and, for the Muscle Mixer, a
  simple outline of each muscle on the man's front and back, to tell what a tap landed on.
- src/art/library.ts: the equipment and level cards of the Exercises tab (backend/taxonomy.py)
  and the goals to pick from (backend/onboarding.py).
- src/art/moves.ts: someone moving, for the Cardio and Mobility cards (they have no muscles).
- src/art/icons.ts: the icons listed below, from backend/templates/icons, plus the logo mark.

Run it again after changing those files or adding an icon here (needs: pip install svgelements).
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

import bodyglyphs  # noqa: E402
import bodymap  # noqa: E402
import bodymap_paths as art  # noqa: E402
import onboarding  # noqa: E402
import taxonomy as tx  # noqa: E402
from svgelements import Path as SvgPath  # noqa: E402

OUT = ROOT / "mobile" / "src" / "art"
ICONS = """arrow-counterclockwise arrow-left-right arrow-right box-arrow-right check-lg chevron-down
chevron-left chevron-right chevron-up clock-history grid grid-fill house-door house-door-fill journal-check
person-circle play-fill question-lg plus-lg dash-lg search stopwatch trophy x-lg youtube wifi-off
box-arrow-up lock trash3 circle-half calendar-week-fill egg-fried pie-chart pencil clock eye
volume-up pause-fill lightbulb calendar-week heart heart-fill sliders upc-scan
list shuffle apple info-circle chat-heart gear box-arrow-in-right person-plus star-fill people""".split()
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


def outline(d: str) -> list:
    """The shapes of a path as flat lists of points, a dozen or so each."""
    shapes = []
    for part in SvgPath(d).as_subpaths():
        part = SvgPath(part)
        length = part.length(error=0.01)
        if length < 12:
            continue
        n = max(6, min(16, round(length / 14)))
        points = [part.point(i / n, error=0.01) for i in range(n)]
        shapes.append([round(v) for p in points for v in (p.x, p.y)])
    return shapes


def mixer() -> str:
    groups = [
        {
            "key": key,
            "label": group["label"],
            # Full Body's own colour is ink, which a drawing on the dark theme can't use.
            "color": bodyglyphs.color_of(f"g-{key}"),
            "muscles": group["muscles"],
            "onBody": key not in bodymap.NON_BODY_GROUPS,
        }
        for key, group in tx.MUSCLE_GROUPS.items()
    ]
    taps = {
        name: [
            {"i": i, "g": r["group"], "p": [s for d in r["paths"] for s in outline(d)]}
            for i, r in enumerate(bodymap.body_regions(view))
            if r["group"]
        ]
        for name, view in (("mf", "front"), ("mb", "back"))
    }
    dump = {"separators": (",", ":"), "ensure_ascii": False}
    return (
        f"{HEAD}export type MuscleGroup = "
        "{ key: string; label: string; color: string; muscles: string[]; onBody: boolean };\n"
        f"export const GROUPS: MuscleGroup[] = {json.dumps(groups, **dump)};\n"
        "/** i: the region's place in BODY, g: its group, p: its shapes as x, y, x, y... */\n"
        "export const TAPS: Record<'mf' | 'mb', { i: number; g: string; p: number[][] }[]> = "
        f"{json.dumps(taps, **dump)};\n"
    )


def library() -> str:
    keys = ["bodyweight", *tx.EQUIPMENT_TILES]
    color = {k: tx.EQUIPMENT[k]["color"] for k in tx.EQUIPMENT_TILES}
    color["bodyweight"] = tx.BODYWEIGHT_COLOR
    equipment = [{"key": k, "where": tx.equipment_where(k), "color": color[k]} for k in keys]
    levels = [{k: lvl[k] for k in ("label", "blurb")} for lvl in tx.LEVELS.values()]
    goals = [[key, goal["label"]] for key, goal in onboarding.GOALS.items()]
    macros = {key: goal["macros"] for key, goal in onboarding.GOALS.items()}
    return (
        f"{HEAD}export const EQUIPMENT: {{ key: string; where: string; color: string }}[] = "
        f"{json.dumps(equipment)};\n"
        "/** Easiest first. */\n"
        f"export const LEVEL_CARDS: {{ label: string; blurb: string }}[] = {json.dumps(levels)};\n"
        f"export const GOALS: [string, string][] = {json.dumps(goals)};\n"
        "/** What each goal means for calories. */\n"
        f"export const GOAL_MACROS: Record<string, string> = {json.dumps(macros)};\n"
    )


def moves() -> str:
    """The website's Cardio and Mobility drawings (tools/figures)."""
    data = {}
    for key in ("cardio", "mobility"):
        file = ROOT / "backend" / "static" / "img" / "body" / f"g-{key}.svg"
        svg = file.read_text(encoding="utf-8")
        color = tx.MUSCLE_GROUPS[key]["color"].lower()
        paths = re.findall(r'<path fill="([^"]+)"(?: fill-opacity="([^"]+)")? d="([^"]+)"', svg)
        data[key] = {
            "box": re.search(r'viewBox="([^"]+)"', svg).group(1),
            "paths": [
                {"d": d, "o": float(o or 1), **({} if fill.lower() == color else {"fill": fill})}
                for fill, o, d in paths
            ],
        }
    return (
        f"{HEAD}import type {{ Drawing }} from '@/lib/types';\n\n"
        "export const MOVES: Record<string, Drawing> = "
        f"{json.dumps(data, separators=(',', ':'))};\n"
    )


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
    for name, text in (
        ("body", body()),
        ("mixer", mixer()),
        ("library", library()),
        ("moves", moves()),
        ("icons", icons()),
    ):
        (OUT / f"{name}.ts").write_text(text, encoding="utf-8")
        print(f"{name}.ts", len(text))
