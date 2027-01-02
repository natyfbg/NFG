"""Favorites: whatever somebody gave a heart, one list for the website and the app.

A workout can be a session (Full Push), one of the coach's, or a day of a program; beside them
programs, exercises and recipes. Programs are in `program_favorites`, the rest in `favorites`
(`item_type`, `item_slug`). A session is kept without level and setting: it opens the way they
train now. What it takes to show one is looked up each time (`makers`), so a new name or picture
shows at once and what isn't there any more is left out. Only a program's day takes a whole plan
to look up, so that's kept with the heart (`info`).
"""

from __future__ import annotations

import datetime as dt
from typing import Callable, Dict, List, NamedTuple, Optional

from flask import g
from pymongo.errors import DuplicateKeyError

GROUPS = {
    "workouts": "Workouts",
    "programs": "Programs",
    "exercises": "Exercises",
    "recipes": "Recipes",
}
KINDS = {
    "session": "workouts",
    "coach": "workouts",
    "day": "workouts",
    "program": "programs",
    "exercise": "exercises",
    "recipe": "recipes",
}


class Heart(NamedTuple):
    kind: str
    slug: str
    info: dict
    at: dt.datetime


class Favorites:
    """`makers[kind](slug, info)` is what a list shows of one: title, text, color, picture (or
    drawing), href, and for a workout the Start form (`fields`); None if it isn't there.
    `look_up[kind](slug)` is the `info` to keep with a new heart, None if there's no such thing."""

    def __init__(
        self,
        db,
        *,
        owner_key: Callable[[], str],
        makers: Dict[str, Callable[[str, dict], Optional[dict]]],
        look_up: Dict[str, Callable[[str], Optional[dict]]],
    ):
        self.db, self.owner_key, self.makers, self.look_up = db, owner_key, makers, look_up

    def hearts(self) -> List[Heart]:
        """The newest first, read once per request."""
        if "favorites" not in g:
            owner, found = self.owner_key(), []
            if owner:
                for r in self.db.favorites.find({"viewer_id": owner}):
                    if r.get("item_type") in KINDS and r.get("item_slug"):
                        at = r.get("created_at") or dt.datetime.min
                        found.append(Heart(r["item_type"], r["item_slug"], r.get("info") or {}, at))
                for r in self.db.program_favorites.find({"viewer_id": owner}):
                    if r.get("program_slug"):
                        at = r.get("created_at") or dt.datetime.min
                        found.append(Heart("program", r["program_slug"], {}, at))
            g.favorites = sorted(found, key=lambda h: h.at, reverse=True)
        return g.favorites

    def slugs(self, kind: str) -> List[str]:
        return [h.slug for h in self.hearts() if h.kind == kind]

    def has(self, kind: str, slug: str) -> bool:
        return any(h.kind == kind and h.slug == slug for h in self.hearts())

    def put(self, kind: str, slug: str, on: Optional[bool] = None) -> bool:
        """Give it a heart or take it away (None: the other way round from now). False if
        there's nothing by that name."""
        owner = self.owner_key()
        if kind not in KINDS or not owner:
            return False
        if kind == "program":
            table, key = self.db.program_favorites, {"viewer_id": owner, "program_slug": slug}
        else:
            table = self.db.favorites
            key = {"viewer_id": owner, "item_type": kind, "item_slug": slug}
        if on is None:
            on = not table.find_one(key, {"_id": 1})
        if on:
            look_up = self.look_up.get(kind)
            info = look_up(slug) if look_up else None
            if info is None and (look_up or not self.makers[kind](slug, {})):
                return False
            new = {"created_at": dt.datetime.utcnow(), **({"info": info} if info else {})}
            try:
                table.update_one(key, {"$setOnInsert": new}, upsert=True)
            except DuplicateKeyError:
                pass  # sent twice at once: it's there
        else:
            table.delete_one(key)
        g.pop("favorites", None)
        return True

    def rows(self, *groups: str, limit: int = 0) -> List[dict]:
        """What the lists show, the newest first."""
        out: List[dict] = []
        for h in self.hearts():
            group = KINDS[h.kind]
            row = self.makers[h.kind](h.slug, h.info) if not groups or group in groups else None
            if row:
                out.append({**row, "kind": h.kind, "slug": h.slug, "group": group})
            if limit and len(out) == limit:
                break
        return out

    def shelves(self) -> List[dict]:
        """The page: one shelf per kind of thing, those with something on it."""
        rows = self.rows()
        found = [
            {"key": key, "label": label, "rows": [r for r in rows if r["group"] == key]}
            for key, label in GROUPS.items()
        ]
        return [dict(shelf, count=len(shelf["rows"])) for shelf in found if shelf["rows"]]
