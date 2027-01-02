"""The phone app says when it breaks (crashes.py): one email, and nothing about who."""

import crashes
import pytest

BROKE = {
    "error": "TypeError: Cannot read property 'sets' of undefined",
    "where": "at Exercise (index.ios.bundle:1:51234)\nat Session (index.ios.bundle:1:61234)",
    "screen": "session/[key]",
    "version": "0.4.0 · 1a2b3c4d",
    "system": "iOS 27.0",
}


@pytest.fixture
def emails(nfg_app, monkeypatch):
    sent = []
    monkeypatch.setattr(nfg_app, "ALERT_EMAIL", "alerts@example.com")
    monkeypatch.setattr(nfg_app.mailer, "configured", lambda: True)
    monkeypatch.setattr(
        nfg_app.mailer,
        "send",
        lambda to, subject, text, html=None: sent.append((to, subject, text)),
    )
    nfg_app.app.config.update(ALERTS_INLINE=True)
    nfg_app.db.error_alerts.delete_many({})
    yield sent
    nfg_app.app.config.pop("ALERTS_INLINE", None)
    nfg_app.db.error_alerts.delete_many({})


def test_a_screen_that_breaks_is_one_email(client, emails):
    for _ in range(3):  # no sign-in: it can break on the first screen
        assert client.post("/api/v1/crash", json=BROKE).status_code == 202
    assert len(emails) == 1
    to, subject, text = emails[0]
    assert to == "alerts@example.com"
    assert "The app broke: TypeError" in subject
    for words in (
        "session/[key]",
        "0.4.0 · 1a2b3c4d",
        "iOS 27.0",
        "at Exercise",
        "stopped working",
    ):
        assert words in text


def test_the_same_thing_elsewhere_in_the_code_is_still_the_same(client, emails):
    client.post("/api/v1/crash", json=BROKE)
    client.post(
        "/api/v1/crash",
        json={**BROKE, "where": BROKE["where"].replace("51234", "777"), "version": "0.5.0"},
    )
    assert len(emails) == 1
    client.post("/api/v1/crash", json={**BROKE, "error": "RangeError: too deep"})
    assert len(emails) == 2


def test_nothing_about_who(client, emails, nfg_app):
    client.post(
        "/api/v1/crash",
        json={
            **BROKE,
            "error": "No answer for sam@example.com at https://qiltsim.com/reset?token=abc123 "
            "with 0123456789abcdef01234567",
            "closed": True,
            "username": "sam",
        },
    )
    text = emails[0][1] + emails[0][2]
    for private in ("sam", "abc123", "0123456789abcdef", "127.0.0.1"):
        assert private not in text
    assert "closed by itself" in text
    kept = nfg_app.db.error_alerts.find_one({"day": {"$regex": "^app "}})
    assert set(kept) == {"_id", "signature", "day", "times", "at"}


def test_ten_a_day_and_the_sites_own_stay_free(client, emails, nfg_app):
    words = "abcdefghijklmno"
    for letter in words:
        client.post("/api/v1/crash", json={**BROKE, "error": f"Error {letter}"})
    assert len(emails) == crashes.EMAILS_PER_DAY
    assert nfg_app.db.error_alerts.count_documents({}) == crashes.EMAILS_PER_DAY
    import datetime

    assert nfg_app._alert_allowed("KeyError GET /about", datetime.datetime.utcnow())


def test_the_next_day_says_how_often(client, emails, nfg_app):
    import datetime

    client.post("/api/v1/crash", json=BROKE)
    client.post("/api/v1/crash", json=BROKE)
    yesterday = datetime.datetime.utcnow() - datetime.timedelta(days=1)
    nfg_app.db.error_alerts.update_many({}, {"$set": {"day": f"app {yesterday:%Y-%m-%d}"}})
    client.post("/api/v1/crash", json=BROKE)
    assert "Yesterday it happened 2 times." in emails[1][2]


def test_empty_or_huge(client, emails):
    assert client.post("/api/v1/crash", json={}).status_code == 400
    assert client.post("/api/v1/crash", data="x").status_code == 400
    sent = client.post("/api/v1/crash", json={"error": "é\x00\n" * 9000, "where": "line\n" * 9000})
    assert sent.status_code == 202
    assert len(emails[0][2]) < 2500 and "\x00" not in emails[0][2]


def test_no_address_no_email(client, emails, nfg_app, monkeypatch):
    monkeypatch.setattr(nfg_app, "ALERT_EMAIL", "")
    assert client.post("/api/v1/crash", json=BROKE).status_code == 202
    assert emails == []
