"""Hearts on workouts, and Favorites: one list on Home, in My workouts and in the app."""

import re

import pytest
from tests.test_coach import _publish, content, nate, phone, synced  # noqa: F401

HUB = "power-and-size"


def _html(client, path):
    got = client.get(path)
    assert got.status_code == 200, path
    return got.get_data(as_text=True)


def _heart(client, kind, slug, on="1", status=204):
    got = client.post(f"/favorites/{kind}/{slug}/toggle", data={"on": on})
    assert got.status_code == status, (kind, slug)


def _day(client, hub=HUB):
    """A program's first day, as its page names it: (slug of the heart, address to share)."""
    page = _html(client, f"/programs/{hub}/week/1")
    slug = re.search(r'action="/favorites/day/([^"]+)/toggle"', page).group(1)
    return slug, re.search(r'data-share="https?://[^/]+(/programs/[^"]+)"', page).group(1)


@pytest.fixture
def hearts(nate, nfg_app):  # noqa: F811
    yield nfg_app.db
    for name in ("favorites", "program_favorites"):
        nfg_app.db[name].delete_many({})


def test_every_kind_is_in_the_list(hearts, nate, client):  # noqa: F811
    _publish(nate)
    day, _ = _day(client)
    for kind, slug in (
        ("recipe", "banana-protein-pancakes"),
        ("exercise", "goblet-squat"),
        ("program", "8-week-challenge"),
        ("day", day),
        ("coach", "iron-garden"),
        ("session", "push"),
    ):
        _heart(client, kind, slug)
    page = _html(client, "/train?tab=favorites")
    order = [page.index(f"<b>{t}</b>") for t in ("Full Push", "Iron Garden", "8 Week Challenge")]
    assert order == sorted(order)
    assert page.index("<b>Goblet Squat</b>") < page.index("<b>Banana Protein Pancakes</b>")
    assert "All <small>6</small>" in page and "Workouts <small>3</small>" in page
    assert page.count('class="nfg-go"') == 3  # the workouts start from here
    assert "Coach Nate · " in page and "Power and Size · " in page

    only = _html(client, "/train?tab=favorites&show=recipes")
    assert 'data-shelf="workouts" hidden' in only and 'data-shelf="recipes">' in only

    home = _html(client, "/")
    rail = home[home.index(">Favorites<") :]
    assert rail.index("<b>Full Push</b>") < rail.index("<b>Banana Protein Pancakes</b>")


def test_a_heart_goes_off_and_what_is_gone_is_left_out(hearts, nate, client):  # noqa: F811
    _publish(nate)
    _heart(client, "coach", "iron-garden")
    _heart(client, "session", "push")
    _heart(client, "session", "push")  # sent twice: one heart
    assert hearts.favorites.count_documents({"item_type": "session"}) == 1
    full = 'class="nfg-heart" type="submit" aria-pressed="true"'
    assert full in _html(client, "/workouts/mix?p=push")
    _heart(client, "session", "push", on="0")
    assert full not in _html(client, "/workouts/mix?p=push")
    nate.post("/coach/iron-garden/off")
    assert "Tap the heart" in _html(client, "/train?tab=favorites")
    for kind, slug in (
        *(("session", "nope"), ("coach", "nope"), ("program", "nope"), ("poem", "push")),
        *(("day", "nope"), ("day", f"{HUB}~beginner~gym~nope"), ("day", "mine-1~a~b~c")),
    ):
        _heart(client, kind, slug, status=404)


def test_without_javascript_it_goes_back_to_the_page(hearts, client):
    got = client.post("/favorites/session/pull/toggle", data={"next": "/workouts/mix?p=pull"})
    assert got.status_code == 302 and got.headers["Location"].endswith("/workouts/mix?p=pull")
    got = client.post("/favorites/session/pull/toggle", data={"next": "//evil.example"})
    assert got.headers["Location"].endswith("/train?tab=favorites")
    assert not hearts.favorites.count_documents({})


def test_a_session_opens_from_a_shared_link(hearts, client):
    page = _html(client, "/workouts/mix?p=push&level=beginner&env=home")
    path = re.search(r'data-share="https?://[^/]+(/session/[^"]+)"', page).group(1)
    assert path == "/session/push/beginner/home"
    client.get("/workouts/mix?p=push&level=advanced&env=gym")  # how this one trains
    shared = _html(client, path)
    first = re.search(r'<span class="nfg-ex-name">([^<]+)', page).group(1)
    assert first in shared and 'name="level" value="beginner"' in shared
    picture = re.search(r'og:image" content="[^"]*(/share/session/[^"]+)"', shared).group(1)
    assert client.get(picture).status_code == 200
    assert "level=advanced" not in path and client.get("/session/push/beginner").status_code == 404
    for wrong in ("/session/nope/beginner/home", "/session/push/expert/home", "/session/push/a/b"):
        assert client.get(wrong).status_code == 404
    # it changed nothing for whoever opened it
    assert 'name="level" value="advanced"' in _html(client, "/workouts/mix?p=push")


def test_a_program_day_starts_and_opens_without_a_week(hearts, client):
    slug, path = _day(client)
    hub, level, env, day = slug.split("~")
    assert path == f"/programs/{hub}/{level}/{env}/{day}"
    shared = _html(client, path)
    assert "Week 1" in shared
    picture = re.search(r'og:image" content="[^"]*(/share/day/[^"]+)"', shared).group(1)
    assert client.get(picture.replace("&amp;", "&")).status_code == 200
    assert client.get(f"/programs/{hub}/{level}/{env}/nope").status_code == 404

    start = {"from": "program", "hub": hub, "day": day, "level": level, "env": env}
    client.post("/train/start", data=start)
    doc = hearts.training_sessions.find_one({"status": "active"}, sort=[("_id", -1)])
    assert doc["source"]["week"] == 1 and doc["source"]["day"] == day
    client.post("/train/discard")
    # done in week 1: it's next week's
    client.post(
        f"/programs/{hub}/week/1/day-status",
        data={"level": level, "env": env, "day_key": day, "action": "done"},
    )
    assert client.get(path).status_code == 200


def test_guests_keep_them_when_they_sign_up(hearts, client):
    slug, _ = _day(client)
    _heart(client, "day", slug)
    _heart(client, "session", "push")
    form = {"username": "hearty", "email": "hearty@example.com"}
    client.post(
        "/account/register",
        data={**form, "password": "maple-wagon-9", "confirm_password": "maple-wagon-9"},
    )
    page = _html(client, "/train?tab=favorites")
    assert "Full Push" in page and "Power and Size · " in page
    assert "2 things with a heart" in _html(client, "/account")


def test_the_app_has_the_same_list(hearts, phone, client):  # noqa: F811
    slug, _ = _day(client)
    for path in ("sessions/push", f"days/{slug}", "exercises/goblet-squat"):
        assert phone(f"/saved/{path}", on=True).get_json() == {"on": True}
    got = phone("/saved").get_json()
    assert got["order"] == ["exercise:goblet-squat", f"day:{slug}", "session:push"]
    day, session = got["hearts"]
    assert session["title"] == "Full Push" and session["drawing"] == "push"
    assert session["start"]["from"] == "session" and session["train_key"].startswith("session:")
    assert day["start"]["hub"] == HUB and "week" not in day["start"]
    started = phone("/workout/start", **day["start"], preview=True).get_json()["workout"]
    assert started["items"]
    assert phone("/saved/sessions/nope", on=True).status_code == 404
    assert phone("/saved/sessions/push", on=False).get_json() == {"on": False}
    assert len(phone("/saved").get_json()["hearts"]) == 1


def test_what_you_built_is_in_one_place(hearts, nate):  # noqa: F811
    from tests.test_coach import _build

    assert ">Your Own<" not in _html(nate, "/programs").split("<main")[-1]  # nothing built yet
    wid = _build(nate, "Winter Push")
    page = _html(nate, "/programs")
    rail = page[page.index('class="nfg-own-tile"') :]
    assert "Winter Push" in rail.split(">Programs<")[0]
    own = _html(nate, "/train?tab=own")
    assert f'href="/train/workouts/{wid}"' in own and "3 exercises" in own
    assert 'aria-label="Start Winter Push"' in own
    assert _html(nate, "/train?tab=workouts").count("Winter Push")  # its old address
