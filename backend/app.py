# app.py
from __future__ import annotations

import datetime
import difflib
import gzip
import hashlib
import hmac
import logging
import os
import re
import secrets
import threading
import uuid
from collections import Counter
from logging.handlers import RotatingFileHandler
from time import monotonic, perf_counter
from typing import Callable, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlparse, urlsplit
from xml.sax.saxutils import escape as xml_escape

import api
import app_links
import apple_login
import assets
import bodyglyphs
import bodymap
import coach
import content_admin
import crashes
import curation
import feedback
import foods
import google_login
import howto
import library_cache
import mailer
import musclecard
import next_up
import nutrition
import onboarding
import one_search
import own_programs
import own_routes
import passwords
import people
import perf
import pictures
import popularity
import program_content
import progression
import pwa
import robots
import room
import second_lock
import session_builder as sb
import session_content
import share_cards
import social_login
import sources
import startup
import taxonomy as tx
import training as tr
import training_routes
import uploads
from bson.objectid import ObjectId
from bson.regex import Regex
from dotenv import load_dotenv
from favorites import Favorites
from flask import (
    Flask,
    abort,
    flash,
    g,
    has_app_context,
    jsonify,
    make_response,
    redirect,
    render_template,
    render_template_string,
    request,
    session,
    url_for,
)
from flask.sessions import SecureCookieSessionInterface
from flask_compress import Compress
from flask_login import (
    LoginManager,
    UserMixin,
    current_user,
    login_required,
    login_user,
    logout_user,
)
from flask_wtf.csrf import CSRFProtect, generate_csrf
from jinja2 import TemplateNotFound
from pymongo import ASCENDING, MongoClient, ReturnDocument
from pymongo.errors import ConnectionFailure, PyMongoError
from werkzeug.security import check_password_hash, generate_password_hash

# -----------------------------------------------------------------------------
# Config / DB
# -----------------------------------------------------------------------------
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BACKEND_DIR = os.path.dirname(__file__)

# In local development, prefer values from checked-in/local dotenv files.
# In hosted envs, keep platform-provided environment vars as source of truth.
DOTENV_OVERRIDE = not bool(os.getenv("RENDER"))
for _dotenv_path in (os.path.join(ROOT_DIR, ".env"), os.path.join(BACKEND_DIR, ".env")):
    if os.path.exists(_dotenv_path):
        load_dotenv(_dotenv_path, override=DOTENV_OVERRIDE)

MONGO_URI = os.environ.get("MONGO_URI") or "mongodb://localhost:27017/NFG"
MONGO_DB = os.environ.get("MONGO_DB")  # optional override to align with seed.py
MONGO_URI_LOCAL = os.environ.get("MONGO_URI_LOCAL") or "mongodb://localhost:27017/NFG"
DEV_SECRET_KEY = "dev-secret"
SECRET_KEY = os.environ.get("SECRET_KEY", DEV_SECRET_KEY)

# Render sets RENDER=true. Anything hosted gets strict config rules below.
IS_HOSTED = bool(os.getenv("RENDER"))

# The name people see. Internal names (repo, DB, nfg_* cookies, nfg- CSS) stay as they are.
APP_NAME = (os.getenv("APP_NAME") or "Qiltsim").strip() or "Qiltsim"
# The public domain (e.g. qiltsim.com). When set, the onrender.com address and www
# redirect here, and links in emails and the sitemap use it. Empty = no redirect.
CANONICAL_HOST = (os.getenv("CANONICAL_HOST") or "").strip().lower()
# Email needs a Resend key on a hosted site; locally, messages go to the log instead.
MAIL_ENABLED = mailer.configured() or not IS_HOSTED

app = Flask(__name__)
app.secret_key = SECRET_KEY

# Local Docker only (docker-compose sets DEV_RELOAD=1; Render never does): re-read
# templates when they change, so pulled code and the live CSS can't get out of step.
DEV_RELOAD = os.getenv("DEV_RELOAD") == "1" and not IS_HOSTED
if DEV_RELOAD:
    app.config["TEMPLATES_AUTO_RELOAD"] = True


def _is_public_file() -> bool:
    """CSS, scripts, images and uploads: the same file for everyone."""
    return request.path.startswith(("/static/", uploads.URL, share_cards.URL))


class _SessionInterface(SecureCookieSessionInterface):
    """Public files never carry the sign-in cookie (nor "Vary: Cookie"). Cloudflare never
    stores a reply that sets a cookie, so without this every CSS, script and image for a
    signed-in member went all the way to the server instead of a nearby Cloudflare city."""

    def save_session(self, app, session, response):
        if _is_public_file() or g.get("no_cookies"):
            return None
        return super().save_session(app, session, response)


app.session_interface = _SessionInterface()

# Safer cookies in hosted envs (Render sets RENDER=true)
if IS_HOSTED:
    app.config.update(
        SESSION_COOKIE_SECURE=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )


def _resolve_db_for_client(mongo_client: MongoClient, mongo_uri: str):
    """Pick DB name from override, URI default, or fallback to NFG."""
    if MONGO_DB:
        return mongo_client[MONGO_DB]

    uri_tail = mongo_uri.split("://", 1)[-1]
    has_db_in_uri = "/" in uri_tail
    if has_db_in_uri:
        try:
            return mongo_client.get_default_database()
        except Exception:
            return mongo_client["NFG"]
    return mongo_client["NFG"]


def _resolve_client_and_db() -> Tuple[MongoClient, object, str, Optional[Exception]]:
    candidates = [MONGO_URI]
    if "://mongo" in MONGO_URI and MONGO_URI_LOCAL not in candidates:
        candidates.append(MONGO_URI_LOCAL)

    first = None
    last_error: Optional[Exception] = None
    for uri in candidates:
        # Compressed: the database plan counts every byte that travels (library_cache.py).
        # Its "are you there?" calls count too, to three servers from every worker: every
        # 30 seconds instead of 10. A change of server is still told right away.
        c = MongoClient(
            uri,
            serverSelectionTimeoutMS=1500,
            compressors="zlib",
            heartbeatFrequencyMS=30_000,
        )
        first = first or c
        try:
            c.admin.command("ping")
            return c, _resolve_db_for_client(c, uri), uri, None
        except Exception as e:
            last_error = e

    # Nobody answers: keep the real address anyway. Pages say so (error_pages.py), and the
    # same client finds the database again when it is back.
    return first, _resolve_db_for_client(first, MONGO_URI), MONGO_URI, last_error


# Time every database call per request (Server-Timing header, log line, Admin → Speed).
# Must run before the client below is created.
perf.install()
client, db, ACTIVE_MONGO_URI, MONGO_CONNECT_ERROR = _resolve_client_and_db()
startup.database_up = MONGO_CONNECT_ERROR is None
perf.register(app)

# -----------------------------------------------------------------------------
# Logging
# -----------------------------------------------------------------------------
LOG_DIR = os.path.join(app.root_path, "instance", "logs")
os.makedirs(LOG_DIR, exist_ok=True)
log_path = os.path.join(LOG_DIR, "app.log")

file_handler = RotatingFileHandler(log_path, maxBytes=1_000_000, backupCount=3)
file_handler.setFormatter(
    logging.Formatter("[%(asctime)s] %(levelname)s in %(module)s: %(message)s")
)
file_handler.setLevel(logging.INFO)

app.logger.addHandler(file_handler)
app.logger.setLevel(logging.INFO)
app.logger.info("App startup")
app.logger.info("MongoDB connection configured (db=%s)", db.name)
if MONGO_CONNECT_ERROR:
    app.logger.warning("Mongo ping failed on startup: %s", MONGO_CONNECT_ERROR)

# -----------------------------------------------------------------------------
# Helpers (general)
# -----------------------------------------------------------------------------


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")


def _split_list(text: str) -> List[str]:
    if not text:
        return []
    return [p.strip() for p in re.split(r"[\n,]+", text) if p.strip()]


def _clean_text(raw: Optional[str]) -> str:
    return re.sub(r"\s+", " ", (raw or "").strip())


def _taxonomy_key(raw: Optional[str]) -> str:
    return re.sub(r"[^a-z0-9]+", "", _norm_choice(raw))


_YT_PAT = re.compile(
    r"(?:youtu\.be/|youtube\.com/(?:watch\?v=|embed/|shorts/))?([A-Za-z0-9_-]{11})"
)


def _extract_youtube_id(val: Optional[str]) -> Optional[str]:
    if not val:
        return None
    m = _YT_PAT.search(val.strip())
    return m.group(1) if m else val.strip()


SEARCH_MAX_LEN = 80


def _clean_search_query(raw: Optional[str]) -> str:
    return (raw or "").strip()[:SEARCH_MAX_LEN]


# -----------------------------------------------------------------------------
# Pictures from the admin's forms (kept by uploads.py)
# -----------------------------------------------------------------------------
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024  # 10 MB


def _collect_ordered_images_from_form(req) -> List[str]:
    ordered: List[str] = []
    for i in range(1, 9):
        up = req.files.get(f"img{i}_file") or req.files.get(f"image_file_{i}")
        if up and getattr(up, "filename", ""):
            saved = uploads.save(db, up)
            if saved:
                ordered.append(saved)
                continue

        url = (req.form.get(f"img{i}_url") or req.form.get(f"image_url_{i}") or "").strip()
        if url:
            ordered.append(url)

    if not ordered:
        legacy = _split_list(req.form.get("images", ""))
        ordered = legacy
    return ordered


def _collect_muscle_image_from_form(req) -> Optional[str]:
    up = req.files.get("muscle_image_file")
    if up and getattr(up, "filename", ""):
        saved = uploads.save(db, up)
        if saved:
            return saved

    url = (req.form.get("muscle_image_url") or req.form.get("muscle_image") or "").strip()
    return url or None


# -----------------------------------------------------------------------------
# Request timing / caching logs
# -----------------------------------------------------------------------------
@app.before_request
def _start_timer():
    g._t0 = perf_counter()


def _redirect_host(host: str) -> bool:
    """Hosts that should send visitors on to CANONICAL_HOST (never the health check's)."""
    host = (host or "").split(":", 1)[0].lower()
    if not CANONICAL_HOST or host == CANONICAL_HOST:
        return False
    return host == f"www.{CANONICAL_HOST}" or host.endswith(".onrender.com")


@app.before_request
def _to_canonical_host():
    if request.method not in ("GET", "HEAD") or request.path == "/healthz":
        return None
    if not _redirect_host(request.host):
        return None
    # request.url is already percent-encoded; swap only the scheme and host.
    target = urlsplit(request.url)._replace(scheme="https", netloc=CANONICAL_HOST).geturl()
    return redirect(target, code=301)


def _public_url(endpoint: str, **values) -> str:
    """Absolute URL for emails and the sitemap: the canonical domain when one is set."""
    path = url_for(endpoint, **values)
    if CANONICAL_HOST:
        return f"https://{CANONICAL_HOST}{path}"
    if IS_HOSTED:
        # Never trust the request's Host header for links that leave the site
        # (a forged Host would put someone else's domain in a reset email).
        hosted = (os.getenv("RENDER_EXTERNAL_HOSTNAME") or "").strip().lower()
        if hosted:
            return f"https://{hosted}{path}"
    return f"{request.scheme}://{request.host}{path}"


@app.before_request
def _ensure_viewer_id():
    viewer_id = (request.cookies.get("nfg_vid") or "").strip()
    if not viewer_id and not _is_public_file():  # the page sets it, not its files
        viewer_id = uuid.uuid4().hex
        g._set_viewer_id = viewer_id
    g.viewer_id = viewer_id


@app.before_request
def _guard_admin_pages():
    if not request.path.startswith("/admin"):
        return None

    if not getattr(current_user, "is_authenticated", False):
        return login_manager.unauthorized()

    if not getattr(current_user, "is_admin", False):
        abort(403)
    locked = admin_lock.guard()
    if locked:
        return locked
    # A mistyped address is a page that isn't there, not an error.
    for name, value in (request.view_args or {}).items():
        if (name == "id" or name.endswith("_id")) and not ObjectId.is_valid(str(value)):
            abort(404)
    return None


@app.after_request
def _log_request(resp):
    try:
        dt = (perf_counter() - getattr(g, "_t0", perf_counter())) * 1000.0

        db_ms, db_n = perf.db_stats()
        app.logger.info(
            "REQ %s %s %s %s %.1fms db=%.0fms/%dq UA=%s",
            request.method,
            request.path,
            resp.status_code,
            request.headers.get("X-Forwarded-For", request.remote_addr),
            dt,
            db_ms,
            db_n,
            request.headers.get("User-Agent", "")[:120],
        )
    except Exception:
        pass

    if g.get("no_cookies"):  # Apple's answer, sent here without ours (social_login.py)
        return resp
    viewer_to_set = getattr(g, "_set_viewer_id", None)
    if viewer_to_set:
        resp.set_cookie(
            "nfg_vid",
            viewer_to_set,
            max_age=60 * 60 * 24 * 365 * 2,  # 2 years
            samesite="Lax",
            secure=IS_HOSTED,
            httponly=True,
        )
    for cookie, value in (
        (ENV_COOKIE, getattr(g, "_set_env", None)),
        (LEVEL_COOKIE, getattr(g, "_set_level", None)),
        (onboarding.GOAL_COOKIE, getattr(g, "_set_goal", None)),
        (onboarding.DONE_COOKIE, getattr(g, "_set_onboarded", None)),
    ):
        if value:
            resp.set_cookie(
                cookie,
                value,
                max_age=60 * 60 * 24 * 365,
                samesite="Lax",
                secure=IS_HOSTED,
                httponly=True,
            )
    _set_theme_cookie(resp, getattr(g, "_apply_theme", None))
    _sync_training_profile()
    return resp


def _member_oid() -> Optional[ObjectId]:
    """The signed-in member's user id (None for guests and the backup admin login)."""
    if not getattr(current_user, "is_authenticated", False) or not getattr(
        current_user, "is_member", False
    ):
        return None
    oid = getattr(current_user, "user_oid", None)
    return ObjectId(oid) if oid and ObjectId.is_valid(str(oid)) else None


def _sync_training_profile() -> None:
    """A member's level / setting / goal follow the account: whenever this request
    changed one (sessions, programs, the account page, /start), save it on the user."""
    if getattr(g, "_profile_from_account", False):
        return
    fields = {
        key: value
        for key, value in (
            ("level", getattr(g, "_set_level", None)),
            ("env", getattr(g, "_set_env", None)),
            ("goal", getattr(g, "_set_goal", None)),
            ("theme", getattr(g, "_set_theme", None)),
        )
        if value
    }
    if not fields:
        return
    try:
        oid = _member_oid()
        if oid is None:
            return
        update = {f"training_profile.{k}": v for k, v in fields.items()}
        update["training_profile.updated_at"] = datetime.datetime.utcnow()
        db.users.update_one({"_id": oid}, {"$set": update})
    except Exception as e:  # a preference is never worth a failed page
        app.logger.warning("training profile sync failed: %s", type(e).__name__)


def _linked_version(path: str) -> str:
    """The ?v= this server puts on links to a static file."""
    if path.startswith(f"/static/{assets.BOOTSTRAP_DIR}/"):
        return assets.BOOTSTRAP_V
    if path.startswith("/static/img/body/") and ".." not in path:
        return _drawing_version(path[len("/static/") :]) or ASSET_VERSION
    return ASSET_VERSION


_DRAWINGS: Dict[str, str] = {}


def _drawing_version(rel: str) -> str:
    """The ?v= of a drawing (img/body), made from what's in the file ("" if there is none).
    It changes only when the picture does: a phone keeps a picture for a year without asking
    again, and shows a redrawn one at once."""
    if rel not in _DRAWINGS:
        file = os.path.join(app.static_folder, rel)
        if not os.path.isfile(file):
            return ""
        with open(file, "rb") as f:
            _DRAWINGS[rel] = hashlib.sha256(f.read()).hexdigest()[:10]
    return _DRAWINGS[rel]


def _still_picture(w: dict, big: bool = False) -> str:
    """The file in img/body of someone doing the exercise ("" if there is none)."""
    return pictures.still(w.get("slug") or "", lambda n: _drawing_version(f"img/body/{n}"), big)


_HEX = re.compile(r"#[0-9a-fA-F]{6}")
WASH_GOLD = ("#ffcf76", "#4a2c0b")


@app.template_global()
def wash_tints(color: str = "") -> Tuple[str, str]:
    """The colored top of a page in light and dark (base.html): a tint of a color from our
    own lists (a muscle, a day, a meal), or the gold. Plain hex, not color-mix: the phone's
    own bar (theme-color) is painted with it too."""
    if not _HEX.fullmatch(color or ""):
        return WASH_GOLD
    rgb = [int(color[i : i + 2], 16) for i in (1, 3, 5)]
    light = [round(0.32 * c + 0.68 * 255) for c in rgb]
    dark = [round(0.24 * c + 0.03 * 255 + 0.73 * page) for c, page in zip(rgb, (16, 17, 18))]
    return "#%02x%02x%02x" % tuple(light), "#%02x%02x%02x" % tuple(dark)


@app.template_global()
def drawing_url(rel: str) -> str:
    """The address of a drawing in static/img/body."""
    rel = f"img/body/{rel}"
    return url_for("static", filename=rel, v=_drawing_version(rel) or None)


@app.after_request
def _security_headers(resp):
    # A Content-Security-Policy is deferred until inline scripts move out of
    # base.html; these headers are safe with the current templates.
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    if IS_HOSTED:
        resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
    # Versioned static links (?v=<commit>) change on every deploy, so they can be
    # cached for a year (by the browser and by Cloudflare); unversioned files keep the
    # default revalidation. Only the version this server links to gets the year: while a
    # deploy switches over, an old server asked for the new ?v= must not let Cloudflare
    # keep its old file under the new name for everyone.
    if request.path.startswith("/static/") and request.args.get("v") and not DEV_RELOAD:
        current = request.args.get("v") == _linked_version(request.path)
        if current and resp.status_code in (200, 304):
            resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        else:
            resp.headers["Cache-Control"] = "no-cache"
    elif request.path.startswith("/static/fonts/") and resp.status_code in (200, 304):
        # A new font is a new file name (app.css): never asked for again.
        resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    elif request.path.startswith("/static/img/") and resp.status_code == 200 and not DEV_RELOAD:
        # Placeholders, icons and brand files change rarely: a day in the browser,
        # then revalidate (ETags are on), with stale-while-revalidate for snappiness.
        resp.headers["Cache-Control"] = "public, max-age=86400, stale-while-revalidate=604800"
    return resp


# Form tokens last as long as the sign-in (not an hour): a set logged with no signal is
# sent later from the same page, and an installed app can stay open for a long time.
app.config.setdefault("WTF_CSRF_TIME_LIMIT", None)
csrf = CSRFProtect(app)

# Stay signed in for 30 days (sliding), also in the installed app, where closing the app
# can end a browser session. The backup admin login (/login) keeps a browser-session
# cookie. A password reset still signs every device out (auth_gen in the session id).
app.config["PERMANENT_SESSION_LIFETIME"] = datetime.timedelta(days=30)


@app.after_request
def _session_lifetime(resp):
    # After the request, so signing in / out on this very request counts.
    if request.path.startswith("/static/") or getattr(g, "api", False) or g.get("no_cookies"):
        return resp  # the app API is cookie-free
    keep = getattr(current_user, "role", None) != "admin"
    if session.permanent != keep:
        session.permanent = keep
    return resp


# Compress text responses (HTML, CSS, JS, SVG, JSON). app.css alone goes from ~90 KB
# to ~15 KB; Render's proxy does not compress on our behalf.
app.config.setdefault(
    "COMPRESS_MIMETYPES",
    [
        "text/html",
        "text/css",
        "text/plain",
        "text/xml",
        "application/json",
        "application/javascript",
        "text/javascript",  # what Python 3.12+ calls .js files (Bootstrap's bundle)
        "application/manifest+json",
        "image/svg+xml",
    ],
)
app.config.setdefault("COMPRESS_MIN_SIZE", 1024)
app.config.setdefault("COMPRESS_LEVEL", 6)
app.config.setdefault("COMPRESS_BR_LEVEL", 5)
Compress(app)

# -----------------------------------------------------------------------------
# Auth (admin + members)
# -----------------------------------------------------------------------------
ADMIN_USERNAME = (os.getenv("ADMIN_USERNAME", "admin") or "admin").strip()
# Plaintext admin passwords are a local-development convenience only. "changeme" is the
# default solely when running locally with nothing configured; hosted envs never use it.
_ADMIN_PASSWORD_ENV = os.getenv("ADMIN_PASSWORD")
if _ADMIN_PASSWORD_ENV is None and not IS_HOSTED:
    ADMIN_PASSWORD = "changeme"
else:
    ADMIN_PASSWORD = (_ADMIN_PASSWORD_ENV or "").strip()
ADMIN_PASSWORD_HASH = (os.getenv("ADMIN_PASSWORD_HASH", "") or "").strip().strip('"').strip("'")

# Support Docker env_file escaping styles:
# - raw hash: scrypt:...$salt$digest
# - escaped hash for Compose files: scrypt:...$$salt$$digest
if "$$" in ADMIN_PASSWORD_HASH:
    ADMIN_PASSWORD_HASH = ADMIN_PASSWORD_HASH.replace("$$", "$")

if ADMIN_PASSWORD_HASH and ADMIN_PASSWORD_HASH.count("$") < 2:
    app.logger.warning(
        "ADMIN_PASSWORD_HASH appears malformed/truncated (contains %s '$'). "
        "If using Docker env_file, quote the hash value in .env to avoid interpolation issues.",
        ADMIN_PASSWORD_HASH.count("$"),
    )


# Member accounts with admin rights: anyone signed in with their normal account whose email
# is listed here (comma-separated, Render env) can open /admin too, keeping their own
# workouts and progress, and a forgotten password is reset by email. The username/password
# admin login above (/login) stays as a backup. Only list an email that already has an
# account: sign-up doesn't verify email ownership.
def _parse_admin_emails(raw: Optional[str]) -> frozenset:
    return frozenset(e.strip().lower() for e in (raw or "").split(",") if e.strip())


ADMIN_EMAILS = _parse_admin_emails(os.getenv("ADMIN_EMAILS"))


def _is_admin_email(email) -> bool:
    return bool(email) and str(email).strip().lower() in ADMIN_EMAILS


def _hosted_config_problems(
    is_hosted: bool, secret_key: str, admin_password_hash: str
) -> List[str]:
    """Return config problems that make a hosted deployment unsafe to start."""
    if not is_hosted:
        return []
    problems = []
    if not secret_key or secret_key == DEV_SECRET_KEY:
        problems.append("SECRET_KEY is missing or uses the development fallback")
    if not admin_password_hash:
        problems.append("ADMIN_PASSWORD_HASH is not set (plaintext admin passwords are disabled)")
    return problems


_CONFIG_PROBLEMS = _hosted_config_problems(IS_HOSTED, SECRET_KEY, ADMIN_PASSWORD_HASH)
if _CONFIG_PROBLEMS:
    # Fail fast: refusing to boot keeps the previous Render deploy serving traffic
    # instead of running production with forgeable sessions or an open admin.
    for _problem in _CONFIG_PROBLEMS:
        app.logger.critical("Unsafe hosted configuration: %s", _problem)
    raise RuntimeError("Unsafe hosted configuration: " + "; ".join(_CONFIG_PROBLEMS))

if not IS_HOSTED and not ADMIN_PASSWORD_HASH and ADMIN_PASSWORD == "changeme":
    app.logger.warning("Local admin login is using the default password 'changeme'.")

login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "Please sign in to access Admin."
login_manager.login_message_category = "warning"


class User(UserMixin):
    def __init__(
        self,
        user_id: str,
        role: str = "member",
        user_oid: Optional[str] = None,
        username: Optional[str] = None,
        admin: bool = False,
    ):
        self.id = user_id
        self.role = role  # "admin" = the backup /login identity, "member" = an account
        self.user_oid = user_oid
        self.username = username
        self.admin = admin  # a member whose email is in ADMIN_EMAILS

    @property
    def is_admin(self) -> bool:
        """May open /admin and see drafts. Use is_member for "has an account"."""
        return self.role == "admin" or self.admin

    @property
    def is_member(self) -> bool:
        return self.role == "member"


@login_manager.user_loader
def load_user(user_id):
    if user_id == "admin":
        return User("admin", role="admin")

    if (user_id or "").startswith("member:"):
        # "member:<id>" or "member:<id>:<auth_gen>". auth_gen goes up when the
        # password is reset, which signs out every older session.
        parts = user_id.split(":")
        oid = parts[1] if len(parts) > 1 else ""
        gen = parts[2] if len(parts) > 2 else "0"
        try:
            doc = db.users.find_one({"_id": ObjectId(oid), "active": {"$ne": False}})
        except Exception:
            doc = None
        if doc and str(int(doc.get("auth_gen") or 0)) == gen:
            return User(
                user_id,
                role="member",
                user_oid=str(doc.get("_id")),
                username=doc.get("username"),
                admin=_is_admin_email(doc.get("email_lower") or doc.get("email")),
            )
    return None


def _member_login_id(doc) -> str:
    gen = int(doc.get("auth_gen") or 0)
    return f"member:{doc['_id']}" + (f":{gen}" if gen else "")


def _check_admin_credentials(username: str, password: str) -> bool:
    submitted_username = (username or "").strip()
    submitted_password = password or ""

    if not submitted_username or not submitted_password:
        return False

    if submitted_username.lower() != ADMIN_USERNAME.lower():
        return False

    # When a hash is configured it is the only accepted credential. There is
    # deliberately no plaintext fallback after a failed hash check.
    if ADMIN_PASSWORD_HASH:
        try:
            return check_password_hash(ADMIN_PASSWORD_HASH, submitted_password)
        except (ValueError, TypeError):
            app.logger.error("ADMIN_PASSWORD_HASH is malformed; admin login is disabled.")
            return False

    if IS_HOSTED or not ADMIN_PASSWORD:
        return False
    return hmac.compare_digest(submitted_password, ADMIN_PASSWORD)


def _member_owner_key() -> Optional[str]:
    if not getattr(current_user, "is_authenticated", False):
        return None
    if not getattr(current_user, "is_member", False):  # the backup admin login has no data
        return None
    oid = getattr(current_user, "user_oid", None)
    if not oid:
        return None
    return f"user:{oid}"


def _progress_owner_key() -> str:
    return _member_owner_key() or _viewer_id()


def _is_safe_local_path(target: Optional[str]) -> bool:
    """True only for same-site paths like "/programs?x=1".

    Rejects protocol-relative ("//evil.com"), backslash ("/\\evil.com") and
    control-character tricks that browsers normalise into off-site URLs.
    """
    if not target or not target.startswith("/") or target.startswith("//"):
        return False
    if "\\" in target or any(ord(ch) < 32 or ord(ch) == 127 for ch in target):
        return False
    parsed = urlparse(target)
    return not parsed.scheme and not parsed.netloc


def _safe_next_url(default_endpoint: str = "home") -> str:
    nxt = (request.args.get("next") or request.form.get("next") or "").strip()
    if _is_safe_local_path(nxt):
        return nxt
    return url_for(default_endpoint)


def _migrate_guest_state_to_member(guest_viewer_id: str, member_key: str) -> None:
    guest = (guest_viewer_id or "").strip()
    if not guest or guest == member_key:
        return

    nutrition.migrate_guest(db, guest, member_key)
    training_routes.migrate_guest(db, guest, member_key)
    own_routes.migrate_guest(db, guest, member_key)
    db.feedback.update_many({"viewer_id": guest}, {"$set": {"viewer_id": member_key}})

    guest_favs = list(db.program_favorites.find({"viewer_id": guest}))
    for row in guest_favs:
        slug = (row.get("program_slug") or "").strip()
        if not slug:
            continue
        db.program_favorites.update_one(
            {"viewer_id": member_key, "program_slug": slug},
            {"$setOnInsert": {"created_at": row.get("created_at") or datetime.datetime.utcnow()}},
            upsert=True,
        )
    db.program_favorites.delete_many({"viewer_id": guest})

    guest_progress = list(db.program_day_progress.find({"viewer_id": guest}))
    for row in guest_progress:
        track_slug = (row.get("track_slug") or "").strip()
        week_number = row.get("week_number")
        day_key = (row.get("day_key") or "").strip()
        if not track_slug or not day_key or not week_number:
            continue

        db.program_day_progress.update_one(
            {
                "viewer_id": member_key,
                "track_slug": track_slug,
                "week_number": week_number,
                "day_key": day_key,
            },
            {
                "$set": {
                    "completed_at": row.get("completed_at") or datetime.datetime.utcnow(),
                    "hub_slug": row.get("hub_slug"),
                    "level": row.get("level"),
                    "env": row.get("env"),
                    **{k: row[k] for k in ("via", "local_date") if row.get(k)},
                }
            },
            upsert=True,
        )
    db.program_day_progress.delete_many({"viewer_id": guest})

    guest_week_progress = list(db.program_week_progress.find({"viewer_id": guest}))
    for row in guest_week_progress:
        track_slug = (row.get("track_slug") or "").strip()
        week_number = row.get("week_number")
        if not track_slug or not week_number:
            continue

        db.program_week_progress.update_one(
            {
                "viewer_id": member_key,
                "track_slug": track_slug,
                "week_number": week_number,
            },
            {
                "$set": {
                    "completed_at": row.get("completed_at") or datetime.datetime.utcnow(),
                    "hub_slug": row.get("hub_slug"),
                    "level": row.get("level"),
                    "env": row.get("env"),
                }
            },
            upsert=True,
        )
    db.program_week_progress.delete_many({"viewer_id": guest})

    for row in list(db.favorites.find({"viewer_id": guest})):
        if not row.get("item_type") or not row.get("item_slug"):
            continue
        db.favorites.update_one(
            {
                "viewer_id": member_key,
                "item_type": row["item_type"],
                "item_slug": row["item_slug"],
            },
            {"$setOnInsert": {k: row[k] for k in ("created_at", "info") if row.get(k)}},
            upsert=True,
        )
    db.favorites.delete_many({"viewer_id": guest})

    # Swapped exercises: the member's own picks win where both changed the same session.
    for row in list(db.session_swaps.find({"viewer_id": guest})):
        db.session_swaps.update_one(
            {"viewer_id": member_key, "list": row.get("list")},
            {"$setOnInsert": {k: row.get(k) for k in ("swaps", "order", "updated_at")}},
            upsert=True,
        )
    db.session_swaps.delete_many({"viewer_id": guest})


# Failed logins are stored in Mongo (TTL-expired) so every Gunicorn worker and
# every restart share the same counters.
LOGIN_FAIL_LIMIT = 5
LOGIN_FAIL_WINDOW_SEC = 15 * 60


def _visitor() -> Tuple[str, bool]:
    """Who's reading, for the pace robots are held to (robots.py), and if we know them."""
    cookie = request.cookies.get("nfg_vid") or request.cookies.get("session")
    if cookie:
        return cookie, True
    # Cloudflare stands in front of Render and writes this one itself. A home has many IPv6
    # addresses, so those count as one.
    ip = request.headers.get("CF-Connecting-IP") or _client_ip()
    return ":".join(ip.split(":")[:4]) if ":" in ip else ip, False


reading_pace = robots.register(app, visitor=_visitor, on=IS_HOSTED)


def _client_ip() -> str:
    # NOTE: the left-most X-Forwarded-For entry is client-supplied and can be
    # spoofed. Kept as-is until Render's proxy chain is confirmed.
    fwd = request.headers.get("X-Forwarded-For", "")
    return fwd.split(",")[0].strip() if fwd else (request.remote_addr or "unknown")


def _login_throttle_key(scope: str) -> str:
    return f"{scope}:{_client_ip()}"


def _allowed_login_attempt(key: str) -> bool:
    since = datetime.datetime.utcnow() - datetime.timedelta(seconds=LOGIN_FAIL_WINDOW_SEC)
    try:
        failures = db.login_failures.count_documents({"key": key, "at": {"$gte": since}})
    except PyMongoError as e:
        app.logger.warning("Login throttle check failed open: %s", e)
        return True
    return failures < LOGIN_FAIL_LIMIT


def _record_failed_login(key: str) -> None:
    try:
        db.login_failures.insert_one({"key": key, "at": datetime.datetime.utcnow()})
    except PyMongoError as e:
        app.logger.warning("Could not record failed login: %s", e)


def _clear_failed_logins(key: str) -> None:
    try:
        db.login_failures.delete_many({"key": key})
    except PyMongoError as e:
        app.logger.warning("Could not clear failed logins: %s", e)


# -----------------------------------------------------------------------------
# Canonical lists (static)
# -----------------------------------------------------------------------------
WORKOUT_LEVELS = ["Beginner", "Intermediate", "Advanced"]

DEFAULT_WORKOUT_STYLES = [
    "BodyWeight",
    "Barbell",
    "Dumbbell",
    "Kettlebell",
    "Resistance Bands",
    "Machines",
    "Calisthenics",
    "Cardio/Endurance",
    "Plyometric/Explosive",
    "CrossFit/Functional",
    "Yoga/Mobility",
]

BODY_PARTS_MASTER = [
    "Chest",
    "Back",
    "Lats",
    "Shoulders",
    "Arms",
    "Biceps",
    "Triceps",
    "Forearms",
    "Core",
    "Abs",
    "Obliques",
    "Lower Back",
    "Upper Back",
    "Legs",
    "Quads",
    "Hamstrings",
    "Glutes",
    "Calves",
    "Hips",
    "Full Body",
    "Neck",
]

FEATURED_BODY_PARTS = ["Chest", "Back", "Legs"]
FEATURED_STYLES = ["BodyWeight", "Barbell", "Machines"]
WORKOUT_MOVEMENT_PATTERNS = [
    "Push",
    "Pull",
    "Squat",
    "Hinge",
    "Lunge",
    "Core",
    "Carry",
    "Cardio",
    "Mobility",
    "Full Body",
    "Accessory",
]
WORKOUT_EQUIPMENT_TYPES = [
    "Bodyweight",
    "Dumbbell",
    "Barbell",
    "Kettlebell",
    "Machines",
    "Cable",
    "Bands",
    "TRX",
    "Cardio Machine",
    "Mixed",
]
WORKOUT_DIFFICULTY_TIERS = ["Easy", "Moderate", "Hard"]

# -----------------------------------------------------------------------------
# Program helpers (dynamic Hub -> Tracks)
# -----------------------------------------------------------------------------
DEFAULT_LEVELS = ["beginner", "intermediate", "advanced"]
DEFAULT_ENVS = ["home", "gym", "hybrid"]
PROGRAM_PUBLISH_STATUSES = ["draft", "ready", "published"]
DEFAULT_WEEK_DAY_ORDER = [
    "push",
    "pull",
    "legs",
    "upper",
    "lower",
    "full body",
    "cardio",
    "mobility",
    "rest",
]
DEFAULT_TRACK_DAY_SPLIT = ["Push", "Pull", "Legs", "Upper", "Lower", "Core"]

SPLIT_TEMPLATE_PRESETS = [
    {
        "key": "push_pull_legs",
        "label": "Push Pull Legs",
        "week_count": 8,
        "day_split": ["Push", "Pull", "Legs", "Push", "Pull", "Legs"],
        "copy": "Six-day canonical PPL split for higher-volume plans.",
    },
    {
        "key": "upper_lower",
        "label": "Upper Lower",
        "week_count": 8,
        "day_split": ["Upper", "Lower", "Upper", "Lower", "Core"],
        "copy": "Four lifting days plus a focused core day.",
    },
    {
        "key": "full_body",
        "label": "Full Body",
        "week_count": 8,
        "day_split": ["Full Body", "Full Body", "Full Body", "Mobility"],
        "copy": "Three full-body sessions with a mobility day.",
    },
    {
        "key": "arnold",
        "label": "Arnold",
        "week_count": 8,
        "day_split": ["Push", "Pull", "Legs", "Upper", "Lower", "Core"],
        "copy": "Arnold-inspired scaffold using the canonical V1 day labels.",
    },
]

QUICK_START_TEMPLATES = [
    {
        "key": "beginner_home",
        "label": "Beginner Home",
        "week_count": 8,
        "day_split": ["Upper", "Lower", "Full Body"],
        "copy": "Three-day home-friendly beginner structure.",
    },
    {
        "key": "beginner_gym",
        "label": "Beginner Gym",
        "week_count": 8,
        "day_split": ["Push", "Pull", "Legs", "Upper", "Lower"],
        "copy": "Five-day beginner gym structure with broad coverage.",
    },
    {
        "key": "intermediate_ppl",
        "label": "Intermediate PPL",
        "week_count": 8,
        "day_split": ["Push", "Pull", "Legs", "Push", "Pull", "Legs"],
        "copy": "Six-day intermediate Push Pull Legs setup.",
    },
    {
        "key": "upper_lower",
        "label": "Upper Lower",
        "week_count": 8,
        "day_split": ["Upper", "Lower", "Upper", "Lower", "Core"],
        "copy": "Four-day upper/lower split with a core day.",
    },
]

PROGRESSION_HELPERS = [
    {
        "key": "none",
        "label": "Copy only",
        "copy": "Clone the source week without changing prescriptions.",
    },
    {
        "key": "increase_sets",
        "label": "Increase sets",
        "copy": "Adds 1 set anywhere the sets field is numeric.",
    },
    {
        "key": "increase_reps",
        "label": "Increase reps",
        "copy": "Adds 1 rep to each numeric value in the reps field.",
    },
    {
        "key": "decrease_reps",
        "label": "Decrease reps",
        "copy": "Subtracts 1 rep from each numeric value in the reps field.",
    },
    {
        "key": "deload_week",
        "label": "Deload week",
        "copy": "Reduces sets and reps, then appends a deload note.",
    },
]

DAY_TEMPLATE_PRESETS = [
    {
        "key": "beginner_push_home",
        "label": "Beginner Push Home",
        "default_day": "Push",
        "items": [
            {
                "queries": ["push up", "kneeling push up"],
                "sets": "3",
                "reps": "8-12",
                "rest": "60s",
            },
            {
                "queries": ["shoulder press", "pike push up"],
                "sets": "3",
                "reps": "10-12",
                "rest": "60s",
            },
            {"queries": ["tricep dip", "bench dip"], "sets": "2-3", "reps": "10-15", "rest": "45s"},
        ],
    },
    {
        "key": "beginner_push_gym",
        "label": "Beginner Push Gym",
        "default_day": "Push",
        "items": [
            {
                "queries": ["bench press", "machine chest press"],
                "sets": "3",
                "reps": "8-10",
                "rest": "90s",
            },
            {
                "queries": ["incline dumbbell press", "incline press"],
                "sets": "3",
                "reps": "10-12",
                "rest": "75s",
            },
            {
                "queries": ["shoulder press", "machine shoulder press"],
                "sets": "3",
                "reps": "10-12",
                "rest": "60s",
            },
            {
                "queries": ["tricep pushdown", "tricep extension"],
                "sets": "2-3",
                "reps": "12-15",
                "rest": "45s",
            },
        ],
    },
    {
        "key": "intermediate_pull",
        "label": "Intermediate Pull",
        "default_day": "Pull",
        "items": [
            {"queries": ["pull up", "lat pulldown"], "sets": "4", "reps": "6-10", "rest": "90s"},
            {"queries": ["barbell row", "row"], "sets": "4", "reps": "8-10", "rest": "90s"},
            {
                "queries": ["seated cable row", "cable row"],
                "sets": "3",
                "reps": "10-12",
                "rest": "75s",
            },
            {
                "queries": ["bicep curl", "dumbbell curl"],
                "sets": "3",
                "reps": "10-15",
                "rest": "45s",
            },
        ],
    },
    {
        "key": "upper_strength",
        "label": "Upper Strength",
        "default_day": "Upper",
        "items": [
            {"queries": ["bench press"], "sets": "4", "reps": "5-6", "rest": "120s"},
            {"queries": ["row", "barbell row"], "sets": "4", "reps": "5-6", "rest": "120s"},
            {"queries": ["shoulder press"], "sets": "3", "reps": "6-8", "rest": "90s"},
            {"queries": ["lat pulldown", "pull up"], "sets": "3", "reps": "6-8", "rest": "90s"},
        ],
    },
    {
        "key": "leg_hypertrophy",
        "label": "Leg Hypertrophy",
        "default_day": "Legs",
        "items": [
            {"queries": ["squat", "leg press"], "sets": "4", "reps": "8-12", "rest": "90s"},
            {"queries": ["romanian deadlift", "rdl"], "sets": "3", "reps": "8-12", "rest": "90s"},
            {
                "queries": ["walking lunge", "lunge"],
                "sets": "3",
                "reps": "10-12 / leg",
                "rest": "60s",
            },
            {
                "queries": ["leg curl", "hamstring curl"],
                "sets": "3",
                "reps": "12-15",
                "rest": "45s",
            },
            {"queries": ["calf raise"], "sets": "3", "reps": "12-20", "rest": "30-45s"},
        ],
    },
]

CONTENT_TEMPLATE_KINDS = {"day", "week"}

SAMPLE_DAY_WORKOUT_QUERIES = {
    "push": ["push up", "bench press", "shoulder press"],
    "pull": ["row", "pull up", "lat pulldown"],
    "legs": ["squat", "lunge", "romanian deadlift"],
    "upper": ["incline press", "row", "lateral raise"],
    "lower": ["squat", "deadlift", "leg press"],
    "core": ["plank", "dead bug", "hollow hold"],
    "full body": ["burpee", "thruster", "clean"],
    "cardio": ["run", "bike", "jump rope"],
    "mobility": ["mobility", "stretch", "flow"],
}


def _norm_choice(val: Optional[str]) -> str:
    return (val or "").strip().lower()


def _norm_publish_status(raw: Optional[str], fallback: str = "draft") -> str:
    val = _norm_choice(raw)
    if val in PROGRAM_PUBLISH_STATUSES:
        return val
    return fallback if fallback in PROGRAM_PUBLISH_STATUSES else "draft"


def _program_publish_status(program: Optional[dict], fallback: str = "published") -> str:
    if not program:
        return _norm_publish_status(None, fallback=fallback)
    return _norm_publish_status(program.get("publish_status"), fallback=fallback)


def _public_program_query(extra: Optional[dict] = None) -> dict:
    filters = [{"active": {"$ne": False}}]
    include_unpublished_for_admin = bool(getattr(current_user, "is_admin", False))
    if not include_unpublished_for_admin:
        filters.append(
            {"$or": [{"publish_status": {"$exists": False}}, {"publish_status": "published"}]}
        )
    if extra:
        filters.append(extra)
    return {"$and": filters}


# Sentences written for Admin that older seeds stored in public fields (e.g. track
# summaries). Hidden at render time, so production data needs no migration.
ADMIN_ONLY_SENTENCES = ("Add weeks/workouts next in Admin.",)


app.add_template_filter(tr.spaced, "spaced")  # "90s" → "90 s"


@app.template_filter("visitor_text")
def visitor_text(value):
    """Strip Admin-only sentences from stored copy shown to visitors."""
    text = value or ""
    for sentence in ADMIN_ONLY_SENTENCES:
        text = text.replace(sentence, "")
    return " ".join(text.split())


def _public_workout_query(extra: Optional[dict] = None) -> dict:
    """Exercises visible on public pages.

    Drafts (from content files) are hidden from visitors but shown to a signed-in
    admin, so new exercises can be previewed in the real UI before publishing.
    Documents with no publish_status (legacy/admin-created) count as published.
    """
    filters = []
    if not getattr(current_user, "is_admin", False):
        filters.append({"publish_status": {"$ne": "draft"}})
    if extra:
        filters.append(extra)
    if not filters:
        return {}
    return filters[0] if len(filters) == 1 else {"$and": filters}


def _canonical_choice(raw: Optional[str], options: List[str]) -> str:
    v = _norm_choice(raw)
    if not v:
        return ""
    for opt in options:
        if _norm_choice(opt) == v:
            return opt
    return ""


def _dedupe_values(values: List[str]) -> List[str]:
    out: List[str] = []
    seen = set()
    for raw in values:
        cleaned = _clean_text(raw)
        if not cleaned:
            continue
        key = _taxonomy_key(cleaned) or cleaned.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(cleaned)
    return out


def _normalize_level_label(raw: Optional[str]) -> str:
    canonical = _canonical_choice(raw, WORKOUT_LEVELS)
    if canonical:
        return canonical
    return _clean_text(raw)


def _normalize_track_env(raw: Optional[str]) -> Optional[str]:
    val = _norm_choice(raw)
    return val if val in DEFAULT_ENVS else None


def _normalize_style_label(
    raw: Optional[str], style_options: List[str]
) -> tuple[Optional[str], bool]:
    cleaned = _clean_text(raw)
    if not cleaned:
        return None, False
    canonical = _canonical_choice(cleaned, style_options)
    if canonical:
        return canonical, False
    return cleaned, True


def _normalize_body_parts(parts: List[str]) -> tuple[List[str], List[str]]:
    normalized: List[str] = []
    warnings: List[str] = []
    seen_warning = set()

    for raw in _dedupe_values(parts):
        canonical = _canonical_choice(raw, BODY_PARTS_MASTER)
        if canonical:
            normalized.append(canonical)
            continue
        fallback = " ".join(part.capitalize() for part in raw.split())
        normalized.append(fallback)
        key = _taxonomy_key(raw)
        if key and key not in seen_warning:
            seen_warning.add(key)
            warnings.append(fallback)

    return _dedupe_values(normalized), warnings


def _normalize_tags(
    tags: List[str],
    *,
    body_parts: List[str],
    primary_muscle: Optional[str],
    style: Optional[str],
    level: Optional[str],
    equipment: Optional[str],
) -> tuple[List[str], List[str]]:
    blocked_keys = {
        _taxonomy_key(val)
        for val in list(body_parts) + [primary_muscle, style, level, equipment]
        if _taxonomy_key(val)
    }

    out: List[str] = []
    removed: List[str] = []
    seen = set()

    for raw in tags:
        cleaned = _clean_text(raw)
        if not cleaned:
            continue
        key = _taxonomy_key(cleaned) or cleaned.lower()
        if not key:
            continue
        if key in blocked_keys:
            removed.append(cleaned)
            continue
        if key in seen:
            continue
        seen.add(key)
        out.append(cleaned)

    return out, removed


def _primary_muscle_from_doc(w: dict) -> str:
    primary = _canonical_choice(w.get("primary_muscle"), BODY_PARTS_MASTER)
    if primary:
        return primary
    parts = w.get("body_parts") or ([w.get("body_part")] if w.get("body_part") else [])
    if parts:
        return _canonical_choice(parts[0], BODY_PARTS_MASTER)
    return ""


def _infer_movement_from_primary_muscle(primary_muscle: str) -> str:
    pm = _norm_choice(primary_muscle)
    if not pm:
        return ""
    push = {"chest", "shoulders", "triceps"}
    pull = {"back", "lats", "biceps", "forearms", "upper back"}
    squat = {"legs", "quads", "glutes", "calves", "hips"}
    hinge = {"hamstrings", "lower back"}
    core = {"core", "abs", "obliques"}
    if pm in push:
        return "Push"
    if pm in pull:
        return "Pull"
    if pm in squat:
        return "Squat"
    if pm in hinge:
        return "Hinge"
    if pm in core:
        return "Core"
    if pm == "full body":
        return "Full Body"
    return "Accessory"


def _infer_equipment_from_style(style: str) -> str:
    sty = _norm_choice(style)
    if sty in {"bodyweight", "calisthenics", "yoga/mobility", "plyometric/explosive"}:
        return "Bodyweight"
    if sty == "barbell":
        return "Barbell"
    if sty == "dumbbell":
        return "Dumbbell"
    if sty == "kettlebell":
        return "Kettlebell"
    if sty == "machines":
        return "Machines"
    if sty == "resistance bands":
        return "Bands"
    if sty == "cardio/endurance":
        return "Cardio Machine"
    if sty:
        return "Mixed"
    return ""


def _infer_difficulty_tier_from_level(level: str) -> str:
    lv = _norm_choice(level)
    if lv == "beginner":
        return "Easy"
    if lv == "intermediate":
        return "Moderate"
    if lv == "advanced":
        return "Hard"
    return ""


def _workout_metadata_from_form(form, fallback_doc: Optional[dict] = None) -> tuple:
    fallback_doc = fallback_doc or {}

    fallback_primary = _primary_muscle_from_doc(fallback_doc)
    fallback_movement = _infer_movement_from_primary_muscle(fallback_primary)
    fallback_equipment = _infer_equipment_from_style(fallback_doc.get("style"))
    fallback_tier = _infer_difficulty_tier_from_level(fallback_doc.get("level"))

    primary_muscle = _canonical_choice(
        form.get("primary_muscle") or fallback_primary,
        BODY_PARTS_MASTER,
    )
    movement_pattern = _canonical_choice(
        form.get("movement_pattern") or fallback_movement,
        WORKOUT_MOVEMENT_PATTERNS,
    )
    equipment = _canonical_choice(
        form.get("equipment") or fallback_equipment,
        WORKOUT_EQUIPMENT_TYPES,
    )
    difficulty_tier = _canonical_choice(
        form.get("difficulty_tier") or fallback_tier,
        WORKOUT_DIFFICULTY_TIERS,
    )

    errors = []
    if not primary_muscle:
        errors.append("Primary muscle is required.")
    if not movement_pattern:
        errors.append("Movement pattern is required.")
    if not equipment:
        errors.append("Equipment is required.")
    if not difficulty_tier:
        errors.append("Difficulty tier is required.")

    return (
        {
            "primary_muscle": primary_muscle,
            "movement_pattern": movement_pattern,
            "equipment": equipment,
            "difficulty_tier": difficulty_tier,
        },
        errors,
    )


def _infer_env_from_slug(slug: str) -> Optional[str]:
    s = (slug or "").lower()
    for env in DEFAULT_ENVS:
        if s.endswith(f"-{env}") or f"-{env}-" in s:
            return env
    return None


def _week_count_from_duration_label(duration_label: Optional[str]) -> int:
    if not duration_label:
        return 8
    m = re.search(r"(\d+)", duration_label)
    if not m:
        return 8
    n = int(m.group(1))
    return max(1, min(n, 52))


def _find_hub(hub_slug: str) -> Optional[dict]:
    """A program this viewer can open: one of the coach's, or one they built themselves."""
    if own_programs.is_own(hub_slug):
        mine = own_builder.find(hub_slug)
        return own_programs.hub(mine) if mine else None
    hub = db.programs.find_one(_public_program_query({"slug": hub_slug}))
    return hub if hub and hub.get("kind") in (None, "", "hub") else None


def _get_hub_or_404(hub_slug: str) -> dict:
    return _find_hub(hub_slug) or abort(404)


def _tracks_for_hub(hub_slug: str) -> List[dict]:
    """A hub's tracks, read once per request (levels, environments and the chosen track
    all come from the same list)."""
    if own_programs.is_own(hub_slug):
        mine = own_builder.find(hub_slug)
        return [own_programs.track(mine)] if mine else []
    cache = g.setdefault("_hub_tracks", {}) if has_app_context() else {}
    if hub_slug not in cache:
        cache[hub_slug] = list(
            db.programs.find(_public_program_query({"kind": "track", "hub_slug": hub_slug})).sort(
                [("order", 1), ("created_at", -1)]
            )
        )
    return cache[hub_slug]


def _levels_for_hub(hub_slug: str) -> List[str]:
    tracks = _tracks_for_hub(hub_slug)
    lvls: List[str] = []
    seen = set()
    for t in tracks:
        lvl = _norm_choice(t.get("track_level"))
        if lvl and lvl not in seen:
            seen.add(lvl)
            lvls.append(lvl)
    return lvls or DEFAULT_LEVELS


def _envs_for_hub_level(hub_slug: str, level: str) -> List[str]:
    tracks = _tracks_for_hub(hub_slug)
    envs: List[str] = []
    seen = set()
    for t in tracks:
        lvl = _norm_choice(t.get("track_level"))
        if lvl and lvl != level:
            continue

        env = _track_env_value(t)
        if env and env not in seen:
            seen.add(env)
            envs.append(env)
    return envs or DEFAULT_ENVS


def _pick_track_for(hub_slug: str, level: str, env: str) -> Optional[dict]:
    tracks = _tracks_for_hub(hub_slug)
    level = _norm_choice(level)
    env = _norm_choice(env)

    for t in tracks:
        if _norm_choice(t.get("track_level")) == level and _track_env_value(t) == env:
            return t

    for t in tracks:
        if _norm_choice(t.get("track_level")) == level:
            return t

    return None


def _normalize_week_day_label(val: Optional[str]) -> str:
    day = (val or "").strip()
    if not day:
        return ""

    key = re.sub(r"\s+", " ", day.lower())
    aliases = {
        "upper body": "Upper",
        "lower body": "Lower",
        "full-body": "Full Body",
        "hiit": "Cardio",
    }
    if key in aliases:
        return aliases[key]
    return " ".join(p.capitalize() for p in key.split(" "))


def _preset_lookup(presets: List[dict]) -> Dict[str, dict]:
    return {preset["key"]: preset for preset in presets if preset.get("key")}


def _resolve_workout_for_template(queries: List[str]) -> Optional[dict]:
    for raw in queries or []:
        q = _clean_text(raw)
        if not q:
            continue
        rx = Regex(q, "i")
        doc = db.workouts.find_one(
            {"$or": [{"name": rx}, {"slug": rx}]},
            {"_id": 1, "slug": 1, "name": 1},
            sort=[("rating", -1), ("name", 1)],
        )
        if doc:
            return doc
    return None


def _week_day_labels(items: List[dict]) -> List[str]:
    out: List[str] = []
    seen = set()
    for item in items:
        label = _normalize_week_day_label(item.get("day"))
        if not label:
            continue
        key = _norm_choice(label)
        if key in seen:
            continue
        seen.add(key)
        out.append(label)
    return out


def _adjust_numeric_text(raw: Optional[str], delta: int, minimum: int = 1) -> Optional[str]:
    text = _clean_text(raw)
    if not text:
        return raw

    def repl(match: re.Match) -> str:
        current = int(match.group(0))
        return str(max(minimum, current + delta))

    return re.sub(r"\d+", repl, text)


def _append_note(raw: Optional[str], extra: str) -> str:
    note = _clean_text(raw)
    extra = _clean_text(extra)
    if not extra:
        return note
    if not note:
        return extra
    if extra.lower() in note.lower():
        return note
    return f"{note} {extra}"


def _apply_progression_to_clone(clone_doc: dict, progression_key: str) -> dict:
    key = _norm_choice(progression_key)
    if key == "increase_sets":
        clone_doc["sets"] = _adjust_numeric_text(clone_doc.get("sets"), 1)
    elif key == "increase_reps":
        clone_doc["reps"] = _adjust_numeric_text(clone_doc.get("reps"), 1)
    elif key == "decrease_reps":
        clone_doc["reps"] = _adjust_numeric_text(clone_doc.get("reps"), -1)
    elif key == "deload_week":
        clone_doc["sets"] = _adjust_numeric_text(clone_doc.get("sets"), -1)
        clone_doc["reps"] = _adjust_numeric_text(clone_doc.get("reps"), -2)
        clone_doc["notes"] = _append_note(clone_doc.get("notes"), "Deload week.")
    return clone_doc


def _content_template_collection():
    return db.content_templates


def _template_ref(kind: str, value: str) -> str:
    return f"{kind}:{value}"


def _parse_template_ref(raw: Optional[str]) -> Tuple[str, str]:
    value = _clean_text(raw)
    if not value or ":" not in value:
        return "", ""
    kind, ident = value.split(":", 1)
    return _norm_choice(kind), ident.strip()


def _serialize_week_item_for_template(item: dict, include_day: bool = True) -> dict:
    out = {
        "custom_name": _clean_text(item.get("custom_name")) or None,
        "workout_id": item.get("workout_id"),
        "workout_slug": _clean_text(item.get("workout_slug")) or None,
        "workout_name": _clean_text(item.get("workout_name")) or None,
        "sets": _clean_text(item.get("sets")) or None,
        "reps": _clean_text(item.get("reps")) or None,
        "rest": _clean_text(item.get("rest")) or None,
        "notes": _clean_text(item.get("notes")) or None,
        "order": _safe_int(item.get("order"), default=0, min_value=0, max_value=9999),
    }
    if include_day:
        out["day"] = _normalize_week_day_label(item.get("day")) or None
    return out


def _saved_templates(kind: str) -> List[dict]:
    key = _norm_choice(kind)
    if key not in CONTENT_TEMPLATE_KINDS:
        return []
    return list(
        _content_template_collection()
        .find({"kind": key})
        .sort([("updated_at", -1), ("name", ASCENDING)])
    )


def _upsert_content_template(kind: str, name: str, doc: dict) -> str:
    key = _norm_choice(kind)
    if key not in CONTENT_TEMPLATE_KINDS:
        raise ValueError("Invalid template kind")
    normalized_name = slugify(name)
    if not normalized_name:
        raise ValueError("Template name is required")

    now = datetime.datetime.utcnow()
    payload = dict(doc)
    payload.update(
        {
            "kind": key,
            "name": name,
            "key": normalized_name,
            "updated_at": now,
        }
    )

    existing = _content_template_collection().find_one(
        {"kind": key, "key": normalized_name}, {"_id": 1}
    )
    if existing:
        _content_template_collection().update_one({"_id": existing["_id"]}, {"$set": payload})
        return "updated"

    payload["created_at"] = now
    _content_template_collection().insert_one(payload)
    return "created"


def _find_saved_template(kind: str, template_id: str) -> Optional[dict]:
    key = _norm_choice(kind)
    if key not in CONTENT_TEMPLATE_KINDS:
        return None
    try:
        oid = ObjectId(template_id)
    except Exception:
        return None
    return _content_template_collection().find_one({"_id": oid, "kind": key})


def _content_template_by_id(template_id: str) -> Optional[dict]:
    try:
        oid = ObjectId(template_id)
    except Exception:
        return None
    return _content_template_collection().find_one({"_id": oid})


def _next_template_copy_name(kind: str, base_name: str) -> str:
    key = _norm_choice(kind)
    stem = _clean_text(base_name) or "Template"
    candidate = f"{stem} Copy"
    existing_keys = {
        (doc.get("key") or "").strip()
        for doc in _content_template_collection().find({"kind": key}, {"key": 1})
    }
    if slugify(candidate) not in existing_keys:
        return candidate
    idx = 2
    while True:
        candidate = f"{stem} Copy {idx}"
        if slugify(candidate) not in existing_keys:
            return candidate
        idx += 1


def _apply_saved_template_item(
    entry: dict,
    *,
    week_id: ObjectId,
    order: int,
    created_at: datetime.datetime,
    target_day: Optional[str] = None,
) -> dict:
    target_label = _normalize_week_day_label(target_day) or _normalize_week_day_label(
        entry.get("day")
    )
    return {
        "week_id": week_id,
        "day": target_label or "Push",
        "custom_name": _clean_text(entry.get("custom_name")) or None,
        "workout_id": entry.get("workout_id"),
        "workout_slug": _clean_text(entry.get("workout_slug")) or None,
        "workout_name": _clean_text(entry.get("workout_name")) or None,
        "sets": _clean_text(entry.get("sets")) or None,
        "reps": _clean_text(entry.get("reps")) or None,
        "rest": _clean_text(entry.get("rest")) or None,
        "notes": _clean_text(entry.get("notes")) or None,
        "order": order,
        "created_at": created_at,
    }


def _template_source_key(doc: dict) -> str:
    source_program_id = doc.get("source_program_id")
    if source_program_id is not None:
        return str(source_program_id)
    title = _clean_text(doc.get("source_program_title"))
    return "__unknown__" if not title else f"title:{slugify(title)}"


def _template_source_label(doc: dict) -> str:
    title = _clean_text(doc.get("source_program_title"))
    return title or "Unknown source"


def _template_apply_url(doc: dict) -> Optional[str]:
    program_id = doc.get("source_program_id")
    week_id = doc.get("source_week_id")
    if program_id is None or week_id is None:
        return None
    try:
        program_id_str = str(program_id)
        week_id_str = str(week_id)
    except Exception:
        return None
    kind = _norm_choice(doc.get("kind"))
    if kind == "day":
        template_ref = _template_ref("saved", str(doc.get("_id")))
        return url_for(
            "admin_program_week_items",
            program_id=program_id_str,
            week_id=week_id_str,
            template_ref=template_ref,
        )
    if kind == "week":
        return url_for(
            "admin_program_week_items",
            program_id=program_id_str,
            week_id=week_id_str,
            week_template_id=str(doc.get("_id")),
        )
    return None


def _template_library_report(
    *,
    q: str = "",
    kind: str = "",
    source: str = "",
    archived: str = "",
) -> dict:
    docs = _saved_templates("day") + _saved_templates("week")
    docs = sorted(
        docs, key=lambda row: (row.get("updated_at") or datetime.datetime.min), reverse=True
    )

    source_options_map = {}
    for doc in docs:
        source_key = _template_source_key(doc)
        source_options_map[source_key] = _template_source_label(doc)

    q_norm = _clean_text(q).lower()
    kind_norm = _norm_choice(kind)
    archived_norm = _norm_choice(archived)
    source_value = (source or "").strip()

    rows = []
    for doc in docs:
        row = dict(doc)
        row["archived"] = bool(doc.get("archived"))
        row["type_label"] = "Day" if _norm_choice(doc.get("kind")) == "day" else "Week"
        row["source_label"] = _template_source_label(doc)
        row["source_key"] = _template_source_key(doc)
        row["item_count"] = _safe_int(
            doc.get("item_count"), default=len(doc.get("items") or []), min_value=0
        )
        row["apply_url"] = _template_apply_url(doc)
        row["source_week_number"] = _safe_int(doc.get("source_week_number"), default=0, min_value=0)
        rows.append(row)

    filtered = []
    for row in rows:
        if q_norm and q_norm not in (_clean_text(row.get("name")).lower()):
            continue
        if kind_norm in CONTENT_TEMPLATE_KINDS and _norm_choice(row.get("kind")) != kind_norm:
            continue
        if source_value and row.get("source_key") != source_value:
            continue
        if archived_norm == "archived" and not row.get("archived"):
            continue
        if archived_norm == "active" and row.get("archived"):
            continue
        filtered.append(row)

    summary = {
        "total": len(rows),
        "active": sum(1 for row in rows if not row.get("archived")),
        "archived": sum(1 for row in rows if row.get("archived")),
        "day": sum(1 for row in rows if _norm_choice(row.get("kind")) == "day"),
        "week": sum(1 for row in rows if _norm_choice(row.get("kind")) == "week"),
    }

    source_options = [
        {"value": key, "label": label}
        for key, label in sorted(source_options_map.items(), key=lambda pair: pair[1].lower())
    ]

    return {
        "rows": filtered,
        "summary": summary,
        "source_options": source_options,
        "filters": {
            "q": q,
            "kind": kind_norm,
            "source": source_value,
            "archived": archived_norm or "active",
        },
    }


def _template_preview_payload(doc: dict) -> dict:
    row = dict(doc)
    items = list(doc.get("items") or [])
    items = sorted(
        items,
        key=lambda entry: (
            _normalize_week_day_label(entry.get("day")) or "",
            _safe_int(entry.get("order"), default=0),
        ),
    )

    day_labels = []
    seen_days = set()
    linked_count = 0
    custom_count = 0
    unique_workouts = set()

    for entry in items:
        day_label = _normalize_week_day_label(entry.get("day"))
        if day_label and day_label not in seen_days:
            seen_days.add(day_label)
            day_labels.append(day_label)
        if entry.get("workout_id") or _clean_text(entry.get("workout_slug")):
            linked_count += 1
        else:
            custom_count += 1
        workout_key = _clean_text(entry.get("workout_slug")) or _clean_text(
            entry.get("workout_name")
        )
        if workout_key:
            unique_workouts.add(workout_key.lower())

    row["archived"] = bool(doc.get("archived"))
    row["type_label"] = "Day" if _norm_choice(doc.get("kind")) == "day" else "Week"
    row["source_label"] = _template_source_label(doc)
    row["source_week_number"] = _safe_int(doc.get("source_week_number"), default=0, min_value=0)
    row["apply_url"] = _template_apply_url(doc)
    row["items"] = items
    row["stats"] = {
        "total_exercises": len(items),
        "day_count": len(day_labels)
        or (1 if _norm_choice(doc.get("kind")) == "day" and items else 0),
        "linked_items": linked_count,
        "custom_items": custom_count,
        "unique_workouts": len(unique_workouts),
    }
    row["day_labels"] = day_labels
    return row


def _safe_int(
    raw, default: int = 0, min_value: Optional[int] = None, max_value: Optional[int] = None
) -> int:
    try:
        val = int(str(raw).strip())
    except Exception:
        val = default
    if min_value is not None and val < min_value:
        val = min_value
    if max_value is not None and val > max_value:
        val = max_value
    return val


def _parse_day_split(raw: Optional[str]) -> List[str]:
    base = (raw or "").strip()
    if not base:
        return list(DEFAULT_TRACK_DAY_SPLIT)

    parts = re.split(r"[,|\n]+", base)
    out: List[str] = []
    seen = set()
    for p in parts:
        label = _normalize_week_day_label(p)
        if not label:
            continue
        key = _norm_choice(label)
        if key in seen:
            continue
        seen.add(key)
        out.append(label)
    return out or list(DEFAULT_TRACK_DAY_SPLIT)


def _track_env_value(track: dict) -> str:
    return (
        _norm_choice(track.get("track_env"))
        or _infer_env_from_slug(track.get("slug", ""))
        or _infer_env_from_slug(track.get("category", ""))
        or ""
    )


def _sample_workout_for_day(day_label: str) -> Optional[dict]:
    key = _norm_choice(day_label)
    queries = SAMPLE_DAY_WORKOUT_QUERIES.get(key, [])

    for q in queries:
        rx = Regex(q, "i")
        doc = db.workouts.find_one(
            {"$or": [{"name": rx}, {"slug": rx}]},
            {"name": 1, "slug": 1, "movement_pattern": 1, "primary_muscle": 1, "equipment": 1},
            sort=[("rating", -1), ("name", 1)],
        )
        if doc:
            return doc

    movement_map = {
        "push": "Push",
        "pull": "Pull",
        "legs": "Squat",
        "lower": "Squat",
        "upper": "Push",
        "core": "Core",
        "full body": "Full Body",
        "cardio": "Cardio",
        "mobility": "Mobility",
    }
    fallback_movement = movement_map.get(key)
    if fallback_movement:
        return db.workouts.find_one(
            {"movement_pattern": fallback_movement},
            {"name": 1, "slug": 1, "movement_pattern": 1, "primary_muscle": 1, "equipment": 1},
            sort=[("rating", -1), ("name", 1)],
        )
    return None


def _placeholder_day_groups_for_track(track: dict) -> tuple:
    split_raw = track.get("default_week_split")
    split = (
        _parse_day_split(", ".join(split_raw))
        if isinstance(split_raw, list)
        else _parse_day_split(split_raw if isinstance(split_raw, str) else "")
    )
    day_groups = []
    workout_map = {}

    for idx, label in enumerate(split):
        key = slugify(label) or f"day-{idx + 1}"
        sample = _sample_workout_for_day(label)

        item = {
            "day": label,
            "order": idx + 1,
            "sets": "3",
            "reps": "8-12",
            "rest": "60-90s",
            "notes": "Sample placeholder. Replace with your exact exercise flow in Admin.",
        }
        if sample:
            item["workout_id"] = sample.get("_id")
            workout_map[sample["_id"]] = sample
        else:
            item["custom_name"] = f"{label} Starter Movement"

        day_groups.append({"key": key, "label": label, "items": [item]})

    return day_groups, workout_map


def _workout_quality_issues(doc: dict) -> List[str]:
    issues: List[str] = []
    if not (doc.get("name") or "").strip():
        issues.append("Missing name")
    if not (doc.get("slug") or "").strip():
        issues.append("Missing slug")
    if not (doc.get("primary_muscle") or "").strip():
        issues.append("Missing primary muscle")
    if not (doc.get("movement_pattern") or "").strip():
        issues.append("Missing movement pattern")
    if not (doc.get("equipment") or "").strip():
        issues.append("Missing equipment")
    if not (doc.get("difficulty_tier") or "").strip():
        issues.append("Missing difficulty tier")
    if not doc.get("images"):
        issues.append("Missing exercise image")
    if not (doc.get("youtube_id") or "").strip():
        issues.append("Missing YouTube")
    if not doc.get("tags"):
        issues.append("Missing tags")
    if not (doc.get("info") or "").strip():
        issues.append("Missing exercise info")
    if not doc.get("tips"):
        issues.append("Missing tips")
    return issues


def _workout_readiness_report(doc: dict) -> dict:
    issues = _workout_quality_issues(doc)
    missing_metadata = [
        issue
        for issue in issues
        if issue
        in {
            "Missing primary muscle",
            "Missing movement pattern",
            "Missing equipment",
            "Missing difficulty tier",
        }
    ]
    missing_image = "Missing exercise image" in issues
    missing_video = "Missing YouTube" in issues
    missing_tags = "Missing tags" in issues
    missing_guidance = any(issue in issues for issue in {"Missing exercise info", "Missing tips"})

    status = "Ready"
    if missing_metadata:
        status = "Incomplete"
    elif missing_image:
        status = "Missing Media"
    elif missing_video:
        status = "Missing Video"
    elif missing_tags or missing_guidance:
        status = "Needs Review"

    return {
        "issues": issues,
        "status": status,
        "missing_metadata": bool(missing_metadata),
        "missing_image": missing_image,
        "missing_video": missing_video,
        "missing_tags": missing_tags,
        "missing_guidance": missing_guidance,
        "is_ready": not issues,
    }


def _workout_quality_summary(workouts: List[dict]) -> dict:
    total = len(workouts)
    with_issues = 0
    missing_images = 0
    missing_metadata = 0
    missing_video = 0
    missing_tags = 0
    missing_guidance = 0
    for w in workouts:
        report = _workout_readiness_report(w)
        issues = report["issues"]
        if issues:
            with_issues += 1
        if report["missing_image"]:
            missing_images += 1
        if report["missing_metadata"]:
            missing_metadata += 1
        if report["missing_video"]:
            missing_video += 1
        if report["missing_tags"]:
            missing_tags += 1
        if report["missing_guidance"]:
            missing_guidance += 1
    return {
        "total": total,
        "with_issues": with_issues,
        "quality_ok": max(0, total - with_issues),
        "missing_images": missing_images,
        "missing_metadata": missing_metadata,
        "missing_video": missing_video,
        "missing_tags": missing_tags,
        "missing_guidance": missing_guidance,
    }


def _program_link_health_report(include_rows: bool = False) -> dict:
    programs = []
    weeks = []
    program_by_id = {}
    week_by_id = {}
    if include_rows:
        programs = list(db.programs.find({}, {"title": 1, "slug": 1}))
        weeks = list(db.program_weeks.find({}, {"program_id": 1, "week_number": 1, "title": 1}))
        program_by_id = {p["_id"]: p for p in programs if p.get("_id") is not None}
        week_by_id = {w["_id"]: w for w in weeks if w.get("_id") is not None}

    items = list(
        db.program_items.find(
            {},
            {
                "week_id": 1,
                "day": 1,
                "custom_name": 1,
                "workout_id": 1,
                "workout_slug": 1,
                "workout_name": 1,
                "order": 1,
                "notes": 1,
            },
        )
    )

    workout_ids = [it.get("workout_id") for it in items if it.get("workout_id")]
    workouts = list(
        db.workouts.find({"_id": {"$in": workout_ids}}, {"_id": 1, "name": 1, "slug": 1})
    )
    workout_by_id = {w["_id"]: w for w in workouts if w.get("_id") is not None}

    broken_items = []
    unresolved_items = []
    linked_ok = 0
    custom_only = 0
    broken_count = 0
    unresolved_count = 0

    for it in items:
        week = week_by_id.get(it.get("week_id")) if include_rows else None
        program = (
            program_by_id.get((week or {}).get("program_id")) if (include_rows and week) else None
        )

        has_custom_text = bool(
            (it.get("custom_name") or "").strip()
            or (it.get("workout_name") or "").strip()
            or (it.get("notes") or "").strip()
        )
        wid = it.get("workout_id")
        linked_doc = workout_by_id.get(wid) if wid else None

        row = {
            "program": program,
            "week": week,
            "item": it,
            "workout": linked_doc,
        }

        if wid and linked_doc:
            linked_ok += 1
        elif wid and not linked_doc:
            broken_count += 1
            if include_rows:
                broken_items.append(row)
        elif has_custom_text:
            custom_only += 1
        else:
            unresolved_count += 1
            if include_rows:
                unresolved_items.append(row)

    return {
        "total_items": len(items),
        "linked_ok": linked_ok,
        "custom_only": custom_only,
        "broken_count": broken_count,
        "unresolved_count": unresolved_count,
        "broken_items": broken_items,
        "unresolved_items": unresolved_items,
    }


def _program_readiness_report(program: dict) -> dict:
    critical: List[str] = []
    warnings: List[str] = []

    kind = _norm_choice(program.get("kind")) or "hub"
    slug = (program.get("slug") or "").strip()
    title = (program.get("title") or "").strip()

    if not title:
        critical.append("Missing title.")
    if not slug:
        critical.append("Missing slug.")

    week_count = 0
    item_count = 0
    broken_links = 0
    unresolved_items = 0
    published_tracks = 0
    active_tracks = 0

    if kind == "track":
        hub_slug = (program.get("hub_slug") or "").strip()
        track_level = (program.get("track_level") or "").strip()
        track_env = _track_env_value(program)

        if not hub_slug:
            critical.append("Track is missing hub slug.")
        if not track_level:
            critical.append("Track is missing level.")
        if not track_env:
            critical.append("Track is missing environment.")

        weeks = list(
            db.program_weeks.find(
                {"program_id": program["_id"]}, {"_id": 1, "week_number": 1}
            ).sort([("week_number", 1), ("order", 1)])
        )
        week_count = len(weeks)
        if week_count == 0:
            critical.append("Track has no weeks.")
        else:
            week_ids = [w["_id"] for w in weeks]
            week_num_by_id = {w["_id"]: _safe_int(w.get("week_number"), default=0) for w in weeks}

            items = list(
                db.program_items.find(
                    {"week_id": {"$in": week_ids}},
                    {
                        "week_id": 1,
                        "workout_id": 1,
                        "custom_name": 1,
                        "workout_name": 1,
                        "notes": 1,
                    },
                )
            )
            item_count = len(items)

            items_by_week = {wid: 0 for wid in week_ids}
            workout_ids = []
            for it in items:
                wid = it.get("week_id")
                if wid in items_by_week:
                    items_by_week[wid] += 1
                if it.get("workout_id"):
                    workout_ids.append(it.get("workout_id"))

            empty_weeks = [
                week_num_by_id[wid] for wid, count in items_by_week.items() if count == 0
            ]
            if empty_weeks:
                empty_weeks = sorted([n for n in empty_weeks if n > 0])
                label = ", ".join([str(n) for n in empty_weeks[:6]])
                if len(empty_weeks) > 6:
                    label += ", …"
                critical.append(f"Week(s) with no items: {label}.")

            workout_ids = [wid for wid in workout_ids if wid]
            workout_by_id = {}
            if workout_ids:
                linked = list(db.workouts.find({"_id": {"$in": workout_ids}}, {"_id": 1}))
                workout_by_id = {w["_id"]: True for w in linked if w.get("_id") is not None}

            for it in items:
                wid = it.get("workout_id")
                has_custom = bool(
                    (it.get("custom_name") or "").strip()
                    or (it.get("workout_name") or "").strip()
                    or (it.get("notes") or "").strip()
                )
                if wid:
                    if wid not in workout_by_id:
                        broken_links += 1
                elif not has_custom:
                    unresolved_items += 1

            if broken_links > 0:
                critical.append(f"Broken workout links: {broken_links}.")
            if unresolved_items > 0:
                warnings.append(f"Unresolved items (no workout/custom text): {unresolved_items}.")
            if item_count == 0:
                critical.append("Track has no week items.")

    elif kind == "hub":
        tracks = list(
            db.programs.find(
                {"kind": "track", "hub_slug": slug},
                {"_id": 1, "track_level": 1, "track_env": 1, "active": 1, "publish_status": 1},
            )
        )
        if not tracks:
            critical.append("Hub has no tracks.")
        else:
            active_tracks = sum(1 for t in tracks if t.get("active") is not False)
            published_tracks = sum(1 for t in tracks if _program_publish_status(t) == "published")
            if active_tracks == 0:
                warnings.append("Hub has no active tracks.")
            if published_tracks == 0:
                critical.append("Hub has no published tracks.")

            combos = set()
            for t in tracks:
                level = _norm_choice(t.get("track_level"))
                env = _track_env_value(t)
                if level and env:
                    combos.add((level, env))
            missing = []
            for lvl in DEFAULT_LEVELS:
                for env in DEFAULT_ENVS:
                    if (lvl, env) not in combos:
                        missing.append(f"{lvl.capitalize()}-{env}")
            if missing:
                label = ", ".join(missing[:6])
                if len(missing) > 6:
                    label += ", …"
                warnings.append(f"Missing track variants: {label}.")
    else:
        warnings.append("Unknown program kind; treated as Hub.")

    return {
        "critical": critical,
        "warnings": warnings,
        "critical_count": len(critical),
        "warning_count": len(warnings),
        "can_publish": len(critical) == 0,
        "week_count": week_count,
        "item_count": item_count,
        "broken_links": broken_links,
        "unresolved_items": unresolved_items,
        "active_tracks": active_tracks,
        "published_tracks": published_tracks,
    }


def _program_readiness_summary(programs: List[dict], readiness_by_program: dict) -> dict:
    summary = {
        "total": len(programs),
        "checks_clear": 0,
        "needs_review": 0,
        "draft": 0,
        "published": 0,
        "missing_tracks": 0,
        "missing_weeks": 0,
        "missing_items": 0,
    }

    for p in programs:
        pid = str(p.get("_id")) if p.get("_id") is not None else ""
        report = readiness_by_program.get(pid) or {}
        status = _program_publish_status(p, fallback="published")
        kind = _norm_choice(p.get("kind")) or "hub"

        if status == "draft":
            summary["draft"] += 1
        if status == "published":
            summary["published"] += 1

        if report.get("critical_count", 0) == 0 and report.get("warning_count", 0) == 0:
            summary["checks_clear"] += 1
        else:
            summary["needs_review"] += 1

        critical = report.get("critical", []) or []
        if kind == "hub" and any("Hub has no tracks." in msg for msg in critical):
            summary["missing_tracks"] += 1
        if kind == "track" and any("Track has no weeks." in msg for msg in critical):
            summary["missing_weeks"] += 1
        if kind == "track" and any("Track has no week items." in msg for msg in critical):
            summary["missing_items"] += 1

    return summary


def _workout_body_parts(doc: dict) -> List[str]:
    raw = doc.get("body_parts")
    if isinstance(raw, list):
        return [part for part in raw if _clean_text(part)]
    if isinstance(raw, str):
        return _split_list(raw)
    body_part = _clean_text(doc.get("body_part"))
    return [body_part] if body_part else []


def _workout_has_thumbnail(doc: dict) -> bool:
    images = doc.get("images") or []
    if isinstance(images, list):
        return bool(images and _clean_text(images[0]))
    if isinstance(images, str):
        return bool(_split_list(images))
    return False


def _expected_track_title(track: dict, hub_title: str) -> Optional[str]:
    level = _clean_text(track.get("track_level"))
    env = _normalize_track_env(track.get("track_env"))
    if not (hub_title and level and env):
        return None
    return f"{hub_title} — {level} ({env.capitalize()})"


def _taxonomy_qa_report() -> dict:
    workouts = list(
        db.workouts.find(
            {},
            {
                "name": 1,
                "slug": 1,
                "style": 1,
                "body_part": 1,
                "body_parts": 1,
                "primary_muscle": 1,
                "equipment": 1,
                "level": 1,
                "tags": 1,
                "images": 1,
                "muscle_image": 1,
            },
        ).sort([("name", 1)])
    )
    styles = get_styles()
    style_keys = {_taxonomy_key(style) for style in styles}

    programs = list(
        db.programs.find(
            {},
            {
                "title": 1,
                "slug": 1,
                "kind": 1,
                "hub_slug": 1,
                "track_level": 1,
                "track_env": 1,
            },
        ).sort([("title", 1)])
    )
    hub_title_by_slug = {
        (p.get("slug") or "").strip(): _clean_text(p.get("title"))
        for p in programs
        if (_norm_choice(p.get("kind")) or "hub") == "hub" and (p.get("slug") or "").strip()
    }

    duplicate_groups = {}
    workout_rows = []
    affected_workout_ids = set()

    for w in workouts:
        name = _clean_text(w.get("name"))
        normalized_slug = slugify(name)
        if normalized_slug:
            duplicate_groups.setdefault(normalized_slug, []).append(w)

        parts = _workout_body_parts(w)
        primary = _clean_text(w.get("primary_muscle"))
        style = _clean_text(w.get("style"))
        level = _clean_text(w.get("level"))
        equipment = _clean_text(w.get("equipment"))
        _, duplicate_tags = _normalize_tags(
            w.get("tags") or [],
            body_parts=parts,
            primary_muscle=primary,
            style=style,
            level=level,
            equipment=equipment,
        )

        issues = []
        if style and _taxonomy_key(style) not in style_keys:
            issues.append("Non-canonical style")
        if (
            parts
            and _clean_text(w.get("body_part"))
            and _clean_text(w.get("body_part")) != parts[0]
        ):
            issues.append("Body part mismatch")
        if duplicate_tags:
            issues.append("Tags duplicate structured metadata")
        if not primary:
            issues.append("Missing primary muscle")
        if not parts:
            issues.append("Missing body parts")
        if not _workout_has_thumbnail(w):
            issues.append("Missing thumbnail image")

        if issues:
            w["_qa_issues"] = issues
            w["_qa_duplicate_tags"] = duplicate_tags
            w["_qa_body_parts"] = parts
            workout_rows.append(w)
            if w.get("_id") is not None:
                affected_workout_ids.add(str(w["_id"]))

    duplicate_name_groups = [
        {
            "normalized_slug": key,
            "items": sorted(
                group,
                key=lambda row: ((_clean_text(row.get("name")) or ""), (row.get("slug") or "")),
            ),
        }
        for key, group in duplicate_groups.items()
        if len(group) > 1
    ]
    duplicate_workout_ids = {
        str(w["_id"])
        for group in duplicate_name_groups
        for w in group["items"]
        if w.get("_id") is not None
    }
    affected_workout_ids.update(duplicate_workout_ids)

    similar_pairs = []
    sorted_workouts = sorted(workouts, key=lambda row: _clean_text(row.get("name")).lower())
    for idx, left in enumerate(sorted_workouts):
        left_name = _clean_text(left.get("name"))
        if not left_name:
            continue
        left_slug = slugify(left_name)
        for right in sorted_workouts[idx + 1 :]:
            right_name = _clean_text(right.get("name"))
            if not right_name:
                continue
            right_slug = slugify(right_name)
            if not right_slug or left_slug == right_slug:
                continue
            ratio = difflib.SequenceMatcher(None, left_name.lower(), right_name.lower()).ratio()
            if ratio < 0.9:
                continue
            if left.get("primary_muscle") and right.get("primary_muscle"):
                if _taxonomy_key(left.get("primary_muscle")) != _taxonomy_key(
                    right.get("primary_muscle")
                ):
                    continue
            similar_pairs.append(
                {
                    "left": left,
                    "right": right,
                    "score": ratio,
                }
            )
            affected_workout_ids.update(
                [str(item["_id"]) for item in (left, right) if item.get("_id") is not None]
            )
            if len(similar_pairs) >= 20:
                break
        if len(similar_pairs) >= 20:
            break

    program_rows = []
    affected_program_ids = set()
    for p in programs:
        issues = []
        kind = _norm_choice(p.get("kind")) or "hub"
        title = _clean_text(p.get("title"))
        if kind == "track":
            hub_title = hub_title_by_slug.get((p.get("hub_slug") or "").strip(), "")
            expected = _expected_track_title(p, hub_title)
            if expected and title != expected:
                issues.append(f'Track title should be "{expected}"')
        elif kind == "hub":
            lower_title = title.lower()
            if any(level in lower_title for level in DEFAULT_LEVELS) and any(
                env in lower_title for env in DEFAULT_ENVS
            ):
                issues.append("Hub title looks like a track title")

        if issues:
            p["_qa_issues"] = issues
            program_rows.append(p)
            if p.get("_id") is not None:
                affected_program_ids.add(str(p["_id"]))

    summary = {
        "duplicate_names": sum(len(group["items"]) for group in duplicate_name_groups),
        "taxonomy_drift": len(affected_workout_ids) + len(affected_program_ids),
        "missing_core_metadata": sum(
            1
            for w in workouts
            if not _clean_text(w.get("primary_muscle")) or not _workout_body_parts(w)
        ),
        "media_problems": sum(1 for w in workouts if not _workout_has_thumbnail(w)),
        "similar_names": len(similar_pairs),
        "program_naming": len(program_rows),
    }

    return {
        "summary": summary,
        "duplicate_name_groups": duplicate_name_groups,
        "similar_pairs": similar_pairs,
        "workout_rows": workout_rows,
        "program_rows": program_rows,
    }


def _child_track_count_for_hub_slug(
    hub_slug: str, exclude_program_id: Optional[ObjectId] = None
) -> int:
    hub_slug = (hub_slug or "").strip()
    if not hub_slug:
        return 0

    query = {"kind": "track", "hub_slug": hub_slug}
    if exclude_program_id is not None:
        query["_id"] = {"$ne": exclude_program_id}
    return db.programs.count_documents(query)


def _program_item_reference_count_for_workout(workout: dict) -> int:
    if not workout:
        return 0

    ref_filters = []
    if workout.get("_id") is not None:
        ref_filters.append({"workout_id": workout["_id"]})

    slug = (workout.get("slug") or "").strip()
    if slug:
        ref_filters.append({"workout_slug": slug})

    if not ref_filters:
        return 0

    return db.program_items.count_documents({"$or": ref_filters})


def _admin_workout_picker_payload(
    workouts: List[dict],
) -> tuple[list[dict], list[str], list[str], list[str]]:
    picker_workouts = []
    levels = set()
    styles = set()
    body_parts = set()

    for w in workouts:
        wid = w.get("_id")
        if wid is None:
            continue

        level = (w.get("level") or "").strip()
        style = (w.get("style") or "").strip()

        parts = []
        for part in w.get("body_parts") or []:
            label = (part or "").strip()
            if label and label not in parts:
                parts.append(label)
        fallback_part = (w.get("body_part") or "").strip()
        primary_muscle = (w.get("primary_muscle") or "").strip()
        for label in [fallback_part, primary_muscle]:
            if label and label not in parts:
                parts.append(label)

        movement = (w.get("movement_pattern") or "").strip()
        equipment = (w.get("equipment") or "").strip()
        images = [img for img in (w.get("images") or []) if (img or "").strip()]
        preview_image = images[0] if images else ((w.get("muscle_image") or "").strip() or None)

        if level:
            levels.add(level)
        if style:
            styles.add(style)
        for part in parts:
            body_parts.add(part)

        picker_workouts.append(
            {
                "id": str(wid),
                "name": w.get("name") or "Untitled workout",
                "slug": (w.get("slug") or "").strip(),
                "level": level,
                "style": style,
                "body_parts": parts,
                "primary_muscle": primary_muscle,
                "movement_pattern": movement,
                "equipment": equipment,
                "preview_image": preview_image,
            }
        )

    picker_workouts.sort(key=lambda row: (row.get("name") or "").lower())
    return (
        picker_workouts,
        sorted(levels),
        sorted(styles),
        sorted(body_parts),
    )


def _viewer_id() -> str:
    return (getattr(g, "viewer_id", "") or "").strip()


def _track_level_for_url(track: dict) -> str:
    return _norm_choice(track.get("track_level")) or "beginner"


def _track_env_for_url(track: dict) -> str:
    return _track_env_value(track) or "home"


def _ordered_week_numbers(weeks: List[dict]) -> List[int]:
    def _as_int(val) -> int:
        try:
            return int(val)
        except Exception:
            return 0

    ordered: List[int] = []
    seen = set()
    for w in sorted(
        weeks,
        key=lambda row: (_as_int(row.get("week_number")), _as_int(row.get("order"))),
    ):
        wn = _as_int(w.get("week_number"))
        if wn < 1 or wn in seen:
            continue
        seen.add(wn)
        ordered.append(wn)
    return ordered


def _day_key_from_program_item(item: dict, fallback_num: int) -> str:
    raw_day = (
        item.get("day")
        or item.get("day_label")
        or item.get("label")
        or item.get("title")
        or item.get("custom_name")
        or f"Day {fallback_num}"
    )
    return (
        slugify(_normalize_week_day_label(raw_day) or f"Day {fallback_num}")
        or f"day-{fallback_num}"
    )


def _week_day_keys_by_week(weeks: List[dict]) -> dict:
    week_numbers = _ordered_week_numbers(weeks)
    day_keys_by_week = {wn: [] for wn in week_numbers}

    week_id_to_number = {
        w.get("_id"): w.get("week_number")
        for w in weeks
        if w.get("_id") is not None and w.get("week_number") is not None
    }
    if not week_id_to_number:
        return day_keys_by_week

    items = list(
        db.program_items.find(
            {"week_id": {"$in": list(week_id_to_number.keys())}},
            {"week_id": 1, "day": 1, "day_label": 1, "label": 1, "title": 1, "custom_name": 1},
        ).sort([("order", 1), ("created_at", 1)])
    )

    seen_by_week = {wn: set() for wn in week_numbers}
    for i, it in enumerate(items):
        wn = week_id_to_number.get(it.get("week_id"))
        if wn is None:
            continue

        day_key = _day_key_from_program_item(it, i + 1)
        if day_key in seen_by_week.setdefault(wn, set()):
            continue
        seen_by_week[wn].add(day_key)
        day_keys_by_week.setdefault(wn, []).append(day_key)

    return day_keys_by_week


def _done_day_keys_by_week(owner_key: str, track_slug: str, week_numbers: List[int]) -> dict:
    done_by_week = {wn: set() for wn in week_numbers}
    if not owner_key or not track_slug or not week_numbers:
        return done_by_week

    done_rows = list(
        db.program_day_progress.find(
            {
                "viewer_id": owner_key,
                "track_slug": track_slug,
                "week_number": {"$in": week_numbers},
            },
            {"week_number": 1, "day_key": 1},
        )
    )
    for row in done_rows:
        wn = row.get("week_number")
        dk = row.get("day_key")
        if wn is None or not dk:
            continue
        done_by_week.setdefault(wn, set()).add(dk)
    return done_by_week


def _week_completion_map(owner_key: str, track_slug: str, week_numbers: List[int]) -> dict:
    completed_map = {wn: None for wn in week_numbers}
    if not owner_key or not track_slug or not week_numbers:
        return completed_map

    rows = list(
        db.program_week_progress.find(
            {
                "viewer_id": owner_key,
                "track_slug": track_slug,
                "week_number": {"$in": week_numbers},
            },
            {"week_number": 1, "completed_at": 1},
        )
    )
    for row in rows:
        wn = row.get("week_number")
        if wn in completed_map:
            completed_map[wn] = row.get("completed_at")
    return completed_map


def _week_unlock_map(weeks: List[dict], week_progress: dict) -> dict:
    week_numbers = _ordered_week_numbers(weeks)
    unlock_map = {}
    all_previous_complete = True

    for idx, wn in enumerate(week_numbers):
        unlock_map[wn] = idx == 0 or all_previous_complete

        pg = week_progress.get(wn) or {}
        total = int(pg.get("total") or 0)
        done = int(pg.get("done") or 0)
        complete_for_unlock = (total == 0) or (done >= total)
        all_previous_complete = all_previous_complete and complete_for_unlock

    return unlock_map


def _latest_progress_row(owner_key: str) -> Optional[dict]:
    """The viewer's most recent done day (one query per request, shared by Home's
    Continue card and the program cards)."""
    if not owner_key:
        return None
    cache = g.setdefault("_latest_progress", {})
    if owner_key not in cache:
        cache[owner_key] = db.program_day_progress.find_one(
            {"viewer_id": owner_key},
            sort=[("completed_at", -1)],
        )
    return cache[owner_key]


# -----------------------------------------------------------------------------
# Indexes (safe to call repeatedly)
# -----------------------------------------------------------------------------
def _ensure_indexes() -> None:
    db.error_alerts.create_index([("at", 1)], expireAfterSeconds=2 * 24 * 3600)
    db.workouts.create_index([("slug", 1)], unique=True, sparse=True)
    db.workouts.create_index([("name", 1)])
    db.workouts.create_index([("level", 1)])
    db.workouts.create_index([("body_part", 1)])
    db.workouts.create_index([("style", 1)])
    db.workouts.create_index([("primary_muscle", 1)])
    db.workouts.create_index([("movement_pattern", 1)])
    db.workouts.create_index([("equipment", 1)])
    db.workouts.create_index([("difficulty_tier", 1)])
    db.workouts.create_index([("created_at", -1)])
    db.workouts.create_index([("rating", -1)])
    db.workouts.create_index([("publish_status", 1)])
    db.workouts.create_index([("muscle_groups", 1)])
    db.workouts.create_index([("primary_groups", 1)])
    db.workouts.create_index([("environments", 1)])
    db.workouts.create_index([("equipment_required", 1)])

    db.styles.create_index([("slug", 1)], unique=True, sparse=True)

    db.home_plans.create_index([("slug", 1)], unique=True, sparse=True)
    db.home_plans.create_index([("order", 1)])
    db.home_plans.create_index([("created_at", -1)])
    db.home_plans.create_index([("active", 1)])

    db.programs.create_index([("slug", 1)], unique=True, sparse=True)
    db.programs.create_index([("active", 1)])
    db.programs.create_index([("order", 1)])
    db.programs.create_index([("created_at", -1)])
    db.programs.create_index([("show_on_home", 1)])
    db.programs.create_index([("kind", 1)])
    db.programs.create_index([("publish_status", 1)])
    db.programs.create_index([("hub_slug", 1)])
    db.programs.create_index([("track_level", 1)])
    db.programs.create_index([("track_env", 1)])

    db.program_weeks.create_index([("program_id", 1)])
    db.program_weeks.create_index([("week_number", 1)])
    db.program_weeks.create_index([("order", 1)])

    db.program_items.create_index([("week_id", 1)])
    db.program_items.create_index([("order", 1)])
    db.program_items.create_index([("created_at", 1)])
    db.program_items.create_index([("workout_id", 1)])
    db.program_items.create_index([("workout_slug", 1)])
    db.program_items.create_index([("week_id", 1), ("day", 1), ("order", 1)])

    db.program_favorites.create_index([("viewer_id", 1), ("program_slug", 1)], unique=True)
    db.program_favorites.create_index([("viewer_id", 1), ("created_at", -1)])

    db.session_swaps.create_index([("viewer_id", 1), ("list", 1)], unique=True)

    db.program_day_progress.create_index(
        [("viewer_id", 1), ("track_slug", 1), ("week_number", 1), ("day_key", 1)],
        unique=True,
    )
    db.program_day_progress.create_index([("viewer_id", 1), ("track_slug", 1), ("week_number", 1)])

    db.program_week_progress.create_index(
        [("viewer_id", 1), ("track_slug", 1), ("week_number", 1)],
        unique=True,
    )
    db.program_week_progress.create_index(
        [("viewer_id", 1), ("track_slug", 1), ("completed_at", -1)]
    )

    db.users.create_index([("username_lower", 1)], unique=True, sparse=True)
    db.users.create_index([("email_lower", 1)], unique=True, sparse=True)
    db.users.create_index([("created_at", -1)])

    db.login_failures.create_index(
        [("at", 1)], expireAfterSeconds=LOGIN_FAIL_WINDOW_SEC, name="login_failures_ttl"
    )
    db.login_failures.create_index([("key", 1), ("at", -1)])

    db.password_resets.create_index([("token_hash", 1)], unique=True)
    db.password_resets.create_index([("user_id", 1), ("created_at", -1)])
    db.password_resets.create_index(
        [("expires_at", 1)], expireAfterSeconds=0, name="password_resets_ttl"
    )

    db.favorites.create_index([("viewer_id", 1), ("item_type", 1), ("item_slug", 1)], unique=True)
    db.favorites.create_index([("viewer_id", 1), ("item_type", 1), ("created_at", -1)])


startup.run("indexes", _ensure_indexes)


def get_styles() -> List[str]:
    cursor = db.styles.find({"active": {"$ne": False}}).sort([("order", 1), ("name", 1)])
    styles = list(cursor)

    if styles:
        return [s["name"] for s in styles]
    return DEFAULT_WORKOUT_STYLES


def _ensure_style_seed_once() -> None:
    try:
        if db.styles.count_documents({}) == 0:
            docs = [
                {"name": n, "slug": slugify(n), "order": i, "active": True}
                for i, n in enumerate(DEFAULT_WORKOUT_STYLES)
            ]
            if docs:
                db.styles.insert_many(docs)
    except Exception as e:
        app.logger.warning("Styles seed skipped: %s", e)


startup.run("styles", _ensure_style_seed_once)

# -----------------------------------------------------------------------------
# Seed the 8-week hub + track programs (only if missing)
# -----------------------------------------------------------------------------
EIGHT_WEEK_HUB_SLUG = "8-week-challenge"

EIGHT_WEEK_TRACK_SLUGS = [
    "8-week-challenge-beginner-home",
    "8-week-challenge-beginner-gym",
    "8-week-challenge-beginner-hybrid",
    "8-week-challenge-intermediate-home",
    "8-week-challenge-intermediate-gym",
    "8-week-challenge-intermediate-hybrid",
    "8-week-challenge-advanced-home",
    "8-week-challenge-advanced-gym",
    "8-week-challenge-advanced-hybrid",
]

DEFAULT_8W_RULES = [
    "Diet: low/zero added sugar • water through the day • prioritize protein + whole foods.",
    "Cardio: 20–30 min steady pace • conversational breathing • optional light intervals if you feel good.",
    "Rule: scale reps/weight to keep form clean — consistency beats intensity.",
]


def _ensure_8_week_programs_seed_once() -> None:
    try:
        now = datetime.datetime.utcnow()

        hub = db.programs.find_one({"slug": EIGHT_WEEK_HUB_SLUG})
        if not hub:
            db.programs.insert_one(
                {
                    "title": "8 Week Challenge",
                    "slug": EIGHT_WEEK_HUB_SLUG,
                    "kind": "hub",
                    "category": "Challenge",
                    "duration_label": "8 weeks",
                    "summary": (
                        "Pick your level and training environment. "
                        "Follow the weekly plan and build momentum."
                    ),
                    "cover_image": None,
                    "order": 0,
                    "active": True,
                    "publish_status": "published",
                    "show_on_home": True,
                    "rules": DEFAULT_8W_RULES,
                    "created_at": now,
                }
            )
        else:
            updates = {}
            if hub.get("kind") != "hub":
                updates["kind"] = "hub"
            if not hub.get("publish_status"):
                updates["publish_status"] = "published"
            if updates:
                db.programs.update_one({"_id": hub["_id"]}, {"$set": updates})

        defaults = [
            ("Beginner • Home", "Beginner", "Home", 10),
            ("Beginner • Gym", "Beginner", "Gym", 11),
            ("Beginner • Hybrid", "Beginner", "Hybrid", 12),
            ("Intermediate • Home", "Intermediate", "Home", 20),
            ("Intermediate • Gym", "Intermediate", "Gym", 21),
            ("Intermediate • Hybrid", "Intermediate", "Hybrid", 22),
            ("Advanced • Home", "Advanced", "Home", 30),
            ("Advanced • Gym", "Advanced", "Gym", 31),
            ("Advanced • Hybrid", "Advanced", "Hybrid", 32),
        ]

        for slug, meta in zip(EIGHT_WEEK_TRACK_SLUGS, defaults):
            title, level, env, order = meta
            existing = db.programs.find_one({"slug": slug})
            if existing:
                updates = {}
                if existing.get("kind") != "track":
                    updates["kind"] = "track"
                if existing.get("hub_slug") != EIGHT_WEEK_HUB_SLUG:
                    updates["hub_slug"] = EIGHT_WEEK_HUB_SLUG
                if not existing.get("track_level"):
                    updates["track_level"] = level
                if not existing.get("track_env"):
                    updates["track_env"] = _norm_choice(env)
                if not existing.get("publish_status"):
                    updates["publish_status"] = "published"
                if updates:
                    db.programs.update_one({"_id": existing["_id"]}, {"$set": updates})
                continue

            db.programs.insert_one(
                {
                    "title": f"8 Week Challenge — {title}",
                    "slug": slug,
                    "kind": "track",
                    "hub_slug": EIGHT_WEEK_HUB_SLUG,
                    "track_level": level,
                    "track_env": _norm_choice(env),
                    "category": f"{level} • {env}",
                    "duration_label": "8 weeks",
                    "summary": "Week-by-week plan with exercise options.",
                    "cover_image": None,
                    "order": order,
                    "active": True,
                    "publish_status": "published",
                    "show_on_home": False,
                    "rules": DEFAULT_8W_RULES,
                    "created_at": now,
                }
            )
    except Exception as e:
        app.logger.warning("8-week seed skipped/failed: %s", e)


startup.run("8-week programs", _ensure_8_week_programs_seed_once)

# -----------------------------------------------------------------------------
# Quick menu (sidebar)
# -----------------------------------------------------------------------------
QUICK_OPTIONS = [
    {"label": "Favorites", "url": "/workouts/browse?sort=favorites"},
    {"label": "Recently Added", "url": "/workouts/browse?sort=recent"},
    {"label": "Top Rated", "url": "/workouts/browse?sort=rating"},
]

LEGACY_WORKOUT_FILTER_TO_SORT = {
    "favorites": "favorites",
    "recent": "recent",
    "top": "rating",
    "top-rated": "rating",
}

uploads.register(app, db)


# -----------------------------------------------------------------------------
# Context processors
# -----------------------------------------------------------------------------
class _LazySet:
    """A set that is only loaded when a template actually looks inside it, so pages
    that never use it don't pay for the query."""

    def __init__(self, loader):
        self._loader = loader
        self._value = None

    def _get(self) -> set:
        if self._value is None:
            self._value = self._loader()
        return self._value

    def __contains__(self, item) -> bool:
        return item in self._get()

    def __iter__(self):
        return iter(self._get())

    def __len__(self) -> int:
        return len(self._get())


APP_CSS = os.path.join(BACKEND_DIR, "static", "css", "app.css")


def _asset_version() -> str:
    """The ?v= of our stylesheet and scripts, made from what's in them (and in the service
    worker and its offline page): a phone never pairs new pages with an old stylesheet, and
    an update that leaves them alone doesn't make everyone fetch them again."""
    found = hashlib.sha256()
    scripts = os.path.join(app.static_folder, "js")
    files = [APP_CSS] + [os.path.join(scripts, name) for name in sorted(os.listdir(scripts))]
    files += [os.path.join(app.root_path, "templates", n) for n in ("sw.js", "offline.html")]
    for path in files:
        with open(path, "rb") as f:
            found.update(f.read())
    return found.hexdigest()[:10]


ASSET_VERSION = _asset_version()
RELEASE = (os.getenv("RENDER_GIT_COMMIT") or "").strip()[:8]  # what's live, for feedback


@app.context_processor
def inject_globals():
    return {
        "quick_options": QUICK_OPTIONS,
        "csrf_token": generate_csrf,
        "program_favorite_slugs": _LazySet(lambda: set(favorites.slugs("program"))),
        "asset_v": _asset_version() if DEV_RELOAD else ASSET_VERSION,
        "app_name": APP_NAME,
        "together_text": tr.together_text,
        "theme_pref": _theme_pref(),
        "mail_enabled": MAIL_ENABLED,
        "canonical_url": (f"https://{CANONICAL_HOST}{request.path}" if CANONICAL_HOST else None),
        "site_url": _public_url("home").rstrip("/"),
        "bootstrap_css": assets.bootstrap_css(),
        "bootstrap_js": assets.bootstrap_js(),
        **_brand_assets(),
    }


BRAND_DIR = os.path.join(BACKEND_DIR, "static", "img", "brand")
BRAND_FILES = {
    "brand_logo": "logo-128.png",
    "brand_icon_32": "favicon-32.png",
    "brand_icon_180": "apple-touch-icon.png",
}


def _brand_assets() -> Dict[str, Optional[str]]:
    """URLs for brand images that exist on disk (the templates hide missing ones)."""
    return {
        key: (
            url_for("static", filename=f"img/brand/{name}")
            if os.path.exists(os.path.join(BRAND_DIR, name))
            else None
        )
        for key, name in BRAND_FILES.items()
    }


# -----------------------------------------------------------------------------
# Helper (template fallback)
# -----------------------------------------------------------------------------
def render_or_fallback(template_name: str, **ctx):
    """
    Render a template, but if it's missing (or broken), return a readable fallback HTML page
    instead of crashing into a generic 500.
    """
    try:
        return render_template(template_name, **ctx)
    except TemplateNotFound:
        app.logger.exception("Template missing: %s", template_name)

        # Keep lines short for flake8
        html = (
            '<div style="max-width:820px;margin:40px auto;font-family:Arial,sans-serif;">'
            "<h1>Template missing</h1>"
            f"<p><b>{template_name}</b> was not found in your templates folder.</p>"
            "<p>Fix: create <code>backend/templates/"
            f"{template_name}"
            "</code> (or update the filename in app.py).</p>"
            "<hr/>"
            '<p><a href="/programs">Back to programs</a></p>'
            "</div>"
        )
        return render_template_string(html), 500
    except Exception:
        app.logger.exception("Template error while rendering: %s", template_name)
        html = (
            '<div style="max-width:820px;margin:40px auto;font-family:Arial,sans-serif;">'
            "<h1>Template error</h1>"
            f"<p>There is a rendering error in <b>{template_name}</b>.</p>"
            "<p>Check <code>instance/logs/app.log</code> for the exact traceback.</p>"
            "<hr/>"
            '<p><a href="/programs">Back to programs</a></p>'
            "</div>"
        )
        return render_template_string(html), 500


# -----------------------------------------------------------------------------
# Discovery: training environment, muscle groups, Muscle Mixer, favorites,
# curated collections. Taxonomy keys come from taxonomy.py.
# -----------------------------------------------------------------------------
ENV_COOKIE = "nfg_env"
LEVEL_COOKIE = "nfg_level"
THEME_COOKIE = "nfg_theme"  # "light" | "dark"; absent = follow the device
THEMES = ("light", "dark", "system")


def _theme_pref() -> str:
    value = (request.cookies.get(THEME_COOKIE) or "").strip().lower()
    return value if value in ("light", "dark") else "system"


def _set_theme_cookie(resp, choice: Optional[str]) -> None:
    if choice == "system":
        resp.delete_cookie(THEME_COOKIE, samesite="Lax")
    elif choice in ("light", "dark"):
        resp.set_cookie(
            THEME_COOKIE,
            choice,
            max_age=60 * 60 * 24 * 365,
            samesite="Lax",
            secure=IS_HOSTED,
            httponly=False,  # the menu toggle updates it from JS without a round trip
        )


@app.route("/theme", methods=["POST"])
def set_theme():
    """The Account page's theme switch, the menu's without JS, and the menu's background
    save for members (JS applies it at once). A member's choice is kept on the account,
    so signing in on another phone or computer brings it along."""
    choice = (request.form.get("theme") or "").strip().lower()
    if choice not in THEMES:
        abort(400)
    resp = redirect(_safe_next_url(default_endpoint="home"))
    _set_theme_cookie(resp, choice)
    g._set_theme = choice  # _sync_training_profile saves it for members
    return resp


DEFAULT_ENV = "gym"  # the setting that shows everything, until someone picks Home or Hybrid
MIX_MAX_GROUPS = 6
LEVEL_ORDER = {"Beginner": 0, "Intermediate": 1, "Advanced": 2}

try:
    CURATED = curation.load_collections()
except curation.CurationError as e:
    app.logger.warning("Curated collections not loaded: %s", e)
    CURATED = {}


def _current_env() -> str:
    """Training setting from ?env=, else the remembered cookie, else the default (gym)."""
    requested = _norm_choice(request.args.get("env"))
    if requested in tx.ENVIRONMENTS:
        if requested != _norm_choice(request.cookies.get(ENV_COOKIE)):
            g._set_env = requested
        return requested
    saved = _norm_choice(request.cookies.get(ENV_COOKIE))
    return saved if saved in tx.ENVIRONMENTS else DEFAULT_ENV


def _current_level() -> str:
    """Session/Mixer level from ?level=, else the remembered cookie (shared with programs)."""
    requested = _norm_choice(request.args.get("level"))
    if requested in sb.LEVELS:
        if requested != _norm_choice(request.cookies.get(LEVEL_COOKIE)):
            g._set_level = requested
        return requested
    saved = _norm_choice(request.cookies.get(LEVEL_COOKIE))
    return saved if saved in sb.LEVELS else sb.DEFAULT_LEVEL


LEVEL_CHOICES = [(k, tx.LEVELS[k]["label"]) for k in sb.LEVELS if k in tx.LEVELS]


# -----------------------------------------------------------------------------
# The library in memory (library_cache.py): Home, Exercises, sessions and the exercise
# pages all read it, visitors and admins alike. Downloaded once per worker, then only when
# it changed; an admin POST makes the next reader check, content syncs from the CLI show up
# within LIBRARY_CHECK_SECONDS. LIBRARY_CACHE_SECONDS=0 turns it off (tests).
# -----------------------------------------------------------------------------
LIBRARY_CACHE_SECONDS = int(os.getenv("LIBRARY_CACHE_SECONDS", "60"))
LIBRARY_CHECK_SECONDS = 60
_library = library_cache.LibraryCache(
    lambda: list(db.workouts.find({})),
    lambda: library_cache.stamp(db.workouts),
    log=app.logger.warning,
)


def _invalidate_library_cache() -> None:
    _library.expire()
    _picks_snapshot["at"] = 0.0
    _picks_snapshot["doc"] = None


# Coach's Picks: the content file is the seed; Admin → Coach's Picks saves an override in
# `curated_collections` (key "coach-picks"). Cached like the library, cleared on admin POSTs.
PICKS_KEY = "coach-picks"
_picks_snapshot: Dict[str, object] = {"at": 0.0, "doc": None}


def _coach_picks() -> dict:
    """{"title", "subtitle", "items": [slugs], "source": "admin" | "file"}."""
    now = monotonic()
    cached = _picks_snapshot["doc"]
    fresh = (
        LIBRARY_CACHE_SECONDS > 0 and now - float(_picks_snapshot["at"]) <= LIBRARY_CHECK_SECONDS
    )
    if cached is not None and fresh and not getattr(current_user, "is_admin", False):
        return cached  # type: ignore[return-value]
    seed = CURATED.get(PICKS_KEY) or {}
    picks = {
        "title": seed.get("title") or "Coach's Picks",
        "subtitle": seed.get("subtitle") or "",
        "items": list(seed.get("items") or []),
        "source": "file",
    }
    try:
        doc = db.curated_collections.find_one({"key": PICKS_KEY})
    except PyMongoError as e:
        app.logger.warning("Coach's Picks override unavailable: %s", e)
        doc = None
    if doc and isinstance(doc.get("items"), list):
        picks.update(
            title=doc.get("title") or picks["title"],
            subtitle=doc.get("subtitle") if doc.get("subtitle") is not None else picks["subtitle"],
            items=[s for s in doc["items"] if isinstance(s, str)],
            source="admin",
            updated_at=doc.get("updated_at"),
        )
    _picks_snapshot["doc"] = picks
    _picks_snapshot["at"] = now
    return picks


def _public_library() -> List[dict]:
    """Every exercise this viewer may see (admins: drafts too). Treat the docs as read-only:
    copy before adding keys (``dict(doc)``), because everyone shares one list."""
    if LIBRARY_CACHE_SECONDS <= 0:
        return list(db.workouts.find(_public_workout_query()))
    is_admin = bool(getattr(current_user, "is_admin", False))
    check_now = is_admin and not getattr(g, "_library_checked", False)
    g._library_checked = True
    try:
        return _library.get(is_admin, LIBRARY_CHECK_SECONDS, check_now=check_now)
    except PyMongoError as e:
        app.logger.warning("Library unavailable: %s", e)
        return []


def _in_env(doc: dict, env: str) -> bool:
    """Python twin of _env_filter. Empty env = the whole library; each setting
    includes the ones below it (home < hybrid < gym), already baked into
    `environments` by the content sync."""
    if not env:
        return True
    envs = doc.get("environments")
    return env in envs if isinstance(envs, list) else envs == env


def _library_for_env(env: str) -> List[dict]:
    return [d for d in _public_library() if _in_env(d, env)]


@app.after_request
def _clear_library_after_admin_write(resp):
    if request.method == "POST" and request.path.startswith("/admin"):
        _invalidate_library_cache()
    return resp


def _env_filter(env: str) -> Optional[dict]:
    """Mongo filter for a training setting; empty env = no filter."""
    if env in tx.ENVIRONMENTS:
        return {"environments": env}
    return None


def _with_metadata_fallbacks(w: dict) -> dict:
    """Fill the legacy taxonomy fields for older documents that lack them."""
    w["primary_muscle"] = w.get("primary_muscle") or _primary_muscle_from_doc(w)
    w["movement_pattern"] = w.get("movement_pattern") or _infer_movement_from_primary_muscle(
        w.get("primary_muscle")
    )
    w["equipment"] = w.get("equipment") or _infer_equipment_from_style(w.get("style"))
    w["difficulty_tier"] = w.get("difficulty_tier") or _infer_difficulty_tier_from_level(
        w.get("level")
    )
    return w


def _group_counts(env: str) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for doc in _library_for_env(env):
        for key in doc.get("primary_groups") or []:
            counts[key] = counts.get(key, 0) + 1
    return counts


def _group_cards(env: str) -> List[dict]:
    counts = _group_counts(env)
    return [
        {"key": key, "label": grp["label"], "color": grp["color"], "count": counts.get(key, 0)}
        for key, grp in tx.MUSCLE_GROUPS.items()
    ]


def _clean_groups(values: List[str]) -> List[str]:
    """The muscles picked in the Mixer (`g`, repeated), in the order they were tapped."""
    keys = [_norm_choice(v) for v in values]
    return [k for k in dict.fromkeys(keys) if k in tx.MUSCLE_GROUPS][:MIX_MAX_GROUPS]


def _selected_groups() -> List[str]:
    return _clean_groups(request.args.getlist("g"))


def _exercises_by_slugs(slugs: List[str], limit: int = 12) -> List[dict]:
    """Published exercises for the given slugs, keeping the given order."""
    if not slugs:
        return []
    by_slug = {d["slug"]: d for d in _public_library() if d.get("slug")}
    return [_with_metadata_fallbacks(dict(by_slug[s])) for s in slugs if s in by_slug][:limit]


def _picked_exercises(picks: dict) -> List[dict]:
    return _exercises_by_slugs(picks.get("items", []), limit=12)


def _api_coach_picks() -> dict:
    picks = _coach_picks()
    return dict(picks, items=_picked_exercises(picks))


# -----------------------------------------------------------------------------
# Favorites (favorites.py): what a list shows of each kind of thing with a heart
# -----------------------------------------------------------------------------
def _dots(*facts) -> str:
    return " · ".join(str(f) for f in facts if f)


def _count(n: int) -> str:
    return f"{n} exercise{'' if n == 1 else 's'}"


def _minutes(n) -> str:
    return f"{n} min" if n else ""


def _favorite_session(key: str, _info: dict) -> Optional[dict]:
    preset = tx.SESSION_PRESETS.get(key)
    if not preset:
        return None
    level, env = g.get("trains") or (_current_level(), _current_env())
    pool = _library_for_env(env)
    plan = session_content.build(preset, level, env, _public_library(), pool, with_options=False)
    return {
        "title": preset["label"],
        "text": _dots(_count(len(plan["main"])), _minutes(plan["minutes"])),
        "color": preset["split_color"],
        "drawing": preset["split"],
        "href": url_for("workouts_mix", p=key),
        "fields": [("from", "session"), ("p", key), ("level", level), ("env", env)],
        "train_key": _train_key("session", key, level, env, ""),
    }


def _favorite_coach(slug: str, _info: dict) -> Optional[dict]:
    doc = coach_workouts.find(slug)
    if not doc:
        return None
    w = coach_workouts.card(doc)
    return {
        "title": w["title"],
        "text": _dots(f"Coach {coach.COACH}", _minutes(w["minutes"])),
        "color": w["color"],
        "picture": w["picture"],
        "href": url_for("coach_workout", slug=slug),
        "fields": w["fields"],
        "train_key": w["train_key"],
    }


def _favorite_hubs() -> Dict[str, dict]:
    """The programs with a heart, and those with a day that has one: one query for a list."""
    if "favorite_hubs" not in g:
        slugs = favorites.slugs("program") + [s.split("~")[0] for s in favorites.slugs("day")]
        found = []
        if slugs:
            found = db.programs.find(_public_program_query({"kind": "hub", "slug": {"$in": slugs}}))
        g.favorite_hubs = {h["slug"]: h for h in found}
    return g.favorite_hubs


def _favorite_program(slug: str, _info: dict) -> Optional[dict]:
    hub = _favorite_hubs().get(slug) or (None if own_programs.is_own(slug) else _find_hub(slug))
    if not hub:
        return None
    library = {d["slug"]: d for d in _public_library() if d.get("slug")}
    return {
        "title": hub.get("title") or "Program",
        "text": _dots(hub.get("duration_label") or "Program", hub.get("goal")),
        "color": hub.get("accent") or "",
        "picture": _program_poster(hub, library)["picture"],
        "drawing": "full-body",
        "href": url_for("program_detail", slug=slug),
    }


def _day_slug(hub_slug: str, level: str, env: str, day_key: str) -> str:
    return "~".join((hub_slug, level, env, day_key))


def _day_brief(hub: dict, day: dict) -> dict:
    """What a favorite day of a program, and the picture of a shared one, show."""
    return {
        "title": day.get("name") or "Day",
        "program": hub.get("title") or "Program",
        "count": len(day["items"]),
        "minutes": day.get("minutes") or 0,
        "color": day.get("color") or "",
        "drawing": next_up.drawing_of(day),
        "picture": next((i["exercise"]["slug"] for i in day["items"] if _drawn(i["exercise"])), ""),
    }


def _look_up_day(slug: str) -> Optional[dict]:
    """ "<program>~<level>~<setting>~<day>": the first week that has it."""
    hub_slug, level, env, day_key = (slug.split("~") + [""] * 4)[:4]
    hub = None if own_programs.is_own(hub_slug) else _find_hub(hub_slug)
    lv, en, track = _program_choice(hub_slug, level, env) if hub else ("", "", None)
    if not track or _day_slug(hub_slug, lv, en, day_key) != slug:
        return None
    label = track.get("duration_label") or hub.get("duration_label")
    plan = _track_plan(track, _week_count_from_duration_label(label))
    day = next((d for w in plan for d in w["days"] if d["key"] == day_key), None)
    return _day_brief(hub, day) if day else None


def _favorite_day(slug: str, info: dict) -> Optional[dict]:
    hub_slug, level, env, day_key = (slug.split("~") + [""] * 4)[:4]
    if not info or hub_slug not in _favorite_hubs():
        return None
    return {
        "title": info["title"],
        "text": _dots(info["program"], _minutes(info["minutes"])),
        "color": info["color"],
        "drawing": info["drawing"],
        "href": url_for("program_day", hub_slug=hub_slug, level=level, env=env, day_key=day_key),
        "fields": [
            *(("from", "program"), ("hub", hub_slug), ("day", day_key)),
            *(("level", level), ("env", env)),
        ],
        "train_key": "",  # which week it is shows when it starts
    }


def _favorite_exercise(slug: str, _info: dict) -> Optional[dict]:
    doc = next(iter(_exercises_by_slugs([slug], 1)), None)
    if not doc:
        return None
    thumb = exercise_thumb(doc, move=True)
    return {
        "title": doc.get("name") or "Exercise",
        "text": _dots(doc.get("equipment_label") or doc.get("equipment"), doc.get("level")),
        "color": thumb["color"],
        "picture": thumb["src"],
        "href": url_for("workout_detail", slug=slug),
        "doc": doc,
    }


def _favorite_recipe(slug: str, _info: dict) -> Optional[dict]:
    r = nutrition.BY_SLUG.get(slug)
    return r and {
        "title": r["name"],
        "text": _dots(f"{r['macros']['kcal']} kcal", f"{r['macros']['protein']} g protein"),
        "color": r["color"],
        "number": r["macros"]["protein"],
        "href": url_for("recipe_detail", slug=slug),
    }


favorites = Favorites(
    db,
    owner_key=_progress_owner_key,
    makers={
        "session": _favorite_session,
        "coach": _favorite_coach,
        "day": _favorite_day,
        "program": _favorite_program,
        "exercise": _favorite_exercise,
        "recipe": _favorite_recipe,
    },
    look_up={"day": _look_up_day},
)
app.jinja_env.globals["is_favorite"] = favorites.has


@app.route("/favorites/<item_type>/<slug>/toggle", methods=["POST"])
def favorite_toggle(item_type, slug):
    """The heart. site.js says which way it should be (`on`) and stays on the page."""
    on = {"1": True, "0": False}.get(request.form.get("on") or "")
    if not favorites.put(item_type, slug, on):
        abort(404)
    if request.form.get("on"):
        return "", 204
    next_url = (request.form.get("next") or "").strip()
    return redirect(
        next_url if _is_safe_local_path(next_url) else url_for("train_index", tab="favorites")
    )


@app.route("/workouts/mix")
def workouts_mix():
    env = _current_env()
    level = _current_level()
    preset = tx.SESSION_PRESETS.get(_norm_choice(request.args.get("p")))
    if preset:
        return _render_session(preset, env, level)
    return _render_mix(_selected_groups(), env, level, lambda keys: url_for("workouts_mix", g=keys))


def _render_mix(groups: List[str], env: str, level: str, link, adding: Optional[dict] = None):
    """The Muscle Mixer. `link(muscles)` is this page with other muscles picked. `adding`: the
    day of a program it's for ({"day", "href", "back"}, own_routes.py)."""
    counts = sb.mix_counts(_library_for_env(env), level)

    def toggle_url(key: str) -> str:
        if key in groups:
            return link([x for x in groups if x != key])
        return link((groups + [key])[-MIX_MAX_GROUPS:])

    groups_meta = {
        key: {
            "label": grp["label"],
            "color": grp["color"],
            "count": counts.get(key, 0),
            "on": key in groups,
            "href": toggle_url(key),
        }
        for key, grp in tx.MUSCLE_GROUPS.items()
    }
    picked = [
        {
            "key": key,
            "label": tx.MUSCLE_GROUPS[key]["label"],
            "color": tx.MUSCLE_GROUPS[key]["color"],
            "remove": toggle_url(key),
        }
        for key in groups
    ]
    built = sb.build_mix(_library_for_env(env), groups, level, popularity.RANK)
    for tier in built["tiers"]:
        for item in tier["items"]:
            _with_metadata_fallbacks(item)
    for item in built["more"]:
        _with_metadata_fallbacks(item)
    body = bodymap.body_groups()
    return render_template(
        "mix.html",
        adding=adding,
        mix_title=_mix_title(groups),
        train_key=_train_key("mix", ",".join(groups), level, env) if groups else "",
        train_fields=[("from", "mix"), ("level", level), ("env", env)] + [("g", k) for k in groups],
        env=env,
        level=level,
        level_choices=LEVEL_CHOICES,
        level_urls={
            k: (
                url_for("workouts_mix", g=groups, level=k)
                if groups
                else url_for("workouts_mix", level=k)
            )
            for k, _ in LEVEL_CHOICES
        },
        environments=tx.ENVIRONMENTS,
        env_extra={"g": groups},
        muscle_groups=tx.MUSCLE_GROUPS,
        groups=groups,
        groups_meta=groups_meta,
        body_groups=body,
        other_groups=[k for k in tx.MUSCLE_GROUPS if k not in body],
        figures=[bodymap.figure(view) for view in bodymap.VIEWS],
        picked=picked,
        clear_url=link([]),
        tiers=built["tiers"],
        more=built["more"],
        workout_count=built["count"],
        workout_minutes=_mix_minutes(built),
        max_groups=MIX_MAX_GROUPS,
        saved_slugs=set(favorites.slugs("exercise")),
    )


def _mix_title(groups: List[str]) -> str:
    return " + ".join(tx.MUSCLE_GROUPS[k]["label"] for k in groups)


def _mix_minutes(built: dict) -> int:
    """About how long a mixed workout takes: every set and its rest."""
    main = [item for tier in built["tiers"] for item in tier["items"]]
    return session_content.minutes(
        {"sets": len(it["rows"]), "reps": it["reps"], "rest": f"{it['rest_seconds']} s"}
        for it in tr.items_from_session({"main": main})
    )


@app.route("/workouts/mix/preview")
def workouts_mix_preview():
    """What the Mixer would build from these muscles, for Home: it fills in as you tap.
    Reads the library in memory only."""
    level = _form_choice(request.args, "level", sb.LEVELS, sb.DEFAULT_LEVEL)
    env = _form_choice(request.args, "env", tx.ENVIRONMENTS, DEFAULT_ENV)
    built = sb.build_mix(_library_for_env(env), _selected_groups(), level, popularity.RANK)
    names = [item.get("name") for tier in built["tiers"] for item in tier["items"]]
    resp = jsonify({"count": built["count"], "minutes": _mix_minutes(built), "names": names})
    resp.headers["Cache-Control"] = "private, max-age=120"
    return resp


def _session_adds(split_key: str) -> List[str]:
    """Add options picked on a session page (?add=calves); old ?g= add-on links still work."""
    allowed = sb.add_options_for(split_key)
    raw = request.args.getlist("add") + [
        sb.LEGACY_ADD.get(_norm_choice(x), "") for x in request.args.getlist("g")
    ]
    out: List[str] = []
    for value in raw:
        key = _norm_choice(value)
        if key in allowed and key not in out:
            out.append(key)
    return out


def _train_key(kind: str, *parts) -> str:
    """Identity of a workout source ("program:<track>:<week>:<day>"…): pressing Start on
    the workout already in progress resumes it, and its page says "Resume"."""
    return ":".join([kind] + [str(p) for p in parts])


def _session_title(preset: dict, split: dict) -> str:
    if preset["label"] == split["label"]:
        return preset["label"]
    if preset["label"].startswith("Full"):
        return split["label"]
    return f"{split['label']} · {preset['label']}"


def _session_own(owner: str, list_key: str) -> dict:
    """What the viewer changed in a session: {"swaps": {the list's exercise: their pick},
    "order": [the list's exercises, the way they dragged them]}."""
    found = {}
    if owner:
        key = {"viewer_id": owner, "list": list_key}
        found = db.session_swaps.find_one(key, {"swaps": 1, "order": 1}) or {}
    swaps, order = found.get("swaps"), found.get("order")
    return {
        "swaps": swaps if isinstance(swaps, dict) else {},
        "order": order if isinstance(order, list) else [],
    }


def _keep_session_own(key: dict, own: dict) -> None:
    """Save that, or forget it when nothing is left."""
    if own["swaps"] or own["order"]:
        db.session_swaps.update_one(
            key, {"$set": dict(own, updated_at=datetime.datetime.utcnow())}, upsert=True
        )
    else:
        db.session_swaps.delete_one(key)


def _build_session(
    preset: dict,
    env: str,
    level: str,
    adds: List[str],
    *,
    with_options: bool = False,
    own: Optional[dict] = None,
) -> dict:
    """A session as this viewer has it: Nate's list, their saved swaps and order, their
    add-ons. The page, Start, Save and the app all come through here."""
    if own is None:
        list_key = session_content.list_key(preset["key"], level, env)
        own = _session_own(_progress_owner_key(), list_key)
    return session_content.build(
        preset,
        level,
        env,
        _public_library(),
        _library_for_env(env),
        adds=adds,
        swaps=own["swaps"],
        order=own["order"],
        with_options=with_options,
    )


def _render_session(preset: dict, env: str, level: str):
    """A session page, e.g. /workouts/mix?p=pull-vertical&level=intermediate&add=traps."""
    split = next(s for s in tx.SESSION_SPLITS if s["key"] == preset["split"])
    adds = _session_adds(split["key"])
    built = _build_session(preset, env, level, adds, with_options=True)
    for key in ("warmup", "main", "secondary"):
        for item in built[key]:
            _with_metadata_fallbacks(item)

    def session_url(key: Optional[str] = None, next_adds: Optional[List[str]] = None, **extra):
        args: Dict[str, object] = {"p": key or preset["key"]}
        chosen = adds if next_adds is None else next_adds
        if chosen:
            args["add"] = chosen
        args.update(extra)
        return url_for("workouts_mix", **args)

    focus_options = [
        {"label": p["label"], "href": session_url(p["key"]), "active": p["key"] == preset["key"]}
        for p in split["presets"]
    ]
    add_options = []
    for key in sb.add_options_for(split["key"]):
        on = key in adds
        nxt = [a for a in adds if a != key] if on else adds + [key]
        add_options.append(
            {
                "key": key,
                "label": sb.ADD_OPTIONS[key]["label"],
                "color": sb.add_option_color(key),
                "on": on,
                "href": session_url(next_adds=nxt),
            }
        )
    fields = [("p", preset["key"]), ("level", level), ("env", env)] + [("add", a) for a in adds]
    return render_template(
        "session.html",
        # Not "session": that name is Flask's session object in every template.
        preset=preset,
        session_title=_session_title(preset, split),
        plan=built,
        train_key=_train_key("session", preset["key"], level, env, ",".join(adds)),
        train_fields=[("from", "session")] + fields,
        swap_fields=fields,
        focus_options=focus_options if len(focus_options) > 1 else [],
        add_options=add_options,
        env=env,
        level=level,
        level_choices=LEVEL_CHOICES,
        level_urls={k: session_url(level=k) for k, _ in LEVEL_CHOICES},
        environments=tx.ENVIRONMENTS,
        show_env=not session_content.same_everywhere(preset["key"]),
        env_extra={"p": preset["key"], "add": adds},
        saved_slugs=set(favorites.slugs("exercise")),
    )


def _swap_key(preset: dict, env: str, level: str) -> dict:
    """The `session_swaps` record of the viewer's picks for one session, level and setting."""
    return {
        "viewer_id": _progress_owner_key(),
        "list": session_content.list_key(preset["key"], level, env),
    }


def _swap_in_session(
    preset: dict, env: str, level: str, adds: List[str], slot: str, wanted: str
) -> bool:
    """Save a swap (or, with the original exercise, undo it). False when it isn't one of
    the choices the session offers. The website and the app's API both use it."""
    built = _build_session(preset, env, level, adds, with_options=True)
    pick = session_content.clean_pick(built, slot, wanted)
    if pick is None:
        return False
    key = _swap_key(preset, env, level)
    own = _session_own(key["viewer_id"], key["list"])
    own["swaps"].pop(slot, None)
    if pick:
        own["swaps"][slot] = pick
    _keep_session_own(key, own)
    return True


def _order_session(preset: dict, env: str, level: str, adds: List[str], wanted: List[str]) -> None:
    """Save the way somebody dragged a session (the list's exercises, in their new order)."""
    key = _swap_key(preset, env, level)
    own = _session_own(key["viewer_id"], key["list"])
    plan = _build_session(preset, env, level, adds, own=dict(own, order=[]))
    own["order"] = session_content.clean_order(plan, wanted, own["order"])
    _keep_session_own(key, own)


def _step_in_session(
    preset: dict, env: str, level: str, adds: List[str], slot: str, step: int
) -> None:
    """One place up (-1) or down (1), for who can't drag."""
    built = _build_session(preset, env, level, adds)
    for role in ("main", "secondary"):
        slots = [i["slot"] for i in built[role]]
        if slot in slots:
            n = slots.index(slot)
            to = max(0, min(len(slots) - 1, n + step))
            slots.insert(to, slots.pop(n))
            other = [i["slot"] for i in built["secondary" if role == "main" else "main"]]
            _order_session(preset, env, level, adds, slots + other)


@app.route("/session/<key>/<level>/<env>")
def session_page(key, level, env):
    """A session by the address people share: what it was for whoever sent it, and the level and
    setting of whoever opens it stay as they are."""
    preset = tx.SESSION_PRESETS.get(key)
    if not preset or level not in sb.LEVELS or env not in tx.ENVIRONMENTS:
        abort(404)
    return _render_session(preset, env, level)


@app.route("/workouts/session/swap", methods=["POST"])
def session_swap():
    """Swap an exercise in a session for good (`pick` = "<the list's exercise>|<new one>"),
    move one (`move` = "<exercise>|up" or "|down", or `order`, all of them, after a drag), or
    put the session back as it was (`reset`). Saved per person, session, level and setting."""
    preset = tx.SESSION_PRESETS.get(_norm_choice(request.form.get("p")))
    if not preset or not _progress_owner_key():
        abort(404)
    level = _form_choice(request.form, "level", sb.LEVELS, _current_level())
    env = _form_choice(request.form, "env", tx.ENVIRONMENTS, _current_env())
    allowed = sb.add_options_for(preset["split"])
    adds = [a for a in map(_norm_choice, request.form.getlist("add")) if a in allowed]
    anchor = None
    if request.form.get("reset"):
        db.session_swaps.delete_one(_swap_key(preset, env, level))
    elif request.form.get("order"):
        _order_session(preset, env, level, adds, request.form["order"].split(","))
    elif request.form.get("move"):
        slot, _, way = request.form["move"].partition("|")
        _step_in_session(preset, env, level, adds, slot, -1 if way == "up" else 1)
        anchor = f"x-{slugify(slot)}"
    else:
        slot, _, wanted = (request.form.get("pick") or "").partition("|")
        if _swap_in_session(preset, env, level, adds, slot, wanted):
            anchor = f"x-{slot}"
        else:
            flash("That swap isn't available any more. Pick another one.", "warning")
    args = {"p": preset["key"], "level": level, "env": env}
    if adds:
        args["add"] = adds
    return redirect(url_for("workouts_mix", _anchor=anchor, **args))


def _home_splits(env: str, level: Optional[str] = None) -> List[dict]:
    """One card per session split for Home (Push, Pull, Lower, Arms, Core, Stretching).

    The card opens the split's first preset that has exercises (normally the full
    session) and says how many exercises it has and how long it takes at the viewer's
    level; its focus variants are listed on the card and switchable on the session page.
    Splits with nothing behind them are hidden.
    """
    level = level or _current_level()
    library, pool = _public_library(), _library_for_env(env)
    splits = []
    for split in tx.SESSION_SPLITS:
        if split.get("home") is False:
            continue
        lead = None
        for p in split["presets"]:
            preset = tx.SESSION_PRESETS[p["key"]]
            built = session_content.build(preset, level, env, library, pool, with_options=False)
            if built["main"]:
                lead = (p, built)
                break
        if not lead:
            continue
        preset, built = lead
        splits.append(
            {
                "key": split["key"],
                "label": split["label"],
                "color": split["color"],
                "covers": preset["covers"],
                "count": len(built["main"]),
                "minutes": built["minutes"],
                "href": url_for("workouts_mix", p=preset["key"]),
                "preset": preset["key"],
                "train_key": _train_key("session", preset["key"], level, env, ""),
                "focus": [p["short"] for p in split["presets"] if p.get("short")],
            }
        )
    return splits


NEXT_TIME = "Done for today. Next:"


def _up_next(splits: List[dict], cards: List[dict], lately: dict) -> Optional[dict]:
    """Home's first card: today's day of the program they're in, or the session that has waited
    longest (next_up.py). None for someone who hasn't trained lately. `splits` get `ago`."""
    today = nutrition.local_today()
    last, days = lately["last"], lately["days"]
    for split in splits:
        split["ago"] = next_up.ago(last.get(split["key"], ""), today)
    done_today = today.isoformat() in days
    going = [c for c in cards if c.get("next") and not c.get("finished")]
    card = max(going, key=lambda c: c["last"], default=None)
    if card and next_up.follows_program(card["last"], days, today):
        day = card["next"]
        fields = [("from", "program"), ("hub", card["slug"]), ("week", day["week"])]
        fields += [("day", day["day"]), ("level", day["level"]), ("env", day["env"])]
        plan = f"{card.get('title') or 'Program'} · week {day['week']}"
        return dict(
            day,
            above=NEXT_TIME if done_today else plan,
            title=day["name"],
            why=plan if done_today else next_up.planned(day.get("weekday"), today),
            href=card["href"],
            see="See the day",
            fields=fields,
        )
    key = next_up.longest_waiting(last, [s["key"] for s in splits], today) if days else None
    if not key:
        return None
    split = next(s for s in splits if s["key"] == key)
    ago = split["ago"]
    return {
        "above": NEXT_TIME if done_today else "Next for you",
        "title": split["label"],
        "why": f"Last trained {ago.lower()}" if ago else "Not in the last 4 weeks",
        "split": key,
        "color": split["color"],
        "exercises": split["count"],
        "minutes": split["minutes"],
        "href": split["href"],
        "see": "See it first",
        "train_key": split["train_key"],
        "fields": [("from", "session"), ("p", split["preset"])],
    }


# -----------------------------------------------------------------------------
# Public pages
# -----------------------------------------------------------------------------
@app.route("/")
def home():
    env = _current_env()
    # One query for both shelves (featured, else hubs), split here in the same order.
    home_candidates = list(
        db.programs.find(_public_program_query({"$or": [{"show_on_home": True}, {"kind": "hub"}]}))
        .sort([("order", 1), ("created_at", -1)])
        .limit(50)
    )
    owner_key = _progress_owner_key()
    level = _current_level()
    current = (_latest_progress_row(owner_key) or {}).get("hub_slug")

    def shelf(found: List[dict]) -> List[dict]:
        """Six of them: the one they're in, then the ones for their goal, level and place."""
        found = onboarding.best_first(onboarding.goal_of(), found, level, env)
        return sorted(found, key=lambda p: p.get("slug") != current)[:6]

    featured_programs = shelf([p for p in home_candidates if p.get("show_on_home") is True])
    hub_programs = shelf([p for p in home_candidates if p.get("kind") == "hub"])
    mine = sorted(own_builder.hubs(), key=lambda p: p["slug"] != current)
    program_cards = _program_cards((mine + (featured_programs or hub_programs))[:6])
    picks = _coach_picks()

    # The Muscle Mixer's chips: groups with exercises behind them in this setting; one with
    # nothing at this level stays in place, switched off, so the chips don't jump around.
    splits = _home_splits(env, level)
    lately = training_routes.trained_lately(
        db,
        owner_key,
        nutrition.local_today(),
        _training_exercise_lookup,
        programs=bool(current),
    )
    going = program_cards
    if current and current not in {c.get("slug") for c in program_cards}:  # not featured
        going = _program_cards([h for h in [_find_hub(current)] if h])
    up_next = _up_next(splits, going, lately)
    counts = sb.mix_counts(_library_for_env(env), level)
    in_setting = _group_counts(env)
    mix_chips = [
        {"key": k, "label": g["label"], "color": g["color"], "available": bool(counts.get(k))}
        for k, g in tx.MUSCLE_GROUPS.items()
        if counts.get(k) or in_setting.get(k)
    ]
    return render_template(
        "home.html",
        name=APP_NAME,
        env=env,
        environments=tx.ENVIRONMENTS,
        level=level,
        levels={k: {"label": label} for k, label in LEVEL_CHOICES},
        splits=splits,
        up_next=up_next,
        week=next_up.week(lately["days"], nutrition.local_today()) if up_next else [],
        mix_chips=mix_chips,
        mix_max=MIX_MAX_GROUPS,
        # His workouts once there are any; the exercises move to the Exercises page then.
        coach_cards=coach_workouts.cards(limit=8),
        coach_picks=[] if coach_workouts.docs() else _picked_exercises(picks),
        coach_picks_meta=picks,
        favorite_rows=favorites.rows(limit=12),
        featured_programs=featured_programs,
        home_programs=onboarding.with_recommendation(
            onboarding.goal_of(), program_cards, level, env
        ),
        active_workout=training_routes.active_card(db, owner_key),
        show_setup=onboarding.needs_setup(),
    )


@app.route("/about")
def about_page():
    return render_template("about.html")


@app.route("/sources")
def sources_page():
    """What the calorie, macro, weight and training numbers are based on (Apple asks for it)."""
    return render_template("sources.html", sources=sources)


# -----------------------------------------------------------------------------
# Public: Programs
# -----------------------------------------------------------------------------
@app.route("/programs")
def programs_index():
    programs = list(
        db.programs.find(_public_program_query({"kind": "hub"}))
        .sort([("order", 1), ("created_at", -1)])
        .limit(50)
    )
    cards = onboarding.train_order(onboarding.goal_of(), _program_cards(programs))
    picked = (request.args.get("for") or "").strip()
    return render_template(
        "programs.html",
        programs=cards,
        own_tiles=_own_tiles(),
        coach_cards=coach_workouts.cards(limit=8),
        filters=onboarding.PROGRAM_FILTERS,
        picked=picked if picked in onboarding.PROGRAM_FILTERS else "",
        own_example=own_programs.example_week(),
        build_picture=_picture_url({"slug": "dumbbell-shoulder-press"}),
    )


@app.route("/programs/<slug>/favorite", methods=["POST"])
def program_favorite_toggle(slug):
    if not favorites.put("program", slug):
        abort(404)
    next_url = (request.form.get("next") or "").strip()
    if not _is_safe_local_path(next_url):
        next_url = url_for("programs_index")
    return redirect(next_url)


@app.route("/programs/<slug>")
def program_detail(slug):
    if own_programs.is_own(slug):
        return _render_program_page(_get_hub_or_404(slug))
    program = db.programs.find_one(_public_program_query({"slug": slug}))
    if not program:
        abort(404)

    if program.get("kind") == "hub":
        return _render_program_page(program)

    # A track's own page now lives on its hub, opened with that track's setup.
    if program.get("kind") == "track" and program.get("hub_slug"):
        return redirect(
            url_for(
                "program_detail",
                slug=program["hub_slug"],
                level=_track_level_for_url(program),
                env=_track_env_for_url(program),
            )
        )

    weeks = list(
        db.program_weeks.find({"program_id": program["_id"]}).sort(
            [("week_number", 1), ("order", 1)]
        )
    )

    week_ids = [w["_id"] for w in weeks]
    rows = []
    if week_ids:
        rows = list(
            db.program_items.find({"week_id": {"$in": week_ids}}).sort(
                [("order", 1), ("created_at", 1)]
            )
        )

    rows_by_week = {wid: [] for wid in week_ids}
    for r in rows:
        rows_by_week.setdefault(r["week_id"], []).append(r)

    workout_ids = [r.get("workout_id") for r in rows if r.get("workout_id")]
    workout_map = {}
    if workout_ids:
        ws = list(db.workouts.find({"_id": {"$in": workout_ids}}, {"name": 1, "slug": 1}))
        workout_map = {w["_id"]: w for w in ws}

    return render_template(
        "program_detail.html",
        program=program,
        weeks=weeks,
        rows_by_week=rows_by_week,
        workout_map=workout_map,
    )


# -----------------------------------------------------------------------------
# Programs v2: one page per program (setup, progress, next session, weeks) and a
# day page per program day. Level and Home/Gym are remembered (nfg_level and the
# shared nfg_env cookie); the old level -> environment -> weeks steps redirect here.
# -----------------------------------------------------------------------------
# Day names say the workout type (no more A/B/C), with a colour per type. Full-body days
# each get their own colour so "today" is easy to tell apart from the rest of the week.
DAY_TYPES = (
    ("push", "Push", "#D63A2F"),
    ("pull", "Pull", "#2F64A0"),
    ("legs", "Legs", "#2E8A5F"),
    ("lower", "Lower", "#2E8A5F"),
    ("upper", "Upper", "#6A44A8"),
    ("full body", "Full Body", ""),
    ("core", "Core", "#C79A1E"),
    ("cardio", "Cardio", "#C0392B"),
)
FULL_BODY_DAY_COLORS = ("#6A44A8", "#B5631F", "#1F8A8A", "#9C3F8C", "#2F64A0")
DAY_DEFAULT_COLOR = "#c47c0a"


def _day_style(label: str, full_body_index: int = 0) -> Tuple[str, str]:
    """("Full Body", colour) for "Full Body A"; ("Push", red) for "Push"."""
    base = re.sub(r"\s+(?:[a-d]|[1-9])$", "", (label or "").strip(), flags=re.I).strip()
    low = base.lower()
    for key, name, color in DAY_TYPES:
        if low.startswith(key):
            if key == "full body":
                color = FULL_BODY_DAY_COLORS[full_body_index % len(FULL_BODY_DAY_COLORS)]
            return name, color
    return (base or label or "Day"), DAY_DEFAULT_COLOR


_DAY_WORD = re.compile(r"\b(push|pull|legs?|lower|upper|core)\b", re.I)


def _day_color(title: str) -> str:
    """The day's color from a workout's name: red for "Full Push" ("" if it names no day)."""
    found = _DAY_WORD.search(title or "")
    return _day_style("legs" if found[0].lower() == "leg" else found[0])[1] if found else ""


def _style_days(days: List[dict]) -> None:
    n_full = 0
    for day in days:
        is_full = (day.get("label") or "").lower().startswith("full body")
        day["name"], day["color"] = _day_style(day.get("label") or "", n_full)
        if is_full:
            n_full += 1


def _program_envs(hub_slug: str, level: str) -> List[str]:
    """Home or Gym. Programs no longer offer Hybrid (Nate, 2026-11-16); old Hybrid
    tracks are the gym version and are still used for people who trained on them."""
    envs = _envs_for_hub_level(hub_slug, level)
    shown = [e for e in envs if e != "hybrid"]
    return shown or envs


def _viewer_track(hub_slug: str, level: str, env: str) -> Optional[dict]:
    """The track for this setup. Gym falls back to the old Hybrid track when that's
    where this viewer's progress is, so nobody loses their place."""
    track = _pick_track_for(hub_slug, level, env)
    if env != "gym":
        return track
    hybrid = _pick_track_for(hub_slug, level, "hybrid")
    owner_key = _progress_owner_key()
    if not (hybrid and owner_key and track) or hybrid.get("slug") == track.get("slug"):
        return track or hybrid
    trained = _trained_track_slugs(owner_key, hub_slug)
    return hybrid if hybrid.get("slug") in trained and track.get("slug") not in trained else track


def _trained_track_slugs(owner_key: str, hub_slug: str) -> set:
    """Tracks of this hub the viewer has done days on (one query per request)."""
    cache = g.setdefault("_trained_tracks", {})
    key = (owner_key, hub_slug)
    if key not in cache:
        tracks = [t.get("slug") for t in _tracks_for_hub(hub_slug) if t.get("slug")]
        cache[key] = (
            set(
                db.program_day_progress.distinct(
                    "track_slug", {"viewer_id": owner_key, "track_slug": {"$in": tracks}}
                )
            )
            if tracks
            else set()
        )
    return cache[key]


def _program_choice(hub_slug: str, level, env) -> Tuple[str, str, Optional[dict]]:
    """Level, Home/Gym and track from a link or form (old ?env=hybrid links mean gym)."""
    levels = _levels_for_hub(hub_slug)
    level = _nearest_level(_norm_choice(level), levels)
    envs = _program_envs(hub_slug, level)
    env = _norm_choice(env)
    if env == "hybrid" and "gym" in envs:
        env = "gym"
    if env not in envs:
        env = "gym" if "gym" in envs else (envs[0] if envs else "home")
    return level, env, _viewer_track(hub_slug, level, env)


def _nearest_level(wanted: str, levels: List[str]) -> str:
    """The level of a program for someone who trains at `wanted`: that one, else the closest
    it's written for (the easier of two), so Advanced gets Intermediate and not Beginner."""
    order = list(tx.LEVELS)
    if wanted in levels or not levels:
        return wanted if levels else "beginner"
    if wanted not in order:
        return levels[0]
    at = order.index(wanted)
    known = [lv for lv in levels if lv in order] or levels
    return min(known, key=lambda lv: (abs(order.index(lv) - at), order.index(lv)))


def _program_poster(hub: dict, by_slug: Dict[str, dict]) -> dict:
    """Who's on a program's card (someone doing one of its exercises) and its week: a name and
    a color per day. Nothing for one that was made in Admin."""
    if hub.get("own"):
        poster = {"picture": hub.get("picture") or "", "week": {"": hub.get("week") or []}}
    else:
        poster = program_content.posters().get(hub.get("slug")) or {}
    weeks = poster.get("week") or {}
    days = weeks.get(_current_level()) or next(iter(weeks.values()), [])
    styled = [{"label": label} for label in days]
    _style_days(styled)
    at = hub.get("weekdays") or program_content.usual_days(len(days))
    doc = by_slug.get(poster.get("picture"))
    return {
        "week": [{"name": d["name"], "color": d["color"], "day": n} for d, n in zip(styled, at)],
        "tags": program_content.card_tags(hub, [d["name"] for d in styled]),
        "picture": _picture_url(doc) if doc else "",
        "picture_big": _picture_url(doc, big=True) if doc else "",
    }


def _program_cards(hubs: List[dict]) -> List[dict]:
    """Program cards with where they go: today's day for someone already training in
    the program (with "Week 3 · Pull" and a progress bar), the program page otherwise.
    One progress query for every card; plans are only built for started programs."""
    owner_key = _progress_owner_key()
    last_by_hub: Dict[str, dict] = {}
    slugs = [h.get("slug") for h in hubs if h.get("slug")]
    if owner_key and slugs and _latest_progress_row(owner_key):
        for row in db.program_day_progress.find(
            {"viewer_id": owner_key, "hub_slug": {"$in": slugs}},
            {"hub_slug": 1, "level": 1, "env": 1, "completed_at": 1, "local_date": 1},
        ).sort([("completed_at", -1)]):
            last_by_hub.setdefault(row.get("hub_slug"), row)
    cards = []
    by_slug = {d["slug"]: d for d in _public_library() if d.get("slug")}
    for hub in hubs:
        card = dict(hub, href=url_for("program_detail", slug=hub.get("slug")), started=False)
        card["facts"] = program_content.card_facts(hub)
        card["filters"] = onboarding.filters_of(hub)
        card.update(_program_poster(hub, by_slug))
        last = last_by_hub.get(hub.get("slug"))
        if last:
            _program_card_progress(card, last)
        cards.append(card)
    return cards


def _own_tiles() -> List[dict]:
    """What they built, workouts and programs: the first row of Train and My workouts → Your
    Own. The programs they're in come first, then the last one changed."""
    library, out = {d["slug"]: d for d in _public_library() if d.get("slug")}, []
    for card in _program_cards(own_builder.hubs()):
        going = card["started"] and not card.get("finished")
        out.append(
            {
                "group": "programs",
                "title": card["title"],
                "text": card["status"] if card["started"] else card["facts"][0],
                "color": card["accent"],
                "week": card["week"],
                "href": card["href"],
                "going": going,
                "at": card.get("updated_at"),
            }
        )
    for doc in training_routes.saved_docs(db, _progress_owner_key()):
        items, wid = doc.get("items") or [], str(doc["_id"])
        known = [library[it["slug"]] for it in items if it.get("slug") in library]
        lead = next((d for d in known if _drawn(d)), known[0] if known else None)
        last = doc.get("last_done_at")
        last = training_routes.short_date(last.date().isoformat()) if last else ""
        groups = Counter(it.get("group") for it in items if it.get("group") in tx.MUSCLE_GROUPS)
        color = tx.MUSCLE_GROUPS[groups.most_common(1)[0][0]]["color"] if groups else ""
        out.append(
            {
                "group": "workouts",
                "title": doc.get("title") or "My workout",
                "text": _dots(_count(len(items)), _minutes(tr.estimate_minutes(items))),
                "last": f"last done {last.replace('Today', 'today')}" if last else "",
                "color": _day_color(doc.get("title") or "") or color,
                "picture": exercise_thumb(lead, move=True)["src"] if lead else "",
                "drawing": "full-body",
                "href": url_for("train_workout", workout_id=wid),
                "fields": [("from", "saved"), ("id", wid)] if items else [],
                "train_key": f"saved:{wid}",
                "going": False,
                "at": doc.get("updated_at"),
            }
        )
    newest = sorted(out, key=lambda t: t["at"] or datetime.datetime.min, reverse=True)
    return sorted(newest, key=lambda t: not t["going"])


def _tick_date(row: dict) -> str:
    """The day a program day was done: the viewer's own when it was kept, else in UTC."""
    at = row.get("completed_at")
    return row.get("local_date") or (at.date().isoformat() if at else "")


def _program_card_progress(card: dict, last: dict) -> None:
    hub_slug = card["slug"]
    level, env, track = _program_choice(hub_slug, last.get("level"), last.get("env"))
    if not track:
        return
    duration = _week_count_from_duration_label(
        track.get("duration_label") or card.get("duration_label")
    )
    plan = _track_plan(track, duration)
    progress = _plan_progress(_progress_owner_key(), track, plan)
    if not progress["started"]:
        return
    card.update(started=True, percent=progress["percent"], finished=progress["finished"])
    card["last"] = _tick_date(last)
    if progress["finished"] or not progress["next_day"]:
        card["href"] = url_for("program_detail", slug=hub_slug, level=level, env=env)
        card["status"] = "Finished"
        return
    week, day = progress["next_week"], progress["next_day"]
    card["status"] = f"Week {week['number']} · {day['name']}"
    card["day_color"] = day["color"]
    drawing = next_up.drawing_of(day)
    card["next"] = {
        "week": week["number"],
        "day": day["key"],
        "name": day["name"],
        "split": drawing,
        "color": bodyglyphs.color_of(drawing),
        "exercises": len(day["items"]),
        "minutes": day["minutes"],
        "level": level,
        "env": env,
        "train_key": _train_key("program", track.get("slug"), week["number"], day["key"]),
        "weekday": day.get("weekday"),  # when they planned it (their own programs)
    }
    card["href"] = url_for(
        "program_hub_week_detail",
        hub_slug=hub_slug,
        week_number=week["number"],
        level=level,
        env=env,
        day=day["key"],
    )


def _program_setup(hub_slug: str) -> Tuple[str, str]:
    """Level and environment for this visit: the URL, else where the viewer last
    trained in this program, else their saved preferences, else sensible defaults."""
    levels = _levels_for_hub(hub_slug)
    if own_programs.is_own(hub_slug):  # built for one level and place: nothing to choose
        return levels[0], _program_envs(hub_slug, levels[0])[0]
    asked_level = _norm_choice(request.args.get("level"))
    asked_env = _norm_choice(request.args.get("env"))

    last = {}
    owner_key = _progress_owner_key()
    if owner_key and not (asked_level in levels and asked_env):
        last = (
            db.program_day_progress.find_one(
                {"viewer_id": owner_key, "hub_slug": hub_slug},
                {"level": 1, "env": 1},
                sort=[("completed_at", -1)],
            )
            or {}
        )

    if asked_level in levels:
        level = asked_level
        if asked_level != _norm_choice(request.cookies.get(LEVEL_COOKIE)):
            g._set_level = asked_level
    else:
        saved = _norm_choice(request.cookies.get(LEVEL_COOKIE))
        level = _nearest_level(_norm_choice(last.get("level")) or saved, levels)

    envs = _program_envs(hub_slug, level)

    def norm_env(value: str) -> str:
        value = _norm_choice(value)
        return "gym" if value == "hybrid" and "gym" in envs else value

    if norm_env(asked_env) in envs:
        env = norm_env(asked_env)
        if env != _norm_choice(request.cookies.get(ENV_COOKIE)):
            g._set_env = env
    else:
        saved = norm_env(request.cookies.get(ENV_COOKIE))
        fallback = "gym" if "gym" in envs else envs[0]
        env = next((e for e in (norm_env(last.get("env")), saved) if e in envs), fallback)
    return level, env


def _track_plan(track: dict, duration_weeks: int) -> List[dict]:
    """Every week of a track with its days and items, in two queries."""
    if track.get("own"):
        return own_programs.plan(track["own"], own_builder.docs())
    week_docs = list(
        db.program_weeks.find({"program_id": track["_id"]}).sort([("week_number", 1), ("order", 1)])
    )
    by_id = {w["_id"]: w for w in week_docs}
    items = []
    if by_id:
        items = list(
            db.program_items.find({"week_id": {"$in": list(by_id)}}).sort(
                [("order", 1), ("created_at", 1)]
            )
        )
    library = _public_library()
    by_slug = {d["slug"]: d for d in library if d.get("slug")}
    by_oid = {d["_id"]: d for d in library if d.get("_id") is not None}

    weeks: Dict[int, dict] = {}
    for w in week_docs:
        try:
            wn = int(w.get("week_number") or 0)
        except (TypeError, ValueError):
            continue
        if wn >= 1 and wn not in weeks:
            weeks[wn] = {
                "number": wn,
                "title": w.get("title") or "",
                "notes": w.get("notes") or "",
                "doc": w,
                "days": {},
            }
    index_in_week: Dict[int, int] = {}
    for it in items:
        week = by_id.get(it.get("week_id"))
        wn = int(week.get("week_number") or 0) if week else 0
        if wn not in weeks:
            continue
        index_in_week[wn] = index_in_week.get(wn, 0) + 1
        key = _day_key_from_program_item(it, index_in_week[wn])
        raw_label = it.get("day") or it.get("day_label") or it.get("label") or it.get("title")
        day = weeks[wn]["days"].setdefault(
            key,
            {
                "key": key,
                "label": _normalize_week_day_label(raw_label) or key.replace("-", " ").title(),
                "focus": tx.titled(it.get("day_focus") or ""),
                "items": [],
            },
        )
        ex = by_slug.get(it.get("workout_slug")) or by_oid.get(it.get("workout_id"))
        name = (
            it.get("custom_name") or (ex or {}).get("name") or it.get("workout_name") or "Exercise"
        )
        swap = by_slug.get(it.get("swap_for")) if it.get("swap_for") else None
        day["items"].append(
            {
                "name": name,
                "exercise": _with_metadata_fallbacks(dict(ex)) if ex else None,
                "swap_for": (swap or {}).get("name") or "",
                "sets": it.get("sets"),
                "reps": it.get("reps"),
                "rest": it.get("rest"),
                "notes": it.get("notes") or it.get("note") or "",
                "role": it.get("role") or "",
                "together": int(it.get("together") or 0),
            }
        )

    plan = []
    for wn in range(1, max([duration_weeks] + list(weeks)) + 1):
        week = weeks.get(wn) or {"number": wn, "title": "", "notes": "", "doc": None, "days": {}}
        days = list(week["days"].values())
        for day in days:
            day["minutes"] = program_content.estimate_minutes(
                [
                    {
                        "sets": _safe_int(str(i["sets"] or 0), default=0),
                        "reps": i["reps"],
                        "rest": i["rest"],
                    }
                    for i in day["items"]
                ]
            )
        _style_days(days)
        plan.append(dict(week, days=days))
    return plan


def _plan_progress(owner_key: str, track: dict, plan: List[dict]) -> dict:
    """Done days per week, which weeks are open, and the next day to train."""
    numbers = [w["number"] for w in plan]
    done = _done_day_keys_by_week(owner_key, track.get("slug"), numbers) if owner_key else {}
    unlocked, open_so_far = {}, True
    total = finished = 0
    for week in plan:
        keys = [d["key"] for d in week["days"]]
        week_done = len(set(keys) & done.get(week["number"], set()))
        week["done_count"] = week_done
        week["complete"] = bool(keys) and week_done >= len(keys)
        unlocked[week["number"]] = open_so_far
        week["unlocked"] = open_so_far
        for day in week["days"]:
            day["done"] = day["key"] in done.get(week["number"], set())
        total += len(keys)
        finished += week_done
        open_so_far = open_so_far and (not keys or week["complete"])

    next_week, next_day = None, None
    for week in plan:
        if not week["unlocked"]:
            break
        pending = [d for d in week["days"] if not d["done"]]
        if pending:
            next_week, next_day = week, pending[0]
            break
    if next_week is None:  # finished, or nothing written yet: point at the first day
        first = next((w for w in plan if w["days"]), None)
        if first:
            next_week, next_day = first, first["days"][0]
    return {
        "total_days": total,
        "done_days": finished,
        "percent": round(finished * 100 / total) if total else 0,
        "started": finished > 0,
        "finished": bool(total) and finished >= total,
        "next_week": next_week,
        "next_day": next_day,
    }


def _render_program_page(hub: dict):
    hub_slug = hub["slug"]
    level, env = _program_setup(hub_slug)
    track = _viewer_track(hub_slug, level, env)
    if not track:
        abort(404)
    duration = _week_count_from_duration_label(
        track.get("duration_label") or hub.get("duration_label")
    )
    plan = _track_plan(track, duration)
    progress = _plan_progress(_progress_owner_key(), track, plan)
    focus_week = progress["next_week"] or (plan[0] if plan else None)
    levels = _levels_for_hub(hub_slug)
    return render_template(
        "program_page.html",
        hub=hub,
        track=track,
        level=level,
        env=env,
        levels=levels,
        envs=_program_envs(hub_slug, level),
        plan=plan,
        progress=progress,
        focus_week=focus_week,
        environments=tx.ENVIRONMENTS,
        level_meta=tx.LEVELS,
    )


@app.route("/programs/<hub_slug>/level")
def program_hub_level(hub_slug):
    _get_hub_or_404(hub_slug)
    return redirect(url_for("program_detail", slug=hub_slug))


@app.route("/programs/<hub_slug>/environment")
def program_hub_environment(hub_slug):
    _get_hub_or_404(hub_slug)
    level = _norm_choice(request.args.get("level"))
    args = {"level": level} if level else {}
    return redirect(url_for("program_detail", slug=hub_slug, **args))


@app.route("/programs/<hub_slug>/weeks")
def program_hub_weeks(hub_slug):
    _get_hub_or_404(hub_slug)
    args = {
        k: _norm_choice(request.args.get(k))
        for k in ("level", "env")
        if _norm_choice(request.args.get(k))
    }
    return redirect(url_for("program_detail", slug=hub_slug, **args))


def _reset_program(owner_key: str, track: dict) -> None:
    mine = {"viewer_id": owner_key, "track_slug": track.get("slug")}
    db.program_day_progress.delete_many(mine)
    db.program_week_progress.delete_many(mine)


@app.route("/programs/<hub_slug>/progress/reset", methods=["POST"])
def program_hub_reset_progress(hub_slug):
    _get_hub_or_404(hub_slug)

    level, env, track = _program_choice(
        hub_slug, request.form.get("level"), request.form.get("env")
    )
    if not track:
        abort(404)

    owner_key = _progress_owner_key()
    track_slug = track.get("slug")
    if owner_key and track_slug:
        _reset_program(owner_key, track)
        flash("Progress reset for this program.", "success")
    else:
        flash("No progress found to reset.", "warning")

    return redirect(url_for("program_detail", slug=hub_slug, level=level, env=env))


def _week_for_day(plan: List[dict], day_key: str) -> int:
    """Which week a day of a program is for someone who comes for the day alone: the first open
    week they haven't done it in, else the last open one. 0: no such day."""
    found = [
        (w["number"], d["done"])
        for w in plan
        for d in w["days"]
        if d["key"] == day_key and w.get("unlocked")
    ]
    return next((n for n, done in found if not done), found[-1][0] if found else 0)


@app.route("/programs/<hub_slug>/week/<int:week_number>")
def program_hub_week_detail(hub_slug, week_number: int):
    level, env = request.args.get("level"), request.args.get("env")
    return _render_program_day(hub_slug, level, env, request.args.get("day"), week_number)


@app.route("/programs/<hub_slug>/<level>/<env>/<day_key>")
def program_day(hub_slug, level, env, day_key):
    """A day by the address people share, in the week that's theirs."""
    return _render_program_day(hub_slug, level, env, day_key)


def _render_program_day(hub_slug: str, level, env, asked: Optional[str], week_number: int = 0):
    """One training day: the week's day switcher, the exercises with sets, reps and
    rest, and "Mark day done"."""
    hub = _get_hub_or_404(hub_slug)
    level, env, track = _program_choice(hub_slug, level, env)
    if not track:
        abort(404)
    duration = _week_count_from_duration_label(
        track.get("duration_label") or hub.get("duration_label")
    )
    plan = _track_plan(track, duration)
    progress = _plan_progress(_progress_owner_key(), track, plan)
    week_number = week_number or _week_for_day(plan, slugify(asked or ""))
    week = next((w for w in plan if w["number"] == week_number), None)
    if week is None:
        abort(404)
    if not week["unlocked"]:
        flash("Finish the earlier weeks first. This one opens after them.", "warning")
        return redirect(url_for("program_detail", slug=hub_slug, level=level, env=env))

    days = week["days"]
    day = next((d for d in days if d["key"] == slugify(asked or "")), None)
    if day is None and days:
        day = next((d for d in days if not d["done"]), days[0])
    position = days.index(day) if day else -1
    next_day = days[position + 1] if day and position + 1 < len(days) else None
    later = [w for w in plan if w["number"] > week_number and w["days"]]
    next_week = later[0] if later and (week["complete"] or not next_day) else None

    return render_template(
        "program_week_detail.html",
        hub=hub,
        track=track,
        level=level,
        env=env,
        week=week,
        week_number=week_number,
        day=day,
        train_key=(
            _train_key("program", track.get("slug"), week_number, day["key"]) if day else ""
        ),
        train_fields=(
            [
                ("from", "program"),
                ("hub", hub_slug),
                ("week", week_number),
                ("day", day["key"]),
                ("level", level),
                ("env", env),
            ]
            if day
            else []
        ),
        # their own program is theirs alone: no heart, no link to send
        heart=_day_slug(hub_slug, level, env, day["key"]) if day and not hub.get("own") else "",
        brief=_day_brief(hub, day) if day else None,
        next_day=next_day,
        next_week=next_week,
        progress=progress,
        plan=plan,
        environments=tx.ENVIRONMENTS,
        level_meta=tx.LEVELS,
        muscle_groups=tx.MUSCLE_GROUPS,
    )


def _day_keys_in_week(track: dict, week_number: int) -> List[str]:
    """The keys of a week's days, each once, in their order."""
    if track.get("own"):
        return [d["key"] for d in own_programs.days_in(track["own"], week_number)]
    week_doc = db.program_weeks.find_one(
        {"program_id": track.get("_id"), "week_number": week_number}, {"_id": 1}
    )
    if not week_doc:
        return []
    items = db.program_items.find(
        {"week_id": week_doc["_id"]},
        {"day": 1, "day_label": 1, "label": 1, "title": 1, "custom_name": 1},
    ).sort([("order", 1), ("created_at", 1)])
    keys = [_day_key_from_program_item(it, i + 1) for i, it in enumerate(items)]
    return list(dict.fromkeys(keys))


def _set_program_day_done(
    owner_key: str,
    hub_slug: str,
    level: str,
    env: str,
    track: dict,
    week_number: int,
    day_key: str,
    done: bool = True,
    via: str = "",
    local_date: str = "",
) -> None:
    """Mark a program day done (or undo it) and keep the week's completion in step.
    Used by "Mark complete" (with the viewer's date: Home's week counts it as a trained day)
    and by finishing a workout started from that day (which has a date of its own)."""
    query = {
        "viewer_id": owner_key,
        "track_slug": track.get("slug"),
        "week_number": week_number,
        "day_key": day_key,
    }
    if not done:
        db.program_day_progress.delete_one(query)
    else:
        fields = {
            "completed_at": datetime.datetime.utcnow(),
            "hub_slug": hub_slug,
            "level": level,
            "env": env,
        }
        if via:
            fields["via"] = via
        if local_date:
            fields["local_date"] = local_date
        db.program_day_progress.update_one(query, {"$set": fields}, upsert=True)

    day_keys = _day_keys_in_week(track, week_number)
    if not day_keys:
        return
    week_query = {
        "viewer_id": owner_key,
        "track_slug": track.get("slug"),
        "week_number": week_number,
    }
    done_count = db.program_day_progress.count_documents(
        dict(week_query, day_key={"$in": day_keys})
    )
    if done_count >= len(day_keys):
        db.program_week_progress.update_one(
            week_query,
            {
                "$set": {
                    "completed_at": datetime.datetime.utcnow(),
                    "hub_slug": hub_slug,
                    "level": level,
                    "env": env,
                }
            },
            upsert=True,
        )
    else:
        db.program_week_progress.delete_one(week_query)


@app.route("/programs/<hub_slug>/week/<int:week_number>/day-status", methods=["POST"])
def program_hub_week_day_status(hub_slug, week_number: int):
    level, env, track = _program_choice(
        hub_slug, request.form.get("level"), request.form.get("env")
    )
    if not track:
        abort(404)

    day_key = slugify(request.form.get("day_key") or "")
    action = _norm_choice(request.form.get("action")) or "done"
    next_day_key = slugify(request.form.get("next_day_key") or "")

    owner_key = _progress_owner_key()
    if day_key and owner_key:
        _set_program_day_done(
            owner_key,
            hub_slug,
            level,
            env,
            track,
            week_number,
            day_key,
            done=action != "undo",
            local_date=nutrition.local_today().isoformat(),
        )

    target_day = next_day_key or day_key
    args = {
        "hub_slug": hub_slug,
        "week_number": week_number,
        "level": level,
        "env": env,
    }
    if target_day:
        args["day"] = target_day
    return redirect(url_for("program_hub_week_detail", **args))


# -----------------------------------------------------------------------------
# Legacy: KEEP ONLY the hub root redirect
# -----------------------------------------------------------------------------
@app.route("/programs/8-week-challenge")
def eight_week_hub_redirect():
    # This static route shadows /programs/<slug> for the 8-week hub; serve the same page.
    return program_detail(EIGHT_WEEK_HUB_SLUG)


# -----------------------------------------------------------------------------
# Workouts
# -----------------------------------------------------------------------------
# Equipment shown as tiles / filter chips. Bench and box are accessories, not choices.
# The 12 tiles on the Exercises page; every equipment key is still valid in browse.
EQUIPMENT_CHOICES = ["bodyweight"] + tx.EQUIPMENT_TILES
EQUIPMENT_FILTER_KEYS = ["bodyweight"] + list(tx.EQUIPMENT)
# Popular first by default (popularity.py: Nate's list in content/popular.yaml + real use).
BROWSE_SORTS = {"popular": "Popular", "name": "A–Z", "recent": "Newest"}
DEFAULT_BROWSE_SORT = "popular"
BROWSE_PER_PAGE = 24
REGION_TO_GROUP = {
    "Chest": "chest",
    "Back": "back",
    "Lats": "back",
    "Shoulders": "shoulders",
    "Arms": "biceps",
    "Biceps": "biceps",
    "Triceps": "triceps",
    "Core": "core",
    "Abs": "core",
    "Legs": "quads",
    "Quads": "quads",
    "Glutes": "glutes",
    "Hamstrings": "hamstrings",
    "Calves": "calves",
    "Full Body": "full_body",
}


def _equipment_label(key: str) -> str:
    return tx.BODYWEIGHT_LABEL if key == "bodyweight" else tx.EQUIPMENT[key]["label"]


def _equipment_clause(key: str) -> dict:
    if key == "bodyweight":
        return {"equipment_required": {"$size": 0}}
    # equipment_all also holds optional kit (a mat), so the Yoga Mat tile finds floor work.
    return {"$or": [{"equipment_all": key}, {"equipment_required": key}]}


def _and(*clauses) -> Optional[dict]:
    parts = [c for c in clauses if c]
    if not parts:
        return None
    return parts[0] if len(parts) == 1 else {"$and": parts}


def _equipment_counts(env: str) -> Dict[str, int]:
    counts: Dict[str, int] = {"bodyweight": 0}
    for doc in _library_for_env(env):
        required = doc.get("equipment_required")
        if not isinstance(required, list):
            continue  # legacy docs without the field count for neither
        if not required:
            counts["bodyweight"] += 1
        everything = doc.get("equipment_all")
        for key in everything if isinstance(everything, list) else required:
            counts[key] = counts.get(key, 0) + 1
    return counts


def _count_label(n: int) -> str:
    return f"{n} exercise{'s' if n != 1 else ''}" if n else "Coming soon"


# Order of muscle groups on the Exercises page. Groups with exercises come first,
# so the six visible tiles are never "Coming soon" while others have content.
GROUP_ORDER = [
    "chest",
    "back",
    "shoulders",
    "quads",
    "glutes",
    "core",
    "biceps",
    "triceps",
    "hamstrings",
    "calves",
    "forearms",
    "full_body",
    "cardio",
    "mobility",
]
LANDING_VISIBLE = 6


def _ordered_group_cards(env: str) -> List[dict]:
    cards = {c["key"]: dict(c, blurb=tx.group_blurb(c["key"])) for c in _group_cards(env)}
    keys = [k for k in GROUP_ORDER if k in cards] + [k for k in cards if k not in GROUP_ORDER]
    ordered = [cards[k] for k in keys]
    # Stable sort: keeps the curated order inside "has exercises" / "coming soon".
    return sorted(ordered, key=lambda c: c["count"] == 0)


@app.route("/workouts")
def workouts():
    # Backwards compatibility for old /workouts?filter=... links.
    legacy_filter = _norm_choice(request.args.get("filter"))
    if legacy_filter in LEGACY_WORKOUT_FILTER_TO_SORT:
        return redirect(
            url_for("workouts_browse", sort=LEGACY_WORKOUT_FILTER_TO_SORT[legacy_filter])
        )

    # The catalogue always shows the whole library. The Home/Gym preference applies
    # to Home and session pages, not here (it used to follow people in and hide things).
    env = ""
    eq_counts = _equipment_counts(env)
    equipment_tiles = [
        {
            "key": key,
            "label": _equipment_label(key),
            "count": eq_counts[key],
            "where": tx.equipment_where(key),
            "color": tx.BODYWEIGHT_COLOR if key == "bodyweight" else tx.EQUIPMENT[key]["color"],
            "href": url_for("workouts_browse", eq=key),
        }
        for key in EQUIPMENT_CHOICES
        if eq_counts.get(key)
    ]
    library = _public_library()
    level_tiles = []
    for key, lvl in tx.LEVELS.items():
        n = sum(1 for d in library if d.get("level") == lvl["label"])
        level_tiles.append(
            {
                "key": key,
                "label": lvl["label"],
                "blurb": lvl["blurb"],
                "rank": lvl["rank"],
                "count": n,
                "href": url_for("workouts_browse", level=lvl["label"]),
            }
        )
    # Newest first, then A–Z; documents without a date go last (as Mongo sorts them).
    by_name = sorted(library, key=lambda d: d.get("name") or "")
    by_date = sorted(
        by_name,
        key=lambda d: (
            d["created_at"]
            if isinstance(d.get("created_at"), datetime.datetime)
            else datetime.datetime.min
        ),
        reverse=True,
    )
    newest = [_with_metadata_fallbacks(dict(w)) for w in by_date[:10]]
    total = len(library)
    picks = _coach_picks() if coach_workouts.docs() else {}
    return render_template(
        "workouts.html",
        staples=_picked_exercises(picks),
        staples_meta=picks,
        **_filter_panel_context({}),
        group_cards=_ordered_group_cards(env),
        equipment_tiles=equipment_tiles,
        level_tiles=level_tiles,
        newest=newest,
        visible=LANDING_VISIBLE,
        total=total,
    )


@app.route("/workouts/all")
def workouts_all():
    items = [dict(w) for w in sorted(_public_library(), key=lambda w: w.get("name") or "")]
    letters: Dict[str, List[dict]] = {}
    for w in items:
        _with_metadata_fallbacks(w)
        letter = (w.get("name") or "#")[:1].upper()
        letters.setdefault(letter if letter.isalpha() else "#", []).append(w)
    return render_template("all_workouts_index.html", letters=letters, total=len(items))


@app.route("/workouts/styles")
def styles_index():
    # Superseded by the Equipment section of the Exercises page.
    return redirect(url_for("workouts") + "#equipment")


@app.route("/workouts/body-parts")
def body_parts_index():
    # Superseded by the Muscle groups section of the Exercises page.
    return redirect(url_for("workouts") + "#muscles")


BROWSE_MAX_GROUPS = 4  # muscles combine with AND; more than four never matches anything


def _browse_groups() -> List[str]:
    """Selected muscle groups, in the order picked (`group=a&group=b` or `group=a,b`)."""
    out: List[str] = []
    for raw in request.args.getlist("group"):
        for part in (raw or "").split(","):
            key = _norm_choice(part)
            if key in tx.MUSCLE_GROUPS and key not in out:
                out.append(key)
    return out[:BROWSE_MAX_GROUPS]


def _groups_clause(groups: List[str]) -> Optional[dict]:
    """One group: its exercises (primary). Several: exercises that work every one of them
    (primary or secondary) with at least one as a main target."""
    if not groups:
        return None
    if len(groups) == 1:
        return {"primary_groups": groups[0]}
    return {"muscle_groups": {"$all": groups}, "primary_groups": {"$in": groups}}


def _browse_args() -> Dict[str, object]:
    """Current non-empty browse query params (without page). `group` is a list."""
    keys = (
        "q",
        "eq",
        "level",
        "sort",
        "body",
        "style",
        "movement",
        "equipment",
        "difficulty",
        "per_page",
        "env",
    )
    args: Dict[str, object] = {
        k: request.args.get(k) for k in keys if (request.args.get(k) or "").strip()
    }
    groups = _browse_groups()
    if groups:
        args["group"] = groups
    return args


def _browse_filters(args: Dict[str, object]) -> dict:
    """Parse browse args into the filters, the Mongo query and the sort."""
    env = _norm_choice(args.pop("env", "") or "")
    if env in tx.ENVIRONMENTS:
        args["env"] = env
    else:
        env = ""
    groups = list(args.get("group") or [])
    eq = _norm_choice(args.get("eq") or "")
    eq = eq if eq in EQUIPMENT_FILTER_KEYS else ""
    if not eq:
        args.pop("eq", None)
    level = args.get("level") or ""
    if level and level not in {lvl["label"] for lvl in tx.LEVELS.values()}:
        level = ""
        args.pop("level", None)
    sort_key = args.get("sort") or DEFAULT_BROWSE_SORT
    q = _clean_search_query(args.get("q"))
    clauses = [_env_filter(env), _groups_clause(groups)]
    if eq:
        clauses.append(_equipment_clause(eq))
    if level:
        clauses.append({"level": level})
    # Legacy label-based filters (old links and bookmarks keep working).
    legacy = {
        k: args.get(k) or "" for k in ("body", "style", "movement", "equipment", "difficulty")
    }
    if legacy["style"]:
        clauses.append({"style": legacy["style"]})
    if legacy["movement"]:
        clauses.append({"movement_pattern": legacy["movement"]})
    if legacy["equipment"]:
        clauses.append({"equipment": legacy["equipment"]})
    if legacy["difficulty"]:
        clauses.append({"difficulty_tier": legacy["difficulty"]})
    if legacy["body"]:
        body = legacy["body"]
        clauses.append(
            {"$or": [{"body_part": body}, {"body_parts": body}, {"primary_muscle": body}]}
        )
    if sort_key == "favorites":
        clauses.append({"is_favorite": True})
    return {
        "env": env,
        "groups": groups,
        "eq": eq,
        "level": level,
        "sort": sort_key,
        "q": q,
        "legacy": legacy,
        "query": _public_workout_query(_and(*clauses)),
    }


def _filter_panel_context(f: dict) -> dict:
    """What the filter bar and panel need (Exercises page and browse)."""
    body_groups = [k for k in tx.MUSCLE_GROUPS if k not in ("full_body", "cardio", "mobility")]
    other_groups = [k for k in tx.MUSCLE_GROUPS if k not in body_groups]
    return {
        "f_groups": f.get("groups") or [],
        "f_eq": f.get("eq") or "",
        "f_level": f.get("level") or "",
        "f_env": f.get("env") or "",
        "f_sort": f.get("sort") if f.get("sort") in BROWSE_SORTS else DEFAULT_BROWSE_SORT,
        "f_q": f.get("q") or "",
        "group_choices": [
            {"key": k, "label": tx.MUSCLE_GROUPS[k]["label"], "color": tx.MUSCLE_GROUPS[k]["color"]}
            for k in body_groups + other_groups
        ],
        "equipment_choices": [(k, _equipment_label(k)) for k in EQUIPMENT_CHOICES],
        "level_choices": [lvl["label"] for lvl in tx.LEVELS.values()],
        "environments": tx.ENVIRONMENTS,
        "sorts": BROWSE_SORTS,
        "eq_label": _equipment_label(f["eq"]) if f.get("eq") else "",
    }


def _exercise_usage_counts(days: int) -> Dict[str, int]:
    """Finished workouts per exercise slug in the last `days` days, across everyone (counts
    only, for popular-first lists)."""
    since = datetime.datetime.utcnow() - datetime.timedelta(days=days)
    pipeline = [
        {"$match": {"status": "done", "finished_at": {"$gte": since}}},
        {"$project": {"items.slug": 1, "items.rows.done": 1}},
        {"$unwind": "$items"},
        {"$match": {"items.rows.done": True}},
        {"$group": {"_id": "$items.slug", "n": {"$sum": 1}}},
    ]
    return {
        row["_id"]: int(row["n"]) for row in db.training_sessions.aggregate(pipeline) if row["_id"]
    }


def _popular_usage() -> Dict[str, int]:
    return popularity.usage(_exercise_usage_counts)


def _matching_exercises(query: dict, q: str = "") -> List[dict]:
    """The exercises a filter matches: the database says which (only their ids travel), the
    copy in memory says the rest. One it doesn't know yet (just added) is read in full.
    `q` is what was typed (popularity.matches)."""
    ids = [d["_id"] for d in db.workouts.find(query, {"_id": 1})]
    known = {d["_id"]: d for d in _public_library()}
    new = [i for i in ids if i not in known]
    if new:
        known.update({d["_id"]: d for d in db.workouts.find({"_id": {"$in": new}})})
    found = [known[i] for i in ids if i in known]
    return [d for d in found if popularity.matches(d, q)] if q else found


def _ranked(pool: List[dict], sort_key: str, q: str, groups: List[str]) -> List[dict]:
    """Popular order (a search puts name matches first), A–Z, newest or best rated; with
    several muscles, those that train more of them as a main target come first."""

    def name(d: dict) -> str:
        return d.get("name") or ""

    if sort_key == "recent":
        oldest = datetime.datetime.min
        pool = sorted(pool, key=name)

        def added(d: dict) -> datetime.datetime:
            at = d.get("created_at")
            return at if isinstance(at, datetime.datetime) else oldest

        return sorted(pool, key=added, reverse=True)
    if sort_key == "rating":
        pool = sorted(pool, key=name)
        return sorted(pool, key=lambda d: _safe_rating(d.get("rating")), reverse=True)
    if sort_key == "name":
        pool = sorted(pool, key=lambda d: name(d).lower())
    elif q:
        pool = popularity.search_sort(pool, q, _popular_usage())
    else:
        pool = popularity.sort_docs(pool, _popular_usage())
    if len(groups) > 1:
        pool.sort(key=lambda d: -sum(1 for g in groups if g in (d.get("primary_groups") or [])))
    return pool


def _safe_rating(value) -> float:
    return float(value) if isinstance(value, (int, float)) else -1.0


def _browse_page(f: dict, args: Dict[str, object]) -> dict:
    """One page of browse results (the Exercises page and the app API share it)."""
    page = _safe_int(request.args.get("page"), default=1, min_value=1)
    per_page = _safe_int(args.get("per_page"), default=BROWSE_PER_PAGE, min_value=1, max_value=100)
    sort_key = f["sort"]
    pool = _ranked(_matching_exercises(f["query"], f["q"]), sort_key, f["q"], f["groups"])
    total = len(pool)
    pages = max(1, -(-total // per_page))
    page = min(page, pages)
    items = [
        _with_metadata_fallbacks(dict(w)) for w in pool[(page - 1) * per_page : page * per_page]
    ]
    shown = sort_key if sort_key in BROWSE_SORTS else DEFAULT_BROWSE_SORT
    return {"items": items, "total": total, "page": page, "pages": pages, "sort": shown}


@app.route("/workouts/browse/count")
def workouts_browse_count():
    """Live result count for the filter panel ("Show 23 exercises")."""
    f = _browse_filters(_browse_args())
    if f["q"]:
        return jsonify({"total": len(_matching_exercises(f["query"], f["q"]))})
    return jsonify({"total": db.workouts.count_documents(f["query"])})


@app.route("/workouts/browse")
def workouts_browse():
    args = _browse_args()
    # Browse shows everything unless a Home/Gym filter is picked here; it does not
    # read or change the remembered Home preference.
    f = _browse_filters(args)
    env, groups, eq, level, sort_key, q = (
        f["env"],
        f["groups"],
        f["eq"],
        f["level"],
        f["sort"],
        f["q"],
    )
    listing = _browse_page(f, args)
    items, total, page, pages = (listing[k] for k in ("items", "total", "page", "pages"))

    def without(*keys, **extra):
        kept = {k: v for k, v in args.items() if k not in keys}
        kept.update(extra)
        return url_for("workouts_browse", **kept)

    active = []
    for gk in groups:
        rest = [x for x in groups if x != gk]
        active.append(
            {
                "label": tx.MUSCLE_GROUPS[gk]["label"],
                "href": without("group", **({"group": rest} if rest else {})),
                "color": tx.MUSCLE_GROUPS[gk]["color"],
            }
        )
    if eq:
        active.append({"label": _equipment_label(eq), "href": without("eq")})
    if level:
        active.append({"label": level, "href": without("level")})
    if env:
        active.append(
            {"label": f"At {tx.ENVIRONMENTS[env]['label'].lower()}", "href": without("env")}
        )
    for key, value in f["legacy"].items():
        if value:
            active.append({"label": value, "href": without(key)})
    if sort_key in ("name", "recent", "favorites", "rating"):
        label = {"name": "A–Z", "recent": "Newest", "favorites": "Featured", "rating": "Top rated"}[
            sort_key
        ]
        active.append({"label": label, "href": without("sort")})

    # No match with several muscles: offer to drop the last one picked.
    drop_last = None
    if not total and len(groups) > 1:
        drop_last = {
            "label": tx.MUSCLE_GROUPS[groups[-1]]["label"],
            "href": without("group", group=groups[:-1]),
        }

    return render_template(
        "browse_workouts.html",
        items=items,
        total=total,
        page=page,
        pages=pages,
        page_args=args,
        q=q,
        active_filters=active,
        filter_count=len(active),
        drop_last=drop_last,
        **_filter_panel_context(f),
    )


def _accent_for(w: dict) -> dict:
    key = (w.get("primary_groups") or [None])[0]
    if key not in tx.MUSCLE_GROUPS:
        key = REGION_TO_GROUP.get(w.get("body_part") or "")
    group = tx.MUSCLE_GROUPS.get(key) if key else None
    if not group:
        return {"key": None, "label": w.get("body_part") or "Exercise", "color": "#3A3A34"}
    return {"key": key, "label": group["label"], "color": group["color"]}


def _muscle_chips(w: dict) -> List[dict]:
    muscles = w.get("muscles") or {}
    chips = []
    for role in ("primary", "secondary"):
        for key in muscles.get(role) or []:
            if key not in tx.MUSCLES:
                continue
            groups = tx.groups_for_muscles([key])
            group_key = groups[0] if groups else None
            chips.append(
                {
                    "label": tx.MUSCLES[key]["label"],
                    "color": tx.MUSCLE_GROUPS[group_key]["color"] if group_key else "#3A3A34",
                    "primary": role == "primary",
                    "href": url_for("workouts_mix", g=group_key) if group_key else None,
                }
            )
    if not chips:  # legacy documents without muscle keys
        for label in w.get("body_parts") or ([w["body_part"]] if w.get("body_part") else []):
            chips.append({"label": label, "color": "#3A3A34", "primary": True, "href": None})
    return chips


VIDEO_PLATFORMS = (("youtube", "YouTube"), ("instagram", "Instagram"), ("tiktok", "TikTok"))


def _video_links(w: dict) -> List[dict]:
    videos = dict(w.get("videos") or {})
    if not videos.get("youtube") and w.get("youtube_id"):
        videos["youtube"] = f"https://www.youtube.com/watch?v={w['youtube_id']}"
    return [
        {"key": key, "label": label, "url": videos[key]}
        for key, label in VIDEO_PLATFORMS
        if videos.get(key) and _is_safe_video_url(videos[key])
    ]


YOUTUBE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")


def _youtube_id_from_url(url: str) -> str:
    """The 11-character id from a youtube.com/watch, youtu.be, shorts or embed link."""
    parsed = urlparse(url or "")
    host = (parsed.hostname or "").lower()
    candidate = ""
    if host == "youtu.be":
        candidate = parsed.path.lstrip("/").split("/")[0]
    elif host == "youtube.com" or host.endswith(".youtube.com"):
        if parsed.path == "/watch":
            candidate = (parse_qs(parsed.query).get("v") or [""])[0]
        else:
            match = re.match(r"^/(?:shorts|embed|live)/([^/?#]+)", parsed.path)
            candidate = match.group(1) if match else ""
    return candidate if YOUTUBE_ID_RE.match(candidate) else ""


def _youtube_id(w: dict) -> str:
    """Video for the in-app Video tab: the stored id, else the YouTube link's id."""
    stored = (w.get("youtube_id") or "").strip()
    if YOUTUBE_ID_RE.match(stored):
        return stored
    return _youtube_id_from_url((w.get("videos") or {}).get("youtube") or "")


def _is_placeholder_image(url: str) -> bool:
    u = (url or "").lower()
    return (
        not u
        or "via.placeholder.com" in u
        or "placehold.co" in u
        or (u.startswith("/static/img/exercises/") and u.endswith(".svg"))
        or u.endswith("/exercise-placeholder.svg")
    )


FORM_IMAGE_EXTS = ("webp", "jpg", "jpeg", "png")
_FORM_IMAGE_FILES: Dict[Tuple[str, int], Optional[str]] = {}


def _form_image(slug: str, n: int) -> Optional[str]:
    """static/img/exercises/<slug>/step-<n>.<ext>, if Nate has added one."""
    key = (slug, n)
    if key not in _FORM_IMAGE_FILES:
        found = None
        for ext in FORM_IMAGE_EXTS:
            rel = f"img/exercises/{slug}/step-{n}.{ext}"
            if slug and os.path.isfile(os.path.join(app.static_folder, rel)):
                found = rel
                break
        _FORM_IMAGE_FILES[key] = found
    rel = _FORM_IMAGE_FILES[key]
    return url_for("static", filename=rel) if rel else None


def _form_photos(slug: str) -> List[str]:
    """Nate's start, movement and finish photos; [] until all three are there."""
    photos = [_form_image(slug, n) for n in (1, 2, 3)]
    return photos if all(photos) else []


def _exercise_slides(w: dict) -> List[dict]:
    """The exercise viewer: real photos first (form, in order), or without them the picture
    of someone doing it, then the same moving (tools/figures); the muscle map last (drawn in
    the page, so it follows light and dark)."""
    slides = [
        {"src": u, "kind": "photo"}
        for u in (w.get("images") or [])
        if isinstance(u, str) and not _is_placeholder_image(u)
    ]
    still = _still_picture(w, big=True)
    if not slides and still:
        moving, sketch = howto.moving(w["slug"]), pictures.is_sketch(still)
        # The moving picture starts out as the flat drawing, so it doesn't need that one too.
        if sketch or not moving:
            slides.append({"kind": "still", "src": drawing_url(still), "sketch": sketch})
        if moving:
            color = bodyglyphs.exercise_args(w)[2]
            flat = drawing_url(f"m/{w['slug']}.svg")
            slides.append({"kind": "move", "src": flat, "moving": moving, "color": color})
    muscles = w.get("muscles") or {}
    if muscles.get("primary"):
        views = musclecard.body_map(muscles["primary"], muscles.get("secondary") or [])
        slides.append({"kind": "map", "views": views, "also": bool(muscles.get("secondary"))})
    if not slides:
        slides.append(
            {"src": url_for("static", filename="img/exercise-placeholder.svg"), "kind": "photo"}
        )
    return slides


@app.template_global()
def exercise_thumb(w: dict, move: bool = False) -> dict:
    """The small picture of an exercise: Nate's photo if there is one, else the muscles it
    works on a body (bodyglyphs.py), or for the bigger cards (`move`) someone doing it when
    that's drawn (pictures.py). On a tint of `color` in light and dark; `sketch`: it has its
    own colours, so the theme leaves them alone."""
    photo = next((u for u in w.get("images") or [] if not _is_placeholder_image(u)), None)
    if photo:
        return {"src": photo, "color": ""}
    primary, secondary, color = bodyglyphs.exercise_args(w)
    name = _still_picture(w) if move else ""
    name = name or f"x/{bodyglyphs.exercise_key(primary, secondary, color)}.svg"
    if _drawing_version(f"img/body/{name}"):
        thumb = {"src": drawing_url(name), "color": color}
        return {**thumb, "sketch": True} if pictures.is_sketch(name) else thumb
    # an exercise made in Admin that no content file is like
    return {"src": url_for("static", filename="img/exercise-placeholder.svg"), "color": ""}


def _picture_url(w: dict, big: bool = False) -> str:
    """Where the phone gets the picture of someone doing the exercise ("" if there is none)."""
    still = _still_picture(w, big)
    return drawing_url(still) if still else ""


def _is_safe_video_url(url: str) -> bool:
    parsed = urlparse(url or "")
    host = (parsed.hostname or "").lower()
    allowed = ("youtube.com", "youtu.be", "instagram.com", "tiktok.com")
    return parsed.scheme == "https" and any(host == h or host.endswith("." + h) for h in allowed)


def _related_exercises(w: dict, exclude: List[str], limit: int = 10) -> List[dict]:
    groups = w.get("primary_groups") or []
    movement = w.get("movement")
    parts = w.get("body_parts") or ([w["body_part"]] if w.get("body_part") else [])

    def related(c: dict) -> bool:
        if groups or movement:
            same_group = set(groups) & set(c.get("primary_groups") or [])
            return bool(same_group) or bool(movement and c.get("movement") == movement)
        return bool(set(parts) & set(c.get("body_parts") or []))

    candidates = [dict(c) for c in _public_library() if c.get("slug") not in exclude and related(c)]
    for c in candidates:
        shared = len(set(groups) & set(c.get("primary_groups") or []))
        c["_score"] = (
            2 * shared
            + (2 if w.get("movement") and c.get("movement") == w["movement"] else 0)
            + (1 if c.get("equipment_label") == w.get("equipment_label") else 0)
        )
        _with_metadata_fallbacks(c)
    candidates.sort(key=lambda c: (-c["_score"], c.get("name") or ""))
    return candidates[:limit]


@app.route("/workouts/<slug>")
def workout_detail(slug):
    w = db.workouts.find_one(_public_workout_query({"slug": slug}))
    if not w:
        abort(404)

    _with_metadata_fallbacks(w)
    easier = _exercises_by_slugs(w.get("regressions") or [], limit=3)
    harder = _exercises_by_slugs(w.get("progressions") or [], limit=3)
    exclude = [w["slug"]] + [x["slug"] for x in easier + harder]
    related = _related_exercises(w, exclude)

    back_to_week_url = None
    hub_slug = (request.args.get("hub_slug") or "").strip()
    week_number = (request.args.get("week_number") or "").strip()
    level = (request.args.get("level") or "").strip()
    env = (request.args.get("env") or "").strip()
    day = (request.args.get("day") or "").strip()

    if hub_slug and week_number.isdigit() and level and env:
        args = {
            "hub_slug": hub_slug,
            "week_number": int(week_number),
            "level": level,
            "env": env,
        }
        if day:
            args["day"] = day
        back_to_week_url = url_for("program_hub_week_detail", **args)
    elif request.referrer:
        parsed = urlparse(request.referrer)
        if not parsed.netloc or parsed.netloc == request.host:
            match = re.match(r"^/programs/([^/]+)/week/(\d+)$", parsed.path or "")
            if match:
                ref_qs = parse_qs(parsed.query or "")
                ref_level = (ref_qs.get("level") or [""])[0].strip()
                ref_env = (ref_qs.get("env") or [""])[0].strip()
                ref_day = (ref_qs.get("day") or [""])[0].strip()
                if ref_level and ref_env:
                    args = {
                        "hub_slug": match.group(1),
                        "week_number": int(match.group(2)),
                        "level": ref_level,
                        "env": ref_env,
                    }
                    if ref_day:
                        args["day"] = ref_day
                    back_to_week_url = url_for("program_hub_week_detail", **args)

    how = w.get("instructions") or {}
    has_howto = bool(
        how.get("setup")
        or how.get("steps")
        or w.get("tips")
        or w.get("mistakes")
        or w.get("safety")
    )
    accent = _accent_for(w)
    return render_template(
        "workout_detail.html",
        w=w,
        accent=accent,
        guide=howto.guide(w),
        form_photos=_form_photos(w.get("slug") or ""),
        muscle_chips=_muscle_chips(w),
        slides=_exercise_slides(w),
        video_links=_video_links(w),
        youtube_id=_youtube_id(w),
        how=how,
        has_howto=has_howto,
        easier=easier,
        harder=harder,
        related=related,
        back_to_week_url=back_to_week_url,
        train_key=_train_key("exercise", w.get("slug")),
        train_fields=[("from", "exercise"), ("slug", w.get("slug"))],
        history=training_routes.exercise_history(db, _progress_owner_key(), w.get("slug")),
    )


# -----------------------------------------------------------------------------
# Recipes + Search
# -----------------------------------------------------------------------------
# Recipes, macros calculator and tracker: nutrition.py (content files, no recipe sync).
food_lists = foods.Foods(
    db,
    usda_key=(os.getenv("USDA_API_KEY") or "").strip(),
    contact=(os.getenv("CONTACT_EMAIL") or "").strip(),
)
nutrition.register(
    app,
    db=db,
    owner_key=_progress_owner_key,
    is_safe_path=_is_safe_local_path,
    food_lists=food_lists,
    saved_recipes=lambda: favorites.slugs("recipe"),
)
onboarding.register(
    app,
    is_safe_path=_is_safe_local_path,
    levels=tx.LEVELS,
    environments=tx.ENVIRONMENTS,
    level_keys=sb.LEVELS,
)
# Install to home screen + offline: /manifest.webmanifest, /sw.js, /offline.
pwa.register(
    app,
    app_name=APP_NAME,
    asset_version=lambda: _asset_version() if DEV_RELOAD else ASSET_VERSION,
)


def _feedback_member() -> Optional[dict]:
    oid = _member_oid()
    return db.users.find_one({"_id": oid}, {"username": 1, "email": 1}) if oid else None


# Feedback: /feedback (anyone, a link Nate can send people) and Admin → Feedback.
send_feedback = feedback.register(
    app,
    db=db,
    owner_key=_progress_owner_key,
    member_doc=_feedback_member,
    is_safe_path=_is_safe_local_path,
    client_ip=_client_ip,
    secret=SECRET_KEY,
    app_name=APP_NAME,
    asset_version=lambda: RELEASE or ASSET_VERSION,
    public_url=_public_url,
)


def _public_base() -> str:
    """https://<site> for absolute links the app follows (images): the canonical domain
    when set, else Render's host, else this request's (local)."""
    if CANONICAL_HOST:
        return f"https://{CANONICAL_HOST}"
    hosted = (os.getenv("RENDER_EXTERNAL_HOSTNAME") or "").strip().lower()
    if IS_HOSTED and hosted:
        return f"https://{hosted}"
    return request.url_root.rstrip("/")


def _api_member_user(doc: dict) -> "User":
    return User(
        _member_login_id(doc),
        role="member",
        user_oid=str(doc.get("_id")),
        username=doc.get("username"),
        admin=_is_admin_email(doc.get("email_lower") or doc.get("email")),
    )


def _api_exercise(slug: str) -> Optional[dict]:
    doc = db.workouts.find_one(_public_workout_query({"slug": slug}))
    return _with_metadata_fallbacks(doc) if doc else None


def _api_program_cards() -> List[dict]:
    hubs = list(
        db.programs.find(_public_program_query({"kind": "hub"}))
        .sort([("order", 1), ("created_at", -1)])
        .limit(50)
    )
    return _program_cards(own_builder.hubs() + hubs)


def _api_program(hub_slug: str, level: str, env: str, prefer: Tuple[str, str]) -> Optional[dict]:
    """A program as this caller has it, for the app: the setup, every week and day, and
    where they are. The setup is what they asked for, else where they last trained in this
    program, else what they usually pick (`prefer`: level, setting)."""
    hub = _find_hub(slugify(hub_slug))
    if not hub:
        return None
    owner_key = _progress_owner_key()
    last = {}
    if owner_key and not (level and env):
        last = (
            db.program_day_progress.find_one(
                {"viewer_id": owner_key, "hub_slug": hub["slug"]},
                {"level": 1, "env": 1},
                sort=[("completed_at", -1)],
            )
            or {}
        )
    levels = _levels_for_hub(hub["slug"])
    options = [_norm_choice(v) for v in (level, last.get("level"), prefer[0])]
    level = _nearest_level(next((v for v in options if v), ""), levels)
    level, env, track = _program_choice(
        hub["slug"], level, _norm_choice(env) or last.get("env") or prefer[1]
    )
    if not track:
        return None
    duration = _week_count_from_duration_label(
        track.get("duration_label") or hub.get("duration_label")
    )
    plan = _track_plan(track, duration)
    return {
        "hub": hub,
        "track": track,
        "level": level,
        "env": env,
        "levels": levels,
        "envs": _program_envs(hub["slug"], level),
        "plan": plan,
        "progress": _plan_progress(owner_key, track, plan),
    }


def _api_program_day_done(
    view: dict, week_number: int, day_key: str, done: bool, local_date: str = ""
) -> None:
    _set_program_day_done(
        _progress_owner_key(),
        view["hub"]["slug"],
        view["level"],
        view["env"],
        view["track"],
        week_number,
        day_key,
        done=done,
        local_date=local_date,
    )


def _api_save_profile(user_id, fields: Dict[str, str]) -> None:
    """The app's level / setting / goal, saved on the account like the website does."""
    update = {f"training_profile.{k}": v for k, v in fields.items()}
    update["training_profile.updated_at"] = datetime.datetime.utcnow()
    db.users.update_one({"_id": user_id}, {"$set": update})


def _api_mix(values: List[str], env: str, level: str) -> dict:
    """What the Mixer builds from these muscles, and how many exercises each one has."""
    groups, pool = _clean_groups(values), _library_for_env(env)
    built = sb.build_mix(pool, groups, level, popularity.RANK)
    return {
        "groups": groups,
        "counts": sb.mix_counts(pool, level),
        "tiers": built["tiers"],
        "more": built["more"],
        "minutes": _mix_minutes(built),
        "title": _mix_title(groups),
        "train_key": _train_key("mix", ",".join(groups), level, env) if groups else "",
    }


def _api_exercise_page() -> dict:
    args = _browse_args()
    return _browse_page(_browse_filters(args), args)


# -----------------------------------------------------------------------------
# Session mode: start a workout from a program day, session, mix or exercise; log it.
# Routes in training_routes.py, rules in training.py.
# -----------------------------------------------------------------------------
def _form_choice(form, name: str, allowed, default: str) -> str:
    value = _norm_choice(form.get(name))
    return value if value in allowed else default


def _training_source(form) -> Optional[Tuple[str, dict, List[dict]]]:
    """A Start form -> (title, source, items), or None if it doesn't describe a workout.
    `source.key` identifies "the same workout" (pressing Start twice resumes it)."""
    kind = _norm_choice(form.get("from"))
    env = _form_choice(form, "env", tx.ENVIRONMENTS, _current_env())
    level = _form_choice(form, "level", sb.LEVELS, _current_level())
    if kind == "session":
        preset = tx.SESSION_PRESETS.get(_norm_choice(form.get("p")))
        if not preset:
            return None
        split = next(s for s in tx.SESSION_SPLITS if s["key"] == preset["split"])
        allowed = sb.add_options_for(split["key"])
        adds: List[str] = []
        for value in form.getlist("add"):
            key = _norm_choice(value)
            if key in allowed and key not in adds:
                adds.append(key)
        built = _build_session(preset, env, level, adds)
        title = _session_title(preset, split)
        url = url_for("workouts_mix", p=preset["key"], add=adds, level=level, env=env)
        key = _train_key("session", preset["key"], level, env, ",".join(adds))
        source = {"kind": "session", "key": key, "label": title, "url": url, "env": env}
        if built["warmup"]:
            source["warmup"] = tr.warmup_rows(built)
        return title, source, tr.items_from_session(built)
    if kind == "coach":
        slug = slugify(form.get("slug") or "") or "-"
        url = url_for("coach_workout", slug=slug)
        return coach_workouts.source(slug, _training_exercise_lookup, url)
    if kind == "mix":
        groups = _clean_groups(form.getlist("g"))
        if not groups:
            return None
        built = sb.build_mix(_library_for_env(env), groups, level, popularity.RANK)
        main = [item for tier in built["tiers"] for item in tier["items"]]
        title = _mix_title(groups)
        url = url_for("workouts_mix", g=groups, level=level, env=env)
        key = _train_key("mix", ",".join(groups), level, env)
        source = {"kind": "mix", "key": key, "label": "Muscle Mixer", "url": url, "env": env}
        return title, source, tr.items_from_session({"main": main})
    if kind == "program":
        hub_slug = slugify(form.get("hub") or "")
        day_key = slugify(form.get("day") or "")
        week_number = _safe_int(str(form.get("week") or ""), default=0)
        if not hub_slug or not day_key:
            return None
        hub = _find_hub(hub_slug)
        level_, env_, track = _program_choice(hub_slug, form.get("level"), form.get("env"))
        if not hub or not track:
            return None
        duration = _week_count_from_duration_label(
            track.get("duration_label") or hub.get("duration_label")
        )
        plan = _track_plan(track, duration)
        _plan_progress(_progress_owner_key(), track, plan)  # sets each week's "unlocked"
        week_number = week_number or _week_for_day(plan, day_key)  # a favorite has no week
        week = next((w for w in plan if w["number"] == week_number), None)
        if not week or not week.get("unlocked"):
            return None
        day = next((d for d in week["days"] if d["key"] == day_key), None)
        if not day or not day["items"]:
            return None
        title = f"{day.get('name') or day.get('label') or 'Day'} · Week {week_number}"
        url = url_for(
            "program_hub_week_detail",
            hub_slug=hub_slug,
            week_number=week_number,
            level=level_,
            env=env_,
            day=day_key,
        )
        source = {
            "kind": "program",
            "key": _train_key("program", track.get("slug"), week_number, day_key),
            "label": hub.get("title") or "Program",
            "url": url,
            "hub": hub_slug,
            "track": track.get("slug"),
            "week": week_number,
            "day": day_key,
            "level": level_,
            "env": env_,
        }
        if progression.is_easy_phase(week.get("title") or ""):
            source["easy"] = True
        return title, source, tr.items_from_program_day(day["items"])
    if kind == "exercise":
        slug = slugify(form.get("slug") or "")
        doc = next((d for d in _public_library() if d.get("slug") == slug), None)
        if not doc:
            return None
        doc = _with_metadata_fallbacks(dict(doc))
        source = {
            "kind": "exercise",
            "key": _train_key("exercise", slug),
            "label": doc.get("name") or "Exercise",
            "url": url_for("workout_detail", slug=slug),
        }
        return doc.get("name") or "Workout", source, tr.items_from_exercise(doc, level)
    return None


def _training_complete_program(owner: str, source: dict) -> None:
    """A finished workout from a program day marks that day done (like Mark complete)."""
    level, env, track = _program_choice(
        source.get("hub") or "", source.get("level"), source.get("env")
    )
    if not track or track.get("slug") != source.get("track"):
        return
    _set_program_day_done(
        owner,
        source.get("hub") or "",
        level,
        env,
        track,
        int(source.get("week") or 0),
        source.get("day") or "",
        via="workout",
    )


def _training_exercise_lookup(slugs: List[str]) -> Dict[str, dict]:
    wanted = set(slugs)
    return {
        d["slug"]: _with_metadata_fallbacks(dict(d))
        for d in _public_library()
        if d.get("slug") in wanted
    }


def _train_active_key() -> str:
    """The source key of the viewer's workout in progress ("" if none), for "Resume"
    buttons. Templates call it; it costs one query, once per request."""
    if not hasattr(g, "_train_active_key"):
        source = training_routes.active_source(db, _progress_owner_key())
        g._train_active_key = (source or {}).get("key") or ""
    return g._train_active_key


app.jinja_env.globals["train_active_key"] = _train_active_key


def _api_favorites(level: str, env: str) -> dict:
    """What the app keeps of them: everything a list shows of a workout, the exercises, and the
    names of programs and recipes (it has those already). `order`: the newest first."""
    g.trains = (level, env)
    hearts = favorites.hearts()
    return {
        "workouts": favorites.rows("workouts"),
        "exercises": _exercises_by_slugs(favorites.slugs("exercise"), limit=500),
        "programs": favorites.slugs("program"),
        "recipes": favorites.slugs("recipe"),
        "order": [f"{h.kind}:{h.slug}" for h in hearts],
    }


def _own_session_items(preset_key: str, level: str, env: str) -> List[dict]:
    """A session's exercises for a program of their own, with the swaps they saved in it."""
    built = _build_session(tx.SESSION_PRESETS[preset_key], env, level, [])
    return tr.items_from_session({"main": built["main"]})


def _own_mix(values: List[str], level: str, env: str) -> Tuple[str, List[dict]]:
    groups = _clean_groups(values)
    built = sb.build_mix(_library_for_env(env), groups, level, popularity.RANK)
    main = [item for tier in built["tiers"] for item in tier["items"]]
    return _mix_title(groups), tr.items_from_session({"main": main})


own_builder = own_routes.OwnPrograms(
    db,
    owner_key=_progress_owner_key,
    library=_public_library,
    session_items=_own_session_items,
    mix=_own_mix,
    clear_progress=_reset_program,
)
own_routes.register(
    app,
    programs=own_builder,
    db=db,
    start=lambda: {
        "level": _current_level(),
        "env": _current_env(),
        "goal": "lose_fat" if onboarding.goal_of() == "lose_fat" else "",
    },
    session_cards=lambda env, level: _home_splits(env, level),
    library_for_env=_library_for_env,
    mix_page=_render_mix,
    clean_groups=_clean_groups,
    with_labels=_with_metadata_fallbacks,
    exercise_usage=_popular_usage,
    level_choices=LEVEL_CHOICES,
)


# After the password, a code from an authenticator app (second_lock.py). Off on this computer
# unless ADMIN_LOCK=on, and off on the live site only with ADMIN_LOCK=off.
ADMIN_LOCK = (os.getenv("ADMIN_LOCK") or "").strip().lower()
admin_lock = second_lock.register(
    app,
    db,
    secret_key=SECRET_KEY,
    on=ADMIN_LOCK == "on" or (IS_HOSTED and ADMIN_LOCK != "off"),
    reset=os.getenv("ADMIN_LOCK_RESET") or "",
    secure=IS_HOSTED,
    tell=lambda subject, text: _email_admin_soon(subject, text),
    allowed=_allowed_login_attempt,
    failed=_record_failed_login,
    clear=_clear_failed_logins,
    next_url=_safe_next_url,
    app_name=APP_NAME,
)


coach_workouts = coach.CoachWorkouts(
    db,
    library=_public_library,
    is_admin=lambda: bool(getattr(current_user, "is_admin", False)),
    picture=_picture_url,
    color=lambda day: bodyglyphs.color_of(day) if day else DAY_DEFAULT_COLOR,
    cache=lambda: LIBRARY_CACHE_SECONDS > 0,
)
coach.register(
    app,
    workouts=coach_workouts,
    locked=admin_lock.guard,
    db=db,
    owner_key=_progress_owner_key,
    exercise_lookup=_training_exercise_lookup,
)


training_routes.register(
    app,
    coach_workouts=coach_workouts,
    db=db,
    owner_key=_progress_owner_key,
    build_source=_training_source,
    complete_program_day=_training_complete_program,
    exercise_lookup=_training_exercise_lookup,
    is_safe_path=_is_safe_local_path,
    muscle_groups=tx.MUSCLE_GROUPS,
    environments=tx.ENVIRONMENTS,
    library_for_env=_library_for_env,
    current_env=_current_env,
    current_level=_current_level,
    favorites=favorites,
    exercise_usage=_popular_usage,
    day_color=_day_color,
    own_tiles=_own_tiles,
)


USERNAME_RE = re.compile(r"^[a-zA-Z0-9_]{3,30}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _create_member(username: str, email: str, password: str) -> Tuple[Optional[dict], str]:
    """A new member account: (the user doc, "") or (None, what's wrong). The website's
    sign-up form and the app's API both use it; signing in and moving the guest's data
    is left to each."""
    username = (username or "").strip()
    email = (email or "").strip()
    password = (password or "").strip()
    if not username or not email or not password:
        return None, "Username, email, and password are required."
    weak = passwords.problem(password, username, email)
    if weak:
        return None, weak
    if not USERNAME_RE.match(username):
        return None, "Username must be 3-30 characters and only letters, numbers, underscore."
    if len(email) > 254 or not EMAIL_RE.match(email):
        return None, "Enter a valid email address."
    if db.users.find_one({"username_lower": username.lower()}):
        return None, "That username is already taken."
    if db.users.find_one({"email_lower": email.lower()}):
        return None, "An account with that email already exists."
    doc = {
        "username": username,
        "username_lower": username.lower(),
        "email": email,
        "email_lower": email.lower(),
        "password_hash": generate_password_hash(password),
        "active": True,
        "created_at": datetime.datetime.utcnow(),
    }
    db.users.insert_one(doc)
    return doc, ""


# "Continue with ...": each one shows once its keys are set.
SIGN_IN_WITH = (apple_login.apple, google_login.google)


def _create_social_member(provider: social_login.Provider, who: dict) -> dict:
    """A new account for someone who came with Apple or Google: no password, the address is
    checked."""
    username = social_login.username_for(
        who, lambda name: bool(db.users.find_one({"username_lower": name.lower()}))
    )
    doc = {
        "username": username,
        "username_lower": username.lower(),
        "email": who["email"],
        "email_lower": who["email"].lower(),
        **social_login.fields(provider, who),
        "active": True,
        "created_at": datetime.datetime.utcnow(),
    }
    db.users.insert_one(doc)
    return doc


# The app's JSON API (/api/v1): after the workout helpers it shares with the logger.
api.register(
    app,
    admin_lock=admin_lock,
    db=db,
    csrf=csrf,
    app_name=APP_NAME,
    find_member=lambda identity: db.users.find_one(
        {"$or": [{"email_lower": identity}, {"username_lower": identity}]}
    ),
    password_ok=lambda doc, pw: bool(doc.get("password_hash"))
    and check_password_hash(doc["password_hash"], pw),
    user_for=_api_member_user,
    migrate_guest=_migrate_guest_state_to_member,
    throttle_key=lambda: _login_throttle_key("member"),
    throttle_allowed=_allowed_login_attempt,
    throttle_fail=_record_failed_login,
    throttle_clear=_clear_failed_logins,
    client_ip=_client_ip,
    secret=SECRET_KEY,
    exercise_page=_api_exercise_page,
    exercise_by_slug=_api_exercise,
    video_links=_video_links,
    program_cards=_api_program_cards,
    visitor_text=visitor_text,
    public_base=_public_base,
    owner_key=_progress_owner_key,
    build_source=_training_source,
    complete_program_day=_training_complete_program,
    exercise_lookup=_training_exercise_lookup,
    create_member=_create_member,
    sign_in_with=SIGN_IN_WITH,
    create_social_member=_create_social_member,
    # defined further down; looked up when called
    delete_member=lambda user: _delete_member(user),
    password_problem=lambda user, password: _password_problem(user, password),
    export_data=lambda owner, user=None: _viewer_export(owner, user),
    delete_viewer_data=lambda owner: _delete_viewer_data(owner),
    legal_links=lambda: _legal_links(),
    session_cards=lambda env, level: _home_splits(env, level),
    session_plan=lambda preset, env, level, adds: _build_session(
        preset, env, level, adds, with_options=True
    ),
    session_key=lambda preset, env, level, adds: _train_key(
        "session", preset["key"], level, env, ",".join(adds)
    ),
    coach_picks=lambda: _api_coach_picks(),
    reset_program=lambda owner, track: _reset_program(owner, track),
    swap_exercise=_swap_in_session,
    order_session=_order_session,
    reset_swaps=lambda preset, env, level: db.session_swaps.delete_one(
        _swap_key(preset, env, level)
    ),
    mix_plan=_api_mix,
    library_for_env=_library_for_env,
    group_cards=_group_cards,
    picture_url=lambda doc, big: _picture_url(doc, big),
    send_feedback=send_feedback,
    report_crash=crashes.register(app, db, lambda subject, text: _email_admin_soon(subject, text)),
    days_trained=lambda owner: _days_trained(owner),
    related_exercises=lambda doc, but: _related_exercises(doc, but),
    exercise_usage=_popular_usage,
    favorites=_api_favorites,
    set_heart=favorites.put,
    food_lists=food_lists,
    save_profile=_api_save_profile,
    program_view=_api_program,
    own_builder=own_builder,
    coach_workouts=coach_workouts,
    program_day_done=_api_program_day_done,
    week_for_day=_week_for_day,
    program_day_key=lambda view, week, day: _train_key(
        "program", view["track"].get("slug"), week, day
    ),
)


@app.route("/search")
def search():
    """One search over sessions, exercises, programs and recipes (one_search.py)."""
    q = _clean_search_query(request.args.get("q"))
    found: dict = {"groups": [], "q": "", "instead": ""}
    if q:
        hubs = db.programs.find(_public_program_query({"kind": {"$ne": "track"}})).sort(
            [("order", 1), ("created_at", -1)]
        )
        programs = []
        for hub in own_builder.hubs() + list(hubs):
            facts = program_content.card_facts(hub) + program_content.card_tags(hub, [])
            programs.append(dict(hub, facts=facts, find=one_search.program_find(hub, facts)))
        coached = [one_search.coach_session(c) for c in coach_workouts.cards()]
        found = one_search.look(
            q, _public_library(), programs, nutrition.RECIPES, _popular_usage(), coached
        )
        for group in found["groups"]:
            if group["kind"] == "exercises":
                group["items"] = [_with_metadata_fallbacks(dict(w)) for w in group["items"]]
    return render_template(
        "search_results.html",
        q=q,
        found=found,
        group_cards=_group_cards(DEFAULT_ENV) if not found["groups"] else [],
    )


# -----------------------------------------------------------------------------
# Auth routes
# -----------------------------------------------------------------------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        throttle_key = _login_throttle_key("admin")
        # Check the limit before verifying credentials; otherwise a locked-out
        # client could keep guessing and still be let in on a correct guess.
        if not _allowed_login_attempt(throttle_key):
            flash("Too many failed login attempts. Try again in ~15 minutes.", "danger")
            return render_template("login.html"), 429

        username = (request.form.get("username") or "").strip()
        password = (request.form.get("password") or "").strip()

        if _check_admin_credentials(username, password):
            _clear_failed_logins(throttle_key)
            login_user(User("admin", role="admin"))
            flash("Logged in.", "success")
            return redirect(_safe_next_url(default_endpoint="admin_index"))

        _record_failed_login(throttle_key)
        flash("Invalid credentials.", "danger")

    return render_template("login.html")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    if not getattr(current_user, "is_admin", False):
        abort(403)
    logout_user()
    flash("Logged out.", "success")
    return admin_lock.forget(redirect(url_for("home")))


@app.route("/account/register", methods=["GET", "POST"])
def account_register():
    if getattr(current_user, "is_authenticated", False) and getattr(
        current_user, "is_member", False
    ):
        return redirect(url_for("account_profile"))
    if getattr(current_user, "is_authenticated", False):  # the backup admin login
        return redirect(url_for("admin_index"))

    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        email = (request.form.get("email") or "").strip()
        password = (request.form.get("password") or "").strip()
        confirm = (request.form.get("confirm_password") or "").strip()

        if username and email and password and password != confirm:
            flash("Passwords do not match.", "danger")
            return render_template("account_register.html", form=request.form)
        doc, problem = _create_member(username, email, password)
        if not doc:
            flash(problem, "danger")
            return render_template("account_register.html", form=request.form)

        member_user = User(
            f"member:{doc['_id']}",
            role="member",
            user_oid=str(doc["_id"]),
            username=doc["username"],
        )
        login_user(member_user)
        _migrate_guest_state_to_member(_viewer_id(), f"user:{doc['_id']}")
        flash("Account created.", "success")
        # Three quick questions next (skippable); answers already given come along.
        nxt = (request.form.get("next") or "").strip()
        return redirect(url_for("onboarding_start", next=nxt if _is_safe_local_path(nxt) else None))

    return render_template("account_register.html", form=request.form)


def _sign_in_member(doc: dict) -> None:
    """Sign a member in on the website: what they did as a guest comes along, and their
    level, setting, goal and theme come back."""
    _migrate_guest_state_to_member(_viewer_id(), f"user:{doc['_id']}")
    login_user(
        User(
            _member_login_id(doc),
            role="member",
            user_oid=str(doc["_id"]),
            username=doc.get("username"),
        )
    )
    db.users.update_one(
        {"_id": doc["_id"]}, {"$set": {"last_login_at": datetime.datetime.utcnow()}}
    )
    onboarding.apply_profile(doc.get("training_profile"), sb.LEVELS, tx.ENVIRONMENTS)
    g._apply_theme = (doc.get("training_profile") or {}).get("theme")
    g._profile_from_account = True


_finish_links = social_login.register(
    app,
    db=db,
    csrf=csrf,
    providers=SIGN_IN_WITH,
    public_base=_public_base,
    safe_path=_is_safe_local_path,
    sign_in=_sign_in_member,
    create_member=_create_social_member,
)


@app.route("/account/login", methods=["GET", "POST"])
def account_login():
    if getattr(current_user, "is_authenticated", False) and getattr(
        current_user, "is_member", False
    ):
        return redirect(url_for("account_profile"))
    if getattr(current_user, "is_authenticated", False):  # the backup admin login
        return redirect(url_for("admin_index"))

    if request.method == "POST":
        throttle_key = _login_throttle_key("member")
        if not _allowed_login_attempt(throttle_key):
            flash("Too many failed sign-in attempts. Try again in ~15 minutes.", "danger")
            return (
                render_template("account_login.html", identity=request.form.get("identity", "")),
                429,
            )

        identity = (request.form.get("identity") or "").strip().lower()
        password = (request.form.get("password") or "").strip()

        if not identity or not password:
            flash("Email/username and password are required.", "danger")
            return render_template("account_login.html", identity=request.form.get("identity", ""))

        doc = db.users.find_one({"$or": [{"email_lower": identity}, {"username_lower": identity}]})
        if (
            not doc
            or not doc.get("password_hash")
            or not check_password_hash(doc["password_hash"], password)
        ):
            _record_failed_login(throttle_key)
            flash("Invalid login.", "danger")
            return render_template("account_login.html", identity=request.form.get("identity", ""))
        if doc.get("active") is False:
            flash("This account is inactive.", "danger")
            return render_template("account_login.html", identity=request.form.get("identity", ""))

        _clear_failed_logins(throttle_key)
        _sign_in_member(doc)
        linked = " and ".join(_finish_links(doc))
        flash(f"Signed in, and {linked} is connected." if linked else "Signed in.", "success")
        return redirect(_safe_next_url(default_endpoint="home"))

    return render_template("account_login.html")


@app.route("/account/logout", methods=["POST"])
def account_logout():
    if not getattr(current_user, "is_authenticated", False):
        return redirect(url_for("account_login"))
    if not getattr(current_user, "is_member", False):
        return redirect(url_for("admin_index"))
    logout_user()
    flash("Signed out.", "success")
    return admin_lock.forget(redirect(url_for("home")))


# -----------------------------------------------------------------------------
# Password reset by email
# -----------------------------------------------------------------------------
# The link carries a random token; only its SHA-256 is stored, so a database
# leak can't be turned into working links. Tokens last an hour, work once, and
# a used one cancels the account's other open links.
RESET_TOKEN_TTL_SEC = 60 * 60
RESET_PER_ACCOUNT_PER_HOUR = 3


def _reset_token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _deliver_email(to: str, subject: str, text: str, html: Optional[str] = None) -> None:
    """Send in the background, so the page answers at once and takes the same time
    whether or not the address has an account."""

    def run():
        try:
            mailer.send(to, subject, text, html)
        except mailer.MailError as e:
            app.logger.warning("Email could not be sent: %s", e)

    threading.Thread(target=run, daemon=True).start()


def _reset_email(doc, link: str) -> Tuple[str, str, str]:
    name = doc.get("username") or "there"
    subject = f"Reset your {APP_NAME} password"
    text = (
        f"Hi {name},\n\n"
        f"Someone asked to reset the password for your {APP_NAME} account. "
        "If it was you, open this link within the next hour:\n\n"
        f"{link}\n\n"
        "If it wasn't you, ignore this email. Your password stays the same.\n\n"
        f"{APP_NAME}\n"
    )
    html = render_template("email_reset.html", name=name, link=link)
    return subject, text, html


def _start_password_reset(email_lower: str) -> None:
    """Email a reset link if the address belongs to an active member. Silent either way."""
    doc = db.users.find_one({"email_lower": email_lower, "active": {"$ne": False}})
    if not doc or not doc.get("email"):
        return
    now = datetime.datetime.utcnow()
    recent = db.password_resets.count_documents(
        {"user_id": doc["_id"], "created_at": {"$gte": now - datetime.timedelta(hours=1)}}
    )
    if recent >= RESET_PER_ACCOUNT_PER_HOUR:
        app.logger.info("Password reset skipped: hourly limit reached for one account")
        return
    token = secrets.token_urlsafe(32)
    db.password_resets.insert_one(
        {
            "token_hash": _reset_token_hash(token),
            "user_id": doc["_id"],
            "created_at": now,
            "expires_at": now + datetime.timedelta(seconds=RESET_TOKEN_TTL_SEC),
            "used_at": None,
        }
    )
    subject, text, html = _reset_email(doc, _public_url("account_reset", token=token))
    _deliver_email(doc["email"], subject, text, html)


def _open_reset(token: str):
    """The reset record for a token that is still usable, else None."""
    if not token or len(token) > 200:
        return None
    rec = db.password_resets.find_one({"token_hash": _reset_token_hash(token)})
    if not rec or rec.get("used_at") or rec.get("expires_at") is None:
        return None
    if rec["expires_at"] <= datetime.datetime.utcnow():
        return None
    return rec


def _private_page(resp):
    """Reset pages hold a secret in the URL: keep them out of caches and referrers."""
    resp = make_response(resp)
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["Referrer-Policy"] = "no-referrer"
    return resp


@app.route("/account/forgot", methods=["GET", "POST"])
def account_forgot():
    if not MAIL_ENABLED:
        abort(404)
    if getattr(current_user, "is_authenticated", False):
        return redirect(url_for("account_profile"))

    if request.method == "POST":
        throttle_key = _login_throttle_key("forgot")
        if not _allowed_login_attempt(throttle_key):
            flash("Too many requests. Try again in about 15 minutes.", "danger")
            return render_template("account_forgot.html"), 429
        email = (request.form.get("email") or "").strip()
        if not email or "@" not in email or len(email) > 254:
            flash("Enter the email you signed up with.", "danger")
            return render_template("account_forgot.html", email=email)
        _record_failed_login(throttle_key)  # counts requests, not failures
        try:
            _start_password_reset(email.lower())
        except PyMongoError as e:
            app.logger.error("Password reset could not start: %s", e)
        return render_template("account_forgot.html", sent_to=email)

    return render_template("account_forgot.html")


@app.route("/account/reset/<token>", methods=["GET", "POST"])
def account_reset(token):
    if not MAIL_ENABLED:
        abort(404)
    rec = _open_reset(token)
    if not rec:
        return _private_page(render_template("account_reset.html", expired=True))

    if request.method == "POST":
        password = request.form.get("password") or ""
        confirm = request.form.get("confirm_password") or ""
        error = None
        user = db.users.find_one({"_id": rec["user_id"]}, {"username": 1, "email": 1}) or {}
        weak = passwords.problem(password, user.get("username") or "", user.get("email") or "")
        if weak:
            error = weak
        elif password != confirm:
            error = "The two passwords don't match."
        if error:
            flash(error, "danger")
            return _private_page(render_template("account_reset.html", token=token))

        now = datetime.datetime.utcnow()
        # Claim the token first, so two quick submits can't both use it.
        claimed = db.password_resets.update_one(
            {"_id": rec["_id"], "used_at": None}, {"$set": {"used_at": now}}
        )
        if not claimed.modified_count:
            return _private_page(render_template("account_reset.html", expired=True))
        db.password_resets.update_many(
            {"user_id": rec["user_id"], "used_at": None}, {"$set": {"used_at": now}}
        )
        doc = db.users.find_one_and_update(
            {"_id": rec["user_id"], "active": {"$ne": False}},
            {
                "$set": {
                    # Same normalisation as sign-up and sign-in, which strip.
                    "password_hash": generate_password_hash(password.strip()),
                    "password_changed_at": now,
                },
                "$inc": {"auth_gen": 1},
            },
            return_document=ReturnDocument.AFTER,
        )
        if not doc:
            return _private_page(render_template("account_reset.html", expired=True))

        if getattr(current_user, "is_authenticated", False):
            logout_user()
        _migrate_guest_state_to_member(_viewer_id(), f"user:{doc['_id']}")
        login_user(
            User(
                _member_login_id(doc),
                role="member",
                user_oid=str(doc["_id"]),
                username=doc.get("username"),
            )
        )
        _finish_links(doc)
        flash("Password changed. You're signed in.", "success")
        return redirect(url_for("home"))

    return _private_page(render_template("account_reset.html", token=token))


# -----------------------------------------------------------------------------
# Your data: export, delete account, forget this device; privacy and terms pages.
# Every collection keyed by `_progress_owner_key()` is listed here, so export and
# delete always cover the same data (add new per-viewer collections to this list).
# -----------------------------------------------------------------------------
VIEWER_COLLECTIONS = (
    "favorites",
    "program_favorites",
    "program_day_progress",
    "program_week_progress",
    "macro_profiles",
    "food_log",
    "weight_log",
    "training_sessions",
    "saved_workouts",
    "own_programs",
    "session_swaps",
    "feedback",
)
CONTACT_EMAIL = (os.getenv("CONTACT_EMAIL") or "").strip()
PRIVACY_UPDATED = "January 2, 2027"
TERMS_UPDATED = "18 November 2026"
# Daily database backups (kept off Render, by the person running Qiltsim) are deleted after
# this many days, so deleted accounts and data are fully gone by then. privacy.html and
# /delete-account say so: change all three together.
BACKUP_KEEP_DAYS = 30


def _delete_viewer_data(owner_key: str) -> int:
    removed = 0
    for name in VIEWER_COLLECTIONS:
        removed += db[name].delete_many({"viewer_id": owner_key}).deleted_count
    return removed


def _export_value(value):
    if isinstance(value, (datetime.datetime, datetime.date)):
        return value.isoformat()
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, dict):
        return {k: _export_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_export_value(v) for v in value]
    return value


def _viewer_export(owner_key: str, user: Optional[dict] = None) -> dict:
    """Everything Qiltsim keeps for one member (with `user`) or guest, as plain JSON data.
    The website's download and the app's API both use it."""
    data: dict = {"exported_at": datetime.datetime.utcnow().isoformat() + "Z"}
    if user is not None:
        data["account"] = {
            "username": user.get("username"),
            "email": user.get("email"),
            **{f"{p.name}_account": user.get(p.email) for p in SIGN_IN_WITH},
            "created_at": user.get("created_at"),
            "password_changed_at": user.get("password_changed_at"),
            "training_profile": user.get("training_profile"),
        }
    for name in VIEWER_COLLECTIONS:
        data[name] = [
            {k: v for k, v in doc.items() if k not in ("_id", "viewer_id")}
            for doc in db[name].find({"viewer_id": owner_key})
        ]
    return _export_value(data)


def _password_problem(user: Optional[dict], password: str) -> str:
    """Before deleting an account: "" if the password is right, else what to say. Shares
    the sign-in throttle (per network address)."""
    throttle_key = _login_throttle_key("password")
    if not _allowed_login_attempt(throttle_key):
        return "Too many attempts. Try again in about 15 minutes."
    if user and not user.get("password_hash"):  # Apple or Google: types the username instead
        # (or the email: an app from before 2027 asks for that)
        if password.strip().lower() in (user.get("username_lower"), user.get("email_lower")):
            return ""
        return "That isn't this account's username, so nothing was deleted."
    if not user or not check_password_hash(user.get("password_hash") or "", password or ""):
        _record_failed_login(throttle_key)
        return "That password isn't right, so nothing was deleted."
    return ""


def _delete_member(user: dict) -> None:
    """The account and everything saved with it, from the website or the app."""
    _delete_viewer_data(f"user:{user['_id']}")
    db.password_resets.delete_many({"user_id": user["_id"]})
    db.api_tokens.delete_many({"user_id": user["_id"]})
    db.users.delete_one({"_id": user["_id"]})
    for provider in SIGN_IN_WITH:
        provider.forget(user)
    app.logger.info("Account deleted at the member's request.")


def _legal_links() -> dict:
    """Absolute links the app shows (and Google Play asks for)."""
    return {
        "privacy": _public_url("privacy_page"),
        "terms": _public_url("terms_page"),
        "delete_account": _public_url("delete_account_help"),
        "feedback": _public_url("feedback"),
        "support": f"mailto:{CONTACT_EMAIL}" if CONTACT_EMAIL else _public_url("feedback"),
    }


@app.route("/privacy")
def privacy_page():
    return render_template(
        "privacy.html",
        contact_email=CONTACT_EMAIL,
        updated=PRIVACY_UPDATED,
        backup_days=BACKUP_KEEP_DAYS,
    )


@app.route("/delete-account")
def delete_account_help():
    """How to delete an account and its data, for anyone, signed in or not (Google Play
    asks for this page's address)."""
    return render_template(
        "delete_account.html", contact_email=CONTACT_EMAIL, backup_days=BACKUP_KEEP_DAYS
    )


@app.route("/terms")
def terms_page():
    return render_template("terms.html", contact_email=CONTACT_EMAIL, updated=TERMS_UPDATED)


@app.route("/privacy/forget-device", methods=["POST"])
def privacy_forget_device():
    """Guests: delete everything saved against this device and start fresh."""
    if getattr(current_user, "is_authenticated", False):
        flash("You're signed in: delete your account from the account page instead.", "info")
        return redirect(url_for("account_profile"))
    removed = _delete_viewer_data(_viewer_id())
    resp = redirect(url_for("privacy_page"))
    resp.delete_cookie("nfg_vid", samesite="Lax")
    flash(
        (
            "Done. Nothing from this device is kept any more."
            if removed
            else "There was nothing saved for this device."
        ),
        "success",
    )
    return resp


@app.route("/account/export")
def account_export():
    """Everything Qiltsim keeps about this member, as one JSON file."""
    owner_key = _member_owner_key()
    oid = getattr(current_user, "user_oid", None)
    if not owner_key or not oid:
        return redirect(url_for("account_login", next=request.path))
    user = db.users.find_one({"_id": ObjectId(oid)}) or {}
    resp = make_response(jsonify(_viewer_export(owner_key, user)))
    stamp = datetime.date.today().isoformat()
    resp.headers["Content-Disposition"] = f'attachment; filename="qiltsim-data-{stamp}.json"'
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.route("/account/delete", methods=["POST"])
def account_delete():
    """Delete the account and everything linked to it. Needs the current password."""
    oid = getattr(current_user, "user_oid", None)
    owner_key = _member_owner_key()
    if not owner_key or not oid:
        return redirect(url_for("account_login"))
    user = db.users.find_one({"_id": ObjectId(oid)})
    problem = _password_problem(user, (request.form.get("password") or "").strip())
    if problem:
        flash(problem, "danger")
        return redirect(url_for("account_profile") + "#your-data")
    _delete_member(user)
    logout_user()
    flash("Your account and everything saved with it are deleted.", "success")
    return redirect(url_for("home"))


@app.route("/account/password", methods=["POST"])
def account_password():
    """Change password while signed in: needs the current one; signs out other sessions."""
    oid = getattr(current_user, "user_oid", None)
    if not getattr(current_user, "is_authenticated", False) or not oid:
        return redirect(url_for("account_login"))
    throttle_key = _login_throttle_key("password")
    if not _allowed_login_attempt(throttle_key):
        flash("Too many attempts. Try again in about 15 minutes.", "danger")
        return redirect(url_for("account_profile") + "#password")
    doc = db.users.find_one({"_id": ObjectId(oid), "active": {"$ne": False}})
    current = (request.form.get("current_password") or "").strip()
    password = request.form.get("password") or ""
    confirm = request.form.get("confirm_password") or ""
    error = None
    if not doc or not check_password_hash(doc.get("password_hash") or "", current):
        _record_failed_login(throttle_key)
        error = "Your current password isn't right."
    elif weak := passwords.problem(password, doc.get("username") or "", doc.get("email") or ""):
        error = weak
    elif password != confirm:
        error = "The two new passwords don't match."
    if error:
        flash(error, "danger")
        return redirect(url_for("account_profile") + "#password")
    doc = db.users.find_one_and_update(
        {"_id": doc["_id"]},
        {
            "$set": {
                "password_hash": generate_password_hash(password.strip()),
                "password_changed_at": datetime.datetime.utcnow(),
            },
            "$inc": {"auth_gen": 1},
        },
        return_document=ReturnDocument.AFTER,
    )
    # Stay signed in here with the new session generation; every other session ends.
    login_user(
        User(
            _member_login_id(doc),
            role="member",
            user_oid=str(doc["_id"]),
            username=doc.get("username"),
        )
    )
    flash("Password changed. Other devices are signed out.", "success")
    return redirect(url_for("account_profile"))


def _days_trained(owner_key: str) -> int:
    """Days with a workout in the log or a program day ticked, each day once."""
    mine = {"viewer_id": owner_key}
    logged = db.training_sessions.distinct("local_date", {**mine, "status": "done"})
    # One done by finishing a workout is in the log already, under the viewer's own date.
    ticked = db.program_day_progress.find(
        {**mine, "completed_at": {"$ne": None}, "via": {"$ne": "workout"}},
        {"_id": 0, "completed_at": 1, "local_date": 1},
    )
    return len({d for d in logged if d} | {_tick_date(r) for r in ticked})


@app.route("/account")
def account_profile():
    if not getattr(current_user, "is_authenticated", False):
        return redirect(url_for("account_login", next=request.path))

    if not getattr(current_user, "is_member", False):
        return redirect(url_for("admin_index"))

    owner_key = _member_owner_key()
    if not owner_key:
        return redirect(url_for("account_login"))

    # Preferences: ?level= / ?env= links reuse the remembered-cookie logic.
    level = _current_level()
    env = _current_env()
    oid = getattr(current_user, "user_oid", None)
    user_doc = db.users.find_one({"_id": ObjectId(oid)}) if ObjectId.is_valid(str(oid)) else None

    hubs = list(
        db.programs.find(_public_program_query({"kind": "hub"})).sort(
            [("order", 1), ("created_at", -1)]
        )
    )
    mine = own_builder.hubs()
    plans = [c for c in _program_cards(mine + hubs) if c.get("started")]
    completed_days = _days_trained(owner_key)
    recent_days = list(
        db.program_day_progress.find({"viewer_id": owner_key}).sort([("completed_at", -1)]).limit(5)
    )
    hub_titles = {h.get("slug"): h.get("title") for h in mine + hubs}
    for r in recent_days:
        r["day_name"], r["day_color"] = _day_style((r.get("day_key") or "").replace("-", " "))
        r["hub_title"] = hub_titles.get(r.get("hub_slug")) or "Program"

    joined = (user_doc or {}).get("created_at")
    return render_template(
        "account_profile.html",
        user_doc=user_doc or {},
        joined=joined,
        plans=plans,
        completed_days=completed_days,
        recent_days=recent_days,
        favorite_count=len(favorites.hearts()),
        macros=nutrition.today_summary(db, owner_key),
        macro_goals=nutrition.mx.GOALS,
        level=level,
        env=env,
        theme=_theme_pref(),
        level_options=[
            (k, label, url_for("account_profile", level=k)) for k, label in LEVEL_CHOICES
        ],
        env_options=[
            (k, e["label"], url_for("account_profile", env=k)) for k, e in tx.ENVIRONMENTS.items()
        ],
        goal=onboarding.goal_of(),
        goal_options=[
            (k, v["label"], url_for("onboarding_goal", goal=k, next=url_for("account_profile")))
            for k, v in onboarding.GOALS.items()
        ],
    )


@app.route("/health")
def health():
    return {"status": "ok"}, 200


# -----------------------------------------------------------------------------
# Admin: Workouts
# -----------------------------------------------------------------------------
@app.route("/admin")
@login_required
def admin_index():
    try:
        items = list(db.workouts.find().sort([("created_at", -1)]))
        programs = list(
            db.programs.find(
                {},
                {
                    "title": 1,
                    "slug": 1,
                    "kind": 1,
                    "active": 1,
                    "publish_status": 1,
                    "show_on_home": 1,
                },
            )
        )
    except Exception as e:
        app.logger.warning("Admin index DB read failed: %s", e)
        flash(
            "Signed in, but database is unreachable. Check MONGO_URI/MONGO_URI_LOCAL for local setup.",
            "warning",
        )
        items = []
        programs = []

    for w in items:
        readiness = _workout_readiness_report(w)
        w["_quality_missing"] = readiness["missing_metadata"]
        w["_readiness"] = readiness
        _with_metadata_fallbacks(w)
    quality_summary = _workout_quality_summary(items)
    link_health = _program_link_health_report()
    readiness_by_program = {}
    for p in programs:
        pid = p.get("_id")
        if pid is None:
            continue
        readiness_by_program[str(pid)] = _program_readiness_report(p)
    program_summary = _program_readiness_summary(programs, readiness_by_program)
    return render_template(
        "admin_index.html",
        items=items,
        quality_summary=quality_summary,
        link_health=link_health,
        program_summary=program_summary,
    )


# Admin → Content sync (content_admin.py): the dry run and Apply, from a browser.
content_admin.register(app, db=db, invalidate=lambda: _invalidate_library_cache())


@app.route("/admin/coach-picks", methods=["GET", "POST"])
@login_required
def admin_coach_picks():
    """Add, remove and reorder Coach's Picks (Home's hand-picked rail). Saves an override
    in `curated_collections`; "Reset" goes back to content/collections/coach-picks.yaml."""
    picks = _coach_picks()
    items = list(picks["items"])
    if request.method == "POST":
        action = (request.form.get("action") or "").strip()
        slug = (request.form.get("slug") or "").strip()
        title, subtitle = picks["title"], picks["subtitle"]
        if action == "reset":
            db.curated_collections.delete_one({"key": PICKS_KEY})
            _invalidate_library_cache()
            flash("Coach's Picks are back to the content file.", "success")
            return redirect(url_for("admin_coach_picks"))
        if action == "add":
            query = slug or (request.form.get("q") or "").strip()
            match = (
                db.workouts.find_one(
                    {"$or": [{"slug": query}, {"name": Regex(f"^{re.escape(query)}$", "i")}]},
                    {"slug": 1, "name": 1},
                )
                if query
                else None
            )
            if not match:
                flash(f"No exercise called “{query}”.", "warning")
                return redirect(url_for("admin_coach_picks"))
            if match["slug"] in items:
                flash(f"{match.get('name')} is already a pick.", "info")
                return redirect(url_for("admin_coach_picks"))
            items.append(match["slug"])
        elif action in ("up", "down", "remove") and slug in items:
            i = items.index(slug)
            if action == "remove":
                items.pop(i)
            elif action == "up" and i > 0:
                items[i - 1], items[i] = items[i], items[i - 1]
            elif action == "down" and i < len(items) - 1:
                items[i + 1], items[i] = items[i], items[i + 1]
        elif action == "text":
            title = (request.form.get("title") or "").strip()[:80] or "Coach's Picks"
            subtitle = (request.form.get("subtitle") or "").strip()[:160]
        else:
            abort(400)
        db.curated_collections.update_one(
            {"key": PICKS_KEY},
            {
                "$set": {
                    "title": title,
                    "subtitle": subtitle,
                    "items": items,
                    "updated_at": datetime.datetime.utcnow(),
                }
            },
            upsert=True,
        )
        _invalidate_library_cache()
        return redirect(url_for("admin_coach_picks") + (f"#pick-{slug}" if slug else ""))

    docs = {d["slug"]: d for d in db.workouts.find({"slug": {"$in": items}})}
    rows = []
    for s in items:
        doc = docs.get(s)
        rows.append(
            {
                "slug": s,
                "doc": _with_metadata_fallbacks(dict(doc)) if doc else None,
                "problem": (
                    "No exercise with this slug: it's skipped on Home"
                    if not doc
                    else (
                        "Draft: hidden on Home until it's published"
                        if doc.get("publish_status") == "draft"
                        else ""
                    )
                ),
            }
        )
    choices = list(
        db.workouts.find(
            {"publish_status": {"$ne": "draft"}, "slug": {"$nin": items}}, {"slug": 1, "name": 1}
        ).sort([("name", 1)])
    )
    return render_template(
        "admin_coach_picks.html",
        picks=picks,
        rows=rows,
        choices=choices,
        coach_up=bool(coach_workouts.docs()),
    )


@app.route("/admin/workouts/backfill-metadata", methods=["POST"])
@login_required
def admin_workout_backfill_metadata():
    target_query = {
        "$or": [
            {"primary_muscle": {"$in": [None, ""]}},
            {"movement_pattern": {"$in": [None, ""]}},
            {"equipment": {"$in": [None, ""]}},
            {"difficulty_tier": {"$in": [None, ""]}},
        ]
    }

    updated = 0
    for w in db.workouts.find(target_query):
        patch = {}
        primary = w.get("primary_muscle") or _primary_muscle_from_doc(w)
        movement = w.get("movement_pattern") or _infer_movement_from_primary_muscle(primary)
        equipment = w.get("equipment") or _infer_equipment_from_style(w.get("style"))
        tier = w.get("difficulty_tier") or _infer_difficulty_tier_from_level(w.get("level"))

        if primary and not w.get("primary_muscle"):
            patch["primary_muscle"] = primary
        if movement and not w.get("movement_pattern"):
            patch["movement_pattern"] = movement
        if equipment and not w.get("equipment"):
            patch["equipment"] = equipment
        if tier and not w.get("difficulty_tier"):
            patch["difficulty_tier"] = tier

        if patch:
            db.workouts.update_one({"_id": w["_id"]}, {"$set": patch})
            updated += 1
    if updated:
        _library.clear()  # leaves no date behind for the library check to notice

    flash(f"Metadata backfill complete. Updated {updated} workout(s).", "success")
    return redirect(url_for("admin_index"))


@app.route("/admin/workouts/quality")
@login_required
def admin_workout_quality():
    workouts = list(db.workouts.find().sort([("name", 1)]))
    rows = []
    for w in workouts:
        issues = _workout_quality_issues(w)
        if not issues:
            continue
        rows.append(
            {
                "workout": w,
                "issues": issues,
            }
        )

    summary = _workout_quality_summary(workouts)
    return render_or_fallback(
        "admin_workout_quality.html",
        rows=rows,
        summary=summary,
    )


@app.route("/admin/taxonomy-qa")
@login_required
def admin_taxonomy_qa():
    report = _taxonomy_qa_report()
    return render_or_fallback(
        "admin_taxonomy_qa.html",
        report=report,
    )


@app.route("/admin/templates")
@login_required
def admin_template_library():
    report = _template_library_report(
        q=(request.args.get("q") or "").strip(),
        kind=request.args.get("kind") or "",
        source=request.args.get("source") or "",
        archived=request.args.get("archived") or "active",
    )
    return render_or_fallback(
        "admin_template_library.html",
        report=report,
    )


@app.route("/admin/templates/<template_id>")
@login_required
def admin_template_library_detail(template_id):
    template = _content_template_by_id(template_id)
    if not template:
        abort(404)
    preview = _template_preview_payload(template)
    return render_or_fallback(
        "admin_template_detail.html",
        template=preview,
    )


@app.route("/admin/templates/<template_id>/rename", methods=["POST"])
@login_required
def admin_template_library_rename(template_id):
    template = _find_saved_template(request.form.get("kind"), template_id)
    if not template:
        abort(404)
    name = _clean_text(request.form.get("name"))
    if not name:
        flash("Template name is required.", "danger")
        return redirect(url_for("admin_template_library"))
    conflicting = _content_template_collection().find_one(
        {
            "kind": _norm_choice(template.get("kind")),
            "key": slugify(name),
            "_id": {"$ne": template["_id"]},
        },
        {"_id": 1},
    )
    if conflicting:
        flash(f'A template named "{name}" already exists for this type.', "danger")
        return redirect(url_for("admin_template_library"))
    action = _upsert_content_template(
        _norm_choice(template.get("kind")),
        name,
        {
            k: v
            for k, v in template.items()
            if k not in {"_id", "kind", "name", "key", "created_at", "updated_at"}
        },
    )
    if action == "created":
        _content_template_collection().delete_one({"_id": template["_id"]})
    flash(f'Template renamed to "{name}".', "success")
    return redirect(url_for("admin_template_library"))


@app.route("/admin/templates/<template_id>/duplicate", methods=["POST"])
@login_required
def admin_template_library_duplicate(template_id):
    template = _content_template_by_id(template_id)
    if not template:
        abort(404)
    new_name = _next_template_copy_name(
        _norm_choice(template.get("kind")), _clean_text(template.get("name")) or "Template"
    )
    payload = {
        k: v
        for k, v in template.items()
        if k not in {"_id", "kind", "name", "key", "created_at", "updated_at", "archived"}
    }
    _upsert_content_template(_norm_choice(template.get("kind")), new_name, payload)
    flash(f'Template duplicated as "{new_name}".', "success")
    return redirect(url_for("admin_template_library"))


@app.route("/admin/templates/<template_id>/archive", methods=["POST"])
@login_required
def admin_template_library_archive(template_id):
    template = _content_template_by_id(template_id)
    if not template:
        abort(404)
    archived = request.form.get("archived") == "1"
    _content_template_collection().update_one(
        {"_id": template["_id"]},
        {"$set": {"archived": archived, "updated_at": datetime.datetime.utcnow()}},
    )
    flash(
        f'Template {"archived" if archived else "unarchived"}: {template.get("name")}.', "success"
    )
    return redirect(url_for("admin_template_library"))


@app.route("/admin/templates/<template_id>/delete", methods=["POST"])
@login_required
def admin_template_library_delete(template_id):
    template = _content_template_by_id(template_id)
    if not template:
        abort(404)
    _content_template_collection().delete_one({"_id": template["_id"]})
    flash(f'Template deleted: {template.get("name")}.', "success")
    return redirect(url_for("admin_template_library"))


@app.route("/admin/workouts/new", methods=["GET", "POST"])
@login_required
def admin_workout_new():
    if request.method == "POST":
        name = _clean_text(request.form.get("name"))
        raw_level = _clean_text(request.form.get("level"))
        level = _normalize_level_label(raw_level)
        level_warning = bool(raw_level and level not in WORKOUT_LEVELS)
        style_options = get_styles()
        style, style_warning = _normalize_style_label(request.form.get("style"), style_options)
        body_parts, body_part_warnings = _normalize_body_parts(
            _split_list(request.form.get("body_parts", ""))
        )
        body_part = (
            body_parts[0] if body_parts else (_clean_text(request.form.get("body_part")) or "")
        )
        images = _collect_ordered_images_from_form(request)
        muscle_image = _collect_muscle_image_from_form(request)
        info = _clean_text(request.form.get("info")) or None
        tips = _split_list(request.form.get("tips", ""))
        youtube_id = _extract_youtube_id(request.form.get("youtube_id"))
        is_favorite = request.form.get("is_favorite") == "on"
        rating = float(request.form.get("rating") or 0)
        slug = _clean_text(request.form.get("slug") or slugify(name))
        metadata, meta_errors = _workout_metadata_from_form(request.form)
        tags, removed_tags = _normalize_tags(
            _split_list(request.form.get("tags", "")),
            body_parts=body_parts,
            primary_muscle=metadata.get("primary_muscle"),
            style=style,
            level=level,
            equipment=metadata.get("equipment"),
        )

        if not name:
            flash("Name is required.", "danger")
            return render_template(
                "admin_workout_form.html",
                levels=WORKOUT_LEVELS,
                parts=BODY_PARTS_MASTER,
                styles=style_options,
                movement_patterns=WORKOUT_MOVEMENT_PATTERNS,
                equipment_types=WORKOUT_EQUIPMENT_TYPES,
                difficulty_tiers=WORKOUT_DIFFICULTY_TIERS,
                data=request.form,
            )

        if meta_errors:
            for msg in meta_errors:
                flash(msg, "danger")
            return render_template(
                "admin_workout_form.html",
                levels=WORKOUT_LEVELS,
                parts=BODY_PARTS_MASTER,
                styles=style_options,
                movement_patterns=WORKOUT_MOVEMENT_PATTERNS,
                equipment_types=WORKOUT_EQUIPMENT_TYPES,
                difficulty_tiers=WORKOUT_DIFFICULTY_TIERS,
                data=request.form,
            )

        if not slug:
            slug = slugify(name)

        if db.workouts.find_one({"slug": slug}):
            flash(f"Slug '{slug}' is already used by another workout.", "danger")
            return render_template(
                "admin_workout_form.html",
                levels=WORKOUT_LEVELS,
                parts=BODY_PARTS_MASTER,
                styles=style_options,
                movement_patterns=WORKOUT_MOVEMENT_PATTERNS,
                equipment_types=WORKOUT_EQUIPMENT_TYPES,
                difficulty_tiers=WORKOUT_DIFFICULTY_TIERS,
                data=request.form,
            )

        if style_warning:
            flash(
                f"Style '{style}' is not in the active controlled vocabulary. It was saved as entered.",
                "warning",
            )
        if level_warning:
            flash(
                f"Level '{raw_level}' is not one of the canonical workout levels. It was saved as entered.",
                "warning",
            )
        if body_part_warnings:
            flash(
                "Non-canonical body parts were saved as entered: "
                + ", ".join(body_part_warnings)
                + ". Prefer the controlled body-part list.",
                "warning",
            )
        if removed_tags:
            flash(
                "Removed tags that duplicate structured metadata: " + ", ".join(removed_tags) + ".",
                "info",
            )
        if (
            body_parts
            and metadata.get("primary_muscle")
            and body_parts[0] != metadata.get("primary_muscle")
        ):
            flash(
                (
                    f"Primary muscle is canonical. Body Parts starts with '{body_parts[0]}' "
                    f"while Primary Muscle is '{metadata.get('primary_muscle')}'."
                ),
                "warning",
            )

        doc = {
            "name": name,
            "slug": slug,
            "level": level,
            "body_part": body_part,
            "body_parts": body_parts,
            "style": style,
            "tags": tags,
            "images": images,
            "muscle_image": muscle_image,
            "info": info,
            "tips": tips,
            "youtube_id": youtube_id,
            "is_favorite": is_favorite,
            "rating": rating,
            "primary_muscle": metadata.get("primary_muscle"),
            "movement_pattern": metadata.get("movement_pattern"),
            "equipment": metadata.get("equipment"),
            "difficulty_tier": metadata.get("difficulty_tier"),
            "created_at": datetime.datetime.utcnow(),
        }

        try:
            db.workouts.insert_one(doc)
            flash("Workout added.", "success")
            return redirect(url_for("admin_index"))
        except Exception as e:
            flash(f"Error: {e}", "danger")

    return render_template(
        "admin_workout_form.html",
        levels=WORKOUT_LEVELS,
        parts=BODY_PARTS_MASTER,
        styles=get_styles(),
        movement_patterns=WORKOUT_MOVEMENT_PATTERNS,
        equipment_types=WORKOUT_EQUIPMENT_TYPES,
        difficulty_tiers=WORKOUT_DIFFICULTY_TIERS,
        data={},
    )


@app.route("/admin/workouts/<id>/edit", methods=["GET", "POST"])
@login_required
def admin_workout_edit(id):
    w = db.workouts.find_one({"_id": ObjectId(id)})
    if not w:
        abort(404)

    if request.method == "POST":
        name = _clean_text(request.form.get("name"))
        raw_level = _clean_text(request.form.get("level"))
        level = _normalize_level_label(raw_level)
        level_warning = bool(raw_level and level not in WORKOUT_LEVELS)
        style_options = get_styles()
        style, style_warning = _normalize_style_label(request.form.get("style"), style_options)
        body_parts, body_part_warnings = _normalize_body_parts(
            _split_list(request.form.get("body_parts", ""))
        )
        prior_body_part = _clean_text(w.get("body_part"))
        body_part = (
            body_parts[0] if body_parts else (_clean_text(request.form.get("body_part")) or "")
        )
        images = _collect_ordered_images_from_form(request)
        muscle_image = _collect_muscle_image_from_form(request)
        info = _clean_text(request.form.get("info")) or None
        tips = _split_list(request.form.get("tips", ""))
        youtube_id = _extract_youtube_id(request.form.get("youtube_id"))
        is_favorite = request.form.get("is_favorite") == "on"
        rating = float(request.form.get("rating") or 0)
        slug = _clean_text(request.form.get("slug") or slugify(name))
        metadata, meta_errors = _workout_metadata_from_form(request.form, fallback_doc=w)
        tags, removed_tags = _normalize_tags(
            _split_list(request.form.get("tags", "")),
            body_parts=body_parts,
            primary_muscle=metadata.get("primary_muscle"),
            style=style,
            level=level,
            equipment=metadata.get("equipment"),
        )

        if not name:
            flash("Name is required.", "danger")
            return render_template(
                "admin_workout_form.html",
                levels=WORKOUT_LEVELS,
                parts=BODY_PARTS_MASTER,
                styles=style_options,
                movement_patterns=WORKOUT_MOVEMENT_PATTERNS,
                equipment_types=WORKOUT_EQUIPMENT_TYPES,
                difficulty_tiers=WORKOUT_DIFFICULTY_TIERS,
                data=request.form,
                edit=True,
                _id=id,
            )

        if meta_errors:
            for msg in meta_errors:
                flash(msg, "danger")
            return render_template(
                "admin_workout_form.html",
                levels=WORKOUT_LEVELS,
                parts=BODY_PARTS_MASTER,
                styles=style_options,
                movement_patterns=WORKOUT_MOVEMENT_PATTERNS,
                equipment_types=WORKOUT_EQUIPMENT_TYPES,
                difficulty_tiers=WORKOUT_DIFFICULTY_TIERS,
                data=request.form,
                edit=True,
                _id=id,
            )

        if not slug:
            slug = slugify(name)

        existing = db.workouts.find_one({"slug": slug, "_id": {"$ne": ObjectId(id)}})
        if existing:
            flash(f"Slug '{slug}' is already used by another workout.", "danger")
            return render_template(
                "admin_workout_form.html",
                levels=WORKOUT_LEVELS,
                parts=BODY_PARTS_MASTER,
                styles=style_options,
                movement_patterns=WORKOUT_MOVEMENT_PATTERNS,
                equipment_types=WORKOUT_EQUIPMENT_TYPES,
                difficulty_tiers=WORKOUT_DIFFICULTY_TIERS,
                data=request.form,
                edit=True,
                _id=id,
            )

        if style_warning:
            flash(
                f"Style '{style}' is not in the active controlled vocabulary. It was saved as entered.",
                "warning",
            )
        if level_warning:
            flash(
                f"Level '{raw_level}' is not one of the canonical workout levels. It was saved as entered.",
                "warning",
            )
        if body_part_warnings:
            flash(
                "Non-canonical body parts were saved as entered: "
                + ", ".join(body_part_warnings)
                + ". Prefer the controlled body-part list.",
                "warning",
            )
        if removed_tags:
            flash(
                "Removed tags that duplicate structured metadata: " + ", ".join(removed_tags) + ".",
                "info",
            )
        if (
            body_parts
            and metadata.get("primary_muscle")
            and body_parts[0] != metadata.get("primary_muscle")
        ):
            flash(
                (
                    f"Primary muscle is canonical. Body Parts starts with '{body_parts[0]}' "
                    f"while Primary Muscle is '{metadata.get('primary_muscle')}'."
                ),
                "warning",
            )
        if body_parts and prior_body_part and prior_body_part != body_parts[0]:
            flash(
                f"Body Part was normalized to match the first Body Parts value: {body_parts[0]}.",
                "info",
            )

        update = {
            "name": name,
            "slug": slug,
            "level": level,
            "body_part": body_part,
            "body_parts": body_parts,
            "style": style,
            "tags": tags,
            "images": images,
            "muscle_image": muscle_image,
            "info": info,
            "tips": tips,
            "youtube_id": youtube_id,
            "is_favorite": is_favorite,
            "rating": rating,
            "primary_muscle": metadata.get("primary_muscle"),
            "movement_pattern": metadata.get("movement_pattern"),
            "equipment": metadata.get("equipment"),
            "difficulty_tier": metadata.get("difficulty_tier"),
            # Lets content_sync.py warn before overwriting an admin edit.
            "updated_at": datetime.datetime.utcnow(),
        }

        try:
            db.workouts.update_one({"_id": ObjectId(id)}, {"$set": update})
            flash("Workout updated.", "success")
            return redirect(url_for("admin_index"))
        except Exception as e:
            flash(f"Error: {e}", "danger")

    data = dict(w)
    _with_metadata_fallbacks(data)
    data["tags"] = ", ".join(data.get("tags", []))
    data["images"] = "\n".join(data.get("images", []))
    data["tips"] = "\n".join(data.get("tips", []))
    if isinstance(data.get("body_parts"), list):
        data["body_parts"] = ", ".join(data["body_parts"])
    else:
        data["body_parts"] = data.get("body_parts") or data.get("body_part", "")

    return render_template(
        "admin_workout_form.html",
        levels=WORKOUT_LEVELS,
        parts=BODY_PARTS_MASTER,
        styles=get_styles(),
        movement_patterns=WORKOUT_MOVEMENT_PATTERNS,
        equipment_types=WORKOUT_EQUIPMENT_TYPES,
        difficulty_tiers=WORKOUT_DIFFICULTY_TIERS,
        data=data,
        edit=True,
        _id=id,
    )


@app.route("/admin/workouts/<id>/delete", methods=["POST"])
@login_required
def admin_workout_delete(id):
    workout = db.workouts.find_one({"_id": ObjectId(id)}, {"slug": 1, "name": 1})
    if not workout:
        abort(404)

    ref_count = _program_item_reference_count_for_workout(workout)
    if ref_count > 0:
        flash(
            (
                f"Cannot delete workout '{workout.get('name') or workout.get('slug') or 'unknown'}'. "
                f"It is still referenced by {ref_count} program item(s)."
            ),
            "danger",
        )
        return redirect(url_for("admin_index"))

    db.workouts.delete_one({"_id": ObjectId(id)})
    flash("Workout deleted.", "success")
    return redirect(url_for("admin_index"))


# -----------------------------------------------------------------------------
# Admin: Styles
# -----------------------------------------------------------------------------
@app.route("/admin/styles", methods=["GET", "POST"])
@login_required
def admin_styles():
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        order = int(request.form.get("order") or 0)

        if not name:
            flash("Style name is required.", "danger")
            return redirect(url_for("admin_styles"))

        slug = slugify(name)
        if db.styles.find_one({"slug": slug}):
            flash(f"Style '{name}' already exists.", "warning")
            return redirect(url_for("admin_styles"))

        db.styles.insert_one({"name": name, "slug": slug, "order": order, "active": True})
        flash("Style added.", "success")
        return redirect(url_for("admin_styles"))

    styles = list(db.styles.find().sort([("order", 1), ("name", 1)]))
    return render_template("admin_style.html", styles=styles)


@app.route("/admin/styles/<id>/toggle", methods=["POST"])
@login_required
def admin_style_toggle(id):
    s = db.styles.find_one({"_id": ObjectId(id)})
    if not s:
        abort(404)
    db.styles.update_one({"_id": s["_id"]}, {"$set": {"active": not s.get("active", True)}})
    state = "activated" if not s.get("active", True) else "deactivated"
    flash(f"Style {state}.", "success")
    return redirect(url_for("admin_styles"))


@app.route("/admin/styles/<id>/delete", methods=["POST"])
@login_required
def admin_style_delete(id):
    db.styles.delete_one({"_id": ObjectId(id)})
    flash("Style deleted.", "success")
    return redirect(url_for("admin_styles"))


# -----------------------------------------------------------------------------
# Admin: Home Plans (legacy)
# -----------------------------------------------------------------------------
@app.route("/admin/home-plans")
@login_required
def admin_home_plans():
    plans = list(db.home_plans.find().sort([("active", -1), ("order", 1), ("created_at", -1)]))
    return render_template("admin_home_plans.html", plans=plans)


@app.route("/admin/home-plans/new", methods=["GET", "POST"])
@login_required
def admin_home_plan_new():
    if request.method == "POST":
        title = (request.form.get("title") or "").strip()
        slug = (request.form.get("slug") or "").strip() or slugify(title)
        category = (request.form.get("category") or "").strip() or None
        duration_label = (request.form.get("duration_label") or "").strip() or None
        summary = (request.form.get("summary") or "").strip() or None
        cover_image = (request.form.get("cover_image") or "").strip() or None
        cta_label = (request.form.get("cta_label") or "").strip() or "View Plan"
        cta_url = (request.form.get("cta_url") or "").strip()
        order = int(request.form.get("order") or 0)
        active = request.form.get("active") == "on"

        if not title:
            flash("Title is required.", "danger")
            return render_template("admin_home_plan_form.html", data=request.form, edit=False)

        if not cta_url:
            flash("Primary button URL is required.", "danger")
            return render_template("admin_home_plan_form.html", data=request.form, edit=False)

        if db.home_plans.find_one({"slug": slug}):
            flash(f"Slug '{slug}' already exists.", "danger")
            return render_template("admin_home_plan_form.html", data=request.form, edit=False)

        doc = {
            "title": title,
            "slug": slug,
            "category": category,
            "duration_label": duration_label,
            "summary": summary,
            "cover_image": cover_image,
            "cta_label": cta_label,
            "cta_url": cta_url,
            "order": order,
            "active": active,
            "created_at": datetime.datetime.utcnow(),
        }

        try:
            db.home_plans.insert_one(doc)
            flash("Home plan created.", "success")
            return redirect(url_for("admin_home_plans"))
        except Exception as e:
            flash(f"Error: {e}", "danger")

    return render_template("admin_home_plan_form.html", data={}, edit=False)


@app.route("/admin/home-plans/<id>/edit", methods=["GET", "POST"])
@login_required
def admin_home_plan_edit(id):
    p = db.home_plans.find_one({"_id": ObjectId(id)})
    if not p:
        abort(404)

    if request.method == "POST":
        title = (request.form.get("title") or "").strip()
        slug = (request.form.get("slug") or "").strip() or slugify(title)
        category = (request.form.get("category") or "").strip() or None
        duration_label = (request.form.get("duration_label") or "").strip() or None
        summary = (request.form.get("summary") or "").strip() or None
        cover_image = (request.form.get("cover_image") or "").strip() or None
        cta_label = (request.form.get("cta_label") or "").strip() or "View Plan"
        cta_url = (request.form.get("cta_url") or "").strip()
        order = int(request.form.get("order") or 0)
        active = request.form.get("active") == "on"

        if not title:
            flash("Title is required.", "danger")
            return render_template(
                "admin_home_plan_form.html", data=request.form, edit=True, _id=id
            )

        if not cta_url:
            flash("Primary button URL is required.", "danger")
            return render_template(
                "admin_home_plan_form.html", data=request.form, edit=True, _id=id
            )

        existing = db.home_plans.find_one({"slug": slug, "_id": {"$ne": ObjectId(id)}})
        if existing:
            flash(f"Slug '{slug}' already exists.", "danger")
            return render_template(
                "admin_home_plan_form.html", data=request.form, edit=True, _id=id
            )

        update = {
            "title": title,
            "slug": slug,
            "category": category,
            "duration_label": duration_label,
            "summary": summary,
            "cover_image": cover_image,
            "cta_label": cta_label,
            "cta_url": cta_url,
            "order": order,
            "active": active,
        }

        try:
            db.home_plans.update_one({"_id": ObjectId(id)}, {"$set": update})
            flash("Home plan updated.", "success")
            return redirect(url_for("admin_home_plans"))
        except Exception as e:
            flash(f"Error: {e}", "danger")

    return render_template("admin_home_plan_form.html", data=dict(p), edit=True, _id=id)


@app.route("/admin/home-plans/<id>/toggle", methods=["POST"])
@login_required
def admin_home_plan_toggle(id):
    p = db.home_plans.find_one({"_id": ObjectId(id)})
    if not p:
        abort(404)
    db.home_plans.update_one({"_id": p["_id"]}, {"$set": {"active": not p.get("active", True)}})
    flash("Home plan updated.", "success")
    return redirect(url_for("admin_home_plans"))


@app.route("/admin/home-plans/<id>/delete", methods=["POST"])
@login_required
def admin_home_plan_delete(id):
    db.home_plans.delete_one({"_id": ObjectId(id)})
    flash("Home plan deleted.", "success")
    return redirect(url_for("admin_home_plans"))


# -----------------------------------------------------------------------------
# Admin: Programs (CRUD)
# -----------------------------------------------------------------------------
@app.route("/admin/programs/link-health")
@login_required
def admin_program_link_health():
    report = _program_link_health_report(include_rows=True)
    return render_or_fallback("admin_program_link_health.html", report=report)


@app.route("/admin/programs/link-health/backfill", methods=["POST"])
@login_required
def admin_program_link_health_backfill():
    items = list(
        db.program_items.find(
            {},
            {"_id": 1, "workout_id": 1, "workout_slug": 1, "workout_name": 1},
        )
    )
    workout_ids = [it.get("workout_id") for it in items if it.get("workout_id")]
    workouts = list(
        db.workouts.find({"_id": {"$in": workout_ids}}, {"_id": 1, "slug": 1, "name": 1})
    )
    by_id = {w["_id"]: w for w in workouts if w.get("_id") is not None}

    slugs_needed = [
        it.get("workout_slug") for it in items if (it.get("workout_slug") or "").strip()
    ]
    by_slug = {}
    if slugs_needed:
        slug_docs = list(
            db.workouts.find({"slug": {"$in": slugs_needed}}, {"_id": 1, "slug": 1, "name": 1})
        )
        by_slug = {w.get("slug"): w for w in slug_docs if (w.get("slug") or "").strip()}

    updated = 0
    repaired = 0
    for it in items:
        patch = {}
        wid = it.get("workout_id")
        wslug = (it.get("workout_slug") or "").strip()
        linked = by_id.get(wid) if wid else None

        if linked:
            if it.get("workout_slug") != linked.get("slug"):
                patch["workout_slug"] = linked.get("slug")
            if it.get("workout_name") != linked.get("name"):
                patch["workout_name"] = linked.get("name")
        elif wslug and wslug in by_slug:
            resolved = by_slug[wslug]
            patch["workout_id"] = resolved.get("_id")
            patch["workout_name"] = resolved.get("name")
            repaired += 1

        if patch:
            db.program_items.update_one({"_id": it["_id"]}, {"$set": patch})
            updated += 1

    flash(
        f"Link backfill complete: {updated} item(s) updated, {repaired} broken link(s) repaired.",
        "success",
    )
    return redirect(url_for("admin_program_link_health"))


@app.route("/admin/programs")
@login_required
def admin_programs():
    programs = list(
        db.programs.find().sort(
            [("active", -1), ("show_on_home", -1), ("order", 1), ("created_at", -1)]
        )
    )
    tracks = list(
        db.programs.find(
            {"kind": "track"},
            {
                "title": 1,
                "slug": 1,
                "hub_slug": 1,
                "track_level": 1,
                "track_env": 1,
                "active": 1,
                "publish_status": 1,
            },
        ).sort([("hub_slug", 1), ("track_level", 1), ("track_env", 1), ("title", 1)])
    )
    tracks_by_hub = {}
    for t in tracks:
        hub_slug = (t.get("hub_slug") or "").strip()
        if not hub_slug:
            continue
        tracks_by_hub.setdefault(hub_slug, []).append(t)

    readiness_by_program = {}
    for p in programs:
        pid = p.get("_id")
        if pid is None:
            continue
        key = str(pid)
        readiness_by_program[key] = _program_readiness_report(p)
        p["_publish_status"] = _program_publish_status(p, fallback="published")
    program_summary = _program_readiness_summary(programs, readiness_by_program)

    return render_template(
        "admin_programs.html",
        programs=programs,
        tracks_by_hub=tracks_by_hub,
        readiness_by_program=readiness_by_program,
        program_summary=program_summary,
        default_levels_csv=", ".join([lvl.capitalize() for lvl in DEFAULT_LEVELS]),
        default_envs_csv=", ".join(DEFAULT_ENVS),
    )


def _display_level_label(level: str) -> str:
    return " ".join(
        [(part or "").strip().capitalize() for part in (level or "").split() if part.strip()]
    )


def _unique_program_slug(base_slug: str, exclude_program_id: Optional[ObjectId] = None) -> str:
    base = slugify(base_slug or "") or "program"
    candidate = base
    idx = 2
    while True:
        query = {"slug": candidate}
        if exclude_program_id:
            query["_id"] = {"$ne": exclude_program_id}
        if not db.programs.find_one(query, {"_id": 1}):
            return candidate
        candidate = f"{base}-{idx}"
        idx += 1


def _clone_weeks_and_items_to_program(
    source_program_id: ObjectId,
    target_program_id: ObjectId,
    include_items: bool = True,
) -> tuple:
    source_weeks = list(
        db.program_weeks.find({"program_id": source_program_id}).sort(
            [("week_number", 1), ("order", 1)]
        )
    )
    if not source_weeks:
        return 0, 0

    week_id_map = {}
    weeks_copied = 0
    for sw in source_weeks:
        wn = _safe_int(sw.get("week_number"), default=0)
        order = _safe_int(sw.get("order"), default=(wn if wn > 0 else 0))
        week_doc = {
            "program_id": target_program_id,
            "week_number": wn if wn > 0 else (weeks_copied + 1),
            "title": (sw.get("title") or "").strip() or None,
            "order": order,
            "created_at": datetime.datetime.utcnow(),
        }
        inserted = db.program_weeks.insert_one(week_doc)
        week_id_map[sw["_id"]] = inserted.inserted_id
        weeks_copied += 1

    if not include_items:
        return weeks_copied, 0

    source_week_ids = list(week_id_map.keys())
    if not source_week_ids:
        return weeks_copied, 0

    source_items = list(
        db.program_items.find({"week_id": {"$in": source_week_ids}}).sort(
            [("week_id", 1), ("order", 1), ("created_at", 1)]
        )
    )

    items_copied = 0
    for it in source_items:
        target_week_id = week_id_map.get(it.get("week_id"))
        if not target_week_id:
            continue
        clone_doc = dict(it)
        clone_doc.pop("_id", None)
        clone_doc["week_id"] = target_week_id
        clone_doc["created_at"] = datetime.datetime.utcnow()
        db.program_items.insert_one(clone_doc)
        items_copied += 1

    return weeks_copied, items_copied


@app.route("/admin/programs/<id>/clone", methods=["POST"])
@login_required
def admin_program_clone(id):
    source = db.programs.find_one({"_id": ObjectId(id)})
    if not source:
        abort(404)

    title = (request.form.get("title") or "").strip() or f"{source.get('title') or 'Program'} Copy"
    raw_slug = (request.form.get("slug") or "").strip()
    slug_base = raw_slug or title or f"{source.get('slug') or 'program'}-copy"
    slug = _unique_program_slug(slug_base)

    copy_weeks = request.form.get("copy_weeks") == "on"
    copy_items = request.form.get("copy_items") == "on"
    active = request.form.get("active") == "on"
    show_on_home = request.form.get("show_on_home") == "on"
    publish_status = _norm_publish_status(request.form.get("publish_status"), fallback="draft")

    clone_doc = dict(source)
    clone_doc.pop("_id", None)
    clone_doc["title"] = title
    clone_doc["slug"] = slug
    clone_doc["active"] = active
    clone_doc["show_on_home"] = show_on_home
    clone_doc["publish_status"] = "draft"
    clone_doc["created_at"] = datetime.datetime.utcnow()

    inserted = db.programs.insert_one(clone_doc)

    weeks_copied = 0
    items_copied = 0
    if copy_weeks:
        weeks_copied, items_copied = _clone_weeks_and_items_to_program(
            source["_id"],
            inserted.inserted_id,
            include_items=copy_items,
        )

    final_status = "draft"
    status_note = ""
    if publish_status in ("ready", "published"):
        inserted_program = db.programs.find_one({"_id": inserted.inserted_id})
        report = _program_readiness_report(inserted_program or clone_doc)
        if report.get("critical_count", 0) == 0:
            final_status = publish_status
        else:
            status_note = (
                f" Status set to Draft due to {report.get('critical_count', 0)} critical issue(s)."
            )
    db.programs.update_one(
        {"_id": inserted.inserted_id},
        {
            "$set": {
                "publish_status": final_status,
                "publish_checked_at": datetime.datetime.utcnow(),
            }
        },
    )

    flash(
        (
            f"Program cloned: {title} (/{slug}). "
            f"Weeks copied: {weeks_copied}. Items copied: {items_copied}. "
            f"Status: {final_status.capitalize()}."
            f"{status_note}"
        ),
        "success",
    )
    return redirect(url_for("admin_program_weeks", program_id=str(inserted.inserted_id)))


@app.route("/admin/programs/<id>/build-tracks", methods=["POST"])
@login_required
def admin_program_build_tracks(id):
    hub = db.programs.find_one({"_id": ObjectId(id)})
    if not hub:
        abort(404)
    if (hub.get("kind") or "hub") != "hub":
        flash("Track builder is available only for Hub programs.", "danger")
        return redirect(url_for("admin_programs"))

    hub_slug = (hub.get("slug") or "").strip()
    if not hub_slug:
        flash("Hub slug is required before generating tracks.", "danger")
        return redirect(url_for("admin_programs"))

    levels_raw = _split_list(request.form.get("levels") or "")
    envs_raw = _split_list(request.form.get("envs") or "")

    levels = []
    seen_levels = set()
    for level in levels_raw or DEFAULT_LEVELS:
        normalized = _norm_choice(level)
        if not normalized or normalized in seen_levels:
            continue
        seen_levels.add(normalized)
        levels.append(normalized)
    if not levels:
        levels = list(DEFAULT_LEVELS)

    envs = []
    seen_envs = set()
    for env in envs_raw or DEFAULT_ENVS:
        normalized = _norm_choice(env)
        if not normalized or normalized not in DEFAULT_ENVS or normalized in seen_envs:
            continue
        seen_envs.add(normalized)
        envs.append(normalized)
    if not envs:
        envs = list(DEFAULT_ENVS)

    template_track_id_raw = (request.form.get("template_track_id") or "").strip()
    copy_weeks = request.form.get("copy_weeks") == "on"
    copy_items = request.form.get("copy_items") == "on"
    activate_tracks = request.form.get("active") == "on"
    publish_status = _norm_publish_status(request.form.get("publish_status"), fallback="draft")

    template_track = None
    if template_track_id_raw:
        try:
            template_track_id = ObjectId(template_track_id_raw)
        except Exception:
            flash("Invalid template track selected.", "danger")
            return redirect(url_for("admin_programs"))
        template_track = db.programs.find_one(
            {"_id": template_track_id, "kind": "track", "hub_slug": hub_slug}
        )
        if not template_track:
            flash("Template track must belong to this hub.", "danger")
            return redirect(url_for("admin_programs"))

    created = 0
    skipped = 0
    weeks_copied_total = 0
    items_copied_total = 0
    status_downgraded = 0

    for level in levels:
        level_label = _display_level_label(level) or level.capitalize()
        for env in envs:
            existing = db.programs.find_one(
                {
                    "kind": "track",
                    "hub_slug": hub_slug,
                    "track_env": env,
                    "track_level": {"$regex": f"^{re.escape(level_label)}$", "$options": "i"},
                },
                {"_id": 1},
            )
            if existing:
                skipped += 1
                continue

            slug = _unique_program_slug(f"{hub_slug}-{level}-{env}")
            title = f"{hub.get('title') or 'Program'} — {level_label} ({env.capitalize()})"
            track_doc = {
                "title": title,
                "slug": slug,
                "kind": "track",
                "hub_slug": hub_slug,
                "track_level": level_label,
                "track_env": env,
                "category": hub.get("category") or "Track",
                "duration_label": hub.get("duration_label"),
                "default_week_split": hub.get("default_week_split"),
                "summary": hub.get("summary"),
                "cover_image": hub.get("cover_image"),
                "order": _safe_int(hub.get("order"), default=0),
                "active": activate_tracks,
                "publish_status": "draft",
                "show_on_home": False,
                "created_at": datetime.datetime.utcnow(),
            }
            ins = db.programs.insert_one(track_doc)
            created += 1

            if template_track and copy_weeks:
                wk_count, it_count = _clone_weeks_and_items_to_program(
                    template_track["_id"],
                    ins.inserted_id,
                    include_items=copy_items,
                )
                weeks_copied_total += wk_count
                items_copied_total += it_count

            final_status = "draft"
            if publish_status in ("ready", "published"):
                inserted_track = db.programs.find_one({"_id": ins.inserted_id})
                report = _program_readiness_report(inserted_track or track_doc)
                if report.get("critical_count", 0) == 0:
                    final_status = publish_status
                else:
                    status_downgraded += 1
            db.programs.update_one(
                {"_id": ins.inserted_id},
                {
                    "$set": {
                        "publish_status": final_status,
                        "publish_checked_at": datetime.datetime.utcnow(),
                    }
                },
            )

    flash(
        (
            f"Track builder complete: {created} created, {skipped} skipped. "
            f"Weeks copied: {weeks_copied_total}, items copied: {items_copied_total}. "
            f"{status_downgraded} track(s) kept as Draft due to readiness issues."
        ),
        "success",
    )
    return redirect(url_for("admin_programs"))


@app.route("/admin/programs/<id>/status", methods=["POST"])
@login_required
def admin_program_set_status(id):
    program = db.programs.find_one({"_id": ObjectId(id)})
    if not program:
        abort(404)

    target_status = _norm_publish_status(request.form.get("status"), fallback="draft")
    report = _program_readiness_report(program)
    if target_status in ("ready", "published") and report.get("critical_count", 0) > 0:
        flash(
            (
                f"Cannot set status to {target_status.capitalize()}. "
                f"Fix {report.get('critical_count', 0)} critical issue(s) first."
            ),
            "danger",
        )
        return redirect(url_for("admin_programs"))

    db.programs.update_one(
        {"_id": program["_id"]},
        {
            "$set": {
                "publish_status": target_status,
                "publish_checked_at": datetime.datetime.utcnow(),
            }
        },
    )
    flash(f"Status updated to {target_status.capitalize()}.", "success")
    return redirect(url_for("admin_programs"))


@app.route("/admin/programs/new", methods=["GET", "POST"])
@login_required
def admin_program_new():
    if request.method == "POST":
        title = _clean_text(request.form.get("title"))
        slug = _clean_text(request.form.get("slug")) or slugify(title)

        category = _clean_text(request.form.get("category")) or None
        duration_label = _clean_text(request.form.get("duration_label")) or None
        default_week_split_raw = _clean_text(request.form.get("default_week_split"))
        default_week_split = (
            _parse_day_split(default_week_split_raw) if default_week_split_raw else None
        )
        summary = _clean_text(request.form.get("summary")) or None
        cover_image = _clean_text(request.form.get("cover_image")) or None

        order = _safe_int(request.form.get("order"), default=0)
        active = request.form.get("active") == "on"
        show_on_home = request.form.get("show_on_home") == "on"
        publish_status = _norm_publish_status(request.form.get("publish_status"), fallback="draft")
        if publish_status in ("ready", "published"):
            publish_status = "draft"
            flash(
                "New programs are created as Draft. Use Programs → status controls when checks are clear.",
                "info",
            )

        kind = (request.form.get("kind") or "").strip().lower() or "hub"
        if kind not in ("hub", "track"):
            kind = "hub"

        hub_slug = _clean_text(request.form.get("hub_slug")) or None
        raw_track_level = _clean_text(request.form.get("track_level"))
        track_level = _normalize_level_label(raw_track_level) or None
        raw_track_env = _clean_text(request.form.get("track_env"))
        track_env = _normalize_track_env(raw_track_env)

        if kind != "track":
            hub_slug = None
            track_level = None
            track_env = None
        elif raw_track_level and track_level not in WORKOUT_LEVELS:
            flash(
                f"Track level '{raw_track_level}' is not canonical. Prefer Beginner, Intermediate, or Advanced.",
                "warning",
            )
        if kind == "track" and raw_track_env and track_env not in DEFAULT_ENVS:
            flash(
                f"Track environment '{raw_track_env}' is not canonical. Prefer home, gym, or hybrid.",
                "warning",
            )

        if not title:
            flash("Title is required.", "danger")
            return render_template("admin_program_form.html", data=request.form, edit=False)

        if db.programs.find_one({"slug": slug}):
            flash(f"Slug '{slug}' already exists.", "danger")
            return render_template("admin_program_form.html", data=request.form, edit=False)

        doc = {
            "title": title,
            "slug": slug,
            "kind": kind,
            "hub_slug": hub_slug,
            "track_level": track_level,
            "track_env": track_env,
            "category": category,
            "duration_label": duration_label,
            "default_week_split": default_week_split,
            "summary": summary,
            "cover_image": cover_image,
            "order": order,
            "active": active,
            "publish_status": publish_status,
            "show_on_home": show_on_home,
            "created_at": datetime.datetime.utcnow(),
        }

        try:
            new_program = db.programs.insert_one(doc)
            flash("Program created. Next: build its weeks.", "success")
            return redirect(url_for("admin_program_weeks", program_id=str(new_program.inserted_id)))
        except Exception as e:
            flash(f"Error: {e}", "danger")

    return render_template("admin_program_form.html", data={}, edit=False)


@app.route("/admin/programs/<id>/edit", methods=["GET", "POST"])
@login_required
def admin_program_edit(id):
    p = db.programs.find_one({"_id": ObjectId(id)})
    if not p:
        abort(404)

    if request.method == "POST":
        title = _clean_text(request.form.get("title"))
        slug = _clean_text(request.form.get("slug")) or slugify(title)

        category = _clean_text(request.form.get("category")) or None
        duration_label = _clean_text(request.form.get("duration_label")) or None
        default_week_split_raw = _clean_text(request.form.get("default_week_split"))
        default_week_split = (
            _parse_day_split(default_week_split_raw) if default_week_split_raw else None
        )
        summary = _clean_text(request.form.get("summary")) or None
        cover_image = _clean_text(request.form.get("cover_image")) or None

        order = _safe_int(request.form.get("order"), default=0)
        active = request.form.get("active") == "on"
        show_on_home = request.form.get("show_on_home") == "on"
        publish_status = _norm_publish_status(
            request.form.get("publish_status"),
            fallback=_program_publish_status(p, fallback="published"),
        )
        if publish_status in ("ready", "published"):
            publish_status = "draft"
            flash(
                "Program saved as Draft. Use Programs → status controls to set Ready/Published after checks.",
                "info",
            )

        kind = (request.form.get("kind") or p.get("kind") or "hub").strip().lower()
        if kind not in ("hub", "track"):
            kind = "hub"

        hub_slug = _clean_text(request.form.get("hub_slug")) or None
        raw_track_level = _clean_text(request.form.get("track_level"))
        track_level = _normalize_level_label(raw_track_level) or None
        raw_track_env = _clean_text(request.form.get("track_env"))
        track_env = _normalize_track_env(raw_track_env)

        if kind != "track":
            hub_slug = None
            track_level = None
            track_env = None
        elif raw_track_level and track_level not in WORKOUT_LEVELS:
            flash(
                f"Track level '{raw_track_level}' is not canonical. Prefer Beginner, Intermediate, or Advanced.",
                "warning",
            )
        if kind == "track" and raw_track_env and track_env not in DEFAULT_ENVS:
            flash(
                f"Track environment '{raw_track_env}' is not canonical. Prefer home, gym, or hybrid.",
                "warning",
            )

        existing_kind = _norm_choice(p.get("kind")) or "hub"
        existing_slug = (p.get("slug") or "").strip()
        if existing_kind == "hub" and existing_slug:
            child_track_count = _child_track_count_for_hub_slug(
                existing_slug, exclude_program_id=p["_id"]
            )
            if child_track_count > 0 and kind != "hub":
                kind = "hub"
                hub_slug = None
                track_level = None
                track_env = None
                flash(
                    (
                        f"Program kind is locked as Hub because {child_track_count} child track(s) "
                        "reference this hub. Other program changes were saved."
                    ),
                    "warning",
                )
            if child_track_count > 0 and slug != existing_slug:
                slug = existing_slug
                flash(
                    (
                        f"Hub slug is locked because {child_track_count} child track(s) "
                        "reference it. Other program changes were saved."
                    ),
                    "warning",
                )

        if not title:
            flash("Title is required.", "danger")
            return render_template("admin_program_form.html", data=request.form, edit=True, _id=id)

        existing = db.programs.find_one({"slug": slug, "_id": {"$ne": ObjectId(id)}})
        if existing:
            flash(f"Slug '{slug}' already exists.", "danger")
            return render_template("admin_program_form.html", data=request.form, edit=True, _id=id)

        update = {
            "title": title,
            "slug": slug,
            "kind": kind,
            "hub_slug": hub_slug,
            "track_level": track_level,
            "track_env": track_env,
            "category": category,
            "duration_label": duration_label,
            "default_week_split": default_week_split,
            "summary": summary,
            "cover_image": cover_image,
            "order": order,
            "active": active,
            "publish_status": publish_status,
            "show_on_home": show_on_home,
        }

        try:
            db.programs.update_one({"_id": ObjectId(id)}, {"$set": update})
            flash("Program updated.", "success")
            return redirect(url_for("admin_programs"))
        except Exception as e:
            flash(f"Error: {e}", "danger")

    return render_template("admin_program_form.html", data=dict(p), edit=True, _id=id)


@app.route("/admin/programs/<id>/toggle-active", methods=["POST"])
@login_required
def admin_program_toggle_active(id):
    p = db.programs.find_one({"_id": ObjectId(id)})
    if not p:
        abort(404)
    db.programs.update_one({"_id": p["_id"]}, {"$set": {"active": not p.get("active", True)}})
    flash("Program updated.", "success")
    return redirect(url_for("admin_programs"))


@app.route("/admin/programs/<id>/toggle-home", methods=["POST"])
@login_required
def admin_program_toggle_home(id):
    p = db.programs.find_one({"_id": ObjectId(id)})
    if not p:
        abort(404)
    db.programs.update_one(
        {"_id": p["_id"]}, {"$set": {"show_on_home": not p.get("show_on_home", False)}}
    )
    flash("Program updated.", "success")
    return redirect(url_for("admin_programs"))


@app.route("/admin/programs/<id>/delete", methods=["POST"])
@login_required
def admin_program_delete(id):
    prog = db.programs.find_one({"_id": ObjectId(id)})
    if not prog:
        abort(404)

    kind = _norm_choice(prog.get("kind")) or "hub"
    slug = (prog.get("slug") or "").strip()
    if kind == "hub" and slug:
        child_track_count = _child_track_count_for_hub_slug(slug, exclude_program_id=prog["_id"])
        if child_track_count > 0:
            flash(
                (
                    f"Cannot delete hub program '{prog.get('title') or slug}'. "
                    f"{child_track_count} child track(s) still reference this hub."
                ),
                "danger",
            )
            return redirect(url_for("admin_programs"))

    weeks = list(db.program_weeks.find({"program_id": prog["_id"]}, {"_id": 1}))
    week_ids = [w["_id"] for w in weeks]

    if week_ids:
        db.program_items.delete_many({"week_id": {"$in": week_ids}})
        db.program_weeks.delete_many({"_id": {"$in": week_ids}})

    db.programs.delete_one({"_id": prog["_id"]})

    flash("Program deleted.", "success")
    return redirect(url_for("admin_programs"))


# -----------------------------------------------------------------------------
# Admin: Program Weeks
# -----------------------------------------------------------------------------
@app.route("/admin/programs/<program_id>/weeks")
@login_required
def admin_program_weeks(program_id):
    program = db.programs.find_one({"_id": ObjectId(program_id)})
    if not program:
        abort(404)

    weeks = list(
        db.program_weeks.find({"program_id": program["_id"]}).sort(
            [("week_number", 1), ("order", 1)]
        )
    )
    return render_or_fallback(
        "admin_program_weeks.html",
        program=program,
        weeks=weeks,
        suggested_weeks=_week_count_from_duration_label(program.get("duration_label")),
        default_day_split=", ".join(DEFAULT_TRACK_DAY_SPLIT),
        split_templates=SPLIT_TEMPLATE_PRESETS,
        quick_start_templates=QUICK_START_TEMPLATES,
        progression_helpers=PROGRESSION_HELPERS,
    )


@app.route("/admin/programs/<program_id>/weeks/scaffold", methods=["POST"])
@login_required
def admin_program_weeks_scaffold(program_id):
    program = db.programs.find_one({"_id": ObjectId(program_id)})
    if not program:
        abort(404)

    split_template_key = _norm_choice(request.form.get("split_template"))
    quick_start_key = _norm_choice(request.form.get("quick_start_template"))
    split_presets = _preset_lookup(SPLIT_TEMPLATE_PRESETS)
    quick_presets = _preset_lookup(QUICK_START_TEMPLATES)
    active_preset = quick_presets.get(quick_start_key) or split_presets.get(split_template_key)

    default_week_count = _week_count_from_duration_label(program.get("duration_label"))
    week_count = _safe_int(
        request.form.get("week_count"),
        default=(active_preset.get("week_count") if active_preset else default_week_count),
        min_value=1,
        max_value=52,
    )
    if quick_start_key and active_preset:
        week_count = _safe_int(
            active_preset.get("week_count"), default=week_count, min_value=1, max_value=52
        )

    if active_preset:
        day_split = list(active_preset.get("day_split") or DEFAULT_TRACK_DAY_SPLIT)
    else:
        day_split = _parse_day_split(request.form.get("day_split"))
    add_sample_items = request.form.get("add_sample_items") == "on"

    # Keep the selected split as program default for future placeholder week pages.
    db.programs.update_one(
        {"_id": program["_id"]},
        {"$set": {"default_week_split": day_split}},
    )

    weeks_created = 0
    items_created = 0
    weeks_skipped_for_items = 0

    for week_number in range(1, week_count + 1):
        week = db.program_weeks.find_one({"program_id": program["_id"], "week_number": week_number})
        if not week:
            db.program_weeks.insert_one(
                {
                    "program_id": program["_id"],
                    "week_number": week_number,
                    "title": f"Week {week_number}",
                    "order": week_number,
                    "created_at": datetime.datetime.utcnow(),
                }
            )
            week = db.program_weeks.find_one(
                {"program_id": program["_id"], "week_number": week_number}
            )
            weeks_created += 1

        if not add_sample_items or not week:
            continue

        existing_count = db.program_items.count_documents({"week_id": week["_id"]})
        if existing_count > 0:
            weeks_skipped_for_items += 1
            continue

        for idx, day in enumerate(day_split):
            sample = _sample_workout_for_day(day)
            item_doc = {
                "week_id": week["_id"],
                "day": day,
                "custom_name": None if sample else f"{day} Starter Movement",
                "workout_id": sample.get("_id") if sample else None,
                "sets": "3",
                "reps": "8-12",
                "rest": "60-90s",
                "notes": "Sample placeholder. Update this item with your exact plan.",
                "order": idx + 1,
                "created_at": datetime.datetime.utcnow(),
            }
            db.program_items.insert_one(item_doc)
            items_created += 1

    flash(
        (f"{active_preset.get('label')}: " if active_preset else "")
        + (
            f"Scaffold complete: {weeks_created} week(s) created, "
            f"{items_created} sample item(s) added. "
            f"{weeks_skipped_for_items} existing week(s) kept unchanged."
        ),
        "success",
    )
    return redirect(url_for("admin_program_weeks", program_id=program_id))


@app.route("/admin/programs/<program_id>/weeks/new", methods=["POST"])
@login_required
def admin_program_week_new(program_id):
    program = db.programs.find_one({"_id": ObjectId(program_id)})
    if not program:
        abort(404)

    week_number = _safe_int(request.form.get("week_number"), default=0)
    title = (request.form.get("title") or "").strip() or None
    order = _safe_int(request.form.get("order"), default=week_number)

    if week_number < 1:
        flash("Week number must be at least 1.", "danger")
        return redirect(url_for("admin_program_weeks", program_id=program_id))

    existing = db.program_weeks.find_one({"program_id": program["_id"], "week_number": week_number})
    if existing:
        flash(f"Week {week_number} already exists.", "danger")
        return redirect(url_for("admin_program_weeks", program_id=program_id))

    db.program_weeks.insert_one(
        {
            "program_id": program["_id"],
            "week_number": week_number,
            "title": title,
            "order": order,
            "created_at": datetime.datetime.utcnow(),
        }
    )

    flash(f"Week {week_number} created.", "success")
    return redirect(url_for("admin_program_weeks", program_id=program_id))


@app.route("/admin/programs/<program_id>/weeks/<week_id>/update", methods=["POST"])
@login_required
def admin_program_week_update(program_id, week_id):
    program = db.programs.find_one({"_id": ObjectId(program_id)})
    if not program:
        abort(404)

    week = db.program_weeks.find_one({"_id": ObjectId(week_id), "program_id": program["_id"]})
    if not week:
        abort(404)

    week_number = _safe_int(
        request.form.get("week_number"),
        default=(week.get("week_number") or 0),
        min_value=1,
        max_value=52,
    )
    title = (request.form.get("title") or "").strip() or None
    order = _safe_int(
        request.form.get("order"),
        default=(week.get("order") if week.get("order") is not None else week_number),
        min_value=0,
        max_value=999,
    )

    conflicting = db.program_weeks.find_one(
        {
            "program_id": program["_id"],
            "week_number": week_number,
            "_id": {"$ne": week["_id"]},
        },
        {"_id": 1},
    )
    if conflicting:
        flash(f"Week {week_number} already exists for this program.", "danger")
        return redirect(url_for("admin_program_weeks", program_id=program_id))

    db.program_weeks.update_one(
        {"_id": week["_id"]},
        {"$set": {"week_number": week_number, "title": title, "order": order}},
    )
    flash(f"Week {week_number} updated.", "success")
    return redirect(url_for("admin_program_weeks", program_id=program_id))


@app.route("/admin/programs/<program_id>/weeks/<week_id>/clone", methods=["POST"])
@login_required
def admin_program_week_clone(program_id, week_id):
    program = db.programs.find_one({"_id": ObjectId(program_id)})
    if not program:
        abort(404)

    source_week = db.program_weeks.find_one(
        {"_id": ObjectId(week_id), "program_id": program["_id"]}
    )
    if not source_week:
        abort(404)

    target_week_number = _safe_int(
        request.form.get("target_week_number"),
        default=0,
        min_value=1,
        max_value=52,
    )
    if target_week_number < 1:
        flash("Target week number must be at least 1.", "danger")
        return redirect(url_for("admin_program_weeks", program_id=program_id))

    source_week_number = _safe_int(source_week.get("week_number"), default=0)
    if target_week_number == source_week_number:
        flash("Choose a different target week number.", "danger")
        return redirect(url_for("admin_program_weeks", program_id=program_id))

    target_title = (request.form.get("target_title") or "").strip() or None
    include_items = request.form.get("include_items") == "on"
    overwrite_items = request.form.get("overwrite_items") == "on"
    progression_key = _norm_choice(request.form.get("progression_helper")) or "none"
    progression_label = next(
        (
            helper.get("label")
            for helper in PROGRESSION_HELPERS
            if helper.get("key") == progression_key
        ),
        "Copy only",
    )

    target_week = db.program_weeks.find_one(
        {"program_id": program["_id"], "week_number": target_week_number}
    )
    target_created = False
    if not target_week:
        db.program_weeks.insert_one(
            {
                "program_id": program["_id"],
                "week_number": target_week_number,
                "title": target_title or f"Week {target_week_number}",
                "order": target_week_number,
                "created_at": datetime.datetime.utcnow(),
            }
        )
        target_week = db.program_weeks.find_one(
            {"program_id": program["_id"], "week_number": target_week_number}
        )
        target_created = True
    elif target_title:
        db.program_weeks.update_one({"_id": target_week["_id"]}, {"$set": {"title": target_title}})

    copied_count = 0
    if include_items and target_week:
        source_items = list(
            db.program_items.find({"week_id": source_week["_id"]}).sort(
                [("order", 1), ("created_at", 1)]
            )
        )
        if source_items:
            target_existing_count = db.program_items.count_documents(
                {"week_id": target_week["_id"]}
            )
            if target_existing_count > 0 and not overwrite_items:
                flash(
                    (
                        f"Target Week {target_week_number} already has {target_existing_count} item(s). "
                        "Enable overwrite to replace them."
                    ),
                    "warning",
                )
                return redirect(url_for("admin_program_weeks", program_id=program_id))
            if overwrite_items and target_existing_count > 0:
                db.program_items.delete_many({"week_id": target_week["_id"]})

            now = datetime.datetime.utcnow()
            for source in source_items:
                clone_doc = dict(source)
                clone_doc.pop("_id", None)
                clone_doc["week_id"] = target_week["_id"]
                clone_doc["created_at"] = now
                clone_doc = _apply_progression_to_clone(clone_doc, progression_key)
                db.program_items.insert_one(clone_doc)
                copied_count += 1

    week_msg = "created" if target_created else "updated"
    if include_items:
        flash(
            (
                f"Week {target_week_number} {week_msg}. "
                f"Copied {copied_count} item(s) from Week {source_week_number}. "
                f"Progression: {progression_label}."
            ),
            "success",
        )
    else:
        flash(f"Week {target_week_number} {week_msg}.", "success")
    return redirect(url_for("admin_program_weeks", program_id=program_id))


@app.route("/admin/programs/<program_id>/weeks/<week_id>/delete", methods=["POST"])
@login_required
def admin_program_week_delete(program_id, week_id):
    program = db.programs.find_one({"_id": ObjectId(program_id)})
    if not program:
        abort(404)

    week = db.program_weeks.find_one({"_id": ObjectId(week_id), "program_id": program["_id"]})
    if not week:
        abort(404)

    db.program_items.delete_many({"week_id": week["_id"]})
    db.program_weeks.delete_one({"_id": week["_id"]})

    flash("Week deleted.", "success")
    return redirect(url_for("admin_program_weeks", program_id=program_id))


# -----------------------------------------------------------------------------
# Admin: Program Week Items
# -----------------------------------------------------------------------------
@app.route("/admin/programs/<program_id>/weeks/<week_id>/items")
@login_required
def admin_program_week_items(program_id, week_id):
    program = db.programs.find_one({"_id": ObjectId(program_id)})
    if not program:
        abort(404)

    week = db.program_weeks.find_one({"_id": ObjectId(week_id), "program_id": program["_id"]})
    if not week:
        abort(404)

    items = list(
        db.program_items.find({"week_id": week["_id"]}).sort([("order", 1), ("created_at", 1)])
    )
    day_labels = _week_day_labels(items)
    weeks_in_program = list(
        db.program_weeks.find({"program_id": program["_id"]}, {"week_number": 1, "title": 1}).sort(
            [("week_number", 1), ("order", 1)]
        )
    )
    other_weeks = [w for w in weeks_in_program if w.get("_id") != week.get("_id")]
    prev_week = None
    current_week_number = _safe_int(week.get("week_number"), default=0)
    if current_week_number > 1:
        prev_week = next(
            (
                w
                for w in weeks_in_program
                if _safe_int(w.get("week_number"), default=0) == current_week_number - 1
            ),
            None,
        )
    workouts = list(
        db.workouts.find(
            {},
            {
                "name": 1,
                "slug": 1,
                "level": 1,
                "style": 1,
                "body_part": 1,
                "body_parts": 1,
                "images": 1,
                "muscle_image": 1,
                "primary_muscle": 1,
                "movement_pattern": 1,
                "equipment": 1,
                "difficulty_tier": 1,
            },
        ).sort([("name", 1)])
    )
    workout_map = {w["_id"]: w for w in workouts}
    picker_workouts, picker_levels, picker_styles, picker_body_parts = (
        _admin_workout_picker_payload(workouts)
    )
    saved_day_templates = _saved_templates("day")
    saved_week_templates = _saved_templates("week")
    preferred_template_ref = _clean_text(request.args.get("template_ref")) or ""
    preferred_week_template_id = _clean_text(request.args.get("week_template_id")) or ""

    return render_or_fallback(
        "admin_program_week_items.html",
        program=program,
        week=week,
        items=items,
        day_labels=day_labels,
        workouts=workouts,
        other_weeks=other_weeks,
        prev_week=prev_week,
        workout_map=workout_map,
        picker_workouts=picker_workouts,
        picker_levels=picker_levels,
        picker_styles=picker_styles,
        picker_body_parts=picker_body_parts,
        day_templates=DAY_TEMPLATE_PRESETS,
        saved_day_templates=saved_day_templates,
        saved_week_templates=saved_week_templates,
        preferred_template_ref=preferred_template_ref,
        preferred_week_template_id=preferred_week_template_id,
    )


@app.route(
    "/admin/programs/<program_id>/weeks/<week_id>/items/<item_id>/duplicate", methods=["POST"]
)
@login_required
def admin_program_week_item_duplicate(program_id, week_id, item_id):
    program = db.programs.find_one({"_id": ObjectId(program_id)})
    if not program:
        abort(404)

    week = db.program_weeks.find_one({"_id": ObjectId(week_id), "program_id": program["_id"]})
    if not week:
        abort(404)

    item = db.program_items.find_one({"_id": ObjectId(item_id), "week_id": week["_id"]})
    if not item:
        abort(404)

    last_item = db.program_items.find_one(
        {"week_id": week["_id"]},
        sort=[("order", -1), ("created_at", -1)],
    )
    next_order = _safe_int((last_item or {}).get("order"), default=0) + 1

    clone_doc = {
        "week_id": week["_id"],
        "day": item.get("day"),
        "custom_name": item.get("custom_name"),
        "workout_id": item.get("workout_id"),
        "workout_slug": item.get("workout_slug"),
        "workout_name": item.get("workout_name"),
        "sets": item.get("sets"),
        "reps": item.get("reps"),
        "rest": item.get("rest"),
        "notes": item.get("notes"),
        "order": next_order,
        "created_at": datetime.datetime.utcnow(),
    }
    db.program_items.insert_one(clone_doc)

    flash("Week item duplicated to the end of this week.", "success")
    return redirect(url_for("admin_program_week_items", program_id=program_id, week_id=week_id))


@app.route("/admin/programs/<program_id>/weeks/<week_id>/items/apply-template", methods=["POST"])
@login_required
def admin_program_week_items_apply_template(program_id, week_id):
    program = db.programs.find_one({"_id": ObjectId(program_id)})
    if not program:
        abort(404)

    week = db.program_weeks.find_one({"_id": ObjectId(week_id), "program_id": program["_id"]})
    if not week:
        abort(404)

    template_kind, template_ident = _parse_template_ref(request.form.get("template_key"))
    template = None
    is_saved_template = False
    if template_kind == "preset":
        template = _preset_lookup(DAY_TEMPLATE_PRESETS).get(_norm_choice(template_ident))
    elif template_kind == "saved":
        template = _find_saved_template("day", template_ident)
        is_saved_template = True
    if not template:
        flash("Choose a valid day template.", "danger")
        return redirect(url_for("admin_program_week_items", program_id=program_id, week_id=week_id))

    target_day = (
        _normalize_week_day_label(request.form.get("target_day"))
        or template.get("default_day")
        or "Push"
    )
    overwrite_target_day = request.form.get("overwrite_target_day") == "on"

    if overwrite_target_day:
        db.program_items.delete_many({"week_id": week["_id"], "day": target_day})

    last_item = db.program_items.find_one(
        {"week_id": week["_id"]},
        sort=[("order", -1), ("created_at", -1)],
    )
    base_order = _safe_int((last_item or {}).get("order"), default=0)

    created = 0
    unresolved = 0
    now = datetime.datetime.utcnow()
    template_label = template.get("label") or template.get("name") or "Template"
    for idx, entry in enumerate(template.get("items") or [], start=1):
        if is_saved_template:
            doc = _apply_saved_template_item(
                entry,
                week_id=week["_id"],
                order=base_order + idx,
                created_at=now,
                target_day=target_day,
            )
        else:
            workout = _resolve_workout_for_template(entry.get("queries") or [])
            fallback_name = _clean_text((entry.get("queries") or ["Template Item"])[0]).title()
            doc = {
                "week_id": week["_id"],
                "day": target_day,
                "custom_name": None,
                "workout_id": None,
                "workout_slug": None,
                "workout_name": None,
                "sets": _clean_text(entry.get("sets")) or None,
                "reps": _clean_text(entry.get("reps")) or None,
                "rest": _clean_text(entry.get("rest")) or None,
                "notes": _clean_text(entry.get("notes"))
                or f"Applied from template: {template_label}",
                "order": base_order + idx,
                "created_at": now,
            }
            if workout:
                doc["workout_id"] = workout.get("_id")
                doc["workout_slug"] = workout.get("slug")
                doc["workout_name"] = workout.get("name")
            else:
                doc["custom_name"] = fallback_name
                unresolved += 1
        if not (doc.get("workout_id") or doc.get("workout_slug") or doc.get("custom_name")):
            unresolved += 1
        db.program_items.insert_one(doc)
        created += 1

    flash(
        (
            f'Applied template "{template_label}" to {target_day}. '
            f"Created {created} item(s). "
            f"{unresolved} item(s) need workout linking."
        ),
        "success",
    )
    return redirect(url_for("admin_program_week_items", program_id=program_id, week_id=week_id))


@app.route(
    "/admin/programs/<program_id>/weeks/<week_id>/items/apply-week-template", methods=["POST"]
)
@login_required
def admin_program_week_items_apply_week_template(program_id, week_id):
    program = db.programs.find_one({"_id": ObjectId(program_id)})
    if not program:
        abort(404)

    week = db.program_weeks.find_one({"_id": ObjectId(week_id), "program_id": program["_id"]})
    if not week:
        abort(404)

    template = _find_saved_template("week", request.form.get("template_id"))
    if not template:
        flash("Choose a valid saved week template.", "danger")
        return redirect(url_for("admin_program_week_items", program_id=program_id, week_id=week_id))

    overwrite_items = request.form.get("overwrite_items") == "on"
    if overwrite_items:
        db.program_items.delete_many({"week_id": week["_id"]})

    last_item = db.program_items.find_one(
        {"week_id": week["_id"]},
        sort=[("order", -1), ("created_at", -1)],
    )
    base_order = _safe_int((last_item or {}).get("order"), default=0)

    created = 0
    unresolved = 0
    now = datetime.datetime.utcnow()
    for idx, entry in enumerate(
        sorted(template.get("items") or [], key=lambda row: _safe_int(row.get("order"), default=0)),
        start=1,
    ):
        doc = _apply_saved_template_item(
            entry,
            week_id=week["_id"],
            order=base_order + idx,
            created_at=now,
        )
        if not (doc.get("workout_id") or doc.get("workout_slug") or doc.get("custom_name")):
            unresolved += 1
        db.program_items.insert_one(doc)
        created += 1

    flash(
        (
            f'Applied week template "{template.get("name")}" to Week {week.get("week_number")}. '
            f"Created {created} item(s). "
            f"{unresolved} item(s) need workout linking."
        ),
        "success",
    )
    return redirect(url_for("admin_program_week_items", program_id=program_id, week_id=week_id))


@app.route("/admin/programs/<program_id>/weeks/<week_id>/items/save-day-template", methods=["POST"])
@login_required
def admin_program_week_items_save_day_template(program_id, week_id):
    program = db.programs.find_one({"_id": ObjectId(program_id)})
    if not program:
        abort(404)

    week = db.program_weeks.find_one({"_id": ObjectId(week_id), "program_id": program["_id"]})
    if not week:
        abort(404)

    template_name = _clean_text(request.form.get("template_name"))
    source_day = _normalize_week_day_label(request.form.get("source_day"))
    if not template_name:
        flash("Template name is required.", "danger")
        return redirect(url_for("admin_program_week_items", program_id=program_id, week_id=week_id))
    if not source_day:
        flash("Choose a source day to save as a template.", "danger")
        return redirect(url_for("admin_program_week_items", program_id=program_id, week_id=week_id))

    source_items = list(
        db.program_items.find({"week_id": week["_id"], "day": source_day}).sort(
            [("order", 1), ("created_at", 1)]
        )
    )
    if not source_items:
        flash(f"{source_day} has no items to save.", "warning")
        return redirect(url_for("admin_program_week_items", program_id=program_id, week_id=week_id))

    action = _upsert_content_template(
        "day",
        template_name,
        {
            "default_day": source_day,
            "item_count": len(source_items),
            "source_program_id": program["_id"],
            "source_program_title": _clean_text(program.get("title")) or None,
            "source_week_id": week["_id"],
            "source_week_number": _safe_int(week.get("week_number"), default=0),
            "source_day": source_day,
            "items": [
                _serialize_week_item_for_template(item, include_day=False) for item in source_items
            ],
        },
    )
    flash(f'Day template "{template_name}" {action}.', "success")
    return redirect(url_for("admin_program_week_items", program_id=program_id, week_id=week_id))


@app.route(
    "/admin/programs/<program_id>/weeks/<week_id>/items/save-week-template", methods=["POST"]
)
@login_required
def admin_program_week_items_save_week_template(program_id, week_id):
    program = db.programs.find_one({"_id": ObjectId(program_id)})
    if not program:
        abort(404)

    week = db.program_weeks.find_one({"_id": ObjectId(week_id), "program_id": program["_id"]})
    if not week:
        abort(404)

    template_name = _clean_text(request.form.get("template_name"))
    if not template_name:
        flash("Template name is required.", "danger")
        return redirect(url_for("admin_program_week_items", program_id=program_id, week_id=week_id))

    source_items = list(
        db.program_items.find({"week_id": week["_id"]}).sort([("order", 1), ("created_at", 1)])
    )
    if not source_items:
        flash("This week has no items to save.", "warning")
        return redirect(url_for("admin_program_week_items", program_id=program_id, week_id=week_id))

    action = _upsert_content_template(
        "week",
        template_name,
        {
            "item_count": len(source_items),
            "source_program_id": program["_id"],
            "source_program_title": _clean_text(program.get("title")) or None,
            "source_week_id": week["_id"],
            "source_week_number": _safe_int(week.get("week_number"), default=0),
            "items": [
                _serialize_week_item_for_template(item, include_day=True) for item in source_items
            ],
        },
    )
    flash(f'Week template "{template_name}" {action}.', "success")
    return redirect(url_for("admin_program_week_items", program_id=program_id, week_id=week_id))


@app.route("/admin/programs/<program_id>/weeks/<week_id>/items/duplicate-day", methods=["POST"])
@login_required
def admin_program_week_items_duplicate_day(program_id, week_id):
    program = db.programs.find_one({"_id": ObjectId(program_id)})
    if not program:
        abort(404)

    week = db.program_weeks.find_one({"_id": ObjectId(week_id), "program_id": program["_id"]})
    if not week:
        abort(404)

    source_day = _normalize_week_day_label(request.form.get("source_day"))
    target_day = _normalize_week_day_label(request.form.get("target_day"))
    overwrite_target_day = request.form.get("overwrite_target_day") == "on"

    if not source_day or not target_day:
        flash("Choose both a source day and a target day.", "danger")
        return redirect(url_for("admin_program_week_items", program_id=program_id, week_id=week_id))

    source_items = list(
        db.program_items.find({"week_id": week["_id"], "day": source_day}).sort(
            [("order", 1), ("created_at", 1)]
        )
    )
    if not source_items:
        flash(f"{source_day} has no items to duplicate.", "warning")
        return redirect(url_for("admin_program_week_items", program_id=program_id, week_id=week_id))

    if overwrite_target_day:
        db.program_items.delete_many({"week_id": week["_id"], "day": target_day})

    last_item = db.program_items.find_one(
        {"week_id": week["_id"]},
        sort=[("order", -1), ("created_at", -1)],
    )
    base_order = _safe_int((last_item or {}).get("order"), default=0)

    copied = 0
    now = datetime.datetime.utcnow()
    for idx, source in enumerate(source_items, start=1):
        clone_doc = dict(source)
        clone_doc.pop("_id", None)
        clone_doc["week_id"] = week["_id"]
        clone_doc["day"] = target_day
        clone_doc["created_at"] = now
        clone_doc["order"] = base_order + idx
        db.program_items.insert_one(clone_doc)
        copied += 1

    flash(
        f"Duplicated {copied} item(s) from {source_day} to {target_day}.",
        "success",
    )
    return redirect(url_for("admin_program_week_items", program_id=program_id, week_id=week_id))


@app.route("/admin/programs/<program_id>/weeks/<week_id>/items/new", methods=["POST"])
@login_required
def admin_program_week_item_new(program_id, week_id):
    program = db.programs.find_one({"_id": ObjectId(program_id)})
    if not program:
        abort(404)

    week = db.program_weeks.find_one({"_id": ObjectId(week_id), "program_id": program["_id"]})
    if not week:
        abort(404)

    day = _normalize_week_day_label(request.form.get("day"))
    custom_name = (request.form.get("custom_name") or "").strip() or None
    workout_id_raw = (request.form.get("workout_id") or "").strip()
    sets = (request.form.get("sets") or "").strip() or None
    reps = (request.form.get("reps") or "").strip() or None
    rest = (request.form.get("rest") or "").strip() or None
    notes = (request.form.get("notes") or "").strip() or None
    order = _safe_int(request.form.get("order"), default=0)

    if not day:
        flash("Day is required (ex: Push, Pull, Legs, Upper, Lower, Core).", "danger")
        return redirect(url_for("admin_program_week_items", program_id=program_id, week_id=week_id))

    workout_id = None
    workout_slug = None
    workout_name = None
    if workout_id_raw:
        try:
            workout_id = ObjectId(workout_id_raw)
        except Exception:
            flash("Invalid workout selection.", "danger")
            return redirect(
                url_for("admin_program_week_items", program_id=program_id, week_id=week_id)
            )
        workout_doc = db.workouts.find_one({"_id": workout_id}, {"slug": 1, "name": 1})
        if not workout_doc:
            flash("Selected workout no longer exists. Pick another workout.", "danger")
            return redirect(
                url_for("admin_program_week_items", program_id=program_id, week_id=week_id)
            )
        workout_slug = workout_doc.get("slug")
        workout_name = workout_doc.get("name")

    db.program_items.insert_one(
        {
            "week_id": week["_id"],
            "day": day,
            "custom_name": custom_name,
            "workout_id": workout_id,
            "workout_slug": workout_slug,
            "workout_name": workout_name,
            "sets": sets,
            "reps": reps,
            "rest": rest,
            "notes": notes,
            "order": order,
            "created_at": datetime.datetime.utcnow(),
        }
    )
    flash("Week item added.", "success")
    return redirect(url_for("admin_program_week_items", program_id=program_id, week_id=week_id))


@app.route("/admin/programs/<program_id>/weeks/<week_id>/items/<item_id>/edit", methods=["POST"])
@login_required
def admin_program_week_item_edit(program_id, week_id, item_id):
    program = db.programs.find_one({"_id": ObjectId(program_id)})
    if not program:
        abort(404)

    week = db.program_weeks.find_one({"_id": ObjectId(week_id), "program_id": program["_id"]})
    if not week:
        abort(404)

    item = db.program_items.find_one({"_id": ObjectId(item_id), "week_id": week["_id"]})
    if not item:
        abort(404)

    day = _normalize_week_day_label(request.form.get("day"))
    custom_name = (request.form.get("custom_name") or "").strip() or None
    workout_id_raw = (request.form.get("workout_id") or "").strip()
    sets = (request.form.get("sets") or "").strip() or None
    reps = (request.form.get("reps") or "").strip() or None
    rest = (request.form.get("rest") or "").strip() or None
    notes = (request.form.get("notes") or "").strip() or None
    order = _safe_int(request.form.get("order"), default=(item.get("order") or 0))

    if not day:
        flash("Day is required.", "danger")
        return redirect(url_for("admin_program_week_items", program_id=program_id, week_id=week_id))

    workout_id = None
    workout_slug = None
    workout_name = None
    if workout_id_raw:
        try:
            workout_id = ObjectId(workout_id_raw)
        except Exception:
            flash("Invalid workout selection.", "danger")
            return redirect(
                url_for("admin_program_week_items", program_id=program_id, week_id=week_id)
            )
        workout_doc = db.workouts.find_one({"_id": workout_id}, {"slug": 1, "name": 1})
        if not workout_doc:
            flash("Selected workout no longer exists. Pick another workout.", "danger")
            return redirect(
                url_for("admin_program_week_items", program_id=program_id, week_id=week_id)
            )
        workout_slug = workout_doc.get("slug")
        workout_name = workout_doc.get("name")

    db.program_items.update_one(
        {"_id": item["_id"]},
        {
            "$set": {
                "day": day,
                "custom_name": custom_name,
                "workout_id": workout_id,
                "workout_slug": workout_slug,
                "workout_name": workout_name,
                "sets": sets,
                "reps": reps,
                "rest": rest,
                "notes": notes,
                "order": order,
            }
        },
    )
    flash("Week item updated.", "success")
    return redirect(url_for("admin_program_week_items", program_id=program_id, week_id=week_id))


@app.route("/admin/programs/<program_id>/weeks/<week_id>/items/<item_id>/delete", methods=["POST"])
@login_required
def admin_program_week_item_delete(program_id, week_id, item_id):
    program = db.programs.find_one({"_id": ObjectId(program_id)})
    if not program:
        abort(404)

    week = db.program_weeks.find_one({"_id": ObjectId(week_id), "program_id": program["_id"]})
    if not week:
        abort(404)

    db.program_items.delete_one({"_id": ObjectId(item_id), "week_id": week["_id"]})
    flash("Week item deleted.", "success")
    return redirect(url_for("admin_program_week_items", program_id=program_id, week_id=week_id))


@app.route("/admin/programs/<program_id>/weeks/<week_id>/items/copy", methods=["POST"])
@login_required
def admin_program_week_items_copy(program_id, week_id):
    program = db.programs.find_one({"_id": ObjectId(program_id)})
    if not program:
        abort(404)

    week = db.program_weeks.find_one({"_id": ObjectId(week_id), "program_id": program["_id"]})
    if not week:
        abort(404)

    source_week_id_raw = (request.form.get("source_week_id") or "").strip()
    overwrite_items = request.form.get("overwrite_items") == "on"
    if not source_week_id_raw:
        flash("Choose a source week to copy from.", "danger")
        return redirect(url_for("admin_program_week_items", program_id=program_id, week_id=week_id))

    try:
        source_week_id = ObjectId(source_week_id_raw)
    except Exception:
        flash("Invalid source week.", "danger")
        return redirect(url_for("admin_program_week_items", program_id=program_id, week_id=week_id))

    source_week = db.program_weeks.find_one({"_id": source_week_id, "program_id": program["_id"]})
    if not source_week:
        flash("Source week not found.", "danger")
        return redirect(url_for("admin_program_week_items", program_id=program_id, week_id=week_id))

    if source_week["_id"] == week["_id"]:
        flash("Choose a different source week.", "danger")
        return redirect(url_for("admin_program_week_items", program_id=program_id, week_id=week_id))

    source_items = list(
        db.program_items.find({"week_id": source_week["_id"]}).sort(
            [("order", 1), ("created_at", 1)]
        )
    )
    if not source_items:
        flash("Source week has no items to copy.", "warning")
        return redirect(url_for("admin_program_week_items", program_id=program_id, week_id=week_id))

    existing_count = db.program_items.count_documents({"week_id": week["_id"]})
    if existing_count > 0 and overwrite_items:
        db.program_items.delete_many({"week_id": week["_id"]})
        base_order = 0
    elif existing_count > 0:
        last_item = db.program_items.find_one(
            {"week_id": week["_id"]},
            sort=[("order", -1), ("created_at", -1)],
        )
        base_order = _safe_int(last_item.get("order") if last_item else 0, default=0)
    else:
        base_order = 0

    copied = 0
    now = datetime.datetime.utcnow()
    for idx, source in enumerate(source_items, start=1):
        clone_doc = dict(source)
        clone_doc.pop("_id", None)
        clone_doc["week_id"] = week["_id"]
        clone_doc["created_at"] = now
        if existing_count > 0 and not overwrite_items:
            clone_doc["order"] = base_order + idx
        db.program_items.insert_one(clone_doc)
        copied += 1

    flash(
        (
            f"Copied {copied} item(s) from Week {source_week.get('week_number')} "
            f"to Week {week.get('week_number')}."
        ),
        "success",
    )
    return redirect(url_for("admin_program_week_items", program_id=program_id, week_id=week_id))


@app.route("/admin/programs/<program_id>/weeks/<week_id>/items/reindex", methods=["POST"])
@login_required
def admin_program_week_items_reindex(program_id, week_id):
    program = db.programs.find_one({"_id": ObjectId(program_id)})
    if not program:
        abort(404)

    week = db.program_weeks.find_one({"_id": ObjectId(week_id), "program_id": program["_id"]})
    if not week:
        abort(404)

    items = list(
        db.program_items.find({"week_id": week["_id"]}, {"_id": 1}).sort(
            [("order", 1), ("created_at", 1)]
        )
    )
    for idx, item in enumerate(items, start=1):
        db.program_items.update_one({"_id": item["_id"]}, {"$set": {"order": idx}})

    flash(f"Reindexed {len(items)} item(s) in Week {week.get('week_number')}.", "success")
    return redirect(url_for("admin_program_week_items", program_id=program_id, week_id=week_id))


# -----------------------------------------------------------------------------
# Errors & health
# -----------------------------------------------------------------------------
@app.errorhandler(403)
def forbidden(e):
    app.logger.warning("403: %s %s", request.method, request.path)
    return render_template("403.html"), 403


def _api_error(status: int, code: str, message: str):
    return jsonify({"error": {"code": code, "message": message}}), status


@app.errorhandler(404)
def not_found(e):
    app.logger.warning("404: %s %s", request.method, request.path)
    if request.path.startswith("/api/"):
        return _api_error(404, "not_found", "Not found.")
    if request.path.startswith("/static/uploads/"):  # where uploads were on the disk
        return redirect(uploads.URL + request.path[len("/static/uploads/") :])
    # Flask-Compress leaves error pages alone, and this is the one robots get the most.
    resp = make_response(render_template("404.html"), 404)
    if "gzip" in request.headers.get("Accept-Encoding", ""):
        resp.set_data(gzip.compress(resp.get_data(), 6))
        resp.headers["Content-Encoding"] = "gzip"
    resp.vary.add("Accept-Encoding")
    return resp


# Error alerts: an email to ALERT_EMAIL (Render env) when a page fails with a 500.
# One per error type + route every 15 minutes, at most 20 a day, sent in the
# background. The email carries the route pattern (never the URL: reset links hold
# tokens), the exception type and where it was raised, never the message (database
# errors can include host names).
ALERT_EMAIL = (os.getenv("ALERT_EMAIL") or "").strip()
ALERT_WINDOW = datetime.timedelta(minutes=15)
ALERT_DAILY_CAP = 20
_alert_memory: Dict[str, object] = {"day": None, "count": 0, "last": {}}


def _alert_allowed(signature: str, now: datetime.datetime) -> bool:
    """Shared across workers through Mongo; falls back to this worker's memory when
    the database is the thing that's down."""
    try:
        day = now.strftime("%Y-%m-%d")
        sent_today = db.error_alerts.count_documents({"day": day})
        if sent_today >= ALERT_DAILY_CAP:
            return False
        claimed = db.error_alerts.update_one(
            {"signature": signature, "at": {"$gte": now - ALERT_WINDOW}},
            {"$setOnInsert": {"signature": signature, "at": now, "day": day}},
            upsert=True,
        )
        return claimed.upserted_id is not None
    except PyMongoError:
        if _alert_memory["day"] != now.date():
            _alert_memory.update(day=now.date(), count=0, last={})
        last = _alert_memory["last"].get(signature)  # type: ignore[union-attr]
        if int(_alert_memory["count"]) >= ALERT_DAILY_CAP or (last and now - last < ALERT_WINDOW):
            return False
        _alert_memory["last"][signature] = now  # type: ignore[index]
        _alert_memory["count"] = int(_alert_memory["count"]) + 1
        return True


def _send_error_alert(exc: BaseException, signature: str = "") -> None:
    if not ALERT_EMAIL or not mailer.configured():
        return
    rule = request.url_rule.rule if request.url_rule else "(no route)"
    where = "unknown"
    tb = exc.__traceback__
    while tb is not None and tb.tb_next is not None:
        tb = tb.tb_next
    if tb is not None:
        code = tb.tb_frame.f_code
        where = f"{os.path.basename(code.co_filename)}:{tb.tb_lineno} in {code.co_name}"
    now = datetime.datetime.utcnow()
    signature = signature or f"{type(exc).__name__} {request.method} {rule}"
    if not _alert_allowed(signature, now):
        return
    commit = (os.getenv("RENDER_GIT_COMMIT") or "local")[:7]
    text = (
        f"A page on {APP_NAME} failed.\n\n"
        f"When: {now:%Y-%m-%d %H:%M:%S} UTC\n"
        f"Page: {request.method} {rule}\n"
        f"Error: {type(exc).__name__} at {where}\n"
        f"Build: {commit}\n\n"
        "The full traceback is in the Render logs for that time. "
        "Further alerts for this error are paused for 15 minutes."
    )
    subject = f"[{APP_NAME}] Error: {type(exc).__name__} on {rule}"

    def deliver():
        try:
            mailer.send(ALERT_EMAIL, subject, text)
        except Exception as send_error:  # an alert must never cause another failure
            app.logger.warning("Error alert not sent: %s", type(send_error).__name__)

    _soon(deliver)


def _soon(deliver: Callable[[], None]) -> None:
    """Send it in the background: nobody waits for an email to us."""
    if app.config.get("ALERTS_INLINE"):
        deliver()
    else:
        threading.Thread(target=deliver, name="error-alert", daemon=True).start()


def _email_admin(subject: str, text: str) -> bool:
    """For room.py: to the same address as the error alerts. False when there's none."""
    if not ALERT_EMAIL or not mailer.configured():
        return False
    mailer.send(ALERT_EMAIL, f"[{APP_NAME}] {subject}", text)
    return True


room.register(app, db, _email_admin)


def _program_titles() -> Dict[str, str]:
    hubs = db.programs.find(
        _public_program_query({"kind": {"$ne": "track"}}), {"slug": 1, "title": 1}
    )
    return {h["slug"]: h.get("title") or h["slug"] for h in hubs if h.get("slug")}


people.register(app, db, lambda: ADMIN_EMAILS, _program_titles)


def _email_admin_soon(subject: str, text: str) -> bool:
    """In the background. False when there's nowhere to send it."""
    if not ALERT_EMAIL or not mailer.configured():
        return False

    def deliver():
        try:
            _email_admin(subject, text)
        except Exception as send_error:
            app.logger.warning("Email to the admin not sent: %s", type(send_error).__name__)

    _soon(deliver)
    return True


@app.errorhandler(500)
def server_error(e):
    app.logger.exception("500 on %s %s", request.method, request.path)
    try:
        _send_error_alert(getattr(e, "original_exception", None) or e)
    except Exception:  # never let alerting break the error page
        app.logger.warning("Error alert failed")
    if request.path.startswith("/api/"):
        return _api_error(500, "server_error", "Something went wrong on our side. Try again.")
    return render_template("500.html"), 500


@app.errorhandler(ConnectionFailure)
def database_away(e):
    """The database doesn't answer. 503 and "try again soon": search engines keep the page,
    and the phone app keeps what was typed and sends it later. One email, not one per page."""
    app.logger.warning("No database on %s %s: %s", request.method, request.path, type(e).__name__)
    try:
        _send_error_alert(e, signature="database away")
    except Exception:  # never let alerting break the error page
        app.logger.warning("Error alert failed")
    if request.path.startswith("/api/"):
        reply = make_response(
            _api_error(503, "away", "We can't reach our data right now. Try again in a minute.")
        )
    else:
        reply = make_response(render_template("500.html", away=True), 503)
    reply.headers["Retry-After"] = "30"
    return reply


@app.route("/healthz")
def healthz():
    """Render asks every few seconds. 503 = "don't send visitors here": an update that can't
    reach the database never goes live. Once it has been up, an outage of the database is said
    with a 200: after 15 seconds of 503s Render would take the site away and after 60 restart
    it, which cures nothing and shows visitors Render's error page instead of ours."""
    try:
        client.admin.command("ping")
        startup.catch_up()
        return {"status": "ok", "mongo": "up"}, 200
    except PyMongoError as e:
        app.logger.warning("Healthz DB ping failed: %s", e)
        return {"status": "degraded", "mongo": "down"}, 200 if startup.database_up else 503


# -----------------------------------------------------------------------------
# Search engines: robots.txt and sitemap.xml
# -----------------------------------------------------------------------------
def _share_card(kind: str, slug: str, doc: Optional[dict]) -> Optional[dict]:
    """What the picture of a shared link shows (share_cards.py), the same for everyone who
    gets it. None for a draft, someone's own program, or what isn't there."""
    library = {d.get("slug"): d for d in _public_library() if d.get("publish_status") != "draft"}
    if kind == "session":
        key, level, env = (slug.split("~") + [""] * 3)[:3]
        preset = tx.SESSION_PRESETS.get(key)
        if not preset or level not in sb.LEVELS or env not in tx.ENVIRONMENTS:
            return None
        plan = session_content.build(
            preset, level, env, _public_library(), _library_for_env(env), with_options=False
        )
        lead = next((i["slug"] for i in plan["main"] if _drawn(library.get(i["slug"]))), "")
        pills = [_count(len(plan["main"])), _minutes(plan["minutes"])]
        if not session_content.same_everywhere(key):
            pills.append(tx.ENVIRONMENTS[env]["label"])
        card = {"title": preset["label"], "color": preset["split_color"], "picture": lead}
        return {**card, "pills": pills}
    if kind == "day":
        day = doc or _look_up_day(slug)
        if not day:
            return None
        card = {k: day[k] for k in ("title", "color", "picture")}
        return {**card, "pills": [day["program"], _count(day["count"]), _minutes(day["minutes"])]}
    if kind == "exercise" and slug in library:
        found = library[slug]
        accent, kit = _accent_for(found), found.get("equipment_label") or found.get("equipment")
        card = {"title": found.get("name"), "color": accent["color"], "picture": slug}
        return {**card, "pills": [accent["label"], kit or "Bodyweight"]}
    if kind == "workout":
        found = coach_workouts.find(slug)
        if not found:
            return None
        w, slugs = coach_workouts.card(found), [i.get("slug") for i in found["items"]]
        lead = next((s for s in slugs if _drawn(library.get(s))), "")
        pills = [w["day"], f"{w['minutes']} min" if w["minutes"] else "", w["place"]]
        return {"title": w["title"], "color": w["color"], "picture": lead, "pills": pills}
    if kind == "program" and not own_programs.is_own(slug):
        hub = doc or _find_hub(slug)
        if not hub or hub.get("publish_status") == "draft":
            return None
        poster = program_content.posters().get(slug) or {}
        weeks = poster.get("week") or {}
        days = [{"label": x} for x in weeks.get("intermediate") or next(iter(weeks.values()), [])]
        _style_days(days)
        return {
            "title": hub.get("title") or "Program",
            "color": hub.get("accent") or "",
            "picture": poster.get("picture") or "",
            "week": [{"name": d["name"], "color": d["color"]} for d in days],
            "pills": [hub.get("duration_label") or "", hub.get("goal") or ""],
        }
    if kind == "recipe":
        r = nutrition.BY_SLUG.get(slug)
        if not r:
            return None
        pills = [r["meal_label"], f"{r['minutes']} min", f"{r['macros']['protein']} g protein"]
        return {"title": r["name"], "color": r["color"], "macros": r["macros"], "pills": pills}
    return None


def _drawn(doc: Optional[dict]) -> bool:
    return bool(doc and _still_picture(doc))


def _share_find(kind: str, slug: str, doc: Optional[dict] = None) -> Optional[dict]:
    """`doc`: the program, or the day of one (_day_brief), when the page has it already."""
    try:
        card = _share_card(kind, slug, doc)
    except PyMongoError as e:
        app.logger.warning("No picture for %s %s: %s", kind, slug, e)
        return None
    return {**card, "color": wash_tints(card["color"])[0]} if card else None


share_cards.register(app, _share_find)
app_links.register(app)


@app.route("/robots.txt")
def robots_txt():
    resp = make_response(robots.text(_public_url("sitemap_xml")))
    resp.mimetype = "text/plain"
    resp.headers["Cache-Control"] = "public, max-age=3600"
    return resp


def _sitemap_urls() -> List[str]:
    """Public pages only, built without the viewer's admin rights (no drafts)."""
    urls = [
        _public_url(endpoint)
        for endpoint in ("home", "workouts", "workouts_all", "programs_index", "recipes")
    ]
    if coach_workouts.docs():
        urls.append(_public_url("coach_list"))
        urls += [_public_url("coach_workout", slug=d["slug"]) for d in coach_workouts.docs()]
    urls += [
        _public_url(e)
        for e in (
            "about_page",
            "sources_page",
            "privacy_page",
            "terms_page",
            "delete_account_help",
        )
    ]
    urls += [_public_url("recipe_detail", slug=r["slug"]) for r in nutrition.RECIPES]
    hubs = db.programs.find(
        {
            "kind": "hub",
            "active": {"$ne": False},
            "$or": [{"publish_status": {"$exists": False}}, {"publish_status": "published"}],
        },
        {"slug": 1},
    ).sort([("order", 1)])
    urls += [_public_url("program_detail", slug=h["slug"]) for h in hubs if h.get("slug")]
    exercises = db.workouts.find({"publish_status": {"$ne": "draft"}}, {"slug": 1}).sort(
        [("slug", 1)]
    )
    urls += [_public_url("workout_detail", slug=w["slug"]) for w in exercises if w.get("slug")]
    return urls


@app.route("/sitemap.xml")
def sitemap_xml():
    try:
        urls = _sitemap_urls()
    except PyMongoError as e:
        app.logger.warning("Sitemap unavailable: %s", e)
        abort(503)
    body = ['<?xml version="1.0" encoding="UTF-8"?>']
    body.append('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">')
    body += [f"  <url><loc>{xml_escape(u)}</loc></url>" for u in urls]
    body.append("</urlset>")
    resp = make_response("\n".join(body) + "\n")
    resp.mimetype = "application/xml"
    resp.headers["Cache-Control"] = "public, max-age=3600"
    return resp


# -----------------------------------------------------------------------------
# Main (dev only)
# -----------------------------------------------------------------------------
if __name__ == "__main__":
    # Debug defaults on for local `python app.py`, and can never be on when hosted.
    _debug = (not IS_HOSTED) and os.getenv("FLASK_DEBUG", "1") == "1"
    app.run(host="0.0.0.0", debug=_debug)
