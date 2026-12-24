"""How to do it: the moving figure and the step cards."""

import xml.etree.ElementTree as ET

import content_sync as cs
import formfigures as ff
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
# Figures
# --------------------------------------------------------------------------


def test_every_exercise_moves():
    """...but the ones that are held still from the start."""
    still = set()
    for ex in cs.load_exercises()[0]:
        svg = ff.figure_for(ex)
        ET.fromstring(svg)  # well-formed markup
        assert "NaN" not in svg and "#" not in svg  # every colour comes from the theme
        if "<animate" not in svg:
            still.add(ff.family_for(ex))
    assert still <= {"handstand", "grip_hold", "l_sit"}


@pytest.mark.parametrize("family", sorted(ff.F))
def test_every_family_draws_for_both_figures_and_any_implement(family):
    for sex in ("male", "female"):
        for imp in (None, "barbell", "dumbbell", "cable", "bands", "kettlebell", "smith"):
            ET.fromstring(ff.moving_svg(family, sex, imp))


def test_furniture_stays_put_and_the_bar_moves():
    svg = ff.moving_svg("bench_press", "male", "barbell")
    root = ET.fromstring(svg)
    moving = [e.get("stroke") or e.get("fill") for e in root if len(e)]
    assert ff.IRON_RIM in moving and ff.PAD not in moving and ff.FRAME not in moving


def test_a_hold_rests_in_the_end_position():
    def length(family):
        return float(ff.moving_svg(family, "male", None).split('dur="')[1].split("s")[0])

    assert length("plank") > length("push_up") + 2


def test_a_still_shows_the_bent_end_of_the_movement():
    lift = {**BASE, "slug": "deadlift", "equipment": ["barbell"]}
    svg = ff.still_svg(lift, "#123456")
    ET.fromstring(svg)
    assert "var(" not in svg and "#123456" in svg
    assert ff.still_name(lift, "#123456") == "deadlift-m-barbell-123456.svg"


def test_family_rules_prefer_the_most_specific_keyword():
    fam = ff.family_for
    assert fam({"slug": "bulgarian-split-squat"}) == "split_squat_rear"
    assert fam({"slug": "crunch"}) == "crunch"  # "run" must not match inside a word
    assert fam({"slug": "seated-calf-raise"}) == "seated_calf"
    assert fam({"slug": "incline-barbell-bench-press"}) == "incline_press"
    assert fam({"slug": "something-new", "movement": "hinge"}) == "rdl"
    assert fam({"slug": "push-up", "form_pose": "plank"}) == "plank"


def test_women_demonstrate_lower_body_and_men_upper_body():
    assert ff.sex_for({"muscles": {"primary": ["quads", "glutes"]}}) == "female"
    assert ff.sex_for({"muscles": {"primary": ["chest"]}}) == "male"


def test_implement_comes_from_the_equipment_list_or_db_doc():
    assert ff.implement_for({"equipment": ["barbell", "bench"]}) == "barbell"
    assert ff.implement_for({"equipment": "Barbell", "equipment_all": ["dumbbell"]}) == "dumbbell"
    assert ff.implement_for({"equipment": []}) is None


# --------------------------------------------------------------------------
# Step text
# --------------------------------------------------------------------------


def test_the_cards_are_the_setup_and_every_step():
    cards = ff.guide(BASE)
    assert [c["title"] for c in cards] == ["Set up", "Step 1", "Step 2", "Step 3"]
    assert cards[0]["lines"] == BASE["setup"]
    assert [c["lines"][0] for c in cards[1:]] == BASE["steps"]
    assert [c["tip"] for c in cards] == ["", *BASE["cues"], "Avoid letting the hips sag."]
    assert [c["pic"] for c in cards] == [0, 1, 1, 2]


def test_short_setup_lines_share_a_card():
    lines = ["Short one.", "Another short one.", "A third."]
    cards = ff.guide({**BASE, "setup": lines, "steps": []})
    assert [c["lines"] for c in cards] == [lines[:2], lines[2:]]
    long = ["x" * 100, "y" * 100]
    assert [c["lines"] for c in ff.guide({**BASE, "setup": long, "steps": []})] == [
        long[:1],
        long[1:],
    ]


def test_no_exercise_loses_an_instruction():
    for ex in cs.load_exercises()[0]:
        shown = [line for card in ff.guide(ex) for line in card["lines"]]
        assert shown == [x.strip() for x in (ex.get("setup") or []) + ex["steps"]], ex["slug"]


# --------------------------------------------------------------------------
# Content files and the exercise page
# --------------------------------------------------------------------------


def test_content_validation_checks_form_fields_and_lists():
    errs, _ = cs.validate_exercise({**BASE, "form_pose": "nope"}, "push-up.yaml")
    assert any("form_pose" in e for e in errs)
    errs, _ = cs.validate_exercise({**BASE, "lists": ["legs_day"]}, "push-up.yaml")
    assert any("unknown list" in e for e in errs)
    ok, _ = cs.validate_exercise(
        {**BASE, "form_pose": "push_up", "lists": ["full_push"]}, "push-up.yaml"
    )
    assert ok == []


def test_sync_stores_lists_and_form_fields(db):
    _sync(db, {**BASE, "lists": ["full_push"], "form_pose": "push_up"})
    doc = db.workouts.find_one({"slug": "push-up"})
    assert doc["lists"] == ["full_push"]
    assert doc["form_pose"] == "push_up"


def test_exercise_page_shows_the_moving_figure_and_the_cards(client, db):
    _sync(db, BASE)
    html = client.get("/workouts/push-up").get_data(as_text=True)
    assert "How to do it" in html and html.count('class="nfg-ff"') == 1
    assert html.count("<li data-pic=") == 4 and "data-how-pause" in html
    assert "Lower your chest to the floor." in html and "Avoid letting the hips sag." in html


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
    assert 'class="nfg-ff"' in html and "step-2.jpg" not in html
    there |= {1, 3}
    html = client.get("/workouts/push-up").get_data(as_text=True)
    assert 'class="nfg-ff"' not in html
    assert all(f'src="/static/img/exercises/push-up/step-{n}.jpg"' in html for n in there)


def test_the_app_gets_the_same_figure_as_numbers():
    """Every shape is a path; a moving one has its numbers at every drawn pose."""
    exercises = cs.load_exercises()[0]
    for ex in exercises:
        fig = ff.figure_data(ex)
        assert fig["shapes"], ex["slug"]
        for shape in fig["shapes"]:
            assert shape["d"][0] == "M" and ("fill" in shape or "stroke" in shape)
            assert "var(" not in str(shape)
            if "n" in shape:
                assert len(shape["n"]) == ff.STEPS + 1
                assert {len(n) for n in shape["n"]} == {shape["d"].count("%")}
    bench = ff.figure_data(next(e for e in exercises if e["slug"] == "barbell-bench-press"))
    assert any("n" in s for s in bench["shapes"]) and not bench["hold"]
