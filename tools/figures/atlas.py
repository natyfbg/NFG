"""Which muscle every spot on the skin belongs to, worked out once: `python atlas.py`.

The answer is a picture laid out like the body's skin (its UV map), so it stays put on the
body in any pose. Saved in ~/.cache/qiltsim-figures.
"""

from pathlib import Path

import bpy
import cv2
import numpy as np
from muscles import MUSCLES
from rig import Body, Z, hand, unit
from scipy.interpolate import make_interp_spline
from scipy.spatial import cKDTree

CACHE = Path.home() / ".cache" / "qiltsim-figures" / "atlas.npz"
SIZE = 4096
LEVEL = 3  # how often the body's faces are split
KEYS = list(MUSCLES)
COUNT = len(KEYS)  # the right side's muscles come after the left's
HANDS, FEET = (210, 211), (212, 213)  # left, right
HEAD, SKIN = 253, 254  # the head with the neck; joints and whatever else isn't a muscle
REACH = 0.27  # further than this from any muscle: joint, hand, foot
PARTS = ("arm", "leg", "torso")
BONES = {
    "arm": ("shoulder01", "upperarm", "lowerarm", "wrist", "finger", "metacarpal"),
    "leg": ("upperleg", "lowerleg", "foot", "toe", "pelvis"),
}


def map_pose(body):
    """Standing like the figure on the muscle map: arms a little out, palms forward."""
    want = {"shrug": -6, "grip": 8}
    for side, out in (("L", 1), ("R", -1)):
        shoulder, elbow, wrist = (
            body.rest(f"{n}.{side}") for n in ("upperarm01", "lowerarm01", "wrist")
        )
        upper, lower = np.radians(15), np.radians(18)
        want["hand" + side] = (
            shoulder
            + np.array([out * np.sin(upper), -np.cos(upper), 0]) * np.linalg.norm(elbow - shoulder)
            + np.array([out * np.sin(lower), -np.cos(lower), 0.05]) * np.linalg.norm(wrist - elbow)
        )
        want["elbow" + side] = [out * 0.25, 0, -1]
        want["palm" + side] = hand(side, [out * 0.3, -1, 0.03], Z)
        want["foot" + side] = [out * 1.25, body.rest(f"foot.{side}")[1] - 0.05, 0.1]
        want["knee" + side] = [out * 0.06, 0, 1]
        want["toe" + side] = unit([out * 0.3, 0, 1])
    return body.pose(want)


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def smooth_mesh(body, points, extra=None, without=None):
    """The body with its faces split and rounded; `without`: points whose faces to leave out."""
    keep = range(len(body.faces))
    if without is not None:
        keep = [i for i in keep if not without[body.faces[i]].all()]
    mesh = bpy.data.meshes.new("body")
    mesh.from_pydata([(x, -z, y) for x, y, z in points], [], [body.faces[i] for i in keep])
    layout = np.array([body.uvs[c] for i in keep for c in body.face_uvs[i]], np.float32).ravel()
    mesh.uv_layers.new(name="skin").data.foreach_set("uv", layout)
    for name, values in (extra or {}).items():
        attribute = mesh.attributes.new(name, "FLOAT", "POINT")
        attribute.data.foreach_set("value", values.astype(np.float32))
    thing = bpy.data.objects.new("body", mesh)
    bpy.context.collection.objects.link(thing)
    split = thing.modifiers.new("split", "SUBSURF")
    split.levels = split.render_levels = LEVEL
    return thing


def read_mesh(thing, names=()):
    fine = thing.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    count, corners = len(fine.vertices), len(fine.loops)
    points = np.zeros(count * 3, np.float32)
    fine.vertices.foreach_get("co", points)
    points = points.reshape(-1, 3)
    faces = np.zeros(corners, np.int32)
    fine.loops.foreach_get("vertex_index", faces)
    layout = np.zeros(corners * 2, np.float32)
    fine.uv_layers[0].data.foreach_get("uv", layout)
    values = {}
    for name in names:
        values[name] = np.zeros(count, np.float32)
        fine.attributes[name].data.foreach_get("value", values[name])
    points = np.stack([points[:, 0], points[:, 2], -points[:, 1]], 1)
    return points, faces.reshape(-1, 4), layout.reshape(-1, 4, 2), values


def part_weights(body):
    """How much every point belongs to an arm, a leg or the torso."""
    out = {}
    for part, starts in BONES.items():
        out[part] = body.weights[:, [n.startswith(starts) for n in body.names]].sum(1)
    out["torso"] = 1 - out["arm"] - out["leg"]
    shoulder = [n.startswith("shoulder01") for n in body.names]
    out["torso"] += body.weights[:, shoulder].sum(1)  # chest and back reach onto the shoulder
    return out


def lay_strands(points, weights):
    """Every muscle's strands as closely spaced points on the skin."""
    left = points[:, 0] > 0
    inside = {
        "arm": (weights["arm"] > 0.5) & left,
        "leg": (weights["leg"] > 0.35) & left,
        "torso": (weights["torso"] > 0.3) & (points[:, 0] > -0.1),
    }
    skin = {part: points[mask] for part, mask in inside.items()}
    trees = {part: cKDTree(p) for part, p in skin.items()}

    def on_skin(spot, part):
        p = skin[part]
        if spot[2] in ("f", "b"):
            far = np.hypot(p[:, 0] - spot[0], p[:, 1] - spot[1])
            near = far < 0.13 if (far < 0.13).any() else far < far.min() + 0.05
            depth = p[near, 2].max() if spot[2] == "f" else p[near, 2].min()
            return [spot[0], spot[1], depth]
        far = np.hypot(p[:, 1] - spot[1], p[:, 2] - spot[2])
        near = far < 0.16 if (far < 0.16).any() else far < far.min() + 0.05
        across = p[near, 0].max() if spot[0] == "s" else p[near, 0].min()
        return [across, spot[1], spot[2]]

    out = []
    for name, (_, part, thickness, strands) in MUSCLES.items():
        for strand in strands:
            spots = np.array([on_skin(s, part) for s in strand])
            last = len(spots) - 1
            curve = make_interp_spline(np.arange(last + 1), spots, k=min(2, last))
            line = curve(np.linspace(0, last, 6 * last + 1))
            touching = skin[part][trees[part].query(line)[1]]
            out.append((KEYS.index(name), part, thickness, line * 0.35 + touching * 0.65))
    return out


def scores(points, weights, strands):
    """How near every muscle is to every point; the lowest one has it."""
    out = np.full((len(points), COUNT * 2), 9.0, np.float32)
    for muscle, part, thickness, line in strands:
        for offset, mirror in ((0, 1), (COUNT, -1)):
            path = line * [mirror, 1, 1]
            near = ((points > path.min(0) - 0.9) & (points < path.max(0) + 0.9)).all(1)
            near = np.where(near & (points[:, 0] * mirror > -0.5))[0]
            if not len(near):
                continue
            p, best, steps = points[near], np.full(len(near), 9.0), len(path) - 1
            for i, (a, b) in enumerate(zip(path[:-1], path[1:])):
                along = b - a
                t = np.clip((p - a) @ along / (along @ along + 1e-9), 0, 1)
                away = np.linalg.norm(p - a - t[:, None] * along, axis=1)
                belly = 0.72 + 0.28 * np.sin(np.pi * np.clip((i + t) / steps, 0, 1))
                best = np.minimum(best, away - thickness * belly)
            least = 0.35 if part == "torso" else 0.75
            best = best + np.clip(least - weights[part][near], 0, 1) * 1.2
            column = muscle + offset
            out[near, column] = np.minimum(out[near, column], best)
    return out


def nearest_filled(filled):
    """For every texel, the index of the nearest filled one."""
    _, labels = cv2.distanceTransformWithLabels(
        1 - filled.astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL
    )
    y, x = np.where(filled)
    lookup = np.zeros(labels.max() + 1, np.int64)
    lookup[labels[y, x]] = y * SIZE + x
    return lookup[labels]


def make():
    body = Body()
    clear()
    names = part_weights(body)
    points, faces, layout, weights = read_mesh(smooth_mesh(body, map_pose(body), names), names)
    strands = lay_strands(points, weights)

    # Every texel's place on the body, by filling each little face densely.
    values = np.c_[points, weights["arm"], weights["leg"], weights["torso"]]
    texels = np.zeros((SIZE, SIZE, 6), np.float32)
    filled = np.zeros((SIZE, SIZE), bool)
    pixels = layout * SIZE
    span = np.clip(np.ceil((pixels.max(1) - pixels.min(1)).max(1)), 1, 24).astype(int)
    for size in np.unique(span):
        chosen = np.where(span == size)[0]
        steps = (np.arange(size * 2 + 1) + 0.5) / (size * 2 + 1)
        for a in steps:
            for b in steps:
                mix = np.array([(1 - a) * (1 - b), a * (1 - b), a * b, (1 - a) * b])
                x, y = np.einsum("i,fic->cf", mix, pixels[chosen]).astype(int).clip(0, SIZE - 1)
                texels[y, x] = np.einsum("i,fic->fc", mix, values[faces[chosen]])
                filled[y, x] = True

    where = np.where(filled.ravel())[0]
    flat = texels.reshape(-1, 6)[where]
    owner = np.full(SIZE * SIZE, SKIN, np.uint8)
    for start in range(0, len(where), 600000):
        piece = flat[start : start + 600000]
        table = scores(piece[:, :3], dict(zip(PARTS, piece[:, 3:].T)), strands)
        best = table.argmin(1)
        free = table.min(1) > REACH
        best[free] = SKIN
        side = (piece[:, 0] < 0).astype(int)
        arm, leg, torso = piece[:, 3] > 0.5, piece[:, 4] > 0.5, piece[:, 5] > 0.5
        for limb, names in ((arm & (piece[:, 1] < 1.2), HANDS), (leg & (piece[:, 1] < -6.9), FEET)):
            best[limb] = np.array(names)[side[limb]]
        best[free & torso & (piece[:, 1] > 5.9)] = HEAD
        owner[where[start : start + 600000]] = best
    owner = owner.reshape(SIZE, SIZE)

    # Stray specks go to the muscle around them; the layout's edges spill over a little.
    speck = np.zeros((SIZE, SIZE), bool)
    for one in np.unique(owner[filled]):
        _, labels, stats, _ = cv2.connectedComponentsWithStats((owner == one).astype(np.uint8))
        speck |= np.isin(labels, np.where(stats[1:, 4] < 2600)[0] + 1)
    owner = owner.ravel()[nearest_filled(filled & ~speck)]
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(CACHE, owner=owner)
    print(f"{filled.sum():,} texels, {COUNT} muscles a side, in {CACHE}")


if __name__ == "__main__":
    make()
