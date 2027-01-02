"""A second lock on Admin: after the password, a code from an authenticator app.

Whoever has the admin's password (or his inbox) still can't open Admin, publish a workout or
take one back. A browser or a phone that gave the code once is trusted for DAYS. Signing in to
train asks for nothing extra.

There's one lock for the whole site, kept in `admin_lock`, so the backup login at /login can't
get around it. The secret is stored encrypted with SECRET_KEY, recovery codes only as hashes.
Lost the phone and the codes: put any word in ADMIN_LOCK_RESET (Render), and Admin lets its
owner set up a new one, once per word. ADMIN_LOCK=off turns all of it off.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct
import time
from typing import Callable, Optional

import segno
from cryptography.fernet import Fernet, InvalidToken
from flask import flash, make_response, redirect, render_template, request, url_for
from flask_login import current_user
from itsdangerous import BadSignature, URLSafeTimedSerializer
from pymongo import ReturnDocument

DAYS = 30
COOKIE = "nfg_lock"
STEP = 30  # seconds a code is new; the one before and the one after count too
HOW_MANY = 8
LETTERS = "abcdefghjkmnpqrstuvwxyz23456789"  # no i, l, o, 0, 1: they get copied by hand
ONE = {"_id": "admin"}
THROTTLE = "second-lock"  # one count for everybody: a robot can change its address
TOO_MANY = "Too many wrong codes. Try again in about 15 minutes."
WRONG = "That code isn't right, or it's an old one. Wait for the next one and try again."


def code_at(secret: str, step: int) -> str:
    """The six digits an authenticator app shows (RFC 6238, the way all of them do it)."""
    key = base64.b32decode(secret + "=" * (-len(secret) % 8))
    digest = hmac.new(key, struct.pack(">Q", step), hashlib.sha1).digest()
    at = digest[-1] & 15
    number = struct.unpack(">I", digest[at : at + 4])[0] & 0x7FFFFFFF
    return f"{number % 1_000_000:06d}"


def plain(code) -> str:
    """Typed with spaces, dashes or capitals: the same code."""
    return "".join(ch for ch in str(code or "").lower() if ch.isalnum())


class SecondLock:
    def __init__(self, db, secret_key: str, on: bool, reset: str = "", clock=time.time):
        self.rows, self.on, self.reset, self.clock = db.admin_lock, on, reset.strip(), clock
        self._hash_key = hashlib.sha256(f"{secret_key}|second-lock".encode()).digest()
        self._box = Fernet(base64.urlsafe_b64encode(self._hash_key))
        self._ticket = URLSafeTimedSerializer(secret_key, salt="second-lock")

    # ---- what's stored
    def doc(self) -> dict:
        return self.rows.find_one(ONE) or {}

    def open_secret(self, sealed) -> str:
        try:
            return self._box.decrypt(str(sealed or "").encode()).decode()
        except InvalidToken:  # SECRET_KEY changed: as good as none
            return ""

    def version(self) -> str:
        """Changes with every new setup. "": not set up (or asked to start over)."""
        doc = self.doc()
        if not doc.get("secret") or (self.reset and doc.get("reset") != self.reset):
            return ""
        return doc["version"] if self.open_secret(doc["secret"]) else ""

    def hashed(self, code: str) -> str:
        return hmac.new(self._hash_key, code.encode(), hashlib.sha256).hexdigest()

    # ---- setting it up
    def pending(self) -> str:
        """The secret on the setup page. Stays the same while the page is open."""
        doc = self.doc()
        found = self.open_secret(doc.get("pending"))
        if found and self.clock() - doc.get("pending_at", 0) < 1800:
            return found
        secret = base64.b32encode(secrets.token_bytes(20)).decode()
        sealed = self._box.encrypt(secret.encode()).decode()
        new = {"pending": sealed, "pending_at": self.clock()}
        self.rows.update_one(ONE, {"$set": new}, upsert=True)
        return secret

    def set_up(self, code: str) -> Optional[list]:
        """The recovery codes, to show once. None: that wasn't the code."""
        doc = self.doc()
        secret = self.open_secret(doc.get("pending"))
        step = self.matching(secret, code) if secret else 0
        if not step:
            return None
        codes = ["".join(secrets.choice(LETTERS) for _ in range(10)) for _ in range(HOW_MANY)]
        new = {
            "secret": doc["pending"],
            "last_step": step,
            "version": secrets.token_hex(8),
            "codes": [self.hashed(c) for c in codes],
            "set_at": self.clock(),
            "reset": self.reset,
        }
        self.rows.update_one(ONE, {"$set": new, "$unset": {"pending": "", "pending_at": ""}})
        return [f"{c[:5]}-{c[5:]}" for c in codes]

    # ---- a code
    def matching(self, secret: str, code: str) -> int:
        now = int(self.clock() // STEP)
        code = plain(code)
        for step in (now, now - 1, now + 1):
            if hmac.compare_digest(code_at(secret, step).encode(), code.encode()):
                return step
        return 0

    def check(self, code: str) -> str:
        """ "app", "recovery" or "". Every code works once."""
        doc = self.doc()
        step = self.matching(self.open_secret(doc.get("secret")), code)
        if step:
            newer = dict(ONE, last_step={"$lt": step})
            took = self.rows.find_one_and_update(newer, {"$set": {"last_step": step}})
            return "app" if took else ""
        kept = self.hashed(plain(code))
        took = self.rows.find_one_and_update(
            dict(ONE, codes=kept),
            {"$pull": {"codes": kept}},
            return_document=ReturnDocument.BEFORE,
        )
        return "recovery" if took else ""

    # ---- a browser that gave it
    def ticket(self, who: str) -> str:
        return self._ticket.dumps([who, self.version()])

    def trusts(self, ticket: str, who: str, version: str) -> bool:
        try:
            return self._ticket.loads(ticket, max_age=DAYS * 86400) == [who, version]
        except BadSignature:
            return False

    # ---- a phone that gave it (its row in api_tokens)
    def stamp(self) -> dict:
        return {"version": self.version(), "at": self.clock()}

    def trusts_phone(self, token: dict, version: str) -> bool:
        stamp = (token or {}).get("lock") or {}
        return stamp.get("version") == version and self.clock() - stamp["at"] < DAYS * 86400


def register(
    app,
    db,
    *,
    secret_key: str,
    on: bool,
    reset: str,
    secure: bool,
    tell: Callable[[str, str], bool],  # an email to the admin, in the background
    allowed: Callable[[str], bool],
    failed: Callable[[str], None],
    clear: Callable[[str], None],
    next_url: Callable[[str], str],
    app_name: str,
) -> SecondLock:
    lock = SecondLock(db, secret_key, on, reset)

    def guard(back: str = ""):
        """None when this browser may go on, else where to send it. `back`: where to after
        the code; without it, the page that was asked for."""
        if not lock.on or (request.endpoint or "").startswith("second_lock"):
            return None
        version = lock.version()
        if version and lock.trusts(request.cookies.get(COOKIE, ""), current_user.get_id(), version):
            return None
        if not back and request.method == "GET":
            back = request.full_path.rstrip("?")
        page = "second_lock_enter" if version else "second_lock_setup"
        return redirect(url_for(page, next=back or url_for("admin_index")))

    def let_in(response):
        response.set_cookie(
            COOKIE,
            lock.ticket(current_user.get_id()),
            max_age=DAYS * 86400,
            httponly=True,
            secure=secure,
            samesite="Lax",
        )
        return response

    def enter():
        if not lock.version():
            return redirect(url_for("second_lock_setup", next=request.args.get("next")))
        status = 200
        if request.method == "POST":
            if not allowed(THROTTLE):
                flash(TOO_MANY, "danger")
                status = 429
            else:
                how = lock.check(request.form.get("code"))
                if how:
                    clear(THROTTLE)
                    if how == "recovery":
                        left = len(lock.doc().get("codes") or [])
                        tell("A recovery code opened Admin", USED.format(left=left))
                        flash(f"You're in. {left} recovery codes left.", "info")
                    return let_in(redirect(next_url("admin_index")))
                failed(THROTTLE)
                flash(WRONG, "danger")
        page = make_response(render_template("admin_lock.html", days=DAYS), status)
        page.headers["Cache-Control"] = "no-store"
        return page

    def setup():
        version = lock.version()
        mine = request.cookies.get(COOKIE, "")
        if version and not lock.trusts(mine, current_user.get_id(), version):
            return redirect(url_for("second_lock_enter", next=url_for("second_lock_setup")))
        codes, status = None, 200
        if request.method == "POST":
            codes = lock.set_up(request.form.get("code"))
            if codes:
                tell("Admin has a second lock now", SET_UP)
            else:
                flash(WRONG, "danger")
                status = 400
        secret = "" if codes else lock.pending()
        where = f"otpauth://totp/{app_name}:Admin?secret={secret}&issuer={app_name}"
        drawn = (
            segno.make(where, error="m").svg_inline(border=3, light="#fff", omitsize=True)
            if secret
            else ""
        )
        page = make_response(
            render_template(
                "admin_lock_setup.html",
                codes=codes,
                drawn=drawn,
                link=where,
                secret=" ".join(secret[i : i + 4] for i in range(0, len(secret), 4)),
                again=bool(version),
                go_on=next_url("admin_index"),
            ),
            status,
        )
        page.headers["Cache-Control"] = "no-store"
        return let_in(page) if codes else page

    def forget(response):
        """Signing out takes the trust with it."""
        response.delete_cookie(COOKIE, secure=secure, samesite="Lax")
        return response

    app.add_url_rule("/admin/lock", "second_lock_enter", enter, methods=["GET", "POST"])
    app.add_url_rule("/admin/lock/setup", "second_lock_setup", setup, methods=["GET", "POST"])

    @app.context_processor
    def _words():
        return {"second_lock_on": lock.on}

    lock.guard, lock.forget = guard, forget
    return lock


def phone_says(lock: Optional[SecondLock], token: dict) -> Optional[tuple]:
    """For the app: None when this phone may go on, else (code, words)."""
    if not lock or not lock.on:
        return None
    version = lock.version()
    if not version:
        return "lock_setup", "Open Admin on the website once and set up your second lock first."
    if not lock.trusts_phone(token, version):
        return "lock_code", "Type the code from your authenticator app."
    return None


SET_UP = """Admin asks for a code from an authenticator app from now on, on every new device.

If that wasn't you: change your password right away. Then put any word in ADMIN_LOCK_RESET in
Render and set the lock up again."""

USED = """Somebody opened Admin with a recovery code instead of the authenticator app.
{left} of them are left.

If that wasn't you: change your password right away, then set the lock up again in Admin."""
