# Exercise content

Every exercise in the library is one YAML file in `exercises/`, named after its
slug (`exercises/push-up.yaml`). These files are the source of truth for exercise
content. `content_sync.py` validates them and syncs them into MongoDB.

## Workflow

1. Add or edit a file in `exercises/` (new exercises start as `status: draft`).
2. `python content_sync.py check` validates every file.
3. `python content_sync.py placeholders` creates an SVG placeholder for any new
   exercise (in `static/img/exercises/`). Add `--overwrite` to redraw them all, e.g.
   after changing an exercise's muscles.
4. `python content_sync.py sync` shows what would change (dry run);
   add `--apply` to write it. Locally with Docker:
   `docker compose exec app python content_sync.py sync --apply`.
5. Flip `status: published` once the instructions are reviewed and it has a YouTube demo,
   then sync again.
6. `python content_sync.py check-videos` looks up every YouTube demo link (channel and
   title) and flags removed videos and ones that can't be embedded. Needs internet;
   not part of the tests.

Production syncs are always a deliberate, separate step: the script refuses to
write to a non-local database without `--allow-remote`.

## File format

```yaml
slug: dumbbell-bench-press        # must match the file name
name: Dumbbell Bench Press
status: draft                     # draft | published (drafts are hidden from the public site)
level: beginner                   # beginner | intermediate | advanced
category: strength                # strength | plyometric | cardio | mobility
movement: horizontal_push         # see MOVEMENTS in taxonomy.py
mechanics: compound               # optional: compound | isolation
laterality: bilateral             # optional: bilateral | unilateral
full_body: false                  # optional: force the Full Body group
muscles:
  primary: [chest]                # muscle keys from taxonomy.py
  secondary: [triceps, front_delts]
equipment: [dumbbell, bench]      # everything REQUIRED; [] means bodyweight
summary: >-                       # one or two sentences shown at the top
  ...
setup:                            # optional lists of short, plain sentences
  - ...
steps:
  - ...
cues:                             # shown as "Tips"
  - ...
mistakes:
  - ...
safety:
  - ...
breathing: Exhale as you press.   # optional
regressions: [incline-push-up]    # optional: easier variations (slugs)
progressions: [barbell-bench-press]
youtube_id: ""                    # 11-character id, optional
videos:                           # "Watch on YouTube" under the viewer; the YouTube
  youtube: https://www.youtube.com/watch?v=...   # link also fills the how-to Video tab
  instagram: https://www.instagram.com/reel/...
  tiktok: https://www.tiktok.com/@nfg/video/...
images: [...]                     # optional; form photos (see Images). [] clears
                                  # admin photos back to the muscle map
tags: [push, chest]
notes: free-form authoring notes  # never shown or synced
```

### Keys

- **Muscles:** chest, upper_chest, front_delts, side_delts, rear_delts, lats,
  upper_back, traps, lower_back, biceps, triceps, forearms, abs, obliques, quads,
  hamstrings, glutes, adductors, abductors, hip_flexors, calves
- **Equipment:** dumbbell, barbell, kettlebell, cable, machine, bands, suspension,
  bench, pullup_bar, box, cardio_machine
- **Movements:** horizontal_push, vertical_push, horizontal_pull, vertical_pull,
  squat, hinge, lunge, carry, core, isolation, cardio, mobility, full_body

### Which level

The level says who can do an exercise well, not how hard a set feels:

- **beginner**: can be learned from the page. Supported, guided or light, and a mistake isn't
  risky. What the Beginner sessions and programs are built on stays here.
- **intermediate**: free weights that have to be balanced (a hinge, overhead, one leg), a
  setup that needs some practice, or real bodyweight strength (a pull-up, a dip).
- **advanced**: needs a strength base or a practised skill first. Say in `safety` what to be
  able to do before trying it, and give an easier version in `regressions`.

When you add some, look at the balance per muscle too: the Mixer and the swap lists need a
few of every level (`tests/test_content.py` checks the library's overall balance).

Muscle groups (Chest, Back, Shoulders, …, Cardio, Mobility) and training
environments (Home / Gym / Hybrid) are derived from these; don't set them by hand.
The full definitions live in `backend/taxonomy.py`.

## Images

Exercise images are **9:16 portrait, 1080 × 1920 px** (JPEG or WebP, under ~300 KB),
the shape of a phone held upright. Cards and thumbnails crop the **centre 4:5 band**
(1080 × 1350, i.e. 285 px off the top and bottom), so keep the body and the
movement inside it. Put them in `static/img/exercises/` (e.g. `push-up-1.webp`) and
list them in order, one per position of the movement:

```yaml
images:
  - /static/img/exercises/push-up-1.webp   # start
  - /static/img/exercises/push-up-2.webp   # bottom
```

On the exercise page the viewer shows these photos first (swipe or tap the bars at
the top) and the generated muscle map last. `images: []` clears photos uploaded in
admin and leaves just the muscle map.

The muscle card (`static/img/exercises/<slug>.svg`, from `python content_sync.py
placeholders`; `--overwrite` regenerates them all) is a dark card with front and back
figures drawn from `muscles:`: primary muscles red, secondary yellow, the muscle group's
colour on the label and the glow (`musclecard.py`, licensed body art in
`bodymap_paths.py`). Upper-body exercises use the male figure, lower-body ones the
female figure. It's also the card image until an exercise has photos.

## Programs (`programs/<hub-slug>.yaml`)

One file per program (e.g. `programs/8-week-challenge.yaml`). It holds the program's
goal, rules and `phases` (which weeks use which sets/reps/rest for `main` and
`accessory` work), and for each level its training `days`, each with `items`:

```yaml
- exercise: barbell-back-squat     # an exercise slug
  home: goblet-squat               # swap used in the Home track (needed for gym-only gear)
  role: accessory                  # optional; default comes from the exercise
  sets: 3                          # optional overrides of the phase's numbers
  reps: "30–45 s"
- custom: Plank                    # a line without an exercise page (needs sets + reps)
  sets: 3
  reps: "20–40 s"
```

Supersets and circuits (`with:`), programs for one place (`where:`), what a program is for
(`for:`), and the research behind sets, reps, rest and cardio are in
[PROGRAMS.md](PROGRAMS.md).

Program-level keys besides the basics: `accent: "#E07A2E"` (the card colour on
Programs and Home), `order: 1` (position in the list; leave it out to keep Admin's
order) and `session_minutes` (shown on the page; keep it close to the day estimates).
Each level can carry its own `phases`. Day labels name the workout type (`Push`,
`Pull`, `Legs`, `Upper`, `Lower`, `Full Body A`): the app shows "Full body" or the type
with its colour, so a trailing A/B/C only keeps two same-type days apart. Give the first
two lifts of a day the `main` scheme and mark the rest `role: accessory`, or every
compound gets the heavy sets and long rests.

A new program starts with `status: draft`: after a sync only a signed-in admin sees it
on the site, so it can be checked in the real app. Change it to `published` and sync
again to open it to everyone. In production, sync from **Admin → Content sync**.

`content_sync.py check` validates programs too: every slug must exist, Home tracks may
only use home equipment, and phases must cover every week once. `sync` writes one track
per level × Home/Gym/Hybrid (the app only offers Home and Gym now; Hybrid tracks stay for
people who trained on them) and replaces their weeks; it
never touches weeks built by hand in Admin unless you pass `--force-programs`. Progress
is keyed by track + week + day label, so re-syncing keeps everyone's progress — but
renaming a day label resets that day's ticks.

## Sessions (`sessions/<key>.yaml`)

What's in Push, Pull, Lower, Arms, Core, Stretching and their focuses: one file per focus
(`push.yaml`, `push-chest.yaml`…; the keys are in `taxonomy.SESSION_SPLITS`). The app reads
them at startup (no database sync), so an edited session is live after the next deploy.
The exercises themselves still come from the database: one that isn't published yet is
replaced by its first published swap, or left out.

Inside a file: level → setting → part, one line per exercise, in the order people do them.
Stretching has one list per level, under `all` instead of `home` / `hybrid` / `gym`.

```yaml
key: push                          # must match the file name
beginner:
  home:
    warmup:                        # 2–3 moves, one round each
    - {exercise: arm-circles, reps: "10"}
    main:
    - {exercise: incline-push-up, sets: 3, reps: 10–12, rest: 90 s, easier: [wall-push-up], harder: [knee-push-up]}
    - {exercise: side-plank, sets: 3, reps: 20–30 s each side, rest: 45 s, swaps: [plank], note: "Stack your feet"}
    secondary:                     # optional extra work, same format
    - {exercise: wall-push-up, sets: 2, reps: max, rest: 60 s, note: "Finish: as many clean reps as you can"}
```

- `reps` is text, so a plain number needs quotes (`"10"`). Use a range (`8–10`), a time
  (`30–45 s`) or `max`. Add ` each side` for one-sided moves: it also counts double in the
  session's time.
- `rest`: `60 s`, `2 min` or `2–3 min`.
- `easier`, `swaps` (same level) and `harder` are the swaps offered first (up to four each). The app adds the
  closest exercises from the library after them, so they're optional.
- `note` is one short line under the exercise. It's dropped when someone swaps the exercise,
  unless it starts with "Finish".

`content_sync.py check` fails when an exercise doesn't exist, needs more gear than its
setting has, is in a session twice, or a `swaps` exercise is already in that session.

## Recipes (`recipes/<slug>.yaml` + `foods.yaml`)

One file per recipe. The app reads them at startup (no database sync), so an edited
recipe is live after the next deploy.

```yaml
slug: protein-overnight-oats       # must match the file name
name: Protein Overnight Oats
meal: breakfast                    # breakfast · lunch · dinner · snack
minutes: 5                         # hands-on time; "Quick" means 15 or less
wait: overnight in the fridge      # optional, shown after the minutes
servings: 1
tags: [no-cook, meal-prep]         # optional: no-cook, meal-prep
summary: One sentence for the card and the page.
ingredients:
- {amount: 50, unit: g, item: rolled oats, food: oats}            # g/ml: grams = amount
- {amount: 2, item: large egg|large eggs, food: egg, grams: 100}  # singular|plural
- {amount: 30, unit: g, item: whey protein, food: whey, note: 1 scoop}  # note shows unscaled only
- {amount: 1, unit: tsp, item: ground cinnamon}                   # no food: no macros
- {item: salt and pepper}                                         # to taste
steps:
- One step per line.
tip: Optional.
```

Macros per serving are worked out from `foods.yaml` (per 100 g, from USDA FoodData
Central): change a gram amount and the numbers follow. "Vegetarian" (no meat or fish),
"Quick" and which goals a serving suits (cut / maintain / bulk) are derived, not typed.
Every recipe must reach 30 g protein a serving or `content_sync.py check` fails.
