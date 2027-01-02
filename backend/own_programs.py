"""Programs people build themselves: a workout for each day, a goal and a number of weeks.
Qiltsim plans the rest: sets, reps and rest week by week, with an easy week at the end (and one
halfway through twelve). The rules only, no Flask and no Mongo: own_routes.py loads and saves,
app.py shows them with the same pages, progress and workouts as the coach's programs.

A saved program (`own_programs`, one document each):

    {viewer_id, slug: "mine-1a2b3c4d5e", title, goal, weeks, level, env, minutes,
     versions: [{"from": 1, "days": [day, ...]}], created_at, updated_at}
    day   {"key": "push", "weekday": 0, "name": "Push", "kind": "push", "items": [item, ...]}
    item  {"slug", "name", "sets", "reps", "rest", "role", "fixed"}

A day keeps its exercises as they were picked, so a new session list or a deleted workout never
changes a program someone is in. `key` is what a ticked day is remembered by: it never changes
and is never used twice in a program. A change made halfway starts a new version from the week
they're in, so the weeks behind them stay as they were trained.

While it's being built, the whole program is a handful of short texts (`draft_from`), the same
in the website's address and in what the phone sends. One text per weekday, d0 (Monday) to d6:

    session:push            one of our sessions (session:push:home for another place)
    mix:chest.back          the Muscle Mixer
    saved:<id>              one of their own workouts, with its own sets and reps
    pick::squat.lunge       exercises picked one by one
    pick:session~push:a.b   another day with exercises added or taken out
    keep:push               a day that's in the program already
"""

from __future__ import annotations

import re
import secrets
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import next_up
import program_content
import progress
import session_builder as sb
import session_content
import taxonomy as tx
import training as tr

PREFIX = "mine-"
MAX_OWN = 20
MAX_DAY_ITEMS = 15
TITLE_MAX = 40
DEFAULT_TITLE = "My program"
DAYS = next_up.DAY_NAMES
WEEKS = (4, 8, 12)
DEFAULT_WEEKS = 8
ACCENT = "#C79A1E"
MAIN_LIFTS = 2  # the first two compound lifts of a day get the most sets
HIGH_REPS = 15  # a move picked for this many reps or more keeps them (face pulls, calves)

GOALS: Dict[str, dict] = {
    "build_muscle": {
        "label": "Build muscle",
        "goal_key": "build_muscle",
        "food": "Eat about 200–300 kcal a day over maintenance. Bulk in Macros works out your numbers.",
    },
    "strength": {
        "label": "Get stronger",
        "goal_key": "build_muscle",
        "food": "Eat at least at maintenance. Maintain in Macros works out your numbers.",
    },
    "lose_fat": {
        "label": "Lose fat",
        "goal_key": "lose_fat",
        "food": "Eat about 300–500 kcal a day under maintenance. Cut in Macros works out your numbers.",
    },
}
DEFAULT_GOAL = "build_muscle"

# Which weeks are in which stage: 0 start, 1 build, 2 the hardest weeks, "easy" the light ones.
STAGES: Dict[int, List[Tuple[object, range]]] = {
    4: [(0, range(1, 2)), (1, range(2, 4)), ("easy", range(4, 5))],
    8: [(0, range(1, 3)), (1, range(3, 6)), (2, range(6, 8)), ("easy", range(8, 9))],
    12: [
        (0, range(1, 3)),
        (1, range(3, 6)),
        ("easy", range(6, 7)),
        (2, range(7, 12)),
        ("easy", range(12, 13)),
    ],
}
EASY = "Easy week"  # progression.EASY_PHASES: the workout suggests lighter weights by itself
EASY_NOTE = "Light on purpose: fewer sets, less weight. You get stronger while you rest."
STAGE_TEXT = {
    "build_muscle": (
        ("Start", "Find weights that leave you one or two good reps short of your limit."),
        ("Grow", "More sets on the big lifts. This is where the weights start to climb."),
        ("Go heavier", "Fewer reps, heavier weights. Your hardest weeks: eat and sleep well."),
    ),
    "strength": (
        ("Start", "Practice the lifts and find your weights. Rest as long as it says."),
        ("Build", "Heavier sets and long rests. Every rep should look like the first."),
        ("Heavy", "Your heaviest weeks. Stop a set when your form goes."),
    ),
    "lose_fat": (
        ("Start", "Find the weights you want to keep while the fat comes off."),
        ("Hold your strength", "Keep the weight on the bar. That's what keeps your muscle."),
        ("Finish strong", "Fewer small sets, same weights: you're eating less, so it asks less."),
    ),
}

# Sets, reps and rest per stage, from the research and the numbers in content/PROGRAMS.md.
# "light": a dumbbell, a cable or a kettlebell isn't made for sets of four.
Dose = Tuple[int, str, str]
SCHEMES: Dict[str, dict] = {
    "build_muscle": {
        "main": {
            "beginner": [(2, "10–12", "90s"), (3, "8–12", "90s"), (3, "8–10", "2 min")],
            "intermediate": [(3, "10–12", "90s"), (3, "8–10", "2 min"), (4, "6–8", "2 min")],
            "advanced": [(4, "8–10", "2 min"), (4, "6–8", "2 min"), (5, "6–8", "2 min")],
        },
        "accessory": {
            "beginner": [(2, "12–15", "60s"), (2, "10–15", "60s"), (3, "10–15", "60s")],
            "intermediate": [(2, "12–15", "60s"), (3, "10–15", "60s"), (3, "10–12", "60s")],
            "advanced": [(3, "12–15", "60s"), (3, "10–12", "75s"), (3, "8–12", "75s")],
        },
        "easy": {"main": (2, "10", "90s"), "accessory": (2, "12", "60s")},
    },
    "strength": {
        "main": {
            "beginner": [(3, "8–10", "2 min"), (3, "6–8", "2 min"), (3, "5–6", "3 min")],
            "intermediate": [(4, "6–8", "2 min"), (4, "5–6", "3 min"), (5, "4–5", "3 min")],
            "advanced": [(4, "5–6", "3 min"), (5, "4–5", "3 min"), (5, "3–4", "3 min")],
        },
        "light": ("8–10", "6–8", "6–8"),
        "accessory": {
            "beginner": [(2, "10–12", "60s"), (2, "8–12", "75s"), (2, "8–10", "90s")],
            "intermediate": [(2, "10–12", "60s"), (2, "8–10", "90s"), (3, "8–10", "75s")],
            "advanced": [(3, "8–12", "75s"), (3, "8–10", "75s"), (2, "6–8", "90s")],
        },
        "easy": {"main": (2, "5", "2 min"), "light": "8", "accessory": (2, "10", "60s")},
    },
    "lose_fat": {
        "main": {
            "beginner": [(2, "10–12", "90s"), (3, "8–12", "90s"), (3, "8–10", "90s")],
            "intermediate": [(3, "8–10", "90s"), (4, "6–8", "2 min"), (3, "6–8", "2 min")],
            "advanced": [(4, "8–10", "2 min"), (4, "6–8", "2 min"), (3, "5–7", "2 min")],
        },
        "accessory": {
            "beginner": [(2, "12–15", "60s"), (2, "12–15", "60s"), (2, "10–12", "60s")],
            "intermediate": [(3, "12–15", "60s"), (3, "10–12", "60s"), (2, "10–12", "60s")],
            "advanced": [(3, "12–15", "60s"), (3, "10–12", "60s"), (2, "10–12", "60s")],
        },
        "easy": {"main": (2, "8", "90s"), "accessory": (2, "12", "60s")},
    },
}
HEAVY_KIT = {"barbell", "smith", "machine"}

# A day by what it trains -> its name when nobody gave it one, and its colour.
_SPLITS = {s["key"]: s for s in tx.SESSION_SPLITS}
KINDS: Dict[str, Tuple[str, str]] = {
    **{k: (s["label"], s["color"]) for k, s in _SPLITS.items() if k != "full-body"},
    "upper": ("Upper body", "#6A44A8"),
    "full": ("Full Body", "#6A44A8"),
    "cardio": ("Cardio", "#C0392B"),
    "day": ("Workout", "#6B6A64"),
}

# "Sets a week", for what people plan a week around: the day that trains it, its colour and its
# muscles. An area of several is their average, so a day of leg curls is half a leg day. (My
# progress counts every set in an area; these are per muscle, to hold against 6 to 20 a week.)
AREAS: Dict[str, Tuple[str, str, Tuple[set, ...]]] = {
    "Chest": ("Push", "#D63A2F", ({"chest", "upper_chest"},)),
    "Back": ("Pull", "#2F64A0", ({"lats"}, {"upper_back"})),
    "Legs": ("Lower", "#2E8A5F", ({"quads"}, {"hamstrings"})),
    "Shoulders": ("Push", "#6D4C9F", ({"front_delts"}, {"side_delts"}, {"rear_delts"})),
    "Arms": ("Arms", "#A83E72", ({"biceps"}, {"triceps"})),
}
BIG = ("Chest", "Back", "Legs")
ENOUGH, PLENTY, TOO_MUCH = 6, 20, 30
UNEVEN = 0.5  # the least trained of the big three under this share of the most trained


# -----------------------------------------------------------------------------
# The draft: what's being built
# -----------------------------------------------------------------------------
def example_week() -> List[Tuple[str, str]]:
    """The little week on the "Build your own" card: [("M", colour or "" for rest)]."""
    kinds = ("push", "pull", "", "lower", "arms", "", "")
    return [(name[0], KINDS[k][1] if k else "") for name, k in zip(DAYS, kinds)]


def is_own(slug: Optional[str]) -> bool:
    return (slug or "").startswith(PREFIX)


def new_slug() -> str:
    return PREFIX + secrets.token_hex(5)


def clean_title(raw: Optional[str]) -> str:
    return " ".join((raw or "").split())[:TITLE_MAX]


_KEY = r"[a-z0-9][a-z0-9_-]*"
_LIST = rf"{_KEY}(?:\.{_KEY})*"
_PLAIN = {
    "session": re.compile(rf"session:({_KEY})(?::({_KEY}))?"),
    "mix": re.compile(rf"mix:({_LIST})(?::({_KEY}))?"),
    "saved": re.compile(r"saved:([0-9a-f]{24})"),
    "keep": re.compile(rf"keep:({_KEY})"),
}
_PICK = re.compile(rf"pick:([a-z0-9_.~-]*):({_LIST})")
TOKEN_MAX = 1200


def parse_token(text: Optional[str]) -> Optional[dict]:
    """One day of a draft, or None for rest (and for anything that isn't a day)."""
    text = (text or "").strip()
    if not text or len(text) > TOKEN_MAX:
        return None
    m = _PICK.fullmatch(text)
    if m:
        slugs = list(dict.fromkeys(m.group(2).split(".")))[:MAX_DAY_ITEMS]
        base = parse_token(m.group(1).replace("~", ":")) if m.group(1) else None
        return {"from": "pick", "slugs": slugs, "base": base}
    for kind, shape in _PLAIN.items():
        m = shape.fullmatch(text)
        if not m:
            continue
        if kind == "session":
            return {"from": kind, "preset": m.group(1), "env": m.group(2) or ""}
        if kind == "mix":
            return {"from": kind, "groups": m.group(1).split("."), "env": m.group(2) or ""}
        return {"from": kind, "id": m.group(1)}
    return None


def token_of(day: dict) -> str:
    """parse_token the other way round."""
    kind = day["from"]
    if kind == "pick":
        base = token_of(day["base"]).replace(":", "~") if day.get("base") else ""
        return f"pick:{base}:{'.'.join(day['slugs'])}"
    if kind in ("saved", "keep"):
        return f"{kind}:{day['id']}"
    what = day["preset"] if kind == "session" else ".".join(day["groups"])
    return f"{kind}:{what}" + (f":{day['env']}" if day.get("env") else "")


def draft_from(values, start: Optional[dict] = None) -> dict:
    """The draft in an address or a form. What it doesn't say comes from `start`: the program
    being changed, or their level, place and goal for a new one."""
    start = start or {}
    goal = values.get("goal")
    weeks = str(values.get("weeks") or "")
    level = values.get("level")
    env = values.get("env")
    given = [f"d{i}" in values for i in range(7)]
    old = start.get("days") or [""] * 7
    title = clean_title(values.get("title"))
    return {
        "title": title or start.get("title") or DEFAULT_TITLE,
        "goal": goal if goal in GOALS else start.get("goal") or DEFAULT_GOAL,
        "weeks": int(weeks) if weeks in map(str, WEEKS) else start.get("weeks") or DEFAULT_WEEKS,
        "level": level if level in sb.LEVELS else start.get("level") or sb.DEFAULT_LEVEL,
        "env": env if env in tx.ENVIRONMENTS else start.get("env") or "gym",
        "days": [(values.get(f"d{i}") or "").strip() if given[i] else old[i] for i in range(7)],
    }


def start_from(doc: dict) -> dict:
    """A saved program as a draft: every day is one to keep."""
    days = [""] * 7
    for day in doc["versions"][-1]["days"]:
        days[day["weekday"]] = f"keep:{day['key']}"
    return {k: doc[k] for k in ("title", "goal", "weeks", "level", "env")} | {"days": days}


# -----------------------------------------------------------------------------
# A day's exercises
# -----------------------------------------------------------------------------
def items_of(rows: Iterable[dict], docs: Dict[str, dict], fixed: bool = False) -> List[dict]:
    """Workout items (training.make_item) as a program keeps them, each exercise once. `fixed`:
    the sets and reps are their own and stay."""
    out: Dict[str, dict] = {}
    for row in rows:
        doc = docs.get(row.get("slug") or "")
        if doc and doc["slug"] not in out:
            saved = tr.saved_item_from(row)
            out[doc["slug"]] = {
                "slug": doc["slug"],
                "name": doc.get("name") or saved["name"],
                "sets": saved["sets"],
                "reps": saved["reps"],
                "rest": saved["rest"],
                "fixed": fixed,
            }
    return with_roles(out.values(), docs)


def with_roles(items: Iterable[dict], docs: Dict[str, dict]) -> List[dict]:
    """The first two compound lifts are the day's main lifts, the rest is accessory work."""
    out: List[dict] = []
    left = MAIN_LIFTS
    for item in list(items)[:MAX_DAY_ITEMS]:
        big = left and program_content._default_role(docs.get(item["slug"]) or {}) == "main"
        left -= bool(big)
        out.append(dict(item, role="main" if big else "accessory"))
    return out


def _works(doc: Optional[dict]) -> Tuple[set, set]:
    muscles = (doc or {}).get("muscles") or {}
    main = set(muscles.get("primary") or [])
    return main, set(muscles.get("secondary") or []) - main


def _no_sets(doc: Optional[dict]) -> bool:
    return (doc or {}).get("category") in ("cardio", "mobility")


def _sets_by_kind(items: Iterable[dict], docs: Dict[str, dict]) -> Dict[str, int]:
    """{"push": 12, "arms": 3}, the most trained first. Enough sets to make it that kind of day
    is what Home counts too (next_up.WORKS)."""
    sets = dict.fromkeys(next_up.WORKS, 0)
    for it in items:
        doc = docs.get(it["slug"])
        if not _no_sets(doc):
            for kind, (muscles, _) in next_up.WORKS.items():
                sets[kind] += it["sets"] if _works(doc)[0] & muscles else 0
    found = {k: sets[k] for k, (_, enough) in next_up.WORKS.items() if sets[k] >= enough}
    return dict(sorted(found.items(), key=lambda kn: -kn[1]))


def trains(items: Iterable[dict], docs: Dict[str, dict]) -> List[str]:
    """What kinds of day these exercises make: ["push", "arms"]."""
    return list(_sets_by_kind(items, docs))


def kind_of(items: Sequence[dict], docs: Dict[str, dict]) -> str:
    """The one word for a day: its colour, its drawing and the start of its key. Upper or full
    body when a second big part gets at least half of what the first one does."""
    sets = _sets_by_kind(items, docs)
    if sets:
        first = next(iter(sets))
        big = {k for k in next_up.MAIN if sets.get(k, 0) * 2 >= sets[first]}
        if first not in next_up.MAIN or len(big) < 2:
            return first
        return "upper" if big == {"push", "pull"} else "full"
    cats = [(docs.get(it["slug"]) or {}).get("category") for it in items]
    for cat, kind in (("mobility", "stretch"), ("cardio", "cardio")):
        if cats and cats.count(cat) * 2 > len(cats):
            return kind
    return "day"


def color_of(kind: str) -> str:
    return KINDS.get(kind, KINDS["day"])[1]


def new_key(kind: str, used: Iterable[str]) -> str:
    """push, push-2, push-3: the first word says what it trains (next_up.day_trains)."""
    used, n, key = set(used), 1, kind
    while key in used:
        n += 1
        key = f"{kind}-{n}"
    return key


def set_days(doc: dict, days: List[dict], week: int = 1) -> None:
    """Put a new week in a program, from the week they're in (1: nothing trained yet). A day
    without a key gets one that this program never had."""
    versions = [v for v in doc.get("versions") or [] if v["from"] < week]
    used = {d["key"] for v in doc.get("versions") or [] for d in v["days"]}
    used |= {d["key"] for d in days if d.get("key")}
    for day in days:
        if not day.get("key"):
            day["key"] = new_key(day["kind"], used)
            used.add(day["key"])
    doc["versions"] = versions + [{"from": week if versions else 1, "days": days}]


# -----------------------------------------------------------------------------
# The weeks
# -----------------------------------------------------------------------------
def stage_of(weeks: int, number: int):
    return next((s for s, r in STAGES[weeks] if number in r), "easy")


def _keeps_reps(reps: str, doc: Optional[dict]) -> bool:
    """Body weight and core work, a number of its own ("5" jumps, "15" swings), a high range or
    anything that isn't counted in reps."""
    if tr.input_kind(doc) != "weight_reps" or (doc and sb.kind(doc) == "core"):
        return True
    numbers = [int(n) for n in re.findall(r"\d+", reps)]
    return tr.is_timed(reps) or len(numbers) != 2 or numbers[0] >= HIGH_REPS


def dose(item: dict, doc: Optional[dict], stage, goal: str, level: str) -> Dose:
    """Sets, reps and rest for one exercise in one stage. Weights follow the plan; body weight,
    core and holds take its sets and keep the reps they were picked for; their own workouts keep
    what they wrote, with half the sets in an easy week."""
    own = (item["sets"], item["reps"], item["rest"])
    if item["sets"] == 1 or _no_sets(doc):
        return own
    if item.get("fixed"):
        return (-(-item["sets"] // 2), *own[1:]) if stage == "easy" else own
    plan, role = SCHEMES[goal], item["role"]
    sets, reps, rest = plan["easy"][role] if stage == "easy" else plan[role][level][stage]
    if _keeps_reps(item["reps"], doc):
        return (sets, *own[1:])
    if role == "main" and "light" in plan and not tr.equipment_keys(doc or {}) & HEAVY_KIT:
        reps = plan["easy"]["light"] if stage == "easy" else plan["light"][stage]
    return sets, program_content._one_sided(doc or {}, reps), rest


def days_in(doc: dict, week: int) -> List[dict]:
    """The days of one week: the last version that starts before it or with it."""
    days: List[dict] = []
    for version in doc.get("versions") or []:
        if version["from"] <= week:
            days = version["days"]
    return sorted(days, key=lambda d: d["weekday"])


def day_plan(day: dict, docs: Dict[str, dict], stage, goal: str, level: str) -> List[dict]:
    """A day's exercises with this stage's sets, reps and rest."""
    out = []
    for item in day["items"]:
        sets, reps, rest = dose(item, docs.get(item["slug"]), stage, goal, level)
        out.append(dict(item, sets=sets, reps=reps, rest=rest))
    return out


def minutes_of(kind: str, rows: List[dict]) -> int:
    """About how long a day takes. Stretching needs no warm-up, and its sets are short."""
    if kind == "stretch":
        return session_content.minutes(rows)
    return program_content.estimate_minutes(rows)


def plan(doc: dict, docs: Dict[str, dict]) -> List[dict]:
    """Every week, in the shape app._track_plan gives (`exercise`: its document, or None)."""
    out = []
    for number in range(1, doc["weeks"] + 1):
        stage = stage_of(doc["weeks"], number)
        name, note = STAGE_TEXT[doc["goal"]][stage] if stage != "easy" else (EASY, EASY_NOTE)
        days = []
        for day in days_in(doc, number):
            rows = day_plan(day, docs, stage, doc["goal"], doc["level"])
            days.append(
                {
                    "key": day["key"],
                    "label": day["name"],
                    "name": day["name"],
                    "color": color_of(day["kind"]),
                    "focus": DAYS[day["weekday"]],
                    "weekday": day["weekday"],
                    "kind": day["kind"],
                    "minutes": minutes_of(day["kind"], rows),
                    "items": [
                        {
                            "name": (docs.get(r["slug"]) or r)["name"],
                            "exercise": docs.get(r["slug"]),
                            "swap_for": "",
                            "sets": r["sets"],
                            "reps": r["reps"],
                            "rest": r["rest"],
                            "notes": "",
                            "role": r["role"],
                            "together": 0,
                        }
                        for r in rows
                    ],
                }
            )
        out.append({"number": number, "title": name, "notes": note, "doc": None, "days": days})
    return out


def phases(goal: str, level: str, weeks: int) -> List[dict]:
    """ "How this plan works": each stage, its weeks and its sets, as programs have them."""
    out = []
    for stage, span in STAGES[weeks]:
        name, note = STAGE_TEXT[goal][stage] if stage != "easy" else (EASY, EASY_NOTE)
        row = {"name": name, "note": note, "weeks": list(span)}
        for role in ("main", "accessory"):
            scheme = SCHEMES[goal]
            sets, reps, _ = scheme["easy"][role] if stage == "easy" else scheme[role][level][stage]
            row[role] = {"sets": sets, "reps": reps}
        out.append(row)
    return out


def rules(goal: str, level: str) -> List[str]:
    out = [
        "The first two big lifts of a day are its main lifts. They get the most sets and rest.",
        "When every set reaches the top of its reps, go up in weight. Qiltsim suggests how much.",
        "Moves without weights keep their own reps. Workouts you saved keep your sets and reps.",
        GOALS[goal]["food"],
    ]
    if goal == "lose_fat":
        out.insert(3, "Walk or ride for 20–30 minutes on your days off.")
    if level == "beginner":
        out.append(
            "New to exercise, or a health condition? Check with your doctor before you start."
        )
    return out


def names_of(days: Iterable[dict]) -> str:
    """ "Push, Pull and Lower", each name once."""
    return _and(list(dict.fromkeys(d["name"] for d in days)))


def _and(words: Sequence[str]) -> str:
    return " and ".join(filter(None, [", ".join(words[:-1]), *words[-1:]]))


def hub(doc: dict) -> dict:
    """The program as app.py's program documents, so every page and card can show it."""
    days = days_in(doc, doc["weeks"])
    goal = GOALS[doc["goal"]]
    return {
        "_id": doc.get("_id"),
        "slug": doc["slug"],
        "kind": "hub",
        "own": True,
        "title": doc["title"],
        "goal": goal["label"],
        "goal_key": goal["goal_key"],
        "category": "Your own",
        "summary": f"{names_of(days)}. Your week, planned for {doc['weeks']} weeks.",
        "duration_label": f"{doc['weeks']} weeks",
        "days_per_week": [len(days)],
        "session_minutes": doc.get("minutes") or None,
        "levels": [doc["level"]],
        "where": doc["env"] if doc["env"] != "hybrid" else "",
        "accent": ACCENT,
        "week": [d["name"] for d in days],
        "weekdays": [d["weekday"] for d in days],
        "updated_at": doc.get("updated_at"),
        "picture": next((it["slug"] for d in days for it in d["items"] if it.get("slug")), ""),
        "phases": phases(doc["goal"], doc["level"], doc["weeks"]),
        "rules": rules(doc["goal"], doc["level"]),
    }


def track(doc: dict) -> dict:
    """Its one setup: the level and the place it was built for."""
    return {
        "_id": doc.get("_id"),
        "slug": doc["slug"],
        "kind": "track",
        "hub_slug": doc["slug"],
        "track_level": doc["level"],
        "track_env": doc["env"],
        "duration_label": f"{doc['weeks']} weeks",
        "days_per_week": len(days_in(doc, doc["weeks"])),
        "own": doc,
    }


def week_now(doc: dict, done: Dict[int, set]) -> int:
    """The week they're in: the first with a day left ({week: the keys that are ticked}), one
    past the last when it's all done."""
    for number in range(1, doc["weeks"] + 1):
        if any(d["key"] not in done.get(number, set()) for d in days_in(doc, number)):
            return number
    return doc["weeks"] + 1


# -----------------------------------------------------------------------------
# "Sets a week", and one tip
# -----------------------------------------------------------------------------
def weekly_sets(rows: Iterable[dict], docs: Dict[str, dict]) -> Dict[str, float]:
    """Sets a week per area: whole for the muscles an exercise trains, half for the ones that
    help (as in content/PROGRAMS.md)."""
    out = dict.fromkeys(AREAS, 0.0)
    for row in rows:
        doc = docs.get(row["slug"])
        if _no_sets(doc):
            continue
        main, helps = _works(doc)
        for area, (_, _, parts) in AREAS.items():
            share = sum(1 if part & main else 0.5 if part & helps else 0 for part in parts)
            out[area] += row["sets"] * share / len(parts)
    return out


def tip(days: Sequence[dict], sets: Dict[str, float]) -> str:
    """The one thing worth changing in this week. `days`: [{"weekday", "name", "trains"}]."""
    if not days:
        return "Tap a day to add a workout. Three or four days a week is a good start."
    none = [a for a in BIG if sets[a] < 1]
    if none:
        parts = _and([a.lower() for a in none]).replace(" and ", " or ")
        add = _and([AREAS[a][0] for a in none])
        add = f"a {add} day" if len(none) == 1 else f"{add} days"
        return f"Nothing trains your {parts} yet. Add {add}."
    work = [d for d in days if d["trains"]]
    if len(work) == 7:
        return "There's no rest day. Muscles grow while you rest, so leave one day open."
    clash = _same_twice(work)
    if clash:
        return clash
    much = max(AREAS, key=lambda a: sets[a])
    if sets[much] > TOO_MUCH:
        return (
            f"{progress.whole(sets[much])} sets a week is more than your {much.lower()} "
            f"{'needs' if much in ('Chest', 'Back') else 'need'}. "
            "Taking out an exercise or two saves you time."
        )
    least = min(BIG, key=lambda a: sets[a])
    if sets[least] < ENOUGH or sets[least] < UNEVEN * max(sets[a] for a in BIG):
        name = AREAS[least][0]
        same = sum(d["name"] == name for d in days)
        which = "One more" if same > 1 else "A second" if same else "A"
        verb = "get" if least == "Legs" else "gets"
        return f"{least} {verb} the least. {which} {name} day would even it out."
    return "Nicely balanced: every big muscle gets enough work, with time to rest."


def _same_twice(work: Sequence[dict]) -> str:
    """Two days in a row that train the same big muscles (Sunday and Monday count)."""
    at = {d["weekday"]: d for d in work}
    for i in range(7):
        a, b = at.get(i), at.get((i + 1) % 7)
        if a and b and {*a["trains"]} & {*b["trains"]} & {*next_up.MAIN}:
            return (
                f"{DAYS[i]} and {DAYS[(i + 1) % 7]} train the same muscles. "
                "A day in between gives them time to recover."
            )
    return ""
