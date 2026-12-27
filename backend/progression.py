"""What to lift today, worked out from the last times an exercise was logged.

Pure, like training.py. The rule is the one lifters know as double progression: the reps climb
at one weight, and when every set is at the top of the range the weight goes up a step and
the reps start over. The size of a step follows the American College of Sports Medicine's 2 to
10 % (position stand on progression, 2009).

    past   newest first: [{"rows": [done sets], "reps": "8–10", "sets": 3, "date": date,
           "easy": bool}], what `training.past_by_slug` returns for one exercise

It only speaks up about sets with a weight and a rep range. It's a suggestion: the gray number
in the weight box, one line that says why, and whatever is typed wins.
"""

from __future__ import annotations

import datetime as dt
import math
import re
from collections import Counter
from typing import List, Optional, Sequence, Tuple

BIG_STEP = 0.12  # the next weight is more than this much heavier: earn it with extra reps
EXTRA_REPS = 2
TOO_EASY = 4  # this many reps over the top on every set: more than one step
MOST_UP, MOST_DOWN = 1.2, 0.7  # how far one new rep range may move the weight
LIGHTER = 0.9  # an easy week, or back after a break
BREAK_DAYS = 28
SAME_RANGE_DAYS = 21  # heavy day and light day: each goes by its own last time
REPS_FOR_MATH = 15  # above this the estimate from reps runs too high

# Weeks a program means to be light, by the name of their phase.
EASY_PHASES = ("deload", "easy week", "reset", "check", "keep it")

RANGE_RE = re.compile(r"(\d+)\s*(?:[-–—]|to)\s*(\d+)")


def is_easy_phase(name: str) -> bool:
    return (name or "").strip().lower().startswith(EASY_PHASES)


def rep_range(text: str) -> Optional[Tuple[int, int]]:
    """'8–10' -> (8, 10), '5' -> (5, 5), '10 each side' -> (10, 10); None for 'AMRAP', a time
    or a distance."""
    text = (text or "").replace(" each side", "").strip()
    m = RANGE_RE.fullmatch(text)
    if m:
        low, high = sorted(int(x) for x in m.groups())
    elif text.isdigit():
        low = high = int(text)
    else:
        return None
    return (low, high) if low > 0 else None


def step_for(equipment: set, weight: float, metric: bool) -> float:
    """The next weight up, in the unit they use: a plate, a pin or the next dumbbell, and more
    than one of those when the weight is so big that one is under 2 %."""
    if not metric:
        step = 5.0
    elif "kettlebell" in equipment:
        step = 4.0
    else:
        step = 2.0 if "dumbbell" in equipment else 2.5
    return step * max(1, math.floor(0.025 * weight / step + 0.5))


def _working(entry: dict) -> Optional[Tuple[float, List[int]]]:
    """The weight most of the sets were done with (kg) and the reps at it. None when the sets
    went up or down in weight, or had none: then last time's own numbers are the best guide."""
    sets = [(round(r["weight_kg"], 3), int(r["reps"])) for r in entry["rows"] if _counts(r)]
    if not sets:
        return None
    many = Counter(kg for kg, _ in sets)
    kg = max(many, key=lambda w: (many[w], w))
    if many[kg] * 2 < len(entry["rows"]) or (many[kg] == 1 and len(entry["rows"]) > 1):
        return None
    return kg, [reps for w, reps in sets if w == kg]


def _counts(row: dict) -> bool:
    return bool(row.get("weight_kg")) and bool(row.get("reps"))


def _for_reps(weight: float, reps: float, target: int) -> float:
    """The weight for `target` reps, from a set of `reps` (Epley's formula both ways)."""
    reps, target = min(reps, REPS_FOR_MATH), min(target, REPS_FOR_MATH)
    return weight * (1 + reps / 30) / (1 + target / 30)


def today(
    reps: str,
    past: Sequence[dict],
    equipment: set,
    metric: bool,
    per_kg: float,
    day: dt.date,
    easy: bool = False,
) -> Optional[dict]:
    """{"weight": number in their unit, "move": up | same | down, "why": key, "aim": reps to get
    on every set, "got": the reps it goes by, "weeks": since the last time}, or None when
    there's nothing to go by.
    `per_kg` turns kilograms into their unit."""
    goal = rep_range(reps)
    tried = [p for p in past if not p.get("easy")]
    if not goal or not tried or not _working(tried[0]):
        return None
    low, high = goal
    newest = tried[0]
    entry = next(
        (
            p
            for p in tried
            if rep_range(p["reps"]) == goal
            and _working(p)
            and (newest["date"] - p["date"]).days <= SAME_RANGE_DAYS
        ),
        newest,
    )
    kg, got = _working(entry)
    was = _tidy(kg * per_kg)
    step = step_for(equipment, was, metric)
    unit = step_for(equipment, 0, metric)

    def near(value: float) -> float:
        return max(unit, unit * math.floor(value / unit + 0.5))

    aim, why, weight = high, "again", was
    if rep_range(entry["reps"]) == goal:
        if step / was > BIG_STEP:
            aim = high + EXTRA_REPS
        if len(got) < 2 and (entry.get("sets") or 1) > 1:
            pass  # one set of three says too little
        elif min(got) >= aim:
            weight, why = unit * math.floor((was + step) / unit), "up"
            if min(got) >= high + TOO_EASY:
                more = min(_for_reps(was, min(got), high), was * MOST_UP)
                weight, why = max(weight, unit * math.floor(more / unit)), "easy_sets"
        elif max(got) < low:
            weight, why = min(was - unit, near(was * LIGHTER)), "short"
            if weight < was * 0.6:  # a light dumbbell: the one below is half of it
                weight, why = was, "again"
    else:
        value = _for_reps(was, sum(got) / len(got), high)
        value = min(max(value, was * MOST_DOWN), was * MOST_UP)
        weight = unit * math.floor(value / unit) if value > was else near(value)
        weight, why = (was, "range_same") if abs(weight - was) < unit / 2 else (weight, "range")
        weight = weight or was

    weeks = (day - newest["date"]).days // 7
    if easy:
        weight, why = min(was, near(was * LIGHTER)), "easy_week"
    elif (day - newest["date"]).days >= BREAK_DAYS:
        weight, why = min(was, near(was * LIGHTER)), "break"
    if "barbell" in equipment:  # nobody goes under the empty bar
        bar = 20.0 if metric else 45.0
        weight = max(weight, min(bar, was))
    weight = _tidy(weight)
    move = "up" if weight > was else "down" if weight < was else "same"
    return {
        "weight": weight,
        "move": move,
        "why": why,
        "aim": aim,
        "goal": goal,
        "got": got,
        "weeks": weeks,
    }


def _tidy(value: float) -> float:
    """135.0004 lb -> 135.0: what a round number looks like after its trip through kilograms."""
    return round(value * 2) / 2 if abs(value * 2 - round(value * 2)) < 0.12 else round(value, 1)


def text(plan: dict, weight: str) -> str:
    """The line under "Last time". `weight` is "140 lb"."""
    low, high = plan["goal"]
    reps = f"{low}–{high}" if low != high else f"{high}"
    why, move, aim = plan["why"], plan["move"], plan["aim"]
    if why == "up":
        return f"Go up to {weight}: you got every rep last time."
    if why == "easy_sets":
        return f"Go up to {weight}: last time was too easy."
    if why == "short":
        return f"Try {weight}: the reps fell short last time."
    if why == "range":
        return f"Try {weight} for {reps} reps."
    if why == "range_same":
        return f"{weight} again, now for {reps} reps."
    if why == "easy_week":
        return f"Easy week: {weight}, and stop well before it gets hard."
    if why == "break":
        return f"It's been {plan['weeks']} weeks. Start at {weight}."
    if aim > high:
        return f"Stay at {weight} until every set is {aim}: the next step up is a big one."
    return f"Stay at {weight} until every set is {aim}." if move == "same" else f"Try {weight}."
