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
    walk,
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
    want = dict(pelvis=turn(X, body.go(62, 72)), chest=turn(X, body.go(74, 86)))
    want["head"], want["hip"] = turn(X, body.go(56, 74)), body.go([0, 4.7, -2.7], [0, 3.5, 0.2])
    wheel = body.go([0, 0.95, 3.2], [0, 0.95, 9.5])
    for side, s in SIDES:
        grip(body, want, side, wheel + X * s * 1.0, X * -s, [s * 0.8, 0.6, -0.2])
        foot(want, side, [s * 0.85, 0.55, -7.2], [0, -1, 0.35], [0, -0.12, -1], [0, -1, 0.12])

    def things():
        gear.cylinder(wheel - 1.7 * X, wheel + 1.7 * X, 0.17)
        gear.cylinder(wheel - 0.33 * X, wheel + 0.33 * X, 0.95, "rubber", 0.12)
        gear.mat((0, -4.6), (4, 6.6))

    return want, things, dict(turn=42, height=-5)


def crunch(body):
    want = dict(pelvis=turn(X, body.go(-88, -76)), chest=turn(X, body.go(-82, -34)))
    want["head"], want["hip"] = turn(X, body.go(-70, -16)), [0, 1.15, 0]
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
    want = dict(pelvis=turn(X, body.go(0, -22)), chest=turn(X, body.go(0, -4)), head=turn(X, 4))
    want["hip"] = body.go([0, 7.0, 0.1], [0, 7.4, 0.5])
    if legs == "bar":
        want.update(pelvis=turn(X, body.go(0, -72)), chest=turn(X, body.go(0, -24)))
        want["hip"] = body.go([0, 7.0, 0.1], [0, 8.6, 1.9])
    grips(body, want, [0, 17.8, 0.2], 2.1, [1, 0, 0.2])
    for side, s in SIDES:
        x = s * 0.5
        place, knee, toe, half = {
            "bent": ([x, 4.6, 3.6], [0, 1, 0.8], [0, -0.35, 1], [x, 1.0, 1.0]),
            "bar": ([x, 16.0, 4.6], [0, 0.3, 1], [0, 0.7, -0.6], [x, 7.4, 9.6]),
            "straight": ([x, 8.0, 9.0], [0, 1, 0], [0, 0.7, 0.7], [x, 1.6, 6.4]),
        }[legs]
        place = body.go([x, -1.1, -0.5], place, via=half)
        toe = body.aim([0, -0.7, 0.7], toe)
        foot(want, side, place, body.go([0, 0.2, 1], knee), toe, [0, toe[2], -toe[1]])
    bar = partial(gear.cylinder, [-4.6, 17.8, 0.2], [4.6, 17.8, 0.2], 0.17)
    return want, bar, dict(turn=60 if legs == "bar" else 52, height=2)


def crunch_machine(body):
    want = seated(body.go(-6, 22))
    want["pelvis"], want["head"] = turn(X, -2), turn(X, body.go(0, 28))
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
    # The left leg out to the side, the right one in front; then the other way round.
    out = [3.0, 0.62, 3.0], [1, 0.05, 0.25], [-0.1, -0.12, 1], [-1, 0.3, 0]
    front = [-0.95, 0.62, 1.55], [1, 0.1, 0.6], [-0.9, -0.12, 0.35], [0, 0.4, -1]
    half = [1.5, 0.74, 4.0], [0.2, 1, 0.3], [0, 0, 1], [0, 1, 0]
    for side, s, ways in (("L", 1, (front, out)), ("R", -1, (out, front))):
        spots = (body.go(a, b, via=c) for a, b, c in zip(*ways, half))
        foot(want, side, *(np.multiply(spot, (s, 1, 1)) for spot in spots))
    for side, s in SIDES:
        want["hand" + side] = [s * 2.5, 0.42, -3.1]
        want["palm" + side] = hand(side, [s * 0.5, -0.1, -1], [0, -1, 0])
        want["elbow" + side] = [s * 0.7, 0.3, -0.8]
    return want, partial(gear.mat, (0, 0.5), (9.5, 10.5)), dict(turn=160, height=34)


def strides(body, want, wide, spots, up=0):
    """Both feet through the same places, half a round apart."""
    for side, s in SIDES:
        late = 0 if side == "L" else 0.5
        y, z = body.round(*(a for a, _ in spots), late=late)
        toe = body.round(*(b for _, b in spots), late=late)
        foot(want, side, [s * wide, y + up, z], [0, 0.25, 1], [0, *toe], [0, toe[1], -toe[0]])


def pump(body, want, back, front):
    """Arms swinging against the legs: the left one is back in the picture."""
    for side, s in SIDES:
        late = 0 if side == "L" else 0.5
        upper, fore = (body.round(a, b, late=late) for a, b in zip(back, front))
        arm(body, want, side, upper * [s, 1, 1], fore * [s, 1, 1], Y)


def run(body):
    want = dict(
        pelvis=turn(X, 12) @ turn(Y, -8),
        chest=turn(X, 13) @ turn(Y, 10),
        head=turn(X, 3),
        hip=[0, 9.75, 0],
    )
    way = np.cos(2 * np.pi * body.t)
    want.update(pelvis=turn(X, 12) @ turn(Y, -8 * way), chest=turn(X, 13) @ turn(Y, 10 * way))
    want["hip"] = [0, 9.75 - 0.45 * (1 - np.cos(4 * np.pi * body.t)) / 2, 0]
    strides(
        body,
        want,
        0.65,
        [  # place (up, forward), toe direction
            ([6.1, 0.55], [-0.35, 1]),
            ([3.6, 3.9], [0.0, 1]),
            ([1.1, 2.2], [0.05, 1]),
            ([0.9, -0.9], [-0.1, 1]),
            ([1.75, -4.3], [-0.85, 0.55]),
            ([4.4, -4.9], [-1, -0.3]),
            ([6.4, -3.3], [-1, 0.0]),
            ([6.6, -1.2], [-0.8, 0.6]),
        ],
    )
    pump(body, want, ([0.25, -0.75, -0.8], [0.1, -0.35, 1]), ([0.3, -1, 0.25], [-0.1, 0.75, 0.75]))
    return want, lambda: None, dict(turn=66, height=2)


def lying_legs(body, legs="up", head_up=False):
    """On the back, the legs doing the work."""
    want = dict(pelvis=turn(X, -92), chest=turn(X, -88), head=turn(X, -80), hip=[0, 1.05, 0])
    if head_up:
        want.update(pelvis=turn(X, -86), chest=turn(X, -58), head=turn(X, -40))
    # Where the feet are (up, forward), where the knees and the toes point.
    up, down = ([9.2, 3.4], [0.2, 1], [0.5, 0.8]), ([1.9, 8.8], [1, 0.1], [0.6, 0.8])
    bent, low = ([5.6, 4.2], [1, 0], [0.3, 1]), ([1.9, 8.6], [1, 0], [0.6, 0.8])
    near, away = ([4.6, 2.9], [0.9, -0.2], [0.3, 1]), ([2.7, 8.4], [1, 0], [0.5, 0.8])
    higher, lower = ([4.4, 7.9], [1, 0], [0.5, 0.8]), ([1.9, 8.6], [1, 0], [0.5, 0.8])
    tucked = [6.6, 1.6], [0.6, -0.6], [0.4, 0.9]
    ways = {  # from, to; the right leg does the opposite when it has its own
        "up": [(down, up, [7.0, 7.0])],
        "low": [(([2.7, 8.5], [1, 0.1], [0.6, 0.8]),) * 2],
        "flutter": [(lower, higher), (higher, lower)],
        "tucked": [(([4.9, 5.0], [1, 0.1], [0.2, 1]), tucked)],
        "bug": [(low, bent), (bent, low)],
        "bicycle": [(away, near), (near, away)],
    }[legs]
    if legs == "tucked":
        want.update(pelvis=turn(X, body.go(-94, -124)), hip=[0, body.go(1.1, 1.7), 0])
    for (side, s), (start, end, *half) in zip(SIDES, ways * 2):
        (y, z), knee, toe = (body.go(p, q) for p, q in zip(start, end))
        if half:
            y, z = body.go(start[0], end[0], via=half[0])
        toe = np.array([0, *toe])
        foot(want, side, [s * 0.55, y, z], [0, *knee], toe, np.cross(toe, X))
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
        up, down = [0, 1, 0], [0, 0.2, -1]
        arm(body, want, "L", body.aim(up, down), body.aim(up, down))
        arm(body, want, "R", body.aim(down, up), body.aim(down, up))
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
    want["chest"] = turn(Y, body.go(-24, 24)) @ turn(X, -52)
    return want, mat, dict(turn=52, height=22)


def v_up(body):
    want = dict(pelvis=turn(X, body.go(-90, -48)), chest=turn(X, body.go(-88, -26)))
    want["head"], want["hip"] = turn(X, body.go(-80, -12)), [0, 1.1, 0]
    for side, s in SIDES:
        place = body.go([s * 0.5, 1.3, 9.2], [s * 0.5, 7.4, 6.0], via=[s * 0.5, 4.9, 8.0])
        foot(want, side, place, [0, 1, -0.6], [0, 0.9, 0.5], [0, 0.5, -0.9])
    upper = body.go([0.1, 0.12, -1], [0.05, 0.05, 1], via=[0.1, 1, -0.1])
    arms(body, want, upper, upper + [-0.1, 0.07, 0])
    return want, partial(gear.mat, (0, 0), (5.0, 12.0)), dict(turn=66, height=8)


def russian_twist(body):
    want = dict(pelvis=turn(X, -38), hip=[0, 1.1, 0])
    way = body.go(-1, 1)
    want["chest"] = turn(Y, 38 * way) @ turn(X, -26)
    want["head"] = turn(Y, 24 * way) @ turn(X, -8)
    for side, s in SIDES:
        foot(want, side, [s * 0.5, 2.6, 6.2], [0, 1, 0.1], [0, 0.35, 1], [0, 1, -0.35])
    for side, s in SIDES:
        place = [2.9 * way + s * 0.35, body.go(3.4, 3.4, via=4.6), body.go(1.7, 1.7, via=3.6)]
        grip(body, want, side, place, [0, 1, 0], [s, -0.5, 0])
    return want, partial(gear.mat, (0, 0.6), (5.6, 12.0)), dict(turn=52, height=12)


def dragon_flag(body):
    want = dict(pelvis=turn(X, body.go(-101, -128)), chest=turn(X, body.go(-97, -122)))
    want["head"], want["hip"] = turn(X, -92), body.go([0, 6.0, 0.6], [0, 8.0, 0.4])
    for side, s in SIDES:
        place = body.go([s * 0.4, 7.4, 8.7], [s * 0.4, 13.4, 7.0], via=[s * 0.4, 10.6, 8.3])
        foot(want, side, place, [0, 1, -0.8], [0, 0.7, 0.7], [0, 0.7, -0.7])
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
    back = body.go(-18, back) if back else 0
    want = dict(pelvis=turn(X, 88 - back), chest=turn(X, 84 + back), head=turn(X, 60 + back))
    want["hip"], want["grip"] = [0, 4.75, 0], 6
    for side, s in SIDES:
        want["hand" + side] = [s * 1.5, 0.45, 4.6]
        want["palm" + side] = hand(side, [0, 0, 1], [0, -1, 0])
        want["elbow" + side] = [s * 0.3, 0.2, -1]
        foot(want, side, [s * 0.9, 0.5, -4.4], [0, -1, 0.1], [0, -0.15, -1], [0, -1, 0.15])
    if arm_out:
        down = [0, -1, 0.05]
        arm(body, want, "L", body.aim(down, [0.1, 0.15, 1]), body.aim(down, [0, 0.05, 1]))
    lifted = {
        "back": ("R", [-0.8, 4.9, -8.7], [0, -1, 0], [0, -0.7, -0.7], [0, -0.7, 0.7]),
        "up": ("L", [0.9, 9.0, -3.7], [0, -0.6, -1], [0, 0.3, -1], [0, -1, -0.3]),
        "side": ("L", [5.4, 3.6, -3.2], [1, -0.3, 0.3], [0.1, -0.3, -1], [0.3, -1, 0.3]),
    }
    if leg in lifted:
        side, *ends = lifted[leg]
        starts = [want[key + side] for key in ("foot", "knee", "toe", "sole")]
        foot(want, side, *(body.go(a, b) for a, b in zip(starts, ends)))
    return want, partial(gear.mat, (0, 0), (5.6, 13.0)), dict(turn=62, height=10)


def climber(body):
    from poses.chest import push_up

    want, mat, _ = push_up(body, wide=1.9, low=5.1, start=5.1)
    back = want["footL"]
    for side, s in SIDES:  # one knee comes in while the other leg goes back
        ends = ([0.8, back[1], back[2]], [0, -0.85, 0.5]), ([0.8, 1.9, -0.6], [0, -0.7, 0.7])
        if side == "R":
            ends = ends[::-1]
        place, toe = (body.go(a, b) for a, b in zip(*ends))
        place[1] += body.go(0, 0, via=0.5)
        near = np.clip((place[2] - back[2]) / 4, 0, 1)
        foot(want, side, place * [s, 1, 1], [s * 0.1, near - 1, 1], toe, [0, toe[2], -toe[1]])
    return want, mat, dict(turn=62, height=8)


def shoulder_tap(body):
    from poses.chest import push_up

    want, mat, _ = push_up(body, wide=1.6, low=5.1, start=5.1)
    body.place(want)
    tap = body.joint("shoulder", "L") + [-0.9, -0.9, 0.7]
    want["handR"] = body.go(want["handR"], tap)
    want["elbowR"] = body.go(want["elbowR"], [-0.4, -1, 0.2])
    fingers = body.go([0.1, 0, 1], [1, 0.4, 0])
    want["palmR"] = hand("R", fingers, body.go([0, -1, 0], [0, 1, 0], via=[0.4, 0, -0.6]))
    return want, mat, dict(turn=40, height=10)


def renegade_row(body):
    from poses.chest import push_up

    want, mat, _ = push_up(body, wide=1.5, low=6.2, start=6.2)
    arm(body, want, "R", [0.02, -1, 0.05], [0.0, -1, 0.05], [0, 0, 1])
    upper = body.aim([0.02, -1, 0.05], [0.25, 0.25, -1])
    arm(body, want, "L", upper, [-0.05, -1, 0.1], [0, 0, 1])
    return want, together(bells(want), mat), dict(turn=135, height=25)


def bear(body):
    want, mat, _ = on_all_fours(body)
    want["hip"] = [0, 5.4, 0]
    for side, s in SIDES:
        foot(want, side, [s * 0.9, 1.45, -3.2], [0, -0.4, 1], [0, -0.75, 0.66], [0, 0.66, 0.75])
    for side, s in SIDES:  # opposite hand and foot step together
        late = 0 if side == "L" else 0.5
        z, up = body.round([5.6, 0], [4.4, 0], [3.2, 0], [4.4, 0.9], late=late)
        want["hand" + side] = [s * 1.5, 0.45 + max(0, up), z]
        z, up = body.round([-3.4, 0], [-2.4, 0.8], [-1.4, 0], [-2.4, 0], late=late)
        place = [s * 0.9, 1.45 + max(0, up), z]
        foot(want, side, place, [0, -0.2, 1], [0, -0.75, 0.66], [0, 0.66, 0.75])
    return want, mat, dict(turn=58, height=10)


def cable_crunch(body):
    want = dict(pelvis=turn(X, body.go(20, 30)), chest=turn(X, body.go(26, 74)))
    want["head"], want["hip"] = turn(X, body.go(24, 78)), [0, 4.4, -1.4]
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
    if hold:
        spot = body.go([0, 11.4, 2.2], [0, 11.8, 5.2])
    else:
        want["chest"], want["head"] = turn(Y, body.go(-30, 30)) @ turn(X, 6), turn(
            Y, body.go(-18, 18)
        )
        spot = body.go([-3.4, 13.8, 3.6], [3.4, 8.4, 4.0], via=[0, 11.4, 5.6])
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
    way = body.go(-0.4, 1)
    want = standing(chest=turn(Z, -20 * way), head=turn(Z, -14 * way))
    arm(body, want, "L", [0.05, -1, 0], [-0.05, -1, 0.1], [-0.4, 0, 1])
    arm(body, want, "R", [-0.9, 0.55, -0.1], [0.75, 0.65, -0.1])
    want["grip"] = 60
    return want, bells(want, "L"), dict(turn=-10, height=3)


def superman(body, arms_at="ahead", sweep=False):
    """Face down, the chest and the legs off the floor."""
    want = dict(pelvis=turn(X, 92), chest=turn(X, body.go(86, 66)), hip=[0, 1.1, 0])
    want["head"] = turn(X, body.go(80, 50))
    for side, s in SIDES:
        place = [s * 0.8, body.go(0.8, 2.5), -8.4]
        foot(want, side, place, [0, -1, 0], [0, -0.1, -1], [0, -1, 0.1])
    ways = {
        "ahead": ([0.15, 0.2, 1], [0.0, 0.1, 1]),
        "y": ([0.7, 0.35, 1], [0.6, 0.35, 1]),
        "t": ([1, 0.25, 0.15], [1, 0.2, 0.1]),
        "w": ([0.9, 0.2, -0.5], [0.35, 0.2, 1]),
        "back": ([0.45, 0.3, -1], [0.2, 0.2, -1]),
        "press": ([0.55, -0.5, -0.6], [0.0, -0.75, 1]),
    }
    upper, fore = ways[arms_at]
    if sweep:  # the arms go round from ahead, the chest stays up
        want["chest"], want["head"] = turn(X, 68), turn(X, 52)
        half = [1, 0.25, 0.2] if arms_at == "back" else None
        upper = body.go(ways["ahead"][0], upper, via=half)
        fore = body.go(ways["ahead"][1], fore, via=half)
    elif arms_at != "press":
        low = body.go(-0.25, 0)
        upper, fore = np.add(upper, [0, low, 0]), np.add(fore, [0, low, 0])
    arms(body, want, upper, fore)
    if arms_at == "press":
        want["chest"] = turn(X, body.go(82, 52))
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
    want["hip"] = [0, body.go(10.4, 7.6) if low else 10.4, 0]
    for side, s in SIDES:
        want["hand" + side] = [s * 2.2, 0.45, 0.2]
        want["palm" + side] = hand(side, [s * 0.1, 0, -1], [0, -1, 0])
        want["elbow" + side] = [s, 0, 0.5]
        place = [s * 0.4, want["hip"][1] + 8.5, 0.3]
        foot(want, side, place, [0, 0, -1], [0, 1, -0.25], [0, -0.3, -1])
    side_of = partial(gear.box, (0, 10.0, 1.9), (7.0, 20.0, 0.5), "frame", bevel=0.05)
    return want, side_of if wall else (lambda: None), dict(turn=150 if not wall else 118, height=4)


def wall_walk(body):
    lean = body.go(160, 142)
    want = dict(pelvis=turn(X, lean), chest=turn(X, lean), head=turn(X, lean - 14), grip=6)
    want["hip"] = body.go([0, 9.6, -2.0], [0, 8.4, 0])
    for side, s in SIDES:
        want["hand" + side] = [s * 1.9, 0.45, body.go(1.6, 5.4)]
        want["palm" + side] = hand(side, [0, 0, 1], [0, -1, 0])
        want["elbow" + side] = [s * 0.4, 0, -1]
        place = [s * 0.6, body.go(17.2, 15.2), -5.4]
        foot(want, side, place, [0, 0, 1], [0, 0.8, -0.4], [0, 0.4, 0.9])
    wall = partial(gear.box, (0, 9.0, -6.9), (7.0, 18.0, 0.5), "frame", bevel=0.05)
    return want, wall, dict(turn=66, height=5)


def clam(body):
    """On the side, the knees bent, the top one lifted."""
    tilt = turn(Z, -90)  # the head to the figure's left, the left side down
    want = dict(pelvis=tilt, chest=tilt, head=turn(Z, -72), hip=[0, 1.8, 0])
    foot(want, "L", [-4.6, 0.7, 0.2], [-0.4, 0, 1], [-0.8, 0, 0.6], [0.6, 0, 0.8])
    knee = body.go([-0.4, 0.05, 1], [-0.2, 1.1, 0.7])
    foot(want, "R", [-4.5, 1.7, 0.3], knee, [-0.8, 0, 0.6], [0.6, 0.3, 0.8])
    arm(body, want, "L", [1, -0.1, 0.25], [-0.25, 0.42, 0.1])
    arm(body, want, "R", [-0.3, -0.3, 1], [0.35, -1, 0.1])
    return want, partial(gear.mat, (0.4, 0.8), (15.0, 7.0)), dict(turn=172, height=30)


def band_walk(body):
    want = dict(pelvis=turn(X, 26), chest=turn(X, 20), head=turn(X, 6), hip=[0, 7.4, -1.4])
    feet(want, float(body.go(1.2, 2.3)), 0, 8)
    arms(body, want, [0.2, -1, 0.35], [-0.45, 0.5, 0.75], [0, 1, 0])

    def band():
        knees = [body.joint("knee", side) for side in "LR"]
        for z in (0.85, -0.75):
            gear.cylinder(knees[0] + [0.2, 0.5, z], knees[1] + [-0.2, 0.5, z], 0.2, "rubber")

    return want, band, dict(turn=146, height=6)


def get_up(body):
    """The kneeling stage, the kettlebell overhead."""
    want = lunge(front="L", lean=4, body=body)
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
        camera = dict(turn=110, height=8)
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
    place = body.go([0.8, 3.0, -5.6], [0.8, 6.4, 7.0], via=[0.8, 1.2, 0.8])
    toe = body.go([0, -0.8, 0.5], [0, 0.6, 0.8])
    foot(want, "L", place, body.go([0, 0, 1], [0, 1, 0.1]), toe, [0, toe[2], -toe[1]])
    arm(body, want, "L", [0.9, -0.5, -0.2], [0.8, -0.4, 0.3])
    grip(body, want, "R", [-3.4, 12.4, 1.0], Y, [-0.4, -1, -0.3])
    rail = partial(gear.cylinder, (-3.4, 0, 1.0), (-3.4, 15.6, 1.0), 0.22, "frame")
    return want, rail, dict(turn=62, height=5)


def arm_circles(body):
    want = standing()
    way = 2 * np.pi * body.t
    upper = np.array([1, 0.02 + 0.24 * np.sin(way), 0.24 * (np.cos(way) - 1)])
    arms(body, want, upper, upper + [0, 0.03, 0.05])
    return want, (lambda: None), dict(turn=8, height=4, above=NEAR)


def pass_through(body):
    want = standing()
    low = [0.7, -0.8, 1]
    arms(body, want, body.aim(low, [0.75, 1, -0.05]), body.aim(low, [0.7, 1, -0.1]), [-1, 0.6, 0])
    band = partial(gear.cylinder, want["fistL"], want["fistR"], 0.13, "rubber")
    return want, band, dict(turn=16, height=2, above=NEAR, to=1.3)


def wall_slide(body):
    want = standing(pelvis=turn(X, -2), chest=turn(X, -2), hip=9.1)
    arms(body, want, body.aim([1, -0.7, -0.12], [1, 0.35, -0.12]), [0.12, 1, -0.12])
    feet(want, 1.0, 1.2, 8)
    wall = partial(gear.box, (0, 9.4, -1.6), (12.0, 18.8, 0.5), "frame", bevel=0.05)
    return want, wall, dict(turn=24, height=4, to=1.5)


def hip_flexor_stretch(body):
    want = lunge(lean=-4, drop=5.0, ahead=3.6, behind=-4.4)
    foot(want, "R", [-0.85, 0.5, -4.8], [0, -1, 0.6], [0, -0.1, -1], [0, -1, 0.1])
    arms(body, want, [0.55, -0.9, 0.2], [-0.75, -0.35, 0.55])
    return want, partial(gear.mat, (0, -0.6), (4.6, 12.0)), dict(turn=62, height=6)


def ankle_to_wall(body):
    want = lunge(lean=6, drop=5.0, ahead=2.6, behind=-3.8)
    want["hip"] = body.go([0, 5.0, -2.0], [0, 5.0, -0.5])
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
    want["chest"] = turn(Y, body.go(-4, 50)) @ turn(X, 58)
    foot(want, "L", [1.3, 0.74, 3.8], [0.2, 0.4, 1])
    foot(want, "R", [-0.8, 1.45, -8.6], [0, -1, 0.3], [0, -0.85, 0.5], [0, 0.5, 0.85])
    upper = body.go([0.05, -1, 0.2], [0.35, 1, 0.1], via=[1, 0, 0.3])
    arm(body, want, "L", upper, body.go([0, -0.9, 0.3], [0.1, 1, 0], via=[1, 0.1, 0.2]))
    want["handR"], want["elbowR"] = [-1.4, 0.5, 4.2], [-0.5, 0, -1]
    want["palmR"], want["grip"] = hand("R", [0, 0, 1], [0, -1, 0]), 6
    return want, partial(gear.mat, (0, -1.6), (5.6, 16.0)), dict(turn=52, height=10)


def thread_needle(body):
    """The right arm slides along the mat to the left, its shoulder and ear come down."""
    want, mat, _ = on_all_fours(body)
    want["pelvis"], want["hip"] = turn(X, body.go(88, 97)), [0, 4.75, body.go(0, 0.6)]
    want["chest"] = turn(Z, body.go(0, 52)) @ turn(X, body.go(84, 126))
    want["head"] = turn(Z, body.go(0, 92)) @ turn(X, body.go(60, 108))
    want["handR"] = body.go([-1.5, 0.45, 4.6], [4.9, 0.36, 3.5], via=[0.2, 0.6, 3.6])
    want["palmR"] = hand("R", body.aim([0, 0, 1], [1, 0, 0.1]), body.aim([0, -1, 0], [0, 1, 0.3]))
    want["elbowR"] = body.aim([-0.3, 0.2, -1], [0, 0.3, -1])
    want["handL"] = body.go([1.5, 0.45, 4.6], [1.7, 0.45, 6.6])
    want["elbowL"] = [1, 0.3, 0]
    return want, mat, dict(turn=64, height=20)


def inchworm(body):
    want = dict(pelvis=turn(X, body.go(72, 112)), chest=turn(X, body.go(69, 128)), grip=6)
    want["head"] = turn(X, body.go(50, 130))
    want["hip"] = body.go([0, 3.7, 4.6], [0, 8.4, -1.2], via=[0, 7.2, 1.0])
    toe = body.go([0, -0.9, 0.4], [0, 0, 1])
    for side, s in SIDES:
        want["hand" + side] = [s * 1.5, 0.45, body.go(9.0, 4.8)]
        want["palm" + side] = hand(side, [0, 0, 1], [0, -1, 0])
        want["elbow" + side] = [s, 0, -0.4]
        place = body.go([s * 0.9, 1.45, -3.2], [s * 0.9, 0.8, -2.8])
        foot(want, side, place, [0, 0, 1], toe, [0, toe[2], -toe[1]])
    return want, partial(gear.mat, (0, 0.6), (5.6, 13.0)), dict(turn=110, height=10)


# --- Cardio --------------------------------------------------------------------------------


def running(body, stage="run", **more):
    want, things, camera = run(body)
    if stage == "walk":
        want = standing(hip=9.1, wide=0.6)
        walk(body, want, 0.6, 2.6, 2.5)
        pump(
            body, want, ([0.2, -1, -0.45], [0.05, -0.75, 0.6]), ([0.2, -1, 0.35], [-0.1, -0.35, 1])
        )
        camera = dict(turn=62, height=4)
    if stage == "knees":
        want = standing(hip=9.9, wide=0.7)
        spots = [
            ([6.4, 3.3], [-0.35, 1]),
            ([3.6, 1.8], [-0.4, 1]),
            ([1.6, -0.2], [-0.7, 0.7]),
            ([3.4, 0.6], [-0.8, 0.7]),
        ]
        strides(body, want, 0.75, spots)
        pump(body, want, ([0.2, -1, -0.5], [0.05, 0.0, 1]), ([0.2, -1, 0.4], [-0.1, 0.75, 0.75]))
        camera = dict(turn=58, height=3)
    if stage == "kicks":
        want = standing(lean=6, hip=9.7, wide=0.7)
        spots = [
            ([7.6, -2.8], [0.6, -0.8]),
            ([4.6, -3.3], [-0.7, -0.6]),
            ([1.5, 0], [-0.7, 0.7]),
            ([3.8, -2.9], [-1, 0]),
        ]
        strides(body, want, 0.75, spots)
        pump(body, want, ([0.2, -1, 0.3], [0.05, 0.4, 1]), ([0.2, -1, -0.4], [-0.1, 0.1, 1]))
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
        spots = [
            ([3.5, 2.6], [0, 1]),
            ([2.3, 0.4], [0, 1]),
            ([1.1, -1.8], [-0.5, 0.86]),
            ([3.8, 0.2], [-0.4, 1]),
        ]
        strides(body, want, 0.7, spots)

        def stairs():
            for i in range(4):
                gear.box((0, 0.7 * i + 0.35, 1.0 + i * 1.9), (6.0, 1.4 * i + 0.7, 1.9), "frame")

        things = stairs

    return want, things, camera


def jumping_jack(body):
    want = dict(hip=body.go([0, 9.2, 0], [0, 10.2, 0], via=[0, 10.2, 0]))
    toe = body.go([0, 0, 1], [0.35, -0.75, 0.6])
    for side, s in SIDES:
        place = body.go([s * 0.7, 0.8, 0], [s * 3.6, 2.2, 0], via=[s * 2.2, 1.9, 0])
        foot(want, side, place, [s * 0.3, 0, 1], toe * [s, 1, 1], [0, toe[2], -toe[1]])
    arms(
        body,
        want,
        body.aim([0.25, -1, 0.05], [0.75, 1, 0]),
        body.aim([0.2, -1, 0.1], [0.25, 1, 0.05]),
    )
    return want, (lambda: None), dict(turn=8, height=2)


def jump(body, box=False):
    """In the air above a squat, or landing on a box."""
    if box:
        want = dict(pelvis=turn(X, body.go(40, 34, via=8)), chest=turn(X, body.go(36, 28, via=6)))
        want["head"] = turn(X, 8)
        want["hip"] = body.go([0, 5.6, -5.0], [0, 9.4, 1.2], via=[0, 11.6, -1.9])
        for side, s in SIDES:
            place = body.go([s * 1.2, 0.74, -3.0], [s * 1.2, 5.2, 3.2], via=[s * 1.2, 5.4, -0.9])
            foot(want, side, place, [s * 0.2, 0.3, 1])
        upper = body.go([0.3, -0.7, -1], [0.2, -0.45, 1], via=[0.3, 0.2, 1])
        fore = body.go([0.1, -0.9, -0.5], [-0.1, 0.35, 1], via=[0, 0.6, 1])
        arms(body, want, upper, fore, [0, 1, 0.1])
        crate = partial(gear.box, (0, 2.22, 3.7), (5.4, 4.45, 4.4), "frame", bevel=0.15)
        return want, crate, dict(turn=62, height=6)
    lean = body.go(36, 4)
    want = dict(pelvis=turn(X, lean), chest=turn(X, lean * 0.8), head=turn(X, body.go(8, -4)))
    want["hip"] = body.go([0, 5.2, -2.3], [0, 11.4, 0])
    lift = max(0, float(body.go(-2.2, 2.2)))  # off the floor only when the legs are straight
    toe = body.go([0, 0.4, 1], [0, -0.85, 0.5]) if lift else np.array([0, 0, 1])
    for side, s in SIDES:
        place = [s * 1.1, 0.8 + lift, -0.25 * lift]
        foot(want, side, place, [s * 0.1, 0, 1], toe, [0, toe[2], -toe[1]])
    arms(
        body,
        want,
        body.aim([0.2, -0.5, 1], [0.25, -1, -0.6]),
        body.aim([-0.1, 0.4, 1], [0.05, -1, -0.45]),
    )
    return want, (lambda: None), dict(turn=52, height=2)


def skate(body):
    way, x = body.go(-1, 1), body.go(-3.4, 0)  # over to the other leg, further right
    want = dict(pelvis=turn(X, 36), head=turn(X, 10))
    want["hip"] = [x, body.go(7.2, 7.2, via=8.6), -1.2]
    want["chest"] = turn(Y, -20 * way) @ turn(X, 38)
    # The standing leg, the one behind it; the arms: ahead across the body, back.
    stands = [1.2, 0.74, 0], [0.1, 0.2, 1], [0, 0, 1], [0, 1, 0]
    behind = [-2.6, 2.6, -5.0], [0.2, -0.3, 1], [-0.2, -0.8, 0.2], [0, 0.2, 0.8]
    ahead = [-0.25, -0.8, 0.9], [-0.55, -0.55, 0.6]
    back = [0.6, -0.4, -1], [0.3, 0.1, -1]
    for side, s, legs_of, arms_of in (
        ("L", 1, (behind, stands), (ahead, back)),
        ("R", -1, (stands, behind), (back, ahead)),
    ):
        place, *ways = (np.multiply(body.go(a, b), (s, 1, 1)) for a, b in zip(*legs_of))
        foot(want, side, place + [x, body.go(0, 0, via=0.8), 0], *ways)
        down = [0.4, -1, 0]
        upper, fore = (np.multiply(body.go(a, b, via=down), (s, 1, 1)) for a, b in zip(*arms_of))
        arm(body, want, side, upper, fore, Y)
    want.pop("fistL"), want.pop("fistR")
    return want, (lambda: None), dict(turn=20, height=6)


def shuffle(body):
    want = dict(pelvis=turn(X, 26), chest=turn(X, 20), head=turn(X, 6))
    want["hip"] = body.go([-1.6, 7.6, -1.4], [0, 7.2, -1.4], via=[-0.8, 7.9, -1.4])
    place = body.go([0.2, 0.74, 0], [3.6, 0.74, 0], via=[2.0, 1.5, 0])
    foot(want, "L", place, [0.4, 0.2, 1], [0.2, 0, 1])
    toe = body.go([-0.1, 0, 1], [-0.1, -0.5, 0.86])
    foot(want, "R", [-2.2, body.go(0.74, 1.2), 0], [-0.3, 0.2, 1], toe, [0, toe[2], -toe[1]])
    arms(body, want, [0.4, -1, 0.35], [-0.1, 0.4, 1], [0, 1, 0])
    return want, (lambda: None), dict(turn=10, height=5)


def boxing(body):
    want = standing(wide=1.1, hip=8.9)
    want["chest"], want["head"] = turn(Y, body.go(-10, 26)) @ turn(X, 6), turn(X, 2)
    foot(want, "L", [1.2, 0.74, 1.8], [0.1, 0.1, 1])
    foot(want, "R", [-1.4, 1.2, -1.8], [-0.2, 0, 1], [-0.3, -0.45, 0.9], [0, 0.9, 0.45])
    upper = body.go([-0.3, -1, 0.25], [0.1, -0.02, 1])
    fore, thumb = body.go([0.25, 1, 0.45], [0.12, 0.05, 1]), body.go([0.6, 0, 1], [1, 0.2, 0])
    arm(body, want, "R", upper, fore, thumb)
    arm(body, want, "L", [0.3, -1, 0.35], [-0.25, 1, 0.45], [-0.6, 0, 1])
    return want, (lambda: None), dict(turn=56, height=4)


def rope(body):
    way = 2 * np.pi * body.t  # once around for every jump; under the feet in the picture
    up = 0.35 * (np.cos(way) - 1)
    want = standing(hip=9.9 + up, wide=0.5)
    for side, s in SIDES:
        place = [s * 0.5, 1.9 + up, -0.2]
        foot(want, side, place, [0, 0, 1], [0, -0.75, 0.66], [0, 0.66, 0.75])
    arms(body, want, [0.25, -1, -0.15], [0.6, -0.3, 0.75], [0.8, 0, -0.5])

    def things():
        spots = []
        for i in range(33):
            a = np.pi * (i / 32)
            x, y, z = want["fistL"]
            far = np.sin(a) * (y - 0.2)
            spots.append([np.cos(a) * x, y - far * np.cos(way), z - far * np.sin(way)])
        gear.tube([want["fistL"], *spots[1:-1], want["fistR"]], 0.1, "rubber")

    return want, things, dict(turn=14, height=3)


def burpee(body):
    """The jump at the top, from the hands down in front of the feet."""
    want = dict(pelvis=turn(X, body.go(72, 2, via=30)), chest=turn(X, body.go(84, -2, via=30)))
    want["head"] = turn(X, body.go(60, -8))
    want["hip"] = body.go([0, 3.9, -2.0], [0, 10.9, 0], via=[0, 7.0, -1.4])
    lift = max(0, float(body.go(-2.6, 1.7)))
    toe = body.go([0, 0.6, 1], [0, -0.85, 0.5]) if lift else np.array([0, 0, 1])
    for side, s in SIDES:
        place = [s * 0.8, 0.8 + lift, -0.4 * lift]
        foot(want, side, place, [s * 0.2, 0, 1], toe, [0, toe[2], -toe[1]])
    upper = body.go([0.1, -1, 0.35], [0.3, 1, 0.05], via=[0.25, -0.1, 1])
    fore = body.go([0, -1, 0.2], [0.05, 1, 0.05], via=[0.05, 0.3, 1])
    arms(body, want, upper, fore)
    return want, (lambda: None), dict(turn=28, height=2)


def bike(body, arms_move=False):
    want = dict(pelvis=turn(X, 22), chest=turn(X, 30), head=turn(X, 8), hip=[0, 8.6, -1.6])
    for side, s in SIDES:  # round the crank, the left foot at the bottom in the picture
        way = 2 * np.pi * body.t + (0 if s == 1 else np.pi) - 0.14
        place = [s * 0.9, 3.2 - 1.4 * np.cos(way), 1.1 + 1.4 * np.sin(way) * -1]
        toe = [0, -0.18 + 0.12 * np.cos(way), 1]
        foot(want, side, place, [0, 0.4, 1], toe, [0, 1, -toe[1]])
    reach = body.round(4.9, 3.9) if arms_move else 4.9
    grips(body, want, [0, 11.0, reach], 1.5, [0.5, -1, 0])

    def things():
        gear.box((0, 7.5, -1.8), (1.9, 0.55, 2.3), bevel=0.2)
        gear.tube([(0, 7.3, -1.7), (0, 2.9, 0.9), (0, 10.4, 4.4)], 0.24)
        gear.cylinder((-1.7, 11.0, reach), (1.7, 11.0, reach), 0.18)
        gear.tube([(0, 10.2, 4.3), (0, 11.0, reach)], 0.2)
        for side, s in SIDES:
            sole = np.array(want["foot" + side]) + [0, -0.85, 0.7]
            gear.tube([(s * 0.35, 2.4, 1.8), sole * [0, 1, 1] + [s * 0.35, 0, 0], sole], 0.14)
        gear.cylinder((-0.3, 3.0, 4.6), (0.3, 3.0, 4.6), 2.3, "rubber", 0.1, 96)
        gear.cylinder((-0.34, 3.0, 4.6), (0.34, 3.0, 4.6), 1.5, "plate")
        gear.box((0, 0.2, 1.4), (0.7, 0.4, 9.4), "frame", bevel=0.1)
        for z in (-3.0, 5.8):
            gear.box((0, 0.2, z), (3.4, 0.4, 0.7), "frame", bevel=0.1)

    return want, things, dict(turn=72, height=5)


def elliptical(body):
    want = dict(pelvis=turn(X, 8), chest=turn(X, 8), head=turn(X, 2), hip=[0, 10.4, -0.6])
    spots = [
        ([2.4, 1.9], [0, 1]),
        ([1.7, -0.7], [-0.1, 1]),
        ([2.9, -3.2], [-0.3, 1]),
        ([3.9, -0.7], [-0.2, 1]),
    ]
    strides(body, want, 0.8, spots)
    for side, s in SIDES:
        late = 0 if side == "L" else 0.5
        y, z = body.round([12.4, 1.7], [13.0, 4.3], late=late)
        grip(body, want, side, [s * 2.0, y, z], [0, 1, 0.1], [s * 0.5, -0.8, -0.5])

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
    want = dict(pelvis=turn(X, body.go(14, -10)), chest=turn(X, body.go(22, -18)))
    want["head"], want["hip"] = turn(X, body.go(4, -8)), body.go([0, 3.0, 1.2], [0, 3.0, -2.6])
    bar = body.go([0, 6.0, 7.4], [0, 6.0, -0.9])
    for side, s in SIDES:
        foot(want, side, [s * 0.9, 2.6, 5.4], [0, 1, 0.1], [0, 0.9, 0.5], [0, 0.5, -0.9])
        grip(body, want, side, bar + X * s, [-s, 0, 0], [s * 0.7, -0.2, -1])
    seat = want["hip"][2]

    def things():
        gear.cylinder(bar - X * 1.7, bar + X * 1.7, 0.17)
        gear.cable(bar, (0, 4.6, 8.4))
        gear.box((0, 1.75, seat), (2.2, 0.5, 2.2), bevel=0.15)
        gear.box((0, 1.15, 0.6), (0.7, 0.6, 14.4), "frame", bevel=0.1)
        gear.box((0, 0.5, -6.0), (2.6, 1.0, 0.6), "frame", bevel=0.1)
        gear.box((0, 2.4, 6.6), (3.0, 2.6, 0.35), "frame", turned=turn(X, 24), bevel=0.1)
        gear.cylinder((-0.6, 3.2, 9.0), (0.6, 3.2, 9.0), 2.2, "rubber", 0.1, 96)

    return want, things, dict(turn=66, height=6)


def ski(body):
    want = standing(lean=body.go(4, 34), hip=8.4)
    want["hip"] = body.go([0, 9.2, -0.2], [0, 8.2, -1.8])
    bar = body.go([0, 16.6, 3.4], [0, 8.6, 3.2], via=[0, 12.4, 4.6])
    grips(body, want, bar, 1.6, [0.6, 0.2, -1])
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
    spots = [
        ([0.95, 0.9], [-0.2, 1]),
        ([1.1, -2.3], [-0.4, 1]),
        ([1.6, -5.4], [-0.7, 0.7]),
        ([2.4, -2.2], [-0.6, 0.8]),
    ]
    strides(body, want, 0.8, spots)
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
    for side, s in SIDES:
        late = 0 if side == "L" else 0.5
        y, z = body.round([11.4, 3.7], [7.8, 3.4], late=late)
        grip(body, want, side, [s * 1.5, y, z], [0, 0.5, 1], [s * 0.6, -0.8, -0.5])

    def things():
        for side, s, sign in (("L", 1, 1), ("R", -1, -1)):
            at = np.array(want["fist" + side])
            spots = [at]
            for i in range(1, 25):
                t = i / 24
                wave = (
                    sign
                    * np.sin(t * np.pi * 3 - body.t * 2 * np.pi)
                    * 1.5
                    * (1 - t)
                    * min(1, t * 6)
                )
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
    "reverse-snow-angel": partial(superman, arms_at="back", sweep=True),
    "iron-man-fly": partial(superman, arms_at="t", sweep=True),
    "butterfly": partial(superman, arms_at="w", sweep=True),
    "lying-towel-pull": partial(superman, arms_at="w", sweep=True),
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
    "assault-bike": partial(bike, arms_move=True),
    "elliptical": elliptical,
    "rowing-machine": rower,
    "skierg": ski,
    "sled-push": sled,
    "battle-rope-waves": ropes,
}


def no_mat(pose):
    def bare(body):
        want, _, view = pose(body)
        return want, lambda: None, view

    return bare


# Cardio and Mobility aren't about one muscle: (pose, main muscles, helping muscles, and the
# part of the 400 x 400 picture that shows: close up, as big as the bodies on the other cards)
GROUPS = {
    "g-cardio": (
        *(run, ["quads", "hamstrings", "glutes", "calves"], ["abs", "hip_flexors"]),
        (70, 0, 300, 300),
    ),
    "g-mobility": (
        *(no_mat(greatest_stretch), ["hip_flexors", "glutes"], ["obliques", "hamstrings", "quads"]),
        (45, 25, 315, 315),
    ),
}
