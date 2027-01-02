"""The picture under a shared link (share_cards.py) and the Share buttons."""

import io
import re

import pytest
import share_cards
from PIL import Image
from tests.test_coach import _publish, content, nate, synced  # noqa: F401


def _page(client, path):
    got = client.get(path)
    assert got.status_code == 200, path
    return got.get_data(as_text=True)


def _image(html):
    return re.search(r'og:image" content="([^"]+)"', html).group(1)


def _open(client, url):
    got = client.get(url[url.index("/share/") :])
    assert got.status_code == 200, url
    assert got.headers["Cache-Control"] == "public, max-age=604800"
    assert "Set-Cookie" not in got.headers  # Cloudflare keeps no reply with a cookie
    picture = Image.open(io.BytesIO(got.data))
    assert (picture.format, picture.size) == ("JPEG", (1200, 630))
    assert len(got.data) < 300_000  # some messengers skip heavier ones
    return picture


def test_every_page_has_a_picture(client):
    html = _page(client, "/")
    assert _image(html).startswith("http")
    assert 'name="twitter:card" content="summary_large_image"' in html
    _open(client, _image(html))
    assert _image(_page(client, "/recipes")) == _image(html)


def test_an_exercise_a_program_and_a_recipe_have_their_own(synced, client):  # noqa: F811
    for kind, path in (
        ("exercise", "/workouts/goblet-squat"),
        ("program", "/programs/8-week-challenge"),
        ("recipe", "/recipes/banana-protein-pancakes"),
    ):
        html = _page(client, path)
        assert f"/share/{kind}/{path.rsplit('/', 1)[1]}.jpg?v=" in _image(html)
        _open(client, _image(html))
        assert re.search(rf'<button class="nfg-share-btn"[^>]*data-share="http[^"]+{path}"', html)


def test_the_coachs_workout_and_a_new_name(nate, client):  # noqa: F811
    _publish(nate)
    before = _image(_page(client, "/coach/iron-garden"))
    assert "/share/workout/iron-garden.jpg" in before
    _open(client, before)
    card = {"title": "Iron Garden", "color": "#f3c0bd"}
    renamed = share_cards.fingerprint({**card, "title": "Red Kettle"})
    assert renamed != share_cards.fingerprint(card) == share_cards.fingerprint(dict(card))


def test_nothing_for_what_is_not_public(synced, client):  # noqa: F811
    for path in ("exercise/nope", "workout/nope", "program/nope", "recipe/nope", "x/y"):
        assert client.get(f"/share/{path}.jpg").status_code == 404, path
    assert client.get("/share/program/mine-abc.jpg").status_code == 404
    assert client.get("/share/exercise/goblet-squat.jpg").status_code == 200
    drafts, one = synced.db.workouts, {"slug": "goblet-squat"}
    drafts.update_one(one, {"$set": {"publish_status": "draft"}})
    try:
        assert client.get("/share/exercise/goblet-squat.jpg").status_code == 404
    finally:
        drafts.update_one(one, {"$set": {"publish_status": "published"}})


def test_share_qiltsim_is_in_the_menu(client):
    html = _page(client, "/workouts")
    assert re.search(r'data-share="http[^"]+/"><span.*?</span> Share ', html, re.S)


@pytest.mark.parametrize(
    "card",
    [
        {"title": ""},
        {"title": "💪 💪"},
        {"title": "Supercalifragilisticexpialidocious " * 4, "pills": ["A" * 90, "B"]},
        {"title": "Żółty Łoś", "picture": "../../app"},
        {"title": "Two a day", "week": [{"name": "Upper body", "color": "#6b45b0"}] * 7},
        {"title": "Water", "macros": {"kcal": 0, "protein": 0, "carbs": 0, "fat": 0}},
    ],
)
def test_odd_cards_still_make_a_picture(card):
    assert Image.open(io.BytesIO(share_cards.draw(card))).size == (1200, 630)


def test_names_stay_in_their_room():
    for name in ("Push-Up", "Alternating Seated Dumbbell Shoulder Press", "One-Arm Dumbbell Row"):
        size, lines = share_cards._lines(name, 560)
        assert len(lines) <= 3 and " ".join(lines) == name
        assert all(share_cards._font(True, size).getlength(line) <= 560 for line in lines)
    assert share_cards._plain("Żółty  Łoś 💪") == "Zólty Los"
