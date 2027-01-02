"""When a screen in the phone app breaks, the app tells us: POST /api/v1/crash (api.py, no
sign-in, because it can break before there is one), and Nate gets the email he also gets when a
page on the site fails.

What comes in: what broke (the error and the first lines of where), the screen's name
("exercise/[slug]", never which one), the app's version and update, and "iOS 27.0". Nothing
about who: no account, no device id, no IP kept, and the words of an error are cleaned on the
phone (mobile/src/lib/crash.ts) and here again. Nothing is saved but a fingerprint and a count in
`error_alerts`, gone after two days.

One email a day for each thing that breaks, at most ten a day. They don't take from the
site's own twenty.
"""

from __future__ import annotations

import datetime
import hashlib
import re
from typing import Callable, Dict, Optional

EMAILS_PER_DAY = 10
LIMITS = {"error": 300, "where": 1200, "screen": 80, "version": 40, "system": 40}

_PRIVATE = [
    (re.compile(r"[^\s@\"'<>(]+@[^\s@\"'<>)]+\.\w+"), "(email)"),
    (re.compile(r"(https?://[^\s?#\"')]+)[?#][^\s\"')]*"), r"\1"),
    (re.compile(r"\b[0-9a-fA-F]{20,}\b|\b[\w-]{32,}\b"), "(id)"),
]


def without_names(text: str) -> str:
    """An error's words, without addresses, what's after a ? in a link, and long ids."""
    for pattern, instead in _PRIVATE:
        text = pattern.sub(instead, text)
    return text


def clean(data: Dict[str, str]) -> Optional[Dict[str, str]]:
    """The report, short and without control characters; None when it says nothing."""
    report = {}
    for key, most in LIMITS.items():
        text = without_names(str(data.get(key) or "")[: most * 4])
        text = re.sub(r"[^\S\n]+", " ", re.sub(r"[\x00-\x09\x0b-\x1f\x7f]", " ", text))
        if key != "where":
            text = text.replace("\n", " ")
        report[key] = text.strip()[:most]
    report["closed"] = "1" if data.get("closed") in ("1", "true", "True") else ""
    return report if report["error"] else None


def fingerprint(report: Dict[str, str]) -> str:
    """The same for the same thing breaking on another phone or in another version."""
    first = next((line for line in report["where"].split("\n") if line.strip()), "")
    words = re.sub(r"\d+", "#", f"{report['error']}|{first}|{report['screen']}")
    return "app " + hashlib.sha256(words.encode("utf-8")).hexdigest()[:24]


def email_text(report: Dict[str, str], yesterday: int, now: datetime.datetime) -> tuple:
    what = report["error"]
    subject = "The app broke: " + (what[:70] + "…" if len(what) > 70 else what)
    lines = [
        (
            "The Qiltsim app closed by itself on someone's phone."
            if report["closed"]
            else "A screen in the Qiltsim app stopped working on someone's phone."
        ),
        "",
        f"What: {what}",
        f"Screen: {report['screen'] or '?'}",
        f"App: {report['version'] or '?'} · {report['system'] or '?'}",
        f"When: {now:%Y-%m-%d %H:%M} UTC",
    ]
    if yesterday:
        lines.append(f"Yesterday it happened {yesterday} time{'s' if yesterday > 1 else ''}.")
    if report["where"]:
        lines += ["", "Where:", report["where"]]
    lines += [
        "",
        "Paste this to Claude. The next email about this one comes tomorrow at the earliest.",
    ]
    return subject, "\n".join(lines)


def register(
    app, db, send_email: Callable[[str, str], bool]
) -> Callable[[Dict[str, str]], Optional[bool]]:
    """`report(data)`: None when it says nothing, True when an email went out, else False."""

    def count(report: Dict[str, str], now: datetime.datetime) -> Optional[int]:
        """How often it broke yesterday if this is today's first, else None."""
        signature = fingerprint(report)
        day = f"app {now:%Y-%m-%d}"
        one = {"signature": signature, "day": day}
        if db.error_alerts.update_one(one, {"$inc": {"times": 1}}).matched_count:
            return None
        if db.error_alerts.count_documents({"day": day}) >= EMAILS_PER_DAY:
            return None
        made = db.error_alerts.update_one(
            one, {"$inc": {"times": 1}, "$setOnInsert": {"at": now}}, upsert=True
        )
        if made.upserted_id is None:
            return None  # another phone was first, a moment ago
        before = f"app {now - datetime.timedelta(days=1):%Y-%m-%d}"
        last = db.error_alerts.find_one({"signature": signature, "day": before}) or {}
        return int(last.get("times") or 0)

    def report(data: Dict[str, str]) -> Optional[bool]:
        said = clean(data)
        if not said:
            return None
        now = datetime.datetime.utcnow()
        yesterday = count(said, now)
        if yesterday is None:
            return False
        app.logger.warning("The app broke (%s): %s", said["version"] or "?", said["error"])
        return send_email(*email_text(said, yesterday, now))

    return report
