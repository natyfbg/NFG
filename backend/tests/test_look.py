"""The look Nate picked on 2027-01-01 ("Color of the day"): our own fonts, and the top of a
page in the color of what it's about (base.html `block wash`, app.css "The colored top")."""

import os
import re

import pytest
import recipes_content as rc
import taxonomy as tx
from test_redesign import library  # noqa: F401  (a fixture)

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GOLD = "#ffcf4a #3a2d0c"


def _wash(html):
    return re.search(r'<html [^>]*data-wash="([^"]+)"', html)[1]


def test_the_top_is_gold_or_the_color_of_the_page(client, library, nfg_app):  # noqa: F811
    for path in ("/", "/workouts", "/programs", "/recipes", "/train", "/about", "/privacy"):
        html = client.get(path).get_data(as_text=True)
        assert _wash(html) == GOLD, path
        assert "nfg-top" in html, path
    chest = " ".join(nfg_app.wash_tints(tx.MUSCLE_GROUPS["chest"]["color"]))
    assert chest != GOLD
    assert _wash(client.get("/workouts/browse?group=chest").get_data(as_text=True)) == chest
    both = client.get("/workouts/browse?group=chest&group=back").get_data(as_text=True)
    assert _wash(both) == GOLD


def test_only_plain_colors_reach_the_style(nfg_app):
    for odd in ("", None, "red", "#fff", "#12345", "#1234567", "#ffffff;--x:1", "var(--x)"):
        assert " ".join(nfg_app.wash_tints(odd)) == GOLD


def _light(color):
    parts = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in parts)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(a, b):
    low, high = sorted((_light(a), _light(b)))
    return (high + 0.05) / (low + 0.05)


def _over(ink, share, paper):
    mixed = (
        round(int(ink[i : i + 2], 16) * share + int(paper[i : i + 2], 16) * (1 - share))
        for i in (1, 3, 5)
    )
    return "#%02x%02x%02x" % tuple(mixed)


def test_text_reads_well_on_every_top(nfg_app):
    """Muted text (app.css --app-text-muted) on each color a page can have: WCAG AA."""
    css = open(os.path.join(HERE, "static", "css", "app.css"), encoding="utf-8").read()
    shares = [float(x) for x in re.findall(r"--app-text-muted: rgba\([\d,]+(\.\d+)\)", css)]
    assert len(shares) == 2  # light, dark
    colors = [""] + [g["color"] for g in tx.MUSCLE_GROUPS.values()]
    colors += [s["color"] for s in tx.SESSION_SPLITS] + [m["color"] for m in rc.MEALS.values()]
    colors += [c for _, _, c in nfg_app.DAY_TYPES if c] + list(nfg_app.FULL_BODY_DAY_COLORS)
    for color in colors:
        light, dark = nfg_app.wash_tints(color)
        assert _contrast(_over("#141413", shares[0], light), light) >= 4.5, color
        assert _contrast(_over("#f4f3ee", shares[1], dark), dark) >= 4.5, color


@pytest.mark.parametrize(
    "title, color",
    [
        ("Push", "#D63A2F"),
        ("Full push", "#D63A2F"),
        ("Leg day", "#2E8A5F"),
        ("Upper B", "#6A44A8"),
        ("Tuesday", ""),
        ("", ""),
        (None, ""),
    ],
)
def test_a_workout_wears_its_days_color(nfg_app, title, color):
    assert nfg_app._day_color(title) == color


def test_fonts_are_ours_and_kept(client):
    css = client.get("/static/css/app.css").get_data(as_text=True)
    files = re.findall(r'url\("\.\./fonts/([\w-]+\.woff2)"\)', css)
    assert len(files) == 4
    for name in files:
        resp = client.get(f"/static/fonts/{name}")
        assert resp.status_code == 200 and resp.data[:4] == b"wOF2"
        assert "immutable" in resp.headers["Cache-Control"]
    html = client.get("/").get_data(as_text=True)
    ahead = re.findall(r'rel="preload" href="/static/fonts/([^"]+)" as="font"', html)
    assert ahead and set(ahead) <= set(files)  # the very same address, or it's fetched twice
    assert "fonts.googleapis" not in html and "fonts.gstatic" not in css


def test_no_labels_in_small_capitals(client):
    css = client.get("/static/css/app.css").get_data(as_text=True)
    loud = re.findall(r"([^{}]*)\{[^{}]*text-transform: uppercase", css)
    assert not [x for x in loud if ".nfg-" in x]
