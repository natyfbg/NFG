# Exercise pictures

Two styles from one set of poses. Most of this page is about the **flat** one: the moving
pictures on an exercise's page, and the still ones the site used until 2026-12-26, kept as a
backup (`EXERCISE_PICTURES=flat`). The **sketches** the site shows now are at the end.

Flat: someone doing an exercise in the style of the muscle map, still and moving: a light
gray body, a few big muscle shapes on it, the working muscles in the group's colour, the
helping ones lighter. Men show upper-body exercises, women lower-body ones, like on the
muscle map (`musclecard.figure_for`).

How Nate got to this look, 2026-12-23: "in like the same style as the muscle showers...
doing the exercise"; a 3D render was "too 3d"; the first flat ones had too many small
shapes and hands that held things wrong ("a little more abstract... aim for less errors");
then "a little more abstraction and cleaner design", women for the lower body, and the
moving figure in the same style.

It isn't part of the website. It runs on a computer, and what it writes is committed:

- `backend/static/img/body/m/<slug>.svg`: the still picture, for cards. An exercise without
  one shows its muscles on the map instead, which is the same style.
- `backend/static/img/body/a/<slug>.json`: the moving picture, for the exercise's page.
  `static/js/moving.js` plays it on the site and `mobile/src/lib/moving.ts` in the app.
  Exercises that are held (plank, stretches: `HOLD` in `poses/__init__.py`) have none.

## How it works

1. `body.py` loads the MakeHuman base body, his or hers, hers scaled so that one set of poses
   does for both. `rig.py` puts it in a pose; `stance.py` has the building blocks (standing,
   seated, lying, a hand on a bar with the wrist in line).
2. `muscles.py` says where each muscle runs (strands from origin to insertion). `parts.py`
   works out once which limb and which muscle every spot of the skin belongs to.
3. `poses/` holds a pose, the equipment (`gear.py`) and a camera angle per exercise.
   Exercises that differ in one thing share a function (`partial(press, tilt=35)`).
   `body.go(start, picture)` is a place on the way from the start of the movement to the
   picture, `body.aim` the same for a direction, `body.round` one in a movement that goes
   round and round (`ROUND`: running, cycling).
4. `scene.py` turns a pose into a pile of clean shapes: every limb is one smooth blob with a
   few darker shapes on it (`MERGED` says which muscles go together), every piece of
   equipment is one shape, whatever is nearer lies on top, with clear space around whoever
   is in front of equipment. `raster.c` finds out what is in sight.
5. `draw.py` paints a pile flat and saves it as curves. `move.py` makes the pile at 6 moments
   of the movement (8 when it goes round) and matches the shapes up, point by point, so a
   player only has to go from one moment to the next.

Which muscles light up, and in what colour, comes from the exercise's own content file.
`draw.py` says so when the working muscle can't be seen: pick another angle.

## What makes a picture right

- The working muscle is easy to see, and so are both hands.
- A dumbbell is seen from its side, a barbell from the front or the back. End on, the weight
  covers the hand and it looks held wrong.
- `grip()` and `arm()` keep the wrist in line with the forearm. Use them for anything held.
- Arms and legs lie across the picture rather than toward the viewer.
- Look at it at full size, in light and dark, and watch it move, before committing it.

## Run it

    python3 -m venv .venv-figures
    .venv-figures/bin/pip install numpy scipy opencv-python-headless potracer pyyaml
    git clone --depth 1 https://github.com/makehumancommunity/makehuman.git ~/makehuman
    export MAKEHUMAN=~/makehuman
    .venv-figures/bin/python tools/figures/draw.py        # the still ones: all, or name the slugs
    .venv-figures/bin/python tools/figures/move.py        # the moving ones

About 1.5 seconds a picture and 5 a moving one (it needs gcc or clang for `raster.c`). To add
an exercise: write its pose in the right file of `poses/`, add the slug to that file's
`POSES` (and to `HOLD` or `ROUND` if it's one of those), run both and `sketch/sketch.py` with
the slug, look at them.

## The sketches

Coloured pencil, picked by Nate from four styles on 2026-12-25 ("I like A the most but would
like to know if it can have less errors"). They are drawn by code, line by line, like
everything here; no picture model is involved.

- `backend/static/img/body/s/<slug>.webp`: for cards, 480 x 600.
- `backend/static/img/body/s/big/<slug>.webp`: for the exercise's page, 800 x 1000.

How, in `sketch/`:

1. `skin.py` takes the whole MakeHuman mesh, with its tights, hair and eyes, instead of a
   smoothed body. `world.py` cuts shorts, leggings, a top, shoes, socks and hair out of those
   (`Cut`), poses everything, gives equipment rims and rounded edges, and works out for every
   pixel what it is, which way it faces, its light and shadow, which muscle is there and which
   way its fibres run (`gbuf.c`, `geo.py`).
2. `hands.py` closes the fingers on what is held, flattens a palm that leans on something,
   makes a fist of an empty hand and bends toes that would go through the floor. A hand that
   holds something the check can't see is in `HOLD` in `fixes.py`.
3. `fixes.py` changes what a detailed picture needs and a flat one didn't: an angle, a pose, a
   thing that looks like itself (a backpack, a towel, a pulldown tower). The moving pictures
   don't see these changes. A cable in a bare hand gets a handle: add the exercise to
   `HANDLES` there.
   `second_look.py` goes on top: what was changed after all 377 were looked at one by one
   (2027-01-01). `VIEWS` there are the cameras that come closer to who lies down.
4. `ink.py` finds the lines and turns them into strokes by hand; `pencil.py` colours: a light
   rub, strokes along the muscles, darker strokes in the shade, then the lines on top. His
   hair is short and fades out at the sides (`short_hair`), and his bare muscles have soft
   lines between them (`DRAWN` says which). A mat may run off the paper and thins out there:
   the frame is drawn around the person, not around the mat.

Run it (about 10 seconds each; two at once with `--part 0/2` and `--part 1/2`):

    .venv-figures/bin/pip install scikit-image cairocffi pillow
    .venv-figures/bin/python tools/figures/sketch/sketch.py --look /tmp/look goblet-squat
    .venv-figures/bin/python tools/figures/sketch/sketch.py goblet-squat

What to look at, at full size, because these are what went wrong most: every finger (closed on
the bar, not through it), feet flat on the floor, clothes without stains of a muscle's colour,
the working muscle in sight, equipment that stands on something, a face that isn't cut by a bar,
straight legs where the exercise wants them, and nobody small in a tall card.

## Licences

- The MakeHuman body, its bones and its shapes are CC0 (public domain), and MakeHuman makes
  no claim on what is made with them (`LICENSE.md`, section D, in their repository). None of
  their files are in ours.
- potracer and the other tools are only used to make the pictures; nothing of them is shipped.
