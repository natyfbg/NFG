"""What a new password has to be (passwords.py), and that every way to set one asks."""

import json
from pathlib import Path

import passwords
import pytest

CASES = json.loads((Path(__file__).parent / "password_cases.json").read_text("utf-8"))["cases"]
GOOD = "maple-wagon-9"


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["password"] or "empty")
def test_the_server_refuses_what_is_easy_to_guess(case):
    got = passwords.problem(case["password"], case.get("username", ""), case.get("email", ""))
    assert bool(got) == (case["level"] < 2 or case.get("listed", False)), got


def test_very_long_passwords_are_fine_up_to_a_point():
    assert passwords.problem("four random words are fine " * 3) == ""
    assert "at most" in passwords.problem("ab1-" * 60)


def _join(client, password):
    return client.post(
        "/account/register",
        data={
            "username": "webby",
            "email": "webby@example.com",
            "password": password,
            "confirm_password": password,
        },
    )


def test_joining_asks_for_a_good_password(client, nfg_app):
    page = _join(client, "password123").get_data(as_text=True)
    assert "one of the first that people try" in page
    assert 'data-pass-rate="reg-password"' in page and "js/password.js" in page
    assert not nfg_app.db.users.count_documents({})
    body = {"username": "webby", "email": "webby@example.com", "password": "webby2027"}
    resp = client.post("/api/v1/auth/register", json=body)
    assert resp.status_code == 400
    assert resp.get_json()["error"]["message"].startswith("Leave your name and email out")
    assert _join(client, GOOD).status_code == 302


def test_changing_it_asks_too_and_old_ones_still_sign_in(client, make_user, nfg_app):
    user_id = make_user()
    signed_in = client.post(
        "/account/login", data={"identity": "tester", "password": "password123"}
    )
    assert signed_in.status_code == 302
    form = {"current_password": "password123", "password": "tester2027"}
    client.post("/account/password", data=dict(form, confirm_password="tester2027"))
    page = client.get("/account").get_data(as_text=True)
    assert "Leave your name and email out" in page
    assert 'data-pass-rate="new-password"' in page
    assert not nfg_app.db.users.find_one({"_id": user_id}).get("auth_gen")
