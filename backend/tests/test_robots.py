"""What robots may read, and what the ones that don't ask get (robots.py)."""

import gzip

import pytest
import robots

CHROME = "Mozilla/5.0 (Linux; Android 16) AppleWebKit/537.36 Chrome/146.0 Mobile Safari/537.36"


@pytest.fixture
def pace(nfg_app, monkeypatch):
    found = nfg_app.reading_pace
    monkeypatch.setattr(found, "on", True)
    found.seen.clear()
    yield found
    found.seen.clear()


def _get(nfg_app, path, agent=CHROME, **headers):
    return nfg_app.app.test_client().get(path, headers={"User-Agent": agent, **headers})


def test_robots_txt_keeps_them_to_plain_addresses(client):
    text = client.get("/robots.txt").get_data(as_text=True)
    assert "Disallow: /*?\n" in text and "Allow: /static/\n" in text and "Allow: /share/\n" in text
    assert text.rstrip().endswith("/sitemap.xml")


def test_a_robot_gets_pages_but_not_every_choice(nfg_app):
    for agent in ("Mozilla/5.0 (compatible; GPTBot/1.2)", "Bytespider", "python-requests/2.32"):
        assert _get(nfg_app, "/recipes", agent).status_code == 200
        got = _get(nfg_app, "/workouts/mix?g=chest&g=back", agent)
        assert got.status_code == 403 and len(got.data) < 100
        assert "Set-Cookie" not in got.headers


def test_the_one_that_read_the_mixer_all_day(nfg_app):
    """54,924 requests in twelve hours on 2027-01-01, every one a page of 30 KB."""
    agent = "Mozilla/5.0 (compatible; ElevenlabsCrawler/1.0; +https://elevenlabs.io/docs/bots)"
    client = nfg_app.app.test_client()
    resp = client.get("/workouts/mix?g=chest&g=back", headers={"User-Agent": agent})
    assert resp.status_code == 403 and len(resp.data) < 50
    assert "Set-Cookie" not in resp.headers
    assert client.get("/workouts/mix", headers={"User-Agent": agent}).status_code == 200


def test_people_and_messengers_get_every_page(nfg_app):
    url = "/workouts/mix?g=chest&g=back"
    agents = (CHROME, "WhatsApp/2.24", "facebookexternalhit/1.1 Facebot Twitterbot/1.0")
    for agent in agents:
        assert _get(nfg_app, url, agent).status_code == 200, agent
    # our own pictures and the phone app have addresses with a "?" too
    assert _get(nfg_app, "/share/qiltsim.jpg?v=1", "Googlebot-Image/1.0").status_code == 200
    assert _get(nfg_app, "/api/v1/coach?x=1", "okhttp/4.12").status_code == 401


def test_scanners_get_one_line(nfg_app):
    for path in ("/wp-login.php", "/.env", "/.git/config", "/old/backup.sql", "/wp-admin/x"):
        got = _get(nfg_app, path)
        assert got.status_code == 404 and len(got.data) < 20, path
    assert robots.SCANS.search("/.well-known/apple-app-site-association") is None


def test_no_page_of_ours_looks_like_a_scan(nfg_app):
    with nfg_app.app.test_request_context():
        ours = [
            r.rule for r in nfg_app.app.url_map.iter_rules() if not r.rule.startswith("/static")
        ]
        ours += [f"/workouts/{d['slug']}" for d in nfg_app.db.workouts.find({}, {"slug": 1})]
    assert [rule for rule in ours if robots.SCANS.search(rule)] == []


def test_reading_without_a_cookie_has_an_end(nfg_app, pace, monkeypatch):
    monkeypatch.setattr(robots, "MOST", 5)
    codes = [_get(nfg_app, "/about").status_code for _ in range(7)]
    assert codes == [200] * 5 + [429] * 2
    assert _get(nfg_app, "/about").headers["Retry-After"] == "600"
    # someone else, and a person who keeps the cookie, read on
    assert _get(nfg_app, "/about", **{"CF-Connecting-IP": "203.0.113.9"}).status_code == 200
    person = nfg_app.app.test_client()
    person.set_cookie("nfg_vid", "abc")
    assert {person.get("/about").status_code for _ in range(20)} == {200}


def test_pace_starts_over(monkeypatch):
    now = [0.0]
    pace = robots.Pace(clock=lambda: now[0])
    assert [pace.count("a") for _ in range(3)] == [1, 2, 3]
    now[0] = robots.WINDOW + 1
    assert pace.count("a") == 1


def test_the_page_not_found_is_small(nfg_app):
    got = _get(nfg_app, "/nope", **{"Accept-Encoding": "gzip, br"})
    assert got.status_code == 404 and got.headers["Content-Encoding"] == "gzip"
    assert len(got.data) < 20_000 and b"Page not found" in gzip.decompress(got.data)
