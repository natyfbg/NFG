"""App API part 1: tokens (member + guest), cookie-free, profile, exercises, programs."""

import api
import content_sync as cs
import pytest
from werkzeug.security import generate_password_hash


@pytest.fixture(scope="module")
def exercises():
    loaded, _ = cs.load_exercises()
    return loaded


@pytest.fixture
def synced(nfg_app, exercises):
    cs.apply_sync(nfg_app.db, cs.plan_sync(nfg_app.db, exercises))
    yield nfg_app
    nfg_app.db.api_tokens.delete_many({})


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _login(client, identity="tester", password="password123", headers=None):
    return client.post(
        "/api/v1/auth/login",
        json={"identity": identity, "password": password},
        headers=headers or {},
    )


def _member_token(client, make_user):
    make_user()
    resp = _login(client)
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()["token"]


def test_version_needs_no_token(client):
    data = client.get("/api/v1").get_json()
    assert data["api"] == 1 and data["name"] and data["min_app_version"]


def test_everything_else_needs_a_token(client):
    for path in ("/api/v1/me", "/api/v1/exercises", "/api/v1/programs", "/api/v1/exercises/x"):
        resp = client.get(path)
        assert resp.status_code == 401 and resp.get_json()["error"]["code"] == "unauthorized"
    assert client.get("/api/v1/me", headers=_auth("not-a-real-token")).status_code == 401
    unknown = client.get("/api/v1/nope")
    assert unknown.status_code == 404 and unknown.get_json()["error"]["code"] == "not_found"


def test_member_login_logout_and_token_storage(client, make_user, nfg_app):
    user_id = make_user()
    bad = _login(client, password="wrong-password")
    assert bad.status_code == 401 and bad.get_json()["error"]["code"] == "invalid_login"
    resp = _login(client, identity="TESTER@example.com")  # email, any case
    assert resp.status_code == 201
    data = resp.get_json()
    token = data["token"]
    assert data["kind"] == "member" and data["me"]["username"] == "tester"
    stored = nfg_app.db.api_tokens.find_one({})
    assert token not in str(stored) and stored["user_id"] == user_id  # only the hash is kept
    me = client.get("/api/v1/me", headers=_auth(token)).get_json()
    assert me["kind"] == "member" and me["email"] == "tester@example.com"
    assert client.post("/api/v1/auth/logout", headers=_auth(token)).get_json() == {"ok": True}
    assert client.get("/api/v1/me", headers=_auth(token)).status_code == 401


def test_login_is_throttled(client, make_user):
    make_user()
    codes = [_login(client, password="nope").status_code for _ in range(12)]
    assert 429 in codes  # the website's login throttle, shared


def test_password_change_signs_the_app_out(client, make_user, nfg_app):
    token = _member_token(client, make_user)
    nfg_app.db.users.update_one({}, {"$inc": {"auth_gen": 1}})  # what reset / change does
    assert client.get("/api/v1/me", headers=_auth(token)).status_code == 401
    assert nfg_app.db.api_tokens.count_documents({}) == 0  # the stale token is removed


def test_deleting_the_account_deletes_its_tokens(client, make_user, nfg_app):
    token = _member_token(client, make_user)
    client.post("/account/login", data={"identity": "tester", "password": "password123"})
    client.post("/account/delete", data={"password": "password123", "confirm": "DELETE"})
    assert nfg_app.db.users.count_documents({}) == 0
    assert nfg_app.db.api_tokens.count_documents({}) == 0
    assert client.get("/api/v1/me", headers=_auth(token)).status_code == 401


def test_guest_then_sign_in_brings_the_guest_data(client, make_user, nfg_app):
    resp = client.post("/api/v1/auth/guest")
    assert resp.status_code == 201
    guest = resp.get_json()
    assert guest["kind"] == "guest" and guest["me"] == {"kind": "guest"}
    owner = nfg_app.db.api_tokens.find_one({"kind": "guest"})["owner"]
    assert len(owner) == 32  # same shape as the website's nfg_vid
    nfg_app.db.feedback.insert_one({"viewer_id": owner, "message": "from the app"})
    user_id = make_user()
    signed_in = _login(client, headers=_auth(guest["token"]))
    assert signed_in.status_code == 201
    assert nfg_app.db.feedback.find_one({})["viewer_id"] == f"user:{user_id}"
    assert nfg_app.db.api_tokens.count_documents({"kind": "guest"}) == 0
    assert client.get("/api/v1/me", headers=_auth(guest["token"])).status_code == 401
    nfg_app.db.feedback.delete_many({})


def test_guest_tokens_are_limited_per_network(client, nfg_app):
    most = api.GUEST_TOKENS_PER_HOUR
    codes = [client.post("/api/v1/auth/guest").status_code for _ in range(most + 2)]
    assert codes[:most] == [201] * most and codes[most:] == [429, 429]


def test_cookies_are_never_used_or_set(client, make_user, nfg_app, monkeypatch):
    # Signed in on the website (cookie) but no token: the API sees nobody.
    make_user()
    client.post("/account/login", data={"identity": "tester", "password": "password123"})
    resp = client.get("/api/v1/me")
    assert resp.status_code == 401
    # Replies never set a cookie (no viewer id, no session), and say not to cache.
    fresh = nfg_app.app.test_client()
    for r in (fresh.get("/api/v1"), fresh.post("/api/v1/auth/guest")):
        assert not r.headers.getlist("Set-Cookie") and r.headers["Cache-Control"] == "no-store"


def test_api_works_with_csrf_on(client, make_user, nfg_app):
    make_user()
    nfg_app.app.config["WTF_CSRF_ENABLED"] = True
    try:
        assert _login(client).status_code == 201  # no CSRF token needed: bearer tokens only
        assert client.post("/account/logout").status_code == 400  # the website still checks
    finally:
        nfg_app.app.config["WTF_CSRF_ENABLED"] = False


def test_exercises_list_and_detail(synced, client):
    token = client.post("/api/v1/auth/guest").get_json()["token"]
    data = client.get("/api/v1/exercises?group=chest", headers=_auth(token)).get_json()
    assert data["sort"] == "popular" and data["total"] > 5 and data["page"] == 1
    first = data["items"][0]
    assert first["slug"] == "barbell-bench-press" and first["group"]["key"] == "chest"
    assert first["image"].startswith("http") and first["draft"] is False
    az = client.get("/api/v1/exercises?group=chest&sort=name", headers=_auth(token)).get_json()
    names = [i["name"] for i in az["items"]]
    assert names == sorted(names, key=str.lower) and az["sort"] == "name"
    found = client.get("/api/v1/exercises?q=bench", headers=_auth(token)).get_json()
    assert found["items"][0]["slug"] == "barbell-bench-press"
    detail = client.get("/api/v1/exercises/barbell-bench-press", headers=_auth(token)).get_json()
    assert detail["name"] == "Barbell Bench Press" and detail["steps"] and detail["setup"]
    assert detail["muscles"]["primary"][0]["key"] == "chest"
    assert {e["key"] for e in detail["equipment_required"]} == {"barbell", "bench"}
    assert detail["videos"] and detail["videos"][0]["url"].startswith("https://")
    # someone doing it, as paths; the ones without a fill are the muscles
    paths = detail["drawing"]["paths"]
    assert detail["drawing"]["box"] == "0 0 400 500" and len(paths) > 3
    assert any("fill" not in p for p in paths) and any(p.get("fill") for p in paths)
    assert detail["moving"]["size"] == [800, 1000] and not detail["moving"]["round"]
    missing = client.get("/api/v1/exercises/no-such-thing", headers=_auth(token))
    assert missing.status_code == 404 and missing.get_json()["error"]["code"] == "not_found"


def test_drafts_only_for_admins(synced, client, make_user, nfg_app, monkeypatch):
    draft = nfg_app.db.workouts.find_one({"publish_status": "draft"})
    if not draft:
        pytest.skip("no draft exercises in the content")
    guest = client.post("/api/v1/auth/guest").get_json()["token"]
    assert client.get(f"/api/v1/exercises/{draft['slug']}", headers=_auth(guest)).status_code == 404
    make_user(username="boss", email="boss@example.com")
    monkeypatch.setattr(nfg_app, "ADMIN_EMAILS", frozenset({"boss@example.com"}))
    token = _login(client, identity="boss").get_json()["token"]
    seen = client.get(f"/api/v1/exercises/{draft['slug']}", headers=_auth(token)).get_json()
    assert seen["draft"] is True


def test_programs_list(client, nfg_app):
    nfg_app.db.programs.insert_one(
        {
            "kind": "hub",
            "slug": "test-plan",
            "title": "Test Plan",
            "summary": "Get strong.",
            "duration_label": "8 weeks",
            "status": "published",
            "order": 1,
        }
    )
    token = client.post("/api/v1/auth/guest").get_json()["token"]
    items = client.get("/api/v1/programs", headers=_auth(token)).get_json()["items"]
    plan = next(i for i in items if i["slug"] == "test-plan")
    assert plan["title"] == "Test Plan" and plan["weeks"] == 8 and plan["progress"] is None
    assert plan["days_per_week"] == []  # always a list
    nfg_app.db.programs.delete_many({"slug": "test-plan"})


def test_password_is_required_shape(client):
    resp = client.post("/api/v1/auth/login", json={"identity": "", "password": ""})
    assert resp.status_code == 400 and resp.get_json()["error"]["code"] == "missing"


def test_form_bodies_work_too(client, make_user, nfg_app):
    nfg_app.db.users.insert_one(
        {
            "username": "formy",
            "username_lower": "formy",
            "email": "formy@example.com",
            "email_lower": "formy@example.com",
            "password_hash": generate_password_hash("password123"),
        }
    )
    resp = client.post("/api/v1/auth/login", data={"identity": "formy", "password": "password123"})
    assert resp.status_code == 201
