"""The Progress tab of My workouts: the days someone trained, the muscles they worked and
their personal bests. Sums only: training_routes.py reads the workouts, the website
(templates/_progress.html) and the app (GET /api/v1/progress) show them.

A set counts in full for the muscles an exercise works and half for the ones that help, so a
day of bench presses isn't "no triceps". Cardio and stretches have no sets to count.
"""

from __future__ import annotations

import calendar
import datetime as dt
from typing import Callable, Dict, Iterable, List, Optional

import taxonomy as tx
import training as tr

SPANS = {"week": 7, "month": 28}  # days back, today included
NOT_SETS = ("cardio", "mobility")
AREAS = ("Chest", "Back", "Shoulders", "Arms", "Legs", "Core")
# What "Not trained" may name: the muscles people plan a week around.
WATCHED = """chest back shoulders biceps triceps quads hamstrings glutes calves core""".split()
STEPS = (6, 11)  # sets a week: 1-5 is light, 6-10 is good, 11 and more is a lot
BESTS_SHOWN = 3


def whole(sets: float) -> int:
    """Half sets are for adding up; people see whole ones, and never "0" for something."""
    return max(1, int(sets + 0.5)) if sets else 0


def _day(value: str) -> Optional[dt.date]:
    try:
        return dt.date.fromisoformat(value or "")
    except ValueError:
        return None


def trained_days(sessions: Iterable[dict]) -> Dict[str, str]:
    """{"2026-12-26": the workout's id}, the last one of each day. Newest first, as given."""
    out: Dict[str, str] = {}
    for doc in sessions:
        if _day(doc.get("local_date")):
            out.setdefault(doc["local_date"], str(doc.get("_id") or ""))
    return out


def weeks_in_a_row(days: Iterable[str], today: dt.date) -> int:
    """Weeks (Monday to Sunday) with a workout, back from this one. A week that has only just
    begun doesn't break it."""
    monday = lambda d: d - dt.timedelta(days=d.weekday())  # noqa: E731
    weeks = {monday(d) for d in map(_day, days) if d}
    at, count = monday(today), 0
    if at not in weeks:
        at -= dt.timedelta(days=7)
    while at in weeks:
        count += 1
        at -= dt.timedelta(days=7)
    return count


def month_view(days: Dict[str, str], today: dt.date, asked: str = "") -> dict:
    """One month as weeks of days for the calendar, `asked` as "2026-11" (else this month)."""
    first = _day(f"{asked}-01") or today.replace(day=1)
    first = min(first, today.replace(day=1))
    weeks = []
    for week in calendar.monthcalendar(first.year, first.month):
        row: List[Optional[dict]] = []
        for n in week:
            day = first.replace(day=n) if n else None
            row.append(
                day
                and {
                    "n": n,
                    "date": day.isoformat(),
                    "id": days.get(day.isoformat(), ""),
                    "today": day == today,
                    "ahead": day > today,
                }
            )
        weeks.append(row)
    key = first.strftime("%Y-%m")
    before = (first - dt.timedelta(days=1)).strftime("%Y-%m")
    after = (first + dt.timedelta(days=32)).strftime("%Y-%m")
    oldest = min(days, default=key)[:7]
    return {
        "key": key,
        "label": first.strftime("%B" if first.year == today.year else "%B %Y"),
        "weeks": weeks,
        "count": sum(1 for d in days if d[:7] == key),
        "before": before if before >= oldest else "",
        "after": after if after <= today.strftime("%Y-%m") else "",
    }


def _works(item: dict, doc: Optional[dict]) -> tuple:
    """(the muscles an exercise works, the ones that help). One that's gone from the library
    counts for its group's first muscle."""
    muscles = (doc or {}).get("muscles") or {}
    main = [m for m in muscles.get("primary") or [] if m in tx.MUSCLES]
    if not main:
        main = (tx.MUSCLE_GROUPS.get(item.get("group") or "") or {}).get("muscles", [])[:1]
    helps = [m for m in muscles.get("secondary") or [] if m in tx.MUSCLES and m not in main]
    return main, helps


def muscle_sets(
    sessions: Iterable[dict], lookup: Callable[[List[str]], Dict[str, dict]], today: dt.date
) -> Dict[str, dict]:
    """For each of SPANS: sets per muscle and per area of the body, and what had none."""
    sessions = [s for s in sessions if _day(s.get("local_date"))]
    slugs = {i.get("slug") for s in sessions for i in s.get("items") or [] if i.get("slug")}
    docs = lookup(sorted(slugs)) if slugs else {}
    out = {}
    for span, back in SPANS.items():
        since = today - dt.timedelta(days=back - 1)
        muscles = dict.fromkeys(tx.MUSCLES, 0.0)
        areas = dict.fromkeys(AREAS, 0.0)
        for sess in sessions:
            if not since <= _day(sess["local_date"]) <= today:
                continue
            for item in sess.get("items") or []:
                sets = len(tr.done_rows(item))
                if not sets or item.get("group") in NOT_SETS:
                    continue
                share: Dict[str, float] = {}
                for part, names in zip((1, 0.5), _works(item, docs.get(item.get("slug")))):
                    for m in names:
                        muscles[m] += sets * part
                        share.setdefault(tx.MUSCLES[m]["region"], part)
                for area, part in share.items():
                    areas[area] += sets * part
        weeks = back / 7
        weekly = {m: n / weeks for m, n in muscles.items() if n}
        out[span] = {
            "levels": {m: level(n) for m, n in weekly.items()},
            "areas": sorted(
                ({"label": a, "sets": whole(n / weeks)} for a, n in areas.items() if n),
                key=lambda a: -a["sets"],
            ),
            "missing": [
                {"key": g, "label": tx.MUSCLE_GROUPS[g]["label"]}
                for g in WATCHED
                if not any(muscles[m] for m in tx.MUSCLE_GROUPS[g]["muscles"])
            ],
        }
    return out


def level(sets: float) -> int:
    """0 to 3: how strongly a muscle is coloured in."""
    return (1 + sum(whole(sets) >= step for step in STEPS)) if sets else 0


def _text(pr: dict, units: str) -> str:
    row = pr.get("row") or {}
    if row.get("reps") and row.get("weight_kg") is None:
        return f"{row['reps']} rep{'' if row['reps'] == 1 else 's'}"  # not "× 12" on its own
    return tr.show_row(row, pr.get("kind") or "weight_reps", units)


def _gain(pr: dict, was: Optional[dict], units: str) -> str:
    """ "+10 lb" over the best before it, "" when that isn't one number."""
    row, kind = pr.get("row") or {}, pr.get("type")
    if not was:
        return ""
    if kind == "heaviest" and row.get("weight_kg") and was.get("weight_kg"):
        more = tr.from_kg(row["weight_kg"], units) - tr.from_kg(was["weight_kg"], units)
        return f"+{tr.show_number(round(more, 1))} {tr.unit_label(units)}" if more >= 0.05 else ""
    if kind in ("reps", "seconds", "minutes") and row.get(kind) and was.get(kind):
        more = row[kind] - was[kind]
        word = {"reps": "reps" if more != 1 else "rep", "seconds": "s", "minutes": "min"}[kind]
        return f"+{tr.show_number(more)} {word}" if more > 0 else ""
    return ""


def bests(sessions: Iterable[dict], units: str) -> List[dict]:
    """The latest personal best of every exercise, the newest first. `sessions` come newest
    first; each keeps the bests it set (`training.personal_bests`)."""
    out: List[dict] = []
    at: Dict[str, dict] = {}
    for sess in sessions:
        for pr in sess.get("prs") or []:
            slug = pr.get("slug")
            if not slug:
                continue
            found = at.get(slug)
            if found is None:
                at[slug] = found = {
                    "slug": slug,
                    "name": pr.get("name") or "",
                    "label": tr.PR_TYPES.get(pr.get("type"), "New best"),
                    "text": _text(pr, units),
                    "gain": _gain(pr, pr.get("was"), units),
                    "date": sess.get("local_date") or "",
                    "session_id": str(sess.get("_id") or ""),
                    "_pr": None if "was" in pr else pr,
                }
                out.append(found)
            elif found["_pr"] and pr.get("type") == found["_pr"].get("type"):
                # Workouts from before `was` was kept: the best before it is the one it beat.
                found["gain"] = _gain(found["_pr"], pr.get("row"), units)
                found["_pr"] = None
    for one in out:
        one.pop("_pr")
    return out
