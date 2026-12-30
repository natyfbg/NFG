"""Building your own program: loading and saving them (`OwnPrograms`, shared by the website and
the app's API) and the website's pages. The rules are in own_programs.py. Once it's saved, a
program opens at /programs/mine-… and every program page, workout and card treats it like the
coach's (app.py: `_find_hub`, `_tracks_for_hub`, `_track_plan`).

Routes (what's being built is in the address, nothing is saved until the button):
    GET  /programs/build         the week, the goal and the weeks (?of=mine-… changes a saved one)
    GET  /programs/build/pick    pick exercises for one day
    GET  /programs/build/mix     the Muscle Mixer for one day
    POST /programs/build/save    save it
    POST /programs/build/delete  delete a saved one and its ticks; finished workouts stay
"""

from __future__ import annotations

import datetime as dt
import logging
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import own_programs as own
import popularity
import progress
import taxonomy as tx
import training as tr
import training_routes as trr
from flask import abort, flash, g, redirect, render_template, request, url_for

log = logging.getLogger(__name__)

GONE = "That program isn't there any more."
NO_DAYS = "Add at least one day first."
FULL = f"You have {own.MAX_OWN} programs of your own. Delete one to build another."
PICK_LIMIT = 40


class OwnError(Exception):
    """Something the person can put right; its text is for them."""


def ensure_indexes(db) -> None:
    try:
        db.own_programs.create_index("slug", unique=True)
        db.own_programs.create_index([("viewer_id", 1), ("updated_at", -1)])
    except Exception as e:  # pragma: no cover - index creation is best effort
        log.warning("own program indexes: %s", e)


def migrate_guest(db, guest: str, member: str) -> None:
    """Guest → member on sign-in: their programs move over with the ticks."""
    db.own_programs.update_many({"viewer_id": guest}, {"$set": {"viewer_id": member}})


class OwnPrograms:
    """The viewer's own programs. `session_items(preset key, level, env)` and
    `mix(groups, level, env)` give (name, workout items) as the rest of the app builds them."""

    def __init__(
        self,
        db,
        *,
        owner_key: Callable[[], str],
        library: Callable[[], List[dict]],
        session_items: Callable[[str, str, str], List[dict]],
        mix: Callable[[Sequence[str], str, str], Tuple[str, List[dict]]],
        clear_progress: Callable[[str, dict], None],
    ):
        self.db = db
        self.owner_key = owner_key
        self.library = library
        self.session_items = session_items
        self.mix = mix
        self.clear_progress = clear_progress

    # ---- loading -------------------------------------------------------------------------
    def docs(self) -> Dict[str, dict]:
        """Every exercise by its slug (once per request)."""
        if not hasattr(g, "_own_docs"):
            g._own_docs = {d["slug"]: d for d in self.library() if d.get("slug")}
        return g._own_docs

    def mine(self) -> List[dict]:
        """The viewer's programs, the last one changed first (one query per request)."""
        owner = self.owner_key()
        cache = g.setdefault("_own_programs", {})
        if owner not in cache:
            found = self.db.own_programs.find({"viewer_id": owner}) if owner else []
            cache[owner] = list(found.sort("updated_at", -1)) if owner else []
        return cache[owner]

    def find(self, slug: Optional[str]) -> Optional[dict]:
        if not own.is_own(slug):
            return None
        return next((d for d in self.mine() if d["slug"] == slug), None)

    def hubs(self) -> List[dict]:
        return [own.hub(d) for d in self.mine()]

    def ticked(self, doc: dict) -> Dict[int, set]:
        """{week: the days that are done}; empty before the first one."""
        done: Dict[int, set] = {}
        rows = self.db.program_day_progress.find(
            {"viewer_id": doc["viewer_id"], "track_slug": doc["slug"]},
            {"week_number": 1, "day_key": 1},
        )
        for row in rows:
            done.setdefault(row.get("week_number"), set()).add(row.get("day_key"))
        return done

    # ---- a draft and what's in it -----------------------------------------------------------
    def draft(self, values, doc: Optional[dict], start: dict) -> dict:
        return own.draft_from(values, own.start_from(doc) if doc else start)

    def _source(self, what: dict, draft: dict, doc: Optional[dict]) -> Optional[dict]:
        """A session, a mix, a saved workout or a kept day: {"name", "kind", "items", …}."""
        docs, env = self.docs(), draft["env"]
        if what.get("env") in tx.ENVIRONMENTS:
            env = what["env"]
        if what["from"] == "keep":
            days = doc["versions"][-1]["days"] if doc else []
            return next((dict(d) for d in days if d["key"] == what["id"]), None)
        if what["from"] == "session":
            preset = tx.SESSION_PRESETS.get(what["preset"])
            if not preset:
                return None
            split = next(s for s in tx.SESSION_SPLITS if s["key"] == preset["split"])
            name = split["label"] if preset["key"] == split["key"] else preset["label"]
            rows = self.session_items(preset["key"], draft["level"], env)
            kind = split["key"] if split["key"] in own.KINDS else ""
            return {"name": name, "kind": kind, "items": own.items_of(rows, docs)}
        if what["from"] == "mix":
            name, rows = self.mix(what["groups"], draft["level"], env)
            return {"name": name, "kind": "", "items": own.items_of(rows, docs)}
        saved = trr.find_saved(self.db, what["id"], self.owner_key())
        if not saved:
            return None
        rows = tr.items_from_saved(saved, docs)
        items = own.items_of(rows, docs, fixed=True)
        title = saved.get("title") or "My workout"
        return {"name": title, "kind": "", "items": items, "yours": True}

    def _day(self, token: str, draft: dict, doc: Optional[dict]) -> Optional[dict]:
        what, docs = own.parse_token(token), self.docs()
        if not what:
            return None
        base = what["base"] if what["from"] == "pick" else what
        day = self._source(base, draft, doc) if base else None
        if what["from"] == "pick":
            day = day or {"name": "", "kind": "", "items": []}
            have = {it["slug"]: it for it in day["items"]}
            new = [docs[s] for s in what["slugs"] if s in docs and s not in have]
            rows = [trr.standard_item(d, draft["level"]) for d in new]
            have.update({it["slug"]: it for it in own.items_of(rows, docs)})
            day["items"] = own.with_roles([have[s] for s in what["slugs"] if s in have], docs)
        if not day or not day["items"]:
            return None
        day["kind"] = day["kind"] or own.kind_of(day["items"], docs)
        day["name"] = day["name"] or own.KINDS[day["kind"]][0]
        return dict(day, token=own.token_of(what), base=own.token_of(base) if base else "")

    def days(self, draft: dict, doc: Optional[dict] = None) -> List[Optional[dict]]:
        """What's on each weekday, Monday first; None is rest."""
        out, docs = [], self.docs()
        for weekday, token in enumerate(draft["days"]):
            day = self._day(token, draft, doc)
            if day:
                day["weekday"] = weekday
                day["rows"] = own.day_plan(day, docs, 1, draft["goal"], draft["level"])
                day["minutes"] = own.minutes_of(day["kind"], day["rows"])
                day["trains"] = own.trains(day["rows"], docs)
            out.append(day)
        return out

    def view(self, draft: dict, doc: Optional[dict] = None) -> dict:
        """The builder, ready to show: the switches, the week, the sets and the tip."""
        docs, week = self.docs(), self.days(draft, doc)
        planned = [d for d in week if d]
        sets = own.weekly_sets([r for d in planned for r in d["rows"]], docs)
        shown = []
        for i, day in enumerate(week):
            row = {"weekday": i, "name": own.DAYS[i], "day": None}
            if day:
                row["day"] = {
                    "token": day["token"],
                    "base": day["base"].replace(":", "~"),
                    "name": day["name"],
                    "color": own.color_of(day["kind"]),
                    "minutes": day["minutes"],
                    "label": "Your workout" if day.get("yours") else f"{day['minutes']} min",
                    "items": [
                        {"slug": it["slug"], "name": (docs.get(it["slug"]) or it)["name"]}
                        for it in day["items"]
                    ],
                }
            shown.append(row)
        done = self.ticked(doc) if doc else {}
        now = own.week_now(doc, done) if done else 1
        return {
            "slug": doc["slug"] if doc else "",
            "title": draft["title"],
            "goal": draft["goal"],
            "weeks": draft["weeks"],
            "level": draft["level"],
            "env": draft["env"],
            "goals": [{"key": k, "label": v["label"]} for k, v in own.GOALS.items()],
            "week_choices": list(own.WEEKS),
            "days": shown,
            "count": len(planned),
            "sets": [
                {
                    "label": area,
                    "color": own.AREAS[area][1],
                    "sets": progress.whole(n),
                    "percent": min(100, round(n * 100 / own.PLENTY)),
                }
                for area, n in sets.items()
            ],
            "tip": own.tip(planned, sets),
            # for one they're in: the week a change starts from (0: not started, or finished)
            "from_week": now if done and now <= doc["weeks"] else 0,
        }

    # ---- saving ----------------------------------------------------------------------------
    def save(self, draft: dict, doc: Optional[dict] = None) -> dict:
        """Save a new program, or a change to one from the week they're in."""
        week = [d for d in self.days(draft, doc) if d]
        if not week:
            raise OwnError(NO_DAYS)
        now, owner = dt.datetime.utcnow(), self.owner_key()
        days, kept = [], set()
        for day in week:
            fresh = {k: day[k] for k in ("weekday", "name", "kind", "items")}
            if day.get("key") and day["key"] not in kept:
                fresh["key"] = day["key"]
                kept.add(day["key"])
            days.append(fresh)
        minutes = round(sum(d["minutes"] for d in week) / len(week))
        fields = {k: draft[k] for k in ("goal", "weeks", "level", "env")}
        if doc is None:
            if len(self.mine()) >= own.MAX_OWN:
                raise OwnError(FULL)
            doc = {"viewer_id": owner, "slug": own.new_slug(), "created_at": now, "versions": []}
            at = 1
        else:
            done = self.ticked(doc)
            at = own.week_now(doc, done) if done else 1
            if at > doc["weeks"] and draft["weeks"] <= doc["weeks"]:
                self.clear_progress(owner, own.track(doc))  # it was finished: another round
                at = 1
            elif at > draft["weeks"]:
                raise OwnError(f"You're in week {at} already, so it can't be shorter than that.")
        taken = {d["title"] for d in self.mine() if d["slug"] != doc["slug"]}
        doc.update(fields, title=_free_title(draft["title"], taken), minutes=minutes)
        doc["updated_at"] = now
        own.set_days(doc, days, at)
        if doc.get("_id"):
            self.db.own_programs.replace_one({"_id": doc["_id"], "viewer_id": owner}, doc)
        else:
            self.db.own_programs.insert_one(doc)
        g.pop("_own_programs", None)
        return doc

    @staticmethod
    def first_day(doc: dict) -> dict:
        """Where "Start week 1" goes."""
        day = own.days_in(doc, 1)[0]["key"]
        return {"level": doc["level"], "env": doc["env"], "day": day}

    def delete(self, doc: dict) -> None:
        self.clear_progress(doc["viewer_id"], own.track(doc))
        self.db.own_programs.delete_one({"_id": doc["_id"]})
        g.pop("_own_programs", None)


def _free_title(title: str, taken: set) -> str:
    """ "My program 2" when there's a "My program" already."""
    n, out = 1, title
    while out in taken:
        n += 1
        out = f"{title[: own.TITLE_MAX - 3]} {n}"
    return out


# -----------------------------------------------------------------------------
# The website
# -----------------------------------------------------------------------------
def register(
    app,
    *,
    programs: OwnPrograms,
    db,
    start: Callable[[], dict],
    session_cards: Callable[[str, str], List[dict]],
    library_for_env: Callable[[str], List[dict]],
    mix_page: Callable[..., str],
    clean_groups: Callable[[List[str]], List[str]],
    with_labels: Callable[[dict], dict],
    exercise_usage: Callable[[], Dict[str, int]] = lambda: {},
    level_choices: Sequence[Tuple[str, str]] = (),
) -> None:
    ensure_indexes(db)

    def opened(values) -> Tuple[dict, Optional[dict]]:
        """(the draft, the saved program it changes)."""
        slug = values.get("of") or ""
        doc = programs.find(slug)
        if slug and not doc:
            abort(404)
        return programs.draft(values, doc, start()), doc

    def state(draft: dict, doc: Optional[dict], **changes) -> dict:
        """What the address keeps: only what isn't already in the program or the start."""
        base = own.start_from(doc) if doc else own.draft_from({}, start())
        out: Dict[str, object] = {"of": doc["slug"]} if doc else {}
        for key in ("title", "goal", "weeks", "level", "env"):
            if changes.get(key, draft[key]) != base[key]:
                out[key] = changes.get(key, draft[key])
        for i in range(7):
            token = changes.get(f"d{i}", draft["days"][i])
            if token != base["days"][i]:
                out[f"d{i}"] = token
        out.update({k: v for k, v in changes.items() if k in ("day", "q", "g") and v})
        return out

    def link(draft: dict, doc: Optional[dict], page: str = "own_build", **changes) -> str:
        return url_for(page, **state(draft, doc, **changes))

    def day_asked() -> int:
        """The weekday a page is about (0 is Monday), or 404."""
        raw = request.args.get("day") or ""
        if raw not in tuple("0123456"):
            abort(404)
        return int(raw)

    def build():
        draft, doc = opened(request.args)
        view = programs.view(draft, doc)
        env, level = draft["env"], draft["level"]
        day = request.args.get("day") or ""
        saved = trr.saved_docs(db, programs.owner_key())
        return render_template(
            "program_build.html",
            v=view,
            doc=doc,
            asked=int(day) if day in tuple("0123456") else None,
            link=lambda **changes: link(draft, doc, **changes),
            fields=state(draft, doc),
            sessions=session_cards(env, level),
            saved=[
                {
                    "id": str(d["_id"]),
                    "title": d.get("title") or "My workout",
                    "count": len(d["items"]),
                    "minutes": tr.estimate_minutes(d["items"]),
                }
                for d in saved
                if d.get("items")
            ],
            days=own.DAYS,
            environments=tx.ENVIRONMENTS,
            level_choices=level_choices,
        )

    def picked(draft: dict, doc: Optional[dict], day: int) -> Tuple[str, List[str]]:
        """What the day starts from and the exercises in it."""
        now = programs.days(draft, doc)[day]
        if not now:
            return "", []
        return now["base"].replace(":", "~"), [it["slug"] for it in now["items"]]

    def pick():
        draft, doc = opened(request.args)
        day = day_asked()
        base, slugs = picked(draft, doc, day)
        q = " ".join((request.args.get("q") or "").split())[:60]
        group = request.args.get("g") if request.args.get("g") in tx.MUSCLE_GROUPS else ""
        pool = library_for_env(draft["env"])
        usage = exercise_usage()

        def to(token_slugs: List[str]) -> str:
            token = f"pick:{base}:{'.'.join(token_slugs)}" if token_slugs else ""
            changes = {f"d{day}": token, "day": str(day), "q": q, "g": group}
            return link(draft, doc, "own_pick", **changes)

        def rows(found: List[dict]) -> List[dict]:
            out = []
            for w in found:
                on = w["slug"] in slugs
                left = [s for s in slugs if s != w["slug"]] if on else slugs + [w["slug"]]
                room = on or len(slugs) < own.MAX_DAY_ITEMS
                out.append({"w": with_labels(dict(w)), "on": on, "href": to(left) if room else ""})
            return out

        sections = []
        if q:
            found = [d for d in pool if popularity.matches(d, q)]
            sections.append(("", popularity.search_sort(found, q, usage)[:PICK_LIMIT]))
        elif group:
            found = [d for d in pool if tr.primary_group(d) == group]
            label = tx.MUSCLE_GROUPS[group]["label"]
            sections.append((label, popularity.sort_docs(found, usage)[:60]))
        else:
            here = {d["slug"]: d for d in pool}
            recent = trr.recent_slugs(db, programs.owner_key())
            late = [here[s] for s in recent if s in here]
            sections.append(("Logged recently", late))
            rest = [d for d in pool if d["slug"] not in recent]
            sections.append(("Popular", popularity.sort_docs(rest, usage)[:PICK_LIMIT]))
        return render_template(
            "program_build_pick.html",
            day_name=own.DAYS[day],
            day=day,
            q=q,
            group=group,
            count=len(slugs),
            sections=[{"title": t, "rows": rows(found)} for t, found in sections if found],
            fields={
                k: v for k, v in state(draft, doc, day=str(day)).items() if k not in ("q", "g")
            },
            done=link(draft, doc),
            groups=[
                (k, m["label"], m["color"], link(draft, doc, "own_pick", day=str(day), g=k))
                for k, m in tx.MUSCLE_GROUPS.items()
                if k != "full_body"
            ],
            all_url=link(draft, doc, "own_pick", day=str(day)),
        )

    def mix():
        draft, doc = opened(request.args)
        day = day_asked()
        groups = clean_groups((request.args.get("g") or "").split("."))

        def to(keys: List[str]) -> str:
            return link(draft, doc, "own_mix", day=str(day), g=".".join(keys))

        add = link(draft, doc, **{f"d{day}": f"mix:{'.'.join(groups)}"}) if groups else ""
        adding = {"day": own.DAYS[day], "href": add, "back": link(draft, doc)}
        return mix_page(groups, draft["env"], draft["level"], to, adding)

    def save():
        draft, doc = opened(request.form)
        try:
            made = programs.save(draft, doc)
        except OwnError as e:
            flash(str(e), "warning")
            return redirect(link(draft, doc))
        if doc:
            flash("Your program is saved.", "success")
            return redirect(url_for("program_detail", slug=made["slug"]))
        args = programs.first_day(made)
        return redirect(
            url_for("program_hub_week_detail", hub_slug=made["slug"], week_number=1, **args)
        )

    def delete():
        doc = programs.find(request.form.get("of"))
        if doc:
            programs.delete(doc)
            flash(
                f"{doc['title']} is deleted. The workouts you finished are still there.", "success"
            )
        return redirect(url_for("programs_index"))

    app.add_url_rule("/programs/build", "own_build", build)
    app.add_url_rule("/programs/build/pick", "own_pick", pick)
    app.add_url_rule("/programs/build/mix", "own_mix", mix)
    app.add_url_rule("/programs/build/save", "own_save", save, methods=["POST"])
    app.add_url_rule("/programs/build/delete", "own_delete", delete, methods=["POST"])
