"""training.py: pure session-mode logic (no app, no DB)."""

import datetime as dt

import training as tr

BENCH = {
    "slug": "barbell-bench-press",
    "name": "Barbell Bench Press",
    "category": "strength",
    "movement": "horizontal_push",
    "mechanics": "compound",
    "equipment": ["barbell", "bench"],
    "primary_groups": ["chest"],
    "level": "Intermediate",
}
PUSH_UP = dict(BENCH, slug="push-up", name="Push-Up", equipment=[])
PLANK = dict(BENCH, slug="plank", name="Plank", movement="core", equipment=[], tags=["isometric"])
ROW = dict(BENCH, slug="rowing-machine", name="Rowing Machine", category="cardio")
CURL = dict(
    BENCH,
    slug="dumbbell-curl",
    name="Dumbbell Curl",
    mechanics="isolation",
    equipment=["dumbbell"],
    primary_groups=["biceps"],
)


def test_input_kind_follows_the_exercise():
    assert tr.input_kind(BENCH) == "weight_reps"
    assert tr.input_kind(PUSH_UP) == "reps"
    assert tr.input_kind(PLANK) == "seconds"
    assert tr.input_kind(ROW) == "minutes"
    assert tr.input_kind(None) == "weight_reps"


def test_parse_scheme():
    assert tr.parse_scheme("3 × 8–10") == (3, "8–10")
    assert tr.parse_scheme("4 x 12–15 each side") == (4, "12–15 each side")
    assert tr.parse_scheme("15–20 min") == (1, "15–20 min")
    assert tr.parse_scheme("") == (3, "")
    assert tr.parse_scheme("99 × 5")[0] == tr.MAX_ROWS


def test_default_rest_by_role():
    assert tr.default_rest(BENCH, "main") == "2 min"
    assert tr.default_rest(CURL, "main") == "90s"
    assert tr.default_rest(BENCH, "secondary") == "60s"
    assert tr.default_rest(PLANK, "main") == "45s"
    assert tr.default_rest(ROW, "main") == ""


def test_items_from_session_and_program_day():
    built = {
        "main": [dict(BENCH, scheme="4 × 6–10")],
        "secondary": [dict(CURL, scheme="3 × 12–15")],
        "more": [dict(PUSH_UP, scheme="3 × 10")],
    }
    items = tr.items_from_session(built)
    assert [i["slug"] for i in items] == ["barbell-bench-press", "dumbbell-curl"]
    assert items[0]["sets_target"] == 4 and len(items[0]["rows"]) == 4
    assert items[0]["rest"] == "2 min" and items[0]["rest_seconds"] == 120
    assert items[1]["rest"] == "60s" and items[1]["group"] == "biceps"

    day = [
        {
            "exercise": BENCH,
            "name": "Barbell Bench Press",
            "sets": 4,
            "reps": "8–10",
            "rest": "2 min 30s",
            "notes": "",
            "swap_for": "Push-Up",
            "role": "main",
        },
        {
            "exercise": None,
            "name": "Walk",
            "sets": "",
            "reps": "20 min",
            "rest": "",
            "notes": "Easy pace",
            "swap_for": "",
            "role": "accessory",
        },
    ]
    items = tr.items_from_program_day(day)
    assert items[0]["rest_seconds"] == 150 and "At home: Push-Up" in items[0]["note"]
    assert items[1]["slug"] == "" and items[1]["name"] == "Walk" and items[1]["sets_target"] == 3
    assert items[1]["role"] == "secondary"
    assert len({i["key"] for i in items}) == 2


def test_clean_row_validates_and_converts_units():
    row = tr.clean_row("weight_reps", {"weight": "135", "reps": "8"}, "imperial")
    assert row["reps"] == 8 and abs(row["weight_kg"] - 61.235) < 0.001
    assert (
        tr.clean_row("weight_reps", {"weight": "60,5", "reps": "8"}, "metric")["weight_kg"] == 60.5
    )
    # blank fields use the placeholders the page sends
    row = tr.clean_row("weight_reps", {"ph_weight": "60", "ph_reps": "10"}, "metric")
    assert row == {"done": True, "reps": 10, "weight_kg": 60.0}
    assert tr.clean_row("weight_reps", {"weight": "60"}, "metric") is None  # reps needed
    assert tr.clean_row("weight_reps", {"reps": "8"}, "metric") == {"done": True, "reps": 8}
    assert tr.clean_row("reps", {"reps": "8.5"}, "metric") is None
    assert tr.clean_row("reps", {"reps": "-3"}, "metric") is None
    assert tr.clean_row("weight_reps", {"weight": "5000", "reps": "1"}, "metric") is None
    assert tr.clean_row("seconds", {"seconds": "45"}, "metric") == {"done": True, "seconds": 45}
    assert tr.clean_row("minutes", {"minutes": "20.5"}, "metric") == {"done": True, "minutes": 20.5}
    assert tr.clean_row("minutes", {"minutes": "abc"}, "metric") is None


def test_show_row_and_weights():
    assert tr.show_row({"weight_kg": 61.235, "reps": 8}, "weight_reps", "imperial") == "135 lb × 8"
    assert tr.show_row({"weight_kg": 62.5, "reps": 5}, "weight_reps", "metric") == "62.5 kg × 5"
    assert tr.show_row({"reps": 12}, "reps", "metric") == "× 12"
    assert tr.show_row({"seconds": 45}, "seconds", "metric") == "45 s"
    assert tr.show_row({"minutes": 20.0}, "minutes", "metric") == "20 min"


def test_last_rows_and_placeholders():
    old = {"items": [{"slug": "push-up", "rows": [{"done": True, "reps": 10}]}]}
    newer = {
        "items": [
            {
                "slug": "barbell-bench-press",
                "rows": [
                    {"done": True, "weight_kg": 60, "reps": 8},
                    {"done": True, "weight_kg": 60, "reps": 7},
                    {"done": False},
                ],
            },
            {"slug": "push-up", "rows": [{"done": False}]},  # nothing logged: look further back
        ]
    }
    last = {
        slug: tr.last_rows(past)
        for slug, past in tr.past_by_slug(
            [newer, old], ["barbell-bench-press", "push-up", "plank"]
        ).items()
    }
    assert [r["reps"] for r in last["barbell-bench-press"]] == [8, 7]
    assert last["push-up"][0]["reps"] == 10 and "plank" not in last

    item = tr.make_item(BENCH, sets=3, reps="8–10")
    ph = tr.placeholders(item, last["barbell-bench-press"], "metric")
    # The box shows the range; a blank tick logs its middle, with last time's weight.
    assert [(p["hint"], p["reps"], p["weight"]) for p in ph] == [("8–10", "9", "60")] * 3
    assert ph[0]["from_history"]
    fresh = tr.placeholders(item, None, "metric")
    assert (fresh[0]["hint"], fresh[0]["reps"]) == ("8–10", "9")
    assert fresh[0]["weight"] == "" and not fresh[0]["from_history"]  # weight is never guessed
    # The weight just lifted is the one suggested for the sets still to do.
    item["rows"][0] = {"done": True, "weight_kg": 65, "reps": 9}
    now = tr.placeholders(item, last["barbell-bench-press"], "metric")
    assert [p["weight"] for p in now] == ["60", "65", "65"]
    # No range to go by: last time's own numbers.
    amrap = tr.make_item(BENCH, sets=3, reps="AMRAP")
    ph = tr.placeholders(amrap, last["barbell-bench-press"], "metric")
    assert [(p["hint"], p["reps"]) for p in ph] == [("8", "8"), ("7", "7"), ("7", "7")]
    assert tr.last_time_text(item, last["barbell-bench-press"], "metric") == "60 kg × 8, 7"
    mixed = [
        {"done": True, "weight_kg": 60, "reps": 8},
        {"done": True, "weight_kg": 62.5, "reps": 6},
    ]
    assert tr.last_time_text(item, mixed, "metric") == "60 kg × 8, 62.5 kg × 6"


def test_progress_current_index_and_summary():
    t0 = dt.datetime(2026, 11, 18, 10, 0)
    a = tr.make_item(BENCH, sets=2)
    b = tr.make_item(PUSH_UP, sets=2)
    a["rows"] = [
        {"done": True, "weight_kg": 60, "reps": 8, "at": t0 + dt.timedelta(minutes=5)},
        {"done": True, "weight_kg": 60, "reps": 8, "at": t0 + dt.timedelta(minutes=8)},
    ]
    b["rows"][0] = {"done": True, "reps": 15, "at": t0 + dt.timedelta(minutes=12)}
    sess = {"items": [a, b], "started_at": t0, "updated_at": t0}
    assert tr.item_progress(a) == (2, 2) and tr.current_index(sess["items"]) == 1
    s = tr.summary(dict(sess, finished_at=t0 + dt.timedelta(minutes=40)))
    assert s == {"sets": 3, "exercises": 2, "reps": 31, "volume_kg": 960.0, "minutes": 40}
    assert tr.show_volume(960.0, "metric") == "960 kg"
    assert tr.show_duration(40) == "40 min" and tr.show_duration(75) == "1 h 15 min"


def test_stale_rules():
    t0 = dt.datetime(2026, 11, 18, 10, 0)
    item = tr.make_item(BENCH, sets=1)
    sess = {"items": [item], "started_at": t0, "updated_at": t0}
    assert not tr.is_stale(sess, t0 + dt.timedelta(hours=5))
    assert tr.is_stale(sess, t0 + dt.timedelta(hours=7))
    assert not tr.has_logged(sess)
    item["rows"][0] = {"done": True, "reps": 5, "at": t0 + dt.timedelta(minutes=20)}
    assert tr.has_logged(sess)
    assert tr.finished_at_for_stale(sess) == t0 + dt.timedelta(minutes=20)


# ---- phase 2: saved workouts, editing, swaps --------------------------------------
SQUAT = dict(
    BENCH,
    slug="barbell-back-squat",
    name="Barbell Back Squat",
    movement="squat",
    primary_groups=["quads"],
)
DB_BENCH = dict(
    BENCH,
    slug="dumbbell-bench-press",
    name="Dumbbell Bench Press",
    equipment=["dumbbell", "bench"],
    level="Beginner",
)
INCLINE = dict(
    BENCH, slug="incline-push-up", name="Incline Push-Up", equipment=[], level="Beginner"
)
FLY = dict(
    BENCH,
    slug="cable-fly",
    name="Cable Fly",
    movement="isolation",
    mechanics="isolation",
    equipment=["cable"],
)
HOLD = dict(PLANK, primary_groups=["chest"], slug="chest-hold", name="Chest Hold")


def test_saved_items_round_trip():
    item = tr.make_item(BENCH, sets=4, reps="6–8", rest="2 min")
    item["rows"].append({"done": False})  # five sets by the end
    saved = tr.saved_item_from(item)
    assert saved["sets"] == 5 and saved["reps"] == "6–8" and saved["kind"] == "weight_reps"
    back = tr.items_from_saved({"items": [saved]}, {"barbell-bench-press": BENCH})
    assert back[0]["slug"] == "barbell-bench-press" and len(back[0]["rows"]) == 5
    assert back[0]["rest_seconds"] == 120
    # The exercise is gone from the library: the snapshot stands.
    gone = tr.items_from_saved({"items": [dict(saved, kind="reps")]}, {})
    assert gone[0]["name"] == "Barbell Bench Press" and gone[0]["slug"] == ""
    assert gone[0]["kind"] == "reps" and gone[0]["group"] == "chest"


def test_editing_helpers():
    assert tr.clean_title("  My   push  day ") == "My push day"
    assert len(tr.clean_title("x" * 200)) == tr.TITLE_MAX
    assert tr.clean_sets("5") == 5 and tr.clean_sets("40") == 12 and tr.clean_sets("x", 3) == 3
    assert tr.clean_reps(" 8–12 ") == "8–12" and tr.clean_rest("90s") == "90s"
    assert tr.clean_rest("forever") == ""
    a, b, c = ({"key": k} for k in "abc")
    assert [i["key"] for i in tr.move([a, b, c], "b", -1)] == ["b", "a", "c"]
    assert [i["key"] for i in tr.move([a, b, c], "c", 1)] == ["a", "b", "c"]
    assert tr.estimate_minutes([{"sets": 3, "rest": "90s"}]) > 5


def test_alternatives_same_group_and_kind():
    library = [BENCH, DB_BENCH, INCLINE, FLY, HOLD, SQUAT]
    alts = tr.alternatives(BENCH, library, exclude=["incline-push-up"], level="intermediate")
    slugs = [d["slug"] for d in alts]
    assert "barbell-bench-press" not in slugs and "barbell-back-squat" not in slugs
    assert "chest-hold" not in slugs and "incline-push-up" not in slugs
    assert slugs[0] == "dumbbell-bench-press" and "cable-fly" in slugs  # same exercise first
    # A weighted lift prefers weighted swaps over bodyweight ones of the same movement.
    pushes = tr.alternatives(
        BENCH,
        [
            PUSH_UP,
            DB_BENCH,
            dict(DB_BENCH, slug="smith-press", name="Smith Machine Press", equipment=["smith"]),
        ],
        level="intermediate",
    )
    assert [d["slug"] for d in pushes][-1] == "push-up"
    assert tr.alternatives(None, library) == []


def test_swap_items_keeps_logged_sets():
    a = tr.make_item(BENCH, sets=3)
    b = tr.make_item(SQUAT, sets=3)
    new = tr.make_item(DB_BENCH, sets=3)
    out = tr.swap_items([a, b], 0, new)
    assert [i["slug"] for i in out] == ["dumbbell-bench-press", "barbell-back-squat"]
    assert len(out[0]["rows"]) == 3 and out[0]["swapped_from"] == "Barbell Bench Press"
    a["rows"][0] = {"done": True, "reps": 8, "weight_kg": 60}
    out = tr.swap_items([a, b], 0, new)
    assert [i["slug"] for i in out] == [
        "barbell-bench-press",
        "dumbbell-bench-press",
        "barbell-back-squat",
    ]
    assert len(out[0]["rows"]) == 1 and out[0]["rows"][0]["done"]
    assert len(out[1]["rows"]) == 2


# ---- phase 3: history, bests, personal bests ---------------------------------------
def _sess(date, rows, slug="barbell-bench-press", kind="weight_reps", sid="x"):
    return {"_id": sid, "local_date": date, "items": [{"slug": slug, "kind": kind, "rows": rows}]}


def _w(kg, reps):
    return {"done": True, "weight_kg": kg, "reps": reps}


def test_best_set_top_value_and_epley():
    rows = [_w(60, 10), _w(70, 5), _w(70, 6), {"done": False}]
    assert tr.best_set(rows, "weight_reps") == _w(70, 6)
    assert tr.top_value(rows, "weight_reps") == 70
    assert (
        tr.best_set([{"done": True, "reps": 12}, {"done": True, "reps": 15}], "reps")["reps"] == 15
    )
    assert (
        tr.top_value([{"done": True, "seconds": 40}, {"done": True, "seconds": 55}], "seconds")
        == 55
    )
    assert tr.top_value([{"done": True, "reps": 8}], "weight_reps") == 8  # no weights logged
    assert tr.epley(100, 1) == 100 and round(tr.epley(100, 10), 1) == 133.3
    assert tr.best_set([], "reps") is None


def test_exercise_summary():
    sessions = [
        _sess("2026-11-18", [_w(72.5, 6), _w(72.5, 5)], sid="c"),
        _sess("2026-11-15", [_w(70, 8), _w(70, 7)], sid="b"),
        {
            "_id": "z",
            "local_date": "2026-11-14",
            "items": [{"slug": "other", "rows": [_w(10, 10)]}],
        },
        _sess("2026-11-12", [_w(60, 10), {"done": False}], sid="a"),
    ]
    log = tr.exercise_log(sessions, "barbell-bench-press")
    assert [e["session_id"] for e in log] == ["c", "b", "a"] and len(log[2]["rows"]) == 1
    s = tr.exercise_summary(log, "metric")
    assert s["count"] == 3 and s["last_date"] == "Wed Nov 18" and s["last_text"] == "72.5 kg × 6, 5"
    assert s["best_text"] == "72.5 kg × 6" and s["best_date"] == "Wed Nov 18"
    assert s["metric"] == "Heaviest set" and s["unit"] == "kg"
    assert s["values"] == [60, 70, 72.5] and s["labels"] == ["Nov 12", "Nov 15", "Nov 18"]
    assert s["e1rm"] == "88.7 kg"  # 70 × 8 (88.7) beats 72.5 × 6 (87.0)
    assert tr.exercise_summary([], "metric") is None
    holds = tr.exercise_summary(
        tr.exercise_log(
            [_sess("2026-11-18", [{"done": True, "seconds": 45}], kind="seconds")],
            "barbell-bench-press",
        ),
        "metric",
    )
    assert holds["metric"] == "Longest hold" and holds["unit"] == "s" and holds["e1rm"] == ""


def test_personal_bests():
    previous = [_sess("2026-11-15", [_w(70, 8), _w(70, 7)])]
    heavier = [
        {
            "slug": "barbell-bench-press",
            "name": "Bench",
            "kind": "weight_reps",
            "rows": [_w(72.5, 5), _w(70, 6)],
        }
    ]
    prs = tr.personal_bests(heavier, previous)
    assert prs == [
        {
            "slug": "barbell-bench-press",
            "name": "Bench",
            "kind": "weight_reps",
            "type": "heaviest",
            "row": {"weight_kg": 72.5, "reps": 5},
            "was": {"weight_kg": 70, "reps": 8},
        }
    ]
    assert tr.pr_text(prs[0], "metric") == "Heaviest yet: 72.5 kg × 5"
    more_reps = [dict(heavier[0], rows=[_w(70, 10)])]
    assert tr.personal_bests(more_reps, previous)[0]["type"] == "best_set"
    same = [dict(heavier[0], rows=[_w(70, 8)])]
    assert tr.personal_bests(same, previous) == []
    first_time = [dict(heavier[0], slug="new-one")]
    assert tr.personal_bests(first_time, previous) == []  # nothing to beat yet
    hold_prev = [_sess("d", [{"done": True, "seconds": 40}], slug="plank", kind="seconds")]
    hold = [
        {
            "slug": "plank",
            "name": "Plank",
            "kind": "seconds",
            "rows": [{"done": True, "seconds": 50}],
        }
    ]
    assert tr.pr_text(tr.personal_bests(hold, hold_prev)[0], "metric") == "Longest hold yet: 50 s"


def test_suggested_value_is_the_middle_of_the_range():
    cases = [
        ("8–12", "reps", "10"),
        ("8-10", "weight_reps", "9"),
        ("10–15", "reps", "12"),
        ("12 each side", "reps", "12"),
        ("5", "weight_reps", "5"),
        ("10 to 12", "reps", "11"),
        ("AMRAP", "reps", ""),
        ("", "reps", ""),
        ("30 s", "reps", ""),  # a time is not a rep count
        ("30–45 s", "seconds", "40"),
        ("20 s", "seconds", "20"),
        ("8–12 s", "seconds", "10"),
        ("15–20 min", "minutes", "18"),
        ("10 min", "minutes", "10"),
    ]
    for target, kind, want in cases:
        assert tr.suggested_value(target, kind) == want, (target, kind)
    hold = tr.placeholders({"kind": "seconds", "reps": "30–45 s", "rows": [{}]}, None, "metric")
    assert (hold[0]["hint"], hold[0]["seconds"], hold[0]["reps"]) == ("30–45", "40", "")
    amrap = tr.placeholders({"kind": "reps", "reps": "AMRAP", "rows": [{}]}, None, "metric")
    assert (amrap[0]["hint"], amrap[0]["reps"]) == ("AMRAP", "")  # nothing to log: they type it
    hints = [
        ("8-10", "weight_reps", "8–10"),
        ("12 each side", "reps", "12"),
        ("15–20 min", "minutes", "15–20"),
        ("", "reps", "reps"),
        ("30 s", "reps", "reps"),
        ("", "seconds", "sec"),
    ]
    for target, kind, want in hints:
        row = tr.placeholders({"kind": kind, "reps": target, "rows": [{}]}, None, "metric")[0]
        assert row["hint"] == want, (target, kind)
