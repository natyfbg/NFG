"""Draws the exercises' pictures: `python draw.py [slug ...]` (none: all). See README.md."""

import sys
from pathlib import Path

import potrace
import scene
import still
from muscles import MUSCLES
from poses import GROUPS, POSES

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

import bodyglyphs  # noqa: E402
import content_sync  # noqa: E402
import musclecard  # noqa: E402

OUT = ROOT / "backend" / "static" / "img" / "body"
FINE = 2.6  # pixels drawn for every unit of the picture
# How strong each material is drawn, and its number.
GEAR = {
    "steel": (150, 0.55),
    "rubber": (160, 0.90),
    "iron": (161, 0.90),
    "plate": (165, 0.62),
    "frame": (170, 0.60),
    "pad": (180, 0.78),
    "mat": (185, 0.30),
}
INK = "#575c59"
# The body: the light gray underneath, the muscles, those on the far side.
GRAYS = {"base": 0.24, "gray": 0.53, "far": 0.40}
HAIR = (INK, 0.66)
# A content file names the first; the second goes with it.
ALONG = {"chest": "upper_chest", "glutes": "abductors", "upper_back": "rotator_cuff"}


def curves(mask):
    """A mask as path data, in picture units."""
    out = []

    def step(point, origin):
        x, y = round(point.x / FINE, 1), round(point.y / FINE, 1)
        return f"{x - origin[0]:.1f}".rstrip("0").rstrip("."), (
            f"{y - origin[1]:.1f}".rstrip("0").rstrip("."),
            (x, y),
        )

    traced = potrace.Bitmap(~mask).trace(
        turdsize=90, alphamax=1.15, opticurve=True, opttolerance=0.8
    )
    for curve in traced:
        x, (y, at) = step(curve.start_point, (0, 0))
        out.append(f"M{x} {y}")
        for part in curve.segments:
            if part.is_corner:
                for point in (part.c, part.end_point):
                    x, (y, at) = step(point, at)
                    out.append(f"l{x} {y}")
            else:
                spots = [step(p, at) for p in (part.c1, part.c2, part.end_point)]
                out.append("c" + " ".join(f"{x} {y}" for x, (y, _) in spots))
                at = spots[-1][1][1]
        out.append("z")
    return "".join(out).replace("-0 ", "0 ").replace(" -", "-")


def paints(color):
    """What every kind of shape is painted with: (colour, strength)."""
    out = {name: (bodyglyphs.BASE, strength) for name, strength in GRAYS.items()}
    out |= {"hair": HAIR, "helping": (color, 0.45), "main": (color, 1)}
    return out | {name: (INK, strength) for name, (_, strength) in GEAR.items()}


def svg(drawn, color, size):
    fills = {still.BODY.get(k) or GEAR[k][0]: v for k, v in paints(color).items()}
    paths = ""
    for number in sorted(drawn, key=lambda n: (n < 100, n)):
        fill, strength = fills[number]
        opacity = "" if strength == 1 else f' fill-opacity="{strength:g}"'.replace("0.", ".")
        data = curves(drawn[number])
        if data:
            paths += f'<path fill="{fill}"{opacity} d="{data}"/>'
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size[0]} {size[1]}" '
        f'fill-rule="evenodd">{paths}</svg>\n'
    )


def roles(main, helping):
    """What each muscle of muscles.py does in an exercise."""
    main = set(main) | {ALONG[m] for m in main if m in ALONG and ALONG[m] not in helping}
    helping = set(helping) | {ALONG[m] for m in helping if m in ALONG}
    lit = {None: "base"}

    def role(key):
        muscle = MUSCLES[key][0]
        return lit.get(muscle) or (
            "main" if muscle in main else "helping" if muscle in helping else "base"
        )

    return role


def draw(body, pose, main, helping, color, size=(400, 500)):
    shapes, tall = scene.pile(body, pose, roles(main, helping), size)
    if not any(s.paint == "main" for s in shapes):
        print("the working muscle isn't in sight; the helping ones stand in for it")
        shapes = [s._replace(paint="main") if s.paint == "helping" else s for s in shapes]
    return svg(still.paint(shapes, tall, size, FINE), color, size)


def who(main, helping):
    """Women show lower-body exercises, men the others, like on the muscle map."""
    return musclecard.figure_for(main or helping)


def exercises():
    return {e["slug"]: content_sync.build_doc(e) for e in content_sync.load_exercises()[0]}


def run(names):
    bodies = {sex: scene.figure(sex) for sex in ("male", "female")}
    docs = exercises()
    (OUT / "m").mkdir(exist_ok=True)
    for name in names or [*POSES, *GROUPS]:
        if name in GROUPS:
            pose, main, helping, shown = GROUPS[name]
            color, size, file = bodyglyphs.color_of(name), (400, 400), OUT / f"{name}.svg"
        else:
            main, helping, color = bodyglyphs.exercise_args(docs[name])
            pose, size, file = POSES[name], (400, 500), OUT / "m" / f"{name}.svg"
            shown = (0, 0, *size)
        picture = draw(bodies[who(main, helping)], pose, main, helping, color, size)
        picture = picture.replace(f'"0 0 {size[0]} {size[1]}"', '"%d %d %d %d"' % shown, 1)
        file.write_text(picture, encoding="utf-8")
        print(file.relative_to(ROOT), f"{len(picture) / 1024:.1f} KB", flush=True)


if __name__ == "__main__":
    run(sys.argv[1:])
