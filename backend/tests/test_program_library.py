"""The programs written for a goal and a place: what content/PROGRAMS.md promises about them,
supersets and circuits from the file to the logger, and the Programs page."""

import copy
import re
from collections import defaultdict

import onboarding
import program_content as pc
import pytest
import taxonomy as tx
import training as tr
from test_programs_v2 import content, synced  # noqa: F401

CIRCUIT = "home-fat-loss"
MUSCLES = {
    "chest": {"chest", "upper_chest"},
    "back": {"lats", "upper_back"},
    "quads": {"quads"},
    "hamstrings": {"hamstrings"},
    "glutes": {"glutes"},
}


def _raw(programs, slug):
    return next(p for p in programs if p["slug"] == slug)


def _new(content):  # noqa: F811
    exercises, programs = content
    return exercises, [p for p in programs if p.get("where")]


def _tracks(content):  # noqa: F811
    exercises, programs = _new(content)
    for p in programs:
        for track in pc.expand_program(p, exercises)["tracks"]:
            yield p, track


# --------------------------------------------------------------------------
# What a program has to be
# --------------------------------------------------------------------------
def test_there_is_something_for_every_goal_and_place(content):  # noqa: F811
    _, programs = _new(content)
    assert len(programs) == 10
    found = defaultdict(list)
    for p in programs:
        found[p["for"]].append(p["where"])
    assert {k: len(v) for k, v in found.items()} == {
        "lose_fat": 4,
        "build_muscle": 3,
        "recomp": 3,
    }
    assert all(places.count("home") == 1 for places in found.values())
    assert len({p["weeks"] for p in programs}) >= 6  # lengths really differ


def test_exercises_are_published_and_at_the_right_level(content):  # noqa: F811
    by_slug = {e["slug"]: e for e in content[0]}
    order = list(tx.LEVELS)
    for p, track in _tracks(content):
        for day in track["weeks"][0]["days"]:
            names = [i["name"] for i in day["items"]]
            assert len(names) == len(set(names)), (track["slug"], day["label"])
            for it in day["items"]:
                ex = by_slug[it["workout_slug"]]
                where = (track["slug"], day["label"], ex["slug"])
                assert ex.get("status") == "published", where
                assert order.index(ex["level"]) <= order.index(track["level"]), where
                if p["where"] == "home":
                    assert set(ex["equipment"]) <= pc.HOME_EQUIPMENT, where


def test_home_fat_loss_needs_no_equipment(content):  # noqa: F811
    by_slug = {e["slug"]: e for e in content[0]}
    used = {
        it["workout_slug"]
        for p, track in _tracks(content)
        if p["slug"] == CIRCUIT and track["level"] != "advanced"
        for day in track["weeks"][0]["days"]
        for it in day["items"]
    }
    gear = {g for slug in used for g in by_slug[slug]["equipment"]}
    assert not gear & {"dumbbell", "bench", "resistance_band", "kettlebell"}, gear


def test_big_muscles_twice_a_week_with_enough_sets(content):  # noqa: F811
    by_slug = {e["slug"]: e for e in content[0]}
    for _, track in _tracks(content):
        days, most = defaultdict(set), defaultdict(float)
        for week in track["weeks"]:
            sets = defaultdict(float)
            for day in week["days"]:
                for it in day["items"]:
                    ex = by_slug[it["workout_slug"]]
                    if ex["category"] != "strength":
                        continue
                    first = set(ex["muscles"].get("primary") or [])
                    also = set(ex["muscles"].get("secondary") or [])
                    for name, group in MUSCLES.items():
                        if first & group:
                            days[name].add(day["key"])
                        share = 1 if first & group else 0.5 if also & group else 0
                        sets[name] += share * it["sets"]
            for name in MUSCLES:
                most[name] = max(most[name], sets[name])
        for name in MUSCLES:
            assert len(days[name]) >= 2, (track["slug"], name, days[name])
            if name != "glutes":
                assert 6 <= most[name] <= 23, (track["slug"], name, most[name])


def test_sessions_take_about_as_long_as_the_card_says(content):  # noqa: F811
    for p, track in _tracks(content):
        minutes = [d["minutes"] for w in track["weeks"] for d in w["days"]]
        average = sum(minutes) / len(minutes)
        assert abs(average - p["session_minutes"]) <= 8, (track["slug"], average)
        assert max(minutes) <= p["session_minutes"] + 18, (track["slug"], max(minutes))


def test_every_program_says_how_to_eat_and_beginners_see_a_doctor(content):  # noqa: F811
    goal = {"lose_fat": "Cut", "build_muscle": "Bulk", "recomp": "Maintain"}
    for p in _new(content)[1]:
        rules = " ".join(p["rules"])
        assert "in Macros" in rules and goal[p["for"]] in rules, p["slug"]
        assert "Protein" in rules, p["slug"]
        assert 4 <= len(p["rules"]) <= 9, p["slug"]
        if "beginner" in p["levels"]:
            assert "doctor" in rules, p["slug"]


# --------------------------------------------------------------------------
# From the file to the week
# --------------------------------------------------------------------------
def test_a_circuit_shares_its_sets_and_rests_after_the_round(content):  # noqa: F811
    exercises, programs = content
    hub = pc.expand_program(_raw(programs, CIRCUIT), exercises)
    assert {t["env"] for t in hub["tracks"]} == {"home"}
    track = next(t for t in hub["tracks"] if t["level"] == "beginner")
    items = track["weeks"][0]["days"][0]["items"]
    assert {i["together"] for i in items} == {1} and {i["sets"] for i in items} == {3}
    assert [i["rest"] for i in items] == ["20s"] * 5 + ["90s"]
    assert next(i for i in items if i["workout_slug"] == "doorframe-row")["reps"].endswith(
        "each side"
    )
    cardio = track["weeks"][0]["days"][1]["items"]
    assert all("together" not in i for i in cardio) and cardio[0]["reps"] == "25 min"


def test_minutes_count_timed_work_and_both_sides():
    assert pc.work_seconds("20 min") == 1200
    assert pc.work_seconds("30 s") == pc.work_seconds("10") == 40
    assert pc.work_seconds("10 each side") == 70
    walk = [{"sets": 1, "reps": "30 min", "rest": "0s"}]
    assert pc.estimate_minutes(walk) == 35


@pytest.mark.parametrize(
    "change, message",
    [
        (lambda p: p.update({"for": "abs"}), "for must be one of"),
        (lambda p: p.update(where="park"), "where must be home or gym"),
        (
            lambda p: p["levels"]["beginner"]["days"][0]["items"][1].pop("with"),
            "needs two or more exercises in a row",
        ),
        (
            lambda p: p["levels"]["beginner"]["days"][0]["items"][0].update(role="heavy"),
            "one that every phase has",
        ),
        (
            lambda p: p["levels"]["beginner"]["days"][0]["items"][0].update(
                exercise="barbell-back-squat"
            ),
            "doesn't fit a program for home",
        ),
        (lambda p: p["phases"][0].update(quick="soon"), "quick must be a time"),
    ],
)
def test_validation_of_the_newer_keys(content, change, message):  # noqa: F811
    exercises, programs = content
    raw = copy.deepcopy(_raw(programs, CIRCUIT))
    if "two or more" in message:  # one on its own at the end of the day
        items = raw["levels"]["beginner"]["days"][0]["items"]
        change(raw)
        assert items[1].get("with") is None
    else:
        change(raw)
    errors = pc.validate_program(raw, f"{CIRCUIT}.yaml", {e["slug"]: e for e in exercises})
    assert any(message in e for e in errors), errors


def test_card_facts():
    hub = {"days_per_week": [3, 4], "session_minutes": 30, "goal_key": "recomp", "where": "gym"}
    facts = pc.card_facts(dict(hub, levels=["beginner", "intermediate"]))
    assert facts == ["3–4 days a week", "~30 min", "Beginner to Intermediate"]
    assert pc.card_facts(dict(hub, levels=list(tx.LEVELS)))[-1] == "All levels"
    assert pc.card_facts(dict(hub, where="", levels=["advanced"]))[2:] == ["Advanced"]
    assert pc.card_facts({"days_per_week": 3}) == ["3 days a week"]  # built in Admin


@pytest.mark.parametrize(
    "days, name",
    [
        (["Full Body"] * 3, "Full Body"),
        (["Full Body", "Cardio", "Full Body"], "Full Body + Cardio"),
        (["Upper", "Lower", "Upper", "Lower"], "Upper Lower"),
        (["Push", "Pull", "Legs"], "Push Pull Legs"),
        (["Push", "Pull", "Lower", "Push", "Pull", "Lower"], "Push Pull Legs"),
        (["Push", "Pull", "Legs", "Upper", "Lower"], "5-Day Split"),
        (["Lower", "Upper", "Lower"], "Legs and Glutes"),
        (["Arms"], ""),
    ],
)
def test_a_card_says_what_kind_of_week_it_is(days, name):
    assert pc.split_name(days) == name
    assert len(list(pc.usual_days(len(days)))) == len(days)


def test_card_tags_are_the_words_of_the_filters():
    days = ["Full Body", "Full Body"]
    hub = {"goal_key": "lose_fat", "where": ""}
    assert pc.card_tags(hub, days) == ["Full Body", "Lose Fat", "Gym or Home"]
    assert pc.card_tags({"goal_key": "recomp", "where": "home"}, [])[-1] == "Home"
    assert pc.card_tags({}, days) == ["Full Body"]  # made in Admin
    assert onboarding.filters_of(hub) == ["lose_fat", "home"]
    assert onboarding.filters_of({"goal_key": "recomp", "where": "gym"}) == ["recomp"]


# --------------------------------------------------------------------------
# In the logger
# --------------------------------------------------------------------------
def _item(done, total, group=0):
    rows = [{"done": n < done} for n in range(total)]
    return {"rows": rows, "sets_target": total, "together": group, "rest": "60s"}


def test_the_workout_goes_round_a_circuit():
    assert tr.current_index([_item(1, 3, 1), _item(0, 3, 1), _item(0, 3)]) == 1
    assert tr.current_index([_item(1, 3, 1), _item(1, 3, 1), _item(0, 3)]) == 0
    assert tr.current_index([_item(3, 3, 1), _item(3, 3, 1), _item(0, 3)]) == 2
    assert tr.current_index([_item(1, 3), _item(0, 3)]) == 0  # not together: finish it first


def test_what_it_says_above_them():
    assert tr.together_text([_item(0, 3, 1)] * 2) == (
        "Superset",
        "One set of each, then rest 60 s",
    )
    assert tr.together_text([_item(0, 4, 1)] * 5) == ("Circuit", "4 rounds, rest 60 s after each")


def test_circuit_day_from_page_to_workout(synced, client):  # noqa: F811
    url = f"/programs/{CIRCUIT}/week/1?level=beginner&env=home&day=full-body-a"
    page = client.get(url).get_data(as_text=True)
    assert "Circuit" in page and "3 rounds, rest 90 s after each" in page
    start = {"from": "program", "hub": CIRCUIT, "week": "1", "day": "full-body-a"}
    resp = client.post("/train/start", data=dict(start, level="beginner", env="home"))
    assert resp.status_code == 302
    doc = synced.db.training_sessions.find_one({"source.hub": CIRCUIT})
    assert [i["together"] for i in doc["items"]] == [1] * 6
    html = client.get("/train/session").get_data(as_text=True)
    assert "3 rounds, rest 90 s after each" in html and "Optional: keep going" not in html


def test_the_app_gets_the_same(synced, client):  # noqa: F811
    token = client.post("/api/v1/auth/guest").get_json()["token"]
    h = {"Authorization": f"Bearer {token}"}
    items = client.get("/api/v1/programs?goal=recomp&level=beginner&env=home", headers=h)
    items = items.get_json()["items"]
    assert len(items) == 13 and items[0]["slug"] == "home-recomp" and items[0]["for_you"]
    card = next(i for i in items if i["slug"] == CIRCUIT)
    assert card["goal_key"] == "lose_fat" and card["where"] == "home"
    assert card["facts"] == ["4 days a week", "~30 min", "All levels"]
    assert card["tags"] == ["Full Body + Cardio", "Lose Fat", "Home"]
    assert [d["day"] for d in card["week"]] == [0, 1, 3, 4]

    page = client.get("/api/v1/programs/lift-and-walk?level=beginner", headers=h).get_json()
    assert page["where"] == "gym" and ["cardio", "15 min"] in page["phases"][0]["extra"]
    home = client.get(f"/api/v1/programs/{CIRCUIT}", headers=h).get_json()
    assert home["where"] == "home" and home["kit"] == "No equipment"

    start = {"from": "program", "hub": CIRCUIT, "week": 1, "day": "full-body-a"}
    start.update(level="beginner", env="home")
    w = client.post("/api/v1/workout/start", json=start, headers=h).get_json()["workout"]
    assert [i["together"] for i in w["items"]] == [1] * 6 and w["current"] == 0


# --------------------------------------------------------------------------
# The page
# --------------------------------------------------------------------------
def test_programs_page_order_and_chips(synced, client):  # noqa: F811
    client.set_cookie("nfg_goal", "build_muscle")
    html = client.get("/programs").get_data(as_text=True)
    assert html.index("Muscle for Beginners") < html.index("Lift and Walk")  # theirs first
    everything = _shown(html)
    assert len(everything) == html.count('class="nfg-poster ') > 10
    home = _shown(client.get("/programs?for=home").get_data(as_text=True))
    assert "Home Muscle" in home and "8 Week Challenge" in home
    assert "Lift and Walk" not in home and "Power and Size" not in home
    lose = _shown(client.get("/programs?for=lose_fat").get_data(as_text=True))
    assert "The Strong Cut" in lose and "Home Muscle" not in lose
    assert _shown(client.get("/programs?for=%3Cscript%3E").get_data(as_text=True)) == everything


def _shown(html):
    """The programs on the page that aren't hidden: a chip only shows and hides."""
    cards = re.findall(r'<a class="nfg-poster ([^>]*)>(.*?)</a>', html, re.S)
    name = r'nfg-poster-title">([^<]+)'
    return [re.search(name, inside).group(1) for tag, inside in cards if "hidden" not in tag]


def test_the_one_you_are_in_is_on_top():
    cards = [
        {"slug": "a", "goal_key": "lose_fat"},
        {"slug": "b", "goal_key": "build_muscle", "started": True},
        {"slug": "c"},
        {"slug": "d", "goal_key": "recomp"},
        {"slug": "e", "goal_key": "recomp", "started": True, "finished": True},
    ]
    order = [c["slug"] for c in onboarding.train_order("recomp", cards)]
    assert order == ["b", "d", "e", "a", "c"]


def test_a_level_a_program_does_not_have(synced):  # noqa: F811
    assert synced._nearest_level("advanced", ["beginner", "intermediate"]) == "intermediate"
    assert synced._nearest_level("beginner", ["intermediate", "advanced"]) == "intermediate"
    assert synced._nearest_level("intermediate", ["beginner", "advanced"]) == "beginner"
    assert synced._nearest_level("", ["intermediate"]) == "intermediate"
    assert synced._nearest_level("advanced", []) == "beginner"
