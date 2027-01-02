"""Continue with Apple (apple_login.py): what's different from Google. The rules they share are
tested in test_google_login.py."""

import base64
import json
import time
from urllib.parse import parse_qs, urlparse

import apple_login as al
import pytest
import social_login
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, utils

ANA = {"sub": "0010.ana", "email": "ana.lee@example.com"}
HIDDEN = {"sub": "0011.x", "email": "dpdc87@privaterelay.appleid.com", "is_private_email": "true"}
IPHONE = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 20_0 like Mac OS X)"}
KEY = ec.generate_private_key(ec.SECP256R1())
P8 = KEY.private_bytes(
    serialization.Encoding.PEM,
    serialization.PrivateFormat.PKCS8,
    serialization.NoEncryption(),
).decode()


def _part(text):
    return json.loads(base64.urlsafe_b64decode(text + "=" * (-len(text) % 4)))


@pytest.fixture
def apple(monkeypatch):
    """A stand-in for Apple: whoever `apple.who` is, says yes."""

    class Apple:
        who = ANA
        claims: dict = {}
        nonce = ""
        down = False

        def __init__(self):
            self.asked = []

        def post(self, url, form, seconds=8):
            self.asked.append((url.rsplit("/", 1)[1], form))
            if self.down:
                raise social_login.SignInError("request refused (400)")
            if url.endswith("/revoke"):
                return {}
            said = {
                "iss": "https://appleid.apple.com",
                "aud": form["client_id"],
                "exp": time.time() + 600,
                "nonce": self.nonce,
                "email_verified": "true",
                **self.who,
                **self.claims,
            }
            body = base64.urlsafe_b64encode(json.dumps(said).encode()).decode().rstrip("=")
            return {"id_token": f"x.{body}.x", "refresh_token": f"for-{form['client_id']}"}

        def go(self, client, path="/account/apple", **answer):
            """Tap the button and pick the account. Apple's page then sends a form to ours,
            without our cookies, and ours takes it to the address that finishes it."""
            out = client.get(path)
            assert out.status_code == 302 and out.location.startswith(al.AUTH_URL)
            query = {k: v[0] for k, v in parse_qs(urlparse(out.location).query).items()}
            self.nonce, self.query = query["nonce"], query
            form = {"state": query["state"], "code": "from-apple", **answer}
            stranger = client.application.test_client()
            self.page = stranger.post("/account/apple/callback", data=form)
            assert self.page.status_code == 200
            html = self.page.get_data(as_text=True)
            return client.get(html.split('<a href="')[1].split('"')[0].replace("&amp;", "&"))

        def told(self, what):
            return [form for path, form in self.asked if path == what]

    fake = Apple()
    monkeypatch.setattr(al, "TEAM_ID", "TEAM123456")
    monkeypatch.setattr(al, "KEY_ID", "KEY1234567")
    monkeypatch.setattr(al, "SERVICES_ID", "com.qiltsim.web")
    monkeypatch.setattr(al, "PRIVATE_KEY", P8)
    monkeypatch.setattr(social_login, "post", fake.post)
    return fake


def _join(client, username="ana", email="ana.lee@example.com", password="maple-wagon-9"):
    data = {"username": username, "email": email, "password": password}
    data["confirm_password"] = password
    client.post("/account/register", data=data)
    client.post("/account/logout")


def test_hidden_until_all_four_settings_are_there(client, apple, monkeypatch):
    assert "Continue with Apple" in client.get("/account/login").get_data(as_text=True)
    assert client.get("/api/v1").get_json()["apple"] is True
    monkeypatch.setattr(al, "PRIVATE_KEY", " ")
    assert "Continue with Apple" not in client.get("/account/login").get_data(as_text=True)
    assert client.get("/account/apple").status_code == 404
    assert client.get("/api/v1").get_json()["apple"] is False
    assert client.post("/api/v1/auth/apple").status_code == 429


@pytest.mark.parametrize(
    "pasted",
    [
        P8,
        P8.replace("\n", "\\n"),
        P8.replace("\n", " "),
        "".join(P8.strip().splitlines()[1:-1]),
        P8.replace("\n", "\r\n"),
    ],
)
def test_the_note_we_sign_for_apple(monkeypatch, pasted):
    monkeypatch.setattr(al, "TEAM_ID", "TEAM123456")
    monkeypatch.setattr(al, "KEY_ID", "KEY1234567")
    monkeypatch.setattr(al, "PRIVATE_KEY", pasted)
    head, body, signed = al.client_secret("com.qiltsim.web").split(".")
    assert _part(head) == {"alg": "ES256", "kid": "KEY1234567"}
    said = _part(body)
    assert (said["iss"], said["sub"]) == ("TEAM123456", "com.qiltsim.web")
    assert said["aud"] == "https://appleid.apple.com" and 0 < said["exp"] - time.time() <= 300
    raw = base64.urlsafe_b64decode(signed + "=" * (-len(signed) % 4))
    r, s = (int.from_bytes(raw[i : i + 32], "big") for i in (0, 32))
    assert len(raw) == 64
    KEY.public_key().verify(  # raises when it doesn't fit
        utils.encode_dss_signature(r, s), f"{head}.{body}".encode(), ec.ECDSA(hashes.SHA256())
    )


def test_a_key_that_cannot_be_read_says_so_without_showing_it(client, apple, monkeypatch, caplog):
    monkeypatch.setattr(al, "PRIVATE_KEY", "not-a-key-but-secret")
    assert apple.go(client).location.startswith("/account/login")
    assert "APPLE_PRIVATE_KEY can't be read" in caplog.text
    assert "but-secret" not in caplog.text


def test_someone_new(client, apple, nfg_app):
    client.post("/train/start", data={"from": "empty"})
    back = apple.go(client, "/account/apple?next=/macros")
    assert back.location.startswith("/start") and "macros" in back.location
    assert apple.query["response_mode"] == "form_post" and apple.query["scope"] == "email"
    assert apple.query["client_id"] == "com.qiltsim.web"
    assert apple.query["redirect_uri"].endswith("/account/apple/callback")
    asked = apple.told("token")[0]
    assert asked["code"] == "from-apple" and asked["redirect_uri"] == apple.query["redirect_uri"]
    user = nfg_app.db.users.find_one({})
    assert (user["username"], user["apple_sub"]) == ("ana_lee", "0010.ana")
    moved = nfg_app.db.training_sessions.find_one({})["viewer_id"]
    assert moved == f"user:{user['_id']}"  # what they did as a guest came along


def test_the_form_from_apple_leaves_every_cookie_alone(client, apple):
    """A browser sends it without our cookies: answering with new ones would throw away the
    guest's id, and with it their workouts."""
    apple.go(client)
    assert "Set-Cookie" not in apple.page.headers
    assert apple.page.headers["Cache-Control"] == "no-store"
    odd = client.post(
        "/account/apple/callback", data={"state": '"><script>x</script>', "next": "//evil.example"}
    ).get_data(as_text=True)
    assert "<script>" not in odd and "evil.example" not in odd


def test_a_form_nobody_asked_for_opens_nothing(client, apple, nfg_app):
    apple.go(client, state="made-up")
    assert apple.asked == [] and nfg_app.db.users.count_documents({}) == 0
    assert apple.go(client, error="user_cancelled_authorize").location.startswith("/account/login")
    assert apple.asked == []


def test_a_hidden_address(client, apple, nfg_app):
    apple.who = HIDDEN
    apple.go(client)
    user = nfg_app.db.users.find_one({})
    assert user["username"].startswith("lifter_") and user["email"] == HIDDEN["email"]
    page = client.get("/account").get_data(as_text=True)
    assert f"Type your username ({user['username']}) to confirm" in page


def test_without_an_address(client, apple, nfg_app):
    apple.who = {"sub": "0010.ana"}
    apple.go(client)
    page = client.get("/account/login").get_data(as_text=True)
    assert "share an email address" in page and nfg_app.db.users.count_documents({}) == 0
    # Signed in, it can still be connected, and from then on it signs in.
    _join(client)
    client.post("/account/login", data={"identity": "ana", "password": "maple-wagon-9"})
    apple.go(client)
    assert "Apple is connected" in client.get("/account").get_data(as_text=True)
    client.post("/account/logout")
    assert apple.go(client).location == "/"


def test_the_password_once_and_the_token_never_in_the_cookie(client, apple, nfg_app):
    _join(client)
    assert apple.go(client).location.startswith("/account/login")
    with client.session_transaction() as s:
        assert "for-com" not in str(dict(s)) and "0010.ana" not in str(dict(s))
    page = client.get("/account/login").get_data(as_text=True)
    assert "Apple signs you in" in page and 'value="ana.lee@example.com"' in page
    client.post("/account/login", data={"identity": "ana", "password": "maple-wagon-9"})
    user = nfg_app.db.users.find_one({})
    assert user["apple_sub"] == "0010.ana" and user["apple_token_web"] == "for-com.qiltsim.web"


def test_deleting_the_account_cuts_the_link_at_apple(client, apple, nfg_app):
    apple.go(client)
    nfg_app.db.users.update_one({}, {"$set": {"apple_token_app": "for-com.qiltsim.app"}})
    exported = client.get("/account/export").get_data(as_text=True)
    assert ANA["email"] in exported and "for-com" not in exported
    client.post("/account/delete", data={"password": "ana_lee"})
    assert nfg_app.db.users.count_documents({}) == 0
    cut = [(f["client_id"], f["token"]) for f in apple.told("revoke")]
    assert cut == [
        ("com.qiltsim.web", "for-com.qiltsim.web"),
        ("com.qiltsim.app", "for-com.qiltsim.app"),
    ]


def test_apple_being_down_never_stops_a_deletion(client, apple, nfg_app):
    apple.go(client)
    apple.down = True
    client.post("/account/delete", data={"password": "ana_lee"})
    assert nfg_app.db.users.count_documents({}) == 0


def test_two_ways_in_so_one_can_go(client, apple, nfg_app):
    apple.go(client)
    client.post("/account/apple/disconnect")
    assert nfg_app.db.users.find_one({})["apple_sub"]  # the only way in
    nfg_app.db.users.update_one({}, {"$set": {"google_sub": "1001", "google_email": "a@b.co"}})
    assert "Disconnect" in client.get("/account").get_data(as_text=True)
    client.post("/account/apple/disconnect")
    left = nfg_app.db.users.find_one({})
    assert left["google_sub"] == "1001" and not [k for k in left if k.startswith("apple_")]
    assert len(apple.told("revoke")) == 1


def test_apple_comes_first_on_an_iphone(client, apple, monkeypatch):
    import google_login as gl

    monkeypatch.setattr(gl, "CLIENT_ID", "our-id")
    monkeypatch.setattr(gl, "CLIENT_SECRET", "our-secret")
    phone = client.get("/account/login", headers=IPHONE).get_data(as_text=True)
    other = client.get("/account/login").get_data(as_text=True)
    assert phone.index("with Apple") < phone.index("with Google")
    assert other.index("with Google") < other.index("with Apple")


# --------------------------------------------------------------------------
# The app: through the browser, or the iPhone's own window
# --------------------------------------------------------------------------
def _start(client):
    return client.post("/api/v1/auth/apple").get_json()


def _native(client, secret, code="from-the-window"):
    body = {"secret": secret, "authorization_code": code}
    return client.post("/api/v1/auth/apple/native", json=body)


def _finish(client, **body):
    return client.post("/api/v1/auth/apple/finish", json=body)


def test_the_app_through_the_browser(client, apple, nfg_app):
    began = _start(client)
    path = began["url"][began["url"].index("/account") :]
    back = apple.go(nfg_app.app.test_client(), path)
    assert back.location.startswith("qiltsim://apple?code=")
    code = parse_qs(urlparse(back.location).query)["code"][0]
    me = _finish(client, secret=began["secret"], code=code).get_json()["me"]
    assert (me["username"], me["apple"], me["google"]) == ("ana_lee", ANA["email"], "")


def test_the_iphones_own_window(client, apple, nfg_app):
    began = _start(client)
    apple.nonce = began["nonce"]
    code = _native(client, began["secret"]).get_json()["code"]
    asked = apple.told("token")[0]
    assert asked["client_id"] == "com.qiltsim.app" and "redirect_uri" not in asked
    done = _finish(client, secret=began["secret"], code=code)
    assert done.status_code == 201 and done.get_json()["me"]["apple"] == ANA["email"]
    assert nfg_app.db.users.find_one({})["apple_token_app"] == "for-com.qiltsim.app"
    assert _native(client, began["secret"]).status_code == 410  # once


def test_a_code_from_another_window_opens_nothing(client, apple, nfg_app):
    began = _start(client)
    apple.nonce = "someone-else"
    assert _native(client, began["secret"]).status_code == 502
    apple.nonce = began["nonce"]
    apple.claims = {"aud": "com.other.app"}
    assert _native(client, began["secret"]).status_code == 502
    assert _native(client, "guess").status_code == 410
    assert _native(client, began["secret"], "").status_code == 410
    assert nfg_app.db.users.count_documents({}) == 0


def test_the_app_asks_for_the_password_once(client, apple, nfg_app):
    _join(client)
    began = _start(client)
    apple.nonce = began["nonce"]
    code = _native(client, began["secret"]).get_json()["code"]
    asked = _finish(client, secret=began["secret"], code=code)
    assert asked.status_code == 409 and asked.get_json()["error"]["email"] == ANA["email"]
    body = {"identity": "ana", "password": "maple-wagon-9"}
    body.update(apple_secret=began["secret"], apple_code=code)
    right = client.post("/api/v1/auth/login", json=body)
    assert right.status_code == 201 and right.get_json()["me"]["apple"] == ANA["email"]


def test_the_bundle_id_is_the_apps():
    from pathlib import Path

    app = json.loads((Path(__file__).parents[2] / "mobile" / "app.json").read_text())
    assert app["expo"]["ios"]["bundleIdentifier"] == al.BUNDLE_ID
