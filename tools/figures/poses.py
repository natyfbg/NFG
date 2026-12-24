"""An exercise's position, its equipment and the angle to draw it from.

A pose function takes the body and returns (pose for Body.pose, equipment to add, camera).
Camera: `turn` in degrees around the figure (0 from the front, 90 from its left), `height`
in degrees, `above`: leave out what's below that (standing arm exercises come closer).
Pick the angle that shows the working muscle.
"""

from functools import partial

import gear
import numpy as np
from rig import X, Y, Z, hand, turn, unit

ANKLE = 0.74  # an ankle's height when the foot is flat
FIST = 78
SIDES = (("L", 1), ("R", -1))


def hold(want, side, bar, fingers, palm, elbow):
    """A fist around a bar at `bar`."""
    turned = hand(side, fingers, palm)
    want["hand" + side] = np.asarray(bar, float) - turned[:, 0] * 0.92 - turned[:, 1] * 0.30
    want["palm" + side] = turned
    want["elbow" + side] = elbow


def feet(want, wide, forward, out, height=ANKLE, knee=None):
    for side, s in SIDES:
        way = [s * np.sin(np.radians(out)), 0, np.cos(np.radians(out))]
        want["foot" + side] = [s * wide, height, forward]
        want["toe" + side] = way
        want["knee" + side] = knee or way


def standing(**more):
    want = {"hip": [0, 9.28, 0], "grip": FIST, **more}
    feet(want, 1.15, -0.1, 14)
    return want


def bench_press(body):
    want = dict(pelvis=turn(X, -84), chest=turn(X, -96), head=turn(X, -88), hip=[0, 5.25, 0])
    want["grip"] = FIST
    feet(want, 2.0, 3.5, 12, knee=[0, 1, 0.6])
    for side, s in SIDES:
        grip = [s * 3.15, 9.9, -4.3]
        hold(want, side, grip, [s * 0.05, 0.96, -0.2], [0, 0.2, 1], [s, -0.9, 0.35])

    def things():
        gear.barbell([0, 9.9, -4.3], plate=1.75, half=6.2)
        gear.bench(1.0, -8.4)

    return want, things, dict(turn=62, height=20)


def back_squat(body):
    want = dict(pelvis=turn(X, 42), chest=turn(X, 30), head=turn(X, 8), hip=[0, 4.75, -2.35])
    want["grip"] = FIST
    feet(want, 1.75, 0, 22)
    body.pose(want)
    bar = body.where("spine01", [0, 6.02, -0.98])
    for side, s in SIDES:
        hold(
            want,
            side,
            bar + [s * 2.75, 0, 0],
            [0, 0.9, -0.35],
            [0, 0.35, 0.9],
            [s * 0.3, -1, -0.35],
        )
    return want, partial(gear.barbell, bar), dict(turn=58, height=2)


def deadlift(body):
    want = dict(pelvis=turn(X, 62), chest=turn(X, 56), head=turn(X, 28), hip=[0, 6.35, -2.3])
    want["grip"] = FIST
    feet(want, 1.15, 0, 8)
    for side, s in SIDES:
        hold(want, side, [s * 1.95, 3.4, 0.95], [0, -1, 0.05], [0, -0.05, -1], [s * 0.4, 0, -1])
    return want, partial(gear.barbell, [0, 3.4, 0.95]), dict(turn=108, height=3)


def dumbbell_curl(body):
    want = standing(chest=turn(X, -3))
    low, high = [2.45, 9.6, 2.75], [-2.45, 12.0, 2.35]
    hold(want, "L", low, [0, 0.12, 1], [0, 1, -0.12], [0.25, -0.4, -1])
    hold(want, "R", high, [0, 0.93, 0.25], [0, 0.2, -1], [-0.25, -0.4, -1])
    return want, lambda: [gear.dumbbell(p) for p in (low, high)], dict(turn=16, above=4.8)


def alternating_front_raise(body):
    want = standing(chest=turn(X, -2))
    up, down = [1.9, 14.1, 6.15], [-2.35, 8.05, 0.95]
    hold(want, "L", up, [0, 0.05, 1], [0, -1, 0.05], [0.5, -1, -0.3])
    hold(want, "R", down, [0, -1, 0.15], [0.15, 0, -1], [-0.5, -1, -0.3])
    return want, lambda: [gear.dumbbell(p) for p in (up, down)], dict(turn=42, height=8, above=4.8)


def alternating_seated_press(body):
    want = dict(pelvis=turn(X, -10), chest=turn(X, -13), head=turn(X, -2), hip=[0, 5.35, 0])
    want["grip"] = FIST
    feet(want, 1.9, 4.0, 18, knee=[0, 1, 1])
    up, low = [1.9, 16.9, -1.3], [-3.35, 12.5, -1.0]
    hold(want, "L", up, [0, 1, -0.12], [0, 0.1, 1], [1, -1, 0.45])
    hold(want, "R", low, [0, 1, -0.12], [0, 0.1, 1], [-1, -1, 0.45])

    def things():
        for p in (up, low):
            gear.dumbbell(p, radius=0.7)
        gear.box((0, 4.05, 0.55), (2.7, 0.7, 3.2), bevel=0.22)
        gear.box((0, 8.2, -2.45), (2.7, 7.6, 0.7), turned=turn(X, -13), bevel=0.22)
        gear.box((0, 2.0, -0.1), (0.45, 3.6, 0.55), "frame", bevel=0.08)
        gear.box((0, 0.15, -2.6), (3.4, 0.3, 0.55), "frame", bevel=0.1)
        gear.box((0, 0.15, 1.6), (2.4, 0.3, 0.55), "frame", bevel=0.1)
        gear.box((0, 0.35, -0.5), (0.4, 0.4, 4.6), "frame", bevel=0.08)

    return want, things, dict(turn=-10, height=2)


def archer_pull_up(body):
    want = dict(
        pelvis=turn(Z, 9) @ turn(X, 6),
        chest=turn(Z, 11) @ turn(X, -8),
        head=turn(Z, 4) @ turn(X, -8),
        hip=[1.0, 9.55, -0.35],
        grip=80,
    )
    hold(want, "L", [2.35, 18.1, 0.35], [0, 1, 0.1], [0, -0.1, 1], [0.6, -1, -0.25])
    hold(want, "R", [-7.3, 18.1, 0.35], [-0.8, 1, 0.1], [0, -0.1, 1], [-0.6, -1, -0.25])
    for side, s in SIDES:
        want["foot" + side] = [0.55 + s * 0.5, 1.6, -1.5]
        want["toe" + side], want["sole" + side] = unit([0, -0.75, 0.35]), [0, 0.35, 0.75]
    bar = partial(gear.cylinder, [-8.6, 18.1, 0.35], [5, 18.1, 0.35], 0.17)
    return want, bar, dict(turn=168)


def ab_wheel_rollout(body):
    want = dict(pelvis=turn(X, 72), chest=turn(X, 86), head=turn(X, 74), hip=[0, 3.5, 0.2], grip=80)
    wheel = np.array([0, 0.95, 9.5])
    for side, s in SIDES:
        grip = wheel + [s * 1.15, 0, 0]
        hold(want, side, grip, [s * -0.05, -0.25, 1], [0, -1, -0.25], [s * 0.8, 0.6, -0.2])
        want["foot" + side], want["knee" + side] = [s * 0.85, 0.55, -7.2], [0, -1, 0.35]
        want["toe" + side], want["sole" + side] = unit([0, -0.12, -1]), [0, -1, 0.12]

    def things():
        gear.cylinder(wheel - 1.75 * X, wheel + 1.75 * X, 0.17)
        gear.cylinder(wheel - 0.33 * X, wheel + 0.33 * X, 0.95, "rubber", 0.12)
        gear.cylinder(wheel - 0.36 * X, wheel + 0.36 * X, 0.5, "gold")
        gear.mat((0, -4.6), (4, 6.6))

    return want, things, dict(turn=48, height=-9)


def crunch(body):
    want = dict(
        pelvis=turn(X, -72), chest=turn(X, -32), head=turn(X, -14), hip=[0, 1.15, 0], grip=20
    )
    feet(want, 1.0, 4.2, 6, knee=[0, 1, 0.2])
    body.pose(want)
    head = body.where("head", [0, 8.2, -0.35])
    for side, s in SIDES:
        want["hand" + side] = head + [s * 1.05, 0.1, 0.35]
        want["palm" + side] = hand(side, [-s * 0.5, 0.7, -0.5], [-s, -0.1, -0.1])
        want["elbow" + side] = [s, 0.15, 0.35]
    return want, partial(gear.mat, (0, -1), (6, 15.5)), dict(turn=58, height=10)


def hip_switch(body):
    want = dict(pelvis=turn(X, -14), chest=turn(X, -20), head=turn(X, -4), hip=[0, 1.15, 0], grip=6)
    want.update(footL=[3.0, 0.62, 3.0], kneeL=[1, 0.05, 0.25], toeL=unit([-0.1, -0.12, 1]))
    want.update(footR=[0.95, 0.62, 1.55], kneeR=[-1, 0.1, 0.6], toeR=unit([0.9, -0.12, 0.35]))
    want.update(soleL=[-1, 0.3, 0], soleR=[0, 0.4, -1])
    for side, s in SIDES:
        want["hand" + side] = [s * 2.5, 0.42, -3.1]
        want["palm" + side] = hand(side, [s * 0.5, -0.1, -1], [0, -1, 0])
        want["elbow" + side] = [s * 0.7, 0.3, -0.8]
    return want, partial(gear.mat, (0, 0.5), (9.5, 10.5)), dict(turn=128, height=16)


def crunch_machine(body):
    want = dict(pelvis=turn(X, -6), chest=turn(X, 34), head=turn(X, 30), hip=[0, 6.0, 0], grip=FIST)
    feet(want, 1.15, 3.6, 6, height=1.5, knee=[0, 1, 0.8])
    body.pose(want)
    grips = body.where("spine01", [0, 6.9, 1.5]) + [0, 0.55, 0.05]
    for side, s in SIDES:
        grip = grips + [s * 1.75, 0, 0]
        hold(want, side, grip, [-s * 0.1, 0.9, -0.2], [0, 0.1, 1], [s * 0.8, -0.8, 0.5])

    def things():
        gear.box((0, 4.65, 0.35), (2.9, 0.75, 3.2), bevel=0.24)
        gear.box((0, 8.3, -1.75), (2.5, 5.6, 0.7), turned=turn(X, -6), bevel=0.24)
        gear.box((0, 2.3, -1.9), (0.7, 4.6, 0.8), "frame", bevel=0.1)
        gear.box((0, 0.18, 0.6), (0.7, 0.36, 8.6), "frame", bevel=0.1)
        for z in (-3.4, 4.6):
            gear.box((0, 0.18, z), (4.4, 0.36, 0.7), "frame", bevel=0.1)
        gear.tube([(0, 2.2, -1.7), (0, 2.2, 3.0), (0, 1.3, 4.4)], 0.22)
        gear.cylinder((-1.9, 2.35, 4.2), (1.9, 2.35, 4.2), 0.42, "pad", 0.1)
        gear.box((0, 8.2, -2.6), (0.7, 9.6, 0.6), "frame", bevel=0.1)
        y, z = grips[1:]
        for s in (1, -1):
            arm = [(0.35, 12.5, -2.6), (2.35, 12.7, -1.4), (2.35, y + 1, z - 0.35), (2.35, y, z)]
            gear.tube([(s * a, b, c) for a, b, c in arm], 0.17)
            gear.cylinder((s * 2.4, y, z), (s * 1.05, y, z), 0.2, "rubber")
            gear.cylinder((s * 0.75, 0.3, -4.0), (s * 0.75, 8.6, -4.0), 0.1)
            gear.box((s * 1.5, 4.6, -4.0), (0.3, 9.0, 1.5), "frame", bevel=0.08)
        gear.cylinder((-1.2, 12.5, -2.6), (1.2, 12.5, -2.6), 0.33, "gold")
        for i in range(7):
            gear.box((0, 1.3 + i * 0.62, -4.0), (2.3, 0.54, 1.3), "iron", bevel=0.05)
        gear.box((0, 9.0, -4.0), (3.3, 0.35, 1.5), "frame", bevel=0.08)

    return want, things, dict(turn=60, height=3)


def run(body):
    want = dict(
        pelvis=turn(X, 12) @ turn(Y, -8),
        chest=turn(X, 13) @ turn(Y, 10),
        head=turn(X, 3),
        hip=[0, 9.75, 0],
        grip=62,
    )
    want.update(footL=[0.75, 6.1, 0.55], kneeL=[0.05, 0.3, 1], toeL=unit([0, -0.35, 1]))
    want.update(footR=[-0.55, 1.75, -4.3], kneeR=[0, -0.2, 1], toeR=unit([0, -0.85, 0.55]))
    want.update(soleR=[0, 0.5, 0.85], elbowL=[0.35, -0.2, -1], elbowR=[-0.6, -1, -0.2])
    want.update(handL=[2.3, 10.2, -2.0], palmL=hand("L", [-0.1, -0.55, 0.85], [-1, 0, -0.1]))
    want.update(handR=[-1.35, 13.6, 3.1], palmR=hand("R", [0.25, 0.75, 0.6], [1, -0.1, -0.3]))
    return want, lambda: None, dict(turn=62, height=2)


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


# the exercise's content file -> its pose
POSES = {
    "90-90-hip-switch": hip_switch,
    "ab-crunch-machine": crunch_machine,
    "ab-wheel-rollout": ab_wheel_rollout,
    "alternating-dumbbell-front-raise": alternating_front_raise,
    "alternating-seated-dumbbell-shoulder-press": alternating_seated_press,
    "archer-pull-up": archer_pull_up,
    "barbell-back-squat": back_squat,
    "barbell-bench-press": bench_press,
    "crunch": crunch,
    "deadlift": deadlift,
    "dumbbell-curl": dumbbell_curl,
}
# Cardio and Mobility aren't about one muscle: (pose, main muscles, helping muscles)
GROUPS = {
    "g-cardio": (run, ["quads", "hamstrings", "glutes", "calves"], ["abs", "hip_flexors"]),
    "g-mobility": (lunge_stretch, ["hip_flexors", "quads"], ["glutes", "abs", "obliques"]),
}
