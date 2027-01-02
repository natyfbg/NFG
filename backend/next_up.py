"""What Home puts first: today's day of a program, or the session that has waited longest, with
the week under it. The rules only: app.py and training_routes.py read the data, templates/home.html
shows it. The phone picks for itself, so it's right with no signal too: mobile/src/lib/next.ts has
the same rules (change both; both are tested with the same cases)."""

from __future__ import annotations

import datetime as dt
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

import training as tr

BACK = 28  # days looked back for "3 days ago"
MAIN = ("push", "pull", "lower")  # what a week is built from
EASY = ("arms", "core", "stretch")  # the day after all of those
# The muscles that make it that kind of day, and how many sets of them it takes: three sets of
# deadlifts on a pull day aren't leg day.
WORKS = {
    "push": ({"chest", "upper_chest", "front_delts", "side_delts"}, 3),
    "pull": ({"lats", "upper_back", "traps"}, 3),
    "lower": ({"quads", "hamstrings", "glutes"}, 4),
    "arms": ({"biceps", "triceps", "forearms"}, 3),
    "core": ({"abs", "obliques"}, 3),
}
# A program's day by its name -> what it trains. The first is the drawing it gets.
DAYS = {
    "push": ("push",),
    "pull": ("pull",),
    "legs": ("lower",),
    "lower": ("lower",),
    "upper": ("upper", "push", "pull"),
    "full": ("full-body", "push", "pull", "lower"),
    "core": ("core",),
    "arms": ("arms",),
    "stretch": ("stretch",),
}
DAY_NAMES = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
GONE_QUIET = 14  # days without a program day before other training counts for more


def day_trains(name: str) -> Sequence[str]:
    """ "Full Body A" or "full-body-a" -> ("full-body", "push", "pull", "lower")."""
    word = (name or "").replace("-", " ").strip().lower().split(" ")[0]
    return DAYS.get(word, ())


def drawing_of(day: dict) -> str:
    """The body drawing of a program's day: "push", or the whole body."""
    return (day_trains(day.get("kind") or day.get("name") or "") or ("full-body",))[0]


def _date(value) -> Optional[dt.date]:
    try:
        return dt.date.fromisoformat(value or "")
    except (TypeError, ValueError):
        return None


def splits_of(session: dict, docs: Dict[str, dict]) -> List[str]:
    """Which kinds of day a finished workout was, by the sets done."""
    items = session.get("items") or []
    return kinds_of(((it, len(tr.done_rows(it))) for it in items), docs)


def kinds_of(items: Iterable[Tuple[dict, int]], docs: Dict[str, dict]) -> List[str]:
    """Which kinds of day these are: (exercise, its sets) each."""
    sets = dict.fromkeys(WORKS, 0)
    stretched = False
    for item, done in items:
        if not done:
            continue
        doc = docs.get(item.get("slug")) or {}
        if item.get("group") == "mobility" or doc.get("category") == "mobility":
            stretched = True
            continue
        works = set((doc.get("muscles") or {}).get("primary") or [])
        for split, (muscles, _) in WORKS.items():
            sets[split] += done if works & muscles else 0
    out = [split for split, (_, enough) in WORKS.items() if sets[split] >= enough]
    return out + (["stretch"] if stretched else [])


def lately(
    sessions: Iterable[dict],
    ticks: Iterable[dict],
    lookup: Callable[[List[str]], Dict[str, dict]],
) -> dict:
    """{"days": the dates trained, newest first, "last": {split: date}} from finished workouts
    and program days ticked without one."""
    sessions = [s for s in sessions if _date(s.get("local_date"))]
    slugs = {i.get("slug") for s in sessions for i in s.get("items") or [] if i.get("slug")}
    docs = lookup(sorted(slugs)) if slugs else {}
    seen = [(s["local_date"], splits_of(s, docs)) for s in sessions]
    seen += [
        (t["local_date"], day_trains(t.get("day_key"))) for t in ticks if _date(t.get("local_date"))
    ]
    last: Dict[str, str] = {}
    for date, splits in seen:
        for split in splits:
            last[split] = max(last.get(split, ""), date)
    return {"days": sorted({date for date, _ in seen}, reverse=True), "last": last}


def longest_waiting(
    last: Dict[str, str], available: Iterable[str], today: dt.date
) -> Optional[str]:
    """The kind of day to do next: of push, pull and lower the one trained longest ago, in that
    order after the latest. When all of them were today or yesterday, something easier."""
    available = set(available)

    def waited(split: str) -> int:
        day = _date(last.get(split))
        return (today - day).days if day else BACK

    main = [s for s in MAIN if s in available]
    if not main:
        return None
    turn = MAIN.index(min(main, key=waited)) + 1
    order = MAIN[turn:] + MAIN[:turn]
    pick = min(main, key=lambda s: (-waited(s), order.index(s)))
    if waited(pick) <= 1:
        easy = [s for s in EASY if s in available]
        return min(easy, key=lambda s: (-waited(s), EASY.index(s))) if easy else pick
    return pick


def follows_program(ticked: str, days: Sequence[str], today: dt.date) -> bool:
    """Whether the program they're in comes first: not once it's been quiet for two weeks while
    they trained on their own."""
    day = _date(ticked)
    if not day or (today - day).days <= GONE_QUIET:
        return True
    return not any(d > ticked for d in days)


def planned(weekday: Optional[int], today: dt.date) -> str:
    """ "Planned for Friday" for a day of a program someone built themselves, "" on the day."""
    if weekday is None or weekday == today.weekday():
        return ""
    return "Planned for " + DAY_NAMES[weekday]


def ago(date: str, today: dt.date) -> str:
    """ "Today", "Yesterday", "8 days ago", "" for never (or before BACK)."""
    day = _date(date)
    if not day or day > today:
        return ""
    n = (today - day).days
    return "Today" if n == 0 else "Yesterday" if n == 1 else f"{n} days ago" if n <= BACK else ""


def week(days: Iterable[str], today: dt.date) -> List[dict]:
    """This week, Monday to Sunday."""
    days = set(days)
    monday = today - dt.timedelta(days=today.weekday())
    out = []
    for i, letter in enumerate("MTWTFSS"):
        day = monday + dt.timedelta(days=i)
        out.append(
            {
                "letter": letter,
                "name": day.strftime("%A"),
                "done": day.isoformat() in days,
                "today": day == today,
            }
        )
    return out
