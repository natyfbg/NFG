# CLAUDE.md — working guide for the Qiltsim fitness app (repo: NFG)

This repo is public. Never put secrets, connection strings, IP allowlists or
account details in this file, in code, in logs or in commits.

## What this is

Qiltsim (qiltsim.com; called NFG until 2026-11-16) is a mobile-first fitness app:
exercise library, structured programs, progress tracking. It is **not** Nate's separate Next.js coaching website — do not
migrate this app to Next.js/React or that project's architecture.

- Python 3.11 · Flask 3 · Jinja2 server-rendered templates · Bootstrap 5 (self-hosted)
  · vanilla JS · PyMongo (raw dicts, no ODM) · Gunicorn · Docker
- Production: Render (`nfg-app` web service + manual `nfg-seed` job) → MongoDB Atlas.
  Pictures uploaded in Admin live in the database (`uploads.py`). Domain qiltsim.com (DNS on Cloudflare, proxied:
  replies say `server: cloudflare`, POP near the visitor, then Render). Email goes out
  through Resend's HTTP API (`mailer.py`).
- Local: Docker Compose with a local `mongo:7` container. Never point local dev at Atlas.
- Nearly all backend code is in `backend/app.py` (monolith, ~6.6k lines). Do not split
  it up without an agreed plan; tests come first.

## Roles

- Nate owns exercise selection, form/technique instructions and nutrition content,
  and owns git (reviews, commits, pushes, promotes).
- Claude is the engineer: makes most technical decisions, explains what and why,
  and flags anything that needs Nate's input.

## Rules

1. Check `git status` / current branch before changing anything; trust the repo
   over any handoff document.
2. Do not commit, push, or touch backup/archive branches or tags unless asked.
3. Never log or print `MONGO_URI`, `SECRET_KEY`, admin passwords/hashes or tokens.
4. Never run anything against production data (seed, content sync, migrations)
   without Nate's explicit go-ahead for that specific run. Before such a run, ask Nate
   for a fresh backup (Alt + B on his PC runs his daily backup task now) and wait until
   he confirms it succeeded.
5. Preserve ObjectIds, slugs and URLs. URL changes need redirects.
6. Keep guest progress, favorites, member progress, guest→member migration and the
   admin CMS working.
7. Small, reviewable changes. Run lint and tests before handing work back.
8. If Nate has to look at something before a push, say so first and leave the promote prompt
   out until he says yes (a question that stood next to one was missed, 2026-12-23).
   Otherwise say "nothing needs your check first".

## Commands (from `backend/`)

```bash
docker compose up -d --build          # app on http://localhost:5050
docker compose logs -f app
docker compose down
# Code + templates are bind-mounted and reload on their own (DEV_RELOAD=1 in compose).
# Rebuild only when requirements.txt or the Dockerfile change.

pip install -r requirements-dev.txt   # once, in a venv
python -m pytest -q                   # tests run against in-memory Mongo (mongomock)
flake8 . && black --check . && isort --check-only .
```

Exercise content (see `backend/content/README.md`):

```bash
python content_sync.py check                 # validate content/exercises/*.yaml
python content_sync.py placeholders          # SVG placeholder for new exercises
python content_sync.py check-videos          # look up every YouTube demo (internet)
docker compose exec app python content_sync.py sync           # dry run (local DB)
docker compose exec app python content_sync.py sync --apply   # write (local DB)
```

`sync --apply` refuses non-local databases unless `--allow-remote` is passed —
production syncs need Nate's go-ahead every time. In production the normal way is
**Admin → Content sync** (`/admin/content-sync`, `content_admin.py`): Nate sees the dry
run and presses Apply himself; it runs inside the app (no connection string leaves
Render), in a background thread, one run at a time, recorded in `content_sync_runs`.
Program tracks carry a `content_hash`, so unchanged tracks are skipped; a track is only
"unchanged" when its weeks are all there.

CI (`.github/workflows/ci.yml`) runs lint, tests and a Docker build on pushes to
main/dev/windows-dev and PRs into main/dev.

## Git flow

`windows-dev` (active work) → `dev` (integration) → PR → `main` (Render auto-deploys).

`main` has a GitHub rule forbidding merge commits, so promotions are **squash merges**.
After every squash, re-link dev so the next PR doesn't show phantom conflicts:

```bash
git fetch origin
git diff --quiet origin/main origin/dev && echo IDENTICAL   # must be identical first
git checkout dev && git merge --ff-only origin/dev
git merge -s ours origin/main -m "Record squash promotion #N as merged into dev history"
git push origin dev
git checkout windows-dev && git merge --ff-only dev && git push origin windows-dev
```

Before each promotion, tag main: `backup/main-pre-<what>-<date>`.
Commits authored by Claude keep Nate as author and use `Claude <noreply@anthropic.com>`
as committer, so GitHub shows them as Verified.

## Things that bite

- **Import-time side effects:** importing `app.py` pings Mongo, creates indexes and
  inserts default styles + the 8-week hub/tracks if missing — in every Gunicorn
  worker, on every deploy. Deleting the 8-week programs in admin is undone on deploy.
- **Local reload:** `DEV_RELOAD=1` (compose only) runs gunicorn with `--reload` and
  `TEMPLATES_AUTO_RELOAD`. Without it, pulled code shows the *old* templates with the
  *new* CSS (CSS is read live, templates are cached at start) and pages look broken.
- **Hosted config fails fast:** on Render the app refuses to start without a real
  `SECRET_KEY` and `ADMIN_PASSWORD_HASH`. Plaintext `ADMIN_PASSWORD` is local-only.
- **Swipe navigation** (`base.html`) hijacks horizontal drags on home/workouts/
  programs/recipes. Any horizontal scroller must carry `data-no-page-swipe`
  (or `.swipe-block`) — use the `ui.rail()` macro, which already does.
  Smoothness: the page follows the finger, neighbouring tabs are prefetched
  (`<script type="speculationrules">`), and cross-document View Transitions slide the
  next page in (`@view-transition` + `html[data-nav-dir]` in app.css). The top bar
  and bottom nav have their own `view-transition-name` so they stay still —
  keep those names unique on the page.
- **UI components** live in `templates/_components.html` (`{% import "_components.html"
  as ui %}`). Full-width pages override `{% block page %}` in `base.html`.
- Grid layouts containing rails need `min-width: 0` on grid children, or the rail's
  content stretches the page wider than the phone screen.
- **`position: sticky` needs `overflow-x: clip`, not `hidden`,** on html/body (and on any
  ancestor): `hidden` makes that element a scroll container and sticky children stop
  sticking without any error (it hid a broken top bar and filter bar until 2026-11-18).
- **Bottom sheets / modals go in `{% block overlays %}`**, never inside `page`/`content`:
  `#page-shell` gets a transform while being swiped, which traps `position: fixed`
  children inside it and under the bottom nav. Same for any fixed bar (the workout rest
  timer lives there, with its script after it, since `overlays` comes later in the DOM).
- **A form input named `action` shadows `form.action`** in the DOM. Scripts read the URL
  with `form.getAttribute("action")` (the workout logger's set forms have one).
- Icons: `ui.icon('name')` inlines `templates/icons/<name>.svg` (Bootstrap Icons, MIT,
  copied from the npm package). Add new ones by copying from `bootstrap-icons`.
- **`workouts` collection = the exercise library** (single exercises). Do not rename it
  or its `/workouts/<slug>` URLs; program items reference it by `workout_id`/`workout_slug`.
- **`is_favorite` on a workout is a global admin flag**, not a per-user favorite.
  People's own hearts: `favorites.py` (collections `favorites` and, for programs,
  `program_favorites`), for the website and the app. A workout with one is a `session` (kept
  without level and setting), a `coach` slug or a program's `day`
  (`<program>~<level>~<setting>~<day>`, no week: the one that's theirs now,
  `_week_for_day`). What a list shows of each kind is a maker in app.py (`_favorite_...`);
  a new kind is a maker there, a line in `KINDS` and `lib/things.ts` in the app.
- **Viewer identity:** guests get an `nfg_vid` cookie; progress/favorites are keyed by
  `_progress_owner_key()` (`user:<id>` for members, the cookie for guests) and migrated
  on login/register by `_migrate_guest_state_to_member()`. Any new per-user data must
  use the same key and be added to that migration.
- **The library in memory** (`library_cache.py`): each worker downloads all exercises once
  and again only when a small check (every `LIBRARY_CHECK_SECONDS`=60, in the background;
  admins check on each request; any `/admin` POST makes the next reader check) says
  something changed. **Never read the whole library per request:** `_public_library()` is
  the shared copy (`dict(doc)` before adding keys); for a filtered list use
  `_matching_exercises` (ids from the database, the rest from memory).
  `tests/test_library_cache.py` fails if a page downloads it again. A write that changes
  an exercise without setting `created_at`, `updated_at` or `content_synced_at` must call
  `_library.clear()`. Tests run with it off (`LIBRARY_CACHE_SECONDS=0`) except those.
- The stylesheet and the scripts carry `?v=<what's in them>` (`_asset_version()`: a hash of
  app.css, static/js, sw.js and the offline page) and are cached for a year, so an update that
  doesn't touch them costs nobody a download; add `v=asset_v` to any new static link. The
  exercise pictures (`static/img/body/`) carry a `?v=` of their own contents instead
  (`drawing_url(name)` in templates, `_drawing_version` in Python): the service worker keeps
  static files for good, so a redrawn picture under its old address never reached phones
  that had seen it. Always link them through `drawing_url`.
- Admin-only sentences stored in public fields are hidden with the `visitor_text`
  filter (`ADMIN_ONLY_SENTENCES`), so production data needs no migration.
- **A start, and an outage, without the database:** what the app gets ready in Mongo when it
  starts (indexes, first-time data) goes through `startup.run(name, prepare)`, never straight
  into `create_index`: on 2027-01-01 one bare index would have ended the whole server if it
  started while Atlas couldn't be reached. `/healthz` (Render asks every 5 seconds) says 503
  until this worker has seen the database once, so a bad update never goes live, and 200 with
  `"mongo": "down"` after that, so an outage doesn't make Render take the site away. Pages
  then answer with `database_away` (503, "Back in a minute", one email; the API: `away`).
- **Robots pay by the gigabyte** (`robots.py`): every choice in the Mixer, a filter or a serving
  is an address, so a robot never reaches the end. Robots get nothing with a `?`, scanners one
  line, and whoever keeps no cookie 60 pages in ten minutes. Link previews of messengers pass.
  A new kind of page that only people need goes in `DISALLOW`.
- `starter.sh` keeps connections longer than Render's proxy does (`--keep-alive 120`). With
  gunicorn's own 2 seconds one request in six from a proxy that reuses them was cut off.
- Templates must tolerate missing fields (`x is defined and x is not none`).
- Never pass a template variable named `session`, `request`, `g`, `config` or
  `current_user`: Flask/Flask-Login already define them in every template, so a missing
  value silently falls back to theirs (this caused the Mixer 500, f0df57e).
- `seed.py` seeds only the old sample recipes, which nothing reads any more: recipes are
  content files (`content/recipes/`, `recipes_content.py`) loaded at startup, exercises
  come from content files too. The `recipes` collection is unused.
- **Nutrition lives in its own files:** `nutrition.py` registers `/recipes`, `/recipes/<slug>`
  and `/macros*` with plain endpoint names (no blueprint prefix), `macros.py` is the pure
  maths, `recipes_content.py` the recipe loader. Per-viewer collections `macro_profiles`,
  `food_log`, `weight_log` use `_progress_owner_key()` and move to the account in
  `nutrition.migrate_guest` (called from `_migrate_guest_state_to_member`). The tracker's
  "today" is the viewer's date: the page sends it (hidden `date`, accepted within a day
  of UTC) and `base.html` keeps an `nfg_tzo` cookie with the time-zone offset.
  **Targets set by hand:** `macro_profiles.custom_targets.<goal>` (kcal/protein/carbs/fat,
  from the tracker's "Edit targets", `POST /macros/targets`, `action=reset` removes it).
  `mx.targets()` applies them on top of `mx.calculated_targets()`, so rings, Home, days on
  target and the projection all follow; per goal; recalculating keeps them; 1,200 kcal
  floor (`CUSTOM_LIMITS`).
  **The weekly check:** `calorie_check.py` (pure) compares the weigh-ins with what was eaten
  and offers a new target; accepted, it's `macro_profiles.burn_adjust`, which `mx.tdee()` adds
  to the formula. It needs `plan` (what the target was since when), so anything that moves the
  target calls `nutrition.note_plan` before and after.
- **Sessions are hand-picked lists** (Push, Pull, Lower, Arms, Core, Stretching and their
  focuses): `content/sessions/<preset key>.yaml`, read at startup by `session_content.py`
  (pure; no database sync, format in `content/README.md`). `session_content.build` makes
  one viewer's session: the list, their saved swaps, their add-ons, what each exercise can
  be swapped for, and the times (sets × (40 s, or the hold, per side + rest), warm-up on
  top). `_build_session` in app.py is the only caller for the page, Start, Save and the
  API, so they always agree. An exercise that isn't published is replaced by its first
  published listed swap, else left out; under half the main list, `session_builder` fills
  in (it also makes Full body and the Mixer). Swaps: `session_swaps`
  `{viewer_id, list: "<preset>:<level>:<setting>", swaps: {listed slug: picked slug}}`,
  written by `POST /workouts/session/swap`, only ever with a slug the page offered. A pick
  keeps the slot's sets and rest; reps too unless one is timed and the other isn't
  (`reps_after_swap`). Page: `session.html` (`mix.html` is only the Mixer).
- **Session mode lives in its own files:** `training.py` (pure: items from each source,
  set validation, units, last time, summary, stale rules) and `training_routes.py`
  (`/train*` routes, `get_active`, `active_card`, `migrate_guest`). app.py only passes
  `_training_source` (Start form → title, source, items), `_training_complete_program`
  and `_training_exercise_lookup`, and `_train_key(...)` gives each Start button the
  same identity the server uses (Start on the workout in progress = Resume).
  `training_sessions` docs hold snapshots (name, group, kind, prescription, rows), so
  history survives renames. One active workout per viewer; 6 hours untouched closes it
  (kept if a set was logged). Weights are stored in kg; `nfg_units` cookie (default: the
  macros profile's units, else lb). A finished program-day workout calls
  `_set_program_day_done` (also used by Mark complete). Exercise docs keep equipment
  keys in `equipment_all`; `equipment` there is a display label.
  An item's `kind` follows its target (`tr.item_kind`): "30 s" of a loaded carry logs
  weight and seconds (`weight_seconds`), "10" of a mobility move logs reps. Workouts from
  a session keep its warm-up (`source.warmup`) and each item's listed swaps (`swaps`, first
  under "Good swaps"); secondary items sit under an "Optional" line.
  Saved workouts (`saved_workouts`, per viewer, max 50 × 30 exercises) are snapshots
  too (`saved_item_from`); starting one rebuilds items from the current exercise docs
  (`items_from_saved`). `/train/pick` is the one exercise finder (add to the workout in
  progress, to a saved workout, or swap with `swap=<item key>`); `tr.alternatives`
  ranks swaps: same name family ("Bench Press"), same movement, same loading, level.
  A swap keeps sets already logged on the old exercise (`swap_items`).
  Progress comes from `training_sessions` itself, no extra collection:
  `training_routes.exercise_history` (one indexed query, last 40 workouts) feeds the
  exercise page; `tr.personal_bests` runs once at Finish and the result is stored on the
  workout as `prs` (so a summary never changes later). Bests: heaviest weight, else a
  better set by estimated one-rep max (Epley), most reps, longest hold / cardio; an
  exercise logged for the first time sets no best. The chart reuses
  `nutrition.line_chart` and `ui.progress_chart`.
  An empty box shows the range (`tr.count_hint`: "8–12"); a blank tick logs its middle
  (`tr.placeholders` → hidden `ph_*` fields, also used offline; `tr.suggested_value`:
  8–12 → 10, 30–45 s → 40). With no range (AMRAP) both are last time's number, else it
  needs typing. Weight: the last one logged in this workout, else today's plan, else last
  time's. The API sends the same as `suggested` (what a tick logs) and `hint` (what the
  box shows).
- **Continue with Apple and Google live in `social_login.py`** (the rules, and the website routes
  under `/account/<apple|google>`; the app's part is in `api.py`: `/auth/<name>`,
  `/auth/<name>/finish`). `google_login.py` and `apple_login.py` only know how to talk to each.
  Off, and the buttons hidden, until the keys are in Render: `GOOGLE_CLIENT_ID` and
  `GOOGLE_CLIENT_SECRET`; `APPLE_TEAM_ID`, `APPLE_KEY_ID`, `APPLE_SERVICES_ID` and
  `APPLE_PRIVATE_KEY` (the text of the .p8 file). The return address at each is
  `https://qiltsim.com/account/<name>/callback`. Only the email address is asked for. Rules that
  must stay: `google_sub` / `apple_sub` signs in, never the email address; an account made with
  a password isn't opened by an equal address, its password (or a reset by email) is asked for
  once, because sign-up never checks an address; the app needs its own secret *and* the code
  that came back; the last way in can't be disconnected; an account without a password is
  deleted by typing its username. `users` may have no `password_hash`.
  Apple only: its answer is a form posted from its own site, so our cookies don't come along;
  that reply must never set one (`g.no_cookies`), or the guest's id and the session are lost.
  The iPhone app uses the system's own window and button (`/auth/apple/native`), everything
  else the browser. An address can be a hidden one (`is_private_email`): mail only arrives if
  our sender is registered at Apple. Deleting or disconnecting also cuts the link at Apple.
- **What to lift today lives in `progression.py`** (pure; `tr.todays_plan` calls it, the
  website and the API show the same line under "Last time"). Double progression: every set
  at the top of the range → one step up (5 lb, 2.5 kg, 2 kg for dumbbells); first set under
  the range → about 10 % less; a step of more than 12 % has to be earned with two extra reps;
  28 days off or an easy week → about 10 % less, and an easy week never counts as "last
  time". Silent without a rep range, on "assisted" machines and when the sets changed weight.
  While the weight stays, a blank tick logs one rep more than last time, up to the top.
  The phone has no rule of its own: it shows `today` and fills in `suggested`, so a change
  goes live without an app update. Light weeks are known by their phase name
  (`progression.EASY_PHASES`; the workout's `source.easy`): name a new one after those.
- **Training profile lives in `onboarding.py`** (`/start`, `/start/goal`): level / setting
  are the existing `nfg_level` / `nfg_env` cookies, goal is `nfg_goal`, `nfg_onboarded`
  = set up or skipped. Routes only queue `g._set_level` / `_set_env` / `_set_goal` /
  `_set_onboarded`; app.py's after-request hook sets the cookies **and** saves any change
  on a member's `users.training_profile` (`_sync_training_profile`), so it follows the
  account; sign-in brings it back (`onboarding.apply_profile`). Goals map to programs to
  recommend (first one that's published) and to the macros calculator's starting goal.
- **Install + offline lives in `pwa.py`** (`/manifest.webmanifest`, `/sw.js` rendered from
  `templates/sw.js` with the asset version, `/offline`). The worker keeps pages
  network-first (max 40, never `NO_KEEP_PREFIXES`: account, admin, sign-in); with a weak
  signal a page opened before shows its kept copy after `SLOW_MS` (4 s) while the network
  answer is still kept for next time, with no signal at once. A kept copy handed out that
  way gets `data-saved-copy` on `<html>` (`markSaved`), and `base.html` shows the "Saved
  copy · Refresh" note and hides the copy's old flash messages. Static files
  and Bootstrap cache-first (max 160), and deletes kept pages on a POST to
  `CLEAR_ON_POST` (sign out, delete account, forget device). It never replays requests:
  the workout logger keeps offline sets in a localStorage journal (`nfg_train_journal`,
  per workout id) and sends them itself (on `online`, on load, every 20 s, and before
  Finish / add set / units / discard); `/train/set` refuses a `wid` that isn't the active
  workout, and posting the same set twice is harmless. `PWA_ENABLED=0` (env) makes `/sw.js`
  delete its caches and unregister on every phone. Sessions are permanent (30 days,
  sliding) except the backup admin login, and CSRF tokens last as long as the session
  (`WTF_CSRF_TIME_LIMIT=None`), so a page kept for hours can still send its sets. New
  per-viewer pages that must not sit on a shared phone go in `NO_KEEP_PREFIXES`.
- **Feedback lives in `feedback.py`** (`/feedback`, `/admin/feedback`). Anyone can send it
  (menu "Send feedback" passes `?back=<page>`, footer link); rating 1-5, topic, message
  are optional except the message; name / email only if given (prefilled for members).
  Saved in `feedback` (in `VIEWER_COLLECTIONS`, moved on guest→member sign-in); the IP is
  kept only as a salted hash (`ip_key`) for the 5-an-hour limit; a filled honeypot
  (`website`) is thrown away silently. Emailed to `FEEDBACK_EMAIL` (else `CONTACT_EMAIL`,
  else `ALERT_EMAIL`) with Reply-To = the sender, at most 40 a day, in a thread
  (`FEEDBACK_INLINE` for tests). `mailer.send(..., reply_to=)`.
- **Speed lives in `perf.py`:** a pymongo command listener (registered before the Mongo
  client is made) adds up database time and calls per request on `g`; every response gets
  `Server-Timing: db;dur=…;desc="N queries", app;dur=…` (Chrome DevTools → Network →
  Timing), the request log line ends `db=…ms/Nq`, requests over 800 ms log `SLOW …`, and
  **Admin → Speed** (`/admin/speed`) shows typical / slowest / database time and queries per
  route from the last 600 requests that worker answered (memory only, per Gunicorn worker).
  What every page does (top bar, swipes, pop-ups, search, share, install) is one file,
  `static/js/site.js`; it reads what differs per page from `<body data-tab data-back-url
  data-ahead data-sw>`. Only what must run before the page is drawn stays inline in `base.html`.
  Tap speed: `base.html` has a speculation rule that fetches a plain link (no `?`, not admin /
  account / sign-in, not on the logger) on hover or press in Chrome/Android; a gold
  `.nfg-loadbar` shows if the next page takes over 120 ms (`window.nfgProgress.start()` for
  script navigations; it skips anything that called `preventDefault`); touch screens dim
  what was tapped; `sw.js` uses navigation preload. A GET link with a query string must stay
  side-effect free *or* keep its `?` (prefetch skips those); add `data-no-prefetch` to any
  plain link whose GET changes something.
  **Fetched ahead (Safari / every iPhone):** no Safari supports speculation rules, so a
  script in `site.js` asks the service worker (`postMessage({type: 'prefetch'})`) to
  fetch a link on touchstart / mousedown / an 80 ms hover; `sw.js` keeps that response for
  10 s and hands it to the tap (never a redirect; any non-GET request drops them all). It
  also covers links whose every query key is a pure filter (`SAFE`: q, group, g, p, eq,
  page, sort, meal, tag, tab, day, back); a new GET parameter that changes something must
  never be added to `SAFE`. Not on the logger, never account / admin / sign-in. Prefetches
  send `Purpose: prefetch`; nothing on the server counts visits, keep it that way.
- **Popular first lives in `popularity.py`:** exercise lists (browse default sort
  "Popular", `/search`, the workout picker) rank by Nate's ordered list
  (`content/popular.yaml`, editable; a test fails on unpublished slugs) + real use
  (finished workouts per slug, last 90 days, all viewers, `_exercise_usage_counts`, cached
  10 min per worker) + small nudges (staple family, compound, planner lists). A search
  that names a muscle ("chest", "legs", "abs") lists exercises with it as a main target;
  any other search puts name matches first. Browse ranks only the sort fields of the
  matches (`SORT_FIELDS`), then reads the page (`_ranked_page`). A–Z and Newest stay.
- **The app API lives in `api.py`** (`/api/v1`, a blueprint registered from app.py with
  injected helpers; endpoint list in its docstring). Callers are identified by
  `Authorization: Bearer <token>` only: its before-request sets `g._login_user` (so
  Flask-Login never reads the session cookie), clears `g._set_viewer_id`, and `g.api` makes
  `_session_lifetime` skip the session, so replies set no cookies; that is why the blueprint
  is CSRF-exempt. `api_tokens` keeps the SHA-256 only; member tokens carry `auth_gen` (a
  password reset/change signs the app out), are deleted with the account, slide 90 days
  (TTL); guest tokens own a fresh viewer id, and `POST /auth/login` with a guest token runs
  `_migrate_guest_state_to_member`. Login shares the website's throttle; guest tokens are
  limited per network address. Exercises reuse `_browse_page` (the browse route's paging,
  Popular sort) and absolute links come from `_public_base()`. `/api/*` 404/500 answer JSON.
  Never add a cookie-based route under `/api`.
  **Part 2** (workouts, history, exercise history, today's macros, `/auth/register`) uses
  the same steps as the website: `training_routes.start_workout / log_set / change_rows /
  finish_workout / past_sets / history_docs / find_done` (module-level; the website's
  routes call them too), `nutrition.food_entry` (food log lines) and `_create_member`
  (sign-up checks, shared with `/account/register`). Change a rule there, not in a route.
  Every workout write names its workout (`wid`; 409 `workout_ended` otherwise), so an
  offline queue on the phone never lands in a newer workout; `done_at` keeps when a set was
  really done (clamped to the workout's start..now). Units come with the request (lb/kg),
  never a cookie; the day is the phone's `date` (`nutrition.local_today(given)`, within a
  day of UTC). Blank numbers log the suggested ones; anything typed that isn't a number is
  400. App sign-ups: 5 an hour per network address (`via: "register"` on the token).
  **Part 3** (sessions for the app): `GET /sessions`, `GET /sessions/<key>`, `POST
  /sessions/<key>/swap`, `GET /library`, `POST /me/profile`. They call the same helpers as
  the pages (`_home_splits`, `_build_session`, `_swap_in_session`), so a rule changed there
  changes both. Exercises carry `works` (primary / secondary muscle keys): the app draws the
  body itself, since a phone can't show our SVG pictures.
  **Part 4**: `/programs/<slug>` and its days, `/recipes`, `/macros/profile` and
  `/macros/targets`, start `preview`, finish `finished_at`, `/workouts/import` (idempotent
  by `client_id`; a `wid` as client_id merges late sets into a workout the server closed).
  **Saving in the app:** `GET /saved` gives all of My Workouts in one small reply (own
  workouts, favorites, logged lately), so the phone shows it with no signal; hearts are set
  on or off, never toggled, so a request sent twice is harmless. The app's editor sends a
  workout's whole list (`edited_items`: known `key`s keep what wasn't sent). `GET /catalog`
  is every exercise with its sets, reps and rest (17 KB compressed): the phone searches and
  filters it itself (`mobile/src/lib/catalog.ts`), with the rules of `popularity.matches`,
  `search_sort`, `_browse_filters` and `_ranked`: change both sides.
- **Where our numbers come from:** `sources.py` holds the words and links of `/sources` and of
  the app's page (`python mobile/scripts/make_sources.py` writes `mobile/src/art/sources.ts`; a
  test says when). A new number people act on gets a line there in the same commit; link only
  what was read, and say when a number is our own choice.
- **One search over everything:** `one_search.py` (pure) for `/search`, and the same on the
  phone in `mobile/src/lib/search.ts`; `backend/tests/search_cases.json` tests both, so change
  both and the cases. It finds pages, sessions, exercises, programs and recipes; words for a
  kind of thing ("workout", "recipe") put that kind first; `SHORT` is gym shorthand, `PAGES`
  the pages people look for, `GOAL_WORDS` what they call a program's goal. With no hit at all
  it puts typing mistakes right and says so. `/catalog` carries sessions, pages and shorthand.
  `/workout/items` adds or removes with the phone's own `new_key`; the rules are
  `training_routes.add_exercise / remove_exercise / own_source`, shared with the website.
  **Google Play readiness:** `GET /api/v1` carries `links` (privacy, terms,
  delete_account, feedback, support) for the app; `POST /me/delete` (member: password,
  the website's throttle via `_password_problem`; guest: its data and token) and
  `GET /me/export` reuse `_delete_member` / `_viewer_export`, shared with
  `/account/delete` and `/account/export`. `/delete-account` is the public page Play asks
  for (how to delete, what's deleted, what's kept). `BACKUP_KEEP_DAYS` (30) is promised on
  that page and in privacy.html: Nate's daily backup script must delete archives older
  than that, so change all of them together. Privacy and terms have their own
  "last updated" dates (`PRIVACY_UPDATED`, `TERMS_UPDATED`): bump the one you change.
- **The coach's workouts:** `coach.py`, collection `coach_workouts`. One is a copy of a workout from
  his My Workouts, made by Publish on its page or in the app (`POST /train/workouts/<id>/publish`),
  only for a member whose email is in `ADMIN_EMAILS`. Publishing again changes the same one and
  keeps its address; taking it back keeps it too (`status: off`). Draft exercises are refused.
  Changing the saved workout changes nothing until it's published again. Shown on Train
  (`/programs`), on Home as Coach's Picks (the picked exercises only while there are none), at
  `/coach` and in the search. Nobody but Nate writes one: no script or content file makes them.
- **The picture under a shared link:** `share_cards.py` draws it (Pillow, 20 to 90 ms, then kept by
  Cloudflare once Edge Caching is on in Render); `_share_card` in `app.py` says what's on it. A page with its own names it in
  `{% block share_image %}`; every other page has Home's. The address carries a fingerprint of the
  card; raise `LOOK` when the drawing itself changes. Public things only: no drafts, nobody's own
  program. A session and a program's day are shared by an address without "?" (robots get
  nothing there, robots.py): `/session/<key>/<level>/<setting>` and
  `/programs/<program>/<level>/<setting>/<day>`; opening one changes nothing for who opens it.
  `app_links.py` tells iPhones which addresses open in the app, `mobile/src/lib/links.ts` which
  screen that is; a new kind of page to share goes in both. `ui.share_button` and "Share Qiltsim" in the menu open the phone's sheet or copy the link.
- **Program posters:** `program_content.posters()` reads the week and `picture:` (an exercise slug)
  from the YAML files, so a new program needs a `picture:` and no content sync for its card. The
  tags (`card_tags`: what kind of week, what for, where) use the words of Train's filters, and
  the strip shows the days of a usual week (`usual_days`).
- **Programs people build themselves:** the rules (what a day can be, sets and reps per goal,
  level and stage, the easy weeks, "Sets a week" and its tip) are in `own_programs.py`, saving and
  the builder's pages in `own_routes.py`, the app's part is `POST /own/check` and `/own`. Collection
  `own_programs`, slugs `mine-…`. `app.py` turns one into a hub and a track (`_find_hub`,
  `_tracks_for_hub`, `_track_plan`, `_day_keys_in_week`), so pages, progress, cards, Home and
  workouts need nothing of their own: read a program through those, never straight from
  `db.programs`. A day keeps a copy of its exercises, its `key` never changes and is never used
  again in that program (ticks hang on it), and a change starts a new version from the week they're
  in. Only the owner can open one.
- **Uploaded pictures live in `uploads.py`:** collection `uploads`, shown at `/media/<day>/<name>`,
  at most 1600 px, saved without what a camera writes into them. Never put a disk back on the
  Render service, and never write anything a visitor needs to the server's own files: with a
  disk Render stops the old copy before the new one starts (the site was away for about half a
  minute at every push), without one the files are gone after a push. What's still on the old
  disk is found too; Admin → Uploads copies it over (Nate does that, it writes to production).
- **How full the database is lives in `room.py`:** Admin → Database, and an email to `ALERT_EMAIL`
  at 60, 80 and 95 % of the plan's space (free: 512 MB with indexes, and past it nothing can be
  saved). Each worker looks once a day in a thread. On a bigger plan, set `DB_LIMIT_MB` in Render.
- **Public files are edge-cacheable:** `/static/*` and `/media/*` (`_is_public_file()`)
  never set a cookie or `Vary: Cookie` (`_SessionInterface` skips the session save, no
  `nfg_vid`), because Cloudflare never stores a reply that sets a cookie. Versioned links
  (`?v=`) get a year only when the `?v=` is the one this server links to
  (`_linked_version`): an old server asked for a new version during a deploy answers
  `no-cache`, so Cloudflare can't keep an old file under a new name. Never add a cookie to
  a static reply (`tests/test_edge_cache.py`).
  Ready is not on: on 2026-12-26 the live files still answered `cf-cache-status: DYNAMIC`,
  so every picture came from our server. The switch is in Render (the service → Settings →
  Edge Caching → "Common static files"; Nate's to flip). It keeps files by extension, so
  nothing personal may have an address that ends in one; `/sw.js` says `private`.
- **Bootstrap is served from our own domain** (`assets.py`, `static/vendor/bootstrap-5.3.3/`):
  pages load `bootstrap.trimmed.min.css` (about 13 KB compressed instead of 31; PurgeCSS via
  `scripts/trim_bootstrap.mjs`, keeping every class in templates, scripts and Python files
  plus what Bootstrap's JS switches at runtime) and the untouched JS bundle. The untouched
  CSS/JS stay as the reference and are hash-checked against the official release. Using a
  Bootstrap class the app hasn't used before → re-run the script and bump `BOOTSTRAP_V`;
  `tests/test_vendor.py` fails until you do. No CDN, no preconnect: pages load no code from
  other sites (`test_no_scripts_or_styles_from_other_sites`).
- **Responsive rules** (checked 2026-12-02 at 320/360/390/430/768/1024/1280/1440/1920):
  sticky things sit at `top: var(--topbar-h)`; edge-to-edge strips bleed by
  `calc(-1 * var(--page-gutter))` (the page padding is .75rem on phones, not 1rem); under
  380 px the top bar drops its Sign in link (it's in the menu) and under 360 px the wordmark
  tightens; segmented switches (`.nfg-seg`) may wrap and fill their rows. Tap targets ≥ 32 px
  (main controls 36–44; small text links grow their hit area with padding + negative
  margin so nothing moves); text ≥ 11 px, no labels in capitals;
  `--app-text-muted` / `--app-text-soft` pass 4.5:1 on white (`--success-text`
  for green words). The first cards of an exercise grid load eagerly (`exercise_card(w,
  eager=, priority=)`), the first three session rows too.
- **Two ways to be admin:** the backup `/login` identity (`ADMIN_USERNAME` +
  `ADMIN_PASSWORD_HASH`, `role="admin"`, no account or data behind it) and members whose
  email is in `ADMIN_EMAILS` (Render env; `User.admin`, decided on every request in
  `load_user`, so removing an email takes effect at once). `is_admin` = may open /admin and
  see drafts; `is_member` = has an account. Code that means "has an account / has data"
  must check `is_member` (or `user_oid`), never `not is_admin`.
- Auth pages (sign in, create account, forgot, reset, admin `/login`) extend
  `auth_base.html` (card layout, `password()` macro with a show/hide toggle). Error
  re-renders pass back what was typed (`form`, `identity`), never passwords.
- `backend/taxonomy.py` is the single source of truth for muscle/group/equipment/
  movement keys. Keys are stored in the DB and content files — never rename one
  without a migration. It has no Flask/Mongo imports on purpose.
- Content-synced exercise docs carry both new fields (`muscles`, `primary_groups`,
  `muscle_groups`, `equipment_required`, `environments`, `movement`, `instructions`,
  `publish_status`) and the legacy fields current templates/filters read
  (`body_part(s)`, `primary_muscle`, `equipment`, `style`, `level`, `info`, `tips`).
  New code should read the new fields.
- Draft exercises are hidden from visitors via `_public_workout_query()` but visible
  to a signed-in admin (with a Draft badge) for previewing.
- **The name lives in one place:** `APP_NAME` (env, default "Qiltsim") → `app_name` in
  every template; the wordmark is `app_name`; placeholders use
  `placeholders.BRAND_MARK`. Internal names keep "nfg" on purpose: the Mongo database
  (`NFG`), Render service names, cookies (`nfg_vid`, `nfg_env`, `nfg_level`), CSS classes
  (`nfg-*`). Renaming any of those breaks data, sessions or styles.
- **Canonical domain:** `CANONICAL_HOST` (Render env) makes www. and `*.onrender.com`
  301 to it (GET/HEAD only; `/healthz` exempt) and adds `<link rel="canonical">`. Set it
  only after the custom domain is verified in Render, or the site redirects to a domain
  that doesn't answer yet. Links that leave the site (emails, sitemap) use
  `_public_url()`, which never trusts the request's Host header when hosted.
- **Email:** `mailer.send()` posts to Resend when `RESEND_API_KEY` is set; without it the
  email is logged (that's how reset links show up locally). Email-dependent features
  check `mail_enabled`, which is off on Render until the key exists.
- **Password reset:** `/account/forgot` → emailed link `/account/reset/<token>`. Only the
  token's SHA-256 is stored (`password_resets`, TTL on `expires_at`), 1 hour, single use,
  3 emails per account per hour, the forgot form shares the login throttle per IP, and
  the reply is the same whether or not the email has an account. A reset bumps the
  user's `auth_gen`, which is part of the session id (`member:<id>:<gen>`), so every
  other session is signed out.
- **Per-viewer data is listed in `VIEWER_COLLECTIONS`** (app.py). Export (`/account/export`),
  delete account (`/account/delete`) and "Forget this device" (`/privacy/forget-device`)
  all go by it; `tests/test_trust.py` fails if code writes `viewer_id` rows to a
  collection that isn't listed. New per-viewer data: add it there and to the
  guest→member migration.
- **Error alerts:** a 500 emails `ALERT_EMAIL` (Render env) through Resend, one per error
  type + route every 15 minutes, 20 a day (`error_alerts`, TTL 2 days). The email has the
  route pattern, exception type and file:line, never the message or the URL.
  `CONTACT_EMAIL` (optional env) shows on Privacy and Terms.
- **The phone app says when it breaks** (`crashes.py`, `POST /api/v1/crash`, no sign-in): one
  email a day for each thing that breaks, ten a day at most, beside the site's own twenty. What
  broke, where, the screen's name in the code, app and iOS/Android version; never who, and
  nothing is kept but a fingerprint and a count (`error_alerts`). In the app: `lib/crash.ts`
  (what it says), `lib/report.ts` (when), and every screen has its own error screen
  (`screenErrorBoundary` in `_layout.tsx`), so a broken one leaves the bar, the tabs and the
  running workout alone. It counts as "crash data, not linked to you" in both stores.
- **Programs start as drafts:** a new program file has `status: draft`, so a sync puts it
  on the live site where only an admin sees it; flipping the file to `published` and
  syncing again opens it to everyone. How to write one, and the research behind the numbers:
  `backend/content/PROGRAMS.md` (`tests/test_program_library.py` holds them to it).
- **Supersets and circuits** are `with:` in a program file and `together` (1, 2, ...) on a
  day's item, a workout's item and in the API. The workout goes round the group after every
  set: `training.current_index` / `together_text` on the site, `mobile/src/lib/together.ts` in
  the app; change both. The rest time runs after the last one, `quick` between the others.
- `where: home|gym` on a program means only those tracks exist. Someone at a level a program
  doesn't have gets the nearest one (`_nearest_level`).
- `robots.txt` and `sitemap.xml` are routes (public pages, published exercises,
  program hubs; no drafts even for an admin).
- **Theme tokens:** every colour in `app.css` is a `:root` variable; dark mode is the
  `:root[data-theme="dark"]` block of overrides and nothing else. `data-theme` (and
  Bootstrap's `data-bs-theme`) is set on `<html>` from the `nfg_theme` cookie
  (light/dark; absent = follow the device, decided by the inline script before the
  stylesheet, so no flash). The menu's Auto/Light/Dark switch writes the cookie from
  JS (and, for members, saves it to the account in the background via `POST /theme`);
  the Account page's switch and no-JS use `POST /theme` directly. A member's choice is
  `training_profile.theme` (light/dark/system) and comes to a new device at sign-in, like
  level / setting / goal. Auto is the default. Light declares
  `color-scheme: only light` (CSS and `<meta name="color-scheme">`): Chrome/Samsung
  "darken websites" repaint light-only pages when the phone is dark (cream came out gray).
  Rules: solid controls use `--solid-bg/fg` (ink on light, cream on dark); text on muscle-colour or gold surfaces uses
  `--on-color`/`--on-gold` (constant); dark cards and media use `--card-dark`/
  `--media-bg`; `color-mix()` ramps end in `--mix-deep`/`--mix-base`, which swap in dark
  mode so tints go lighter instead of darker. Never write a literal colour into a
  component rule for a light surface. Check new pages in both themes (the preview
  screenshot scripts take a `nfg_theme` cookie).
  Both themes share every rule (a test checks it): a colour that differs is a token, e.g.
  `--tint-*` (card washes), `--card-quiet`, `--fig-filter` and `--body-*` (body drawings).
  Card drawings: `python bodyglyphs.py`. Icons: `mobile/scripts/make_icons.py`.
- **The colored top** (2027-01-01). A template puts `nfg-top` on the last block that belongs to its
  head (`is-under`: the next card lies half on it) and, when the page is about one thing, names a
  color: `{% block wash %}{{ accent.color }}{% endblock %}`; empty is gold. `wash_tints` (app.py)
  mixes the light and the dark tint, base.html hands both to the CSS (`--wash`) and to the phone's
  own bar (theme-color). The block is a `::before` with `z-index: -1`, so nothing between it and
  `<html>` may have a background (the page's color is on `<html>`, not `<body>`) and a sticky or
  transformed parent would trap it: the Exercises filter bar draws its own piece. On a top the
  lightest text is `--app-text-muted` (tests/test_look.py checks every color), and a gold button
  turns black. The app does the same: `mobile/src/components/Top.tsx`, `Page top= color= over`.
- **Fonts** are ours (`static/fonts`, OFL), never from Google's address. Another pair: new files
  (a new name, they're cached for a year), the `@font-face` blocks, `--font-head`/`--font-body`
  and the "room" faces in app.css, the two preloads in base.html; the app: `mobile/src/lib/fonts.ts`.
- **Exercise pictures** (2026-12-26): `ui.thumb(w, cls)` in templates, never `w.images[0]`.
  Rows show the muscles (`static/img/body/x/`), bigger cards (`move=true`) and the exercise
  page show someone doing it: a **coloured pencil sketch** (`static/img/body/s/<slug>.webp`, and
  `s/big/` for the page), all of them. The flat gray figures from before (`m/<slug>.svg`) are the
  backup: `EXERCISE_PICTURES=flat` in Render brings them back on the site and in the app at
  once, and an exercise without a sketch shows its flat one (`pictures.py` decides). The API
  sends the address (`art`, `art_big`); the app shows whatever it says and falls back to the
  flat one's paths (`drawing`). A sketch has its own colours, so the dark filter
  (`--fig-filter`) stays off it (`.is-sketch`); both lie on a `--tint-group` of the muscle's
  colour. All of it is made by `tools/figures` (not part of the site; its README says how):
  add a pose, run the three scripts, commit what they write. **After adding an exercise run
  `python bodyglyphs.py`** (or `content_sync.py placeholders`); `test_exercise_viewer.py`
  fails until you do. The exercise page draws its muscle map inline (`musclecard.body_map`). The dark
  `static/img/exercises/<slug>.svg` files stay for the API's `image` and old links.
- **The moving picture** on an exercise's page (second, after the sketch; its Watch button
  goes there) is the flat drawing at 6 or 8 moments (`static/img/body/a/<slug>.json` from `tools/figures/move.py`, read by
  `howto.moving`, inline in the page). `static/js/moving.js` plays it on a canvas,
  `mobile/src/lib/moving.ts` in the app (`moving` in the API): change both. It rests out of
  sight and for people who asked for less motion. Holds and stretches have none.
  It stays flat for now (Nate, 2026-12-26: "we can work on that later").
- **How to do it** (`howto.guide`): cards with the file's own setup and every step. Nate's
  own photos go beside them when all three
  `static/img/exercises/<slug>/step-<1|2|3>.webp|jpg|png` exist.
- **Swipe back:** every sub-page declares `{% block back_url %}` (where one step back
  goes). `base.html` puts it in `data-back-url` on `<body>`, and a right-swipe (or a
  `.nfg-back` link) slides the page out and goes there, via the browser's history when
  the previous page was ours. Horizontal scrollers still need `data-no-page-swipe`.
  Sub-pages get `touch-action: pan-y` on `#page-shell` so the browser leaves sideways
  drags to us.
- Responses are compressed by Flask-Compress (gzip/brotli; `app.css` ~90 KB → ~17 KB).
  `/static/img/*` is cached for a day with stale-while-revalidate; versioned links keep
  the one-year immutable cache. Dead CSS was removed on 2026-11-16 (171 rules): check
  `templates/` + `static/js` for a class before deleting a rule.

- **Progress reads little** (`training_routes.progress_view`): dates and bests of every
  finished workout, ticks of the last four weeks, never the whole documents. Personal bests
  are kept on the workout that set them (`prs`, since 2026-12-26 with the set they beat,
  `was`), so nothing is worked out from years of sets; a test watches the fields asked for.
- **Requests share a worker** (gthread, 8 threads): module-level state needs a lock or has
  to be safe to overwrite.

## The phone app (`mobile/`)

Expo SDK 58 + TypeScript, one codebase for Android (first) and iPhone; how to run it and
where things are: `mobile/README.md`. Rules that aren't obvious from the code:
- **Site and app stay in step** (Nate, 2026-12-23): a decision about look, wording or how
  something works is made in both in the same round, or the gap goes on the list in
  `claude/qiltsim-todo.md` ("App vs website"). Content and accounts are shared already; the
  screens are written twice (About too: `about.html` and `about.tsx`). Not copied: admin, and
  layouts that only make sense with a mouse or a browser's bars.
- Expo changes its APIs every release: read the SDK 58 docs (or the installed types) first.
- Every colour comes from `src/lib/theme.ts`; the body drawings and icons are written by
  `mobile/scripts/make_art.py` from the website's files, never edited by hand.
- Whatever someone logs goes through `src/lib/outbox.ts` (kept on the phone, sent in
  order, retried), never straight to the API: ticks, a finish, or a whole workout started
  with no signal (`/workouts/import`). Its `base` is the one record of the workout in
  progress; the query cache never holds it (a stale copy once showed a set as missing).
  The session and day pages fetch the workout ahead (`preview`) so Start works offline.
  Requests use `networkMode: 'always'`: a tap with no signal says so at once instead of
  firing later on its own. Adding, swapping and taking out an exercise are in the outbox
  too; hearts and My workouts need a signal, and say so. Food and weight have their own
  list, the same way: `src/lib/diary.ts` (rules, tested) and `food.tsx` (keeps and sends).
  The server takes them up to 30 days late, and a `client_id` keeps a resend from counting
  twice.
- "Today" on a screen comes from `useToday()`: tabs stay open past midnight.
- The top bar belongs to the app, not to a page (`TopBar.tsx`, over the Stack, see-through): a new
  page gives `Page` its `Title` as `top` and never gets a header of its own.
- The server is the source of truth for workouts; the app only lays unsent ticks on top.
- A browser build can't show how a finger feels on a phone: Android's own scrolling and
  gestures only exist there. Say so, and put it on Nate's list to try.
- A change to our own screens goes out as an update (`mobile/README.md`, "Send a fix"); new
  phone code, a permission or an Expo upgrade needs a new `version` in `app.json` and a build.
- `APP_MIN_VERSION` (Render env) makes older apps show "Time to update": only for a change
  they can't live with.
- `app.json` asks for the camera (barcodes) and says no to the microphone; `expo-camera`
  would add it by itself.
- Endpoints ship before the app version that needs them; never remove or rename a field an
  installed app reads (old versions stay on phones).
- Render deploys only `backend/`, so changes in `mobile/` never touch the website.

## Decisions log

- 2026-11-08 — Phase 0 hardening: hash-only admin auth, hosted fail-fast config,
  Mongo-backed login throttle (checked before credentials), open-redirect guard,
  literal + length-capped search, safe pagination, 503 healthz, Pillow upload
  validation, security headers, Bootstrap SRI, pytest suite.
- 2026-11-08 — UI calls single movements **"Exercises"**; "workout" is reserved for
  composed sessions (ordered exercises with sets/reps/rest).
- 2026-11-08 — Exercise content is **content-as-code**: one YAML file per exercise in
  the repo, synced to Mongo by slug (dry-run by default, never deletes, never touches
  admin-uploaded images). New exercises start `draft`; Nate publishes.
- 2026-11-08 — Placeholder images are generated SVGs in the repo (no fake form
  diagrams). Real images replace them by filename later.
- 2026-11-08 — Training environment is derived from required equipment (Home/Gym/
  Hybrid are equipment presets), not stored per exercise.
- 2026-11-08 — Muscle taxonomy uses stable keys; a muscle can belong to several groups.
  Exercises store primary + secondary muscle keys.
- 2026-11-08 — Favorites become one generic collection (viewer, item type, item);
  composed workouts will reuse the program-day item shape (exercise + sets/reps/rest).
- 2026-11-08 — Exercise images: `content/exercises` + `static/img/exercises/<slug>.svg`
  placeholders; real images go in the file's `images:` list. Muscle-group colours
  live in `taxonomy.MUSCLE_GROUPS`.
- 2026-11-08 — Coach's Picks (and future shelves) are content files in
  `backend/content/collections/<key>.yaml` (title, subtitle, exercise slugs), loaded at
  startup by `curation.py`. Missing/draft slugs are skipped at render time.
- 2026-11-08 — Favorites are generic: `favorites` collection keyed by viewer + item_type
  + item_slug (only "exercise" so far); migrated guest→member. Program favorites still
  use `program_favorites`.
- 2026-11-08 — Training environment preference lives in the `nfg_env` cookie
  (home/gym/hybrid; hybrid = no filtering).
- 2026-11-10 — Design language: cream surfaces, near-black text, muscle-group colour
  as the accent (tiles, chips, step numbers), **brand gold for primary buttons**
  (matches the black/gold logo). Lively, not cartoonish; no intro paragraphs.
- 2026-11-10 — Placeholders carry no exercise name (the page and cards show it).
- 2026-11-10 — Placeholders carry a front/back muscle map (regions keyed by taxonomy
  muscle keys): anatomy only, never technique (2026-11-17: now `musclecard.py`).
  Session pages lead with bilateral compounds in the preset's movement order;
  isometric holds (`tags: [isometric]`) count as accessories.
- 2026-11-10 — Exercise page: chips row replaces the Overview block; instructions
  live in a tabbed popup (Steps · Cues · Mistakes · Safety · Video) opened by the "?"
  on the image; per-exercise `videos:` links (YouTube/Instagram/TikTok, https +
  allow-listed hosts only) show under the image.
- 2026-11-10 — One global search (top bar → `/search`: exercises, programs, recipes).
  Browse has its own compact search + Filters sheet; filters use taxonomy keys
  (`group`, `eq`, `env`), legacy label params still work.
- 2026-11-10 — Brand assets in `static/img/brand/` (see its README). The black/gold
  glyph needs a cream tile on dark backgrounds; the navbar currently uses the wordmark.
- 2026-11-10 — **Each page has one job.** Home = "what do I do today?" (continue,
  build a session, Coach's Picks, programs). Exercises = the catalogue (search, muscle
  group / equipment / level tiles → browse grid). Programs = plans + progress. Don't
  duplicate a section across pages.
- 2026-11-10 — Home "Build a session": full-width Home/Gym/Hybrid switch, then one
  colour card per split (Push / Pull / Lower / Core / Full body, colour in
  `taxonomy.SESSION_SPLITS`) opening its full session `/workouts/mix?p=<key>`; focus
  variants (chest vs shoulder push, vertical vs horizontal pull, quad vs glute/ham
  dominant) are named on the card and switched on the session page. Below, tinted
  muscle chips (only groups with exercises) feed the Mixer with a live count. No tabs.
  Continue training stays at the top, compact, only when there is progress (since
  2026-12-26: the "next" card, `next_up.py`).
- 2026-11-10 — The Home/Gym preference (`nfg_env`) applies to Home, the Mixer and
  session pages only. The Exercises page always shows the whole library; browse takes
  an explicit `?env=` filter that is kept in pager links but never saved.
- 2026-11-10 — Exercises page: muscle groups (groups with exercises first, curated
  order) and equipment show 6 with "Show all"; equipment tiles are tinted and say
  where they work; level cards have difficulty bars + who they suit; "New in the
  library" rail.
- 2026-11-10 — Top bar: "NFG" wordmark (logo kept for favicon/home-screen icons),
  search (drawer on mobile), Sign in / Join for guests, hamburger menu (`#appMenu`).
  2026-11-12: the menu is a small dropdown card under the button (not a full-height
  drawer) holding only what the bars don't show: Muscle Mixer, Search, About, then
  account actions. It pops in from the corner in 160ms and closes instantly.
  The exercise how-to is a small centred modal, not a bottom sheet.
- 2026-11-11 — **Programs v2.** Programs are content files (`content/programs/*.yaml`,
  `program_content.py`) synced into the existing hub/track/week/item collections (one
  track per level × Home/Gym/Hybrid; Hybrid = gym version; home swaps named per item).
  One program page per hub (`/programs/<hub>`: next session, setup, week strip, this
  week's days, how it works); the day page keeps the old week URL
  (`/programs/<hub>/week/<n>?level&env&day=`). The old level → environment → weeks steps
  and track URLs redirect. Level is remembered in `nfg_level`, Home/Gym in `nfg_env`;
  otherwise the last progress row for that hub decides.
- 2026-11-11 — 8 Week Challenge (Nate): goal "lose fat, keep muscle"; Beginner 3 days
  (full body), Intermediate 4 (upper/lower), Advanced 5 (push/pull/legs/upper/lower);
  ~45-minute sessions; phases Foundation (wk 1–2), Build (3–5), Push (6–7), Peak (8).
- 2026-11-11 — **Exercise media is 9:16** (1080×1920), with everything that matters in
  the centre 4:5 band, which cards and thumbnails crop to. Exercise page: name, Save
  and chips first, then a 9:16 viewer (height-capped, centred; sticky left column on
  desktop) with form photos in order and the muscle map always last; story-style bars
  at the top show the count and position (tap to jump; arrows on desktop). The "?" is
  the only how-to entry (the bottom "How to do it" button is gone). In content files
  `images: []` clears admin photos back to the muscle map (used for Push-Up's stand-in
  EZ-bar photos). Placeholder subline reads "Muscles worked".
- 2026-11-11 — Every exercise gets a YouTube demo (`videos.youtube`) → "Watch on
  YouTube" under the viewer and the how-to Video tab (id derived from the link when
  `youtube_id` is empty). Picks favour consistent, credible libraries (NASM's
  "Proper Form & Technique" series first, then Live Lean TV's exercise library and
  OPEX) over influencer videos; every id came from a search result for that exercise.
  `content_sync.py check-videos` confirms channel/title and flags dead or
  non-embeddable links. Nate can swap any link.
- 2026-11-16 — **Renamed NFG → Qiltsim**, domain qiltsim.com (Cloudflare DNS, DNS-only
  so Render issues the certificate; www redirects to the bare domain). Email through
  Resend (free tier: 3,000 emails/month, 100/day — plenty for password resets).
  Password reset by email shipped first; the favicon stays Nate's glyph until there's a
  Qiltsim logo.
- 2026-11-16 — Muscle Mixer stays in the menu (no floating button). Picker design:
  body first, picked muscles listed under the body as chips with × to remove
  (canvas option E2). Phase 1 code is stashed until the revamp starts.
- 2026-11-16 — **Revamp phase 1 (foundation):** colour tokens + dark mode (menu
  switch Light/Dark/Auto, cookie `nfg_theme`); top bar shows the logo tile and the
  QILTSIM wordmark; bottom nav slightly translucent with blur; Home/Gym/Hybrid active
  segment is charcoal (#2A2A26) in light mode, cream in dark; Home says "Hi, <name>
  · What are we training today?", sessions are Push · Pull · Lower · Core · Stretching
  (Full body lives in the Mixer and programs; Stretching shows once mobility exercises
  exist), programs section is "Coach's Plans" with dark gold cards; swipe-back on all
  sub-pages; tab swipe follows the finger more closely; compression + image caching.
  Full plan: project doc `qiltsim-revamp-plan-2026-11-16.md` (phases 2–6: library,
  sessions + Mixer, programs, recipes + macros, account/admin/polish).
- 2026-11-17 — **Revamp phase 2 (library):** setting model from the planner's Key tab
  (Home < Hybrid < Gym, derived from equipment; optional kit like the yoga mat never
  raises it); Nate's 12 equipment tiles; all 316 planner exercises as content files
  (234 new drafts with instructions, `lists:` session flags and a YouTube demo).
  **Muscle cards** (`musclecard.py` + `placeholders.py`): dark card, front/back
  figures from the licensed react-native-body-highlighter art (`bodymap_paths.py`,
  regenerated by `scripts/import_bodymap.py`, paths minified), primary muscles red,
  secondary yellow, group colour on the chip and glow; men for upper-body exercises,
  women for lower-body. **Form figures**: illustrated, one per movement
  family; replaced on 2026-12-23 by the moving pictures (the cartoon code is gone).
  **Exercises filters:** an always-visible, sticky filter bar (search, then Muscles ·
  Equipment · Level · more) on the Exercises page and browse. Muscles are
  multi-select and combine with AND (`group=a&group=b`: every group worked, at least
  one as a main target; exercises with more of them as main targets first); equipment
  and level are one each. The panel (`_filterpanel.html`; 2026-11-18: chip dropdowns, see
  below) is a bottom sheet on phones and a popup under the bar on desktop, with a live
  "Show N exercises" count from
  `/workouts/browse/count` and a one-tap "Remove <last muscle>" when nothing matches.
  All 12 equipment tiles show on the Exercises page.
- 2026-11-17 — **Revamp phase 3 (sessions + Mixer):** one builder for both,
  `session_builder.py` (pure, no Flask). Main lifts by level: sessions Beginner 6–7,
  Intermediate 7–9, Advanced 8–9; the Mixer 6–7 / 7–8 / 8–9. Beginner sessions never
  use Advanced exercises. "Accessories" are now **Secondary lifts** (2–3 complements);
  each **Add** option joins them with one exercise. Add is contextual (Push: forearms,
  core, rotator cuff · Pull: rear delts, traps, forearms · Lower: calves, hips, core ·
  Core: lower back, hips · Full body: core, calves, forearms), `?add=` (old `?g=` add-on
  links still work). Variety: one version per exercise (`stem()` drops equipment and
  grip words, so Smith/Dumbbell "Bench Press" count once), at most two per movement on
  the main group and one on the others, one isolation per muscle, about 60% compounds
  on split days, every preset movement and target group covered; Nate's planner
  `lists:` and a short list of staples lead the ranking. Full body picks one lift per
  slot (squat, push, pull, hinge, core, ...). Every row shows sets × reps for its role
  and level. Session page: title left, Home/Gym/Hybrid and **+ Add** top-right, level
  switch under it (level remembered in `nfg_level`, shared with programs), "More
  options" collapsed at the end. **Mixer:** tap the body (licensed figures, picked
  muscles glow in their group colour), picked chips with × underneath, "Pick from a
  list" for the rest; results in tiers ("Hits all of them", "Hits 2 of 3", "One at a
  time") and every picked group gets at least one main-target exercise.
- 2026-11-17 — **Revamp phase 4 (programs):** programs are **Home/Gym only** in the UI
  (old `?env=hybrid` links mean Gym; a viewer whose progress is on a Hybrid track keeps
  using it, `_viewer_track`). **Day names say the workout type** (`_day_style`: "Full Body
  A" → "Full body", "Upper B" → "Upper") with a colour per type and a distinct colour per
  full-body day; labels and day keys are unchanged, so progress is untouched. Program
  cards (Programs + Home) go **straight to today's day** once started, with "Week 3 ·
  Pull" and a progress bar (`_program_cards`, one progress query, none for viewers with
  no progress). Program page: first visit shows two rows of pills (level, Home/Gym; a
  single-level plan shows the level as text), return visits a slim toggle row; Next up
  card in the day's colour with the first exercises; coloured day cards; week strip.
  Day page: title left, **day pills top-right**, rows with the muscle-group colour bar,
  sets × reps on the right, rest and a "Home swap for <gym lift>" note (`swap_for` on
  items); **Mark complete** + **Next** pills with a small **Undo** at the far right;
  week pills at the bottom. Program files gain `accent` and `order`. New programs:
  **12-Week Body Recomposition** (intermediate, Push/Pull/Legs, 3 days; Foundation →
  Build → Strength → Peak → deload/retest) and **16-Week Muscle Building**
  (intermediate + advanced, Push/Pull/Legs/Upper/Lower; Accumulation → Hypertrophy →
  Strength → Overload → Deload). Two main lifts a day, the rest accessories, keeps days
  at about 35–80 minutes.
- 2026-11-17 — **Revamp phase 5 (recipes + macros):** 24 high-protein recipes as content
  files (all 30 g+ protein a serving; macros computed from a USDA per-100 g food table,
  `content/foods.yaml`), cards with a colour tile per meal and the protein up front,
  filters (meal, quick, meal prep, vegetarian, no cooking, good for a cut/maintain/bulk),
  recipe page with a servings stepper (scales amounts, fractions for spoons) and **Add to
  today**. **Macros calculator** (Mifflin-St Jeor × activity; cut −20%, bulk +10%;
  protein 2.2/1.8/2.0 g per kg, capped at the BMI-30 weight; fat 25–30%; adults only;
  lb·ft or kg·cm; optional Navy tape body fat) at the top of Recipes and in the menu.
  **Tracker** (`/macros`): calories ring + protein/carbs/fat rings, Cut/Maintain/Bulk switch
  that re-targets instantly, quick add (kcal worked out from macros when left empty),
  "Again" chips, today's list with remove. **Progress:** week/month/year intake bars with
  the target line and days on target (on target = calories within 10% and 90%+ of
  protein); **Projection** 12/26/52 weeks: weight (and body fat with tape measurements)
  at the target and, once 3+ days are logged in the last two weeks, at the logged
  average, labelled as an estimate and never below BMI 18.5. Macro colours are tokens
  (`--macro-protein/carbs/fat`, checked for colour-blind separation in both themes);
  calories use the ink colour. Guests keep everything on their device and it moves to
  the account on sign-up.
- 2026-11-17 — **Revamp phase 6 (account, admin, polish):** **Account page** (`/account`):
  profile card (initial, email, member since, days trained, plans in progress), plans
  in progress with today's day and progress, recently trained days, today's macros,
  saved programs and exercises, preferences (level and Home/Gym/Hybrid through the
  existing `?level=`/`?env=` cookies, theme through `POST /theme`), **change password**
  while signed in (`POST /account/password`: needs the current password, shares the
  login throttle, bumps `auth_gen` so other devices sign out, keeps this session), sign
  out. **Admin → Coach's Picks** (`/admin/coach-picks`): add by name, reorder, remove,
  edit title/subtitle, reset to the file; edits live in `curated_collections` (key
  `coach-picks`), the content file stays the seed; Home reads them through
  `_coach_picks()` (cached like the library, cleared on admin POSTs). Macros sits under
  Muscle Mixer in the menu. Dark-mode sweep of every page (fixed: the Continue card and
  plain badges). 404 page redone; About mentions recipes and macros. Performance:
  per-request memo of a hub's tracks and of the viewer's trained tracks (program page
  18 → 11 queries, day page 13 → 8), Home's Continue card reuses the program cards
  (24 → 12 queries for someone mid-plan), unused CSS removed.
- 2026-11-18 — **Trust and operations:** Admin → Content sync (dry run + Apply from a
  browser; batched planning reads, background apply, status page, one run at a time,
  failures recorded by exception type only). The 12- and 16-week programs start as
  drafts for Nate to review as admin. **Privacy** and **Terms** pages (plain language,
  linked in the footer and on sign-up, in the sitemap), **Download my data** (JSON of
  the account and every per-viewer collection), **Delete my account** (needs the
  password; removes the account, its data and reset tokens, signs out), **Forget this
  device** for guests. **Error alert emails** to `ALERT_EMAIL`. Backups: Atlas free
  clusters keep a daily snapshot (last four) once Backup is switched on in Atlas —
  Nate's toggle. Draft exercises are reviewed in a Sheet ("Draft Exercise Review",
  a Publish? checkbox per exercise); Claude flips the ticked ones to `published`.
  Nate's review (same day): **192 published, 42 stay drafts** (library 82 → 274). The
  sync page counts ticked drafts as "N now published".
- 2026-11-18 — **Session mode, phase 1:** "Start workout" on program days, sessions and
  Mixer builds ("Log your sets" on exercise pages) → `/train/session`, the logger: one
  card per exercise, a row per set (weight + reps, reps, seconds or minutes by exercise),
  greyed numbers from last time that a blank tick reuses, a rest timer bar (clock time,
  vibrates at zero, +15s / Skip, plus a two-note Web Audio chime for iPhones, which can't
  vibrate: switched on by any tap, speaker button mutes it per phone in `nfg_rest_sound`,
  never played late after the phone was locked through the end; no `navigator.audioSession`
  — the default mixes with music and obeys the silent switch, while "playback" would pause
  the music), screen kept on where the phone allows. Each tick saves
  in the background (forms work without JS). Finish → summary (time, sets, exercises,
  weight lifted); a program-day workout marks the day complete. Home shows "Workout in
  progress"; menu → My workouts (`/train`, history by month, delete). One workout at a
  time (a page offers Resume or Save-and-start). Guests too, moved to the account on
  sign-in; covered by export, delete account and Forget this device; `/train` is in
  robots.txt. Decisions: rest by role when the source has none (main 2 min, isolation
  90s, secondary 60s, core/holds 45s, stretches 15s); lb default; bottom nav unchanged.
- 2026-11-18 — **Session mode, phase 2:** My workouts has tabs (Workouts · History ·
  Saved). Saved workouts: **Save** next to Start on session / Mixer pages, **Save as
  workout** on any finished workout, **New workout**; the editor renames, reorders
  (up/down), removes and edits sets / reps / rest (rest from a fixed list); Start runs
  it like any other workout and stamps "last done". **Start an empty workout**, then
  **Add exercise** (search, muscle chips, Home/Hybrid/Gym, "Logged recently").
  Mid-workout **Swap** ("Good swaps" first) and **Remove exercise** (only before a set
  is logged). Exercise pages: **Add to workout** (in progress, a saved one, or new).
  The Saved tab lists saved exercises and programs (the "Saved page in the menu" item).
  Nate (same day): **bottom nav is mustard** like the Join pill (`--bottom-nav-bg-top` →
  `--bottom-nav-bg`, 90% opaque, dark labels; the active tab is a soft light pill with
  a deep-gold marker, after Nate found the black pill too heavy);
  the rest timer keeps its own dark `--float-*` style. Home's muscle chips are
  `.nfg-mixchip` (they used `.nfg-pick`, the Mixer's outlined chip, and showed a double
  ring).
- 2026-11-18 — **Session mode, phase 3:** exercise pages show "Last time … · best …"
  under the buttons and a **Your history** section (best set, estimated one-rep max,
  a chart of the heaviest set / most reps / longest hold per workout over the last 12,
  and every workout as a table with links). The summary opens with **New best** when a
  workout beats every earlier one, and marks those exercises. Home's mix button says
  "Build a workout" (the Mixer builds one now). Active nav tab: soft light pill (Nate).
- 2026-11-18 — **Sign-in pages and training profile:** sign in, create account, forgot /
  reset password and admin sign-in share one card layout in the app's style (brand mark,
  gold button, show/hide password, typed values kept on errors, "everything you've
  done here comes with you"). New accounts go to **/start**: three skippable questions
  (experience, where you train, goal) that set the level and setting sessions / the
  Mixer / programs use; the goal puts a **For your goal** program first on Home and sets
  the macros calculator's starting goal. Home shows a one-time "Make Qiltsim yours" card
  (× = not now) to visitors who haven't set a level. The account page gains a Goal
  switch. Members' profiles are saved on the account and come back on sign-in.
  Fixed on the way: a picked option in list-style choices (the macros calculator's
  activity list, the new setup page) had its text vanish (same colour as the card).
- 2026-11-18 — **Exercise filters, calmer** (Nate: "cleaner, less crowded"): the filter bar
  is the Filters button (sliders, shows how many filters are on) | Muscles · Equipment ·
  Level. Each chip opens a **dropdown with only that filter** under the bar
  (`data-mode` on `#filterPanel`): Equipment and Level are lists that apply on tap, Muscles
  is a chip grid (colour dot, filled with the group colour when picked) with Clear and the
  live "Show N". The bar stays tappable while a dropdown is open (switch dropdowns, tap the
  same chip or anywhere outside to close). The Filters button opens everything: Muscles and
  Equipment fold into rows showing the current choice, Level / Training at / Sort are
  switches. Nate (same evening): **every view drops down right under the buttons** (the full
  panel was a bottom sheet on phones); when there isn't room, the filter bar first slides up
  to its sticky spot and goes back on close. Same form, field names and count endpoint;
  without JS every chip opens the full panel at `#filterPanel`. Fixed on the way: nothing
  had ever stuck (top bar, filter bar, the exercise page's media column) because
  `html, body{ overflow-x: hidden }` made `<body>` a scroll container; it is now
  `overflow-x: clip`. Bottom nav active tab: warm gray pill, lighter at the top
  (`--bottom-nav-active-top` → `--bottom-nav-active`, cream label, light-gold marker),
  after the light pill read too light.
- 2026-11-18 — **Admin on your own account** (Nate kept forgetting the admin password):
  `ADMIN_EMAILS` lists account emails that get admin when they sign in normally; they keep
  their workouts and progress, see Admin in the menu, and reset a forgotten password by
  email. The username/password admin login stays as a backup (hosted start-up still
  requires `ADMIN_PASSWORD_HASH`). Only list emails that already have an account, since
  sign-up doesn't verify email ownership.
- 2026-11-18 — **Install to home screen + works without signal** (Nate: "a great final
  step while I test"): manifest (name, cream splash, top-bar colour, 192/512/maskable
  icons, shortcuts to My workouts / Exercises / Macros), "Add to home screen" in the menu
  (Android's install prompt; on iPhone a tip: Share → Add to Home Screen; hidden once
  installed), a service worker that keeps pages you've opened for offline use and an
  offline page for the rest. The logger logs sets with no signal ("No signal · 2 sets
  saved on this phone"), keeps them through a reload, and sends them when the phone is
  back online; Finish and the other buttons wait for signal and send waiting sets first.
  Members now stay signed in for 30 days (closing an installed app could end a browser
  session); the backup admin login doesn't.
- 2026-11-24 — **Feedback** (Nate, for v1, to send people a link): `/feedback` with stars
  (optional), a topic (Workouts, Exercises, Programs, Recipes & macros, Something's
  broken, An idea), the message, optional name / email ("for a reply") and "may quote on
  the website (first name only)" for real reviews later. "Send feedback" in the menu,
  "Feedback" in the footer. Each message is saved, emailed to Nate (reply goes to the
  sender) and listed in Admin → Feedback (average rating, 1-5 bars, New / All, Handled).
  Email: Cloudflare Email Routing (free) forwards addresses like feedback@qiltsim.com to
  Nate's Gmail; it only receives, so sending stays on Resend.
- 2026-12-01 — **Speed, first pass** (Nate: pages feel slow, "make it snappier"): measure
  first (`perf.py`, Admin → Speed, Server-Timing; locally pages build in 2–40 ms, so the
  suspect is database round trips Render → Atlas, to confirm from production numbers and the
  Atlas region), then make taps feel instant without a rewrite: fetch-on-hover/press,
  loading bar, press states, shorter page slides (150–190 ms), navigation preload. Kept
  server-rendered Flask for the site; the App Store app comes next as React Native (Expo) on
  a JSON API, not a React rewrite of the website.
- 2026-12-01 — **Nate's batch** (continuous development): blank tick logs the middle of
  the rep range on a first-time exercise (last time still wins); the intake chart's target
  is a key above the chart (the label on the line was crossed by gridlines); Light stays
  light under browser auto-darkening, Auto listed first; **Edit targets** on the macros
  tracker (per goal, "Custom" badge, back to calculated); exercise lists **Popular first**
  (curated list + real use; muscle searches list that muscle's exercises); **top bar**
  refined: 54px, frosted, gold hairline, shadow on scroll, wider-tracked wordmark, round
  search/menu buttons, the member's initial in a gold circle instead of a person icon.
- 2026-12-01 — **App API, part 1** (Claude's pick while Nate tests; Android app track):
  bearer tokens (member + guest, so the app can be tried before signing up), profile,
  exercises list/detail, programs list. Part 2 followed on 2026-12-09.
- 2026-12-10 — **Google Play readiness, server side**: delete the account (or a guest's
  data) and download it from the app, links for the app, a public `/delete-account` page
  (Play's "delete account URL"), and the privacy policy brought up to date: Cloudflare now
  proxies every visit (it said DNS only), jsDelivr is gone since #34, and daily backups
  are kept 30 days (so deletion is complete after 30 days). Waiting on Nate: the backup
  script's 30-day cleanup, his read of the privacy changes, and the Play account type
  (personal: 12 testers × 14 days; organization: D-U-N-S, no tester rule).
- 2026-12-09 — **App API, part 2**: workouts (start from any source, log / undo sets,
  add / remove rows, finish with personal bests, discard, history, one workout, delete),
  an exercise's own history (last time, best, e1RM, chart values), today's macros (targets,
  totals, remaining, entries; add from numbers or a recipe; delete), and sign-up from the
  app with the guest's data brought along. The website's logger steps moved to module
  level in `training_routes.py` so both use one set of rules. Also fixed on the way: food
  servings of "nan"/"inf" are now 1, and website sign-up checks the email's shape. Next:
  the Expo app in `mobile/` (first screens), after Nate's refinement pass.
- 2026-12-22 — **Sessions redesign** (Nate's design Sheet "Qiltsim Sessions Design"): 144
  hand-picked sessions replace the automatic ones, with a new Arms split and new Core and
  Stretching focuses. Every session has a warm-up, main lifts in order, optional secondary
  lifts and swaps (Easier / Same level / Harder, then the closest library matches, so every
  lift has at least two or three). A swap is saved at once for that person, session, level
  and setting; "Reset" undoes them. Levels say what they're for (Form builder / Strength
  and endurance / Strength-focused muscle) and how many reps to leave in the tank; Home's
  cards say exercises and minutes. Page: one card per part, a swap button per row, no
  equipment/level text on rows, no "Session" kicker, Add is chips under Secondary, "More
  options" is gone (swaps do its job); the first lift starts higher even with the warm-up
  line above it. Changed from the Sheet: "each side" added to one-sided moves that lacked
  it (clamshell, donkey kick, fire hydrant, external rotations, leaning and behind-the-back
  raises, Cossack squat, landmine row) and Nordic curls are 4–6 everywhere. 9 new home
  exercises (drafts); Bench Dip is a home move (chair or step). Also fixed: a "2–3 min"
  rest counted as 60 s, timed carries asked for reps.
- 2027-01-02 — **A second lock on Admin** (Nate: "A second lock on your admin account before the
  launch. yes"). `second_lock.py`: after the password, a code from an authenticator app, for
  everything under /admin and for publishing and taking back, on the site and in the app (403
  `lock_code`, then `POST /admin/code`). A browser or a phone is trusted for 30 days; signing in to
  train never asks. One lock for the whole site, so the backup login can't get around it; the
  first time Admin opens after the deploy it asks to set it up. An email says so, and when a
  recovery code is used. Codes by text message cost money and can be stolen with the number; the
  app is free. Lost phone and codes: `ADMIN_LOCK_RESET` in Render.
- 2027-01-01 — **Hold the swap button and drag** (Nate: "people can hold the swap button and
  reorder ... by draging it up or down"). On a session (saved with its swaps in `session_swaps`
  as `order`, so Start, Save and the app have it too) and in the editor of a workout of their
  own, on the site (`static/js/sort.js`, `[data-sort]` + `[data-hold]`) and in the app
  (`components/Sortable.tsx`). Who can't drag has up and down in the swap panel. A lift stays in
  its own list (main or secondary).
- 2027-01-01 — **Train starts with what you built, My Workouts holds everything, favorites for
  workouts too** (Nate saw pictures and picked: hearts "A", Favorites page "B", cards "B", the
  notebook with the dumbbell; "the train page should be Your own at the top ... Then workouts
  below that ... and the Programs under it"). Train: Your Own (workouts and programs, sideways,
  See all), Workouts (the coach's), Programs (one list: the ones they're in, then their goal;
  the filters show and hide without a page load). Cards: tags in the filters' words instead of
  a block per day, which said "Full Body" three times, and a thin strip with the days of a week.
  My Workouts: Progress, Your Own, Favorites (one list, filter pills, Start from the row), with
  the new notebook everywhere. The heart and Share stand beside Start on sessions, the coach's
  workouts and program days; "Save" moved under the exercises as "Make it your own". "Saved" is
  called Favorites everywhere, and Home's row of them holds any kind. A shared link opens in
  the iPhone app from the next build on (`associatedDomains`).
- 2027-01-01 — **Names of workouts get capitals** (Nate: "capitalize both words for things like
  'Full Push'"): sessions, focuses, what they cover, program days. Lists from the programs go
  through `tx.titled`; sentences stay sentences.
- 2027-01-01 — **Admin → People** (`people.py`): who trained, who came back after 1, 2 and 4
  weeks, what they use. Totals from what's saved anyway, without the admins, no names, nothing
  collected for it.
- 2027-01-01 — **The app reports its own crashes, to us and not to a crash service** (found in
  the full check Nate asked for: a screen that broke on a friend's phone told nobody). Our own
  endpoint and email instead of Sentry or the like: no extra company in the privacy page, no
  SDK in the app, nothing about who. The app's tests also run on GitHub now (`app` in ci.yml).
- 2027-01-01 — **All 377 exercise pictures looked at one by one and drawn again** (Nate: "look at
  them one at a time and clean up and make improvements on the detail of those images and things
  like size"). Detail: his hair fades out instead of being a cap, soft lines between his muscles
  (chest, abs, shoulders, arms), lips and brows, an EZ bar with its bends, a rope that hangs in
  a V, an air bike with arms. Size: the camera is around the person and no longer around the mat
  (a mat thins out at the edge), and comes closer to who lies down; page pictures 800 x 1000,
  because a phone shows them at three dots a point. Wrong before: bent knees in pike push-ups and
  downward dog, a bar through a mouth, a bar behind the shins, abs painted on shorts, skin
  through the shorts, hands beside the wall, shoes cut off, and Thread the Needle with the wrong
  shoulder down (also in its moving picture: `poses/floor.py`). All in `tools/figures/sketch/`
  (`second_look.py`, `pencil.py`, `world.py`). `alpha_quality` stays at 90: at 50 a mat that
  thins out had stripes on a dark card. 17.9 MB in all (was 15.0), 18 KB a card, 30 KB a page.
- 2027-01-01 — **One robot was most of the Render bill, and the server got steadier** (Nate: "how
  much i paid for render went up … fundamental changes we need to make to improve speed,
  reliability while making sure we are not being wasteful"). Render's own numbers: 54,924
  requests in twelve hours and 3.5 GB on January 1 alone; the log: a crawler of an AI company
  reading `/workouts/mix?...` twice a second, all day. Done: `robots.py`; base.html's 31 KB of
  scripts in one cached file; the 404 page compressed (scanners: 50 KB each); the stylesheet
  only downloaded again when it changed. Also found on the way: the server couldn't start
  without the database (`startup.py`), gunicorn hung up before Render did, a database outage
  would have shown Render's error page, and a broken admin address was a 500. gunicorn 22 →
  26.2, no compiler in the image, and CI now starts the image it builds. A bigger Render plan
  isn't needed: pages take 5 to 25 ms, memory 60 to 75 %, processor 10 %.
- 2027-01-01 — **Shared links have a picture, and there's a Share button** (Nate, of three pictures:
  "A looks best for when someone shares qiltsim the pages color"; then "will put a share app link
  somewhere? maybe in the hamburger menu?"). A workout of his, a program, an exercise and a recipe
  each have their own in the page's color; the rest show "What are we training today?". Share
  Qiltsim is in the menu, and a share icon sits beside the heart (on his workouts beside his note),
  on the website and in the app. All of them share the website's address: it opens on any phone,
  with or without the app. On a phone Save is only the heart now, like in the app.
- 2027-01-01 — **Programs is now Train: his own workouts, Build, and programs as posters** (Nate: "I
  want to basically publish new workouts that i tried or something and give them a random name and
  I can put them in coaches picks"; "maybe it can say something like Build and the would be prompted
  with Workout or Program"; of the pictures: "I like A it looks good"). One page for one day and for
  weeks, not a fifth tab: the coach's workouts slide on top, then the programs as colored posters
  with their week in the days' own colors and someone doing an exercise. Build asks: a workout, a
  program, or "No idea? Tap muscles and we build it" (the Mixer). A workout's name box has "Surprise
  me" (two-word names, `random_name`). Coach's Picks on Home are his workouts; the exercises that
  were there are "Coach's staples" on the Exercises page. Free for everyone for now; an "Only for
  Plus" switch comes with the paid version: the newest workout free, older ones in it, and nothing
  that's free today moves behind it.
- 2027-01-01 — **New passwords can't be the ones people try first** (Nate: "I don't know if we have
  password requirements for users ... so they are able to create an good password"). Until now only
  a length of 8 was asked. Still 8 (the US standard asks 15 when there's no second step, which
  would cost sign-ups here; 15 is what we call strong), and now also: not on a list of the 20,000
  most used ones, not such a word with a number on the end, not their own name or email, not keys
  in a row. No "one capital, one symbol" rule on purpose, the standard forbids it. Under the box a
  bar and a line say how good it is while it's typed. Rules: `passwords.py`, `static/js/password.js`,
  `mobile/src/lib/password.ts`, one file of cases for all three (`tests/password_cases.json`).
  Old passwords keep working; the rules apply on joining, resetting and changing.
- 2027-01-01 — **Honey instead of lemon yellow** (Nate: "i feel like that might be improvable",
  then of the pictures: "I like the more honey a little more"). Light: tops `#ffcf76`, buttons
  `#ffb427`, the bottom bar `#ffd17a` to `#ffbc42`. Dark: tops `#4a2c0b`, buttons `#ffb53a`, its
  own slightly deeper bar. The icons are `#ffb42e`. Charts, the body picture on Progress, badges
  and small gold text moved with it, each checked for contrast (a chart's line on white went from
  2.95 to 3.37). Where it's set: `--gold-*`, `--wash-*`, `--app-accent*`, `--bottom-nav-*`,
  `--sets-*` and `--chart*` in app.css; `WASH_GOLD` (app.py), `THEME_COLOR` (pwa.py); the app's
  `theme.ts` (`BAR_GOLD`, `topColor`) and `app.json`; `make_icons.py`. The App Store pictures and
  the Play banner were made again in the new look. The app's icon and opening screen only change
  with the next build (1.0.0). Also: the way back sits right above the name on every page (it
  slid under the small line on program days, whose blocks stand closer together).
- 2027-01-01 — **A new look: "Color of the day"** (Nate: "mostly around the navbar and headers ...
  the font ... the background color for light mode"; of three ideas he took C: "it looks amazing").
  Headings in Gabarito, text in Figtree, the light page is white. A page's top (the bar, its name
  and what belongs to it) is one block of color, round at the bottom: blue on Home when Pull is
  next, red on a chest exercise, gold where the page isn't about one thing. Past it the bar goes
  plain, so a gold top and the gold bottom bar are never both in the way while reading. "Next for
  you", the recipe's card and the account's card lost their boxes: they are the top. Small gray
  capitals above titles are gone everywhere. The bottom bar didn't change. The Exercises search
  says "Search exercises", without the count. Site and app in one round. He may still pick another
  font: three places (see "The colored top").
- 2026-12-30 — **The free database: space runs out first, not traffic** (our own list, "before a
  public launch"). Measured on a made-up member with four months of training and food: about
  1.5 MB a week travels for someone who trains three times and logs five foods a day (of 10 GB:
  thousands of people), and about 1.5 MB is kept for a year of it (of 512 MB: some 300 such
  people). Nothing was trimmed: every read already has a limit and asks only for its fields. Next
  step when the email comes: Atlas Flex, 5 GB and no traffic limit, $8 to $30 a month. The three
  workers' own "are you there?" calls to the database now go every 30 seconds instead of 10.
- 2026-12-30 — **First iPhone build, 0.4.0 (1), is at Apple** (Nate ran it himself). The app's number
  there is in `mobile/eas.json` (`ascAppId`), so a next build finds it without asking. The key Expo
  keeps for sending builds is App Manager, not Admin. Sign in with Apple is switched on in Render.
- 2026-12-30 — **Build your own program, on both** (Nate saw a picture first: "Yes, build it").
  Programs opens with "Build your own": a goal (muscle, strength, fat loss), 4, 8 or 12 weeks, and
  for each day one of our sessions, a saved workout, a mix, picked exercises or rest. Qiltsim
  plans the rest with the numbers in `content/PROGRAMS.md`: the first two big lifts of a day are its
  main lifts, sets go up and reps down over the weeks, the last week is easy (in twelve weeks the
  sixth too). Own workouts keep their own sets and reps, body weight and core keep their reps.
  "Sets a week" counts per muscle (Legs is the average of quads and hamstrings), so it can be held
  against 6 to 20; My progress counts every set in an area, so its numbers are higher. Changing a
  program halfway starts in the week they're in. While it's being built it's in the address (the
  app keeps it on the phone): nothing is saved until the button. Free while it's tested, part of
  the paid version later.
- 2026-12-29 — **Uploads off the disk**, so a push no longer takes the site down (our own list,
  "before a public launch"; done while Apple keeps his account on Pending). None of the 414
  public pages used a picture from the disk. In the database instead of a storage service: they're
  few and small, and it needs no new account or key. Live as #71 on Dec 30; he copied the one
  old picture over (Admin → Uploads) and deletes the disk at Render, so `disk:` left
  `render.yaml`.
- 2026-12-29 — **iPhone builds go out through TestFlight** (Nate joined Apple's program the same
  day): profile `testflight` in `mobile/eas.json`, on the `preview` channel so one app update
  reaches the testers on both phones. He runs the first one himself: it asks for his Apple
  password. `expo-apple-authentication` has phone code for the iPhone only, so Android stays on
  0.4.0 without a new install.
- 2026-12-29 — **Continue with Apple, on both** (Nate: "swipe good and i'll be joining apple
  developer while you do this"): next to Google on Join, Sign in, the app's first screen and
  the account page. App Store guideline 4.8 asks for it because Google is there. Built against a
  stand-in; hidden until his four settings are in Render, and the iPhone's own window can only
  be tried in a real build. Google moved to the same shared rules without changing. An account
  without a password is now deleted by typing the username, not the email (a hidden Apple
  address is a row of random letters; the email still works for older apps). Apple comes first
  on an iPhone, iPad or Mac, Google elsewhere. New package: `cryptography`, loaded only when
  someone uses Apple.
- 2026-12-29 — **Swiping pages died on his iPad mini** ("on my phone its perfect ... it simply
  doesn't work on my ipad"): on iOS a gesture that only watches never gets `onFinalize` when a
  list takes the touch, only `onTouchesCancelled`, so after one slide of a row the pages thought
  a finger was still on it. Would have hit iPhones too. Also, how far a slow swipe has to go is
  capped at a phone's width. Recreated in the browser (old code without `onFinalize` fails the
  same way), not run on an iPad by Claude. The seven App Store pictures are approved ("i love it").
- 2026-12-29 — **Apple's $99 a year is fine** (Nate: "1 Yes"); he tries the app on his iPad with
  Expo Go first. He asked for the to-dos to be apart from the documentation, by importance, with
  the steps, and for one or two tasks after each round ("it gets overwhelming"): they're in the
  Claude Doc "Qiltsim: to-do" now, everything else in "Qiltsim: status and test plan". Quick
  questions are welcome. App Store answers: Claude Doc "Qiltsim: App Store answers", pictures in
  `mobile/store/iphone/`. The 8-Week Challenge says "drink water through the
  day" now instead of 3–6 L: no source for it, and 6 L is too much for many.
- 2026-12-29 — **iPhone first.** Nate: "i do prioritize that and also i noticed that a majority
  of people are on iphone so it might make more sense to do apple first". Google's way has a
  D-U-N-S number or 12 testers for 14 days in front of it, Apple's has neither for an individual;
  it costs $99 a year (not paid yet). The free part is built: **/sources, "Where our numbers come
  from"**, on both (Apple rejects health numbers without their sources, guideline 1.4.1), linked
  from Macros, the calculator, About, Terms, the account page and every program; one pop-up
  after another works on an iPhone (`Modal.tsx`); its number keys can be closed; "Get the update"
  doesn't open Google Play there; the encryption question is answered and the unused Face ID text
  is gone. Checked in the generated iPhone project, not on an iPhone yet. After the $99: Sign in
  with Apple next to Google (guideline 4.8), TestFlight, the store page.
- 2026-12-28 — **One search over everything, in the app too**, and back in its top bar (it left on
  Dec 27 until there was one that covers everything). It answers while they type and with no
  signal. The website's search got the same rule, because it missed plain things: "chest
  workout", "leg day", "stretching", "weight loss", "programs", "dumbell" found nothing or the
  wrong thing (a program had to have the exact phrase). Sessions are in it now, the kind that
  fits best comes first, and beside others exercises show two rows with "All 44". Same look as
  the website's page had. 3,000 random searches over the real library gave the same answers on
  both. A word has to start a word now, in every exercise search ("weight" isn't
  "bodyweight", "loss" isn't "close"), or name a muscle ("abs at home"). On a narrow phone the
  app's top bar shows the mark without the name when there's a Back button.
- 2026-12-27 — **Macros that adjust themselves, on both** (Nate, Dec 26: "yes, i think so as
  long as you think you can build these out with no bloat or errors"): a card under the rings
  when the scale says the calories are off ("Time for 1,860 kcal a day?", what the weight did,
  what was expected), with Use and Keep; it never changes anything by itself. Only there when
  there's something to decide; otherwise one line under the weight chart. The rule is
  `calorie_check.py`: a line through the weigh-ins of eight weeks with what was eaten taken out,
  mixed with the formula by how sure it is; at least 4 weigh-ins over 2 weeks, 200 kcal of burn
  at a time, nothing under 100 kcal. Tuned on made-up people so it stays quiet: those the
  formula fits are rarely asked anything, someone 320 kcal off is within about 100 after twelve
  weeks. Days that weren't logged count as on target, and the card says so. Targets set by hand
  are left alone, the calorie floors stay, and nobody who's cutting near BMI 18.5 is sent lower.
  Free while it's tested; planned as part of the paid version later (ads doc).
- 2026-12-27 — **What Nate found with the app on his phone** (the first real build): sideways
  rows didn't move and a scroll down turned the page. The cause was `react-native-pager-view`
  (Compose on Android now): it takes a drag before the lists in it do, and has no setting for
  it; a browser never showed it. The tabs are our own now (`SwipeTabs.tsx`, gesture-handler +
  reanimated): a swipe is 22 points across before 11 down, whatever scrolls comes first, a
  third of the screen or a flick turns the page, and both libraries are gone. Same numbers for
  the back swipe. Charts kept the page from scrolling under the finger too: fixed. The
  website's menu is in the app (About and feedback are pages there now, `POST /api/v1/feedback`
  writes to the same list), and search left the top bar until there's one that covers
  everything. In a workout the picture of an exercise opens its page, on the open card the name
  too, and back is the same card with what was typed (app and site; on the site
  `sessionStorage` where the browser didn't keep the page). Targets end with "Use these
  targets". **Tap Protein, Carbs or Fat on the rings and type the grams** (Recipes, Macros and
  the app's account): `MacroLog.tsx`, `static/js/macro-add.js`; logged in place, Undo for 8
  seconds. Fixes reach the app by themselves from 0.4.0 on (`expo-updates`, channel `preview`;
  the privacy page names Expo). Samsung Internet recolours dark pages itself, whatever the
  page says: Settings → Labs → Use website dark theme.
- 2026-12-26 — **Continue with Google, on both** (Nate: "you can definitely add google sign up
  and sign in"): a button on Join, Sign in and the app's first screen, "Connect" on the
  account page. Built and tested against a stand-in; waits for his two keys in Render. The
  first real Android build worked the same evening (Expo project id in `mobile/app.json`);
  the app is 0.3.0, the button needs a new build.
- 2026-12-26 — **Weights that adjust themselves, on both** (Nate: "yes, i think so as long as
  you think you can build these out with no bloat or errors"): one line under "Last time" and
  the gray weight ("Go up to 140 lb: you got every rep last time."), from `progression.py`.
  Free for everyone while it's tested; planned as part of the paid version later (ads doc).
  No new settings, database fields people see, or requests.
- 2026-12-26 — **Ten new programs, and all of them in the app** (Nate: "4 or 5 geared towards
  weight loss, about 3 gaining muscle and 3 recomposition", one of each at home, "a varying
  time in terms of weeks"). The app showed only the 8 Week Challenge because the 12- and
  16-week ones were drafts, visible to an admin alone; they're published now. New: Lift and
  Walk (16 weeks), 30-Minute Fat Loss (6), Home Fat Loss (7), The Strong Cut (10), Muscle for
  Beginners (10), Power and Size (12), Home Muscle (9), Glutes and Legs (12), Home Recomp (10),
  Strong and Fit (14). Brisk Walk and Outdoor Run went from draft to published with them. The
  numbers come from studies listed in `content/PROGRAMS.md`. Programs is grouped by goal, theirs
  first, with chips (Lose fat, Build muscle, Both, At home); Home keeps to six. Supersets and
  circuits are real now: the workout goes from one exercise to the next by itself.
- 2026-12-26 — **A personal Home, on both** (Nate said yes to a picture of it): for someone
  who trains here, one card first with what's next, Start and the week (Monday to Sunday).
  In a program that's today's day; without one, the kind of day trained longest ago. Its
  rules are in `backend/next_up.py` and again in `mobile/src/lib/next.ts`, so the phone is
  right with no signal too: **change both; `tests/next_up_cases.json` tests both**. A finished
  workout counts as push, pull or lower by the sets done for its main muscles (3; 4 for lower,
  so deadlifts on a pull day aren't leg day). When push, pull and lower are all from today or
  yesterday it suggests arms, core or stretching. A program that's been quiet for two weeks
  gives way once they train on their own. The session cards say how long ago ("43 min / 3
  days ago"). A program day ticked without logging now keeps the viewer's own date
  (`local_date`) and counts for the week. It replaces "Continue training"; new visitors see
  Home as it was. `GET /api/v1/sessions` and `/programs` send what the app needs.
- 2026-12-26 — **Levels, and 52 harder exercises** (Nate: "there are a lot more beginner
  workouts as opposed to intermediate and advanced"). He was right: 223 of 325 were Beginner
  (69%) and 19 Advanced, with no Advanced one at all for biceps, glutes, calves, forearms or
  mobility, so an Advanced workout from the Mixer was 16–23% Advanced exercises. A level now
  has a written rule (`content/README.md`, "Which level"); by it 13 went from Beginner to
  Intermediate (bent-over dumbbell row, standing shoulder press, leaning raises, spider curl…)
  and 52 new ones were written: 21 Intermediate, 31 Advanced, published once Nate had read
  them ("They all look good"; 365 of 377 are published, each with a YouTube demo). Now 377: 56% / 31% / 13%, every muscle group has all three, and the Mixer's Advanced
  workouts are 32–43% Advanced. His sessions keep their exercises; the new ones are offered
  there as swaps, mostly Harder. Poses in `tools/figures/poses/harder.py`. Sissy squat, reverse
  Nordic curl, Copenhagen plank and Turkish get-up are usually called Advanced, but his
  Intermediate sessions use them, so they stay Intermediate. The Mixer also counts
  a chin-up as a pull-up on a back day (at most three of a kind).
- 2026-12-26 — **Progress, the first tab of My workouts, on both** (Nate saw a picture of it
  and said to go on): a month of trained days (tap one for its workout) with weeks in a row,
  the body coloured by sets per muscle over 7 days or a week's worth of 4, what wasn't trained
  (opens the Mixer with it picked), the latest personal best of every exercise with what it
  gained, the last three workouts. `progress.py` does the sums for the website and
  `GET /api/v1/progress`. A set counts in full for the muscles an exercise works and half for
  the ones that help. The History tab is gone: every finished workout is one tap further, and
  the bottom bar stays as it is. Dates on workouts read "Sat Dec 26" like everywhere else.
  In the app, "Log your sets" on an exercise now starts with no signal too.
- 2026-12-26 — **The top bar stays, everywhere in the app** (Nate: "the top navbar with the
  name and menu bar is only visible on home it should always be visible"): one `TopBar.tsx`
  above every page, with Back when the page isn't a tab, the mark (goes Home), search, My
  workouts and the account. It isn't on the welcome page. A page's own title and buttons sit
  on the page (`Title`), so Expo's headers are off. Also: Macros in the app has weight and
  projection in place, like the site (`Progress.tsx`); every sketch redrawn after a look at
  all 325 at full size (handles on cables, bands that go round something, nothing cut off at
  the edge, no dark holes in coloured leggings). Nate's list got ads and a paid version, to
  be researched first.
- 2026-12-26 — **Exercise pictures are coloured pencil sketches** (Nate: "not fully sold on
  the design for the workouts", then of four styles "I like A the most"). `tools/figures/sketch`
  draws the poses there already are on the full MakeHuman body: clothes, shoes, hair, hands
  that close on what they hold, equipment with rims and rounded edges, light and shadow, then
  pencil strokes along the muscles. 325 redrawn, checked one by one and cleaned up in three
  rounds. About 16 KB on a card and 23 KB on the page, and only what's on the screen loads.
  The exercise page starts with the sketch, Watch goes to the moving figure (still the flat
  one), then the muscles. The flat pictures stay as the backup, one setting away. The app got
  the last two things only the website had: letters to jump to in A–Z, and Steps, Cues,
  Mistakes and Safety behind "?" on the picture (they were folded in at the bottom).
- 2026-12-25 — **The app's pages are the website's pages** (Nate: "the app and the website are
  not fully the same, for one exercises page is completely different"): every page of both
  photographed side by side and closed one by one. Exercises is the website's landing now
  (search, filters, muscles, New in the library, Equipment, Level, A–Z) and every list is its
  own page, `/browse`, so back works; no more endless list. Pictures of the exercises come
  from the website and stay on the phone. The same
  went for Home (greeting, Set up, Coach's Plans, saved), exercise pages (last time and best on
  top, More like this), sessions, the Mixer and program days (one numbered list, `Rows`), the
  program page, the workout in progress, recipes and the account. What still differs on
  purpose or waits is in `claude/qiltsim-todo.md`. The bar's dark tile hangs on the pager's
  own position, so it goes with the finger and doesn't wait for a page to draw. New fields
  only (`like`, `about`, `names`, `days`, `amount`/`item`, `for_you`, `/me?days=1`):
  the app copes without them until the server has them.
- 2026-12-25 — **Home shows every session at once** (Nate picked idea A from a picture): six
  cards, two in a row, and the Muscle Mixer on one line that scrolls ("Tap the body" opens the
  Mixer; Build shows once something is picked). Colour cards got more shade in light mode
  (`--tint-split` 32%, `--tint-group` 31%, `--tint-meal` 36%). Site and app.
- 2026-12-25 — **Swiping in the app, like the site** (Nate): between the four tabs (the pages
  follow the finger, the other tabs load one by one after the first) and right-swipe to go
  back on every other page (`SwipeBack.tsx`, the site's distances). Sideways lists, pictures
  and charts keep their own swipe (`OwnSwipe`). The bar's buttons are keyed by name: the
  route's key changes when a tab loads, which lost a tap under way. New packages:
  react-native-pager-view, react-native-tab-view. Checked in a browser build; the pager on a
  phone is the native one, to feel there.
- 2026-12-25 — **Shorter tops, on the site and in the app** (Nate: "the stuff at the top is
  taking so much space"; approved from pictures). A session's title is the button for its
  focus (`ui.pick`), "Beginner · Gym" is one button for level and place (`ui.setup_pick`,
  the app's `SetupButton`), on Home, sessions, the Mixer and a started program; a
  program's first visit keeps both rows, that's the one question there. The line that said
  what a level is for ("Form builder") is gone, also from the API. Picks redraw the page in
  place and the pop-up stays open. Searching "chick" keeps the chicken shown while typing.
- 2026-12-25 — **Ready for the first Android build** (`mobile/eas.json`, steps in
  `mobile/README.md`): `preview` is an APK installed from a link, so testing on a phone
  doesn't wait for Google Play. Permissions the app never uses are blocked in `app.json`.
- 2026-12-25 — **Database driver**: pymongo 4.20.3, dnspython 2.9.2 (security fixes, #54).
- 2026-12-24 — **Look a food up** (Nate: yes), on the site and in the app; the camera reads
  barcodes in the app only. `foods.py`: names from USDA FoodData Central (public domain;
  needs `USDA_API_KEY` in Render, free), barcodes from Open Food Facts (no key; Open
  Database License: name it, link it, keep it apart), then USDA's brands. Both lists hold
  numbers that can't be right (a yogurt with 167 g of macros in 100 g): `_per` drops them.
  Both have limits for the whole site, so answers are kept a month (`food_lookups`, no trace
  of who asked), nothing is looked up while someone types, one person gets 30 new questions
  in 5 minutes, and at most 3 of a worker's threads ever wait for them. A looked-up food is
  logged as plain numbers, so it works with no signal and with "add again" like any other.
  Searched live with the key: USDA has 666 kinds of "egg" and sends Egg Benedict first, a
  boiled one isn't in its first 50, so no order of ours can find it. `food_basics.py` is our
  own list of 174 everyday foods (USDA's numbers, one line each, the likelier food first) and
  comes before their answer; it also answers when they can't. A food people miss: add a line
  there and run `python mobile/scripts/make_foods.py`. A new order of their answers needs a new key prefix in `_named`, or people see the
  old one for a month.
  The sums are written twice and must agree: `nutrition.helping`, `mobile/src/lib/foods.ts`.
- 2026-12-24 — **"Recipes" is the fourth tab on both** (Nate's call; the app said Food): recipes
  with today's rings on top, the tracker ("Macros") one tap away, as on the site.
- 2026-12-24 — **Everyday foods while typing** (Nate: yes): the app has the 174 foods on the
  phone (`mobile/src/art/foods.ts`, written by `mobile/scripts/make_foods.py`; a test says when
  to run it), so they show at once and with no signal. The site asks its own server
  (`/macros/find?typing=1`, `static/js/foods.js`). `foods.everyday` and `lib/everyday.ts` must
  agree: 2,995 random searches gave the same answers. Nobody outside is asked while typing.
- 2026-12-24 — **First look at the app on Nate's phone**, and the app beside the site, screen by
  screen. Only a phone showed it: the bar's gold was 14 px short (React Native's `100%` leaves
  out the padding) and the keyboard covers low boxes on new Androids (`KeyboardRoom`); the
  rules are in `mobile/README.md`. Food in the app has the site's rings (`Rings.tsx`) and a
  Scan button where "Recipes" stood twice; programs and recipes look like the site's. On the
  site: "days trained" counts logged workouts too (`_days_trained`), logged workouts show
  their date like the app. 1,300 pages crawled as guest and as member: no dead links.
- 2026-12-24 — **Packages with known holes updated**: Flask, Werkzeug (a crafted form could use
  up the memory), Jinja2, Pillow, Brotli, python-dotenv; uploads only open as PNG, JPEG, GIF
  or WebP. `pip-audit -r backend/requirements.txt` shows what's left: pymongo and dnspython,
  which talk to the database and get a round of their own (none of theirs reaches us today).
- 2026-12-24 — **Hearts on recipes** (Nate: yes): the same `favorites` as exercises; a
  "Saved" filter shows once there's one. **Weekly weigh-in reminder** (Nate: "maybe as long
  as the feature isn't bloated or you can hide it in settings"): one switch in the app's
  Account, off by default, a day to pick, 8 in the morning, made on the phone.
- 2026-12-24 — **The last gaps between the site and the app.** Food and weight are logged
  with no signal and sent when it's back; what was eaten lately can be added again with a
  tap (the site had this); a line that came from a recipe opens it. Home has the Coach's
  Picks, a program says how it works and can be started over ("Start over", also the site's
  words now). Password and data download open the website: too rare for screens of their
  own. "New in the library" stays the site's: the app sorts by newest. A Food tab left open
  overnight still showed yesterday; it changes with the day now. 100 new guests an hour per
  network instead of 20, so a gym's Wi-Fi doesn't run into it.
- 2026-12-24 — **Weight and progress, on the site and in the app** (last on the "App vs
  website" list, with the chart of each exercise). The site let people log a weight and
  never showed it again, only a projection. Now both have a Weight view: every weigh-in as
  a dot and a trend line through them (`macros.weight_trend`: a tenth of the way to the new
  weight per day since the last), "Down 5.8 lb in 88 days, about 0.5 lb a week" (one
  sentence written by the server, `nutrition.weight_moved`), log, and take one out. Targets
  follow the latest weigh-in, also after one is taken out. The app draws its charts itself
  (`components/Chart.tsx` on react-native-svg, sums in `lib/chart.ts`): one readout line
  above the chart says what's under the finger. The website's charts no longer blow up
  their words on a wide screen, and hardly any change looks like hardly any change.
- 2026-12-24 — **Find a recipe** (Nate: sort recipes "to easily find the highest protein or
  lowest calories"). Search by name or ingredient, seven sorts (most protein, most protein
  per calorie, fewest or most calories, fewest carbs, least fat, quickest), a meal, a tag
  or a goal, and, once someone has targets, "Fits the 500 kcal left today". The big number
  on a card is what the list is sorted by. The rules live three times and must agree:
  `recipes_content.pick/matches` (the page as it loads, and with no JavaScript),
  `static/js/recipes.js` (as you tap) and `mobile/src/lib/recipes.ts`.
- 2026-12-24 — **Cardio and Mobility cards** got real figures (a runner, a lunge with a
  reach) in the style Nate approved: they were still the small old ones.
- 2026-12-24 — **Filters in the app, and one search everywhere.** The app's Exercises tab
  and its picker have the website's filters (equipment, level, where, sort, several
  muscles), worked out on the phone. Checked against the website's answers for 200 random
  filter mixes and 38 searches: the same exercises in the same order. That check showed the
  website found nothing for "push up", "pushup" or "machine row" (it looked for the exact
  phrase): `popularity.matches` now serves browse, search and the picker.
- 2026-12-24 — **Saving in the app** (first on the "App vs website" list): My workouts
  (Workouts / History / Saved, from the button at the top of Home; still no fifth tab), a
  heart on exercises and programs, "Save" on a session, Mixer workout, program day and
  finished workout, building and editing a workout, starting an empty one, and adding or
  taking out an exercise while training. Two choices differ from the website's pages on
  purpose: the picker ticks several exercises before adding them, and the editor changes
  nothing until Save (it asks before throwing changes away).
- 2026-12-23 — **Cleaner exercise pictures, women for the lower body, and they move** (Nate:
  "a little more abstraction and cleaner design", some "look bad" (the assisted dip), "yes i
  want women for the lower body exercise", "then the moving cartoon of course do your
  thing"). `tools/figures` was rebuilt: every limb is one smooth blob with a few shapes on
  it, so nothing can overlap wrongly, and it no longer needs Blender. The same drawing moves
  at the top of the exercise's page, on the site and in the app; the cartoon figure and its
  2,500 lines are gone, and How to do it is only the cards, so it takes less room.
- 2026-12-23 — **More shade, pictures that follow light and dark, a new How to do it**
  (Nate: "the colors barely show", "some parts don't change", "small slide through cards...
  more rectangular"): tints doubled in light and added in dark; the dark exercise pictures
  are gone from the pages; three tall frames became one 220 px panel with a figure that
  moves and a card per step (the old Movement card skipped steps: the bench press never
  said "lower it"). Agents: work stays in one session unless parts are big and independent
  (e.g. content batches) or a large change needs a fresh review.
- 2026-12-23 — **Exercise pictures in the muscle map's style** (Nate: the cartoon figures on
  the cards were "cartonish and cheap... exactly what i didn't lke"; wants the muscle map's
  figure "doing the exedcise", same palette). A 3D render was turned down as "too 3d"; flat
  gray muscle shapes with gaps, solid colour for the working muscle, was what he meant. The
  first 11 had too many small shapes and hands that held things wrong; he wants them "a
  little more abstract" so that there are "no visible errors": one solid body, few big
  shapes, wrists in line, and now all 325 exercises plus Cardio and Mobility.
- 2026-12-23 — **The app looks like the site** (Nate: "it looks different now... we will end up
  with a 1 to 1 with the web app right"): gold bar, dark selectors, muscle group cards,
  exercise page with the two-colour muscle map and How to do it, coloured programs and
  recipes, "Log your sets" on an exercise. To compare the
  two, screenshot the same screens side by side at 390 px.
- 2026-12-23 — **Swap mid-workout in the app** (`POST /workout/swap`): each exercise of the
  workout carries up to 8 `swaps` with all the phone needs, so it works with no signal. A
  swap is an op in `outbox.ts` like a tick, named by the phone (`new_key`) so later sets can
  follow it; order matters (sets done before it stay with the old exercise). One rule for
  site and app: `training_routes.swap_exercise` / `swap_choices`. It's for this workout only
  (saving a swap for next time is on the session page).
- 2026-12-23 — **New gold on the bottom bar, no page dots, Muscle Mixer in the app** (Nate:
  "implement it and if i like it we can keep it"): same floating shape, `--bottom-nav-*`
  hold its colours; swiping between pages stays. The app's Mixer (`src/app/mix.tsx`, a card
  under the sessions on Home) reads `GET /api/v1/mix`, which builds with the page's own
  `build_mix`. A tap on the body picks the nearest muscle within a thumb's width
  (`groupAt` in `src/lib/figure.ts`), so thin ones can be hit. Fixed on the way: Full Body
  in the Mixer gave one exercise at the gym and none at home; it now takes one lift per
  movement (`_full_body_mix`), on the site too.
- 2026-12-23 — **Light look A, on the site and in the app** (Nate: "Lets go with A"): light
  gray page, white cards, session and muscle cards with a breath of their own colour, the
  brighter gold; the site's icons are the mark on gold, like the app's. The bottom bar is
  unchanged. Also his: the 39 session exercises are published (313 of 325), and the Play
  banner is softer. Registering his business is on his list, not urgent.
- 2026-12-23 — **Google Play answers drafted** (Claude Doc "Qiltsim: Google Play answers"):
  store text, Data safety, the other declarations, icon and feature graphic
  (`mobile/store/`). The description must keep the "not a medical device" sentence (Google's
  health apps rule), the audience is 18+, and the app declares Activity and Fitness plus
  Nutrition and Weight Management. Health apps may need an organization account; Nate decides.
- 2026-12-23 — **Nate's list, the dark look, and the app's floating bar.** Empty rep boxes
  show the range, the middle appears on a tick. The Mixer leans on level (`MIX_FIT`:
  Advanced moves only at Advanced, popular lifts first, more picks for one small muscle,
  5–8 exercises); Home has a level switch next to the setting, both redraw the card in
  place, and `/workouts/mix/preview` shows the workout as muscles are tapped. A workout's
  title links to its page. Approved: the dark half of the new look (built) and the top bar;
  light is redone on the canvas and waits for his pick. Not wanted: a History tab, or any
  change to the floating bottom bar. The phone app's bar floats too, with four tabs;
  History is a button on Home.
- 2026-12-22 — **The phone app, phase 2** (Nate: "let's keep going forward"): Programs
  (setup, weeks, days, tick or train a day), Food (calories and macros left, add food,
  recipes for 1–8 servings, the calculator and targets by hand), workouts that start, log
  and finish with no signal, an optional alert when rest ends on a locked phone, and a
  "Time to update" screen for versions too old. Five tabs now (Home, Exercises, Programs,
  Food, History), in the website's order; Account moved to the icon on Home. Decided:
  a workout started offline stays on the phone until it's finished (then it's sent whole),
  the rest alert asks once under the first timer and stays off otherwise, and food needs
  signal for now. Fixed from phase 1: opening the app could drop sets not sent yet.
- 2026-12-22 — **Outage: the site ran out of database** (Nate: slow, then "service
  unavailable"). Cause: every worker downloaded the whole exercise library (0.6 MB) again
  each minute, admin pages up to 4 times per view, "All exercises" on every view. The free
  Atlas plan allows 10 GB out per 7 days, then slows the connection down (most likely what
  happened: each big read took a steady 5.4 s while small ones stayed at 3 ms; to confirm
  in Atlas → Metrics → Network). With one request per worker, three waiting pages stopped
  everything, the health check included, so Render took the site down. Fix: the library
  is downloaded once and only again when a tiny check says it changed
  (`library_cache.py`), nobody waits for that check, the copy in memory survives a
  database that's down, lists ask the database only for ids, replies are compressed
  (about a fifth of the size), 8 threads per worker. Recreated here with a 5.4 s database:
  before, pages took 43–60 s and the health check failed; after, 13 ms.
- 2026-12-22 — **App API, part 3, and the app's first version** (Nate: "full autonomy ...
  for phase 1"): Expo app in `mobile/` with welcome (guest first), Home, sessions with
  swaps, exercises (search, muscle filter, how-to, your history), the workout logger with a
  rest timer and offline ticks, summary, history, account (level, setting, units, theme,
  sign out, delete). Four tabs: Home, Exercises, History, Account, with the workout in
  progress as a bar above them. It wears the look proposed for the website (flat paper,
  one gold, muscle colours only on the body), waiting for Nate's yes on the website itself.
  Phase 2: programs, food log and recipes, starting a workout offline, a rest alert when
  the phone is locked, then the Play Store build.
- 2026-12-02 — **Responsiveness pass** (Nate: "general responsiveness ... deep assessment"):
  25 pages × 9 screen sizes, Lighthouse (phone profile) and CPU-throttled tap timings.
  Already good: Lighthouse 92–99, taps 16–104 ms on a 4× slower CPU, instant Back
  (bfcache), no sideways scroll, no iPhone input zoom. Fixed: the top bar overflowed on
  320–360 px phones (menu half off-screen), overflowing switches, 605 → 35 small tap
  targets, faint secondary text (3.1–3.5:1 → 4.5:1+), labels under 11 px, a 3 px gap under
  the sticky filter bar left by the #32 top bar, the first exercise picture loading late
  (Browse LCP 3.3 → 2.2 s), Bootstrap from a CDN and 97% unused (now same-origin and
  trimmed; 216 screenshots compared pixel for pixel, identical). Lighthouse now 98–100.
- 2026-12-02 — **Why it didn't feel faster** (Nate, iPhone: "I don't see any difference"):
  measured live from his computer: pages answer in 80–200 ms, the server's share 3–65 ms,
  Atlas queries ~4–5 ms each (already next to Render: no move, no bigger plan needed). The
  #31 instant-tap prefetch uses speculation rules, which no Safari supports, so iPhones
  gained nothing; every tap there is a full page load (246 ms Wi-Fi / 352 ms 4G on a
  throttled phone vs 29 / 107 ms swapping the page content with the fetch started on
  touch). Plan, in order: Cloudflare caching for public files (done here), theme saved to
  the account (done here), fast taps (swap page content, own small script), kept pages for
  repeat visits. Also here: the back slide no longer leaves the page half-faded while a
  slow page loads (settles after 450 ms; a "back" that stays on the page goes to the back
  URL), and popups left open close when a page comes back from the back/forward cache —
  the likeliest "light gray in light mode" (unconfirmed, screenshot asked).
  Then **fetched ahead** (the low-risk half of fast taps, every browser without
  speculation rules): Safari-like, tap → first paint 231 → 112 ms on Wi-Fi with a fast
  phone, 402 → 282 ms on mobile data (server delay simulated on the server, so the
  worker's own fetch pays it too). Swapping page content instead of loading a whole page
  is the next layer (about 30 ms), kept for after Nate has felt this one.
- 2026-11-08 — Muscle Mixer ships first as a filter (rank exercises by selected
  muscles); "Build Workout" comes after composed workouts exist.

## Roadmap (current)

Full assessment and plan: the "NFG — Assessment & Plan" doc (2026-11-10, Nate's claude.ai
docs). Summary:

Done: Phase 0 hardening + tests · content pipeline (taxonomy, YAML, sync, placeholders) ·
Home (session cards, Mixer chips, Continue training) · app shell, Exercises, browse,
search, exercise page.

Next six sprints, in order:
1. ✅ Ship and tidy (promoted in PR #11, 2026-11-10) —
   visitor-facing placeholder/admin copy removed, Sign in pill, versioned stylesheet,
   library snapshot (Home 20 → 5 DB calls, Exercises 11 → 0).
2. ✅ Library: legs and glutes (27 new, 67 total) + deadlift/goblet squat text;
   muscle-map placeholders (promoted in PR #12, 2026-11-11; production content sync by Nate).
3. ✅ Programs v2 — content files + sync, program page, day page, redirects (2026-11-11).
4. 8 Week Challenge content: ✅ drafted (all levels, home swaps, phases; promoted in PR #13)
   — awaiting Nate's review. ✅ Core batch (15 new, 82 total): holds, crunches, leg raises,
   Pallof press, woodchop, suitcase carry; the program's Plank/Side Plank lines now link
   to real exercises and Coach's Picks resolves fully.
5. Accounts and trust — ✅ account page (2026-11-17); ✅ password reset (email, 2026-11-16);
   ✅ delete account + export, privacy/terms, error alerts (2026-11-18); backups (Atlas
   toggle, Nate); ✅ sign-in/sign-up redesign + skippable training profile (2026-11-18).
6. Workouts + session mode (plan: project doc `qiltsim-session-mode-plan-2026-11-18`) —
   ✅ phase 1 (2026-11-18): Start from program day / session / Mixer / exercise, set
   logging, rest timer, units, finish + summary, program-day completion, Home resume card,
   My workouts history. ✅ Phase 2 (2026-11-18): saved workouts, "Save as workout",
   empty workout + add exercise, swap mid-workout, Saved tab. ✅ Phase 3 (2026-11-18):
   last time / best / chart on exercise pages, personal bests in the summary.
Alongside: full body (S3), cardio + mobility (S5), first 12 recipes (S6).
Programs: ✅ thirteen, for every goal and place (2026-12-26).
Later, each gated: ✅ PWA (2026-11-18) · ✅ progress analytics (2026-12-26) · ✅ personalised Home (2026-12-26) · AI coach ·
native/wearables research · paid tier (to-do list: project doc `qiltsim-todo.md`).

Standing decisions: workouts/session mode is the signature feature; programs and recipes
are content-as-code (Claude drafts, Nate approves); form images are consistent illustrated
figures (Nate, 2026-11-16) until real photos exist, never AI-generated photos; admin is
frozen except the Coach's Picks and Content sync screens; guests stay first-class;
analytics cookie-free.
