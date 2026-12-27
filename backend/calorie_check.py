"""The weekly check: do the calories still fit what the scale says?

Pure, like macros.py. The calculator's formula can be a few hundred calories off for one
person. Their weight and what they ate tell what they really burn:

    burned = eaten - 7,700 x the kilos gained (or + the kilos lost)

The line goes through every weigh-in of the last eight weeks, with what was eaten taken out,
so a change of target on the way doesn't matter. Weight is noisy and a few weeks of it say
little (Hall and Chow, 2011: more than 28 days of daily weigh-ins to know intake within 300
kcal), so the answer is mixed with the formula: the fewer and the wilder the weigh-ins, the
more the formula counts, and nothing is offered until it's clearly more than noise (SURE).
In a simulation of 300 people who burn 320 kcal more or less than the formula says, that error
is about 100 kcal after twelve weeks, with two changes in twenty. Of those the formula fits,
one in ten is asked something in that time when they weigh in daily, one in three when weekly.

What it learns is one number on the profile, `burn_adjust` (kcal a day on top of the formula),
so every goal, the projection and later weights follow. It's a suggestion with two buttons;
targets set by hand are left alone.

    profile   the macro profile, with `plan` (what the target was since when, see `noted`),
              `burn_adjust` and `check_answered`
    weights   [{"date", "weight_kg"}]
    eaten     {"2026-12-24": {"kcal": ...}}, nutrition.totals_by_date
"""

from __future__ import annotations

import datetime as dt
import math
from typing import Dict, List, Optional

import macros as mx

WINDOW = 56  # days it looks back
SETTLE = 7  # a new goal moves water first: those days don't count
MIN_SPAN, MIN_WEIGH_INS = 14, 4
FRESH = 10  # days since the last weigh-in
FORMULA_OFF = 300  # kcal: how far off the formula usually is for one person
NOISE_KG = 0.6  # a scale is never better than this
APART = 7  # weigh-ins this close say much the same (the same salty dinner)
STEP = 200  # kcal of burn at most in one check
WORTH = 100  # kcal of target: less isn't worth a change
SURE = 1.5  # times what's still unsure after mixing: a smaller gap can be noise
MOST, MOST_UNLOGGED = 0.30, 0.15  # of the formula, all checks together
REAL_DAY = 0.5  # a day logged below this share of the target was only half written down
LOGGED = 0.6  # of the days, to go by the log
AGAIN = 7  # days after an answer


def _day(iso: str) -> dt.date:
    return dt.date.fromisoformat(iso)


def monday(day: dt.date) -> dt.date:
    return day - dt.timedelta(days=day.weekday())


# -----------------------------------------------------------------------------
# What the target was, and since when
# -----------------------------------------------------------------------------
def noted(plan: Optional[List[dict]], goal: str, kcal: int, day: dt.date) -> List[dict]:
    """`plan` with today's target in it: [{"from", "goal", "kcal"}], oldest first. Trying the
    other goals and going back the same day leaves no trace, nor do the few calories a
    weigh-in moves the target."""
    today = day.isoformat()
    out = [p for p in plan or [] if p["from"] < today]
    if not out or out[-1]["goal"] != goal or abs(out[-1]["kcal"] - kcal) >= 30:
        out.append({"from": today, "goal": goal, "kcal": int(kcal)})
    return out[-30:]


def _goal_since(profile: dict, goal: str) -> Optional[dt.date]:
    since = None
    for p in reversed(profile.get("plan") or []):
        if p["goal"] != goal:
            break
        since = _day(p["from"])
    if since is None and profile.get("created_at"):
        since = profile["created_at"].date()
    return since


def _target_on(profile: dict, day: str, now: int) -> int:
    plan = profile.get("plan") or []
    kcal = plan[0]["kcal"] if plan else now
    for p in plan:
        if p["from"] <= day:
            kcal = p["kcal"]
    return kcal


# -----------------------------------------------------------------------------
# The check
# -----------------------------------------------------------------------------
def _line(points: List[tuple]) -> tuple:
    """(slope, its standard error) through [(day, kg)]."""
    n = len(points)
    mx_, my = sum(p[0] for p in points) / n, sum(p[1] for p in points) / n
    wide = sum((p[0] - mx_) ** 2 for p in points)
    slope = sum((p[0] - mx_) * (p[1] - my) for p in points) / wide
    left = sum((p[1] - my - slope * (p[0] - mx_)) ** 2 for p in points)
    noise = max(NOISE_KG, math.sqrt(left / max(1, n - 2)))
    span = points[-1][0] - points[0][0]
    apart = min(1.0, (span / APART + 1) / n)
    return slope, noise / math.sqrt(wide * apart)


def check(
    profile: dict, weights: List[dict], eaten: Dict[str, dict], today: dt.date
) -> Dict[str, object]:
    """{"state": ...} and what goes with it:
    by_hand   targets typed in for this goal: nothing to say
    waiting   {"more": weigh-ins still needed, "ready": the Monday it can be done}
    steady    {"rate", "expected": kg a week, "days", "ate": when that explains it, "why":
              what keeps the target: "fits", "unsure", "lowest" or "answered" (then "again":
              when it looks again)}
    change    the same, plus {"now", "new": targets, "adjust", "logged", "of"}
    Done once a week, on Monday, so an offer doesn't change from one day to the next."""
    target = mx.targets(profile)
    goal = target["goal"]
    if target["custom"]:
        return {"state": "by_hand"}
    until = monday(today)
    start = until - dt.timedelta(days=WINDOW)
    since = _goal_since(profile, goal)
    if since:
        start = max(start, since + dt.timedelta(days=SETTLE))
    rows = sorted((r for r in weights if r["date"] >= start.isoformat()), key=lambda r: r["date"])
    used = [r for r in rows if r["date"] < until.isoformat()]
    span = (_day(used[-1]["date"]) - _day(used[0]["date"])).days if used else 0
    fresh = used and (until - _day(used[-1]["date"])).days <= FRESH
    if len(used) < MIN_WEIGH_INS or span < MIN_SPAN or not fresh:
        first = _day(rows[0]["date"]) if rows else max(start, today)
        done = max(first + dt.timedelta(days=MIN_SPAN + 1), today + dt.timedelta(days=1))
        ready = monday(done + dt.timedelta(days=6))
        more = max(
            MIN_WEIGH_INS - len(rows), 0 if rows and rows[-1] not in used else int(not fresh)
        )
        return {"state": "waiting", "more": more, "ready": ready}

    # What was eaten each day; a day that wasn't logged counts as on target.
    days = (until - start).days
    ate, logged, so_far = 0.0, 0, {}
    for i in range(days):
        day = (start + dt.timedelta(days=i)).isoformat()
        so_far[day] = ate
        plan = _target_on(profile, day, target["kcal"])
        kcal = float((eaten.get(day) or {}).get("kcal") or 0)
        logged += kcal >= REAL_DAY * plan
        ate += kcal if kcal >= REAL_DAY * plan else plan
    at = [((_day(r["date"]) - start).days, r) for r in used]
    slope, error = _line([(x, r["weight_kg"] - so_far[r["date"]] / mx.KCAL_PER_KG) for x, r in at])
    burned, unsure = -slope * mx.KCAL_PER_KG, error * mx.KCAL_PER_KG

    weight = sum(r["weight_kg"] for r in used) / len(used)
    formula = mx.tdee(dict(profile, burn_adjust=0), weight)
    now = int(profile.get("burn_adjust") or 0)
    trust = FORMULA_OFF**2 / (FORMULA_OFF**2 + unsure**2)
    by_log = logged >= LOGGED * days
    most = (MOST if by_log else MOST_UNLOGGED) * formula
    learned = max(-most, min(most, trust * (burned - formula)))
    adjust = now + int(round(max(-STEP, min(STEP, learned - now)) / 10) * 10)
    new = mx.targets(dict(profile, burn_adjust=adjust))

    average = ate / days
    out = {
        "state": "steady",
        "rate": _line([(x, r["weight_kg"]) for x, r in at])[0] * 7,
        "expected": (average - formula - now) * 7 / mx.KCAL_PER_KG,
        "days": span,
        "goal": goal,
        "logged": logged,
        "of": days,
        "by_log": by_log,
        "ate": None,
        "why": "fits",
    }
    if by_log and abs(average - target["kcal"]) > 0.1 * target["kcal"]:
        out["ate"] = int(round(average / 10) * 10)
    lower = new["kcal"] < target["kcal"]
    thin = goal == "cut" and weight <= 18.5 * (profile["height_cm"] / 100) ** 2
    if abs(burned - formula - now) >= 150:  # shows in the numbers, but is it real?
        out["why"] = "unsure"
    if abs(learned - now) < SURE * math.sqrt(trust) * unsure:
        return out
    if learned < now and (thin or new["kcal"] <= mx.KCAL_FLOOR[profile["sex"]]):
        out["why"] = "lowest"
    if abs(new["kcal"] - target["kcal"]) < WORTH or (lower and thin):
        return out
    answered = profile.get("check_answered")
    if answered and (today - _day(answered)).days < AGAIN:
        return dict(out, why="answered", again=_day(answered) + dt.timedelta(days=AGAIN))
    return dict(out, state="change", now=target, new=new, adjust=adjust)


# -----------------------------------------------------------------------------
# In words, the same on the site and in the app
# -----------------------------------------------------------------------------
NAMES = (("protein", "Protein"), ("carbs", "Carbs"), ("fat", "Fat"))


def _date(day: dt.date) -> str:
    return day.strftime("%a, %b %d").replace(" 0", " ")


def _moved(kg_a_week: float, units: str) -> tuple:
    """(-1, "0.4 lb") for losing 0.4 lb a week; (0, "") when it's as good as nothing."""
    by = kg_a_week * (mx.kg_to_lb(1) if units == "imperial" else 1)
    if abs(by) < (0.15 if units == "imperial" else 0.07):
        return 0, ""
    size = f"{abs(by):.1f}" if units == "imperial" else f"{abs(by):.2f}"
    return (1 if by > 0 else -1), f"{size} {'lb' if units == 'imperial' else 'kg'}"


def _expected(way: int, size: str, other: int) -> str:
    if not way:
        return "it was expected to stay the same"
    if way == other:
        return f"about {size} was expected"
    return f"about {size} {'up' if way > 0 else 'down'} was expected"


def card(found: dict, units: str) -> Optional[dict]:
    """What to show when there's something to decide."""
    if found["state"] != "change":
        return None
    now, new = found["now"], found["new"]
    way, size = _moved(found["rate"], units)
    went = {0: "stayed about the same", 1: f"went up {size} a week", -1: f"went down {size} a week"}
    weeks = max(2, round(found["days"] / 7))
    text = (
        f"Over the last {weeks} weeks your weight {went[way]}; "
        f"{_expected(*_moved(found['expected'], units), way)}."
    )
    if not found["by_log"]:
        text += (
            f" You logged {found['logged']} of {found['of']} days, so this counts the rest as "
            "on target. If they weren't, keep what you have."
        )
    return {
        "title": f"Time for {new['kcal']:,} kcal a day?",
        "text": text,
        "from": now["kcal"],
        "to": new["kcal"],
        "macros": [{"key": k, "label": n, "from": now[k], "to": new[k]} for k, n in NAMES],
        "adjust": found["adjust"],
        "yes": f"Use {new['kcal']:,}",
        "no": f"Keep {now['kcal']:,}",
    }


def note(found: dict, units: str) -> str:
    """One line for the weight chart, whatever the state."""
    state = found["state"]
    if state == "by_hand":
        return ""
    if state == "change":
        return "There's a new target waiting, right under today's macros."
    if state == "waiting":
        more = found["more"]
        ready = _date(found["ready"])
        if not more:
            return f"Your calories adjust to your weight. The next check is on {ready}."
        times = "once more" if more == 1 else f"{more} more times"
        return f"Your calories can adjust to your weight: weigh in {times}, first check on {ready}."
    way, size = _moved(found["rate"], units)
    went = {0: "Steady", 1: f"Up {size} a week", -1: f"Down {size} a week"}[way]
    if found["why"] == "lowest":
        return f"{went}. Your target stays: this is as low as it should go."
    expected = _expected(*_moved(found["expected"], units), way)
    if found["why"] == "answered":
        return f"{went}; {expected}. The next look is on {_date(found['again'])}."
    if found["why"] == "unsure":
        return f"{went}; {expected}. That can still be water and salt, so your target stays."
    if found["ate"]:
        return f"{went}, which fits the {found['ate']:,} kcal a day you ate. Your target stays."
    return f"{went}, close to what was expected. Your target stays."
