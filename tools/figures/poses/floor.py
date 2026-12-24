"""Abs, bodyweight work on the floor, stretches, cardio."""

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
    lunge,
    seated,
    standing,
    together,
)


def plank(body):
    want = dict(pelvis=turn(X, 86), chest=turn(X, 82), head=turn(X, 66), hip=[0, 3.0, 0], grip=60)
    for side, s in SIDES:
        want["hand" + side] = [s * 0.95, 0.5, 7.0]
        want["palm" + side] = hand(side, [-s * 0.1, 0, 1], [-s, 0, 0])
        want["elbow" + side] = [s * 0.1, -1, -0.3]
        foot(want, side, [s * 0.6, 1.45, -8.4], [0, -1, 0.1], [0, -0.85, 0.5], [0, 0.5, 0.85])
    return want, partial(gear.mat, (0, -0.4), (5.0, 19.0)), dict(turn=36, height=8)


def ab_wheel_rollout(body):
    want = dict(pelvis=turn(X, 72), chest=turn(X, 86), head=turn(X, 74), hip=[0, 3.5, 0.2])
    wheel = np.array([0, 0.95, 9.5])
    for side, s in SIDES:
        grip(body, want, side, wheel + X * s * 1.0, X * -s, [s * 0.8, 0.6, -0.2])
        foot(want, side, [s * 0.85, 0.55, -7.2], [0, -1, 0.35], [0, -0.12, -1], [0, -1, 0.12])

    def things():
        gear.cylinder(wheel - 1.7 * X, wheel + 1.7 * X, 0.17)
        gear.cylinder(wheel - 0.33 * X, wheel + 0.33 * X, 0.95, "rubber", 0.12)
        gear.mat((0, -4.6), (4, 6.6))

    return want, things, dict(turn=42, height=-5)


def crunch(body):
    want = dict(pelvis=turn(X, -76), chest=turn(X, -34), head=turn(X, -16), hip=[0, 1.15, 0])
    feet(want, 1.0, 4.2, 6, knee=[0, 1, 0.2])
    body.place(want)
    want["grip"] = 20
    head = body.where("head", [0, 8.2, -0.35])
    for side, s in SIDES:
        want["hand" + side] = head + [s * 1.05, 0.1, 0.35]
        want["palm" + side] = hand(side, [-s * 0.5, 0.7, -0.5], [-s, -0.1, -0.1])
        want["elbow" + side] = [s, 0.15, 0.35]
    return want, partial(gear.mat, (0, -1), (5.6, 14.5)), dict(turn=30, height=28)


def leg_raise(body, legs="straight"):
    """Hanging, the legs up."""
    want = dict(pelvis=turn(X, -22), chest=turn(X, -4), head=turn(X, 4), hip=[0, 7.4, 0.5])
    if legs == "bar":
        want.update(pelvis=turn(X, -72), chest=turn(X, -24), hip=[0, 8.6, 1.9])
    grips(body, want, [0, 17.8, 0.2], 2.1, [1, 0, 0.2])
    for side, s in SIDES:
        if legs == "bent":
            foot(want, side, [s * 0.5, 4.6, 3.6], [0, 1, 0.8], [0, -0.35, 1], [0, 1, 0.35])
        elif legs == "bar":
            foot(want, side, [s * 0.6, 16.0, 4.6], [0, 0.3, 1], [0, 0.7, -0.6], [0, -0.7, -0.7])
        else:
            foot(want, side, [s * 0.5, 8.0, 9.0], [0, 1, 0], [0, 0.7, 0.7], [0, 0.6, -0.8])
    bar = partial(gear.cylinder, [-4.6, 17.8, 0.2], [4.6, 17.8, 0.2], 0.17)
    return want, bar, dict(turn=60 if legs == "bar" else 52, height=2)


def crunch_machine(body):
    want = seated(16)
    want["pelvis"], want["head"] = turn(X, -2), turn(X, 22)
    for side, s in SIDES:
        foot(want, side, [s * 1.1, 1.6, 3.4], [0, 1, 0.8])
    body.place(want)
    pads = body.where("spine01", [0, 6.1, 1.9])
    for side, s in SIDES:
        grip(body, want, side, pads + X * s * 1.6, X * -s, [s * 0.9, -1, 0.3])

    def things():
        gear.slope(want["hip"], 88, long=5.0)
        gear.post(0, -2.5, 13.6)
        gear.box((0, 1.9, 0.5), (0.7, 3.6, 0.7), "frame", bevel=0.1)
        gear.cylinder(pads - 2.2 * X, pads + 2.2 * X, 0.2, "rubber")
        for s in (1, -1):
            up = pads + X * s * 2.2
            gear.tube([up, up + [0, 2.9, -0.8], (s * 2.2, 13.2, -2.5), (0, 13.2, -2.5)], 0.2)
        gear.cylinder((-1.9, 2.5, 4.1), (1.9, 2.5, 4.1), 0.42, "pad", 0.1)
        gear.tube([(0, 2.5, 0.6), (0, 2.5, 4.1)], 0.2)

    return want, things, dict(turn=58, height=5)


def hip_switch(body):
    want = dict(pelvis=turn(X, -14), chest=turn(X, -20), head=turn(X, -4), hip=[0, 1.15, 0], grip=6)
    want.update(footL=[3.0, 0.62, 3.0], kneeL=[1, 0.05, 0.25], toeL=unit([-0.1, -0.12, 1]))
    want.update(footR=[0.95, 0.62, 1.55], kneeR=[-1, 0.1, 0.6], toeR=unit([0.9, -0.12, 0.35]))
    want.update(soleL=[-1, 0.3, 0], soleR=[0, 0.4, -1])
    for side, s in SIDES:
        want["hand" + side] = [s * 2.5, 0.42, -3.1]
        want["palm" + side] = hand(side, [s * 0.5, -0.1, -1], [0, -1, 0])
        want["elbow" + side] = [s * 0.7, 0.3, -0.8]
    return want, partial(gear.mat, (0, 0.5), (9.5, 10.5)), dict(turn=160, height=34)


def run(body):
    want = dict(
        pelvis=turn(X, 12) @ turn(Y, -8),
        chest=turn(X, 13) @ turn(Y, 10),
        head=turn(X, 3),
        hip=[0, 9.75, 0],
    )
    want.update(footL=[0.75, 6.1, 0.55], kneeL=[0.05, 0.3, 1], toeL=unit([0, -0.35, 1]))
    want.update(footR=[-0.55, 1.75, -4.3], kneeR=[0, -0.2, 1], toeR=unit([0, -0.85, 0.55]))
    want.update(soleR=[0, 0.5, 0.85])
    arm(body, want, "L", [0.25, -0.75, -0.8], [0.1, -0.35, 1], Y)
    arm(body, want, "R", [-0.3, -1, 0.25], [0.1, 0.75, 0.75], Y)
    return want, lambda: None, dict(turn=66, height=2)


def lying_legs(body, legs="up", head_up=False):
    """On the back, the legs doing the work."""
    want = dict(pelvis=turn(X, -92), chest=turn(X, -88), head=turn(X, -80), hip=[0, 1.05, 0])
    if head_up:
        want.update(pelvis=turn(X, -86), chest=turn(X, -58), head=turn(X, -40))
    spots = {
        "up": [([s * 0.5, 9.2, 3.4], [0, 0.2, 1], [0, 0.5, 0.8]) for s in (1, -1)],
        "low": [([s * 0.5, 2.7, 8.5], [0, 1, 0.1], [0, 0.6, 0.8]) for s in (1, -1)],
        "flutter": [
            ([0.5, 4.4, 7.9], [0, 1, 0], [0, 0.5, 0.8]),
            ([-0.5, 1.9, 8.6], [0, 1, 0], [0, 0.5, 0.8]),
        ],
        "tucked": [([s * 0.5, 6.6, 1.6], [0, 0.6, -0.6], [0, 0.4, 0.9]) for s in (1, -1)],
        "bug": [
            ([0.6, 5.6, 4.2], [0, 1, 0], [0, 0.3, 1]),
            ([-0.6, 1.9, 8.6], [0, 1, 0], [0, 0.6, 0.8]),
        ],
        "bicycle": [
            ([0.6, 4.6, 2.9], [0, 0.9, -0.2], [0, 0.3, 1]),
            ([-0.6, 2.7, 8.4], [0, 1, 0], [0, 0.5, 0.8]),
        ],
    }[legs]
    if legs == "tucked":
        want.update(pelvis=turn(X, -124), chest=turn(X, -88), hip=[0, 1.7, 0])
    for (side, s), (place, knee, toe) in zip(SIDES, spots):
        foot(want, side, place, knee, toe, np.cross(toe, X))
    return want


def on_the_back(body, legs="up", arms_at="sides", head_up=False, turned=66, height=14):
    want = lying_legs(body, legs, head_up)
    if arms_at == "sides":
        want["grip"] = 6
        for side, s in SIDES:
            want["hand" + side] = [s * 2.1, 0.35, 0.8]
            want["palm" + side] = hand(side, [0, 0, 1], [0, -1, 0])
            want["elbow" + side] = [s, 0, -0.2]
    elif arms_at == "over":
        arms(body, want, [0.06, 0.18, -1], [-0.04, 0.22, -1])
    elif arms_at == "ahead":
        arms(body, want, [0.05, 0.55, 1], [-0.05, 0.6, 1])
    elif arms_at == "bug":
        arm(body, want, "L", [0.05, 0.2, -1], [0, 0.2, -1])
        arm(body, want, "R", [-0.05, 1, 0], [0, 1, 0])
    elif arms_at == "head":
        body.place(want)
        want["grip"] = 20
        head = body.where("head", [0, 8.2, -0.35])
        for side, s in SIDES:
            want["hand" + side] = head + [s * 1.05, 0.2, 0.3]
            want["palm" + side] = hand(side, [-s * 0.5, 0.6, -0.6], [-s, -0.1, -0.1])
            want["elbow" + side] = [s, 0.3, 0.2]
    return want, partial(gear.mat, (0, -0.4), (5.6, 17.0)), dict(turn=turned, height=height)


def bicycle(body):
    want, mat, _ = on_the_back(body, "bicycle", "head", head_up=True)
    want["chest"] = turn(Y, 24) @ turn(X, -52)
    return want, mat, dict(turn=52, height=22)


def v_up(body):
    want = dict(pelvis=turn(X, -48), chest=turn(X, -26), head=turn(X, -12), hip=[0, 1.1, 0])
    for side, s in SIDES:
        foot(want, side, [s * 0.5, 7.4, 6.0], [0, 1, -0.6], [0, 0.9, 0.5], [0, 0.5, -0.9])
    arms(body, want, [0.05, 0.05, 1], [-0.05, 0.12, 1])
    return want, partial(gear.mat, (0, 0), (5.0, 12.0)), dict(turn=66, height=8)


def russian_twist(body):
    want = dict(pelvis=turn(X, -38), hip=[0, 1.1, 0])
    want["chest"], want["head"] = turn(Y, 38) @ turn(X, -26), turn(Y, 24) @ turn(X, -8)
    for side, s in SIDES:
        foot(want, side, [s * 0.5, 2.6, 6.2], [0, 1, 0.1], [0, 0.35, 1], [0, 1, -0.35])
    for side, s in SIDES:
        grip(body, want, side, [2.9 + s * 0.35, 3.4, 1.7], [0, 1, 0], [s, -0.5, 0])
    return want, partial(gear.mat, (0, 0.6), (5.6, 12.0)), dict(turn=52, height=12)


def dragon_flag(body):
    want = dict(pelvis=turn(X, -128), chest=turn(X, -122), head=turn(X, -96), hip=[0, 8.0, 0.4])
    for side, s in SIDES:
        foot(want, side, [s * 0.4, 13.4, 7.0], [0, 1, -0.8], [0, 0.7, 0.7], [0, 0.7, -0.7])
        grip(body, want, side, [s * 0.95, 5.0, -5.2], [0, 1, 0], [s * 0.6, 1, 0.2])
    return want, partial(gear.bench, 1.6, -6.4), dict(turn=78, height=8)


def l_sit(body):
    want = dict(pelvis=turn(X, -6), chest=turn(X, 4), head=turn(X, 0), hip=[0, 2.6, 0], grip=6)
    for side, s in SIDES:
        want["hand" + side] = [s * 2.0, 1.45, 0.4]
        want["palm" + side] = hand(side, [0, 0, 1], [0, -1, 0])
        want["elbow" + side] = [s * 0.3, 0, -1]
        foot(want, side, [s * 0.4, 3.0, 8.6], [0, 1, 0], [0, 0.6, 0.8], [0, 0.8, -0.6])
    blocks = lambda: [  # noqa: E731
        gear.box((s * 2.0, 0.5, 0.9), (1.2, 1.0, 2.6), "frame", bevel=0.12) for s in (1, -1)
    ]
    return want, blocks, dict(turn=58, height=8)


def side_plank(body, bench=0):
    """On one forearm, the body in one line, facing the camera."""
    lean = 74 - bench * 3
    tilt = turn(Z, -lean)  # the head to the figure's left, the left side down
    want = dict(pelvis=tilt, chest=tilt, head=turn(Z, -lean + 8), hip=[0, 3.6 + bench * 0.3, 0])
    foot(want, "L", [-8.3, 0.75, 0], [0, 0, 1], [0, 0, 1], [1, 0.3, 0])
    foot(want, "R", [-8.1, 1.9, 0], [0, 0, 1], [0, 0, 1], [1, 0.3, 0])
    if bench:
        foot(want, "R", [-7.9, bench + 0.8, 0], [0, 0, 1], [0, 0, 1], [1, 0.2, 0])
        foot(want, "L", [-6.6, 1.0, 2.2], [0, 0, 1], [0, 0, 1], [1, 0.3, 0])
    arm(body, want, "L", [0.02, -1, 0.05], [0.0, -0.08, 1], [0, 1, 0])
    arm(body, want, "R", [-0.05, 1, 0.05], [0, 1, 0.02])
    want.pop("fistL")
    things = [partial(gear.mat, (-0.8, 1.2), (18.0, 6.6))]
    if bench:
        spot = (-7.8, bench / 2, 0)
        things.append(partial(gear.box, spot, (2.8, bench, 3.4), "frame", bevel=0.15))
    return want, together(*things), dict(turn=-16, height=8)


def on_all_fours(body, arm_out=False, leg="down", back=0):
    """Hands under the shoulders, knees under the hips. `back`: rounded above 0."""
    want = dict(pelvis=turn(X, 88 - back), chest=turn(X, 84 + back), head=turn(X, 60 + back))
    want["hip"], want["grip"] = [0, 4.75, 0], 6
    for side, s in SIDES:
        want["hand" + side] = [s * 1.5, 0.45, 4.6]
        want["palm" + side] = hand(side, [0, 0, 1], [0, -1, 0])
        want["elbow" + side] = [s * 0.3, 0.2, -1]
        foot(want, side, [s * 0.9, 0.5, -4.4], [0, -1, 0.1], [0, -0.15, -1], [0, -1, 0.15])
    if arm_out:
        arm(body, want, "L", [0.1, 0.15, 1], [0, 0.05, 1])
    if leg == "back":
        foot(want, "R", [-0.8, 4.9, -8.7], [0, -1, 0], [0, -0.7, -0.7], [0, -0.7, 0.7])
    if leg == "up":
        foot(want, "L", [0.9, 9.0, -3.7], [0, -0.6, -1], [0, 0.3, -1], [0, -1, -0.3])
    if leg == "side":
        foot(want, "L", [5.4, 3.6, -3.2], [1, -0.3, 0.3], [0.1, -0.3, -1], [0.3, -1, 0.3])
    return want, partial(gear.mat, (0, 0), (5.6, 13.0)), dict(turn=62, height=10)


def climber(body):
    from poses.chest import push_up

    want, mat, _ = push_up(body, wide=1.9, low=5.1)
    foot(want, "L", [0.8, 1.9, -0.6], [0.1, -0.2, 1], [0, -0.7, 0.7], [0, 0.7, 0.7])
    return want, mat, dict(turn=62, height=8)


def shoulder_tap(body):
    from poses.chest import push_up

    want, mat, _ = push_up(body, wide=1.6, low=5.1)
    body.place(want)
    want["handR"], want["elbowR"] = body.joint("shoulder", "L") + [-0.9, -0.9, 0.7], [-0.4, -1, 0.2]
    want["palmR"] = hand("R", [1, 0.4, 0], [0, 1, 0])
    return want, mat, dict(turn=40, height=10)


def renegade_row(body):
    from poses.chest import push_up

    want, mat, _ = push_up(body, wide=1.5, low=5.6)
    arm(body, want, "R", [0.02, -1, 0.05], [0.0, -1, 0.05], [0, 0, 1])
    arm(body, want, "L", [0.25, 0.25, -1], [-0.05, -1, 0.1], [0, 0, 1])
    return want, together(bells(want), mat), dict(turn=52, height=14)


def bear(body):
    want, mat, _ = on_all_fours(body)
    want["hip"] = [0, 5.4, 0]
    for side, s in SIDES:
        foot(want, side, [s * 0.9, 1.45, -3.2], [0, -0.4, 1], [0, -0.75, 0.66], [0, 0.66, 0.75])
    want["handL"] = [1.5, 0.45, 5.6]
    foot(want, "R", [-0.9, 1.45, -1.4], [0, -0.2, 1], [0, -0.75, 0.66], [0, 0.66, 0.75])
    return want, mat, dict(turn=58, height=10)


def cable_crunch(body):
    want = dict(pelvis=turn(X, 30), chest=turn(X, 74), head=turn(X, 78), hip=[0, 4.4, -1.4])
    for side, s in SIDES:
        foot(want, side, [s * 0.9, 0.5, -5.2], [0, -0.6, 1], [0, -0.15, -1], [0, -1, 0.15])
    body.place(want)
    head = body.where("head", [0, 8.4, 0.6])
    for side, s in SIDES:
        grip(body, want, side, head + [s * 1.0, 0.3, 0.2], [0, 1, 0.4], [s * 0.6, -1, 0.4])
    top = [0, 14.6, 6.6]

    def things():
        for side in "LR":
            gear.cylinder(want["fist" + side], top, 0.12, "rubber")
        gear.pulley(top)
        gear.post(0, 7.4, 15.6)
        gear.mat((0, -1.6), (4.6, 9.0))

    return want, things, dict(turn=62, height=6)


def twist_against(body, load="cable"):
    """Standing sideways to a pulley: pulling across, or holding still."""
    want = standing(wide=1.7)
    hold = load == "band"
    if not hold:
        want["chest"], want["head"] = turn(Y, 30) @ turn(X, 6), turn(Y, 18)
    spot = np.array([0, 11.8, 5.2]) if hold else np.array([3.4, 8.4, 4.0])
    for side, s in SIDES:
        grip(body, want, side, spot + [s * 0.35, 0, 0], [0, 1, 0], [s, -0.6, 0])
    far = [-7.0, 11.8 if hold else 16.0, 1.6]

    def things():
        gear.cable(spot, far)
        gear.pulley(far, (0, 0, 1))
        gear.box((far[0] - 0.3, 8.6, 1.0), (0.7, 17.2, 0.7), "frame", bevel=0.1)
        gear.box((far[0] - 0.3, 0.16, 1.0), (0.7, 0.32, 4.4), "frame", bevel=0.1)

    return want, things, dict(turn=18, height=8)


def side_bend(body):
    tilt = turn(Z, -20)
    want = standing(chest=tilt, head=turn(Z, -14))
    arm(body, want, "L", [0.05, -1, 0], [-0.05, -1, 0.1], [-0.4, 0, 1])
    arm(body, want, "R", [-0.9, 0.55, -0.1], [0.75, 0.65, -0.1])
    want["grip"] = 60
    return want, bells(want, "L"), dict(turn=-10, height=3)


def superman(body, arms_at="ahead"):
    """Face down, the chest and the legs off the floor."""
    want = dict(pelvis=turn(X, 92), chest=turn(X, 66), head=turn(X, 50), hip=[0, 1.1, 0])
    for side, s in SIDES:
        foot(want, side, [s * 0.8, 2.5, -8.4], [0, -1, 0], [0, -0.1, -1], [0, -1, 0.1])
    ways = {
        "ahead": ([0.15, 0.2, 1], [0.0, 0.1, 1]),
        "y": ([0.7, 0.35, 1], [0.6, 0.35, 1]),
        "t": ([1, 0.25, 0.15], [1, 0.2, 0.1]),
        "w": ([0.9, 0.2, -0.5], [0.35, 0.2, 1]),
        "back": ([0.45, 0.3, -1], [0.2, 0.2, -1]),
        "press": ([0.55, -0.5, -0.6], [0.0, -0.75, 1]),
    }
    arms(body, want, *ways[arms_at])
    if arms_at == "press":
        want["chest"] = turn(X, 52)
        want.pop("footL"), want.pop("footR")
        for side, s in SIDES:
            foot(want, side, [s * 0.8, 0.7, -8.6], [0, -1, 0], [0, -0.1, -1], [0, -1, 0.1])
            want["hand" + side], want["elbow" + side] = [s * 1.9, 0.45, 4.6], [s * 0.4, 0.6, -1]
            want["palm" + side] = hand(side, [0, 0, 1], [0, -1, 0])
        want["grip"] = 6
    wide = 9.0 if arms_at in ("t", "y", "w") else 5.6
    height = 12 if arms_at == "ahead" else 26
    return want, partial(gear.mat, (0, 0.4), (wide, 18.0)), dict(turn=128, height=height)


def handstand(body, wall=False, low=False):
    """Upside down. `low`: the bottom of a handstand push-up."""
    want = dict(pelvis=turn(X, 180), chest=turn(X, 184), head=turn(X, 170), grip=6)
    want["hip"] = [0, 7.6 if low else 10.4, 0]
    for side, s in SIDES:
        want["hand" + side] = [s * 2.2, 0.45, 0.2]
        want["palm" + side] = hand(side, [s * 0.1, 0, -1], [0, -1, 0])
        want["elbow" + side] = [s, 0, 0.5]
        place = [s * 0.4, want["hip"][1] + 8.5, 0.3]
        foot(want, side, place, [0, 0, -1], [0, 1, -0.25], [0, -0.3, -1])
    side_of = partial(gear.box, (0, 10.0, 1.9), (7.0, 20.0, 0.5), "frame", bevel=0.05)
    return want, side_of if wall else (lambda: None), dict(turn=150 if not wall else 118, height=4)


def wall_walk(body):
    want = dict(pelvis=turn(X, 142), chest=turn(X, 142), head=turn(X, 128), grip=6)
    want["hip"] = [0, 8.4, 0]
    for side, s in SIDES:
        want["hand" + side] = [s * 1.9, 0.45, 5.4]
        want["palm" + side] = hand(side, [0, 0, 1], [0, -1, 0])
        want["elbow" + side] = [s * 0.4, 0, -1]
        foot(want, side, [s * 0.6, 15.2, -5.4], [0, 0, 1], [0, 0.8, -0.4], [0, 0.4, 0.9])
    wall = partial(gear.box, (0, 9.0, -6.9), (7.0, 18.0, 0.5), "frame", bevel=0.05)
    return want, wall, dict(turn=66, height=5)


def clam(body):
    """On the side, the knees bent, the top one lifted."""
    tilt = turn(Z, -90)  # the head to the figure's left, the left side down
    want = dict(pelvis=tilt, chest=tilt, head=turn(Z, -72), hip=[0, 1.8, 0])
    foot(want, "L", [-4.6, 0.7, 0.2], [-0.4, 0, 1], [-0.8, 0, 0.6], [0.6, 0, 0.8])
    foot(want, "R", [-4.5, 1.7, 0.3], [-0.2, 1.1, 0.7], [-0.8, 0, 0.6], [0.6, 0.3, 0.8])
    arm(body, want, "L", [1, -0.1, 0.25], [-0.25, 0.42, 0.1])
    arm(body, want, "R", [-0.3, -0.3, 1], [0.35, -1, 0.1])
    return want, partial(gear.mat, (0.4, 0.8), (15.0, 7.0)), dict(turn=172, height=30)


def band_walk(body):
    want = dict(pelvis=turn(X, 26), chest=turn(X, 20), head=turn(X, 6), hip=[0, 7.4, -1.4])
    feet(want, 2.2, 0, 8)
    arms(body, want, [0.2, -1, 0.35], [-0.45, 0.5, 0.75], [0, 1, 0])

    def band():
        knees = [body.joint("knee", side) for side in "LR"]
        for z in (0.85, -0.75):
            gear.cylinder(knees[0] + [0.2, 0.5, z], knees[1] + [-0.2, 0.5, z], 0.2, "rubber")

    return want, band, dict(turn=146, height=6)


def get_up(body):
    """The kneeling stage, the kettlebell overhead."""
    want = lunge(front="L", lean=4)
    arm(body, want, "R", [-0.08, 1, 0], [0, 1, 0], [1, 0, 0])
    arm(body, want, "L", [0.35, -1, 0.1], [0.3, -0.7, 0.6])
    bell = partial(gear.kettlebell, want["fistR"], (0, 0.25, -1))
    return want, bell, dict(turn=48, height=5)


# --- Stretches and mobility ----------------------------------------------------------------


def lunge_stretch(body):
    want = dict(
        pelvis=turn(X, -4), chest=turn(X, -14), head=turn(X, -20), hip=[0, 5.0, 0.3], grip=8
    )
    want.update(footL=[0.8, ANKLE, 4.3], kneeL=[0.05, 0.3, 1], toeL=unit([0.05, 0, 1]))
    want.update(footR=[-0.75, 0.5, -7.0], kneeR=[0, -0.6, 1], toeR=unit([0, -0.1, -1]))
    want["soleR"] = [0, -1, 0.1]
    for side, s in SIDES:
        want["hand" + side] = [s * 1.1, 15.6, -1.0]
        want["elbow" + side] = [s, -0.1, 0.4]
        want["palm" + side] = hand(side, [s * 0.05, 1, -0.15], [-s, 0, 0.1])
    return want, partial(gear.mat, (0, -1.2), (4.2, 15.0)), dict(turn=66, height=7)


def childs_pose(body):
    want = dict(pelvis=turn(X, 72), chest=turn(X, 96), head=turn(X, 104), hip=[0, 2.6, -2.6])
    want["grip"] = 6
    for side, s in SIDES:
        foot(want, side, [s * 0.7, 0.5, -4.0], [s * 0.3, 0, 1], [0, -0.1, -1], [0, -1, 0.1])
        want["hand" + side] = [s * 1.5, 0.45, 7.4]
        want["palm" + side] = hand(side, [0, 0, 1], [0, -1, 0])
        want["elbow" + side] = [s, 0.4, 0]
    return want, partial(gear.mat, (0, 1.4), (5.6, 15.0)), dict(turn=112, height=14)


def downward_dog(body):
    want = dict(pelvis=turn(X, 128), chest=turn(X, 134), head=turn(X, 140), hip=[0, 7.9, -0.6])
    want["grip"] = 6
    for side, s in SIDES:
        want["hand" + side] = [s * 1.7, 0.45, 6.2]
        want["palm" + side] = hand(side, [0, 0, 1], [0, -1, 0])
        want["elbow" + side] = [s, 0, -0.4]
        foot(want, side, [s * 0.9, 0.85, -4.6], [0, 0, 1])
    return want, partial(gear.mat, (0, 0.8), (5.6, 15.0)), dict(turn=108, height=8)


def butterfly_stretch(body):
    want = dict(pelvis=turn(X, 2), chest=turn(X, 10), head=turn(X, 6), hip=[0, 1.15, 0])
    for side, s in SIDES:
        foot(want, side, [s * 0.35, 0.7, 4.3], [s, 0.5, 0.1], [s * 0.2, 0, 1], [s * 0.2, 1, 0])
        want["hand" + side] = [s * 0.75, 1.2, 4.2]
        want["palm" + side] = hand(side, [-s * 0.4, -0.3, 1], [-s, -0.2, 0])
        want["elbow" + side] = [s, 0, 0]
    want["grip"] = 45
    return want, partial(gear.mat, (0, 1.0), (10.0, 9.0)), dict(turn=0, height=24)


def pigeon(body):
    want = dict(pelvis=turn(X, 8), chest=turn(X, 12), head=turn(X, 4), hip=[0, 1.7, 0], grip=6)
    foot(want, "L", [-1.6, 0.6, 2.9], [1, 0, 0.7], [-0.8, 0, 0.4], [0.3, 0.4, 1])
    foot(want, "R", [-1.0, 0.5, -8.4], [0, -1, 0.1], [0, -0.1, -1], [0, -1, 0.1])
    for side, s in SIDES:
        want["hand" + side] = [s * 2.0, 0.45, 2.6]
        want["palm" + side] = hand(side, [0, 0, 1], [0, -1, 0])
        want["elbow" + side] = [s, 0, -0.6]
    return want, partial(gear.mat, (0, -2.0), (7.0, 15.0)), dict(turn=52, height=16)


def seated_twist(body):
    want = dict(pelvis=turn(X, 0), hip=[0, 1.15, 0])
    want["chest"], want["head"] = turn(Y, 48), turn(Y, 70)
    foot(want, "R", [-0.7, 0.75, 8.4], [0, 1, 0], [0, 1, 0.2], [0, 0.2, -1])
    foot(want, "L", [-1.6, 0.74, 3.0], [0.1, 1, 0], [0, 0, 1])
    arm(body, want, "R", [0.55, -0.45, 1], [0.35, 0.85, 0.1])
    arm(body, want, "L", [0.45, -1, -0.65], [0.1, -1, -0.35])
    return want, partial(gear.mat, (0, 2.0), (6.4, 14.0)), dict(turn=34, height=14)


def figure_four(body):
    """On the back, one ankle over the other knee."""
    want = dict(pelvis=turn(X, -96), chest=turn(X, -88), head=turn(X, -76), hip=[0, 1.1, 0])
    foot(want, "R", [-0.7, 4.4, 4.4], [0, 1, 0], [0, 0.2, 1], [0, 1, 0])
    foot(want, "L", [-0.9, 5.4, 1.3], [1, 0.5, 0.2], [-0.8, 0.2, 0.4], [0.2, 0.4, -1])
    for side, s in SIDES:
        want["hand" + side] = [-0.6 + s * 0.9, 4.3, 0.8]
        want["palm" + side] = hand(side, [-s * 0.4, 0.4, 1], [-s, 0, 0.3])
        want["elbow" + side] = [s, 0, -0.3]
    want["grip"] = 40
    return want, partial(gear.mat, (0, -1.6), (5.6, 13.0)), dict(turn=52, height=14)


def standing_stretch(body, which="quad"):
    want = standing(wide=0.8)
    things = lambda: None  # noqa: E731
    camera = dict(turn=62, height=5)
    if which == "quad":
        foot(want, "L", [0.9, 7.6, -2.5], [0, -1, 0.4], [0, 0.9, -0.1], [0, -0.2, -1])
        want["handL"], want["elbowL"] = [1.5, 8.2, -2.9], [0.6, 0, -1]
        want["palmL"], want["grip"] = hand("L", [-0.3, -0.7, 0.4], [-0.5, 0.2, 0.8]), 60
        arm(body, want, "R", [-0.5, -0.8, 0.5], [0.1, -0.5, 1])
    elif which == "hamstring":
        want = dict(pelvis=turn(X, 40), chest=turn(X, 44), head=turn(X, 26), hip=[0, 8.6, -1.4])
        foot(want, "R", [-0.8, 0.74, -0.6], [0, 0.1, 1])
        foot(want, "L", [0.9, 0.95, 4.6], [0, 1, 0.1], [0, 0.6, 0.8], [0, 0.8, -0.6])
        arms(body, want, [0.05, -1, 0.35], [-0.1, -0.7, 0.8])
    elif which == "calf":
        want = dict(pelvis=turn(X, 20), chest=turn(X, 14), head=turn(X, 6), hip=[0, 8.4, 0.8])
        foot(want, "L", [0.8, 0.74, 2.8], [0, 0.1, 1])
        foot(want, "R", [-0.8, 0.8, -4.6], [0, 0, 1])
        for side, s in SIDES:
            want["hand" + side] = [s * 1.7, 13.0, 5.6]
            want["palm" + side] = hand(side, [0, 1, 0], [0, 0, 1])
            want["elbow" + side] = [s * 0.6, -1, 0]
        want["grip"] = 4
        things = partial(gear.box, (0, 8.6, 6.4), (7.0, 17.2, 0.5), "frame", bevel=0.05)
        camera = dict(turn=112, height=4)
    elif which == "triceps":
        arm(body, want, "L", [0.25, 1, -0.05], [-0.5, -1, -0.3])
        body.place(want)
        want["handR"] = body.joint("elbow", "L") + [-0.5, 0.35, -0.2]
        want["palmR"] = hand("R", [1, 0.1, 0], [0, -1, -0.2])
        want["elbowR"] = [-1, 0.6, 0]
        camera = dict(turn=160, height=4, above=NEAR)
    elif which == "shoulder":
        arm(body, want, "L", [-0.75, -0.02, 0.75], [-1, 0.02, 0.1])
        body.place(want)
        want["handR"] = body.joint("elbow", "L") + [-0.1, 0.2, 0.75]
        want["palmR"] = hand("R", [0.4, 1, 0.1], [0, 0.1, -1])
        want["elbowR"], want["grip"] = [-0.6, -1, 0.3], 40
        camera = dict(turn=14, height=4, above=NEAR)
    elif which == "neck":
        want["head"] = turn(Z, -28)
        arms(body, want, [0.22, -1, 0], [0.05, -1, 0.12])
        body.place(want)
        want["handR"] = body.where("head", [-1.0, 9.0, 0.7])
        want["palmR"], want["elbowR"] = hand("R", [1, -0.2, 0], [0, -1, 0]), [-1, 0.1, 0]
        camera = dict(turn=8, height=4, above=NEAR)
    elif which == "wrist":
        arm(body, want, "L", [0.05, -0.25, 1], [-0.1, 0.02, 1])
        want["palmL"], want["grip"] = hand("L", [0, 1, 0.1], [0, 0, 1]), 8
        body.place(want)
        want["handR"] = np.array(want["handL"]) + [-0.2, 1.0, 1.2]
        want["palmR"], want["elbowR"] = hand("R", [0.6, 0.6, 0], [0, 0, -1]), [-1, -0.6, 0]
        camera = dict(turn=52, height=6, above=NEAR)
    elif which == "doorway":
        foot(want, "L", [0.8, 0.74, 1.8], [0, 0.1, 1])
        arms(body, want, [1, 0.0, -0.1], [0.05, 1, 0.1])
        things = lambda: [  # noqa: E731
            gear.box((s * 5.4, 9.2, 0.9), (0.8, 18.4, 0.6), "frame", bevel=0.05) for s in (1, -1)
        ] + [gear.box((0, 18.6, 0.9), (11.6, 0.8, 0.6), "frame", bevel=0.05)]
        camera = dict(turn=10, height=3)
    return want, things, camera


def leg_swing(body):
    want = standing(wide=0.7)
    foot(want, "L", [0.8, 6.4, 7.0], [0, 1, 0.1], [0, 0.6, 0.8], [0, 0.8, -0.6])
    arm(body, want, "L", [0.9, -0.5, -0.2], [0.8, -0.4, 0.3])
    grip(body, want, "R", [-3.4, 12.4, 1.0], Y, [-0.4, -1, -0.3])
    rail = partial(gear.cylinder, (-3.4, 0, 1.0), (-3.4, 15.6, 1.0), 0.22, "frame")
    return want, rail, dict(turn=62, height=5)


def arm_circles(body):
    want = standing()
    arms(body, want, [1, 0.02, 0], [1, 0.05, 0.05])
    return want, (lambda: None), dict(turn=8, height=4, above=NEAR)


def pass_through(body):
    want = standing()
    arms(body, want, [0.75, 1, -0.05], [0.7, 1, -0.1], [-1, 0.6, 0])
    band = partial(gear.cylinder, want["fistL"], want["fistR"], 0.13, "rubber")
    return want, band, dict(turn=16, height=2, above=NEAR)


def wall_slide(body):
    want = standing(pelvis=turn(X, -2), chest=turn(X, -2), hip=9.1)
    arms(body, want, [1, 0.35, -0.12], [0.12, 1, -0.12])
    feet(want, 1.0, 1.2, 8)
    wall = partial(gear.box, (0, 9.4, -1.6), (12.0, 18.8, 0.5), "frame", bevel=0.05)
    return want, wall, dict(turn=24, height=4)


def hip_flexor_stretch(body):
    want = lunge(lean=-4, drop=5.0, ahead=3.6, behind=-4.4)
    foot(want, "R", [-0.85, 0.5, -4.8], [0, -1, 0.6], [0, -0.1, -1], [0, -1, 0.1])
    arms(body, want, [0.55, -0.9, 0.2], [-0.75, -0.35, 0.55])
    return want, partial(gear.mat, (0, -0.6), (4.6, 12.0)), dict(turn=62, height=6)


def ankle_to_wall(body):
    want = lunge(lean=6, drop=5.0, ahead=2.6, behind=-3.8)
    want["footL"] = [0.85, 0.74, 2.0]
    for side, s in SIDES:
        want["hand" + side] = [s * 1.7, 10.6, 5.3]
        want["palm" + side] = hand(side, [0, 1, 0], [0, 0, 1])
        want["elbow" + side] = [s * 0.5, -1, 0]
    want["grip"] = 4
    wall = partial(gear.box, (0, 7.6, 6.2), (6.4, 15.2, 0.5), "frame", bevel=0.05)
    return want, wall, dict(turn=106, height=4)


def greatest_stretch(body):
    """A long lunge, one hand down, the other arm up."""
    want = dict(pelvis=turn(X, 46), hip=[0, 4.2, -0.6], head=turn(X, 20))
    want["chest"] = turn(Y, 50) @ turn(X, 58)
    foot(want, "L", [1.3, 0.74, 3.8], [0.2, 0.4, 1])
    foot(want, "R", [-0.8, 1.45, -8.6], [0, -1, 0.3], [0, -0.85, 0.5], [0, 0.5, 0.85])
    arm(body, want, "L", [0.35, 1, 0.1], [0.1, 1, 0])
    want["handR"], want["elbowR"] = [-1.4, 0.5, 4.2], [-0.5, 0, -1]
    want["palmR"], want["grip"] = hand("R", [0, 0, 1], [0, -1, 0]), 6
    return want, partial(gear.mat, (0, -1.6), (5.6, 16.0)), dict(turn=52, height=10)


def thread_needle(body):
    want, mat, _ = on_all_fours(body)
    want["chest"], want["head"] = turn(Z, -34) @ turn(X, 98), turn(X, 100)
    arm(body, want, "R", [1, -0.5, 0.25], [1, -0.15, 0.2])
    want["handL"] = [1.6, 0.45, 6.4]
    return want, mat, dict(turn=48, height=14)


def inchworm(body):
    want = dict(pelvis=turn(X, 112), chest=turn(X, 128), head=turn(X, 130), hip=[0, 8.4, -1.2])
    want["grip"] = 6
    for side, s in SIDES:
        want["hand" + side] = [s * 1.5, 0.45, 4.8]
        want["palm" + side] = hand(side, [0, 0, 1], [0, -1, 0])
        want["elbow" + side] = [s, 0, -0.4]
        foot(want, side, [s * 0.9, 0.8, -2.8], [0, 0, 1])
    return want, partial(gear.mat, (0, 0.6), (5.6, 13.0)), dict(turn=74, height=8)


# --- Cardio --------------------------------------------------------------------------------


def running(body, stage="run", **more):
    want, things, camera = run(body)
    if stage == "walk":
        want = standing(hip=9.1, wide=0.6)
        foot(want, "L", [0.6, 0.95, 2.6], [0, 0.1, 1], [0, 0.3, 1], [0, 1, -0.3])
        foot(want, "R", [-0.6, 1.5, -2.5], [0, 0, 1], [0, -0.55, 0.83], [0, 0.83, 0.55])
        arm(body, want, "L", [0.2, -1, -0.45], [0.05, -0.75, 0.6], Y)
        arm(body, want, "R", [-0.2, -1, 0.35], [0.1, -0.35, 1], Y)
        camera = dict(turn=62, height=4)
    if stage == "knees":
        want = standing(hip=9.9, wide=0.7)
        foot(want, "L", [0.8, 6.4, 3.3], [0, 1, 0.8], [0, -0.35, 1], [0, 1, 0.35])
        foot(want, "R", [-0.7, 1.6, -0.2], [0, 0, 1], [0, -0.7, 0.7], [0, 0.7, 0.7])
        arm(body, want, "L", [0.2, -1, -0.5], [0.05, 0.0, 1], Y)
        arm(body, want, "R", [-0.2, -1, 0.4], [0.1, 0.75, 0.75], Y)
        camera = dict(turn=58, height=3)
    if stage == "kicks":
        want = standing(lean=6, hip=9.7, wide=0.7)
        foot(want, "L", [0.8, 7.6, -2.8], [0, -1, 0.4], [0, 0.6, -0.8], [0, -0.8, -0.6])
        foot(want, "R", [-0.7, 1.5, 0], [0, 0, 1], [0, -0.7, 0.7], [0, 0.7, 0.7])
        arm(body, want, "L", [0.2, -1, 0.3], [0.05, 0.4, 1], Y)
        arm(body, want, "R", [-0.2, -1, -0.4], [0.1, 0.1, 1], Y)
        camera = dict(turn=70, height=3)
    slope = more.get("slope")
    if slope is not None:  # on a treadmill
        tilt = turn(X, -slope)
        want["hip"] = np.array(want["hip"]) + [0, 1.0, 0]
        for side in "LR":
            place = np.array(want["foot" + side], float)
            want["foot" + side] = place + [0, 1.0 + np.tan(np.radians(slope)) * place[2], 0]
            if want.get("hand" + side) is not None:
                want["hand" + side] = np.array(want["hand" + side]) + [0, 1.0, 0]
            if "fist" + side in want:
                want["fist" + side] = np.array(want["fist" + side]) + [0, 1.0, 0]

        def treadmill():
            gear.box((0, 0.5, 0), (4.6, 0.7, 13.6), "frame", turned=tilt, bevel=0.15)
            if more.get("hill"):
                return
            for s in (1, -1):
                gear.tube([(s * 2.0, 0.6 + slope * 0.1, 6.0), (s * 2.0, 11.4, 6.8)], 0.22)
            gear.box((0, 11.6, 6.9), (4.6, 1.5, 0.5), "rubber", turned=turn(X, -24), bevel=0.15)

        things = treadmill
    if more.get("stairs"):
        want["hip"] = np.array(want["hip"]) + [0, 0.7, 0]
        foot(want, "L", [0.7, 3.5, 2.6], [0, 0.3, 1])
        foot(want, "R", [-0.7, 1.1, -1.8], [0, 0, 1], [0, -0.5, 0.86], [0, 0.86, 0.5])

        def stairs():
            for i in range(4):
                gear.box((0, 0.7 * i + 0.35, 1.0 + i * 1.9), (6.0, 1.4 * i + 0.7, 1.9), "frame")

        things = stairs

    return want, things, camera


def jumping_jack(body):
    want = dict(hip=[0, 10.2, 0])
    for side, s in SIDES:
        foot(want, side, [s * 3.6, 2.2, 0], [s * 0.3, 0, 1], [s * 0.35, -0.75, 0.6], [0, 0.6, 0.8])
    arms(body, want, [0.75, 1, 0], [0.25, 1, 0.05])
    return want, (lambda: None), dict(turn=8, height=2)


def jump(body, box=False):
    """In the air above a squat, or landing on a box."""
    if box:
        want = dict(pelvis=turn(X, 34), chest=turn(X, 28), head=turn(X, 8), hip=[0, 9.4, 1.2])
        for side, s in SIDES:
            foot(want, side, [s * 1.2, 5.2, 3.2], [s * 0.2, 0.3, 1])
        arms(body, want, [0.2, -0.45, 1], [-0.1, 0.35, 1], [0, 1, 0])
        crate = partial(gear.box, (0, 2.22, 3.7), (5.4, 4.45, 4.4), "frame", bevel=0.15)
        return want, crate, dict(turn=62, height=6)
    want = dict(pelvis=turn(X, 4), chest=turn(X, 4), head=turn(X, -4), hip=[0, 11.4, 0])
    for side, s in SIDES:
        foot(want, side, [s * 1.1, 3.0, -0.6], [s * 0.1, 0, 1], [0, -0.85, 0.5], [0, 0.5, 0.85])
    arms(body, want, [0.25, -1, -0.6], [0.05, -1, -0.45])
    return want, (lambda: None), dict(turn=52, height=2)


def skate(body):
    want = dict(pelvis=turn(X, 36), hip=[0, 7.2, -1.2], head=turn(X, 10))
    want["chest"] = turn(Y, -20) @ turn(X, 38)
    foot(want, "L", [1.2, 0.74, 0], [0.1, 0.2, 1])
    foot(want, "R", [2.6, 2.6, -5.0], [-0.2, -0.3, 1], [0.2, -0.8, 0.2], [0, 0.2, 0.8])
    arm(body, want, "R", [0.25, -0.8, 0.9], [0.55, -0.55, 0.6], Y)
    arm(body, want, "L", [0.6, -0.4, -1], [0.3, 0.1, -1], Y)
    want.pop("fistL"), want.pop("fistR")
    return want, (lambda: None), dict(turn=20, height=6)


def shuffle(body):
    want = dict(pelvis=turn(X, 26), chest=turn(X, 20), head=turn(X, 6), hip=[0, 7.2, -1.4])
    foot(want, "L", [3.6, 0.74, 0], [0.4, 0.2, 1], [0.2, 0, 1])
    foot(want, "R", [-2.2, 1.2, 0], [-0.3, 0.2, 1], [-0.1, -0.5, 0.86], [0, 0.86, 0.5])
    arms(body, want, [0.4, -1, 0.35], [-0.1, 0.4, 1], [0, 1, 0])
    return want, (lambda: None), dict(turn=10, height=5)


def boxing(body):
    want = standing(wide=1.1, hip=8.9)
    want["chest"], want["head"] = turn(Y, 26) @ turn(X, 6), turn(X, 2)
    foot(want, "L", [1.2, 0.74, 1.8], [0.1, 0.1, 1])
    foot(want, "R", [-1.4, 1.2, -1.8], [-0.2, 0, 1], [-0.3, -0.45, 0.9], [0, 0.9, 0.45])
    arm(body, want, "R", [0.1, -0.02, 1], [0.12, 0.05, 1], [1, 0.2, 0])
    arm(body, want, "L", [0.3, -1, 0.35], [-0.25, 1, 0.45], [-0.6, 0, 1])
    return want, (lambda: None), dict(turn=56, height=4)


def rope(body):
    want = standing(hip=9.9, wide=0.5)
    for side, s in SIDES:
        foot(want, side, [s * 0.5, 1.9, -0.2], [0, 0, 1], [0, -0.75, 0.66], [0, 0.66, 0.75])
    arms(body, want, [0.25, -1, -0.15], [0.6, -0.3, 0.75], [0.8, 0, -0.5])

    def things():
        spots = []
        for i in range(33):
            a = np.pi * (i / 32)
            x, y, z = want["fistL"]
            spots.append([np.cos(a) * x, y - np.sin(a) * (y - 0.2), z])
        gear.tube([want["fistL"], *spots[1:-1], want["fistR"]], 0.1, "rubber")

    return want, things, dict(turn=14, height=3)


def burpee(body):
    """The jump at the top."""
    want = dict(pelvis=turn(X, 2), chest=turn(X, -2), head=turn(X, -8), hip=[0, 10.9, 0])
    for side, s in SIDES:
        foot(want, side, [s * 0.8, 2.5, -0.7], [0, 0, 1], [0, -0.85, 0.5], [0, 0.5, 0.85])
    arms(body, want, [0.3, 1, 0.05], [0.05, 1, 0.05])
    return want, (lambda: None), dict(turn=28, height=2)


def bike(body, arms_move=False):
    want = dict(pelvis=turn(X, 22), chest=turn(X, 30), head=turn(X, 8), hip=[0, 8.6, -1.6])
    foot(want, "L", [0.9, 1.8, 0.9], [0, 0.4, 1])
    foot(want, "R", [-0.9, 4.6, 1.3], [0, 0.4, 1])
    grips(body, want, [0, 11.0, 4.9], 1.5, [0.5, -1, 0])

    def things():
        gear.box((0, 7.5, -1.8), (1.9, 0.55, 2.3), bevel=0.2)
        gear.tube([(0, 7.3, -1.7), (0, 2.9, 0.9), (0, 10.4, 4.4)], 0.24)
        gear.cylinder((-1.7, 11.0, 4.9), (1.7, 11.0, 4.9), 0.18)
        gear.tube([(0, 10.2, 4.3), (0, 11.0, 4.9)], 0.2)
        gear.cylinder((-0.3, 3.0, 4.6), (0.3, 3.0, 4.6), 2.3, "rubber", 0.1, 96)
        gear.cylinder((-0.34, 3.0, 4.6), (0.34, 3.0, 4.6), 1.5, "plate")
        gear.box((0, 0.2, 1.4), (0.7, 0.4, 9.4), "frame", bevel=0.1)
        for z in (-3.0, 5.8):
            gear.box((0, 0.2, z), (3.4, 0.4, 0.7), "frame", bevel=0.1)

    return want, things, dict(turn=72, height=5)


def elliptical(body):
    want = dict(pelvis=turn(X, 8), chest=turn(X, 8), head=turn(X, 2), hip=[0, 10.4, -0.6])
    foot(want, "L", [0.8, 2.4, 1.9], [0, 0.2, 1])
    foot(want, "R", [-0.8, 2.9, -3.2], [0, 0, 1], [0, -0.3, 1], [0, 1, 0.3])
    grip(body, want, "L", [2.0, 12.4, 1.7], [0, 1, 0.1], [0.4, -0.6, -1])
    grip(body, want, "R", [-2.0, 13.0, 4.3], [0, 1, 0.1], [-0.6, -1, 0])

    def things():
        for side, s in SIDES:
            at, ankle = want["fist" + side], np.array(want["foot" + side])
            gear.tube([at + [0, 0.9, 0], (s * 2.0, 6.0, 4.9), (s * 1.6, 1.8, 4.6)], 0.2)
            gear.box(ankle + [0, -1.0, 0.7], (1.5, 0.4, 3.0), "rubber", bevel=0.1)
            gear.tube([ankle + [s * 0.6, -1.1, -0.4], (s * 1.4, 2.0, 5.0)], 0.2)
        gear.cylinder((-0.4, 2.6, 5.8), (0.4, 2.6, 5.8), 2.1, "rubber", 0.1, 96)
        gear.box((0, 0.2, 1.0), (0.8, 0.4, 12.0), "frame", bevel=0.1)
        gear.box((0, 7.2, 5.8), (0.6, 9.4, 0.6), "frame", bevel=0.1)

    return want, things, dict(turn=64, height=5)


def rower(body):
    want = dict(pelvis=turn(X, -10), chest=turn(X, -18), head=turn(X, -8), hip=[0, 3.0, -2.6])
    for side, s in SIDES:
        foot(want, side, [s * 0.9, 2.6, 5.4], [0, 1, 0.1], [0, 0.9, 0.5], [0, 0.5, -0.9])
        grip(body, want, side, [s * 1.0, 6.0, -0.9], [-s, 0, 0], [s * 0.7, -0.2, -1])

    def things():
        gear.cylinder((-1.7, 6.0, -0.9), (1.7, 6.0, -0.9), 0.17)
        gear.cable((0, 6.0, -0.9), (0, 4.6, 8.4))
        gear.box((0, 1.75, -2.6), (2.2, 0.5, 2.2), bevel=0.15)
        gear.box((0, 1.15, 0.6), (0.7, 0.6, 14.4), "frame", bevel=0.1)
        gear.box((0, 0.5, -6.0), (2.6, 1.0, 0.6), "frame", bevel=0.1)
        gear.box((0, 2.4, 6.6), (3.0, 2.6, 0.35), "frame", turned=turn(X, 24), bevel=0.1)
        gear.cylinder((-0.6, 3.2, 9.0), (0.6, 3.2, 9.0), 2.2, "rubber", 0.1, 96)

    return want, things, dict(turn=66, height=6)


def ski(body):
    want = standing(lean=34, hip=8.4)
    want["hip"] = [0, 8.2, -1.8]
    grips(body, want, [0, 8.6, 3.2], 1.6, [0.6, 0.2, -1])
    top = 18.0

    def things():
        for side, s in SIDES:
            gear.cable(want["fist" + side], (s * 0.9, top - 0.6, 5.0))
        gear.box((0, top / 2, 5.8), (1.6, top, 0.8), "frame", bevel=0.12)
        gear.box((0, 0.2, 4.4), (3.8, 0.4, 4.4), "frame", bevel=0.1)
        gear.cylinder((-0.5, top - 1.4, 5.4), (0.5, top - 1.4, 5.4), 1.5, "rubber", 0.1)

    return want, things, dict(turn=66, height=5)


def sled(body):
    want = dict(pelvis=turn(X, 58), chest=turn(X, 56), head=turn(X, 34), hip=[0, 6.6, -1.6])
    foot(want, "L", [0.8, 0.95, 0.9], [0, 0.2, 1], [0, -0.2, 1], [0, 1, 0.2])
    foot(want, "R", [-0.8, 1.6, -5.4], [0, 0, 1], [0, -0.7, 0.7], [0, 0.7, 0.7])
    for side, s in SIDES:
        grip(body, want, side, [s * 1.7, 7.6, 7.0], Y, [s * 0.5, -1, 0])

    def things():
        for s in (1, -1):
            gear.cylinder((s * 1.7, 0.6, 7.0), (s * 1.7, 9.4, 7.0), 0.22, "frame")
            gear.box((s * 1.7, 0.3, 9.0), (0.6, 0.6, 6.4), "frame", bevel=0.15)
        gear.box((0, 0.7, 9.0), (3.4, 0.4, 0.8), "frame", bevel=0.1)
        gear.cylinder((0, 0.6, 9.6), (0, 4.2, 9.6), 0.25, "frame")
        gear.cylinder((0, 0.9, 9.6), (0, 2.2, 9.6), 1.7, "rubber", 0.1)

    return want, things, dict(turn=74, height=6)


def ropes(body):
    want = dict(pelvis=turn(X, 34), chest=turn(X, 28), head=turn(X, 8), hip=[0, 7.4, -2.0])
    feet(want, 1.6, 0, 14)
    grip(body, want, "L", [1.5, 11.6, 3.7], [0, 0.5, 1], [0.6, -1, 0])
    grip(body, want, "R", [-1.5, 7.6, 3.4], [0, 0.5, 1], [-0.6, -0.4, -1])

    def things():
        for side, s, sign in (("L", 1, 1), ("R", -1, -1)):
            at = np.array(want["fist" + side])
            spots = [at]
            for i in range(1, 25):
                t = i / 24
                wave = sign * np.sin(t * np.pi * 3) * 1.5 * (1 - t)
                height = at[1] * (1 - t) ** 1.4 + 0.35 + wave
                spots.append([at[0] * (1 - t * 0.7), max(0.3, height), at[2] + t * 11.0])
            gear.tube(spots, 0.24, "rubber")

    return want, things, dict(turn=62, height=6)


POSES = {
    # abs
    "crunch": crunch,
    "bicycle-crunch": bicycle,
    "reverse-crunch": partial(on_the_back, legs="tucked"),
    "lying-leg-raise": partial(on_the_back, legs="up"),
    "flutter-kicks": partial(on_the_back, legs="flutter"),
    "dead-bug": partial(on_the_back, legs="bug", arms_at="bug"),
    "hollow-body-hold": partial(on_the_back, legs="low", arms_at="over", head_up=True),
    "v-up": v_up,
    "russian-twist": russian_twist,
    "dragon-flag": dragon_flag,
    "l-sit-hold": l_sit,
    "hanging-leg-raise": leg_raise,
    "hanging-knee-raise": partial(leg_raise, legs="bent"),
    "toes-to-bar": partial(leg_raise, legs="bar"),
    "ab-crunch-machine": crunch_machine,
    "ab-wheel-rollout": ab_wheel_rollout,
    "cable-crunch": cable_crunch,
    "cable-woodchop": twist_against,
    "pallof-press": partial(twist_against, load="band"),
    "dumbbell-side-bend": side_bend,
    "plank": plank,
    "side-plank": side_plank,
    "copenhagen-plank": partial(side_plank, bench=3.2),
    "plank-shoulder-tap": shoulder_tap,
    "mountain-climber": climber,
    "renegade-row": renegade_row,
    "bird-dog": partial(on_all_fours, arm_out=True, leg="back"),
    "bear-crawl": bear,
    "turkish-get-up": get_up,
    # back of the body, on the floor
    "superman": superman,
    "cobra-push-up": partial(superman, arms_at="press"),
    "prone-y-raise": partial(superman, arms_at="y"),
    "prone-t-raise": partial(superman, arms_at="t"),
    "reverse-snow-angel": partial(superman, arms_at="back"),
    "iron-man-fly": partial(superman, arms_at="t"),
    "butterfly": partial(superman, arms_at="w"),
    "lying-towel-pull": partial(superman, arms_at="w"),
    "donkey-kick": partial(on_all_fours, leg="up"),
    "fire-hydrant": partial(on_all_fours, leg="side"),
    "clamshell": clam,
    "banded-lateral-walk": band_walk,
    # upside down
    "freestanding-handstand": handstand,
    "freestanding-handstand-push-up": partial(handstand, low=True),
    "wall-handstand-hold": partial(handstand, wall=True),
    "wall-handstand-push-up": partial(handstand, wall=True, low=True),
    "wall-walk": wall_walk,
    # mobility
    "90-90-hip-switch": hip_switch,
    "arm-circles": arm_circles,
    "band-shoulder-pass-through": pass_through,
    "butterfly-stretch": butterfly_stretch,
    "cat-cow": partial(on_all_fours, back=26),
    "child-s-pose": childs_pose,
    "cross-body-shoulder-stretch": partial(standing_stretch, which="shoulder"),
    "doorway-chest-stretch": partial(standing_stretch, which="doorway"),
    "downward-dog": downward_dog,
    "figure-four-glute-stretch": figure_four,
    "inchworm": inchworm,
    "knee-to-wall-ankle-mobilization": ankle_to_wall,
    "kneeling-hip-flexor-stretch": hip_flexor_stretch,
    "leg-swings": leg_swing,
    "neck-side-stretch": partial(standing_stretch, which="neck"),
    "overhead-triceps-stretch": partial(standing_stretch, which="triceps"),
    "pigeon-pose": pigeon,
    "seated-spinal-twist": seated_twist,
    "standing-calf-stretch": partial(standing_stretch, which="calf"),
    "standing-hamstring-stretch": partial(standing_stretch, which="hamstring"),
    "standing-quad-stretch": partial(standing_stretch, which="quad"),
    "thread-the-needle": thread_needle,
    "wall-slide": wall_slide,
    "world-s-greatest-stretch": greatest_stretch,
    "wrist-stretch": partial(standing_stretch, which="wrist"),
    # cardio and jumps
    "outdoor-run": running,
    "hill-sprint": partial(running, slope=12, hill=True),
    "shuttle-run": running,
    "treadmill-run": partial(running, slope=0),
    "treadmill-walk": partial(running, stage="walk", slope=0),
    "incline-treadmill-walk": partial(running, stage="walk", slope=9),
    "brisk-walk": partial(running, stage="walk"),
    "high-knees": partial(running, stage="knees"),
    "butt-kicks": partial(running, stage="kicks"),
    "stair-run": partial(running, stairs=True),
    "stair-climber": partial(running, stage="walk", stairs=True),
    "jumping-jacks": jumping_jack,
    "jump-squat": jump,
    "box-jump": partial(jump, box=True),
    "burpee": burpee,
    "skater-jump": skate,
    "lateral-shuffle": shuffle,
    "shadow-boxing": boxing,
    "jump-rope": rope,
    "stationary-bike": bike,
    "assault-bike": bike,
    "elliptical": elliptical,
    "rowing-machine": rower,
    "skierg": ski,
    "sled-push": sled,
    "battle-rope-waves": ropes,
}
# Cardio and Mobility aren't about one muscle: (pose, main muscles, helping muscles)
GROUPS = {
    "g-cardio": (run, ["quads", "hamstrings", "glutes", "calves"], ["abs", "hip_flexors"]),
    "g-mobility": (lunge_stretch, ["hip_flexors", "quads"], ["glutes", "abs", "obliques"]),
}
