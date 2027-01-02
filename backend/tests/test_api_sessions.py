"""API part 3: sessions with saved swaps, the library's filters, the training profile."""

import content_sync as cs
import pytest

API = "/api/v1"
PUSH = f"{API}/sessions/push?level=beginner&env=gym"


@pytest.fixture(scope="module")
def docs():
    return [dict(cs.build_doc(e), publish_status="published") for e in cs.load_exercises()[0]]


@pytest.fixture
def site(nfg_app, docs):
    nfg_app.db.workouts.insert_many([dict(d) for d in docs])
    return nfg_app


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def guest(client, site):
    return _auth(client.post(f"{API}/auth/guest").get_json()["token"])


def _swap(client, h, **body):
    body = dict({"level": "beginner", "env": "gym"}, **body)
    return client.post(f"{API}/sessions/push/swap", json=body, headers=h)


def test_every_new_route_needs_a_token(client, site):
    for url in ("/sessions", "/sessions/push", "/mix", "/library"):
        assert client.get(API + url).status_code == 401
    assert client.post(f"{API}/sessions/push/swap", json={}).status_code == 401
    assert client.post(f"{API}/me/profile", json={}).status_code == 401


def test_session_cards(client, guest):
    data = client.get(f"{API}/sessions?level=beginner&env=gym", headers=guest).get_json()
    assert [c["label"] for c in data["items"]] == [
        "Push",
        "Pull",
        "Lower",
        "Arms",
        "Core",
        "Stretching",
    ]
    push = data["items"][0]
    assert (push["key"], push["exercises"], push["minutes"]) == ("push", 7, 43)
    assert [f["key"] for f in push["focuses"]] == ["push", "push-chest", "push-shoulders"]


def test_one_session(client, guest):
    s = client.get(PUSH, headers=guest).get_json()
    assert (s["split"]["label"], s["level"], s["env"], s["minutes"]) == (
        "Push",
        "beginner",
        "gym",
        43,
    )
    assert s["warmup"]["items"][0]["reps"] == "10"
    first = s["main"][0]
    assert (first["slug"], first["sets"], first["reps"], first["rest"]) == (
        "barbell-bench-press",
        3,
        "10–12",
        "90 s",
    )
    assert first["works"]["primary"] and first["options"][0]["tier"] == "swaps"
    assert [a["key"] for a in s["adds"]] == ["forearms", "core", "rotator_cuff"]
    more = client.get(PUSH + "&add=core", headers=guest).get_json()
    assert more["secondary"][-1]["added_by"] == "core"
    assert client.get(f"{API}/sessions/nope", headers=guest).status_code == 404


def test_swaps_are_saved_and_reach_the_workout(client, guest, site):
    resp = _swap(client, guest, slot="barbell-bench-press", pick="machine-chest-press")
    assert resp.status_code == 200 and resp.get_json()["swapped"] == 1
    s = client.get(PUSH, headers=guest).get_json()
    assert s["main"][0]["slug"] == "machine-chest-press"
    assert s["main"][0]["swapped_from"] == "Barbell Bench Press"
    body = {"from": "session", "p": "push", "level": "beginner", "env": "gym"}
    w = client.post(f"{API}/workout/start", json=body, headers=guest).get_json()["workout"]
    assert w["items"][0]["slug"] == "machine-chest-press"
    assert w["source"]["key"] == s["train_key"]  # the app shows "Resume"
    assert _swap(client, guest, slot="barbell-bench-press", pick="back-squat").status_code == 409
    assert _swap(client, guest, reset=True).get_json()["swapped"] == 0


def test_swaps_are_private(client, guest, site):
    _swap(client, guest, slot="barbell-bench-press", pick="machine-chest-press")
    other = _auth(client.post(f"{API}/auth/guest").get_json()["token"])
    assert client.get(PUSH, headers=other).get_json()["swapped"] == 0


def test_profile_sets_the_default_level_and_setting(client, site, make_user):
    make_user("lifter")
    login = {"identity": "lifter", "password": "password123"}
    h = _auth(client.post(f"{API}/auth/login", json=login).get_json()["token"])
    body = {"level": "advanced", "env": "home", "goal": "lose_fat"}
    me = client.post(f"{API}/me/profile", json=body, headers=h).get_json()
    assert me["training_profile"]["level"] == "advanced"
    s = client.get(f"{API}/sessions", headers=h).get_json()
    assert (s["level"], s["env"]) == ("advanced", "home")
    assert client.post(f"{API}/me/profile", json={"level": "pro"}, headers=h).status_code == 400


def test_library_filters(client, guest):
    data = client.get(f"{API}/library?env=home", headers=guest).get_json()
    chest = next(x for x in data["groups"] if x["key"] == "chest")
    assert chest["count"] > 0 and [x["key"] for x in data["settings"]] == ["home", "hybrid", "gym"]
    full = client.get(f"{API}/library", headers=guest).get_json()
    assert next(x for x in full["groups"] if x["key"] == "chest")["count"] > chest["count"]


def test_exercise_variations_have_names(client, guest):
    d = client.get(f"{API}/exercises/pike-push-up", headers=guest).get_json()
    assert all(v["name"] and v["kind"] in ("easier", "harder") for v in d["variations"])
    assert d["variations"]


def test_the_mixer_builds_what_the_start_button_starts(client, guest):
    url = f"{API}/mix?level=intermediate&env=gym"
    empty = client.get(url, headers=guest).get_json()
    assert (empty["tiers"], empty["minutes"], empty["train_key"]) == ([], 0, "")
    assert empty["counts"]["chest"] > 10 and empty["counts"]["mobility"]

    mix = client.get(url + "&g=chest&g=triceps&g=chest&g=nope", headers=guest).get_json()
    assert (mix["groups"], mix["title"]) == (["chest", "triceps"], "Chest + Triceps")
    assert [t["label"] for t in mix["tiers"]] == ["Hits both", "One at a time"]
    items = [i for t in mix["tiers"] for i in t["items"]]
    assert 6 <= len(items) <= 7 and mix["minutes"] > 20
    assert all(i["hits"]["main"] and i["works"]["primary"] and i["reps"] for i in items)

    start = {"from": "mix", "g": mix["groups"], "level": "intermediate", "env": "gym"}
    r = client.post(f"{API}/workout/start", json=start, headers=guest)
    workout = r.get_json()["workout"]
    assert r.status_code == 201 and workout["source"]["key"] == mix["train_key"]
    assert [i["slug"] for i in workout["items"]] == [i["slug"] for i in items]
    assert [i["target"]["sets"] for i in workout["items"]] == [i["sets"] for i in items]
    assert [i["target"]["reps"] for i in workout["items"]] == [i["reps"] for i in items]


def test_a_dragged_order_is_kept(client, guest, site):
    ask = {"level": "beginner", "env": "gym"}
    path = "/api/v1/sessions/push"
    own = client.get(path, query_string=ask, headers=guest).get_json()
    slots = [i["slot"] for i in own["main"]]
    assert not own["moved"]
    wanted = [slots[1], slots[0]] + slots[2:]
    got = client.post(path + "/swap", json=dict(ask, order=wanted), headers=guest).get_json()
    assert [i["slot"] for i in got["main"]] == wanted and got["moved"]
    assert len(got["secondary"]) == len(own["secondary"])
    again = client.get(path, query_string=ask, headers=guest).get_json()
    assert [i["slot"] for i in again["main"]] == wanted
    back = client.post(path + "/swap", json=dict(ask, reset=True), headers=guest).get_json()
    assert [i["slot"] for i in back["main"]] == slots and not back["moved"]
