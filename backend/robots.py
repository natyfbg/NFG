"""Robots: what they may read, and what the ones that don't ask get.

Every page is small, but the site has more addresses than anyone can read: each Muscle Mixer
choice, swap, serving and filter is its own (/workouts/mix?g=chest&g=back&level=...). A robot
that follows links never reaches the end, and what it reads is paid for by the gigabyte
(December 2026: 43 GB, nearly all of it like that). So:

- robots.txt: every page by its plain address, none with choices in it ("?"). Files and the
  pictures of shared links stay open, search engines and messengers need them.
- Robots that read those anyway, and scanners looking for other people's software, get one
  line instead of a page.
- Whoever keeps no cookie and reads page after page is told to slow down. A person has our
  cookie from the second page on.

Messengers that show a preview of a shared link are let through.
"""

from __future__ import annotations

import re
import threading
from time import monotonic
from typing import Callable, Dict, Optional, Tuple

from flask import Flask, Response, g, request

DISALLOW = (
    "/*?",
    "/admin",
    "/account",
    "/login",
    "/favorites",
    "/feedback",
    "/search",
    "/train",
    "/programs/build",
)
ALLOW = ("/static/", "/share/")

NAMES = re.compile(
    r"bot\b|crawl|spider|slurp|scrapy|externalagent|python|curl/|wget|httpx|aiohttp|go-http"
    r"|libwww|java/|axios|node-fetch|headless(?!chrome)",
    re.I,
)
PREVIEWS = re.compile(
    r"facebookexternalhit|facebot|twitterbot|whatsapp|telegrambot|slackbot|discordbot|linkedinbot"
    r"|pinterest|redditbot|skypeuripreview|applebot|embedly|iframely|mastodon|bluesky",
    re.I,
)
# WordPress, settings files, backups: nothing of ours is called like that.
SCANS = re.compile(
    r"^/(?!\.well-known/)(?:\.|wp-|wordpress|cgi-bin|phpmyadmin|vendor/)"
    r"|\.(?:php\d?|aspx?|jsp|cgi|env|git|sql|bak|ini|ya?ml|zip|tar|t?gz|rar|7z|log|pem|key)(?:/|$)",
    re.I,
)

WINDOW = 600  # seconds
MOST = 60  # pages without a cookie, per worker
MOST_KNOWN = 400  # with one
NOT_PAGES = ("/static/", "/share/", "/media/", "/api/", "/health", "/robots.txt", "/sitemap.xml")


def text(sitemap: str) -> str:
    lines = ["User-agent: *"]
    lines += [f"Allow: {path}" for path in ALLOW] + [f"Disallow: {path}" for path in DISALLOW]
    return "\n".join([*lines, "Crawl-delay: 5", "", f"Sitemap: {sitemap}", ""])


class Pace:
    """How many pages each visitor read lately. In this worker's memory: no database, and
    forgotten after ten minutes."""

    def __init__(self, clock: Callable[[], float] = monotonic):
        self.on = True
        self.clock = clock
        self.since = clock()
        self.seen: Dict[str, int] = {}
        self.lock = threading.Lock()

    def count(self, who: str) -> int:
        with self.lock:
            if self.clock() - self.since > WINDOW:
                self.since, self.seen = self.clock(), {}
            self.seen[who] = self.seen.get(who, 0) + 1
            return self.seen[who]


def _line(words: str, status: int) -> Response:
    g.no_cookies = True
    return Response(words + "\n", status=status, mimetype="text/plain")


def register(app: Flask, *, visitor: Callable[[], Tuple[str, bool]], on: bool) -> Pace:
    """`visitor()` is who's asking and whether we know them (they keep our cookie)."""
    pace = Pace()
    pace.on = on

    def guard() -> Optional[Response]:
        if request.method not in ("GET", "HEAD"):
            return None
        path, agent = request.path, request.headers.get("User-Agent", "")
        if SCANS.search(path) and not path.startswith("/static/"):
            return _line("Not found", 404)
        if path.startswith(NOT_PAGES):
            return None
        if PREVIEWS.search(agent):
            return None
        if request.query_string and (not agent or NAMES.search(agent)):
            return _line("Not for robots: see /robots.txt", 403)
        if not pace.on:
            return None
        who, known = visitor()
        if pace.count(who) > (MOST_KNOWN if known else MOST):
            resp = _line("That's a lot of pages. Try again in ten minutes.", 429)
            resp.headers["Retry-After"] = str(WINDOW)
            return resp
        return None

    app.before_request_funcs.setdefault(None, []).insert(0, guard)
    return pace
