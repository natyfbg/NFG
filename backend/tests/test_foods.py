"""Looking food up: by name (USDA) and by barcode (Open Food Facts, then USDA). The answers
are cut-down copies of real ones; nothing here goes out to either."""

import datetime as dt
import importlib.util
import pathlib

import foods
import pytest
from food_basics import BASICS

NUTELLA, OREO, CHOBANI = "3017620422003", "044000032029", "894700010045"


def usda(fdc, kind, name, kcal, protein, carbs, fat, **more):
    ids = zip((1008, 1003, 1005, 1004), (kcal, protein, carbs, fat))
    rows = [{"nutrientId": i, "value": v} for i, v in ids if v is not None]
    return dict(fdcId=fdc, dataType=kind, description=name, foodNutrients=rows, **more)


def measures(*pairs):
    return [
        {"disseminationText": text, "gramWeight": grams, "rank": rank}
        for rank, text, grams in pairs
    ]


CHICKEN = usda(
    *(2705968, "Survey (FNDDS)", "Chicken breast, grilled without sauce, skin not eaten"),
    *(176, 29.62, 0, 5.45),
    foodMeasures=measures(
        (3, "1 medium breast", 120),
        (7, "1 large or thick slice", 85),
        (2, "1 small breast", 105),
        (9, "Quantity not specified", 120),
        (1, "1 oz, cooked", 28.35),
    ),
)
MILKS = [
    usda(1, "Survey (FNDDS)", "Coconut milk", 31, 0.21, 2.92, 2.08),
    usda(2, "SR Legacy", "Crackers, milk", 446, 7.6, 71.7, 13.8),
    usda(3, "Survey (FNDDS)", "Milk, human", None, None, None, None),
    usda(4, "Survey (FNDDS)", "Milk, NFS", 52, 3.33, 4.83, 2.14),
    usda(5, "Survey (FNDDS)", "Milk, whole", 61, 3.27, 4.63, 3.2),
]
YOGURTS = [
    usda(
        *(6, "Branded", "Chobani Flip Strawberry Cheesecake - 4.5oz", 750, 45, 105, 17.5),
        **{"brandName": "Chobani", "servingSize": 20, "servingSizeUnit": "g"},
    ),
    usda(
        *(7, "Branded", "Chobani Strawberry on the Bottom", 73.3, 7.33, 10.7, 0),
        **{"brandName": "Chobani", "servingSize": 150, "servingSizeUnit": "g"},
        gtinUpc="00894700010045",
    ),
]
COOKIES = usda(
    *(8, "Branded", "CHOCOLATE SANDWICH COOKIES, CHOCOLATE", 471, 2.94, 73.5, 20.6),
    **{"brandName": "OREO", "servingSize": 34, "servingSizeUnit": "GRM"},
    householdServingFullText="3 cookies",
    gtinUpc=OREO,
)
SPREAD = {
    "product_name": "Nutella",
    "brands": "Ferrero, Nutella",
    "product_quantity_unit": "g",
    "nutriments": {
        **{"energy-kcal_100g": 539, "proteins_100g": 6.3},
        **{"carbohydrates_100g": 57.5, "fat_100g": 30.9},
    },
}


class Lists:
    """Both food lists, standing in. `asked` is what went out."""

    def __init__(self, plain=(), brands=(), products=None, status=200):
        self.plain, self.brands, self.products = list(plain), list(brands), products or {}
        self.status, self.asked = status, []

    def __call__(self, url, headers, body=None):
        self.asked.append((url, headers, body))
        if self.status == "down":
            raise TimeoutError()
        if self.status != 200:
            return self.status, {}
        if body:
            return 200, {"foods": self.brands if body["dataType"] == ["Branded"] else self.plain}
        code = url.split("/product/")[1].split(".json")[0]
        product = self.products.get(code)
        return (200, {"product": product}) if product else (404, {"status": "failure"})


@pytest.fixture
def make(nfg_app):
    nfg_app.db.food_lookups.delete_many({})
    yield lambda lists, key="a-key": foods.Foods(nfg_app.db, usda_key=key, fetch=lists)
    nfg_app.db.food_lookups.delete_many({})


def fails(call, code):
    with pytest.raises(foods.LookupFailed) as e:
        call()
    assert e.value.code == code and e.value.message
    return e.value


# --------------------------------------------------------------------------
# Barcodes
# --------------------------------------------------------------------------
def test_barcodes_in_every_shape_become_one():
    assert foods.clean_code(NUTELLA) == NUTELLA
    assert foods.clean_code(OREO) == "0" + OREO == foods.clean_code("0-44000-03202 9")
    assert foods.clean_code("00894700010045") == "0894700010045"
    # UPC-E, as a camera reads it, is the short form of a UPC-A
    assert foods.clean_code("04252614", "upc_e") == "0042100005264"
    assert foods.clean_code("96385074") == "96385074"  # EAN-8
    for bad in (
        "",
        None,
        "12",
        "00000000",
        "3017620422004",
        "30176204220x3",
        "٣٠١٧٦٢٠٤٢٢٠٠٣",
        "9" * 40,
    ):
        assert foods.clean_code(bad) is None, bad


# --------------------------------------------------------------------------
# Their answers, in our words
# --------------------------------------------------------------------------
def test_a_plain_food_comes_with_its_household_measures():
    food = foods.from_usda(CHICKEN)
    assert food["per"] == {"kcal": 176, "protein": 29.62, "carbs": 0, "fat": 5.45}
    assert [p["label"] for p in food["portions"]] == [
        "1 medium breast",  # the usual amount
        "1 small breast",
        "1 large or thick slice",
    ]
    assert foods.from_usda(MILKS[3])["name"] == "Milk"


def test_a_brand_is_written_like_a_person_would():
    food = foods.from_usda(COOKIES)
    assert (food["name"], food["brand"]) == ("Chocolate sandwich cookies, chocolate", "Oreo")
    assert food["portions"] == [{"label": "3 cookies", "amount": 34}]


def test_numbers_that_cannot_be_right_are_left_out():
    assert foods.from_usda(YOGURTS[0]) is None  # 167 g of macros in 100 g
    assert foods.from_usda(MILKS[2]) is None  # no numbers at all
    low = usda(9, "Foundation", "Chicken, raw", None, 21.4, -0.43, 4.78)
    low["foodNutrients"].append({"nutrientId": 2047, "value": 127})
    assert foods.from_usda(low)["per"] == {"kcal": 127, "protein": 21.4, "carbs": 0, "fat": 4.78}


def test_a_product_keeps_its_serving_and_its_unit():
    food = foods.from_off(
        dict(
            SPREAD,
            code=NUTELLA,
            serving_size="1 cup (240 ml)",
            serving_quantity="240",
            serving_quantity_unit="ml",
        )
    )
    assert (food["name"], food["brand"], food["unit"]) == ("Nutella", "Ferrero", "ml")
    assert food["portions"] == [{"label": "1 cup", "amount": 240}]
    only_grams = dict(SPREAD, serving_size="15 g", serving_quantity=15)
    assert foods.from_off(only_grams)["portions"] == [{"label": "1 serving", "amount": 15}]
    joules = dict(SPREAD, nutriments=dict(SPREAD["nutriments"], energy_100g=2255))
    del joules["nutriments"]["energy-kcal_100g"]
    assert foods.from_off(joules)["per"]["kcal"] == pytest.approx(539, abs=0.5)


# --------------------------------------------------------------------------
# By name
# --------------------------------------------------------------------------
@pytest.fixture
def only_theirs(monkeypatch):
    """Without our own list of everyday foods."""
    monkeypatch.setattr(foods, "BASICS", ())


def test_the_plainest_match_comes_first_and_the_answer_is_kept(make, only_theirs):
    lists = Lists(plain=MILKS, brands=YOGURTS)
    found = make(lists).search("  Milk ", "me")
    assert [f["name"] for f in found["foods"]] == [
        *("Milk", "Milk, whole", "Coconut milk", "Crackers, milk")
    ]
    assert [f["name"] for f in found["brands"]] == ["Chobani Strawberry on the Bottom"]
    assert len(lists.asked) == 2
    assert make(lists).search("milk", "someone else") == found  # from the month's memory
    assert len(lists.asked) == 2


def test_everyday_foods_come_first(make):
    """What USDA sends first for these: Egg Benedict, baked bananas, salmon salad, tuna cakes."""
    for q, first in {
        **{"egg": "Egg, boiled", "eggs": "Egg, boiled", "banana": "Banana"},
        **{"chicken": "Chicken breast, grilled, no skin", "salmon": "Salmon, baked"},
        **{"tuna": "Tuna, canned in water", "rice": "White rice, cooked", "bacon": "Bacon, cooked"},
        **{"steak": "Steak, cooked", "bread": "White bread", "milk": "Milk, 2%"},
        **{"greek yogurt": "Greek yogurt, plain, nonfat", "oatmeal": "Oatmeal, cooked"},
        **{"ground beef": "Ground beef, cooked", "whey protein": "Whey protein powder"},
    }.items():
        names = [f["name"] for f in foods.everyday(q)]
        assert names and names[0].startswith(first), (q, names)
        assert len(names) <= foods.OURS
    assert not foods.everyday("") and not foods.everyday("snickers")
    # Theirs follow, without the ones we already have.
    boiled = foods.everyday("egg")[0]
    fdc = int(boiled["id"].split("-")[1])
    lists = Lists(
        plain=[
            usda(1, "Survey (FNDDS)", "Egg, Benedict", 288, 13.6, 9.7, 21.4),
            usda(fdc, "Survey (FNDDS)", "Egg, whole, boiled or poached", 143, 12.4, 0.96, 9.96),
        ]
    )
    found = make(lists).search("egg", "me")["foods"]
    assert found[0] == boiled and found[-1]["name"] == "Egg, Benedict"
    assert len({f["id"] for f in found}) == len(found)
    # "chick" and Enter keeps the chicken the list showed while typing, before USDA's brands.
    begun = make(lists).search("chick", "me")["foods"]
    assert begun[0]["name"].startswith("Chicken") and begun[3]["name"] == "Egg, Benedict"


def test_everyday_foods_while_typing():
    """The same words and answers as in mobile/src/lib/everyday.test.ts."""
    for typed, first in {
        **{"eg": "Egg, boiled", "eggs": "Egg, boiled", "ban": "Banana", "ham": "Ham, sliced"},
        **{"chick": "Chicken breast, grilled, no skin", "oats": "Oats, dry"},
        **{"chicken th": "Chicken thigh, grilled, no skin"},
        **{"Greek yog": "Greek yogurt, plain, nonfat"},
    }.items():
        assert foods.everyday(typed, typing=True)[0]["name"] == first, typed
    for nothing in ("", " ", "snickers", "egg snickers", "%%"):
        assert foods.everyday(nothing, typing=True) == []
    assert foods.everyday("chick") == []  # whole words first; a search then tries begun ones


def test_the_app_has_the_same_everyday_foods():
    mobile = pathlib.Path(__file__).resolve().parents[2] / "mobile"
    if not mobile.exists():
        pytest.skip("only the backend is here")
    spec = importlib.util.spec_from_file_location("f", mobile / "scripts" / "make_foods.py")
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    kept = script.OUT.read_text(encoding="utf-8")
    assert kept == script.text(), "Run python mobile/scripts/make_foods.py"


def test_the_site_offers_everyday_foods_while_typing(client, nfg_app):
    ask = "/macros/find?typing=1&q="
    assert client.get(ask + "eg").status_code == 302  # no targets yet: Macros asks for them first
    client.post("/macros/profile", data=PROFILE)
    page = client.get(ask + "chick").get_data(as_text=True)
    assert "<html" not in page and page.count('class="nfg-food"') == foods.OURS
    assert "Chicken breast, grilled, no skin" in page and 'name="per"' in page
    for nothing in ("c", "", "snickers"):
        assert "nfg-food" not in client.get(ask + nothing).get_data(as_text=True)
    assert "data-typed" in client.get("/macros").get_data(as_text=True)


def test_everyday_foods_need_nobody_else(make):
    for lists, key in ((Lists(status="down"), "a-key"), (Lists(), "")):
        found = make(lists, key).search("egg", "me")
        assert found["foods"][0]["name"] == "Egg, boiled" and found["brands"] == []
        fails(lambda: make(lists, key).search("snickers", "me"), "busy" if key else "off")


def test_the_everyday_list_is_sound():
    """Real numbers: the calories follow from the rest, and a measure is a real amount."""
    assert len({r[0] for r in BASICS}) == len(BASICS) == len({r[1].lower() for r in BASICS})
    for fdc, name, also, (kcal, protein, carbs, fat), portions in BASICS:
        assert isinstance(fdc, int) and name == name.strip() and also == also.lower()
        assert foods._per(dict(kcal=kcal, protein=protein, carbs=carbs, fat=fat)), name
        by_hand = 4 * protein + 4 * carbs + 9 * fat
        assert abs(kcal - by_hand) <= max(25, 0.3 * kcal) or "alcohol" in also, name
        assert portions and all(label and 1 <= amount <= 700 for label, amount in portions), name


def test_the_food_itself_comes_before_what_is_made_of_it(make, only_theirs):
    tenders = usda(10, "SR Legacy", "Chicken breast tenders, breaded, raw", 263, 14.7, 15, 15.8)
    found = make(Lists(plain=[tenders, CHICKEN])).search("chicken breast", "me")["foods"]
    assert found[0]["name"].startswith("Chicken breast, grilled")
    beef = [
        usda(11, "Survey (FNDDS)", "Beef, ground", 261, 25.6, 0, 16.8),
        usda(12, "SR Legacy", "Beef, ground, 80% lean meat / 20% fat, raw", 254, 17.2, 0, 20),
    ]
    found = make(Lists(plain=beef)).search("ground beef 80%", "me")["foods"]
    assert "80% lean" in found[0]["name"]


def test_they_get_the_words_and_never_who_asked(make):
    lists = Lists(plain=MILKS)
    make(lists).search("milk", "user:12345")
    for url, headers, body in lists.asked:
        assert "12345" not in f"{url}{headers}{body}"
        assert "a-key" not in url and headers["X-Api-Key"] == "a-key"
        assert headers["User-Agent"].startswith("Qiltsim/")


def test_without_a_key_names_are_off_and_barcodes_still_work(make, only_theirs):
    lists = Lists(products={NUTELLA: SPREAD})
    service = make(lists, key="")
    assert "switched on" in fails(lambda: service.search("milk", "me"), "off").message
    assert service.barcode(NUTELLA, "me")["name"] == "Nutella"
    assert fails(lambda: service.barcode(OREO, "me"), "not_found").message == foods.UNKNOWN


def test_a_bad_day_over_there_is_a_sentence_here(make, only_theirs):
    for status in ("down", 500, 429):
        service = make(Lists(status=status))
        assert fails(lambda: service.search("milk", "me"), "busy").message == foods.BUSY
        assert fails(lambda: service.barcode(NUTELLA, "me"), "busy")
    assert fails(lambda: make(Lists(status=403)).search("milk", "me"), "off")
    # nothing of that was kept
    assert make(Lists(plain=MILKS)).search("milk", "me")["foods"]


def test_when_the_hour_is_used_up_we_stop_asking(make, only_theirs):
    lists = Lists(status=429)
    service = make(lists)
    fails(lambda: service.search("milk", "me"), "busy")
    n = len(lists.asked)
    fails(lambda: service.search("bread", "me"), "busy")
    assert len(lists.asked) == n


def test_one_person_cannot_use_it_all_up(make, only_theirs):
    service = make(Lists(plain=MILKS))
    for i in range(foods.PER_PERSON[0]):
        service.search(f"milk {i}", "greedy")
    fails(lambda: service.search("bread", "greedy"), "busy")
    assert service.search("bread", "me")["foods"]
    assert service.search("milk 1", "greedy")["foods"]  # known answers are free


# --------------------------------------------------------------------------
# By barcode
# --------------------------------------------------------------------------
def test_a_barcode_is_asked_once(make):
    lists = Lists(products={NUTELLA: SPREAD})
    service = make(lists)
    food = service.barcode(NUTELLA, "me")
    assert (food["id"], food["source"], food["per"]["kcal"]) == (f"off-{NUTELLA}", "off", 539)
    assert service.barcode(NUTELLA, "you") == food and len(lists.asked) == 1


def test_usda_knows_some_that_open_food_facts_does_not(make):
    service = make(Lists(brands=[YOGURTS[0], COOKIES, YOGURTS[1]]))
    assert service.barcode(OREO, "me")["brand"] == "Oreo"
    assert service.barcode(CHOBANI, "me")["name"] == "Chobani Strawberry on the Bottom"
    bare = {"0" + OREO: {"product_name": "oreo cookies shelf", "nutriments": {}}}
    assert make(Lists(brands=[COOKIES], products=bare)).barcode(OREO, "me")["source"] == "usda"


def test_an_unknown_barcode_says_what_to_do_and_is_asked_again_later(make, nfg_app):
    bare = {NUTELLA: {"product_name": "Mystery bar", "nutriments": {}}}
    service = make(Lists(products=bare))
    e = fails(lambda: service.barcode(NUTELLA, "me"), "not_found")
    assert e.name == "Mystery bar" and "without its numbers" in e.message
    fails(lambda: service.barcode("3017620422004", "me"), "invalid")
    row = nfg_app.db.food_lookups.find_one({"_id": f"b:{NUTELLA}"})
    assert row["expires"] < dt.datetime.utcnow() + foods.KEEP_NOTHING
    nfg_app.db.food_lookups.update_one(
        {"_id": row["_id"]}, {"$set": {"expires": dt.datetime.utcnow()}}
    )
    assert make(Lists(products={NUTELLA: SPREAD})).barcode(NUTELLA, "me")["name"] == "Nutella"


def test_only_so_many_barcodes_a_minute_go_to_open_food_facts(make):
    lists = Lists(brands=[COOKIES])
    service = make(lists)
    service.off_minute = foods._Limit(1, 60)
    fails(lambda: service.barcode(NUTELLA, "me"), "not_found")
    assert service.barcode(OREO, "me")["source"] == "usda"
    assert sum("openfoodfacts" in url for url, _, _ in lists.asked) == 1


# --------------------------------------------------------------------------
# On the website and in the app's API
# --------------------------------------------------------------------------
@pytest.fixture
def lists(nfg_app, monkeypatch):
    """The site's own lookup, asking the stand-ins."""
    here, stand_in = nfg_app.food_lists, Lists([CHICKEN, *MILKS], [COOKIES, *YOGURTS])
    stand_in.products = {NUTELLA: SPREAD}
    nfg_app.db.food_lookups.delete_many({})
    monkeypatch.setattr(here, "fetch", stand_in)
    monkeypatch.setattr(here, "usda_key", "a-key")
    monkeypatch.setattr(here, "person", foods._Limit(*foods.PER_PERSON))
    yield stand_in
    nfg_app.db.food_lookups.delete_many({})


PROFILE = dict(
    **dict(units="imperial", sex="male", age="32", height_ft="5", height_in="10"),
    **dict(weight_lb="185", activity="moderate", goal="cut"),
)


def test_the_site_finds_a_food_and_logs_an_amount_of_it(client, nfg_app, lists):
    assert client.get("/macros/find?q=chicken").status_code == 302  # the calculator first
    client.post("/macros/profile", data=PROFILE)
    page = client.get("/macros/find?q=chicken").get_data(as_text=True)
    assert "Chicken breast, grilled, no skin" in page and "1 medium breast (120 g)" in page
    assert "Open Food Facts" in page and "USDA FoodData Central" in page
    form = {"name": "Chicken breast", "per": "176|29.62|0.0|5.45", "size": "120", "count": "2"}
    client.post("/macros/log", data=form)
    row = nfg_app.db.food_log.find_one({"name": "Chicken breast (240 g)"})
    assert (row["kcal"], row["protein"], row["carbs"], row["fat"]) == (422, 71.1, 0, 13.1)
    before = nfg_app.db.food_log.count_documents({})
    for bad in (
        {"per": "1|2|3"},
        {"count": "0"},
        {"size": "x"},
        {"count": "900"},
        {"per": "a|b|c|d"},
    ):
        client.post("/macros/log", data=dict(form, **bad))
    assert nfg_app.db.food_log.count_documents({}) == before


def test_the_site_takes_a_typed_barcode_and_explains_a_miss(client, lists):
    client.post("/macros/profile", data=PROFILE)
    page = client.get("/macros/find?q=3017620422003").get_data(as_text=True)
    assert "Nutella" in page and 'class="nfg-food" open' in page
    assert "whole barcode" in client.get("/macros/find?q=3017620422004").get_data(as_text=True)
    lists.plain = lists.brands = []
    page = client.get("/macros/find?q=<b>zzz").get_data(as_text=True)
    assert "Nothing called" in page and "<b>zzz" not in page


def test_the_app_looks_foods_up(client, lists):
    token = client.post("/api/v1/auth/guest").get_json()["token"]
    h = {"Authorization": f"Bearer {token}"}
    got = client.get("/api/v1/foods?q=chicken", headers=h).get_json()
    assert got["foods"][0]["portions"][0]["amount"] == 120 and got["brands"]
    food = client.get(f"/api/v1/foods/barcode/{NUTELLA}?type=ean13", headers=h).get_json()["food"]
    assert food["per"]["kcal"] == 539 and food["source"] == "off"
    lists.products = {CHOBANI.zfill(13): {"product_name": "Yogurt", "nutriments": {}}}
    lists.brands = []
    miss = client.get(f"/api/v1/foods/barcode/{CHOBANI}", headers=h)
    assert miss.status_code == 404 and miss.get_json()["error"]["name"] == "Yogurt"
    assert client.get("/api/v1/foods/barcode/123", headers=h).status_code == 400
    lists.status = "down"
    assert client.get("/api/v1/foods?q=snickers", headers=h).get_json()["error"]["code"] == "busy"
    assert client.get("/api/v1/foods?q=chicken").status_code == 401
