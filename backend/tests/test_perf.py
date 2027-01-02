"""Speed: database timing per request, Server-Timing, Admin → Speed, and the tap-speed
pieces in the page (prefetch rules, loading bar, service-worker navigation preload)."""

import json
import re
from types import SimpleNamespace

import pytest
from werkzeug.security import generate_password_hash


@pytest.fixture
def perf_mod(nfg_app):
    import perf

    perf._ring.clear()
    yield perf
    perf._ring.clear()


def test_listener_adds_up_database_calls_per_request(nfg_app, perf_mod):
    with nfg_app.app.test_request_context("/"):
        perf_mod.DB_TIMER.started(SimpleNamespace(duration_micros=0))
        perf_mod.DB_TIMER.succeeded(SimpleNamespace(duration_micros=1500))
        perf_mod.DB_TIMER.failed(SimpleNamespace(duration_micros=500))
        assert perf_mod.db_stats() == (2.0, 2)
    # Outside a request (start-up, background threads) calls are ignored, not an error.
    perf_mod.DB_TIMER.succeeded(SimpleNamespace(duration_micros=1000))


def test_every_page_says_where_its_time_went(client, perf_mod):
    resp = client.get("/")
    assert resp.status_code == 200
    timing = resp.headers.get("Server-Timing", "")
    assert re.fullmatch(r'db;dur=[\d.]+;desc="\d+ quer(y|ies)", app;dur=[\d.]+', timing), timing
    rows = list(perf_mod._ring)
    assert rows and rows[-1][1:4] == ("GET", "/", 200)


def test_static_files_and_health_checks_are_not_sampled(client, perf_mod):
    client.get("/healthz")
    client.get("/sw.js")
    assert not any(r[2] in ("/healthz", "/sw.js") for r in perf_mod._ring)


def test_summary_groups_routes_slowest_first(perf_mod):
    now = 1_700_000_000.0
    rows = [
        (now, "GET", "/", 200, 100.0, 60.0, 5),
        (now, "GET", "/", 200, 300.0, 200.0, 7),
        (now, "GET", "/programs/<slug>", 200, 900.0, 700.0, 11),
        (now, "GET", "/programs/<slug>", 500, 1100.0, 900.0, 11),
    ]
    s = perf_mod.summary(rows)
    assert [r["route"] for r in s["routes"]] == ["GET /programs/<slug>", "GET /"]
    prog, home = s["routes"]
    assert prog["count"] == 2 and prog["median"] == 1000.0 and prog["slowest"] == 1100.0
    assert prog["db_median"] == 800.0 and prog["queries"] == 11 and prog["errors"] == 1
    assert home["median"] == 200.0 and home["errors"] == 0
    assert s["count"] == 4 and s["median"] == 600.0
    assert s["db_share"] == pytest.approx(1860 / 2400)
    empty = perf_mod.summary([])
    assert empty["count"] == 0 and empty["db_share"] is None and empty["minutes"] is None


def test_admin_speed_is_admin_only(client):
    assert client.get("/admin/speed").status_code in (302, 401)


def test_admin_speed_page(client, nfg_app, monkeypatch, perf_mod):
    monkeypatch.setattr(nfg_app, "ADMIN_PASSWORD_HASH", generate_password_hash("pw"))
    client.post("/login", data={"username": "admin", "password": "pw"})
    html = client.get("/admin/speed").get_data(as_text=True)
    assert "No pages timed yet" not in html  # the sign-in itself was timed
    client.get("/")
    client.get("/workouts")
    html = client.get("/admin/speed").get_data(as_text=True)
    assert "Speed" in html and "<code>GET /</code>" in html and "<code>GET /workouts</code>" in html
    assert "spent waiting on the database" in html
    assert 'href="/admin/speed"' in client.get("/admin").get_data(as_text=True)


def _rules(html):
    blocks = re.findall(r'<script type="speculationrules">(.*?)</script>', html, re.S)
    return [json.loads(b) for b in blocks]


def test_links_are_fetched_ahead_but_never_settings_or_private_pages(client):
    html = client.get("/workouts").get_data(as_text=True)
    rules = _rules(html)
    doc = [r for block in rules for r in block["prefetch"] if "where" in r]
    assert len(doc) == 1 and doc[0]["eagerness"] == "moderate"
    text = json.dumps(doc[0])
    for kept_out in ("/admin*", "/account*", "/login*", "/logout*", "a[href*='?']", "[download]"):
        assert kept_out in text
    # The neighbouring tabs are still fetched right away on the tab pages.
    assert any(r.get("source") == "list" for block in rules for r in block["prefetch"])


def test_workout_logger_page_fetches_nothing_ahead(client):
    client.post("/train/start", data={"from": "empty"})
    resp = client.get("/train/session")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "Add the exercises you" in html  # really the logger
    assert not [r for block in _rules(html) for r in block["prefetch"] if "where" in r]


def test_loading_bar_script_is_on_every_page(client):
    assert "/static/js/site.js?v=" in client.get("/").get_data(as_text=True)
    script = client.get("/static/js/site.js").get_data(as_text=True)
    assert "window.nfgProgress" in script and "nfg-loadbar" in script
    assert "touchstart" in script  # press states on iPhone
    # Its own class: .nfg-progress is the programs / workout progress bar.
    with open("static/css/app.css", encoding="utf-8") as f:
        css = f.read()
    top_level = re.findall(r"^\.(nfg-loadbar|nfg-progress)\{", css, re.M)
    assert sorted(top_level) == ["nfg-loadbar", "nfg-progress"]
    assert "position: fixed" not in css.split("\n.nfg-progress{", 1)[1].split("}", 1)[0]


def test_service_worker_uses_navigation_preload(client):
    body = client.get("/sw.js").get_data(as_text=True)
    assert "navigationPreload.enable()" in body and "event.preloadResponse" in body
