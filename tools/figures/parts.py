"""What every little face of the body belongs to: a limb (or head or trunk) and a muscle.

Worked out once from muscles.py, on the body standing like the muscle map, and kept in
~/.cache/qiltsim-figures. Both bodies have the same faces, so one answer does for both.
"""

from pathlib import Path

import mesh
import numpy as np
from muscles import MUSCLES
from rig import Body, Z, hand, unit
from scipy.interpolate import make_interp_spline
from scipy.spatial import cKDTree

CACHE = Path.home() / ".cache" / "qiltsim-figures" / "parts.npz"
FINER = 2  # how often the body's faces are split
KEYS = list(MUSCLES)
COUNT = len(KEYS)  # the right side's muscles come after the left's
REACH = 0.27  # further than this from any muscle: a joint
HEAD, HANDS, FEET, HAIR, JOINT = 200, (201, 202), (203, 204), 205, 206
LIMBS = ["head", "trunk", "armL", "armR", "foreL", "foreR", "thighL", "thighR", "shinL", "shinR"]
BONES = {
    "head": (
        "neck",
        "head",
        "jaw",
        "tongue",
        "eye",
        "orbicularis",
        "oris",
        "levator",
        "risorius",
        "special",
        "temporalis",
    ),
    "arm": ("upperarm",),
    "fore": ("lowerarm", "wrist", "finger", "metacarpal"),
    "thigh": ("upperleg",),
    "shin": ("lowerleg", "foot", "toe"),
}
# Muscles whose limb isn't the one their skin moves with.
HOME = {"arm": "arm", "torso": "trunk", "leg": "thigh"}
TRUNK = ("glute_max", "glute_med")
FORE = ("brachiorad", "flex_a", "flex_b", "ext_a", "ext_b")
SHIN = ("gast_m", "gast_l", "sol_m", "sol_l", "tib_a", "peron", "tibia", "achilles")


def home(key):
    if key in TRUNK:
        return "trunk"
    if key in FORE:
        return "fore"
    return "shin" if key in SHIN else HOME[MUSCLES[key][1]]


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


def _strands(points, weights):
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


def _scores(points, weights, strands):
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


def _share(body, starts):
    return body.weights[:, [n.startswith(starts) for n in body.names]].sum(1)


def make():
    body = Body()
    matrix, quads, _ = mesh.smooth(len(body.points), body.faces, FINER)
    points = matrix @ map_pose(body)
    arm = _share(body, ("shoulder01", "upperarm", "lowerarm", "wrist", "finger", "metacarpal"))
    leg = _share(body, ("upperleg", "lowerleg", "foot", "toe", "pelvis"))
    girdle = _share(body, ("shoulder01",))  # chest and back reach onto the shoulder
    weights = {"arm": matrix @ arm, "leg": matrix @ leg, "torso": matrix @ (1 - arm - leg + girdle)}
    strands = _strands(points, weights)
    centers = points[quads].mean(1)
    table = _scores(centers, {k: w[quads].mean(1) for k, w in weights.items()}, strands)
    muscle = table.argmin(1)
    muscle[table.min(1) > REACH] = JOINT

    # The limb each face moves with.
    right = centers[:, 0] < 0
    shares = {k: (matrix @ _share(body, v))[quads].mean(1) for k, v in BONES.items()}
    shares["trunk"] = 1 - sum(shares.values())
    names = list(shares)
    limb = np.array(names)[np.stack([shares[n] for n in names]).argmax(0)]
    for i, key in enumerate(KEYS):
        limb[(muscle == i) | (muscle == i + COUNT)] = home(key)
    muscle[(muscle == JOINT) & (limb == "head")] = HEAD
    limb[(muscle < COUNT * 2) & (limb == "head")] = "trunk"
    for side in (0, 1):
        here = right == bool(side)
        muscle[here & (limb == "fore") & (centers[:, 1] < 1.2)] = HANDS[side]
        muscle[here & (limb == "shin") & (centers[:, 1] < -6.9)] = FEET[side]
    number = np.array(
        [LIMBS.index(n if n in LIMBS else n + "LR"[int(r)]) for n, r in zip(limb, right)]
    )
    # Joints go with the nearest muscle of their limb.
    for i in range(len(LIMBS)):
        open_, known = ((number == i) & (muscle == JOINT)), ((number == i) & (muscle != JOINT))
        if open_.any() and known.any():
            muscle[open_] = muscle[known][cKDTree(centers[known]).query(centers[open_])[1]]
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        CACHE,
        data=matrix.data,
        indices=matrix.indices,
        indptr=matrix.indptr,
        shape=matrix.shape,
        quads=quads,
        limb=number,
        muscle=muscle,
    )
    print(f"{len(quads):,} faces, in {CACHE}")


def load():
    from scipy.sparse import csr_matrix

    if (
        not CACHE.exists()
        or CACHE.stat().st_mtime < Path(__file__).with_name("muscles.py").stat().st_mtime
    ):
        make()
    kept = np.load(CACHE)
    matrix = csr_matrix((kept["data"], kept["indices"], kept["indptr"]), kept["shape"])
    return matrix, kept["quads"], kept["limb"], kept["muscle"]


if __name__ == "__main__":
    make()
