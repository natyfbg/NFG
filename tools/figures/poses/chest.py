"""Pushing: bench presses, flies, push-ups, dips."""

from functools import partial

import gear
import numpy as np
from rig import X, Y, Z, hand, turn
from stance import SIDES, arms, bells, foot, grip, grips, lying, middle, seated, standing, together


def bench_for(want, tilt, floor=False):
    """The bench (or the mat) under someone lying."""
    if floor:
        return partial(gear.mat, (0, -1.6), (5.6, 14.5))
    if tilt < 20:
        return partial(gear.bench, 1.0, -8.4)
    return together(
        partial(gear.slope, want["hip"], tilt),
        partial(gear.box, (0, 1.5, 0.6), (0.6, 2.9, 0.7), "frame", bevel=0.1),
        partial(gear.box, (0, 0.16, -0.8), (0.6, 0.32, 6.4), "frame", bevel=0.1),
    )


def on_back(tilt=0, floor=False):
    if floor:
        return lying(0, seat=0, wide=1.3, forward=4.4, arch=3)
    return lying(tilt, arch=6 if tilt < 20 else 3)


def above_shoulders(body, want, up, forward=0.4):
    body.place(want)
    return (body.joint("shoulder", "L") + body.joint("shoulder", "R")) / 2 + [0, up, forward]


def press(body, tilt=0, wide=3.1, bar="barbell", up=4.5, turned=155, height=30, floor=False):
    want = on_back(tilt, floor)
    over = above_shoulders(
        body, want, body.go(1.7 if floor else 1.5, up), body.go(0.9 if floor else 1.3, 0.4)
    )
    if bar == "dumbbell":
        for side, s in SIDES:
            place = over + X * s * body.go(wide + 0.7, wide)
            grip(body, want, side, place, [-s, 0, 0.15 * s], [s, -0.7, 0.3])
        load = bells(want)
    elif bar == "squeeze":
        for side, s in SIDES:
            grip(body, want, side, over + X * s * 0.72, [0, 0.1, -1], [s, -0.6, 0.3])
        load = bells(want)
    else:
        grips(body, want, over, wide, [1, -0.8, 0.35])
        kind = {
            "barbell": partial(gear.barbell, over, plate=1.7, half=5.6),
            "smith": partial(gear.smith, over),
            "ez": partial(gear.ez_bar, over),
        }
        load = kind[bar]
    camera = dict(turn=turned, height=height, to=1.2)
    return want, together(load, bench_for(want, tilt, floor)), camera


def fly(body, tilt=0, turned=176, height=36):
    want = on_back(tilt)
    upper, fore = body.aim([0.3, 1, 0.1], [1, 0.12, 0.1]), body.aim(
        [-0.45, 1, 0.1], [0.72, 0.8, 0.1]
    )
    arms(body, want, upper, fore, [-1, 0, -0.5])
    return want, together(bells(want), bench_for(want, tilt)), dict(turn=turned, height=height)


def pullover(body):
    want = on_back()
    upper, fore = body.aim([0.02, 1, 0], [0.02, 0.5, -1]), body.aim(
        [-0.42, 1, 0], [-0.42, 0.36, -1]
    )
    arms(body, want, upper, fore, [-1, 0, 0])
    bell = partial(gear.dumbbell, middle(want) + [0, -0.75, -0.3], (0, 1, -0.2), 0.8)
    return want, together(bell, bench_for(want, 0)), dict(turn=52, height=18)


def cable_fly(body, ends=(5.0, 12.6, 3.0), start=(0.6, 12.3, 5.4), top=15.9):
    """Between two pulleys. `ends`: where the left hand is."""
    want = standing(lean=8)
    ends = body.go(start, ends, via=(np.add(start, ends) / 2 + [0.8, 0, 0.9]))
    for side, s in SIDES:
        grip(body, want, side, np.multiply(ends, (s, 1, 1)), [0, 1, 0.2], [s * 0.4, -0.4, -1])

    def things():
        for side, s in SIDES:
            pulley = [s * 7.6, top, -1.5]
            gear.cable(want["fist" + side], pulley)
            gear.pulley(pulley, (0, 0, 1))
            gear.box((s * 7.6, 8.2, -1.5), (0.7, 16.4, 0.7), "frame", bevel=0.1)
            gear.box((s * 7.6, 0.16, -1.5), (0.7, 0.32, 3.4), "frame", bevel=0.1)

    return want, things, dict(turn=0, height=3)


def cable_press(body, load="cable"):
    """Pushing away what is anchored behind."""
    want = standing(lean=8, wide=0.9)
    foot(want, "L", [0.9, 0.74, 1.6], [0.1, 0, 1], [0.15, 0, 1])
    foot(want, "R", [-0.9, 0.74, -1.9], [-0.1, 0, 1], [-0.2, 0, 1])
    want["hip"][1] = 9.0
    for side, s in SIDES:
        place = body.go([s * 2.6, 12.4, 1.7], [s * 1.7, 12.6, 5.2])
        grip(body, want, side, place, [-s, 0.1, 0], [s, -0.3, -0.2])

    def things():
        for side, s in SIDES:
            gear.cable(want["fist" + side], [s * 2.9, 12.2, -6.0])
        gear.post(0, -6.6, 15.6)
        gear.box((0, 12.2, -6.2), (6.4, 0.6, 0.6), "frame", bevel=0.1)

    return want, things, dict(turn=38, height=6)


def dip(body, turned=30, lean=28, assisted=False):
    up = body.go(2.3, 0)
    lean = body.go(min(lean, 12), lean)
    want = dict(pelvis=turn(X, lean / 2), chest=turn(X, lean), head=turn(X, lean * 0.4))
    want["hip"] = [0, 10.0 + up, -1.1 * lean / 28]
    for side, s in SIDES:
        grip(body, want, side, [s * 2.45, 11.7, 0.7], Z, [s * 0.5, 0.4, -1])
        if assisted:
            place = [s * 0.7, 5.5 + up, -4.6]
            foot(want, side, place, [0, -1, 0.7], [0, -0.3, -1], [0, -1, 0.3])
        else:
            place = [s * 0.6, 1.7 + up, -3.2]
            foot(want, side, place, [0, 0, 1], [0, -0.85, 0.3], [0, 0.3, 0.85])

    def things():
        for s in (1, -1):
            gear.cylinder((s * 2.45, 11.7, -3.6), (s * 2.45, 11.7, 2.6), 0.2, "frame")
            gear.box((s * 2.45, 5.85, -3.4), (0.45, 11.7, 0.45), "frame", bevel=0.1)
            gear.box((s * 2.45, 0.16, -3.4), (0.6, 0.32, 3.0), "frame", bevel=0.1)
        if assisted:
            gear.box((0, 4.6 + up, -1.9), (3.4, 0.7, 2.9), bevel=0.2)
            gear.box((0, 2.2 + up / 2, -2.6), (0.6, 4.4 + up, 0.6), "frame", bevel=0.1)

    return want, things, dict(turn=turned, height=5)


def bench_dip(body):
    want = dict(
        pelvis=turn(X, -4), chest=turn(X, 6), head=turn(X, 2), hip=[0, body.go(5.4, 3.4), 1.2]
    )
    want["grip"] = 45
    for side, s in SIDES:
        want["hand" + side] = [s * 2.0, 4.65, -1.3]
        want["palm" + side] = hand(side, [0, -0.2, 1], [0, -1, -0.2])
        want["elbow" + side] = [s * 0.2, 0.4, -1]
        foot(want, side, [s * 0.8, 0.9, 8.9], [0, 1, 0.1], [0, 0.9, 0.5], [0, 0.4, -0.9])
    box = partial(gear.box, (0, 2.0, -2.0), (6.2, 4.0, 2.6), "frame", bevel=0.2)
    return want, box, dict(turn=100, height=10)


def machine_press(body, tilt=86, ends=(2.7, 9.0, 4.2)):
    want = seated(tilt - 90)
    ends = body.go(np.add(ends, [0.3, -0.3, -2.4]), ends)
    for side, s in SIDES:
        grip(body, want, side, np.multiply(ends, (s, 1, 1)), [-s, 0.25, 0], [s, -0.5, -0.2])

    def things():
        gear.slope(want["hip"], tilt, long=6.4)
        gear.post(0, -2.4 - (86 - tilt) * 0.06, 13.4)
        gear.box((0, 1.9, 0.5), (0.7, 3.6, 0.7), "frame", bevel=0.1)
        x, y, z = ends
        for s in (1, -1):
            path = [(s * (x - 0.8), y, z), (s * (x + 0.9), y, z)]
            path += [(s * (x + 0.9), 12.9, 0), (0, 12.9, -2.4 - (86 - tilt) * 0.06)]
            gear.tube(path, 0.2)

    return want, things, dict(turn=30, height=8)


def pec_deck(body):
    want = seated(-4)
    x, y, z = body.go([0.8, 9.7, 5.2], [4.6, 9.7, 2.9], via=[3.0, 9.7, 4.7])
    for side, s in SIDES:
        grip(body, want, side, [s * x, y, z], Y, [s, -0.2, -0.6])

    def things():
        gear.slope(want["hip"], 86, long=6.4)
        gear.post(0, -2.4, 14.6)
        gear.box((0, 1.9, 0.5), (0.7, 3.6, 0.7), "frame", bevel=0.1)
        for s in (1, -1):
            path = [(s * x, 8.6, z), (s * x, 12.6, z), (s * 3.9, 14.2, 0), (0, 14.2, -2.4)]
            gear.tube(path, 0.2)

    return want, things, dict(turn=0, height=6)


def straight(low=2.4, feet_at=0, hands_at=0, knees=False):
    """A straight line from the feet to the head, `low` above the hands at the shoulders."""
    ankle, long = 1.45 + feet_at, 13.0
    if knees:
        ankle, long = 0.55, 8.7  # the line starts at the knees
    lean = np.degrees(np.arccos(np.clip((hands_at + low + 0.45 - ankle) / long, -1, 1)))
    way = turn(X, lean) @ Y
    start = np.array([0, ankle, 4.3]) - way * [0, 0, long]
    want = dict(pelvis=turn(X, lean + 2), chest=turn(X, lean - 2), head=turn(X, lean - 18), grip=6)
    want["hip"] = start + way * (long - 4.5)
    for side, s in SIDES:
        if knees:
            place = want["hip"] - way * 4.1 + [s * 0.6, 1.6, -4.2]
            foot(want, side, place, [0, -1, 0.1], [0, 0.2, -1], [0, -1, -0.2])
        else:
            place = [s * 0.6, ankle, start[2]]
            foot(want, side, place, [0, -1, 0.1], [0, -0.85, 0.5], [0, 0.5, 0.85])
    return want


def push_up(
    body,
    low=4.4,
    start=2.7,
    top=5.4,
    wide=2.5,
    ahead=-0.2,
    inward=0.1,
    load=None,
    hands_up=0,
    camera=(32, 8),
    **line,
):
    """`low`: how high the shoulders are in the picture; they go from `start` up to `top`.
    `wide`: the hands from the middle; `ahead` of the shoulders."""
    want = straight(low=body.go(start, low), **line)
    hands_up = max(0, body.go(-hands_up, hands_up))
    floor = line.get("hands_at", 0)
    for side, s in SIDES:
        want["hand" + side] = [s * wide, floor + 0.45 + hands_up, 4.3 + ahead]
        want["palm" + side] = hand(side, [-s * inward, 0, 1], [0, -1, 0])
        want["elbow" + side] = [s * min(1, wide / 2), 0.6, -0.9]
    things = [partial(gear.mat, (0, -1.6), (6.4, 17.0))]
    if line.get("feet_at"):
        spot = want["footL"][2] - 0.2
        size = (4.4, line["feet_at"], 2.6)
        things.append(partial(gear.box, (0, size[1] / 2, spot), size, "frame", bevel=0.15))
    if floor > 1:
        spot = 4.3 + ahead + 0.4
        things.append(
            partial(gear.box, (0, floor / 2, spot), (6.4, floor, 2.4), "frame", bevel=0.15)
        )
    elif floor:
        for s in (1, -1):
            spot = (s * wide, floor / 2, 4.3 + ahead + 0.5)
            things.append(partial(gear.box, spot, (1.5, floor, 2.2), "frame", bevel=0.1))
    if load:
        body.place(want)
        back = body.where("spine02", [0, 3.7, -1.15])
        out = turn(X, 84) @ -Z
        things.append(partial(gear.cylinder, back, back + out * 0.45, 1.5, "rubber", 0.08))
    camera = dict(turn=camera[0], height=camera[1])
    if start < low < top:
        camera["to"] = (top - start) / (low - start)
    return want, together(*things), camera


def archer_push_up(body):
    want, things, camera = push_up(body, low=3.3, start=5.4)
    want["hip"] = want["hip"] + [body.go(0.7, -0.9), 0, 0]
    want["handR"], want["elbowR"] = [-3.0, 0.45, 4.1], [-0.6, 0.6, -0.9]
    want["handL"], want["elbowL"] = [5.6, 0.45, 4.3], [0, 0.5, -1]
    want["palmL"] = hand("L", [1, 0, 0.4], [0, -1, 0])
    wide = partial(gear.mat, (0.8, -1.6), (9.6, 17.0))
    return want, wide, dict(camera, turn=24, height=12)


def pike_push_up(body, feet_at=0, hands_at=0, low=False):
    want = dict(pelvis=turn(X, 128), chest=turn(X, 140), head=turn(X, 150), grip=6)
    want["hip"] = [0, body.go(8.5, 7.3) + feet_at * 0.35 + hands_at * 0.6, body.go(-1.0, -0.6)]
    if low:
        want = dict(pelvis=turn(X, body.go(128, 112)), chest=turn(X, body.go(142, 116)), grip=6)
        want["head"], want["hip"] = turn(X, body.go(150, 84)), body.go(
            [0, 8.0, -1.0], [0, 5.8, -1.4]
        )
    for side, s in SIDES:
        want["hand" + side] = [s * 2.2, 0.45 + hands_at, 3.3]
        want["palm" + side] = hand(side, [-s * 0.1, 0, 1], [0, -1, 0])
        want["elbow" + side] = [s, 0.3, -0.9]
        place = [s * 0.7, 1.45 + feet_at, -5.4]
        foot(want, side, place, [0, -0.2, 1], [0, -0.85, 0.5], [0, 0.5, 0.85])
    things = [partial(gear.mat, (0, -0.8), (6.0, 13.0))]
    if feet_at:
        spot = (0, feet_at / 2, -5.6)
        things.append(partial(gear.box, spot, (4.4, feet_at, 2.6), "frame", bevel=0.15))
    if hands_at:
        spot = (0, hands_at / 2, 3.9)
        things.append(partial(gear.box, spot, (6.0, hands_at, 2.4), "frame", bevel=0.15))
    return want, together(*things), dict(turn=60, height=8)


def wall_push_up(body):
    lean = body.go(11, 21)
    want = dict(pelvis=turn(X, lean + 1), chest=turn(X, lean - 1), head=turn(X, lean * 0.6), grip=6)
    want["hip"] = body.go([0, 9.2, -1.7], [0, 9.0, 0])
    for side, s in SIDES:
        want["hand" + side] = [s * 2.3, 12.9, 4.4]
        want["palm" + side] = hand(side, [0, 1, 0], [0, 0, 1])
        want["elbow" + side] = [s, -0.8, -0.3]
        foot(want, side, [s * 0.7, 1.2, -3.2], [0, 0, 1], [0, -0.5, 0.85], [0, 0.85, 0.5])
    wall = partial(gear.box, (0, 8.6, 5.0), (9.0, 17.2, 0.5), "frame", bevel=0.05)
    return want, wall, dict(turn=83, height=8)


HIGH = dict(tilt=35, turned=30, height=36)
BEHIND = dict(low=3.6, camera=(140, 20))  # shows the triceps
POSES = {
    "barbell-bench-press": press,
    "incline-barbell-bench-press": partial(press, **HIGH),
    "dumbbell-bench-press": partial(press, bar="dumbbell", wide=3.0),
    "incline-dumbbell-press": partial(press, bar="dumbbell", **HIGH),
    "smith-machine-bench-press": partial(press, bar="smith", wide=2.9),
    "smith-machine-incline-press": partial(press, bar="smith", wide=2.9, **HIGH),
    "dumbbell-squeeze-press": partial(press, bar="squeeze"),
    "dumbbell-floor-press": partial(press, bar="dumbbell", wide=3.0, floor=True, up=3.2),
    "close-grip-bench-press": partial(press, wide=1.35, up=4.1, turned=36, height=14),
    "ez-bar-close-grip-press": partial(press, wide=1.1, up=4.1, bar="ez", turned=36, height=14),
    "flat-dumbbell-fly": fly,
    "incline-dumbbell-fly": partial(fly, **HIGH),
    "dumbbell-pullover": pullover,
    "cable-fly": cable_fly,
    "high-to-low-cable-fly": partial(cable_fly, ends=(1.0, 9.4, 4.4), start=(5.2, 13.0, 1.6)),
    "low-to-high-cable-fly": partial(
        cable_fly, ends=(1.0, 13.7, 4.7), start=(4.9, 9.4, 1.4), top=1.4
    ),
    "standing-cable-chest-press": cable_press,
    "band-chest-press": cable_press,
    "machine-chest-press": machine_press,
    "iso-lateral-machine-chest-press": partial(machine_press, ends=(2.9, 9.4, 4.0)),
    "incline-iso-lateral-machine-press": partial(machine_press, tilt=62, ends=(2.6, 10.6, 3.0)),
    "pec-deck-fly": pec_deck,
    "chest-dip": dip,
    "assisted-dip": partial(dip, assisted=True),
    "triceps-dip": partial(dip, lean=6, turned=140),
    "counter-dip": partial(dip, lean=20, turned=-32),
    "bench-dip": bench_dip,
    "push-up": push_up,
    "wide-push-up": partial(push_up, wide=3.5),
    "close-grip-push-up": partial(push_up, wide=1.5, ahead=-0.6, **BEHIND),
    "diamond-push-up": partial(push_up, wide=0.75, ahead=-0.5, inward=0.7, **BEHIND),
    "archer-push-up": archer_push_up,
    "knee-push-up": partial(push_up, knees=True),
    "incline-push-up": partial(push_up, hands_at=3.4),
    "decline-push-up": partial(push_up, feet_at=3.4),
    "deficit-push-up": partial(push_up, hands_at=0.9),
    "weighted-push-up": partial(push_up, load="plate", camera=(38, 12)),
    "wall-push-up": wall_push_up,
    "pike-push-up": pike_push_up,
    "feet-elevated-pike-push-up": partial(pike_push_up, feet_at=3.0),
    "scapular-push-up": partial(push_up, low=5.4, start=4.7, wide=2.0),
    "clap-push-up": partial(push_up, low=6.4, wide=0.6, hands_up=1.7),
    "dive-bomber-push-up": partial(pike_push_up, low=True),
    "incline-pike-push-up": partial(pike_push_up, hands_at=2.4),
    "fingers-forward-pseudo-planche-push-up": partial(
        push_up, wide=1.7, ahead=-2.0, low=4.0, top=4
    ),
    "pseudo-planche-push-up": partial(push_up, wide=1.9, ahead=-2.0, low=4.0, top=4, inward=-1.2),
    "pseudo-planche-lean": partial(push_up, wide=1.9, ahead=-1.7, low=4.9, inward=-1.2),
}
