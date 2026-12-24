"""Popular first: Nate's list, real use, search name matches; browse, search, the picker."""

import datetime as dt
import re

import content_sync as cs
import popularity
import pytest


@pytest.fixture(scope="module")
def exercises():
    loaded, _ = cs.load_exercises()
    return loaded


@pytest.fixture
def synced(nfg_app, exercises):
    cs.apply_sync(nfg_app.db, cs.plan_sync(nfg_app.db, exercises))
    popularity.clear()
    yield nfg_app
    popularity.clear()


def _names(html):
    return re.findall(r'<h3 class="nfg-ex-card-title"[^>]*>([^<]+)</h3>', html) or re.findall(
        r'class="[^"]*nfg-ex-name[^"]*"[^>]*>([^<]+)<', html
    )


def test_every_popular_slug_is_a_published_exercise(exercises):
    published = {e["slug"] for e in exercises if e.get("status") == "published"}
    assert popularity.TOP, "content/popular.yaml is empty or unreadable"
    missing = [s for s in popularity.TOP if s not in published]
    assert not missing, f"not published exercises: {missing}"


def test_score_order():
    bench = {"slug": "barbell-bench-press", "name": "Barbell Bench Press", "mechanics": "compound"}
    shrug = {"slug": "barbell-shrug", "name": "Barbell Shrug", "mechanics": "isolation"}
    smith = {"slug": "smith-machine-bench-press", "name": "Smith Machine Bench Press"}
    archer = {"slug": "archer-push-up", "name": "Archer Push-Up", "level": "advanced"}
    out = popularity.sort_docs([archer, smith, shrug, bench])
    assert [d["slug"] for d in out] == [
        "barbell-bench-press",  # top of Nate's list
        "barbell-shrug",  # on the list, near the end
        "smith-machine-bench-press",  # another version of a classic (staple family)
        "archer-push-up",
    ]
    # Real use moves an exercise up: ~60 logged workouts ≈ the top of the list.
    assert popularity.sort_docs([shrug, archer], {"archer-push-up": 200})[0] is archer


def test_name_tier():
    assert popularity.name_tier("Barbell Bench Press", "bench") == 0
    assert popularity.name_tier("Barbell Bench Press", "bench bar") == 0
    assert popularity.name_tier("Dumbbell Pullover", "pull") == 0
    assert popularity.name_tier("Lat Pulldown", "down") == 1  # inside a word
    assert popularity.name_tier("Push-Up", "chest") == 2  # matched on muscle, not name


def test_muscle_searches_mean_exercises_for_that_muscle():
    assert popularity.muscle_query("chest") == ["chest"]
    assert popularity.muscle_query("Shoulder") == ["shoulders"]
    assert popularity.muscle_query("back and biceps") == ["back", "biceps"]
    assert popularity.muscle_query("legs") == ["quads", "glutes", "hamstrings", "calves"]
    assert popularity.muscle_query("abs") == ["core"]
    assert popularity.muscle_query("chest press") == []  # a name search
    row = {"name": "Chest-Supported Barbell Row", "slug": "x", "primary_groups": ["back"]}
    bench = {
        "name": "Barbell Bench Press",
        "slug": "barbell-bench-press",
        "primary_groups": ["chest"],
    }
    assert popularity.search_sort([row, bench], "chest")[0] is bench


def test_usage_is_counted_from_finished_workouts(synced):
    db = synced.db
    now = dt.datetime.utcnow()

    def workout(slugs, done=True, days_ago=1, status="done"):
        db.training_sessions.insert_one(
            {
                "viewer_id": "v",
                "status": status,
                "finished_at": now - dt.timedelta(days=days_ago),
                "items": [{"slug": s, "rows": [{"done": done, "reps": 8}]} for s in slugs],
            }
        )

    workout(["push-up", "plank"])
    workout(["push-up"])
    workout(["plank"], done=False)  # nothing logged: doesn't count
    workout(["push-up"], days_ago=200)  # too old
    workout(["push-up"], status="active")  # not finished
    counts = synced._exercise_usage_counts(popularity.USAGE_DAYS)
    assert counts == {"push-up": 2, "plank": 1}
    db.training_sessions.delete_many({})


def test_usage_cache_never_raises():
    popularity.clear()

    def broken(days):
        raise RuntimeError("database down")

    assert popularity.usage(broken) == {}
    popularity.clear()


def test_browse_is_popular_first_with_az_as_an_option(synced, client):
    html = client.get("/workouts/browse?group=chest").get_data(as_text=True)
    slugs = re.findall(r'href="/workouts/([a-z0-9-]+)"', html)
    chest = [s for s in slugs if s not in ("browse", "mix")]
    assert chest[0] == "barbell-bench-press"
    assert 'name="sort" value="popular" checked' in html
    az = client.get("/workouts/browse?group=chest&sort=name").get_data(as_text=True)
    az_slugs = [
        s for s in re.findall(r'href="/workouts/([a-z0-9-]+)"', az) if s not in ("browse", "mix")
    ]
    names = {d["slug"]: d["name"] for d in synced.db.workouts.find({}, {"slug": 1, "name": 1})}
    shown = [names[s] for s in dict.fromkeys(az_slugs) if s in names]
    assert shown == sorted(shown, key=str.lower) and shown[0] != "Barbell Bench Press"
    assert ">A–Z<" in az  # shown as an active filter you can remove


def test_search_puts_name_matches_then_popular_first(synced, client):
    html = client.get("/workouts/browse?q=bench").get_data(as_text=True)
    first = [
        s for s in re.findall(r'href="/workouts/([a-z0-9-]+)"', html) if s not in ("browse", "mix")
    ]
    assert first[0] == "barbell-bench-press"
    top = client.get("/search?q=chest").get_data(as_text=True)
    found = [
        s for s in re.findall(r'href="/workouts/([a-z0-9-]+)"', top) if s not in ("browse", "mix")
    ]
    assert found and found[0] == "barbell-bench-press"


def test_search_forgives_spaces_hyphens_plurals_and_order(synced, client):
    def total(q):
        return client.get("/workouts/browse/count", query_string={"q": q}).get_json()["total"]

    push_ups = total("push-up")
    assert push_ups > 5
    assert total("pushup") == total("pushups") == total("push-ups") == push_ups
    assert total("push up") == total("Push Ups") >= push_ups  # both words, in any order
    assert total("machine row") == total("row machine") > 0
    assert total("curls") == total("curl") > 0
    assert total("skullcrusher") == total("skull crushers") > 0
    assert popularity.matches({"name": "Forward Lunge"}, "rdl") is False
    # only muscles: what's made for them, together
    chest, back = total("chest"), total("back")
    assert max(chest, back) < total("chest and back") <= chest + back
    assert total("legs") > total("quads") > 0 and total("zzz") == 0
    for q in ("push up", "pushup"):
        page = client.get("/search", query_string={"q": q}).get_data(as_text=True)
        assert 'href="/workouts/push-up"' in page
    client.post("/train/start", data={"from": "empty"})
    page = client.get("/train/pick?to=session&q=pushup&env=gym").get_data(as_text=True)
    assert 'value="push-up"' in page


def test_picker_lists_are_popular_first(synced, client):
    client.post("/train/start", data={"from": "empty"})
    html = client.get("/train/pick?to=session&g=chest&env=gym").get_data(as_text=True)
    slugs = re.findall(r'name="slug" value="([a-z0-9-]+)"', html)
    assert slugs and slugs[0] == "barbell-bench-press"
    html = client.get("/train/pick?to=session&q=bench&env=gym").get_data(as_text=True)
    assert re.findall(r'name="slug" value="([a-z0-9-]+)"', html)[0] == "barbell-bench-press"
