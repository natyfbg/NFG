"""How full the database is, and an email before it's too late.

The free Atlas plan holds 512 MB, data and indexes together, and it's a hard edge: past it
nothing can be saved, so a workout or a meal would be lost. (Its traffic allowance is far
away: measured on 2026-12-30, about 1.5 MB a week for someone who trains and logs a lot, of
10 GB.) So:

- Admin → Database shows how full it is and what takes the space.
- Once a day each worker looks, away from the visitor. Past each of WARN_AT it emails
  ALERT_EMAIL, once (`notices` in the database remembers).

After moving to a bigger plan, set DB_LIMIT_MB in Render (Atlas Flex: 5120).
"""

from __future__ import annotations

import datetime as dt
import os
import threading
from time import monotonic
from typing import Callable, List, Optional

from flask import render_template
from pymongo.errors import PyMongoError

MB = 1024 * 1024
LIMIT_MB = int(os.getenv("DB_LIMIT_MB") or 512)
WARN_AT = (60, 80, 95)  # percent
LOOK_EVERY = 24 * 3600  # seconds
# Someone who trains three times a week and logs five foods a day, for a year.
YEAR_OF_ONE = 1.5 * MB

NAMES = {
    "training_sessions": "Workouts",
    "food_log": "Food log",
    "weight_log": "Weigh-ins",
    "users": "Accounts",
    "api_tokens": "Phones signed in",
    "workouts": "Exercises",
    "program_items": "Programs, day by day",
    "own_programs": "People's own programs",
    "uploads": "Uploaded pictures",
    "food_lookups": "Foods looked up",
}


def used(db) -> Optional[int]:
    """Bytes that count for the plan, or None when the database won't say."""
    try:
        return int(db.command("atlasSize")["atlasSize"])  # only the small plans know this one
    except (PyMongoError, KeyError, TypeError, ValueError):
        pass
    try:
        said = db.command("dbStats")
        return int(said["dataSize"] + said["indexSize"])
    except (PyMongoError, KeyError, TypeError, ValueError):
        return None


def biggest(db, most: int = 12) -> List[dict]:
    rows = []
    for name in db.list_collection_names():
        try:
            said = db.command("collStats", name)
            size = int(said["size"] + said["totalIndexSize"])
            rows.append({"name": NAMES.get(name, name), "size": size, "count": said["count"]})
        except (PyMongoError, KeyError, TypeError):
            continue
    return sorted(rows, key=lambda r: -r["size"])[:most]


def percent(size: int) -> int:
    return round(100 * size / (LIMIT_MB * MB))


def warn(db, send: Callable[[str, str], bool]) -> bool:
    """Emails when a new mark is passed. The database makes sure only one worker does.
    `send(subject, text)` says whether it went out."""
    size = used(db)
    if size is None:
        return False
    full = percent(size)
    mark = max((m for m in WARN_AT if full >= m), default=0)
    if not mark:
        return False
    claimed = db.notices.update_one(
        {"_id": f"room-{LIMIT_MB}-{mark}"},
        {"$setOnInsert": {"at": dt.datetime.utcnow()}},
        upsert=True,
    )
    if claimed.upserted_id is None:
        return False
    sent = False
    try:
        sent = send(
            f"The database is {full}% full",
            f"{size / MB:.0f} of {LIMIT_MB} MB are used.\n\n"
            "When it's full, nothing new can be saved: no workouts, no food, no accounts. "
            "Before that, move to a bigger plan in Atlas (Flex holds 5 GB) and set "
            "DB_LIMIT_MB in Render to its size.\n\n"
            "What takes the space: Admin, Database.",
        )
    finally:
        if not sent:  # tomorrow again
            db.notices.delete_one({"_id": claimed.upserted_id})
    return sent


def register(app, db, send: Callable[[str, str], bool]) -> None:
    looked = {"at": None}

    def look() -> None:
        try:
            warn(db, send)
        except Exception as e:  # never in anyone's way
            app.logger.warning("Database size not checked: %s", type(e).__name__)

    @app.teardown_request
    def once_a_day(_error=None) -> None:
        if app.testing or (looked["at"] and monotonic() - looked["at"] < LOOK_EVERY):
            return
        looked["at"] = monotonic()
        threading.Thread(target=look, name="database-size", daemon=True).start()

    @app.get("/admin/database")
    def admin_database():
        size = used(db)
        left = max(0, LIMIT_MB * MB - (size or 0))
        return render_template(
            "admin_database.html",
            size=size,
            limit=LIMIT_MB,
            full=percent(size or 0),
            people=int(left / YEAR_OF_ONE / 10) * 10,
            rows=biggest(db) if size is not None else [],
            marks=WARN_AT,
        )
