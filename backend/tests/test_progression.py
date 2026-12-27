"""Weights that adjust themselves (progression.py): what to lift today, from the last times."""

import datetime as dt

import program_content as pc
import progression as pg
import pytest
import training as tr
from test_programs_v2 import content, synced  # noqa: F401

DAY = dt.date(2026, 12, 28)
LB = 0.45359237
BENCH = {"slug": "barbell-bench-press", "name": "Bench", "equipment_all": ["barbell", "bench"]}


def _past(*sets, reps="8–10", ago=3, planned=3, easy=False):
    """One earlier workout: sets of (lb, reps)."""
    return {
        "rows": [{"done": True, "weight_kg": round(w * LB, 3), "reps": r} for w, r in sets],
        "reps": reps,
        "sets": planned,
        "date": DAY - dt.timedelta(days=ago),
        "easy": easy,
    }


def _today(past, reps="8–10", gear=("barbell",), metric=False, easy=False):
    per_kg = 1 if metric else 1 / LB
    past = past if isinstance(past, list) else [past]
    return pg.today(reps, past, set(gear), metric, per_kg, DAY, easy)


def _said(past, **kw):
    plan = _today(past, **kw)
    return plan and pg.text(plan, f"{tr.show_number(plan['weight'])} lb")


@pytest.mark.parametrize(
    "sets, weight, why",
    [
        ([(135, 10)] * 3, 140, "up"),  # the top of the range on every set
        ([(135, 10), (135, 10), (135, 9)], 135, "again"),
        ([(135, 8), (135, 7), (135, 6)], 135, "again"),  # the first set was in the range
        ([(135, 7), (135, 6), (135, 6)], 120, "short"),  # none was
        ([(135, 10), (135, 10), (115, 10)], 140, "up"),  # goes by the weight of most sets
        ([(135, 12)] * 3, 140, "up"),
        ([(135, 15)] * 3, 150, "easy_sets"),  # way over: more than one step
        ([(300, 10)] * 3, 310, "up"),  # one step of 5 is under 2 %
        ([(135, 10)], 135, "again"),  # one set of three says too little
        ([(135, 5)], 135, "again"),
    ],
)
def test_double_progression(sets, weight, why):
    plan = _today(_past(*sets))
    assert (plan["weight"], plan["why"]) == (weight, why)


def test_a_light_dumbbell_earns_its_big_step_with_reps():
    gear = ("dumbbell",)
    plan = _today(_past(*[(15, 15)] * 3, reps="12–15"), reps="12–15", gear=gear)
    assert (plan["weight"], plan["aim"], plan["move"]) == (15, 17, "same")
    plan = _today(_past(*[(15, 17)] * 3, reps="12–15"), reps="12–15", gear=gear)
    assert plan["weight"] == 20
    short = _today(_past(*[(10, 7)] * 3, reps="12–15"), reps="12–15", gear=gear)
    assert short["weight"] == 10  # half of it would be silly


def test_steps_follow_the_unit_and_the_equipment():
    kg = lambda w: _past(*[(w / LB, 10)] * 3)  # noqa: E731
    assert _today(kg(60), metric=True)["weight"] == 62.5
    assert _today(kg(24), metric=True, gear=("dumbbell",))["weight"] == 26
    assert _today(kg(40), metric=True, gear=("kettlebell",))["weight"] == 44
    assert _today(_past(*[(52.5, 10)] * 3), gear=("dumbbell",))["weight"] == 55
    # Logged in kilograms, shown in pounds: the next one is a weight that exists.
    assert _today(kg(60))["weight"] == 135


def test_a_new_rep_range_moves_the_weight():
    past = _past(*[(100, 12)] * 3, reps="10–12")
    plan = _today(past, reps="6–8")
    assert plan["why"] == "range" and plan["weight"] == 110
    assert _today(_past(*[(135, 5)] * 5, reps="4–5"), reps="10–12")["weight"] == 115
    assert _today(_past(*[(100, 20)] * 3, reps="15–20"), reps="3–5")["weight"] <= 120  # never wild
    # A heavy day and a light day in one week: each goes by its own last time.
    heavy, light = _past(*[(185, 5)] * 4, reps="4–5", ago=5), _past(*[(135, 9)] * 3, ago=2)
    assert _today([light, heavy], reps="4–5")["weight"] == 190
    assert _today([light, heavy])["weight"] == 135


def test_easy_weeks_and_breaks_are_lighter_and_easy_weeks_do_not_count():
    normal, light = _past(*[(200, 10)] * 3, ago=9), _past(*[(180, 10)] * 2, ago=2, easy=True)
    assert _today(normal, easy=True)["weight"] == 180
    assert _today([light, normal])["weight"] == 205  # goes on from before the easy week
    assert _today(light) is None
    back = _today(_past(*[(200, 10)] * 3, ago=40))
    assert (back["weight"], back["why"], back["weeks"]) == (180, "break", 5)


def test_an_empty_bar_is_the_least():
    assert _today(_past(*[(45, 5)] * 3))["weight"] == 45
    assert _today(_past(*[(50, 5)] * 3))["weight"] == 45


@pytest.mark.parametrize("reps", ["AMRAP", "30–45 s", "40 m", "", "max"])
def test_it_stays_quiet_without_a_range(reps):
    assert _today(_past(*[(100, 10)] * 3), reps=reps) is None


def test_it_stays_quiet_when_the_sets_climbed_or_had_no_weight():
    assert _today(_past((95, 10), (115, 8), (135, 6))) is None
    assert pg.today("8–10", [], set(), False, 1, DAY) is None
    bare = {"rows": [{"done": True, "reps": 12}], "reps": "8–10", "sets": 3, "date": DAY}
    assert _today(bare) is None


def test_never_a_leap_and_never_nothing():
    for w in (2.5, 5, 10, 15, 20, 45, 52.5, 95, 135, 225, 405):
        for r in range(1, 25):
            for then, now in (("8–10", "8–10"), ("12–15", "4–6"), ("3–5", "15–20")):
                for gear in (("barbell",), ("dumbbell",), ("machine",)):
                    for easy in (False, True):
                        past = _past(*[(w, r)] * 3, reps=then)
                        plan = _today(past, reps=now, gear=gear, easy=easy)
                        assert plan["weight"] > 0
                        assert w * 0.5 <= plan["weight"] <= max(w * 1.2, w + 5), (w, r, plan)
                        assert plan["weight"] <= w or not easy, (w, r, plan)


def test_the_line_says_why():
    assert _said(_past(*[(135, 10)] * 3)) == "Go up to 140 lb: you got every rep last time."
    assert _said(_past(*[(135, 9)] * 3)) == "Stay at 135 lb until every set is 10."
    assert _said(_past(*[(135, 6)] * 3)) == "Try 120 lb: the reps fell short last time."
    assert _said(_past(*[(135, 10)] * 3), easy=True).startswith("Easy week: 120 lb")
    assert _said(_past(*[(135, 10)] * 3, ago=30)) == "It's been 4 weeks. Start at 120 lb."
    assert "6–8 reps" in _said(_past(*[(135, 10)] * 3), reps="6–8")


def test_light_weeks_are_known_by_their_name(content):  # noqa: F811
    exercises, programs = content
    light = {
        (p["slug"], phase["name"])
        for p in programs
        for body in [p, *p["levels"].values()]
        for phase in body.get("phases") or []
        if pg.is_easy_phase(phase["name"])
    }
    assert ("16-week-muscle-building", "Deload") in light
    assert ("the-strong-cut", "Reset") in light and ("home-recomp", "Check") in light
    assert not any(name in ("Test", "Peak", "Peak and reset", "Push") for _, name in light)
    for p in programs:  # a long program has one, or tests its weights at the end
        names = [phase["name"] for phase in p["phases"]]
        if p["weeks"] >= 9:
            assert any(pg.is_easy_phase(n) or n == "Test" for n in names), p["slug"]
    assert pc.ROLES  # the content module is what names them


# --------------------------------------------------------------------------
# In a workout
# --------------------------------------------------------------------------
def _item(reps="8–10", rows=3):
    return tr.make_item(BENCH, sets=rows, reps=reps)


def test_boxes_follow_the_plan_and_then_the_lifter():
    past = [_past(*[(135, 10)] * 3)]
    item = _item()
    plan = tr.todays_plan(item, BENCH, past, "imperial", DAY)
    ph = tr.placeholders(item, tr.last_rows(past), "imperial", plan)
    assert [(p["weight"], p["reps"], p["hint"]) for p in ph] == [("140", "9", "8–10")] * 3
    # They took 145: that's the weight for the rest.
    item["rows"][0] = {"done": True, "weight_kg": round(145 * LB, 3), "reps": 8}
    ph = tr.placeholders(item, tr.last_rows(past), "imperial", plan)
    assert [p["weight"] for p in ph[1:]] == ["145", "145"]


def test_a_blank_tick_logs_one_more_rep_while_the_weight_stays():
    past = [_past((135, 9), (135, 8), (135, 8))]
    plan = tr.todays_plan(_item(), BENCH, past, "imperial", DAY)
    ph = tr.placeholders(_item(), tr.last_rows(past), "imperial", plan)
    assert [(p["weight"], p["reps"]) for p in ph] == [("135", "10"), ("135", "9"), ("135", "9")]
    assert {p["hint"] for p in ph} == {"8–10"}  # the box still shows the range


def test_not_for_help_from_a_machine_or_for_body_weight():
    past = [_past(*[(60, 10)] * 3)]
    helped = dict(_item(), slug="assisted-pull-up")
    assert tr.todays_plan(helped, None, past, "imperial", DAY) is None
    assert tr.todays_plan(dict(_item(), kind="reps"), None, past, "imperial", DAY) is None
    assert tr.todays_plan(_item(), None, None, "imperial", DAY) is None


def _finish(client, h, start, sets):
    w = client.post("/api/v1/workout/start", json=start, headers=h).get_json()["workout"]
    item = w["items"][0]
    for row, (weight, reps) in enumerate(sets):
        body = {
            "wid": w["id"],
            "key": item["key"],
            "row": row,
            "weight": str(weight),
            "reps": str(reps),
        }
        assert client.post("/api/v1/workout/sets", json=body, headers=h).status_code == 200
    client.post("/api/v1/workout/finish", json={"wid": w["id"]}, headers=h)
    return item


def test_from_one_workout_to_the_next(synced, client):  # noqa: F811
    token = client.post("/api/v1/auth/guest").get_json()["token"]
    h = {"Authorization": f"Bearer {token}"}
    start = {"from": "program", "hub": "power-and-size", "week": 1, "day": "upper-a"}
    start.update(level="intermediate", env="gym")
    first = client.post("/api/v1/workout/start", json=start, headers=h).get_json()["workout"]
    assert first["items"][0]["today"] == "" and first["items"][0]["slug"] == BENCH["slug"]
    client.post("/api/v1/workout/discard", json={"wid": first["id"]}, headers=h)
    _finish(client, h, start, [(135, 6)] * 4)

    again = client.post("/api/v1/workout/start", json=dict(start), headers=h).get_json()
    item = again["workout"]["items"][0]
    assert item["today"] == "Go up to 140 lb: you got every rep last time."
    assert item["move"] == "up" and item["rows"][0]["suggested"]["weight"] == "140"
    assert item["last_time"].startswith("135 lb")
    # A blank tick logs what the box showed.
    tick = {"wid": again["workout"]["id"], "key": item["key"], "row": 0}
    row = client.post("/api/v1/workout/sets", json=tick, headers=h)
    assert row.get_json()["row"]["weight"] == "140"


def test_the_website_shows_the_same_line(synced, client):  # noqa: F811
    start = {"from": "exercise", "slug": BENCH["slug"]}
    client.post("/train/start", data=start)
    doc = synced.db.training_sessions.find_one({"status": "active"})
    item = doc["items"][0]
    high = pg.rep_range(item["reps"])[1]
    for row in range(len(item["rows"])):
        client.post(
            "/train/set", data={"key": item["key"], "row": row, "weight": 100, "reps": high}
        )
    client.post("/train/finish")
    client.post("/train/start", data=start)
    html = client.get("/train/session").get_data(as_text=True)
    assert "Go up to 105 lb: you got every rep last time." in html
    assert 'name="ph_weight" value="105"' in html


def test_an_easy_week_is_marked_on_the_workout(synced, client):  # noqa: F811
    form = {"from": "program", "hub": "the-strong-cut", "week": "1", "day": "upper-a"}
    form.update(level="intermediate", env="gym")
    track = synced.db.programs.find_one({"slug": "the-strong-cut-intermediate-gym"})
    weeks = synced.db.program_weeks
    assert pg.is_easy_phase(
        weeks.find_one({"program_id": track["_id"], "week_number": 10})["title"]
    )
    with synced.app.test_request_context():
        assert "easy" not in synced._training_source(form)[1]
        weeks.update_one(
            {"program_id": track["_id"], "week_number": 1}, {"$set": {"title": "Reset"}}
        )
        assert synced._training_source(form)[1]["easy"] is True
