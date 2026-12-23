"""Small body drawings for the session and muscle-group cards: `static/img/body/<key>.svg`.

A plain gray figure with only the muscles that card trains in colour, cropped to the part
of the body that matters. The gray is see-through, so one file works on light and dark.
Men for upper-body cards, women for lower-body ones (Nate, 2026-11-16), like the muscle
cards. `python bodyglyphs.py` writes them again after a colour change in taxonomy.py.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Tuple

import bodymap
import bodymap_paths as art
import taxonomy as tx

OUT = Path(__file__).resolve().parent / "static" / "img" / "body"
BASE = "#8d8c84"
ART = {
    ("m", "front"): art.FRONT,
    ("m", "back"): art.BACK,
    ("f", "front"): art.FEMALE_FRONT,
    ("f", "back"): art.FEMALE_BACK,
}
# (figure, view, crop): the crop is x, y, width, height in the art's own units.
UPPER_F = ("m", "front", (112, 262, 500, 500))
UPPER_B = ("m", "back", (836, 262, 500, 500))
LEGS_F = ("f", "front", (143, 660, 360, 360))
LEGS_B = ("f", "back", (961, 650, 360, 360))
CALF_B = ("f", "back", (961, 900, 360, 360))
FULL_F = ("m", "front", (-38, 110, 800, 800))

# key -> (view, main groups, supporting groups)
CARDS: Dict[str, Tuple[tuple, List[str], List[str]]] = {
    "push": (UPPER_F, ["chest", "shoulders"], ["triceps"]),
    "pull": (UPPER_B, ["back"], ["shoulders", "triceps"]),
    "lower": (LEGS_F, ["quads"], ["calves"]),
    "arms": (UPPER_F, ["biceps", "triceps", "forearms"], []),
    "core": (UPPER_F, ["core"], []),
    "stretch": (FULL_F, [], []),
    "full-body": (FULL_F, ["chest", "shoulders", "core", "quads", "biceps"], ["calves"]),
    "g-chest": (UPPER_F, ["chest"], []),
    "g-back": (UPPER_B, ["back"], []),
    "g-shoulders": (UPPER_F, ["shoulders"], []),
    "g-biceps": (UPPER_F, ["biceps"], []),
    "g-triceps": (UPPER_B, ["triceps"], []),
    "g-forearms": (UPPER_F, ["forearms"], []),
    "g-core": (UPPER_F, ["core"], []),
    "g-glutes": (LEGS_B, ["glutes"], []),
    "g-quads": (LEGS_F, ["quads"], []),
    "g-hamstrings": (LEGS_B, ["hamstrings"], []),
    "g-calves": (CALF_B, ["calves"], []),
    "g-full_body": (FULL_F, ["chest", "shoulders", "core", "quads", "biceps", "forearms"], []),
}


def color_of(key: str) -> str:
    if key == "g-full_body":  # its own colour is ink: invisible on dark
        return color_of("full-body")
    if key.startswith("g-"):
        return tx.MUSCLE_GROUPS[key[2:]]["color"]
    return next(s["color"] for s in tx.SESSION_SPLITS if s["key"] == key)


def render(key: str) -> str:
    (who, view, (x, y, w, h)), main, support = CARDS[key]
    color = color_of(key)
    base, lit, dim = [], [], []
    for region in ART[(who, view)]:
        group = bodymap.region_group(view, region["slug"])
        where = lit if group in main else dim if group in support else base
        where += region["paths"]
    parts = [f'<path fill="{BASE}" fill-opacity=".3" d="{"".join(base)}"/>']
    if key == "stretch":
        parts = [f'<path fill="{color}" fill-opacity=".8" d="{"".join(base)}"/>']
    if dim:
        parts.append(f'<path fill="{color}" fill-opacity=".45" d="{"".join(dim)}"/>')
    if lit:
        parts.append(f'<path fill="{color}" d="{"".join(lit)}"/>')
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x} {y} {w} {h}">'
        + "".join(parts)
        + "</svg>\n"
    )


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for key in CARDS:
        (OUT / f"{key}.svg").write_text(render(key), encoding="utf-8")
    print(f"{len(CARDS)} body drawings in {OUT}")


if __name__ == "__main__":
    main()
