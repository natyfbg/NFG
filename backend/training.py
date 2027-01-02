"""Session mode: a list of exercises becomes a workout you log set by set.

Pure (no Flask, no Mongo), like `macros.py`: the routes in `training_routes.py` load and
save; this module decides what a workout looks like and does the maths.

A workout (`training_sessions` doc) holds snapshots, so history stays readable if an
exercise is renamed later:

    {viewer_id, status: "active" | "done", title, source: {...},
     items: [{key, slug, name, group, kind, role, sets_target, reps, rest, rest_seconds,
              note, rows: [{done, weight_kg?, reps?, seconds?, minutes?, at?}]}],
     started_at, updated_at, finished_at, local_date}

`kind` decides what a set asks for: weight_reps (loaded lifts), reps (bodyweight, bands),
seconds (holds, stretches), weight_seconds (timed carries) or minutes (cardio). It follows
the exercise and its target (`item_kind`): "30 s" of a loaded carry asks for weight and
seconds, "10" of a mobility move asks for reps.

A workout started from a session also keeps its warm-up (`source.warmup`), and its items
the hand-picked swaps (`swaps`) so the logger offers those first.
"""

from __future__ import annotations

import datetime as dt
import re
import uuid
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import program_content
import progression
import session_builder as sb

KG_PER_LB = 0.45359237
UNITS = ("imperial", "metric")
DEFAULT_UNITS = "imperial"

KINDS = ("weight_reps", "reps", "seconds", "weight_seconds", "minutes")
# The number a set is counted in (the other field, if any, is the weight).
COUNT_FIELD = {
    "weight_reps": "reps",
    "reps": "reps",
    "seconds": "seconds",
    "weight_seconds": "seconds",
    "minutes": "minutes",
}
WEIGHTED_KINDS = ("weight_reps", "weight_seconds")
LOADED_EQUIPMENT = {"dumbbell", "barbell", "cable", "machine", "smith", "kettlebell"}

# Rest when the source doesn't give one (sessions, the Mixer, a single exercise).
REST_BY_ROLE = {
    "main": "2 min",
    "isolation": "90s",
    "secondary": "60s",
    "core": "45s",
    "hold": "45s",
    "stretch": "15s",
    "cardio": "",
}

STALE_AFTER = dt.timedelta(hours=6)
MAX_ITEMS = 30
MAX_ROWS = 12
DEFAULT_SETS = 3

LIMITS = {"weight_kg": 1000.0, "reps": 1000, "seconds": 36000, "minutes": 600.0}


# -----------------------------------------------------------------------------
# Units
# -----------------------------------------------------------------------------
def norm_units(value: Optional[str]) -> str:
    return value if value in UNITS else DEFAULT_UNITS


def unit_label(units: str) -> str:
    return "lb" if norm_units(units) == "imperial" else "kg"


def to_kg(value: float, units: str) -> float:
    return value * KG_PER_LB if norm_units(units) == "imperial" else value


def from_kg(kg: float, units: str) -> float:
    return kg / KG_PER_LB if norm_units(units) == "imperial" else kg


def show_number(value: Optional[float]) -> str:
    """60.0 -> '60', 62.5 -> '62.5', 61.235 -> '61.2'."""
    if value is None:
        return ""
    rounded = round(float(value), 1)
    return str(int(rounded)) if rounded == int(rounded) else f"{rounded:.1f}"


def show_weight(kg: Optional[float], units: str) -> str:
    """kg -> the number in the viewer's unit, rounded for display ('135', '61.2')."""
    if kg is None:
        return ""
    return show_number(from_kg(kg, units))


# -----------------------------------------------------------------------------
# What an exercise asks for
# -----------------------------------------------------------------------------
def input_kind(doc: Optional[dict]) -> str:
    if not doc:
        return "weight_reps"
    k = sb.kind(doc)
    if k == "cardio":
        return "minutes"
    if k in ("hold", "stretch"):
        return "seconds"
    if equipment_keys(doc) & LOADED_EQUIPMENT:
        return "weight_reps"
    return "reps"


TIMED_RE = re.compile(r"\d\s*(s|sec|secs|seconds?|min|mins|minutes?)\b", re.IGNORECASE)


def is_timed(reps: Optional[str]) -> bool:
    """'30–45 s' and '3 min' are; '10–12', 'max' and '40 m' aren't."""
    return bool(TIMED_RE.search(reps or ""))


def item_kind(doc: Optional[dict], reps: Optional[str]) -> str:
    """What a set asks for, given the exercise and its target."""
    kind = input_kind(doc)
    text = reps or ""
    if is_timed(text):
        if not doc:  # one without a page: a walk, a drill
            return "minutes" if "min" in text.lower() else "seconds"
        if kind == "weight_reps":
            return "weight_seconds"
        if kind == "reps" or (kind == "minutes" and "min" not in text.lower()):
            return "seconds"
        return kind
    if kind == "seconds" and re.search(r"\d", text) and not re.search(r"\d\s*m\b", text):
        return "reps"
    return kind


def equipment_keys(doc: dict) -> set:
    """Equipment keys: `equipment_all` on synced docs (`equipment` there is a display
    label), `equipment` in content files."""
    keys = doc.get("equipment_all")
    if keys is None:
        keys = doc.get("equipment")
    return set(keys) if isinstance(keys, (list, tuple, set)) else set()


def default_rest(doc: Optional[dict], role: str) -> str:
    k = sb.kind(doc) if doc else "compound"
    if k in ("cardio", "stretch", "hold", "core"):
        return REST_BY_ROLE[k]
    if role == "secondary":
        return REST_BY_ROLE["secondary"]
    return REST_BY_ROLE["isolation"] if k == "isolation" else REST_BY_ROLE["main"]


SCHEME_RE = re.compile(r"^\s*(\d+)\s*[×xX]\s*(.+?)\s*$")


def parse_scheme(text: Optional[str]) -> Tuple[int, str]:
    """'3 × 8–10 each side' -> (3, '8–10 each side'); '15–20 min' -> (1, '15–20 min')."""
    text = (text or "").strip()
    m = SCHEME_RE.match(text)
    if m:
        return max(1, min(MAX_ROWS, int(m.group(1)))), m.group(2)
    return (1, text) if text else (DEFAULT_SETS, "")


def rest_seconds(rest: Optional[str]) -> int:
    return program_content.rest_seconds(rest) if (rest or "").strip() else 0


def primary_group(doc: Optional[dict]) -> str:
    if not doc:
        return ""
    groups = doc.get("primary_groups") or doc.get("muscle_groups") or []
    return groups[0] if groups else ""


def new_key() -> str:
    return uuid.uuid4().hex[:8]


def make_item(
    doc: Optional[dict],
    *,
    name: str = "",
    sets: Optional[int] = None,
    reps: str = "",
    rest: Optional[str] = None,
    role: str = "main",
    note: str = "",
    swaps: Sequence[str] = (),
) -> dict:
    """One exercise of a workout, with `sets` empty rows to fill in."""
    count = max(1, min(MAX_ROWS, int(sets or DEFAULT_SETS)))
    rest_text = default_rest(doc, role) if rest is None else str(rest or "")
    item = {
        "key": new_key(),
        "slug": (doc or {}).get("slug") or "",
        "name": (doc or {}).get("name") or name or "Exercise",
        "group": primary_group(doc),
        "kind": item_kind(doc, reps),
        "role": role,
        "sets_target": count,
        "reps": str(reps or ""),
        "rest": rest_text,
        "rest_seconds": rest_seconds(rest_text),
        "note": note or "",
        "rows": [{"done": False} for _ in range(count)],
    }
    if swaps:
        item["swaps"] = list(swaps)
    return item


# -----------------------------------------------------------------------------
# Building a workout from each source
# -----------------------------------------------------------------------------
def items_from_session(built: dict) -> List[dict]:
    """A built session or Mixer mix: main lifts, then secondary lifts (not "more").
    Session items bring their own rest, note and swaps (session_content.build)."""
    items = []
    for role in ("main", "secondary"):
        for doc in built.get(role) or []:
            sets, reps = parse_scheme(doc.get("scheme"))
            items.append(
                make_item(
                    doc,
                    sets=sets,
                    reps=reps,
                    rest=doc.get("rest") or None,
                    role=role,
                    note=doc.get("note") or "",
                    swaps=doc.get("swap_slugs") or (),
                )
            )
    return items[:MAX_ITEMS]


def warmup_rows(built: dict) -> List[dict]:
    """A session's warm-up as the workout keeps it (shown at the top of the logger)."""
    return [
        {"slug": d.get("slug") or "", "name": d.get("name") or "", "reps": d.get("reps") or ""}
        for d in built.get("warmup") or []
    ]


def items_from_program_day(day_items: Iterable[dict]) -> List[dict]:
    """A program day's items (from the day page): their own sets, reps and rest."""
    items = []
    for it in day_items:
        doc = it.get("exercise")
        try:
            sets = int(str(it.get("sets") or "").strip() or 0) or DEFAULT_SETS
        except ValueError:
            sets = DEFAULT_SETS
        note = it.get("notes") or ""
        if it.get("swap_for"):
            note = (note + " · " if note else "") + f"At home: {it['swap_for']}"
        role = "secondary" if (it.get("role") or "") in ("accessory", "secondary") else "main"
        item = make_item(
            doc,
            name=it.get("name") or "",
            sets=sets,
            reps=str(it.get("reps") or ""),
            rest=str(it.get("rest") or "") or None,
            role=role,
            note=note,
        )
        if it.get("together"):
            item["together"] = it["together"]
        items.append(item)
    return items[:MAX_ITEMS]


def items_from_exercise(doc: dict, level: str) -> List[dict]:
    sets, reps = parse_scheme(sb.scheme_for(doc, sb.norm_level(level), "main"))
    return [make_item(doc, sets=sets, reps=reps, role="main")]


def new_session(
    viewer_id: str, title: str, source: dict, items: List[dict], now: dt.datetime, local_date: str
) -> dict:
    return {
        "viewer_id": viewer_id,
        "status": "active",
        "title": title[:80] or "Workout",
        "source": source,
        "items": items,
        "started_at": now,
        "updated_at": now,
        "local_date": local_date,
    }


# -----------------------------------------------------------------------------
# Logging
# -----------------------------------------------------------------------------
NUMBER_RE = re.compile(r"^\d+(?:[.,]\d+)?$")


def _number(raw: Optional[str]) -> Optional[float]:
    text = (raw or "").strip()
    if not text or not NUMBER_RE.match(text):
        return None
    return float(text.replace(",", "."))


def clean_row(kind: str, form: Dict[str, str], units: str) -> Optional[dict]:
    """The values typed for one set -> a done row, or None if nothing usable was typed.
    Blank fields fall back to the placeholder values the page sends (`ph_*`)."""

    def value(name: str) -> Optional[float]:
        got = _number(form.get(name))
        return got if got is not None else _number(form.get("ph_" + name))

    row: dict = {"done": True}
    if kind == "minutes":
        minutes = value("minutes")
        if minutes is None or minutes <= 0 or minutes > LIMITS["minutes"]:
            return None
        row["minutes"] = round(minutes, 1)
        return row
    if kind in ("seconds", "weight_seconds"):
        seconds = value("seconds")
        if seconds is None or seconds <= 0 or seconds > LIMITS["seconds"]:
            return None
        row["seconds"] = int(seconds)
    else:
        reps = value("reps")
        if reps is None or reps <= 0 or reps > LIMITS["reps"] or reps != int(reps):
            return None
        row["reps"] = int(reps)
    if kind in WEIGHTED_KINDS:
        weight = value("weight")
        if weight is not None:
            kg = to_kg(weight, units)
            if kg > LIMITS["weight_kg"]:
                return None
            row["weight_kg"] = round(kg, 3)
    return row


def show_row(row: dict, kind: str, units: str) -> str:
    """A done set for history: '60 kg × 8', '× 12', '45 s', '24 kg for 40 s', '20 min'."""
    if kind == "minutes":
        return f"{show_number(row.get('minutes'))} min"
    if kind == "weight_seconds" and row.get("weight_kg") is not None:
        weight = f"{show_weight(row['weight_kg'], units)} {unit_label(units)}"
        return f"{weight} for {row.get('seconds')} s"
    if kind in ("seconds", "weight_seconds"):
        return f"{row.get('seconds')} s"
    reps = row.get("reps")
    if kind == "weight_reps" and row.get("weight_kg") is not None:
        return f"{show_weight(row['weight_kg'], units)} {unit_label(units)} × {reps}"
    return f"× {reps}"


def done_rows(item: dict) -> List[dict]:
    return [r for r in item.get("rows") or [] if r.get("done")]


def item_progress(item: dict) -> Tuple[int, int]:
    rows = item.get("rows") or []
    return len([r for r in rows if r.get("done")]), len(rows)


def current_index(items: Sequence[dict]) -> int:
    """The first exercise with a set still to do (the last one when all are done). In a
    superset or circuit it's the one whose turn it is: the one with the fewest sets done."""
    for i, item in enumerate(items):
        done, total = item_progress(item)
        if done < total:
            mates = [
                (item_progress(other)[0], n)
                for n, other in enumerate(items)
                if n == i
                or item.get("together")
                and other.get("together") == item["together"]
                and item_progress(other)[0] < item_progress(other)[1]
            ]
            return min(mates)[1]
    return max(0, len(items) - 1)


def spaced(rest: Optional[str]) -> str:
    """'90s', the way some plans were typed, reads '90 s' everywhere."""
    return re.sub(r"(\d)s\b", r"\1 s", rest or "")


def together_text(items: Sequence[dict]) -> Tuple[str, str]:
    """The heading over a superset or circuit: ("Circuit", "3 rounds, rest 90 s after each").
    `items` are its exercises (a workout's, or a program day's)."""
    rounds = max([int(i.get("sets_target") or i.get("sets") or 0) for i in items] or [0])
    rest = spaced(items[-1].get("rest")) if items else ""
    if len(items) == 2:
        return "Superset", f"One set of each, then rest {rest}" if rest else "One set of each"
    many = f"{rounds} rounds" if rounds != 1 else "1 round"
    return "Circuit", f"{many}, rest {rest} after each" if rest else many


# -----------------------------------------------------------------------------
# Last time, placeholders
# -----------------------------------------------------------------------------
def past_by_slug(
    sessions: Iterable[dict], slugs: Iterable[str], keep: int = 4
) -> Dict[str, List[dict]]:
    """For each slug, the last few times it was logged, newest first: its done sets, what they
    were aiming for, the day, and whether it was a program's easy week. `sessions` must come
    newest first."""
    wanted = {s for s in slugs if s}
    out: Dict[str, List[dict]] = {}
    for sess in sessions:
        seen = set()  # an exercise that's in a workout twice: its first sets, the fresh ones
        for item in sess.get("items") or []:
            slug = item.get("slug")
            rows = done_rows(item) if slug in wanted and slug not in seen else []
            if not rows or len(out.get(slug, [])) >= keep:
                continue
            seen.add(slug)
            out.setdefault(slug, []).append(
                {
                    "rows": rows,
                    "reps": item.get("reps") or "",
                    "sets": item.get("sets_target"),
                    "date": session_day(sess),
                    "easy": bool((sess.get("source") or {}).get("easy")),
                }
            )
    return out


def session_day(session: dict) -> dt.date:
    try:
        return dt.date.fromisoformat(session.get("local_date") or "")
    except ValueError:
        when = session.get("finished_at") or session.get("started_at")
        return when.date() if when else dt.date.min


def last_rows(past: Optional[List[dict]]) -> Optional[List[dict]]:
    """The sets of the last time, of what `past_by_slug` found for an exercise."""
    return past[0]["rows"] if past else None


def todays_plan(
    item: dict,
    doc: Optional[dict],
    past: Optional[List[dict]],
    units: str,
    day: dt.date,
    easy: bool = False,
) -> Optional[dict]:
    """What to lift today (progression.py), with the line that says so, or None."""
    if (item.get("kind") or "weight_reps") != "weight_reps" or not past:
        return None
    if "assisted" in (item.get("slug") or ""):  # more weight is more help there
        return None
    plan = progression.today(
        item.get("reps") or "",
        past,
        equipment_keys(doc) if doc else set(),
        norm_units(units) == "metric",
        from_kg(1, units),
        day,
        easy,
    )
    if plan:
        weight = f"{show_number(plan['weight'])} {unit_label(units)}"
        plan["text"] = progression.text(plan, weight)
    return plan


TARGET_NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)?")
TARGET_RANGE_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:[-–—]|to)\s*(\d+(?:[.,]\d+)?)")


def suggested_value(target: str, kind: str) -> str:
    """What a blank tick logs: the middle of the suggested range ('8–12' -> '10', '8–10' ->
    '9', '30–45 s' -> '40', '15–20 min' -> '18'), or the number itself ('5'). Empty
    when the target has no number ('AMRAP') or is in the wrong unit for the exercise (a time
    on a reps exercise)."""
    text = (target or "").replace(" each side", "").strip().lower()
    if kind in ("reps", "weight_reps") and is_timed(text):
        return ""
    m = TARGET_RANGE_RE.search(text)
    if m:
        low, high = (float(x.replace(",", ".")) for x in m.groups())
        mid = (min(low, high) + max(low, high)) / 2
    else:
        single = TARGET_NUMBER_RE.search(text)
        if not single:
            return ""
        mid = float(single.group(0).replace(",", "."))
    if mid <= 0:
        return ""
    if kind in ("seconds", "weight_seconds"):
        return str(int(5 * round(mid / 5)) if mid >= 20 else int(round(mid)))
    if kind == "minutes":
        return str(int(mid + 0.5))
    return str(int(mid))  # reps: the lower middle (8–11 -> 9), never more than suggested


COUNT_WORDS = {"reps": "reps", "seconds": "sec", "minutes": "min"}


def count_hint(target: str, kind: str) -> str:
    """The gray text in an empty count box: the range to aim for, without its unit
    ('8–10', '30–45'), or '' when the target has no usable number."""
    if not suggested_value(target, kind):
        return ""
    m = TARGET_RANGE_RE.search(target)
    return f"{m.group(1)}–{m.group(2)}" if m else TARGET_NUMBER_RE.search(target).group(0)


def placeholders(
    item: dict, last: Optional[List[dict]], units: str, plan: Optional[dict] = None
) -> List[dict]:
    """Per row: what a blank tick logs, and `hint`, the gray text in the empty count box.

    The box shows the range ('8–10') and a tick logs its middle (9). With no range to go by
    (AMRAP, an exercise they added) it shows and logs last time's number. The weight is the
    last one logged in this workout, else today's (`todays_plan`), else last time's. While the
    weight stays, a tick logs one rep more than last time: that's the plan for today."""
    target = (item.get("reps") or "").replace(" each side", "")
    kind = item.get("kind") or "weight_reps"
    count = COUNT_FIELD[kind]
    suggested = suggested_value(target, kind)
    hint = count_hint(target, kind)
    today = None
    out = []
    for i, done in enumerate(item.get("rows") or []):
        prev = (last[i] if i < len(last) else last[-1]) if last else {}
        prev = prev if prev.get(count) else {}
        row = {"weight": "", "reps": "", "seconds": "", "minutes": ""}
        if kind in WEIGHTED_KINDS:
            kg = today if today is not None else prev.get("weight_kg")
            row["weight"] = show_weight(kg, units)
            if plan and today is None:
                row["weight"] = show_number(plan["weight"])
        row[count] = suggested or show_number(prev.get(count))
        if plan and plan["why"] == "again":
            got = plan["got"][min(i, len(plan["got"]) - 1)]
            row[count] = str(min(plan["aim"], max(int(row[count]), got + 1)))
        row["hint"] = hint or row[count] or ("" if is_timed(target) else target)
        row["hint"] = row["hint"] or COUNT_WORDS[count]
        row["from_history"] = bool(prev)
        out.append(row)
        if done.get("done") and done.get("weight_kg") is not None:
            today = done["weight_kg"]
    return out


def kind_of_rows(rows: List[dict], kind: str) -> str:
    """How these sets were counted when they were logged: `kind`, unless they hold another
    number (a carry logged in reps before it was timed)."""
    if not rows or rows[0].get(COUNT_FIELD[kind]):
        return kind
    weighted = any(r.get("weight_kg") is not None for r in rows)
    if rows[0].get("reps"):
        return "weight_reps" if weighted else "reps"
    if rows[0].get("seconds"):
        return "weight_seconds" if weighted else "seconds"
    return "minutes" if rows[0].get("minutes") else kind


def last_time_text(item: dict, last: Optional[List[dict]], units: str) -> str:
    """'135 lb × 10, 9, 8' when every set used the same weight, else each set in full."""
    if not last:
        return ""
    kind = kind_of_rows(last, item.get("kind") or "weight_reps")
    weights = {r.get("weight_kg") for r in last}
    if kind in WEIGHTED_KINDS and len(weights) == 1 and None not in weights and len(last) > 1:
        counts = ", ".join(str(r.get(COUNT_FIELD[kind])) for r in last)
        weight = f"{show_weight(last[0]['weight_kg'], units)} {unit_label(units)}"
        return f"{weight} × {counts}" if kind == "weight_reps" else f"{weight} for {counts} s"
    return ", ".join(show_row(r, kind, units) for r in last)


# -----------------------------------------------------------------------------
# Finishing, history
# -----------------------------------------------------------------------------
def last_activity(session: dict) -> Optional[dt.datetime]:
    times = [session.get("updated_at"), session.get("started_at")]
    for item in session.get("items") or []:
        times += [r.get("at") for r in item.get("rows") or [] if r.get("at")]
    times = [t for t in times if t]
    return max(times) if times else None


def is_stale(session: dict, now: dt.datetime) -> bool:
    last = last_activity(session)
    return bool(last and now - last > STALE_AFTER)


def has_logged(session: dict) -> bool:
    return any(done_rows(item) for item in session.get("items") or [])


def finished_at_for_stale(session: dict) -> Optional[dt.datetime]:
    """A stale workout ends at its last logged set."""
    times = [
        r.get("at") for item in session.get("items") or [] for r in done_rows(item) if r.get("at")
    ]
    return max(times) if times else last_activity(session)


def summary(session: dict) -> dict:
    sets = exercises = reps = 0
    volume = 0.0
    for item in session.get("items") or []:
        rows = done_rows(item)
        if rows:
            exercises += 1
        sets += len(rows)
        for r in rows:
            reps += int(r.get("reps") or 0)
            if r.get("weight_kg") is not None and r.get("reps"):
                volume += float(r["weight_kg"]) * int(r["reps"])
    start = session.get("started_at")
    end = session.get("finished_at") or last_activity(session)
    minutes = int(round((end - start).total_seconds() / 60)) if start and end else 0
    return {
        "sets": sets,
        "exercises": exercises,
        "reps": reps,
        "volume_kg": round(volume, 1),
        "minutes": max(0, minutes),
    }


def show_volume(kg: float, units: str) -> str:
    value = from_kg(kg, units)
    return f"{value:,.0f} {unit_label(units)}"


def show_duration(minutes: int) -> str:
    if minutes < 1:
        return "<1 min"
    if minutes < 60:
        return f"{minutes} min"
    return f"{minutes // 60} h {minutes % 60:02d} min"


# -----------------------------------------------------------------------------
# Saved workouts (`saved_workouts`): a named list of exercises with sets, reps, rest
#     {viewer_id, title, items: [{key, slug, name, group, kind, sets, reps, rest}],
#      created_at, updated_at, last_done_at}
# -----------------------------------------------------------------------------
MAX_SAVED = 50
NEW_TITLE = "New workout"
TITLE_MAX = 60
REPS_MAX = 24
REST_OPTIONS = ("", "30s", "45s", "60s", "75s", "90s", "2 min", "2 min 30s", "3 min")


def saved_item_from(item: dict) -> dict:
    """A workout item (a session's, or one made by make_item) as a saved item."""
    rows = item.get("rows")
    sets = len(rows) if rows else item.get("sets") or item.get("sets_target") or DEFAULT_SETS
    return {
        "key": item.get("key") or new_key(),
        "slug": item.get("slug") or "",
        "name": item.get("name") or "Exercise",
        "group": item.get("group") or "",
        "kind": item.get("kind") or "weight_reps",
        "sets": max(1, min(MAX_ROWS, int(sets))),
        "reps": (item.get("reps") or "")[:REPS_MAX],
        "rest": item.get("rest") or "",
    }


def saved_items_from_session(session: dict) -> List[dict]:
    """Every exercise of a workout, with the number of sets it ended up with."""
    return [saved_item_from(it) for it in (session.get("items") or [])][:MAX_ITEMS]


def items_from_saved(saved: dict, docs: Dict[str, dict]) -> List[dict]:
    """A saved workout -> workout items. The current exercise doc is used when it still
    exists (fresh name, image, kind); otherwise the saved snapshot stands."""
    items = []
    for s in saved.get("items") or []:
        doc = docs.get(s.get("slug") or "")
        item = make_item(
            doc,
            name=s.get("name") or "",
            sets=s.get("sets"),
            reps=s.get("reps") or "",
            rest=s.get("rest") or "",
        )
        if not doc:
            item.update(slug="", group=s.get("group") or "", kind=s.get("kind") or "weight_reps")
        items.append(item)
    return items[:MAX_ITEMS]


def new_saved(viewer_id: str, title: str, items: List[dict], now: dt.datetime) -> dict:
    return {
        "viewer_id": viewer_id,
        "title": clean_title(title) or "My workout",
        "items": items[:MAX_ITEMS],
        "created_at": now,
        "updated_at": now,
    }


def clean_title(raw: Optional[str]) -> str:
    return " ".join((raw or "").split())[:TITLE_MAX]


def clean_sets(raw: Optional[str], default: int = DEFAULT_SETS) -> int:
    try:
        return max(1, min(MAX_ROWS, int(str(raw or "").strip())))
    except ValueError:
        return default


def clean_reps(raw: Optional[str]) -> str:
    return " ".join((raw or "").split())[:REPS_MAX]


def clean_rest(raw: Optional[str]) -> str:
    return raw if raw in REST_OPTIONS else ""


def edited(item: dict, sets, reps: Optional[str], rest: Optional[str]) -> dict:
    """What someone typed for a saved exercise. A rest that isn't one of the choices (a
    program's own) stays as long as it isn't changed."""
    return {
        "sets": clean_sets(sets, item.get("sets") or DEFAULT_SETS),
        "reps": clean_reps(reps),
        "rest": rest if rest and rest == item.get("rest") else clean_rest(rest),
    }


def estimate_minutes(items: Iterable[dict]) -> int:
    """About how long a saved workout takes (sets × work + rest, plus a warm-up)."""
    rows = [{"sets": it.get("sets") or 0, "rest": it.get("rest") or "0s"} for it in items]
    return program_content.estimate_minutes(rows) if rows else 0


def move(items: List[dict], key: str, step: int) -> List[dict]:
    """Move the item with `key` one place up (-1) or down (+1)."""
    out = list(items)
    for i, it in enumerate(out):
        if it.get("key") == key:
            j = i + step
            if 0 <= j < len(out):
                out[i], out[j] = out[j], out[i]
            break
    return out


def ordered(items: List[dict], keys: Sequence[str]) -> List[dict]:
    """The items in the order of their keys, after a drag; one that isn't named goes last."""
    place = {key: n for n, key in enumerate(keys)}
    return sorted(items, key=lambda it: place.get(it.get("key"), len(place)))


# -----------------------------------------------------------------------------
# Swapping an exercise
# -----------------------------------------------------------------------------
def _kind_family(doc: dict) -> str:
    k = sb.kind(doc)
    return "lift" if k in ("compound", "isolation") else k


def alternatives(
    doc: Optional[dict],
    library: Iterable[dict],
    exclude: Iterable[str] = (),
    level: str = sb.DEFAULT_LEVEL,
    limit: int = 8,
    at_least: int = 0,
) -> List[dict]:
    """Exercises that can stand in for `doc`: same main muscle group and the same kind
    (a lift for a lift, a hold for a hold). Closest first: the same exercise with other
    equipment (any "Bench Press"), then the same movement, the same way of loading it
    (weights for weights), then the best fit for the level. Exercises already in the
    workout are left out. With fewer than `at_least` of those, the next best join them:
    anything that trains the same muscles (a squat for a wall sit)."""
    if not doc:
        return []
    group = primary_group(doc)
    family = _kind_family(doc)
    movement = doc.get("movement")
    family_stem = sb.stem(doc.get("name"))
    loading = input_kind(doc)
    level = sb.norm_level(level)
    skip = set(exclude) | {doc.get("slug")}
    picks = []
    for cand in library:
        if cand.get("slug") in skip or primary_group(cand) != group:
            continue
        if _kind_family(cand) != family:
            continue
        fit = sb.LEVEL_FIT[level].get(cand.get("level") or "Beginner", 1.0)
        if fit is None:
            continue
        score = (
            sb.stem(cand.get("name")) != family_stem,
            cand.get("movement") != movement,
            input_kind(cand) != loading,
            sb.kind(cand) != sb.kind(doc),
            fit,
        )
        picks.append((score, cand.get("name") or "", cand))
    picks.sort(key=lambda p: (p[0], p[1]))
    out = [p[2] for p in picks[:limit]]
    if len(out) < min(at_least, limit):
        have = skip | {d.get("slug") for d in out}
        wider = _same_muscles(doc, [c for c in library if c.get("slug") not in have], level)
        out += wider[: min(at_least, limit) - len(out)]
    return out


def _same_muscles(doc: dict, library: Iterable[dict], level: str) -> List[dict]:
    """Exercises that share muscles with `doc`, the most shared first. Stretches only
    stand in for stretches, and cardio for cardio."""
    closed = ("stretch", "cardio")
    family = _kind_family(doc)
    muscles = doc.get("muscles") or {}
    primary = set(muscles.get("primary") or [])
    every = primary | set(muscles.get("secondary") or [])
    picks = []
    for cand in library:
        other = _kind_family(cand)
        if other != family and (family in closed or other in closed):
            continue
        fit = sb.LEVEL_FIT[level].get(cand.get("level") or "Beginner", 1.0)
        theirs = cand.get("muscles") or {}
        main = set(theirs.get("primary") or [])
        shared = len(main & primary)
        some = len(main & every) + len(set(theirs.get("secondary") or []) & primary)
        if fit is None or not (shared or some):
            continue
        score = (-2 * shared - some, cand.get("movement") != doc.get("movement"), fit)
        picks.append((score, cand.get("name") or "", cand))
    picks.sort(key=lambda p: (p[0], p[1]))
    return [p[2] for p in picks]


def swap_items(items: List[dict], index: int, new_item: dict) -> List[dict]:
    """Put `new_item` in place of items[index]. Sets already logged stay with the old
    exercise (kept with just those sets); the new one gets the sets that were left."""
    out = list(items)
    old = out[index]
    done = done_rows(old)
    total = len(old.get("rows") or [])
    new_item = dict(new_item)
    new_item["swapped_from"] = old.get("name") or ""
    if not done:
        count = max(1, total)
        new_item["rows"] = [{"done": False} for _ in range(count)]
        new_item["sets_target"] = count
        out[index] = new_item
        return out
    left = max(1, total - len(done))
    new_item["rows"] = [{"done": False} for _ in range(left)]
    new_item["sets_target"] = left
    out[index] = dict(old, rows=done, sets_target=len(done))
    out.insert(index + 1, new_item)
    return out


# -----------------------------------------------------------------------------
# Progress: an exercise's history, its bests, and personal bests in a workout
# -----------------------------------------------------------------------------
METRIC_LABELS = {
    "weight_reps": "Heaviest set",
    "reps": "Most reps in a set",
    "seconds": "Longest hold",
    "weight_seconds": "Heaviest set",
    "minutes": "Longest",
}
CHART_POINTS = 12


def epley(kg: float, reps: int) -> float:
    """Estimated one-rep max (Epley). One rep is the weight itself."""
    return kg * (1 + reps / 30) if reps and reps > 1 else kg


def _weighted(rows: Iterable[dict], count: str = "reps") -> List[dict]:
    return [r for r in rows if r.get("weight_kg") is not None and r.get(count)]


def best_set(rows: List[dict], kind: str) -> Optional[dict]:
    """The best done set: heaviest (then more reps, or longer) for weighted sets, else the
    most reps, the longest hold or the longest cardio."""
    rows = [r for r in rows if r.get("done", True)]
    if not rows:
        return None
    count = COUNT_FIELD[kind]
    weighted = _weighted(rows, count) if kind in WEIGHTED_KINDS else []
    if weighted:
        return max(weighted, key=lambda r: (r["weight_kg"], r[count]))
    return max(rows, key=lambda r: r.get(count) or 0)


def top_value(rows: List[dict], kind: str) -> Optional[float]:
    """One number per workout for the chart (in kg for weights)."""
    best = best_set(rows, kind)
    if not best:
        return None
    if kind in WEIGHTED_KINDS and best.get("weight_kg") is not None:
        return float(best["weight_kg"])
    return float(best.get(COUNT_FIELD[kind]) or 0)


def exercise_log(sessions: Iterable[dict], slug: str) -> List[dict]:
    """Each finished workout that logged `slug`: date, kind and the done sets.
    `sessions` come newest first; so does the result."""
    out = []
    for sess in sessions:
        for item in sess.get("items") or []:
            if item.get("slug") != slug:
                continue
            rows = done_rows(item)
            if rows:
                out.append(
                    {
                        "date": sess.get("local_date") or "",
                        "finished_at": sess.get("finished_at"),
                        "kind": item.get("kind") or "weight_reps",
                        "rows": rows,
                        "session_id": str(sess.get("_id") or ""),
                    }
                )
            break
    return out


def _date_label(value: str, fmt: str = "%a %b %d") -> str:
    try:
        return dt.date.fromisoformat(value).strftime(fmt).replace(" 0", " ")
    except (ValueError, TypeError):
        return ""


def exercise_summary(log: List[dict], units: str) -> Optional[dict]:
    """What the exercise page shows: last time, best set, and the chart values."""
    if not log:
        return None
    kind = log[0]["kind"]
    same_kind = [e for e in log if e["kind"] == kind]
    last = log[0]
    every = [r for e in same_kind for r in e["rows"]]
    best = best_set(every, kind)
    best_entry = next((e for e in same_kind if best in e["rows"]), None)
    weighted = _weighted(every) if kind == "weight_reps" else []
    max_e1rm = max((epley(r["weight_kg"], r["reps"]) for r in weighted), default=0)
    points = [(e["date"], top_value(e["rows"], kind)) for e in reversed(same_kind[:CHART_POINTS])]
    points = [(d, v) for d, v in points if v is not None]
    by_weight = kind in WEIGHTED_KINDS and bool(_weighted(every, COUNT_FIELD[kind]))
    to_unit = (lambda kg: from_kg(kg, units)) if by_weight else (lambda v: v)
    return {
        "kind": kind,
        "count": len(log),
        "last_date": _date_label(last["date"]),
        "last_text": last_time_text({"kind": kind}, last["rows"], units),
        "best_text": show_row(best, kind, units) if best else "",
        "best_date": _date_label(best_entry["date"]) if best_entry else "",
        "e1rm": (f"{show_weight(max_e1rm, units)} {unit_label(units)}" if max_e1rm else ""),
        "metric": METRIC_LABELS["weight_reps" if by_weight else COUNT_FIELD[kind]],
        "unit": (
            unit_label(units)
            if by_weight
            else {"seconds": "s", "minutes": "min"}.get(COUNT_FIELD[kind], "reps")
        ),
        "values": [round(to_unit(v), 1) for _, v in points],
        "labels": [_date_label(d, "%b %d") for d, _ in points],
        "entries": [
            {
                "date": _date_label(e["date"]),
                "sets": ", ".join(show_row(r, e["kind"], units) for r in e["rows"]),
                "session_id": e["session_id"],
            }
            for e in log[:CHART_POINTS]
        ],
    }


PR_TYPES = {
    "heaviest": "Heaviest yet",
    "best_set": "Best set yet",
    "reps": "Most reps yet",
    "seconds": "Longest hold yet",
    "minutes": "Longest yet",
}


def personal_bests(items: Iterable[dict], previous: Iterable[dict]) -> List[dict]:
    """New bests in a finished workout, against every earlier workout. An exercise
    logged for the first time sets no "best" (there's nothing to beat yet)."""
    before: Dict[str, List[dict]] = {}
    for sess in previous:
        for it in sess.get("items") or []:
            if it.get("slug"):
                before.setdefault(it["slug"], []).extend(done_rows(it))
    out = []
    for item in items:
        slug, kind = item.get("slug"), item.get("kind") or "weight_reps"
        rows = done_rows(item)
        old = before.get(slug or "")
        if not slug or not rows or not old:
            continue
        pr = was = None
        if kind == "weight_seconds" and _weighted(rows, "seconds"):
            was = best_set(old, kind)
            top = best_set(rows, kind)
            kg, seconds = was.get("weight_kg") or 0, was.get("seconds") or 0
            if top["weight_kg"] > kg + 1e-6:
                pr = ("heaviest", top)
            elif abs(top["weight_kg"] - kg) <= 1e-6 and top["seconds"] > seconds:
                pr = ("seconds", top)
        elif kind == "weight_reps" and _weighted(rows):
            cur, prev = _weighted(rows), _weighted(old)
            heavy = lambda r: (r["weight_kg"], r["reps"])  # noqa: E731
            strong = lambda r: epley(r["weight_kg"], r["reps"])  # noqa: E731
            top, was = max(cur, key=heavy), max(prev, key=heavy, default=None)
            if not was or top["weight_kg"] > was["weight_kg"] + 1e-6:
                pr = ("heaviest", top)
            else:
                best, was = max(cur, key=strong), max(prev, key=strong)
                if strong(best) > strong(was) + 1e-6:
                    pr = ("best_set", best)
        elif kind in ("weight_reps", "reps"):
            top, was = (max(some, key=lambda r: r.get("reps") or 0) for some in (rows, old))
            if (top.get("reps") or 0) > (was.get("reps") or 0):
                pr = ("reps", top)
        elif kind in ("seconds", "weight_seconds", "minutes"):
            count = COUNT_FIELD[kind]
            top, was = (max(some, key=lambda r: r.get(count) or 0) for some in (rows, old))
            if (top.get(count) or 0) > (was.get(count) or 0):
                pr = (count, top)
        if pr:
            numbers = ("weight_kg", "reps", "seconds", "minutes")
            out.append(
                {
                    "slug": slug,
                    "name": item.get("name") or "",
                    "kind": kind,
                    "type": pr[0],
                    "row": {k: v for k, v in pr[1].items() if k in numbers},
                    "was": {k: v for k, v in (was or {}).items() if k in numbers},
                }
            )
    return out


def pr_text(pr: dict, units: str) -> str:
    label = PR_TYPES.get(pr.get("type"), "New best")
    return f"{label}: {show_row(pr.get('row') or {}, pr.get('kind') or 'weight_reps', units)}"
