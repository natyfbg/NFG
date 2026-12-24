"""One pose as a pile of clean shapes, the farthest first: what both the still pictures
(draw.py) and the moving ones (move.py) are made of.

Every limb is one smooth blob in the lightest gray with a few darker shapes on it (its
muscles, merged into as few as possible); every piece of equipment is one shape. A shape is
a ring of points for a smooth closed curve, in decimetres on the picture (x right, y down).
"""

import math
from collections import namedtuple

import cv2
import gear
import mesh
import numpy as np
import parts
from parts import COUNT, FEET, HAIR, HANDS, HEAD, KEYS, LIMBS
from raster import FAR, NOTHING, raster
from rig import Body, X

FINE = 42  # pixels for every decimetre while shapes are worked out
GAP = 0.13  # between two muscles, in decimetres
RIM = 0.085  # of light gray around the muscles of a limb
HALO = 0.12  # of background around whatever is in front of equipment, or is equipment
STEP = 0.42  # between two points of a curve
# Muscles that are one shape while none of them is lit: (limb, muscles).
MERGED = [
    ("trunk", ("chest", "chest_up")),
    ("trunk", ("abs1", "abs2", "abs3", "abs4")),
    ("trunk", ("obl1", "obl2", "serr1", "serr2", "serr3")),
    ("trunk", ("trap_u", "trap_m", "trap_l", "infra", "teres", "rhomb")),
    ("trunk", ("lat",)),
    ("trunk", ("erector", "erector2", "sacrum")),
    ("trunk", ("glute_max", "glute_med")),
    ("arm", ("delt_s", "delt_f", "delt_r")),
    ("arm", ("biceps", "brachialis", "tri_long", "tri_lat", "tri_med", "elbow")),
    ("fore", ("flex_a", "flex_b", "ext_a", "ext_b", "brachiorad")),
    ("thigh", ("rf", "vl", "vm", "tfl", "knee", "add", "sart", "bf", "st", "itb")),
    ("shin", ("tib_a", "tibia", "peron", "gast_m", "gast_l", "sol_m", "sol_l", "achilles")),
]
# Lit muscles that stay apart, because that's how one knows them.
APART = {"abs1", "abs2", "abs3", "abs4"}
# Parts that shrink to a sliver when the arm is up: the working one takes this much of them.
GROWS = {("chest", "chest_up"): 0.6, ("delt_s", "delt_f", "delt_r"): 1}
JOINTS = {  # round fillers where two limbs meet: (joint, radius)
    "arm": ("shoulder", 0.5),
    "fore": ("elbow", 0.33),
    "thigh": ("hip", 0.6),
    "shin": ("knee", 0.42),
}

# ring: points; paint: base, gray, far, helping, main, hair, or a material; halo: cut what's below
Shape = namedtuple("Shape", "name ring paint halo")


def figure(sex="male"):
    body = Body(sex)
    body.matrix, body.quads, body.limb, body.muscle = parts.load()
    body.corners = mesh.triangles(body.quads)
    if sex == "female":  # her hair, up
        cap = mesh.ball([0, 8.52, -0.02], np.diag([1.0, 1.03, 0.96]))
        body.hair = mesh.join(cap, mesh.ball([0, 9.5, -0.92], 0.47))
        body.thick = 0.9
    return body


def camera_of(view, seen, size, pad=1.13):
    """Turns 3D points into (x, y, depth) in decimetres, the picture `size` around `seen`."""
    a, e = math.radians(view["turn"]), math.radians(view.get("height", 0))
    toward = np.array([math.sin(a) * math.cos(e), math.sin(e), math.cos(a) * math.cos(e)])
    right = np.array([math.cos(a), 0, -math.sin(a)])
    up = np.cross(toward, right)
    seen = seen[seen[:, 1] > view.get("above", -99)]
    x, y = seen @ right, seen @ up
    tall = max(np.ptp(x) * size[1] / size[0], np.ptp(y)) * pad
    left = (x.max() + x.min()) / 2 - tall * size[0] / size[1] / 2
    top = (y.max() + y.min()) / 2 + tall / 2
    turned = np.stack([right, -up, -toward])
    return (lambda p: p @ turned.T + [-left, top, 50]), tall, toward


def disc(radius):
    radius = max(1, round(radius))
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1, 2 * radius + 1))


def ring_of(mask, soft, step=STEP):
    """The biggest piece of a mask as evenly spaced points on a smooth outline (or None)."""
    mask = cv2.GaussianBlur(mask.astype(np.float32), (0, 0), soft * FINE)
    found, _ = cv2.findContours(
        (mask > 0.5).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE
    )
    if not found:
        return None
    line = max(found, key=cv2.contourArea)[:, 0].astype(float)
    if len(line) < 12:
        return None
    ends = np.vstack([line, line[:1]])
    along = np.r_[0, np.cumsum(np.hypot(*np.diff(ends, axis=0).T))]
    count = max(7, round(along[-1] / FINE / step))
    at = np.linspace(0, along[-1], count, endpoint=False)
    points = np.stack([np.interp(at, along, ends[:, i]) for i in (0, 1)], 1)
    # The curve runs inside its points; move them out so that it follows the outline.
    before, after = np.roll(points, 1, 0), np.roll(points, -1, 0)
    points = points + (2 * points - before - after) / 6
    return (points + 0.5) / FINE


def curve(ring, dense=6):
    """The smooth closed curve of a ring (quadratic pieces between the points' middles)."""
    after = np.roll(ring, -1, 0)
    start, end = (np.roll(ring, 1, 0) + ring) / 2, (ring + after) / 2
    t = np.linspace(0, 1, dense, endpoint=False)[:, None, None]
    line = (1 - t) ** 2 * start + 2 * t * (1 - t) * ring + t**2 * end
    return line.transpose(1, 0, 2).reshape(-1, 2)


def posed(body, pose):
    """The skin's points, the hair's, the equipment, what the pose asked for, the camera."""
    gear.THINGS.clear()
    want, things, view = pose(body)
    points = body.matrix @ body.pose(want)
    things()
    hair = np.zeros((0, 3))
    if body.hair is not None:
        hair = body.hair[0] @ body.turns["head"].T + body.moves["head"]
    return points, hair, list(gear.THINGS), want, view


def frame_of(body, pose, size, times=(1,)):
    """The camera for a pose, or for all of a movement."""
    seen = []
    for body.t in times:
        points, hair, solids, _, view = posed(body, pose)
        seen += [points[::20], hair, *(p for p, *_ in solids)]
    return camera_of(view, np.vstack(seen), size)


def layers_of(body, pose, role, size, frame):
    """What's in the picture, in no order: [(name, its shapes, where it is, how deep)...],
    and the round fillers at the joints."""
    points, hair, solids, want, _ = posed(body, pose)
    look, tall, toward = frame
    aside = toward @ X
    far = None if abs(aside) < 0.5 else ("R" if aside > 0 else "L")
    flat = look(points)
    width, height = round(tall * size[0] / size[1] * FINE), round(tall * FINE)
    roomy = 2 * FINE  # shapes may stick out of the picture
    wide, high = width + 2 * roomy, height + 2 * roomy

    def on_screen(p):
        return np.c_[p[:, :2] * FINE + roomy, p[:, 2]]

    closed = {s for s in "LR" if "fist" + s in want}
    lit = {k: role(k) for k in KEYS}
    shift = lambda ring: None if ring is None else ring - 2  # noqa: E731
    layers = []
    for i, limb in enumerate(LIMBS):
        kind, side = limb.rstrip("LR") if limb[-1] in "LR" else limb, (
            limb[-1] if limb[-1] in "LR" else ""
        )
        chosen = body.limb == i
        if kind == "fore" and side in closed:
            fingers = body.fine_fingers(side)
            chosen &= ~fingers
        numbers = np.repeat(body.muscle[chosen], 2)
        corners = body.corners.reshape(-1, 2, 3)[chosen].reshape(-1, 3)
        spots = on_screen(flat)
        if kind == "fore" and side in closed:
            fist, faces = _fist(want, side)
            corners = np.vstack([corners, faces + len(spots)])
            numbers = np.r_[numbers, np.full(len(faces), HANDS["LR".index(side)])]
            spots = np.vstack([spots, on_screen(look(fist))])
        if kind == "head" and body.hair is not None:
            faces = body.hair[1]
            corners = np.vstack([corners, faces + len(spots)])
            numbers = np.r_[numbers, np.full(len(faces), HAIR)]
            spots = np.vstack([spots, on_screen(look(hair))])
        what, depth = raster(spots, corners, numbers, wide, high)
        there = what != NOTHING
        if there.any():
            layers.append((limb, _limb(limb, what, there, lit, far, shift), there, depth))
    for n, (p, faces, material) in enumerate(solids):
        what, depth = raster(on_screen(look(p)), faces, 0, wide, high)
        there = what != NOTHING
        if there.any():
            clean = cv2.morphologyEx(there.astype(np.uint8), cv2.MORPH_OPEN, disc(0.03 * FINE))
            ring = shift(ring_of(clean, 0.03, 0.3))
            name = f"{material}:{n}"
            shapes = [] if ring is None else [Shape(name, ring, material, True)]
            layers.append((name, shapes, there, depth))
    fillers = []
    for kind, (joint, radius) in JOINTS.items():
        for side in "LR":
            center = look(body.joint(joint, side)[None])[0]
            fillers.append(
                Shape(f"{joint}{side}", (center[:2], radius * body.thick), "base", False)
            )
    return layers, fillers


def stacked(names, order, touch):
    """What to draw, one after the other: a layer's name, "joints", or a layer's name with a
    "-" in front: only the clear space around it. `touch(a, b)`: whether two overlap."""
    out = []
    order = [names[i] for i in order]
    for at, name in enumerate(order):
        if ":" not in name and "joints" not in out:
            out.append("joints")
        out.append(name)
        if ":" in name:  # whoever is in front of equipment stands clear of it
            out += [f"-{b}" for b in order[at + 1 :] if ":" not in b and touch(name, b)]
    return out


def pile(body, pose, role, size=(400, 500)):
    """[Shape...] from far to near and the picture's height in decimetres.

    `role(key)`: "main", "helping" or "base"."""
    frame = frame_of(body, pose, size)
    layers, fillers = layers_of(body, pose, role, size, frame)
    of = {name: (shapes, there) for name, shapes, there, _ in layers}
    names, depths = [n for n, *_ in layers], [depth for *_, depth in layers]
    order = sort(votes(depths), [depth_of(d) for d in depths], names)
    out = []
    for name in stacked(names, order, lambda a, b: (of[a][1] & of[b][1]).any()):
        if name == "joints":
            out += fillers
        elif name[0] != "-":
            out += of[name][0]
        elif of[name[1:]][0]:
            out.append(of[name[1:]][0][0]._replace(paint="halo"))
    return out, frame[1]


def _fist(want, side):
    """A closed hand around whatever it holds, longer toward the wrist."""
    grip = want["palm" + side]
    fingers, palm, thumb = grip.T
    center = np.asarray(want["fist" + side], float) - fingers * 0.18
    return mesh.ball(center, np.stack([thumb * 0.54, fingers * 0.72, palm * 0.46], 1))


def depth_of(depth):
    seen = depth[::3, ::3]
    return np.median(seen[seen < FAR]) if (seen < FAR).any() else 0


def votes(depths):
    """For every two layers, where they overlap: how much more often the second is in front."""
    small = [d[::3, ::3] for d in depths]
    n = len(small)
    nearer = np.zeros((n, n))
    for a in range(n):
        for b in range(a + 1, n):
            both = (small[a] < FAR) & (small[b] < FAR)
            if both.any():
                nearer[a, b] = np.sign(small[a][both] - small[b][both]).sum()
                nearer[b, a] = -nearer[a, b]
    return nearer


def sort(nearer, distance, names):
    """From far to near: an order that goes against as few of the votes as it can. Equipment
    comes as early as it may: the clear space around whoever is in front of it is cut out of
    everything before."""
    left, out = set(range(len(distance))), []
    while left:
        # Whoever has nothing left behind it; if all do, the one with the least behind it.
        behind = {a: sum(max(0, nearer[b, a]) for b in left if b != a) for a in left}
        least = min(behind.values())
        free = [a for a in left if behind[a] <= least]
        first = max(free, key=lambda a: (":" in names[a], distance[a]))
        out.append(first)
        left.remove(first)
    return out


def _limb(limb, what, there, lit, far, shift):
    """A limb's blob and the shapes on it."""
    kind = limb[:-1] if limb[-1] in "LR" else limb
    side = limb[-1] if limb[-1] in "LR" else ""
    base = shift(ring_of(there, 0.07))
    if base is None:
        return []
    out = [Shape(limb, base, "base", False)]
    quiet = "far" if side and side == far else "gray"
    inside = cv2.distanceTransform(there.astype(np.uint8), cv2.DIST_L2, 5) > RIM * FINE
    if kind == "head":
        for name, number, paint in (("face", HEAD, "gray"), ("hair", HAIR, "hair")):
            mask = what == number
            if mask.any():
                out.append(_shape(name, mask, inside, paint, shift))
    groups = []
    for home, keys in MERGED:
        if home != kind:
            continue
        for s in side or "LR":
            offset = 0 if s == "L" else COUNT
            numbers = [KEYS.index(k) + offset for k in keys]
            here = np.isin(what, numbers)
            if not here.any():
                continue
            roles = {k: lit[k] for k in keys}
            for grown, share in GROWS.items():
                if set(grown) <= set(keys):
                    _grow(what, here, grown, offset, roles, share)
            for role in ("base", "helping", "main"):
                mine = [k for k in keys if roles[k] == role]
                apart = [[k] for k in mine if k in APART and role != "base"]
                rest = [k for k in mine if k not in APART or role == "base"]
                for some in apart + ([rest] if rest else []):
                    mask = np.isin(what, [KEYS.index(k) + offset for k in some])
                    if mask.any():
                        least = 0.7 if role == "base" and len(rest) < len(keys) else 0
                        groups.append((some[0] + s, mask, quiet if role == "base" else role, least))
    for i, number in enumerate(HANDS + FEET):
        if (what == number).any():
            groups.append((("hand", "hand", "foot", "foot")[i] + side, what == number, quiet, 0))
    order = {"base": 0, "gray": 0, "far": 0, "helping": 1, "main": 2}
    for name, mask, paint, least in sorted(groups, key=lambda g: order[g[2]]):
        out.append(_shape(name, mask, inside, paint, shift, least))
    return [s for s in out if s is not None]


def _grow(what, here, keys, offset, roles, share):
    """The working part takes more of its group."""
    mine = [KEYS.index(k) + offset for k in keys]
    main = [KEYS.index(k) + offset for k in keys if roles[k] == "main"]
    whole, seen = np.isin(what, mine), np.isin(what, main)
    if seen.any() and len(main) < len(mine):
        near = cv2.distanceTransform((~seen).astype(np.uint8), cv2.DIST_L2, 5)
        what[whole & (near <= np.quantile(near[whole], share))] = main[0]


def _shape(name, mask, inside, paint, shift, least=0):
    lit = paint in ("main", "helping")
    mask = cv2.distanceTransform(mask.astype(np.uint8), cv2.DIST_L2, 5) > GAP / 2 * FINE
    mask = (mask & inside).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, disc((0.07 if lit else 0.13) * FINE))
    ring = shift(ring_of(mask, 0.09 if lit else 0.12))
    if ring is None or cv2.contourArea(ring.astype(np.float32)) < max(least, 0.1 if lit else 0.16):
        return None
    return Shape(name, ring, paint, False)
