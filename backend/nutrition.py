"""Recipes, the macros calculator, the daily tracker and its charts.

Routes live here (not in app.py) and are registered with plain endpoint names
(`recipes`, `recipe_detail`, `macros`, ...), so `url_for("recipes")` keeps working.
Maths is in `macros.py`, recipe content in `recipes_content.py`.

Per-viewer data (keyed like program progress: `user:<id>` or the guest cookie, moved to
the account on sign-in by `migrate_guest`):
  macro_profiles  one per viewer: sex, age, height, weight, activity, goal, units, tape,
                  targets set by hand, and for the weekly check (calorie_check.py) `plan`,
                  `burn_adjust` and `check_answered`
  food_log        one per entry: date (the viewer's local day), name, kcal, P/C/F
  weight_log      one per viewer per day: weight_kg
A "day" is the viewer's own date: the browser sends it (hidden `date` field, `nfg_tzo`
cookie), so the tracker resets at their midnight with no server job.
"""

from __future__ import annotations

import datetime as dt
import logging
import math
import re
from typing import Callable, Dict, List, Optional

import calorie_check
import foods
import macros as mx
import onboarding
import recipes_content as rc
from bson import ObjectId
from bson.errors import InvalidId
from flask import abort, flash, jsonify, redirect, render_template, request, url_for

log = logging.getLogger(__name__)

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
HORIZONS = (12, 26, 52)
FILTER_TAGS = ("quick", "meal-prep", "vegetarian", "no-cook")

try:
    RECIPES, FOODS = rc.load_recipes()
except rc.RecipeError as e:  # a broken file never takes the site down; `check` reports it
    log.error("Recipe content has problems:\n%s", e)
    RECIPES, FOODS = [], {}
RECIPES = [r for r in RECIPES if r["status"] == "published"]
MEAL_ORDER = list(rc.MEALS)
RECIPES.sort(key=lambda r: (MEAL_ORDER.index(r["meal"]), -r["macros"]["protein"]))
BY_SLUG = {r["slug"]: r for r in RECIPES}


def search(q: str, limit: int = 10) -> List[dict]:
    if not (q or "").split():
        return []
    return [r for r in RECIPES if rc.matches(r, q)][:limit]


def calories_left(summary: Optional[dict]) -> Optional[int]:
    """What's left of today's calories, when at least one recipe fits in it."""
    if not summary or not RECIPES:
        return None
    left = int(round(summary["targets"]["kcal"] - summary["totals"]["kcal"]))
    return left if left >= min(r["macros"]["kcal"] for r in RECIPES) else None


def migrate_guest(db, guest: str, member: str) -> None:
    """Guest → member on sign-in: the member's own profile wins; entries and weigh-ins
    move over (a weigh-in the member already has for that day wins)."""
    if not guest or guest == member:
        return
    if db.macro_profiles.find_one({"viewer_id": member}) is None:
        db.macro_profiles.update_many({"viewer_id": guest}, {"$set": {"viewer_id": member}})
    db.macro_profiles.delete_many({"viewer_id": guest})
    db.food_log.update_many({"viewer_id": guest}, {"$set": {"viewer_id": member}})
    for row in list(db.weight_log.find({"viewer_id": guest})):
        db.weight_log.update_one(
            {"viewer_id": member, "date": row.get("date")},
            {
                "$setOnInsert": {
                    "weight_kg": row.get("weight_kg"),
                    "created_at": row.get("created_at"),
                }
            },
            upsert=True,
        )
    db.weight_log.delete_many({"viewer_id": guest})


def local_today(given: Optional[str] = None) -> dt.date:
    """The viewer's local date: an explicit `date` (from the page's script, or `given` by
    the app's API) within a day of UTC, else the `nfg_tzo` offset cookie, else UTC."""
    utc_now = dt.datetime.utcnow()
    raw = (given if given is not None else request.values.get("date") or "").strip()
    if DATE_RE.match(raw):
        try:
            day = dt.date.fromisoformat(raw)
            if abs((day - utc_now.date()).days) <= 1:
                return day
        except ValueError:
            pass
    try:
        offset = int(request.cookies.get("nfg_tzo", ""))
    except ValueError:
        offset = None
    if offset is not None and -900 <= offset <= 900:
        return (utc_now - dt.timedelta(minutes=offset)).date()
    return utc_now.date()


LATE_DAYS = 30


def logged_day(given: str) -> dt.date:
    """The day something from the app belongs to: a phone without signal sends it later, so
    any day of the last month counts; else today."""
    try:
        day = dt.date.fromisoformat((given or "").strip())
    except ValueError:
        return local_today(given)
    ago = (dt.datetime.utcnow().date() - day).days
    return day if -1 <= ago <= LATE_DAYS else local_today(given)


NO_RECIPE = "recipe"
BAD_NUMBERS = "Add calories or at least one macro (numbers only)."


def food_entry(values) -> tuple:
    """One food log line, from a recipe (`recipe` + `servings`) or typed numbers (`name`,
    kcal, protein, carbs, fat): (entry, None) or (None, NO_RECIPE / BAD_NUMBERS). The
    website's tracker and the app's API both use it."""
    slug = (values.get("recipe") or "").strip()
    if slug:
        recipe = BY_SLUG.get(slug)
        if not recipe:
            return None, NO_RECIPE
        try:
            servings = float(values.get("servings") or 1)
        except (TypeError, ValueError):
            servings = 1.0
        if not math.isfinite(servings):
            servings = 1.0
        servings = min(max(servings, 0.25), 6)
        per = recipe["macros_exact"]
        entry = {
            "name": recipe["name"],
            "recipe_slug": slug,
            "servings": servings,
            **{k: round(per[k] * servings, 1) for k in mx.MACRO_KEYS},
        }
        entry["kcal"] = round(entry["kcal"])
        return entry, None
    if values.get("per"):
        return helping(values)
    entry, errors = mx.parse_entry(values)
    return (None, BAD_NUMBERS) if errors else (entry, None)


def helping(values) -> tuple:
    """An amount of a food that was looked up: `per` (kcal, protein, carbs and fat in 100 g,
    with | between them), `size` (what one of it weighs) times `count`."""
    per = [mx._num(n) for n in str(values.get("per")).split("|")]
    size, count = mx._num(values.get("size")), mx._num(values.get("count") or 1)
    if len(per) != 4 or any(n is None or n < 0 for n in per) or not size or not count:
        return None, BAD_NUMBERS
    amount = size * count
    got = {k: round(n * amount / 100, 1) for k, n in zip(("kcal", "protein", "carbs", "fat"), per)}
    if amount <= 0 or any(got[k] > most for k, most in mx.ENTRY_LIMITS.items()):
        return None, "That's a lot for one line. Split it up?"
    unit = "ml" if values.get("unit") == "ml" else "g"
    tail = f" ({round(amount):g} {unit})"
    name = " ".join(str(values.get("name") or "").split()) or "Food"
    return dict(got, kcal=round(got["kcal"]), name=name[: 80 - len(tail)] + tail), None


# The calculator and the targets, shared by the website's forms and the app's API.
def save_profile(db, key: str, profile: dict, day: dt.date) -> dict:
    """Keep a filled-in calculator, and today's weight with it. Targets set by hand stay;
    what the weekly check learned too, unless they're active in another way now."""
    now = dt.datetime.utcnow()
    note_plan(db, key, day)
    before = db.macro_profiles.find_one({"viewer_id": key}, {"activity": 1})
    if before and before.get("activity") != profile["activity"]:
        db.macro_profiles.update_one({"viewer_id": key}, {"$unset": {"burn_adjust": ""}})
    db.macro_profiles.update_one(
        {"viewer_id": key},
        {"$set": dict(profile, updated_at=now), "$setOnInsert": {"created_at": now}},
        upsert=True,
    )
    # Keep only the tape measurements given this time.
    missing = {f"{k}_cm": "" for k in ("waist", "neck", "hip") if f"{k}_cm" not in profile}
    if missing:
        db.macro_profiles.update_one({"viewer_id": key}, {"$unset": missing})
    db.weight_log.update_one(
        {"viewer_id": key, "date": day.isoformat()},
        {"$set": {"weight_kg": profile["weight_kg"]}, "$setOnInsert": {"created_at": now}},
        upsert=True,
    )
    note_plan(db, key, day)
    return db.macro_profiles.find_one({"viewer_id": key}) or profile


def note_plan(db, key: str, day: dt.date) -> None:
    """Before and after anything that moves the target: the weekly check needs to know what it
    was, and since when. The first time that's since they filled in the calculator."""
    profile = db.macro_profiles.find_one({"viewer_id": key})
    if not profile:
        return
    t, plan = mx.targets(profile), profile.get("plan")
    if not plan and profile.get("created_at"):
        day = min(day, profile["created_at"].date())
    plan = calorie_check.noted(plan, t["goal"], t["kcal"], day)
    if plan != profile.get("plan"):
        db.macro_profiles.update_one({"_id": profile["_id"]}, {"$set": {"plan": plan}})


def weekly_check(
    db, key: str, profile: Optional[dict], today: dt.date, eaten: Optional[dict] = None
) -> dict:
    """calorie_check.check for this viewer."""
    if not profile:
        return {"state": "by_hand"}
    since = today - dt.timedelta(days=calorie_check.WINDOW + 7)
    weights = list(
        db.weight_log.find(
            {"viewer_id": key, "date": {"$gte": since.isoformat()}}, {"date": 1, "weight_kg": 1}
        )
    )
    if len(weights) < calorie_check.MIN_WEIGH_INS:  # no need to add up what was eaten
        eaten = {}
    elif eaten is None:
        eaten = totals_by_date(db, key, since)
    return calorie_check.check(profile, weights, eaten, today)


def answer_check(db, key: str, today: dt.date, adjust: Optional[str]) -> bool:
    """Use the new target (`adjust` as it was offered) or keep the old one (None). False when
    the offer is gone by now."""
    profile = db.macro_profiles.find_one({"viewer_id": key})
    if not profile:
        return False
    change = {"check_answered": today.isoformat()}
    if adjust is not None:
        found = weekly_check(db, key, profile, today)
        if found["state"] != "change" or str(found["adjust"]) != str(adjust):
            return False
        change["burn_adjust"] = found["adjust"]
    note_plan(db, key, today)
    db.macro_profiles.update_one({"_id": profile["_id"]}, {"$set": change})
    note_plan(db, key, today)
    return True


def forget_check(db, key: str, today: dt.date) -> None:
    """Back to the plain formula."""
    note_plan(db, key, today)
    db.macro_profiles.update_one(
        {"viewer_id": key},
        {"$unset": {"burn_adjust": ""}, "$set": {"check_answered": today.isoformat()}},
    )
    note_plan(db, key, today)


def save_targets(db, key: str, goal: str, values: Optional[dict], day: dt.date) -> None:
    """Targets set by hand for one goal, or None to go back to the calculated ones."""
    field = f"custom_targets.{goal}"
    change = (
        {"$unset": {field: ""}}
        if values is None
        else {"$set": {field: dict(values, updated_at=dt.datetime.utcnow())}}
    )
    note_plan(db, key, day)
    db.macro_profiles.update_one({"viewer_id": key}, change)
    note_plan(db, key, day)


def save_goal(db, key: str, goal: str, day: dt.date) -> None:
    note_plan(db, key, day)
    db.macro_profiles.update_one({"viewer_id": key}, {"$set": {"goal": goal}})
    note_plan(db, key, day)


def totals_by_date(db, key: str, since: dt.date) -> Dict[str, Dict[str, float]]:
    """What was eaten each day since then: {"2026-12-24": {kcal, protein, carbs, fat}}."""
    out: Dict[str, Dict[str, float]] = {}
    rows = db.food_log.find(
        {"viewer_id": key, "date": {"$gte": since.isoformat()}},
        {"date": 1, "kcal": 1, "protein": 1, "carbs": 1, "fat": 1},
    )
    for row in rows:
        day = out.setdefault(row["date"], {k: 0.0 for k in mx.MACRO_KEYS})
        for k in mx.MACRO_KEYS:
            day[k] += float(row.get(k) or 0)
    return out


def recent_foods(db, key: str, today: dt.date, limit: int = 6) -> List[dict]:
    """The last different things they ate, to add again."""
    out, seen = [], set()
    since = (today - dt.timedelta(days=60)).isoformat()
    rows = db.food_log.find({"viewer_id": key, "date": {"$gte": since}}) if key else []
    for row in rows and rows.sort([("date", -1), ("created_at", -1), ("_id", -1)]).limit(60):
        sig = (row.get("name"), round(float(row.get("kcal") or 0)))
        if sig not in seen:
            seen.add(sig)
            out.append(row)
    return out[:limit]


def weigh_ins(db, key: str) -> List[dict]:
    """Everything they've weighed, with its trend, oldest first."""
    return mx.weight_trend(list(db.weight_log.find({"viewer_id": key}))) if key else []


def log_weight(db, key: str, raw, units: str, day: str) -> Optional[float]:
    """Saves a day's weight (one a day: the last one counts) and returns it in kg, or None
    if it isn't a weight. Targets follow the latest."""
    kg = mx._num(raw)
    kg = mx.lb_to_kg(kg) if kg and units == "imperial" else kg
    lo, hi = mx.LIMITS["weight_kg"]
    if not key or not kg or not lo <= kg <= hi:
        return None
    kg = round(kg, 2)
    db.weight_log.update_one(
        {"viewer_id": key, "date": day},
        {"$set": {"weight_kg": kg}, "$setOnInsert": {"created_at": dt.datetime.utcnow()}},
        upsert=True,
    )
    _follow_weight(db, key)
    return kg


def delete_weight(db, key: str, day: str) -> bool:
    gone = db.weight_log.delete_one({"viewer_id": key, "date": day}).deleted_count
    if gone:
        _follow_weight(db, key)
    return bool(gone)


def _follow_weight(db, key: str) -> None:
    last = db.weight_log.find_one({"viewer_id": key}, sort=[("date", -1)])
    if last:
        db.macro_profiles.update_one(
            {"viewer_id": key},
            {"$set": {"weight_kg": last["weight_kg"], "updated_at": dt.datetime.utcnow()}},
        )
        note_plan(db, key, dt.datetime.utcnow().date())


def weight_moved(points: List[dict], units: str, period: str, today: dt.date) -> str:
    """ "Down 3.2 lb in 30 days, about 0.7 lb a week", going by the trend."""
    change = mx.weight_change(points, today, mx.WEIGHT_PERIODS[period])
    if not change:
        return "Weigh in a few more times to see where it's going"
    size = mx.kg_to_lb(1) if units == "imperial" else 1
    unit = "lb" if units == "imperial" else "kg"
    by = round(change["kg"] * size, 1)
    over = f"{change['days']} day" + ("s" if change["days"] != 1 else "")
    if not by:
        return f"Steady for {over}"
    text = f"{'Down' if by < 0 else 'Up'} {abs(by):.1f} {unit} in {over}"
    rate = abs(round((change["per_week"] or 0) * size, 1))
    return text + (f", about {rate:.1f} {unit} a week" if rate and change["days"] >= 14 else "")


def weight_view(points: List[dict], units: str, period: str, today: dt.date) -> dict:
    """The weight chart and its numbers, in the viewer's units."""
    days = mx.WEIGHT_PERIODS[period]
    start = today - dt.timedelta(days=days)
    show = mx.kg_to_lb if units == "imperial" else (lambda kg: kg)
    shown = [p for p in points if p["date"] >= start.isoformat()]
    view = {
        "count": len(points),
        "latest": f"{show(points[-1]['kg']):.1f}" if points else "",
        "trend": f"{show(points[-1]['trend']):.1f}" if points else "",
        "moved": weight_moved(points, units, period, today),
        "rows": [
            {"date": p["date"], "label": _day_label(p["date"]), "weight": f"{show(p['kg']):.1f}"}
            for p in reversed(points[-30:])
        ],
        "chart": None,
    }
    if len(shown) >= 2:
        at = [(dt.date.fromisoformat(p["date"]) - start).days / days for p in shown]
        view["chart"] = line_chart(
            [[show(p["trend"]) for p in shown], [show(p["kg"]) for p in shown]],
            [_day_label(p["date"]) for p in shown],
            lambda v: f"{v:.1f}",
            at=at,
            ends=[_day_label((start + dt.timedelta(days=d)).isoformat()) for d in (0, days // 2)]
            + ["Today"],
        )
    return view


def _day_label(day: str) -> str:
    return dt.date.fromisoformat(day).strftime("%b %d").replace(" 0", " ")


def today_summary(db, key: str) -> Optional[dict]:
    """Profile, targets and today's totals for a viewer (None without a profile)."""
    profile = db.macro_profiles.find_one({"viewer_id": key}) if key else None
    if not profile:
        return None
    entries = list(db.food_log.find({"viewer_id": key, "date": local_today().isoformat()}))
    return {"profile": profile, "targets": mx.targets(profile), "totals": mx.day_totals(entries)}


# -----------------------------------------------------------------------------
# Chart geometry (rendered as inline SVG by the template; no chart library)
# -----------------------------------------------------------------------------
def _nice_step(span: float, max_ticks: int = 4) -> float:
    raw = span / max_ticks
    mag = 10 ** math.floor(math.log10(raw)) if raw > 0 else 1
    for m in (1, 2, 2.5, 5, 10):
        if raw <= m * mag:
            return m * mag
    return 10 * mag


def _bar_path(x: float, y: float, w: float, h: float) -> str:
    """A column with a 4px rounded top, square at the baseline."""
    r = min(4.0, w / 2, h)
    return (
        f"M{x:.1f},{y + h:.1f}V{y + r:.1f}Q{x:.1f},{y:.1f} {x + r:.1f},{y:.1f}"
        f"H{x + w - r:.1f}Q{x + w:.1f},{y:.1f} {x + w:.1f},{y + r:.1f}V{y + h:.1f}Z"
    )


def bar_chart(hist: dict, width: int = 340, height: int = 160) -> dict:
    bars = hist["bars"]
    left, right, top, bottom = 38, 6, 10, 20
    plot_w, plot_h = width - left - right, height - top - bottom
    peak = max([b["kcal"] for b in bars] + [hist["target"], 500])
    step = _nice_step(peak)
    ymax = math.ceil(peak * 1.08 / step) * step
    band = plot_w / max(1, len(bars))
    bw = min(24.0, band * 0.62)
    out = []
    for i, b in enumerate(bars):
        h = plot_h * b["kcal"] / ymax if b["kcal"] else 0
        x = left + i * band + (band - bw) / 2
        y = top + plot_h - h
        out.append(
            dict(
                b,
                x=round(x + bw / 2, 1),
                path=_bar_path(x, y, bw, h) if h >= 1 else "",
                hit_x=round(left + i * band, 1),
                hit_w=round(band, 1),
            )
        )
    ticks = [
        {"y": round(top + plot_h - plot_h * v / ymax, 1), "label": f"{int(v):,}"}
        for v in range(0, int(ymax) + 1, int(step))
    ]
    return {
        "width": width,
        "height": height,
        "left": left,
        "right": width - right,
        "base": top + plot_h,
        "bars": out,
        "ticks": ticks,
        "target_y": round(top + plot_h - plot_h * hist["target"] / ymax, 1),
        "label_y": height - 5,
    }


def line_chart(
    series: List[List[float]],
    labels: List[str],
    fmt: Callable[[float], str],
    width: int = 340,
    height: int = 150,
    at: Optional[List[float]] = None,
    ends: Optional[List[str]] = None,
) -> dict:
    """One or more lines on one shared axis (same unit), with an end label each. The points
    are evenly spaced, or `at` says how far along each one is (0 to 1); `ends` are then the
    words under the start, the middle and the end."""
    left, right, top, bottom = 44, 58, 12, 20
    plot_w, plot_h = width - left - right, height - top - bottom
    values = [v for s in series for v in s]
    lo, hi = min(values), max(values)
    if hi - lo < 1:  # hardly any change should look like it
        room = max(1, hi * 0.02)
        lo, hi = lo - room, hi + room
    step = _nice_step(hi - lo, 3)
    lo = math.floor(lo / step) * step
    hi = math.ceil(hi / step) * step
    n = len(labels) - 1 or 1

    def px(i):
        return round(left + plot_w * (at[i] if at else i / n), 1)

    def py(v):
        return round(top + plot_h - plot_h * (v - lo) / (hi - lo), 1)

    lines = []
    for s in series:
        points = [
            {"x": px(i), "y": py(v), "value": fmt(v), "label": labels[i]} for i, v in enumerate(s)
        ]
        lines.append(
            {
                "points": points,
                "last": points[-1],
                "path": "M" + " L".join(f"{p['x']},{p['y']}" for p in points),
                "area": f"M{points[0]['x']},{top + plot_h} L"
                + " L".join(f"{p['x']},{p['y']}" for p in points)
                + f" L{points[-1]['x']},{top + plot_h} Z",
            }
        )
    # End labels never overlap: nudge the second one away from the first.
    if len(lines) == 2 and abs(lines[0]["last"]["y"] - lines[1]["last"]["y"]) < 12:
        a, b = lines[0]["last"], lines[1]["last"]
        upper, lower = (a, b) if a["y"] <= b["y"] else (b, a)
        mid = (upper["y"] + lower["y"]) / 2
        upper["label_y"], lower["label_y"] = mid - 6, mid + 6
    for line in lines:
        line["last"].setdefault("label_y", line["last"]["y"])
    tick_values = []
    v = lo
    while v <= hi + 1e-9:
        tick_values.append(v)
        v += step
    return {
        "width": width,
        "height": height,
        "left": left,
        "right": width - right,
        "base": top + plot_h,
        "lines": lines,
        "ticks": [{"y": py(t), "label": fmt(t)} for t in tick_values],
        "label_y": height - 5,
        "x_labels": [
            {"x": left + plot_w * f if at else px(i), "label": text, "anchor": anchor}
            for f, i, text, anchor in zip(
                (0, 0.5, 1),
                (0, n // 2, n),
                ends or (labels[0], labels[n // 2], labels[n]),
                ("start", "middle", "end"),
            )
        ],
    }


def ring(value: float, target: float, radius: float = 42) -> dict:
    pct = (value / target) if target else 0
    circ = 2 * math.pi * radius
    return {
        "r": radius,
        "circ": round(circ, 2),
        "dash": round(circ * min(pct, 1), 2),
        "pct": int(round(100 * pct)),
        "over": value > target * 1.0 if target else False,
    }


# -----------------------------------------------------------------------------
# Routes
# -----------------------------------------------------------------------------
def register(
    app,
    *,
    db,
    owner_key: Callable[[], str],
    is_safe_path: Callable[[str], bool],
    food_lists: foods.Foods,
    saved_recipes: Callable[[], List[str]] = lambda: [],
) -> None:
    try:
        db.macro_profiles.create_index([("viewer_id", 1)], unique=True)
        db.food_log.create_index([("viewer_id", 1), ("date", 1)])
        db.weight_log.create_index([("viewer_id", 1), ("date", 1)], unique=True)
    except Exception as e:  # pragma: no cover - index creation is best effort
        log.warning("nutrition indexes: %s", e)

    # ---- helpers -------------------------------------------------------------
    today = local_today

    def profile_for(key: str) -> Optional[dict]:
        return db.macro_profiles.find_one({"viewer_id": key}) if key else None

    def back_to(default: str) -> str:
        nxt = (request.form.get("next") or "").strip()
        return nxt if nxt and is_safe_path(nxt) else default

    def wants_json() -> bool:
        return "application/json" in (request.headers.get("Accept") or "")

    def eaten(key: str) -> dict:
        """Today's totals."""
        return mx.day_totals(db.food_log.find({"viewer_id": key, "date": today().isoformat()}))

    def day_summary(key: str, day: dt.date, profile: Optional[dict]) -> Optional[dict]:
        if not profile:
            return None
        entries = list(db.food_log.find({"viewer_id": key, "date": day.isoformat()}))
        totals = mx.day_totals(entries)
        goal_targets = mx.targets(profile)
        return {"totals": totals, "targets": goal_targets, "entries": entries}

    # ---- recipes ---------------------------------------------------------------
    def recipes():
        meal = request.args.get("meal") if request.args.get("meal") in rc.MEALS else ""
        tag = request.args.get("tag") if request.args.get("tag") in FILTER_TAGS else ""
        goal = request.args.get("goal") if request.args.get("goal") in rc.GOALS else ""
        q = " ".join((request.args.get("q") or "").split())[:60]
        key = owner_key()
        profile = profile_for(key)
        summary = day_summary(key, today(), profile)
        left = calories_left(summary)
        sorts = [(k, how["label"]) for k, how in rc.SORTS.items()]
        if left is not None:
            sorts.insert(0, (rc.FITS, f"Fits the {left:,} kcal left today"))
        sort = request.args.get("sort") if request.args.get("sort") in dict(sorts) else ""
        hearts = set(saved_recipes())
        saved = "1" if hearts and request.args.get("saved") else ""
        shown = [
            r
            for r in rc.pick(RECIPES, sort, left)
            if (not meal or r["meal"] == meal)
            and (not tag or tag in r["tags"])
            and (not goal or goal in r["goals"])
            and (not saved or r["slug"] in hearts)
            and rc.matches(r, q)
        ]

        def link(**changes):
            args = {"q": q, "meal": meal, "tag": tag, "goal": goal, "saved": saved, "sort": sort}
            args.update(changes)
            return url_for("recipes", **{k: v for k, v in args.items() if v})

        # The rest are on the page too, hidden: static/js/recipes.js filters and sorts at once.
        slugs = {r["slug"] for r in shown}
        lead = "protein" if sort == rc.FITS else rc.SORTS.get(sort, {}).get("by") or "protein"
        return render_template(
            "recipes.html",
            recipes=shown + [r for r in RECIPES if r["slug"] not in slugs],
            found=len(shown),
            total=len(RECIPES),
            q=q,
            meal=meal,
            tag=tag,
            goal=goal,
            sort=sort,
            sorts=sorts,
            hearts=hearts,
            saved=saved,
            saved_url=link(saved="" if saved else "1"),
            lead=(lead, rc.UNITS[lead]),
            finder={"sorts": rc.SORTS, "units": rc.UNITS, "fits": rc.FITS, "left": left},
            meals=rc.MEALS,
            meal_links=[("", "All", link(meal=""))]
            + [(k, m["label"], link(meal=k)) for k, m in rc.MEALS.items()],
            tag_links=[
                (t, rc.TAGS.get(t) or rc.DERIVED_TAGS[t], link(tag="" if tag == t else t))
                for t in FILTER_TAGS
            ],
            goal_links=[
                (
                    k,
                    f"Good for a {v.lower()}" if k != "maintain" else "Good to maintain",
                    link(goal="" if goal == k else k),
                )
                for k, v in rc.GOALS.items()
            ],
            clear_url=url_for("recipes"),
            profile=profile,
            summary=summary,
            rings=_rings(summary) if summary else None,
            goals=mx.GOALS,
        )

    def recipe_detail(slug):
        recipe = BY_SLUG.get(slug)
        if not recipe:
            abort(404)
        try:
            servings = int(request.args.get("servings") or recipe["servings"])
        except ValueError:
            servings = recipe["servings"]
        view = rc.scaled(recipe, servings)
        key = owner_key()
        profile = profile_for(key)
        share = None
        if profile:
            t = mx.targets(profile)
            share = {
                "protein": mx.percent(recipe["macros"]["protein"], t["protein"]),
                "kcal": mx.percent(recipe["macros"]["kcal"], t["kcal"]),
                "goal": mx.GOALS[t["goal"]]["label"],
            }
        scale_data = {
            "base": recipe["servings"],
            "ingredients": [
                {k: i.get(k) for k in ("amount", "unit", "item", "note")}
                for i in recipe["ingredients"]
            ],
        }
        return render_template(
            "recipe_detail.html",
            recipe=recipe,
            is_saved=recipe["slug"] in saved_recipes(),
            view=view,
            share=share,
            profile=profile,
            scale_data=scale_data,
            goals=rc.GOALS,
        )

    # ---- macros page -----------------------------------------------------------
    def macros_page():
        key = owner_key()
        profile = profile_for(key)
        day = today()
        if not profile or request.args.get("edit"):
            return _calculator(profile)
        units = profile.get("units") or "imperial"
        entries = list(
            db.food_log.find({"viewer_id": key, "date": day.isoformat()}).sort([("created_at", 1)])
        )
        totals = mx.day_totals(entries)
        targets_all = mx.all_targets(profile)
        goal = profile.get("goal") or "maintain"
        goal_targets = targets_all[goal]
        since = day - dt.timedelta(days=371)
        by_date = totals_by_date(db, key, since)
        if day.isoformat() not in by_date and entries:
            by_date[day.isoformat()] = totals

        view = (
            request.args.get("view")
            if request.args.get("view") in ("intake", "weight", "projection")
            else "intake"
        )
        periods = mx.WEIGHT_PERIODS if view == "weight" else mx.PERIODS
        period = request.args.get("period")
        if period not in periods:
            period = "quarter" if view == "weight" else "week"
        try:
            weeks = int(request.args.get("weeks") or 12)
        except ValueError:
            weeks = 12
        weeks = weeks if weeks in HORIZONS else 12

        hist = mx.history(by_date, goal_targets, day, period if view == "intake" else "week")
        chart = bar_chart(hist)

        last_weight = db.weight_log.find_one({"viewer_id": key}, sort=[("date", -1)])
        start_weight = (last_weight or {}).get("weight_kg") or profile["weight_kg"]
        intake = mx.recent_intake(by_date, day)
        # Two paths: hitting the target every day, and carrying on at the logged average.
        proj = mx.projection(profile, goal, weeks, start_weight_kg=start_weight)
        proj_logged = (
            mx.projection(profile, goal, weeks, intake_kcal=intake, start_weight_kg=start_weight)
            if intake
            else None
        )
        show = (lambda kg: mx.kg_to_lb(kg)) if units == "imperial" else (lambda kg: kg)
        unit = "lb" if units == "imperial" else "kg"
        week_labels = ["Now"] + [f"Wk {p['week']}" for p in proj["points"][1:]]
        paths = [proj] + ([proj_logged] if proj_logged else [])
        weight_chart = line_chart(
            [[show(p["weight_kg"]) for p in pr["points"]] for pr in paths],
            week_labels,
            lambda v: f"{v:.0f}" if units == "imperial" else f"{v:.1f}",
        )
        bf_series = [[p["body_fat"] for p in pr["points"]] for pr in paths]
        bf_chart = (
            line_chart(bf_series, week_labels, lambda v: f"{v:.0f}%")
            if all(v is not None for s in bf_series for v in s)
            else None
        )

        found = weekly_check(db, key, profile, day, by_date)

        def link(**changes):
            args = {"view": view, **changes}
            return url_for("macros", **args) + "#progress"

        summary = {"totals": totals, "targets": goal_targets, "entries": entries}
        return render_template(
            "macros.html",
            profile=profile,
            units=units,
            unit=unit,
            day=day,
            entries=entries,
            totals=totals,
            goal=goal,
            goal_targets=goal_targets,
            targets_all=targets_all,
            goals=mx.GOALS,
            activity=mx.ACTIVITY,
            rings=_rings(summary),
            recent=recent_foods(db, key, day),
            view=view,
            period=period,
            weeks=weeks,
            hist=hist,
            chart=chart,
            proj=proj,
            proj_logged=proj_logged,
            logged_end=(
                mx.show_weight(proj_logged["points"][-1]["weight_kg"], units) if proj_logged else ""
            ),
            weight_chart=weight_chart,
            bf_chart=bf_chart,
            body_fat=mx.body_fat(profile),
            start_weight=mx.show_weight(start_weight, units),
            end_weight=mx.show_weight(proj["points"][-1]["weight_kg"], units),
            change=show(proj["points"][-1]["weight_kg"]) - show(proj["points"][0]["weight_kg"]),
            weight=(
                weight_view(weigh_ins(db, key), units, period, day) if view == "weight" else None
            ),
            view_links=[
                ("intake", "Intake", link(view="intake")),
                ("weight", "Weight", link(view="weight")),
                ("projection", "Projection", link(view="projection")),
            ],
            period_links=[
                (k, "3 months" if k == "quarter" else k.capitalize(), link(period=k))
                for k in periods
            ],
            horizon_links=[(w, f"{w} weeks", link(weeks=w)) for w in HORIZONS],
            height_text=mx.show_height(profile["height_cm"], units),
            weight_text=mx.show_weight(profile["weight_kg"], units),
            sexes=mx.SEXES,
            limits=mx.CUSTOM_LIMITS,
            edit_targets=request.args.get("targets") == "edit",
            check=calorie_check.card(found, units),
            check_note=calorie_check.note(found, units),
        )

    def _calculator(profile: Optional[dict], form=None, errors=None, status=200):
        values = dict(form or {})
        if not form and not profile:
            # First time: start from the goal in the training profile, if there is one.
            values["goal"] = onboarding.macros_goal_default()
        if not form and profile:
            units = profile.get("units") or "imperial"
            values = {
                "units": units,
                "sex": profile.get("sex"),
                "age": profile.get("age"),
                "activity": profile.get("activity"),
                "goal": profile.get("goal"),
                "height_cm": round(profile["height_cm"]),
                "weight_kg": round(profile["weight_kg"], 1),
                "weight_lb": round(mx.kg_to_lb(profile["weight_kg"])),
            }
            values["height_ft"], values["height_in"] = mx.cm_to_ft_in(profile["height_cm"])
            for key in ("waist", "neck", "hip"):
                cm = profile.get(f"{key}_cm")
                if cm:
                    values[key] = (
                        round(cm / mx.CM_PER_IN, 1) if units == "imperial" else round(cm, 1)
                    )
        values.setdefault("units", "imperial")
        values.setdefault("goal", "maintain")
        return (
            render_template(
                "macros_calculator.html",
                profile=profile,
                values=values,
                errors=errors or {},
                sexes=mx.SEXES,
                activity=mx.ACTIVITY,
                goals=mx.GOALS,
                units_options=mx.UNITS,
            ),
            status,
        )

    def macros_profile():
        key = owner_key()
        if not key:
            return redirect(url_for("macros"))
        profile, errors = mx.parse_profile(request.form)
        if errors:
            return _calculator(profile_for(key), form=request.form, errors=errors, status=400)
        t = mx.targets(save_profile(db, key, profile, today()))
        goal_name = mx.GOALS[t["goal"]]["label"].lower()
        flash(
            f"Your {goal_name} target: {t['kcal']:,} kcal and {t['protein']} g protein a day.",
            "success",
        )
        return redirect(url_for("macros"))

    def macros_targets():
        """Edit targets on the tracker: set calories and grams by hand for one goal, or go
        back to the calculated ones (action=reset)."""
        key = owner_key()
        profile = profile_for(key)
        if not profile:
            return redirect(url_for("macros"))
        goal = request.form.get("goal")
        if goal not in mx.GOALS:
            goal = profile.get("goal") or "maintain"
        label = mx.GOALS[goal]["label"].lower()
        if request.form.get("action") == "reset":
            save_targets(db, key, goal, None, today())
            t = mx.calculated_targets(profile, goal)
            flash(f"Back to your calculated {label} target: {t['kcal']:,} kcal.", "success")
            return redirect(url_for("macros"))
        values, errors = mx.parse_custom_targets(request.form)
        if errors:
            flash(" ".join(dict.fromkeys(errors.values())), "danger")
            return redirect(url_for("macros", targets="edit") + "#targets")
        save_targets(db, key, goal, values, today())
        flash(
            f"Your {label} targets: {values['kcal']:,} kcal · {values['protein']} g protein · "
            f"{values['carbs']} g carbs · {values['fat']} g fat.",
            "success",
        )
        return redirect(url_for("macros"))

    def macros_goal():
        key = owner_key()
        goal = request.form.get("goal")
        profile = profile_for(key)
        if goal not in mx.GOALS or not profile:
            if wants_json():
                return jsonify({"ok": False}), 400
            return redirect(url_for("macros"))
        save_goal(db, key, goal, today())
        if wants_json():
            return jsonify({"ok": True, "goal": goal, "targets": mx.targets(profile, goal)})
        return redirect(back_to(url_for("macros")))

    def macros_log_add():
        key = owner_key()
        if not key:
            return redirect(url_for("macros"))
        day = today().isoformat()
        entry, error = food_entry(request.form)
        if error == NO_RECIPE:
            abort(404)
        if error and wants_json():  # the pop-up on the rings (static/js/macro-add.js)
            return jsonify({"error": error}), 400
        if error:
            flash(error, "warning")
            return redirect(back_to(url_for("macros")))
        added = db.food_log.insert_one(
            dict(entry, viewer_id=key, date=day, created_at=dt.datetime.utcnow())
        )
        if wants_json():
            undo = url_for("macros_log_delete", entry_id=str(added.inserted_id))
            return jsonify({"undo": undo, "totals": eaten(key)})
        flash(f"Added {entry['name']} to today.", "success")
        return redirect(back_to(url_for("macros")))

    def macros_find():
        """Look a food up by name or barcode, then say how much of it."""
        key = owner_key()
        if not profile_for(key):
            return redirect(url_for("macros"))
        q = " ".join((request.args.get("q") or "").split())[:60]
        if request.args.get("typing"):  # static/js/foods.js: our own list, nobody else asked
            ours = foods.everyday(q, typing=True) if len(q) > 1 else []
            return render_template("_food_rows.html", foods=ours, day=today())
        found, problem, code = {"foods": [], "brands": []}, "", re.sub(r"[\s-]", "", q)
        try:
            if re.fullmatch(r"[0-9]{8,14}", code):
                found = {"foods": [], "brands": [food_lists.barcode(code, key)]}
            elif q:
                found = food_lists.search(q, key)
                if not found["foods"] and not found["brands"]:
                    problem = f"Nothing called “{q}”. Try fewer words, or type the numbers in."
        except foods.LookupFailed as e:
            problem = e.message
        return render_template("food_find.html", q=q, found=found, problem=problem, day=today())

    def macros_log_delete(entry_id):
        key = owner_key()
        try:
            oid = ObjectId(entry_id)
        except (InvalidId, TypeError):
            abort(404)
        db.food_log.delete_one({"_id": oid, "viewer_id": key})
        if wants_json():
            return jsonify({"totals": eaten(key)})
        return redirect(back_to(url_for("macros")))

    def macros_weight():
        key = owner_key()
        profile = profile_for(key)
        if not profile:
            return redirect(url_for("macros"))
        units = profile.get("units") or "imperial"
        kg = log_weight(db, key, request.form.get("weight"), units, today().isoformat())
        if kg is None:
            flash("Enter your weight as a number.", "warning")
        return redirect(url_for("macros", view="weight") + "#progress")

    def macros_check():
        """The weekly check's two buttons, and going back to the plain formula."""
        key, answer = owner_key(), request.form.get("answer")
        if answer == "forget":
            forget_check(db, key, today())
        elif not answer_check(
            db, key, today(), request.form.get("adjust") if answer == "use" else None
        ):
            flash("Your weight log changed since then. Have another look.", "warning")
        elif answer == "use":
            t = mx.targets(profile_for(key))
            flash(f"Your new target: {t['kcal']:,} kcal and {t['protein']} g protein.", "success")
        return redirect(url_for("macros"))

    def macros_weight_delete(day):
        delete_weight(db, owner_key(), day)
        return redirect(url_for("macros", view="weight") + "#progress")

    def _rings(summary: dict) -> dict:
        t, v = summary["targets"], summary["totals"]
        out = {"kcal": ring(v["kcal"], t["kcal"], 46)}
        for k in ("protein", "carbs", "fat"):
            out[k] = ring(v[k], t[k], 30)
        return out

    app.add_url_rule("/recipes", "recipes", recipes)
    app.add_url_rule("/recipes/<slug>", "recipe_detail", recipe_detail)
    app.add_url_rule("/macros", "macros", macros_page)
    app.add_url_rule("/macros/find", "macros_find", macros_find)
    app.add_url_rule("/macros/profile", "macros_profile", macros_profile, methods=["POST"])
    app.add_url_rule("/macros/goal", "macros_goal", macros_goal, methods=["POST"])
    app.add_url_rule("/macros/targets", "macros_targets", macros_targets, methods=["POST"])
    app.add_url_rule("/macros/check", "macros_check", macros_check, methods=["POST"])
    app.add_url_rule("/macros/log", "macros_log_add", macros_log_add, methods=["POST"])
    app.add_url_rule(
        "/macros/log/<entry_id>/delete", "macros_log_delete", macros_log_delete, methods=["POST"]
    )
    app.add_url_rule("/macros/weight", "macros_weight", macros_weight, methods=["POST"])
    app.add_url_rule(
        "/macros/weight/<day>/delete",
        "macros_weight_delete",
        macros_weight_delete,
        methods=["POST"],
    )
