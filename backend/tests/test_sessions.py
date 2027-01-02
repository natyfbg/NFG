"""Hand-picked sessions (content/sessions, session_content.py): the files, what a viewer
gets, saved swaps, and what reaches the logger."""

import re

import content_sync as cs
import pytest
import session_builder as sb
import session_content as sc
import taxonomy as tx
import training as tr

LISTED = [k for k in tx.SESSION_PRESETS if k != "full-body"]


@pytest.fixture(scope="module")
def exercises():
    return cs.load_exercises()[0]


@pytest.fixture(scope="module")
def library(exercises):
    """Every exercise file as the app stores it, as if all were published."""
    return [cs.build_doc(e) for e in exercises]


def _pool(library, env):
    return [d for d in library if env in d["environments"]]


def _build(library, key, level="beginner", env="gym", **kw):
    preset = tx.SESSION_PRESETS[key]
    return sc.build(preset, level, env, library, _pool(library, env), **kw)


def _every_list():
    for key in LISTED:
        for level in sb.LEVELS:
            for env in ["home"] if sc.same_everywhere(key) else list(tx.ENVIRONMENTS):
                yield key, level, env


# ---- the files -----------------------------------------------------------------------
def test_every_listed_session_has_a_valid_file(exercises):
    sessions = sc.load_all(exercises={e["slug"]: e for e in exercises})
    assert sorted(sessions) == sorted(LISTED)
    lists = [parts for raw in sessions.values() for lv in sb.LEVELS for parts in raw[lv].values()]
    assert len(lists) == 5 * 3 * 3 * 3 + 3 * 3  # 15 focuses × levels × settings, 3 stretching
    for parts in lists:
        assert 5 <= len(parts["main"]) <= 12


def test_validation_names_the_problem(exercises):
    by_slug = {e["slug"]: e for e in exercises}
    line = {"exercise": "push-up", "sets": 3, "reps": "10", "rest": "60 s"}

    def check(main, **parts):
        raw = {"key": "push"}
        for level in sb.LEVELS:
            raw[level] = {env: {"main": [line]} for env in tx.ENVIRONMENTS}
        raw["beginner"]["home"] = dict({"main": main}, **parts)
        return sc.validate(raw, "push.yaml", by_slug)

    assert check([line]) == []
    assert "twice" in check([line], secondary=[dict(line)])[0]
    assert "no exercise file" in check([dict(line, exercise="nope")])[0]
    assert "needs more than home" in check([dict(line, exercise="barbell-bench-press")])[0]
    assert "needs more than home" in check([dict(line, harder=["barbell-bench-press"])])[0]
    assert (
        "already in the session"
        in check([line, dict(line, exercise="dead-bug", swaps=["push-up"])])[0]
    )
    assert "reps is required" in check([dict(line, reps=10)])[0]
    assert "rest is required" in check([dict(line, rest="")])[0]
    assert "unknown key" in check([dict(line, swap=["push-up"])])[0]
    assert "not a session" in sc.validate({"key": "legs"}, "legs.yaml")[0]


# ---- what a viewer gets --------------------------------------------------------------
def test_sessions_come_out_as_written(library):
    for key, level, env in _every_list():
        built = _build(library, key, level, env, with_options=False)
        raw = sc.lists_for(key, level, env)
        for part in ("warmup", "main", "secondary"):
            want = [e["exercise"] for e in raw.get(part) or []]
            assert [i["slug"] for i in built[part]] == want, (key, level, env, part)
        for item, e in zip(built["main"], raw["main"]):
            assert (item["sets"], item["reps"], item["rest"]) == (e["sets"], e["reps"], e["rest"])
            assert item["scheme"] == f"{e['sets']} × {e['reps']}"


def test_times_match_the_design(library):
    """Push/Pull/Lower: about 30–65 min; Arms and Core shorter; stretching 9–20 min."""
    for key, level, env in _every_list():
        minutes = _build(library, key, level, env, with_options=False)["minutes"]
        split = tx.SESSION_PRESETS[key]["split"]
        low, high = {"stretch": (8, 21), "core": (20, 50), "arms": (24, 50)}.get(split, (28, 68))
        assert low <= minutes <= high, (key, level, env, minutes)


def test_every_lift_can_be_swapped(library):
    for key, level, env in _every_list():
        built = _build(library, key, level, env)
        used = {i["slug"] for i in built["main"] + built["secondary"]}
        for item in built["main"] + built["secondary"]:
            open_ = [o for o in item["options"] if not o["used"]]
            if item["category"] != "mobility":  # a few stretches have no stand-in yet
                assert len(open_) >= 2, (key, level, env, item["slug"])
            assert all(o["used"] == (o["slug"] in used) for o in item["options"])
            assert item["slug"] not in [o["slug"] for o in item["options"]]


def test_hand_picked_swaps_come_first(library):
    first = _build(library, "push", "beginner", "home")["main"][0]
    assert first["slug"] == "incline-push-up"
    assert [(o["slug"], o["tag"], o["used"]) for o in first["options"][:2]] == [
        ("wall-push-up", "Easier", True),  # it's the finisher in Secondary
        ("knee-push-up", "Harder", True),
    ]
    assert all(o["tier"] == "more" for o in first["options"][2:])


def test_a_saved_swap_takes_the_slot(library):
    plain = _build(library, "push", "beginner", "gym")
    old = plain["main"][0]
    pick = next(o for o in old["options"] if not o["used"])
    built = _build(library, "push", "beginner", "gym", swaps={old["slug"]: pick["slug"]})
    new = built["main"][0]
    assert new["slug"] == pick["slug"] and new["slot"] == old["slug"]
    assert new["swapped_from"] == old["name"] and built["swapped"] == 1
    assert (new["sets"], new["rest"]) == (old["sets"], old["rest"])
    assert new["options"][0]["slug"] == old["slug"] and new["options"][0]["tag"] == "Original"
    assert [i["slug"] for i in built["main"][1:]] == [i["slug"] for i in plain["main"][1:]]


def test_a_swap_never_puts_an_exercise_in_twice(library):
    plain = _build(library, "push", "beginner", "gym")
    one, two, three = (i["slug"] for i in plain["main"][:3])
    built = _build(library, "push", "beginner", "gym", swaps={one: two, two: one, three: "nope"})
    slugs = [i["slug"] for i in built["main"] + built["secondary"]]
    assert len(slugs) == len(set(slugs)) == plain["count"]
    assert {one, two, three} <= set(slugs)


def test_targets_follow_the_new_exercise():
    lift = {"slug": "x", "name": "X", "movement": "squat", "mechanics": "compound"}
    hold = dict(lift, slug="y", tags=["isometric"])
    lunge = dict(lift, slug="z", laterality="unilateral")
    assert sc.reps_after_swap("10–12", lift, "beginner", "main") == "10–12"
    assert sc.reps_after_swap("10–12", hold, "beginner", "main") == "20–30 s"
    assert sc.reps_after_swap("30–45 s", lift, "beginner", "main") == "8–10"
    assert sc.reps_after_swap("10–12", lunge, "beginner", "main") == "10–12 each side"
    assert sc.reps_after_swap("8–10 each side", lift, "beginner", "main") == "8–10"
    side = dict(hold, slug="side-plank")  # done per side in the lists, not tagged unilateral
    assert sc.reps_after_swap("30–45 s", side, "beginner", "main") == "30–45 s each side"


def test_unpublished_exercises_are_stood_in_or_left_out(library):
    raw = sc.lists_for("push", "beginner", "home")
    gone = {"incline-pike-push-up", "water-bottle-lateral-raise"}
    built = _build([d for d in library if d["slug"] not in gone], "push", "beginner", "home")
    slugs = [i["slug"] for i in built["main"]]
    assert "pike-push-up" in slugs  # the listed swap stands in, without "Instead of"
    assert len(slugs) == len(raw["main"]) - 1
    assert not any(i.get("swapped_from") for i in built["main"])


def test_mostly_missing_lists_fall_back_to_the_builder(library):
    few = [d for d in library if d["slug"] in ("push-up", "dumbbell-shoulder-press", "triceps-dip")]
    built = _build(few, "push", "beginner", "gym")
    assert {i["slug"] for i in built["main"]} <= {d["slug"] for d in few} and built["main"]
    assert built["warmup"] == [] and all(i["rest"] for i in built["main"])


def test_full_body_stays_automatic_with_swaps(library):
    built = _build(library, "full-body", "intermediate", "gym")
    assert len(built["main"]) >= 7 and all(i["options"] for i in built["main"])


def test_adds_join_the_secondary_lifts(library):
    built = _build(library, "pull", "beginner", "gym", adds=["traps"])
    last = built["secondary"][-1]
    assert last["added_by"] == "traps" and "traps" in last["muscles"]["primary"]
    assert last["rest"] and last["options"]


# ---- pages ---------------------------------------------------------------------------
@pytest.fixture
def site(nfg_app, library):
    docs = [dict(d, publish_status="published") for d in library]
    nfg_app.db.workouts.insert_many(docs)
    return nfg_app


URL = "/workouts/mix?p=push&level=beginner&env=gym"


def _page(client, url=URL):
    return client.get(url).get_data(as_text=True)


def _swap(client, slot, pick, **extra):
    form = dict({"p": "push", "level": "beginner", "env": "gym", "pick": f"{slot}|{pick}"}, **extra)
    return client.post("/workouts/session/swap", data=form)


def test_session_page(client, site):
    html = _page(client)
    assert "Warm-up · 3 min" in html
    assert "<span>Beginner · Gym</span>" in html  # level and place: one button, one pop-up
    assert "Main lifts" in html and "Secondary lifts" in html and "optional" in html
    assert html.index("Barbell Bench Press") < html.index("Cable Pushdown")
    assert 'value="barbell-bench-press|machine-chest-press"' in html
    assert "Instead of" not in html and "saved for this session" not in html


def test_swap_is_saved_for_that_session_only(client, site):
    resp = _swap(client, "barbell-bench-press", "machine-chest-press")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("#x-barbell-bench-press")
    html = _page(client)
    assert "Instead of Barbell Bench Press" in html and "1 swap saved" in html
    # Another level, setting or focus keeps its own list.
    assert "Instead of" not in _page(client, "/workouts/mix?p=push&level=beginner&env=hybrid")
    assert "Instead of" not in _page(client, "/workouts/mix?p=push&level=advanced&env=gym")
    # Going back to the original clears it.
    _swap(client, "barbell-bench-press", "barbell-bench-press")
    assert "Instead of" not in _page(client)
    assert site.db.session_swaps.count_documents({}) == 0


def test_reset_puts_everything_back(client, site):
    _swap(client, "barbell-bench-press", "machine-chest-press")
    _swap(client, "pec-deck-fly", "cable-fly")
    assert "2 swaps saved" in _page(client)
    client.post(
        "/workouts/session/swap",
        data={"p": "push", "level": "beginner", "env": "gym", "reset": "1"},
    )
    assert "Instead of" not in _page(client)


def test_only_offered_swaps_are_saved(client, site):
    _swap(client, "barbell-bench-press", "back-squat")
    _swap(client, "barbell-bench-press", "cable-pushdown")  # already in the session
    _swap(client, "nope", "machine-chest-press")
    assert site.db.session_swaps.count_documents({}) == 0
    assert client.post("/workouts/session/swap", data={"p": "nope"}).status_code == 404


def test_start_uses_the_swaps_and_the_lists_numbers(client, site):
    _swap(client, "barbell-bench-press", "machine-chest-press")
    form = {"from": "session", "p": "push", "level": "beginner", "env": "gym"}
    client.post("/train/start", data=form)
    doc = site.db.training_sessions.find_one({})
    first = doc["items"][0]
    assert first["slug"] == "machine-chest-press"
    assert (first["sets_target"], first["reps"], first["rest_seconds"]) == (3, "10–12", 90)
    assert "smith-machine-bench-press" in first["swaps"]
    assert [w["name"] for w in doc["source"]["warmup"]][0] == "Arm Circles"
    assert doc["items"][-1]["role"] == "secondary"
    html = client.get("/train/session").get_data(as_text=True)
    assert "Warm-up" in html and "Optional: keep going, or finish here" in html
    # The logger offers the session's own swaps first.
    pick = client.get(f"/train/pick?to=session&swap={first['key']}").get_data(as_text=True)
    good = pick[pick.index("Good swaps") :]
    assert good.index("Smith Machine Bench Press") < 4000


def test_timed_carries_log_weight_and_seconds(client, site):
    form = {"from": "session", "p": "core-stability", "level": "beginner", "env": "gym"}
    client.post("/train/start", data=form)
    doc = site.db.training_sessions.find_one({})
    carry = next(i for i in doc["items"] if i["slug"] == "suitcase-carry")
    assert carry["kind"] == "weight_seconds"
    page = client.get("/train/session").get_data(as_text=True)
    assert "is-weight_seconds" in page
    data = {"key": carry["key"], "row": "0", "action": "done", "weight": "50", "ph_seconds": "30"}
    resp = client.post("/train/set", data=data, headers={"Accept": "application/json"})
    assert resp.get_json()["shown"] == {"weight": "50", "reps": "", "seconds": 30, "minutes": ""}
    row = site.db.training_sessions.find_one({})["items"][doc["items"].index(carry)]["rows"][0]
    assert row["seconds"] == 30 and round(row["weight_kg"], 1) == 22.7


def test_home_cards_say_how_long(client, site):
    html = _page(client, "/?env=gym")
    for name in ("Push", "Pull", "Lower", "Arms", "Core", "Stretching"):
        assert f'nfg-split-name">{name}<' in html
    assert "7 exercises<br>43 min" in html


def test_guest_swaps_follow_to_the_account(client, site, make_user):
    make_user("lifter")
    _swap(client, "barbell-bench-press", "machine-chest-press")
    client.post("/login", data={"username": "lifter", "password": "password123"})
    assert "Instead of Barbell Bench Press" in _page(client)
    assert site.db.session_swaps.count_documents({}) == 1
    assert "session_swaps" in site.VIEWER_COLLECTIONS  # in the export, gone with the account


# ---- the numbers behind it -----------------------------------------------------------
@pytest.mark.parametrize(
    "rest,seconds",
    [("90s", 90), ("90 s", 90), ("2 min", 120), ("2–3 min", 150), ("1:30", 90), ("45", 45)],
)
def test_rest_times(rest, seconds):
    assert tr.rest_seconds(rest) == seconds


def test_item_kind_follows_the_target():
    press = {"slug": "p", "equipment_all": ["dumbbell"], "mechanics": "compound"}
    plank = {"slug": "k", "equipment_all": [], "tags": ["isometric"]}
    cat_cow = {"slug": "c", "equipment_all": [], "category": "mobility"}
    assert tr.item_kind(press, "8–10") == "weight_reps"
    assert tr.item_kind(press, "30–45 s") == "weight_seconds"
    assert tr.item_kind(press, "30–40 m") == "weight_reps"
    assert tr.item_kind(plank, "30–45 s each side") == "seconds"
    assert tr.item_kind(plank, "max") == "seconds"
    assert tr.item_kind(cat_cow, "10") == "reps"
    assert tr.item_kind(cat_cow, "30 s") == "seconds"


def test_carries_in_history():
    rows = [
        {"done": True, "weight_kg": 24.0, "seconds": 40},
        {"done": True, "weight_kg": 24.0, "seconds": 35},
    ]
    kind = "weight_seconds"
    assert tr.show_row(rows[0], kind, "metric") == "24 kg for 40 s"
    assert tr.last_time_text({"kind": kind}, rows, "metric") == "24 kg for 40, 35 s"
    assert tr.best_set(rows, kind) == rows[0] and tr.top_value(rows, kind) == 24.0
    log = [{"date": "2026-12-01", "kind": kind, "rows": rows, "session_id": ""}]
    summary = tr.exercise_summary(log, "metric")
    assert (summary["best_text"], summary["unit"]) == ("24 kg for 40 s", "kg")

    def bests(row):
        new = [{"slug": "c", "name": "C", "kind": kind, "rows": [dict(row, done=True)]}]
        return [
            p["type"] for p in tr.personal_bests(new, [{"items": [{"slug": "c", "rows": rows}]}])
        ]

    assert bests({"weight_kg": 28.0, "seconds": 20}) == ["heaviest"]
    assert bests({"weight_kg": 24.0, "seconds": 45}) == ["seconds"]
    assert bests({"weight_kg": 24.0, "seconds": 40}) == []
    # A carry logged in reps before it was timed still reads right.
    old = [{"done": True, "weight_kg": 24.0, "reps": 10}]
    assert tr.last_time_text({"kind": kind}, old, "metric") == "24 kg × 10"


# -----------------------------------------------------------------------------
# Hold and drag: a session in someone's own order
# -----------------------------------------------------------------------------
def _slots(client):
    return re.findall(r'data-id="([^"]+)"', _page(client))


def _post(client, **data):
    form = {"p": "push", "level": "beginner", "env": "gym", **data}
    return client.post("/workouts/session/swap", data=form)


def test_a_dragged_order_is_kept_and_started(client, site):
    own = _slots(client)
    wanted = [own[2], own[0], own[1]] + own[3:]
    assert _post(client, order=",".join(wanted)).status_code == 302
    assert _slots(client) == wanted
    html = _page(client)
    assert "Your own order is saved for this session" in html
    assert re.findall(r"data-n>(\d+)<", html) == [str(n + 1) for n in range(len(own))]
    client.post(
        "/train/start", data={"from": "session", "p": "push", "level": "beginner", "env": "gym"}
    )
    workout = site.db.training_sessions.find_one({"status": "active"})
    assert [i["slug"] for i in workout["items"]][:3] == wanted[:3]
    # Dragged back to how it was: nothing left to keep.
    _post(client, order=",".join(own))
    assert _slots(client) == own and site.db.session_swaps.count_documents({}) == 0


def test_up_and_down_without_dragging(client, site):
    own = _slots(client)
    _post(client, move=f"{own[1]}|up")
    assert _slots(client)[:2] == [own[1], own[0]]
    _post(client, move=f"{own[1]}|up")  # already first
    _post(client, move="nope|down")
    assert _slots(client)[:2] == [own[1], own[0]]
    _post(client, move=f"{own[1]}|down")
    assert _slots(client) == own and site.db.session_swaps.count_documents({}) == 0


def test_swaps_and_order_live_together(library):
    plan = _build(library, "push", "beginner", "gym")
    slots = [i["slot"] for i in plan["main"]]
    wanted = [slots[1], slots[0]] + slots[2:]
    pick = next(o["slug"] for o in plan["main"][0]["options"] if not o["used"])
    built = _build(library, "push", "beginner", "gym", swaps={slots[0]: pick}, order=wanted)
    assert [i["slot"] for i in built["main"]] == wanted and built["moved"]
    assert built["main"][1]["slug"] == pick and built["swapped"] == 1
    # One the order doesn't know keeps its place, and a lift never leaves its own list.
    some = _build(library, "push", "beginner", "gym", order=[slots[3], slots[1]])
    assert [i["slot"] for i in some["main"]][:4] == [slots[0], slots[3], slots[2], slots[1]]
    other = [i["slot"] for i in plan["secondary"]]
    mixed = sc.clean_order(plan, other + slots + ["junk"])
    assert mixed == [] and not plan["moved"]


def test_the_order_remembers_an_add_on_that_is_away(library):
    plan = _build(library, "push", "beginner", "gym")
    slots = [i["slot"] for i in plan["main"]]
    kept = sc.clean_order(plan, slots, ["some-add-on"])
    assert kept[-1] == "some-add-on"
