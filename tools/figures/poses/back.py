"""Pulling: pull-ups, pulldowns, rows, deadlifts, shrugs."""

from functools import partial

import gear
import numpy as np
from rig import X, Y, Z, hand, turn, unit
from stance import (
    ANKLE,
    NEAR,
    SIDES,
    arm,
    arms,
    bells,
    feet,
    foot,
    grip,
    grips,
    middle,
    seated,
    standing,
    together,
    walk,
)

BAR = np.array([0, 17.4, 0.3])  # a pull-up bar


def pull_up(
    body,
    wide=3.4,
    under=False,
    neutral=False,
    hip=10.9,
    low=7.0,
    turned=172,
    help=None,
    towel=False,
):
    """`hip`: how high the hips are; 10.9 with the chin over the bar, 7.0 hanging."""
    hip = float(body.go(low, hip))
    up = (hip - 7.0) / 3.9
    want = dict(pelvis=turn(X, 4), chest=turn(X, -10 * up), head=turn(X, -10 * up))
    want["hip"] = [0, hip, -0.4]
    if neutral:
        for side, s in SIDES:
            grip(body, want, side, BAR + X * s * wide, -Z, [s * 0.5, -1, 0.4])
    elif towel:
        for side, s in SIDES:
            grip(body, want, side, BAR + [s * wide, -1.5, 0], Y, [s * 0.6, -1, 0])
    else:
        grips(body, want, BAR, wide, [0.8, -1, -0.1], under)
    for side, s in SIDES:
        foot(want, side, [s * 0.45, hip - 7.6, -2.4], [0, 0, 1], [0, -0.8, 0.2], [0, 0.2, 0.8])
        if help == "machine":
            place = [s * 0.6, hip - 3.6, -4.4]
            foot(want, side, place, [0, -1, 0.7], [0, -0.3, -1], [0, -1, 0.3])

    def things():
        gear.cylinder(BAR - X * 5.4, BAR + X * 5.4, 0.17)
        if neutral:
            for s in (1, -1):
                gear.cylinder(BAR + X * s * wide - Z * 0.95, BAR + X * s * wide + Z * 0.95, 0.17)
        if towel:
            for s in (1, -1):
                gear.box(BAR + [s * wide, -1.4, 0], (0.75, 3.6, 0.35), "pad", bevel=0.12)
        if help == "machine":
            gear.box((0, hip - 4.7, -1.4), (3.4, 0.7, 2.9), bevel=0.2)
            gear.cylinder((0, 0, -3.4), (0, hip - 4.8, -3.4), 0.3, "frame")
        if help == "band":
            feet_at = want["footL"][1]
            low = np.array([0, feet_at - 0.9, -1.7])
            for s in (1, -1):
                gear.tube([BAR + X * s * 0.25, low + X * s * 0.75], 0.13, "rubber")
            gear.cylinder(low - X * 0.85, low + X * 0.85, 0.14, "rubber")

    return want, things, dict(turn=turned)


def archer_pull_up(body):
    want = dict(
        pelvis=turn(Z, body.go(0, 9)) @ turn(X, 6),
        chest=turn(Z, body.go(0, 11)) @ turn(X, body.go(0, -8)),
        head=turn(Z, body.go(0, 4)) @ turn(X, body.go(0, -8)),
    )
    want["hip"] = middle_at = body.go([-2.3, 8.3, -0.1], [1.0, 9.55, -0.35])
    grip(body, want, "L", [2.35, 18.1, 0.35], [-1, 0, 0], [0.6, -1, -0.25])
    grip(body, want, "R", [-7.0, 18.1, 0.35], [1, 0, 0], [-0.6, -1, -0.25])
    for side, s in SIDES:
        want["foot" + side] = middle_at + [s * 0.5 - body.go(0, 0.45), -7.95, -1.15]
        want["toe" + side], want["sole" + side] = unit([0, -0.75, 0.35]), [0, 0.35, 0.75]
    bar = partial(gear.cylinder, [-8.4, 18.1, 0.35], [5, 18.1, 0.35], 0.17)
    return want, bar, dict(turn=168)


def pulldown(body, wide=3.7, under=False, single=False, neutral=False, band=False):
    want = seated(body.go(-6, -14))
    want["hip"][2] = 0.4
    bar = body.go([0, 15.7, 1.7], [0, 11.9, 1.5])
    if single:
        arms(body, want, [0.2, -1, 0.25], [-0.15, 0.1, 1])
        grip(body, want, "L", bar + [2.1, 0, -0.3], [-1, 0, 0], [0.5, -1, -0.2])
        bar[0] = 2.1
        half = 0.9
    elif neutral:
        for side, s in SIDES:
            grip(body, want, side, bar + X * s * wide, -Z, [s * 0.6, -1, -0.1])
        half = wide + 0.2
    else:
        grips(body, want, bar, wide, [0.7, -1, -0.2], under)
        half = wide + 1.1

    def bands():
        for side in "LR":
            gear.cylinder(want["fist" + side], (0, 18.4, 1.7), 0.13, "rubber")
        gear.cylinder((-1.4, 18.6, 1.7), (1.4, 18.6, 1.7), 0.2, "frame")
        gear.box((0, 3.95, 0.4), (2.8, 0.7, 2.9), bevel=0.2)
        gear.box((0, 1.8, 0.4), (2.2, 3.6, 2.0), "frame", bevel=0.1)

    def things():
        gear.cylinder(bar - X * half, bar + X * half, 0.17)
        gear.cable(bar, (bar[0], 18.4, 1.7))
        gear.pulley((bar[0], 18.4, 1.7), (0, 0, 1))
        gear.box((0, 3.95, 0.4), (2.8, 0.7, 2.9), bevel=0.2)
        gear.box((0, 1.8, 0.4), (0.6, 3.6, 0.6), "frame", bevel=0.1)
        gear.box((0, 0.16, 0.4), (3.0, 0.32, 0.8), "frame", bevel=0.1)

    return want, bands if band else things, dict(turn=163, height=4)


def cable_row(body, wide=0):
    want = dict(pelvis=turn(X, body.go(8, 2)), chest=turn(X, body.go(16, -6)), hip=[0, 3.6, 0])
    want["head"] = turn(X, 0)
    if wide:
        grips(body, want, body.go([0, 6.0, 6.0], [0, 6.3, 2.7]), wide, [1, 0.1, -0.5])
    for side, s in SIDES:
        if not wide:
            place = body.go([s * 0.75, 5.6, 6.4], [s * 0.75, 5.6, 2.6])
            grip(body, want, side, place, [0, 1, 0.1], [s * 0.35, 0, -1])
        foot(want, side, [s * 0.85, 3.4, 7.1], [0, 1, 0.1], [0, 1, 0.35], [0, 0.35, -1])

    def things():
        gear.box((0, 2.3, -0.2), (2.6, 0.7, 4.6), bevel=0.2)
        gear.box((0, 1.0, -0.2), (0.7, 2.0, 0.8), "frame", bevel=0.1)
        gear.box((0, 3.4, 8.3), (3.4, 2.6, 0.35), "frame", turned=turn(X, 18), bevel=0.1)
        gear.box((0, 0.3, 4.0), (0.6, 0.5, 9.4), "frame", bevel=0.1)
        at = middle(want)
        half = wide + 0.8 if wide else 0.95
        gear.cylinder(at - X * half, at + X * half, 0.17)
        gear.cable(at, (0, 5.4, 10.4))
        gear.post(0, 10.6, 11.0, 1.2)

    return want, things, dict(turn=138 if wide else 118, height=12 if wide else 8)


def machine_row(body, ends=(1.7, 8.6, 2.6), high=False):
    """Seated, the chest on a pad."""
    want = seated(4, forward=3.2, wide=1.7)
    ends = body.go(np.add(ends, [0, 1.0 if high else 0.3, 3.0]), ends)
    for side, s in SIDES:
        thumb = [-s, 0.2, 0] if high else [0, 1, 0]
        elbow = [s * 0.8, -0.5, -1] if high else [s * 0.6, 0.1, -1]
        grip(body, want, side, np.multiply(ends, (s, 1, 1)), thumb, elbow)

    def things():
        gear.box((0, 3.95, 0.2), (2.6, 0.7, 2.8), bevel=0.2)
        gear.box((0, 1.8, 0.2), (0.6, 3.6, 0.6), "frame", bevel=0.1)
        gear.box((0, 8.6, 2.0), (1.7, 3.2, 0.6), bevel=0.2)
        gear.post(0, 5.4, 13.2)
        gear.box((0, 0.2, 2.8), (0.7, 0.4, 5.4), "frame", bevel=0.1)
        gear.tube([(0, 8.2, 2.2), (0, 8.2, 5.2)], 0.2)
        x, y, z = ends
        for s in (1, -1):
            up = 12.8 if high else 11.6
            gear.tube([(s * x, y, z), (s * (x + 0.5), y + 0.4, z + 0.9), (s * 1.6, up, 5.2)], 0.2)

    return want, things, dict(turn=132, height=8)


def bent(body, lean=52, hip=(7.7, -1.9)):
    """Folded forward at the hips, the back flat."""
    want = dict(pelvis=turn(X, lean + 4), chest=turn(X, lean), head=turn(X, lean * 0.6))
    want["hip"] = [0, *hip]
    feet(want, 1.3, 0, 10)
    body.place(want)
    return want


def bent_row(body, lean=52, load="barbell", wide=2.6, turned=140, height=16):
    want = bent(body, lean)
    belly = body.where("spine04", [0, 1.9, 1.75])
    if load == "dumbbell":
        upper = body.aim([0.1, -1, 0.05], [0.28, 0.1, -1])
        arms(body, want, upper, [-0.04, -1, 0.12], [-1, 0, 0.2])
        return want, bells(want), dict(turn=turned, height=height)
    belly = body.go([0, 4.9, 1.9], belly)
    grips(body, want, belly, wide, [0.4, 1, -0.5])
    if load == "smith":
        bar = partial(gear.smith, belly, 13.5)
    else:
        bar = partial(gear.barbell, belly, plate=1.9, half=5.4)
    return want, bar, dict(turn=turned, height=height)


def landmine_row(body, single=False):
    want = bent(body, 50)
    end = body.go([0, 4.7, 2.3], [0, 6.3, 1.5])
    if single:
        end = body.go([1.5, 4.7, 2.0], [1.5, 6.6, 1.2])
        arm(body, want, "R", [-0.1, -1, 0.35], [0.05, -1, 0.1])
        grip(body, want, "L", end, [-0.2, 0, 1], [0.35, 1, -0.7])
    else:
        for side, s in SIDES:
            grip(body, want, side, end + X * s * 0.85, [-s * 0.3, 0, 1], [s * 0.4, 1, -0.6])

    def things():
        start = np.array([end[0], 0.3, -9.0])
        way = unit(end - start)
        gear.cylinder(start, end + way * 3.2, 0.16)
        gear.cylinder(end + way * 1.6, end + way * 2.3, 1.7, "rubber", 0.07)
        if not single:
            gear.cylinder(end - X * 1.4, end + X * 1.4, 0.16)

    return want, things, dict(turn=112, height=18)


def one_arm_row(body):
    want = dict(pelvis=turn(X, 80), chest=turn(X, 80), head=turn(X, 58), hip=[0, 8.55, -1.2])
    foot(want, "R", [-0.8, 4.85, -5.0], [0, -1, 0.5], [0, -0.1, -1], [0, -1, 0.1])
    foot(want, "L", [2.2, ANKLE, -0.9], [0.1, 0, 1], [0.15, 0, 1])
    want["handR"], want["elbowR"] = [-1.5, 4.75, 3.9], [-1, 0, -0.4]
    want["palmR"] = hand("R", [0.1, 0, 1], [0, -1, 0])
    arm(body, want, "L", body.aim([0.1, -1, 0.1], [0.22, 0.28, -1]), [0.02, -1, 0.12], Z)
    bench = partial(gear.bench, 6.0, -5.4)
    return want, together(bells(want, "L"), bench), dict(turn=125, height=28)


def on_pad(body, tilt=42):
    """Face down on a sloping bench."""
    want = dict(pelvis=turn(X, 90 - tilt), chest=turn(X, 86 - tilt), head=turn(X, 66 - tilt))
    want["hip"] = [0, 6.1, -0.6]
    for side, s in SIDES:
        foot(want, side, [s * 1.3, 1.3, -5.6], [0, 0, 1], [0, -0.6, 0.8], [0, 0.8, 0.6])
    body.place(want)
    way, out = turn(X, 88 - tilt) @ Y, turn(X, 88 - tilt) @ Z
    middle_of = np.array([0, 6.1, -0.6]) + way * 2.5 + out * 1.85
    turned = np.stack([X, way, out], 1)

    def bench():
        gear.box(middle_of, (2.2, 6.4, 0.7), turned=turned, bevel=0.2)
        gear.box((0, 1.6 + tilt * 0.02, middle_of[2] + 0.5), (0.6, 4.4, 0.7), "frame", bevel=0.1)
        gear.box((0, 0.16, middle_of[2] - 0.4), (0.6, 0.32, 6.2), "frame", bevel=0.1)

    return want, bench


def supported_row(body, load="dumbbell"):
    want, bench = on_pad(body)
    if load == "dumbbell":
        upper = body.aim([0.1, -1, 0.1], [0.35, 0.05, -1])
        arms(body, want, upper, [-0.05, -1, 0.2], [-1, 0, 0.2])
        return want, together(bells(want), bench), dict(turn=132, height=20)
    upper = body.aim([0.35, -1, 0.1], [0.75, 0.05, -0.9])
    arms(body, want, upper, [-0.05, -1, 0.15], [-1, 0, 0])
    bar = partial(gear.barbell, middle(want), 1.3, 5.4)
    return want, together(bar, bench), dict(turn=142, height=20)


def inverted_row(body, frame="smith"):
    """Under a bar, the body in one line, pulled up to it."""
    way = np.radians(body.go(9, 25.1))  # up from the floor, around the heels
    lean = body.go(-80, -66)
    want = dict(pelvis=turn(X, lean), chest=turn(X, lean - 4), head=turn(X, lean + 14))
    want["hip"] = [0, 0.95 + 8.61 * np.sin(way), 7.8 - 8.61 * np.cos(way)]
    for side, s in SIDES:
        want["foot" + side] = [s * 0.7, 0.95, 7.8]
        want["knee" + side], want["toe" + side] = [0, 1, 0.2], unit([0, 0.95, 0.4])
        want["sole" + side] = [0, 0.4, -0.95]
    over = np.array([0, 8.15, -3.0])
    if frame == "suspension":
        for side, s in SIDES:
            grip(body, want, side, over + X * s * 1.9, [0, 0.35, -1], [s * 0.5, -1, -0.3])
    else:
        grips(body, want, over, 2.6, [0.6, -1, -0.3])

    def things():
        if frame == "suspension":
            for side, s in SIDES:
                at = want["fist" + side]
                gear.cylinder(at + [0, 0.25, -0.75], at - [0, 0.25, -0.75], 0.16, "rubber")
                gear.cable(at, (0, 15.6, over[2] + 0.4))
        elif frame == "table":
            gear.box(over + [0, 0.35, 2.0], (7.6, 0.5, 5.0), "frame", bevel=0.1)
            for x in (3.4, -3.4):
                for z in (0, 4.0):
                    gear.box((x, over[1] / 2, over[2] + z), (0.45, over[1], 0.45), "frame")
        else:
            gear.cylinder(over - X * 5.0, over + X * 5.0, 0.17)
            for s in (1, -1):
                gear.box((s * 4.4, 6.0, over[2] - 0.4), (0.5, 12.0, 0.5), "frame", bevel=0.08)
                gear.box((s * 4.4, 0.16, over[2] - 0.4), (0.9, 0.32, 5.0), "frame", bevel=0.1)

    return want, things, dict(turn=112, height=-14)


def deadlift(body, hip=(6.35, -2.3), lean=(62, 56), bar=(3.4, 0.95), turned=108, load=None):
    hip, lean = body.go([9.2, -0.1], hip), body.go([2, 0], lean)
    bar = body.go([7.9, 1.35], bar)
    want = dict(pelvis=turn(X, lean[0]), chest=turn(X, lean[1]), head=turn(X, lean[1] / 2))
    want["hip"] = [0, *hip]
    feet(want, 1.15, 0, 8)
    if load == "dumbbell":
        for side, s in SIDES:
            grip(body, want, side, [s * 1.5, *bar], [-s, 0, 0.25], [s * 0.4, 0, -1])
        return want, bells(want), dict(turn=turned, height=5)
    grips(body, want, [0, *bar], 1.95, [0.4, 0, -1])
    return want, partial(gear.barbell, [0, *bar], 2.1, 6.0), dict(turn=turned, height=5)


def rack_pull(body):
    want, bar, camera = deadlift(body, (8.3, -1.7), (40, 34), (6.0, 1.25))

    def rack():
        for s in (1, -1):
            gear.box((s * 3.9, 7.4, 2.0), (0.6, 14.8, 0.6), "frame", bevel=0.08)
            gear.box((s * 3.9, 5.6, 0.6), (0.5, 0.4, 3.4), "frame", bevel=0.08)
            gear.box((s * 3.9, 0.16, 0.4), (0.8, 0.32, 5.0), "frame", bevel=0.1)

    return want, together(bar, rack), dict(turn=140, height=8)


def door_row(body):
    """Leaning back from a door frame, pulling the chest to it."""
    lean = body.go(-28, -18)
    want = dict(pelvis=turn(X, lean + 2), chest=turn(X, lean - 2), head=turn(X, lean + 8))
    want["hip"] = body.go([0, 8.0, -1.5], [0, 8.4, -0.4])
    feet(want, 0.8, 2.6, 6)
    for side, s in SIDES:
        grip(body, want, side, [s * 1.6, 11.4, 2.3], Y, [s * 0.8, -0.3, -1])

    def door():
        for s in (1, -1):
            gear.box((s * 1.6, 9.0, 3.0), (0.6, 18.0, 0.9), "frame", bevel=0.05)
        gear.box((0, 18.2, 3.0), (3.8, 0.8, 0.9), "frame", bevel=0.05)

    return want, door, dict(turn=128, height=4)


def backpack_row(body):
    want = bent(body, 54)
    belly = body.go([0, 4.9, 2.0], body.where("spine04", [0, 1.7, 2.2]))
    for side, s in SIDES:
        grip(body, want, side, belly + X * s * 0.7, [-s, 0, 0.3], [s * 0.5, 1, -0.6])
    pack = partial(gear.box, belly - Y * 1.7, (2.6, 2.9, 1.7), "rubber", bevel=0.45)
    return want, pack, dict(turn=128, height=14)


def straight_arm_pushdown(body):
    want = standing(lean=24)
    want["hip"][2] = -1.4
    bar = body.go([0, 14.6, 5.4], [0, 9.3, 4.2], via=[0, 11.8, 6.0])
    grips(body, want, bar, 1.5, [1, 0.2, -0.3])
    top = [0, 17.2, 6.8]

    def things():
        gear.cylinder(bar - X * 2.3, bar + X * 2.3, 0.17)
        gear.cable(bar, top)
        gear.pulley(top)
        gear.post(0, 7.6, 18.0)

    return want, things, dict(turn=122, height=6, above=NEAR)


def shrug(body, load="barbell"):
    want = standing(shrug=float(body.go(-3, 17)))
    if load == "dumbbell":
        arms(body, want, [0.24, -1, 0.05], [0.04, -1, 0.1], [-1, 0, 0.4])
        return want, bells(want), dict(turn=164, above=NEAR)
    bar = body.go([0, 7.4, 1.3], [0, 8.2, 1.3])
    grips(body, want, bar, 2.35, [0.6, 0, -1])
    return want, partial(gear.barbell, bar, 1.7, 5.4), dict(turn=164, above=NEAR)


def carry(body, sides="LR"):
    """Walking with a weight in one or both hands."""
    want = standing(wide=0.7, hip=9.0)
    walk(body, want, 0.7, 1.9, 2.2)
    arms(body, want, [0.22, -1, 0], [0.04, -1, 0.1], Z)
    if sides != "LR":
        arm(body, want, "R", [-0.3, -1, 0.35], [0.05, -0.8, 0.7])
        for key in ("fistR", "palmR"):
            want.pop(key)
    return want, bells(want, sides, radius=0.85), dict(turn=64, height=4)


DOUBLE = dict(wide=0.8, neutral=True)
POSES = {
    "pull-up": pull_up,
    "wide-grip-pull-up": partial(pull_up, wide=4.4, hip=10.4),
    "close-grip-pull-up": partial(pull_up, wide=1.6),
    "hammer-grip-pull-up": partial(pull_up, wide=1.9, neutral=True),
    "chin-up": partial(pull_up, wide=1.7, under=True),
    "partial-pull-up": partial(pull_up, hip=9.3),
    "negative-pull-up": partial(pull_up, wide=2.8, hip=9.9),
    "scapular-pull-up": partial(pull_up, wide=2.8, hip=7.4, low=6.7),
    "dead-hang": partial(pull_up, wide=2.4, hip=7.0),
    "towel-dead-hang": partial(pull_up, wide=1.5, hip=6.0, low=6.0, towel=True),
    "assisted-pull-up": partial(pull_up, help="machine", turned=155),
    "band-assisted-pull-up": partial(pull_up, help="band"),
    "archer-pull-up": archer_pull_up,
    "lat-pulldown": pulldown,
    "wide-grip-lat-pulldown": partial(pulldown, wide=4.5),
    "close-grip-lat-pulldown": partial(pulldown, **DOUBLE),
    "reverse-grip-lat-pulldown": partial(pulldown, wide=1.8, under=True),
    "single-arm-lat-pulldown": partial(pulldown, single=True),
    "band-lat-pulldown": partial(pulldown, wide=2.6, band=True),
    "seated-cable-row": cable_row,
    "wide-grip-cable-row": partial(cable_row, wide=2.6),
    "iso-lateral-machine-row": machine_row,
    "wide-grip-machine-row": partial(machine_row, ends=(2.8, 9.0, 2.4), high=True),
    "iso-lateral-high-row": partial(machine_row, ends=(2.4, 10.2, 2.6), high=True),
    "barbell-row": bent_row,
    "bent-over-dumbbell-row": partial(bent_row, load="dumbbell"),
    "smith-machine-row": partial(bent_row, load="smith"),
    "t-bar-row": landmine_row,
    "landmine-row": partial(landmine_row, single=True),
    "one-arm-dumbbell-row": one_arm_row,
    "chest-supported-dumbbell-row": supported_row,
    "chest-supported-barbell-row": partial(supported_row, load="barbell"),
    "inverted-row": partial(inverted_row, frame="suspension"),
    "smith-machine-inverted-row": inverted_row,
    "table-inverted-row": partial(inverted_row, frame="table"),
    "doorframe-row": door_row,
    "backpack-row": backpack_row,
    "deadlift": deadlift,
    "romanian-deadlift": partial(
        deadlift, hip=(8.1, -2.2), lean=(74, 70), bar=(4.9, 1.0), turned=112
    ),
    "dumbbell-romanian-deadlift": partial(
        deadlift, hip=(8.1, -2.2), lean=(74, 70), bar=(4.9, 1.3), turned=62, load="dumbbell"
    ),
    "rack-pull": rack_pull,
    "straight-arm-lat-pushdown": straight_arm_pushdown,
    "barbell-shrug": shrug,
    "dumbbell-shrug": partial(shrug, load="dumbbell"),
    "farmers-carry": carry,
    "suitcase-carry": partial(carry, sides="L"),
}
