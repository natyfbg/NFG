"""What Home puts first (next_up.py): the rules, the site's card, and what the app is sent."""

import datetime as dt
import json
import re
from pathlib import Path

import next_up
import program_content as pc
import pytest
from test_programs_v2 import HUB, content, synced  # noqa: F401

CASES = json.loads((Path(__file__).parent / "next_up_cases.json").read_text(encoding="utf-8"))
TODAY = dt.date.fromisoformat(CASES["today"])  # a Saturday
SPLITS = ["push", "pull", "lower", "arms", "core", "stretch"]
ME = "guest-home"
WORKED = {"push": "barbell-bench-press", "pull": "barbell-row", "lower": "leg-press"}


@pytest.mark.parametrize("case", CASES["waiting"], ids=lambda c: c["why"])
def test_the_longest_waiting(case):
    got = next_up.longest_waiting(case["last"], case.get("available", SPLITS), TODAY)
    assert got == case["next"]


@pytest.mark.parametrize("case", CASES["kinds"], ids=lambda c: c["why"])
def test_which_kind_of_day_it_was(case):
    docs, items = {}, []
    for i, it in enumerate(case["items"]):
        docs[str(i)] = {
            "muscles": {"primary": it["works"]},
            "category": "mobility" if it.get("stretch") else "strength",
        }
        items.append({"slug": str(i), "rows": [{"done": True}] * it["sets"] + [{"done": False}]})
    assert next_up.splits_of({"items": items}, docs) == case["kinds"]


@pytest.mark.parametrize("case", CASES["program"], ids=lambda c: c["why"])
def test_the_program_comes_first(case):
    assert next_up.follows_program(case["ticked"], case["days"], TODAY) is case["first"]


def test_the_day_it_was_planned_for():
    for weekday, text in CASES["planned"]:
        assert next_up.planned(weekday, TODAY) == text, weekday


def test_how_long_ago():
    for date, text in CASES["ago"]:
        assert next_up.ago(date, TODAY) == text, date
    assert next_up.ago(None, TODAY) == ""


def test_the_week_starts_on_monday():
    week = next_up.week(["2026-12-21", "2026-12-20", "2026-12-26"], TODAY)
    assert "".join(d["letter"] for d in week) == "MTWTFSS"
    assert [d["name"] for d in week if d["done"]] == ["Monday", "Saturday"]
    assert [d["name"] for d in week if d["today"]] == ["Saturday"]


def test_every_program_day_has_a_drawing(content):  # noqa: F811
    import bodyglyphs

    tracks = [t for p in content[1] for t in pc.expand_program(p, content[0])["tracks"]]
    names = {d["key"] for t in tracks for w in t["weeks"] for d in w["days"]}
    assert len(names) > 3
    for name in names:
        trains = next_up.day_trains(name)
        assert not trains or trains[0] in bodyglyphs.CARDS, name


def _today():
    return dt.datetime.now(dt.timezone.utc).date()


def _train(db, ago, kind, sets=4):
    day = _today() - dt.timedelta(days=ago)
    at = dt.datetime.combine(day, dt.time(12))
    items = [{"slug": WORKED[kind], "group": "x", "rows": [{"done": True, "reps": 8}] * sets}]
    db.training_sessions.insert_one(
        {
            "viewer_id": ME,
            "status": "done",
            "title": kind,
            "local_date": day.isoformat(),
            "started_at": at,
            "finished_at": at,
            "items": items,
        }
    )


@pytest.fixture
def home(synced, client):  # noqa: F811
    client.set_cookie("nfg_vid", ME)

    def get(query=""):
        return client.get("/" + query).get_data(as_text=True)

    get.db, get.client = synced.db, client
    return get


def _card(html):
    found = re.search(r'<section class="nfg-next".*?</section>', html, re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", found.group(0))) if found else ""


def _tick(home, day="full-body-a", action="done"):
    home.client.post(
        f"/programs/{HUB}/week/1/day-status",
        data={"level": "beginner", "env": "gym", "day_key": day, "action": action},
    )


def test_home_is_as_before_until_someone_has_trained(home):
    html = home()
    assert not _card(html) and "Pick a session" in html and "Or pick a session" not in html
    _train(home.db, 40, "push")  # longer ago than it looks back
    assert not _card(home())


def test_home_suggests_what_waited_longest(home):
    _train(home.db, 2, "push")
    _train(home.db, 4, "pull")
    _train(home.db, 9, "lower")
    html = home()
    card = _card(html)
    assert "Next for you" in card and "Lower" in card and "Last trained 9 days ago" in card
    assert 'name="p" value="lower"' in html and "Or pick a session" in html
    # The session cards say when, and the untrained ones what they were.
    counts = re.findall(r'nfg-split-count">(.*?)</span>', html)
    assert [("days ago" in c) for c in counts] == [True, True, True, False, False, False]
    # It follows the level and the place, like the cards do.
    assert "Lower" in _card(home("?env=home"))


def test_home_after_todays_workout(home):
    _train(home.db, 3, "lower")
    _train(home.db, 0, "push")
    card = _card(home())
    assert "Done for today. Next:" in card and "Pull" in card and "Not in the last 4 weeks" in card


def test_home_shows_only_the_workout_in_progress(home):
    _train(home.db, 3, "lower")
    home.client.post("/train/start", data={"from": "exercise", "slug": "push-up"})
    html = home()
    assert "Workout in progress" in html and not _card(html)


def test_home_in_a_program(home):
    _tick(home)
    row = home.db.program_day_progress.find_one({"viewer_id": ME})
    assert row["local_date"] == _today().isoformat()
    html = home()
    card = _card(html)
    # A day ticked without logging counts for the week, and for the kinds of day it is.
    assert "Done for today. Next:" in card and "8 Week Challenge · week 1" in card
    assert "today: trained" in card and "day=full-body-b" in html
    assert re.search(r'name="day" value="full-body-b"', html)
    assert html.count("<br>Today</span>") == 3
    yesterday = _today() - dt.timedelta(days=1)
    home.db.program_day_progress.update_one(
        {"_id": row["_id"]},
        {
            "$set": {
                "local_date": yesterday.isoformat(),
                "completed_at": dt.datetime.combine(yesterday, dt.time(12)),
            }
        },
    )
    card = _card(home())
    assert "Full Body" in card and "Done for today" not in card
    # Gone quiet while they trained on their own: their own training comes first.
    home.db.program_day_progress.update_one(
        {"_id": row["_id"]}, {"$set": {"local_date": "2020-01-01"}}
    )
    _train(home.db, 2, "push")
    assert "Next for you" in _card(home())
    _tick(home, action="undo")
    assert home.db.program_day_progress.count_documents({"viewer_id": ME}) == 0


def test_the_app_gets_what_it_needs_to_say_the_same(home):
    client = home.client
    token = client.post("/api/v1/auth/guest").get_json()["token"]
    h = {"Authorization": f"Bearer {token}"}
    url = "/api/v1/sessions?level=beginner&env=gym"
    data = client.get(url, headers=h).get_json()
    assert data["days"] == [] and all(c["last"] == "" for c in data["items"])
    day = f"/api/v1/programs/{HUB}/weeks/1/days/full-body-a"
    body = {"level": "beginner", "env": "gym", "done": True, "date": _today().isoformat()}
    assert client.post(day, json=body, headers=h).status_code == 200
    data = client.get(url, headers=h).get_json()
    assert data["days"] == [_today().isoformat()]
    assert [c["split"] for c in data["items"] if c["last"]] == ["push", "pull", "lower"]
    push = data["items"][0]
    started = client.post(
        "/api/v1/workout/start",
        json={"from": "session", "p": push["key"], "level": "beginner", "env": "gym"},
        headers=h,
    ).get_json()
    assert started["workout"]["source"]["key"] == push["train_key"]
    program = client.get("/api/v1/programs", headers=h).get_json()["items"][0]["progress"]
    assert program["last"] == _today().isoformat()
    following = program["next"]
    assert following["day"] == "full-body-b" and following["split"] == "full-body"
    started = client.post(
        "/api/v1/workout/start",
        json={
            "from": "program",
            "hub": HUB,
            **{k: following[k] for k in ("week", "day", "level", "env")},
            "replace": True,
        },
        headers=h,
    ).get_json()
    assert started["workout"]["source"]["key"] == following["train_key"]
