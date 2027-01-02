"""The coach's workouts: one day each, made by Nate and ready to start ("I want to basically
publish new workouts that i tried"). He builds one like anyone builds a saved workout, and as
an admin he can publish it: for everyone, at /coach/<slug>, on Train, and as Coach's Picks on
Home.

A document (`coach_workouts`):
    {slug, title, note, level: "" | "intermediate" | "advanced", place: "gym" | "home",
     items: [like a saved workout's], saved_id: the workout it was published from,
     status: "published" | "off", published_at, updated_at}

`saved_id` lets him change his own copy and publish again: same address, same place in the
list. Taking one back keeps the document, so publishing it again keeps its address. Someone who
saved one has a copy of their own (training.py), which stays.
"""

from __future__ import annotations

import datetime as dt
import random
from time import monotonic
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

import next_up
import startup
import training as tr
import training_routes
from flask import abort, flash, g, redirect, render_template, request, url_for
from program_content import slugify

LEVELS = {"": "All levels", "intermediate": "Intermediate", "advanced": "Advanced"}
PLACES = {"gym": "Gym", "home": "Home"}
NOTE_MAX = 280
NEW_DAYS = 10  # how long a card says "New"
CACHE_SECONDS = 30  # each server worker looks again after this; the admin always sees it at once
LIST_MAX = 200

# The day it is, by the sets for each muscle (next_up.WORKS): the name and the drawing's key.
DAY_NAMES = {
    "push": "Push",
    "pull": "Pull",
    "lower": "Legs",
    "upper": "Upper body",
    "full-body": "Full Body",
    "arms": "Arms",
    "core": "Core",
    "stretch": "Stretching",
}

# "Surprise me": one word of each. Nothing about bodies, weight or pain.
NAME_FIRST = (
    "Iron Red Slow Quiet Heavy Paper Golden Midnight Stone Copper Wild Long Electric Cold "
    "Northern Blue Velvet Silver Early Hidden Amber Steady"
).split()
NAME_SECOND = (
    "Garden Kettle Burner Harbor Thunder Lantern Anchor Engine Ladder River Hammer Comet Tiger "
    "Mountain Orchard Signal Bridge Furnace Falcon Compass Canyon Arrow"
).split()

COACH = "Nate"
NO_ITEMS = "Add an exercise first."
GONE = "That workout isn't there any more."


class CoachError(Exception):
    """Something to tell the coach, in a sentence."""


def ensure_indexes(db) -> None:
    db.coach_workouts.create_index("slug", unique=True)
    db.coach_workouts.create_index([("status", 1), ("published_at", -1)])
    db.coach_workouts.create_index("saved_id")


def random_name(taken: Iterable[str] = (), pick: Callable = random.choice) -> str:
    """Two words nobody has used yet."""
    used = {(t or "").strip().lower() for t in taken}
    name = ""
    for _ in range(50):
        name = f"{pick(NAME_FIRST)} {pick(NAME_SECOND)}"
        if name.lower() not in used:
            break
    return name


def day_of(items: Sequence[dict], docs: Dict[str, dict]) -> str:
    """What kind of day it is ("push"), by the sets for each muscle; "" if it's none of them."""
    kinds = next_up.kinds_of(((it, it.get("sets") or 0) for it in items), docs)
    big = [k for k in ("push", "pull", "lower") if k in kinds]
    if "lower" in big and len(big) > 1:
        return "full-body"
    if len(big) == 2:
        return "upper"
    return (big + kinds + [""])[0]


def clean_note(raw: Optional[str]) -> str:
    return " ".join((raw or "").split())[:NOTE_MAX]


class CoachWorkouts:
    """Finds, lists and publishes them. `library()` are the exercises the viewer may see,
    `picture(doc, big)` an exercise's drawn person ("" if nobody drew it), `color(key)` a
    day's color."""

    def __init__(
        self,
        db,
        *,
        library: Callable[[], List[dict]],
        is_admin: Callable[[], bool],
        picture: Callable[[dict, bool], str],
        color: Callable[[str], str],
        cache: Callable[[], bool] = lambda: True,
    ):
        self.db = db
        self.library = library
        self.is_admin = is_admin
        self.picture = picture
        self.color = color
        self.cache = cache
        self._seen: Tuple[float, Optional[List[dict]]] = (0.0, None)

    # ---- reading -------------------------------------------------------------------------
    def docs(self) -> List[dict]:
        """What's published, the newest first. Kept for a moment: Home asks on every visit."""
        at, found = self._seen
        fresh = self.cache() and monotonic() - at <= CACHE_SECONDS
        if found is not None and fresh and not self.is_admin():
            return found
        if "_coach_docs" not in g:
            query = self.db.coach_workouts.find({"status": "published"})
            g._coach_docs = list(query.sort("published_at", -1).limit(LIST_MAX))
            self._seen = (monotonic(), g._coach_docs)
        return g._coach_docs

    def find(self, slug: Optional[str]) -> Optional[dict]:
        return next((d for d in self.docs() if d["slug"] == slug), None)

    def of_saved(self, saved_id) -> Optional[dict]:
        """What was published from this saved workout, if it's up."""
        return next((d for d in self.docs() if d.get("saved_id") == str(saved_id)), None)

    def card(self, doc: dict, now: Optional[dt.datetime] = None) -> dict:
        """What a card and the page show."""
        by_slug = {d["slug"]: d for d in self.library() if d.get("slug")}
        items = doc.get("items") or []
        day = day_of(items, by_slug)
        seen = [by_slug[it["slug"]] for it in items if it.get("slug") in by_slug]
        lead = next((d for d in seen if self.picture(d, False)), None)
        now = now or dt.datetime.utcnow()
        published = doc.get("published_at") or now
        return {
            "slug": doc["slug"],
            "title": doc.get("title") or "Workout",
            "note": doc.get("note") or "",
            "day": DAY_NAMES.get(day, "Workout"),
            "day_key": day,
            "color": self.color(day),
            "level": LEVELS.get(doc.get("level") or "", LEVELS[""]),
            "place": PLACES.get(doc.get("place") or "", PLACES["gym"]),
            "count": len(items),
            "minutes": tr.estimate_minutes(items),
            "picture": self.picture(lead, False) if lead else "",
            "picture_big": self.picture(lead, True) if lead else "",
            # what the search over everything finds it by (one_search.py)
            "find": " ".join([doc.get("title") or "", DAY_NAMES.get(day, ""), "coach"]).lower(),
            "new": now - published < dt.timedelta(days=NEW_DAYS),
            "published": published,
            "train_key": f"coach:{doc['slug']}",
            "fields": [("from", "coach"), ("slug", doc["slug"])],
        }

    def cards(self, limit: int = 0) -> List[dict]:
        docs = self.docs()
        return [self.card(d) for d in (docs[:limit] if limit else docs)]

    def source(self, slug: Optional[str], lookup: Callable, url: str) -> Optional[tuple]:
        """Start: (title, source, items), like a saved workout."""
        doc = self.find(slug)
        if not doc:
            return None
        slugs = [it.get("slug") for it in doc.get("items") or [] if it.get("slug")]
        source = {
            "kind": "coach",
            "key": f"coach:{doc['slug']}",
            "label": "Coach's workouts",
            "url": url,
            "env": doc.get("place") or "gym",
        }
        return doc.get("title") or "Workout", source, tr.items_from_saved(doc, lookup(slugs))

    # ---- publishing (admins) -------------------------------------------------------------
    def names(self) -> List[str]:
        return [d.get("title") or "" for d in self.db.coach_workouts.find({}, {"title": 1})]

    def new_name(self, mine: Iterable[str] = ()) -> str:
        """ "Surprise me": a name neither published nor among the viewer's own."""
        return random_name([*mine, *self.names()])

    def form_for(self, saved_id: str) -> Optional[dict]:
        """What the Publish sheet on a saved workout starts with; None for anyone but the admin."""
        if not self.is_admin():
            return None
        up = self.of_saved(saved_id)
        return {
            "slug": (up or {}).get("slug") or "",
            "note": (up or {}).get("note") or "",
            "level": (up or {}).get("level") or "",
            "place": (up or {}).get("place") or "gym",
            "levels": list(LEVELS.items()),
            "places": list(PLACES.items()),
            "note_max": NOTE_MAX,
        }

    def _free_slug(self, title: str) -> str:
        base = slugify(title) or "workout"
        slug, n = base, 2
        while self.db.coach_workouts.find_one({"slug": slug}, {"_id": 1}):
            slug, n = f"{base}-{n}", n + 1
        return slug

    def publish(self, saved: dict, form, now: dt.datetime) -> dict:
        """Put a saved workout up for everyone, or what changed since."""
        items = saved.get("items") or []
        if not items:
            raise CoachError(NO_ITEMS)
        drafts = [
            it.get("name") or "An exercise"
            for it in items
            if it.get("slug") and it["slug"] not in self._public_slugs()
        ]
        if drafts:
            raise CoachError(
                f"{drafts[0]} is still a draft, so nobody else can open it. Publish that "
                "exercise first, or take it out."
            )
        level, place = form.get("level") or "", form.get("place") or ""
        fields = {
            "title": saved.get("title") or "Workout",
            "note": clean_note(form.get("note")),
            "level": level if level in LEVELS else "",
            "place": place if place in PLACES else "gym",
            "items": items,
            "status": "published",
            "updated_at": now,
        }
        saved_id = str(saved["_id"])
        old = self.db.coach_workouts.find_one({"saved_id": saved_id})
        if old:
            if old.get("status") != "published":
                fields["published_at"] = now
            self.db.coach_workouts.update_one({"_id": old["_id"]}, {"$set": fields})
            doc = dict(old, **fields)
        else:
            slug = self._free_slug(fields["title"])
            doc = dict(fields, slug=slug, saved_id=saved_id, published_at=now)
            self.db.coach_workouts.insert_one(doc)
        self._forget()
        return doc

    def take_back(self, slug: str, now: dt.datetime) -> bool:
        res = self.db.coach_workouts.update_one(
            {"slug": slug, "status": "published"}, {"$set": {"status": "off", "updated_at": now}}
        )
        self._forget()
        return bool(res.modified_count)

    def _public_slugs(self) -> set:
        """The exercises everyone can open (an admin's library has the drafts too)."""
        return {
            d.get("slug")
            for d in self.library()
            if d.get("publish_status") != "draft" and d.get("active") is not False
        }

    def _forget(self) -> None:
        self._seen = (0.0, None)
        g.pop("_coach_docs", None)


def register(
    app,
    *,
    workouts: CoachWorkouts,
    db,
    owner_key: Callable[[], str],
    exercise_lookup: Callable[[List[str]], Dict[str, dict]],
    locked: Callable[[str], Optional[object]] = lambda back: None,  # second_lock.py
) -> None:
    startup.run("coach indexes", lambda: ensure_indexes(db))
    app.jinja_env.globals["coach_name"] = COACH

    def found_or_404(slug: str) -> dict:
        doc = workouts.find(slug)
        if not doc:
            abort(404)
        return doc

    def coach_list():
        """Every one of them, or one kind of day (?day=push)."""
        cards = workouts.cards()
        days = list(dict.fromkeys((c["day_key"], c["day"]) for c in cards if c["day_key"]))
        picked = request.args.get("day") if request.args.get("day") in dict(days) else ""
        shown = [c for c in cards if not picked or c["day_key"] == picked]
        return render_template("coach_list.html", cards=shown, days=days, picked=picked)

    def coach_workout(slug: str):
        doc = found_or_404(slug)
        items = doc.get("items") or []
        docs = exercise_lookup([it["slug"] for it in items if it.get("slug")])
        mine = workouts.is_admin() and saved_of(doc)
        return render_template(
            "coach_workout.html",
            w=workouts.card(doc),
            items=[dict(it, doc=docs.get(it.get("slug"))) for it in items],
            edit_url=url_for("train_workout", workout_id=doc["saved_id"]) if mine else "",
            can_take_back=workouts.is_admin(),
        )

    def saved_of(doc: dict) -> Optional[dict]:
        return training_routes.find_saved(db, doc.get("saved_id") or "", owner_key())

    def coach_publish(workout_id: str):
        saved = training_routes.find_saved(db, workout_id, owner_key())
        if not workouts.is_admin() or not saved:
            abort(404)
        stop = locked(url_for("train_workout", workout_id=workout_id))
        if stop:
            flash("Type the code first, then publish it again.", "info")
            return stop
        was_up = workouts.of_saved(workout_id)
        try:
            doc = workouts.publish(saved, request.form, dt.datetime.utcnow())
        except CoachError as e:
            flash(str(e), "warning")
            return redirect(url_for("train_workout", workout_id=workout_id))
        flash(
            "Updated for everyone." if was_up else "Published. Everyone can see it now.", "success"
        )
        return redirect(url_for("coach_workout", slug=doc["slug"]))

    def coach_take_back(slug: str):
        if not workouts.is_admin():
            abort(404)
        stop = locked(url_for("coach_workout", slug=slug))
        if stop:
            flash("Type the code first, then take it back again.", "info")
            return stop
        doc = workouts.find(slug)
        if doc and workouts.take_back(slug, dt.datetime.utcnow()):
            flash("Taken back. Nobody else sees it any more.", "info")
            if saved_of(doc):
                return redirect(url_for("train_workout", workout_id=doc["saved_id"]))
        return redirect(url_for("programs_index"))

    for rule, view, methods in (
        ("/coach", coach_list, ["GET"]),
        ("/coach/<slug>", coach_workout, ["GET"]),
        ("/coach/<slug>/off", coach_take_back, ["POST"]),
        ("/train/workouts/<workout_id>/publish", coach_publish, ["POST"]),
    ):
        app.add_url_rule(rule, view.__name__, view, methods=methods)
