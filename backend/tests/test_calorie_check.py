"""The weekly check: calories that follow what the scale says (calorie_check.py)."""

import datetime as dt

import calorie_check as cc
import macros as mx
import nutrition
import pytest

TODAY = dt.date(2027, 3, 31)  # a Wednesday; the check is as of Monday the 29th
DAYS = [TODAY - dt.timedelta(days=i) for i in range(70, -1, -1)]
PROFILE = {
    "units": "imperial",
    "sex": "male",
    "age": 30,
    "height_cm": 180,
    "weight_kg": 85.0,
    "activity": "moderate",
    "goal": "cut",
    "created_at": dt.datetime(2026, 11, 1),
}


def life(burns, eats=None, every=1, start_kg=85.0, wobble=0.0, log=True, **profile):
    """Ten weeks of someone who burns `burns` more than the formula says: profile, weigh-ins
    and what they ate."""
    who = dict(PROFILE, weight_kg=start_kg, **profile)
    real = mx.tdee(dict(who, burn_adjust=0), start_kg) + burns
    ate = eats or mx.targets(who)["kcal"]
    kg, weights, eaten = start_kg, [], {}
    for i, day in enumerate(DAYS):
        if i % every == 0:
            off = wobble * (1 if i // every % 2 else -1)
            weights.append({"date": day.isoformat(), "weight_kg": round(kg + off, 2)})
        if log:
            eaten[day.isoformat()] = {"kcal": ate}
        kg += (ate - real) / mx.KCAL_PER_KG
    who["weight_kg"] = weights[-1]["weight_kg"]
    return who, weights, eaten


def test_someone_who_burns_less_gets_less():
    who, weights, eaten = life(-450)
    got = cc.check(who, weights, eaten, TODAY)
    assert got["state"] == "change"
    assert got["adjust"] == -200  # a step at a time
    now, new = got["now"], got["new"]
    assert now["kcal"] - new["kcal"] == pytest.approx(160, abs=10)  # 20% off, like the target
    assert new["protein"] == now["protein"]  # what's left of the muscle keeps its protein
    assert new["carbs"] < now["carbs"] and new["fat"] < now["fat"]
    # Used, and a week on: the rest, and then it settles.
    who["burn_adjust"] = -200
    got = cc.check(who, weights, eaten, TODAY)
    assert got["state"] == "change" and got["adjust"] == -400
    who["burn_adjust"] = got["adjust"]
    assert cc.check(who, weights, eaten, TODAY)["state"] == "steady"


def test_someone_who_burns_more_gets_more():
    for goal in ("cut", "maintain", "bulk"):
        got = cc.check(*life(300, goal=goal), TODAY)
        assert got["state"] == "change" and got["new"]["kcal"] > got["now"]["kcal"], goal


def test_the_formula_was_right():
    got = cc.check(*life(0), TODAY)
    assert got["state"] == "steady" and got["ate"] is None
    assert got["rate"] == pytest.approx(got["expected"], abs=0.05) and got["rate"] < 0
    assert cc.note(got, "imperial").startswith("Down 1.")


def test_eating_over_the_target_isnt_a_slow_body():
    """Not losing because they ate more than planned: the target isn't the problem."""
    over = mx.targets(PROFILE)["kcal"] + 500
    got = cc.check(*life(0, eats=over), TODAY)
    assert got["state"] == "steady" and got["ate"] == pytest.approx(over, abs=10)
    assert f"fits the {got['ate']:,} kcal a day you ate" in cc.note(got, "imperial")


def test_without_a_log_it_assumes_the_target_and_says_so():
    who, weights, _ = life(-900, log=False)
    got = cc.check(who, weights, {}, TODAY)
    assert got["state"] == "change" and not got["by_log"]
    text = cc.card(got, "imperial")["text"]
    assert "You logged 0 of 56 days" in text and "keep what you have" in text
    # And it goes less far on it.
    formula = mx.tdee(dict(who, burn_adjust=0), 85)
    for _ in range(6):
        who["burn_adjust"] = got.get("adjust", who.get("burn_adjust"))
        got = cc.check(who, weights, {}, TODAY)
    assert who["burn_adjust"] >= -0.16 * formula


def test_half_a_day_logged_isnt_a_day():
    who, weights, eaten = life(0)
    for i, day in enumerate(sorted(eaten)):
        if i % 3 == 0:
            eaten[day] = {"kcal": 300}  # only breakfast
    assert cc.check(who, weights, eaten, TODAY)["state"] == "steady"


def test_a_few_weeks_count_for_less_than_eight():
    who, weights, eaten = life(-250)
    assert cc.check(who, weights, eaten, TODAY)["state"] == "change"
    got = cc.check(who, weights[-18:], eaten, TODAY)
    assert (got["state"], got["why"]) == ("steady", "unsure")
    note = cc.note(got, "imperial")
    assert "was expected. That can still be water and salt" in note


def test_it_waits_for_enough_weigh_ins():
    who, weights, eaten = life(-350)
    assert cc.check(who, [], eaten, TODAY) == {
        "state": "waiting",
        "more": 4,
        "ready": dt.date(2027, 4, 19),
    }
    got = cc.check(who, weights[-2:], eaten, TODAY)
    assert (got["state"], got["more"]) == ("waiting", 2)
    # Plenty of them, but from the last ten days.
    got = cc.check(who, weights[-10:], eaten, TODAY)
    assert (got["state"], got["more"], got["ready"]) == ("waiting", 0, dt.date(2027, 4, 12))
    # Stopped weighing three weeks ago.
    got = cc.check(who, weights[:-21], eaten, TODAY)
    assert (got["state"], got["more"]) == ("waiting", 1)
    assert "weigh in once more" in cc.note(got, "imperial")


def test_a_new_goal_starts_over():
    who, weights, eaten = life(-350)
    who["plan"] = [
        {"from": "2027-01-01", "goal": "bulk", "kcal": 3000},
        {"from": "2027-03-20", "goal": "cut", "kcal": 2200},
    ]
    assert cc.check(who, weights, eaten, TODAY)["state"] == "waiting"
    who["plan"][1]["from"] = "2027-02-10"
    assert cc.check(who, weights, eaten, TODAY)["state"] == "change"


def test_a_change_of_target_on_the_way_doesnt_matter():
    """No log, 400 kcal less since four weeks: the older target counts for the older days."""
    who = dict(PROFILE)
    real, kg, weights = mx.tdee(who, 85.0), 85.0, []
    now = mx.targets(who)["kcal"]
    who["plan"] = [
        {"from": "2027-01-01", "goal": "cut", "kcal": now + 400},
        {"from": "2027-03-01", "goal": "cut", "kcal": now},
    ]
    for day in DAYS:
        weights.append({"date": day.isoformat(), "weight_kg": round(kg, 2)})
        kg += (now + (400 if day < dt.date(2027, 3, 1) else 0) - real) / mx.KCAL_PER_KG
    assert cc.check(who, weights, {}, TODAY)["state"] == "steady"


def test_an_answer_is_good_for_a_week():
    who, weights, eaten = life(-350)
    who["check_answered"] = "2027-03-29"
    got = cc.check(who, weights, eaten, TODAY)
    assert (got["state"], got["why"]) == ("steady", "answered")
    assert cc.note(got, "imperial").endswith("The next look is on Mon, Apr 5.")
    who["check_answered"] = "2027-03-24"
    assert cc.check(who, weights, eaten, TODAY)["state"] == "change"


def test_the_offer_stays_the_same_all_week():
    who, weights, eaten = life(-350, wobble=0.4)
    offers = set()
    for i in range(3):  # Monday, Tuesday, Wednesday
        day = dt.date(2027, 3, 29) + dt.timedelta(days=i)
        known = [w for w in weights if w["date"] <= day.isoformat()]
        offers.add(cc.check(who, known, eaten, day)["adjust"])
    assert len(offers) == 1


def test_by_hand_is_left_alone_and_floors_hold():
    who, weights, eaten = life(-350)
    who["custom_targets"] = {"cut": {"kcal": 2000, "protein": 180, "carbs": 170, "fat": 60}}
    assert cc.check(who, weights, eaten, TODAY) == {"state": "by_hand"}
    # At the lowest calories the calculator gives there's nothing lower to offer.
    small = dict(sex="female", height_cm=155, activity="sedentary", age=45)
    who, weights, eaten = life(-300, start_kg=50.0, **small)
    assert mx.targets(who)["kcal"] == 1200
    got = cc.check(who, weights, eaten, TODAY)
    assert (got["state"], got["why"]) == ("steady", "lowest")
    assert "as low as it should go" in cc.note(got, "imperial")
    # Nor anyone at the thin end of a healthy weight who's still cutting.
    thin = dict(height_cm=185, activity="very")
    who, weights, eaten = life(-400, start_kg=63.0, **thin)
    got = cc.check(who, weights, eaten, TODAY)
    assert (got["state"], got["why"]) == ("steady", "lowest")


def test_the_plan_remembers_goals_not_browsing():
    monday = dt.date(2027, 3, 1)
    plan = cc.noted(None, "cut", 2200, monday)
    assert plan == [{"from": "2027-03-01", "goal": "cut", "kcal": 2200}]
    later = monday + dt.timedelta(days=9)
    looked = cc.noted(cc.noted(plan, "bulk", 3000, later), "cut", 2210, later)
    assert looked == plan  # a look at another goal, and a weigh-in that moved it by 10
    assert len(cc.noted(plan, "cut", 2050, later)) == 2


def test_a_profile_from_before_the_plan(nfg_app):
    """The first time, the target counts from when they filled in the calculator, so the
    weigh-ins they already have aren't thrown away."""
    db, key = nfg_app.db, "from-before"
    db.macro_profiles.insert_one(dict(PROFILE, viewer_id=key))
    nutrition.log_weight(db, key, "187", "imperial", TODAY.isoformat())
    plan = db.macro_profiles.find_one({"viewer_id": key})["plan"]
    assert [(p["from"], p["goal"]) for p in plan] == [("2026-11-01", "cut")]
    db.macro_profiles.update_one({"viewer_id": key}, {"$unset": {"plan": ""}})
    nutrition.save_goal(db, key, "bulk", TODAY)
    plan = db.macro_profiles.find_one({"viewer_id": key})["plan"]
    assert [(p["from"], p["goal"]) for p in plan] == [
        ("2026-11-01", "cut"),
        ("2027-03-31", "bulk"),
    ]
    nutrition.save_targets(
        db, key, "bulk", {"kcal": 3300, "protein": 170, "carbs": 400, "fat": 90}, TODAY
    )
    plan = db.macro_profiles.find_one({"viewer_id": key})["plan"]
    assert len(plan) == 2 and plan[-1]["kcal"] == 3300
    for name in ("macro_profiles", "weight_log"):
        db[name].delete_many({"viewer_id": key})


def test_the_words():
    card = cc.card(cc.check(*life(-350), TODAY), "imperial")
    assert card["title"] == f"Time for {card['to']:,} kcal a day?"
    assert "Over the last 8 weeks your weight went down" in card["text"]
    assert "lb a week; about" in card["text"] and "You logged" not in card["text"]
    assert card["yes"] == f"Use {card['to']:,}" and card["no"] == f"Keep {card['from']:,}"
    metric = cc.card(cc.check(*life(-350), TODAY), "metric")
    assert " kg a week" in metric["text"]
    still = cc.card(
        cc.check(*life(-500, goal="bulk", eats=mx.tdee(PROFILE) - 500), TODAY), "metric"
    )
    assert still is None or "stayed about the same" in still["text"]


def test_on_the_page(client, nfg_app, monkeypatch):
    """Card, use it, keep it, back to the formula; the app gets the same."""
    db = nfg_app.db
    token = client.post("/api/v1/auth/guest").get_json()["token"]
    auth = {"Authorization": f"Bearer {token}"}
    today = dt.datetime.utcnow().date()
    form = dict(units="imperial", sex="male", age=30, height_ft=5, height_in=11, weight_lb=187)
    client.post(
        "/api/v1/macros/profile", json=dict(form, activity="moderate", goal="cut"), headers=auth
    )
    profile = db.macro_profiles.find_one({"plan": {"$exists": True}})
    key, start = profile["viewer_id"], profile["weight_kg"]
    assert profile["plan"][0]["goal"] == "cut"
    ago = lambda n: (today - dt.timedelta(days=n)).isoformat()  # noqa: E731
    db.macro_profiles.update_one({"viewer_id": key}, {"$set": {"plan.0.from": ago(90)}})
    db.weight_log.delete_many({"viewer_id": key})
    db.weight_log.insert_many(  # hardly a loss, on 20% less
        [{"viewer_id": key, "date": ago(n), "weight_kg": start + n * 0.02} for n in range(0, 64, 2)]
    )
    kcal = mx.targets(profile)["kcal"]
    db.food_log.insert_many(
        [{"viewer_id": key, "date": ago(n), "name": "Day", "kcal": kcal} for n in range(1, 64)]
    )
    day = {"date": today.isoformat()}
    offer = client.get("/api/v1/macros/today", query_string=day, headers=auth).get_json()["check"]
    assert offer["to"] < offer["from"] and offer["adjust"] == -200
    note = client.get("/api/v1/macros/progress", query_string=day, headers=auth).get_json()["check"]
    assert "new target" in note
    # An offer that isn't there any more.
    gone = client.post("/api/v1/macros/check", json=dict(day, use=-500), headers=auth)
    assert gone.status_code == 409
    used = client.post("/api/v1/macros/check", json=dict(day, use=offer["adjust"]), headers=auth)
    assert used.get_json()["targets"]["kcal"] == offer["to"]
    assert used.get_json()["targets"]["adjusted"] == -200
    now = client.get("/api/v1/macros/today", query_string=day, headers=auth).get_json()
    assert now["check"] is None and now["targets"]["kcal"] == offer["to"]
    assert db.macro_profiles.find_one({"viewer_id": key})["plan"][-1]["kcal"] == offer["to"]
    back = client.post("/api/v1/macros/check", json=dict(day, forget=True), headers=auth)
    assert back.get_json()["targets"]["kcal"] == offer["from"]
    # The website, for the same person: the note, the card a week later, and its buttons.
    client.set_cookie("nfg_vid", key)
    html = client.get("/macros?view=weight").get_data(as_text=True)
    assert "nfg-weekly" not in html and "The next look is on" in html
    db.macro_profiles.update_one({"viewer_id": key}, {"$unset": {"check_answered": ""}})
    html = client.get("/macros").get_data(as_text=True)
    assert f"Use {offer['to']:,}" in html and f"Keep {offer['from']:,}" in html
    html = client.post(
        "/macros/check", data={"answer": "use", "adjust": "-200"}, follow_redirects=True
    ).get_data(as_text=True)
    assert f"Your new target: {offer['to']:,} kcal" in html and "nfg-weekly-go" not in html
    assert "200 less than the formula says" in html
    client.post("/macros/check", data={"answer": "forget"})
    assert "burn_adjust" not in db.macro_profiles.find_one({"viewer_id": key})
    db.macro_profiles.update_one({"viewer_id": key}, {"$unset": {"check_answered": ""}})
    client.post("/macros/check", data={"answer": "keep"})
    doc = db.macro_profiles.find_one({"viewer_id": key})
    assert "burn_adjust" not in doc and doc["check_answered"]
    assert "nfg-weekly-go" not in client.get("/macros").get_data(as_text=True)
    # Active in another way: what was learned doesn't fit any more.
    db.macro_profiles.update_one({"viewer_id": key}, {"$set": {"burn_adjust": -150}})
    client.post("/macros/profile", data=dict(form, activity="moderate", goal="cut"))
    assert db.macro_profiles.find_one({"viewer_id": key})["burn_adjust"] == -150
    client.post("/macros/profile", data=dict(form, activity="light", goal="cut"))
    assert "burn_adjust" not in db.macro_profiles.find_one({"viewer_id": key})
    for name in ("macro_profiles", "food_log", "weight_log"):
        db[name].delete_many({"viewer_id": key})
