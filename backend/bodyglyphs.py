"""Small body drawings: `static/img/body/<key>.svg` for the session and muscle-group cards,
`static/img/body/x/<key>.svg` for the picture beside an exercise's name (`m/` for the
bigger cards: the movement itself, from formfigures.py).

A plain gray figure with only the muscles that matter in colour, cropped to that part of
the body. The gray is see-through, so one file works on light and dark. Men for upper-body
work, women for lower-body (Nate, 2026-11-16), like the muscle map. Exercises that train
the same muscles share a file. `python bodyglyphs.py` writes them again after a new
exercise or a colour change in taxonomy.py (a test says so when one is missing).
"""

from __future__ import annotations

import hashlib
from functools import lru_cache
from pathlib import Path
from typing import Dict, Iterable, List, Sequence, Tuple

import bodymap
import bodymap_paths as art
import formfigures
import musclecard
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
CALF_F = ("f", "front", (143, 960, 360, 360))
WHOLE = {
    ("m", "front"): FULL_F[2],
    ("m", "back"): (686, 110, 800, 800),
    ("f", "front"): (-78, 60, 800, 800),
    ("f", "back"): (742, 60, 800, 800),
}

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


# These aren't about one muscle: someone doing it instead (formfigures.F).
MOVES = {"g-cardio": "run", "g-mobility": "lunge_stretch"}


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
    if key == "stretch":
        base, lit = [], base
    return _svg((x, y, w, h), color, base, dim, lit)


def _svg(crop: tuple, color: str, base: List[str], dim: List[str], lit: List[str]) -> str:
    parts = []
    if base:
        parts.append(f'<path fill="{BASE}" fill-opacity=".36" d="{"".join(base)}"/>')
    if dim:
        parts.append(f'<path fill="{color}" fill-opacity=".45" d="{"".join(dim)}"/>')
    if lit:
        parts.append(f'<path fill="{color}" d="{"".join(lit)}"/>')
    box = " ".join(str(v) for v in crop)
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{box}">' + "".join(parts) + "</svg>\n"


# -----------------------------------------------------------------------------
# One per set of muscles, for exercises
# -----------------------------------------------------------------------------
def _look(primary: Sequence[str], secondary: Sequence[str]) -> Tuple[str, str, tuple]:
    """The figure, side and crop that show these muscles best (the app's figure.ts)."""
    who = "f" if musclecard.figure_for(primary or secondary) == "female" else "m"

    def seen(view: str) -> int:
        there = {m for r in ART[(who, view)] for m in musclecard.region_muscles(view, r["slug"])}
        return sum(10 for m in primary if m in there) + sum(1 for m in secondary if m in there)

    view = "back" if seen("back") > seen("front") else "front"
    if not primary or len(primary) > 4:
        return who, view, WHOLE[(who, view)]
    if who == "f":
        calves = set(primary) == {"calves"}
        front, back = (CALF_F, CALF_B) if calves else (LEGS_F, LEGS_B)
    elif any(m in musclecard.LOWER_BODY for m in primary):
        return who, view, WHOLE[(who, view)]
    else:
        front, back = UPPER_F, UPPER_B
    return who, view, (back if view == "back" else front)[2]


@lru_cache(maxsize=1024)
def exercise_key(primary: Tuple[str, ...], secondary: Tuple[str, ...], color: str) -> str:
    who, view, crop = _look(primary, secondary)
    main, support = set(primary), set(secondary)
    roles = [
        f"{r['slug']}:{role[0]}"
        for r in ART[(who, view)]
        for role in [musclecard.region_role(view, r["slug"], main, support)]
        if role in ("primary", "secondary")
    ]
    text = "|".join([who, view, str(crop), color, *roles])
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


def exercise_svg(primary: Tuple[str, ...], secondary: Tuple[str, ...], color: str) -> str:
    who, view, crop = _look(primary, secondary)
    paths: Dict[str, List[str]] = {"primary": [], "secondary": [], "base": []}
    for region in ART[(who, view)]:
        role = musclecard.region_role(view, region["slug"], set(primary), set(secondary))
        paths[role if role in paths else "base"] += region["paths"]
    return _svg(crop, color, paths["base"], paths["secondary"], paths["primary"])


def exercise_args(doc: dict) -> Tuple[Tuple[str, ...], Tuple[str, ...], str]:
    """What an exercise's picture depends on, from a synced document."""
    muscles = doc.get("muscles") or {}
    group = (doc.get("primary_groups") or [""])[0]
    color = color_of(f"g-{group}") if group in tx.MUSCLE_GROUPS else color_of("full-body")
    primary, secondary = (tuple(muscles.get(k) or ()) for k in ("primary", "secondary"))
    return primary, tuple(m for m in secondary if m not in primary), color


def write_exercises(docs: Iterable[dict]) -> int:
    """The exercises' pictures, one per set of muscles (x/) and one per movement (m/), and
    none that no exercise uses."""
    wanted: Dict[Path, str] = {}
    for doc in docs:
        args = exercise_args(doc)
        muscles = OUT / "x" / f"{exercise_key(*args)}.svg"
        if muscles not in wanted:
            wanted[muscles] = exercise_svg(*args)
        move = OUT / "m" / formfigures.still_name(doc, args[2])
        if move not in wanted:
            wanted[move] = formfigures.still_svg(doc, args[2])
    for folder in ("x", "m"):
        (OUT / folder).mkdir(parents=True, exist_ok=True)
        for old in (OUT / folder).glob("*.svg"):
            if old not in wanted:
                old.unlink()
    for path, svg in wanted.items():
        path.write_text(svg, encoding="utf-8")
    return len(wanted)


def main() -> None:
    import content_sync  # it imports this module's neighbours; only needed to write files

    OUT.mkdir(parents=True, exist_ok=True)
    for key in CARDS:
        (OUT / f"{key}.svg").write_text(render(key), encoding="utf-8")
    for key, move in MOVES.items():
        svg = formfigures.still_svg({"form_pose": move}, color_of(key))
        (OUT / f"{key}.svg").write_text(svg, encoding="utf-8")
    docs = [content_sync.build_doc(ex) for ex in content_sync.load_exercises()[0]]
    print(
        f"{len(CARDS) + len(MOVES)} card drawings and {write_exercises(docs)} exercise pictures in {OUT}"
    )


if __name__ == "__main__":
    main()
