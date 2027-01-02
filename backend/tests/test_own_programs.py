"""Build your own program: the plan it makes, the pages, and the app's API."""

import datetime as dt
import re
from urllib.parse import parse_qs, urlparse

import own_programs as own
import program_content as pc
import progression
import pytest
import session_content
import taxonomy as tx
import training as tr
from test_api_part2 import _auth, _guest, content, synced  # noqa: F401 (fixtures)

LEVELS = ("beginner", "intermediate", "advanced")
WEEK = {"d0": "session:push", "d1": "session:pull", "d3": "session:lower"}


@pytest.fixture(scope="module")
def docs(content):  # noqa: F811
    return {e["slug"]: e for e in content[0] if e.get("status") != "draft"}


def _day(docs, preset, level, env="gym", weekday=0):
    built = session_content.build(
        tx.SESSION_PRESETS[preset], level, env, list(docs.values()), list(docs.values())
    )
    items = own.items_of(tr.items_from_session({"main": built["main"]}), docs)
    return {"weekday": weekday, "name": preset.title(), "kind": preset, "items": items}


# --------------------------------------------------------------------------
# The plan
# --------------------------------------------------------------------------
def test_a_day_is_a_short_text_both_ways():
    for text in (
        "session:push",
        "session:push-chest:home",
        "mix:chest.back",
        "mix:biceps:gym",
        "saved:0123456789abcdef01234567",
        "keep:full-2",
        "pick::push-up.plank",
        "pick:session~push~home:push-up",
        "pick:keep~push:push-up.dip",
    ):
        assert own.token_of(own.parse_token(text)) == text
    for text in (
        "",
        None,
        "rest",
        "session:",
        "saved:1",
        "pick::",
        "mix:<b>",
        "keep:A",
        "x" * 5000,
    ):
        assert own.parse_token(text) is None
    many = ".".join(f"move-{i}" for i in range(40))
    assert len(own.parse_token(f"pick::{many}")["slugs"]) == own.MAX_DAY_ITEMS


@pytest.mark.parametrize("weeks", own.WEEKS)
def test_every_week_has_one_stage_and_the_last_one_is_easy(weeks):
    numbers = [n for _, span in own.STAGES[weeks] for n in span]
    assert numbers == list(range(1, weeks + 1))
    assert own.stage_of(weeks, weeks) == "easy"
    hard = 0
    for n in numbers:  # an easier week at least every 8
        hard = 0 if own.stage_of(weeks, n) == "easy" else hard + 1
        assert hard < 8
    for goal in own.GOALS:
        for level in LEVELS:
            phases = own.phases(goal, level, weeks)
            assert [p["weeks"][0] for p in phases] == sorted(p["weeks"][0] for p in phases)
            assert progression.is_easy_phase(phases[-1]["name"])
            assert not any(progression.is_easy_phase(p["name"]) for p in phases[:2])
            assert own.rules(goal, level)


@pytest.mark.parametrize("goal", own.GOALS)
@pytest.mark.parametrize("level", LEVELS)
def test_our_sessions_make_a_good_week(docs, goal, level):
    week = [_day(docs, p, level, weekday=i * 2) for i, p in enumerate(("push", "pull", "lower"))]
    planned = [dict(d, trains=own.trains(d["items"], docs)) for d in week]
    for stage in (0, 1, 2, "easy"):
        rows = [own.day_plan(d, docs, stage, goal, level) for d in week]
        minutes = [pc.estimate_minutes(r) for r in rows]
        assert all(20 <= m <= 80 for m in minutes), (stage, minutes)
    normal = [r for d in week for r in own.day_plan(d, docs, 1, goal, level)]
    sets = own.weekly_sets(normal, docs)
    assert all(own.ENOUGH <= sets[a] <= own.PLENTY for a in own.BIG), sets
    assert "balanced" in own.tip(planned, sets)
    easy = [r for d in week for r in own.day_plan(d, docs, "easy", goal, level)]
    assert sum(r["sets"] for r in easy) < sum(r["sets"] for r in normal)


def test_sets_and_reps_follow_the_goal_and_the_kind_of_move(docs):
    push = _day(docs, "push", "intermediate")
    by = {it["slug"]: it for it in push["items"]}
    assert [it["role"] for it in push["items"]].count("main") == own.MAIN_LIFTS
    bench, raise_, pull = (
        by["barbell-bench-press"],
        by["cable-lateral-raise"],
        by["cable-rope-face-pull"],
    )

    def dose(item, stage, goal="build_muscle"):
        return own.dose(item, docs[item["slug"]], stage, goal, "intermediate")

    assert [dose(bench, s)[:2] for s in (0, 1, 2)] == [(3, "10–12"), (3, "8–10"), (4, "6–8")]
    assert dose(bench, 2, "strength") == (5, "4–5", "3 min")
    assert dose(bench, "easy", "strength")[0] == 2
    assert dose(raise_, 1)[1] == "10–15 each side"
    assert dose(pull, 1)[1] == "15–20"  # picked for high reps: it keeps them
    # A dumbbell isn't made for sets of four, and body weight can't get heavier.
    home = _day(docs, "push", "intermediate", "hybrid")["items"][0]
    assert home["slug"] == "dumbbell-bench-press"
    assert dose(home, 2, "strength")[:2] == (5, "6–8")
    chin = _day(docs, "pull", "intermediate")["items"][0]
    assert chin["slug"] == "pull-up" and dose(chin, 2, "strength")[1] == chin["reps"]
    plank = {"slug": "plank", "sets": 3, "reps": "30–45 s", "rest": "45s", "role": "accessory"}
    assert dose(plank, 2)[1:] == ("30–45 s", "45s")
    stretch = _day(docs, "stretch", "intermediate")["items"][0]
    assert dose(stretch, "easy") == (stretch["sets"], stretch["reps"], stretch["rest"])
    assert own.minutes_of("stretch", _day(docs, "stretch", "intermediate")["items"]) < 20
    mine = dict(bench, sets=5, reps="5", rest="3 min", fixed=True)  # their own workout
    assert dose(mine, 1) == (5, "5", "3 min") and dose(mine, "easy") == (3, "5", "3 min")


def test_the_word_for_a_day(docs):
    def kind(*presets):
        items = [it for p in presets for it in _day(docs, p, "intermediate")["items"]]
        return own.kind_of(items, docs)

    assert [kind(p) for p in ("push", "pull", "lower", "arms", "core", "stretch")] == [
        "push",
        "pull",
        "lower",
        "arms",
        "core",
        "stretch",
    ]
    assert kind("push", "pull") == "upper" and kind("push", "pull", "lower") == "full"
    assert own.kind_of([], docs) == "day"
    assert own.new_key("push", {"push", "push-2"}) == "push-3"


def test_the_tip_says_the_one_thing_worth_changing():
    def tip(days, **sets):
        base = {"Chest": 12, "Back": 12, "Legs": 12, "Shoulders": 8, "Arms": 8}
        week = [{"weekday": i, "name": n.title(), "trains": [n]} for i, n in days]
        return own.tip(week, {**base, **sets})

    ppl = [(0, "push"), (2, "pull"), (4, "lower")]
    assert "Tap a day" in tip([])
    assert (
        tip(ppl[:1], Back=0, Legs=0)
        == "Nothing trains your back or legs yet. Add Pull and Lower days."
    )
    assert "Add a Lower day." in tip(ppl[:2], Legs=0)
    assert "balanced" in tip(ppl)
    assert "no rest day" in tip([(i, "core") for i in range(7)])
    assert "Sunday and Monday train the same" in tip([(0, "push"), (3, "pull"), (6, "push")])
    assert "36 sets a week" in tip(ppl, Back=36)
    assert tip(ppl, Legs=5) == "Legs get the least. A second Lower day would even it out."
    assert "One more Push day" in tip(ppl + [(5, "push")], Chest=5)
    assert "A Push day would" in tip([(0, "pull"), (3, "lower")], Chest=3)


def test_a_change_starts_in_the_week_they_are_in():
    def day(key, weekday=0):
        return {"key": key, "weekday": weekday, "name": key, "kind": "push", "items": []}

    doc = {"weeks": 8, "versions": []}
    new = [{"weekday": 0, "name": "Push", "kind": "push", "items": []}, day("pull", 1)]
    own.set_days(doc, new)
    assert [d["key"] for d in own.days_in(doc, 8)] == ["push", "pull"]
    own.set_days(
        doc, [day("pull", 1), {"weekday": 4, "name": "Push", "kind": "push", "items": []}], 3
    )
    assert [d["key"] for d in own.days_in(doc, 2)] == ["push", "pull"]
    assert [d["key"] for d in own.days_in(doc, 3)] == ["pull", "push-2"]  # never a used key
    own.set_days(doc, [day("pull", 1)], 3)
    assert [v["from"] for v in doc["versions"]] == [1, 3]
    own.set_days(doc, [day("pull", 1)], 1)
    assert [v["from"] for v in doc["versions"]] == [1]
    assert own.week_now(doc, {1: {"pull"}, 2: {"pull"}}) == 3
    assert own.week_now(doc, {n: {"pull"} for n in range(1, 9)}) == 9


# --------------------------------------------------------------------------
# The website
# --------------------------------------------------------------------------
def _save(client, **form):
    resp = client.post("/programs/build/save", data=form or WEEK)
    assert resp.status_code == 302, resp.status_code
    return resp.headers["Location"]


def _mine(app):
    return list(app.db.own_programs.find())


def _tick(client, slug, week, key):
    form = {"level": "beginner", "env": "gym", "day_key": key}
    return client.post(f"/programs/{slug}/week/{week}/day-status", data=form)


def test_build_save_and_train_it(client, synced):  # noqa: F811
    page = client.get("/programs").get_data(as_text=True)
    assert "What do you want to build?" in page and "/programs/build" in page
    empty = client.get("/programs/build").get_data(as_text=True)
    assert empty.count("+ Add") == 7 and "Tap a day" in empty and " disabled>" in empty
    page = client.get("/programs/build", query_string=WEEK).get_data(as_text=True)
    assert "3 days" in page and page.count("+ Add") == 4 and "balanced" in page
    assert not _mine(synced)  # nothing is saved by looking

    url = _save(client, title="  Winter   plan ", goal="strength", weeks="12", **WEEK)
    doc = _mine(synced)[0]
    assert (doc["title"], doc["goal"], doc["weeks"]) == ("Winter plan", "strength", 12)
    assert f"/programs/{doc['slug']}/week/1" in url and "day=push" in url
    day = client.get(url).get_data(as_text=True)
    assert "Barbell Bench Press" in day and "Start workout" in day and "Monday" in day
    page = client.get(f"/programs/{doc['slug']}").get_data(as_text=True)
    for text in ("Winter plan", "Your own program", "12 weeks", "Easy week", "Edit", "Thursday"):
        assert text in page, text
    assert "/favorite" not in page
    index = client.get("/programs").get_data(as_text=True)
    assert "Your Own" in index and "Winter plan" in index
    assert 'aria-label="A week: Push' in index  # its poster

    # Start it from its day, finish it, and the next day is up.
    form = {"from": "program", "hub": doc["slug"], "week": "1", "day": "push"}
    client.post("/train/start", data=form)
    w = synced.db.training_sessions.find_one({"status": "active"})
    assert w["source"]["key"] == f"program:{doc['slug']}:1:push"
    client.post(
        "/train/set",
        data={"key": w["items"][0]["key"], "row": "0", "weight": "100", "reps": "8", "done": "1"},
    )
    client.post("/train/finish")
    row = synced.db.program_day_progress.find_one()
    assert (row["hub_slug"], row["track_slug"], row["day_key"]) == (doc["slug"],) * 2 + ("push",)
    home = client.get("/").get_data(as_text=True)
    assert "Winter plan" in home and "Pull" in home
    index = client.get("/programs").get_data(as_text=True)
    row = index[index.index(">Your Own<") :]
    assert "Winter plan" in row and "Week 1 · Pull" in row
    assert row.index("Winter plan") < row.index(">Programs<")


def test_a_week_opens_the_next_and_the_plan_gets_heavier(client, synced):  # noqa: F811
    _save(client)
    slug = _mine(synced)[0]["slug"]
    locked = client.get(f"/programs/{slug}/week/2?level=beginner&env=gym")
    assert locked.status_code == 302
    for key in ("push", "pull", "lower"):
        _tick(client, slug, 1, key)
    assert synced.db.program_week_progress.count_documents({"track_slug": slug}) == 1
    assert client.get(f"/programs/{slug}/week/2?level=beginner&env=gym").status_code == 200
    doc = _mine(synced)[0]
    with synced.app.test_request_context("/"):
        plan = own.plan(doc, {d["slug"]: d for d in synced._public_library()})
    first, later, last = (plan[i]["days"][0]["items"][0] for i in (0, 3, 7))
    assert (first["sets"], later["sets"], last["sets"]) == (2, 3, 2)
    assert plan[7]["title"] == "Easy week"


def test_change_it_halfway_and_the_past_stays(client, synced):  # noqa: F811
    _save(client)
    slug = _mine(synced)[0]["slug"]
    for key in ("push", "pull", "lower"):
        _tick(client, slug, 1, key)
    _tick(client, slug, 2, "push")
    page = client.get(f"/programs/build?of={slug}").get_data(as_text=True)
    assert "You're in week 2" in page and "Save changes" in page and "Delete this program" in page
    # Pull becomes arms, one more day, and Monday loses its first exercise but stays Monday.
    push = _mine(synced)[0]["versions"][0]["days"][0]["items"]
    less = "pick:keep~push:" + ".".join(it["slug"] for it in push[1:])
    url = _save(client, of=slug, d0=less, d1="session:arms", d5="session:push")
    assert url.endswith(f"/programs/{slug}")
    doc = _mine(synced)[0]
    assert len(_mine(synced)) == 1 and [v["from"] for v in doc["versions"]] == [1, 2]
    assert [d["key"] for d in own.days_in(doc, 1)] == ["push", "pull", "lower"]
    now = own.days_in(doc, 2)
    assert [d["key"] for d in now] == ["push", "arms", "lower", "push-2"]
    assert len(now[0]["items"]) == len(push) - 1
    page = client.get(f"/programs/{slug}").get_data(as_text=True)
    assert "4 of 31 days" in page and "Arms" in page  # 3 days in week 1, 4 in the seven others
    assert "Day 2" in page

    warn = _save(client, of=slug, weeks="4")  # shorter is fine while there's room
    assert warn.endswith(slug) and _mine(synced)[0]["weeks"] == 4


def test_not_shorter_than_where_they_are_and_a_new_round_when_done(client, synced):  # noqa: F811
    _save(client, d0="session:push")
    slug = _mine(synced)[0]["slug"]
    for week in range(1, 6):
        _tick(client, slug, week, "push")
    assert "/programs/build" in _save(client, of=slug, weeks="4")
    assert "in week 6 already" in client.get("/programs/build").get_data(as_text=True)
    for week in range(6, 9):
        _tick(client, slug, week, "push")
    assert "Plan complete" in client.get(f"/programs/{slug}").get_data(as_text=True)
    _save(client, of=slug, weeks="12")  # four more weeks
    assert "8 of 12 days" in client.get(f"/programs/{slug}").get_data(as_text=True)
    for week in range(9, 13):
        _tick(client, slug, week, "push")
    _save(client, of=slug, d2="session:pull")  # finished: this is the next round
    assert synced.db.program_day_progress.count_documents({"track_slug": slug}) == 0
    assert [v["from"] for v in _mine(synced)[0]["versions"]] == [1]


def test_mix_pick_and_saved_days(client, synced):  # noqa: F811
    mix = client.get("/programs/build/mix?day=4").get_data(as_text=True)
    assert "Mix for Friday" in mix and "Start workout" not in mix
    mix = client.get("/programs/build/mix?day=4&g=chest.back&d0=session:push").get_data(
        as_text=True
    )
    assert "Add to Friday" in mix
    add = re.search(r'nfg-start" href="([^"]+)"', mix).group(1)
    got = parse_qs(urlparse(add.replace("&amp;", "&")).query)
    assert got["d4"] == ["mix:chest.back"] and got["d0"] == ["session:push"]
    page = client.get(add.replace("&amp;", "&")).get_data(as_text=True)
    assert "Chest + Back" in page and "2 days" in page

    pick = client.get("/programs/build/pick?day=5&q=squat").get_data(as_text=True)
    assert "Goblet Squat" in pick and "pick::goblet-squat" in pick and "Back to your week" in pick
    pick = client.get("/programs/build/pick?day=5&g=chest&d5=pick::goblet-squat")
    pick = pick.get_data(as_text=True)
    assert "Done · 1 exercise" in pick and "pick::goblet-squat.barbell-bench-press" in pick
    for bad in ("/programs/build/pick", "/programs/build/mix?day=9", "/programs/build?of=mine-x"):
        assert client.get(bad).status_code == 404, bad

    form = {"what": "source", "from": "session", "p": "pull", "level": "beginner", "env": "gym"}
    client.post("/train/save", data=form)
    saved = synced.db.saved_workouts.find_one()
    synced.db.saved_workouts.update_one(
        {"_id": saved["_id"]},
        {"$set": {"title": "Old school", "items.0.sets": 6, "items.0.reps": "4"}},
    )
    sheet = client.get("/programs/build").get_data(as_text=True)
    assert "Old school" in sheet and f"saved:{saved['_id']}" in sheet
    _save(client, d0=f"saved:{saved['_id']}", d3="pick::goblet-squat.leg-press.plank")
    first, second = own.days_in(_mine(synced)[0], 1)
    assert (first["name"], first["key"]) == ("Old school", "pull")
    assert first["items"][0]["fixed"] and first["items"][0]["sets"] == 6
    assert (second["name"], second["key"]) == ("Lower", "lower")
    client.post(f"/train/workouts/{saved['_id']}/delete")  # the program keeps its copy
    page = client.get(f"/programs/{_mine(synced)[0]['slug']}").get_data(as_text=True)
    assert "Old school" in page


def test_junk_is_rest_and_an_empty_week_is_not_saved(client, synced):  # noqa: F811
    junk = {"d0": "session:nope", "d1": "<script>", "d2": "mix:nothing", "d3": "keep:push"}
    page = client.get("/programs/build", query_string=dict(junk, goal="x", weeks="99", env="moon"))
    page = page.get_data(as_text=True)
    assert page.count("+ Add") == 7 and "<script>&" not in page
    assert "/programs/build" in _save(client, **junk)
    assert "Add at least one day" in client.get("/programs/build").get_data(as_text=True)
    assert not _mine(synced)


def test_names_and_the_limit(client, synced, monkeypatch):  # noqa: F811
    for _ in range(3):
        _save(client)
    assert sorted(d["title"] for d in _mine(synced)) == [
        "My program",
        "My program 2",
        "My program 3",
    ]
    monkeypatch.setattr(own, "MAX_OWN", 3)
    assert "/programs/build" in _save(client)
    assert len(_mine(synced)) == 3


def test_nobody_else_sees_it_and_it_moves_to_the_account(client, synced):  # noqa: F811
    _save(client, title="Secret plan", **WEEK)
    slug = _mine(synced)[0]["slug"]
    _tick(client, slug, 1, "push")
    other = synced.app.test_client()
    for path in (f"/programs/{slug}", f"/programs/{slug}/week/1", f"/programs/build?of={slug}"):
        assert other.get(path).status_code == 404, path
    assert "Secret plan" not in other.get("/programs").get_data(as_text=True)
    assert "Secret plan" not in other.get("/search?q=secret").get_data(as_text=True)
    assert "Secret plan" in client.get("/search?q=secret").get_data(as_text=True)
    other.post("/programs/build/delete", data={"of": slug})
    assert other.post("/programs/build/save", data={"of": slug, **WEEK}).status_code == 404
    assert _mine(synced)

    form = {"username": "builder", "email": "builder@example.com", "password": "maple-wagon-9"}
    client.post("/account/register", data=dict(form, confirm_password="maple-wagon-9"))
    owner = _mine(synced)[0]["viewer_id"]
    assert owner.startswith("user:")
    assert "Secret plan" in client.get("/account").get_data(as_text=True)
    assert "1 of" in client.get(f"/programs/{slug}").get_data(as_text=True)
    assert "Secret plan" in client.get("/account/export").get_data(as_text=True)
    client.post("/programs/build/delete", data={"of": slug})
    assert not _mine(synced) and not synced.db.program_day_progress.count_documents({})
    assert "Programs" in client.get("/programs").get_data(as_text=True)


def test_it_is_in_what_an_account_deletes(synced):  # noqa: F811
    assert "own_programs" in synced.VIEWER_COLLECTIONS
    synced.db.own_programs.insert_one({"viewer_id": "user:1", "slug": "mine-1"})
    synced._delete_viewer_data("user:1")
    assert not _mine(synced)


# --------------------------------------------------------------------------
# The app
# --------------------------------------------------------------------------
def _post(client, h, path, body, status=200):
    resp = client.post("/api/v1" + path, json=body, headers=h)
    assert resp.status_code == status, resp.get_json()
    return resp.get_json()


def test_the_app_builds_the_same(client, synced):  # noqa: F811
    h = _guest(client)
    start = {"level": "intermediate", "env": "gym"}
    empty = _post(client, h, "/own/check", start)
    assert empty["title"] == "My program" and empty["count"] == 0 and len(empty["days"]) == 7
    view = _post(client, h, "/own/check", {**start, **WEEK, "weeks": 4})
    push = view["days"][0]["day"]
    assert (push["name"], push["base"], push["token"]) == ("Push", "session~push", "session:push")
    assert push["items"][0]["works"]["primary"] and push["items"][0]["group"]["label"] == "Chest"
    assert view["days"][2]["day"] is None and view["weeks"] == 4 and view["level"] == "intermediate"
    assert [a["label"] for a in view["sets"]] == list(own.AREAS)
    assert not _mine(synced)

    made = _post(client, h, "/own", {**start, **WEEK, "title": "Mine"}, 201)
    listed = client.get("/api/v1/programs", headers=h).get_json()["items"]
    card = next(p for p in listed if p["slug"] == made["slug"])
    assert card["own"] and card["title"] == "Mine" and card["facts"][0] == "3 days a week"
    assert not any(p["own"] for p in listed if p is not card)
    program = client.get(f"/api/v1/programs/{made['slug']}", headers=h).get_json()
    assert program["own"] and program["next"]["key"] == "push" and len(program["weeks"]) == 8
    path = f"/programs/{made['slug']}/weeks/1/days/push"
    day = client.get("/api/v1" + path, headers=h).get_json()
    assert day["items"][0]["sets"] == "3" and day["train_key"].startswith(f"program:{made['slug']}")
    _post(client, h, path, {"done": True})
    listed = client.get("/api/v1/programs", headers=h).get_json()["items"]
    coming = next(p for p in listed if p["slug"] == made["slug"])["progress"]["next"]
    assert (coming["name"], coming["weekday"], coming["split"]) == ("Pull", 1, "pull")

    again = _post(client, h, "/own/check", {"of": made["slug"]})
    assert again["from_week"] == 1 and again["days"][0]["day"]["token"] == "keep:push"
    changed = _post(client, h, "/own", {"of": made["slug"], "d3": "", "goal": "lose_fat"})
    first = {"level": "intermediate", "env": "gym", "day": "push"}
    assert changed == {"slug": made["slug"], "first": first} == made
    assert len(own.days_in(_mine(synced)[0], 1)) == 2
    problem = _post(client, h, "/own", dict.fromkeys(("d0", "d1"), "") | {"of": made["slug"]}, 400)
    assert problem["error"]["message"] == "Add at least one day first."

    _post(client, _guest(client), "/own/check", {"of": made["slug"]}, 404)
    gone = client.delete(f"/api/v1/own/{made['slug']}", headers=_guest(client)).get_json()
    assert gone == {"deleted": False}
    assert client.delete(f"/api/v1/own/{made['slug']}", headers=h).get_json() == {"deleted": True}
    assert client.get(f"/api/v1/programs/{made['slug']}", headers=h).status_code == 404


def test_home_says_which_day_it_was_planned_for():
    import next_up

    assert next_up.planned(None, dt.date(2027, 1, 1)) == ""
