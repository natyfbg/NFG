"""Squats, lunges, leg machines, hinges, bridges, calves."""

from functools import partial

import gear
import numpy as np
from rig import X, Y, Z, hand, turn, unit
from stance import SIDES, arms, bells, feet, foot, grip, grips, lunge, seated, standing, together


def low(body, hip=(4.75, -2.3), lean=(40, 28), wide=1.75, out=22, top=(9.1, -0.1)):
    """The bottom of a squat. `top`: where the hips come from."""
    hip = body.go(top, hip)
    lean = body.go([lean[0] * 0.1, lean[1] * 0.1] if top[0] > 9 else lean, lean)
    want = dict(pelvis=turn(X, lean[0]), chest=turn(X, lean[1]), head=turn(X, lean[1] * 0.3))
    want["hip"] = [0, *hip]
    feet(want, wide, 0, out)
    body.place(want)
    return want


def squat(body, load="barbell", turned=52, height=3):
    want = low(body)
    bar = body.where("spine01", [0, 6.02, -0.98])
    grips(body, want, bar, 2.75, [0.3, -1, -0.35])
    bar = (
        partial(gear.smith, bar, 13.0) if load == "smith" else partial(gear.barbell, bar, 2.1, 6.0)
    )
    return want, bar, dict(turn=turned, height=height)


def free_squat(body, bench=False, heels=0, **how):
    """No weight, the arms ahead for balance."""
    want = low(body, **({"hip": (4.9, -2.6), "lean": (36, 24)} | how))
    arms(body, want, [0.05, -0.05, 1], [-0.25, 0.05, 1])
    things = []
    if heels:
        for side, s in SIDES:
            want["foot" + side] = [s * how.get("wide", 1.75), 0.74 + heels, 0]
            want["toe" + side], want["sole" + side] = unit([s * 0.2, -0.4, 1]), [0, 1, 0.4]
        things.append(partial(gear.box, (0, heels / 2, -0.4), (5.4, heels, 1.2), "frame"))
    if bench:
        things.append(partial(gear.box, (0, 3.35, -3.3), (5.6, 0.7, 2.6), bevel=0.2))
        things.append(partial(gear.box, (0, 1.5, -3.3), (4.6, 3.0, 1.8), "frame", bevel=0.1))
    return want, together(*things), dict(turn=46, height=5)


def sumo_squat(body):
    want = low(body, hip=(5.0, -1.4), lean=(24, 14), wide=2.9, out=42)
    chest = body.go([0, 7.7, 1.3], [0, 4.6, 0.9])
    for side, s in SIDES:
        grip(body, want, side, chest + [s * 0.4, 0.4, 0], [-s, 0, 0.3], [s, 0.2, -0.2])
    return want, partial(gear.dumbbell, chest, (0, 1, 0), 0.85), dict(turn=20, height=5)


def pistol(body):
    want = low(body, hip=(4.2, -2.0), lean=(38, 30), wide=0.6, out=4)
    place, knee = body.go([0.7, 1.9, 4.2], [0.7, 3.9, 6.1]), body.go([0, 0.6, 1], [0, 1, 0.1])
    foot(
        want,
        "L",
        place,
        knee,
        body.go([0, 0.5, 1], [0, 1, 0.3]),
        body.go([0, 1, -0.5], [0, 0.3, -1]),
    )
    foot(want, "R", [-0.6, 0.74, 0], [-0.05, 0.2, 1])
    arms(
        body,
        want,
        body.aim([0.1, -0.7, 1], [0.05, 0.05, 1]),
        body.aim([-0.1, -0.5, 1], [-0.2, 0.05, 1]),
    )
    return want, (lambda: None), dict(turn=-58, height=6)


def side_lunge(body, floor_sit=False):
    """Weight over one leg, the other one straight out to the side."""
    drop = 3.4 if floor_sit else 5.0
    lean = body.go(4, 30)
    want = dict(pelvis=turn(X, lean * 1.13), chest=turn(X, lean * 0.87), head=turn(X, 8))
    want["hip"] = body.go([1.2, 8.0, -0.2], [-2.2, drop, -1.5])
    foot(want, "R", [-2.9, 0.74, 0], [-0.35, 0.2, 1], [-0.35, 0, 1])
    foot(want, "L", [5.2 if not floor_sit else 5.6, 0.74, 0], [0.2, 0.4, 1], [0.3, 0, 1])
    if floor_sit:
        toe, sole = body.go([0.3, 0, 1], [0.2, 1, 0.3]), body.go([0, 1, 0], [-1, 0.2, 0])
        foot(want, "L", [5.6, 0.74, 0], body.go([0.2, 0.4, 1], [0.1, 1, 0.3]), toe, sole)
    arms(body, want, [-0.05, -0.55, 1], [-0.5, 0.45, 0.55], [0, 1, 0])
    return want, (lambda: None), dict(turn=6, height=6)


def step_up(body):
    lean = body.go(3, 14)
    want = dict(pelvis=turn(X, lean * 0.86), chest=turn(X, lean * 1.14), head=turn(X, lean * 0.4))
    want["hip"] = body.go([0, 12.4, 2.2], [0, 9.3, 0.4])
    foot(want, "L", [0.8, 4.0, 2.4], [0.05, 0.3, 1])
    place = body.go([-0.8, 4.0, 2.4], [-0.8, 1.5, -1.7], via=[-0.8, 4.4, -0.4])
    toe = body.go([0, 0, 1], [0, -0.6, 0.8])
    foot(want, "R", place, [0, 0, 1], toe, [0, toe[2], -toe[1]])
    arms(body, want, [0.22, -1, -0.05], [0.05, -1, 0.1], Z)
    box = partial(gear.box, (0, 1.62, 3.2), (5.4, 3.25, 3.6), "frame", bevel=0.15)
    return want, together(bells(want), box), dict(turn=62, height=6)


def wall_sit(body):
    want = dict(hip=[0, 5.0, 0], pelvis=np.eye(3), chest=np.eye(3), head=np.eye(3))
    feet(want, 1.2, 4.1, 5)
    arms(body, want, [0.16, -1, 0.35], [-0.12, -0.35, 1])
    wall = partial(gear.box, (0, 7.6, -1.35), (7.0, 15.2, 0.5), "frame", bevel=0.05)
    return want, wall, dict(turn=62, height=5)


def front_squat(body):
    want = low(body, hip=(4.7, -1.9), lean=(24, 12))
    bar = body.where("spine01", [0, 6.05, 1.35])
    for side, s in SIDES:
        want["hand" + side] = bar + [s * 2.35, -0.1, 0.55]
        want["palm" + side] = hand(side, [0, 0.55, -1], [0, 1, 0.55])
        want["elbow" + side] = [s * 0.25, -0.5, 1]
    want["grip"] = 50
    return want, partial(gear.barbell, bar, 2.1, 6.0), dict(turn=40, height=3)


def goblet_squat(body):
    want = low(body, hip=(4.6, -1.8), lean=(22, 14), wide=1.9, out=24)
    chest = body.where("spine01", [0, 5.0, 2.5])
    for side, s in SIDES:
        grip(body, want, side, chest + [s * 0.62, 0, 0], [0, 0.35, -1], [s * 0.15, -1, 0.1])
    bell = partial(gear.dumbbell, chest - Y * 0.5, (0, 1, 0.12), 0.85)
    return want, bell, dict(turn=38, height=3)


def lunging(body, load="dumbbell", turned=62, **how):
    """Split legs. `load`: "dumbbell", "smith" or nothing."""
    want = lunge(body=body, **how)
    if load == "smith":
        body.place(want)
        bar = body.where("spine01", [0, 6.02, -0.98])
        grips(body, want, bar, 2.75, [0.3, -1, -0.35])
    elif load:
        arms(body, want, [0.2, -1, 0], [0.06, -1, 0.12], [0, 0, 1])
    else:
        arms(body, want, [0.2, -1, 0.15], [-0.35, 0.5, 0.8], [0, 1, 0])
    bench = [0, 0]
    if "rear" in how:
        bench = [how["behind"] + 0.9, how["behind"] - 1.9]
    seat = partial(gear.box, (0, 2.6, sum(bench) / 2), (4.6, 0.7, 2.4), bevel=0.2)
    legs = partial(gear.box, (0, 1.12, sum(bench) / 2), (3.8, 2.2, 1.7), "frame", bevel=0.1)
    things = [bells(want)] if load == "dumbbell" else []
    if load == "smith":
        things = [partial(gear.smith, bar, 14.0, 1.2)]
    return (
        want,
        together(*things, *([seat, legs] if "rear" in how else [])),
        dict(turn=turned, height=5),
    )


def leg_press(body, far=6.2, calves=False):
    """`far`: from the hips to the feet; 8.3 with the legs straight."""
    far = float(body.go(7.75 if calves else 8.1, far))
    tilt = body.go(0, 38) if calves else 0  # the toes push the plate away
    way = unit([0, 0.62, 0.78])  # from the hips to the plate
    want = dict(pelvis=turn(X, -44), chest=turn(X, -40), head=turn(X, -22), hip=[0, 2.7, 0])
    for side, s in SIDES:
        place = np.array([s * 1.25, 2.7, 0]) + way * far
        push = turn(X, tilt)
        foot(want, side, place, [s * 0.3, 1, -0.4], push @ [0, 0.78, -0.62], push @ -way)
        grip(body, want, side, [s * 1.9, 2.6, 0.3], Z, [s, 0, -1])
    plate = np.array([0, 2.7, 0]) + way * (far + 0.95 + tilt * 0.024)
    turned = np.stack([X, unit([0, 0.78, -0.62]), way], 1)

    def things():
        gear.slope(want["hip"], 48, long=6.6)
        gear.box(plate, (4.6, 4.4, 0.4), "frame", turned=turned, bevel=0.1)
        for s in (1, -1):
            spot = plate + way * 0.9
            gear.cylinder(spot + X * s * 0.8, spot + X * s * 3.0, 0.18)
            gear.cylinder(spot + X * s * 1.5, spot + X * s * 2.3, 1.7, "rubber", 0.07)
            rail = np.array([s * 1.9, 0.2, 2.2])
            gear.cylinder(rail, rail + way * 11.2, 0.2, "frame")
            gear.cylinder((s * 1.9, 0.2, 8.6), rail + way * 9.6, 0.2, "frame")
        gear.box((0, 0.2, 3.0), (4.4, 0.4, 11.6), "frame", bevel=0.1)

    return want, things, dict(turn=64, height=8)


def hack_squat(body):
    up = unit([0, 0.84, -0.54])  # along the rails
    want = dict(pelvis=turn(X, -22), chest=turn(X, -30), head=turn(X, -20))
    want["hip"] = np.array([0, 5.0, -2.2]) + up * body.go(3.9, 0)
    feet(want, 1.35, 2.2, 14, height=1.5, knee=[0.25, 0.5, 1])
    body.place(want)
    tops = {side: body.joint("shoulder", side) for side in "LR"}
    for side, s in SIDES:
        grip(body, want, side, tops[side] + [s * 0.5, 0.5, 2.0], X * -s, [s * 0.6, -1, 0.3])
    turned = np.stack([X, up, unit([0, 0.54, 0.84])], 1)
    back = want["hip"] + up * 2.4 - turned[:, 2] * 1.4

    def things():
        gear.box(back, (2.7, 7.0, 0.7), turned=turned, bevel=0.2)
        gear.box((0, 0.5, 2.7), (4.2, 0.4, 3.4), "frame", turned=turn(X, -14), bevel=0.1)
        for s in (1, -1):
            low = np.array([s * 1.9, 0.3, 0.2])
            gear.cylinder(low, low + up * 12.6, 0.2, "frame")
            gear.box(tops["L" if s > 0 else "R"] + [-s * 0.3, 0.85, -0.1], (0.9, 0.5, 2.2))
            side = back - up * 1.6
            gear.cylinder(side + X * s * 1.3, side + X * s * 3.2, 0.18)
            gear.cylinder(side + X * s * 2.2, side + X * s * 2.9, 1.7, "rubber", 0.07)
        gear.box((0, 0.2, -2.6), (4.4, 0.4, 11.4), "frame", bevel=0.1)

    return want, things, dict(turn=58, height=5)


def on_shin(body, out, up=0.12):
    """The middle of a roller on the shins: `out` in front of them (or behind, below 0)."""
    knee = (body.joint("knee", "L") + body.joint("knee", "R")) / 2
    ankle = sum(body.where(f"foot.{s}", body.rest(f"foot.{s}")) for s in "LR") / 2
    down = unit(ankle - knee)
    return ankle - down * up * np.linalg.norm(ankle - knee) + np.cross(down, X) * out


def leg_extension(body):
    want = seated(-10, seat=5.2)
    want.pop("sole", None)
    hips = want["hip"]
    toe = body.go([0, 0.1, 1], [0, 0.9, 0.5])
    for side, s in SIDES:
        place = body.go([s * 0.95, 1.6, 4.5], [s * 0.95, 6.6, 8.3], via=[s * 0.95, 3.0, 7.3])
        foot(want, side, place, [0, 1, 0.2], toe, [0, toe[2], -toe[1]])
        grip(body, want, side, [s * 1.85, 5.0, 0.4], Z, [s * 0.6, 0, -1])
    pad = on_shin(body, 0.95)

    def things():
        gear.slope(hips, 80, long=6.4)
        gear.post(0, 0.3, 4.6)
        gear.cylinder(pad - X * 2.0, pad + X * 2.0, 0.45, "pad", 0.1)
        for s in (1, -1):
            gear.tube([(s * 1.85, 5.4, 3.7), pad + X * s * 1.85], 0.2)

    return want, things, dict(turn=58, height=6)


def seated_leg_curl(body):
    want = seated(-12, seat=5.2)
    toe = body.go([0, 0.9, 0.5], [0, -0.35, 1])
    for side, s in SIDES:
        place = body.go([s * 0.95, 6.0, 8.4], [s * 0.95, 2.5, 2.2], via=[s * 0.95, 1.9, 6.0])
        foot(want, side, place, [0, 1, 0.5], toe, [0, toe[2], -toe[1]])
        grip(body, want, side, [s * 1.0, 8.2, 3.3], X * -s, [s, -0.4, -0.5])
    pad = on_shin(body, -0.85, 0.1)

    def things():
        gear.slope(want["hip"], 78, long=6.4)
        gear.post(0, 0.0, 4.6)
        gear.cylinder((-2.0, 7.6, 3.2), (2.0, 7.6, 3.2), 0.5, "pad", 0.1)
        gear.cylinder(pad - X * 2.0, pad + X * 2.0, 0.45, "pad", 0.1)
        for s in (1, -1):
            gear.tube([(s * 1.9, 5.5, 4.2), pad + X * s * 1.9], 0.2)

    return want, things, dict(turn=78, height=-7)


def lying_leg_curl(body):
    want = dict(pelvis=turn(X, 92), chest=turn(X, 84), head=turn(X, 64), hip=[0, 5.25, 0])
    for side, s in SIDES:
        place = body.go([s * 0.9, 5.0, -8.3], [s * 0.9, 8.6, -4.9], via=[s * 0.9, 7.7, -7.5])
        toe = body.go([0, -0.9, -0.5], [0, 0.35, -1])
        foot(want, side, place, [0, -1, -0.3], toe, [0, toe[2], -toe[1]])
        grip(body, want, side, [s * 1.7, 3.6, 6.6], Z, [s, 0.3, -0.4])
    pad = on_shin(body, -0.85, 0.1)

    def things():
        gear.box((0, 4.05, 1.2), (2.7, 0.7, 10.4), bevel=0.2)
        for z in (-2.6, 5.0):
            gear.box((0, 1.9, z), (0.6, 3.7, 0.6), "frame", bevel=0.1)
            gear.box((0, 0.16, z), (3.4, 0.32, 0.7), "frame", bevel=0.1)
        gear.box((0, 0.5, 1.2), (0.5, 0.4, 7.4), "frame", bevel=0.1)
        gear.cylinder(pad - X * 1.9, pad + X * 1.9, 0.45, "pad", 0.1)
        for s in (1, -1):
            gear.tube([(s * 1.8, 4.6, -4.2), pad + X * s * 1.8], 0.2)

    return want, things, dict(turn=66, height=8)


def hip_thrust(body, load="barbell", single=False, turned=60, height=-5):
    want = dict(pelvis=turn(X, body.go(-46, -88)), chest=turn(X, body.go(-56, -78)))
    want["head"], want["hip"] = turn(X, body.go(-34, -58)), body.go([0, 2.1, -0.9], [0, 4.6, 0])
    feet(want, 1.5, 3.9, 12, knee=[0.1, 1, 0.3])
    if single:
        place = body.go([-1.1, 5.6, 5.6], [-1.1, 6.6, 6.9])
        foot(want, "R", place, [0, 1, 0.3], [0, 0.9, 0.5], [0, 0.4, -0.9])
    bar = body.go([0, 3.35, 0.45], [0, 5.95, 0.15])
    if load == "none":
        arms(body, want, [1, 0.1, -0.1], [0.6, 0.1, 0.8])
        load = lambda: None  # noqa: E731
    elif load == "dumbbell":
        for side, s in SIDES:
            grip(body, want, side, bar + X * s * 0.5, [-s, 0, 0], [s, 0, -0.6])
        load = partial(gear.dumbbell, bar - X * 0, (1, 0, 0), 0.85, 1.05)
    else:
        grips(body, want, bar, 2.2, [1, 0, -0.6])
        kind = partial(gear.smith, bar, 11.0, 1.6)
        load = kind if load == "smith" else partial(gear.barbell, bar, 1.8, 5.6)

    def things():
        load()
        gear.box((0, 3.75, -4.5), (5.4, 0.8, 2.4), bevel=0.2)
        gear.box((0, 1.68, -4.5), (4.6, 3.3, 1.7), "frame", bevel=0.1)

    return want, things, dict(turn=turned, height=height)


def glute_bridge(body, single=False, frog=False, sliding=False):
    want = dict(pelvis=turn(X, body.go(-90, -112)), chest=turn(X, body.go(-89, -106)))
    want["head"], want["hip"] = turn(X, body.go(-80, -86)), [0, body.go(1.3, 3.7), 0]
    feet(want, 1.1, 3.4, 6, knee=[0.05, 1, 0.3])
    if single:
        foot(want, "R", [-1.0, 7.6, 6.4], [0, 1, 0.3], [0, 0.9, 0.4], [0, 0.4, -0.9])
    if frog:
        for side, s in SIDES:
            foot(want, side, [s * 0.5, 0.8, 3.2], [s, 0.45, 0.3], [s * 0.9, 0, 0.5], [0, 0.6, -0.2])
    if sliding:
        want.update(pelvis=turn(X, -112), chest=turn(X, -106), hip=[0, body.go(3.6, 2.6), 0])
        for side, s in SIDES:
            place, toe = body.go([s * 0.9, 0.8, 3.9], [s * 0.9, 0.85, 7.6]), [0, 0.9, 0.45]
            foot(
                want,
                side,
                place,
                [0, 1, 0.3],
                body.go([0, 0.2, 1], toe),
                body.go([0, 1, -0.2], [0, 0.45, -0.9]),
            )
    want["grip"] = 6
    for side, s in SIDES:
        want["hand" + side] = [s * 2.2, 0.35, 0.6]
        want["palm" + side] = hand(side, [0, 0, 1], [0, -1, 0])
        want["elbow" + side] = [s, 0, -0.2]
    return (
        want,
        partial(gear.mat, (0, -0.6), (5.6, 16.0)),
        dict(turn=28 if frog else 74, height=2 if frog else 9),
    )


def calf_raise(body, turned=142, single=False, load=None):
    want = standing(hip=float(body.go(9.55, 10.55)), wide=0.9)
    toe = body.aim([0, 0.2, 1], [0, -0.8, 0.62])
    for side, s in SIDES:
        place = body.go([s * 0.9, 1.05, -0.3], [s * 0.9, 2.05, -0.1])
        foot(want, side, place, [0, 0, 1], toe, [0, toe[2], -toe[1]])
    if single:
        place = [-0.7, body.go(3.2, 4.2), -2.9]
        foot(want, "R", place, [0, -0.3, 1], [0, -0.9, -0.3], [0, -0.3, 0.9])
    arms(body, want, [0.22, -1, -0.02], [0.1, -1, 0.16])
    if load == "smith":
        body.place(want)
        bar = body.where("spine01", [0, 6.02, -0.98])
        grips(body, want, bar, 2.75, [0.3, -1, -0.35])
    step = partial(gear.box, (0, 0.25, 1.3), (4.6, 0.5, 2.6), "frame", bevel=0.08)
    if load == "smith":
        step = together(step, partial(gear.smith, bar, 17.5))
    return want, step, dict(turn=turned, height=4)


def seated_calf_raise(body):
    want = seated(-2, seat=4.6)
    toe, up = body.aim([0, 0.2, 1], [0, -0.6, 0.8]), body.go(-0.85, 0)
    for side, s in SIDES:
        place = [s * 1.0, 1.9 + up, 3.9 - body.go(0.2, 0)]
        foot(want, side, place, [0, 1, 0.8], toe, [0, toe[2], -toe[1]])
    bar = np.array([0, 7.8 + up, 5.0])
    grips(body, want, bar, 1.3, [1, -0.6, -0.4])

    def things():
        gear.box((0, 4.25, 0), (2.8, 0.7, 2.9), bevel=0.2)
        gear.box((0, 1.9, 0), (0.6, 3.9, 0.6), "frame", bevel=0.1)
        gear.cylinder((-1.9, 6.75 + up, 3.6), (1.9, 6.75 + up, 3.6), 0.45, "pad", 0.1)
        gear.cylinder(bar - X * 1.9, bar + X * 1.9, 0.17)
        gear.box((0, 0.3, 4.7), (4.0, 0.6, 1.4), "frame", bevel=0.1)
        gear.box((0, 0.16, 2.2), (0.7, 0.32, 5.6), "frame", bevel=0.1)
        gear.tube([(0, 6.9 + up, 3.6), (0, 7.4 + up, 6.4), (0, 0.4, 6.4)], 0.2)
        gear.cylinder((-0.9, 7.2 + up, 6.4), (0.9, 7.2 + up, 6.4), 1.2, "rubber", 0.08)

    return want, things, dict(turn=112, height=6)


def tibialis_raise(body):
    """Leaning on a wall, the toes up."""
    want = standing(chest=turn(X, -8), pelvis=turn(X, -8), hip=9.1)
    for side, s in SIDES:
        toe = body.go([0, 0, 1], [0, 0.45, 0.9])
        foot(want, side, [s * 0.9, 0.85, 2.0], [0, 0, 1], toe, [0, toe[2], -toe[1]])
    arms(body, want, [0.22, -1, 0.1], [0.05, -1, 0.2])
    wall = partial(gear.box, (0, 8.0, -2.0), (7.0, 16.0, 0.5), "frame", bevel=0.05)
    return want, wall, dict(turn=62, height=4)


def hip_machine(body, out=True):
    """Seated, the legs pushing pads apart or together."""
    want = seated(10 if out else -14)
    for side, s in SIDES:
        place, knee = body.go([s * 1.1, 0.9, 3.9], [s * 3.0, 0.9, 3.5]), [s * 0.55, 1, 0.9]
        foot(want, side, place, body.go([0, 1, 0.9], knee), [s * body.go(0.05, 0.35), 0, 1])
        grip(body, want, side, [s * 1.9, 4.9, 0.3], Z, [s, 0.2, -0.8])

    def things():
        if out:  # no back pad: it would hide the muscles
            gear.box((0, 3.98, 0.3), (2.6, 0.7, 2.8), bevel=0.2)
            gear.post(0, 3.6, 7.4)
        else:
            gear.slope(want["hip"], 76, long=6.4)
            gear.post(0, -2.6, 11.0)
        for side, s in SIDES:
            knee = body.joint("knee", side)
            at = knee + [s * (0.85 if out else -0.85), -0.1, -0.5]
            gear.cylinder(at - Z * 0.9, at + Z * 0.9, 0.42, "pad", 0.1)
            gear.tube([at, (at[0], 2.6, at[2]), (0, 2.6, 1.6)], 0.2)
        gear.box((0, 1.6, 0.6), (0.7, 3.2, 0.7), "frame", bevel=0.1)

    return want, things, dict(turn=140 if out else 8, height=14)


def single_leg_rdl(body, load=True):
    """On one leg, the other one straight behind."""
    lean = body.go(5, 72)
    want = dict(pelvis=turn(X, lean + 2), chest=turn(X, lean - 2), head=turn(X, lean * 0.6))
    want["hip"] = body.go([0, 9.1, -0.2], [0, 8.6, -1.0])
    foot(want, "L", [0.5, 0.74, 0], [0, 0.1, 1])
    place = body.go([-0.8, 1.6, -1.8], [-0.9, 9.0, -9.4], via=[-0.9, 3.5, -7.0])
    toe = body.go([0, -0.7, 0.7], [0, -0.9, -0.3])
    foot(want, "R", place, body.go([0, 0, 1], [0, -1, 0.2]), toe, [0, toe[2], -toe[1]])
    arms(body, want, [0.1, -1, 0.12], [0.0, -1, 0.1], [-1, 0, 0.3] if load else None)
    return want, bells(want) if load else (lambda: None), dict(turn=74, height=8)


def good_morning(body):
    lean = body.go(4, 64)
    want = dict(pelvis=turn(X, lean + 2), chest=turn(X, lean - 2), head=turn(X, lean * 0.62))
    want["hip"] = body.go([0, 9.2, -0.2], [0, 8.0, -2.3])
    feet(want, 1.2, 0, 8)
    body.place(want)
    want["grip"] = 20
    head = body.where("head", [0, 8.0, -0.35])
    for side, s in SIDES:
        want["hand" + side] = head + [s * 1.0, 0.1, -0.1]
        want["palm" + side] = hand(side, [-s * 0.5, 0.5, 0.5 - body.go(1.0, 0)], [-s, -0.1, -0.1])
        want["elbow" + side] = [s, 0.1, 0.1]
    return want, (lambda: None), dict(turn=112, height=6)


def pull_through(body):
    """Hinged, the rope between the legs from a pulley behind."""
    lean = body.go(2, 59)
    want = dict(pelvis=turn(X, lean + 3), chest=turn(X, lean - 3), head=turn(X, lean / 2))
    want["hip"] = body.go([0, 9.0, 0], [0, 7.4, -2.4])
    feet(want, 1.9, 0, 18)
    rope = body.go([0, 8.0, 1.5], [0, 5.4, -1.0], via=[0, 6.6, 0.8])
    grips(body, want, rope, 0.5, [1, 0.2, 0.4])
    low_at = [0, 1.6, -9.0]

    def cable():
        gear.cylinder(rope - X * 0.9, rope + X * 0.9, 0.14, "rubber")
        gear.cable(rope, low_at)
        gear.pulley(low_at)
        gear.post(0, -9.6, 13.6)

    return want, cable, dict(turn=112, height=6)


def swing(body):
    """The top of a kettlebell swing."""
    want = standing(wide=1.8, out=18, hip=9.1)
    lean = body.go(58, 0)
    want.update(pelvis=turn(X, lean), chest=turn(X, lean * 0.95), head=turn(X, lean * 0.6))
    want["hip"] = body.go([0, 7.6, -2.2], [0, 9.1, 0])
    at = body.go([0, 6.2, -1.2], [0, 13.0, 6.0], via=[0, 8.6, 4.6])
    grips(body, want, at, 0.42, [1, -0.4, 0])
    bell = partial(gear.kettlebell, at, body.aim([0, -0.7, -1], [0, -0.1, 1]))
    return want, bell, dict(turn=108, height=5)


def cable_kickback(body):
    want = standing(lean=24)
    want["hip"] = [0, 9.1, -0.6]
    foot(want, "R", [-0.6, 0.74, 0], [0, 0.1, 1])
    toe = body.go([0, -0.2, 1], [0, -0.8, 0.2])
    place = body.go([0.8, 1.6, 0.8], [0.8, 3.3, -5.6])
    foot(want, "L", place, [0, -0.4, 1], toe, [0, toe[2], -toe[1]])
    grips(body, want, [0, 11.6, 4.6], 1.6, [1, -0.6, 0])
    low_at = [0.8, 1.0, 5.4]

    def things():
        gear.cylinder([-2.4, 11.6, 4.6], [2.4, 11.6, 4.6], 0.17)
        gear.cable(np.array(want["footL"]) + [0, 0.1, 0.5], low_at)
        gear.pulley(low_at)
        gear.post(0, 6.0, 15.6)

    return want, things, dict(turn=98, height=5)


def back_extension(body, glutes=False):
    """On a 45 degree bench, the body hanging over the pad."""
    lean = body.go(38, 96 if glutes else 84)
    want = dict(pelvis=turn(X, lean * 0.8), chest=turn(X, lean), head=turn(X, lean * 0.8))
    want["hip"] = [0, 7.2, 0]
    way = unit([0, -0.86, -0.62])
    for side, s in SIDES:
        place = np.array([s * 0.9, 7.2, 0]) + way * 8.5
        foot(want, side, place, [0, 0.2, 1], [0, -0.45, 0.8], [0, 0.8, 0.5])
    arms(body, want, [0.45, -0.75, 0.5], [-0.75, 0.55, 0.35])
    turned = np.stack([X, -way, unit([0, -0.62, 0.86])], 1)

    def things():
        at = np.array([0, 7.2, 0]) + way * 1.7 + turned[:, 2] * 1.45
        gear.box(at, (2.8, 2.6, 0.7), turned=turned, bevel=0.2)
        gear.box((0, at[1] / 2, at[2] + 0.4), (0.6, at[1], 0.7), "frame", bevel=0.1)
        gear.box((0, 0.16, -1.8), (0.7, 0.32, 8.4), "frame", bevel=0.1)
        heel = np.array([0, 7.2, 0]) + way * 7.4 - turned[:, 2] * 0.95
        gear.cylinder(heel - X * 1.9, heel + X * 1.9, 0.42, "pad", 0.1)

    return want, things, dict(turn=126, height=6 if glutes else 26)


def nordic(body):
    """Kneeling, the body falling forward in one line."""
    lean = body.go(3, 42)
    want = dict(pelvis=turn(X, lean), chest=turn(X, lean - 2), head=turn(X, lean - 10))
    way = turn(X, lean) @ Y
    want["hip"] = np.array([0, 0.6, 0]) + way * 4.2
    for side, s in SIDES:
        foot(want, side, [s * 0.9, 0.75, -4.4], [0, -1, 0.7], [0, -0.7, -0.7], [0, -0.7, 0.7])
    arms(body, want, [0.2, -0.45, 1], [-0.2, 0.55, 0.8])

    def things():
        gear.mat((0, -1.4), (4.6, 9.0))
        gear.cylinder((-1.9, 1.55, -4.2), (1.9, 1.55, -4.2), 0.45, "pad", 0.1)

    return want, things, dict(turn=74, height=6)


def reverse_nordic(body):
    lean = body.go(-2, -38)
    want = dict(pelvis=turn(X, lean), chest=turn(X, lean + 2), head=turn(X, lean + 14))
    want["hip"] = np.array([0, 0.6, 0]) + turn(X, lean) @ Y * 4.2
    for side, s in SIDES:
        foot(want, side, [s * 0.9, 0.5, -4.4], [0, -0.4, 1], [0, -0.15, -1], [0, -1, 0.15])
    arms(body, want, [0.3, -0.6, 0.75], [-0.75, 0.55, 0.35])
    return want, partial(gear.mat, (0, -1.8), (4.6, 9.0)), dict(turn=66, height=7)


def sissy_squat(body):
    lean = body.go(-3, -34)
    want = dict(pelvis=turn(X, lean), chest=turn(X, lean), head=turn(X, lean * 0.6))
    want["hip"] = body.go([0, 10.0, -0.1], [0, 6.6, 0.4])
    for side, s in SIDES:
        foot(want, side, [s * 0.8, 1.9, -0.6], [0, 0.1, 1], [0, -0.75, 0.66], [0, 0.66, 0.75])
    arms(body, want, [0.3, -0.6, 0.75], [-0.75, 0.55, 0.35])
    return want, (lambda: None), dict(turn=66, height=5)


BACK = dict(front="R", turned=-62, step="back")
POSES = {
    "barbell-back-squat": squat,
    "smith-machine-squat": partial(squat, load="smith", turned=36),
    "barbell-front-squat": front_squat,
    "goblet-squat": goblet_squat,
    "bodyweight-squat": free_squat,
    "squat-pulse": partial(free_squat, hip=(5.2, -2.6), lean=(36, 24), top=(6.9, -2.2)),
    "deep-squat": partial(free_squat, hip=(3.3, -1.9), lean=(30, 18), wide=2.0),
    "heel-elevated-squat": partial(free_squat, heels=0.55, hip=(4.6, -1.7), lean=(22, 12)),
    "bench-squat": partial(free_squat, bench=True),
    "dumbbell-sumo-squat": sumo_squat,
    "pistol-squat": pistol,
    "wall-sit": wall_sit,
    "sissy-squat": sissy_squat,
    "lateral-lunge": side_lunge,
    "cossack-squat": partial(side_lunge, floor_sit=True),
    "walking-lunge": partial(lunging, step="front"),
    "forward-lunge": partial(lunging, load=None, step="front"),
    "reverse-lunge": partial(lunging, load=None, **BACK),
    "dumbbell-reverse-lunge": partial(lunging, **BACK),
    "split-squat": partial(lunging, load=None, drop=5.6, lean=2),
    "bulgarian-split-squat": partial(lunging, rear=3.6, behind=-5.2, drop=5.0, lean=14),
    "bodyweight-bulgarian-split-squat": partial(
        lunging, load=None, rear=3.6, behind=-5.2, drop=5.0, lean=10
    ),
    "smith-machine-reverse-lunge": partial(lunging, load="smith", turned=48, step="back"),
    "smith-machine-bulgarian-split-squat": partial(
        lunging, load="smith", rear=3.6, behind=-5.2, drop=5.0, turned=48
    ),
    "dumbbell-step-up": step_up,
    "leg-press": leg_press,
    "leg-press-calf-raise": partial(leg_press, far=8.2, calves=True),
    "hack-squat": hack_squat,
    "leg-extension": leg_extension,
    "seated-leg-curl": seated_leg_curl,
    "lying-leg-curl": lying_leg_curl,
    "nordic-hamstring-curl": nordic,
    "reverse-nordic-curl": reverse_nordic,
    "sliding-hamstring-curl": partial(glute_bridge, sliding=True),
    "bodyweight-single-leg-rdl": partial(single_leg_rdl, load=False),
    "single-leg-romanian-deadlift": single_leg_rdl,
    "bodyweight-good-morning": good_morning,
    "cable-pull-through": pull_through,
    "kettlebell-swing": swing,
    "back-extension": back_extension,
    "glute-focused-back-extension": partial(back_extension, glutes=True),
    "barbell-hip-thrust": hip_thrust,
    "smith-machine-hip-thrust": partial(hip_thrust, load="smith"),
    "dumbbell-hip-thrust": partial(hip_thrust, load="dumbbell", turned=64),
    "single-leg-hip-thrust": partial(hip_thrust, load="none", single=True),
    "glute-bridge": glute_bridge,
    "single-leg-glute-bridge": partial(glute_bridge, single=True),
    "frog-pump": partial(glute_bridge, frog=True),
    "cable-glute-kickback": cable_kickback,
    "hip-abduction-machine": hip_machine,
    "hip-adduction-machine": partial(hip_machine, out=False),
    "standing-calf-raise": calf_raise,
    "single-leg-calf-raise": partial(calf_raise, single=True),
    "smith-machine-calf-raise": partial(calf_raise, load="smith"),
    "seated-calf-raise": seated_calf_raise,
    "tibialis-raise": tibialis_raise,
}
