"""JSON API for the mobile app: /api/v1 (sign-in and sign-up, profile, sessions, exercises,
programs, workouts, recipes, macros).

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
                              links: privacy, terms, delete_account, feedback, support,
                              apple, google: show "Continue with ...",
                              app_store: the iPhone app's page, "" until it has one}
    POST /auth/guest          a guest token (20 an hour per network address)
    POST /auth/google         Continue with Google, and the same with apple (when it's true in
                              GET ""): {url, secret, nonce}. Open the url in the phone's browser;
                              it comes back to qiltsim://google?code=... or ?error=cancelled|
                              slow|failed
    POST /auth/google/finish  {secret, code} -> member token (a new account if it's new), or, with
                              a member's token, the account is connected; 409 password_needed:
                              send google_secret and google_code along with /auth/login
    POST /auth/apple/native   {secret, authorization_code} from the iPhone's own window (asked
                              with `nonce`) -> {code}, for /auth/apple/finish
    POST /me/google/disconnect   (or apple) only while there's another way to sign in
    POST /auth/login          {identity, password} (JSON or form) -> member token; a guest
                              token in the header moves the guest's data to the account
    POST /auth/logout         revokes the token used
    GET  /me                  {kind: guest} or the member's name, email, training profile
                              (?days=1: and `days_trained`)
    POST /me/profile          {level, env, goal}: any of them, saved on the account (a guest's
                              stay on the phone: nothing is kept, the reply is the same)
    GET  /me/export           everything kept for the caller, as JSON (the website's download)
    POST /feedback            {message, rating, topic, email, may_share, screen, version, system}:
                              the website's feedback form (feedback.py), 400 bad_feedback
    POST /crash               {error, where, screen, version, system, closed}: a screen broke
                              (crashes.py). No token, nothing about who; 202, 400 empty
    POST /me/delete           a member: {password} -> the account and everything with it
                              (403 wrong_password, 429 too_many: the website's throttle);
                              a guest: everything kept for the guest, and its token
    GET  /library             what the filters offer: muscle groups with their exercise count,
                              equipment, levels, settings (?env=)
    GET  /exercises           the website's browse filters (q, group (repeatable), eq,
                              level, env, sort=popular|name|recent, page, per_page)
    GET  /exercises/<slug>    detail: summary, setup, steps, breathing, cues, mistakes,
                              safety, muscles, equipment, videos, images (absolute URLs;
                              placeholders are SVG), `guide` (the website's How to do it
                              cards), `drawing` (someone doing it, the website's picture as
                              paths; one without a `fill` takes the group's colour) and
                              `moving` (the same, moving: tools/figures/move.py)
    GET  /programs            published programs, with the caller's progress if started and
                              `find` (words the search over everything finds them by);
                              ?goal (else the account's) puts the one that suits it first
    GET  /programs/<slug>     every week and day, the setup (?level&env; none: where they
                              last trained in it, else ?prefer_level&prefer_env, else the
                              account's), progress, `next` (the day to train), and how it
                              works: `phases`, `rules`
    GET  /programs/<slug>/weeks/<n>/days/<key>    one day: its exercises, `train_key`;
                              POST {level, env, done: true|false} ticks it by hand
                              (409 locked: an earlier week isn't finished)
    POST /programs/<slug>/reset   {level, env}: start over in this setup (workouts stay)
    POST /own/check           a program they're building: {title, goal, weeks, level, env, d0 …
                              d6 (a day each, own_programs.py says how), of: a saved one's slug}
                              -> the week, the sets a week and a tip; nothing is saved
    POST /own                 the same body: save it -> {"slug", "first": the day to start with},
                              then it's in /programs
    DELETE /own/<slug>        with its ticks; finished workouts stay
    GET  /recipes             all of them, with calories and macros a serving, `lean` (protein
                              per 100 kcal) and `find` (words to search); the filters
                              (`meals`, `tags`, `goals`) and the `sorts` the page offers
    GET  /recipes/<slug>      steps, tip, and the ingredients for 1 to 8 servings
    POST /auth/register       {username, email, password} -> member token (5 an hour per
                              network address); a guest token in the header brings the
                              guest's data along, like sign-in

Sessions (Push, Pull, Lower, Arms, Core, Stretching; level and env in the query or the
body, else the account's, else beginner / gym)
    GET  /sessions            one card per split: exercises and minutes, and its focuses
    GET  /picks               the Coach's Picks: {title, subtitle, items}
    GET  /coach               the coach's workouts, the newest first: one day each, with `day`,
                              `color`, `picture`, `minutes`; Home shows them as Coach's Picks
                              (and /picks, the exercises, while there are none)
    GET  /coach/<slug>        one of them with its exercises; start it with {from: "coach",
                              slug}. Admins: POST /coach/<slug>/off takes it back
    POST /admin/code          {code}, admins only: the code from the authenticator app
                              (second_lock.py). Publishing and taking back answer 403
                              lock_code until this phone gave it, lock_setup until there is one
    GET  /sessions/<key>      one session as this caller has it (their swaps, ?add=calves):
                              warm-up, main and secondary exercises with sets, reps, rest,
                              note and what each can be swapped for (`options`), minutes
    POST /sessions/<key>/swap {slot, pick} saves a swap (pick = one of the options' slugs;
                              the original undoes it), {reset: true} undoes them all ->
                              the session again
    GET  /mix                 the Muscle Mixer (?g=chest&g=triceps, up to 6): the workout it
                              builds, in `tiers` (all the picked muscles first), each
                              exercise with the picked muscles it trains (`main`, `also`);
                              `counts` is how many exercises each muscle has here, `more`
                              others that fit but aren't in it
    `train_key` is the source key a workout started from it gets: the same key on the
    workout in progress means "Resume".

Saved (what "My workouts" on the website keeps for the caller)
    GET  /saved               all of it at once, so the phone can show it with no signal:
                              `workouts` (their own, the last one changed first: items with
                              sets, reps and rest, minutes, last_done, train_key),
                              their favorites: `hearts` (workouts: a session, one of the
                              coach's or a program's day, with what a row shows and the
                              Start fields), `exercises`, `programs` and `recipes` (slugs),
                              `order` ("session:push", the newest heart first); ?level&env
                              are for the sessions, which are kept without; `recent`
                              (slugs they logged lately), `rest_options`
    POST /saved/<exercises|programs|recipes|sessions|coach|days>/<slug>
                              {on: true|false} the heart. A day is called
                              <program>~<level>~<setting>~<day>
    GET  /saved/name          {name}, two words for a workout without one
    POST /saved/workouts/<id>/publish   {note, level, place}, admins only: for everyone
                              (each workout's `publish` has what the sheet starts with)
    POST /saved/workouts      a new one -> 201 {"workout"}: {title, items: [{slug, sets, reps,
                              rest}]}, or a copy of a session, a mix, a program day (the
                              Start fields) or a finished workout (from=history, id);
                              409 full: they have 50
    POST /saved/workouts/<id> {title, items}: the list as it should be, in order, `key` for
                              the ones it had; or {add: [slug]} at the end (409 full)
                              -> {"workout"}
    DELETE /saved/workouts/<id>
    GET  /catalog             every exercise with what it takes to find it on the phone and put
                              it in a workout with no signal: sets, reps, rest for the level,
                              `envs`, `groups` (main ones first), `eq` (equipment keys),
                              `added`, `find` (more words to search); popular first.
                              `words`: what people call the muscles ("abs"). `equipment`:
                              the filter's choices. `sessions` (every session and
                              focus), `pages` and `short` (gym shorthand): for the search over
                              everything (one_search.py)

Workouts (the caller's: a guest's or a member's; same rules as the website's logger, from
training_routes). Weights go in and out in `units` (lb / kg, or imperial / metric; sent
with any request, else the macros profile's, else lb); `weight_kg` is always there too.
    GET  /workout             {"workout": the one in progress, or null}: items with their
                              set rows, each row's `suggested` numbers (what a blank tick
                              logs: last time's, else the middle of the range), last time
    POST /workout/start       the website's Start fields: from=session (p, add[]) | mix (g[])
                              | program (hub, week, day) | exercise (slug) | saved (id) |
                              empty, with level, env; 201 started, 200 the same one already
                              in progress, 409 workout_in_progress (with it) unless replace;
                              with `preview` nothing starts: the reply is the workout it
                              would be, which the phone keeps to start it with no signal
    POST /workout/sets        {wid, key, row, action=log|undo, weight, reps, seconds,
                              minutes, done_at}: blank numbers log the suggested ones;
                              `done_at` (ISO, UTC) is when it was done, for sets sent later
                              from the phone; a `wid` that isn't the workout in progress
                              (it ended) is 409 workout_ended, so an offline queue never
                              lands in a newer workout
    POST /workout/rows        {wid, key, action=add|remove}
    POST /workout/swap        {wid, key, slug, new_key}: another exercise in its place, one of
                              the item's `swaps` or any other -> {"workout"}. Logged sets stay
                              with the old one. `new_key` (letters and digits) is the phone's
                              name for the new item, so sets done offline can follow; sent
                              twice, it's swapped once
    POST /workout/items       {wid, action=add, slug, new_key}: one more exercise at the end,
                              or {wid, action=remove, key} (one with a set done stays)
                              -> {"workout"}. Sent twice, it happens once; 409 full at 30
    POST /workout/finish      {wid} -> {"workout": the finished one, with personal bests},
                              or {"discarded": true} when nothing was logged
                              `finished_at` for one finished with no signal
    POST /workout/discard     {wid}
    POST /workouts/import     a whole workout done with no signal, already finished:
                              {client_id, title, started_at, finished_at, date, units,
                              items: [{key, slug, name, reps, rest, note, role, rows:
                              [{done, weight, reps, seconds, minutes, done_at}]}]} plus the
                              Start fields it came from. Sent twice, it's kept once. With a
                              `wid` as client_id, the sets join that workout (the server
                              had closed it after hours without a word)
    GET  /workouts/history    finished workouts, newest first (?before=<cursor>, limit)
    GET  /workouts/history/<id>     one, set by set;  DELETE removes it
    GET  /progress            the days trained, sets per muscle (7 days, and a week's worth of
                              the last four), personal bests; the day is the phone's (`date`)
    GET  /exercises/<slug>/history  the caller's history with it: last time, best set,
                                    estimated 1RM, chart values (null if never done)

Macros (the day is the phone's: send `date` as YYYY-MM-DD, within a day of UTC)
    GET  /macros/today        targets (null until the calculator is filled in), totals,
                              remaining, entries, `recent` (to add again) and `check` (the
                              weekly check's offer, in words, or null)
    POST /macros/log          {date, name, kcal, protein, carbs, fat} or {date, recipe,
                              servings} -> 201 the entry. A phone that had no signal sends
                              it later: `date` up to 30 days back, and a `client_id` so
                              sending it twice adds it once (200 the first one)
    DELETE /macros/log/<id>
    GET  /foods?q=            foods by name: {"foods": plain ones, "brands": packaged ones}, each
                              with its numbers in 100 g (or ml) and household portions; see
                              foods.py. When someone asks, never while they type
    GET  /foods/barcode/<code>   {"food"} (?type= what the camera calls the code); 404
                              not_found (`name` when only its numbers are missing), 400
                              invalid; both: 503 busy, or off (no USDA key yet)
    GET  /macros/progress     ?period=week|month|year&weeks=12|26|52: `weight` (a year of
                              weigh-ins with their trend), `moved` (in words, for a month,
                              a quarter, a year), `intake` (calories a day, or a
                              week's average, against the target) and `projection` (weight by
                              week at the target, and at what they log); null without targets;
                              `check`: how the weekly check stands, one line
    POST /macros/weight       {date (up to 30 days back), weight}: one a day, the last one
                              counts; targets follow
    DELETE /macros/weight/<date>
    GET  /macros/profile      the calculator's questions, this caller's answers and targets,
                              and (`all`) the targets of every goal
    POST /macros/profile      {units, sex, age, height_ft + height_in + weight_lb (or
                              height_cm + weight_kg), activity, goal}; 400 has `fields`
    POST /macros/targets      {goal} | {kcal, protein, carbs, fat} by hand | {reset: true}
    POST /macros/check        {use: the offer's `adjust`} | {keep: true} | {forget: true} (back
                              to the plain formula) -> as /macros/profile; 409 changed
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import secrets
import uuid
from functools import lru_cache, wraps
from typing import Callable, Dict, List, Optional, Sequence

import bodyglyphs
import calorie_check
import coach
import feedback as feedback_rules
import foods
import howto
import macros as mx
import next_up
import nutrition
import onboarding
import one_search
import own_routes
import popularity
import recipes_content as rc
import second_lock
import session_builder as sb
import session_content
import social_login
import startup
import taxonomy as tx
import training as tr
import training_routes as trr
from bson import ObjectId
from bson.errors import InvalidId
from flask import Blueprint, current_app, g, jsonify, request
from flask_login import AnonymousUserMixin, current_user
from werkzeug.datastructures import MultiDict

API_VERSION = 1
APP_STORE_PAGE = ""  # the iPhone app's page, for "Get the update" (Apple's number is in it)
TOKEN_DAYS = 90
TOKEN_REFRESH = dt.timedelta(days=1)
GUEST_TOKENS_PER_HOUR = 100  # per network address: a gym's Wi-Fi is one, for everyone in it
SIGNUPS_PER_HOUR = 5  # per network address
HISTORY_MAX = 50
DEVICE_MAX = 60
RECIPE_SERVINGS_MAX = 8
KEY_RE = re.compile(r"^[A-Za-z0-9]{4,32}$")
CLIENT_ID_RE = re.compile(r"^[A-Za-z0-9-]{8,64}$")
GONE = "That exercise isn't available any more."
IMPORT_MAX_AGE = dt.timedelta(days=30)  # a workout kept on the phone longer than this


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def bearer() -> str:
    raw = request.headers.get("Authorization") or ""
    scheme, _, value = raw.partition(" ")
    return value.strip() if scheme.lower() == "bearer" and value.strip() else ""


def err(status: int, code: str, message: str, **more):
    """`more` only what isn't empty."""
    more = {k: v for k, v in more.items() if v}
    return jsonify({"error": {"code": code, "message": message, **more}}), status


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


def text(value) -> str:
    """One field of an item in a JSON body: anything but words and numbers is nothing."""
    return str(value) if isinstance(value, (str, int, float)) else ""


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


SVG_PATH = re.compile(r'<path fill="(#[0-9a-fA-F]{6})"(?: fill-opacity="([\d.]+)")? d="([^"]+)"/>')
NOT_MUSCLE = (bodyglyphs.BASE, "#575c59", "#e0a526")  # the body, the equipment


@lru_cache(maxsize=512)
def drawing(folder: str, slug: str) -> Optional[dict]:
    """An exercise's picture (tools/figures) for the phone, which can't show our SVG files."""
    if not re.fullmatch(r"[a-z0-9-]+", slug or ""):
        return None
    try:
        with open(os.path.join(folder, f"{slug}.svg"), encoding="utf-8") as f:
            svg = f.read()
    except OSError:
        return None
    paths = []
    for fill, opacity, d in SVG_PATH.findall(svg):
        path = {"d": d, "o": float(opacity or 1)}
        if fill in NOT_MUSCLE:
            path["fill"] = fill
        paths.append(path)
    box = re.search(r'viewBox="([^"]+)"', svg)
    return {"box": box.group(1), "paths": paths} if box and paths else None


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
    sign_in_with: Sequence[social_login.Provider] = (),
    create_social_member: Callable[[social_login.Provider, dict], dict] = lambda p, who: {},
    delete_member: Callable[[dict], None] = lambda user: None,
    password_problem: Callable[[Optional[dict], str], str] = lambda user, pw: "Not available.",
    export_data: Callable[..., dict] = lambda owner, user=None: {},
    delete_viewer_data: Callable[[str], int] = lambda owner: 0,
    legal_links: Callable[[], dict] = lambda: {},
    session_cards: Callable[[str, str], List[dict]] = lambda env, level: [],
    session_plan: Callable[..., dict] = lambda preset, env, level, adds: {},
    session_key: Callable[..., str] = lambda preset, env, level, adds: "",
    swap_exercise: Callable[..., bool] = lambda *args: False,
    order_session: Callable[..., None] = lambda *args: None,
    reset_swaps: Callable[..., object] = lambda preset, env, level: None,
    mix_plan: Callable[..., dict] = lambda groups, env, level: {},
    library_for_env: Callable[[str], List[dict]] = lambda env: [],
    group_cards: Callable[[str], List[dict]] = lambda env: [],
    picture_url: Callable[[dict, bool], str] = lambda doc, big: "",
    days_trained: Callable[[str], int] = lambda owner: 0,
    related_exercises: Callable[[dict, List[str]], List[dict]] = lambda doc, but: [],
    exercise_usage: Callable[[], Dict[str, int]] = lambda: {},
    coach_picks: Callable[[], dict] = lambda: {},
    reset_program: Callable[[str, dict], None] = lambda owner, track: None,
    favorites: Callable[[str, str], dict] = lambda level, env: {},
    set_heart: Callable[..., bool] = lambda kind, slug, on: False,
    food_lists: Optional[foods.Foods] = None,
    save_profile: Callable[[object, dict], None] = lambda user_id, fields: None,
    program_view: Callable[..., Optional[dict]] = lambda slug, level, env, prefer: None,
    program_day_done: Callable[..., None] = lambda view, week, day, done, date: None,
    program_day_key: Callable[..., str] = lambda view, week, day: "",
    week_for_day: Callable[[List[dict], str], int] = lambda plan, day: 0,
    send_feedback: Callable[[dict, dict], List[str]] = lambda form, extra: [],
    report_crash: Callable[[Dict[str, str]], Optional[bool]] = lambda data: None,
    own_builder: Optional[own_routes.OwnPrograms] = None,
    coach_workouts: Optional[coach.CoachWorkouts] = None,
    admin_lock: Optional[second_lock.SecondLock] = None,
) -> None:
    def indexes() -> None:
        db.api_tokens.create_index("token_hash", unique=True)
        db.api_tokens.create_index("user_id")
        db.api_tokens.create_index("expires_at", expireAfterSeconds=0)
        db.api_tokens.create_index([("ip_key", 1), ("created_at", -1)])

    startup.run("api indexes", indexes)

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
            # "apple", "google": the address of the connected account, "" when it isn't
            **{
                p.name: user.get(p.email) or (f"{p.label} account" if user.get(p.sub) else "")
                for p in sign_in_with
            },
            "has_password": bool(user.get("password_hash")),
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
                **{p.name: p.enabled() for p in sign_in_with},  # show "Continue with ..."
                "app_store": APP_STORE_PAGE,
            }
        )

    @bp.post("/feedback")
    @need_token
    def feedback():
        data = payload()
        form = {k: data.get(k, "") for k in ("message", "rating", "topic", "name", "email")}
        form["may_share"] = "1" if data.get("may_share") in ("1", "true", "True") else ""
        form["back"] = data.get("screen", "")[:200]
        system = data.get("system", "").strip()[:40]
        extra = {
            "app": "phone",
            "version": data.get("version", "").strip()[:20],
            "device": f"Qiltsim app · {system}" if system else "Qiltsim app",
        }
        errors = send_feedback(form, extra)
        if errors:
            many = errors[0] == feedback_rules.TOO_MANY
            return err(429 if many else 400, "too_many" if many else "bad_feedback", errors[0])
        return jsonify({"ok": True}), 201

    @bp.post("/crash")
    def crash():
        """A screen broke (crashes.py). No token: it can happen before there is one."""
        if report_crash(payload()) is None:
            return err(400, "empty", "Say what broke.")
        return jsonify({"ok": True}), 202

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
        # They came from Apple or Google, which has this address too: now it's connected.
        for p in sign_in_with:
            secret, code = data.get(f"{p.name}_secret") or "", data.get(f"{p.name}_code") or ""
            who = social_login.app_who(db, p, secret, code)
            if who and who["email"].lower() == user.get("email_lower"):
                social_login.connect(db, p, user["_id"], who)
        return signed_in(user)

    def signed_in(user: dict, via: str = ""):
        """A member's token, with what they did as a guest."""
        member_key = f"user:{user['_id']}"
        guest = g.get("api_token")
        if guest and guest.get("kind") == "guest" and guest.get("owner"):
            migrate_guest(guest["owner"], member_key)
            db.api_tokens.delete_one({"_id": guest["_id"]})
        db.users.update_one({"_id": user["_id"]}, {"$set": {"last_login_at": now()}})
        issued = issue("member", member_key, user, via=via)
        g._login_user = user_for(user)
        g.api_token = {"kind": "member", "user_id": user["_id"]}
        return jsonify(dict(issued, me=me_json())), 201

    def too_many_signups() -> bool:
        since = now() - dt.timedelta(hours=1)
        return (
            db.api_tokens.count_documents(
                {"ip_key": ip_key(), "via": "register", "created_at": {"$gte": since}}
            )
            >= SIGNUPS_PER_HOUR
        )

    named = {p.name: p for p in sign_in_with}

    @bp.post("/auth/<any(apple,google):name>")
    def auth_social(name: str):
        """The app's "Continue with ...": the page to open, and a secret to keep. `nonce` is
        for the iPhone's own Apple window (/auth/apple/native)."""
        p = named[name]
        started = social_login.app_start(db, p, ip_key()) if p.enabled() else None
        if not started:
            return err(429, "too_many", f"{p.label} isn't available right now. Try again later.")
        visit, secret = started
        url = f"{public_base()}/account/{name}?app={visit}"
        return jsonify({"url": url, "secret": secret, "nonce": visit}), 201

    @bp.post("/auth/apple/native")
    def auth_apple_native():
        """The iPhone's own window gave the app a code from Apple. Checked with Apple, it
        becomes a code like the browser would have brought back, for /auth/apple/finish."""
        p, data = named["apple"], payload()
        try:
            code = social_login.from_phone(
                db, p, data.get("secret") or "", data.get("authorization_code") or ""
            )
        except social_login.SignInError as e:
            current_app.logger.warning("Apple sign-in stopped: %s", e)
            return err(502, "failed", p.failed)
        return jsonify({"code": code}) if code else err(410, "slow", p.slow)

    @bp.post("/auth/<any(apple,google):name>/finish")
    def auth_social_finish(name: str):
        """Back from the browser: signs in, makes the account, or connects the one that's
        signed in. 409 password_needed: that address has an account with a password; send it
        to /auth/login with the same secret and code."""
        p, data = named[name], payload()
        secret, code = data.get("secret") or "", data.get("code") or ""
        who = social_login.app_who(db, p, secret, code, keep=True)
        if not who:
            return err(410, "slow", p.slow)
        tok = g.get("api_token") or {}
        member = tok.get("user_id") if tok.get("kind") == "member" else None
        what, user = social_login.settle(db, p, who, member)
        if what == "password":
            return err(409, "password_needed", social_login.HAS_PASSWORD, email=who["email"])
        if what == "new" and too_many_signups():
            return err(429, "too_many", "Too many new accounts from here. Try again in an hour.")
        social_login.app_who(db, p, secret, code)  # used up
        if what == "taken":
            return err(409, "taken", p.taken)
        if what == "inactive":
            return err(403, "inactive", social_login.INACTIVE)
        if what == "no_email":
            return err(422, "no_email", p.no_email)
        if what == "connected":
            return jsonify({"token": None, "kind": "member", "me": me_json()})
        if what == "new":
            return signed_in(create_social_member(p, who), via="register")
        return signed_in(user)

    @bp.post("/me/<any(apple,google):name>/disconnect")
    @need_token
    def me_social_disconnect(name: str):
        social_login.disconnect(db, named[name], g.api_token.get("user_id"), sign_in_with)
        return jsonify(me_json())

    @bp.post("/auth/register")
    def auth_register():
        if too_many_signups():
            return err(429, "too_many", "Too many new accounts from here. Try again in an hour.")
        data = payload()
        user, problem = create_member(
            data.get("username") or "", data.get("email") or "", data.get("password") or ""
        )
        if not user:
            taken = "taken" in problem or "already exists" in problem
            return err(409 if taken else 400, "taken" if taken else "invalid", problem)
        return signed_in(user, via="register")

    @bp.post("/auth/logout")
    @need_token
    def auth_logout():
        db.api_tokens.delete_one({"_id": g.api_token["_id"]})
        return jsonify({"ok": True})

    @bp.get("/me")
    @need_token
    def me():
        """Who's asking. ?days=1 also counts the days they've trained (the Account page)."""
        more = {"days_trained": days_trained(owner_key())} if request.args.get("days") else {}
        return jsonify(dict(me_json(), **more))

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

    def picture(doc: dict) -> Optional[dict]:
        return drawing(os.path.join(app.static_folder, "img/body/m"), doc.get("slug") or "")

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
            "works": works_json(doc),
            # someone doing it, for a card; its ?v= changes only when it does
            "art": picture_url(doc, False),
            "draft": (doc.get("publish_status") or "published") != "published",
        }

    def exercise_detail(doc: dict) -> dict:
        muscles = doc.get("muscles") or {}
        instructions = doc.get("instructions") or {}
        out = exercise_summary(doc)
        versions = variations(doc)
        near = [doc["slug"]] + [v["slug"] for v in versions]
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
                # "How to do it": the website's step cards
                "guide": [
                    {k: card[k] for k in ("title", "lines", "tip")} for card in howto.guide(doc)
                ],
                # someone doing it: the picture, the flat one as shapes (for no signal), and
                # the flat one moving (null if nothing moves)
                "art_big": picture_url(doc, True),
                "drawing": picture(doc),
                "moving": json.loads(howto.moving(doc["slug"]) or "null"),
                "easier": list(doc.get("regressions") or []),
                "variations": versions,
                "like": [exercise_summary(d) for d in related_exercises(doc, near)],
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

    @bp.get("/catalog")
    @need_token
    def catalog():
        level, u = training_choice()[0], units()
        items = []
        for doc in popularity.sort_docs(library_for_env(""), exercise_usage()):
            new = trr.standard_item(doc, level)
            main = list(doc.get("primary_groups") or [])
            equipment = list(doc.get("equipment_all") or [])  # with optional kit (a mat)
            if doc.get("equipment_required") == [] and equipment:
                equipment.append("bodyweight")
            # what a search looks at, less what the phone has already
            more = set(popularity.search_text(doc).split())
            shown = set(f"{doc.get('name')} {doc.get('equipment_label')}".lower().split())
            items.append(
                dict(
                    choice_json(doc, new, u),
                    level=doc.get("level") or "",
                    art=picture_url(doc, False),
                    envs=list(doc.get("environments") or []),
                    groups=main + [k for k in doc.get("muscle_groups") or [] if k not in main],
                    main=len(main),
                    eq=equipment or ["bodyweight"],
                    added=iso(doc.get("created_at")) or "",
                    find=" ".join(sorted(more - shown)),
                    sets=len(new["rows"]),
                    rest=new["rest"],
                    rest_seconds=new["rest_seconds"],
                )
            )
        words = {w: [k] for w, k in popularity.GROUP_WORDS.items()}
        words.update(leg=popularity.LEG_GROUPS, legs=popularity.LEG_GROUPS)
        choices = [{"key": "bodyweight", "label": tx.BODYWEIGHT_LABEL}]
        choices += [{"key": k, "label": tx.EQUIPMENT[k]["label"]} for k in tx.EQUIPMENT_TILES]
        return jsonify(
            {
                "items": items,
                "words": words,
                "equipment": choices,
                # for the one search over everything
                "sessions": one_search.SESSIONS,
                "pages": one_search.PAGES,
                "short": one_search.SHORT,
            }
        )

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
        return {
            "key": preset["key"],
            "label": preset["label"],
            "covers": preset["covers"],
            "split": {k: split[k] for k in ("key", "label", "color")},
            "focuses": [{"key": p["key"], "label": p["label"]} for p in split["presets"]],
            "level": level,
            "env": env,
            "any_setting": session_content.same_everywhere(preset["key"]),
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
            "moved": plan["moved"],
            "adds": [
                {"key": a, "label": sb.ADD_OPTIONS[a]["label"], "on": a in adds}
                for a in sb.add_options_for(split["key"])
            ],
            "train_key": session_key(preset, env, level, adds),
        }

    @bp.get("/sessions")
    @need_token
    def sessions():
        """Home's sessions. With them what the app needs to say what's next, also with no
        signal later on (mobile/src/lib/next.ts): the days trained in four weeks and when each
        kind of day was last."""
        level, env = training_choice()
        cards = []
        date = phone_day()
        lately = trr.trained_lately(db, owner_key(), nutrition.local_today(date), exercise_lookup)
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
                    "last": lately["last"].get(card["key"], ""),
                    "train_key": card["train_key"],
                }
            )
        return jsonify({"level": level, "env": env, "items": cards, "days": lately["days"]})

    @bp.get("/picks")
    @need_token
    def picks():
        got = coach_picks()
        items = [exercise_summary(d) for d in got.get("items") or []]
        return jsonify(
            {
                "title": got.get("title") or "Coach's Picks",
                "subtitle": got.get("subtitle") or "",
                "items": items,
            }
        )

    def coach_json(doc: dict) -> dict:
        card = coach_workouts.card(doc)
        keys = ("slug", "title", "note", "day", "day_key", "color", "level", "place", "count")
        more = ("minutes", "picture", "picture_big", "new", "train_key", "find")
        return dict({k: card[k] for k in keys + more}, published=iso(card["published"]))

    @bp.get("/coach")
    @need_token
    def coach_list():
        return jsonify({"items": [coach_json(d) for d in coach_workouts.docs()]})

    @bp.get("/coach/<slug>")
    @need_token
    def coach_one(slug):
        doc = coach_workouts.find(slug)
        if not doc:
            return err(404, "not_found", coach.GONE)
        out = dict(coach_json(doc), by=coach.COACH, items=saved_json([doc])[0]["items"])
        mine = coach_workouts.is_admin() and trr.find_saved(db, doc.get("saved_id"), owner_key())
        # for the admin: taking it back, and his own copy to change
        return jsonify(
            dict(out, admin=coach_workouts.is_admin(), saved_id=doc["saved_id"] if mine else "")
        )

    @bp.post("/coach/<slug>/off")
    @need_token
    def coach_off(slug):
        stop = coach_workouts.is_admin() and admin_locked()
        if stop:
            return err(403, *stop)
        if not coach_workouts.is_admin() or not coach_workouts.take_back(slug, now()):
            return err(404, "not_found", coach.GONE)
        return jsonify({"off": True})

    def admin_locked() -> Optional[tuple]:
        return second_lock.phone_says(admin_lock, g.api_token)

    @bp.post("/admin/code")
    @need_token
    def admin_code():
        """The code from the authenticator app: this phone is trusted for a month."""
        if not coach_workouts.is_admin() or not admin_lock:
            return err(404, "not_found", "There's nothing here.")
        if not throttle_allowed(second_lock.THROTTLE):
            return err(429, "too_many", second_lock.TOO_MANY)
        if not admin_lock.version() or not admin_lock.check(form_data().get("code")):
            throttle_fail(second_lock.THROTTLE)
            return err(400, "wrong_code", second_lock.WRONG)
        throttle_clear(second_lock.THROTTLE)
        stamp = admin_lock.stamp()
        db.api_tokens.update_one({"_id": g.api_token["_id"]}, {"$set": {"lock": stamp}})
        return jsonify({"ok": True})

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
        elif form.getlist("order"):
            order_session(preset, env, level, session_adds(preset), form.getlist("order"))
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

    @bp.get("/mix")
    @need_token
    def mix():
        level, env = training_choice()
        plan = mix_plan(request.args.getlist("g"), env, level)

        def item_json(item: dict) -> dict:
            sets, reps = tr.parse_scheme(item.get("scheme"))
            hits = {"main": item["mix_primary"], "also": item["mix_secondary"]}
            return dict(session_item(dict(item, sets=sets, reps=reps)), hits=hits)

        tiers = [
            {"label": tier["label"], "items": [item_json(i) for i in tier["items"]]}
            for tier in plan["tiers"]
        ]
        more = [item_json(i) for i in plan["more"]]
        return jsonify(dict(plan, level=level, env=env, tiers=tiers, more=more))

    # ---- programs -----------------------------------------------------------------
    def days_list(value) -> List[int]:
        """Days a week, always a list (one number per level, or one for the plan)."""
        values = value if isinstance(value, (list, tuple)) else [value]
        return [int(v) for v in values if isinstance(v, (int, float)) or str(v).isdigit()]

    @bp.get("/programs")
    @need_token
    def programs():
        goal = request.args.get("goal")
        if goal is None and g.api_token.get("kind") == "member":
            user = db.users.find_one({"_id": g.api_token["user_id"]}, {"training_profile": 1})
            goal = ((user or {}).get("training_profile") or {}).get("goal")
        items = []
        level, env = training_choice()
        cards = onboarding.with_recommendation(goal or "", program_cards(), level, env)
        for card in cards:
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
                    "category": card.get("category") or "",
                    # which heading on Train it's under, and what its card says
                    "goal_key": card.get("goal_key") or "",
                    "where": card.get("where") or "",
                    "tags": card["tags"],
                    "facts": card["facts"],
                    "find": one_search.program_find(card, card["facts"] + card["tags"]),
                    "for_you": bool(card.get("for_you")),
                    "own": bool(card.get("own")),
                    "changed": iso(card.get("updated_at")),
                    # its poster: the days of a week, someone doing one of its exercises
                    "week": card.get("week") or [],
                    "picture": card.get("picture") or "",
                    "picture_big": card.get("picture_big") or "",
                    "progress": (
                        {
                            "status": card.get("status") or "",
                            "percent": card.get("percent") or 0,
                            "finished": bool(card.get("finished")),
                            # today's day, for Home; `last` is when they last did one
                            "last": card.get("last") or "",
                            "next": card.get("next"),
                        }
                        if card.get("started")
                        else None
                    ),
                }
            )
        return jsonify({"items": items})

    def program_choice(slug: str) -> Optional[dict]:
        """The program with the asked setup (`level`, `env`), else where the caller last
        trained in it, else what they usually pick (`prefer_level`, `prefer_env`: a guest's
        are only on the phone)."""
        values = form_data() if request.method == "POST" else request.args
        level, env = training_choice()
        prefer = (
            request.args.get("prefer_level") or level,
            request.args.get("prefer_env") or env,
        )
        return program_view(slug, values.get("level") or "", values.get("env") or "", prefer)

    def day_card(day: dict) -> dict:
        return {
            "key": day["key"],
            "name": day.get("name") or day.get("label") or "Day",
            "label": day.get("label") or "",
            "focus": day.get("focus") or "",
            "color": day.get("color") or "",
            "minutes": day.get("minutes") or 0,
            "exercises": len(day["items"]),
            "names": [it["name"] for it in day["items"][:3]],
            "done": bool(day.get("done")),
        }

    def scheme(sets: Optional[dict]) -> str:
        return f"{sets['sets']} × {sets['reps']}" if sets else ""

    def program_json(view: dict) -> dict:
        hub, track, progress = view["hub"], view["track"], view["progress"]
        coming = None
        if progress["next_day"] and not progress["finished"]:
            coming = dict(day_card(progress["next_day"]), week=progress["next_week"]["number"])
        return {
            "slug": hub["slug"],
            "own": bool(hub.get("own")),
            "title": hub.get("title") or "Program",
            "goal": hub.get("goal") or "",
            "about": visitor_text(hub.get("summary") or ""),
            "summary": visitor_text(track.get("summary") or hub.get("summary") or ""),
            "session_minutes": hub.get("session_minutes"),
            "accent": hub.get("accent") or "",
            "where": hub.get("where") or "",
            "kit": hub.get("kit") or "",
            "level": view["level"],
            "env": view["env"],
            "levels": [{"key": k, "label": tx.LEVELS[k]["label"]} for k in view["levels"]],
            "envs": [{"key": k, "label": tx.ENVIRONMENTS[k]["label"]} for k in view["envs"]],
            "progress": {
                k: progress[k]
                for k in ("total_days", "done_days", "percent", "started", "finished")
            },
            "next": coming,
            "phases": [
                {
                    "name": ph.get("name") or "",
                    "weeks": [(ph.get("weeks") or [1])[i] for i in (0, -1)],
                    "main": scheme(ph.get("main")),
                    "others": scheme(ph.get("accessory")),
                    "note": ph.get("note") or "",
                    "extra": [[k, v] for k, v in (ph.get("extra") or {}).items()],
                }
                for ph in track.get("phases") or hub.get("phases") or []
            ],
            "rules": list(hub.get("rules") or track.get("rules") or []),
            "weeks": [
                {
                    "number": w["number"],
                    "title": w["title"],
                    "notes": visitor_text(w["notes"]),
                    "open": w["unlocked"],
                    "complete": w["complete"],
                    "days": [day_card(d) for d in w["days"]],
                }
                for w in view["plan"]
            ],
        }

    @bp.get("/programs/<slug>")
    @need_token
    def program(slug):
        view = program_choice(slug)
        if not view:
            return err(404, "not_found", "No program by that name.")
        return jsonify(program_json(view))

    @bp.post("/programs/<slug>/reset")
    @need_token
    def program_reset(slug):
        """Start over in this setup: its ticked days are cleared, the workouts stay."""
        view = program_choice(slug)
        if not view:
            return err(404, "not_found", "No program by that name.")
        reset_program(owner_key(), view["track"])
        return jsonify(program_json(program_choice(slug)))

    # ---- own programs: what's being built stays on the phone until it's saved ---------------
    def own_draft() -> tuple:
        """(the draft in the body, the saved program it changes (`of`), an error)."""
        form = form_data()
        doc = own_builder.find(form.get("of")) if form.get("of") else None
        if form.get("of") and not doc:
            return None, None, err(404, "not_found", own_routes.GONE)
        level, env = training_choice()
        return own_builder.draft(form, doc, {"level": level, "env": env}), doc, None

    @bp.post("/own/check")
    @need_token
    def own_check():
        """The week as it is now: every day's exercises, the sets a week and one tip."""
        draft, doc, error = own_draft()
        if error:
            return error
        view, docs = own_builder.view(draft, doc), own_builder.docs()
        for row in view["days"]:
            for it in (row["day"] or {}).get("items") or []:
                known = docs.get(it["slug"])
                it["works"] = works_json(known)
                it["group"] = group_json(tr.primary_group(known))
        return jsonify(view)

    @bp.post("/own")
    @need_token
    def own_save():
        draft, doc, error = own_draft()
        if error:
            return error
        try:
            made = own_builder.save(draft, doc)
        except own_routes.OwnError as e:
            return err(400, "not_saved", str(e))
        first = own_builder.first_day(made)
        return jsonify({"slug": made["slug"], "first": first}), 200 if doc else 201

    @bp.delete("/own/<slug>")
    @need_token
    def own_delete(slug):
        doc = own_builder.find(slug)
        if doc:
            own_builder.delete(doc)
        return jsonify({"deleted": bool(doc)})

    @bp.route("/programs/<slug>/weeks/<int:number>/days/<day_key>", methods=["GET", "POST"])
    @need_token
    def program_day(slug, number, day_key):
        """One training day. POST {done: true|false} ticks it by hand. Week 0 is the one that's
        theirs now (a favorite, or a shared link, has no week)."""
        view = program_choice(slug)
        number = number or week_for_day((view or {}).get("plan") or [], day_key)
        week = next((w for w in (view or {}).get("plan") or [] if w["number"] == number), None)
        day = next((d for d in (week or {}).get("days") or [] if d["key"] == day_key), None)
        if not day:
            return err(404, "not_found", "No training day by that name.")
        if request.method == "POST":
            if not week["unlocked"]:
                return err(409, "locked", "Finish the earlier weeks first.")
            program_day_done(view, number, day_key, bool(form_data().get("done")), phone_day())
            view = program_choice(slug)
            week = next(w for w in view["plan"] if w["number"] == number)
            day = next(d for d in week["days"] if d["key"] == day_key)
        items = []
        for it in day["items"]:
            doc = it["exercise"]
            items.append(
                {
                    "exercise": exercise_summary(doc) if doc else None,
                    "name": it["name"],
                    "sets": str(it["sets"] or ""),
                    "reps": str(it["reps"] or ""),
                    "rest": str(it["rest"] or ""),
                    "note": it["notes"],
                    "role": it["role"],
                    "at_home": it["swap_for"],
                    "together": it["together"],
                }
            )
        return jsonify(
            {
                "program": {k: view["hub"].get(k) or "" for k in ("slug", "title", "accent")},
                "level": view["level"],
                "env": view["env"],
                "week": number,
                "week_title": week["title"],
                "week_notes": visitor_text(week["notes"]),
                "open": week["unlocked"],
                "day": day_card(day),
                "drawing": next_up.drawing_of(day),
                "days": [day_card(d) for d in week["days"]],
                "items": items,
                "train_key": program_day_key(view, number, day_key),
                "next": program_json(view)["next"],
            }
        )

    # ---- recipes --------------------------------------------------------------------
    def recipe_card(rec: dict) -> dict:
        keep = ("slug", "name", "meal", "meal_label", "color", "minutes", "servings", "tags")
        return {**{k: rec[k] for k in keep}, "goals": rec["goals"], **rec["numbers"]}

    @bp.get("/recipes")
    @need_token
    def recipes():
        """All of them (a few dozen): the app filters on the phone, with no signal too."""
        names = {**rc.TAGS, **rc.DERIVED_TAGS}
        return jsonify(
            {
                "items": [
                    dict(recipe_card(rec), find=rec["search_text"]) for rec in nutrition.RECIPES
                ],
                "meals": [
                    {"key": k, "label": m["label"], "color": m["color"]}
                    for k, m in rc.MEALS.items()
                ],
                "tags": [{"key": t, "label": names[t]} for t in nutrition.FILTER_TAGS],
                "goals": [{"key": k, "label": label} for k, label in rc.GOALS.items()],
                "sorts": [
                    dict(how, key=k, unit=rc.UNITS[how["by"]]) for k, how in rc.SORTS.items()
                ],
            }
        )

    @bp.get("/recipes/<slug>")
    @need_token
    def recipe(slug):
        rec = nutrition.BY_SLUG.get(slug)
        if not rec:
            return err(404, "not_found", "No recipe by that name.")
        return jsonify(
            dict(
                recipe_card(rec),
                summary=rec["summary"],
                wait=rec["wait"],
                steps=rec["steps"],
                tip=rec["tip"],
                tag_labels=rec["tag_labels"],
                # what to buy for 1 to 8 servings, written out the way people measure
                ingredients={
                    str(n): [
                        {
                            "text": line["text"],
                            "note": line["note"],
                            "amount": " ".join(x for x in (line["qty"], line["unit"]) if x),
                            "item": line["item"],
                        }
                        for line in rc.scaled(rec, n)["lines"]
                    ]
                    for n in range(1, RECIPE_SERVINGS_MAX + 1)
                },
            )
        )

    # ---- workouts -----------------------------------------------------------------
    def phone_day() -> str:
        """The phone's date (`date`, in the body or the query), within a day of UTC."""
        given = form_data().get("date") or request.args.get("date") or ""
        return nutrition.local_today(given).isoformat()

    def late_day() -> str:
        """The same for something logged with no signal: it can arrive days later."""
        given = form_data().get("date") or request.args.get("date") or ""
        return nutrition.logged_day(given).isoformat()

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

    def works_json(doc: Optional[dict]) -> dict:
        """Muscle keys, for the app's own body drawing."""
        muscles = (doc or {}).get("muscles") or {}
        return {k: list(muscles.get(k) or []) for k in ("primary", "secondary")}

    def choice_json(doc: dict, item: dict, u: str) -> dict:
        """All the phone needs to put an exercise in a workout with no signal. `item` is the
        workout item it would be."""
        ph = tr.placeholders(item, None, u)[0]
        return {
            "slug": doc.get("slug"),
            "name": doc.get("name"),
            "equipment": doc.get("equipment_label") or doc.get("equipment") or "",
            "group": group_json(item.get("group")),
            "kind": item["kind"],
            "reps": item["reps"],
            "works": works_json(doc),
            "suggested": {k: ph[k] for k in ("weight", "reps", "seconds", "minutes")},
            "hint": ph["hint"],
        }

    def workout_json(doc: dict, u: str) -> dict:
        owner = owner_key()
        items = doc.get("items") or []
        slugs = [it.get("slug") for it in items if it.get("slug")]
        past = trr.past_sets(db, owner, slugs)
        docs = exercise_lookup(slugs + [x for it in items for x in it.get("swaps") or []])
        level, env = training_choice()
        env = (doc.get("source") or {}).get("env") or env
        pool = library_for_env(env)

        def swap_json(item: dict, d: dict) -> dict:
            new = trr.standard_item(d, level)
            new["reps"] = trr.swapped_reps(item, d, level)
            return choice_json(d, new, u)

        out_items = []
        for item in items:
            before = past.get(item.get("slug"))
            prev = tr.last_rows(before)
            done, total = tr.item_progress(item)
            exercise = docs.get(item.get("slug")) or {}
            images = exercise.get("images") or []
            plan = trr.plan_for(doc, item, exercise, before, u)
            suggested = tr.placeholders(item, prev, u, plan)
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
                    # the superset or circuit it's in (0: none)
                    "together": int(item.get("together") or 0),
                    "image": absolute(images[0]) if images else None,
                    "works": works_json(exercise),
                    "done": done,
                    "total": total,
                    "last_time": tr.last_time_text(item, prev, u),
                    # what to lift today and why, one line ("" when there's nothing to go by)
                    "today": plan["text"] if plan else "",
                    "move": plan["move"] if plan else "",
                    "swaps": (
                        [
                            swap_json(item, d)
                            for d in trr.swap_choices(item, items, pool, lambda _: docs, level)
                        ]
                        if doc.get("status") == "active"
                        else []
                    ),
                    "rows": [
                        dict(
                            row_json(r, u),
                            suggested={
                                k: ph.get(k) or "" for k in ("weight", "reps", "seconds", "minutes")
                            },
                            hint=ph["hint"],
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

    def source_of(form) -> Optional[tuple]:
        """The Start fields -> (title, source, items), or None."""
        if (form.get("from") or "").strip() in ("saved", "empty"):
            return trr.own_source(db, form, owner_key(), exercise_lookup)
        return build_source(form)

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
        built = source_of(form)
        if not built and kind == "saved":
            return err(404, "not_found", "No saved workout by that id.")
        if not built or (not built[2] and kind != "empty"):
            return err(400, "nothing_to_start", "That workout has no exercises to log yet.")
        if form.get("preview"):
            title, source, items = built
            doc = tr.new_session(owner, title, source, items, now(), phone_day())
            return jsonify({"workout": dict(workout_json(dict(doc, _id=""), units()), id="")})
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
                slug = item.get("slug")
                before = trr.past_sets(db, owner_key(), [slug]).get(slug)
                plan = trr.plan_for(doc, item, exercise_lookup([slug]).get(slug), before, u)
                phs = tr.placeholders(item, tr.last_rows(before), u, plan)
                if int(row_no) < len(phs):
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

    @bp.post("/workout/swap")
    @need_token
    def workout_swap():
        doc, problem = active_or_error()
        if problem:
            return problem
        form = form_data()
        slug, new_key = form.get("slug") or "", form.get("new_key") or ""
        exercise = exercise_lookup([slug]).get(slug)
        if not exercise or (new_key and not KEY_RE.match(new_key)):
            return err(404, "not_found", GONE)
        level, _ = training_choice()
        key = form.get("key") or ""
        if not trr.swap_exercise(db, doc, key, exercise, level, now(), new_key):
            return err(404, "not_found", trr.NOT_IN_WORKOUT)
        return jsonify({"workout": workout_json(doc, units())})

    @bp.post("/workout/items")
    @need_token
    def workout_items():
        doc, problem = active_or_error()
        if problem:
            return problem
        form = form_data()
        if form.get("action") == "remove":
            trr.remove_exercise(db, doc, form.get("key") or "", now())
            return jsonify({"workout": workout_json(doc, units())})
        slug, new_key = form.get("slug") or "", form.get("new_key") or ""
        exercise = exercise_lookup([slug]).get(slug)
        if not exercise or (new_key and not KEY_RE.match(new_key)):
            return err(404, "not_found", GONE)
        if not trr.add_exercise(db, doc, exercise, training_choice()[0], now(), new_key):
            return err(409, "full", trr.WORKOUT_FULL)
        return jsonify({"workout": workout_json(doc, units())})

    @bp.post("/workout/finish")
    @need_token
    def workout_finish():
        doc, problem = active_or_error()
        if problem:
            return problem
        owner = owner_key()
        at = parse_time(form_data().get("finished_at"))  # finished with no signal, sent later
        if not at or not doc["started_at"] <= at <= now():
            at = now()
        if trr.finish_workout(db, owner, doc, at, complete_program_day) is None:
            return jsonify({"discarded": True})
        return jsonify({"workout": history_detail(doc, units())})

    @bp.post("/workouts/import")
    @need_token
    def workouts_import():
        """A whole workout done on the phone with no signal (see the docstring above)."""
        owner, form = owner_key(), form_data()
        body = request.get_json(silent=True)
        body = body if isinstance(body, dict) else {}
        client_id = form.get("client_id") or ""
        started, finished = parse_time(form.get("started_at")), parse_time(form.get("finished_at"))
        given = [i for i in body.get("items") or [] if isinstance(i, dict)][: tr.MAX_ITEMS]
        if not CLIENT_ID_RE.match(client_id) or not started or not finished or not given:
            return err(400, "invalid", "That workout is incomplete.")
        finished = min(finished, now())
        if finished - started > dt.timedelta(days=1) or now() - started > IMPORT_MAX_AGE:
            started = max(started, finished - dt.timedelta(days=1))
        if started > finished or now() - finished > IMPORT_MAX_AGE:
            return err(400, "invalid", "That workout's dates don't add up.")
        u = units()

        docs = exercise_lookup([text(i.get("slug")) for i in given])
        items = []
        for raw in given:
            rows = [x for x in raw.get("rows") or [] if isinstance(x, dict)][: tr.MAX_ROWS]
            item = tr.make_item(
                docs.get(text(raw.get("slug"))),
                name=text(raw.get("name"))[:80],
                sets=len(rows) or 1,
                reps=text(raw.get("reps"))[:30],
                rest=text(raw.get("rest"))[:20] or None,
                role="secondary" if raw.get("role") == "secondary" else "main",
                note=text(raw.get("note"))[:300],
            )
            if KEY_RE.match(text(raw.get("key"))):
                item["key"] = text(raw["key"])
            for n, row in enumerate(rows):
                if not row.get("done"):
                    continue
                values = {f: text(row.get(f)) for f in ("weight", "reps", "seconds", "minutes")}
                clean = tr.clean_row(item["kind"], values, u)
                if clean:
                    at = parse_time(text(row.get("done_at")))
                    clean["at"] = at if at and started <= at <= finished else finished
                    item["rows"][n] = clean
            items.append(item)
        built = source_of(form) if form.get("from") else None
        title = " ".join((form.get("title") or "").split())[:80] or "Workout"
        source = built[1] if built else {"kind": "phone", "key": "", "label": "Qiltsim app"}
        day = form.get("date") or ""
        try:
            near = abs((dt.date.fromisoformat(day) - started.date()).days) <= 1
        except ValueError:
            near = False
        doc = trr.import_workout(
            db,
            owner,
            client_id=client_id,
            built=(title, source, items),
            started=started,
            finished=finished,
            local_date=day if near else started.date().isoformat(),
            complete_program_day=complete_program_day,
        )
        if doc is None:
            return jsonify({"discarded": True})
        return jsonify({"workout": history_detail(doc, u)}), 201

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

    # ---- saved: their own workouts, and the exercises and programs with a heart -------------
    def saved_json(docs: List[dict]) -> List[dict]:
        slugs = {it.get("slug") for d in docs for it in d.get("items") or [] if it.get("slug")}
        known = exercise_lookup(list(slugs)) if slugs else {}

        def item_json(it: dict) -> dict:
            doc = known.get(it.get("slug"))
            return {
                "key": it.get("key"),
                "slug": it.get("slug") if doc else "",
                "name": (doc or it).get("name") or "Exercise",
                "group": group_json(it.get("group")),
                "kind": it.get("kind") or "weight_reps",
                "works": works_json(doc),
                "art": picture_url(doc, False) if doc else "",
                **{k: it.get(k) or "" for k in ("reps", "rest")},
                "sets": it.get("sets") or tr.DEFAULT_SETS,
            }

        return [
            {
                "id": str(d["_id"]),
                "title": d.get("title") or "My workout",
                "minutes": tr.estimate_minutes(d.get("items") or []),
                "last_done": iso(d.get("last_done_at")),
                "changed": iso(d.get("updated_at")),
                "train_key": f"saved:{d['_id']}",
                "items": [item_json(it) for it in d.get("items") or []],
                # for the admin: what's in the Publish sheet, `slug` when it's up (coach.py)
                "publish": coach_workouts.form_for(str(d["_id"])) if coach_workouts else None,
            }
            for d in docs
        ]

    def heart_json(row: dict) -> dict:
        """A workout with a heart: what its row shows, and the Start fields."""
        shown = ("kind", "slug", "title", "text", "color", "drawing", "train_key")
        return {
            **{k: row.get(k) or "" for k in shown},
            "picture": row.get("picture") or "",
            "start": dict(row["fields"]),
        }

    @bp.get("/saved")
    @need_token
    def saved():
        owner = owner_key()
        hearts = favorites(*training_choice())
        return jsonify(
            {
                "workouts": saved_json(trr.saved_docs(db, owner)),
                "hearts": [heart_json(r) for r in hearts["workouts"]],
                "exercises": [exercise_summary(d) for d in hearts["exercises"]],
                **{k: hearts[k] for k in ("programs", "recipes", "order")},
                "recent": trr.recent_slugs(db, owner),
                "rest_options": list(tr.REST_OPTIONS),
            }
        )

    hearted = {
        "exercises": ("exercise", GONE),
        "programs": ("program", "No program by that name."),
        "recipes": ("recipe", "No recipe by that name."),
        "sessions": ("session", "No session by that name."),
        "coach": ("coach", "This workout isn't there any more."),
        "days": ("day", "This day isn't in the program any more."),
    }

    @bp.post("/saved/<any(exercises, programs, recipes, sessions, coach, days):kind>/<slug>")
    @need_token
    def saved_heart(kind, slug):
        on = bool(form_data().get("on"))
        if not set_heart(hearted[kind][0], slug, on):
            return err(404, "not_found", hearted[kind][1])
        return jsonify({"on": on})

    def new_items(slugs: List[str]) -> List[dict]:
        docs, level = exercise_lookup(slugs), training_choice()[0]
        return [tr.saved_item_from(trr.standard_item(docs[s], level)) for s in slugs if s in docs]

    def edited_items(old: List[dict]) -> List[dict]:
        """A saved workout's exercises as the phone's editor sends them (`items`), or `old`."""
        body = request.get_json(silent=True)
        given = body.get("items") if isinstance(body, dict) else None
        if not isinstance(given, list):
            return old
        given = [x for x in given if isinstance(x, dict)][: tr.MAX_ITEMS]
        have = {it.get("key"): it for it in old}
        fresh = {it["slug"]: it for it in new_items([text(x.get("slug")) for x in given])}
        out: List[dict] = []
        for x in given:
            # taken out of `have`: the same exercise twice is two items, never one key
            it = have.pop(text(x.get("key")), None) or fresh.get(text(x.get("slug")))
            if it:
                key = tr.new_key() if any(o["key"] == it["key"] for o in out) else it["key"]
                typed = (text(x.get(k, it[k])) for k in ("sets", "reps", "rest"))
                out.append(dict(it, key=key, **tr.edited(it, *typed)))
        return out

    @bp.post("/saved/workouts")
    @need_token
    def saved_new():
        owner, form = owner_key(), form_data()
        if trr.saved_is_full(db, owner):
            return err(409, "full", trr.FULL)
        title, items = tr.NEW_TITLE, edited_items([])
        if form.get("from") == "history":
            done = trr.find_done(db, owner, form.get("id") or "")
            title = (done or {}).get("title") or ""
            items = tr.saved_items_from_session(done or {})
        elif form.get("from"):
            built = source_of(form)
            title = built[0] if built else ""
            items = [tr.saved_item_from(it) for it in built[2]] if built else []
        if form.get("from") and not items:
            return err(404, "not_found", "There was nothing to save.")
        doc = tr.new_saved(owner, form.get("title") or title, items, now())
        db.saved_workouts.insert_one(doc)
        return jsonify({"workout": saved_json([doc])[0]}), 201

    @bp.get("/saved/name")
    @need_token
    def saved_name():
        """ "Surprise me": a name for a workout."""
        mine = [d.get("title") or "" for d in trr.saved_docs(db, owner_key())]
        return jsonify({"name": coach_workouts.new_name(mine)})

    @bp.post("/saved/workouts/<workout_id>/publish")
    @need_token
    def saved_publish(workout_id):
        doc = trr.find_saved(db, workout_id, owner_key())
        if not doc or not coach_workouts.is_admin():
            return err(404, "not_found", "That workout isn't in My Workouts any more.")
        stop = admin_locked()
        if stop:
            return err(403, *stop)
        try:
            up = coach_workouts.publish(doc, form_data(), now())
        except coach.CoachError as e:
            return err(400, "cant_publish", str(e))
        return jsonify({"workout": coach_json(up)})

    @bp.route("/saved/workouts/<workout_id>", methods=["POST", "DELETE"])
    @need_token
    def saved_one(workout_id):
        doc = trr.find_saved(db, workout_id, owner_key())
        if not doc:
            return err(404, "not_found", "That workout isn't in My Workouts any more.")
        if request.method == "DELETE":
            db.saved_workouts.delete_one({"_id": doc["_id"]})
            return jsonify({"deleted": True})
        form = form_data()
        items = edited_items(list(doc.get("items") or []))
        extra = new_items(form.getlist("add"))
        if extra and len(items) + len(extra) > tr.MAX_ITEMS:
            return err(409, "full", trr.WORKOUT_FULL)
        doc.update(
            title=tr.clean_title(form.get("title")) or doc.get("title"),
            items=items + extra,
            updated_at=now(),
        )
        db.saved_workouts.replace_one({"_id": doc["_id"]}, doc)
        return jsonify({"workout": saved_json([doc])[0]})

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

    @bp.get("/progress")
    @need_token
    def workouts_progress():
        """The Progress tab of My workouts (progress.py), as on the website."""
        view = trr.progress_view(
            db, owner_key(), nutrition.local_today(phone_day()), units(), exercise_lookup
        )
        docs = exercise_lookup([b["slug"] for b in view["bests"]]) if view["bests"] else {}
        for best in view["bests"]:
            doc = docs.get(best["slug"])
            best["exercise"] = exercise_summary(doc) if doc else None
        return jsonify(view)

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
            **({"client": e["client_id"]} if e.get("client_id") else {}),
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
        found = nutrition.weekly_check(db, key, profile, dt.date.fromisoformat(day))
        return jsonify(
            {
                "date": day,
                "units": (profile or {}).get("units") if profile else None,
                "targets": targets,
                "totals": {k: round(totals[k], 1) for k in mx.MACRO_KEYS},
                "remaining": remaining,
                "check": calorie_check.card(found, units()),
                "entries": [entry_json(e) for e in entries],
                "recent": [
                    entry_json(e)
                    for e in nutrition.recent_foods(db, key, dt.date.fromisoformat(day))
                ],
            }
        )

    def in_units(kg: float, u: str) -> float:
        return round(mx.kg_to_lb(kg) if u == "imperial" else kg, 1)

    def progress_json() -> dict:
        key, u, profile = owner_key(), units(), my_macros()
        today = dt.date.fromisoformat(phone_day())
        since = (today - dt.timedelta(days=mx.WEIGHT_PERIODS["year"])).isoformat()
        points = nutrition.weigh_ins(db, key)

        out = {
            "unit": tr.unit_label(u),
            "today": today.isoformat(),
            "weight": [
                {
                    "date": p["date"],
                    "weight": in_units(p["kg"], u),
                    "trend": in_units(p["trend"], u),
                }
                for p in points
                if p["date"] >= since
            ],
            "moved": {p: nutrition.weight_moved(points, u, p, today) for p in mx.WEIGHT_PERIODS},
            "intake": None,
            "projection": None,
            "check": "",
        }
        if not profile:
            return out
        target = mx.targets(profile)
        eaten = nutrition.totals_by_date(db, key, today - dt.timedelta(days=371))
        found = nutrition.weekly_check(db, key, profile, today, eaten)
        out["check"] = calorie_check.note(found, u)
        period = request.args.get("period") or "week"
        out["intake"] = mx.history(eaten, target, today, period)
        weeks = request.args.get("weeks") or ""
        weeks = int(weeks) if weeks in map(str, nutrition.HORIZONS) else nutrition.HORIZONS[0]
        start = points[-1]["kg"] if points else profile["weight_kg"]
        average = mx.recent_intake(eaten, today)

        def path(kcal: Optional[float]) -> dict:
            goal = target["goal"]
            way = mx.projection(profile, goal, weeks, intake_kcal=kcal, start_weight_kg=start)
            line = [in_units(p["weight_kg"], u) for p in way["points"]]
            fat = [p["body_fat"] for p in way["points"] if p.get("body_fat") is not None]
            return {
                "kcal": way["intake"],
                "points": line,
                "fat": fat or None,
                "stopped": way["floor_reached"],
            }

        out["projection"] = {
            "weeks": weeks,
            "goal": target["goal"],
            "target": path(None),
            "logged": path(average) if average else None,
        }
        return out

    @bp.get("/macros/progress")
    @need_token
    def macros_progress():
        return jsonify(progress_json())

    @bp.post("/macros/weight")
    @need_token
    def macros_weight():
        raw = form_data().get("weight")
        if nutrition.log_weight(db, owner_key(), raw, units(), late_day()) is None:
            return err(400, "invalid", "Enter your weight as a number.")
        return jsonify(progress_json()), 201

    @bp.delete("/macros/weight/<day>")
    @need_token
    def macros_weight_delete(day):
        if not nutrition.delete_weight(db, owner_key(), day):
            return err(404, "not_found", "Nothing was weighed that day.")
        return jsonify(progress_json())

    def calculator_json(profile: Optional[dict]) -> dict:
        """The calculator's questions and this caller's answers (null: not filled in yet)."""
        options = {
            "sexes": [{"key": k, "label": v} for k, v in mx.SEXES.items()],
            "activity": [
                {"key": k, "label": v["label"], "hint": v["hint"]} for k, v in mx.ACTIVITY.items()
            ],
            "goals": [
                {"key": k, "label": v["label"], "hint": v["hint"]} for k, v in mx.GOALS.items()
            ],
        }
        if not profile:
            return {"options": options, "profile": None, "targets": None}
        feet, inches = mx.cm_to_ft_in(profile["height_cm"])
        keep = ("units", "sex", "age", "activity", "goal", "height_cm", "weight_kg")
        answers = {k: profile.get(k) for k in keep}
        answers.update(
            height_ft=feet,
            height_in=inches,
            weight_lb=round(mx.kg_to_lb(profile["weight_kg"]), 1),
        )
        t = mx.targets(profile)
        shown = {k: t[k] for k in (*mx.MACRO_KEYS, "goal", "custom", "tdee")}
        shown["adjusted"] = profile.get("burn_adjust") or 0
        shown["calculated"] = t.get("calculated") or {k: t[k] for k in mx.MACRO_KEYS}
        # each goal's own, side by side ("Your numbers")
        numbers = {
            key: dict({k: one[k] for k in mx.MACRO_KEYS}, custom=bool(one.get("custom")))
            for key, one in mx.all_targets(profile).items()
        }
        return {"options": options, "profile": answers, "targets": shown, "all": numbers}

    def my_macros() -> Optional[dict]:
        key = owner_key()
        return db.macro_profiles.find_one({"viewer_id": key}) if key else None

    def field_errors(errors: Dict[str, str]):
        first = next(iter(errors.values()))
        return jsonify({"error": {"code": "invalid", "message": first, "fields": errors}}), 400

    @bp.route("/macros/profile", methods=["GET", "POST"])
    @need_token
    def macros_profile():
        if request.method == "GET":
            return jsonify(calculator_json(my_macros()))
        profile, errors = mx.parse_profile(form_data())
        if errors:
            return field_errors(errors)
        day = nutrition.local_today(form_data().get("date") or "")
        return jsonify(calculator_json(nutrition.save_profile(db, owner_key(), profile, day)))

    @bp.post("/macros/targets")
    @need_token
    def macros_targets():
        """{goal} switches cut / maintain / bulk; {kcal, protein, carbs, fat} sets today's
        goal's targets by hand; {reset: true} goes back to the calculated ones."""
        profile, form = my_macros(), form_data()
        if not profile:
            return err(409, "no_profile", "Fill in the calculator first.")
        goal = form.get("goal") if form.get("goal") in mx.GOALS else profile.get("goal")
        goal, day = goal or "maintain", dt.date.fromisoformat(phone_day())
        if goal != profile.get("goal"):
            nutrition.save_goal(db, owner_key(), goal, day)
        if form.get("reset"):
            nutrition.save_targets(db, owner_key(), goal, None, day)
        elif any(k in form for k in mx.MACRO_KEYS):
            values, errors = mx.parse_custom_targets(form)
            if errors:
                return field_errors(errors)
            nutrition.save_targets(db, owner_key(), goal, values, day)
        return jsonify(calculator_json(my_macros()))

    @bp.post("/macros/check")
    @need_token
    def macros_check():
        """The weekly check: {use: <its adjust>}, {keep: true} or {forget: true}."""
        key, day, form = owner_key(), dt.date.fromisoformat(phone_day()), form_data()
        if not my_macros():
            return err(409, "no_profile", "Fill in the calculator first.")
        if form.get("forget"):
            nutrition.forget_check(db, key, day)
        elif not nutrition.answer_check(db, key, day, form.get("use")):
            return err(409, "changed", "Your weight log changed since then. Have another look.")
        return jsonify(calculator_json(my_macros()))

    def looked_up(ask: Callable[[], object]):
        try:
            return jsonify(ask())
        except foods.LookupFailed as e:
            status = {"invalid": 400, "not_found": 404}.get(e.code, 503)
            return err(status, e.code, e.message, name=e.name)

    @bp.get("/foods")
    @need_token
    def foods_by_name():
        q = request.args.get("q") or ""
        return looked_up(lambda: food_lists.search(q, owner_key()))

    @bp.get("/foods/barcode/<code>")
    @need_token
    def food_by_barcode(code):
        kind = request.args.get("type") or ""
        return looked_up(lambda: {"food": food_lists.barcode(code, owner_key(), kind)})

    @bp.post("/macros/log")
    @need_token
    def macros_log():
        key = owner_key()
        entry, problem = nutrition.food_entry(form_data())
        if problem == nutrition.NO_RECIPE:
            return err(404, "not_found", "No recipe by that name.")
        if problem:
            return err(400, "invalid", problem)
        doc = dict(entry, viewer_id=key, date=late_day(), created_at=now())
        # Sent again because the answer got lost: the entry from the first time.
        client_id = str(form_data().get("client_id") or "")[:64]
        if client_id:
            old = db.food_log.find_one(
                {"viewer_id": key, "date": doc["date"], "client_id": client_id}
            )
            if old:
                return jsonify(dict(entry_json(old), date=old["date"]))
            doc["client_id"] = client_id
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
