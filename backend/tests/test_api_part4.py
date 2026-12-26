"""App API part 4: programs and their days, recipes, the macro calculator, and workouts
done with no signal (previewed, finished late, sent whole)."""

import datetime as dt

import pytest
from test_api_part2 import (  # noqa: F401  (fixtures)
    PROFILE_FORM,
    PUSH,
    _auth,
    _guest,
    _log,
    _start,
    content,
    synced,
)

PROGRAM = "8-week-challenge"


def iso(value):
    return value.strftime("%Y-%m-%dT%H:%M:%S.000Z")


@pytest.fixture
def live(synced):  # noqa: F811
    """The program published, as it will be."""
    synced.db.programs.update_many({}, {"$set": {"publish_status": "published", "active": True}})
    yield synced
    for name in ("program_day_progress", "program_week_progress", "weight_log"):
        synced.db[name].delete_many({})


# --------------------------------------------------------------------------
# Programs
# --------------------------------------------------------------------------
def _program(client, h, query=""):
    return client.get(f"/api/v1/programs/{PROGRAM}{query}", headers=h).get_json()


def _day_url(p, day=None, week=1):
    day = day or p["weeks"][week - 1]["days"][0]["key"]
    return f"/api/v1/programs/{p['slug']}/weeks/{week}/days/{day}?level={p['level']}&env={p['env']}"


def test_program_page_has_the_setup_the_weeks_and_what_is_next(client, live):
    h = _guest(client)
    p = _program(client, h)
    assert p["level"] == "beginner" and p["env"] == "gym"
    assert [w["number"] for w in p["weeks"]] == list(range(1, len(p["weeks"]) + 1))
    assert p["weeks"][0]["open"] and not p["weeks"][1]["open"]
    first = p["weeks"][0]["days"][0]
    assert first["exercises"] and first["minutes"] and first["color"].startswith("#")
    assert p["next"]["week"] == 1 and p["next"]["key"] == first["key"]
    assert p["progress"]["done_days"] == 0 and not p["progress"]["started"]
    # the cards on the page: what the plan is, and the first exercises of a day
    assert p["about"] and p["about"] != p["summary"] and p["session_minutes"]
    assert len(p["next"]["names"]) == 3 and p["next"]["names"] == first["names"]
    day = client.get(_day_url(p), headers=h).get_json()
    assert [d["key"] for d in day["days"]] == [d["key"] for d in p["weeks"][0]["days"]]


def test_the_program_for_their_goal_comes_first(client, live):
    h = _guest(client)
    asked = client.get("/api/v1/programs?goal=lose_fat", headers=h).get_json()["items"]
    assert [p["for_you"] for p in asked][0] and asked[0]["slug"] == PROGRAM
    plain = client.get("/api/v1/programs", headers=h).get_json()["items"]
    assert not any(p["for_you"] for p in plain)


def test_program_setup_follows_the_ask_then_what_they_usually_pick(client, live):
    h = _guest(client)
    assert _program(client, h, "?prefer_level=advanced&prefer_env=home")["level"] == "advanced"
    p = _program(client, h, "?level=intermediate&env=home&prefer_level=advanced")
    assert (p["level"], p["env"]) == ("intermediate", "home")
    # Trained at one setup: it comes back to that one.
    client.post(_day_url(p), json={"done": True}, headers=h)
    again = _program(client, h, "?prefer_level=advanced&prefer_env=gym")
    assert (again["level"], again["env"]) == ("intermediate", "home")


def test_a_day_lists_its_exercises_and_can_be_ticked(client, live):
    h = _guest(client)
    p = _program(client, h)
    day = client.get(_day_url(p), headers=h).get_json()
    assert day["items"] and day["open"] and not day["day"]["done"]
    assert day["items"][0]["exercise"]["works"]["primary"] and day["items"][0]["sets"]
    done = client.post(_day_url(p), json={"done": True}, headers=h).get_json()
    assert done["day"]["done"] and done["next"]["key"] != day["day"]["key"]
    undone = client.post(_day_url(p), json={"done": False}, headers=h).get_json()
    assert not undone["day"]["done"]


def test_a_locked_week_cannot_be_ticked_or_missing_ones_found(client, live):
    h = _guest(client)
    p = _program(client, h)
    locked = client.post(_day_url(p, week=2), json={"done": True}, headers=h)
    assert locked.status_code == 409 and locked.get_json()["error"]["code"] == "locked"
    assert client.get("/api/v1/programs/nope", headers=h).status_code == 404
    assert client.get(_day_url(p, "nope"), headers=h).status_code == 404
    assert client.get(f"/api/v1/programs/{PROGRAM}").status_code == 401


def test_a_program_day_starts_and_finishing_it_ticks_the_day(client, live):
    h = _guest(client)
    p = _program(client, h)
    day = client.get(_day_url(p), headers=h).get_json()
    body = {"from": "program", "hub": p["slug"], "week": 1, "day": day["day"]["key"]}
    body.update(level=p["level"], env=p["env"])
    w = _start(client, h, body).get_json()["workout"]
    assert w["source"]["key"] == day["train_key"]
    _log(client, h, w, weight="50", reps="10", seconds="30", minutes="5")
    client.post("/api/v1/workout/finish", json={"wid": w["id"]}, headers=h)
    assert client.get(_day_url(p), headers=h).get_json()["day"]["done"]


# --------------------------------------------------------------------------
# Recipes and the calculator
# --------------------------------------------------------------------------
def test_recipes_list_and_detail(client, live):
    h = _guest(client)
    got = client.get("/api/v1/recipes", headers=h).get_json()
    assert len(got["items"]) >= 20 and {m["key"] for m in got["meals"]} >= {"breakfast"}
    one = got["items"][0]
    assert one["kcal"] and one["protein"] and one["minutes"]
    full = client.get(f"/api/v1/recipes/{one['slug']}", headers=h).get_json()
    assert full["steps"] and list(full["ingredients"]) == [str(n) for n in range(1, 9)]
    assert full["ingredients"]["1"] != full["ingredients"]["4"]
    for line in full["ingredients"]["2"]:  # the same line whole, and in two columns
        assert line["text"] == " ".join(x for x in (line["amount"], line["item"]) if x)
    assert client.get("/api/v1/recipes/nope", headers=h).status_code == 404


def test_calculator_from_empty_to_targets(client, live):
    h = _guest(client)
    empty = client.get("/api/v1/macros/profile", headers=h).get_json()
    assert empty["profile"] is None and empty["targets"] is None
    assert [g["key"] for g in empty["options"]["goals"]] == ["cut", "maintain", "bulk"]
    bad = client.post("/api/v1/macros/profile", json={**PROFILE_FORM, "age": "15"}, headers=h)
    assert bad.status_code == 400 and "adults" in bad.get_json()["error"]["fields"]["age"]
    got = client.post("/api/v1/macros/profile", json=PROFILE_FORM, headers=h).get_json()
    assert got["profile"]["height_ft"] == 5 and got["profile"]["weight_lb"] == 185
    today = client.get("/api/v1/macros/today", headers=h).get_json()
    assert today["targets"]["kcal"] == got["targets"]["kcal"]


def test_goal_and_targets_by_hand(client, live):
    h = _guest(client)
    post = lambda body: client.post("/api/v1/macros/targets", json=body, headers=h)  # noqa: E731
    assert post({"goal": "bulk"}).status_code == 409
    cut = client.post("/api/v1/macros/profile", json=PROFILE_FORM, headers=h).get_json()["targets"]
    bulk = post({"goal": "bulk"}).get_json()["targets"]
    assert bulk["goal"] == "bulk" and bulk["kcal"] > cut["kcal"]
    mine = post({"kcal": 2500, "protein": 180, "carbs": 250, "fat": 80}).get_json()["targets"]
    assert mine["custom"] and mine["protein"] == 180
    assert mine["calculated"]["kcal"] == bulk["kcal"]
    every = client.get("/api/v1/macros/profile", headers=h).get_json()["all"]
    assert set(every) == {"cut", "maintain", "bulk"} and every["cut"]["kcal"] == cut["kcal"]
    assert every["bulk"]["custom"] and every["bulk"]["kcal"] == 2500 and not every["cut"]["custom"]
    low = post({"kcal": 900, "protein": 100, "carbs": 50, "fat": 30})
    assert low.status_code == 400 and "doctor" in low.get_json()["error"]["fields"]["kcal"]
    assert post({"reset": True}).get_json()["targets"]["kcal"] == bulk["kcal"]


def test_recipes_come_with_their_sorts(client, live):
    got = client.get("/api/v1/recipes", headers=_guest(client)).get_json()
    assert {g["key"] for g in got["goals"]} == {"cut", "maintain", "bulk"}
    assert {"protein", "kcal", "lean"} <= {s["key"] for s in got["sorts"]}
    for sort in got["sorts"]:
        assert sort["unit"] and all(sort["by"] in item for item in got["items"])
    assert all(item["name"].lower() in item["find"] for item in got["items"])


def test_weigh_ins_and_progress(client, live):
    h = _guest(client)
    today = dt.datetime.utcnow().date()
    empty = client.get("/api/v1/macros/progress?units=lb", headers=h).get_json()
    assert (empty["weight"], empty["intake"], empty["projection"]) == ([], None, None)

    def weigh(ago, weight, units="lb"):
        day = (today - dt.timedelta(days=ago)).isoformat()
        body = {"weight": weight, "date": day, "units": units}
        return client.post("/api/v1/macros/weight", json=body, headers=h)

    assert weigh(1, "190").status_code == 201  # no calculator needed
    got = weigh(0, "188").get_json()
    assert [p["weight"] for p in got["weight"]] == [190, 188] and got["unit"] == "lb"
    assert 188 < got["weight"][1]["trend"] < 190
    assert got["moved"]["month"] == "Down 0.2 lb in 1 day"
    assert weigh(0, "86", "kg").get_json()["weight"][-1]["weight"] == 86  # the day's last counts
    for bad in ("", "abc", "9", "9999"):
        assert weigh(0, bad).status_code == 400

    client.post("/api/v1/macros/profile", json=PROFILE_FORM, headers=h)
    client.post("/api/v1/macros/log", json={"name": "Rice", "kcal": 700}, headers=h)
    query = "/api/v1/macros/progress?units=lb&period=month&weeks=26"
    got = client.get(query, headers=h).get_json()
    assert len(got["intake"]["bars"]) == 30 and got["intake"]["bars"][-1]["kcal"] == 700
    way = got["projection"]
    assert way["weeks"] == 26 and len(way["target"]["points"]) == 27 and way["logged"] is None
    assert way["target"]["points"][0] > way["target"]["points"][-1]  # a cut
    day = got["weight"][-1]["date"]
    left = client.delete(f"/api/v1/macros/weight/{day}?units=lb", headers=h).get_json()["weight"]
    assert [p["weight"] for p in left] == [190]
    assert client.delete(f"/api/v1/macros/weight/{day}", headers=h).status_code == 404
    other = _guest(client)
    assert client.get("/api/v1/macros/progress", headers=other).get_json()["weight"] == []
    assert client.get("/api/v1/macros/progress").status_code == 401


def test_food_to_add_again(client, live, nfg_app):
    h = _guest(client)
    log = lambda **b: client.post("/api/v1/macros/log", json=b, headers=h)  # noqa: E731
    assert client.get("/api/v1/macros/today", headers=h).get_json()["recent"] == []
    log(name="Oats", kcal=400)
    log(name="Rice", kcal=300)
    log(name="Oats", kcal=400)
    slug = client.get("/api/v1/recipes", headers=h).get_json()["items"][0]["slug"]
    log(recipe=slug, servings=2)
    recent = client.get("/api/v1/macros/today", headers=h).get_json()["recent"]
    assert [r["name"] for r in recent[1:]] == ["Oats", "Rice"]
    assert recent[0]["recipe"] == slug and recent[0]["servings"] == 2


def test_food_and_weight_logged_with_no_signal_arrive_later(client, live, nfg_app):
    h = _guest(client)
    today = dt.datetime.utcnow().date()
    day = (today - dt.timedelta(days=3)).isoformat()
    body = {"name": "Soup", "kcal": 250, "date": day, "client_id": "phone-1"}
    first = client.post("/api/v1/macros/log", json=body, headers=h)
    again = client.post("/api/v1/macros/log", json=body, headers=h)
    assert (first.status_code, again.status_code) == (201, 200)
    assert first.get_json() == again.get_json() and first.get_json()["date"] == day
    assert nfg_app.db.food_log.count_documents({"client_id": "phone-1"}) == 1
    # someone else's phone may use the same id
    assert client.post("/api/v1/macros/log", json=body, headers=_guest(client)).status_code == 201
    got = client.post("/api/v1/macros/weight", json={"weight": "180", "date": day}, headers=h)
    assert got.get_json()["weight"][0]["date"] == day
    for bad in ((today - dt.timedelta(days=60)).isoformat(), "2099-01-01", "nonsense", ""):
        got = client.post("/api/v1/macros/log", json=dict(body, date=bad, client_id=""), headers=h)
        assert got.get_json()["date"] == today.isoformat()


def test_a_program_says_how_it_works_and_can_start_over(client, live):
    h = _guest(client)
    p = client.get("/api/v1/programs/8-week-challenge", headers=h).get_json()
    assert p["phases"][0]["weeks"][0] == 1 and "×" in p["phases"][0]["main"]
    assert p["rules"] and all(isinstance(r, str) for r in p["rules"])
    setup = {"level": p["level"], "env": p["env"]}
    client.post(_day_url(p), json=dict(setup, done=True), headers=h)
    query = {"query_string": setup, "headers": h}
    got = client.get("/api/v1/programs/8-week-challenge", **query).get_json()
    assert got["progress"]["done_days"] == 1
    got = client.post("/api/v1/programs/8-week-challenge/reset", json=setup, headers=h).get_json()
    assert got["progress"]["done_days"] == 0 and not got["progress"]["started"]
    assert client.post("/api/v1/programs/nope/reset", json=setup, headers=h).status_code == 404


def test_coachs_picks_come_with_their_pictures(client, live):
    picks = client.get("/api/v1/picks", headers=_guest(client)).get_json()
    assert picks["title"] and picks["items"][0]["works"]["primary"]
    assert any(item["art"] for item in picks["items"])


def test_the_mixer_has_more_to_pick_from(client, live):
    mix = client.get("/api/v1/mix?g=chest&g=back&level=beginner", headers=_guest(client)).get_json()
    inside = {i["slug"] for tier in mix["tiers"] for i in tier["items"]}
    assert mix["more"] and not inside & {i["slug"] for i in mix["more"]}
    assert all(
        i["sets"] and i["reps"] and i["hits"]["main"] + i["hits"]["also"] for i in mix["more"]
    )


def test_an_exercise_comes_with_its_picture_and_more_like_it(client, live):
    h = _guest(client)
    x = client.get("/api/v1/exercises/barbell-bench-press", headers=h).get_json()
    for key, folder in (("art", "s"), ("art_big", "s/big")):
        assert x[key].startswith(f"/static/img/body/{folder}/{x['slug']}.webp?v=")
        asked = client.get(x[key])
        assert asked.status_code == 200 and asked.mimetype == "image/webp"
    near = {v["slug"] for v in x["variations"]} | {x["slug"]}
    assert len(x["like"]) == 10 and not near & {y["slug"] for y in x["like"]}
    assert all(y["art"] for y in x["like"])


def test_the_account_page_counts_the_days_trained(client, live):
    h = _guest(client)
    w = _start(client, h, PUSH).get_json()["workout"]
    _log(client, h, w, weight="50", reps="10")
    client.post("/api/v1/workout/finish", json={"wid": w["id"]}, headers=h)
    assert client.get("/api/v1/me?days=1", headers=h).get_json()["days_trained"] == 1
    assert "days_trained" not in client.get("/api/v1/me", headers=h).get_json()


# --------------------------------------------------------------------------
# No signal
# --------------------------------------------------------------------------
NOW = dt.datetime.utcnow


def _import(client, h, w, *, client_id="phone-0001", start=None, end=None, **more):
    end = end or NOW() - dt.timedelta(hours=2)
    start = start or end - dt.timedelta(minutes=40)
    body = {
        "client_id": client_id,
        "title": w["title"],
        "started_at": iso(start),
        "finished_at": iso(end),
        "date": start.date().isoformat(),
        "units": "imperial",
        "items": [
            {
                "key": i["key"],
                "slug": i["slug"],
                "name": i["name"],
                "reps": i["target"]["reps"],
                "rows": [
                    {"done": n == 0, "weight": "100", "reps": "8", "seconds": "30", "minutes": "5"}
                    for n, _ in enumerate(i["rows"])
                ],
            }
            for i in w["items"]
        ],
        **PUSH,
        **more,
    }
    return client.post("/api/v1/workouts/import", json=body, headers=h)


def _preview(client, h, body=None):
    return _start(client, h, {**(body or PUSH), "preview": True}).get_json()["workout"]


def test_preview_starts_nothing(client, live):
    h = _guest(client)
    w = _preview(client, h)
    assert w["id"] == "" and w["items"][0]["rows"][0]["suggested"]["reps"]
    assert client.get("/api/v1/workout", headers=h).get_json()["workout"] is None
    assert live.db.training_sessions.count_documents({}) == 0


def test_a_workout_done_offline_lands_in_history_once(client, live):
    h = _guest(client)
    w = _preview(client, h)
    first = _import(client, h, w)
    assert first.status_code == 201
    got = first.get_json()["workout"]
    assert got["sets"] == len(w["items"]) and got["minutes"] == 40
    assert got["source"]["kind"] == "session" and got["title"] == w["title"]
    again = _import(client, h, w).get_json()["workout"]
    assert again["id"] == got["id"]
    history = client.get("/api/v1/workouts/history", headers=h).get_json()["items"]
    assert [x["id"] for x in history] == [got["id"]]
    # The next one suggests what was lifted offline.
    suggested = _preview(client, h)["items"][0]["rows"][0]["suggested"]
    assert suggested["weight"] == "100"


def test_an_offline_workout_leaves_the_one_in_progress_alone(client, live):
    h = _guest(client)
    running = _start(client, h).get_json()["workout"]
    assert _import(client, h, running, client_id="phone-0002").status_code == 201
    assert client.get("/api/v1/workout", headers=h).get_json()["workout"]["id"] == running["id"]


def test_an_offline_program_day_ticks_the_day(client, live):
    h = _guest(client)
    p = _program(client, h)
    key = p["weeks"][0]["days"][0]["key"]
    start = {"from": "program", "hub": p["slug"], "week": 1, "day": key}
    start.update(level=p["level"], env=p["env"])
    w = _preview(client, h, start)
    assert _import(client, h, w, **start).get_json()["workout"]["source"]["kind"] == "program"
    assert client.get(_day_url(p), headers=h).get_json()["day"]["done"]


def test_late_sets_join_the_workout_the_server_closed(client, live):
    h = _guest(client)
    w = _start(client, h).get_json()["workout"]
    _log(client, h, w, 0, 1, weight="90", reps="9")
    old = NOW() - dt.timedelta(hours=9)
    live.db.training_sessions.update_one(
        {}, {"$set": {"started_at": old, "updated_at": old, "items.0.rows.1.at": old}}
    )
    late = _log(client, h, w, weight="100", reps="8")
    assert late.status_code == 409 and late.get_json()["error"]["code"] == "workout_ended"
    end = old + dt.timedelta(minutes=50)
    got = _import(client, h, w, client_id=w["id"], start=old, end=end).get_json()["workout"]
    assert got["id"] == w["id"] and got["minutes"] == 50
    assert len(got["items"][0]["sets"]) == 2  # the one it had and the one from the phone
    assert live.db.training_sessions.count_documents({}) == 1


def test_finishing_late_keeps_the_real_time(client, live):
    h = _guest(client)
    w = _start(client, h).get_json()["workout"]
    _log(client, h, w, weight="100", reps="8")
    start = NOW() - dt.timedelta(hours=2)
    live.db.training_sessions.update_one({}, {"$set": {"started_at": start}})
    at = start + dt.timedelta(minutes=45)
    body = {"wid": w["id"], "finished_at": iso(at)}
    got = client.post("/api/v1/workout/finish", json=body, headers=h).get_json()["workout"]
    assert got["minutes"] == 45


@pytest.mark.parametrize(
    "change",
    [
        {"client_id": "x"},
        {"items": []},
        {"items": "nonsense"},
        {"started_at": "yesterday"},
        {"started_at": "2020-01-01T10:00:00Z", "finished_at": "2020-01-01T11:00:00Z"},
        {"started_at": "2099-01-01T10:00:00Z", "finished_at": "2099-01-01T11:00:00Z"},
    ],
)
def test_a_broken_import_is_refused(client, live, change):
    h = _guest(client)
    w = _preview(client, h)
    bad = _import(client, h, w, **change)
    assert bad.status_code == 400 and live.db.training_sessions.count_documents({}) == 0


def test_an_import_keeps_only_what_makes_sense(client, live):
    h = _guest(client)
    w = _preview(client, h)
    items = [
        {"slug": w["items"][0]["slug"], "rows": [{"done": True, "reps": "a lot"}, {"done": True}]},
        {"slug": {"$ne": ""}, "name": "<b>Odd</b>", "rows": [{"done": True, "reps": "8"}] * 50},
        "not an item",
    ]
    got = _import(client, h, w, items=items, title="x" * 500).get_json()["workout"]
    assert len(got["title"]) == 80 and got["sets"] == 12 and got["items"][0]["slug"] == ""
    nothing = _import(client, h, w, client_id="phone-0003", items=[{"slug": "a", "rows": [{}]}])
    assert nothing.get_json() == {"discarded": True}


def test_one_persons_offline_workout_never_touches_anothers(client, live):
    mine, theirs = _guest(client), _guest(client)
    w = _start(client, mine).get_json()["workout"]
    _log(client, mine, w, weight="100", reps="8")
    client.post("/api/v1/workout/finish", json={"wid": w["id"]}, headers=mine)
    got = _import(client, theirs, w, client_id=w["id"]).get_json()["workout"]
    assert got["id"] != w["id"]
    assert client.get(f"/api/v1/workouts/history/{w['id']}", headers=mine).get_json()["sets"] == 1
