"""JSON API for the mobile app: /api/v1 (part 1: sign-in, profile, exercises, programs).

Who's calling is decided by a bearer token and nothing else:
    Authorization: Bearer <token>
Browser cookies are never read here, and replies never set any, so another website can't
make a signed-in browser act through the API (that's also why the API is CSRF-exempt).

Tokens (`api_tokens`): only the SHA-256 of a token is stored. Two kinds:
- member: from POST /auth/login. Carries the account's `auth_gen`, so a password reset or
  change signs the app out too; deleting the account deletes its tokens.
- guest: from POST /auth/guest, so people can try the app before making an account. It owns
  a fresh viewer id (same shape as the website's `nfg_vid`), and signing in moves what the
  guest did to the account, like on the website.
Tokens last TOKEN_DAYS from their last use (sliding, refreshed at most once a day); expired
ones are removed by a TTL index.

Every route except the version and the two sign-in routes needs a token (401 otherwise).
Errors are {"error": {"code": ..., "message": ...}}. Replies are never cached (no-store).

Routes (all under /api/v1):
    GET  ""                   version: {api, name, min_app_version (APP_MIN_VERSION env)}
    POST /auth/guest          a guest token (20 an hour per network address)
    POST /auth/login          {identity, password} (JSON or form) -> member token; a guest
                              token in the header moves the guest's data to the account
    POST /auth/logout         revokes the token used
    GET  /me                  {kind: guest} or the member's name, email, training profile
    GET  /exercises           the website's browse filters (q, group (repeatable), eq,
                              level, env, sort=popular|name|recent, page, per_page)
    GET  /exercises/<slug>    detail: summary, setup, steps, breathing, cues, mistakes,
                              safety, muscles, equipment, videos, images (absolute URLs;
                              placeholders are SVG)
    GET  /programs            published programs, with the caller's progress if started
"""

from __future__ import annotations

import datetime as dt
import hashlib
import os
import secrets
import uuid
from functools import wraps
from typing import Callable, Dict, List, Optional

import taxonomy as tx
from flask import Blueprint, g, jsonify, request
from flask_login import AnonymousUserMixin, current_user

API_VERSION = 1
TOKEN_DAYS = 90
TOKEN_REFRESH = dt.timedelta(days=1)
GUEST_TOKENS_PER_HOUR = 20  # per network address
DEVICE_MAX = 60


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def bearer() -> str:
    raw = request.headers.get("Authorization") or ""
    scheme, _, value = raw.partition(" ")
    return value.strip() if scheme.lower() == "bearer" and value.strip() else ""


def err(status: int, code: str, message: str):
    return jsonify({"error": {"code": code, "message": message}}), status


def payload() -> Dict[str, str]:
    """The request body as JSON, or a form (both work)."""
    data = request.get_json(silent=True)
    if isinstance(data, dict):
        return {k: v if isinstance(v, str) else str(v) for k, v in data.items() if v is not None}
    return {k: v for k, v in request.form.items()}


def register(
    app,
    *,
    db,
    csrf,
    app_name: str,
    find_member: Callable[[str], Optional[dict]],
    password_ok: Callable[[dict, str], bool],
    user_for: Callable[[dict], object],
    migrate_guest: Callable[[str, str], None],
    throttle_key: Callable[[], str],
    throttle_allowed: Callable[[str], bool],
    throttle_fail: Callable[[str], None],
    throttle_clear: Callable[[str], None],
    client_ip: Callable[[], str],
    secret: str,
    exercise_page: Callable[[], dict],
    exercise_by_slug: Callable[[str], Optional[dict]],
    video_links: Callable[[dict], List[dict]],
    program_cards: Callable[[], List[dict]],
    visitor_text: Callable[[str], str],
    public_base: Callable[[], str],
) -> None:
    try:
        db.api_tokens.create_index("token_hash", unique=True)
        db.api_tokens.create_index("user_id")
        db.api_tokens.create_index("expires_at", expireAfterSeconds=0)
        db.api_tokens.create_index([("ip_key", 1), ("created_at", -1)])
    except Exception as e:  # an index is never worth a failed start
        app.logger.warning("api_tokens indexes not created: %s", type(e).__name__)

    bp = Blueprint("api", __name__, url_prefix="/api/v1")
    csrf.exempt(bp)

    def now() -> dt.datetime:
        return dt.datetime.utcnow()

    def ip_key() -> str:
        return hashlib.sha256(f"{secret}|api|{client_ip()}".encode("utf-8")).hexdigest()[:24]

    def device_label() -> str:
        label = (request.headers.get("X-Device") or "").strip()
        return label[:DEVICE_MAX]

    def issue(kind: str, owner: str, user: Optional[dict] = None) -> dict:
        token = secrets.token_urlsafe(32)
        at = now()
        doc = {
            "token_hash": token_hash(token),
            "kind": kind,
            "owner": owner,
            "user_id": user["_id"] if user else None,
            "auth_gen": int((user or {}).get("auth_gen") or 0),
            "device": device_label(),
            "ip_key": ip_key(),
            "created_at": at,
            "last_used_at": at,
            "expires_at": at + dt.timedelta(days=TOKEN_DAYS),
        }
        db.api_tokens.insert_one(doc)
        return {"token": token, "kind": kind, "expires_at": doc["expires_at"].isoformat() + "Z"}

    # ---- who's calling ---------------------------------------------------------
    @bp.before_request
    def _identify():
        """Token only: drop whatever the cookie hooks set up for this request."""
        g.api = True
        g.pop("_set_viewer_id", None)  # never hand the app a website cookie
        g.viewer_id = ""
        g._login_user = AnonymousUserMixin()  # Flask-Login reads this, never the session
        g.api_token = None
        raw = bearer()
        if not raw:
            return None
        doc = db.api_tokens.find_one({"token_hash": token_hash(raw)})
        if not doc or doc.get("expires_at", now()) <= now():
            return None
        if doc.get("kind") == "member":
            user = db.users.find_one({"_id": doc.get("user_id"), "active": {"$ne": False}})
            if not user or int(user.get("auth_gen") or 0) != int(doc.get("auth_gen") or 0):
                db.api_tokens.delete_one({"_id": doc["_id"]})  # password changed / account gone
                return None
            g._login_user = user_for(user)
        else:
            g.viewer_id = doc.get("owner") or ""
        g.api_token = doc
        if now() - (doc.get("last_used_at") or now()) > TOKEN_REFRESH:
            db.api_tokens.update_one(
                {"_id": doc["_id"]},
                {
                    "$set": {
                        "last_used_at": now(),
                        "expires_at": now() + dt.timedelta(days=TOKEN_DAYS),
                    }
                },
            )
        return None

    @bp.after_request
    def _no_store(resp):
        resp.headers["Cache-Control"] = "no-store"
        return resp

    def need_token(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not g.get("api_token"):
                return err(401, "unauthorized", "Sign in, or start as a guest, first.")
            return view(*args, **kwargs)

        return wrapped

    def me_json() -> dict:
        tok = g.get("api_token") or {}
        if tok.get("kind") != "member":
            return {"kind": "guest"}
        user = db.users.find_one({"_id": tok.get("user_id")}) or {}
        created = user.get("created_at")
        return {
            "kind": "member",
            "username": user.get("username") or "",
            "email": user.get("email") or "",
            "is_admin": bool(getattr(current_user, "is_admin", False)),
            "member_since": created.date().isoformat() if created else None,
            "training_profile": {
                k: (user.get("training_profile") or {}).get(k) for k in ("level", "env", "goal")
            },
        }

    # ---- version and sign-in ------------------------------------------------------
    @bp.get("")
    def version():
        return jsonify(
            {
                "api": API_VERSION,
                "name": app_name,
                "min_app_version": (os.getenv("APP_MIN_VERSION") or "0.1.0").strip(),
            }
        )

    @bp.post("/auth/guest")
    def auth_guest():
        if g.get("api_token"):
            return jsonify(dict(token=None, kind=g.api_token["kind"], me=me_json()))
        since = now() - dt.timedelta(hours=1)
        if (
            db.api_tokens.count_documents({"ip_key": ip_key(), "created_at": {"$gte": since}})
            >= GUEST_TOKENS_PER_HOUR
        ):
            return err(429, "too_many", "Too many new sessions from here. Try again in an hour.")
        issued = issue("guest", uuid.uuid4().hex)
        g.api_token = {"kind": "guest"}
        return jsonify(dict(issued, me={"kind": "guest"})), 201

    @bp.post("/auth/login")
    def auth_login():
        key = throttle_key()
        if not throttle_allowed(key):
            return err(429, "too_many", "Too many tries. Wait a few minutes and try again.")
        data = payload()
        identity = (data.get("identity") or "").strip().lower()
        password = data.get("password") or ""
        if not identity or not password:
            return err(400, "missing", "Enter your email or username and your password.")
        user = find_member(identity)
        if not user or not password_ok(user, password):
            throttle_fail(key)
            return err(401, "invalid_login", "That email/username and password don't match.")
        if user.get("active") is False:
            return err(403, "inactive", "This account is inactive.")
        throttle_clear(key)
        member_key = f"user:{user['_id']}"
        guest = g.get("api_token")
        if guest and guest.get("kind") == "guest" and guest.get("owner"):
            migrate_guest(guest["owner"], member_key)  # what they did as a guest comes along
            db.api_tokens.delete_one({"_id": guest["_id"]})
        db.users.update_one({"_id": user["_id"]}, {"$set": {"last_login_at": now()}})
        issued = issue("member", member_key, user)
        g._login_user = user_for(user)
        g.api_token = {"kind": "member", "user_id": user["_id"]}
        return jsonify(dict(issued, me=me_json())), 201

    @bp.post("/auth/logout")
    @need_token
    def auth_logout():
        db.api_tokens.delete_one({"_id": g.api_token["_id"]})
        return jsonify({"ok": True})

    @bp.get("/me")
    @need_token
    def me():
        return jsonify(me_json())

    # ---- exercises ----------------------------------------------------------------
    def absolute(url: str) -> str:
        if not url:
            return ""
        return url if url.startswith(("http://", "https://")) else public_base() + url

    def group_json(key: Optional[str]) -> Optional[dict]:
        group = tx.MUSCLE_GROUPS.get(key or "")
        return {"key": key, "label": group["label"], "color": group["color"]} if group else None

    def muscle_json(key: str) -> dict:
        groups = tx.groups_for_muscles([key])
        color = tx.MUSCLE_GROUPS[groups[0]]["color"] if groups else None
        return {"key": key, "label": tx.MUSCLES[key]["label"], "color": color}

    def exercise_summary(doc: dict) -> dict:
        images = doc.get("images") or []
        return {
            "slug": doc.get("slug"),
            "name": doc.get("name"),
            "level": doc.get("level") or "",
            "group": group_json((doc.get("primary_groups") or [None])[0]),
            "equipment": doc.get("equipment_label") or doc.get("equipment") or "",
            "setting": doc.get("setting") or "",
            "mechanics": doc.get("mechanics") or "",
            "image": (
                absolute(images[0]) if images else absolute("/static/img/exercise-placeholder.svg")
            ),
            "draft": (doc.get("publish_status") or "published") != "published",
        }

    def exercise_detail(doc: dict) -> dict:
        muscles = doc.get("muscles") or {}
        instructions = doc.get("instructions") or {}
        out = exercise_summary(doc)
        out.update(
            {
                "summary": visitor_text(doc.get("info") or ""),
                "movement": doc.get("movement") or "",
                "muscles": {
                    role: [muscle_json(k) for k in muscles.get(role) or [] if k in tx.MUSCLES]
                    for role in ("primary", "secondary")
                },
                "equipment_required": [
                    {"key": k, "label": tx.EQUIPMENT[k]["label"] if k in tx.EQUIPMENT else k}
                    for k in doc.get("equipment_required") or []
                ],
                "setup": list(instructions.get("setup") or []),
                "steps": list(instructions.get("steps") or []),
                "breathing": instructions.get("breathing") or "",
                "cues": list(doc.get("tips") or []),
                "mistakes": list(doc.get("mistakes") or []),
                "safety": list(doc.get("safety") or []),
                "videos": video_links(doc),
                "images": [absolute(u) for u in doc.get("images") or []],
                "easier": list(doc.get("regressions") or []),
            }
        )
        return out

    @bp.get("/exercises")
    @need_token
    def exercises():
        page = exercise_page()
        return jsonify(
            {
                "items": [exercise_summary(d) for d in page["items"]],
                "total": page["total"],
                "page": page["page"],
                "pages": page["pages"],
                "sort": page["sort"],
            }
        )

    @bp.get("/exercises/<slug>")
    @need_token
    def exercise(slug):
        doc = exercise_by_slug(slug)
        if not doc:
            return err(404, "not_found", "No exercise by that name.")
        return jsonify(exercise_detail(doc))

    # ---- programs -----------------------------------------------------------------
    def days_list(value) -> List[int]:
        """Days a week, always a list (one number per level, or one for the plan)."""
        values = value if isinstance(value, (list, tuple)) else [value]
        return [int(v) for v in values if isinstance(v, (int, float)) or str(v).isdigit()]

    @bp.get("/programs")
    @need_token
    def programs():
        items = []
        for card in program_cards():
            weeks = (card.get("duration_label") or "").split(" ")[0]
            items.append(
                {
                    "slug": card.get("slug"),
                    "title": card.get("title") or "Program",
                    "goal": card.get("goal") or "",
                    "summary": visitor_text(card.get("summary") or ""),
                    "accent": card.get("accent") or "",
                    "weeks": int(weeks) if weeks.isdigit() else None,
                    "days_per_week": days_list(card.get("days_per_week")),
                    "session_minutes": card.get("session_minutes"),
                    "progress": (
                        {
                            "status": card.get("status") or "",
                            "percent": card.get("percent") or 0,
                            "finished": bool(card.get("finished")),
                        }
                        if card.get("started")
                        else None
                    ),
                }
            )
        return jsonify({"items": items})

    @bp.errorhandler(404)
    def _not_found(_e):
        return err(404, "not_found", "Not found.")

    @bp.errorhandler(405)
    def _not_allowed(_e):
        return err(405, "method_not_allowed", "That method isn't allowed here.")

    app.register_blueprint(bp)
