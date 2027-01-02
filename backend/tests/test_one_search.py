"""One search over everything (one_search.py), and its page."""

import json
import re
from pathlib import Path

import content_sync as cs
import one_search
import popularity
import pytest

CASES = json.loads((Path(__file__).parent / "search_cases.json").read_text())


def doc(x):
    return {
        "name": x["name"],
        "primary_groups": x["groups"][: x["main"]],
        "equipment_label": x["equipment"],
        "tags": x["find"].split(),
    }


@pytest.mark.parametrize("case", CASES["cases"], ids=lambda c: c["q"])
def test_the_same_answers_as_the_app(case):
    recipes = [dict(r, search_text=r["find"]) for r in CASES["recipes"]]
    exercises = [doc(x) for x in CASES["exercises"]]
    got = one_search.look(case["q"], exercises, CASES["programs"], recipes)
    found = [[g["kind"], [x.get("name") or x["title"] for x in g["items"]]] for g in got["groups"]]
    assert found == case["found"]
    assert got["instead"] == case.get("instead", "")


def test_the_cases_have_the_real_sessions_and_words():
    assert CASES["sessions"] == one_search.SESSIONS
    assert CASES["pages"] == one_search.PAGES and CASES["short"] == one_search.SHORT
    words = {w: [k] for w, k in popularity.GROUP_WORDS.items()}
    words.update(leg=popularity.LEG_GROUPS, legs=popularity.LEG_GROUPS)
    assert CASES["words"] == words
    in_order = popularity.sort_docs([doc(x) for x in CASES["exercises"]])
    assert [d["name"] for d in in_order] == [x["name"] for x in CASES["exercises"]]


def test_letters_off():
    assert one_search.off("dumbell", "dumbbell") == 1
    assert one_search.off("sqaut", "squat") == 1  # two swapped count as one
    assert one_search.off("curl", "curl") == 0
    assert one_search.off("cable", "table") == 1


def test_many_hits_are_cut_and_counted():
    many = [{"name": f"Row {i}", "primary_groups": ["back"]} for i in range(30)]
    alone = one_search.look("row", many, [], [])["groups"]
    alone = next(g for g in alone if g["kind"] == "exercises")
    assert alone["total"] == 30 and len(alone["items"]) == one_search.FEW["exercises"]


# -----------------------------------------------------------------------------
# The page, with the real library
# -----------------------------------------------------------------------------
@pytest.fixture()
def synced(nfg_app):
    cs.apply_sync(nfg_app.db, cs.plan_sync(nfg_app.db, cs.load_exercises()[0]))
    popularity.clear()
    yield nfg_app
    popularity.clear()


def heads(html):
    return [t.strip() for t in re.findall(r'nfg-section-title">([^<]*)', html)]


def test_the_page(synced, client):
    def page(q):
        return client.get("/search", query_string={"q": q}).get_data(as_text=True)

    html = page("chest workout")
    assert heads(html)[:2] == ["Sessions", "Exercises"]
    assert "/workouts/mix?p=push-chest" in html and "Chest Focus" in html
    assert 'href="/workouts/browse?q=chest"' in html  # "All 44", without the word "workout"
    assert "nfg-card-grid is-few" in html
    assert heads(page("chicken recipe")) == ["Recipes"]
    html = page("dumbell")
    assert "Nothing for “dumbell”. Here’s <b>dumbbell</b>." in html and "Exercises" in heads(html)
    html = page("calories")
    assert heads(html) == ["Go to"] and 'href="/macros"' in html
    assert "/train" in page("my workouts") and 'href="/account"' in page("password")
    html = page("<b>zzzz")
    assert "Nothing for “&lt;b&gt;zzzz”" in html and heads(html) == ["Browse by muscle"]


def test_the_app_gets_what_it_needs(synced, client):
    token = client.post("/api/v1/auth/guest").get_json()["token"]
    auth = {"Authorization": f"Bearer {token}"}
    catalog = client.get("/api/v1/catalog", headers=auth).get_json()
    assert catalog["sessions"] == one_search.SESSIONS and catalog["pages"] == one_search.PAGES
    assert catalog["short"] == one_search.SHORT
    for p in client.get("/api/v1/programs", headers=auth).get_json()["items"]:
        assert p["find"] and p["find"] == p["find"].lower(), p["title"]
