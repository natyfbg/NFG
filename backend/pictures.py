"""The picture of someone doing an exercise. Two sets, both made by tools/figures, both kept:

- "sketch": colored pencil on the body's own shapes, `static/img/body/s/<slug>.webp` for a card
  and `s/big/<slug>.webp` for the exercise's page.
- "flat": the gray figures from before, `static/img/body/m/<slug>.svg` for both.

`EXERCISE_PICTURES=flat` in the environment goes back to the flat ones on the website and in the
app at once (the app shows whatever address the server sends). An exercise that has no sketch
shows its flat picture either way."""

import os
from typing import Callable, Tuple

SKETCH, FLAT = "sketch", "flat"


def style() -> str:
    return FLAT if os.environ.get("EXERCISE_PICTURES", "").strip().lower() == FLAT else SKETCH


def _names(slug: str, big: bool) -> Tuple[str, ...]:
    flat = f"m/{slug}.svg"
    if style() == FLAT:
        return (flat,)
    return (f"s/big/{slug}.webp" if big else f"s/{slug}.webp", flat)


def still(slug: str, exists: Callable[[str], object], big: bool = False) -> str:
    """The file in static/img/body, or "" if nobody drew this exercise."""
    return next((n for n in _names(slug, big) if exists(n)), "") if slug else ""


def is_sketch(name: str) -> bool:
    return name.startswith("s/")
