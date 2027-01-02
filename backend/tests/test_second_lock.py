"""The second lock on Admin (second_lock.py): a code from an authenticator app."""

import re

import pytest
import second_lock
from werkzeug.security import generate_password_hash

NOW = 1_800_000_000.0


def test_the_codes_are_the_standard_ones():
    """RFC 6238's own examples, the last six of its eight digits."""
    secret = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"
    for at, code in ((59, "287082"), (1111111109, "081804"), (20000000000, "353130")):
        assert second_lock.code_at(secret, at // 30) == code


@pytest.fixture
def lock(nfg_app, monkeypatch):
    lock = nfg_app.admin_lock
    monkeypatch.setattr(lock, "on", True)
    monkeypatch.setattr(lock, "time_now", [NOW], raising=False)
    monkeypatch.setattr(lock, "clock", lambda: lock.time_now[0])
    monkeypatch.setattr(nfg_app, "ADMIN_PASSWORD_HASH", generate_password_hash("pw"))
    return lock


@pytest.fixture
def mails(nfg_app, monkeypatch):
    sent = []
    monkeypatch.setattr(nfg_app, "_email_admin_soon", lambda *a: sent.append(a[0]) or True)
    return sent


def later(lock, seconds=31):
    lock.time_now[0] += seconds


def code_now(lock, name="secret"):
    secret = lock.open_secret(lock.doc()[name])
    return second_lock.code_at(secret, int(lock.time_now[0] // 30))


def sign_in(client):
    return client.post("/login", data={"username": "admin", "password": "pw"})


def set_up(client, lock):
    client.get("/admin/lock/setup")
    return client.post("/admin/lock/setup", data={"code": code_now(lock, "pending")})


def test_admin_asks_to_set_it_up_then_opens(client, lock, mails):
    assert client.get("/admin/lock").status_code == 302  # not signed in: to the sign-in
    sign_in(client)
    first = client.get("/admin/people")
    assert first.headers["Location"] == "/admin/lock/setup?next=/admin/people"
    page = client.get("/admin/lock/setup?next=/admin/people")
    html = page.get_data(as_text=True)
    assert "viewBox" in html and page.headers["Cache-Control"] == "no-store"
    assert client.post("/admin/lock/setup", data={"code": "000000"}).status_code == 400
    assert not lock.version() and client.get("/admin").status_code == 302

    done = client.post(
        "/admin/lock/setup", data={"code": code_now(lock, "pending"), "next": "/admin/people"}
    )
    html = done.get_data(as_text=True)
    codes = re.findall(r"<li>([a-z2-9]{5}-[a-z2-9]{5})</li>", html)
    assert len(codes) == 8 and 'href="/admin/people"' in html
    assert client.get("/admin").status_code == 200
    assert mails == ["Admin has a second lock now"]
    # what's stored gives nothing away
    kept = str(lock.doc())
    assert not any(c.replace("-", "") in kept for c in codes)
    assert lock.open_secret(lock.doc()["secret"]) not in kept


def test_another_browser_needs_the_code(client, lock, mails, nfg_app):
    sign_in(client)
    codes = re.findall(r"<li>([a-z2-9-]{11})</li>", set_up(client, lock).get_data(as_text=True))
    other = nfg_app.app.test_client()
    sign_in(other)
    for path in ("/admin", "/admin/lock/setup", "/admin/content"):  # not by another way either
        assert other.get(path).headers["Location"].startswith("/admin/lock?next=")
    assert other.post("/admin/styles", data={"name": "X"}).status_code == 302
    assert not nfg_app.db.styles.find_one({"name": "X"})

    used = code_now(lock)  # the one it was set up with: a code works once
    assert other.post("/admin/lock", data={"code": used}).status_code == 200
    assert other.get("/admin").status_code == 302
    later(lock)
    typed = code_now(lock)
    good = other.post("/admin/lock", data={"code": f"{typed[:3]} {typed[3:]}", "next": "/admin"})
    assert good.headers["Location"] == "/admin" and other.get("/admin").status_code == 200

    third = nfg_app.app.test_client()
    sign_in(third)
    assert third.post("/admin/lock", data={"code": codes[0].upper()}).status_code == 302
    assert third.get("/admin").status_code == 200
    assert mails[-1] == "A recovery code opened Admin"
    fourth = nfg_app.app.test_client()
    sign_in(fourth)
    fourth.post("/admin/lock", data={"code": codes[0]})  # used up
    assert fourth.get("/admin").status_code == 302


def test_guessing_stops_after_five(client, lock, mails, nfg_app):
    sign_in(client)
    set_up(client, lock)
    other = nfg_app.app.test_client()
    sign_in(other)
    for n in range(5):
        other.post(
            "/admin/lock", data={"code": "111111"}, headers={"X-Forwarded-For": f"9.9.9.{n}"}
        )
    later(lock)
    assert other.post("/admin/lock", data={"code": code_now(lock)}).status_code == 429
    assert other.get("/admin").status_code == 302


def test_signing_out_ends_the_trust(client, lock, mails):
    sign_in(client)
    set_up(client, lock)
    client.post("/logout")
    sign_in(client)
    assert client.get("/admin").headers["Location"].startswith("/admin/lock?")


def test_a_lost_phone(client, lock, mails, nfg_app, monkeypatch):
    sign_in(client)
    set_up(client, lock)
    was = lock.version()
    monkeypatch.setattr(lock, "reset", "march")  # ADMIN_LOCK_RESET in Render
    assert client.get("/admin").headers["Location"].startswith("/admin/lock/setup")
    later(lock)
    set_up(client, lock)
    assert lock.version() not in ("", was) and client.get("/admin").status_code == 200
    later(lock)
    other = nfg_app.app.test_client()  # once per word
    sign_in(other)
    assert other.get("/admin").headers["Location"].startswith("/admin/lock?")


def test_training_and_visitors_never_see_it(client, lock, make_user, nfg_app, monkeypatch):
    make_user("nate", email="nate@example.com")
    monkeypatch.setattr(nfg_app, "ADMIN_EMAILS", frozenset({"nate@example.com"}))
    client.post("/account/login", data={"identity": "nate", "password": "password123"})
    for path in ("/", "/train", "/workouts", "/account"):
        assert client.get(path).status_code == 200
    assert client.get("/admin").headers["Location"].startswith("/admin/lock/setup")


def test_off_changes_nothing(client, nfg_app, monkeypatch):
    monkeypatch.setattr(nfg_app, "ADMIN_PASSWORD_HASH", generate_password_hash("pw"))
    sign_in(client)
    assert not nfg_app.admin_lock.on  # on this computer and in tests
    assert client.get("/admin").status_code == 200
