"""How to do it: the moving picture and the step cards."""

import json
import os

import content_sync as cs
import howto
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
    "setup": ["Hands under shoulders, body straight."],
    "steps": ["Brace your core.", "Lower your chest to the floor.", "Press back up."],
    "cues": ["Straight line from head to heels.", "Elbows at about 45 degrees."],
    "mistakes": ["Letting the hips sag."],
}


@pytest.fixture
def db(nfg_app):
    return nfg_app.db


def _sync(db, *exercises):
    cs.apply_sync(db, cs.plan_sync(db, list(exercises)))


# --------------------------------------------------------------------------
# The moving pictures (tools/figures/move.py)
# --------------------------------------------------------------------------


def test_every_exercise_moves_but_the_ones_that_are_held():
    """After adding an exercise: `python draw.py <slug>`, then `python move.py <slug>`."""
    exercises = {ex["slug"] for ex in cs.load_exercises()[0]}
    still = {slug for slug in exercises if not howto.moving(slug)}
    assert {"plank", "dead-hang", "wall-sit", "pigeon-pose"} <= still and len(still) < 35
    files = {name[: -len(".json")] for name in os.listdir(howto.MOVING)}
    assert files == exercises - still
    assert howto.moving("../../app") == "" and howto.moving("no-such-thing") == ""


def test_moving_pictures_hold_together():
    """What the players rely on: every shape has the same number of points at every moment,
    and the order only names shapes that are there."""
    for name in sorted(os.listdir(howto.MOVING)):
        pic = json.loads(howto.moving(name[: -len(".json")]))
        moments, shapes = len(pic["order"]), len(pic["points"])
        assert moments == (8 if pic["round"] else 6) and len(pic["paint"]) == shapes, name
        assert 0 <= pic["still"] < moments and pic["order"][0], name
        for points in pic["points"]:
            assert len(points) == moments, name
            assert {len(p) for p in points if p} == {len(points[0])}, name
            assert len(points[0]) == 3 or len(points[0]) >= 14, name
        used = {n if n >= 0 else -1 - n for order in pic["order"] if order for n in order}
        assert used == set(range(shapes)), name
        painted = {pic["paints"][p][0] for p in pic["paint"]}
        assert "" in painted, name  # the working muscle, in the exercise's own colour


# --------------------------------------------------------------------------
# Step text
# --------------------------------------------------------------------------


def test_the_cards_are_the_setup_and_every_step():
    cards = howto.guide(BASE)
    assert [c["title"] for c in cards] == ["Set up", "Step 1", "Step 2", "Step 3"]
    assert cards[0]["lines"] == BASE["setup"]
    assert [c["lines"][0] for c in cards[1:]] == BASE["steps"]
    assert [c["tip"] for c in cards] == ["", *BASE["cues"], "Avoid letting the hips sag."]
    assert [c["pic"] for c in cards] == [0, 1, 1, 2]


def test_short_setup_lines_share_a_card():
    lines = ["Short one.", "Another short one.", "A third."]
    cards = howto.guide({**BASE, "setup": lines, "steps": []})
    assert [c["lines"] for c in cards] == [lines[:2], lines[2:]]
    long = ["x" * 100, "y" * 100]
    assert [c["lines"] for c in howto.guide({**BASE, "setup": long, "steps": []})] == [
        long[:1],
        long[1:],
    ]


def test_no_exercise_loses_an_instruction():
    for ex in cs.load_exercises()[0]:
        shown = [line for card in howto.guide(ex) for line in card["lines"]]
        assert shown == [x.strip() for x in (ex.get("setup") or []) + ex["steps"]], ex["slug"]


# --------------------------------------------------------------------------
# Content files and the exercise page
# --------------------------------------------------------------------------


def test_content_validation_checks_lists():
    errs, _ = cs.validate_exercise({**BASE, "lists": ["legs_day"]}, "push-up.yaml")
    assert any("unknown list" in e for e in errs)
    ok, _ = cs.validate_exercise({**BASE, "lists": ["full_push"]}, "push-up.yaml")
    assert ok == []


def test_sync_stores_lists(db):
    _sync(db, {**BASE, "lists": ["full_push"]})
    assert db.workouts.find_one({"slug": "push-up"})["lists"] == ["full_push"]


def test_exercise_page_shows_the_moving_picture_and_the_cards(client, db):
    _sync(db, BASE, {**BASE, "slug": "plank", "name": "Plank"})
    html = client.get("/workouts/push-up").get_data(as_text=True)
    assert html.count("data-moving ") == 1 and "js/moving.js" in html
    assert howto.moving("push-up") in html and "data-moving-pause" in html
    assert "How to do it" in html and html.count("<li data-pic=") == 4
    assert "Lower your chest to the floor." in html and "Avoid letting the hips sag." in html
    held = client.get("/workouts/plank").get_data(as_text=True)
    assert "data-moving" not in held and "img/body/s/big/plank.webp" in held
    assert "data-gallery-go=" not in held


def test_exercise_page_uses_form_photos_once_all_three_exist(client, db, monkeypatch):
    import app as nfg

    _sync(db, BASE)
    there = {2}
    monkeypatch.setattr(
        nfg,
        "_form_image",
        lambda slug, n: f"/static/img/exercises/{slug}/step-{n}.jpg" if n in there else None,
    )
    html = client.get("/workouts/push-up").get_data(as_text=True)
    assert "nfg-how has-pic" not in html and "step-2.jpg" not in html
    there |= {1, 3}
    html = client.get("/workouts/push-up").get_data(as_text=True)
    assert "nfg-how has-pic" in html
    assert all(f'src="/static/img/exercises/push-up/step-{n}.jpg"' in html for n in there)
