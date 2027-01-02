"""A shared link opens in the iPhone app where that's installed, and in the browser where it isn't.

iPhones ask the website which of its addresses belong to which app, when the app is installed:
/.well-known/apple-app-site-association. The app says the same about the website (app.json,
`associatedDomains`: from the first build after 0.4.0) and turns the address into a screen
(mobile/src/lib/links.ts). `webcredentials` lets the phone offer the password it saved for the
website. Android has its own file, assetlinks.json, for when that app is there.
"""

from __future__ import annotations

from apple_login import TEAM_ID
from flask import Flask, abort, g, jsonify

BUNDLE = "com.qiltsim.app"
# The first that fits counts. Lists and tools stay in the browser.
LISTS = ("browse", "all", "mix", "styles", "body-parts", "session")
WEB = tuple(f"/workouts/{x}*" for x in LISTS) + ("/programs/build*",)
APP = ("/session/*", "/coach/?*", "/workouts/?*", "/programs/?*", "/recipes/?*")


def association(team: str) -> dict:
    name = f"{team}.{BUNDLE}"
    paths = [{"/": p, "exclude": True} for p in WEB] + [{"/": p} for p in APP]
    return {
        "applinks": {"details": [{"appIDs": [name], "components": paths}]},
        "webcredentials": {"apps": [name]},
    }


def register(app: Flask, team: str = TEAM_ID) -> None:
    @app.get("/.well-known/apple-app-site-association")
    def apple_app_site_association():
        if not team:
            abort(404)
        g.no_cookies = True
        resp = jsonify(association(team))
        resp.headers["Cache-Control"] = "public, max-age=3600"
        return resp
