"""Discovery Home, training environment, Muscle Mixer, favorites and curation."""

import datetime
import re

import content_sync as cs
import curation
import pytest

BASE = {
    "status": "published",
    "level": "beginner",
    "category": "strength",
    "movement": "horizontal_push",
}


def ex(slug, name, primary, secondary=(), equipment=(), **extra):
    return {
        **BASE,
        "slug": slug,
        "name": name,
        "muscles": {"primary": list(primary), "secondary": list(secondary)},
        "equipment": list(equipment),
        **extra,
    }


LIBRARY = [
    ex("bw-press", "BW Press", ["chest"], ["triceps", "front_delts"]),
    ex(
        "bar-press", "Bar Press", ["chest"], ["triceps"], ["barbell", "bench"], level="intermediate"
    ),
    ex("db-extension", "DB Extension", ["triceps"], [], ["dumbbell"], movement="isolation"),
    ex("cable-row", "Cable Row", ["lats"], ["biceps"], ["cable"], movement="horizontal_pull"),
    ex("hidden-press", "Hidden Press", ["chest"], status="draft"),
]


@pytest.fixture
def library(nfg_app):
    plan = cs.plan_sync(nfg_app.db, LIBRARY)
    cs.apply_sync(nfg_app.db, plan)
    return nfg_app.db


# --------------------------------------------------------------------------
# Home
# --------------------------------------------------------------------------


def test_home_shows_session_builder(client, library):
    html = client.get("/").get_data(as_text=True)
    for text in ("What are we training today?", "Pick a session", "Where you train", "Your level"):
        assert text in html
    # Inline Muscle Mixer chips; no duplicate muscle-group grid on Home.
    assert 'name="g" value="chest"' in html
    assert "nfg-group-grid" not in html
    # One card per split with exercises (library has push and pull, no lower); no tabs.
    assert 'href="/workouts/mix?p=push"' in html and 'href="/workouts/mix?p=pull"' in html
    assert "p=lower" not in html and "nfg-split-tab" not in html
    # Chips only for groups that have exercises behind them.
    assert 'value="quads"' not in html


def test_home_split_card_shows_its_muscles(client, library):
    html = client.get("/").get_data(as_text=True)
    push = html[html.index('href="/workouts/mix?p=push"') :]
    push = push[: push.index("</a>")]
    assert "Push" in push and "img/body/push.svg" in push
    # The focus options are on the session's own page (the chest one has an exercise).
    assert "Chest focus" in client.get("/workouts/mix?p=push").get_data(as_text=True)


def _push_count(html):
    return int(re.search(r'p=push".*?nfg-split-count">(\d+) exercise', html, re.S).group(1))


def test_env_choice_is_remembered_in_cookie(client, library):
    everywhere = _push_count(client.get("/").get_data(as_text=True))
    resp = client.get("/?env=home")
    assert any(c.startswith("nfg_env=home") for c in resp.headers.getlist("Set-Cookie"))
    # Next visit without ?env= keeps "home": the barbell press (gym) and the dumbbell
    # extension (hybrid kit) are no longer counted.
    html = client.get("/").get_data(as_text=True)
    assert 'aria-current="true">Home<' in html
    assert _push_count(html) == everywhere - 2
    assert 'p=pull"' not in html  # the only pull exercise needs a gym


def test_invalid_env_falls_back_to_gym(client, library):
    # Gym is the setting that shows everything, so it is the default.
    html = client.get("/?env=moon").get_data(as_text=True)
    assert 'aria-current="true">Gym<' in html


def test_group_counts_respect_environment(nfg_app, library):
    with nfg_app.app.test_request_context("/"):
        all_counts = nfg_app._group_counts("gym")
        home_counts = nfg_app._group_counts("home")
    assert all_counts["chest"] == 2 and home_counts["chest"] == 1
    assert all_counts.get("back") == 1 and "back" not in home_counts


def test_coach_picks_render_and_skip_missing(client, library, nfg_app, monkeypatch):
    monkeypatch.setattr(
        nfg_app,
        "CURATED",
        {
            "coach-picks": {
                "title": "Coach's Picks",
                "subtitle": "",
                "items": ["cable-row", "nope", "hidden-press", "bw-press"],
            }
        },
    )
    html = client.get("/").get_data(as_text=True)
    assert "Coach&#39;s Picks" in html or "Coach's Picks" in html
    assert html.index("Cable Row") < html.index("BW Press")  # file order kept
    assert "Hidden Press" not in html


# --------------------------------------------------------------------------
# Muscle Mixer
# --------------------------------------------------------------------------


def test_mixer_tiers_put_exercises_hitting_every_group_first(nfg_app, library):
    import session_builder as sb

    with nfg_app.app.test_request_context("/"):
        built = sb.build_mix(nfg_app._library_for_env("gym"), ["chest", "triceps"], "intermediate")
    tiers = built["tiers"]
    assert tiers[0]["label"] == "Hits both"
    first = [r["name"] for r in tiers[0]["items"]]
    assert set(first) == {"BW Press", "Bar Press"}  # chest (main) + triceps (also works)
    names = [r["name"] for t in tiers for r in t["items"]]
    assert names.index("DB Extension") > max(names.index("BW Press"), names.index("Bar Press"))
    assert "Cable Row" not in names and "Hidden Press" not in names


def test_home_mixer_preview_follows_level_and_setting(client, library):
    def look(**args):
        return client.get("/workouts/mix/preview", query_string=args).get_json()

    gym = look(g=["chest", "triceps"], level="intermediate", env="gym")
    assert gym["count"] == len(gym["names"]) and gym["minutes"] > 0
    assert "Bar Press" in gym["names"] and "Hidden Press" not in gym["names"]
    assert "Bar Press" not in look(g="chest", level="intermediate", env="home")["names"]
    easier = look(g=["chest", "triceps"], level="beginner", env="gym")
    assert easier["minutes"] < gym["minutes"]
    assert look(level="beginner", env="gym") == {"count": 0, "minutes": 0, "names": []}
    # Looking doesn't change the saved setting; the switches on Home do.
    resp = client.get("/workouts/mix/preview?g=chest&level=advanced&env=home")
    assert not [c for c in resp.headers.getlist("Set-Cookie") if c.startswith("nfg_")]
    html = client.get("/?level=advanced").get_data(as_text=True)
    assert "level=advanced&amp;env=gym" in html and 'href="/?level=beginner"' in html


def test_mixer_page_filters_by_environment(client, library):
    html = client.get("/workouts/mix?g=chest&env=home").get_data(as_text=True)
    assert "BW Press" in html and "Bar Press" not in html


def test_mixer_without_groups_shows_picker(client, library):
    html = client.get("/workouts/mix").get_data(as_text=True)
    assert "What do you want to train?" in html
    assert 'class="nfg-bm-link' in html  # tap the body
    assert "Pick from a list" in html


def test_mixer_ignores_unknown_groups_and_caps_selection(client, library):
    resp = client.get("/workouts/mix?g=chest&g=wings&g=chest")
    html = resp.get_data(as_text=True)
    assert resp.status_code == 200
    assert '<h1 class="nfg-page-title">Chest</h1>' in html


def test_mixer_chip_links_toggle_groups(client, library):
    html = client.get("/workouts/mix?g=chest").get_data(as_text=True)
    assert "/workouts/mix?g=chest&amp;g=triceps" in html  # add triceps
    assert 'href="/workouts/mix"' in html  # removing the only group clears the mix


# --------------------------------------------------------------------------
# Favorites (generic, guest-friendly)
# --------------------------------------------------------------------------


def test_guest_can_save_and_unsave_exercise(client, library):
    client.set_cookie("nfg_vid", "guest-1")
    resp = client.post("/favorites/exercise/bw-press/toggle", data={"next": "/"})
    assert resp.status_code == 302
    assert library.favorites.count_documents({"viewer_id": "guest-1"}) == 1
    assert "BW Press" in client.get("/").get_data(as_text=True).split("Saved")[-1]
    assert "nfg-save-btn is-saved" in client.get("/workouts/bw-press").get_data(as_text=True)

    client.post("/favorites/exercise/bw-press/toggle")
    assert library.favorites.count_documents({"viewer_id": "guest-1"}) == 0


def test_cannot_save_drafts_or_unknown_types(client, library):
    assert client.post("/favorites/exercise/hidden-press/toggle").status_code == 404
    assert client.post("/favorites/recipe/bw-press/toggle").status_code == 404


def test_saved_exercises_move_to_member_on_register(client, library):
    client.set_cookie("nfg_vid", "guest-2")
    client.post("/favorites/exercise/cable-row/toggle")
    client.post(
        "/account/register",
        data={
            "username": "saver",
            "email": "saver@example.com",
            "password": "password123",
            "confirm_password": "password123",
        },
    )
    user = library.users.find_one({"username_lower": "saver"})
    assert library.favorites.count_documents({"viewer_id": f"user:{user['_id']}"}) == 1
    assert library.favorites.count_documents({"viewer_id": "guest-2"}) == 0


# --------------------------------------------------------------------------
# Continue training progress
# --------------------------------------------------------------------------


def test_continue_plan_reports_percent(nfg_app):
    db = nfg_app.db
    track = db.programs.find_one({"slug": "8-week-challenge-beginner-home"})
    week = db.program_weeks.insert_one({"program_id": track["_id"], "week_number": 1, "order": 1})
    for day in ("push", "pull", "legs", "core"):
        db.program_items.insert_one({"week_id": week.inserted_id, "day": day, "order": 1})
    db.program_day_progress.insert_one(
        {
            "viewer_id": "guest-3",
            "track_slug": track["slug"],
            "week_number": 1,
            "day_key": "push",
            "completed_at": datetime.datetime.utcnow(),
        }
    )
    with nfg_app.app.test_request_context("/"):
        plan = nfg_app._continue_plan_for_owner("guest-3")
    assert plan["total_days"] == 4 and plan["done_days"] == 1 and plan["percent"] == 25


# --------------------------------------------------------------------------
# Curation files and content guards
# --------------------------------------------------------------------------


def test_repo_collections_are_valid():
    collections = curation.load_collections()
    assert "coach-picks" in collections
    assert collections["coach-picks"]["items"]


def test_bad_collection_rejected(tmp_path):
    (tmp_path / "bad.yaml").write_text("title: ''\nitems: oops\n", encoding="utf-8")
    with pytest.raises(curation.CurationError):
        curation.load_collections(tmp_path)


def test_reserved_slug_rejected(tmp_path):
    import yaml

    data = ex("mix", "Mix Exercise", ["chest"])
    (tmp_path / "mix.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    with pytest.raises(cs.ContentError, match="reserved"):
        cs.load_exercises(tmp_path)


def test_nav_says_exercises(client):
    html = client.get("/").get_data(as_text=True)
    assert '<span class="label">Exercises</span>' in html


def test_mixer_works_when_the_visitor_has_a_session(client, library):
    # Regression: the template used a variable called "session", which is also Flask's
    # session object; any visitor with session data (CSRF token, sign-in) got a 500.
    with client.session_transaction() as s:
        s["csrf_token"] = "x"
    assert client.get("/workouts/mix").status_code == 200
    resp = client.get("/workouts/mix?g=chest&g=back")
    assert resp.status_code == 200 and "Build your mix" not in resp.get_data(as_text=True)
    assert client.get("/workouts/mix?p=push").status_code == 200
