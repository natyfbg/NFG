"""One search over everything: sessions, exercises, programs, recipes, and a few pages.

Pure: the website's search page hands it what there is. The app does the same on the phone
(mobile/src/lib/search.ts), at once and with no signal; tests/search_cases.json tests both.

- Exercises are found the way their own page finds them (popularity.matches). The others:
  every typed word starts a word of what they're found by. A program's summary counts too,
  unless it's an exercise or a muscle that was typed ("squat" isn't a search for a program
  that has squats in it).
- "chest workout", "leg day", "chicken recipe": the word that says what kind of thing it is
  isn't looked for; it puts that kind first. By itself ("programs") it lists all of them.
- The kind with a hit in its name comes first, else in the order of KINDS.
- Nothing found: words nothing starts with are taken for the nearest one there is
  ("dumbell"), and the page says so.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import popularity
import taxonomy as tx
from popularity import word_forms

KINDS = ("pages", "sessions", "exercises", "programs", "recipes")
KIND_WORDS = {
    "exercises": "exercise exercises",
    "sessions": "workout workouts session sessions day days routine routines training split",
    "programs": "program programs plan plans",
    "recipes": "recipe recipes meal meals food",
}
KIND_OF = {word: kind for kind, words in KIND_WORDS.items() for word in words.split()}
SMALL = frozenset("a an and at for in my of on or the to with".split())

# How many of a kind show: with other kinds beside it, and when it's the only one.
FEW = {"pages": 2, "sessions": 3, "exercises": 8, "programs": 5, "recipes": 5}
MANY = {"pages": 4, "sessions": 7, "exercises": 24, "programs": 50, "recipes": 24}

# What people in a gym write short.
SHORT = {
    "ohp": "overhead press",
    "rdl": "romanian deadlift",
    "db": "dumbbell",
    "bb": "barbell",
    "kb": "kettlebell",
    "calisthenics": "bodyweight",
}

# The pages people look for by what they do. The site and the app know where each one is.
PAGES = [
    {
        "key": "macros",
        "name": "Macros",
        "about": "Your calories, food log and weight",
        "find": "macros calories calculator tdee weight food log diary tracker scale",
    },
    {
        "key": "mixer",
        "name": "Muscle Mixer",
        "about": "Pick muscles, get a workout",
        "find": "muscle mixer body map custom generator",
    },
    {
        "key": "mine",
        "name": "My workouts",
        "about": "What you did, your progress and what you saved",
        "find": "my workouts history progress records saved stats",
    },
    {
        "key": "account",
        "name": "Your account",
        "about": "Password, units and your data",
        "find": "account settings password email units profile delete",
    },
]

# What people call a program's goal.
GOAL_WORDS = {
    "lose_fat": "fat loss weight loss lose weight burn belly fat cut cutting lean",
    "build_muscle": "bulk bulking gain muscle mass size hypertrophy strength",
    "recomp": "recomp body recomposition tone lose fat build muscle",
}
# And a day of training, beside what the session says itself.
SPLIT_WORDS = {
    "push": "upper body",
    "pull": "upper body",
    "lower": "lower body leg legs",
    "core": "ab abs six pack",
    "stretch": "full body mobility flexibility warm up cool down",
    "full-body": "whole total",
}


def words_of(text: str) -> List[str]:
    return re.findall(r"[a-z0-9]+", (text or "").lower())


def said(q: str) -> Tuple[List[str], str]:
    """(the words to look for, the kind of thing asked for or "")."""
    typed = (q or "").lower().split()
    kind = next((KIND_OF[w] for w in typed if w in KIND_OF), "")
    words = [w for w in typed if w not in KIND_OF and w not in SMALL]
    words = " ".join(SHORT.get(w, w) for w in words).split()
    return (words if words or kind else typed), kind


def _starts(own: List[str], word: str) -> bool:
    if word.isdigit():
        return word in own  # "5 days" isn't "55 min"
    return any(o.startswith(form) for o in own for form in word_forms(word))


def fits(text: str, words: Iterable[str]) -> bool:
    """Every typed word starts a word of the text."""
    own, typed = words_of(text), words_of(" ".join(words))
    return bool(typed) and all(_starts(own, w) for w in typed)


# -----------------------------------------------------------------------------
# What a session and a program are found by
# -----------------------------------------------------------------------------
def _session(split: dict, preset: dict) -> dict:
    full = preset is split["presets"][0]
    also = SPLIT_WORDS.get(split["key"], "") if full else preset["label"]
    groups = tx.groups_for_muscles(preset["muscles"]) + preset.get("groups", [])
    return {
        "key": preset["key"],
        "name": split["label"] if full else preset["label"],
        "about": preset["covers"] if full else f"{split['label']} · {preset['covers']}",
        "short": split["label"] if full else preset["short"],
        "split": split["key"],
        "color": split["color"],
        "full": full,
        "groups": groups + preset.get("categories", []),
        "find": f"{preset.get('short') or split['label']} {preset['covers']} {also}".lower(),
    }


SESSIONS = [_session(s, p) for s in tx.SESSION_SPLITS for p in s["presets"]]


def coach_session(card: dict) -> dict:
    """One of the coach's workouts (coach.py), found with the sessions: by its name, its day."""
    about = f"Coach's workout · {card['day']}"
    return {
        "key": card["slug"],
        "coach": True,
        "name": card["title"],
        "about": f"{about} · {card['minutes']} min" if card["minutes"] else about,
        "short": card["title"],
        "split": card["day_key"],
        "color": card["color"],
        "full": True,
        "groups": [],
        "find": card["find"],
    }


def program_find(p: dict, facts: Iterable[str]) -> str:
    """Everything a program is found by, beside its title and summary."""
    goal = GOAL_WORDS.get(p.get("goal_key") or "", "")
    parts = [p.get("goal"), p.get("category"), goal, *facts]
    return " ".join(str(x) for x in parts if x).lower()


# -----------------------------------------------------------------------------
# The search
# -----------------------------------------------------------------------------
def _named_first(items: List[dict], words: List[str], name: str) -> Tuple[List[dict], bool]:
    """Hits in the name first, and whether there is one."""
    hit = [fits(x.get(name) or "", words) for x in items]
    return [x for x, h in zip(items, hit) if h] + [x for x, h in zip(items, hit) if not h], any(hit)


def _sessions(words: List[str], muscles: List[str], coached: List[dict]) -> Tuple[List[dict], bool]:
    sessions = SESSIONS + coached
    if not words:
        return [s for s in sessions if s["full"]], True
    if muscles:  # "back": the whole session for it, and the ones that say so themselves
        found = [
            s
            for s in sessions
            if set(muscles) & set(s["groups"]) and (s["full"] or fits(s["find"], words))
        ]
    else:
        found = [s for s in sessions if fits(s["find"], words)]
    found.sort(key=lambda s: (not fits(s["short"], words), not s["full"]))
    return found, bool(muscles) or any(fits(s["name"], words) for s in found)


def _programs(programs: List[dict], words: List[str], muscles: bool, exercise: bool):
    def text(p: dict) -> str:
        if muscles:
            return f"{p.get('title') or ''} {p.get('goal') or ''}"
        return f"{p.get('title') or ''} {p['find']} {'' if exercise else p.get('summary') or ''}"

    return _named_first([p for p in programs if fits(text(p), words)], words, "title")


def _find(q: str, exercises, programs, recipes, usage, coached) -> List[dict]:
    words, kind = said(q)
    typed, found = " ".join(words), {}
    raw = q.lower().split()  # "my workouts" is a page, "workouts" a kind of thing
    found["pages"] = _named_first([p for p in PAGES if fits(p["find"], raw)], raw, "name")
    if words:
        muscles = popularity.muscle_query(typed)
        hits = [d for d in exercises if popularity.matches(d, typed)]
        hits = popularity.search_sort(hits, typed, usage)
        named = bool(hits) and popularity.name_tier(hits[0].get("name") or "", typed) < 2
        found["exercises"] = hits, named or bool(muscles)
        found["sessions"] = _sessions(words, muscles, coached)
        found["programs"] = _programs(programs, words, bool(muscles), named)
        if not muscles:
            hits = [r for r in recipes if fits(r["search_text"], words)]
            found["recipes"] = _named_first(hits, words, "name")
    elif kind == "sessions":
        found[kind] = _sessions([], [], coached)
    elif kind == "exercises":
        found[kind] = popularity.sort_docs(exercises, usage), True
    elif kind:
        found[kind] = list(programs if kind == "programs" else recipes), True
    order = sorted(
        (k for k in found if found[k][0]),
        # a page that was named in full before anything else
        key=lambda k: (
            k != "pages" or found[k][0][0]["name"].lower() != " ".join(raw),
            k != kind,
            not found[k][1],
            KINDS.index(k),
        ),
    )
    most = FEW if len(set(order) - {"pages"}) > 1 else MANY
    return [{"kind": k, "items": found[k][0][: most[k]], "total": len(found[k][0])} for k in order]


def look(
    q: str,
    exercises: List[dict],
    programs: List[dict],
    recipes: List[dict],
    usage: Optional[Dict[str, int]] = None,
    coached: Sequence[dict] = (),
) -> dict:
    """{"groups": [{"kind", "items", "total"}], "q": the words looked for, for the page of one
    kind, "instead": what it was read as when nothing had the words as typed}.
    `programs` carry `find` (program_find), `coached` are coach_session()s."""
    coached = list(coached)
    if not (q or "").split():
        return {"groups": [], "q": "", "instead": ""}
    groups, instead = _find(q, exercises, programs, recipes, usage, coached), ""
    if not groups:
        texts = [f"{d.get('name') or ''} {popularity.search_text(d)}" for d in exercises]
        texts += [f"{x['name']} {x['find']}" for x in [*PAGES, *SESSIONS, *coached]]
        texts += [f"{p.get('title') or ''} {p['find']} {p.get('summary') or ''}" for p in programs]
        texts += [r["search_text"] for r in recipes]
        instead = mend(q, vocabulary(texts))
        if instead:
            groups = _find(instead, exercises, programs, recipes, usage, coached)
    return {
        "groups": groups,
        "q": " ".join(said(instead or q)[0]),
        "instead": instead if groups else "",
    }


# -----------------------------------------------------------------------------
# Typing mistakes
# -----------------------------------------------------------------------------
def vocabulary(texts: Iterable[str]) -> Counter:
    """Every word there is of four letters or more, and in how many things."""
    known = Counter(w for t in texts for w in set(words_of(t)) if len(w) > 3 and w.isalpha())
    known.update(w for w in [*KIND_OF, *popularity.GROUP_WORDS] if len(w) > 3 and w.isalpha())
    return known


def off(a: str, b: str) -> int:
    """How many letters are wrong: one missing, one too many, another one, or two swapped."""
    before, row = [], list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        older, before, row = before, row, [i]
        for j, y in enumerate(b, 1):
            best = min(before[j] + 1, row[j - 1] + 1, before[j - 1] + (x != y))
            if i > 1 and j > 1 and x == b[j - 2] and a[i - 2] == y:
                best = min(best, older[j - 2] + 1)
            row.append(best)
    return row[-1]


def mend(q: str, known: Counter) -> str:
    """The search with its misspelled words put right, or "" when there's nothing to put
    right. One wrong letter, two in a long word; the first letter is taken as meant. A word
    may still be half typed."""
    out, changed = [], False
    for w in (q or "").lower().split():
        near = None
        if (
            len(w) > 3
            and w.isalpha()
            and not any(k.startswith(f) for k in known for f in word_forms(w))
        ):
            for k, n in known.items():
                if k[0] != w[0]:
                    continue
                tries = [k] if len(w) < 5 else [k, k[: len(w)], k[: len(w) + 1]]
                wrong = min(off(w, t) for t in tries)
                if wrong <= (1 if len(w) < 8 else 2):
                    near = min(near or (9,), (wrong, off(w, k), -n, k))
        changed = changed or bool(near)
        out.append(near[3] if near else w)
    return " ".join(out) if changed else ""
