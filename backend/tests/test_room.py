"""How full the database is (room.py): the page, and one email before it's full."""

import pytest
import room
from pymongo.errors import OperationFailure
from werkzeug.security import generate_password_hash

MB = 1024 * 1024


class Database:
    """The real test database, with answers to the size questions mongomock doesn't know."""

    def __init__(self, db, mb, small_plan=True):
        self.db, self.bytes, self.small_plan = db, int(mb * MB), small_plan

    def __getattr__(self, name):
        return getattr(self.db, name)

    def command(self, what, name=None):
        if what == "atlasSize" and self.small_plan:
            return {"atlasSize": self.bytes, "ok": 1}
        if what == "dbStats":
            return {"dataSize": self.bytes - MB, "indexSize": MB}
        if what == "collStats":
            size = {"food_log": 3 * MB, "secret": None}.get(name, MB)
            return {"size": size, "totalIndexSize": 1000, "count": 1234}
        raise OperationFailure("no such command")

    def list_collection_names(self):
        return ["users", "food_log", "secret"]


@pytest.fixture
def full(nfg_app):
    yield lambda mb, **k: Database(nfg_app.db, mb, **k)
    nfg_app.db.notices.delete_many({})


def test_one_email_for_each_mark(full):
    sent = []

    def send(subject, text):
        sent.append((subject, text))
        return True

    assert not room.warn(full(200), send)
    assert room.warn(full(320), send) and not room.warn(full(330), send)
    assert room.warn(full(420), send) and not room.warn(full(420), send)
    assert room.warn(full(500), send)
    assert [s for s, _ in sent] == [
        "The database is 62% full",
        "The database is 82% full",
        "The database is 98% full",
    ]
    assert "320 of 512 MB" in sent[0][1] and "DB_LIMIT_MB" in sent[0][1]


def test_a_bigger_plan_starts_over(full, monkeypatch):
    assert room.warn(full(320), lambda *a: True)
    monkeypatch.setattr(room, "LIMIT_MB", 5120)
    assert not room.warn(full(520), lambda *a: True)
    assert room.warn(full(3200), lambda *a: True)


def test_an_email_that_failed_is_tried_again(full):
    def broken(*a):
        raise RuntimeError

    with pytest.raises(RuntimeError):
        room.warn(full(320), broken)
    assert not room.warn(full(320), lambda *a: False)  # no address to send it to
    assert room.warn(full(320), lambda *a: True)


def test_other_plans_and_no_answer(full, nfg_app):
    assert room.used(full(100, small_plan=False)) == 100 * MB

    class Silent:
        def command(self, *a):
            raise OperationFailure("no")

    assert room.used(Silent()) is None and not room.warn(Silent(), lambda *a: True)


def test_what_takes_the_space(full):
    rows = room.biggest(full(100))  # one that can't be asked is left out
    assert [r["name"] for r in rows] == ["Food log", "Accounts"] and rows[0]["count"] == 1234


def test_the_page(client, nfg_app, monkeypatch):
    assert client.get("/admin/database").status_code in (302, 401, 403)
    monkeypatch.setattr(nfg_app, "ADMIN_PASSWORD_HASH", generate_password_hash("pw"))
    client.post("/login", data={"username": "admin", "password": "pw"})
    monkeypatch.setattr(room, "used", lambda db: 128 * MB)
    monkeypatch.setattr(
        room, "biggest", lambda db: [{"name": "Workouts", "size": 40 * MB, "count": 12345}]
    )
    page = client.get("/admin/database").get_data(as_text=True)
    assert "<b>128 MB</b> of 512 MB used, <b>25%</b>" in page
    assert "about 250 more people" in page and "12,345" in page and "40 MB" in page
    monkeypatch.setattr(room, "used", lambda db: None)
    page = client.get("/admin/database").get_data(as_text=True)
    assert "didn't say how full it is" in page and "12,345" not in page


def test_the_email_goes_where_the_error_alerts_go(nfg_app, monkeypatch):
    sent = []
    monkeypatch.setattr(nfg_app, "ALERT_EMAIL", "")
    assert not nfg_app._email_admin("Full", "text")
    monkeypatch.setattr(nfg_app, "ALERT_EMAIL", "alerts@example.com")
    monkeypatch.setattr(nfg_app.mailer, "configured", lambda: True)
    monkeypatch.setattr(nfg_app.mailer, "send", lambda *a: sent.append(a))
    assert nfg_app._email_admin("Full", "text")
    assert sent[0][0] == "alerts@example.com" and sent[0][1].endswith("Full")
