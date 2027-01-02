"""Programs as content files: content/programs/<hub-slug>.yaml.

One file describes a whole program (e.g. the 8 Week Challenge): the phases that
set sets/reps/rest week by week, and for each level the training days with their
exercises. A day lists the gym exercise and, where it needs gym-only equipment, a
named home alternative (`home:`). Nate chooses the swaps; nothing is substituted
automatically. A program made for one place says so (`where: home` or `where: gym`) and
has no swaps. How to write one, and the research behind the numbers: content/PROGRAMS.md.

`expand_program()` turns a file into the database shape the app already uses:
one hub program, one track per level × environment (home / gym / hybrid), one
`program_weeks` row per week and one `program_items` row per exercise. Progress is
keyed by track slug + week number + day key, so re-syncing never loses progress.

The sync never overwrites weeks that were built by hand in Admin unless forced.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import taxonomy as tx
import yaml
from bson.objectid import ObjectId

PROGRAMS_DIR = Path(__file__).resolve().parent / "content" / "programs"

ENVS = ("home", "gym", "hybrid")
ROLES = ("main", "accessory")
# Sets, reps and rest a phase can name besides those two -> which of the two a set counts as
# (that's what is stored). An exercise takes one with `role:`.
EXTRA_ROLES = {
    "heavy": "main",
    "volume": "main",
    "power": "main",
    "hold": "accessory",
    "cardio": "accessory",
    "long": "accessory",
}
ROLE_LABELS = {
    "heavy": "heavy lifts",
    "volume": "volume lifts",
    "power": "power",
    "hold": "holds",
    "cardio": "cardio",
    "long": "long cardio",
}
FOR_GOALS = ("lose_fat", "build_muscle", "recomp")  # what a program is for (`for:`)
QUICK_REST = "15s"  # between the exercises of a superset or a circuit
# A program's Home track assumes the basic home kit (dumbbells, a bench, bands):
# the planner's Hybrid tier. Programs offer Home or Gym only (Nate, 2026-11-16).
HOME_EQUIPMENT = set(tx.ENVIRONMENTS["hybrid"]["equipment"])
WORK_SECONDS_PER_SET = 40  # rough time under tension + setup, for the time estimate
ONE_SIDE = " each side"


class ProgramError(Exception):
    """Raised when program files fail validation. Message lists every problem."""


# -----------------------------------------------------------------------------
# Helpers
# -----------------------------------------------------------------------------
def slugify(text: str) -> str:
    """Same rule as app.slugify, so day keys match the progress records."""
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")


_RANGE_RE = re.compile(r"^(\d+(?:\.\d+)?)\s*(?:[-–—]|to)\s*(\d+(?:\.\d+)?)\s*([a-z]+)$")


def duration_seconds(text: Optional[str]) -> Optional[int]:
    """'90s' -> 90, '2 min' -> 120, '1:30' -> 90, '2–3 min' -> 150; None when it isn't a
    time ('10–12', 'max', '')."""
    text = (text or "").strip().lower()
    m = _RANGE_RE.match(text)
    if m:
        ends = [duration_seconds(f"{n} {m.group(3)}") for n in (m.group(1), m.group(2))]
        return None if None in ends else int(sum(ends) / 2)
    m = re.match(r"^(\d+):(\d{2})$", text)
    if m:
        return int(m.group(1)) * 60 + int(m.group(2))
    m = re.match(r"^(\d+)\s*(?:m|min|mins|minutes?)\s*(\d+)\s*(?:s|sec|secs|seconds?)?$", text)
    if m:
        return int(m.group(1)) * 60 + int(m.group(2))
    m = re.match(r"^(\d+(?:\.\d+)?)\s*(s|sec|secs|seconds?)$", text)
    if m:
        return int(float(m.group(1)))
    m = re.match(r"^(\d+(?:\.\d+)?)\s*(m|min|mins|minutes?)$", text)
    if m:
        return int(float(m.group(1)) * 60)
    return None


def rest_seconds(rest: Optional[str]) -> int:
    """A rest time in seconds; a bare number is seconds, anything unreadable is 60."""
    text = (rest or "").strip()
    if re.match(r"^\d+(?:\.\d+)?$", text):
        return int(float(text))
    found = duration_seconds(text)
    return 60 if found is None else found


def work_seconds(reps: Optional[str]) -> int:
    """How long a set takes: the time it asks for in minutes ("20 min"), else about 40 s,
    and more when each side has its turn."""
    text = reps or ""
    if "min" in text:
        asked = duration_seconds(text.replace(ONE_SIDE, ""))
        if asked:
            return asked
    return 70 if ONE_SIDE in text else WORK_SECONDS_PER_SET


def estimate_minutes(items: List[dict]) -> int:
    """Rough session length: sets × (work + rest), plus 5 minutes to warm up."""
    seconds = 0
    for it in items:
        sets = int(it.get("sets") or 0)
        seconds += sets * (work_seconds(it.get("reps")) + rest_seconds(it.get("rest")))
    return int(round(seconds / 60)) + 5 if seconds else 0


def _home_ok(exercise: dict) -> bool:
    return set(exercise.get("equipment") or []) <= HOME_EQUIPMENT


def _default_role(exercise: dict) -> str:
    holds = "isometric" in (exercise.get("tags") or [])
    compound = exercise.get("mechanics") == "compound" and exercise.get("movement") != "isolation"
    return "main" if compound and not holds else "accessory"


def _phase_for(phases: List[dict], week: int) -> dict:
    for phase in phases:
        if week in phase.get("weeks", []):
            return phase
    return {}


# -----------------------------------------------------------------------------
# Loading and validation
# -----------------------------------------------------------------------------
def _validate_scheme(scheme, where: str, errors: List[str]) -> None:
    if not isinstance(scheme, dict):
        errors.append(f"{where}: must be a mapping with sets, reps and rest")
        return
    if not isinstance(scheme.get("sets"), int) or scheme["sets"] < 1:
        errors.append(f"{where}: sets must be a whole number of 1 or more")
    for key in ("reps", "rest"):
        if not isinstance(scheme.get(key), (str, int)) or not str(scheme.get(key)).strip():
            errors.append(f"{where}: {key} is required")


def validate_program(raw, filename: str, exercises: Dict[str, dict]) -> List[str]:
    errors: List[str] = []
    if not isinstance(raw, dict):
        return [f"{filename}: must be a mapping"]
    for key in ("slug", "title", "weeks", "phases", "levels"):
        if key not in raw:
            errors.append(f"{filename}: missing '{key}'")
    if errors:
        return errors
    if raw["slug"] != Path(filename).stem:
        errors.append(f"{filename}: slug '{raw['slug']}' must match the file name")
    if raw.get("status", "published") not in tx.PUBLISH_STATUSES:
        errors.append(f"{filename}: status must be one of {list(tx.PUBLISH_STATUSES)}")
    accent = raw.get("accent")
    if accent is not None and not (
        isinstance(accent, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", accent)
    ):
        errors.append(f"{filename}: accent must be a colour like '#E07A2E'")
    if raw.get("picture") is not None and raw["picture"] not in exercises:
        errors.append(f"{filename}: picture must be the slug of an exercise")
    order = raw.get("order")
    if order is not None and (not isinstance(order, int) or isinstance(order, bool)):
        errors.append(f"{filename}: order must be a whole number")
    if raw.get("for") is not None and raw["for"] not in FOR_GOALS:
        errors.append(f"{filename}: for must be one of {list(FOR_GOALS)}")
    where_to = raw.get("where")
    if where_to is not None and where_to not in ("home", "gym"):
        errors.append(f"{filename}: where must be home or gym (leave it out for both)")
    weeks = raw["weeks"]
    if not isinstance(weeks, int) or not 1 <= weeks <= 52:
        errors.append(f"{filename}: weeks must be a whole number from 1 to 52")
        return errors

    def check_phases(phases, where):
        if not isinstance(phases, list) or not phases:
            errors.append(f"{where}: phases must be a non-empty list")
            return
        covered: List[int] = []
        for i, phase in enumerate(phases, 1):
            label = f"{where} phase {i}"
            if not isinstance(phase, dict) or not phase.get("name"):
                errors.append(f"{label}: needs a name")
                continue
            if not isinstance(phase.get("weeks"), list) or not phase["weeks"]:
                errors.append(f"{label}: weeks must be a list of week numbers")
                continue
            covered.extend(phase["weeks"])
            for role in ROLES:
                _validate_scheme(phase.get(role), f"{label} {role}", errors)
            for role in EXTRA_ROLES:
                if role in phase:
                    _validate_scheme(phase[role], f"{label} {role}", errors)
            if "quick" in phase and duration_seconds(str(phase["quick"])) is None:
                errors.append(f"{label}: quick must be a time like '15s'")
        if sorted(covered) != list(range(1, weeks + 1)):
            errors.append(f"{where}: phases must cover weeks 1–{weeks} exactly once")

    check_phases(raw["phases"], filename)

    levels = raw["levels"]
    if not isinstance(levels, dict) or not levels:
        errors.append(f"{filename}: levels must be a mapping")
        return errors
    for level, body in levels.items():
        where = f"{filename} {level}"
        if level not in tx.LEVELS:
            errors.append(f"{where}: unknown level (use {list(tx.LEVELS)})")
            continue
        if not isinstance(body, dict) or not isinstance(body.get("days"), list) or not body["days"]:
            errors.append(f"{where}: needs a list of days")
            continue
        if "phases" in body:
            check_phases(body["phases"], where)
        body_phases = body.get("phases") or raw["phases"]
        extras = [
            {r for r in EXTRA_ROLES if r in p} for p in body_phases or [] if isinstance(p, dict)
        ]
        known = set(ROLES) | (set.intersection(*extras) if extras else set())
        labels = set()
        for d, day in enumerate(body["days"], 1):
            dwhere = f"{where} day {d}"
            label = (day or {}).get("label") if isinstance(day, dict) else None
            if not label:
                errors.append(f"{dwhere}: needs a label")
                continue
            if slugify(label) in labels:
                errors.append(f"{dwhere}: label '{label}' is used twice")
            labels.add(slugify(label))
            items = day.get("items")
            if not isinstance(items, list) or not items:
                errors.append(f"{dwhere} ({label}): needs a list of items")
                continue
            marks = [i.get("with") for i in items if isinstance(i, dict)]
            for mark in {str(m) for m in marks if m}:
                at = [i for i, m in enumerate(marks) if str(m) == mark]
                if len(at) < 2 or at != list(range(at[0], at[0] + len(at))):
                    errors.append(
                        f"{dwhere} ({label}): 'with: {mark}' needs two or more exercises in a row"
                    )
            for n, item in enumerate(items, 1):
                iwhere = f"{dwhere} ({label}) item {n}"
                if not isinstance(item, dict):
                    errors.append(f"{iwhere}: must be a mapping")
                    continue
                slug, custom = item.get("exercise"), item.get("custom")
                if bool(slug) == bool(custom):
                    errors.append(f"{iwhere}: give exactly one of exercise or custom")
                    continue
                if item.get("role") and item["role"] not in known:
                    errors.append(
                        f"{iwhere}: role must be main, accessory or one that every phase has"
                    )
                if custom:
                    for key in ("sets", "reps"):
                        if not item.get(key) and item.get("role") not in EXTRA_ROLES:
                            errors.append(f"{iwhere}: custom items need {key}")
                    continue
                ex = exercises.get(slug)
                if not ex:
                    errors.append(f"{iwhere}: no exercise file for '{slug}'")
                    continue
                home = item.get("home")
                if where_to == "gym" or (where_to == "home" and _home_ok(ex) and not home):
                    if home:
                        errors.append(f"{iwhere}: a gym program has no home swaps")
                elif where_to == "home":
                    errors.append(f"{iwhere}: '{slug}' doesn't fit a program for home")
                elif home:
                    alt = exercises.get(home)
                    if not alt:
                        errors.append(f"{iwhere}: no exercise file for home swap '{home}'")
                    elif not _home_ok(alt):
                        errors.append(f"{iwhere}: home swap '{home}' needs gym equipment")
                elif not _home_ok(ex):
                    errors.append(
                        f"{iwhere}: '{slug}' needs gym equipment; add a home: alternative"
                    )
    return errors


def load_programs(
    exercises: List[dict], content_dir: Path = PROGRAMS_DIR
) -> Tuple[List[dict], List[str]]:
    """Load and validate every program file. Raises ProgramError listing all problems."""
    by_slug = {e["slug"]: e for e in exercises}
    errors: List[str] = []
    programs: List[dict] = []
    for path in sorted(Path(content_dir).glob("*.yaml")):
        try:
            raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        except yaml.YAMLError as e:
            errors.append(f"{path.name}: invalid YAML ({e})")
            continue
        file_errors = validate_program(raw, path.name, by_slug)
        errors.extend(file_errors)
        if not file_errors:
            programs.append(raw)
    if errors:
        raise ProgramError("\n".join(errors))
    return programs, []


@lru_cache(maxsize=1)
def posters() -> Dict[str, dict]:
    """What a program's card shows that the database doesn't have: the exercise on its picture
    and the days of a week, per level. From the files, so a new picture needs no content sync.
    {slug: {"picture": slug, "week": {level: ["Push", "Pull", …]}}}"""
    out = {}
    for path in sorted(PROGRAMS_DIR.glob("*.yaml")):
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        out[raw["slug"]] = {
            "picture": raw.get("picture") or "",
            "week": {lv: [d["label"] for d in b["days"]] for lv, b in raw["levels"].items()},
        }
    return out


# -----------------------------------------------------------------------------
# Expansion
# -----------------------------------------------------------------------------
def track_slug(hub_slug: str, level: str, env: str) -> str:
    return f"{hub_slug}-{level}-{env}"


def _together(items: List[dict]) -> List[int]:
    """Which superset or circuit of the day each exercise is in: 1, 2, ... (0: on its own)."""
    marks = [str(i.get("with") or "") for i in items]
    order = list(dict.fromkeys(m for m in marks if m))
    return [order.index(m) + 1 if m else 0 for m in marks]


def _one_sided(ex: dict, reps: str) -> str:
    """ "10–12" -> "10–12 each side" for a move that trains one side at a time."""
    sided = ex.get("laterality") == "unilateral" and ex.get("category") != "cardio"
    return reps + ONE_SIDE if sided and reps and "side" not in reps else reps


def _item_rows(day: dict, env: str, phase: dict, exercises: Dict[str, dict]) -> List[dict]:
    rows: List[dict] = []
    together = _together(day["items"])
    for n, item in enumerate(day["items"]):
        ex = {}
        if item.get("custom"):
            role = item.get("role") or "accessory"
            slug, name = None, item["custom"]
        else:
            slug = item["exercise"]
            if env == "home" and item.get("home"):
                slug = item["home"]
            ex = exercises[slug]
            role = item.get("role") or _default_role(ex)
            name = ex["name"]
        swap_for = None if item.get("custom") or slug == item["exercise"] else item["exercise"]
        scheme = phase.get(role) or {}
        sets = int(item.get("sets") or scheme.get("sets") or 0)
        rest = str(item.get("rest") or scheme.get("rest") or "")
        # A superset or circuit goes in rounds: everything in it has the first one's sets, and
        # the real rest comes after the last one.
        if together[n]:
            if n and together[n - 1] == together[n]:
                sets = rows[-1]["sets"]
            if n + 1 < len(together) and together[n + 1] == together[n]:
                rest = str(phase.get("quick") or QUICK_REST)
        row = {
            "workout_slug": slug,
            "custom_name": None if slug else name,
            "name": name,
            "role": EXTRA_ROLES.get(role, role),
            "sets": sets,
            "reps": _one_sided(ex, str(item.get("reps") or scheme.get("reps") or "")),
            "rest": rest,
            "notes": item.get("note") or "",
            "swap_for": swap_for,
        }
        if together[n]:
            row["together"] = together[n]
        rows.append(row)
    return rows


GOAL_TAGS = {
    "lose_fat": "Lose Fat",
    "build_muscle": "Build Muscle",
    "recomp": "Lose Fat + Build Muscle",
}
# Which days of a week (0: Monday) a program of so many days trains, for the strip on its card.
USUAL_DAYS = {1: (0,), 2: (0, 3), 3: (0, 2, 4), 4: (0, 1, 3, 4), 5: (0, 1, 2, 4, 5)}


def usual_days(count: int) -> Sequence[int]:
    return USUAL_DAYS.get(count) or range(min(count, 7))


def split_name(days: Sequence[str]) -> str:
    """What kind of week it is, from its days' names: "Full Body + Cardio", "Upper Lower"."""
    count = Counter(days)
    kinds = set(count)
    if kinds <= {"Full Body", "Cardio"} and "Full Body" in kinds:
        return "Full Body + Cardio" if "Cardio" in kinds else "Full Body"
    lower = count["Lower"] + count["Legs"]
    if "Upper" in kinds and lower > count["Upper"] and "Push" not in kinds:
        return "Legs and Glutes"
    if kinds == {"Upper", "Lower"}:
        return "Upper Lower"
    if len(kinds) == 3 and {"Push", "Pull"} <= kinds and lower:
        return "Push Pull Legs"
    return f"{len(days)}-Day Split" if len(days) > 1 else ""


def card_tags(hub: dict, days: Sequence[str]) -> List[str]:
    """The tags on a program's card: what kind of week, what for, where. The last two are what
    the filters on Train go by; a program made in Admin has neither."""
    tags = [split_name(days)] if days else []
    if hub.get("goal_key"):
        tags.append(GOAL_TAGS.get(hub["goal_key"], ""))
        tags.append({"home": "Home", "gym": "Gym"}.get(hub.get("where") or "", "Gym or Home"))
    return [t for t in tags if t]


def card_facts(hub: dict) -> List[str]:
    """What a program's card says under its tags: days, minutes, level."""
    days = hub.get("days_per_week") or []
    days = sorted(days) if isinstance(days, (list, tuple)) else [days]
    facts = []
    if days:
        several = f"{days[0]}–{days[-1]}" if days[0] != days[-1] else f"{days[0]}"
        facts.append(f"{several} days a week")
    if hub.get("session_minutes"):
        facts.append(f"~{hub['session_minutes']} min")
    levels = [lv for lv in tx.LEVELS if lv in (hub.get("levels") or [])]
    if len(levels) == len(tx.LEVELS):
        facts.append("All levels")
    elif levels:
        ends = [tx.LEVELS[lv]["label"] for lv in (levels[0], levels[-1])]
        facts.append(ends[0] if ends[0] == ends[1] else f"{ends[0]} to {ends[1]}")
    return facts


def phase_list(phases: List[dict]) -> List[dict]:
    """The phases as the program's page shows them: "Main lifts 3 × 10–12 · cardio 20 min"."""
    out = []
    for p in phases:
        extra = {}
        for role, label in ROLE_LABELS.items():
            s = p.get(role)
            if s:
                extra[label] = f"{s['sets']} × {s['reps']}" if s["sets"] > 1 else str(s["reps"])
        shown = {k: p.get(k) for k in ("name", "main", "accessory")}
        shown.update(weeks=list(p["weeks"]), note=p.get("note") or "")
        if extra:
            shown["extra"] = extra
        out.append(shown)
    return out


def expand_program(raw: dict, exercises: List[dict]) -> dict:
    """The hub, its tracks and every week's items, ready to write."""
    by_slug = {e["slug"]: e for e in exercises}
    hub_slug = raw["slug"]
    weeks = raw["weeks"]
    envs = (raw["where"],) if raw.get("where") else ENVS
    level_days = {}
    tracks = []
    for level, body in raw["levels"].items():
        phases = body.get("phases") or raw["phases"]
        level_days[level] = len(body["days"])
        for env in envs:
            track_weeks = []
            for w in range(1, weeks + 1):
                phase = _phase_for(phases, w)
                days = []
                for day in body["days"]:
                    items = _item_rows(day, env, phase, by_slug)
                    days.append(
                        {
                            "label": day["label"],
                            "key": slugify(day["label"]),
                            "focus": day.get("focus") or "",
                            "items": items,
                            "minutes": estimate_minutes(items),
                        }
                    )
                track_weeks.append(
                    {
                        "week_number": w,
                        "title": phase.get("name") or "",
                        "notes": phase.get("note") or "",
                        "days": days,
                    }
                )
            tracks.append(
                {
                    "slug": track_slug(hub_slug, level, env),
                    "level": level,
                    "env": env,
                    "title": (
                        f"{raw['title']} — {tx.LEVELS[level]['label']} • "
                        f"{tx.ENVIRONMENTS[env]['label']}"
                    ),
                    "summary": body.get("summary") or raw.get("summary") or "",
                    "days_per_week": len(body["days"]),
                    "weeks": track_weeks,
                    # A level with its own phases shows those on the program's page.
                    "phases": phase_list(body["phases"]) if body.get("phases") else [],
                }
            )
    counts = sorted(set(level_days.values()))
    return {
        "hub": {
            "slug": hub_slug,
            "title": raw["title"],
            "summary": raw.get("summary") or "",
            "goal": raw.get("goal") or "",
            "rules": list(raw.get("rules") or []),
            "weeks": weeks,
            "session_minutes": raw.get("session_minutes"),
            "days_per_week": counts,
            "accent": raw.get("accent") or "",
            "order": raw.get("order"),
            "status": raw.get("status", "published"),
            "phases": phase_list(raw["phases"]),
            "goal_key": raw.get("for") or "",
            "where": raw.get("where") or "",
            "kit": raw.get("kit") or "",
            "levels": [lv for lv in tx.LEVELS if lv in raw["levels"]],
        },
        "tracks": tracks,
    }


# -----------------------------------------------------------------------------
# Sync
# -----------------------------------------------------------------------------
def content_hash(hub: dict, track: dict) -> str:
    """Fingerprint of what a sync writes for a track (its hub's fields included), so an
    unchanged track is left alone instead of being rewritten every time."""
    payload = json.dumps({"hub": hub, "track": track}, sort_keys=True, default=str)
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()


def plan_program_sync(db, programs: List[dict], exercises: List[dict]) -> List[dict]:
    """What a sync would do, per track: new, replace (content-managed) or skip (Admin-built)."""
    plan = []
    expanded_all = [expand_program(raw, exercises) for raw in programs]
    slugs = [t["slug"] for e in expanded_all for t in e["tracks"]]
    # Two reads for every track: their docs, then weeks built by hand in Admin.
    docs = {
        d["slug"]: d
        for d in db.programs.find(
            {"slug": {"$in": slugs}}, {"_id": 1, "slug": 1, "content_hash": 1}
        )
    }
    hand_built_by_id: Dict[object, int] = {}
    synced_weeks_by_id: Dict[object, int] = {}
    if docs:
        for w in db.program_weeks.find(
            {"program_id": {"$in": [d["_id"] for d in docs.values()]}},
            {"program_id": 1, "content_managed": 1},
        ):
            counts = synced_weeks_by_id if w.get("content_managed") is True else hand_built_by_id
            counts[w["program_id"]] = counts.get(w["program_id"], 0) + 1
    for expanded in expanded_all:
        for track in expanded["tracks"]:
            doc = docs.get(track["slug"])
            hand_built = hand_built_by_id.get(doc["_id"], 0) if doc else 0
            items = sum(len(d["items"]) for w in track["weeks"] for d in w["days"])
            digest = content_hash(expanded["hub"], track)
            if hand_built:
                action = "skip"
            elif not doc:
                action = "new"
            else:
                complete = synced_weeks_by_id.get(doc["_id"], 0) == len(track["weeks"])
                action = (
                    "unchanged" if complete and doc.get("content_hash") == digest else "replace"
                )
            plan.append(
                {
                    "hub": expanded["hub"],
                    "track": track,
                    "hash": digest,
                    "action": action,
                    "hand_built_weeks": hand_built,
                    "item_count": items,
                }
            )
    return plan


def describe_program_plan(plan: List[dict], force: bool = False) -> List[str]:
    lines = []
    for row in plan:
        t = row["track"]
        action = "replace" if (row["action"] == "skip" and force) else row["action"]
        if action == "skip":
            lines.append(
                f"  ! {t['slug']}: {row['hand_built_weeks']} week(s) built in Admin; "
                "skipped (use --force to replace)"
            )
        elif action == "unchanged":
            lines.append(f"  = {t['slug']}: unchanged")
        else:
            sign = "+" if action == "new" else "~"
            lines.append(
                f"  {sign} {t['slug']}: {len(t['weeks'])} weeks, {row['item_count']} items"
            )
    return lines


def _workout_ids(db, slugs: List[str]) -> Dict[str, object]:
    found = db.workouts.find({"slug": {"$in": sorted(set(slugs))}}, {"_id": 1, "slug": 1})
    return {w["slug"]: w["_id"] for w in found}


def apply_program_sync(db, plan: List[dict], force: bool = False) -> None:
    now = datetime.datetime.utcnow()
    hubs_done = set()
    for row in plan:
        hub, track = row["hub"], row["track"]
        if row["action"] in ("skip", "unchanged") and not force:
            continue
        publish = "published" if hub["status"] == "published" else "draft"
        if hub["slug"] not in hubs_done:
            hubs_done.add(hub["slug"])
            # A file's `order:` sets the list position; otherwise Admin's order is kept.
            on_insert = {"created_at": now, "show_on_home": True}
            placed = {"order": hub["order"]} if hub.get("order") is not None else {}
            if not placed:
                on_insert["order"] = 0
            db.programs.update_one(
                {"slug": hub["slug"]},
                {
                    "$set": {
                        **placed,
                        "title": hub["title"],
                        "kind": "hub",
                        "summary": hub["summary"],
                        "goal": hub["goal"],
                        "rules": hub["rules"],
                        "duration_label": f"{hub['weeks']} weeks",
                        "session_minutes": hub["session_minutes"],
                        "days_per_week": hub["days_per_week"],
                        "phases": hub["phases"],
                        "accent": hub.get("accent") or "",
                        **{k: hub[k] for k in ("goal_key", "where", "kit", "levels")},
                        "publish_status": publish,
                        "active": True,
                        "content_managed": True,
                        "content_synced_at": now,
                    },
                    "$setOnInsert": on_insert,
                },
                upsert=True,
            )
        order = {"beginner": 10, "intermediate": 20, "advanced": 30}.get(track["level"], 90)
        order += ENVS.index(track["env"])
        db.programs.update_one(
            {"slug": track["slug"]},
            {
                "$set": {
                    "title": track["title"],
                    "kind": "track",
                    "hub_slug": hub["slug"],
                    "track_level": track["level"],
                    "track_env": track["env"],
                    "summary": track["summary"],
                    "rules": hub["rules"],
                    "duration_label": f"{hub['weeks']} weeks",
                    "days_per_week": track["days_per_week"],
                    "phases": track["phases"],
                    "publish_status": publish,
                    "active": True,
                    "content_managed": True,
                    "content_synced_at": now,
                    "content_hash": row.get("hash"),
                },
                "$setOnInsert": {"created_at": now, "show_on_home": False, "order": order},
            },
            upsert=True,
        )
        program_id = db.programs.find_one({"slug": track["slug"]}, {"_id": 1})["_id"]

        # Replace this track's weeks and items. Progress lives elsewhere, keyed by
        # track slug + week number + day key, so it survives.
        old_weeks = [
            w["_id"] for w in db.program_weeks.find({"program_id": program_id}, {"_id": 1})
        ]
        if old_weeks:
            db.program_items.delete_many({"week_id": {"$in": old_weeks}})
            db.program_weeks.delete_many({"_id": {"$in": old_weeks}})

        slugs = [
            it["workout_slug"]
            for w in track["weeks"]
            for d in w["days"]
            for it in d["items"]
            if it["workout_slug"]
        ]
        ids = _workout_ids(db, slugs)
        # The whole track in two writes: ten programs are some hundred weeks.
        weeks, rows = [], []
        for week in track["weeks"]:
            week_id = ObjectId()
            weeks.append(
                {
                    "_id": week_id,
                    "program_id": program_id,
                    "week_number": week["week_number"],
                    "order": week["week_number"],
                    "title": week["title"],
                    "notes": week["notes"],
                    "content_managed": True,
                    "created_at": now,
                }
            )
            order_n = 0
            for day in week["days"]:
                for it in day["items"]:
                    order_n += 1
                    rows.append(
                        {
                            "program_id": program_id,
                            "week_id": week_id,
                            "day": day["label"],
                            "day_focus": day["focus"],
                            "order": order_n,
                            "workout_slug": it["workout_slug"],
                            "workout_id": ids.get(it["workout_slug"]),
                            "custom_name": it["custom_name"],
                            "role": it["role"],
                            "sets": it["sets"],
                            "reps": it["reps"],
                            "rest": it["rest"],
                            "notes": it["notes"],
                            "swap_for": it.get("swap_for"),
                            **({"together": it["together"]} if it.get("together") else {}),
                            "content_managed": True,
                            "created_at": now,
                        }
                    )
        if weeks:
            db.program_weeks.insert_many(weeks)
        if rows:
            db.program_items.insert_many(rows)
