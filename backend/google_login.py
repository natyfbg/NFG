"""Continue with Google: sign up, sign in or connect an account, on the website and in the app.

Off until GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET are set (Render → Environment). Google is
asked for the email address and nothing else; what someone trains or eats never goes there.

- The number Google keeps for a person (`google_sub` on the account) is what signs them in,
  never the email address: an address can change hands.
- An account made with a password never had its email checked. So Google with the same address
  doesn't open it: its password (or a reset by email) is asked for once, and then it's
  connected. Otherwise someone could sign up with your address and wait for you.
- The app opens the same pages in the phone's browser. It starts with `POST /auth/google`,
  which gives it a secret; the browser brings back a code (APP_LINK). Signing in needs both,
  so neither another app that catches the link nor someone who sent you theirs gets in.
"""

from __future__ import annotations

import base64
import datetime as dt
import hashlib
import hmac
import json
import os
import re
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Callable, Optional, Tuple

from bson import ObjectId
from flask import abort, flash, redirect, request, session, url_for
from flask_login import current_user
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError, PyMongoError

CLIENT_ID = (os.getenv("GOOGLE_CLIENT_ID") or "").strip()
CLIENT_SECRET = (os.getenv("GOOGLE_CLIENT_SECRET") or "").strip()
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"  # noqa: S105 (an address, not a secret)
ISSUERS = ("https://accounts.google.com", "accounts.google.com")
APP_LINK = "qiltsim://google"  # the app's own address (`scheme` in mobile/app.json)

SECONDS = 8  # how long to wait for Google
MINUTES = 15  # from tapping the button to being back
STARTS_PER_HOUR = 30  # from the app, per network address
SLOW = "That took too long. Try Google again."
FAILED = "Google didn't answer. Try again, or use your password."
INACTIVE = "This account is inactive."
TAKEN = "That Google account already belongs to another Qiltsim account."
HAS_PASSWORD = "You already have an account with this email. Enter its password once."


class GoogleError(Exception):
    """Google said no, or something we can't trust. The text is for the log."""


def enabled() -> bool:
    return bool(CLIENT_ID and CLIENT_SECRET)


def _now() -> dt.datetime:
    return dt.datetime.utcnow()


def _hash(value: str) -> str:
    return hashlib.sha256((value or "").encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------
# Talking to Google (OpenID Connect, the server's own part of it)
# --------------------------------------------------------------------------
def _ask(code: str, redirect_uri: str) -> dict:
    data = urllib.parse.urlencode(
        {
            "code": code,
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        }
    ).encode("ascii")
    try:
        with urllib.request.urlopen(TOKEN_URL, data=data, timeout=SECONDS) as resp:  # noqa: S310
            return json.loads(resp.read(200_000))
    except urllib.error.HTTPError as e:
        raise GoogleError(f"token request refused ({e.code})") from None
    except (OSError, ValueError) as e:
        raise GoogleError(f"token request failed ({type(e).__name__})") from None


def who_is(code: str, redirect_uri: str, nonce: str) -> dict:
    """{"sub", "email"} for the code Google sent back. The answer comes straight from Google
    over TLS, so its signature needs no second check; what it says does."""
    token = str(_ask(code, redirect_uri).get("id_token") or "")
    try:
        body = token.split(".")[1]
        said = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    except (IndexError, ValueError):
        raise GoogleError("no readable id_token") from None
    sub, email = str(said.get("sub") or ""), str(said.get("email") or "").strip()
    if said.get("iss") not in ISSUERS or said.get("aud") != CLIENT_ID:
        raise GoogleError("id_token is not for us")
    if float(said.get("exp") or 0) < time.time():
        raise GoogleError("id_token is too old")
    if not hmac.compare_digest(str(said.get("nonce") or ""), nonce or "-"):
        raise GoogleError("id_token is from another visit")
    if not sub or "@" not in email or said.get("email_verified") not in (True, "true"):
        raise GoogleError("no checked email address")
    return {"sub": sub, "email": email}


# --------------------------------------------------------------------------
# Whose account is it
# --------------------------------------------------------------------------
def connect(db, user_id, who: dict) -> Optional[dict]:
    """Put a Google account on a Qiltsim account. None when another one has it."""
    try:
        return db.users.find_one_and_update(
            {"_id": user_id},
            {"$set": {"google_sub": who["sub"], "google_email": who["email"]}},
            return_document=ReturnDocument.AFTER,
        )
    except DuplicateKeyError:
        return None


def settle(db, who: dict, member_id=None) -> Tuple[str, Optional[dict]]:
    """What this Google account means here: ("connected" | "taken", user) for someone signed
    in, else ("known" | "inactive" | "password" | "new", user)."""
    owner = db.users.find_one({"google_sub": who["sub"]})
    if member_id is not None:
        if owner and owner["_id"] != member_id:
            return "taken", None
        user = connect(db, member_id, who)
        return ("connected", user) if user else ("taken", None)
    if owner:
        return ("inactive" if owner.get("active") is False else "known"), owner
    user = db.users.find_one({"email_lower": who["email"].lower()})
    return ("password", user) if user else ("new", None)


def username_for(email: str, taken: Callable[[str], bool]) -> str:
    """A free username from the address: 'nate.g+gym@…' -> nate_g, then nate_g2, nate_g3…"""
    base = email.split("@")[0].split("+")[0].lower()
    base = re.sub(r"_+", "_", re.sub(r"[^a-z0-9_]", "_", base)).strip("_")[:24]
    base = base if len(base) >= 3 else (base + "_lifter").strip("_")
    for n in range(1, 50):
        name = base if n == 1 else f"{base}{n}"
        if not taken(name):
            return name
    return f"{base}{secrets.randbelow(900_000) + 100_000}"


def waiting_email() -> str:
    """The address of the Google account that waits for its Qiltsim password, for the page."""
    waiting = session.get("google_link") or {}
    return waiting.get("email", "") if time.time() - waiting.get("at", 0) < MINUTES * 60 else ""


def finish_link(db, user: dict) -> bool:
    """After a password (or a reset by email) was right: connect the Google account that was
    waiting for it. Only to the account with the same address."""
    email, who = waiting_email(), session.pop("google_link", None)
    return email.lower() == user.get("email_lower") and bool(connect(db, user["_id"], who))


# --------------------------------------------------------------------------
# The app's part (api.py): a secret on the phone, a code through the browser
# --------------------------------------------------------------------------
def app_start(db, ip_key: str) -> Optional[Tuple[str, str]]:
    """(visit id for the web address, secret for the phone), or None: too many from here."""
    since = _now() - dt.timedelta(hours=1)
    if (
        db.google_visits.count_documents({"ip_key": ip_key, "created_at": {"$gte": since}})
        >= STARTS_PER_HOUR
    ):
        return None
    visit, secret = secrets.token_urlsafe(24), secrets.token_urlsafe(32)
    db.google_visits.insert_one(
        {"visit": visit, "secret_hash": _hash(secret), "ip_key": ip_key, "created_at": _now()}
    )
    return visit, secret


def app_who(db, secret: str, code: str, *, keep: bool = False) -> Optional[dict]:
    """Who came back from the browser, once. `keep` leaves it for one more step."""
    fresh = {"$gte": _now() - dt.timedelta(minutes=MINUTES)}
    query = {"secret_hash": _hash(secret), "code_hash": _hash(code), "created_at": fresh}
    if not secret or not code:
        return None
    doc = db.google_visits.find_one(query) if keep else db.google_visits.find_one_and_delete(query)
    return {"sub": doc["sub"], "email": doc["email"]} if doc else None


def app_link(**query) -> str:
    return f"{APP_LINK}?{urllib.parse.urlencode(query)}"


# --------------------------------------------------------------------------
# The website's part
# --------------------------------------------------------------------------
def register(
    app,
    *,
    db,
    public_base: Callable[[], str],
    safe_path: Callable[[str], bool],
    sign_in: Callable[[dict], None],
    create_member: Callable[[dict], dict],
) -> None:
    app.jinja_env.globals.update(google_enabled=enabled, google_waiting=waiting_email)
    try:
        db.users.create_index("google_sub", unique=True, sparse=True)
        # An hour, for the count per network address; a visit itself is good for MINUTES.
        db.google_visits.create_index("created_at", expireAfterSeconds=60 * 60)
        db.google_visits.create_index("visit", unique=True)
    except PyMongoError as e:
        app.logger.warning("Google sign-in indexes not created: %s", type(e).__name__)

    def member_id() -> Optional[ObjectId]:
        """The signed-in account's id, or None (load_user has looked it up already)."""
        oid = getattr(current_user, "user_oid", None)
        return ObjectId(oid) if oid else None

    def callback_url() -> str:
        return public_base() + url_for("google_callback")

    @app.get("/account/google")
    def google_start():
        """Off to Google. ?next= as on the sign-in page; ?app= when the phone app opened it."""
        if not enabled():
            abort(404)
        visit = (request.args.get("app") or "").strip()
        fresh = {"$gte": _now() - dt.timedelta(minutes=MINUTES)}
        if visit and not db.google_visits.find_one(
            {"visit": visit, "code_hash": None, "created_at": fresh}
        ):
            return redirect(app_link(error="slow"))
        nxt = (request.args.get("next") or "").strip()
        trip = {"state": secrets.token_urlsafe(24), "nonce": secrets.token_urlsafe(24)}
        trip.update(at=int(time.time()), app=visit, next=nxt if safe_path(nxt) else "")
        session["google"] = trip
        query = {
            "client_id": CLIENT_ID,
            "redirect_uri": callback_url(),
            "response_type": "code",
            "scope": "openid email",
            "state": trip["state"],
            "nonce": trip["nonce"],
            "prompt": "select_account",
        }
        return redirect(f"{AUTH_URL}?{urllib.parse.urlencode(query)}")

    @app.get("/account/google/callback")
    def google_callback():
        trip = session.pop("google", None) or {}
        mine = hmac.compare_digest(str(trip.get("state") or ""), request.args.get("state") or "-")
        visit = trip.get("app") if mine else ""
        here = member_id() if not visit else None
        back = url_for(
            "account_profile" if here else "account_login", next=trip.get("next") or None
        )

        def stop(problem: str, code: str, kind: str = "danger"):
            if visit:
                return redirect(app_link(error=code))
            if problem:
                flash(problem, kind)
            return redirect(back)

        if not mine or time.time() - trip.get("at", 0) > MINUTES * 60:
            return stop(SLOW, "slow")
        if request.args.get("error"):  # they pressed Cancel at Google
            return stop("", "cancelled")
        try:
            who = who_is(request.args.get("code") or "", callback_url(), trip["nonce"])
        except GoogleError as e:
            app.logger.warning("Google sign-in stopped: %s", e)
            return stop(FAILED, "failed")

        if visit:  # the app decides what to do with it, with its secret (POST /auth/google/finish)
            code = secrets.token_urlsafe(32)
            done = db.google_visits.update_one(
                {"visit": visit, "code_hash": None}, {"$set": {"code_hash": _hash(code), **who}}
            )
            return redirect(app_link(code=code) if done.modified_count else app_link(error="slow"))

        what, user = settle(db, who, here)
        if what == "connected":
            flash("Google is connected. Next time, one tap signs you in.", "success")
            return redirect(back)
        if what in ("taken", "inactive"):
            return stop(TAKEN if what == "taken" else INACTIVE, what)
        if what == "password":
            session["google_link"] = {**who, "at": int(time.time())}
            return redirect(back)  # the sign-in page says so and has the email filled in
        if what == "new":
            user = create_member(who)
        sign_in(user)
        nxt = trip.get("next") or None
        if what == "new":
            flash("Account created.", "success")
            return redirect(url_for("onboarding_start", next=nxt))
        flash("Signed in.", "success")
        return redirect(nxt or url_for("home"))

    @app.post("/account/google/disconnect")
    def google_disconnect():
        here = member_id()
        if here is None:
            abort(404)
        if disconnect(db, here):
            flash("Google is disconnected. Your password still signs you in.", "success")
        return redirect(url_for("account_profile") + "#google")


def disconnect(db, user_id) -> bool:
    """Only from an account that has a password: it would lose its only way in."""
    done = db.users.update_one(
        {"_id": user_id, "password_hash": {"$exists": True}},
        {"$unset": {"google_sub": "", "google_email": ""}},
    )
    return bool(done.modified_count)
