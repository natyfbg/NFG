"""Exercises landing, browse filters, global search, exercise page and app shell."""

import re

import content_sync as cs
import pytest

BASE = {"status": "published", "level": "beginner", "category": "strength"}


def ex(slug, name, primary, secondary=(), equipment=(), movement="horizontal_push", **extra):
    return {
        **BASE,
        "slug": slug,
        "name": name,
        "movement": movement,
        "muscles": {"primary": list(primary), "secondary": list(secondary)},
        "equipment": list(equipment),
        **extra,
    }


LIBRARY = [
    ex(
        "floor-press",
        "Floor Press",
        ["chest"],
        ["triceps"],
        summary="Press from the floor.",
        setup=["Lie on the floor."],
        steps=["Press up.", "Lower down."],
        cues=["Elbows at 45."],
        mistakes=["Bouncing."],
        safety=["Go light."],
        regressions=["wall-press"],
        progressions=["bench-press"],
        videos={
            "youtube": "https://www.youtube.com/watch?v=abcdefghijk",
            "tiktok": "https://www.tiktok.com/@nfg/video/123",
        },
    ),
    ex("wall-press", "Wall Press", ["chest"]),
    ex(
        "bench-press",
        "Bench Press",
        ["chest"],
        ["triceps"],
        ["barbell", "bench"],
        level="intermediate",
    ),
    ex("db-row", "DB Row", ["lats"], ["biceps"], ["dumbbell"], movement="horizontal_pull"),
    ex("cable-row", "Cable Row", ["lats"], [], ["cable"], movement="horizontal_pull"),
    ex("draft-press", "Draft Press", ["chest"], status="draft"),
]


@pytest.fixture
def library(nfg_app):
    cs.apply_sync(nfg_app.db, cs.plan_sync(nfg_app.db, LIBRARY))
    return nfg_app.db


# --------------------------------------------------------------------------
# Exercises landing
# --------------------------------------------------------------------------


def test_landing_shows_tiles_without_bloat(client, library):
    html = client.get("/workouts").get_data(as_text=True)
    assert "Muscle groups" in html and "Equipment" in html and "Level" in html
    assert "Bodyweight" in html and "Barbell" in html and "Cables" in html
    assert "Use the library to learn movements" not in html  # old intro copy removed
    assert 'placeholder="Search exercises"' in html  # no count: it distracted (Nate, 2027-01-01)


def test_landing_ignores_remembered_environment(client, library):
    # Picking "Home" on the Home page must not follow people into the catalogue.
    client.set_cookie("nfg_env", "home")
    resp = client.get("/workouts?env=home")
    html = resp.get_data(as_text=True)
    assert "Barbell" in html and "Cables" in html and "Dumbbells" in html
    assert "At home" not in html
    assert not any(c.startswith("nfg_env") for c in resp.headers.getlist("Set-Cookie"))


def test_landing_sections(client, library):
    html = client.get("/workouts").get_data(as_text=True)
    assert "New in the library" in html
    for text in ("Simple, stable moves", "More load, balance", "Heavy, technical"):
        assert text in html
    assert "Anywhere" in html and "Home kit &amp; gym" in html  # tiles say where it works
    # 14 muscle groups: six shown, the rest behind "Show all".
    assert "Show all 14 muscle groups" in html and 'data-more-visible="6"' in html


def test_landing_puts_groups_with_exercises_first(nfg_app, library):
    with nfg_app.app.test_request_context("/"):
        cards = nfg_app._ordered_group_cards("hybrid")
    keys = [c["key"] for c in cards]
    filled = [c["key"] for c in cards if c["count"]]
    assert keys[: len(filled)] == filled
    assert keys.index("chest") < keys.index("back")  # curated order kept


# --------------------------------------------------------------------------
# Browse
# --------------------------------------------------------------------------


def _names(html):
    return [
        n for n in ("Floor Press", "Wall Press", "Bench Press", "DB Row", "Cable Row") if n in html
    ]


@pytest.mark.parametrize(
    "query, expected",
    [
        ("", ["Floor Press", "Wall Press", "Bench Press", "DB Row", "Cable Row"]),
        ("?group=back", ["DB Row", "Cable Row"]),
        ("?eq=bodyweight", ["Floor Press", "Wall Press"]),
        ("?eq=barbell", ["Bench Press"]),
        ("?level=Intermediate", ["Bench Press"]),
        ("?env=home", ["Floor Press", "Wall Press"]),  # dumbbells are hybrid kit now
        ("?env=hybrid", ["Floor Press", "Wall Press", "DB Row"]),
        ("?q=row", ["DB Row", "Cable Row"]),
        ("?body=Back", ["DB Row", "Cable Row"]),  # legacy label filter still works
        ("?group=wings", ["Floor Press", "Wall Press", "Bench Press", "DB Row", "Cable Row"]),
    ],
)
def test_browse_filters(client, library, query, expected):
    html = client.get("/workouts/browse" + query).get_data(as_text=True)
    assert _names(html) == [n for n in _names(" ".join(expected))]
    assert "Draft Press" not in html


def test_browse_active_filter_chips_remove_one_filter(client, library):
    html = client.get("/workouts/browse?group=chest&eq=bodyweight").get_data(as_text=True)
    assert "Remove filter Chest" in html and "Remove filter Bodyweight" in html
    assert 'href="/workouts/browse?eq=bodyweight"' in html  # removing Chest keeps equipment
    assert "Clear all" in html  # two filters: one tap clears both
    assert 'class="nfg-fchip is-on" href="#filterPanel" data-filter-open="muscles"' in html


def test_browse_paginates_with_numbers(client, library):
    html = client.get("/workouts/browse?per_page=2").get_data(as_text=True)
    assert 'aria-current="page">1<' in html
    assert "/workouts/browse?page=2&amp;per_page=2" in html
    assert "/workouts/browse?page=3&amp;per_page=2" in html
    last = client.get("/workouts/browse?per_page=2&page=99").get_data(as_text=True)
    assert 'aria-current="page">3<' in last  # out-of-range page clamps to the last page


def test_browse_filter_panel_present(client, library):
    html = client.get("/workouts/browse").get_data(as_text=True)
    assert 'id="filterPanel"' in html and "data-filterbar" in html
    # The Filters button opens everything; each chip opens a dropdown with just its filter.
    assert 'data-filter-open="all"' in html
    for section in ("muscles", "equipment", "level"):
        assert f'data-filter-open="{section}"' in html
        assert f'data-filter-section="{section}"' in html
    for legend in ("Muscles", "Equipment"):  # rows that fold open in the full panel
        assert f'<legend class="visually-hidden">{legend}</legend>' in html
    for legend in ("Level", "Training at", "Sort"):  # switches
        assert f'<legend class="nfg-fsec-name">{legend}</legend>' in html
    assert 'type="checkbox" name="group"' in html  # muscles: many
    assert 'type="radio" name="eq"' in html and 'type="radio" name="level"' in html  # one each


def test_browse_filter_bar_counts_active_filters(client, library):
    url = "/workouts/browse?group=chest&eq=bodyweight&level=Beginner"
    html = client.get(url).get_data(as_text=True)
    assert '<span class="visually-hidden">All filters</span>' in html
    assert '<span class="visually-hidden"> on</span>' in html
    assert '<span class="nfg-fchip-count">3</span>' in html
    assert '<span class="nfg-fsec-value" data-filter-value="equipment">Bodyweight</span>' in html
    plain = client.get("/workouts/browse").get_data(as_text=True)
    assert '<span class="visually-hidden">All filters</span>' in plain
    assert "nfg-fchip-count" not in plain


# --------------------------------------------------------------------------
# Global search
# --------------------------------------------------------------------------


def test_search_without_query_shows_search_page(client, library):
    resp = client.get("/search")
    assert resp.status_code == 200
    assert "autofocus" in resp.get_data(as_text=True)


def test_search_finds_exercises_and_programs(client, library):
    html = client.get("/search?q=challenge").get_data(as_text=True)
    assert "8 Week Challenge" in html
    html = client.get("/search?q=press").get_data(as_text=True)
    assert "Floor Press" in html and "Draft Press" not in html


def test_search_programs_skip_internal_tracks(client, library):
    html = client.get("/search?q=beginner").get_data(as_text=True)
    assert "8 Week Challenge — Beginner" not in html


# --------------------------------------------------------------------------
# Exercise page
# --------------------------------------------------------------------------


def test_exercise_page_layout(client, library):
    html = client.get("/workouts/floor-press").get_data(as_text=True)
    assert (
        'nfg-mchip is-primary" style="--group-color: #D63A2F;" href="/workouts/mix?g=chest">Chest<'
        in html
    )
    assert "nfg-mchip is-primary" in html and ">Triceps<" in html
    assert 'id="howToSheet"' in html and "nfg-help-btn" in html
    assert "Easier" in html and "Wall Press" in html
    assert "Harder" in html and "Bench Press" in html
    assert "Overview" not in html and "Difficulty tier" not in html


def test_video_links_only_for_safe_platform_urls(client, library):
    html = client.get("/workouts/floor-press").get_data(as_text=True)
    assert 'href="https://www.youtube.com/watch?v=abcdefghijk"' in html
    assert 'href="https://www.tiktok.com/@nfg/video/123"' in html
    assert "is-instagram" not in html
    assert 'rel="noopener noreferrer"' in html


def test_no_howto_sheet_without_instructions(client, library):
    html = client.get("/workouts/wall-press").get_data(as_text=True)
    assert 'id="howToSheet"' not in html and "nfg-help-btn" not in html


def test_more_like_this_excludes_self_and_variations(nfg_app, library):
    with nfg_app.app.test_request_context("/"):
        w = library.workouts.find_one({"slug": "floor-press"})
        related = nfg_app._related_exercises(w, ["floor-press", "wall-press", "bench-press"])
    slugs = [r["slug"] for r in related]
    assert "floor-press" not in slugs and "wall-press" not in slugs and "bench-press" not in slugs


@pytest.mark.parametrize(
    "url, ok",
    [
        ("https://www.youtube.com/watch?v=x", True),
        ("https://youtu.be/x", True),
        ("https://www.instagram.com/reel/x", True),
        ("http://www.youtube.com/watch?v=x", False),
        ("https://evil.example/youtube.com", False),
        ("https://youtube.com.evil.example/x", False),
        ("javascript:alert(1)", False),
    ],
)
def test_safe_video_url(nfg_app, url, ok):
    assert nfg_app._is_safe_video_url(url) is ok


def test_content_rejects_bad_video_links(tmp_path):
    import yaml

    data = ex("bad-video", "Bad Video", ["chest"], videos={"youtube": "https://evil.example/v"})
    (tmp_path / "bad-video.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    with pytest.raises(cs.ContentError, match="videos.youtube"):
        cs.load_exercises(tmp_path)


# --------------------------------------------------------------------------
# App shell
# --------------------------------------------------------------------------


def test_top_bar_has_global_search_and_icons(client):
    html = client.get("/").get_data(as_text=True)
    assert 'class="nfg-topsearch" action="/search"' in html
    assert 'aria-label="Search"' in html
    assert "bi-house-door-fill" in html  # active Home icon in the bottom nav
    assert "About Qiltsim" in html


def test_navbar_wordmark_and_icons_only_when_files_exist(client, nfg_app, monkeypatch, tmp_path):
    monkeypatch.setattr(nfg_app, "BRAND_DIR", str(tmp_path))
    html = client.get("/").get_data(as_text=True)
    assert 'class="nfg-brand-word">Qiltsim<' in html and 'rel="icon"' not in html
    (tmp_path / "logo-128.png").write_bytes(b"png")
    (tmp_path / "favicon-32.png").write_bytes(b"png")
    html = client.get("/").get_data(as_text=True)
    assert 'rel="icon"' in html
    assert "nfg-brand-logo" in html  # logo tile next to the wordmark


# --------------------------------------------------------------------------
# Session presets (Push / Pull / Lower / Core with focus variants)
# --------------------------------------------------------------------------

SESSION_LIBRARY = [
    ex(
        "pull-up",
        "Pull Up",
        ["lats"],
        ["biceps"],
        ["pullup_bar"],
        movement="vertical_pull",
        mechanics="compound",
    ),
    ex(
        "cable-row-2",
        "Seated Row",
        ["upper_back", "lats"],
        ["biceps"],
        ["cable"],
        movement="horizontal_pull",
        mechanics="compound",
    ),
    ex("curl", "Curl", ["biceps"], [], ["dumbbell"], movement="isolation", mechanics="isolation"),
    ex(
        "chin-up",
        "Chin Up",
        ["biceps", "lats"],
        [],
        ["pullup_bar"],
        movement="vertical_pull",
        mechanics="compound",
    ),
    ex("raise", "Calf Raise", ["calves"], [], [], movement="isolation", mechanics="isolation"),
    ex(
        "squat",
        "Squat",
        ["quads", "glutes"],
        [],
        ["barbell"],
        movement="squat",
        mechanics="compound",
    ),
    ex(
        "rdl",
        "RDL",
        ["hamstrings", "glutes"],
        [],
        ["dumbbell"],
        movement="hinge",
        mechanics="compound",
    ),
]


@pytest.fixture
def sessions(nfg_app):
    cs.apply_sync(nfg_app.db, cs.plan_sync(nfg_app.db, SESSION_LIBRARY))
    return nfg_app


def _built(nfg_app, key, adds=(), env="gym", level="advanced"):
    import session_builder as sb
    import taxonomy as tx

    with nfg_app.app.test_request_context("/"):
        pool = nfg_app._library_for_env(env)
        return sb.build_session(pool, tx.SESSION_PRESETS[key], level, list(adds))


def _session(nfg_app, key, adds=(), env="gym", level="advanced"):
    built = _built(nfg_app, key, adds, env, level)
    return built["main"] + built["secondary"] + built["more"]


def test_presets_reference_real_taxonomy_keys():
    import taxonomy as tx

    for key, p in tx.SESSION_PRESETS.items():
        assert set(p["muscles"]) <= set(tx.MUSCLES), key
        assert set(p["movements"]) | set(p.get("exclude_movements", [])) <= set(tx.MOVEMENTS), key
        assert set(p.get("groups", [])) <= set(tx.MUSCLE_GROUPS), key


def test_vertical_pull_puts_main_lifts_first_and_skips_rows(sessions):
    results = _session(sessions, "pull-vertical")
    names = [r["name"] for r in results]
    assert "Seated Row" not in names  # horizontal pattern excluded
    assert names[:2] == ["Pull Up", "Chin Up"] or names[:2] == ["Chin Up", "Pull Up"]
    assert names.index("Curl") > max(names.index("Pull Up"), names.index("Chin Up"))
    assert all(r["scheme"] for r in results)  # every row says sets x reps


def test_horizontal_pull_keeps_rows_and_curls(sessions):
    names = [r["name"] for r in _session(sessions, "pull-horizontal")]
    assert "Seated Row" in names and "Curl" in names
    assert "Pull Up" not in names and "Chin Up" not in names


def test_lower_focus_splits_quad_and_hip_dominant(sessions):
    quad = [r["name"] for r in _session(sessions, "lower-quad")]
    hip = [r["name"] for r in _session(sessions, "lower-hip")]
    assert "Squat" in quad and "RDL" not in quad
    assert "RDL" in hip and "Squat" not in hip
    assert "Calf Raise" in quad and "Calf Raise" in hip  # calves go with any lower day


def test_add_options_join_the_secondary_lifts(sessions):
    plain = _built(sessions, "lower-hip")
    added = _built(sessions, "lower-hip", ["calves"])
    assert not any(r.get("added_by") for r in plain["secondary"])
    assert "Calf Raise" in [r["name"] for r in plain["main"] + plain["secondary"]]
    # Pull days offer rear delts, traps and forearms; calves are not a pull add-on.
    pull = _built(sessions, "pull", ["calves"])
    assert "Calf Raise" not in [r["name"] for r in pull["main"] + pull["secondary"]]
    assert added["count"] >= plain["count"]


def test_session_page_shows_focus_options_and_sections(client, sessions):
    html = client.get("/workouts/mix?p=pull-vertical").get_data(as_text=True)
    assert '<h1 class="nfg-page-title">Vertical pull</h1>' in html
    assert 'class="nfg-drop-opt is-on" href="/workouts/mix?p=pull-vertical' in html
    assert "Full pull" in html and "Horizontal pull" in html  # in the title's pop-up
    assert "Main lifts" in html and "Accessories" not in html
    assert "/workouts/mix?p=pull-vertical&amp;add=rear_delts#secondary" in html  # Add buttons
    assert "Rear delts" in html and "Traps" in html and "Forearms" in html
    assert 'href="/workouts/mix?p=pull-vertical&amp;level=intermediate"' in html  # level switch


def test_session_level_is_remembered(client, sessions):
    resp = client.get("/workouts/mix?p=pull&level=intermediate")
    assert any("nfg_level=intermediate" in c for c in resp.headers.getlist("Set-Cookie"))
    html = client.get("/workouts/mix?p=pull").get_data(as_text=True)
    assert 'class="nfg-seg-opt is-on" href="/workouts/mix?p=pull&amp;level=intermediate"' in html


def test_old_addon_links_still_work(client, sessions):
    html = client.get("/workouts/mix?p=pull&g=forearms").get_data(as_text=True)
    assert 'aria-label="Remove Forearms"' in html


def test_unknown_preset_falls_back_to_mixer(client, sessions):
    html = client.get("/workouts/mix?p=nope").get_data(as_text=True)
    assert "What do you want to train?" in html


# --------------------------------------------------------------------------
# Sprint: environment scope, popup how-to, top bar, swipe prefetch
# --------------------------------------------------------------------------


def test_browse_ignores_remembered_environment(client, library):
    client.set_cookie("nfg_env", "home")
    resp = client.get("/workouts/browse")
    html = resp.get_data(as_text=True)
    assert _names(html) == ["Floor Press", "Wall Press", "Bench Press", "DB Row", "Cable Row"]
    assert not any(c.startswith("nfg_env") for c in resp.headers.getlist("Set-Cookie"))


def test_browse_env_filter_is_explicit_and_kept_across_pages(client, library):
    resp = client.get("/workouts/browse?env=home&per_page=1")
    html = resp.get_data(as_text=True)
    assert not any(c.startswith("nfg_env") for c in resp.headers.getlist("Set-Cookie"))
    assert "At home" in html
    assert "env=home" in html and "page=2" in html  # pager keeps the filter


def test_howto_is_a_small_popup(client, library):
    html = client.get("/workouts/floor-press").get_data(as_text=True)
    assert 'class="modal fade nfg-howto"' in html
    assert 'data-bs-toggle="modal" data-bs-target="#howToSheet"' in html
    assert "offcanvas-bottom nfg-sheet nfg-howto" not in html


def test_top_bar_for_guests(client):
    html = client.get("/").get_data(as_text=True)
    assert ">Sign in</a>" in html and ">Join</a>" in html
    assert 'id="appMenu"' in html and 'aria-controls="appMenu"' in html
    assert 'data-bs-toggle="dropdown"' in html  # small card under the button, not a drawer
    assert "offcanvas-end nfg-menu" not in html
    assert 'id="topSearchDrawer"' in html


def test_swipe_pages_prefetch_their_neighbours(client, library):
    home = client.get("/").get_data(as_text=True)
    assert '<script type="speculationrules">' in home and '["/workouts"]' in home
    exercises = client.get("/workouts").get_data(as_text=True)
    assert '["/", "/programs"]' in exercises
    detail = client.get("/workouts/floor-press").get_data(as_text=True)
    # Sub-pages don't fetch tabs ahead; they only get the press/hover rule for links.
    assert '"source": "list"' not in detail and '"eagerness": "moderate"' in detail


# --------------------------------------------------------------------------
# Muscles combine (AND); live count
# --------------------------------------------------------------------------


def test_browse_several_muscles_must_all_match(client, nfg_app):
    import content_sync as cs

    base = {
        "status": "published",
        "level": "beginner",
        "category": "strength",
        "movement": "horizontal_push",
        "equipment": [],
        "summary": "x",
        "steps": ["x"],
        "cues": ["x"],
    }
    exercises = [
        {
            **base,
            "slug": "press-a",
            "name": "Press A",
            "muscles": {"primary": ["chest"], "secondary": ["triceps"]},
        },
        {
            **base,
            "slug": "press-b",
            "name": "Press B",
            "muscles": {"primary": ["chest"], "secondary": []},
        },
        {
            **base,
            "slug": "dip-c",
            "name": "Dip C",
            "muscles": {"primary": ["triceps", "chest"], "secondary": []},
        },
    ]
    cs.apply_sync(nfg_app.db, cs.plan_sync(nfg_app.db, exercises))
    html = client.get("/workouts/browse?group=chest&group=triceps").get_data(as_text=True)
    assert "Press A" in html and "Dip C" in html and "Press B" not in html
    assert html.index("Dip C") < html.index("Press A")  # both as main targets ranks first
    assert (
        client.get("/workouts/browse?group=chest,triceps").get_data(as_text=True).count("Press B")
        == 0
    )
    resp = client.get("/workouts/browse/count?group=chest&group=triceps")
    assert resp.get_json() == {"total": 2}
    html = client.get("/workouts/browse?group=chest&group=calves").get_data(as_text=True)
    assert "No exercise works all of these muscles yet." in html
    assert "Remove Calves" in html and 'href="/workouts/browse?group=chest"' in html


def test_every_card_has_its_body_drawing(client):
    """Session and muscle-group cards point at a drawing (bodyglyphs.py): a new split or
    group needs one too."""
    import bodyglyphs
    import taxonomy as tx

    splits = [s["key"] for s in tx.SESSION_SPLITS if s.get("home") is not False]
    groups = [f"g-{k}" for k in tx.MUSCLE_GROUPS if k not in ("cardio", "mobility")]
    for key in splits + groups:
        assert key in bodyglyphs.CARDS, key
        assert client.get(f"/static/img/body/{key}.svg").status_code == 200, key


def test_dark_is_only_a_block_of_colours(client):
    """Both themes share every rule; dark swaps the variables and nothing else."""
    css = client.get("/static/css/app.css").get_data(as_text=True)
    assert css.count('data-theme="dark"') == 1
    light, dark = (
        re.findall(r"(?m)^  (--[\w-]+):", css[css.index(start) :].split("\n}")[0])
        for start in (":root{", ':root[data-theme="dark"]{')
    )
    assert set(dark) <= set(light)  # nothing exists in dark only
    client.set_cookie("nfg_theme", "dark")
    page = client.get("/").get_data(as_text=True)
    assert '<meta name="theme-color" content="#3a2d0c">' in page
