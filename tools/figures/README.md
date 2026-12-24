# Exercise pictures

Draws someone doing an exercise in the style of the muscle map: gray muscle shapes with
even gaps, the working muscles in the group's colour, the helping ones lighter. Nate chose
this look on 2026-12-23 ("in like the same style as the muscle showers... doing the
exercise"). A 3D render of the same body was tried first and turned down as too 3D.

It isn't part of the website. It runs on a computer, writes
`backend/static/img/body/m/<slug>.svg`, and those files are committed. An exercise without a
file shows its muscles on the map instead, which is the same style.

## How it works

1. `body.py` loads the MakeHuman base body. `rig.py` puts it in a pose.
2. `muscles.py` says where each muscle runs (strands from origin to insertion).
   `atlas.py` works out once which muscle every spot on the skin belongs to.
3. `poses.py` holds a pose, the equipment (`gear.py`) and a camera angle per exercise.
4. `draw.py` asks Blender which muscle each pixel shows, turns that into rounded shapes
   with even gaps, and saves them as curves. Which muscles light up, and in what colour,
   comes from the exercise's own content file.

## Run it

    python3.11 -m venv .venv-figures
    .venv-figures/bin/pip install "bpy==4.5.18" numpy scipy opencv-python-headless potracer pyyaml
    git clone --depth 1 https://github.com/makehumancommunity/makehuman.git ~/makehuman
    export MAKEHUMAN=~/makehuman
    .venv-figures/bin/python tools/figures/atlas.py       # once, about 3 minutes
    .venv-figures/bin/python tools/figures/draw.py        # all, or name the slugs

About 13 seconds a picture. To add an exercise: write its pose in `poses.py`, add the slug
to `POSES`, run `draw.py <slug>`, look at the result in light and dark.

## Licences

- The MakeHuman body, its bones and its shapes are CC0 (public domain), and MakeHuman makes
  no claim on what is made with them (`LICENSE.md`, section D, in their repository). None of
  their files are in ours.
- Blender, potracer and the other tools are only used to make the pictures; nothing of them
  is shipped.
