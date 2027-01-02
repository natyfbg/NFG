"""Session mode routes: start a workout, log it set by set, finish it, look back.

The rules live in `training.py` (pure). This file loads and saves `training_sessions`
and renders the pages. It knows nothing about programs, sessions or the Mixer: app.py
passes `build_source` (turns a Start form into a title, a source and items) and
`complete_program_day` (marks the program day a workout came from as done).

Routes (all per viewer: a guest's device or a member's account):
    POST /train/start              start from a program day, session, mix or exercise
    GET  /train/session            the workout in progress (the logger)
    POST /train/set                log or undo one set (JSON for the page's script)
    POST /train/rows               add or remove a set row
    POST /train/units              lb / kg
    POST /train/finish             finish → summary
    POST /train/discard            throw the workout in progress away
    GET  /train                    My workouts: in progress, saved workouts, history, saved
    GET  /train/history/<id>       one finished workout
    POST /train/history/<id>/delete
    POST /train/save               save a finished workout, the one in progress, or a
                                   session / Mixer build as a saved workout
    POST /train/workouts/new       a new, empty saved workout
    GET  /train/workouts/<id>      a saved workout: rename, reorder, edit sets/reps/rest
    POST /train/workouts/<id>/edit
    POST /train/workouts/<id>/delete
    GET  /train/pick               find an exercise to add (or to swap in)
    GET  /train/add/<slug>         "Add to workout" from an exercise page
    POST /train/add                add / swap an exercise
    POST /train/remove-item        drop an exercise from the workout in progress
"""

from __future__ import annotations

import datetime as dt
import logging
from collections import Counter
from typing import Callable, Dict, Iterable, List, Optional

import musclecard
import next_up
import nutrition
import popularity
import progress
import training as tr
from bson import ObjectId
from bson.errors import InvalidId
from flask import abort, flash, jsonify, redirect, render_template, request, url_for

log = logging.getLogger(__name__)

UNITS_COOKIE = "nfg_units"
HISTORY_PAGE = 30
LAST_TIME_LOOKBACK = 20
PROGRESS_LOOKBACK = 1500  # finished workouts: about five years of training

ERRORS = {
    "weight_reps": "Enter your reps first.",
    "reps": "Enter your reps first.",
    "seconds": "Enter the seconds first.",
    "weight_seconds": "Enter the seconds first.",
    "minutes": "Enter the minutes first.",
}


def utcnow() -> dt.datetime:
    return dt.datetime.utcnow()


def ensure_indexes(db) -> None:
    try:
        db.training_sessions.create_index([("viewer_id", 1), ("status", 1)])
        db.training_sessions.create_index([("viewer_id", 1), ("finished_at", -1)])
        db.training_sessions.create_index(
            [("viewer_id", 1), ("items.slug", 1), ("finished_at", -1)]
        )
        db.saved_workouts.create_index([("viewer_id", 1), ("updated_at", -1)])
    except Exception as e:  # pragma: no cover - index creation is best effort
        log.warning("training indexes: %s", e)


# -----------------------------------------------------------------------------
# The workout in progress (also used by Home and the guest → member move)
# -----------------------------------------------------------------------------
def _close(db, doc: dict) -> None:
    """End a workout that is being left behind: keep it if a set was logged."""
    if tr.has_logged(doc):
        db.training_sessions.update_one(
            {"_id": doc["_id"], "status": "active"},
            {"$set": {"status": "done", "finished_at": tr.finished_at_for_stale(doc)}},
        )
    else:
        db.training_sessions.delete_one({"_id": doc["_id"], "status": "active"})


def get_active(db, owner: str, now: Optional[dt.datetime] = None) -> Optional[dict]:
    """The viewer's workout in progress. One untouched for 6 hours closes itself here."""
    if not owner:
        return None
    doc = db.training_sessions.find_one(
        {"viewer_id": owner, "status": "active"}, sort=[("started_at", -1)]
    )
    if doc and tr.is_stale(doc, now or utcnow()):
        _close(db, doc)
        return None
    return doc


def sets_progress(items: Iterable[dict]) -> Dict[str, int]:
    done = total = 0
    for item in items:
        d, t = tr.item_progress(item)
        done += d
        total += t
    return {"done": done, "total": total}


def active_card(db, owner: str) -> Optional[dict]:
    """What Home's "Workout in progress" card needs (None when nothing is in progress)."""
    doc = get_active(db, owner)
    if not doc:
        return None
    return {
        "title": doc.get("title") or "Workout",
        "sets": sets_progress(doc.get("items") or []),
        "exercises": len(doc.get("items") or []),
        "source": doc.get("source") or {},
    }


def active_source(db, owner: str) -> Optional[dict]:
    """The source of the workout in progress, so a page can say "Resume" instead of Start."""
    doc = get_active(db, owner)
    return (doc or {}).get("source") if doc else None


def migrate_guest(db, guest: str, member: str) -> None:
    """Guest → member on sign-in: workouts move over. If both have one in progress, the
    member's stays and the guest's is closed (kept in history if it has sets)."""
    if not guest or guest == member:
        return
    if db.training_sessions.find_one({"viewer_id": member, "status": "active"}):
        for doc in list(db.training_sessions.find({"viewer_id": guest, "status": "active"})):
            _close(db, doc)
    db.training_sessions.update_many({"viewer_id": guest}, {"$set": {"viewer_id": member}})
    db.saved_workouts.update_many({"viewer_id": guest}, {"$set": {"viewer_id": member}})


def _local_date_label(value: str) -> str:
    try:
        day = dt.date.fromisoformat(value or "")
    except ValueError:
        return ""
    return day.strftime("%a %b %d").replace(" 0", " ")


def short_date(value: str) -> str:
    """ "2026-12-23" -> "Dec 23", with the year when it isn't this one."""
    try:
        day = dt.date.fromisoformat(value or "")
    except ValueError:
        return ""
    today = nutrition.local_today()
    if day == today:
        return "Today"
    return day.strftime("%b %d" if day.year == today.year else "%b %d, %Y").replace(" 0", " ")


def viewer_units(db, owner: str) -> str:
    """lb or kg: the `nfg_units` cookie, else the macros profile's units, else lb."""
    chosen = request.cookies.get(UNITS_COOKIE)
    if chosen in tr.UNITS:
        return chosen
    profile = db.macro_profiles.find_one({"viewer_id": owner}, {"units": 1}) if owner else None
    return tr.norm_units((profile or {}).get("units"))


def exercise_history(db, owner: str, slug: str) -> Optional[dict]:
    """The viewer's history with one exercise for its page (None if never logged):
    last time, best set, the chart and the last workouts. One indexed query."""
    if not owner or not slug:
        return None
    sessions = (
        db.training_sessions.find(
            {"viewer_id": owner, "status": "done", "items.slug": slug},
            {"items": 1, "local_date": 1, "finished_at": 1},
        )
        .sort("finished_at", -1)
        .limit(40)
    )
    units = viewer_units(db, owner)
    summary = tr.exercise_summary(tr.exercise_log(sessions, slug), units)
    if summary and len(summary["values"]) >= 2:
        unit = summary["unit"]

        def fmt(v: float) -> str:
            return tr.show_number(v)

        summary["chart"] = nutrition.line_chart([summary["values"]], summary["labels"], fmt)
        summary["chart_suffix"] = f" {unit}"
    return summary


# -----------------------------------------------------------------------------
# The steps of a workout, shared by the website routes below and the app's API
# (api.py), so both follow the same rules.
# -----------------------------------------------------------------------------
NOT_IN_WORKOUT = "That exercise isn't in this workout."
NO_SUCH_SET = "That set isn't in this workout."
ENDED = "This workout has already ended."
FULL = f"You have {tr.MAX_SAVED} saved workouts. Delete one to make another."
WORKOUT_FULL = "That workout is full."


def find_saved(db, workout_id: str, owner: str) -> Optional[dict]:
    try:
        oid = ObjectId(workout_id)
    except (InvalidId, TypeError):
        return None
    return db.saved_workouts.find_one({"_id": oid, "viewer_id": owner}) if owner else None


def saved_docs(db, owner: str) -> List[dict]:
    """The caller's saved workouts, the last one changed first."""
    if not owner:
        return []
    return list(db.saved_workouts.find({"viewer_id": owner}).sort("updated_at", -1))


def saved_count(db, owner: str) -> int:
    return db.saved_workouts.count_documents({"viewer_id": owner}) if owner else 0


def saved_is_full(db, owner: str) -> bool:
    return saved_count(db, owner) >= tr.MAX_SAVED


def new_workout(db, owner: str, now: dt.datetime) -> ObjectId:
    """An empty one to build, or the empty one from last time."""
    title = tr.NEW_TITLE
    empty = db.saved_workouts.find_one({"viewer_id": owner, "title": title, "items": []})
    if empty:
        return empty["_id"]
    return db.saved_workouts.insert_one(tr.new_saved(owner, title, [], now)).inserted_id


def own_source(db, form, owner: str, lookup: Callable) -> Optional[tuple]:
    """Start fields that need no session, mix or program: a saved workout, or an empty one."""
    kind = (form.get("from") or "").strip()
    if kind == "empty":
        return "Workout", {"kind": "empty", "key": "", "label": "My workouts"}, []
    saved = find_saved(db, form.get("id") or "", owner) if kind == "saved" else None
    if not saved:
        return None
    slugs = [s.get("slug") for s in saved.get("items") or [] if s.get("slug")]
    wid = str(saved["_id"])
    source = {
        "kind": "saved",
        "key": f"saved:{wid}",
        "label": "My workouts",
        "url": f"/train/workouts/{wid}",
        "id": wid,
    }
    return saved.get("title") or "Workout", source, tr.items_from_saved(saved, lookup(slugs))


def recent_slugs(db, owner: str, limit: int = 12) -> List[str]:
    """The exercises of the last workouts, the newest first."""
    out: List[str] = []
    if not owner:
        return out
    done = db.training_sessions.find({"viewer_id": owner, "status": "done"}, {"items.slug": 1})
    for doc in done.sort("finished_at", -1).limit(10):
        for it in doc.get("items") or []:
            s = it.get("slug")
            if s and s not in out:
                out.append(s)
    return out[:limit]


def same_workout(doc: dict, wid: str) -> bool:
    """A set kept on the phone while offline names its workout; never let it land in a
    newer one that happens to share an exercise key. No id given: the one in progress."""
    wid = (wid or "").strip()
    return not wid or wid == str(doc["_id"])


def item_index(doc: dict, key: str) -> Optional[int]:
    for i, item in enumerate(doc.get("items") or []):
        if item.get("key") == key:
            return i
    return None


def swap_choices(
    item: dict, items: List[dict], pool: List[dict], lookup: Callable, level: str
) -> List[dict]:
    """What can stand in for an exercise of the workout: the session's own hand-picked
    swaps first, then the closest exercises for this setting."""
    here = {it.get("slug") for it in items if it.get("slug")}
    picked = [s for s in item.get("swaps") or [] if s not in here]
    known = lookup([item.get("slug") or ""] + picked)
    out = [known[s] for s in picked if s in known]
    return out + tr.alternatives(
        known.get(item.get("slug")),
        pool,
        here | set(picked),
        level,
        limit=8 - len(out),
        at_least=3,
    )


def standard_item(doc: dict, level: str) -> dict:
    """An exercise on its own, with the sets and reps for this level."""
    sets, reps = tr.parse_scheme(tr.sb.scheme_for(doc, tr.sb.norm_level(level), "main"))
    return tr.make_item(doc, sets=sets, reps=reps, role="main")


def swapped_reps(item: dict, doc: dict, level: str) -> str:
    """The reps stay when both are counted the same way (reps, seconds...)."""
    new = standard_item(doc, level)
    return (item.get("reps") if item.get("kind") == new["kind"] else new["reps"]) or ""


def swap_exercise(
    db, active: dict, key: str, doc: dict, level: str, now: dt.datetime, new_key: str = ""
) -> Optional[dict]:
    """Put `doc` in place of an exercise of the workout in progress and return its item
    (None if that exercise isn't there). Sets already logged stay with the old one.
    `new_key` is the phone's name for the new item: sent twice, it's swapped once."""
    items = list(active.get("items") or [])
    if new_key and item_index(active, new_key) is not None:
        return items[item_index(active, new_key)]
    idx = item_index(active, key)
    if idx is None:
        return None
    old, slug = items[idx], doc.get("slug")
    new = tr.make_item(
        doc,
        sets=len(old.get("rows") or []) or tr.DEFAULT_SETS,
        reps=swapped_reps(old, doc, level),
        rest=old.get("rest") or None,
        role=old.get("role") or "main",
        swaps=[s for s in [old.get("slug")] + (old.get("swaps") or []) if s != slug],
    )
    if new_key:
        new["key"] = new_key
    if old.get("together"):
        new["together"] = old["together"]
    _set_items(db, active, tr.swap_items(items, idx, new), now)
    return new


def _set_items(db, active: dict, items: List[dict], now: dt.datetime) -> None:
    active["items"] = items
    db.training_sessions.update_one(
        {"_id": active["_id"], "status": "active"}, {"$set": {"items": items, "updated_at": now}}
    )


def add_exercise(
    db, active: dict, doc: dict, level: str, now: dt.datetime, new_key: str = ""
) -> Optional[dict]:
    """One more exercise at the end of the workout in progress (None: it's full). `new_key`
    is the phone's name for it: sent twice, it's added once."""
    items = list(active.get("items") or [])
    if new_key and item_index(active, new_key) is not None:
        return items[item_index(active, new_key)]
    if len(items) >= tr.MAX_ITEMS:
        return None
    new = standard_item(doc, level)
    if new_key:
        new["key"] = new_key
    _set_items(db, active, items + [new], now)
    return new


def remove_exercise(db, active: dict, key: str, now: dt.datetime) -> None:
    """Take an exercise out of the workout in progress. One with a set done stays."""
    idx = item_index(active, key)
    if idx is not None and not tr.done_rows(active["items"][idx]):
        _set_items(db, active, [it for it in active["items"] if it.get("key") != key], now)


def start_workout(
    db, owner: str, built, *, replace: bool, now: dt.datetime, local_date: str
) -> tuple:
    """("started", the new workout) | ("same", the one in progress, when it came from the
    same place) | ("conflict", the one in progress, when it didn't and `replace` is off).
    With `replace`, the one in progress is closed first (kept in history if it has sets)."""
    title, source, items = built
    active = get_active(db, owner, now)
    if active:
        same = (active.get("source") or {}).get("key") == source.get("key")
        if not replace:
            return ("same" if same else "conflict"), active
        _close(db, active)
    doc = tr.new_session(owner, title, source, items, now, local_date)
    db.training_sessions.insert_one(doc)
    return "started", doc


def log_set(
    db,
    doc: dict,
    key: str,
    row,
    values,
    units: str,
    now: dt.datetime,
    *,
    undo: bool = False,
    done_at: Optional[dt.datetime] = None,
) -> tuple:
    """Log (or undo) one set of the workout in progress: (item, row) or an error message.
    `done_at` is when the set was done (a set sent later from the phone); it's kept within
    the workout's start and now."""
    idx = item_index(doc, key or "")
    if idx is None:
        return None, NOT_IN_WORKOUT
    item = doc["items"][idx]
    try:
        r = int(row)
    except (TypeError, ValueError):
        r = -1
    rows = item.get("rows") or []
    if not 0 <= r < len(rows):
        return None, NO_SUCH_SET
    if undo:
        new = {"done": False}
    else:
        new = tr.clean_row(item.get("kind") or "weight_reps", values, units)
        if new is None:
            return None, ERRORS.get(item.get("kind"), ERRORS["reps"])
        at = now
        if done_at and doc.get("started_at") and doc["started_at"] <= done_at <= now:
            at = done_at
        new["at"] = at
    db.training_sessions.update_one(
        {"_id": doc["_id"], "status": "active"},
        {"$set": {f"items.{idx}.rows.{r}": new, "updated_at": now}},
    )
    rows[r] = new
    return (item, new), None


def change_rows(db, doc: dict, key: str, action: str, now: dt.datetime) -> Optional[dict]:
    """Add a set row, or remove the last one if it isn't done. The item, or None."""
    idx = item_index(doc, key or "")
    if idx is None:
        return None
    item = doc["items"][idx]
    rows = item.setdefault("rows", [])
    if action == "remove":
        if len(rows) > 1 and not rows[-1].get("done"):
            db.training_sessions.update_one(
                {"_id": doc["_id"]},
                {"$pop": {f"items.{idx}.rows": 1}, "$set": {"updated_at": now}},
            )
            rows.pop()
    elif len(rows) < tr.MAX_ROWS:
        db.training_sessions.update_one(
            {"_id": doc["_id"]},
            {"$push": {f"items.{idx}.rows": {"done": False}}, "$set": {"updated_at": now}},
        )
        rows.append({"done": False})
    return item


def _bests(db, owner: str, items: List[dict], skip_id=None) -> List[dict]:
    """The personal bests in these items, against everything finished before."""
    slugs = [it.get("slug") for it in items if it.get("slug")]
    if not slugs:
        return []
    query = {"viewer_id": owner, "status": "done", "items.slug": {"$in": slugs}}
    if skip_id is not None:
        query["_id"] = {"$ne": skip_id}
    previous = db.training_sessions.find(query, {"items.slug": 1, "items.rows": 1}).limit(400)
    return tr.personal_bests(items, previous)


def _after_finish(db, owner: str, doc: dict, complete_program_day: Callable) -> None:
    """The saved workout's "last done", and the program day ticked."""
    source = doc.get("source") or {}
    if source.get("kind") == "saved" and source.get("id"):
        saved = find_saved(db, source["id"], owner)
        if saved:
            db.saved_workouts.update_one(
                {"_id": saved["_id"]}, {"$set": {"last_done_at": doc["finished_at"]}}
            )
    if source.get("kind") == "program":
        try:
            complete_program_day(owner, source)
        except Exception as e:  # the workout is saved either way
            log.warning("program day completion failed: %s", type(e).__name__)


def finish_workout(
    db, owner: str, doc: dict, now: dt.datetime, complete_program_day: Callable[[str, dict], None]
) -> Optional[dict]:
    """Finish the workout in progress: personal bests, the saved workout's "last done",
    the program day ticked. Nothing logged: it's thrown away and None comes back."""
    if not tr.has_logged(doc):
        db.training_sessions.delete_one({"_id": doc["_id"]})
        return None
    prs = _bests(db, owner, doc.get("items") or [], doc["_id"])
    done = {"status": "done", "finished_at": now, "updated_at": now, "prs": prs}
    db.training_sessions.update_one({"_id": doc["_id"], "status": "active"}, {"$set": done})
    doc.update(done)
    _after_finish(db, owner, doc, complete_program_day)
    return doc


def import_workout(
    db,
    owner: str,
    *,
    client_id: str,
    built: tuple,
    started: dt.datetime,
    finished: dt.datetime,
    local_date: str,
    complete_program_day: Callable[[str, dict], None],
) -> Optional[dict]:
    """A whole workout done on the phone with no signal, saved as finished. `client_id` is
    the phone's name for it: sent twice, it's kept once. When it's the id of a workout the
    server closed on its own (hours without a word from the phone), the phone's sets are
    added to that one. Nothing logged: None."""
    title, source, items = built
    kept = db.training_sessions.find_one({"viewer_id": owner, "client_id": client_id})
    if kept:
        return kept
    if not tr.has_logged({"items": items}):
        return None
    doc = find_done(db, owner, client_id)
    if doc:
        have = {it.get("key"): it for it in doc.get("items") or []}
        for item in items:
            old = have.get(item.get("key"))
            if old is None:
                doc.setdefault("items", []).append(item)
                continue
            rows = old.setdefault("rows", [])
            for i, row in enumerate(item.get("rows") or []):
                if i >= len(rows):
                    rows.append(row)
                elif row.get("done"):
                    rows[i] = row
    else:
        doc = tr.new_session(owner, title, source, items, started, local_date)
    doc.update(
        status="done",
        finished_at=finished,
        updated_at=finished,
        client_id=client_id,
        prs=_bests(db, owner, doc["items"], doc.get("_id")),
    )
    if doc.get("_id") is None:
        db.training_sessions.insert_one(doc)
    else:
        db.training_sessions.replace_one({"_id": doc["_id"], "viewer_id": owner}, doc)
    _after_finish(db, owner, doc, complete_program_day)
    return doc


def past_sets(db, owner: str, slugs: List[str]) -> Dict[str, List[dict]]:
    """The last few times each exercise was logged: "Last time", what to lift today, and what a
    blank tick logs."""
    if not owner or not slugs:
        return {}
    history = (
        db.training_sessions.find(
            {"viewer_id": owner, "status": "done", "items.slug": {"$in": slugs}},
            {
                "items.slug": 1,
                "items.rows": 1,
                "items.reps": 1,
                "items.sets_target": 1,
                "source.easy": 1,
                "local_date": 1,
                "finished_at": 1,
            },
        )
        .sort("finished_at", -1)
        .limit(LAST_TIME_LOOKBACK)
    )
    return tr.past_by_slug(history, slugs)


def plan_for(workout: dict, item: dict, doc: Optional[dict], past, units: str) -> Optional[dict]:
    """What to lift today for one exercise of a workout."""
    easy = bool((workout.get("source") or {}).get("easy"))
    return tr.todays_plan(item, doc, past, units, nutrition.local_today(), easy)


def history_docs(db, owner: str, before: str = "", limit: int = HISTORY_PAGE) -> tuple:
    """Finished workouts, newest first: (docs, the cursor for older ones or "")."""
    query: dict = {"viewer_id": owner, "status": "done"}
    if before:
        try:
            query["finished_at"] = {"$lt": dt.datetime.fromisoformat(before)}
        except ValueError:
            pass
    docs = (
        list(db.training_sessions.find(query).sort("finished_at", -1).limit(limit + 1))
        if owner
        else []
    )
    more = len(docs) > limit
    docs = docs[:limit]
    older = docs[-1]["finished_at"].isoformat() if more and docs else ""
    return docs, older


def progress_view(
    db, owner: str, today: dt.date, units: str, lookup: Callable[[List[str]], Dict[str, dict]]
) -> dict:
    """The Progress tab: every trained day, sets per muscle, personal bests (progress.py).
    Reads only the dates and bests of old workouts, and the ticks of the last four weeks: the
    database's free plan counts every byte."""
    done = {"viewer_id": owner, "status": "done"}
    every = (
        list(
            db.training_sessions.find(done, {"local_date": 1, "prs": 1})
            .sort("finished_at", -1)
            .limit(PROGRESS_LOOKBACK)
        )
        if owner
        else []
    )
    since = dt.datetime.combine(today, dt.time()) - dt.timedelta(days=progress.SPANS["month"] + 1)
    lately = (
        db.training_sessions.find(
            dict(done, finished_at={"$gte": since}),
            {"local_date": 1, "items.slug": 1, "items.group": 1, "items.rows.done": 1},
        )
        if every
        else []
    )
    days = progress.trained_days(every)
    return {
        "total": len(every),
        "days": days,
        "weeks_in_a_row": progress.weeks_in_a_row(days, today),
        "muscles": progress.muscle_sets(list(lately), lookup, today),
        "bests": progress.bests(every, units),
    }


def trained_lately(
    db,
    owner: str,
    today: dt.date,
    lookup: Callable[[List[str]], Dict[str, dict]],
    programs: bool = True,
) -> dict:
    """The days trained in the last four weeks and when each kind of day was last (next_up.py):
    what Home needs for "3 days ago", the week and what's next. `programs=False` saves a query
    for someone who never did a program day."""
    if not owner:
        return {"days": [], "last": {}}
    since = dt.datetime.combine(today, dt.time()) - dt.timedelta(days=next_up.BACK + 1)
    first = (today - dt.timedelta(days=next_up.BACK)).isoformat()
    done = db.training_sessions.find(
        {"viewer_id": owner, "status": "done", "finished_at": {"$gte": since}},
        {"local_date": 1, "items.slug": 1, "items.group": 1, "items.rows.done": 1},
    )
    ticked = {"viewer_id": owner, "local_date": {"$gte": first}}
    days = {"local_date": 1, "day_key": 1}
    ticks = db.program_day_progress.find(ticked, days) if programs else []
    return next_up.lately(done, ticks, lookup)


def find_done(db, owner: str, session_id: str) -> Optional[dict]:
    try:
        oid = ObjectId(session_id)
    except (InvalidId, TypeError):
        return None
    if not owner:
        return None
    return db.training_sessions.find_one({"_id": oid, "viewer_id": owner, "status": "done"})


# -----------------------------------------------------------------------------
# Routes
# -----------------------------------------------------------------------------
def register(
    app,
    *,
    db,
    owner_key: Callable[[], str],
    build_source: Callable,
    complete_program_day: Callable[[str, dict], None],
    exercise_lookup: Callable[[List[str]], Dict[str, dict]],
    is_safe_path: Callable[[str], bool],
    muscle_groups: Dict[str, dict],
    environments: Optional[Dict[str, dict]] = None,
    library_for_env: Optional[Callable[[str], List[dict]]] = None,
    current_env: Optional[Callable[[], str]] = None,
    current_level: Optional[Callable[[], str]] = None,
    saved_items: Optional[Callable[[str], dict]] = None,
    exercise_usage: Optional[Callable[[], Dict[str, int]]] = None,
    day_color: Callable[[str], str] = lambda title: "",
    coach_workouts=None,  # coach.CoachWorkouts: names, and Publish for the admin
) -> None:
    ensure_indexes(db)
    app.add_template_filter(short_date)
    exercise_usage = exercise_usage or (lambda: {})
    environments = environments or {}
    library_for_env = library_for_env or (lambda env: [])
    current_env = current_env or (lambda: "gym")
    current_level = current_level or (lambda: tr.sb.DEFAULT_LEVEL)
    saved_items = saved_items or (lambda owner: {"exercises": [], "programs": []})

    def units() -> str:
        return viewer_units(db, owner_key())

    def wants_json() -> bool:
        return "application/json" in (request.headers.get("Accept") or "")

    def back_to(default: str) -> str:
        nxt = (request.form.get("next") or "").strip()
        return nxt if nxt and is_safe_path(nxt) else default

    def source_url(doc: dict, default: str) -> str:
        url = ((doc or {}).get("source") or {}).get("url") or ""
        return url if url and is_safe_path(url) else default

    def color_for(group: str) -> str:
        return (muscle_groups.get(group) or {}).get("color") or "var(--ink-3, #8a8a80)"

    def workout_color(title: str, items: List[dict]) -> str:
        """The color of a workout's page: its day's ("Push", "Leg day"), else the muscle most
        of its exercises train ("" if there's nothing to go by)."""
        color = day_color(title) if len(items) > 1 else ""
        if color:
            return color
        groups = Counter(it["group"] for it in items if it.get("group") in muscle_groups)
        return color_for(groups.most_common(1)[0][0]) if groups else ""

    def fail(message: str, status: int = 400):
        if wants_json():
            return jsonify({"ok": False, "error": message}), status
        flash(message, "warning")
        return redirect(url_for("train_session"))

    def saved_by_id(workout_id: str, owner: str) -> Optional[dict]:
        return find_saved(db, workout_id, owner)

    def default_item(doc: dict) -> dict:
        return standard_item(doc, current_level())

    # ---- start ---------------------------------------------------------------
    def train_start():
        owner = owner_key()
        if not owner:
            flash("Couldn't start a workout. Please try again.", "warning")
            return redirect(back_to(url_for("train_index")))
        kind = (request.form.get("from") or "").strip()
        if kind in ("saved", "empty"):
            built = own_source(db, request.form, owner, exercise_lookup)
        else:
            built = build_source(request.form)
        if not built or (not built[2] and kind != "empty"):
            flash("That workout has no exercises to log yet.", "warning")
            return redirect(back_to(url_for("train_index")))
        status, doc = start_workout(
            db,
            owner,
            built,
            replace=request.form.get("replace") == "1",
            now=utcnow(),
            local_date=nutrition.local_today().isoformat(),
        )
        if status == "conflict":
            resend = [
                (k, v)
                for k, v in request.form.items(multi=True)
                if k not in ("csrf_token", "replace")
            ]
            return render_template(
                "train_conflict.html",
                active=doc,
                active_sets=sets_progress(doc.get("items") or []),
                active_logged=tr.has_logged(doc),
                new_title=built[0],
                resend=resend,
            )
        return redirect(url_for("train_session"))

    # ---- the logger ----------------------------------------------------------
    def train_session():
        owner = owner_key()
        doc = get_active(db, owner)
        if not doc:
            return redirect(url_for("train_index"))
        u = units()
        items = doc.get("items") or []
        slugs = [it.get("slug") for it in items if it.get("slug")]
        past = past_sets(db, owner, slugs)
        docs = exercise_lookup(slugs)
        view = []
        for item in items:
            before = past.get(item.get("slug"))
            prev = tr.last_rows(before)
            plan = plan_for(doc, item, docs.get(item.get("slug")), before, u)
            done, total = tr.item_progress(item)
            view.append(
                dict(
                    item,
                    doc=docs.get(item.get("slug")),
                    ph=tr.placeholders(item, prev, u, plan),
                    plan=plan,
                    last_text=tr.last_time_text(item, prev, u),
                    done=done,
                    total=total,
                    color=color_for(item.get("group") or ""),
                    shown=[
                        {
                            "weight": tr.show_weight(r.get("weight_kg"), u),
                            "reps": r.get("reps") or "",
                            "seconds": r.get("seconds") or "",
                            "minutes": tr.show_number(r.get("minutes")),
                        }
                        for r in item.get("rows") or []
                    ],
                )
            )
        return render_template(
            "train_session.html",
            workout=doc,
            source_href=source_url(doc, ""),
            items=view,
            color=workout_color(doc.get("title"), items),
            current=tr.current_index(items),
            progress=sets_progress(items),
            units=u,
            unit=tr.unit_label(u),
            started_iso=doc["started_at"].strftime("%Y-%m-%dT%H:%M:%SZ"),
            exit_url=source_url(doc, url_for("train_index")),
        )

    def train_set():
        owner = owner_key()
        doc = get_active(db, owner)
        if not doc or not same_workout(doc, request.form.get("wid") or ""):
            return fail(ENDED, 409)
        u = units()
        logged, error = log_set(
            db,
            doc,
            request.form.get("key") or "",
            request.form.get("row"),
            request.form,
            u,
            utcnow(),
            undo=request.form.get("action") == "undo",
        )
        if error:
            return fail(error)
        item, new = logged
        if not wants_json():
            return redirect(url_for("train_session") + f"#ex-{item['key']}")
        done, total = tr.item_progress(item)
        return jsonify(
            {
                "ok": True,
                "done": bool(new.get("done")),
                "shown": {
                    "weight": tr.show_weight(new.get("weight_kg"), u),
                    "reps": new.get("reps") or "",
                    "seconds": new.get("seconds") or "",
                    "minutes": tr.show_number(new.get("minutes")),
                },
                "item": {"done": done, "total": total},
                "sets": sets_progress(doc["items"]),
                "rest": int(item.get("rest_seconds") or 0) if new.get("done") else 0,
            }
        )

    def train_rows():
        owner = owner_key()
        doc = get_active(db, owner)
        if not doc:
            return redirect(url_for("train_index"))
        item = change_rows(
            db, doc, request.form.get("key") or "", request.form.get("action") or "", utcnow()
        )
        if item is None:
            return redirect(url_for("train_session"))
        return redirect(url_for("train_session") + f"#ex-{item['key']}")

    def train_units():
        chosen = tr.norm_units(request.form.get("units"))
        resp = redirect(back_to(url_for("train_session")))
        resp.set_cookie(
            UNITS_COOKIE, chosen, max_age=60 * 60 * 24 * 365, samesite="Lax", httponly=True
        )
        return resp

    def train_finish():
        owner = owner_key()
        doc = get_active(db, owner)
        if not doc:
            return redirect(url_for("train_index"))
        if finish_workout(db, owner, doc, utcnow(), complete_program_day) is None:
            flash("Nothing was logged, so there was nothing to save.", "info")
            return redirect(source_url(doc, url_for("train_index")))
        return redirect(url_for("train_history_detail", session_id=str(doc["_id"]), done=1))

    def train_discard():
        owner = owner_key()
        doc = get_active(db, owner)
        if doc:
            db.training_sessions.delete_one({"_id": doc["_id"], "status": "active"})
            flash("Workout discarded.", "info")
            return redirect(source_url(doc, url_for("train_index")))
        return redirect(url_for("train_index"))

    # ---- My workouts, history -------------------------------------------------
    def entry(doc: dict, u: str) -> dict:
        s = tr.summary(doc)
        date = _local_date_label(doc.get("local_date") or "")  # "Fri Dec 25"
        return {
            "id": str(doc["_id"]),
            "title": doc.get("title") or "Workout",
            "date": date,
            "weekday": date.split(" ")[0],
            "day": date.split(" ")[2] if date else "",
            "month": (doc.get("local_date") or "")[:7],
            "summary": s,
            "duration": tr.show_duration(s["minutes"]),
            "volume": tr.show_volume(s["volume_kg"], u) if s["volume_kg"] else "",
            "bests": len(doc.get("prs") or []),
        }

    def saved_card(doc: dict) -> dict:
        items = doc.get("items") or []
        last = doc.get("last_done_at")
        return {
            "id": str(doc["_id"]),
            "title": doc.get("title") or "My workout",
            "count": len(items),
            "minutes": tr.estimate_minutes(items),
            "last": last.strftime("%a %b %d").replace(" 0", " ") if last else "",
            "colors": [color_for(it.get("group") or "") for it in items][:8],
        }

    def history_months(owner: str, u: str, before: str = "", limit: int = HISTORY_PAGE):
        docs, older = history_docs(db, owner, before, limit)
        months: List[dict] = []
        for doc in docs:
            e = entry(doc, u)
            label = ""
            try:
                label = dt.date.fromisoformat(e["month"] + "-01").strftime("%B %Y")
            except ValueError:
                pass
            if not months or months[-1]["label"] != label:
                months.append({"label": label, "entries": []})
            months[-1]["entries"].append(e)
        return months, older, bool(older)

    def progress_context(owner: str, u: str) -> dict:
        """The Progress tab: ?month= turns the calendar back, ?span=month is four weeks."""
        today = nutrition.local_today()
        span = request.args.get("span") if request.args.get("span") in progress.SPANS else "week"
        view = progress_view(db, owner, today, u, exercise_lookup)
        month = progress.month_view(view["days"], today, request.args.get("month") or "")
        this_month = today.strftime("%Y-%m")

        def here(anchor: str, **changed) -> str:
            """This tab with one thing changed; what's as usual stays out of the address."""
            args = {"month": month["key"], "span": span, **changed}
            args = {k: v for k, v in args.items() if v not in ("week", this_month)}
            return url_for("train_index", tab="progress", _anchor=anchor, **args)

        slugs = [b["slug"] for b in view["bests"]]
        docs = exercise_lookup(slugs) if slugs else {}
        recent, _, more = history_months(owner, u, limit=3)
        sets = view["muscles"][span]
        return {
            "progress": view,
            "month": month,
            "month_before": here("calendar", month=month["before"]) if month["before"] else "",
            "month_after": here("calendar", month=month["after"]) if month["after"] else "",
            "span": span,
            "spans": [
                ("week", "7 days", here("muscles", span="week")),
                ("month", "4 weeks", here("muscles", span="month")),
            ],
            "sets": sets,
            "most": max((a["sets"] for a in sets["areas"]), default=0),
            "figures": musclecard.level_map(sets["levels"]),
            "bests": [dict(b, doc=docs.get(b["slug"])) for b in view["bests"]],
            "bests_shown": progress.BESTS_SHOWN,
            "recent": [e for m in recent for e in m["entries"]],
            "more_history": more,
        }

    def train_index():
        owner = owner_key()
        u = units()
        tab = request.args.get("tab") or ""
        progress_page = {}
        if tab not in ("workouts", "history", "saved"):
            progress_page = progress_context(owner, u)
            # Nothing finished yet: the page opens on what they can start.
            if tab != "progress" and not progress_page["progress"]["total"]:
                tab = "workouts"
            else:
                tab = "progress"
        active = get_active(db, owner)
        context = {
            "tab": tab,
            "tabs": [
                ("progress", "Progress", url_for("train_index", tab="progress")),
                ("workouts", "Workouts", url_for("train_index", tab="workouts")),
                ("saved", "Saved", url_for("train_index", tab="saved")),
            ],
            "active": active,
            "active_sets": sets_progress((active or {}).get("items") or []),
        }
        if tab == "progress":
            context.update(progress_page)
        elif tab == "workouts":
            saved = saved_docs(db, owner)
            context.update(saved=[saved_card(d) for d in saved], can_add=len(saved) < tr.MAX_SAVED)
        elif tab == "history":
            months, older, _ = history_months(owner, u, request.args.get("before") or "")
            context.update(months=months, older=older)
        else:
            context.update(saved_items(owner))
        return render_template("train_index.html", **context)

    def done_or_404(session_id: str) -> dict:
        doc = find_done(db, owner_key(), session_id)
        if not doc:
            abort(404)
        return doc

    def train_history_detail(session_id: str):
        doc = done_or_404(session_id)
        u = units()
        docs = exercise_lookup([it.get("slug") for it in doc.get("items") or [] if it.get("slug")])
        done_items, skipped = [], []
        for item in doc.get("items") or []:
            rows = tr.done_rows(item)
            view = dict(
                item,
                doc=docs.get(item.get("slug")),
                color=color_for(item.get("group") or ""),
                sets=[tr.show_row(r, item.get("kind") or "weight_reps", u) for r in rows],
            )
            (done_items if rows else skipped).append(view)
        prs = doc.get("prs") or []
        pr_slugs = {p.get("slug") for p in prs}
        for view in done_items:
            view["is_pr"] = view.get("slug") in pr_slugs
        return render_template(
            "train_history_detail.html",
            workout=doc,
            prs=[tr.pr_text(p, u) for p in prs],
            info=entry(doc, u),
            items=done_items,
            color=workout_color(doc.get("title"), doc.get("items") or []),
            skipped=skipped,
            just_done=request.args.get("done") == "1",
            source=doc.get("source") or {},
            source_href=source_url(doc, ""),
        )

    def train_history_delete(session_id: str):
        doc = done_or_404(session_id)
        db.training_sessions.delete_one({"_id": doc["_id"]})
        flash("Workout deleted.", "info")
        return redirect(url_for("train_index"))

    # ---- saved workouts ---------------------------------------------------------
    def train_save():
        owner = owner_key()
        what = request.form.get("what") or ""
        now = utcnow()
        if saved_is_full(db, owner):
            flash(FULL, "warning")
            return redirect(back_to(url_for("train_index", tab="workouts")))
        title, items = "", []
        if what == "current":
            doc = get_active(db, owner)
            if doc:
                title, items = doc.get("title") or "", tr.saved_items_from_session(doc)
        elif what == "source":
            built = build_source(request.form)
            if built:
                title, items = built[0], [tr.saved_item_from(it) for it in built[2]]
        else:
            doc = find_done(db, owner, what)
            if doc:
                title, items = doc.get("title") or "", tr.saved_items_from_session(doc)
        if not items or not owner:
            flash("There was nothing to save.", "warning")
            return redirect(back_to(url_for("train_index", tab="workouts")))
        res = db.saved_workouts.insert_one(tr.new_saved(owner, title, items, now))
        flash("Saved to My workouts. Rename it or change the sets here.", "success")
        return redirect(url_for("train_workout", workout_id=str(res.inserted_id)))

    def train_workout_new():
        owner = owner_key()
        if not owner or saved_is_full(db, owner):
            flash(FULL, "warning")
            return redirect(url_for("train_index", tab="workouts"))
        return redirect(url_for("train_workout", workout_id=str(new_workout(db, owner, utcnow()))))

    def train_workout(workout_id: str):
        saved = saved_by_id(workout_id, owner_key())
        if not saved:
            abort(404)
        items = saved.get("items") or []
        docs = exercise_lookup([it.get("slug") for it in items if it.get("slug")])
        view = [
            dict(it, doc=docs.get(it.get("slug")), color=color_for(it.get("group") or ""))
            for it in items
        ]
        wid = str(saved["_id"])
        return render_template(
            "train_workout.html",
            saved=saved,
            wid=wid,
            items=view,
            color=workout_color(saved.get("title"), items),
            minutes=tr.estimate_minutes(items),
            rest_options=tr.REST_OPTIONS,
            max_items=tr.MAX_ITEMS,
            train_key=f"saved:{wid}",
            train_fields=[("from", "saved"), ("id", wid)],
            is_new=saved.get("title") == tr.NEW_TITLE,
            publishing=coach_workouts.form_for(wid) if coach_workouts else None,
        )

    def train_workout_edit(workout_id: str):
        saved = saved_by_id(workout_id, owner_key())
        if not saved:
            abort(404)
        action = request.form.get("action") or ""
        key = request.form.get("key") or ""
        items = list(saved.get("items") or [])
        title = saved.get("title") or "My workout"
        if action == "rename":
            title = tr.clean_title(request.form.get("title")) or title
        elif action == "surprise":
            mine = [d.get("title") or "" for d in saved_docs(db, owner_key())]
            title = coach_workouts.new_name(mine) if coach_workouts else title
        elif action in ("up", "down"):
            items = tr.move(items, key, -1 if action == "up" else 1)
        elif action == "remove":
            items = [it for it in items if it.get("key") != key]
        elif action == "item":
            for it in items:
                if it.get("key") == key:
                    it.update(tr.edited(it, *map(request.form.get, ("sets", "reps", "rest"))))
        db.saved_workouts.update_one(
            {"_id": saved["_id"]},
            {"$set": {"title": title, "items": items, "updated_at": utcnow()}},
        )
        anchor = f"#it-{key}" if key and action != "remove" else ""
        return redirect(url_for("train_workout", workout_id=workout_id) + anchor)

    def train_workout_delete(workout_id: str):
        saved = saved_by_id(workout_id, owner_key())
        if not saved:
            abort(404)
        db.saved_workouts.delete_one({"_id": saved["_id"]})
        flash("Workout deleted.", "info")
        return redirect(url_for("train_index", tab="workouts"))

    # ---- finding an exercise to add or swap in -----------------------------------
    def search(pool: List[dict], q: str) -> List[dict]:
        """What the search finds (popularity.matches), names that match first."""
        found = [d for d in pool if popularity.matches(d, q)]
        return popularity.search_sort(found, q, exercise_usage())

    def train_pick():
        owner = owner_key()
        to = request.args.get("to") or "session"
        swap = request.args.get("swap") or ""
        q = " ".join((request.args.get("q") or "").split())[:60]
        group = request.args.get("g") if request.args.get("g") in muscle_groups else ""
        active = get_active(db, owner) if to == "session" else None
        saved = None if to == "session" else saved_by_id(to, owner)
        if to == "session" and not active:
            return redirect(url_for("train_index", tab="workouts"))
        if to != "session" and not saved:
            abort(404)
        swap_item = None
        if active and swap:
            idx = item_index(active, swap)
            swap_item = active["items"][idx] if idx is not None else None
        env_arg = request.args.get("env")
        source_env = ((active or {}).get("source") or {}).get("env")
        env = env_arg if env_arg in environments else (source_env or current_env())
        pool = library_for_env(env)
        in_workout = {
            it.get("slug") for it in ((active or saved or {}).get("items") or []) if it.get("slug")
        }
        sections: List[dict] = []
        if q:
            sections.append({"title": "", "docs": search(pool, q)[:50]})
        elif group:
            docs = popularity.sort_docs(
                [d for d in pool if tr.primary_group(d) == group], exercise_usage()
            )
            sections.append({"title": muscle_groups[group]["label"], "docs": docs[:60]})
        else:
            if swap_item and swap_item.get("slug"):
                alts = swap_choices(
                    swap_item, active["items"], pool, exercise_lookup, current_level()
                )
                sections.append({"title": "Good swaps", "docs": alts})
            by_slug = {d.get("slug"): d for d in pool}
            recent = [by_slug[s] for s in recent_slugs(db, owner) if s in by_slug]
            if recent:
                sections.append({"title": "Logged recently", "docs": recent})
        shown = [d.get("slug") for s in sections for d in s["docs"]]
        docs = exercise_lookup(shown)
        for s in sections:
            s["docs"] = [docs[d.get("slug")] for d in s["docs"] if d.get("slug") in docs]
        if to == "session":
            back = url_for("train_session") + (f"#ex-{swap}" if swap else "")
        else:
            back = url_for("train_workout", workout_id=to)

        def link(**changes):
            args = {"to": to, "swap": swap or None, "q": q or None, "g": group or None, "env": env}
            args.update(changes)
            return url_for("train_pick", **{k: v for k, v in args.items() if v})

        return render_template(
            "train_pick.html",
            to=to,
            swap=swap,
            swap_item=swap_item,
            target_title=(active or saved or {}).get("title") or "",
            q=q,
            group=group,
            env=env,
            sections=sections,
            in_workout=in_workout,
            back=back,
            group_links=[
                (k, g["label"], g["color"], link(g=None if k == group else k, q=None))
                for k, g in muscle_groups.items()
            ],
            env_links=[(k, e["label"], link(env=k)) for k, e in environments.items()],
            clear_url=link(q=None, g=None),
        )

    def train_add_menu(slug: str):
        owner = owner_key()
        doc = exercise_lookup([slug]).get(slug)
        if not doc:
            abort(404)
        active = get_active(db, owner)
        saved = saved_docs(db, owner)
        return render_template(
            "train_add.html",
            doc=doc,
            active=active,
            saved=[saved_card(d) for d in saved],
            can_add=len(saved) < tr.MAX_SAVED,
            back=url_for("workout_detail", slug=slug),
        )

    def train_add():
        owner = owner_key()
        slug = request.form.get("slug") or ""
        doc = exercise_lookup([slug]).get(slug)
        to = request.form.get("to") or ""
        if not doc or not owner:
            flash("That exercise couldn't be added.", "warning")
            return redirect(back_to(url_for("train_index")))
        now = utcnow()
        if to == "session":
            active = get_active(db, owner)
            if not active:
                flash("There's no workout in progress.", "warning")
                return redirect(back_to(url_for("train_index")))
            swap = request.form.get("swap") or ""
            new = swap_exercise(db, active, swap, doc, current_level(), now) if swap else None
            if new:
                flash(f"Swapped in {doc.get('name')}.", "success")
            else:
                new = add_exercise(db, active, doc, current_level(), now)
                if not new:
                    flash(WORKOUT_FULL, "warning")
                    return redirect(url_for("train_session"))
            return redirect(url_for("train_session") + f"#ex-{new['key']}")
        item = tr.saved_item_from(default_item(doc))
        if to == "new":
            if saved_is_full(db, owner):
                flash(FULL, "warning")
                return redirect(back_to(url_for("train_index")))
            res = db.saved_workouts.insert_one(tr.new_saved(owner, tr.NEW_TITLE, [item], now))
            flash(f"Added {doc.get('name')} to a new workout.", "success")
            return redirect(url_for("train_workout", workout_id=str(res.inserted_id)))
        saved = saved_by_id(to, owner)
        if not saved:
            abort(404)
        if len(saved.get("items") or []) >= tr.MAX_ITEMS:
            flash(WORKOUT_FULL, "warning")
        else:
            db.saved_workouts.update_one(
                {"_id": saved["_id"]},
                {"$push": {"items": item}, "$set": {"updated_at": now}},
            )
            flash(f"Added {doc.get('name')} to {saved.get('title') or 'your workout'}.", "success")
        return redirect(back_to(url_for("train_workout", workout_id=to)))

    def train_remove_item():
        owner = owner_key()
        active = get_active(db, owner)
        if not active:
            return redirect(url_for("train_index"))
        remove_exercise(db, active, request.form.get("key") or "", utcnow())
        return redirect(url_for("train_session"))

    app.add_url_rule("/train/start", "train_start", train_start, methods=["POST"])
    app.add_url_rule("/train/session", "train_session", train_session)
    app.add_url_rule("/train/set", "train_set", train_set, methods=["POST"])
    app.add_url_rule("/train/rows", "train_rows", train_rows, methods=["POST"])
    app.add_url_rule("/train/units", "train_units", train_units, methods=["POST"])
    app.add_url_rule("/train/finish", "train_finish", train_finish, methods=["POST"])
    app.add_url_rule("/train/discard", "train_discard", train_discard, methods=["POST"])
    app.add_url_rule("/train", "train_index", train_index)
    app.add_url_rule("/train/save", "train_save", train_save, methods=["POST"])
    app.add_url_rule(
        "/train/workouts/new", "train_workout_new", train_workout_new, methods=["POST"]
    )
    app.add_url_rule("/train/workouts/<workout_id>", "train_workout", train_workout)
    app.add_url_rule(
        "/train/workouts/<workout_id>/edit",
        "train_workout_edit",
        train_workout_edit,
        methods=["POST"],
    )
    app.add_url_rule(
        "/train/workouts/<workout_id>/delete",
        "train_workout_delete",
        train_workout_delete,
        methods=["POST"],
    )
    app.add_url_rule("/train/pick", "train_pick", train_pick)
    app.add_url_rule("/train/add/<slug>", "train_add_menu", train_add_menu)
    app.add_url_rule("/train/add", "train_add", train_add, methods=["POST"])
    app.add_url_rule("/train/remove-item", "train_remove_item", train_remove_item, methods=["POST"])
    app.add_url_rule("/train/history/<session_id>", "train_history_detail", train_history_detail)
    app.add_url_rule(
        "/train/history/<session_id>/delete",
        "train_history_delete",
        train_history_delete,
        methods=["POST"],
    )
