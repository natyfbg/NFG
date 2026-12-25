"""Writes the everyday foods for the phone: `python mobile/scripts/make_foods.py`.

src/art/foods.ts from backend/food_basics.py, so "egg" shows up while someone types, also with
no signal. A test (backend/tests/test_foods.py) says when it has to run again.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "mobile" / "src" / "art" / "foods.ts"
sys.path.insert(0, str(ROOT / "backend"))

HEAD = """// Written by scripts/make_foods.py. Don't edit by hand.
/** USDA's number, name, other words for it, [kcal, protein, carbs, fat] in 100 g, and what
    people measure it in: [label, grams]. The likelier food first. */
export const BASICS: [
  number,
  string,
  string,
  [number, number, number, number],
  [string, number][],
][] = """


def short(n: float):
    return int(n) if n == int(n) else n


def text() -> str:
    from food_basics import BASICS

    rows = [
        [fdc, name, also, [short(n) for n in per], [[label, short(g)] for label, g in portions]]
        for fdc, name, also, per, portions in BASICS
    ]
    return HEAD + json.dumps(rows, separators=(",", ":"), ensure_ascii=False) + ";\n"


if __name__ == "__main__":
    OUT.write_text(text(), encoding="utf-8", newline="\n")
    print(OUT.relative_to(ROOT), f"{OUT.stat().st_size / 1024:.0f} KB")
