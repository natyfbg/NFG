"""Starting, and staying up, while the database can't be reached (startup.py, /healthz)."""

import os
import subprocess
import sys

import pytest
import startup
from pymongo.errors import ServerSelectionTimeoutError

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture
def away(nfg_app, monkeypatch):
    class Client:
        class admin:
            @staticmethod
            def command(*_args, **_kwargs):
                raise ServerSelectionTimeoutError("nobody there")

    monkeypatch.setattr(nfg_app, "client", Client)


def test_the_app_starts_without_a_database():
    """One unguarded index in coach.py ended the whole server (2027-01-01)."""
    code = (
        "import time; t = time.time(); import app, startup\n"
        "c = app.app.test_client()\n"
        "assert c.get('/health').status_code == 200\n"
        "assert c.get('/healthz').status_code == 503\n"
        "assert c.get('/about').status_code == 200\n"
        "r = c.get('/recipes'); assert r.status_code == 503, r.status\n"
        "assert 'Back in a minute' in r.get_data(as_text=True)\n"
        "assert r.headers['Retry-After'] == '30'\n"
        "r = c.get('/api/v1/me', headers={'Authorization': 'Bearer x'}); assert r.status_code == 503, r.status\n"
        "assert r.get_json()['error']['code'] == 'away'\n"
        "assert len(startup._waiting) >= 9, startup._waiting\n"
        "print('fine')\n"
    )
    env = {**os.environ, "MONGO_URI": "mongodb://127.0.0.1:1/NFG", "SECRET_KEY": "x"}
    env.pop("ALERT_EMAIL", None)
    out = subprocess.run(
        [sys.executable, "-c", code], cwd=HERE, env=env, capture_output=True, text=True, timeout=90
    )
    assert out.stdout.strip().endswith("fine"), out.stderr[-2000:]


def test_what_a_start_left_runs_when_the_database_is_back(client, monkeypatch):
    done = []
    monkeypatch.setattr(startup, "database_up", False)
    startup.run("one", lambda: done.append(1))
    startup.run("bad", lambda: 1 / 0)
    startup.run("two", lambda: done.append(2))
    assert done == []
    assert client.get("/healthz").status_code == 200
    assert done == [1, 2] and startup.database_up and startup.catch_up() == 0
    startup.run("three", lambda: done.append(3))
    assert done == [1, 2, 3]


def test_render_keeps_us_running_through_an_outage(client, away, monkeypatch):
    reply = client.get("/healthz")
    assert reply.status_code == 200 and reply.get_json() == {"status": "degraded", "mongo": "down"}
    monkeypatch.setattr(startup, "database_up", False)  # an update that never reached it
    assert client.get("/healthz").status_code == 503


def test_an_outage_sends_one_email(nfg_app, monkeypatch):
    sent = []
    monkeypatch.setattr(nfg_app, "ALERT_EMAIL", "a@example.com")
    monkeypatch.setattr(nfg_app.mailer, "configured", lambda: True)
    monkeypatch.setattr(nfg_app.mailer, "send", lambda *a, **k: sent.append(a))
    monkeypatch.setitem(nfg_app.app.config, "ALERTS_INLINE", True)
    for path in ("/", "/recipes", "/train"):
        with nfg_app.app.test_request_context(path):
            reply = nfg_app.database_away(ServerSelectionTimeoutError("x"))
            assert reply.status_code == 503
    assert len(sent) == 1


def test_the_server_outlasts_renders_quiet_connections():
    """gunicorn's own 2 seconds cut off one request in six from a proxy that reuses them."""
    start = open(os.path.join(HERE, "starter.sh")).read().split("fi\n", 1)[1]
    assert "--keep-alive 120" in start and "--max-requests-jitter" in start
