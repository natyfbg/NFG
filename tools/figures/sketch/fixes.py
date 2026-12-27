"""What a detailed drawing needs that the flat one didn't: some poses put right, and things
that look like themselves. The moving pictures keep the poses as they are in `poses/`."""

import math

import gear
import mesh
import numpy as np
import world as W
from poses import POSES
from rig import X, hand, turn, unit
from stance import SIDES, arm, arms, grip

Y, Z = np.array([0, 1.0, 0]), np.array([0, 0, 1.0])


def also(name, extra):
    f = POSES[name]

    def pose(body, f=f):
        want, things, view = f(body)
        return want, (lambda: (things(), extra(body, want))), view

    POSES[name] = pose


def instead(name, change):
    f = POSES[name]

    def pose(body, f=f):
        want, things, view = f(body)
        r = change(body, want, things, view)
        return r or (want, things, view)

    POSES[name] = pose


# --- a machine to pull down on
def tower(body, want):
    gear.box((0, 9.6, 5.6), (0.8, 19.2, 0.8), "frame")
    gear.box((0, 19.0, 3.4), (0.62, 0.62, 5.0), "frame")
    gear.box((0, 0.16, 3.2), (0.7, 0.32, 6.4), "frame")
    gear.box((0, 0.16, 5.6), (3.6, 0.32, 0.8), "frame")
    gear.box((0, 6.5, 4.0), (0.42, 0.42, 3.2), "frame")
    gear.cylinder((-2.5, 6.42, 2.55), (2.5, 6.42, 2.55), 0.42, "pad")


for n in (
    "lat-pulldown",
    "wide-grip-lat-pulldown",
    "close-grip-lat-pulldown",
    "reverse-grip-lat-pulldown",
):
    also(n, tower)


def tower1(body, want):
    x = float(want["fistL"][0])
    tower(body, want)
    if abs(x) > 0.6:
        gear.box((x / 2, 19.0, 1.7), (abs(x) + 0.7, 0.5, 0.5), "frame")


also("single-arm-lat-pulldown", tower1)


# --- a backpack
def pack(c, turned=None):
    c = np.asarray(c, float)
    gear._keep(W.rbox(c, (2.7, 3.3, 1.5), turned, 0.62, 7), "bag")
    gear._keep(W.rbox(c + [0, -0.55, 0.72], (2.0, 1.7, 0.75), turned, 0.30, 6), "bag")
    gear._keep(W.rbox(c + [0, 0.92, 0.62], (2.1, 0.16, 0.42), turned, 0.07, 3), "strap")
    t = np.linspace(0, np.pi, 13)
    gear.tube(
        [c + [-0.62 * math.cos(a), 1.55 + 0.42 * math.sin(a) ** 0.8, -0.05] for a in t],
        0.11,
        "strap",
    )
    for s in (1, -1):
        gear.tube(
            [
                c + [s * 0.75, 1.45, -0.62],
                c + [s * 1.0, 0.7, -1.05],
                c + [s * 1.08, -0.3, -1.12],
                c + [s * 1.05, -1.35, -0.66],
            ],
            0.13,
            "strap",
        )


def at_hands(want):
    return (np.asarray(want["fistL"], float) + np.asarray(want["fistR"], float)) / 2


for n in ("backpack-curl", "backpack-row"):
    instead(n, lambda b, w, t, v: (w, lambda: pack(at_hands(w) - Y * 1.93), v))


# --- towels over a bar
def towels(body, want, things, view):
    bar = np.array([0, 17.4, 0.3])

    def draw():
        gear.cylinder(bar - X * 5.4, bar + X * 5.4, 0.17)
        for s in (1, -1):
            c = np.asarray(want["fist" + ("L" if s > 0 else "R")], float)
            top = np.array([c[0], 17.42, 0.3])
            prof = [
                (-0.26, 0.02),
                (-0.24, 0.30),
                (0.05, 0.34),
                (0.5, 0.25),
                (1.1, 0.17),
                (1.9, 0.17),
                (2.5, 0.24),
                (3.3, 0.36),
                (3.9, 0.40),
                (3.92, 0.02),
            ]
            gear._keep(W.lathe(top, np.array([0, -1.0, 0]), prof, 28), "cloth")

    return want, draw, view


for n in ("towel-dead-hang", "towel-pull-up"):
    instead(n, towels)


# --- the band comes down in front and loops under the feet
def band(body, want, things, view):
    bar = np.array([0, 17.4, 0.3])
    hip = np.asarray(want["hip"], float)
    f = np.asarray(want["footL"], float)

    def draw():
        gear.cylinder(bar - X * 5.4, bar + X * 5.4, 0.17)
        low = np.array([0, f[1] - 0.62, f[2] - 0.55])
        for s in (1, -1):
            gear.tube(
                [
                    bar + [s * 0.12, 0.2, 0.05],
                    [s * 0.3, hip[1] + 3, 1.9],
                    [s * 0.6, hip[1] - 1.0, 1.55],
                    [s * 1.05, f[1] + 0.4, f[2] + 0.9],
                    low + [s * 1.05, 0, 0],
                ],
                0.12,
                "rubber",
            )
        gear.tube([low - X * 1.05, low + X * 1.05], 0.12, "rubber")

    return want, draw, view


instead("band-assisted-pull-up", band)
# --- straps hang from somewhere
also(
    "inverted-row",
    lambda b, w: (
        gear.cylinder((0, 15.5, -2.6), (0, 19.5, -2.6), 0.13, "iron"),
        gear.cylinder((-4.6, 19.5, -2.6), (4.6, 19.5, -2.6), 0.2, "frame"),
    ),
)


# --- hands kept off the face
def low_hands(b, w, t, v):
    arms(b, w, [0.12, -0.95, 0.55], [-0.62, 0.12, 0.75], [0, 1, 0])


for n in ("lateral-lunge", "cossack-squat"):
    instead(n, low_hands)


def cross(b, w, t, v):
    b.place(w)
    w["handR"] = b.joint("elbow", "L") + np.array([-0.55, -0.35, 0.62])
    w["palmR"] = hand("R", [0.75, 0.75, -0.05], [0, 0.05, -1])
    w["elbowR"] = [-0.7, -1, 0.25]
    w["grip"] = 0


instead("cross-body-shoulder-stretch", cross)


# --- dips: the shoulders come up with the elbows, not quite as deep
def dips(b, w, t, v):
    w["hip"] = np.asarray(w["hip"], float) + [0, 0.45, 0]
    w["shrug"] = 10


for n in ("chest-dip", "counter-dip", "assisted-dip", "weighted-dip"):
    instead(n, dips)


def pad_up(b, w, t, v):
    def draw():
        n = len(gear.THINGS)
        t()
        for p, f, m in gear.THINGS[n:]:
            if m == "pad":
                p[:, 1] += 0.55
            elif abs(p[:, 0]).max() < 0.5:  # and its post
                p[p[:, 1] > 2, 1] += 0.55

    return w, draw, v


instead("assisted-dip", pad_up)
# --- a wall as wide as the arms
instead(
    "wall-slide",
    lambda b, w, t, v: (w, lambda: gear.box((0, 10.4, -1.6), (15.5, 20.8, 0.5), "frame"), v),
)
# --- the kickback's handle belongs to the machine
also("cable-glute-kickback", lambda b, w: gear.box((0, 11.6, 5.3), (0.42, 0.42, 1.3), "frame"))
instead("incline-dumbbell-press", lambda b, w, t, v: (w, t, {**v, "turn": 12, "height": 34}))

view = lambda **k: (lambda b, w, t, v: (w, t, {**v, **k}))


def fists(deg):
    return lambda b, w, t, v: w.update(grip=deg)


RUNS = """outdoor-run hill-sprint shuttle-run treadmill-run high-knees butt-kicks stair-run shadow-boxing
lateral-shuffle skater-jump"""
for n in RUNS.split():
    instead(n, fists(88))
for n in "treadmill-walk incline-treadmill-walk brisk-walk stair-climber".split():
    instead(n, fists(62))
# hands on the blocks, not in them
instead("deficit-push-up", lambda b, w, t, v: w.update(on=0.9))
# nothing in front of a face; the working side toward us
instead("arnold-press", view(turn=-4))
instead("cable-lateral-raise", view(turn=172))
instead("ez-bar-preacher-curl", view(turn=78))
instead("machine-preacher-curl", view(turn=78))
instead("wall-push-up", view(turn=106, height=10))
instead("ez-bar-overhead-triceps-extension", lambda b, w, t, v: w.update(holds=True))
instead("frog-pump", view(turn=100, height=5))
instead("plank-shoulder-tap", view(turn=20, height=10))


# a plate that lies on the back
def plate_on(b, w, t, v):
    def draw():
        gear.mat((0, -1.6), (6.4, 17.0))
        b.place(w)
        at = b.where("spine02", [0, 3.7, -1.15])
        out = turn(X, 84) @ -Z
        S = b.matrix @ b._skin()
        near = S[(np.abs(S[:, 0]) < 1.2) & (np.abs((S - at) @ (turn(X, 84) @ Y)) < 1.3)]
        at = at + out * ((near @ out).max() - at @ out - 0.28)
        gear.cylinder(at, at + out * 0.45, 1.5, "rubber", 0.08)

    return w, draw, v


for n in ("weighted-push-up", "weighted-plank"):
    instead(n, plate_on)


# a doorway taller than the hands
def door(b, w, t, v):
    def draw():
        n = len(gear.THINGS)
        t()
        ys = [p[:, 1].max() for p, f, m in gear.THINGS[n:]]
        hi = max(ys)
        for p, f, m in gear.THINGS[n:]:
            p[p[:, 1] > hi * 0.55, 1] += 1.9

    return w, draw, v


instead("doorway-chest-stretch", door)


# a towel is cloth
def towel(b, w, t, v):
    low = np.array([0.9, 2.6, 4.2])

    def draw():
        for s in "LR":
            hand_ = np.asarray(w["fist" + s], float)
            way = hand_ - low
            half = np.linalg.norm(way) / 2
            wide = [(-half - 0.05, 0.05), (-half, 0.26), (0, 0.21), (half, 0.16)]
            wide += [(half + 0.7, 0.27), (half + 0.75, 0.03)]
            gear._keep(W.lathe((hand_ + low) / 2, unit(way), wide, 26), "cloth")
        gear.tube([[1.2, 2.6, 4.2], [0.9, 2.35, 4.15], [0.6, 2.6, 4.2]], 0.24, "cloth")

    return w, draw, v


instead("isometric-towel-curl", towel)


# the bench's post reaches its pad
def post(b, w, t, v):
    def draw():
        n = len(gear.THINGS)
        t()
        new = gear.THINGS[n:]
        pad = [p for p, f, m in new if m == "pad"]
        fr = [p for p, f, m in new if m == "frame"]
        if pad and fr:
            tall = max(fr, key=lambda p: np.ptp(p[:, 1]))
            hi = pad[0]
            cz = tall[:, 2].mean()
            under = hi[np.abs(hi[:, 2] - cz) < 0.9]
            y = under[:, 1].mean() if len(under) else hi[:, 1].mean()
            tall[tall[:, 1] > tall[:, 1].mean(), 1] += max(0, y - tall[:, 1].max())

    return w, draw, v


for n in (
    "spider-curl",
    "chest-supported-dumbbell-row",
    "chest-supported-barbell-row",
    "chest-supported-dumbbell-reverse-fly",
):
    if n in POSES:
        instead(n, post)


# a bottle of water
def bottle(b, w, t, v):
    def draw():
        for s in "LR":
            at = np.asarray(w["fist" + s], float)
            way = np.asarray(w["palm" + s])[:, 2]
            way = way / np.linalg.norm(way)
            gear._keep(
                W.lathe(
                    at,
                    way,
                    [
                        (-1.15, 0.02),
                        (-1.13, 0.36),
                        (-0.9, 0.42),
                        (-0.45, 0.42),
                        (-0.3, 0.36),
                        (0.3, 0.36),
                        (0.45, 0.42),
                        (0.85, 0.42),
                        (1.15, 0.24),
                        (1.22, 0.17),
                        (1.24, 0.02),
                    ],
                    30,
                ),
                "bottle",
            )
            gear._keep(
                W.lathe(
                    at + way * 1.33,
                    way,
                    [(-0.12, 0.02), (-0.12, 0.20), (0.10, 0.20), (0.11, 0.02)],
                    24,
                ),
                "cloth",
            )

    return w, draw, v


instead("water-bottle-lateral-raise", bottle)

# hands on something the check can't tell: the sides of a seat, a post, each other
HOLD = """leg-extension leg-press leg-press-calf-raise lying-leg-curl dragon-flag
overhead-dumbbell-extension hip-abduction-machine hip-adduction-machine
leaning-cable-lateral-raise pallof-press russian-twist cossack-squat
lateral-lunge"""
for n in HOLD.split():
    instead(n, lambda b, w, t, v: w.update(holds=True))

# a post stands on something
for n, z in (("assisted-pull-up", -3.4), ("assisted-dip", -2.6)):
    also(n, lambda b, w, z=z: gear.box((0, 0.16, z), (2.6, 0.32, 2.2), "frame"))


# turning the arm in: before it goes behind the body, so the hand and the cable are in sight
def turned_in(b, w, t, v):
    arm(b, w, "L", [0.16, -1, 0.02], [0.85, 0.05, 0.55], Y)
    at = w["fistL"]

    def draw():
        gear.cable(at, (8.2, at[1], 2.6))
        gear.pulley((8.2, at[1], 2.6), (0, 0, 1))
        gear.box((8.2, 7.6, 2.1), (0.7, 15.2, 0.7), "frame")
        gear.box((8.2, 0.16, 2.1), (2.6, 0.32, 2.4), "frame")

    return w, draw, v


instead("cable-internal-rotation", turned_in)


# both hands on the rope, one above the other
def chop(b, w, t, v):
    middle, pulley = np.array([2.2, 9.4, 2.8]), np.array([-7.0, 16.0, 1.6])
    way = unit(middle - pulley)
    grip(b, w, "R", middle - way * 0.42, -way, [-1, -0.6, 0])
    grip(b, w, "L", middle + way * 0.46, -way, [1, -0.6, 0])

    def draw():
        gear.cable(middle - way * 1.1, pulley)
        gear.tube([middle - way * 1.1, middle + way * 1.1], 0.15, "strap")
        gear.THINGS.append((*mesh.ball(middle + way * 1.15, 0.26, 12, 24), "strap"))
        gear.pulley(pulley, (0, 0, 1))
        gear.box((pulley[0] - 0.3, 8.6, 1.0), (0.7, 17.2, 0.7), "frame")
        gear.box((pulley[0] - 0.3, 0.16, 1.0), (2.4, 0.32, 3.4), "frame")

    return w, draw, v


instead("cable-woodchop", chop)


# --- the forearm and the palm on the mat, the free hand open
def on_forearm(b, w, t, v):
    w["palmL"] = hand("L", [0, 0, 1], [0, -1, 0])
    w["palmR"] = hand("R", [0, 1, 0.05], [0, 0, 1])
    w["grip"] = 0
    return w, t, {**v, "turn": -30, "height": 12}


for n in ("side-plank", "copenhagen-plank", "star-plank"):
    instead(n, on_forearm)


# --- the free hand behind the head
def to_the_head(b, w, t, v):
    b.place(w)
    head = b.where("head", [0, 8.2, -0.35])
    side = b.turns["head"]
    w["handR"] = head + side @ [-1.0, 0.1, -0.35]
    w["palmR"] = side @ hand("R", [0.55, 0.6, -0.45], [1, -0.1, 0.35])
    w["elbowR"] = [-1, 0.35, 0.1]
    w["grip"] = 0


instead("dumbbell-side-bend", to_the_head)


# --- handles where the hands are
def handles(b, w, t, v):
    tops = {
        s: np.asarray(w["fist" + s], float) - [0.5 if s == "L" else -0.5, 0.5, 2.0] for s in "LR"
    }

    def draw():
        t()
        for s, k in (("L", 1), ("R", -1)):
            at = np.asarray(w["fist" + s], float)
            gear.cylinder(at - X * 0.62, at + X * 0.62, 0.15, "steel")
            gear.tube([at + X * k * 0.62, tops[s] + [k * 0.62, 0.85, 0.4]], 0.14, "steel")

    return w, draw, v


instead("hack-squat", handles)


def raise_handles(b, w, t, v):
    arms(b, w, [1, -0.12, 0.1], [0.12, -0.1, 1], [0, 1, 0])

    def draw():
        t()
        for s, k in (("L", 1), ("R", -1)):
            at = np.asarray(w["fist" + s], float)
            pad = b.joint("elbow", s) + [k * 0.75, 0, 1.6]
            gear.cylinder(at - Y * 0.7, at + Y * 0.7, 0.15, "steel")
            gear.tube([at + Y * 0.7, [pad[0], at[1] + 0.7, pad[2] + 0.4], pad], 0.14, "frame")

    return w, draw, v


instead("machine-lateral-raise", raise_handles)


# --- a towel to pull on
def pulled_towel(b, w, t, v):
    for side, s in SIDES:
        arm(b, w, side, [s * 0.9, 0.0, -0.4], [s * 0.3, 0.0, 1], X * -s)

    def draw():
        t()
        a, z = (np.asarray(w["fist" + s], float) for s in "RL")
        half = np.linalg.norm(z - a) / 2
        wide = [(-half - 0.75, 0.05), (-half - 0.7, 0.28), (-half, 0.15), (0, 0.2)]
        wide += [(-x, r) for x, r in wide[2::-1]]
        gear._keep(W.lathe((a + z) / 2, unit(z - a), wide, 26), "cloth")

    return w, draw, v


instead("lying-towel-pull", pulled_towel)


# --- the hand reaches the floor
def reach_down(b, w, t, v):
    w["pelvis"], w["hip"] = turn(X, 58), np.array([0, 3.7, -0.8])
    w["chest"], w["head"] = turn(Y, 40) @ turn(X, 74), turn(Y, 20) @ turn(X, 30)
    arm(b, w, "L", [0.35, 1, 0.1], [0.1, 1, 0])
    b.place(w)
    under = b.joint("shoulder", "R")
    w["handR"] = [under[0] - 0.9, 0.5, under[2] + 0.5]
    w["grip"] = 0
    return w, t, v


instead("world-s-greatest-stretch", reach_down)


# --- one hand pulls the other one's fingers back
def pull_fingers(b, w, t, v):
    w["chest"] = turn(Y, 22)
    arm(b, w, "L", [-0.15, -0.2, 1], [-0.3, 0.02, 1])
    b.place(w)
    w["handR"] = np.asarray(w["handL"], float) + [-1.2, 0.95, 0.7]
    w["palmR"], w["elbowR"] = hand("R", [1, 0.15, -0.1], [0, 0, -1]), [-1, -0.7, 0]
    w["grip"] = 0
    return w, t, v


instead("wrist-stretch", pull_fingers)

instead("standing-quad-stretch", lambda b, w, t, v: w.update(relaxed="R"))
instead("plank", fists(88))


# --- a cable ends in a handle, and that's what the hand holds
def handle(at, thumb, far, half=0.62):
    """A D-handle in the hand at `at`; gives the place where the cable hooks on."""
    at, way, thumb = np.asarray(at, float), unit(np.asarray(far, float) - at), unit(thumb)
    out = way - thumb * (way @ thumb)
    hook = at + way * 1.35
    gear.cylinder(at - thumb * half, at + thumb * half, 0.15, "steel")
    for k in (1, -1):
        side = at + thumb * half * k
        gear.tube([side, side + unit(out) * 0.35, hook], 0.075, "strap")
    return hook


def with_handles(b, w, t, v):
    def draw():
        plain = gear.cable

        def cable(a, z):
            a, z = np.asarray(a, float), np.asarray(z, float)
            for s in "LR":
                if "fist" + s in w and np.linalg.norm(a - w["fist" + s]) < 0.3:
                    a = handle(w["fist" + s], np.asarray(w["palm" + s])[:, 2], z)
                    break
            plain(a, z)

        gear.cable = cable
        try:
            t()
        finally:
            gear.cable = plain

    return w, draw, v


HANDLES = """cable-fly high-to-low-cable-fly low-to-high-cable-fly high-cable-curl
bayesian-cable-curl cable-lateral-raise behind-the-back-cable-lateral-raise
leaning-cable-lateral-raise cable-reverse-fly cable-x-fly cable-triceps-kickback
cable-external-rotation cable-internal-rotation band-external-rotation skierg"""


# --- pushing away from two posts, one behind each shoulder
def two_posts(b, w, t, v):
    def draw():
        for s, k in SIDES:
            top = np.array([k * 3.6, 12.4, -5.6])
            gear.cable(w["fist" + s], top)
            gear.pulley(top, (1, 0, 0))
            gear.post(k * 3.6, -6.2, 15.6)

    return w, draw, v


for n in ("standing-cable-chest-press", "band-chest-press"):
    instead(n, two_posts)
    HANDLES += " " + n


# --- both hands on one handle, one above the other
def one_handle(b, w, t, v):
    spot, far = np.array([0, 11.8, 5.2]), np.array([-7.0, 11.8, 1.6])
    grip(b, w, "R", spot - Y * 0.44, Y, [-1, -0.6, 0])
    grip(b, w, "L", spot + Y * 0.46, Y, [1, -0.6, 0])

    def draw():
        gear.cable(handle(spot, Y, far, 1.15), far)
        gear.pulley(far, (0, 0, 1))
        gear.box((far[0] - 0.3, 8.6, 1.0), (0.7, 17.2, 0.7), "frame")
        gear.box((far[0] - 0.3, 0.16, 1.0), (2.4, 0.32, 3.4), "frame")

    return w, draw, v


instead("pallof-press", one_handle)


# --- leaning away: the other hand on a grip of the post
def post_grip(b, w, t, v):
    def draw():
        t()
        at = np.asarray(w["fistR"], float)
        gear.cylinder(at - Y * 0.75, at + Y * 0.75, 0.15, "steel")
        for k in (1, -1):
            gear.tube([at + Y * k * 0.75, [-4.4, at[1] + k * 0.75, 0.4]], 0.13, "steel")

    return w, draw, v


instead("leaning-cable-lateral-raise", post_grip)
instead("leaning-cable-lateral-raise", view(turn=172))
for n in HANDLES.split():
    instead(n, with_handles)


# --- the band in sight, from behind
def apart(b, w, t, v):
    arms(b, w, [1, -0.02, 0.75], [0.85, 0.02, 1], [0, 1, 0])
    a, z = (np.asarray(w["fist" + s], float) for s in "RL")

    def draw():
        gear.tube([a, z], 0.14, "rubber")

    return w, draw, {**v, "turn": 142, "height": 20}


instead("band-pull-apart", apart)


# --- the bands hang from a bar like the one for pull-ups
def long_bar(b, w, t, v):
    def draw():
        t()
        gear.cylinder((-5.4, 18.6, 1.7), (5.4, 18.6, 1.7), 0.2, "frame")

    return w, draw, v


instead("band-lat-pulldown", long_bar)


# --- a loop of band around both legs, under the knees
def loop(b, w, t, v):
    def draw():
        spots = [b.joint("knee", s) * 0.72 + np.asarray(w["foot" + s], float) * 0.28 for s in "LR"]
        path = []
        for at, k in zip(spots, (1, -1)):
            for a in np.linspace(90, -90, 9) if k > 0 else np.linspace(-90, -270, 9):
                r = math.radians(a)
                path.append(at + [0.78 * math.cos(r), 0, 0.12 + 0.82 * math.sin(r)])
        path, n = np.array(path), len(path)
        out = path - path.mean(0)
        out = 0.07 * out / np.linalg.norm(out, axis=1, keepdims=True)
        ring = [path + out - Y * 0.27, path + out + Y * 0.27, path - out + Y * 0.27]
        ring.append(path - out - Y * 0.27)
        i = np.arange(n)
        j = (i + 1) % n
        quads = [
            np.stack([c * n + i, c * n + j, d * n + j, d * n + i], 1)
            for c, d in ((0, 1), (1, 2), (2, 3), (3, 0))
        ]
        gear._keep((np.vstack(ring), mesh.triangles(np.vstack(quads))), "rubber")

    return w, draw, v


instead("banded-lateral-walk", loop)
instead("low-cable-face-pull", view(turn=112))
instead("flat-dumbbell-fly", view(turn=155, height=30))


# --- the runner's back foot pushes off from the hill
def on_the_hill(b, w, t, v):
    slope = math.tan(math.radians(12))
    drop = min(w["foot" + s][1] - slope * w["foot" + s][2] for s in "LR") - 0.86 - 1.05
    for k in ("hip", "footL", "footR", "fistL", "fistR", "handL", "handR"):
        if w.get(k) is not None:
            w[k] = np.asarray(w[k], float) - [0, drop, 0]


instead("hill-sprint", on_the_hill)


# --- the plates hang from the fingers by their rims
def rims(b, w, t, v):
    w["bar"], w["holds"] = 0.3, True

    def draw():
        for s in "LR":
            at = np.asarray(w["fist" + s], float) - Y * 1.38
            gear.cylinder(at - X * 0.27, at + X * 0.27, 1.5, "rubber", 0.08)

    return w, draw, {**v, "above": 3.4}


instead("plate-pinch-hold", rims)


# --- handles under the head of the bench
def under_bench(b, w, t, v):
    def draw():
        t()
        for s, k in SIDES:
            at = np.asarray(w["fist" + s], float)
            gear.cylinder(at - Z * 0.8, at + Z * 0.7, 0.15, "steel")
            gear.tube([at - Z * 0.8, [k * 0.3, 3.3, at[2] - 1.6]], 0.15, "steel")

    return w, draw, v


instead("lying-leg-curl", under_bench)


# --- the bent knee hugged by the other arm
def hug(b, w, t, v):
    w["chest"], w["head"] = turn(Y, 44), turn(Y, 62)
    b.place(w)
    w.pop("fistR", None)
    w["handR"] = b.joint("knee", "L") + np.array([0.75, -0.6, 0.75])
    w["palmR"], w["elbowR"] = hand("R", [0.9, -0.3, -0.35], [-0.4, 0, -1]), [-0.4, -0.6, 0.8]
    w["grip"] = 0
    return w, t, {**v, "turn": 96, "height": 12}


instead("seated-spinal-twist", hug)


# --- the guard: the back hand by the chin, its palm turned in
def guard(b, w, t, v):
    arm(b, w, "L", [0.3, -1, 0.35], [-0.3, 1, 0.5], [0.35, 0, -1])


instead("shadow-boxing", guard)
