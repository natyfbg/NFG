"""Draws the exercises' pictures: `python draw.py [slug ...]` (none: all). See README.md."""

import math
import sys
from pathlib import Path

import bpy
import cv2
import gear
import numpy as np
import potrace
from atlas import CACHE, COUNT, FEET, HANDS, KEYS, SKIN, clear, make, read_mesh, smooth_mesh
from muscles import MUSCLES
from poses import GROUPS, POSES
from raster import Canvas
from rig import Body, X

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

import bodyglyphs  # noqa: E402
import content_sync  # noqa: E402

OUT = ROOT / "backend" / "static" / "img" / "body"
FINE = 3.2  # pixels drawn for every unit of the picture
GAP = 0.13  # between two shapes, in decimetres
BEHIND = 0.30  # nearer by this much counts as in front
NOTHING = 255
# How strong each material is drawn, and its number (the body's are below 150 and above 200).
GEAR = {
    "steel": (150, 0.55),
    "rubber": (160, 0.90),
    "iron": (161, 0.90),
    "plate": (165, 0.62),
    "frame": (170, 0.60),
    "pad": (180, 0.78),
    "mat": (185, 0.34),
    "gold": (190, 1),
    "hand L": (HANDS[0], 1),
    "hand R": (HANDS[1], 1),
}
INK, GOLD = "#575c59", "#e0a526"
MAT = GEAR["mat"][0]
# Muscles drawn as one shape while they light up the same way. Few, big shapes: at a card's
# size small ones read as mistakes (Nate, 2026-12-23).
TOGETHER = [
    ("chest", "chest_up"),
    ("delt_s", "delt_f", "delt_r"),
    ("biceps", "brachialis"),
    ("tri_long", "tri_lat", "tri_med", "elbow"),
    ("flex_a", "flex_b", "ext_a", "ext_b", "brachiorad"),
    ("obl2", "obl1", "serr1", "serr2", "serr3"),
    ("trap_m", "trap_u", "trap_l"),
    ("teres", "infra", "rhomb"),
    ("erector", "erector2", "sacrum"),
    ("glute_max", "glute_med"),
    ("rf", "vl", "vm", "tfl"),
    ("add", "sart"),
    ("bf", "st", "itb"),
    ("tib_a", "tibia", "peron", "knee"),
    ("gast_m", "gast_l", "sol_m", "sol_l", "achilles"),
]
# Parts that shrink to a sliver when the arm is up: the working one takes this much of its group.
GROWS = {TOGETHER[0]: 0.6, TOGETHER[1]: 1}
# A content file names the first; the second goes with it.
ALONG = {"chest": "upper_chest", "glutes": "abductors", "upper_back": "rotator_cuff"}


def look(body, owner, pose, size, pad=1.13):
    """What every pixel shows (a muscle, a material, nothing), how far, pixels per dm, and
    which side's limbs are the far ones."""
    want, things, camera = pose(body)
    points = body.pose(want)
    clear()
    gear.THINGS.clear()
    closed = [side for side in "LR" if "fist" + side in want]
    fingers = sum((body.fingers(side) for side in closed), np.zeros(len(points), bool))
    figure = smooth_mesh(body, points, without=fingers)
    for side in closed:
        gear.fist(want["fist" + side], want["palm" + side], side)
    things()

    # Frame the body and the equipment.
    fine, faces, layout, _ = read_mesh(figure)
    graph = bpy.context.evaluated_depsgraph_get()
    parts = []
    for thing, material in gear.THINGS:
        solid = thing.evaluated_get(graph)
        mesh = solid.to_mesh()
        mesh.calc_loop_triangles()
        spots = np.array([thing.matrix_world @ v.co for v in mesh.vertices])
        spots = np.stack([spots[:, 0], spots[:, 2], -spots[:, 1]], 1)
        parts.append((spots, [t.vertices[:] for t in mesh.loop_triangles], GEAR[material][0]))
        solid.to_mesh_clear()
    seen = np.vstack([fine[::40], *(spots for spots, *_ in parts)])
    seen = seen[seen[:, 1] > camera.get("above", -99)]
    a, e = math.radians(camera["turn"]), math.radians(camera.get("height", 0))
    toward = np.array([math.sin(a) * math.cos(e), math.sin(e), math.cos(a) * math.cos(e)])
    right = np.array([math.cos(a), 0, -math.sin(a)])
    up = np.cross(toward, right)
    x, y = seen @ right, seen @ up
    tall = max(np.ptp(x) * size[1] / size[0], np.ptp(y)) * pad
    width, height = (round(s * FINE) for s in size)
    scale = height / tall
    left, top = (x.max() + x.min()) / 2 - width / scale / 2, (y.max() + y.min()) / 2 + tall / 2

    def on_screen(points):
        return np.stack(
            [(points @ right - left) * scale, (top - points @ up) * scale, 50 - points @ toward], 1
        )

    canvas = Canvas(width, height)
    corners = faces[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3)
    skin = layout[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 6)
    canvas.add(on_screen(fine), corners, layout=skin, atlas=owner)
    for spots, triangles, number in parts:
        canvas.add(on_screen(spots), triangles, number)

    # The limbs on the far side, seen from an angle.
    aside = toward @ X
    far = None if abs(aside) < 0.5 else (1 if aside > 0 else 0)
    return canvas.what.astype(int), canvas.depth, scale, far


def disc(radius):
    radius = max(1, round(radius))
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1, 2 * radius + 1))


def pieces(mask):
    """Connected pieces: labels, and the area of each (index 0 is the background)."""
    _, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8))
    return labels, stats[:, 4]


def away_from(mask, distance):
    if not mask.any():
        return np.ones(mask.shape, bool)
    return cv2.distanceTransform((~mask).astype(np.uint8), cv2.DIST_L2, 5) > distance


def soften(mask, round_off, soft, least):
    """The mask with round corners and without slivers and crumbs."""
    mask = cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_OPEN, disc(round_off))
    mask = cv2.GaussianBlur(mask.astype(np.float32), (0, 0), soft) > 0.5
    labels, areas = pieces(mask)
    return np.isin(labels, np.where(areas[1:] > least)[0] + 1)


def grown(what, role):
    what = what.copy()
    for group, share in GROWS.items():
        for side in (0, COUNT):
            parts = [KEYS.index(name) + side for name in group]
            lit = [one for one in parts if role(one) == "main"]
            whole, main = np.isin(what, parts), np.isin(what, lit)
            if main.any() and len(lit) < len(parts):
                near = cv2.distanceTransform((~main).astype(np.uint8), cv2.DIST_L2, 5)
                what[whole & (near <= np.quantile(near[whole], share))] = lit[0]
    return what


def shapes(what, depth, scale, far, role):
    """Rounded shapes with even gaps, by how they're drawn: {role or material: mask}."""
    what = grown(what, role)
    for group in TOGETHER:
        for side in (0, COUNT):
            first = {}
            for name in group:
                one = KEYS.index(name) + side
                what[what == one] = first.setdefault(role(one), one)
    depth = depth.copy()
    for one in HANDS + FEET:  # mittens and socks, rather than fingers and toes
        palm = what == one
        if palm.any():
            closed = cv2.morphologyEx(palm.astype(np.uint8), cv2.MORPH_CLOSE, disc(0.16 * scale))
            fresh = (closed > 0) & (what == NOTHING)
            what[fresh], depth[fresh] = one, np.median(depth[palm])
    there = what != NOTHING
    solid = there & (what >= 150) & (what < 200)
    skin = there & ~solid
    gap = GAP * scale

    # What passes behind something steps back from it.
    away = np.where(there, depth, 999).astype(np.float32)
    behind = there & (away - cv2.erode(away, disc(gap * 0.95)) > BEHIND)

    # Joints, and bits too small to read, join the shape next to them.
    for _ in range(4):
        bits = skin & (what == SKIN)
        for one in np.unique(what[skin]):
            labels, areas = pieces((what == one) & skin & ~behind)
            least = (0.62 * scale) ** 2 * (0.35 if role(one) == "main" else 1)
            bits |= np.isin(labels, np.where(areas[1:] < least)[0] + 1)
        if not bits.any():
            break
        whole = skin & ~bits & ~behind
        _, nearest = cv2.distanceTransformWithLabels(
            1 - whole.astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL
        )
        owner = np.zeros(nearest.max() + 1, int)
        owner[nearest[whole]] = what[whole]
        what[bits] = owner[nearest[bits]]

    # Under the muscles, the whole body in one piece, so that nothing floats.
    whole = skin & ~behind & away_from(solid & ~behind, gap * 0.42)
    labels, areas = pieces(~whole)
    whole |= skin & (areas[labels] < 0.35 * scale**2)
    out = {"under": soften(whole, 0.08 * scale, 0.05 * scale, (0.6 * scale) ** 2)}
    for one in np.unique(what[there]):
        hard = 150 <= one < 200
        others = there & (what != one) & ~behind
        mask = (what == one) & there & (~behind | (one == MAT))
        around = there & skin if one == MAT else others & skin
        mask &= away_from(around, gap * (0.7 if hard else 0.5))
        mask &= away_from(others & solid, gap * (0.3 if hard else 0.42))
        if one == MAT:
            labels, areas = pieces(~mask)
            mask |= areas[labels] < 0.5 * scale**2
        round_off, soft, least = (0.04, 0.03, 0.3) if hard else (0.10, 0.085, 0.42)
        if role(one) == "main":
            least = 0.28
        mask = soften(mask, round_off * scale, soft * scale, (least * scale) ** 2)
        key = int(one) if hard else role(one)
        if key == "base" and far is not None and side_of(one) == far:
            key = "far"
        out[key] = out.get(key, False) | mask
    if "main" in out:
        labels, areas = pieces(out["main"])
        out["main"] = np.isin(labels, np.where(areas[1:] > areas[1:].max(initial=0) * 0.1)[0] + 1)
    if "main" not in out or not out["main"].any():
        print("the working muscle isn't in sight; the helping ones stand in for it")
        out["main"] = out.pop("helping", np.zeros(what.shape, bool))
    return out


def side_of(number):
    """0 for the left arm or leg, 1 for the right one, None for the rest of the body."""
    if number in HANDS + FEET:
        return (HANDS + FEET).index(number) % 2
    if number < COUNT * 2 and MUSCLES[KEYS[number % COUNT]][1] != "torso":
        return number // COUNT
    return None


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
        turdsize=60, alphamax=1.15, opticurve=True, opttolerance=1.1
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


def svg(drawn, color, size):
    """The same grays as the muscle map (bodyglyphs.py), a little stronger."""
    fills = {
        "under": (bodyglyphs.BASE, 0.24),
        "far": (bodyglyphs.BASE, 0.16),
        "base": (bodyglyphs.BASE, 0.38),
        "helping": (color, 0.45),
        "main": (color, 1),
        **{n: (GOLD if name == "gold" else INK, k) for name, (n, k) in GEAR.items()},
    }
    order = sorted(k for k in drawn if isinstance(k, int))
    order += [k for k in ("under", "far", "base", "helping", "main") if k in drawn]
    paths = ""
    for key in order:
        fill, strength = fills[key]
        opacity = "" if strength == 1 else f' fill-opacity="{strength:g}"'.replace("0.", ".")
        data = curves(drawn[key])
        if data:
            paths += f'<path fill="{fill}"{opacity} d="{data}"/>'
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size[0]} {size[1]}" '
        f'fill-rule="evenodd">{paths}</svg>\n'
    )


def draw(body, owner, pose, main, helping, color, size=(400, 500)):
    main = set(main) | {ALONG[m] for m in main if m in ALONG and ALONG[m] not in helping}
    helping = set(helping) | {ALONG[m] for m in helping if m in ALONG}

    def role(number):
        muscle = MUSCLES[KEYS[number % COUNT]][0] if number < COUNT * 2 else None
        return "main" if muscle in main else "helping" if muscle in helping else "base"

    return svg(shapes(*look(body, owner, pose, size), role), color, size)


def run(names):
    if not CACHE.exists():
        make()
    body, owner = Body(), np.load(CACHE)["owner"]
    docs = {e["slug"]: content_sync.build_doc(e) for e in content_sync.load_exercises()[0]}
    (OUT / "m").mkdir(exist_ok=True)
    for name in names or [*POSES, *GROUPS]:
        if name in GROUPS:
            picture = draw(body, owner, *GROUPS[name], bodyglyphs.color_of(name), (400, 400))
            file = OUT / f"{name}.svg"
        else:
            muscles = bodyglyphs.exercise_args(docs[name])
            picture = draw(body, owner, POSES[name], *muscles)
            file = OUT / "m" / f"{name}.svg"
        file.write_text(picture, encoding="utf-8")
        print(file.relative_to(ROOT), f"{len(picture) / 1024:.1f} KB", flush=True)


if __name__ == "__main__":
    run(sys.argv[1:])
