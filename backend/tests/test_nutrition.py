"""Recipes (content files), the macros maths, the tracker and guest → member moves."""

import copy
import datetime as dt
import re

import macros as mx
import nutrition
import pytest
import recipes_content as rc

GUEST = "guest-macros-1"
NUTRITION_COLLECTIONS = ("macro_profiles", "food_log", "weight_log")

PROFILE_FORM = {
    "units": "imperial",
    "sex": "male",
    "age": "32",
    "height_ft": "5",
    "height_in": "10",
    "weight_lb": "185",
    "activity": "moderate",
    "goal": "cut",
}


@pytest.fixture
def guest(client, nfg_app):
    client.set_cookie("nfg_vid", GUEST)
    yield client
    for name in NUTRITION_COLLECTIONS:
        nfg_app.db[name].delete_many({})


@pytest.fixture
def with_profile(guest):
    resp = guest.post("/macros/profile", data=PROFILE_FORM)
    assert resp.status_code == 302
    return guest


def _today():
    return dt.datetime.utcnow().date()


# --------------------------------------------------------------------------
# Recipe content
# --------------------------------------------------------------------------
def test_every_recipe_loads_with_30g_protein_or_more():
    recipes, foods = rc.load_recipes()
    assert len(recipes) >= 24
    assert {r["meal"] for r in recipes} == set(rc.MEALS)
    for r in recipes:
        assert r["macros"]["protein"] >= rc.MIN_PROTEIN, r["slug"]
        assert r["goals"] and set(r["goals"]) <= set(rc.GOALS)
        assert "high-protein" in r["tags"]


def test_macros_come_from_the_ingredients():
    recipes, foods = rc.load_recipes()
    oats = next(r for r in recipes if r["slug"] == "protein-overnight-oats")
    # 50 g oats + 30 g whey + 100 g yogurt + 150 ml milk + 75 g blueberries + 10 g chia
    protein = (50 * 13.2 + 30 * 80 + 100 * 10.2 + 150 * 3.4 + 75 * 0.7 + 10 * 16.5) / 100
    assert oats["macros"]["protein"] == round(protein)
    assert "vegetarian" in oats["tags"] and "quick" in oats["tags"]
    chili = next(r for r in recipes if r["slug"] == "turkey-black-bean-chili")
    assert "vegetarian" not in chili["tags"] and chili["servings"] == 6


@pytest.mark.parametrize(
    "change, message",
    [
        (
            lambda r: r["ingredients"].append(
                {"amount": 1, "unit": "g", "item": "x", "food": "nope"}
            ),
            "no food",
        ),
        (lambda r: r.update(meal="brunch"), "meal must be"),
        (
            lambda r: r.update(
                ingredients=[{"amount": 50, "unit": "g", "item": "oats", "food": "oats"}]
            ),
            "protein per serving",
        ),
        (
            lambda r: r["ingredients"].append({"amount": 2, "item": "eggs", "food": "egg"}),
            "needs grams",
        ),
        (lambda r: r.update(tags=["keto"]), "unknown tag"),
    ],
)
def test_recipe_validation_catches_mistakes(change, message):
    import yaml

    foods = rc.load_foods()
    raw = yaml.safe_load((rc.RECIPES_DIR / "protein-overnight-oats.yaml").read_text())
    raw = copy.deepcopy(raw)
    change(raw)
    errors = rc.validate_recipe(raw, "protein-overnight-oats.yaml", foods)
    assert any(message in e for e in errors), errors


def test_scaling_keeps_lines_readable():
    assert rc.format_amount(1.5, "tbsp") == "1½"
    assert rc.format_amount(0.25, None) == "¼"
    assert rc.format_amount(452, "g") == "450"
    assert rc.format_amount(2 / 3, "cup") == "⅔"
    egg = {"amount": 2, "item": "large egg|large eggs", "food": "egg", "grams": 100}
    assert rc.ingredient_line(egg)["text"] == "2 large eggs"
    assert rc.ingredient_line(egg, 0.5)["text"] == "1 large egg"
    whey = {"amount": 30, "unit": "g", "item": "whey protein", "food": "whey", "note": "1 scoop"}
    assert rc.ingredient_line(whey)["note"] == "1 scoop"
    assert rc.ingredient_line(whey, 2)["note"] == ""  # "1 scoop" isn't true at 60 g


# --------------------------------------------------------------------------
# Macros maths
# --------------------------------------------------------------------------
def _profile(**over):
    p, errors = mx.parse_profile(dict(PROFILE_FORM, **over))
    assert not errors, errors
    return p


def test_targets_follow_mifflin_st_jeor():
    p = _profile()
    assert p["height_cm"] == pytest.approx(177.8) and p["weight_kg"] == pytest.approx(
        83.91, abs=0.01
    )
    bmr = 10 * p["weight_kg"] + 6.25 * p["height_cm"] - 5 * 32 + 5
    t = mx.targets(p, "maintain")
    assert t["tdee"] == int(round(bmr * 1.55 / 10) * 10)
    cut, bulk = mx.targets(p, "cut"), mx.targets(p, "bulk")
    assert cut["kcal"] == int(round(bmr * 1.55 * 0.8 / 10) * 10)
    assert bulk["kcal"] == int(round(bmr * 1.55 * 1.1 / 10) * 10)
    assert cut["protein"] == round(2.2 * p["weight_kg"])
    for goal_t in (cut, t, bulk):  # the macros add up to the calories
        assert (
            abs(goal_t["protein"] * 4 + goal_t["carbs"] * 4 + goal_t["fat"] * 9 - goal_t["kcal"])
            < 15
        )


def test_targets_stay_sensible_at_the_edges():
    small = _profile(
        sex="female", age="60", height_ft="4", height_in="11", weight_lb="95", activity="sedentary"
    )
    assert mx.targets(small, "cut")["kcal"] >= mx.KCAL_FLOOR["female"]
    big = _profile(weight_lb="400")  # BMI ~57: protein from the weight at BMI 30
    assert mx.targets(big, "cut")["protein"] == round(2.2 * 30 * 1.778**2)


def test_profile_form_errors_and_metric_units():
    _, errors = mx.parse_profile(dict(PROFILE_FORM, age="15", sex="", weight_lb="abc"))
    assert {"age", "sex", "weight"} <= set(errors)
    p, errors = mx.parse_profile(
        {
            "units": "metric",
            "sex": "female",
            "age": "28",
            "height_cm": "165",
            "weight_kg": "62",
            "activity": "light",
        }
    )
    assert not errors and p["goal"] == "maintain" and p["height_cm"] == 165


def test_navy_body_fat_and_entry_parsing():
    p = _profile(waist="36", neck="16")
    assert mx.body_fat(p) == pytest.approx(19.3, abs=0.3)
    assert mx.body_fat(_profile()) is None
    entry, errors = mx.parse_entry({"protein": "30", "carbs": "40", "fat": "10"})
    assert not errors and entry["kcal"] == 370 and entry["name"] == "Quick add"
    assert mx.parse_entry({"kcal": "-5"})[1]
    assert mx.parse_entry({})[1]


def test_history_and_projection():
    p = _profile()
    t = mx.targets(p, "cut")
    today = dt.date(2026, 11, 17)
    on = {"kcal": t["kcal"], "protein": t["protein"], "carbs": 200, "fat": 60}
    off = {"kcal": t["kcal"] + 600, "protein": 100, "carbs": 300, "fat": 90}
    by_date = {"2026-11-16": on, "2026-11-15": on, "2026-11-14": off}
    week = mx.history(by_date, t, today, "week")
    assert len(week["bars"]) == 7 and week["logged_days"] == 3 and week["days_on_target"] == 2
    assert len(mx.history(by_date, t, today, "year")["bars"]) == 52
    assert mx.recent_intake(by_date, today) == pytest.approx((2 * t["kcal"] + t["kcal"] + 600) / 3)
    cut = mx.projection(p, "cut", 12)
    bulk = mx.projection(p, "bulk", 12)
    assert cut["change_kg"] < 0 < bulk["change_kg"] and len(cut["points"]) == 13
    starving = mx.projection(p, "cut", 52, intake_kcal=800)
    assert starving["floor_reached"]  # never projects below a healthy BMI
    floor = 18.5 * 1.778**2
    assert min(pt["weight_kg"] for pt in starving["points"]) >= floor - 0.01


# --------------------------------------------------------------------------
# Pages
# --------------------------------------------------------------------------
def test_recipes_page_lists_and_filters(guest):
    html = guest.get("/recipes").get_data(as_text=True)
    assert "Work out your macros" in html
    assert html.count('class="nfg-rcard"') == len(nutrition.RECIPES)
    dinner = _cards(guest.get("/recipes?meal=dinner").get_data(as_text=True))
    assert "sheet-pan-chicken-fajitas" in dinner and "protein-overnight-oats" not in dinner
    veg = _cards(guest.get("/recipes?tag=vegetarian").get_data(as_text=True))
    assert "peanut-tofu-noodles" in veg and "turkey-black-bean-chili" not in veg


def test_recipe_page_scales_servings(guest):
    html = guest.get("/recipes/chicken-burrito-bowls").get_data(as_text=True)
    assert "600 g" in html and "Add to today" in html and "(about 3 cups)" in html
    double = guest.get("/recipes/chicken-burrito-bowls?servings=8").get_data(as_text=True)
    assert "1200 g" in double or "1,200 g" in double
    assert guest.get("/recipes/not-a-recipe").status_code == 404


def test_macros_starts_with_the_calculator(guest):
    html = guest.get("/macros").get_data(as_text=True)
    assert "Work out my macros" in html and 'name="activity"' in html
    resp = guest.post("/macros/profile", data=dict(PROFILE_FORM, age="12"))
    assert resp.status_code == 400 and "This calculator is for adults" in resp.get_data(
        as_text=True
    )


def test_saving_a_profile_shows_the_tracker(with_profile, nfg_app):
    doc = nfg_app.db.macro_profiles.find_one({"viewer_id": GUEST})
    assert doc["goal"] == "cut" and doc["units"] == "imperial"
    assert nfg_app.db.weight_log.count_documents({"viewer_id": GUEST}) == 1
    html = with_profile.get("/macros").get_data(as_text=True)
    t = mx.targets(doc)
    assert f"of {t['kcal']:,}" in html and "Today's food" in html and "Your numbers" in html
    assert "Recalculate" in html


def test_adding_food_from_a_recipe_and_by_hand(with_profile, nfg_app):
    db = nfg_app.db
    with_profile.post("/macros/log", data={"recipe": "protein-overnight-oats", "servings": "2"})
    with_profile.post(
        "/macros/log", data={"name": "Chicken wrap", "protein": "38", "carbs": "42", "fat": "14"}
    )
    rows = list(db.food_log.find({"viewer_id": GUEST}))
    assert len(rows) == 2 and all(r["date"] == _today().isoformat() for r in rows)
    oats = next(r for r in rows if r.get("recipe_slug"))
    recipe = nutrition.BY_SLUG["protein-overnight-oats"]
    assert oats["protein"] == pytest.approx(recipe["macros_exact"]["protein"] * 2, abs=0.1)
    html = with_profile.get("/macros").get_data(as_text=True)
    assert "Chicken wrap" in html and "Protein Overnight Oats" in html
    # Remove one; someone else's id does nothing.
    wrap = next(r for r in rows if not r.get("recipe_slug"))
    other = db.food_log.insert_one(
        {"viewer_id": "someone-else", "date": "2026-01-01", "name": "x", "kcal": 1}
    )
    with_profile.post(f"/macros/log/{other.inserted_id}/delete")
    with_profile.post(f"/macros/log/{wrap['_id']}/delete")
    assert db.food_log.count_documents({"viewer_id": GUEST}) == 1
    assert db.food_log.count_documents({"viewer_id": "someone-else"}) == 1


def test_day_is_the_viewers_local_date(with_profile, nfg_app):
    tomorrow = (_today() + dt.timedelta(days=1)).isoformat()
    far = (_today() + dt.timedelta(days=5)).isoformat()
    with_profile.post("/macros/log", data={"name": "Late snack", "kcal": "200", "date": tomorrow})
    with_profile.post("/macros/log", data={"name": "Bad date", "kcal": "200", "date": far})
    dates = {r["name"]: r["date"] for r in nfg_app.db.food_log.find({"viewer_id": GUEST})}
    assert dates["Late snack"] == tomorrow  # the browser's date is trusted within a day
    assert dates["Bad date"] != far
    # Time-zone cookie: 14 hours ahead of UTC is tomorrow somewhere for most of the day.
    with_profile.set_cookie("nfg_tzo", "-840")
    html = with_profile.get("/macros").get_data(as_text=True)
    local = (dt.datetime.utcnow() + dt.timedelta(hours=14)).date().isoformat()
    assert f'data-today="{local}"' in html


def test_goal_switch_and_weigh_in(with_profile, nfg_app):
    db = nfg_app.db
    resp = with_profile.post(
        "/macros/goal", data={"goal": "bulk"}, headers={"Accept": "application/json"}
    )
    data = resp.get_json()
    assert data["ok"] and data["targets"]["goal"] == "bulk"
    assert db.macro_profiles.find_one({"viewer_id": GUEST})["goal"] == "bulk"
    with_profile.post("/macros/weight", data={"weight": "180"})
    doc = db.macro_profiles.find_one({"viewer_id": GUEST})
    assert doc["weight_kg"] == pytest.approx(mx.lb_to_kg(180), abs=0.01)
    html = with_profile.get("/macros?view=projection&weeks=26").get_data(as_text=True)
    assert "180 lb" in html and "26 weeks" in html and "bulk target" in html


def test_charts_render_with_history(with_profile, nfg_app):
    db = nfg_app.db
    today = _today()
    for i in range(1, 6):
        db.food_log.insert_one(
            {
                "viewer_id": GUEST,
                "date": (today - dt.timedelta(days=i)).isoformat(),
                "name": "x",
                "kcal": 2100,
                "protein": 180,
                "carbs": 200,
                "fat": 60,
                "created_at": dt.datetime.utcnow(),
            }
        )
    week = with_profile.get("/macros").get_data(as_text=True)
    assert "5 logged days" in week and "nfg-chart-bar" in week and "Show as a table" in week
    month = with_profile.get("/macros?period=month").get_data(as_text=True)
    assert month.count('class="nfg-chart-col') == 30
    proj = with_profile.get("/macros?view=projection").get_data(as_text=True)
    assert "At your logged average" in proj and "2,100" in proj


def test_recipes_page_shows_todays_rings_once_set_up(with_profile):
    with_profile.post("/macros/log", data={"recipe": "berry-protein-smoothie"})
    html = with_profile.get("/recipes").get_data(as_text=True)
    assert "Today · Cut" in html and "Work out your macros" not in html
    page = with_profile.get("/recipes/berry-protein-smoothie").get_data(as_text=True)
    assert "of your protein" in page


def test_guest_macros_move_to_the_account(guest, nfg_app):
    db = nfg_app.db
    guest.post("/macros/profile", data=PROFILE_FORM)
    guest.post("/macros/log", data={"name": "Eggs", "kcal": "300"})
    resp = guest.post(
        "/account/register",
        data={
            "username": "macrofan",
            "email": "macro@example.com",
            "password": "maple-wagon-9",
            "confirm_password": "maple-wagon-9",
        },
    )
    assert resp.status_code == 302
    user = db.users.find_one({"username_lower": "macrofan"})
    member = f"user:{user['_id']}"
    for coll in NUTRITION_COLLECTIONS:
        assert db[coll].count_documents({"viewer_id": GUEST}) == 0, coll
        assert db[coll].count_documents({"viewer_id": member}) == 1, coll
    for coll in NUTRITION_COLLECTIONS:
        db[coll].delete_many({"viewer_id": member})


def test_search_sitemap_and_menu(client):
    html = client.get("/search?q=burrito").get_data(as_text=True)
    assert "/recipes/chicken-burrito-bowls" in html and "g protein" in html
    sitemap = client.get("/sitemap.xml").get_data(as_text=True)
    assert "/recipes/protein-overnight-oats" in sitemap
    home = client.get("/").get_data(as_text=True)
    assert 'href="/macros"' in home  # Macros in the menu


# --------------------------------------------------------------------------
# Targets set by hand (Edit targets)
# --------------------------------------------------------------------------
def test_custom_targets_apply_to_their_goal_only():
    p = _profile()
    calc = mx.targets(p, "cut")
    assert calc["custom"] is False and "calculated" not in calc
    p["custom_targets"] = {"cut": {"kcal": 2300, "protein": 200, "carbs": 220, "fat": 70}}
    t = mx.targets(p, "cut")
    assert t["custom"] and (t["kcal"], t["protein"], t["carbs"], t["fat"]) == (2300, 200, 220, 70)
    assert t["calculated"]["kcal"] == calc["kcal"] and t["tdee"] == calc["tdee"]
    assert mx.targets(p, "bulk")["custom"] is False  # other goals keep the calculator's
    assert mx.calculated_targets(p, "cut")["kcal"] == calc["kcal"]


def test_parse_custom_targets():
    ok, errors = mx.parse_custom_targets(
        {"kcal": "2300", "protein": "200", "carbs": "220", "fat": "70"}
    )
    assert not errors and ok == {"kcal": 2300, "protein": 200, "carbs": 220, "fat": 70}
    worked_out, errors = mx.parse_custom_targets({"protein": "200", "carbs": "200", "fat": "70"})
    assert not errors and worked_out["kcal"] == 2230  # 800 + 800 + 630, to the nearest 10
    _, errors = mx.parse_custom_targets(
        {"kcal": "900", "protein": "100", "carbs": "50", "fat": "20"}
    )
    assert "1,200 kcal" in errors["kcal"]  # no very-low-calorie targets without a professional
    _, errors = mx.parse_custom_targets({"kcal": "2000", "protein": "", "carbs": "x", "fat": "70"})
    assert set(errors) == {"protein", "carbs"}
    _, errors = mx.parse_custom_targets(
        {"kcal": "2000", "protein": "900", "carbs": "1", "fat": "1"}
    )
    assert "protein" in errors


def test_edit_targets_on_the_tracker(with_profile, nfg_app):
    html = with_profile.get("/macros").get_data(as_text=True)
    assert "Edit cut targets" in html and 'action="/macros/targets"' in html
    resp = with_profile.post(
        "/macros/targets",
        data={"goal": "cut", "kcal": "2300", "protein": "200", "carbs": "220", "fat": "70"},
    )
    assert resp.status_code == 302
    doc = nfg_app.db.macro_profiles.find_one({"viewer_id": GUEST})
    assert doc["custom_targets"]["cut"]["kcal"] == 2300
    html = with_profile.get("/macros").get_data(as_text=True)
    assert "of 2,300" in html and "/200" in html and "Custom" in html
    assert '"custom": true' in html  # the goal switch knows (targets JSON)
    # The goal switch answers with that goal's targets; Bulk is still calculated.
    bulk = with_profile.post(
        "/macros/goal", data={"goal": "bulk"}, headers={"Accept": "application/json"}
    ).get_json()
    assert bulk["targets"]["custom"] is False
    with_profile.post("/macros/goal", data={"goal": "cut"})
    # Recalculating keeps targets set by hand.
    with_profile.post("/macros/profile", data=dict(PROFILE_FORM, weight_lb="180"))
    assert "of 2,300" in with_profile.get("/macros").get_data(as_text=True)
    # Back to calculated.
    with_profile.post("/macros/targets", data={"goal": "cut", "action": "reset"})
    doc = nfg_app.db.macro_profiles.find_one({"viewer_id": GUEST})
    assert "cut" not in (doc.get("custom_targets") or {})
    assert "of 2,300" not in with_profile.get("/macros").get_data(as_text=True)


def test_edit_targets_refuses_bad_numbers(with_profile, nfg_app):
    resp = with_profile.post(
        "/macros/targets",
        data={"goal": "cut", "kcal": "800", "protein": "90", "carbs": "40", "fat": "20"},
    )
    assert resp.status_code == 302 and "targets=edit" in resp.headers["Location"]
    assert "custom_targets" not in nfg_app.db.macro_profiles.find_one({"viewer_id": GUEST})
    html = with_profile.get(resp.headers["Location"]).get_data(as_text=True)
    assert (
        "1,200 kcal a day is the lowest target" in html and 'id="targets" data-targets open' in html
    )


def test_edit_targets_needs_a_profile(guest):
    resp = guest.post(
        "/macros/targets", data={"kcal": "2000", "protein": "150", "carbs": "200", "fat": "60"}
    )
    assert resp.status_code == 302 and resp.headers["Location"].endswith("/macros")


def _cards(html):
    """The recipes on the page, in order; those left out are there but hidden."""
    cards = re.findall(r'<a class="nfg-rcard" href="/recipes/([^"]+)"(.*?)>', html, re.S)
    return [slug for slug, rest in cards if not rest.rstrip().endswith("hidden")]


def _numbers(slugs, by):
    return [nutrition.BY_SLUG[s]["numbers"][by] for s in slugs]


def test_recipes_sort_by_any_number_and_show_it(guest):
    every = {r["slug"] for r in nutrition.RECIPES}
    for key, how in rc.SORTS.items():
        html = guest.get(f"/recipes?sort={key}").get_data(as_text=True)
        slugs = _cards(html)
        assert set(slugs) == every
        numbers = _numbers(slugs, how["by"])
        assert numbers == sorted(numbers, reverse=how["down"]), key
        assert f">{numbers[0]}</b><small data-unit>{rc.UNITS[how['by']]}<" in html
        assert f'<option value="{key}" selected>' in html
    lean = nutrition.BY_SLUG[_cards(guest.get("/recipes?sort=lean").get_data(as_text=True))[0]]
    per = lean["macros"]["protein"] * 100 / lean["macros"]["kcal"]
    assert lean["numbers"]["lean"] == round(per, 1)
    # nothing asked, or nonsense: by meal
    assert _cards(guest.get("/recipes?sort=nope").get_data(as_text=True)) == [
        r["slug"] for r in nutrition.RECIPES
    ]


def test_recipes_search_and_filters_add_up(guest):
    eggs = _cards(guest.get("/recipes?q=eggs").get_data(as_text=True))
    assert eggs == _cards(guest.get("/recipes?q=EGG").get_data(as_text=True)) and eggs
    both = _cards(guest.get("/recipes?q=eggs&meal=breakfast&sort=kcal").get_data(as_text=True))
    assert both and set(both) < set(eggs)
    assert {nutrition.BY_SLUG[s]["meal"] for s in both} == {"breakfast"}
    none = guest.get("/recipes?q=zzz").get_data(as_text=True)
    assert _cards(none) == [] and "data-none>" in none
    # every link and the form keep what's on
    html = guest.get("/recipes?q=eggs&meal=breakfast&sort=kcal").get_data(as_text=True)
    assert "/recipes?q=eggs&amp;meal=dinner&amp;sort=kcal" in html
    assert '<input type="hidden" name="meal" value="breakfast">' in html


def test_what_fits_today_needs_targets_and_calories_left(guest):
    assert 'value="fits"' not in guest.get("/recipes").get_data(as_text=True)
    guest.post("/macros/profile", data=PROFILE_FORM)
    html = guest.get("/recipes?sort=fits").get_data(as_text=True)
    assert "kcal left today" in html
    left = int(re.search(r"Fits the ([\d,]+) kcal left", html)[1].replace(",", ""))
    ate = {"name": "Lunch", "kcal": str(left - 450), "date": _today().isoformat()}
    guest.post("/macros/log", data=ate)
    html = guest.get("/recipes?sort=fits").get_data(as_text=True)
    slugs = _cards(html)
    assert "Fits the 450 kcal left today" in html and slugs
    assert max(_numbers(slugs, "kcal")) <= 450
    assert _numbers(slugs, "protein") == sorted(_numbers(slugs, "protein"), reverse=True)
    guest.post("/macros/log", data=dict(ate, kcal="400"))
    assert 'value="fits"' not in guest.get("/recipes").get_data(as_text=True)


# --------------------------------------------------------------------------
# Weigh-ins
# --------------------------------------------------------------------------
def _weigh(db, days):
    """{days ago: kg}"""
    db.weight_log.delete_many({"viewer_id": GUEST})
    db.weight_log.insert_many(
        {
            "viewer_id": GUEST,
            "date": (_today() - dt.timedelta(days=ago)).isoformat(),
            "weight_kg": kg,
        }
        for ago, kg in days.items()
    )


def test_the_trend_smooths_the_daily_ups_and_downs():
    day = dt.date(2026, 12, 1)
    rows = [
        {"date": (day + dt.timedelta(days=i)).isoformat(), "weight_kg": 80 + (1 if i % 2 else -1)}
        for i in range(30)
    ]
    points = mx.weight_trend(rows[::-1])  # any order
    assert [p["date"] for p in points] == [r["date"] for r in rows]
    assert points[0]["trend"] == points[0]["kg"] == 79
    late = [p["trend"] for p in points[-6:]]
    assert max(late) - min(late) < 0.25 and abs(sum(late) / 6 - 80) < 0.15
    # after a long gap the new weight counts for nearly everything
    gap = mx.weight_trend([rows[0], {"date": "2027-06-01", "weight_kg": 70}])
    assert gap[-1]["trend"] == pytest.approx(70, abs=0.01)
    assert mx.weight_change(points[:1], day, 30) is None
    week = mx.weight_change(gap, dt.date(2027, 6, 1), 365)
    assert week["kg"] == pytest.approx(-9, abs=0.01) and week["per_week"] < 0


def test_the_weight_view_shows_logs_and_removes(with_profile, nfg_app):
    page = with_profile.get("/macros?view=weight").get_data(as_text=True)
    assert "Weigh in a few more times" in page and "185.0" in page  # from the calculator
    _weigh(nfg_app.db, {60: 86.0, 40: 85.0, 20: 84.0, 1: 83.0})
    page = with_profile.get("/macros?view=weight").get_data(as_text=True)
    assert "in 59 days, about 0." in page and "Down" in page and "nfg-chart-spot" in page
    assert page.count('class="nfg-chart-spot"') == 4
    month = with_profile.get("/macros?view=weight&period=month").get_data(as_text=True)
    assert month.count('class="nfg-chart-spot"') == 2
    resp = with_profile.post("/macros/weight", data={"weight": "181.4"})
    assert "view=weight" in resp.headers["Location"]
    profile = nfg_app.db.macro_profiles.find_one({"viewer_id": GUEST})
    assert profile["weight_kg"] == pytest.approx(82.28, abs=0.01)
    today = _today().isoformat()
    with_profile.post(f"/macros/weight/{today}/delete")
    assert nfg_app.db.weight_log.count_documents({"viewer_id": GUEST, "date": today}) == 0
    profile = nfg_app.db.macro_profiles.find_one({"viewer_id": GUEST})
    assert profile["weight_kg"] == 83.0  # targets go back to the weigh-in before
    with_profile.post("/macros/weight", data={"weight": "7"})
    assert nfg_app.db.weight_log.count_documents({"viewer_id": GUEST}) == 4


# --------------------------------------------------------------------------
# Hearts
# --------------------------------------------------------------------------
def test_a_recipe_with_a_heart_is_easy_to_find_again(client, nfg_app):
    assert 'data-set="saved"' not in client.get("/recipes").get_data(as_text=True)
    slug = nutrition.RECIPES[5]["slug"]
    page = client.get(f"/recipes/{slug}").get_data(as_text=True)
    assert 'aria-pressed="false"' in page
    client.post(f"/favorites/recipe/{slug}/toggle", data={"next": f"/recipes/{slug}"})
    assert 'aria-pressed="true"' in client.get(f"/recipes/{slug}").get_data(as_text=True)
    page = client.get("/recipes?saved=1").get_data(as_text=True)
    assert _cards(page) == [slug]
    assert client.post("/favorites/recipe/nope/toggle").status_code == 404
    client.post(f"/favorites/recipe/{slug}/toggle")
    page = client.get("/recipes?saved=1").get_data(as_text=True)  # none left: no filter
    assert len(_cards(page)) == len(nutrition.RECIPES)


def test_the_app_has_the_same_hearts(client, nfg_app):
    token = client.post("/api/v1/auth/guest").get_json()["token"]
    h, slug = {"Authorization": f"Bearer {token}"}, nutrition.RECIPES[0]["slug"]
    assert client.get("/api/v1/saved", headers=h).get_json()["recipes"] == []
    assert client.post(f"/api/v1/saved/recipes/{slug}", json={"on": True}, headers=h).get_json()[
        "on"
    ]
    assert client.get("/api/v1/saved", headers=h).get_json()["recipes"] == [slug]
    assert (
        client.post("/api/v1/saved/recipes/nope", json={"on": True}, headers=h).status_code == 404
    )


def test_the_rings_open_a_pop_up_that_logs_grams(with_profile, nfg_app):
    """Tapping Protein, Carbs or Fat on Recipes and Macros (static/js/macro-add.js)."""
    for path in ("/recipes", "/macros"):
        html = with_profile.get(path).get_data(as_text=True)
        assert html.count("data-macro-pick=") == 3 and 'id="macroAdd"' in html
        assert "js/macro-add.js" in html and f'name="next" value="{path}"' in html
    # In the background: today's totals and how to undo it, no message for the next page.
    ask = {"headers": {"Accept": "application/json"}}
    got = with_profile.post("/macros/log", data={"protein": "42", "fat": "10"}, **ask).get_json()
    assert got["totals"]["protein"] == 42 and got["totals"]["kcal"] == 258
    entry = nfg_app.db.food_log.find_one({"viewer_id": GUEST})
    assert (entry["name"], entry["carbs"]) == ("Quick add", 0)
    assert "Added Quick add" not in with_profile.get("/macros").get_data(as_text=True)
    assert with_profile.post(got["undo"], **ask).get_json()["totals"]["kcal"] == 0
    bad = with_profile.post("/macros/log", data={"protein": ""}, **ask)
    assert bad.status_code == 400 and bad.get_json()["error"]
    # Without JS the same form is a plain one, and comes back to the page it was on.
    plain = with_profile.post("/macros/log", data={"carbs": "60", "next": "/recipes"})
    assert plain.status_code == 302 and plain.headers["Location"].endswith("/recipes")


def test_no_pop_up_before_there_are_targets(guest):
    assert "macroAdd" not in guest.get("/recipes").get_data(as_text=True)
