"""Admin → People: how many people train, whether they come back, and what they use.

Only totals, worked out from what's already in the database when the page opens: nothing is
collected for it, nobody is named, and the admins' own workouts don't count. "Trained" is a
finished workout or a program day ticked off.
"""

from __future__ import annotations

import datetime as dt
from typing import Callable, Dict, FrozenSet, List, Set

from flask import render_template

WEEKS = 8
USED_DAYS = 90
STAYED = (1, 2, 4)  # weeks
MOST = 12
OWN = "Programs people built themselves"


def monday(day: dt.datetime) -> dt.datetime:
    start = day - dt.timedelta(days=day.weekday())
    return start.replace(hour=0, minute=0, second=0, microsecond=0)


def first_and_last(db, but: Set[str]) -> Dict[str, list]:
    """Everyone who ever trained -> [the first time, the last time]."""
    seen: Dict[str, list] = {}
    for name, match, at in (
        ("training_sessions", {"status": "done"}, "finished_at"),
        ("program_day_progress", {}, "completed_at"),
    ):
        group = {"_id": "$viewer_id", "first": {"$min": f"${at}"}, "last": {"$max": f"${at}"}}
        for row in db[name].aggregate([{"$match": match}, {"$group": group}]):
            who, first, last = row["_id"], row["first"], row["last"]
            if not who or who in but or not first:
                continue
            was = seen.setdefault(who, [first, last])
            seen[who] = [min(was[0], first), max(was[1], last)]
    return seen


def stayed(seen: Dict[str, list], now: dt.datetime) -> List[dict]:
    """Who still trained N weeks after the first time, of those who had the time to (a week
    more than that)."""
    rows = []
    for weeks in STAYED:
        since = dt.timedelta(weeks=weeks)
        had_time = [v for v in seen.values() if v[0] <= now - since - dt.timedelta(weeks=1)]
        still = sum(1 for first, last in had_time if last - first >= since)
        rows.append({"weeks": weeks, "of": len(had_time), "still": still})
    return rows


def by_week(db, but: Set[str], now: dt.datetime) -> List[dict]:
    """The last WEEKS weeks, this one first."""
    start = monday(now) - dt.timedelta(weeks=WEEKS - 1)
    weeks = [
        {"from": start + dt.timedelta(weeks=n), "joined": 0, "workouts": 0, "people": set()}
        for n in range(WEEKS)
    ]

    def week_of(at: dt.datetime) -> dict:
        return weeks[min(WEEKS - 1, max(0, (at - start).days // 7))]

    for user in db.users.find({"created_at": {"$gte": start}}, {"created_at": 1}):
        if f"user:{user['_id']}" not in but:
            week_of(user["created_at"])["joined"] += 1
    done = {"status": "done", "finished_at": {"$gte": start}}
    for row in db.training_sessions.find(done, {"viewer_id": 1, "finished_at": 1}):
        if row.get("viewer_id") not in but:
            week = week_of(row["finished_at"])
            week["workouts"] += 1
            week["people"].add(row.get("viewer_id"))
    ticked = {"completed_at": {"$gte": start}}
    for row in db.program_day_progress.find(ticked, {"viewer_id": 1, "completed_at": 1}):
        if row.get("viewer_id") not in but:
            week_of(row["completed_at"])["people"].add(row.get("viewer_id"))
    return [{**w, "people": len(w["people"])} for w in reversed(weeks)]


def with_something(weeks: List[dict]) -> List[dict]:
    """Without the empty weeks from before there was anybody."""
    busy = [n for n, w in enumerate(weeks) if w["joined"] or w["people"]]
    return weeks[: max(busy, default=0) + 1]


def used(db, but: Set[str], now: dt.datetime, programs: Dict[str, str]) -> dict:
    """What people trained with in the last USED_DAYS days, and the published programs nobody
    started. `programs`: {slug: title}. A program someone built is theirs: no titles."""
    match = {"status": "done", "finished_at": {"$gte": now - dt.timedelta(days=USED_DAYS)}}
    group = {
        "_id": {"kind": "$source.kind", "hub": "$source.hub", "label": "$source.label"},
        "n": {"$sum": 1},
        "who": {"$addToSet": "$viewer_id"},
    }
    rows: Dict[str, dict] = {}
    started = set()
    for found in db.training_sessions.aggregate([{"$match": match}, {"$group": group}]):
        who = set(found["who"]) - but
        if not who:
            continue
        what = found["_id"]
        kind, hub = what.get("kind") or "", what.get("hub") or ""
        if kind == "program":
            name = programs.get(hub, OWN)
            started.add(hub)
        elif kind in ("saved", "empty"):
            name = "Workouts people built themselves"
        else:
            name = what.get("label") or "Workout"
        row = rows.setdefault(name, {"name": name, "kind": kind, "workouts": 0, "who": set()})
        row["workouts"] += found["n"]
        row["who"] |= who
    top = sorted(rows.values(), key=lambda r: (-len(r["who"]), -r["workouts"], r["name"]))
    return {
        "top": [{**r, "people": len(r["who"])} for r in top[:MOST]],
        "own": OWN,
        "never": sorted(title for slug, title in programs.items() if slug not in started),
    }


KINDS = {
    "session": "Session",
    "mix": "Muscle Mixer",
    "program": "Program",
    "coach": "Your workout",
    "exercise": "One exercise",
}


def register(
    app, db, admin_emails: Callable[[], FrozenSet[str]], programs: Callable[[], Dict[str, str]]
) -> None:
    @app.get("/admin/people")
    def admin_people():
        now = dt.datetime.utcnow()
        ours = {"email_lower": {"$in": sorted(admin_emails())}}
        but = {f"user:{u['_id']}" for u in db.users.find(ours, {"_id": 1})}
        seen = first_and_last(db, but)
        week_ago = now - dt.timedelta(days=7)
        return render_template(
            "admin_people.html",
            members=db.users.count_documents({}) - len(but),
            trained=len(seen),
            guests=sum(1 for who in seen if not who.startswith("user:")),
            active=sum(1 for _, last in seen.values() if last >= week_ago),
            weeks=with_something(by_week(db, but, now)),
            stayed=stayed(seen, now),
            used=used(db, but, now, programs()),
            used_days=USED_DAYS,
            kinds=KINDS,
        )
