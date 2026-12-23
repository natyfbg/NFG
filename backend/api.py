"""JSON API for the mobile app: /api/v1 (sign-in and sign-up, profile, sessions, exercises,
programs, workouts, today's macros).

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
    GET  ""                   version: {api, name, min_app_version (APP_MIN_VERSION env),
                              links: privacy, terms, delete_account, feedback, support}
    POST /auth/guest          a guest token (20 an hour per network address)
    POST /auth/login          {identity, password} (JSON or form) -> member token; a guest
                              token in the header moves the guest's data to the account
    POST /auth/logout         revokes the token used
    GET  /me                  {kind: guest} or the member's name, email, training profile
    POST /me/profile          {level, env, goal}: any of them, saved on the account (a guest's
                              stay on the phone: nothing is kept, the reply is the same)
    GET  /me/export           everything kept for the caller, as JSON (the website's download)
    POST /me/delete           a member: {password} -> the account and everything with it
                              (403 wrong_password, 429 too_many: the website's throttle);
                              a guest: everything kept for the guest, and its token
    GET  /library             what the filters offer: muscle groups with their exercise count,
                              equipment, levels, settings (?env=)
    GET  /exercises           the website's browse filters (q, group (repeatable), eq,
                              level, env, sort=popular|name|recent, page, per_page)
    GET  /exercises/<slug>    detail: summary, setup, steps, breathing, cues, mistakes,
                              safety, muscles, equipment, videos, images (absolute URLs;
                              placeholders are SVG)
    GET  /programs            published programs, with the caller's progress if started
    POST /auth/register       {username, email, password} -> member token (5 an hour per
                              network address); a guest token in the header brings the
                              guest's data along, like sign-in

Sessions (Push, Pull, Lower, Arms, Core, Stretching; level and env in the query or the
body, else the account's, else beginner / gym)
    GET  /sessions            one card per split: exercises and minutes, and its focuses
    GET  /sessions/<key>      one session as this caller has it (their swaps, ?add=calves):
                              warm-up, main and secondary exercises with sets, reps, rest,
                              note and what each can be swapped for (`options`), minutes
    POST /sessions/<key>/swap {slot, pick} saves a swap (pick = one of the options' slugs;
                              the original undoes it), {reset: true} undoes them all ->
                              the session again
    `train_key` is the source key a workout started from it gets: the same key on the
    workout in progress means "Resume".

Workouts (the caller's: a guest's or a member's; same rules as the website's logger, from
training_routes). Weights go in and out in `units` (lb / kg, or imperial / metric; sent
with any request, else the macros profile's, else lb); `weight_kg` is always there too.
    GET  /workout             {"workout": the one in progress, or null}: items with their
                              set rows, each row's `suggested` numbers (what a blank tick
                              logs: last time's, else the middle of the range), last time
    POST /workout/start       the website's Start fields: from=session (p, add[]) | mix (g[])
                              | program (hub, week, day) | exercise (slug) | saved (id) |
                              empty, with level, env; 201 started, 200 the same one already
                              in progress, 409 workout_in_progress (with it) unless replace
    POST /workout/sets        {wid, key, row, action=log|undo, weight, reps, seconds,
                              minutes, done_at}: blank numbers log the suggested ones;
                              `done_at` (ISO, UTC) is when it was done, for sets sent later
                              from the phone; a `wid` that isn't the workout in progress
                              (it ended) is 409 workout_ended, so an offline queue never
                              lands in a newer workout
    POST /workout/rows        {wid, key, action=add|remove}
    POST /workout/finish      {wid} -> {"workout": the finished one, with personal bests},
                              or {"discarded": true} when nothing was logged
    POST /workout/discard     {wid}
    GET  /workouts/history    finished workouts, newest first (?before=<cursor>, limit)
    GET  /workouts/history/<id>     one, set by set;  DELETE removes it
    GET  /exercises/<slug>/history  the caller's history with it: last time, best set,
                                    estimated 1RM, chart values (null if never done)

Macros (the day is the phone's: send `date` as YYYY-MM-DD, within a day of UTC)
    GET  /macros/today        targets (null until the calculator is filled in), totals,
                              remaining, entries
    POST /macros/log          {date, name, kcal, protein, carbs, fat} or {date, recipe,
                              servings} -> 201 the entry
    DELETE /macros/log/<id>
"""

from __future__ import annotations

import datetime as dt
import hashlib
import os
import secrets
import uuid
from functools import wraps
from typing import Callable, Dict, List, Optional

import macros as mx
import nutrition
import onboarding
import session_builder as sb
import session_content
import taxonomy as tx
import training as tr
import training_routes as trr
from bson import ObjectId
from bson.errors import InvalidId
from flask import Blueprint, g, jsonify, request
from flask_login import AnonymousUserMixin, current_user
from werkzeug.datastructures import MultiDict

API_VERSION = 1
TOKEN_DAYS = 90
TOKEN_REFRESH = dt.timedelta(days=1)
GUEST_TOKENS_PER_HOUR = 20  # per network address
SIGNUPS_PER_HOUR = 5  # per network address
HISTORY_MAX = 50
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


def form_data() -> MultiDict:
    """The body as the website's form shape (lists stay lists: `g`, `add`), JSON or form."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return MultiDict(request.form)
    out = MultiDict()
    for k, v in data.items():
        if v is None:
            continue
        for x in v if isinstance(v, (list, tuple)) else [v]:
            if isinstance(x, bool):
                out.add(k, "1" if x else "")
            elif isinstance(x, (str, int, float)):
                out.add(k, str(x))
    return out


def iso(value: Optional[dt.datetime]) -> Optional[str]:
    return value.strftime("%Y-%m-%dT%H:%M:%SZ") if value else None


def parse_time(raw: Optional[str]) -> Optional[dt.datetime]:
    """An ISO time from the phone -> naive UTC (None if it isn't one)."""
    text = (raw or "").strip()
    if not text:
        return None
    try:
        value = dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if value.tzinfo:
        value = value.astimezone(dt.timezone.utc).replace(tzinfo=None)
    return value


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
    owner_key: Callable[[], str] = lambda: "",
    build_source: Callable = lambda form: None,
    complete_program_day: Callable[[str, dict], None] = lambda owner, source: None,
    exercise_lookup: Callable[[List[str]], Dict[str, dict]] = lambda slugs: {},
    create_member: Callable[[str, str, str], tuple] = lambda u, e, p: (None, "Not available."),
    delete_member: Callable[[dict], None] = lambda user: None,
    password_problem: Callable[[Optional[dict], str], str] = lambda user, pw: "Not available.",
    export_data: Callable[..., dict] = lambda owner, user=None: {},
    delete_viewer_data: Callable[[str], int] = lambda owner: 0,
    legal_links: Callable[[], dict] = lambda: {},
    session_cards: Callable[[str, str], List[dict]] = lambda env, level: [],
    session_plan: Callable[..., dict] = lambda preset, env, level, adds: {},
    session_key: Callable[..., str] = lambda preset, env, level, adds: "",
    swap_exercise: Callable[..., bool] = lambda *args: False,
    reset_swaps: Callable[..., object] = lambda preset, env, level: None,
    group_cards: Callable[[str], List[dict]] = lambda env: [],
    save_profile: Callable[[object, dict], None] = lambda user_id, fields: None,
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

    def issue(kind: str, owner: str, user: Optional[dict] = None, via: str = "") -> dict:
        token = secrets.token_urlsafe(32)
        at = now()
        doc = {
            "token_hash": token_hash(token),
            "kind": kind,
            "via": via or kind,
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
                k: (user.get("training_profile") or {}).get(k)
                for k in ("level", "env", "goal", "theme")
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
                "links": legal_links(),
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

    @bp.post("/auth/register")
    def auth_register():
        since = now() - dt.timedelta(hours=1)
        if (
            db.api_tokens.count_documents(
                {"ip_key": ip_key(), "via": "register", "created_at": {"$gte": since}}
            )
            >= SIGNUPS_PER_HOUR
        ):
            return err(429, "too_many", "Too many new accounts from here. Try again in an hour.")
        data = payload()
        user, problem = create_member(
            data.get("username") or "", data.get("email") or "", data.get("password") or ""
        )
        if not user:
            taken = "taken" in problem or "already exists" in problem
            return err(409 if taken else 400, "taken" if taken else "invalid", problem)
        member_key = f"user:{user['_id']}"
        guest = g.get("api_token")
        if guest and guest.get("kind") == "guest" and guest.get("owner"):
            migrate_guest(guest["owner"], member_key)  # what they did as a guest comes along
            db.api_tokens.delete_one({"_id": guest["_id"]})
        db.users.update_one({"_id": user["_id"]}, {"$set": {"last_login_at": now()}})
        issued = issue("member", member_key, user, via="register")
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

    @bp.post("/me/profile")
    @need_token
    def me_profile():
        data = payload()
        allowed = {"level": sb.LEVELS, "env": tx.ENVIRONMENTS, "goal": onboarding.GOALS}
        fields = {}
        for key, choices in allowed.items():
            if key in data:
                value = data[key].strip().lower()
                if value not in choices:
                    return err(400, "invalid", f"Unknown {key}.")
                fields[key] = value
        if fields and g.api_token.get("kind") == "member":
            save_profile(g.api_token["user_id"], fields)
        return jsonify(me_json())

    @bp.get("/me/export")
    @need_token
    def me_export():
        tok = g.api_token
        if tok.get("kind") == "member":
            user = db.users.find_one({"_id": tok.get("user_id")}) or {}
            return jsonify(export_data(f"user:{tok.get('user_id')}", user))
        return jsonify(export_data(tok.get("owner") or ""))

    @bp.post("/me/delete")
    @need_token
    def me_delete():
        """A member: the account and everything with it (password needed, the website's
        throttle). A guest: everything kept for this guest, and the guest token."""
        tok = g.api_token
        if tok.get("kind") == "member":
            user = db.users.find_one({"_id": tok.get("user_id")})
            problem = password_problem(user, (payload().get("password") or "").strip())
            if problem:
                if problem.startswith("Too many"):
                    return err(429, "too_many", problem)
                return err(403, "wrong_password", problem)
            delete_member(user)
            return jsonify({"deleted": True})
        if tok.get("owner"):
            delete_viewer_data(tok["owner"])
        db.api_tokens.delete_one({"_id": tok["_id"]})
        return jsonify({"deleted": True})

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
        muscles = doc.get("muscles") or {}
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
            # muscle keys, for the app's own body drawing
            "works": {k: list(muscles.get(k) or []) for k in ("primary", "secondary")},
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
                "variations": variations(doc),
            }
        )
        return out

    def variations(doc: dict) -> List[dict]:
        """Easier and harder versions that are published: [{slug, name, kind}]."""
        wanted = [(s, "easier") for s in doc.get("regressions") or []]
        wanted += [(s, "harder") for s in doc.get("progressions") or []]
        docs = exercise_lookup([s for s, _ in wanted]) if wanted else {}
        return [
            {"slug": s, "name": docs[s].get("name"), "kind": kind}
            for s, kind in wanted
            if s in docs
        ]

    @bp.get("/library")
    @need_token
    def library():
        env = request.args.get("env") or ""
        return jsonify(
            {
                "groups": group_cards(env if env in tx.ENVIRONMENTS else ""),
                "equipment": [{"key": k, "label": e["label"]} for k, e in tx.EQUIPMENT.items()],
                "levels": [{"key": k, "label": tx.LEVELS[k]["label"]} for k in sb.LEVELS],
                "settings": [{"key": k, "label": e["label"]} for k, e in tx.ENVIRONMENTS.items()],
                "goals": [{"key": k, "label": v["label"]} for k, v in onboarding.GOALS.items()],
            }
        )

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

    # ---- sessions -----------------------------------------------------------------
    def training_choice() -> tuple:
        """(level, env) asked for, else the account's, else beginner at the gym."""
        body = form_data() if request.method == "POST" else MultiDict()
        saved = {}
        if g.api_token.get("kind") == "member":
            user = db.users.find_one({"_id": g.api_token["user_id"]}, {"training_profile": 1})
            saved = (user or {}).get("training_profile") or {}

        def pick(name, choices, default):
            for value in (body.get(name), request.args.get(name), saved.get(name)):
                if value in choices:
                    return value
            return default

        return pick("level", sb.LEVELS, sb.DEFAULT_LEVEL), pick("env", tx.ENVIRONMENTS, "gym")

    def session_adds(preset: dict) -> List[str]:
        given = request.args.getlist("add")
        if request.method == "POST":
            given = form_data().getlist("add")
        return [a for a in sb.add_options_for(preset["split"]) if a in given]

    def session_item(item: dict) -> dict:
        out = exercise_summary(item)
        out.update({k: item.get(k) or "" for k in ("slot", "reps", "rest", "note", "added_by")})
        out.update(
            sets=item.get("sets") or 1,
            swapped_from=item.get("swapped_from") or "",
            options=item.get("options") or [],
        )
        return out

    def session_json(preset: dict, level: str, env: str) -> dict:
        adds = session_adds(preset)
        plan = session_plan(preset, env, level, adds)
        split = next(s for s in tx.SESSION_SPLITS if s["key"] == preset["split"])
        name, text = session_content.purpose(preset, level)
        return {
            "key": preset["key"],
            "label": preset["label"],
            "covers": preset["covers"],
            "split": {k: split[k] for k in ("key", "label", "color")},
            "focuses": [{"key": p["key"], "label": p["label"]} for p in split["presets"]],
            "level": level,
            "env": env,
            "any_setting": session_content.same_everywhere(preset["key"]),
            "purpose": {"name": name, "text": text},
            "warmup": {
                "minutes": plan["warmup_minutes"],
                "items": [
                    {
                        "slug": w.get("slug"),
                        "name": w.get("name"),
                        "reps": w.get("reps") or "",
                        "note": w.get("note") or "",
                    }
                    for w in plan["warmup"]
                ],
            },
            "main": [session_item(i) for i in plan["main"]],
            "secondary": [session_item(i) for i in plan["secondary"]],
            "minutes": plan["minutes"],
            "secondary_minutes": plan["secondary_minutes"],
            "swapped": plan["swapped"],
            "adds": [
                {"key": a, "label": sb.ADD_OPTIONS[a]["label"], "on": a in adds}
                for a in sb.add_options_for(split["key"])
            ],
            "train_key": session_key(preset, env, level, adds),
        }

    @bp.get("/sessions")
    @need_token
    def sessions():
        level, env = training_choice()
        cards = []
        for card in session_cards(env, level):
            split = next(s for s in tx.SESSION_SPLITS if s["key"] == card["key"])
            cards.append(
                {
                    "key": split["presets"][0]["key"],
                    "split": card["key"],
                    "label": card["label"],
                    "color": card["color"],
                    "covers": card["covers"],
                    "exercises": card["count"],
                    "minutes": card["minutes"],
                    "focuses": [{"key": p["key"], "label": p["label"]} for p in split["presets"]],
                }
            )
        return jsonify({"level": level, "env": env, "items": cards})

    @bp.get("/sessions/<key>")
    @need_token
    def session(key):
        preset = tx.SESSION_PRESETS.get(key)
        if not preset:
            return err(404, "not_found", "No session by that name.")
        return jsonify(session_json(preset, *training_choice()))

    @bp.post("/sessions/<key>/swap")
    @need_token
    def session_swap(key):
        preset = tx.SESSION_PRESETS.get(key)
        if not preset:
            return err(404, "not_found", "No session by that name.")
        level, env = training_choice()
        form = form_data()
        if form.get("reset"):
            reset_swaps(preset, env, level)
        elif not swap_exercise(
            preset,
            env,
            level,
            session_adds(preset),
            form.get("slot") or "",
            form.get("pick") or "",
        ):
            return err(409, "not_offered", "That swap isn't available any more.")
        return jsonify(session_json(preset, level, env))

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

    # ---- workouts -----------------------------------------------------------------
    def phone_day() -> str:
        """The phone's date (`date`, in the body or the query), within a day of UTC."""
        given = form_data().get("date") or request.args.get("date") or ""
        return nutrition.local_today(given).isoformat()

    def units() -> str:
        raw = (form_data().get("units") or request.args.get("units") or "").strip().lower()
        raw = {"lb": "imperial", "lbs": "imperial", "kg": "metric"}.get(raw, raw)
        if raw in tr.UNITS:
            return raw
        owner = owner_key()
        profile = db.macro_profiles.find_one({"viewer_id": owner}, {"units": 1}) if owner else None
        return tr.norm_units((profile or {}).get("units"))

    def row_json(row: dict, u: str) -> dict:
        return {
            "done": bool(row.get("done")),
            "weight": tr.show_weight(row.get("weight_kg"), u),
            "weight_kg": row.get("weight_kg"),
            "reps": row.get("reps"),
            "seconds": row.get("seconds"),
            "minutes": row.get("minutes"),
            "at": iso(row.get("at")),
        }

    def source_json(doc: dict) -> dict:
        source = dict(doc.get("source") or {})
        if source.get("url"):
            source["url"] = absolute(source["url"])
        return source

    def workout_json(doc: dict, u: str) -> dict:
        owner = owner_key()
        items = doc.get("items") or []
        slugs = [it.get("slug") for it in items if it.get("slug")]
        last = trr.last_rows(db, owner, slugs)
        docs = exercise_lookup(slugs)
        out_items = []
        for item in items:
            prev = last.get(item.get("slug"))
            done, total = tr.item_progress(item)
            exercise = docs.get(item.get("slug")) or {}
            images = exercise.get("images") or []
            muscles = exercise.get("muscles") or {}
            suggested = tr.placeholders(item, prev, u)
            out_items.append(
                {
                    "key": item.get("key"),
                    "slug": item.get("slug") or "",
                    "name": item.get("name") or "Exercise",
                    "group": group_json(item.get("group")),
                    "kind": item.get("kind") or "weight_reps",
                    "role": item.get("role") or "main",
                    "target": {"sets": item.get("sets_target"), "reps": item.get("reps") or ""},
                    "rest_seconds": int(item.get("rest_seconds") or 0),
                    "note": item.get("note") or "",
                    "image": absolute(images[0]) if images else None,
                    "works": {k: list(muscles.get(k) or []) for k in ("primary", "secondary")},
                    "done": done,
                    "total": total,
                    "last_time": tr.last_time_text(item, prev, u),
                    "rows": [
                        dict(
                            row_json(r, u),
                            suggested={
                                k: ph.get(k) or "" for k in ("weight", "reps", "seconds", "minutes")
                            },
                        )
                        for r, ph in zip(item.get("rows") or [], suggested)
                    ],
                }
            )
        return {
            "id": str(doc["_id"]),
            "title": doc.get("title") or "Workout",
            "status": doc.get("status") or "active",
            "source": source_json(doc),
            "started_at": iso(doc.get("started_at")),
            "local_date": doc.get("local_date") or "",
            "units": u,
            "unit": tr.unit_label(u),
            "progress": trr.sets_progress(items),
            "current": tr.current_index(items),
            "items": out_items,
        }

    def active_or_error(require_wid: bool = True):
        """The workout in progress, if it's the one the phone means (`wid`)."""
        doc = trr.get_active(db, owner_key())
        wid = (form_data().get("wid") or "").strip()
        if require_wid and not wid:
            return None, err(400, "missing", "Say which workout (wid).")
        if not doc or not trr.same_workout(doc, wid):
            return None, err(409, "workout_ended", trr.ENDED)
        return doc, None

    @bp.get("/workout")
    @need_token
    def workout_now():
        doc = trr.get_active(db, owner_key())
        return jsonify({"workout": workout_json(doc, units()) if doc else None})

    @bp.post("/workout/start")
    @need_token
    def workout_start():
        owner = owner_key()
        form = form_data()
        kind = (form.get("from") or "").strip()
        if kind == "empty":
            built = ("Workout", {"kind": "empty", "key": "", "label": "My workouts"}, [])
        elif kind == "saved":
            saved = trr.find_saved(db, form.get("id") or "", owner)
            if not saved:
                return err(404, "not_found", "No saved workout by that id.")
            slugs = [x.get("slug") for x in saved.get("items") or [] if x.get("slug")]
            wid = str(saved["_id"])
            built = (
                saved.get("title") or "Workout",
                {
                    "kind": "saved",
                    "key": f"saved:{wid}",
                    "label": "My workouts",
                    "url": f"/train/workouts/{wid}",
                    "id": wid,
                },
                tr.items_from_saved(saved, exercise_lookup(slugs)),
            )
        else:
            built = build_source(form)
        if not built or (not built[2] and kind != "empty"):
            return err(400, "nothing_to_start", "That workout has no exercises to log yet.")
        status, doc = trr.start_workout(
            db,
            owner,
            built,
            replace=bool(form.get("replace")),
            now=now(),
            local_date=phone_day(),
        )
        u = units()
        if status == "conflict":
            body = {
                "error": {
                    "code": "workout_in_progress",
                    "message": "Another workout is in progress. Send replace to start this one.",
                },
                "workout": workout_json(doc, u),
            }
            return jsonify(body), 409
        return jsonify({"workout": workout_json(doc, u)}), 201 if status == "started" else 200

    @bp.post("/workout/sets")
    @need_token
    def workout_set():
        doc, problem = active_or_error()
        if problem:
            return problem
        form = form_data()
        u = units()
        undo = (form.get("action") or "log") == "undo"
        key = form.get("key") or ""
        fields = ("weight", "reps", "seconds", "minutes")
        typed = [(form.get(f) or "").strip() for f in fields]
        if not undo and any(v and not tr.NUMBER_RE.match(v) for v in typed):
            return err(400, "invalid", "Numbers only (weight, reps, seconds, minutes).")
        if not undo:  # blank numbers log the suggested ones, like a blank tick on the website
            idx = trr.item_index(doc, key)
            row_no = form.get("row") or ""
            if idx is not None and row_no.isdigit():
                item = doc["items"][idx]
                prev = trr.last_rows(db, owner_key(), [item.get("slug")]).get(item.get("slug"))
                phs = tr.placeholders(item, prev, u)
                if int(row_no) < len(phs) and phs[int(row_no)].get("fallback"):
                    for f in fields:
                        form.setdefault("ph_" + f, phs[int(row_no)].get(f) or "")
        logged, error = trr.log_set(
            db,
            doc,
            key,
            form.get("row"),
            form,
            u,
            now(),
            undo=undo,
            done_at=parse_time(form.get("done_at")),
        )
        if error:
            code = "not_found" if error in (trr.NOT_IN_WORKOUT, trr.NO_SUCH_SET) else "invalid"
            return err(404 if code == "not_found" else 400, code, error)
        item, row = logged
        done, total = tr.item_progress(item)
        return jsonify(
            {
                "row": row_json(row, u),
                "item": {"key": item.get("key"), "done": done, "total": total},
                "progress": trr.sets_progress(doc["items"]),
                "rest_seconds": int(item.get("rest_seconds") or 0) if row.get("done") else 0,
            }
        )

    @bp.post("/workout/rows")
    @need_token
    def workout_rows():
        doc, problem = active_or_error()
        if problem:
            return problem
        form = form_data()
        action = form.get("action") or "add"
        if action not in ("add", "remove"):
            return err(400, "invalid", "action is add or remove.")
        item = trr.change_rows(db, doc, form.get("key") or "", action, now())
        if item is None:
            return err(404, "not_found", trr.NOT_IN_WORKOUT)
        return jsonify({"workout": workout_json(doc, units())})

    @bp.post("/workout/finish")
    @need_token
    def workout_finish():
        doc, problem = active_or_error()
        if problem:
            return problem
        owner = owner_key()
        if trr.finish_workout(db, owner, doc, now(), complete_program_day) is None:
            return jsonify({"discarded": True})
        return jsonify({"workout": history_detail(doc, units())})

    @bp.post("/workout/discard")
    @need_token
    def workout_discard():
        doc, problem = active_or_error()
        if problem:
            return problem
        db.training_sessions.delete_one({"_id": doc["_id"], "status": "active"})
        return jsonify({"discarded": True})

    def history_entry(doc: dict, u: str) -> dict:
        s = tr.summary(doc)
        return {
            "id": str(doc["_id"]),
            "title": doc.get("title") or "Workout",
            "date": doc.get("local_date") or "",
            "started_at": iso(doc.get("started_at")),
            "finished_at": iso(doc.get("finished_at")),
            "sets": s["sets"],
            "exercises": s["exercises"],
            "reps": s["reps"],
            "minutes": s["minutes"],
            "volume_kg": s["volume_kg"],
            "volume": tr.show_volume(s["volume_kg"], u) if s["volume_kg"] else "",
            "groups": [
                it.get("group")
                for it in doc.get("items") or []
                if tr.done_rows(it) and it.get("group")
            ],
            "bests": len(doc.get("prs") or []),
        }

    def history_detail(doc: dict, u: str) -> dict:
        prs = doc.get("prs") or []
        pr_slugs = {p.get("slug") for p in prs}
        items, skipped = [], []
        for item in doc.get("items") or []:
            rows = tr.done_rows(item)
            if not rows:
                skipped.append(item.get("name") or "Exercise")
                continue
            kind = item.get("kind") or "weight_reps"
            items.append(
                {
                    "key": item.get("key"),
                    "slug": item.get("slug") or "",
                    "name": item.get("name") or "Exercise",
                    "group": group_json(item.get("group")),
                    "kind": kind,
                    "best": item.get("slug") in pr_slugs,
                    "sets": [dict(row_json(r, u), text=tr.show_row(r, kind, u)) for r in rows],
                }
            )
        return dict(
            history_entry(doc, u),
            units=u,
            unit=tr.unit_label(u),
            source=source_json(doc),
            personal_bests=[
                {
                    "slug": p.get("slug"),
                    "name": p.get("name") or "",
                    "type": p.get("type"),
                    "text": tr.pr_text(p, u),
                }
                for p in prs
            ],
            items=items,
            skipped=skipped,
        )

    @bp.get("/workouts/history")
    @need_token
    def workouts_history():
        try:
            limit = max(1, min(HISTORY_MAX, int(request.args.get("limit") or 20)))
        except ValueError:
            limit = 20
        docs, older = trr.history_docs(
            db, owner_key(), request.args.get("before") or "", limit=limit
        )
        u = units()
        return jsonify({"items": [history_entry(d, u) for d in docs], "before": older or None})

    @bp.route("/workouts/history/<session_id>", methods=["GET", "DELETE"])
    @need_token
    def workouts_history_one(session_id):
        doc = trr.find_done(db, owner_key(), session_id)
        if not doc:
            return err(404, "not_found", "No finished workout by that id.")
        if request.method == "DELETE":
            db.training_sessions.delete_one({"_id": doc["_id"]})
            return jsonify({"deleted": True})
        return jsonify(history_detail(doc, units()))

    @bp.get("/exercises/<slug>/history")
    @need_token
    def exercise_history(slug):
        owner = owner_key()
        sessions = (
            db.training_sessions.find(
                {"viewer_id": owner, "status": "done", "items.slug": slug},
                {"items": 1, "local_date": 1, "finished_at": 1},
            )
            .sort("finished_at", -1)
            .limit(40)
            if owner
            else []
        )
        u = units()
        summary = tr.exercise_summary(tr.exercise_log(sessions, slug), u)
        if not summary:
            return jsonify({"history": None})
        keep = ("kind", "count", "last_date", "last_text", "best_text", "best_date", "e1rm")
        out = {k: summary.get(k) for k in keep}
        out.update(
            metric=summary.get("metric"),
            unit=summary.get("unit"),
            chart={"values": summary.get("values") or [], "labels": summary.get("labels") or []},
            recent=summary.get("entries") or [],
        )
        return jsonify({"history": out})

    # ---- today's macros ---------------------------------------------------------------
    def entry_json(e: dict) -> dict:
        return {
            "id": str(e["_id"]),
            "name": e.get("name") or "",
            "recipe": e.get("recipe_slug") or None,
            "servings": e.get("servings"),
            **{k: e.get(k) or 0 for k in mx.MACRO_KEYS},
        }

    @bp.get("/macros/today")
    @need_token
    def macros_today():
        key = owner_key()
        day = phone_day()
        profile = db.macro_profiles.find_one({"viewer_id": key}) if key else None
        entries = (
            list(db.food_log.find({"viewer_id": key, "date": day}).sort("created_at", 1))
            if key
            else []
        )
        totals = mx.day_totals(entries)
        targets = remaining = None
        if profile:
            t = mx.targets(profile)
            targets = {k: t[k] for k in mx.MACRO_KEYS}
            targets.update(goal=t.get("goal"), custom=bool(t.get("custom")))
            remaining = {k: max(0, round(t[k] - totals[k], 1)) for k in mx.MACRO_KEYS}
        return jsonify(
            {
                "date": day,
                "units": (profile or {}).get("units") if profile else None,
                "targets": targets,
                "totals": {k: round(totals[k], 1) for k in mx.MACRO_KEYS},
                "remaining": remaining,
                "entries": [entry_json(e) for e in entries],
            }
        )

    @bp.post("/macros/log")
    @need_token
    def macros_log():
        key = owner_key()
        entry, problem = nutrition.food_entry(form_data())
        if problem == nutrition.NO_RECIPE:
            return err(404, "not_found", "No recipe by that name.")
        if problem:
            return err(400, "invalid", problem)
        doc = dict(entry, viewer_id=key, date=phone_day(), created_at=now())
        db.food_log.insert_one(doc)
        return jsonify(dict(entry_json(doc), date=doc["date"])), 201

    @bp.delete("/macros/log/<entry_id>")
    @need_token
    def macros_log_delete(entry_id):
        try:
            oid = ObjectId(entry_id)
        except (InvalidId, TypeError):
            return err(404, "not_found", "No entry by that id.")
        res = db.food_log.delete_one({"_id": oid, "viewer_id": owner_key()})
        if not res.deleted_count:
            return err(404, "not_found", "No entry by that id.")
        return jsonify({"deleted": True})

    @bp.errorhandler(404)
    def _not_found(_e):
        return err(404, "not_found", "Not found.")

    @bp.errorhandler(405)
    def _not_allowed(_e):
        return err(405, "method_not_allowed", "That method isn't allowed here.")

    app.register_blueprint(bp)
