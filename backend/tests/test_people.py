"""Admin → People (people.py): totals about who trains, without anyone's name."""

import datetime as dt

import people
import pytest
from bson.objectid import ObjectId
from werkzeug.security import generate_password_hash

NOW = dt.datetime(2027, 1, 20, 12)  # a Wednesday


def days_ago(n):
    return NOW - dt.timedelta(days=n)


@pytest.fixture
def db(nfg_app):
    names = ("users", "training_sessions", "program_day_progress")
    for name in names:
        nfg_app.db[name].delete_many({})
    yield nfg_app.db
    for name in names:
        nfg_app.db[name].delete_many({})


def trained(db, who, *ago, kind="session", label="Push", **source):
    for n in ago:
        db.training_sessions.insert_one(
            {
                "viewer_id": who,
                "status": "done",
                "finished_at": days_ago(n),
                "source": {"kind": kind, "label": label, **source},
            }
        )


def test_who_still_trains(db):
    trained(db, "a", 40, 30, 5)  # 35 days later
    trained(db, "b", 40, 32)  # eight days later
    trained(db, "c", 16)  # once, and had two weeks
    trained(db, "d", 3)  # too new to say
    db.program_day_progress.insert_one({"viewer_id": "c", "completed_at": days_ago(1)})
    trained(db, "me", 90, 1)
    seen = people.first_and_last(db, {"me"})
    assert set(seen) == {"a", "b", "c", "d"}
    assert people.stayed(seen, NOW) == [
        {"weeks": 1, "of": 3, "still": 3},
        {"weeks": 2, "of": 2, "still": 1},
        {"weeks": 4, "of": 2, "still": 1},
    ]


def test_week_by_week(db):
    me = ObjectId()
    for _id, n in ((ObjectId(), 0), (ObjectId(), 9), (ObjectId(), 300), (me, 1)):
        db.users.insert_one({"_id": _id, "created_at": days_ago(n)})
    trained(db, "a", 0, 1, 10)
    trained(db, "b", 1)
    trained(db, f"user:{me}", 1)
    db.program_day_progress.insert_one({"viewer_id": "c", "completed_at": days_ago(1)})
    db.training_sessions.insert_one({"viewer_id": "z", "status": "active", "started_at": NOW})
    weeks = people.by_week(db, {f"user:{me}"}, NOW)
    assert len(weeks) == people.WEEKS and weeks[0]["from"] == dt.datetime(2027, 1, 18)
    assert weeks[0] == {"from": weeks[0]["from"], "joined": 1, "workouts": 3, "people": 3}
    assert weeks[1] == {"from": dt.datetime(2027, 1, 11), "joined": 1, "workouts": 0, "people": 0}
    assert weeks[2]["workouts"] == 1
    assert people.with_something(weeks) == weeks[:3]
    assert len(people.with_something([dict(weeks[1], joined=0)] * 4)) == 1


def test_what_they_use(db):
    trained(db, "a", 1, 2)
    trained(db, "b", 1, kind="program", label="Home Fat Loss", hub="home-fat-loss")
    trained(db, "a", 1, kind="program", label="Sam's comeback", hub="sams-comeback")
    trained(db, "a", 200, kind="mix", label="Muscle Mixer")
    used = people.used(db, set(), NOW, {"home-fat-loss": "Home Fat Loss", "iron": "Iron Garden"})
    rows = {r["name"]: (r["people"], r["workouts"]) for r in used["top"]}
    assert rows == {"Push": (1, 2), "Home Fat Loss": (1, 1), people.OWN: (1, 1)}
    assert used["never"] == ["Iron Garden"]


@pytest.fixture
def admin_client(client, nfg_app, monkeypatch):
    monkeypatch.setattr(nfg_app, "ADMIN_PASSWORD_HASH", generate_password_hash("pw"))
    client.post("/login", data={"username": "admin", "password": "pw"})
    return client


def test_the_page(admin_client, db):
    assert "/admin/people" in admin_client.get("/admin").get_data(as_text=True)
    page = admin_client.get("/admin/people")
    html = page.get_data(as_text=True)
    assert page.status_code == 200 and "0 people" in html and "Too early to say" in html
    db.users.insert_one(
        {
            "username": "secretsam",
            "username_lower": "secretsam",
            "email_lower": "sam@example.com",
            "created_at": dt.datetime.utcnow(),
        }
    )
    sam = db.users.find_one({"username": "secretsam"})["_id"]
    db.training_sessions.insert_one(
        {
            "viewer_id": f"user:{sam}",
            "status": "done",
            "finished_at": dt.datetime.utcnow(),
            "source": {"kind": "session", "label": "Push"},
        }
    )
    html = admin_client.get("/admin/people").get_data(as_text=True)
    assert "<b>1 person</b> trained in the last 7 days" in html
    assert "secretsam" not in html and "sam@example.com" not in html


def test_only_for_the_admin(client):
    assert client.get("/admin/people").status_code in (302, 401, 403)
