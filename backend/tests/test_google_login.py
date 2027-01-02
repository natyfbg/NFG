"""Continue with Google, and the rules Apple shares (social_login.py): on the website, in the
app's API, and who gets in."""

import base64
import datetime as dt
import json
import time
from urllib.parse import parse_qs, urlparse

import google_login as gl
import pytest
import social_login

ANA = {"sub": "1001", "email": "Ana.Lee+gym@example.com"}


@pytest.fixture
def google(monkeypatch):
    """A stand-in for Google: whoever `google.who` is, says yes."""

    class Google:
        who = ANA
        claims: dict = {}
        nonce = ""
        asked: list = []

        def ask(self, code, redirect_uri):
            self.asked.append((code, redirect_uri))
            said = {
                "iss": gl.ISSUERS[0],
                "aud": gl.CLIENT_ID,
                "exp": time.time() + 600,
                "nonce": self.nonce,
                "email_verified": True,
                **self.who,
                **self.claims,
            }
            body = base64.urlsafe_b64encode(json.dumps(said).encode()).decode().rstrip("=")
            return {"id_token": f"x.{body}.x"}

        def go(self, client, path="/account/google", **answer):
            """Tap the button, pick the account, come back: the last redirect."""
            out = client.get(path)
            assert out.status_code == 302 and out.location.startswith(gl.AUTH_URL)
            query = {k: v[0] for k, v in parse_qs(urlparse(out.location).query).items()}
            self.nonce, self.query = query["nonce"], query
            back = {"state": query["state"], "code": "from-google", **answer}
            return client.get("/account/google/callback", query_string=back)

    fake = Google()
    fake.asked = []
    monkeypatch.setattr(gl, "CLIENT_ID", "our-id")
    monkeypatch.setattr(gl, "CLIENT_SECRET", "our-secret")
    monkeypatch.setattr(gl, "_ask", fake.ask)
    return fake


def _join(client, username="ana", email="ana.lee+gym@example.com", password="maple-wagon-9"):
    data = {"username": username, "email": email, "password": password}
    data["confirm_password"] = password
    client.post("/account/register", data=data)
    client.post("/account/logout")


def _me(client):
    """The username on the account page, or "" when signed out."""
    page = client.get("/account")
    if page.status_code != 200:
        return ""
    return page.get_data(as_text=True).split('nfg-acct-name">')[1].split("<")[0]


def test_hidden_until_the_keys_are_set(client):
    assert "Continue with Google" not in client.get("/account/login").get_data(as_text=True)
    assert client.get("/account/google").status_code == 404
    assert client.get("/api/v1").get_json()["google"] is False
    assert client.post("/api/v1/auth/google").status_code == 429


def test_someone_new_gets_an_account_with_what_they_did(client, google, nfg_app):
    client.post("/train/start", data={"from": "empty"})
    guest = nfg_app.db.training_sessions.find_one({})["viewer_id"]
    for page in ("/account/login", "/account/register"):
        assert "Continue with Google" in client.get(page).get_data(as_text=True)
    back = google.go(client, "/account/google?next=/macros")
    assert back.location.startswith("/start") and "macros" in back.location
    assert google.query["scope"] == "openid email" and google.query["client_id"] == "our-id"
    assert google.query["redirect_uri"].endswith("/account/google/callback")
    user = nfg_app.db.users.find_one({})
    assert (user["username"], user["google_sub"]) == ("ana_lee", "1001")
    assert user["email_lower"] == "ana.lee+gym@example.com" and "password_hash" not in user
    moved = nfg_app.db.training_sessions.find_one({})["viewer_id"]
    assert moved == f"user:{user['_id']}" != guest
    assert _me(client) == "ana_lee"


def test_the_next_time_it_just_signs_in(client, google, nfg_app):
    google.go(client)
    client.post("/account/logout")
    # Their address at Google changed; the number is what counts.
    google.who = dict(ANA, email="new@example.com")
    assert google.go(client).location == "/"
    assert nfg_app.db.users.count_documents({}) == 1 and _me(client) == "ana_lee"


def test_a_password_account_is_not_opened_by_its_address(client, google, nfg_app):
    _join(client)
    back = google.go(client, "/account/google?next=/macros")
    assert back.location.startswith("/account/login") and _me(client) == ""
    page = client.get(back.location).get_data(as_text=True)
    assert "Enter its password once" in page and 'value="Ana.Lee+gym@example.com"' in page
    assert "google_sub" not in nfg_app.db.users.find_one({})

    form = {"identity": "ana", "password": "wrong-one", "next": "/macros"}
    client.post("/account/login", data=form)
    assert "google_sub" not in nfg_app.db.users.find_one({})
    done = client.post("/account/login", data=dict(form, password="maple-wagon-9"))
    assert done.location == "/macros" and nfg_app.db.users.find_one({})["google_sub"] == "1001"
    client.post("/account/logout")
    google.go(client)
    assert _me(client) == "ana"


def test_the_waiting_link_is_only_for_that_address_and_not_for_long(client, google, nfg_app):
    _join(client)
    _join(client, "ben", "ben@example.com")
    google.go(client)
    client.post("/account/login", data={"identity": "ben", "password": "maple-wagon-9"})
    client.post("/account/logout")
    google.go(client)
    with client.session_transaction() as s:
        s["google_link"] = dict(s["google_link"], at=time.time() - 3600)
    client.post("/account/login", data={"identity": "ana", "password": "maple-wagon-9"})
    assert nfg_app.db.users.count_documents({"google_sub": {"$exists": True}}) == 0


def test_a_reset_by_email_connects_too_and_shuts_out_the_old_password(
    client, google, nfg_app, monkeypatch
):
    """Someone signed up with your address before you did: they don't keep a way in."""
    _join(client)
    other = nfg_app.app.test_client()
    other.post("/account/login", data={"identity": "ana", "password": "maple-wagon-9"})
    google.go(client)
    user = nfg_app.db.users.find_one({})
    token = "t" * 40
    nfg_app.db.password_resets.insert_one(
        {
            "token_hash": nfg_app._reset_token_hash(token),
            "user_id": user["_id"],
            "used_at": None,
            "expires_at": dt.datetime.utcnow() + dt.timedelta(minutes=30),
            "created_at": dt.datetime.utcnow(),
        }
    )
    monkeypatch.setattr(nfg_app, "MAIL_ENABLED", True)
    new = {"password": "new-password", "confirm_password": "new-password"}
    client.post(f"/account/reset/{token}", data=new)
    assert nfg_app.db.users.find_one({})["google_sub"] == "1001"
    assert _me(client) == "ana" and _me(other) == ""


@pytest.mark.parametrize(
    "claims",
    [
        {"aud": "someone-else"},
        {"iss": "https://evil.example"},
        {"exp": 1},
        {"nonce": "another-visit"},
        {"email_verified": False},
        {"email": ""},
        {"sub": ""},
    ],
)
def test_an_answer_we_cannot_trust_opens_nothing(client, google, nfg_app, claims):
    google.claims = claims
    assert google.go(client).location.startswith("/account/login")
    assert nfg_app.db.users.count_documents({}) == 0 and _me(client) == ""


def test_only_the_visit_that_started_it_can_finish_it(client, google, nfg_app):
    assert google.go(client, state="made-up").location.startswith("/account/login")
    assert google.asked == []  # Google isn't even asked
    cancelled = google.go(client, error="access_denied")
    assert cancelled.location.startswith("/account/login") and google.asked == []
    google.go(client)
    again = client.get(f"/account/google/callback?state={google.query['state']}&code=x")
    assert again.status_code == 302 and len(google.asked) == 1  # a state works once
    assert nfg_app.db.users.count_documents({}) == 1


def test_never_sends_anyone_to_another_site(client, google):
    google.go(client)
    client.post("/account/logout")
    assert google.go(client, "/account/google?next=https://evil.example").location == "/"
    client.post("/account/logout")
    assert google.go(client, "/account/google?next=//evil.example").location == "/"


def test_connect_and_disconnect_on_the_account_page(client, google, nfg_app):
    _join(client)
    _join(client, "ben", "ben@example.com")
    client.post("/account/login", data={"identity": "ben", "password": "maple-wagon-9"})
    assert "Connect</a>" in client.get("/account").get_data(as_text=True)
    assert google.go(client).location == "/account"  # another address is fine: they're signed in
    page = client.get("/account").get_data(as_text=True)
    assert "Google is connected" in page and "Ana.Lee+gym@example.com" in page
    client.post("/account/logout")
    client.post("/account/login", data={"identity": "ana", "password": "maple-wagon-9"})
    google.go(client)
    assert "google_sub" not in nfg_app.db.users.find_one({"username": "ana"})  # ben has it
    client.post("/account/logout")
    google.go(client)
    assert _me(client) == "ben"
    client.post("/account/google/disconnect")
    assert "google_sub" not in nfg_app.db.users.find_one({"username": "ben"})


def test_without_a_password_google_stays_and_the_username_deletes(client, google, nfg_app):
    google.go(client)
    page = client.get("/account").get_data(as_text=True)
    assert "Type your username (ana_lee) to confirm" in page and "Change password" not in page
    client.post("/account/google/disconnect")
    assert nfg_app.db.users.find_one({})["google_sub"] == "1001"
    client.post("/account/delete", data={"password": "nope"})
    assert nfg_app.db.users.count_documents({}) == 1
    client.post("/account/delete", data={"password": "Ana_Lee"})
    assert nfg_app.db.users.count_documents({}) == 0


def test_a_blocked_account_stays_shut(client, google, nfg_app):
    google.go(client)
    client.post("/account/logout")
    nfg_app.db.users.update_one({}, {"$set": {"active": False}})
    assert google.go(client).location.startswith("/account/login") and _me(client) == ""


def test_usernames_from_an_address():
    def name(email, **who):
        return social_login.username_for({"email": email, **who}, {"ana", "ana2"}.__contains__)

    assert name("Ana@x.com") == "ana3"
    assert name("nate.g-99+gym@x.com") == "nate_g_99"
    assert name("a@x.com") == "a_lifter"
    assert name("..@x.com") == "lifter"
    assert len(name("x" * 60 + "@x.com")) == 24
    hidden = name("dpdcnf87nu@privaterelay.appleid.com", hidden=True)
    assert hidden.startswith("lifter_") and hidden[7:].isdigit()


# --------------------------------------------------------------------------
# The app: a secret on the phone, a code through the browser
# --------------------------------------------------------------------------
def _start(api, h=None):
    return api.post("/api/v1/auth/google", headers=h or {}).get_json()


def _browser(nfg_app, google, url, **answer):
    """The phone's browser: a visitor of its own, ends on the app's link."""
    back = google.go(nfg_app.app.test_client(), url[url.index("/account") :], **answer)
    assert back.location.startswith("qiltsim://google?")
    return {k: v[0] for k, v in parse_qs(urlparse(back.location).query).items()}


def _finish(client, h=None, **body):
    return client.post("/api/v1/auth/google/finish", json=body, headers=h or {})


def test_the_app_signs_up_and_signs_in(client, google, nfg_app):
    guest = client.post("/api/v1/auth/guest").get_json()["token"]
    h = {"Authorization": f"Bearer {guest}"}
    start = {"from": "empty"}
    assert client.post("/api/v1/workout/start", json=start, headers=h).status_code == 201
    assert client.get("/api/v1").get_json()["google"] is True
    began = _start(client, h)
    code = _browser(nfg_app, google, began["url"])["code"]
    got = _finish(client, h, secret=began["secret"], code=code)
    assert got.status_code == 201
    me = got.get_json()["me"]
    assert (me["username"], me["google"], me["has_password"]) == ("ana_lee", ANA["email"], False)
    user = nfg_app.db.users.find_one({})
    assert nfg_app.db.training_sessions.find_one({})["viewer_id"] == f"user:{user['_id']}"
    assert _finish(client, secret=began["secret"], code=code).status_code == 410  # used up

    began = _start(client)
    code = _browser(nfg_app, google, began["url"])["code"]
    again = _finish(client, secret=began["secret"], code=code).get_json()
    assert again["me"]["username"] == "ana_lee" and nfg_app.db.users.count_documents({}) == 1


def test_the_code_alone_or_the_secret_alone_is_worth_nothing(client, google, nfg_app):
    began, other = _start(client), _start(client)
    code = _browser(nfg_app, google, began["url"])["code"]
    assert _finish(client, secret=other["secret"], code=code).status_code == 410
    assert _finish(client, secret=began["secret"], code="guess").status_code == 410
    assert _finish(client, secret=began["secret"], code="").status_code == 410
    assert nfg_app.db.users.count_documents({}) == 0
    kept = nfg_app.db.google_visits.find_one({"who.sub": "1001"})
    assert code not in str(kept) and began["secret"] not in str(kept)
    # The same visit can't be walked through twice, and an old one is over.
    path = began["url"][began["url"].index("/account") :]
    assert client.get(path).location == "qiltsim://google?error=slow"
    old = dt.datetime.utcnow() - dt.timedelta(minutes=20)
    nfg_app.db.google_visits.update_many({}, {"$set": {"created_at": old}})
    assert _finish(client, secret=began["secret"], code=code).status_code == 410


def test_the_app_asks_for_the_password_once(client, google, nfg_app):
    _join(client)
    began = _start(client)
    code = _browser(nfg_app, google, began["url"])["code"]
    asked = _finish(client, secret=began["secret"], code=code)
    assert asked.status_code == 409
    assert asked.get_json()["error"]["code"] == "password_needed"
    assert asked.get_json()["error"]["email"] == ANA["email"]
    body = {"identity": ANA["email"], "google_secret": began["secret"], "google_code": code}
    wrong = client.post("/api/v1/auth/login", json=dict(body, password="nope"))
    assert wrong.status_code == 401 and "google_sub" not in nfg_app.db.users.find_one({})
    right = client.post("/api/v1/auth/login", json=dict(body, password="maple-wagon-9"))
    assert right.status_code == 201 and right.get_json()["me"]["google"] == ANA["email"]


def test_the_app_connects_and_disconnects(client, google, nfg_app):
    _join(client, "ben", "ben@example.com")
    login = {"identity": "ben", "password": "maple-wagon-9"}
    token = client.post("/api/v1/auth/login", json=login).get_json()["token"]
    h = {"Authorization": f"Bearer {token}"}
    began = _start(client, h)
    code = _browser(nfg_app, google, began["url"])["code"]
    got = _finish(client, h, secret=began["secret"], code=code)
    assert got.status_code == 200 and got.get_json()["me"]["google"] == ANA["email"]
    off = client.post("/api/v1/me/google/disconnect", headers=h).get_json()
    assert off["google"] == "" and off["has_password"] is True


def test_cancelling_and_trying_too_often_in_the_app(client, google, nfg_app, monkeypatch):
    began = _start(client)
    assert _browser(nfg_app, google, began["url"], error="access_denied") == {"error": "cancelled"}
    monkeypatch.setattr(social_login, "STARTS_PER_HOUR", 1)
    assert client.post("/api/v1/auth/google").status_code == 429
