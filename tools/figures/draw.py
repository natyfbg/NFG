"""Draws the exercises' pictures: `python draw.py [slug ...]` (none: all). See README.md."""

import contextlib
import math
import os
import sys
from pathlib import Path

import bpy
import cv2
import gear
import numpy as np
import potrace
from atlas import CACHE, COUNT, KEYS, SIZE, clear, make, read_mesh, smooth_mesh
from mathutils import Vector
from muscles import MUSCLES
from poses import GROUPS, POSES
from rig import Body

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

import bodyglyphs  # noqa: E402
import content_sync  # noqa: E402

OUT = ROOT / "backend" / "static" / "img" / "body"
FINE = 3.2  # pixels drawn for every unit of the picture
GAP = 0.10  # between two muscles, in decimetres
BEHIND = 0.30  # nearer by this much counts as in front
NOTHING = 255
# How strong each material is drawn; numbers above the muscles' own.
GEAR = {
    "steel": (150, 0.50),
    "rubber": (160, 0.90),
    "iron": (161, 0.90),
    "plate": (165, 0.62),
    "frame": (170, 0.60),
    "pad": (180, 0.78),
    "mat": (185, 0.34),
    "gold": (190, 1),
}
INK, GOLD = "#575c59", "#e0a526"
MAT = GEAR["mat"][0]
# Drawn as one shape when both light up the same way, so the figure stays as calm as the map.
TOGETHER = [
    ("chest_up", "chest"),
    ("delt_f", "delt_s"),
    ("tri_lat", "tri_med"),
    ("flex_a", "flex_b"),
    ("ext_a", "ext_b"),
    ("trap_m", "trap_l"),
    ("infra", "teres"),
    ("sol_l", "peron"),
    ("biceps", "brachialis"),
]
# A content file names the first; the second goes with it.
ALONG = {"chest": "upper_chest", "glutes": "abductors", "upper_back": "rotator_cuff"}


@contextlib.contextmanager
def quiet():
    """Blender writes every step to the terminal."""
    sys.stdout.flush()
    saved, sink = os.dup(1), os.open(os.devnull, os.O_WRONLY)
    os.dup2(sink, 1)
    try:
        yield
    finally:
        sys.stdout.flush()
        os.dup2(saved, 1)
        os.close(saved)
        os.close(sink)


def flat_material(depth_from, number=None, atlas=None):
    """Glows with a number (or the atlas's) in red and how far away it is in blue."""
    material = bpy.data.materials.new("flat")
    material.use_nodes = True
    tree = material.node_tree
    tree.nodes.clear()
    output, glow, mix, camera, scale = (
        tree.nodes.new(f"ShaderNode{n}")
        for n in ("OutputMaterial", "Emission", "CombineColor", "CameraData", "MapRange")
    )
    scale.inputs[1].default_value, scale.inputs[2].default_value = depth_from, depth_from + 40
    tree.links.new(camera.outputs["View Z Depth"], scale.inputs[0])
    tree.links.new(scale.outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], glow.inputs[0])
    tree.links.new(glow.outputs[0], output.inputs[0])
    if atlas is None:
        mix.inputs[0].default_value = number / 255
    else:
        picture = tree.nodes.new("ShaderNodeTexImage")
        picture.image, picture.interpolation = atlas, "Closest"
        split = tree.nodes.new("ShaderNodeSeparateColor")
        tree.links.new(picture.outputs[0], split.inputs[0])
        tree.links.new(split.outputs[0], mix.inputs[0])
    return material


def look(body, owner, pose, size, pad=1.13):
    """What every pixel shows (a muscle, a material, nothing), how far, and pixels per dm."""
    want, things, camera = pose(body)
    points = body.pose(want)
    clear()
    gear.THINGS.clear()
    figure = smooth_mesh(body, points)
    things()

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples, scene.cycles.max_bounces, scene.cycles.filter_width = 1, 0, 0.01
    scene.cycles.use_denoising = scene.cycles.use_adaptive_sampling = False
    scene.render.film_transparent = True
    scene.render.resolution_x, scene.render.resolution_y = (round(s * FINE) for s in size)
    scene.view_settings.view_transform = "Raw"
    scene.render.dither_intensity = 0
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_depth = "16"

    # Frame the body and the equipment.
    fine, *_ = read_mesh(figure)
    seen = [fine[::40]]
    graph = bpy.context.evaluated_depsgraph_get()
    for thing, _ in gear.THINGS:
        part = thing.evaluated_get(graph)
        spots = np.array([thing.matrix_world @ v.co for v in part.to_mesh().vertices])
        seen.append(np.stack([spots[:, 0], spots[:, 2], -spots[:, 1]], 1))
        part.to_mesh_clear()
    seen = np.vstack(seen)
    seen = seen[seen[:, 1] > camera.get("above", -99)]
    a, e = math.radians(camera["turn"]), math.radians(camera.get("height", 0))
    toward = np.array([math.sin(a) * math.cos(e), math.sin(e), math.cos(a) * math.cos(e)])
    right = np.array([math.cos(a), 0, -math.sin(a)])
    up = np.cross(toward, right)
    x, y, z = seen @ right, seen @ up, seen @ toward
    middle = right * (x.max() + x.min()) / 2 + up * (y.max() + y.min()) / 2 + toward * z.mean()
    tall = max(np.ptp(x) * size[1] / size[0], np.ptp(y)) * pad
    lens = bpy.data.cameras.new("camera")
    lens.type, lens.sensor_fit, lens.ortho_scale, lens.clip_end = "ORTHO", "VERTICAL", tall, 400
    eye = bpy.data.objects.new("camera", lens)
    eye.location = gear.blender(middle + toward * 60)
    eye.rotation_euler = Vector(-gear.blender(toward)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(eye)
    scene.camera = eye

    atlas = bpy.data.images.new("atlas", SIZE, SIZE, float_buffer=True, is_data=True)
    pixels = np.ones((SIZE, SIZE, 4), np.float32)
    pixels[..., 0] = owner / 255
    atlas.pixels.foreach_set(pixels.ravel())
    atlas.update()
    figure.data.materials.append(flat_material(40, atlas=atlas))
    for thing, material in gear.THINGS:
        thing.data.materials.append(flat_material(40, GEAR[material][0]))

    file = CACHE.with_name("pixels.png")
    scene.render.filepath = str(file)
    with quiet():
        bpy.ops.render.render(write_still=True)
    picture = cv2.imread(str(file), cv2.IMREAD_UNCHANGED).astype(np.float32) / 65535
    there = picture[..., 3] > 0.5
    what = np.where(there, np.rint(picture[..., 2] * 255), NOTHING).astype(int)
    return what, picture[..., 0] * 40, picture.shape[0] / tall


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


def shapes(what, depth, scale, role):
    """Rounded shapes with even gaps, by how they're drawn: {role or material: mask}."""
    what = what.copy()
    for one, other in TOGETHER:
        for side in (0, COUNT):
            i, j = KEYS.index(one) + side, KEYS.index(other) + side
            if role(i) == role(j):
                what[what == i] = j
    there = what != NOTHING
    skin = there & ((what < COUNT * 2) | (what > 250))
    gap = GAP * scale

    # What passes behind something steps back from it.
    far = np.where(there, depth, 999).astype(np.float32)
    behind = there & (far - cv2.erode(far, disc(gap * 0.95)) > BEHIND)

    # Bits too small to read join the muscle next to them.
    for _ in range(3):
        bits = np.zeros(there.shape, bool)
        for one in np.unique(what[skin]):
            labels, areas = pieces((what == one) & skin & ~behind)
            least = (0.34 * scale) ** 2 * (0.5 if role(one) == "main" else 1)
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

    out = {}
    for one in np.unique(what[there]):
        solid = one > COUNT * 2 and one < 250
        others = there & (what != one) & ~behind
        mask = (what == one) & there & (~behind | (one == MAT))
        around = there & skin if one == MAT else others & skin
        mask &= away_from(around, gap * (0.62 if solid else 0.5))
        mask &= away_from(others & ~skin, gap * (0.3 if solid else 0.42))
        round_off, soft, least = (0.03, 0.02, 0.2) if solid else (0.045, 0.05, 0.15)
        mask = cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_OPEN, disc(round_off * scale))
        mask = cv2.GaussianBlur(mask.astype(np.float32), (0, 0), soft * scale) > 0.5
        labels, areas = pieces(mask)
        mask = np.isin(labels, np.where(areas[1:] > (least * scale) ** 2)[0] + 1)
        key = int(one) if solid else role(one)
        out[key] = out.get(key, False) | mask
    return out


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
        "base": (bodyglyphs.BASE, 0.47),
        "helping": (color, 0.45),
        "main": (color, 1),
        **{n: (GOLD if name == "gold" else INK, k) for name, (n, k) in GEAR.items()},
    }
    order = sorted(k for k in drawn if isinstance(k, int))
    order += [k for k in ("base", "helping", "main") if k in drawn]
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
