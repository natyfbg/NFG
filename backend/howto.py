"""The step cards of "How to do it" and the moving picture of an exercise.

Pure functions, no Flask or Mongo, like taxonomy.py.
"""

from __future__ import annotations

import os
import re
from functools import lru_cache
from typing import List

MOVING = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "img", "body", "a")


@lru_cache(maxsize=512)
def moving(slug: str) -> str:
    """The exercise's moving picture (JSON made by tools/figures/move.py, played by
    static/js/moving.js and the app), or "" if nothing moves in it: plank, stretches."""
    if not re.fullmatch(r"[a-z0-9-]+", slug or ""):
        return ""
    try:
        with open(os.path.join(MOVING, f"{slug}.json"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def _first(items, i=0) -> str:
    items = [x for x in (items or []) if isinstance(x, str) and x.strip()]
    return items[i].strip() if len(items) > i else ""


def _avoid(mistake: str) -> str:
    if not mistake:
        return ""
    word = mistake.split(" ", 1)[0]
    if word.lower().endswith("ing"):
        return "Avoid " + mistake[0].lower() + mistake[1:]
    return "Watch for: " + mistake[0].lower() + mistake[1:]


SETUP_CHARS = 150  # setup lines share a card up to this length, two at most


def guide(w: dict) -> List[dict]:
    """The "How to do it" cards: [{title, lines, tip, pic}], the setup and then every step.
    Works on a content file or a synced DB doc. `pic` says which of Nate's three form
    photos (start, movement, finish) goes with the card, when there are any."""
    how = w.get("instructions") or w
    setup, steps = (
        [x.strip() for x in how.get(k) or [] if isinstance(x, str) and x.strip()]
        for k in ("setup", "steps")
    )
    cues = [x for x in w.get("tips") or w.get("cues") or [] if x]
    cards: List[dict] = []
    for line in setup:
        last = cards[-1]["lines"] if cards else []
        if last and len(last) < 2 and len(last[0]) + len(line) <= SETUP_CHARS:
            last.append(line)
        else:
            cards.append({"title": "Set up", "lines": [line], "tip": "", "pic": 0})
    tips = cues + [how.get("breathing") or ""]
    for i, line in enumerate(steps):
        final = i == len(steps) - 1
        tip = _avoid(_first(w.get("mistakes"))) if final else ""
        cards.append(
            {
                "title": f"Step {i + 1}" if len(steps) > 1 else "Do it",
                "lines": [line],
                "tip": tip or (tips[i] if i < len(tips) else ""),
                "pic": 2 if final else 1,
            }
        )
    return cards
