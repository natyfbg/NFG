"""A shared link opens in the iPhone app (app_links.py)."""

import fnmatch
import json
from pathlib import Path

import app_links
from flask import Flask

APP_JSON = Path(__file__).resolve().parents[2] / "mobile" / "app.json"


def _opens(path):
    """Apple's rule: the first component that fits counts."""
    rules = app_links.association("TEAM")["applinks"]["details"][0]["components"]
    for rule in rules:
        if fnmatch.fnmatchcase(path, rule["/"]):
            return not rule.get("exclude")
    return False


def test_what_people_share_opens_the_app():
    for path in (
        *("/session/push/beginner/home", "/coach/iron-garden", "/workouts/goblet-squat"),
        *("/programs/8-week-challenge", "/programs/power-and-size/advanced/gym/upper-a"),
        "/recipes/banana-protein-pancakes",
    ):
        assert _opens(path), path
    for path in (
        *("/", "/workouts", "/workouts/browse", "/workouts/mix", "/programs", "/programs/build"),
        *("/account/login", "/admin", "/recipes", "/train", "/privacy", "/account/reset/abc"),
    ):
        assert not _opens(path), path


def test_the_file_is_there_once_the_team_is_known(client):
    assert client.get("/.well-known/apple-app-site-association").status_code == 404
    app = Flask(__name__)
    app_links.register(app, "ABCDE12345")
    got = app.test_client().get("/.well-known/apple-app-site-association")
    assert got.status_code == 200 and got.mimetype == "application/json"
    assert got.get_json()["webcredentials"]["apps"] == ["ABCDE12345.com.qiltsim.app"]


def test_the_app_says_the_same():
    ios = json.loads(APP_JSON.read_text(encoding="utf-8"))["expo"]["ios"]
    assert ios["bundleIdentifier"] == app_links.BUNDLE
    assert ios["associatedDomains"] == ["applinks:qiltsim.com", "webcredentials:qiltsim.com"]
