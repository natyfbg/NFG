"""Exercise page viewer (9:16, photos then muscle map), clearing images and demo videos."""

import re
from pathlib import Path

import bodyglyphs
import content_sync as cs
import placeholders
import pytest

BASE = {
    "slug": "push-up",
    "name": "Push-Up",
    "status": "published",
    "level": "beginner",
    "category": "strength",
    "movement": "horizontal_push",
    "muscles": {"primary": ["chest"], "secondary": ["triceps"]},
    "equipment": [],
    "summary": "A push-up.",
    "steps": ["Lower.", "Press."],
    "cues": ["Straight line."],
}


@pytest.fixture
def db(nfg_app):
    return nfg_app.db


def _sync(db, *exercises):
    cs.apply_sync(db, cs.plan_sync(db, list(exercises)))


def _page(client, slug="push-up"):
    resp = client.get(f"/workouts/{slug}")
    assert resp.status_code == 200
    return resp.get_data(as_text=True)


def _slides(html):
    viewer = html.split('class="nfg-gallery"', 1)[1].split('class="nfg-help-btn"', 1)[0]
    found = re.findall(r'<img [^>]*?src="([^"]+)"|<figure class="nfg-(map)"', viewer)
    return [src.split("?")[0] or kind for src, kind in found]


# --------------------------------------------------------------------------
# images: [] clears photos back to the muscle map
# --------------------------------------------------------------------------


def test_empty_images_list_means_the_generated_placeholder():
    existing = {"images": ["/static/uploads/ez-bar-1.jpg", "/static/uploads/ez-bar-2.jpg"]}
    out = cs.image_fields({**BASE, "images": []}, existing)
    assert out["images"] == ["/static/img/exercises/push-up.svg"]


def test_listed_images_still_win():
    out = cs.image_fields({**BASE, "images": ["/static/img/x.jpg"]}, None)
    assert out["images"] == ["/static/img/x.jpg"]


def test_sync_clears_admin_photos_when_file_says_none(db):
    _sync(db, BASE)
    db.workouts.update_one({"slug": "push-up"}, {"$set": {"images": ["/static/uploads/a.jpg"]}})
    db.workouts.update_one({"slug": "push-up"}, {"$unset": {"updated_at": ""}})
    plan = cs.plan_sync(db, [{**BASE, "images": []}])
    assert [u["slug"] for u in plan["updates"]] == ["push-up"]
    cs.apply_sync(db, plan)
    assert db.workouts.find_one({"slug": "push-up"})["images"] == [
        "/static/img/exercises/push-up.svg"
    ]


def test_push_up_file_clears_the_stand_in_photos():
    exercises, _ = cs.load_exercises()
    push_up = next(e for e in exercises if e["slug"] == "push-up")
    assert push_up["images"] == []


# --------------------------------------------------------------------------
# The viewer
# --------------------------------------------------------------------------


def test_photos_come_first_and_the_muscle_map_last(client, db):
    _sync(db, BASE)
    db.workouts.update_one(
        {"slug": "push-up"},
        {
            "$set": {
                "images": [
                    "/static/uploads/a.jpg",
                    "/static/img/exercises/push-up.svg",
                    "/static/uploads/b.jpg",
                ]
            }
        },
    )
    html = _page(client)
    assert _slides(html) == ["/static/uploads/a.jpg", "/static/uploads/b.jpg", "map"]
    assert len(re.findall(r'class="nfg-gallery-step[ "]', html)) == 3
    assert "has-steps" in html


SKETCH, FLAT = "/static/img/body/s/big/push-up.webp", "/static/img/body/m/push-up.svg"


def test_without_photos_the_sketch_comes_first_then_it_moves(client, db):
    _sync(db, BASE)
    html = _page(client)
    # the flat one only shows when scripts are off, in the moving picture's place
    assert _slides(html) == [SKETCH, FLAT, "map"]
    assert "is-drawn has-steps" in html and 'data-gallery-go="1"' in html
    for name in ("The exercise", "Watch it move", "Muscles worked"):
        assert f'aria-label="{name}"' in html


def test_one_setting_goes_back_to_the_flat_pictures(client, db, monkeypatch):
    _sync(db, BASE)
    monkeypatch.setenv("EXERCISE_PICTURES", "flat")
    html = _page(client)
    assert _slides(html) == [FLAT, "map"]  # the moving picture, as before the sketches
    assert "is-sketch" not in html and "data-gallery-go=" not in html
    assert "Watch it move" not in html and 'aria-label="The exercise"' in html
    listed = client.get("/workouts/browse").get_data(as_text=True)
    assert "/body/m/push-up.svg" in listed and "/body/s/" not in listed
    monkeypatch.delenv("EXERCISE_PICTURES")
    listed = client.get("/workouts/browse").get_data(as_text=True)
    assert "/body/s/push-up.webp" in listed and "/body/m/" not in listed


def test_sketches_come_in_two_sizes_and_stay_light():
    """Written by tools/figures/sketch; a phone loads a screenful of the small ones at once."""
    folder = Path(__file__).parents[1] / "static/img/body"
    flat = {p.stem for p in (folder / "m").glob("*.svg")}
    for size, most in (("s", 60_000), ("s/big", 110_000)):
        files = list((folder / size).glob("*.webp"))
        assert {p.stem for p in files} == flat, size
        assert max(p.stat().st_size for p in files) < most, size


def test_single_image_has_no_steps(client, db):
    _sync(db, {**BASE, "slug": "not-drawn-yet", "name": "Not Drawn Yet"})
    html = _page(client, "not-drawn-yet")
    assert _slides(html) == ["map"]
    assert "nfg-gallery-step" not in html and "has-steps" not in html
    assert html.count('class="is-primary" d=') == 1  # the chest, on the front only
    assert html.count('class="is-secondary" d=') == 2  # the triceps, on both sides


def test_dead_placeholder_links_are_not_slides(client, db):
    _sync(db, BASE)
    db.workouts.update_one(
        {"slug": "push-up"}, {"$set": {"images": ["https://via.placeholder.com/300"]}}
    )
    assert _slides(_page(client)) == [SKETCH, FLAT, "map"]


def test_exercise_without_muscles_gets_the_generic_image(client, db):
    _sync(db, {**BASE, "slug": "no-map-here", "name": "No Map Here"})
    db.workouts.update_one({"slug": "no-map-here"}, {"$set": {"images": [], "muscles": {}}})
    assert _slides(_page(client, "no-map-here")) == ["/static/img/exercise-placeholder.svg"]


def test_small_pictures_are_photos_or_drawings_that_exist(nfg_app, client):
    """Every exercise has its muscles as a file; run `python bodyglyphs.py` after adding
    one. A bigger card shows the movement instead when it's drawn (tools/figures)."""
    import app as nfg

    with nfg_app.app.test_request_context():
        for ex in cs.load_exercises()[0]:
            doc = cs.build_doc(ex)
            for move in (False, True):
                t = nfg.exercise_thumb(doc, move)
                assert t["color"] and "/img/body/" in t["src"], ex["slug"]
                drawn = move and bool(nfg._drawing_version(f"img/body/s/{ex['slug']}.webp"))
                assert ("/body/s/" in t["src"]) == drawn == bool(t.get("sketch"))
        photo = nfg.exercise_thumb({**doc, "images": ["/static/uploads/a.jpg"]})
        assert photo == {"src": "/static/uploads/a.jpg", "color": ""}
        assert "placeholder" in nfg.exercise_thumb({"muscles": {"primary": ["nope"]}})["src"]


def test_movement_drawings_belong_to_an_exercise_and_wear_its_colour():
    exercises = {ex["slug"]: cs.build_doc(ex) for ex in cs.load_exercises()[0]}
    drawings = list((bodyglyphs.OUT / "m").glob("*.svg"))
    assert drawings
    for file in drawings:
        color = bodyglyphs.exercise_args(exercises[file.stem])[2]
        assert f'fill="{color}" d=' in file.read_text(encoding="utf-8"), file.stem


def test_question_mark_is_the_only_how_to_button(client, db):
    _sync(db, BASE)
    html = _page(client)
    assert "nfg-help-btn" in html and 'id="howToSheet"' in html
    assert "nfg-howto-btn" not in html


def test_title_comes_before_the_viewer(client, db):
    _sync(db, BASE)
    html = _page(client)
    assert html.index('class="nfg-ex-title"') < html.index('class="nfg-gallery"')


# --------------------------------------------------------------------------
# Demo videos
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "url",
    [
        "https://www.youtube.com/watch?v=IODxDxX7oi4",
        "https://youtube.com/watch?pp=abc&v=IODxDxX7oi4",
        "https://m.youtube.com/watch?v=IODxDxX7oi4&t=10s",
        "https://youtu.be/IODxDxX7oi4",
        "https://www.youtube.com/shorts/IODxDxX7oi4",
        "https://www.youtube.com/embed/IODxDxX7oi4",
    ],
)
def test_youtube_id_from_any_link_shape(nfg_app, url):
    assert nfg_app._youtube_id_from_url(url) == "IODxDxX7oi4"


@pytest.mark.parametrize(
    "url",
    ["", "https://www.youtube.com/@channel", "https://vimeo.com/123", "https://youtu.be/short"],
)
def test_youtube_id_rejects_other_links(nfg_app, url):
    assert nfg_app._youtube_id_from_url(url) == ""


def test_youtube_link_feeds_watch_button_and_video_tab(client, db):
    _sync(db, {**BASE, "videos": {"youtube": "https://www.youtube.com/watch?v=IODxDxX7oi4"}})
    html = _page(client)
    assert "Watch on " in html and 'href="https://www.youtube.com/watch?v=IODxDxX7oi4"' in html
    assert 'id="tab-video"' in html
    assert "youtube-nocookie.com/embed/IODxDxX7oi4" in html


def test_stored_youtube_id_wins(nfg_app):
    w = {"youtube_id": "AAAAAAAAAAA", "videos": {"youtube": "https://youtu.be/IODxDxX7oi4"}}
    assert nfg_app._youtube_id(w) == "AAAAAAAAAAA"


def test_every_published_exercise_has_a_youtube_demo():
    exercises, _ = cs.load_exercises()
    missing = [
        e["slug"]
        for e in exercises
        if e["status"] == "published" and not (e.get("videos") or {}).get("youtube")
    ]
    assert missing == []


def test_check_videos_reports_broken_and_unembeddable(capsys):
    import urllib.error

    def lookup(url):
        if url.endswith("gone"):
            raise urllib.error.HTTPError(url, 404, "Not Found", None, None)
        if url.endswith("noembed"):
            raise urllib.error.HTTPError(url, 401, "Unauthorized", None, None)
        return {"author_name": "NASM", "title": "How to do a Push-Up"}

    exercises = [
        {"slug": "a", "videos": {"youtube": "https://youtu.be/ok"}},
        {"slug": "b", "videos": {"youtube": "https://youtu.be/gone"}},
        {"slug": "c", "videos": {"youtube": "https://youtu.be/noembed"}},
        {"slug": "d"},
    ]
    assert cs.check_videos(exercises, lookup=lookup) == (1, 1)
    out = capsys.readouterr().out
    assert "NASM | How to do a Push-Up" in out and "FAIL" in out and "embedding is off" in out


# --------------------------------------------------------------------------
# Placeholder art: 9:16 with a 4:5 safe zone
# --------------------------------------------------------------------------


def test_placeholder_is_9_16_and_says_muscles_worked():
    svg = placeholders.render_exercise_svg(BASE)
    assert 'viewBox="0 0 1080 1920"' in svg
    assert "Muscles worked" in svg and "Demo coming soon" not in svg


def test_placeholder_content_sits_in_the_card_crop():
    # Cards crop the centre 4:5 (1080 x 1350) of the 9:16 image.
    assert placeholders.SAFE_BOTTOM - placeholders.SAFE_TOP == 1350
    assert placeholders.MAP_TOP > placeholders.SAFE_TOP
    assert placeholders.MAP_TOP + placeholders.MAP_HEIGHT < placeholders.SAFE_BOTTOM - 100
