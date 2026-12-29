"""Continue with Apple or Google: sign up, sign in or connect an account, on the website and in
the app. The rules are the same for both and live here; google_login.py and apple_login.py say
how each one is talked to, and switch themselves on when their keys are set (Render →
Environment). They're asked for the email address and nothing else; what someone trains or eats
never goes there.

- The number Google or Apple keeps for a person (`google_sub`, `apple_sub` on the account) is
  what signs them in, never the email address: an address can change hands.
- An account made with a password never had its email checked. So Google or Apple with the same
  address doesn't open it: its password (or a reset by email) is asked for once, and then it's
  connected. Otherwise someone could sign up with your address and wait for you.
- The app opens the same pages in the phone's browser. It starts with `POST /auth/<name>`,
  which gives it a secret; the browser brings back a code (app_link). Signing in needs both,
  so neither another app that catches the link nor someone who sent you theirs gets in.
  An iPhone has its own window for Apple and skips the browser (from_phone).
"""

from __future__ import annotations

import base64
import datetime as dt
import hashlib
import hmac
import json
import re
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Callable, List, Optional, Sequence, Tuple

from bson import ObjectId
from flask import abort, flash, g, redirect, render_template, request, session, url_for
from flask_login import current_user
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError, PyMongoError

SECONDS = 8  # how long to wait for an answer
MINUTES = 15  # from tapping the button to being back
STARTS_PER_HOUR = 30  # from the app, per network address
INACTIVE = "This account is inactive."
HAS_PASSWORD = "You already have an account with this email. Enter its password once."
ROUTE = "/account/<any(apple,google):name>"


class SignInError(Exception):
    """They said no, or something we can't trust. The text is for the log."""


class Provider:
    """Google or Apple. `name` is used in addresses, on the account and in the session."""

    name = ""
    label = ""
    issuers: Tuple[str, ...] = ()

    @property
    def sub(self) -> str:  # the fields on the account
        return f"{self.name}_sub"

    @property
    def email(self) -> str:
        return f"{self.name}_email"

    @property
    def slow(self) -> str:
        return f"That took too long. Try {self.label} again."

    @property
    def failed(self) -> str:
        return f"{self.label} didn't answer. Try again, or use your password."

    @property
    def taken(self) -> str:
        return f"That {self.label} account already belongs to another Qiltsim account."

    @property
    def no_email(self) -> str:
        return (
            f"{self.label} didn't share an email address, and a new account needs one. Create "
            f"an account here, then connect {self.label} on your account page."
        )

    def visits(self, db):
        return db[f"{self.name}_visits"]

    def enabled(self) -> bool:
        raise NotImplementedError

    def address(self, redirect_uri: str, state: str, nonce: str) -> str:
        """Where the browser goes to pick an account."""
        raise NotImplementedError

    def who_is(self, code: str, redirect_uri: str, nonce: str) -> dict:
        """{"sub", "email"} for the code that came back. Also "hidden" when the address is a
        stand-in, and "keep": more to save on the account."""
        raise NotImplementedError

    def forget(self, user: dict) -> None:
        """The account is gone or disconnected: tell them, if they want to know."""


# --------------------------------------------------------------------------
# Talking to them (OpenID Connect, the server's own part of it)
# --------------------------------------------------------------------------
def post(url: str, form: dict, seconds: int = SECONDS) -> dict:
    data = urllib.parse.urlencode(form).encode("ascii")
    try:
        with urllib.request.urlopen(url, data=data, timeout=seconds) as resp:  # noqa: S310
            return json.loads(resp.read(200_000) or b"{}")
    except urllib.error.HTTPError as e:
        raise SignInError(f"request refused ({e.code})") from None
    except (OSError, ValueError) as e:
        raise SignInError(f"request failed ({type(e).__name__})") from None


def read_id(answer: dict, issuers: Sequence[str], audience: str, nonce: str) -> dict:
    """What the id_token in their answer says. It comes straight from them over TLS, so its
    signature needs no second check; what it says does."""
    try:
        body = str(answer.get("id_token") or "").split(".")[1]
        said = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    except (IndexError, ValueError):
        raise SignInError("no readable id_token") from None
    if said.get("iss") not in issuers or said.get("aud") != audience:
        raise SignInError("id_token is not for us")
    if float(said.get("exp") or 0) < time.time():
        raise SignInError("id_token is too old")
    if not hmac.compare_digest(str(said.get("nonce") or ""), nonce or "-"):
        raise SignInError("id_token is from another visit")
    if not said.get("sub"):
        raise SignInError("id_token names nobody")
    email = str(said.get("email") or "").strip()
    checked = said.get("email_verified") in (True, "true")
    return {**said, "sub": str(said["sub"]), "email": email if checked and "@" in email else ""}


# --------------------------------------------------------------------------
# Whose account is it
# --------------------------------------------------------------------------
def fields(p: Provider, who: dict) -> dict:
    """What goes on the account."""
    email = {p.email: who["email"]} if who["email"] else {}
    return {p.sub: who["sub"], **email, **(who.get("keep") or {})}


def connect(db, p: Provider, user_id, who: dict) -> Optional[dict]:
    """Put a Google or Apple account on a Qiltsim account. None when another one has it."""
    try:
        return db.users.find_one_and_update(
            {"_id": user_id}, {"$set": fields(p, who)}, return_document=ReturnDocument.AFTER
        )
    except DuplicateKeyError:
        return None


def settle(db, p: Provider, who: dict, member_id=None) -> Tuple[str, Optional[dict]]:
    """What this account means here: ("connected" | "taken", user) for someone signed in, else
    ("known" | "inactive" | "password" | "no_email" | "new", user)."""
    owner = db.users.find_one({p.sub: who["sub"]})
    if member_id is not None:
        if owner and owner["_id"] != member_id:
            return "taken", None
        user = connect(db, p, member_id, who)
        return ("connected", user) if user else ("taken", None)
    if owner:
        if who.get("keep"):
            db.users.update_one({"_id": owner["_id"]}, {"$set": who["keep"]})
        return ("inactive" if owner.get("active") is False else "known"), owner
    if not who["email"]:
        return "no_email", None
    user = db.users.find_one({"email_lower": who["email"].lower()})
    return ("password", user) if user else ("new", None)


def username_for(who: dict, taken: Callable[[str], bool]) -> str:
    """A free username from the address: 'nate.g+gym@…' -> nate_g, then nate_g2, nate_g3…
    A hidden address says nothing about anyone: lifter_ and a number."""
    if who.get("hidden"):
        base, first = "lifter_", 0
    else:
        base = who["email"].split("@")[0].split("+")[0].lower()
        base = re.sub(r"_+", "_", re.sub(r"[^a-z0-9_]", "_", base)).strip("_")[:24]
        base, first = base if len(base) >= 3 else (base + "_lifter").strip("_"), 50
    for n in range(1, first):
        name = base if n == 1 else f"{base}{n}"
        if not taken(name):
            return name
    while True:
        name = f"{base}{secrets.randbelow(900_000) + 100_000}"
        if not taken(name):
            return name


def ways_in(user: dict, providers: Sequence[Provider]) -> int:
    """How many ways there are to sign in to this account."""
    return bool(user.get("password_hash")) + sum(bool(user.get(p.sub)) for p in providers)


def disconnect(db, p: Provider, user_id, providers: Sequence[Provider]) -> bool:
    """Only while there's another way in: a password, or the other one."""
    others = [{"password_hash": {"$exists": True}}]
    others += [{o.sub: {"$exists": True}} for o in providers if o is not p]
    user = db.users.find_one({"_id": user_id, p.sub: {"$exists": True}, "$or": others})
    if not user:
        return False
    ours = {k: "" for k in user if k.startswith(f"{p.name}_")}
    db.users.update_one({"_id": user_id}, {"$unset": ours})
    p.forget(user)
    return True


# --------------------------------------------------------------------------
# The app's part (api.py): a secret on the phone, a code through the browser
# --------------------------------------------------------------------------
def _now() -> dt.datetime:
    return dt.datetime.utcnow()


def _hash(value: str) -> str:
    return hashlib.sha256((value or "").encode("utf-8")).hexdigest()


def _fresh() -> dict:
    return {"$gte": _now() - dt.timedelta(minutes=MINUTES)}


def app_start(db, p: Provider, ip_key: str) -> Optional[Tuple[str, str]]:
    """(visit id for the web address, secret for the phone), or None: too many from here."""
    since = _now() - dt.timedelta(hours=1)
    if (
        p.visits(db).count_documents({"ip_key": ip_key, "created_at": {"$gte": since}})
        >= STARTS_PER_HOUR
    ):
        return None
    visit, secret = secrets.token_urlsafe(24), secrets.token_urlsafe(32)
    p.visits(db).insert_one(
        {"visit": visit, "secret_hash": _hash(secret), "ip_key": ip_key, "created_at": _now()}
    )
    return visit, secret


def _arrived(db, p: Provider, visit: str, who: dict) -> str:
    """Someone came back for this visit: the code that finishes it ("" when it's too late)."""
    code = secrets.token_urlsafe(32)
    done = p.visits(db).update_one(
        {"visit": visit, "code_hash": None}, {"$set": {"code_hash": _hash(code), "who": who}}
    )
    return code if done.modified_count else ""


def from_phone(db, p: Provider, secret: str, their_code: str) -> str:
    """The iPhone's own window instead of the browser: it was given the visit id as its nonce.
    "" when the visit is over; SignInError when they don't confirm it."""
    query = {"secret_hash": _hash(secret), "code_hash": None, "created_at": _fresh()}
    visit = p.visits(db).find_one(query) if secret and their_code else None
    if not visit:
        return ""
    return _arrived(db, p, visit["visit"], p.who_is(their_code, "", visit["visit"]))


def app_who(db, p: Provider, secret: str, code: str, *, keep: bool = False) -> Optional[dict]:
    """Who came back, once. `keep` leaves it for one more step."""
    query = {"secret_hash": _hash(secret), "code_hash": _hash(code), "created_at": _fresh()}
    if not secret or not code:
        return None
    visits = p.visits(db)
    doc = visits.find_one(query) if keep else visits.find_one_and_delete(query)
    return (doc or {}).get("who")


def app_link(p: Provider, **query) -> str:
    """The app's own address (`scheme` in mobile/app.json)."""
    return f"qiltsim://{p.name}?{urllib.parse.urlencode(query)}"


# --------------------------------------------------------------------------
# The website's part
# --------------------------------------------------------------------------
def register(
    app,
    *,
    db,
    csrf,
    providers: Sequence[Provider],
    public_base: Callable[[], str],
    safe_path: Callable[[str], bool],
    sign_in: Callable[[dict], None],
    create_member: Callable[[Provider, dict], dict],
) -> Callable[[dict], List[str]]:
    """The pages under /account/apple and /account/google. Returns `finish_links(user)`: to
    call after a password (or a reset by email) was right."""
    named = {p.name: p for p in providers}

    def waiting(p: Provider) -> dict:
        """The account that waits for its Qiltsim password: {"id", "email", "at"}."""
        link = session.get(f"{p.name}_link") or {}
        return link if time.time() - link.get("at", 0) < MINUTES * 60 else {}

    def sign_in_waits() -> Optional[dict]:
        """For the sign-in page: who waits, and with which address."""
        for p in providers:
            if waiting(p):
                return {"label": p.label, "email": waiting(p)["email"]}
        return None

    def finish_links(user: dict) -> List[str]:
        """Connects what was waiting, only to the account with the same address. The names of
        what's connected now."""
        done = []
        for p in providers:
            link = waiting(p)
            session.pop(f"{p.name}_link", None)
            doc = p.visits(db).find_one_and_delete({"visit": link["id"]}) if link else None
            who = (doc or {}).get("who") or {"email": ""}
            if who["email"].lower() == user.get("email_lower") and connect(db, p, user["_id"], who):
                done.append(p.label)
        return done

    def sign_in_with() -> List[Provider]:
        """The buttons to show. On an iPhone, iPad or Mac, Apple comes first."""
        agent = request.headers.get("User-Agent", "")
        first = "apple" if re.search(r"iPhone|iPad|Macintosh", agent) else "google"
        return sorted((p for p in providers if p.enabled()), key=lambda p: p.name != first)

    app.jinja_env.globals.update(
        sign_in_with=sign_in_with,
        sign_in_waits=sign_in_waits,
        sign_in_ways=lambda user: ways_in(user, providers),
        # For the account page: [(provider, is it connected)].
        sign_in_accounts=lambda user: [
            (p, bool(user.get(p.sub))) for p in providers if p.enabled() or user.get(p.sub)
        ],
    )
    try:
        for p in providers:
            db.users.create_index(p.sub, unique=True, sparse=True)
            # An hour, for the count per network address; a visit itself is good for MINUTES.
            p.visits(db).create_index("created_at", expireAfterSeconds=60 * 60)
            p.visits(db).create_index("visit", unique=True)
    except PyMongoError as e:
        app.logger.warning("Sign-in indexes not created: %s", type(e).__name__)

    def member_id() -> Optional[ObjectId]:
        """The signed-in account's id, or None (load_user has looked it up already)."""
        oid = getattr(current_user, "user_oid", None)
        return ObjectId(oid) if oid else None

    def callback_url(p: Provider) -> str:
        return public_base() + url_for("social_callback", name=p.name)

    @app.get(ROUTE)
    def social_start(name: str):
        """Off to pick an account. ?next= as on the sign-in page; ?app= when the phone app
        opened it."""
        p = named[name]
        if not p.enabled():
            abort(404)
        visit = (request.args.get("app") or "").strip()
        if visit and not p.visits(db).find_one(
            {"visit": visit, "code_hash": None, "created_at": _fresh()}
        ):
            return redirect(app_link(p, error="slow"))
        nxt = (request.args.get("next") or "").strip()
        trip = {"state": secrets.token_urlsafe(24), "nonce": secrets.token_urlsafe(24)}
        trip.update(at=int(time.time()), app=visit, next=nxt if safe_path(nxt) else "")
        session[p.name] = trip
        return redirect(p.address(callback_url(p), trip["state"], trip["nonce"]))

    @app.post(f"{ROUTE}/callback")
    @csrf.exempt
    def social_posted(name: str):
        """Apple answers with a form that its own page sends here. A browser leaves our cookies
        out of that, so nothing is decided (or remembered) yet: this page brings the answer to
        social_callback, as a visit from our own site."""
        # So the answer sets no cookies either: they'd replace the real ones (the guest's id,
        # and the session that knows this trip).
        g.no_cookies = True
        given = {k: request.form[k] for k in ("state", "code", "error") if request.form.get(k)}
        page = render_template(
            "social_back.html", go=url_for("social_callback", name=name, **given)
        )
        resp = app.make_response(page)
        resp.headers["Cache-Control"] = "no-store"
        resp.headers["Referrer-Policy"] = "no-referrer"
        return resp

    @app.get(f"{ROUTE}/callback")
    def social_callback(name: str):
        p = named[name]
        trip = session.pop(p.name, None) or {}
        mine = hmac.compare_digest(str(trip.get("state") or ""), request.args.get("state") or "-")
        visit = trip.get("app") if mine else ""
        here = member_id() if not visit else None
        back = url_for(
            "account_profile" if here else "account_login", next=trip.get("next") or None
        )

        def stop(problem: str, code: str, kind: str = "danger"):
            if visit:
                return redirect(app_link(p, error=code))
            if problem:
                flash(problem, kind)
            return redirect(back)

        if not mine or time.time() - trip.get("at", 0) > MINUTES * 60:
            return stop(p.slow, "slow")
        if request.args.get("error"):  # they pressed Cancel
            return stop("", "cancelled")
        try:
            who = p.who_is(request.args.get("code") or "", callback_url(p), trip["nonce"])
        except SignInError as e:
            app.logger.warning("%s sign-in stopped: %s", p.label, e)
            return stop(p.failed, "failed")

        if visit:  # the app decides what to do with it, with its secret (POST /auth/…/finish)
            code = _arrived(db, p, visit, who)
            return redirect(app_link(p, code=code) if code else app_link(p, error="slow"))

        what, user = settle(db, p, who, here)
        if what == "connected":
            flash(f"{p.label} is connected. Next time, one tap signs you in.", "success")
            return redirect(back)
        problem = {"taken": p.taken, "inactive": INACTIVE, "no_email": p.no_email}.get(what)
        if problem:
            return stop(problem, what)
        if what == "password":
            waits = secrets.token_urlsafe(24)
            p.visits(db).insert_one({"visit": waits, "who": who, "created_at": _now()})
            session[f"{p.name}_link"] = {
                "id": waits,
                "email": who["email"],
                "at": int(time.time()),
            }
            return redirect(back)  # the sign-in page says so and has the email filled in
        if what == "new":
            user = create_member(p, who)
        sign_in(user)
        nxt = trip.get("next") or None
        if what == "new":
            flash("Account created.", "success")
            return redirect(url_for("onboarding_start", next=nxt))
        flash("Signed in.", "success")
        return redirect(nxt or url_for("home"))

    @app.post(f"{ROUTE}/disconnect")
    def social_disconnect(name: str):
        here = member_id()
        if here is None:
            abort(404)
        if disconnect(db, named[name], here, providers):
            flash(f"{named[name].label} is disconnected.", "success")
        return redirect(url_for("account_profile") + "#sign-in")

    return finish_links
