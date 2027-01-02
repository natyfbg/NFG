"""The hand-picked sessions: `content/sessions/<preset key>.yaml` (Push, Pull, Lower, Arms,
Core, Stretching and their focuses), what's in them for one viewer, and swaps.

One file per focus. Inside: level → setting → parts, one line per exercise:

    key: push
    beginner:
      home:
        warmup:
        - {exercise: arm-circles, reps: "10"}
        main:
        - {exercise: incline-push-up, sets: 3, reps: 10–12, rest: 90 s,
           easier: [wall-push-up], swaps: [...], harder: [knee-push-up], note: "..."}
        secondary:
        - ...

Stretching has one list per level (setting `all`). The app reads the files at startup, like
recipes: an edited list goes live with the deploy, with no database sync. Only the
exercises themselves come from the database, so an exercise that isn't published yet is
replaced by its first published swap, or left out (`build`).

`build` also applies the viewer's own swaps (saved per session list in `session_swaps`) and
works out what each exercise can be swapped for: the hand-picked easier / same / harder
moves first, then the closest matches in the library.

No Flask and no Mongo here: app.py passes the library and the saved swaps in.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence

import program_content
import session_builder as sb
import taxonomy as tx
import training as tr
import yaml

log = logging.getLogger(__name__)

SESSIONS_DIR = Path(__file__).resolve().parent / "content" / "sessions"
PARTS = ("warmup", "main", "secondary")
ANY_ENV = "all"  # one list for every setting (stretching)
SWAP_TIERS = (("easier", "Easier"), ("swaps", "Same level"), ("harder", "Harder"))
MORE_SWAPS = 4  # library matches offered after the hand-picked swaps...
MIN_SWAPS = 3  # ...and enough of them that every exercise has this many options
MOVE_SECONDS = 40  # one set of reps, one side
WARMUP_SECONDS = 60  # one warm-up move with no time of its own


# -----------------------------------------------------------------------------
# Loading and validation
# -----------------------------------------------------------------------------
class SessionError(Exception):
    pass


def _read(path: Path) -> dict:
    loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)  # 5× faster where libyaml exists
    raw = yaml.load(path.read_text(encoding="utf-8"), Loader=loader)  # noqa: S506
    if not isinstance(raw, dict):
        raise SessionError(f"{path.name}: must be a mapping")
    return raw


def swap_slugs(entry: dict) -> List[str]:
    """The hand-picked swaps of an exercise line, closest first (same level, then down/up)."""
    out: List[str] = []
    for key in ("swaps", "easier", "harder"):
        for slug in entry.get(key) or []:
            if slug not in out:
                out.append(slug)
    return out


def _entry_errors(entry, part: str, where: str) -> List[str]:
    if not isinstance(entry, dict) or not isinstance(entry.get("exercise"), str):
        return [f"{where}: each line needs `exercise: <slug>`"]
    at = f"{where} {entry['exercise']}"
    errors = []
    allowed = {"exercise", "sets", "reps", "rest", "note", "easier", "swaps", "harder"}
    if part == "warmup":
        allowed = {"exercise", "reps", "note"}
    for key in sorted(set(entry) - allowed):
        errors.append(f"{at}: unknown key '{key}'")
    if not isinstance(entry.get("reps"), str) or not entry["reps"].strip():
        errors.append(f'{at}: reps is required, as text (reps: "10")')
    if part != "warmup":
        if not isinstance(entry.get("sets"), int) or not 1 <= entry["sets"] <= tr.MAX_ROWS:
            errors.append(f"{at}: sets must be a whole number from 1 to {tr.MAX_ROWS}")
        rest = entry.get("rest")
        if not isinstance(rest, str) or not re.search(r"\d", rest):
            errors.append(f"{at}: rest is required (90 s, 2 min, 2–3 min)")
        for key, _ in SWAP_TIERS:
            if key in entry and not (
                isinstance(entry[key], list) and all(isinstance(x, str) for x in entry[key])
            ):
                errors.append(f"{at}: {key} must be a list of slugs")
    return errors


def validate(raw: dict, name: str, exercises: Optional[Dict[str, dict]] = None) -> List[str]:
    """Problems in one session file. With `exercises` (content files by slug), also checks
    that every exercise exists and needs no more gear than its setting has."""
    errors: List[str] = []
    key = raw.get("key")
    if key not in tx.SESSION_PRESETS:
        return [f"{name}: key '{key}' is not a session in taxonomy.SESSION_SPLITS"]
    if name != f"{key}.yaml":
        errors.append(f"{name}: the file must be named {key}.yaml")
    for level in sb.LEVELS:
        lists = raw.get(level)
        if not isinstance(lists, dict) or not lists:
            errors.append(f"{name}: {level} is missing")
            continue
        if set(lists) != {ANY_ENV} and set(lists) != set(tx.ENVIRONMENTS):
            errors.append(f"{name} {level}: needs home, hybrid and gym (or only `{ANY_ENV}`)")
        for env, parts in lists.items():
            where = f"{name} {level}/{env}"
            if not isinstance(parts, dict) or not parts.get("main"):
                errors.append(f"{where}: needs a `main` list")
                continue
            for part in sorted(set(parts) - set(PARTS)):
                errors.append(f"{where}: unknown part '{part}'")
            bad = [
                e
                for part in PARTS
                for entry in parts.get(part) or []
                for e in _entry_errors(entry, part, f"{where} {part}")
            ]
            errors += bad
            if bad:
                continue
            work = [e for part in ("main", "secondary") for e in parts.get(part) or []]
            used = [e["exercise"] for e in work]
            for slug in sorted({s for s in used if used.count(s) > 1}):
                errors.append(f"{where}: '{slug}' is in the session twice")
            for e in work:
                for slug in e.get("swaps") or []:
                    if slug in used:
                        errors.append(
                            f"{where} {e['exercise']}: swap '{slug}' is already in the session"
                        )
            if exercises is None:
                continue
            need = "home" if env == ANY_ENV else env
            every = [
                (e, [e["exercise"]] + swap_slugs(e)) for p in PARTS for e in parts.get(p) or []
            ]
            for e, slugs in every:
                for slug in slugs:
                    doc = exercises.get(slug)
                    if not doc:
                        errors.append(f"{where} {e['exercise']}: '{slug}' has no exercise file")
                    elif need not in tx.environments_for_equipment(doc.get("equipment") or []):
                        errors.append(f"{where} {e['exercise']}: '{slug}' needs more than {need}")
    return errors


def load_all(directory: Path = SESSIONS_DIR, exercises: Optional[Dict[str, dict]] = None) -> dict:
    """{preset key: file content} for every session file; SessionError lists every problem."""
    out, errors = {}, []
    for path in sorted(directory.glob("*.yaml")):
        try:
            raw = _read(path)
        except (OSError, yaml.YAMLError, SessionError) as e:
            errors.append(str(e))
            continue
        problems = validate(raw, path.name, exercises)
        errors += problems
        if not problems:
            out[raw["key"]] = raw
    if errors:
        raise SessionError("\n".join(errors))
    return out


def slugs_used(sessions: Dict[str, dict]) -> List[str]:
    """Every exercise the sessions show or offer as a swap, sorted."""
    return sorted(
        {
            slug
            for raw in sessions.values()
            for level in sb.LEVELS
            for parts in raw[level].values()
            for part in PARTS
            for entry in parts.get(part) or []
            for slug in [entry["exercise"]] + swap_slugs(entry)
        }
    )


def _load_for_app() -> dict:
    """At startup a broken file must not take the site down: those sessions fall back to
    the automatic builder. `content_sync.py check` and the tests catch it before that."""
    try:
        return load_all()
    except SessionError as e:  # pragma: no cover - the tests keep the files valid
        log.error("Session files: %s", e)
        return {}


def _per_side(sessions: Dict[str, dict]) -> set:
    """Exercises the lists do one side at a time (side planks, suitcase carries…), whether
    or not the exercise itself is tagged unilateral."""
    return {
        e["exercise"]
        for raw in sessions.values()
        for level in sb.LEVELS
        for parts in raw[level].values()
        for part in ("main", "secondary")
        for e in parts.get(part) or []
        if "each side" in e["reps"]
    }


SESSIONS: Dict[str, dict] = _load_for_app()
PER_SIDE = _per_side(SESSIONS)


def lists_for(preset_key: str, level: str, env: str) -> Optional[dict]:
    """The file's lists for a level and setting ({"warmup", "main", "secondary"}), or None."""
    by_env = (SESSIONS.get(preset_key) or {}).get(sb.norm_level(level)) or {}
    return by_env.get(ANY_ENV) or by_env.get(env)


def same_everywhere(preset_key: str) -> bool:
    """True when the session has one list for Home, Hybrid and Gym (stretching)."""
    by_env = (SESSIONS.get(preset_key) or {}).get(sb.DEFAULT_LEVEL) or {}
    return ANY_ENV in by_env


def list_key(preset_key: str, level: str, env: str) -> str:
    """What saved swaps belong to: one session at one level and setting."""
    return ":".join([preset_key, level, ANY_ENV if same_everywhere(preset_key) else env])


# -----------------------------------------------------------------------------
# Time
# -----------------------------------------------------------------------------
def _seconds(text: str) -> Optional[float]:
    """'30–45 s each side' -> 37.5, '3 min' -> 180, '10–12' -> None."""
    return program_content.duration_seconds((text or "").replace(" each side", ""))


def set_seconds(reps: str) -> float:
    """About how long one set takes: a hold's own time, else MOVE_SECONDS; twice for
    "each side"."""
    work = _seconds(reps) or MOVE_SECONDS
    return work * 2 if "each side" in (reps or "") else work


def minutes(items: Iterable[dict]) -> int:
    """Main or secondary exercises: sets × (work + rest)."""
    total = sum(
        int(i.get("sets") or 0)
        * (set_seconds(i.get("reps") or "") + tr.rest_seconds(i.get("rest") or ""))
        for i in items
    )
    return int(round(total / 60))


def warmup_minutes(items: Sequence[dict]) -> int:
    total = 0.0
    for i in items:
        own = _seconds(i.get("reps") or "") or 0
        total += own if own >= 120 else WARMUP_SECONDS
    return int(round(total / 60))


# -----------------------------------------------------------------------------
# A session for one viewer
# -----------------------------------------------------------------------------
def _is_timed(doc: dict) -> bool:
    return sb.kind(doc) in ("hold", "stretch") or doc.get("movement") == "carry"


def reps_after_swap(reps: str, new: dict, level: str, role: str) -> str:
    """The target for the exercise that takes a slot over: the slot's own numbers when both
    are counted the same way (reps for reps, seconds for seconds), else the usual ones for
    that exercise. "each side" follows the new exercise."""
    if tr.is_timed(reps) == _is_timed(new):
        base = reps or ""
    else:
        base = tr.parse_scheme(sb.scheme_for(new, level, role))[1]
    one_side = new.get("laterality") == "unilateral" or new.get("slug") in PER_SIDE
    return base.replace(" each side", "") + (" each side" if one_side else "")


def _as_item(entry: dict, doc: dict, role: str, level: str) -> dict:
    """One exercise as the page, the logger and the app use it: a copy of the exercise doc
    plus slot (the file's exercise), sets, reps, rest, note and scheme."""
    item = dict(doc)
    slot = entry["exercise"]
    reps, note = entry.get("reps") or "", entry.get("note") or ""
    if doc.get("slug") != slot:
        reps = reps_after_swap(reps, doc, level, role)
        note = note if note.startswith("Finish") else ""  # other notes describe the original
    item.update(
        slot=slot,
        session_role=role,
        sets=entry.get("sets") or 1,
        reps=reps,
        rest=entry.get("rest") or "",
        note=note,
        scheme=f"{entry['sets']} × {reps}" if entry.get("sets") else reps,
    )
    if entry.get("added_by"):
        item["added_by"] = entry["added_by"]
    return item


def _first_published(entry: dict, docs: Dict[str, dict], avoid: set) -> Optional[str]:
    for slug in [entry["exercise"]] + swap_slugs(entry):
        if slug in docs and (slug == entry["exercise"] or slug not in avoid):
            return slug
    return None


def _entries_from_builder(built: dict) -> dict:
    """An automatic session (session_builder.build_session) in the files' shape."""
    out: dict = {"warmup": [], "main": [], "secondary": []}
    for role in ("main", "secondary"):
        for doc in built.get(role) or []:
            sets, reps = tr.parse_scheme(doc.get("scheme"))
            entry = {
                "exercise": doc["slug"],
                "sets": sets,
                "reps": reps,
                "rest": tr.spaced(tr.default_rest(doc, role)),
            }
            if doc.get("added_by"):
                entry["added_by"] = doc["added_by"]
            out[role].append(entry)
    return out


def _available(lists: dict, docs: Dict[str, dict]) -> int:
    return sum(1 for e in lists["main"] if _first_published(e, docs, set()))


def _resolved_lists(preset: dict, level: str, env: str, docs: Dict[str, dict], pool) -> dict:
    """The file's lists, or an automatic session when there's no file for it or fewer than
    half of its main exercises can be shown yet."""
    lists = lists_for(preset["key"], level, env)
    if lists and _available(lists, docs) * 2 >= len(lists["main"]):
        return lists
    return _entries_from_builder(sb.build_session(pool, preset, level))


def build(
    preset: dict,
    level: str,
    env: str,
    library: Sequence[dict],
    pool: Sequence[dict],
    *,
    adds: Sequence[str] = (),
    swaps: Optional[Dict[str, str]] = None,
    order: Sequence[str] = (),
    with_options: bool = True,
) -> dict:
    """The session for one viewer:

        {"warmup": [...], "main": [...], "secondary": [...], "count", "minutes",
         "secondary_minutes", "swapped": n, "moved": bool}

    `library` is every exercise they may see and `pool` the ones for their setting. `swaps`
    is what they saved for this list ({file's exercise: their pick}), `order` the way they
    dragged it (the file's exercises). Items are copies of the exercise docs (see _as_item);
    `options` lists what each can be swapped for.
    """
    level = sb.norm_level(level)
    swaps = swaps or {}
    docs = {d["slug"]: d for d in library if d.get("slug")}
    lists = _resolved_lists(preset, level, env, docs, pool)
    slots = [(role, e) for role in ("main", "secondary") for e in lists.get(role) or []]
    planned = {e["exercise"] for _, e in slots}

    # The session's own exercises first, then the viewer's picks, so a pick can never put
    # an exercise in twice (that slot keeps its original).
    chosen: Dict[int, str] = {}
    taken: set = set()
    mine = {
        i
        for i, (_, e) in enumerate(slots)
        if swaps.get(e["exercise"]) in docs and swaps.get(e["exercise"]) != e["exercise"]
    }
    for i, (_, e) in enumerate(slots):
        if i in mine:
            continue
        slug = _first_published(e, docs, planned | taken)
        if slug and slug not in taken:
            chosen[i] = slug
            taken.add(slug)
    swapped = 0
    for i in sorted(mine):
        e = slots[i][1]
        pick = swaps[e["exercise"]]
        if pick in taken:
            pick = _first_published(e, docs, planned | taken) or ""
        else:
            swapped += 1
        if pick and pick not in taken:
            chosen[i] = pick
            taken.add(pick)

    out: dict = {"warmup": [], "main": [], "secondary": []}
    for i, (role, e) in enumerate(slots):
        if i in chosen:
            item = _as_item(e, docs[chosen[i]], role, level)
            if i in mine and chosen[i] == swaps[e["exercise"]]:
                original = _first_published(e, docs, planned)
                item["swapped_from"] = (docs.get(original or "") or {}).get("name") or ""
            item["_entry"] = e
            out[role].append(item)

    picker = sb._Picker()
    for item in out["main"] + out["secondary"]:
        picker.take(item)
    for key in adds:
        doc = sb.add_on(pool, key, level, picker)
        if not doc:
            continue
        picker.take(doc)
        sets, reps = tr.parse_scheme(sb.scheme_for(doc, level, "secondary"))
        rest = tr.spaced(tr.default_rest(doc, "secondary"))
        e = {"exercise": doc["slug"], "sets": sets, "reps": reps, "rest": rest, "added_by": key}
        pick = swaps.get(doc["slug"])
        use = docs[pick] if pick in docs and pick not in taken and pick != doc["slug"] else doc
        item = _as_item(e, use, "secondary", level)
        if use is not doc:
            item["swapped_from"] = doc.get("name") or ""
            swapped += 1
        item["_entry"] = e
        taken.add(use["slug"])
        out["secondary"].append(item)

    for item in out["main"] + out["secondary"]:
        entry = item.pop("_entry")
        item["swap_slugs"] = [s for s in swap_slugs(entry) if s in docs]
        if with_options:
            item["options"] = swap_options(item, entry, docs, pool, taken, level)

    for e in lists.get("warmup") or []:
        doc = docs.get(e["exercise"])
        if doc:
            out["warmup"].append(dict(doc, reps=e["reps"], note=e.get("note") or ""))

    out["moved"] = False
    for role in ("main", "secondary"):
        mine_first = in_order(out[role], order)
        out["moved"] = out["moved"] or mine_first != out[role]
        out[role] = mine_first

    out["count"] = len(out["main"]) + len(out["secondary"])
    out["warmup_minutes"] = warmup_minutes(out["warmup"])
    out["minutes"] = minutes(out["main"]) + out["warmup_minutes"] if out["main"] else 0
    out["secondary_minutes"] = minutes(out["secondary"])
    out["swapped"] = swapped
    return out


def in_order(items: List[dict], order: Sequence[str]) -> List[dict]:
    """The exercises the way somebody dragged them. One the order doesn't know (added to the
    list later, or an add-on) keeps its place."""
    place = {slot: n for n, slot in enumerate(order)}
    known = [n for n, item in enumerate(items) if item["slot"] in place]
    out = list(items)
    for n, item in zip(known, sorted((items[n] for n in known), key=lambda i: place[i["slot"]])):
        out[n] = item
    return out


def clean_order(plan: dict, wanted: Sequence[str], before: Sequence[str] = ()) -> List[str]:
    """What to save for a session dragged into `wanted`. `plan`: the session in its own order.
    Empty when that's what it is again. `before`: the order saved until now, which may know
    add-ons that aren't in the session at the moment."""
    own = [i["slot"] for i in plan["main"]] + [i["slot"] for i in plan["secondary"]]
    asked = [s for s in dict.fromkeys(wanted) if s in own]
    mine = [i["slot"] for role in ("main", "secondary") for i in in_order(plan[role], asked or own)]
    away = [s for s in before if s not in own]
    return mine + away if mine != own or away else []


def swap_options(
    item: dict, entry: dict, docs: Dict[str, dict], pool: Sequence[dict], taken: set, level: str
) -> List[dict]:
    """What an exercise can be swapped for: [{"slug", "name", "tag", "tier", "used"}].
    `tier` is original / easier / swaps / harder / more; `used` = already in the session."""
    current = item.get("slug")
    out: List[dict] = []
    seen = {current}

    def add(slug: str, tier: str, tag: str) -> None:
        if slug in seen or slug not in docs:
            return
        seen.add(slug)
        out.append(
            {
                "slug": slug,
                "name": docs[slug].get("name") or slug,
                "tier": tier,
                "tag": tag,
                "used": slug in taken,
            }
        )

    if item.get("swapped_from"):
        add(_first_published(entry, docs, set()) or "", "original", "Original")
    for key, label in SWAP_TIERS:
        for slug in entry.get(key) or []:
            add(slug, key, label)
    base = docs.get(entry["exercise"]) or docs.get(current or "")
    open_picks = sum(1 for o in out if not o["used"] and o["tier"] != "original")
    more = tr.alternatives(
        base, pool, seen | taken, level, limit=MORE_SWAPS, at_least=MIN_SWAPS - open_picks
    )
    for doc in more:
        add(doc["slug"], "more", doc.get("equipment_label") or doc.get("equipment") or "")
    return out


def clean_pick(built: dict, slot: str, pick: str) -> Optional[str]:
    """Check a swap somebody asked for against what the page offered. Returns the slug to
    save, "" to go back to the original, or None when it isn't one of the options."""
    for item in built["main"] + built["secondary"]:
        if item["slot"] != slot:
            continue
        for option in item.get("options") or []:
            if option["slug"] == pick and not option["used"]:
                return "" if option["tier"] == "original" or pick == slot else pick
        return None
    return None
