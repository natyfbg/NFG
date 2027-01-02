"""App API part 2: workouts (start, log offline-safe, finish, history, bests), today's
macros, and creating an account from the app. Same rules as the website's logger."""

import datetime as dt
import re

import content_sync as cs
import macros as mx
import nutrition
import program_content as pc
import pytest

PUSH = {"from": "session", "p": "push", "level": "beginner", "env": "gym"}
PROFILE_FORM = {
    "units": "imperial",
    "sex": "male",
    "age": "32",
    "height_ft": "5",
    "height_in": "10",
    "weight_lb": "185",
    "activity": "moderate",
    "goal": "cut",
}


@pytest.fixture(scope="module")
def content():
    exercises, _ = cs.load_exercises()
    programs, _ = pc.load_programs(exercises)
    return exercises, programs


@pytest.fixture
def synced(nfg_app, content):
    exercises, programs = content
    cs.apply_sync(nfg_app.db, cs.plan_sync(nfg_app.db, exercises))
    pc.apply_program_sync(nfg_app.db, pc.plan_program_sync(nfg_app.db, programs, exercises))
    yield nfg_app
    for name in ("api_tokens", "training_sessions", "food_log", "macro_profiles"):
        nfg_app.db[name].delete_many({})


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _guest(client):
    return _auth(client.post("/api/v1/auth/guest").get_json()["token"])


def _start(client, h, body=None):
    return client.post("/api/v1/workout/start", json=body or PUSH, headers=h)


def _log(client, h, w, item=0, row=0, **values):
    body = {"wid": w["id"], "key": w["items"][item]["key"], "row": row}
    body.update(values)
    return client.post("/api/v1/workout/sets", json=body, headers=h)


def _weighted(w):
    return next(i for i, it in enumerate(w["items"]) if it["kind"] == "weight_reps")


def test_start_log_and_finish_a_workout(synced, client):
    h = _guest(client)
    assert client.get("/api/v1/workout", headers=h).get_json() == {"workout": None}
    resp = _start(client, h)
    assert resp.status_code == 201
    w = resp.get_json()["workout"]
    assert w["source"]["kind"] == "session" and w["source"]["url"].startswith("http")
    assert w["units"] == "imperial" and w["unit"] == "lb" and w["items"]
    first = w["items"][0]
    assert first["group"]["key"] and first["rows"] and "suggested" in first["rows"][0]
    assert "–" in first["rows"][0]["hint"]  # the range shows until the set is ticked
    # Start again from the same place: the same workout. From elsewhere: 409 with it.
    again = _start(client, h)
    assert again.status_code == 200 and again.get_json()["workout"]["id"] == w["id"]
    other = _start(client, h, {"from": "exercise", "slug": "push-up"})
    assert other.status_code == 409
    assert other.get_json()["error"]["code"] == "workout_in_progress"
    assert other.get_json()["workout"]["id"] == w["id"]

    i = _weighted(w)
    done = _log(client, h, w, item=i, weight="100", reps="8").get_json()
    assert done["row"]["done"] and done["row"]["weight"] == "100"
    assert done["row"]["weight_kg"] == pytest.approx(45.359, abs=0.01)
    assert done["progress"]["done"] == 1 and done["rest_seconds"] > 0
    in_kg = _log(client, h, w, item=i, row=1, weight="60", reps="8", units="kg").get_json()
    assert in_kg["row"]["weight_kg"] == 60 and in_kg["row"]["weight"] == "60"
    undone = _log(client, h, w, item=i, row=1, action="undo").get_json()
    assert undone["row"]["done"] is False and undone["progress"]["done"] == 1
    # A blank tick logs the suggested numbers (the middle of the range).
    blank = _log(client, h, w, item=i, row=2).get_json()
    assert blank["row"]["done"] and blank["row"]["reps"] > 0

    bad = _log(client, h, w, item=i, row=1, reps="lots")
    assert bad.status_code == 400 and bad.get_json()["error"]["code"] == "invalid"
    no_row = _log(client, h, w, item=i, row=99, reps="8")
    assert no_row.status_code == 404

    added = client.post(
        "/api/v1/workout/rows", json={"wid": w["id"], "key": w["items"][i]["key"]}, headers=h
    ).get_json()["workout"]
    assert len(added["items"][i]["rows"]) == len(w["items"][i]["rows"]) + 1
    client.post(
        "/api/v1/workout/rows",
        json={"wid": w["id"], "key": w["items"][i]["key"], "action": "remove"},
        headers=h,
    )

    fin = client.post("/api/v1/workout/finish", json={"wid": w["id"]}, headers=h).get_json()
    done_w = fin["workout"]
    assert done_w["id"] == w["id"] and done_w["sets"] == 2 and done_w["items"]
    assert done_w["items"][0]["sets"][0]["text"] and done_w["personal_bests"] == []
    assert client.get("/api/v1/workout", headers=h).get_json() == {"workout": None}

    hist = client.get("/api/v1/workouts/history", headers=h).get_json()
    assert [e["id"] for e in hist["items"]] == [w["id"]] and hist["before"] is None
    one = client.get(f"/api/v1/workouts/history/{w['id']}", headers=h).get_json()
    assert one["title"] == w["title"] and one["skipped"]
    gone = client.delete(f"/api/v1/workouts/history/{w['id']}", headers=h)
    assert gone.get_json() == {"deleted": True}
    assert client.get(f"/api/v1/workouts/history/{w['id']}", headers=h).status_code == 404


def test_offline_sets_never_land_in_a_newer_workout(synced, client):
    h = _guest(client)
    old = _start(client, h).get_json()["workout"]
    assert _log(client, h, old, reps="10").status_code == 200
    client.post("/api/v1/workout/finish", json={"wid": old["id"]}, headers=h)
    new = _start(client, h).get_json()["workout"]
    assert new["id"] != old["id"]
    late = _log(client, h, old, reps="10")  # queued on the phone for the old workout
    assert late.status_code == 409 and late.get_json()["error"]["code"] == "workout_ended"
    missing = client.post(
        "/api/v1/workout/sets", json={"key": new["items"][0]["key"], "row": 0}, headers=h
    )
    assert missing.status_code == 400
    active = synced.db.training_sessions.find_one({"status": "active"})
    assert active["items"][0]["rows"][0]["done"] is False


def test_sets_sent_later_keep_when_they_were_done(synced, client):
    h = _guest(client)
    w = _start(client, h).get_json()["workout"]
    started = dt.datetime.utcnow().replace(microsecond=0) - dt.timedelta(minutes=10)
    synced.db.training_sessions.update_one({"status": "active"}, {"$set": {"started_at": started}})
    when = started + dt.timedelta(seconds=30)
    stamp = when.strftime("%Y-%m-%dT%H:%M:%SZ")
    row = _log(client, h, w, reps="10", done_at=stamp).get_json()["row"]
    assert row["at"] == stamp
    before_start = (started - dt.timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
    row = _log(client, h, w, row=1, reps="10", done_at=before_start).get_json()["row"]
    assert row["at"] != before_start  # outside the workout: the time it arrived


def test_nothing_logged_is_thrown_away(synced, client):
    h = _guest(client)
    w = _start(client, h).get_json()["workout"]
    fin = client.post("/api/v1/workout/finish", json={"wid": w["id"]}, headers=h)
    assert fin.get_json() == {"discarded": True}
    assert client.get("/api/v1/workouts/history", headers=h).get_json()["items"] == []
    w = _start(client, h).get_json()["workout"]
    gone = client.post("/api/v1/workout/discard", json={"wid": w["id"]}, headers=h)
    assert gone.get_json() == {"discarded": True}
    assert synced.db.training_sessions.count_documents({}) == 0


def test_personal_bests_and_exercise_history(synced, client):
    h = _guest(client)
    bench = {"from": "exercise", "slug": "barbell-bench-press", "level": "beginner"}
    none = client.get("/api/v1/exercises/barbell-bench-press/history", headers=h)
    assert none.get_json() == {"history": None}
    for weight in ("135", "155"):
        w = _start(client, h, bench).get_json()["workout"]
        _log(client, h, w, weight=weight, reps="5")
        fin = client.post("/api/v1/workout/finish", json={"wid": w["id"]}, headers=h).get_json()
    bests = fin["workout"]["personal_bests"]
    assert bests and bests[0]["type"] == "heaviest" and "155" in bests[0]["text"]
    assert fin["workout"]["items"][0]["best"] is True
    hist = client.get("/api/v1/exercises/barbell-bench-press/history", headers=h).get_json()
    hist = hist["history"]
    assert hist["count"] == 2 and "155" in hist["best_text"] and hist["e1rm"]
    assert hist["chart"]["values"] == [135.0, 155.0] and len(hist["recent"]) == 2
    kg = client.get("/api/v1/exercises/barbell-bench-press/history?units=kg", headers=h)
    assert kg.get_json()["history"]["chart"]["values"][1] == pytest.approx(70.3, abs=0.1)


def test_a_program_day_from_the_app_ticks_the_day(synced, client):
    page = client.get("/programs/8-week-challenge/week/1?level=beginner&env=gym")
    day = re.search(r'name="day" value="([^"]+)"', page.get_data(as_text=True)).group(1)
    h = _guest(client)
    body = {"from": "program", "hub": "8-week-challenge", "week": 1, "day": day}
    w = _start(client, h, dict(body, level="beginner", env="gym")).get_json()["workout"]
    assert w["source"]["kind"] == "program" and "Week 1" in w["title"]
    assert w["items"][0]["target"]["reps"]  # the program's own sets and reps
    _log(client, h, w, weight="20", reps="10", seconds="30", minutes="10")
    client.post("/api/v1/workout/finish", json={"wid": w["id"]}, headers=h)
    owner = synced.db.api_tokens.find_one({"kind": "guest"})["owner"]
    done = synced.db.program_day_progress.find_one({"day_key": day, "week_number": 1})
    assert done and done.get("via") == "workout" and done["viewer_id"] == owner
    locked = _start(client, h, dict(body, week=8, level="beginner", env="gym"))
    assert locked.status_code == 400 and locked.get_json()["error"]["code"] == "nothing_to_start"


def test_the_website_and_the_app_share_a_members_workout(synced, client, make_user):
    make_user()
    token = client.post(
        "/api/v1/auth/login", json={"identity": "tester", "password": "password123"}
    ).get_json()["token"]
    w = _start(client, _auth(token)).get_json()["workout"]
    client.post("/account/login", data={"identity": "tester", "password": "password123"})
    page = client.get("/train/session").get_data(as_text=True)
    assert w["title"] in page and w["items"][0]["name"] in page


def test_workout_routes_never_set_cookies(synced, nfg_app):
    fresh = nfg_app.app.test_client()
    h = _guest(fresh)
    for resp in (
        _start(fresh, h, dict(PUSH, level="advanced", env="home")),
        fresh.get("/api/v1/workout?units=kg", headers=h),
        fresh.get("/api/v1/macros/today", headers=h),
    ):
        assert not resp.headers.getlist("Set-Cookie"), resp.headers.getlist("Set-Cookie")


def test_todays_macros(synced, client):
    h = _guest(client)
    today = dt.datetime.utcnow().date().isoformat()
    empty = client.get(f"/api/v1/macros/today?date={today}", headers=h).get_json()
    assert empty["targets"] is None and empty["remaining"] is None
    assert empty["totals"]["kcal"] == 0 and empty["entries"] == [] and empty["date"] == today

    owner = synced.db.api_tokens.find_one({"kind": "guest"})["owner"]
    profile, errors = mx.parse_profile(PROFILE_FORM)
    assert not errors
    synced.db.macro_profiles.insert_one(dict(profile, viewer_id=owner))

    added = client.post(
        "/api/v1/macros/log",
        json={"date": today, "name": "Eggs", "protein": 20, "fat": 10},
        headers=h,
    )
    assert added.status_code == 201
    egg = added.get_json()
    assert egg["kcal"] == 170 and egg["date"] == today  # worked out from the macros
    slug = nutrition.RECIPES[0]["slug"]  # any published recipe works
    meal = client.post(
        "/api/v1/macros/log", json={"date": today, "recipe": slug, "servings": 2}, headers=h
    )
    assert meal.status_code == 201 and meal.get_json()["servings"] == 2
    assert client.post("/api/v1/macros/log", json={"recipe": "nope"}, headers=h).status_code == 404
    bad = client.post("/api/v1/macros/log", json={"kcal": "lots"}, headers=h)
    assert bad.status_code == 400
    nan = client.post("/api/v1/macros/log", json={"recipe": slug, "servings": "nan"}, headers=h)
    assert nan.get_json()["servings"] == 1.0

    day = client.get(f"/api/v1/macros/today?date={today}", headers=h).get_json()
    assert day["targets"]["kcal"] > 1200 and day["targets"]["goal"] == "cut"
    assert len(day["entries"]) == 3
    assert day["remaining"]["kcal"] == max(0, day["targets"]["kcal"] - day["totals"]["kcal"])

    # Someone else can't delete it; the owner can.
    other = _guest(client)
    assert client.delete(f"/api/v1/macros/log/{egg['id']}", headers=other).status_code == 404
    assert client.delete(f"/api/v1/macros/log/{egg['id']}", headers=h).get_json() == {
        "deleted": True
    }


def test_the_phones_date_decides_the_day(synced, client):
    h = _guest(client)
    utc_today = dt.datetime.utcnow().date()
    tomorrow = (utc_today + dt.timedelta(days=1)).isoformat()
    far = (utc_today + dt.timedelta(days=5)).isoformat()
    a = client.post("/api/v1/macros/log", json={"date": tomorrow, "kcal": 100}, headers=h)
    b = client.post("/api/v1/macros/log", json={"date": far, "kcal": 100}, headers=h)
    assert a.get_json()["date"] == tomorrow  # within a day of UTC: the phone's day
    assert b.get_json()["date"] == utc_today.isoformat()  # nonsense: UTC


def test_create_an_account_from_the_app(synced, client):
    h = _guest(client)
    client.post("/api/v1/macros/log", json={"name": "Toast", "kcal": 200}, headers=h)
    w = _start(client, h).get_json()["workout"]
    resp = client.post(
        "/api/v1/auth/register",
        json={"username": "newbie", "email": "newbie@example.com", "password": "maple-wagon-9"},
        headers=h,
    )
    assert resp.status_code == 201
    data = resp.get_json()
    assert data["kind"] == "member" and data["me"]["username"] == "newbie"
    member = _auth(data["token"])
    # What the guest did came along; the guest token is gone.
    assert client.get("/api/v1/workout", headers=member).get_json()["workout"]["id"] == w["id"]
    today = client.get("/api/v1/macros/today", headers=member).get_json()
    assert [e["name"] for e in today["entries"]] == ["Toast"]
    assert client.get("/api/v1/me", headers=h).status_code == 401
    # Signing in on the website works with the same password.
    page = client.post("/account/login", data={"identity": "newbie", "password": "maple-wagon-9"})
    assert page.status_code == 302

    taken = client.post(
        "/api/v1/auth/register",
        json={"username": "NEWBIE", "email": "x@example.com", "password": "maple-wagon-9"},
    )
    assert taken.status_code == 409 and taken.get_json()["error"]["code"] == "taken"
    for body in (
        {"username": "ok_name", "email": "not-an-email", "password": "maple-wagon-9"},
        {"username": "ok_name", "email": "ok@example.com", "password": "short"},
        {"username": "no spaces", "email": "ok@example.com", "password": "maple-wagon-9"},
    ):
        bad = client.post("/api/v1/auth/register", json=body)
        assert bad.status_code == 400 and bad.get_json()["error"]["code"] == "invalid"


def test_new_accounts_are_limited_per_network(synced, client):
    codes = [
        client.post(
            "/api/v1/auth/register",
            json={
                "username": f"user{i}",
                "email": f"u{i}@example.com",
                "password": "maple-wagon-9",
            },
        ).status_code
        for i in range(7)
    ]
    assert codes[:5] == [201] * 5 and codes[5] == 429


def test_website_sign_up_still_checks_everything(client, nfg_app):
    resp = client.post(
        "/account/register",
        data={
            "username": "webby",
            "email": "webby@example.com",
            "password": "maple-wagon-9",
            "confirm_password": "different1",
        },
    )
    assert "Passwords do not match." in resp.get_data(as_text=True)
    resp = client.post(
        "/account/register",
        data={
            "username": "webby",
            "email": "nope",
            "password": "maple-wagon-9",
            "confirm_password": "maple-wagon-9",
        },
    )
    assert "Enter a valid email address." in resp.get_data(as_text=True)
    ok = client.post(
        "/account/register",
        data={
            "username": "webby",
            "email": "webby@example.com",
            "password": "maple-wagon-9",
            "confirm_password": "maple-wagon-9",
        },
    )
    assert ok.status_code == 302 and nfg_app.db.users.count_documents({"username": "webby"}) == 1


def test_swap_an_exercise_in_the_middle_of_a_workout(synced, client):
    h = _guest(client)
    start = {"from": "session", "p": "push", "level": "beginner", "env": "gym"}
    w = client.post("/api/v1/workout/start", json=start, headers=h).get_json()["workout"]
    bench = w["items"][0]
    here = {i["slug"] for i in w["items"]}
    assert len(bench["swaps"]) >= 3 and not here & {s["slug"] for s in bench["swaps"]}
    pick = bench["swaps"][0]
    assert pick["reps"] == bench["target"]["reps"] and pick["works"]["primary"]
    # The app builds the new exercise's rows from these when there's no signal.
    assert set(pick["suggested"]) == {"weight", "reps", "seconds", "minutes"}
    assert pick["suggested"]["reps"] and pick["hint"] and pick["kind"] == bench["kind"]

    log = {"wid": w["id"], "key": bench["key"], "row": 0, "weight": 100, "reps": 8}
    client.post("/api/v1/workout/sets", json=log, headers=h)
    body = {"wid": w["id"], "key": bench["key"], "slug": pick["slug"], "new_key": "phone1"}
    for _ in range(2):  # sent again after a lost answer: swapped once
        after = client.post("/api/v1/workout/swap", json=body, headers=h).get_json()["workout"]
        assert [i["key"] for i in after["items"][:2]] == [bench["key"], "phone1"]
        assert len(after["items"]) == len(w["items"]) + 1
    old, new = after["items"][:2]
    assert (old["done"], old["total"], new["done"], new["total"]) == (1, 1, 0, 2)
    assert new["slug"] == pick["slug"] and new["target"]["reps"] == bench["target"]["reps"]
    log = {"wid": w["id"], "key": "phone1", "row": 0, "weight": 90, "reps": 8}
    assert client.post("/api/v1/workout/sets", json=log, headers=h).status_code == 200

    def status(**change):
        return client.post("/api/v1/workout/swap", json={**body, **change}, headers=h).status_code

    assert status(slug="nope") == 404 and status(new_key="no spaces!") == 404
    assert status(key="gone", new_key="phone2") == 404 and status(wid="0" * 24) == 409


def test_mixer_swaps_stay_in_the_setting(synced, client):
    h = _guest(client)
    start = {"from": "mix", "g": ["chest"], "level": "beginner", "env": "home", "preview": True}
    w = client.post("/api/v1/workout/start", json=start, headers=h).get_json()["workout"]
    slugs = {s["slug"] for i in w["items"] for s in i["swaps"]}
    docs = synced.db.workouts.find({"slug": {"$in": list(slugs)}})
    assert slugs and all("home" in d["environments"] for d in docs)
