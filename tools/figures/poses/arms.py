"""Curls, extensions, forearms."""

from functools import partial

import gear
import numpy as np
from rig import X, Y, Z, hand, turn, unit
from stance import (
    NEAR,
    SIDES,
    arm,
    arms,
    bells,
    foot,
    grips,
    lying,
    middle,
    seated,
    standing,
    together,
)


def dumbbell_curl(body, thumb=(-1, 0, 0), across=False):
    """One arm up, the other down. `thumb`: the raised (right) hand's."""
    want = standing(chest=turn(X, -3))
    up = [-0.62, 0.66, 0.62] if across else [0.5, 0.75, 0.42]
    down = [1, 0, 0.35] if abs(thumb[0]) > 0.5 else [0.8, 0, 0.6]
    top, half = np.multiply(thumb, (-1, 1, 1)), None
    if top[0] < 0:  # the hand turns over on the way
        half = [0.2, 0.3, 1]
    for side, s in SIDES:
        ends = ([0.12, -1, 0.22], down, [0.24, -1, 0]), (up, top, [0.2, -1, 0.12])
        if side == "L":  # one arm goes up while the other one comes down
            ends = ends[::-1]
        fore = body.go(ends[0][0], ends[1][0], via=[0.3 - 0.4 * across, -0.05, 1])
        parts = body.go(ends[0][2], ends[1][2]), fore, body.go(ends[0][1], ends[1][1], via=half)
        arm(body, want, side, *(np.multiply(p, (s, 1, 1)) for p in parts))
    return want, bells(want), dict(turn=10 if across else 22, height=2, above=NEAR)


def bar_curl(body, wide=1.9, load="barbell", under=True):
    want = standing(chest=turn(X, -4))
    bend = np.radians(92 if load == "towel" else body.go(12, 102))  # the forearms, up from hanging
    at = np.array([0, 11.3 - 3.3 * np.cos(bend), 0.1 + 3.3 * np.sin(bend)])
    grips(body, want, at, wide, [0.25, -1, -0.4], under)
    camera = dict(turn=20, height=6, above=NEAR, to=1.3)
    if load in ("cable", "rope"):
        low = [0, 0.9, 6.4]

        def cable():
            if load == "cable":
                gear.cylinder(np.array(at) - X * 2.7, np.array(at) + X * 2.7, 0.17)
            else:
                gear.cylinder(np.array(at) - X * 1.3, np.array(at) + X * 1.3, 0.14, "rubber")
            gear.cable(at, low)
            gear.pulley(low)
            gear.box((0, 0.25, 6.6), (3.0, 0.5, 2.0), "frame", bevel=0.1)

        return want, cable, dict(turn=34, height=6, to=1.3)
    if load == "backpack":
        pack = partial(gear.box, np.array(at) - Y * 1.75, (2.6, 2.9, 1.7), "rubber", bevel=0.45)
        return want, pack, camera
    if load == "towel":  # one foot in its loop
        foot(want, "L", [0.9, 3.4, 3.2], [0, 1, 0.8], [0, -0.2, 1], [0, 1, 0.2])

        def towel():
            for side in "LR":
                gear.cylinder(want["fist" + side], (0.9, 2.6, 4.2), 0.2, "pad")

        return want, towel, dict(turn=40, height=5)
    if load == "band":

        def band():
            for side, s in SIDES:
                gear.cylinder(want["fist" + side], (s * 1.1, 0.2, 0.4), 0.12, "rubber")

        return want, band, dict(turn=26, height=4, to=1.3)
    kind = partial(gear.barbell, at, 1.5, 5.2) if load == "barbell" else partial(gear.ez_bar, at)
    return want, kind, camera


def high_cable_curl(body):
    want = standing()
    arms(body, want, [1, 0.02, 0.1], body.aim([1, 0.2, 0.15], [-0.35, 1, 0.1]), [0, 0.2, 1])

    def things():
        for side, s in SIDES:
            pulley = [s * 7.2, 15.0, 0.2]
            gear.cable(want["fist" + side], pulley)
            gear.pulley(pulley, (0, 0, 1))
            gear.box((s * 7.2, 8.2, -0.3), (0.7, 16.4, 0.7), "frame", bevel=0.1)
            gear.box((s * 7.2, 0.16, -0.3), (0.7, 0.32, 3.4), "frame", bevel=0.1)

    return want, things, dict(turn=0, height=4)


def bayesian_curl(body):
    """Facing away from a low pulley, the arm behind the body."""
    want = standing(lean=5)
    foot(want, "R", [-0.9, 0.74, 1.8], [0, 0, 1])
    foot(want, "L", [0.9, 1.1, -1.5], [0, 0, 1], [0, -0.4, 0.9], [0, 0.9, 0.4])
    arm(body, want, "L", [0.2, -1, -0.5], body.aim([0.1, -1, -0.3], [0.12, 0.25, 1]), [1, 0, 0])
    arm(body, want, "R", [-0.24, -1, 0], [-0.05, -1, 0.15])
    low = [2.4, 1.0, -7.2]

    def things():
        gear.cable(want["fistL"], low)
        gear.pulley(low)
        gear.post(2.4, -7.8, 13.6)

    return want, things, dict(turn=74, height=5, to=1.25)


def concentration_curl(body):
    want = dict(pelvis=turn(X, 18), chest=turn(X, 44), head=turn(X, 34), hip=[0, 5.3, 0])
    foot(want, "L", [2.7, 0.74, 3.2], [0.5, 0.6, 1], [0.4, 0, 1])
    foot(want, "R", [-2.7, 0.74, 3.2], [-0.5, 0.6, 1], [-0.4, 0, 1])
    fore = body.aim([0.1, -1, 0.3], [0.5, 0.42, 0.7])
    arm(body, want, "R", [-0.1, -1, 0.25], fore, [-1, 0.3, 0.5])
    arm(body, want, "L", [0.55, -0.7, 0.55], [-0.25, -0.75, 0.3])
    bench = partial(gear.box, (0, 3.95, -0.2), (5.6, 0.7, 2.8), bevel=0.2)
    base = partial(gear.box, (0, 1.8, -0.2), (4.6, 3.5, 1.8), "frame", bevel=0.1)
    return want, together(bells(want, "R"), bench, base), dict(turn=8, height=6)


def preacher_curl(body, load="ez"):
    """The upper arms on a sloping pad."""
    want = seated(16, forward=3.4)
    arms(body, want, [0.02, -0.75, 1], body.aim([0, -0.5, 1], [-0.02, 0.75, 0.62]), [1, 0, 0])
    at = middle(want)

    def things():
        gear.box((0, 3.95, 0.2), (2.8, 0.7, 2.9), bevel=0.2)
        gear.box((0, 1.8, 0.2), (0.6, 3.6, 0.6), "frame", bevel=0.1)
        way = unit([0, -0.75, 1])
        out = unit([0, 1, 0.75])
        center = (body.joint("elbow", "L") + body.joint("elbow", "R")) / 2 - way * 0.9 - out * 0.85
        gear.box(center, (5.2, 3.6, 0.6), turned=np.stack([X, -way, out], 1), bevel=0.2)
        gear.box((0, center[1] / 2 - 0.4, center[2] + 0.2), (0.7, center[1] - 0.8, 0.7), "frame")
        gear.box((0, 0.16, 2.2), (0.7, 0.32, 6.4), "frame", bevel=0.1)
        if load == "ez":
            gear.ez_bar(at)
        else:
            gear.cylinder(at - X * 3.0, at + X * 3.0, 0.17)
            for s in (1, -1):
                low = (body.joint("elbow", "L") + body.joint("elbow", "R")) / 2
                gear.tube([at + X * s * 3.0, (s * 3.0, low[1], low[2])], 0.2)

    return want, things, dict(turn=48, height=8)


def incline_curl(body):
    want = seated(-32)
    body.place(want)
    up, down = [0.35, 0.55, 0.8], [0.12, -1, 0.15]
    fore = np.multiply(body.aim(down, up), (-1, 1, 1))
    arm(body, want, "R", [-0.25, -1, -0.1], fore, body.go([-1, 0, 0.35], [-1, 0, 0]))
    arm(body, want, "L", [0.25, -1, -0.1], body.aim(up, down), body.go([1, 0, 0], [1, 0, 0.35]))
    bench = together(
        partial(gear.slope, want["hip"], 56, long=6.8),
        partial(gear.box, (0, 1.7, 0.2), (0.6, 3.4, 0.7), "frame", bevel=0.1),
        partial(gear.box, (0, 0.16, -0.6), (0.6, 0.32, 5.4), "frame", bevel=0.1),
    )
    return want, together(bells(want), bench), dict(turn=36, height=6)


def spider_curl(body):
    from poses.back import on_pad

    want, bench = on_pad(body, 46)
    arms(body, want, [0.12, -1, 0.1], body.aim([0.02, -1, 0.15], [0.02, 0.15, 1]), [1, 0, 0])
    return want, together(bells(want), bench), dict(turn=52, height=8, to=1.3)


# --- Triceps -------------------------------------------------------------------------------


def pushdown(body, load="bar"):
    want = standing(lean=12)
    bar = body.go([0, 12.5, 3.6], [0, 8.7, 2.5], via=[0, 10.4, 4.1])
    grips(body, want, bar, 1.0, [0.2, 0, -1])
    top = [0, 17.0, 4.4]

    def things():
        if load == "bar":
            gear.cylinder(bar - X * 1.7, bar + X * 1.7, 0.17)
        (
            gear.cable(bar, top)
            if load == "bar"
            else [gear.cylinder(want["fist" + s], top, 0.12, "rubber") for s in "LR"]
        )
        gear.pulley(top)
        gear.post(0, 5.2, 17.8)

    return want, things, dict(turn=122, height=6, above=NEAR)


def skull_crusher(body, load="ez"):
    want = lying()
    thumb = [-1, 0, 0] if load == "ez" else [-0.35, 0.8, -0.4]
    x = -0.16 if load == "ez" else 0
    arms(body, want, [0.05, 1, -0.28], body.aim([x, 1, -0.15], [x, -0.12, -1]), thumb)
    bar = partial(gear.ez_bar, middle(want)) if load == "ez" else bells(want)
    return want, together(bar, partial(gear.bench, 1.0, -8.4)), dict(turn=36, height=22)


def overhead_extension(body, load="dumbbell"):
    """The elbows up, the hands behind the head."""
    want = standing(lean=8 if load == "cable" else 0)
    fore = body.go([-0.42, 1, 0.05], [-0.42, -0.62, -0.85], via=[-0.42, 0.35, -1])
    arms(body, want, [0.18, 1, 0.3], fore, [-1, 0, 0])
    at = middle(want)
    if load == "dumbbell":
        bell = partial(gear.dumbbell, at + [0, -0.75, -0.1], (0, 1, 0), 0.8)
        return want, bell, dict(turn=64, height=4, above=NEAR)
    foot(want, "L", [0.9, 0.74, 1.6], [0.1, 0, 1])
    foot(want, "R", [-0.9, 1.2, -1.9], [0, 0, 1], [0, -0.45, 0.9], [0, 0.9, 0.45])
    low = [0, 1.0, -6.6]

    def cable():
        gear.cylinder(at - X * 1.3, at + X * 1.3, 0.14, "rubber")
        gear.cable(at, low)
        gear.pulley(low)
        gear.post(0, -7.2, 14.6)

    def band():
        for side, s in SIDES:
            gear.cylinder(want["fist" + side], (s * 0.5, 0.3, -1.9), 0.12, "rubber")

    if load == "band":
        return want, band, dict(turn=66, height=4)
    return want, cable, dict(turn=66, height=6)


def kickback(body, load="dumbbell"):
    want = dict(pelvis=turn(X, 62), chest=turn(X, 58), head=turn(X, 40), hip=[0, 7.8, -1.9])
    for side, s in SIDES:
        foot(want, side, [s * 1.1, 0.74, 0], [0, 0, 1])
    if load == "cable":
        fore, thumb = body.aim([0.05, -0.8, 1], [0.05, 0, -1]), body.go([0, 1, 0.6], [0, 1, 0.1])
        arm(body, want, "L", [0.2, 0.18, -1], fore, thumb)
        arm(body, want, "R", [-0.2, -1, 0.3], [0.1, -0.9, 0.3])
        ahead = [1.6, 6.4, 8.4]

        def cable():
            gear.cable(want["fistL"], ahead)
            gear.pulley(ahead)
            gear.post(1.6, 9.0, 13.6)

        return want, cable, dict(turn=98, height=10)
    fore = body.go([0.05, -1, 0.45], [0.05, 0.02, -1], via=[0.05, -0.8, -0.6])
    arms(body, want, [0.2, 0.18, -1], fore, body.go([0, 0.4, 1], [0, 1, 0.1], via=[0, 0.6, -0.8]))
    return want, bells(want), dict(turn=108, height=12)


def triceps_machine(body):
    want = seated(6)
    arms(body, want, [0.05, -0.35, 1], body.aim([-0.02, 1, 0.45], [-0.02, -0.35, 1]), [-1, 0, 0])

    def things():
        gear.slope(want["hip"], 88, long=5.0)
        gear.box((0, 1.9, 0.5), (0.7, 3.6, 0.7), "frame", bevel=0.1)
        elbows = (body.joint("elbow", "L") + body.joint("elbow", "R")) / 2
        gear.box(elbows + [0, -0.95, 0.1], (5.2, 0.6, 2.4), turned=turn(X, 18), bevel=0.2)
        gear.box((0, elbows[1] / 2 - 0.6, elbows[2] + 0.4), (0.7, elbows[1] - 1.2, 0.7), "frame")
        gear.box((0, 0.16, 2.2), (0.7, 0.32, 6.4), "frame", bevel=0.1)
        at = middle(want)
        gear.cylinder(at - X * 3.0, at + X * 3.0, 0.17)
        for s in (1, -1):
            gear.tube([at + X * s * 3.0, (s * 3.0, elbows[1], elbows[2])], 0.2)

    return want, things, dict(turn=64, height=8)


def bodyweight_extension(body, knees=True):
    """Leaning into the forearms, the elbows bent."""
    from poses.chest import straight

    want = straight(low=body.go(3.7, 2.3), knees=knees)
    for side, s in SIDES:
        want["hand" + side] = [s * 1.1, 0.45, 7.2]
        want["palm" + side] = hand(side, [0, 0, 1], [0, -1, 0])
        want["elbow" + side] = [s * 0.1, -1, -0.4]
    return want, partial(gear.mat, (0, -0.6), (5.6, 18.0)), dict(turn=135, height=22)


# --- Forearms ------------------------------------------------------------------------------


def wrist_curl(body, under=True):
    """Seated, the forearms on the thighs."""
    want = seated(34, forward=3.8, wide=1.6)
    way = 1 if under else -1
    arms(body, want, [0.05, -1, 0.35], [-0.06, -0.12, 1], [way, 0, 0.1])
    for side in "LR":  # only the hands move
        palm = turn(X, body.go(32, -22)) @ want["palm" + side]
        want["palm" + side] = palm
        want["fist" + side] = want["hand" + side] + palm[:, 0] * 0.92 + palm[:, 1] * 0.30
    bench = partial(gear.box, (0, 3.95, -0.2), (4.6, 0.7, 2.8), bevel=0.2)
    base = partial(gear.box, (0, 1.8, -0.2), (3.8, 3.5, 1.8), "frame", bevel=0.1)
    return want, together(bells(want), bench, base), dict(turn=40, height=14)


def forearm_out(body, load="gripper"):
    """Standing, one forearm level, something in the hand."""
    want = standing()
    fore, thumb = unit([-0.45, 0.15, 0.9]), Y
    if load != "gripper":  # the hand turns over and back
        thumb = body.aim(np.cross(Y, fore), Y)
    arm(body, want, "R", [-0.2, -1, 0.05], fore, thumb)
    arm(body, want, "L", [0.24, -1, 0], [0.06, -1, 0.15])
    at = want["fistR"]

    def gripper():
        for x in (-1, 1):
            foot_at = at + [x * body.go(1.0, 0.35), -1.1, 0]
            gear.cylinder(at + [0, 0.7, 0], foot_at, 0.16, "rubber")
        gear.cylinder(at + [0, 0.55, -0.2], at + [0, 0.55, 0.2], 0.4)

    camera = dict(turn=30, height=6, above=NEAR)
    if load == "gripper":
        return want, gripper, camera
    return want, partial(gear.dumbbell, at, thumb), dict(camera, to=2)


def wrist_roller(body):
    want = standing()
    arms(body, want, [0.02, -0.1, 1], [-0.05, 0, 1], [-1, 0, 0])
    at = middle(want)

    def things():
        gear.cylinder(at - X * 2.7, at + X * 2.7, 0.24, "rubber")
        low = at - Y * body.go(8.6, 5.4)
        gear.cable(at, low + Y * 0.5)
        gear.cylinder(low - Z * 0.3, low + Z * 0.3, 1.4, "rubber", 0.08)

    return want, things, dict(turn=40, height=8)


def pinch(body):
    want = standing()
    arms(body, want, [0.24, -1, 0], [0.08, -1, 0.1], Z)

    def plates():
        for side in "LR":
            at = want["fist" + side] - Y * 1.6
            gear.cylinder(at - X * 0.3, at + X * 0.3, 1.5, "rubber", 0.08)

    return want, plates, dict(turn=52, height=4, above=NEAR)


POSES = {
    "dumbbell-curl": dumbbell_curl,
    "hammer-curl": partial(dumbbell_curl, thumb=(0, 1, 0)),
    "cross-body-hammer-curl": partial(dumbbell_curl, thumb=(-0.4, 1, 0), across=True),
    "zottman-curl": partial(dumbbell_curl, thumb=(1, 0, 0)),
    "barbell-curl": bar_curl,
    "ez-bar-curl": partial(bar_curl, wide=1.4, load="ez"),
    "reverse-curl": partial(bar_curl, under=False),
    "cable-curl": partial(bar_curl, load="cable"),
    "cable-rope-hammer-curl": partial(bar_curl, load="rope", wide=0.9),
    "band-curl": partial(bar_curl, load="band"),
    "backpack-curl": partial(bar_curl, load="backpack", wide=0.7),
    "isometric-towel-curl": partial(bar_curl, load="towel", wide=0.9),
    "high-cable-curl": high_cable_curl,
    "bayesian-cable-curl": bayesian_curl,
    "concentration-curl": concentration_curl,
    "ez-bar-preacher-curl": preacher_curl,
    "machine-preacher-curl": partial(preacher_curl, load="machine"),
    "incline-dumbbell-curl": incline_curl,
    "spider-curl": spider_curl,
    "cable-pushdown": pushdown,
    "band-triceps-pushdown": partial(pushdown, load="band"),
    "ez-bar-skull-crusher": skull_crusher,
    "dumbbell-skull-crusher": partial(skull_crusher, load="dumbbell"),
    "overhead-dumbbell-extension": overhead_extension,
    "cable-overhead-triceps-extension": partial(overhead_extension, load="cable"),
    "band-overhead-triceps-extension": partial(overhead_extension, load="band"),
    "dumbbell-triceps-kickback": kickback,
    "cable-triceps-kickback": partial(kickback, load="cable"),
    "triceps-extension-machine": triceps_machine,
    "kneeling-triceps-extension": bodyweight_extension,
    "straight-leg-triceps-extension": partial(bodyweight_extension, knees=False),
    "dumbbell-wrist-curl": wrist_curl,
    "reverse-wrist-curl": partial(wrist_curl, under=False),
    "hand-gripper-squeeze": forearm_out,
    "dumbbell-pronation-and-supination": partial(forearm_out, load="dumbbell"),
    "wrist-roller": wrist_roller,
    "plate-pinch-hold": pinch,
}
