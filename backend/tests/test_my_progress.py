"""My workouts → Progress: the calendar, sets per muscle, personal bests (progress.py), on the
website and in the app's API."""

import datetime as dt
import re

import content_sync as cs
import musclecard
import progress
import pytest
import training as tr

TODAY = dt.date(2026, 12, 26)  # a Saturday
LIB = {
    "bench": {"muscles": {"primary": ["chest"], "secondary": ["triceps", "front_delts"]}},
    "squat": {"muscles": {"primary": ["quads", "glutes"], "secondary": ["hamstrings"]}},
}


def _lookup(slugs):
    return {s: LIB[s] for s in slugs if s in LIB}


def _done(day, *items, prs=(), sid="x"):
    rows = lambda n: [{"done": True, "reps": 8}] * n + [{"done": False}]  # noqa: E731
    return {
        "_id": sid,
        "local_date": day,
        "items": [{"slug": s, "group": g, "rows": rows(n)} for s, g, n in items],
        "prs": list(prs),
    }


def test_weeks_in_a_row():
    row = lambda *days: progress.weeks_in_a_row(days, TODAY)  # noqa: E731
    assert row() == 0
    assert row("2026-12-21", "2026-12-14", "2026-12-13") == 3  # Monday, Monday, the Sunday before
    assert row("2026-12-19", "2026-12-08") == 2  # none yet this week: last week still counts
    assert row("2026-12-26", "2026-12-12") == 1
    assert row("2026-12-01") == 0


def test_the_calendar():
    days = progress.trained_days(
        [_done("2026-12-26", sid="late"), _done("2026-12-26", sid="early"), _done("2026-10-30")]
    )
    assert days == {"2026-12-26": "late", "2026-10-30": "x"}
    now = progress.month_view(days, TODAY)
    assert now["label"] == "December" and now["count"] == 1 and not now["after"]
    assert now["weeks"][0][0] is None and now["weeks"][0][1]["n"] == 1  # the 1st is a Tuesday
    today = now["weeks"][3][5]
    assert today["today"] and today["id"] == "late" and now["weeks"][3][6]["ahead"]
    before = progress.month_view(days, TODAY, now["before"])
    assert before["label"] == "November" and before["after"] == "2026-12"
    assert progress.month_view(days, TODAY, "2026-10")["before"] == ""  # nothing older to see
    assert progress.month_view(days, TODAY, "2027-05")["key"] == "2026-12"
    assert progress.month_view(days, TODAY, "nonsense")["key"] == "2026-12"
    assert progress.month_view(days, dt.date(2027, 1, 3), "2026-12")["label"] == "December 2026"


def test_sets_per_muscle():
    sessions = [
        _done("2026-12-26", ("bench", "chest", 4), ("run", "cardio", 1)),
        _done("2026-12-20", ("bench", "chest", 3), ("gone", "biceps", 2)),
        _done("2026-12-19", ("squat", "quads", 8)),  # eight days ago
        _done("2026-11-28", ("squat", "quads", 5)),  # out of the four weeks
    ]
    got = progress.muscle_sets(sessions, _lookup, TODAY)
    week, month = got["week"], got["month"]
    # 7 sets of chest, half of them for the triceps; an exercise that's gone counts for its group.
    assert week["areas"] == [
        {"label": "Chest", "sets": 7},
        {"label": "Arms", "sets": 6},
        {"label": "Shoulders", "sets": 4},
    ]
    assert week["levels"] == {"chest": 2, "front_delts": 1, "triceps": 1, "biceps": 1}
    missing = [m["key"] for m in week["missing"]]
    assert "triceps" not in missing and {"back", "quads", "core"} <= set(missing)
    # Four weeks are shown as one: 8 sets of legs are 2 a week.
    assert {"label": "Legs", "sets": 2} in month["areas"] and month["levels"]["quads"] == 1
    empty = progress.muscle_sets([], _lookup, TODAY)["week"]
    assert not empty["areas"] and len(empty["missing"]) == len(progress.WATCHED)
    assert [progress.level(n) for n in (0, 0.5, 5.4, 5.5, 10.4, 10.5)] == [0, 1, 1, 2, 2, 3]


def _pr(kind, row, was=None, slug="bench"):
    pr = {"slug": slug, "name": "Bench", "type": kind, "kind": "weight_reps", "row": row}
    return dict(pr, was=was) if was is not None else pr


def test_bests_show_the_latest_and_what_it_beat():
    sessions = [
        _done(
            "2026-12-26",
            prs=[_pr("reps", {"reps": 12}, {"reps": 10}, "pull-up")],
        ),
        _done("2026-12-20", prs=[_pr("heaviest", {"weight_kg": 72.5, "reps": 5})]),
        _done("2026-12-10", prs=[_pr("best_set", {"weight_kg": 70, "reps": 9})]),
        _done("2026-12-01", prs=[_pr("heaviest", {"weight_kg": 70, "reps": 6})]),
        _done("2026-11-20", prs=[_pr("heaviest", {"weight_kg": 60, "reps": 6})]),
    ]
    pull, bench = progress.bests(sessions, "metric")
    assert (pull["text"], pull["gain"], pull["label"]) == ("12 reps", "+2 reps", "Most reps yet")
    # From before the beaten set was kept: the last best of the same kind is the one it beat.
    assert (bench["text"], bench["gain"], bench["date"]) == ("72.5 kg × 5", "+2.5 kg", "2026-12-20")
    pounds = progress.bests(
        [_done("d", prs=[_pr("heaviest", {"weight_kg": 90.72}, {"weight_kg": 86.18})])], "imperial"
    )
    assert pounds[0]["gain"] == "+10 lb"
    best_set = _pr("best_set", {"weight_kg": 70, "reps": 9}, {"weight_kg": 70, "reps": 8})
    assert progress.bests([_done("d", prs=[best_set])], "metric")[0]["gain"] == ""


def test_a_region_takes_its_most_trained_muscle():
    front, back = musclecard.level_map({"chest": 2, "lats": 3, "upper_back": 1})
    assert {r for r, _ in front["shapes"]} == {"decor", "l0", "l2"}
    assert {r for r, _ in back["shapes"]} == {"decor", "l0", "l3"}


@pytest.fixture
def library(nfg_app):
    exercises, _ = cs.load_exercises()
    cs.apply_sync(nfg_app.db, cs.plan_sync(nfg_app.db, exercises))
    return nfg_app


def _finish(client, weight):
    client.post("/train/start", data={"from": "exercise", "slug": "barbell-bench-press"})
    page = client.get("/train/session").get_data(as_text=True)
    key = re.search(r'name="key" value="(\w+)"', page).group(1)
    for row in "012":
        client.post(
            "/train/set",
            data={"key": key, "row": row, "weight": weight, "reps": 8, "action": "done"},
        )
    client.post("/train/finish")


def test_the_page(library, client):
    # Nothing finished: it opens on what they can start, and Progress says what it's for.
    assert "Start an empty workout" in client.get("/train").get_data(as_text=True)
    assert "Finish a workout and this page" in client.get("/train?tab=progress").get_data(
        as_text=True
    )
    _finish(client, "135")
    _finish(client, "145")
    page = client.get("/train").get_data(as_text=True)
    assert 'id="calendar"' in page and "1 workout day<" in page and "/train/history/" in page
    assert 'class="is-l2"' in page and "Not trained in 7 days" in page and "hamstrings" in page
    assert "145 lb × 8" in page and "+10 lb" in page and "Heaviest yet" in page
    assert re.search(r"<dt>Chest</dt><dd>.*?<span>6<", page)
    assert "sets a week" in client.get("/train?tab=progress&span=month").get_data(as_text=True)
    history = client.get("/train?tab=history").get_data(as_text=True)
    assert "Finished workouts" in history and history.count("nfg-train-hist-row") == 2
    assert client.get("/train?tab=progress&month=nonsense&span=x").status_code == 200


def test_it_reads_little(library, client):
    """The database's free plan counts every byte: no weights or notes of old workouts."""
    _finish(client, "135")
    seen = []
    find = type(library.db.training_sessions).find

    def spy(self, *args, **kw):
        if self.name == "training_sessions":
            seen.append(args[1] if len(args) > 1 else None)
        return find(self, *args, **kw)

    type(library.db.training_sessions).find = spy
    try:
        client.get("/train?tab=progress")
    finally:
        type(library.db.training_sessions).find = find
    fields = [set(p or ["everything"]) - {"_id"} for p in seen]
    assert {"local_date", "prs"} in fields and not any("items" in f for f in fields)
    assert fields.count({"everything"}) == 2  # the three workouts at the end; one in progress


def test_the_apps_answer(library, client):
    tok = client.post("/api/v1/auth/guest", json={}).get_json()["token"]
    head = {"Authorization": f"Bearer {tok}"}
    nothing = client.get("/api/v1/progress", headers=head).get_json()
    assert nothing["total"] == 0 and nothing["days"] == {} and nothing["bests"] == []
    today = dt.datetime.utcnow().date().isoformat()
    for weight in ("60", "65"):
        start = {"from": "exercise", "slug": "barbell-bench-press", "date": today}
        w = client.post("/api/v1/workout/start", json=start, headers=head).get_json()["workout"]
        for row in range(3):
            ticked = {"wid": w["id"], "key": w["items"][0]["key"], "row": row, "done": True}
            ticked.update(weight=weight, reps="5", units="metric")
            assert client.post("/api/v1/workout/sets", json=ticked, headers=head).status_code == 200
        client.post("/api/v1/workout/finish", json={"wid": w["id"]}, headers=head)
    got = client.get(f"/api/v1/progress?units=metric&date={today}", headers=head).get_json()
    assert got["total"] == 2 and list(got["days"]) == [today] and got["weeks_in_a_row"] == 1
    assert got["muscles"]["week"]["levels"]["chest"] == 2
    best = got["bests"][0]
    assert best["text"] == "65 kg × 5" and best["gain"] == "+5 kg"
    assert best["exercise"]["slug"] == "barbell-bench-press" and best["exercise"]["art"]
    assert client.get("/api/v1/progress").status_code == 401
    assert tr.PR_TYPES["heaviest"] == best["label"]
