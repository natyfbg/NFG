"""The coach's workouts (coach.py): built like a saved workout, published by the admin."""

import datetime as dt

import coach
import content_sync as cs
import program_content as pc
import pytest

PUSH = ("barbell-bench-press", "dumbbell-shoulder-press", "cable-pushdown")


@pytest.fixture(scope="module")
def content():
    exercises, _ = cs.load_exercises()
    return exercises, pc.load_programs(exercises)[0]


@pytest.fixture
def synced(nfg_app, content):
    exercises, programs = content
    cs.apply_sync(nfg_app.db, cs.plan_sync(nfg_app.db, exercises))
    pc.apply_program_sync(nfg_app.db, pc.plan_program_sync(nfg_app.db, programs, exercises))
    nfg_app.coach_workouts._seen = (0.0, None)
    yield nfg_app
    for name in ("api_tokens", "training_sessions", "saved_workouts", "coach_workouts"):
        nfg_app.db[name].delete_many({})
    nfg_app.coach_workouts._seen = (0.0, None)


@pytest.fixture
def nate(synced, nfg_app, make_user, monkeypatch):
    """The admin, signed in with his own account; his browser."""
    make_user("nate")
    monkeypatch.setattr(nfg_app, "ADMIN_EMAILS", frozenset({"nate@example.com"}))
    browser = nfg_app.app.test_client()
    browser.post("/account/login", data={"identity": "nate", "password": "password123"})
    return browser


def _build(browser, title, slugs=PUSH):
    """A saved workout -> its id."""
    url = browser.post("/train/workouts/new").headers["Location"]
    wid = url.rsplit("/", 1)[-1]
    for slug in slugs:
        browser.post("/train/add", data={"slug": slug, "to": wid})
    browser.post(f"/train/workouts/{wid}/edit", data={"action": "rename", "title": title})
    return wid


def _publish(browser, title="Iron Garden", slugs=PUSH, **form):
    wid = _build(browser, title, slugs)
    resp = browser.post(f"/train/workouts/{wid}/publish", data=form)
    return wid, resp.headers["Location"]


def _html(browser, url):
    resp = browser.get(url)
    return resp.status_code, resp.get_data(as_text=True)


# ---- the rules ---------------------------------------------------------------------------
def _docs(**muscles):
    return {slug: {"slug": slug, "muscles": {"primary": m}} for slug, m in muscles.items()}


@pytest.mark.parametrize(
    "items, day",
    [
        ({"bench": 4}, "push"),
        ({"row": 4, "curl": 3}, "pull"),
        ({"squat": 4}, "lower"),
        ({"bench": 3, "row": 3}, "upper"),
        ({"bench": 3, "squat": 4}, "full-body"),
        ({"curl": 3}, "arms"),
        ({"bench": 2}, ""),
        ({}, ""),
    ],
)
def test_the_day_comes_from_the_sets(items, day):
    docs = _docs(bench=["chest"], row=["lats"], squat=["quads"], curl=["biceps"])
    assert coach.day_of([{"slug": s, "sets": n} for s, n in items.items()], docs) == day


def test_surprise_me_gives_a_name_nobody_has():
    assert len(coach.random_name().split()) == 2
    words = iter(["Iron", "Garden", "Slow", "Burner"])
    assert coach.random_name(["iron garden"], pick=lambda _: next(words)) == "Slow Burner"


# ---- publishing --------------------------------------------------------------------------
def test_nate_publishes_and_everyone_sees_it(nate, client):
    assert "Coach's workouts" not in _html(client, "/programs")[1].replace("&#39;", "'")
    assert "Simple, effective staples" in _html(client, "/")[1]
    wid, url = _publish(nate, note="  Bench  heavy. ", level="intermediate", place="gym")
    assert url.endswith("/coach/iron-garden")

    code, page = _html(client, "/coach/iron-garden")
    assert code == 200 and "Bench heavy." in page and "Intermediate · Gym" in page
    assert "Barbell Bench Press" in page and "Coach Nate" in page and "Take it back" not in page
    for where in ("/", "/programs", "/coach"):
        assert "Iron Garden" in _html(client, where)[1], where
    # the exercises that were Home's picks are on the Exercises page now
    assert "Simple, effective staples" not in _html(client, "/")[1]
    assert "Simple, effective staples" in _html(client, "/workouts")[1]
    assert "/coach/iron-garden" in _html(client, "/sitemap.xml")[1]
    assert "Published" in _html(nate, f"/train/workouts/{wid}")[1]


def test_the_search_finds_it(nate, client):
    _publish(nate)
    for q in ("iron garden", "Iron gardn", "push"):
        assert "/coach/iron-garden" in _html(client, f"/search?q={q}")[1], q
    assert "/coach/iron-garden" not in _html(client, "/search?q=squat")[1]


def test_start_it_and_save_it(nate, client, nfg_app):
    _publish(nate)
    form = {"from": "coach", "slug": "iron-garden"}
    assert client.post("/train/start", data=form).headers["Location"].endswith("/train/session")
    doc = nfg_app.db.training_sessions.find_one({"status": "active"})
    assert doc["title"] == "Iron Garden" and len(doc["items"]) == 3
    assert doc["source"]["url"] == "/coach/iron-garden"
    client.post("/train/save", data=dict(form, what="source"))
    assert nfg_app.db.saved_workouts.count_documents({"title": "Iron Garden"}) == 2
    gone = client.post("/train/start", data={"from": "coach", "slug": "nope"})
    assert not gone.headers["Location"].endswith("/train/session")


def test_changing_it_keeps_the_address_and_taking_it_back_hides_it(nate, client, nfg_app):
    wid, _ = _publish(nate)
    nate.post(f"/train/workouts/{wid}/edit", data={"action": "rename", "title": "Red Comet"})
    assert "Iron Garden" in _html(client, "/coach/iron-garden")[1]  # not before he says so
    nate.post(f"/train/workouts/{wid}/publish", data={"place": "home"})
    page = _html(client, "/coach/iron-garden")[1]
    assert "Red Comet" in page and "All levels · Home" in page
    assert nfg_app.db.coach_workouts.count_documents({}) == 1

    assert client.post("/coach/iron-garden/off").status_code == 404
    nate.post("/coach/iron-garden/off")
    assert _html(client, "/coach/iron-garden")[0] == 404
    assert "Red Comet" not in _html(client, "/programs")[1]
    back = nate.post(f"/train/workouts/{wid}/publish", data={})
    assert back.headers["Location"].endswith("/coach/iron-garden")


def test_two_with_one_name_get_two_addresses(nate):
    _publish(nate)
    assert _publish(nate)[1].endswith("/coach/iron-garden-2")


def test_only_the_admin_publishes(nate, client, nfg_app):
    wid = _build(client, "Mine")
    assert "Publish" not in _html(client, f"/train/workouts/{wid}")[1]
    assert client.post(f"/train/workouts/{wid}/publish").status_code == 404
    assert nate.post(f"/train/workouts/{wid}/publish").status_code == 404  # not his
    assert not nfg_app.db.coach_workouts.count_documents({})


def test_an_empty_one_or_a_draft_exercise_is_not_published(nate, nfg_app):
    wid, url = _publish(nate, slugs=())
    assert url.endswith(f"/train/workouts/{wid}")
    nfg_app.db.workouts.update_one({"slug": PUSH[0]}, {"$set": {"publish_status": "draft"}})
    nfg_app._library.clear()
    wid, url = _publish(nate)
    assert url.endswith(f"/train/workouts/{wid}")
    assert "Barbell Bench Press is still a draft" in _html(nate, url)[1]


# ---- building one ------------------------------------------------------------------------
def test_build_asks_for_a_workout_or_a_program(synced, client, nfg_app):
    page = _html(client, "/programs?build=1")[1]
    assert "What do you want to build?" in page and "/programs/build" in page
    assert '<dialog class="nfg-own-sheet nfg-build"' in page
    first = client.post("/train/workouts/new").headers["Location"]
    assert client.post("/train/workouts/new").headers["Location"] == first  # still empty
    wid = first.rsplit("/", 1)[-1]
    client.post(f"/train/workouts/{wid}/edit", data={"action": "surprise"})
    title = nfg_app.db.saved_workouts.find_one({})["title"]
    assert title != "New workout" and len(title.split()) == 2


def test_programs_are_posters(synced, client):
    page = _html(client, "/programs")[1]
    assert page.count('class="nfg-poster has-pic"') == 13
    assert 'aria-label="A week: Upper, Lower, Upper, Lower"' in page
    assert all(p["picture"] and p["week"] for p in pc.posters().values())


# ---- the app -----------------------------------------------------------------------------
@pytest.fixture
def phone(nate, nfg_app):
    """api(path, **body) as the admin or (who="guest") anyone."""
    browser = nfg_app.app.test_client()
    body = {"identity": "nate", "password": "password123"}
    tokens = {
        "nate": browser.post("/api/v1/auth/login", json=body).get_json()["token"],
        "guest": browser.post("/api/v1/auth/guest").get_json()["token"],
    }

    def call(path, who="nate", method=None, **body):
        head = {"Authorization": f"Bearer {tokens[who]}"}
        send = browser.post if body or method == "POST" else browser.get
        return send(f"/api/v1{path}", headers=head, **({"json": body} if body else {}))

    return call


def test_the_app_publishes_shows_and_starts_them(phone):
    assert phone("/coach", "guest").get_json() == {"items": []}
    name = phone("/saved/name").get_json()["name"]
    made = phone("/saved/workouts", title=name, items=[{"slug": s} for s in PUSH]).get_json()
    wid, sheet = made["workout"]["id"], made["workout"]["publish"]
    assert sheet["slug"] == "" and sheet["levels"][0] == ["", "All levels"]
    up = phone(f"/saved/workouts/{wid}/publish", note="Go.", place="home").get_json()["workout"]
    assert up["title"] == name and up["day"] == "Push" and up["new"] and up["picture"]

    (card,) = phone("/coach", "guest").get_json()["items"]
    one = phone(f"/coach/{card['slug']}", "guest").get_json()
    assert one["by"] == "Nate" and one["note"] == "Go." and not one["admin"]
    assert [it["slug"] for it in one["items"]] == list(PUSH)
    assert phone(f"/coach/{card['slug']}").get_json()["saved_id"] == wid
    started = phone("/workout/start", "guest", **{"from": "coach", "slug": card["slug"]})
    assert started.status_code == 201
    assert started.get_json()["workout"]["title"] == name

    assert phone(f"/coach/{card['slug']}/off", "guest", "POST").status_code == 404
    assert phone(f"/coach/{card['slug']}/off", method="POST").get_json() == {"off": True}
    assert phone(f"/coach/{card['slug']}", "guest").status_code == 404


def test_a_guest_cannot_publish_from_the_app(phone):
    body = {"title": "Mine", "items": [{"slug": PUSH[0]}]}
    made = phone("/saved/workouts", "guest", **body).get_json()["workout"]
    assert made["publish"] is None
    wid = made["id"]
    assert phone(f"/saved/workouts/{wid}/publish", "guest", "POST").status_code == 404


def test_new_only_says_new_for_a_while(nate, nfg_app):
    _publish(nate)
    with nfg_app.app.test_request_context():
        doc = nfg_app.db.coach_workouts.find_one({})
        later = doc["published_at"] + dt.timedelta(days=coach.NEW_DAYS + 1)
        assert nfg_app.coach_workouts.card(doc)["new"]
        assert not nfg_app.coach_workouts.card(doc, later)["new"]


def test_programs_have_their_poster_in_the_app(phone):
    items = phone("/programs", "guest").get_json()["items"]
    first = next(p for p in items if p["slug"] == "16-week-muscle-building")
    assert [d["name"] for d in first["week"]][:3] == ["Push", "Pull", "Legs"]
    assert first["picture"] and first["picture_big"]


def test_publishing_asks_for_the_second_lock(nate, nfg_app, monkeypatch):
    """On the website and in the app, before it's up and before it's taken back."""
    import second_lock

    lock = nfg_app.admin_lock
    at = [1_800_000_000.0]
    monkeypatch.setattr(lock, "on", True)
    monkeypatch.setattr(lock, "clock", lambda: at[0])

    def code(kept="secret"):
        return second_lock.code_at(lock.open_secret(lock.doc()[kept]), int(at[0] // 30))

    wid = _build(nate, "Iron Garden")
    page = f"/train/workouts/{wid}"
    stop = nate.post(f"{page}/publish")
    assert stop.headers["Location"] == f"/admin/lock/setup?next={page}"

    body = {"identity": "nate", "password": "password123"}
    phone = nfg_app.app.test_client()
    token = phone.post("/api/v1/auth/login", json=body).get_json()["token"]

    def post(path, **data):
        head = {"Authorization": f"Bearer {token}"}
        return phone.post(f"/api/v1{path}", json=data, headers=head)

    def why(resp):
        return resp.status_code, resp.get_json()["error"]["code"]

    up = f"/saved/workouts/{wid}/publish"
    assert why(post(up)) == (403, "lock_setup")
    nate.get("/admin/lock/setup")
    nate.post("/admin/lock/setup", data={"code": code("pending")})
    assert why(post(up)) == (403, "lock_code")
    assert why(post("/admin/code", code="123123")) == (400, "wrong_code")
    at[0] += 31
    assert post("/admin/code", code=code()).get_json() == {"ok": True}
    assert post(up).status_code == 200
    assert nate.post(f"{page}/publish").headers["Location"].endswith("/coach/iron-garden")
    at[0] += 31 * 86400  # a month later
    assert why(post("/coach/iron-garden/off")) == (403, "lock_code")
