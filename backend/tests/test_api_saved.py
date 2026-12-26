"""My workouts in the app: saved workouts, hearts, the catalog, and adding or removing an
exercise in the workout in progress. Same data and same rules as the website's."""

import pytest
import training as tr
from test_api_part2 import (  # noqa: F401 (fixtures)
    PUSH,
    _auth,
    _guest,
    _log,
    _start,
    content,
    synced,
)


@pytest.fixture
def h(synced, client):  # noqa: F811
    yield _guest(client)
    for name in ("saved_workouts", "favorites", "program_favorites"):
        synced.db[name].delete_many({})


def _post(client, h, path, body=None, status=200):
    resp = client.post("/api/v1" + path, json=body or {}, headers=h)
    assert resp.status_code == status, resp.get_json()
    return resp.get_json()


def _saved(client, h):
    return client.get("/api/v1/saved", headers=h).get_json()


def _names(w):
    return [it["slug"] for it in w["items"]]


def test_hearts_go_on_and_off_and_stay_put(client, h, synced):  # noqa: F811
    assert _saved(client, h)["exercises"] == []
    for _ in range(2):  # sent twice, saved once
        assert _post(client, h, "/saved/exercises/dumbbell-curl", {"on": True}) == {"on": True}
    _post(client, h, "/saved/exercises/plank", {"on": True})
    program = synced.db.programs.find_one({"kind": "hub", "publish_status": "published"})
    if program:
        _post(client, h, f"/saved/programs/{program['slug']}", {"on": True})
        assert _saved(client, h)["programs"] == [program["slug"]]
    got = _saved(client, h)
    assert [e["slug"] for e in got["exercises"]] == ["plank", "dumbbell-curl"]
    assert got["exercises"][0]["works"]["primary"]
    for _ in range(2):
        _post(client, h, "/saved/exercises/plank", {"on": False})
    assert [e["slug"] for e in _saved(client, h)["exercises"]] == ["dumbbell-curl"]
    _post(client, h, "/saved/exercises/no-such-thing", {"on": True}, 404)
    _post(client, h, "/saved/recipes/plank", {"on": True}, 404)
    assert _saved(client, _guest(client))["exercises"] == []


def test_the_website_shows_what_the_app_saved(client, h, make_user, synced):  # noqa: F811
    make_user("tester", email="tester@example.com", password="password123")
    body = {"identity": "tester", "password": "password123"}
    member = _auth(client.post("/api/v1/auth/login", json=body, headers=h).get_json()["token"])
    _post(client, member, "/saved/exercises/dumbbell-curl", {"on": True})
    made = _post(client, member, "/saved/workouts", {"title": "Arm day"}, 201)["workout"]
    client.post("/account/login", data=body)
    assert "Arm day" in client.get("/train").get_data(as_text=True)
    assert "Dumbbell Curl" in client.get("/train?tab=saved").get_data(as_text=True)
    page = client.get(f"/train/workouts/{made['id']}").get_data(as_text=True)
    assert "Arm day" in page
    client.post("/favorites/exercise/dumbbell-curl/toggle")
    assert _saved(client, member)["exercises"] == []


def test_build_edit_start_and_delete_a_workout(client, h):
    made = _post(
        client, h, "/saved/workouts", {"items": [{"slug": "dumbbell-curl"}, {"slug": "plank"}]}, 201
    )
    w = made["workout"]
    assert (w["title"], _names(w)) == ("New workout", ["dumbbell-curl", "plank"])
    assert w["minutes"] > 0 and w["train_key"] == f"saved:{w['id']}"
    curl, plank = w["items"]
    # as the editor sends it: another order, other numbers, a new one, and a new name
    body = {
        "title": "  Arm   day ",
        "items": [
            {"key": plank["key"], "sets": 4, "reps": "40 s", "rest": "45s"},
            {"slug": "hammer-curl", "sets": 2},
            {"key": curl["key"]},
        ],
    }
    w = _post(client, h, f"/saved/workouts/{w['id']}", body)["workout"]
    assert (w["title"], _names(w)) == ("Arm day", ["plank", "hammer-curl", "dumbbell-curl"])
    assert [w["items"][0][k] for k in ("sets", "reps", "rest")] == [4, "40 s", "45s"]
    assert w["items"][1]["sets"] == 2 and w["items"][1]["reps"]
    assert w["items"][2] == curl  # not touched
    w = _post(client, h, f"/saved/workouts/{w['id']}", {"add": ["barbell-back-squat"]})["workout"]
    assert _names(w)[-1] == "barbell-back-squat" and w["title"] == "Arm day"
    assert _saved(client, h)["workouts"] == [w]

    start = {"from": "saved", "id": w["id"]}
    live = _start(client, h, start).get_json()["workout"]
    assert live["source"]["key"] == w["train_key"] and len(live["items"][0]["rows"]) == 4
    assert _start(client, h, start).status_code == 200  # the same one

    other = _guest(client)
    assert client.delete(f"/api/v1/saved/workouts/{w['id']}", headers=other).status_code == 404
    _post(client, other, f"/saved/workouts/{w['id']}", {"title": "Mine"}, 404)
    assert _start(client, other, start).status_code == 404
    assert client.delete(f"/api/v1/saved/workouts/{w['id']}", headers=h).status_code == 200
    assert _saved(client, h)["workouts"] == []


def test_the_editor_keeps_only_what_makes_sense(client, h):
    w = _post(client, h, "/saved/workouts", {"items": [{"slug": "dumbbell-curl"}]}, 201)["workout"]
    key = w["items"][0]["key"]
    odd = [
        {"key": key, "sets": 99, "reps": "x" * 80, "rest": "a year"},
        {"key": key, "slug": "dumbbell-curl"},  # the same key twice
        {"slug": "dumbbell-curl", "sets": None, "reps": ["a"], "rest": {}},
        {"slug": "no-such-thing"},
        {"key": ["a list"]},
        "words",
    ]
    w = _post(client, h, f"/saved/workouts/{w['id']}", {"title": " ", "items": odd})["workout"]
    first = w["items"][0]
    assert (first["key"], first["sets"], first["rest"]) == (key, tr.MAX_ROWS, "")
    assert len(first["reps"]) == tr.REPS_MAX
    assert _names(w) == ["dumbbell-curl"] * 3 and w["title"] == "New workout"
    assert len({it["key"] for it in w["items"]}) == 3
    many = {"items": [{"slug": "plank"}] * 40}
    assert len(_post(client, h, f"/saved/workouts/{w['id']}", many)["workout"]["items"]) == 30
    _post(client, h, f"/saved/workouts/{w['id']}", {"add": ["plank"]}, 409)
    assert _post(client, h, f"/saved/workouts/{w['id']}", {"items": []})["workout"]["items"] == []


def test_save_a_session_and_a_finished_workout(client, h, synced):  # noqa: F811
    copy = _post(client, h, "/saved/workouts", PUSH, 201)["workout"]
    live = _start(client, h).get_json()["workout"]
    assert _names(copy) == _names(live) and copy["title"] == live["title"]
    _log(client, h, live, reps=8)
    _post(client, h, "/workout/finish", {"wid": live["id"]})
    done = {"from": "history", "id": live["id"], "title": "Good one"}
    again = _post(client, h, "/saved/workouts", done, 201)["workout"]
    assert again["title"] == "Good one" and _names(again) == _names(live)
    assert _saved(client, h)["recent"][:2] == _names(live)[:2]
    _post(client, _guest(client), "/saved/workouts", done, 404)
    _post(client, h, "/saved/workouts", {"from": "session", "p": "nope"}, 404)
    doc = synced.db.saved_workouts.find_one({"title": "Good one"})
    more = [
        {k: v for k, v in doc.items() if k != "_id"} | {"title": str(n)}
        for n in range(tr.MAX_SAVED - 2)
    ]
    synced.db.saved_workouts.insert_many(more)
    assert "50 saved" in _post(client, h, "/saved/workouts", {}, 409)["error"]["message"]


def test_add_and_remove_in_the_workout_in_progress(client, h, synced):  # noqa: F811
    w = _start(client, h, {"from": "empty"}).get_json()["workout"]
    assert w["items"] == []
    add = {"wid": w["id"], "action": "add", "slug": "dumbbell-curl", "new_key": "p1curl"}
    for _ in range(2):  # sent twice from a phone with a poor signal
        w = _post(client, h, "/workout/items", add)["workout"]
    assert [(i["key"], i["slug"]) for i in w["items"]] == [("p1curl", "dumbbell-curl")]
    assert len(w["items"][0]["rows"]) == w["items"][0]["target"]["sets"] >= 2
    w = _post(client, h, "/workout/items", dict(add, slug="plank", new_key="p2plank"))["workout"]
    _log(client, h, w, item=0, weight=20, reps=8)
    for key in ("p1curl", "p2plank", "p2plank"):  # one with a set done stays
        drop = {"wid": w["id"], "action": "remove", "key": key}
        w = _post(client, h, "/workout/items", drop)["workout"]
    assert _names(w) == ["dumbbell-curl"]
    _post(client, h, "/workout/items", dict(add, slug="nope", new_key="p3"), 404)
    _post(client, h, "/workout/items", dict(add, slug="plank", new_key="no spaces"), 404)
    _post(client, h, "/workout/items", dict(add, wid="0" * 24), 409)
    for n in range(tr.MAX_ITEMS - 1):
        _post(client, h, "/workout/items", dict(add, slug="plank", new_key=f"many{n}"))
    full = _post(client, h, "/workout/items", dict(add, slug="plank", new_key="toomany"), 409)
    assert full["error"]["code"] == "full"


def test_the_catalog_has_what_the_phone_needs(client, h, synced):  # noqa: F811
    got = client.get("/api/v1/catalog?level=beginner&units=metric", headers=h).get_json()
    items = {x["slug"]: x for x in got["items"]}
    shown = synced.db.workouts.count_documents({"publish_status": "published"})
    assert len(items) == len(got["items"]) == shown
    curl = items["dumbbell-curl"]
    assert curl["groups"][0] == "biceps" and curl["main"] == 1 and "gym" in curl["envs"]
    assert got["words"]["abs"] == ["core"] and len(got["words"]["legs"]) > 1
    # the same exercises as the website's filters
    for choice in got["equipment"]:
        page = client.get(f"/api/v1/exercises?eq={choice['key']}&per_page=60", headers=h).get_json()
        assert page["total"] == sum(choice["key"] in x["eq"] for x in got["items"]), choice
    assert all(x["added"] and x["level"] and x["pic"] for x in got["items"])
    # what the phone shows with no signal is what the server then makes of it
    w = _start(client, h, {"from": "empty"}).get_json()["workout"]
    one_each = {x["kind"]: x["slug"] for x in got["items"]}  # reps, seconds, minutes...
    assert len(one_each) >= 4
    for n, slug in enumerate(one_each.values()):
        body = {"wid": w["id"], "action": "add", "slug": slug, "new_key": f"key{n}"}
        w = _post(client, h, "/workout/items", dict(body, level="beginner"))["workout"]
        made, promised = w["items"][-1], items[slug]
        for k in ("slug", "name", "group", "kind", "works", "rest_seconds"):
            assert made[k] == promised[k], (slug, k)
        assert made["target"] == {"sets": promised["sets"], "reps": promised["reps"]}
        assert made["rows"][0]["suggested"] == promised["suggested"]
        assert made["rows"][0]["hint"] == promised["hint"]


def test_every_route_needs_a_token(client):
    for method, path in (
        ("get", "/saved"),
        ("get", "/catalog"),
        ("post", "/saved/workouts"),
        ("post", "/saved/exercises/plank"),
        ("delete", "/saved/workouts/" + "0" * 24),
        ("post", "/workout/items"),
    ):
        assert getattr(client, method)("/api/v1" + path).status_code == 401
