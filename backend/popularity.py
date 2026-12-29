"""Popular first: the order exercise lists use unless someone picks A–Z or Newest
(Exercises browse, search, the exercise picker).

An exercise's score adds up:
- its place in `content/popular.yaml` (Nate's ordered list of the lifts people come looking
  for): 60 points for the first, one less for each place after;
- real use: how many finished workouts logged it in the last USAGE_DAYS days, across
  everyone, as 10 × log2(1 + workouts). About 60 workouts weigh as much as the top of the
  list, so what people actually do takes over as the app grows;
- small nudges: another version of a classic lift (session_builder.STAPLES), compound
  lifts, Nate's planner lists; unilateral and advanced versions sit a little lower.

Search has one set of rules everywhere: `matches` says which exercises a search finds and
`search_sort` puts names that match before exercises that only matched on muscle, equipment
or tags. The phone app searches by itself: mobile/src/lib/catalog.ts, change both.

Pure apart from the usage cache: app.py passes a function that counts workouts per slug,
called at most every USAGE_TTL seconds per worker.
"""

from __future__ import annotations

import math
import re
import threading
import time
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional

import session_builder as sb
import taxonomy as tx
import yaml

POPULAR_FILE = Path(__file__).resolve().parent / "content" / "popular.yaml"
USAGE_DAYS = 90
USAGE_TTL = 600  # seconds

TOP_POINTS = 60
STAPLE_POINTS = 12
COMPOUND_POINTS = 4
LIST_POINTS = 3


def load_list(path: Path = POPULAR_FILE) -> List[str]:
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return []
    items = raw.get("items") if isinstance(raw, dict) else None
    out: List[str] = []
    for slug in items or []:
        if isinstance(slug, str) and slug.strip() and slug.strip() not in out:
            out.append(slug.strip())
    return out


TOP: List[str] = load_list()
RANK: Dict[str, int] = {slug: i for i, slug in enumerate(TOP)}


def curated_points(doc: dict) -> float:
    i = RANK.get(doc.get("slug") or "")
    if i is not None:
        return float(max(TOP_POINTS - i, 10))
    return float(STAPLE_POINTS) if sb.is_staple(doc) else 0.0


def usage_points(uses: int) -> float:
    return 10.0 * math.log2(1 + max(0, uses))


def score(doc: dict, usage: Optional[Dict[str, int]] = None) -> float:
    s = curated_points(doc) + usage_points((usage or {}).get(doc.get("slug") or "", 0))
    if doc.get("mechanics") == "compound":
        s += COMPOUND_POINTS
    if doc.get("lists"):
        s += LIST_POINTS
    if doc.get("laterality") == "unilateral":
        s -= 1
    if (doc.get("level") or "").lower() == "advanced":
        s -= 2
    return s


def sort_docs(docs: Iterable[dict], usage: Optional[Dict[str, int]] = None) -> List[dict]:
    """Most popular first; ties by name."""
    return sorted(docs, key=lambda d: (-score(d, usage), (d.get("name") or "").lower()))


def word_forms(word: str) -> List[str]:
    """What was typed, and without its plural ("curls", "presses")."""
    if word.endswith("ss") or word == "abs":  # "press"; "ab" is in "table" and "about"
        return [word]
    short = [word[:-n] for n in (1, 2) if word.endswith("es"[-n:]) and len(word) - n >= 2]
    return [word] + short


SEARCH_FIELDS = (
    *("name", "equipment_label", "level", "body_part", "body_parts", "style", "primary_muscle"),
    *("movement_pattern", "equipment", "difficulty_tier", "tags"),
)


def written_as_one(name: str, word: str) -> bool:
    """ "pushup" for Push-Up, "skullcrusher" for Skull Crusher: from the start of a word on."""
    words = re.findall(r"[a-z0-9]+", (name or "").lower())
    ends = ["".join(words[i:]) for i in range(len(words))]
    return any(end.startswith(form) for end in ends for form in word_forms(word))


def search_text(doc: dict) -> str:
    """Everything a search looks at, in lower case."""
    parts: List[str] = []
    for field in SEARCH_FIELDS:
        value = doc.get(field)
        parts += [str(v) for v in value] if isinstance(value, list) else [str(value or "")]
    return " ".join(parts).lower()


def matches(doc: dict, q: str) -> bool:
    """A search that only names muscles finds the exercises made for them. Any other: every
    typed word is in the name, or starts a word of `search_text`, or is a muscle it's made for,
    in any order ("weight" isn't "bodyweight"; "abs home" works). "push up", "pushup" and
    "push-ups" all find Push-Up."""
    groups = muscle_query(q)
    if groups and doc.get("primary_groups"):
        return any(g in doc["primary_groups"] for g in groups)
    name = doc.get("name") or ""
    text, inside = " " + re.sub(r"[^a-z0-9]+", " ", search_text(doc)), name.lower()
    return all(
        any(form in inside or f" {form}" in text for form in word_forms(w))
        or written_as_one(name, w)
        or bool(set(muscle_query(w)) & set(doc.get("primary_groups") or []))
        for w in (q or "").lower().split()
    )


def name_tier(name: str, q: str) -> int:
    """How well a name matches a search: 0 = a word in the name starts with every typed
    word ("bench" → Barbell Bench Press), 1 = the name contains them, 2 = it matched on
    something else (muscle, equipment, tags)."""
    words = [w for w in re.findall(r"[a-z0-9]+", (q or "").lower()) if w]
    text = (name or "").lower()
    if not words:
        return 2
    name_words = re.findall(r"[a-z0-9]+", text)
    if all(any(nw.startswith(f) for nw in name_words for f in word_forms(w)) for w in words):
        return 0
    if all(any(f in text for f in word_forms(w)) or written_as_one(name, w) for w in words):
        return 1
    return 2


GROUP_WORDS = {
    **{k: k for k in tx.MUSCLE_GROUPS},
    **{v["label"].lower(): k for k, v in tx.MUSCLE_GROUPS.items()},
    "abs": "core",
    "pecs": "chest",
    "lats": "back",
    "delts": "shoulders",
    "quad": "quads",
    "glute": "glutes",
    "hamstring": "hamstrings",
    "calf": "calves",
    "bicep": "biceps",
    "tricep": "triceps",
    "shoulder": "shoulders",
    "forearm": "forearms",
}
LEG_GROUPS = ["quads", "glutes", "hamstrings", "calves"]


def muscle_query(q: str) -> List[str]:
    """The muscle groups a search names, when it is only that ("chest", "legs", "back and
    biceps"): those searches mean "exercises for it", not names containing the word."""
    words = [w for w in re.findall(r"[a-z]+", (q or "").lower()) if w not in ("and", "for")]
    groups: List[str] = []
    for w in words:
        found = LEG_GROUPS if w in ("leg", "legs") else [GROUP_WORDS.get(w)]
        if not found[0]:
            return []
        groups += [g for g in found if g not in groups]
    return groups


def search_sort(docs: Iterable[dict], q: str, usage: Optional[Dict[str, int]] = None) -> List[dict]:
    """A muscle search: exercises with it as a main target first. Any other search: names
    that match first (`name_tier`). Popular first within each."""
    groups = set(muscle_query(q))

    def tier(d: dict) -> int:
        if groups:
            return 0 if groups & set(d.get("primary_groups") or []) else 1
        return name_tier(d.get("name") or "", q)

    return sorted(docs, key=lambda d: (tier(d), -score(d, usage), (d.get("name") or "").lower()))


# -----------------------------------------------------------------------------
# Usage: workouts per slug, cached per worker
# -----------------------------------------------------------------------------
_cache: Dict[str, object] = {"at": 0.0, "counts": {}}
_lock = threading.Lock()


def usage(fetch: Callable[[int], Dict[str, int]]) -> Dict[str, int]:
    """Workouts per exercise slug in the last USAGE_DAYS days; `fetch(days)` asks the
    database at most every USAGE_TTL seconds. Never raises: no counts is fine."""
    now = time.monotonic()
    with _lock:
        if _cache["counts"] is not None and now - float(_cache["at"]) < USAGE_TTL and _cache["at"]:
            return dict(_cache["counts"])  # type: ignore[arg-type]
    try:
        counts = fetch(USAGE_DAYS) or {}
    except Exception:
        counts = {}
    with _lock:
        _cache["at"] = now
        _cache["counts"] = counts
    return dict(counts)


def clear() -> None:
    with _lock:
        _cache["at"] = 0.0
        _cache["counts"] = {}
