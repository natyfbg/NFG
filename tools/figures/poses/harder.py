"""The step up from the others: weight on a belt, one leg, a barbell instead of dumbbells."""

from functools import partial

import gear
import numpy as np
from poses.arms import bodyweight_extension, incline_curl, overhead_extension
from poses.back import BAR, deadlift, pull_up
from poses.chest import bench_dip, dip, press, push_up
from poses.floor import jump, leg_raise, plank, side_plank
from poses.legs import calf_raise, glute_bridge, hip_thrust, low, lunging, pistol
from poses.shoulders import overhead
from rig import X, Y, Z, hand, turn, unit
from stance import (
    ANKLE,
    SIDES,
    arm,
    arms,
    bells,
    feet,
    foot,
    grip,
    grips,
    lunge,
    middle,
    standing,
    together,
)


def on_shoulders(body, want, plate=2.1, half=6.0):
    """A barbell across the upper back, both hands on it."""
    body.place(want)
    bar = body.where("spine01", [0, 6.02, -0.98])
    grips(body, want, bar, 2.75, [0.3, -1, -0.35])
    return partial(gear.barbell, bar, plate, half)


def belt(body):
    """The points of a belt around the hips of someone standing, from the front."""
    hips = body.rest("upperleg01.L") * [0, 1, 1]
    skin = body.matrix @ body.points
    near = skin[(np.abs(skin[:, 1] - hips[1] - 1.05) < 0.25) & (np.abs(skin[:, 0]) < 2.4)]
    center = near.mean(0)
    ring = []
    for a in np.radians(np.arange(0, 361, 15)):
        way = np.array([np.sin(a), 0, np.cos(a)])
        ring.append(center + way * ((near - center) @ way).max() * 0.98)
    return ring


def on_a_belt(pose, down=4.4, forward=0.5, turned=None, **how):
    """A plate hanging in front of the legs."""

    def weighted(body):
        want, things, camera = pose(body, **how)
        body.place(want)
        around = [body.where("pelvis.L", p) for p in belt(body)]
        front = around[0]
        plate = front + [0, -down, forward]

        def load():
            gear.tube(around, 0.15, "rubber")
            for i in (3, -4):
                gear.tube([around[i], plate + Y * 1.2], 0.09, "steel")
            gear.cylinder(plate - Z * 0.25, plate + Z * 0.25, 1.45, "rubber", 0.08)

        return want, together(things, load), camera if turned is None else dict(camera, turn=turned)

    return weighted


# --- Pushing ---------------------------------------------------------------------------------


def one_arm_push_up(body):
    want, things, camera = push_up(body, low=3.2, start=5.5, camera=(-38, 10))
    want["handL"], want["elbowL"] = [0.9, 0.45, 4.2], [1, 0.5, -0.9]
    want["palmL"] = hand("L", [0.1, 0, 1], [0, -1, 0])
    want["chest"] = turn(Z, body.go(0, 5)) @ want["chest"]
    for side, s in SIDES:
        want["foot" + side] = np.multiply(want["foot" + side], [0, 1, 1]) + [s * 2.5, 0, 0]
    body.place(want)
    want["handR"] = body.where("spine04", [-0.5, 1.2, -1.35])
    want["elbowR"] = [-1, 0.5, 0]
    want["palmR"] = hand("R", [1, 0.1, 0.3], [0, 1, 0])
    return want, things, camera


def typewriter_push_up(body):
    """Low the whole time, from one hand to the other."""
    want, things, camera = push_up(body, low=2.5, start=2.5, wide=4.7, top=5.4)
    way = float(body.go(1, -1))
    want["hip"] = want["hip"] + [2.0 * way, 0, 0]
    for side, s in SIDES:
        want["elbow" + side] = [s * 0.5, 0.8, -1]
        want["palm" + side] = hand(side, [s * 0.7, 0, 1], [0, -1, 0])
    wide = partial(gear.mat, (0, -1.6), (12.6, 17.0))
    return want, wide, dict(camera, turn=16, height=16)


def half_kneeling_press(body):
    want = lunge(front="R", drop=4.95, lean=0, ahead=3.0, behind=-3.4)
    body.place(want)
    place = body.joint("shoulder", "L") + body.go([0.9, 0.6, 1.0], [0.25, 5.1, 0.3])
    grip(body, want, "L", place, body.go([-0.5, 0, 1], [-1, 0, 0.3]), [1, -1, 0.35])
    want["handR"] = body.joint("knee", "R") + [0.1, 1.05, -0.75]
    want["elbowR"], want["palmR"] = [-1, -0.2, -0.6], hand("R", [0.1, -0.25, 1], [0, -1, -0.25])
    return want, bells(want, "L"), dict(turn=26, height=4)


def bottoms_up_press(body):
    want = standing(chest=turn(X, -3))
    body.place(want)
    place = body.joint("shoulder", "L") + body.go([0.8, 0.7, 1.2], [0.3, 4.9, 0.4])
    grip(body, want, "L", place, [-1, 0, 0.35], [1, -1, 0.35])
    arm(body, want, "R", [-0.75, -0.75, 0.1], [-0.9, -0.1, 0.25])
    bell = partial(gear.kettlebell, want["fistL"], (0, 1, 0))
    return want, bell, dict(turn=14, height=3)


def push_press(body):
    """The knees give, then the bar goes up."""
    want, things, camera = overhead(body)
    dip = max(0.0, 1 - 2 * float(body.t))
    want["hip"] = [0, 9.2 - 0.9 * dip, -0.25 * dip]
    out = np.sin(np.radians(20))
    feet(want, 1.35, -0.1, 14, knee=[out, 0, 1])
    # the bar goes with the body
    body.place(want)
    over = (body.joint("shoulder", "L") + body.joint("shoulder", "R")) / 2
    over = over + body.go([0, 1.0, 1.25], [0, 5.0, 0.35], via=[0, 2.4, 1.05])
    grips(body, want, over, 2.7, [1, -1, 0.35])
    return want, partial(gear.barbell, over, 1.9, 5.8), dict(turn=20, height=2)


def z_press(body):
    """Overhead from the floor, the legs straight."""
    want = dict(pelvis=turn(X, -5), chest=turn(X, -2), head=np.eye(3), hip=[0, 1.05, 0])
    for side, s in SIDES:
        foot(want, side, [s * 4.1, 0.9, 7.6], [s * 0.3, 1, 0.2], [s * 0.2, 1, 0.15], [s, 0, -1])
        want["sole" + side] = np.cross(want["toe" + side], X)
    body.place(want)
    over = (body.joint("shoulder", "L") + body.joint("shoulder", "R")) / 2
    over = over + body.go([0, 1.0, 1.25], [0, 5.0, 0.35], via=[0, 3.0, 1.05])
    grips(body, want, over, 2.7, [1, -1, 0.35])
    mat = partial(gear.mat, (0, 2.6), (12.0, 13.0))
    return want, together(partial(gear.barbell, over, 1.6, 5.4), mat), dict(turn=22, height=8)


def thruster(body):
    """From overhead down into a squat."""
    want = low(body, hip=(4.8, -2.0), lean=(28, 16))
    for side, s in SIDES:
        place = body.joint("shoulder", side)
        place = place + body.go([s * 0.4, 5.0, 0.3], [s * 0.35, 0.75, 1.35], via=[s * 0.9, 3.0, 1])
        way = body.go([-s, 0, 0.3], [-0.45 * s, 0, 1])
        grip(body, want, side, place, way, [s * 0.8, -1, 0.5])
    return want, bells(want), dict(turn=36, height=4)


# --- Pulling ---------------------------------------------------------------------------------


def l_sit_pull_up(body):
    want, bar, camera = pull_up(body, wide=2.9, hip=10.6)
    want["pelvis"] = turn(X, -8)
    hip = want["hip"]
    for side, s in SIDES:
        place = [s * 0.45, hip[1] + 0.3, hip[2] + 8.3]
        foot(want, side, place, [0, 1, 0], [0, 0.45, 0.9], [0, 0.9, -0.45])
    return want, bar, dict(turn=128, height=6)


def chest_to_bar(body):
    want, bar, camera = pull_up(body, wide=3.3, hip=12.0)
    up = (want["hip"][1] - 7.0) / 5.0
    want.update(pelvis=turn(X, -6 * up), chest=turn(X, -24 * up), head=turn(X, -14 * up))
    want["hip"] = [0, want["hip"][1], -0.4 + 0.3 * up]
    grips(body, want, BAR, 3.3, [0.8, -1, -0.5])
    return want, bar, dict(camera, turn=152)


def muscle_up(body):
    """From hanging to straight arms over the bar."""
    lean = body.go(0, 14, via=16)
    want = dict(pelvis=turn(X, lean * 0.7), chest=turn(X, lean), head=turn(X, 4))
    want["hip"] = hip = body.go([0, 7.0, -0.2], [0, 18.3, -1.35], via=[0, 13.4, -1.7])
    elbow = body.go([0.8, -1, -0.1], [0.5, 0.3, -1], via=[0.7, 0.0, -1])
    grips(body, want, BAR, 2.35, elbow)
    for side, s in SIDES:
        place = np.add(hip, [s * 0.45, -8.3, body.go(-1.4, -0.7)])
        foot(want, side, place, [0, 0, 1], [0, -0.85, 0.4], [0, 0.4, 0.85])
    bar = partial(gear.cylinder, BAR - X * 5.4, BAR + X * 5.4, 0.17)
    return want, bar, dict(turn=150, height=2)


def tuck_front_lever(body):
    want = dict(pelvis=turn(X, -98), chest=turn(X, -88), head=turn(X, -70))
    want["hip"] = [0, 11.5, 2.6]
    grips(body, want, BAR, 2.0, [1, 0, -0.3])
    for side, s in SIDES:
        foot(want, side, [s * 0.5, 12.6, 3.4], [0, 1, -0.75], [0, 0.35, 1], [0, 1, -0.35])
    bar = partial(gear.cylinder, BAR - X * 4.4, BAR + X * 4.4, 0.17)
    return want, bar, dict(turn=128, height=-5)


def pendlay_row(body):
    want = dict(pelvis=turn(X, 80), chest=turn(X, 76), head=turn(X, 52), hip=[0, 7.2, -2.3])
    feet(want, 1.3, 0, 10)
    body.place(want)
    bar = body.go([0, 2.15, 1.7], body.where("spine03", [0, 3.0, 1.95]))
    grips(body, want, bar, 2.6, [0.5, 1, -0.4])
    return want, partial(gear.barbell, bar, 2.1, 5.8), dict(turn=140, height=12)


def deficit_deadlift(body, up=0.8):
    want, _, camera = deadlift(body, (6.0, -2.5), (72, 67), (2.75, 0.95))
    step = lambda s: np.add(s, [0, up, 0])  # noqa: E731
    want["hip"] = step(want["hip"])
    for side in "LR":
        want["foot" + side] = step(want["foot" + side])
    bar = np.array([0, *body.go([7.9 + up, 1.35], [2.75, 0.95])])
    grips(body, want, bar, 1.95, [0.4, 0, -1])
    block = partial(gear.box, (0, up / 2, 0.2), (5.2, up, 4.4), "frame", bevel=0.1)
    return want, together(partial(gear.barbell, bar, 2.1, 6.0), block), dict(camera, turn=136)


def snatch_deadlift(body):
    want, _, camera = deadlift(body, (5.9, -2.4), (68, 62), (3.3, 0.95))
    bar = np.array([0, *body.go([8.9, 1.35], [3.3, 0.95])])
    grips(body, want, bar, 4.1, [0.6, 0, -1])
    return want, partial(gear.barbell, bar, 2.1, 6.4), dict(camera, turn=140, height=6)


def sumo_deadlift(body):
    want = low(body, hip=(5.7, -1.5), lean=(50, 42), wide=3.3, out=42)
    bar = body.go([0, 7.7, 1.2], [0, 3.1, 0.75])
    grips(body, want, bar, 1.0, [0.4, 0, -1])
    return want, partial(gear.barbell, bar, 2.1, 6.2), dict(turn=24, height=6)


def power_clean(body):
    """From the floor to the front of the shoulders."""
    lean = body.go([64, 58], [14, 6], via=[8, 6])
    want = dict(pelvis=turn(X, lean[0]), chest=turn(X, lean[1]), head=turn(X, lean[1] / 2))
    want["hip"] = body.go([0, 6.1, -2.3], [0, 7.1, -1.2], via=[0, 9.4, -0.3])
    feet(want, 1.5, 0, 14)
    body.place(want)
    rack = body.where("spine01", [0, 6.05, 1.35])
    if body.t > 0.95:
        for side, s in SIDES:
            want["hand" + side] = rack + [s * 2.35, -0.1, 0.55]
            want["palm" + side] = hand(side, [0, 0.55, -1], [0, 1, 0.55])
            want["elbow" + side] = [s * 0.6, -0.35, 1]
        want["grip"], bar = 50, rack
    else:
        bar = body.go([0, 2.4, 0.95], rack, via=[0, 9.6, 1.5])
        elbow = body.go([0.4, 0, -1], [1, -0.3, 0.8], via=[1, 0.7, -0.1])
        grips(body, want, bar, 2.2, elbow)
    return want, partial(gear.barbell, bar, 2.1, 6.0), dict(turn=36, height=3)


# --- Arms ------------------------------------------------------------------------------------


def drag_curl(body):
    """The bar stays on the body and the elbows go back."""
    want = standing(chest=turn(X, -3))
    bar = body.go([0, 7.7, 1.55], [0, 10.9, 1.85], via=[0, 9.3, 1.75])
    grips(body, want, bar, 1.75, [0.25, -0.35, -1], under=True)
    return want, partial(gear.barbell, bar, 1.2, 5.2), dict(turn=44, height=8, above=4.8, to=1.3)


def incline_hammer(body):
    want, bench, camera = incline_curl(body)
    up, down = unit([0.05, 0.55, 0.8]), unit([0.05, -1, 0.15])
    for side, s, way in (("R", -1, (down, up)), ("L", 1, (up, down))):
        fore = body.aim(*way) * [s, 1, 1]
        arm(body, want, side, [s * 0.25, -1, -0.1], fore, [0, fore[2], -fore[1]])
    return want, bench, camera


def ez_overhead(body):
    want, _, camera = overhead_extension(body)
    return want, partial(gear.ez_bar, middle(want)), dict(camera, turn=40, height=6)


def weighted_bench_dip(body):
    want, box, camera = bench_dip(body)
    body.place(want)
    hip, knee = ((body.joint(j, "L") + body.joint(j, "R")) / 2 for j in ("hip", "knee"))
    way = unit(knee - hip)
    up = np.cross(way, X)
    up = up * np.sign(up[1])
    at = hip + (knee - hip) * 0.48 + up * 0.95
    plate = partial(gear.cylinder, at, at + up * 0.45, 1.6, "rubber", 0.08)
    return want, together(box, plate), camera


def one_arm_hang(body):
    want = dict(pelvis=turn(Z, 3), chest=turn(Z, 6), head=turn(Z, -4), hip=[-1.0, 6.55, 0])
    grip(body, want, "L", BAR + X * 0.9, -X, [1, 0, -0.3])
    arm(body, want, "R", [-0.32, -1, 0], [-0.1, -1, 0.15])
    for side, s in SIDES:
        place = [-1.15 + s * 0.45, -1.7, -0.7]
        foot(want, side, place, [0, 0, 1], [0, -0.8, 0.3], [0, 0.3, 0.8])
    bar = partial(gear.cylinder, BAR - X * 5.0, BAR + X * 5.0, 0.17)
    return want, bar, dict(turn=166)


# --- Core ------------------------------------------------------------------------------------


def standing_rollout(body):
    want = dict(pelvis=turn(X, body.go(118, 80)), chest=turn(X, body.go(150, 88)))
    want["head"] = turn(X, body.go(160, 78))
    want["hip"] = body.go([0, 8.6, -6.3], [0, 3.6, -0.6], via=[0, 7.0, -3.0])
    wheel = body.go([0, 0.95, -1.5], [0, 0.95, 10.0])
    for side, s in SIDES:
        grip(body, want, side, wheel + X * s * 1.0, X * -s, [s * 0.8, 0.6, -0.2])
        toe = body.aim([0, 0, 1], [0, -0.8, 0.6])
        place = body.go([s * 0.8, 0.74, -8.2], [s * 0.8, 1.45, -8.6])
        foot(want, side, place, [0, -0.3, 1], toe, [0, toe[2], -toe[1]])

    def things():
        gear.cylinder(wheel - 1.7 * X, wheel + 1.7 * X, 0.17)
        gear.cylinder(wheel - 0.33 * X, wheel + 0.33 * X, 0.95, "rubber", 0.12)

    return want, things, dict(turn=48, height=6)


def windshield_wiper(body):
    """The legs up at the bar, from one side to the other."""
    a = np.radians(float(body.go(-62, 62)))
    want = dict(pelvis=turn(Z, -np.degrees(a) * 0.5) @ turn(X, -66), chest=turn(X, -34))
    want["head"], want["hip"] = turn(X, -8), np.array([-0.5 * np.sin(a), 8.7, 1.9])
    grips(body, want, [0, 17.8, 0.2], 2.6, [1, 0, 0.2])
    way = unit([np.sin(a), np.cos(a) * 0.9, 0.42])
    for side, s in SIDES:
        place = want["hip"] + way * 8.35 + np.array([np.cos(a), -np.sin(a), 0]) * s * 0.45
        toe = unit(way + [0, 0, 0.3])
        foot(want, side, place, [0, 0, 1], toe, unit(np.cross(toe, np.cross([0, 0, 1], toe))))
        want["sole" + side] = -want["sole" + side]
    bar = partial(gear.cylinder, [-5.0, 17.8, 0.2], [5.0, 17.8, 0.2], 0.17)
    return want, bar, dict(turn=8, height=2)


def oblique_knee_raise(body):
    want, bar, camera = leg_raise(body, "bent")
    way = float(body.go(0, 1))
    want["pelvis"] = turn(Y, 40 * way) @ turn(Z, 10 * way) @ turn(X, -24 * way)
    for side, s in SIDES:
        place, knee = np.asarray(want["foot" + side], float), want["knee" + side]
        want["foot" + side] = place + np.array([2.6, 0.5, -0.9]) * way
        want["knee" + side] = np.add(knee, [0.75 * way, 0, 0])
        want["toe" + side] = unit(turn(Y, 40 * way) @ want["toe" + side])
        want["sole" + side] = turn(Y, 40 * way) @ want["sole" + side]
    return want, bar, dict(turn=14, height=2)


def weighted_plank(body):
    want, mat, camera = plank(body)
    body.place(want)
    back = body.where("spine02", [0, 3.7, -0.8])
    out = turn(X, 84) @ -Z
    plate = partial(gear.cylinder, back, back + out * 0.45, 1.5, "rubber", 0.08)
    return want, together(mat, plate), dict(camera, turn=42, height=14)


def long_plank(body):
    want, mat, camera = plank(body)
    want.update(hip=[0, 2.75, 0], pelvis=turn(X, 85), chest=turn(X, 85))
    for side, s in SIDES:
        want["hand" + side] = [s * 0.95, 0.5, 9.3]
    mat = partial(gear.mat, (0, 0.6), (5.0, 21.0))
    return want, mat, dict(camera, turn=58, height=8)


def star_plank(body):
    want, mat, camera = side_plank(body)
    foot(want, "R", [-7.2, 6.4, 0], [0, 0, 1], [0, 0, 1], [0.6, 0.9, 0])
    return want, mat, camera


# --- Legs ------------------------------------------------------------------------------------


def zercher_squat(body):
    """The bar in the bend of the elbows."""
    want = low(body, hip=(4.7, -1.8), lean=(26, 15))
    arms(body, want, [0.16, -0.95, 0.75], [-0.28, 0.8, 0.6], [-1, 0.1, 0.2])
    want["grip"] = 78
    elbow = (body.joint("elbow", "L") + body.joint("elbow", "R")) / 2
    bar = elbow + [0, 0.62, 0.32]
    return want, partial(gear.barbell, bar, 2.1, 6.0), dict(turn=40, height=3)


def overhead_squat(body):
    want = low(body, hip=(4.6, -1.9), lean=(30, 16))
    over = (body.joint("shoulder", "L") + body.joint("shoulder", "R")) / 2
    over = over * [0, 1, 0] + [0, body.go(4.9, 4.75), body.go(0.1, -0.1)]
    grips(body, want, over, 3.6, [1, -0.6, -0.5])
    return want, partial(gear.barbell, over, 1.9, 6.2), dict(turn=34, height=3)


def barbell_lunge(body, turned=48, **how):
    want, things, camera = lunging(body, load=None, turned=turned, **how)
    return want, together(on_shoulders(body, want, 1.9), things), camera


def box_pistol(body):
    want, _, camera = pistol(body)
    want["hip"] = body.go([0, 9.1, -0.1], [0, 5.15, -2.6])
    foot(want, "L", body.go([0.7, 1.9, 4.2], [0.7, 3.0, 5.6]), body.go([0, 0.6, 1], [0, 1, 0.1]))
    toe = body.go([0, 0.5, 1], [0, 1, 0.45])
    want["toeL"], want["soleL"] = unit(toe), np.cross(unit(toe), X)
    pad = partial(gear.box, (0, 3.85, -3.2), (5.0, 0.7, 2.8), bevel=0.2)
    legs = partial(gear.box, (0, 1.75, -3.2), (4.2, 3.5, 2.0), "frame", bevel=0.1)
    return want, together(pad, legs), camera


def shrimp_squat(body):
    """On the right leg, the left foot held behind."""
    lean = body.go(6, 34)
    want = dict(pelvis=turn(X, lean + 4), chest=turn(X, lean), head=turn(X, lean * 0.3))
    want["hip"] = body.go([0, 9.1, 0], [0, 4.75, -1.2])
    foot(want, "R", [-0.55, ANKLE, 0.9], [-0.05, 0.2, 1])
    held = body.go([0.75, 5.9, -2.9], [0.75, 4.5, -3.55])
    toe = body.aim([0, -0.2, -1], [0, 0.75, -0.7])
    foot(want, "L", held, body.go([0, -0.6, 1], [0, -1, 0.35]), toe, np.cross(toe, X))
    body.place(want)
    want["handL"] = np.add(held, [0.3, 0.75, 0.1])
    want["elbowL"] = [1, 0.4, -0.3]
    want["palmL"] = hand("L", [-0.5, -0.8, -0.2], [-0.8, 0.5, 0])
    arm(body, want, "R", body.aim([-0.2, -0.5, 1], [-0.1, 0, 1]), [0.1, 0.05, 1])
    return want, (lambda: None), dict(turn=62, height=5)


def bar_good_morning(body):
    lean = body.go(4, 62)
    want = dict(pelvis=turn(X, lean + 2), chest=turn(X, lean - 2), head=turn(X, lean * 0.62))
    want["hip"] = body.go([0, 9.2, -0.2], [0, 8.0, -2.4])
    feet(want, 1.2, 0, 8)
    return want, on_shoulders(body, want, 1.7, 5.8), dict(turn=144, height=6)


def one_leg_slide(body):
    want, mat, camera = glute_bridge(body, sliding=True)
    foot(want, "R", [-1.0, 7.4, 6.2], [0, 1, 0.3], [0, 0.9, 0.4], [0, 0.4, -0.9])
    return want, mat, dict(camera, turn=66)


def bar_bridge(body):
    want, mat, camera = glute_bridge(body)
    want["hip"][1] = float(body.go(1.5, 3.7))
    body.place(want)
    bar = body.where("pelvis.L", body.rest("upperleg01.L")) * [0, 1, 1] + [0, 1.25, -0.2]
    grips(body, want, bar, 2.2, [1, -0.2, -0.6])
    return want, together(partial(gear.barbell, bar, 1.7, 5.6), mat), dict(turn=36, height=12)


def curtsy_lunge(body):
    """The back foot crosses behind the other leg."""
    want = lunge(front="L", drop=5.4, lean=12, ahead=1.6, behind=-3.4)
    go = body.go
    want["hip"] = go([0, 9.2, 0.6], [0.5, 5.6, -0.6])
    lean = go(2, 14)
    want.update(pelvis=turn(X, lean * 0.6), chest=turn(X, lean), head=turn(X, lean * 0.3))
    place = go([-0.85, ANKLE, 1.6], [2.7, 1.6, -3.3], via=[-0.4, 2.0, -1.0])
    toe = body.aim([0, 0, 1], [0.25, -0.75, 0.6])
    foot(want, "R", place, go([0, 0, 1], [-0.35, -1, 0.7]), toe, [0, toe[2], -toe[1]])
    arms(body, want, [0.2, -1, 0], [0.06, -1, 0.12], [0, 0, 1])
    return want, bells(want), dict(turn=22, height=5)


def weighted_calf(body):
    want, step, camera = calf_raise(body, single=True)
    arm(body, want, "L", [0.2, -1, -0.02], [0.06, -1, 0.12], Z)
    arm(body, want, "R", [-0.75, -0.7, 0.1], [-0.6, 0.12, 0.6])
    want["palmR"] = hand("R", [-0.2, 0.3, 1], [-1, 0, 0])
    at = np.asarray(want["handR"], float)
    want["grip"] = 60
    pole = partial(
        gear.box, (at[0] - 0.55, 7.5, at[2] + 0.75), (0.5, 15.0, 0.5), "frame", bevel=0.1
    )
    foot_ = partial(gear.box, (at[0] - 0.55, 0.16, at[2] + 0.75), (1.8, 0.32, 1.8), "frame")
    for key in ("fistR",):
        want.pop(key, None)
    return want, together(step, bells(want, "L"), pole, foot_), camera


def pogo(body, single=False):
    """Quick jumps from the ankles."""
    up = float(body.go(0, 1.7))
    want = standing(hip=9.35 + up + body.go(0, 0.55), wide=0.9)
    toe = body.aim([0, -0.05, 1], [0, -0.85, 0.5])
    for side, s in SIDES:
        place = [s * 0.85, body.go(0.85, 2.0) + up * 0.75, -0.2]
        foot(want, side, place, [0, 0, 1], toe, [0, toe[2], -toe[1]])
    if single:
        foot(want, "R", [-0.8, 4.4 + up, -2.6], [0, 0.1, 1], [0, -0.85, -0.2], [0, -0.2, 0.85])
    arms(body, want, [0.35, -1, body.go(-0.35, 0.05)], body.aim([-0.1, -0.2, 1], [0, 0.1, 1]), Y)
    for key in ("fistL", "fistR"):
        want.pop(key, None)
    want["grip"] = 60
    return want, (lambda: None), dict(turn=132 if not single else 126, height=3)


def double_under(body):
    """The rope goes round twice for every jump."""
    once = 2 * np.pi * body.t
    up = 1.15 * (np.cos(once) + 1) / 2
    want = standing(hip=9.35 + up, wide=0.5)
    for side, s in SIDES:
        place = [s * 0.5, 1.3 + up, -0.2]
        foot(want, side, place, [0, 0, 1], [0, -0.75, 0.66], [0, 0.66, 0.75])
    arms(body, want, [0.25, -1, -0.15], [0.6, -0.3, 0.75], [0.8, 0, -0.5])

    def things():
        for behind in (0, np.pi) if body.t > 0.999 else (0,):  # the picture shows both turns
            spots = []
            for i in range(33):
                a = np.pi * (i / 32)
                x, y, z = want["fistL"]
                far = np.sin(a) * (y - 0.2 if behind == 0 else 9.2)
                way = 2 * once + behind
                spots.append([np.cos(a) * x, y - far * np.cos(way), z - far * np.sin(way)])
            gear.tube([want["fistL"], *spots[1:-1], want["fistR"]], 0.1, "rubber")

    return want, things, dict(turn=14, height=3)


def tuck_jump(body):
    lean = body.go(38, 10)
    want = dict(pelvis=turn(X, body.go(38, -14)), chest=turn(X, lean), head=turn(X, 4))
    want["hip"] = body.go([0, 5.4, -2.2], [0, 11.0, 0], via=[0, 9.4, -0.6])
    toe = body.aim([0, 0, 1], [0, -0.55, 0.85])
    for side, s in SIDES:
        place = body.go([s * 1.1, 0.8, -0.3], [s * 0.9, 7.3, 2.0], via=[s * 1.0, 2.4, -0.4])
        foot(want, side, place, [s * 0.12, body.go(0.4, 1.4), 1], toe, [0, toe[2], -toe[1]])
    upper = body.aim([0.2, -0.6, -1], [0.3, -0.35, 1])
    arms(body, want, upper, body.aim([0.05, -1, -0.3], [-0.15, 0.25, 1]), Y)
    for key in ("fistL", "fistR"):
        want.pop(key, None)
    want["grip"] = 70
    return want, (lambda: None), dict(turn=58, height=3)


def depth_jump(body):
    want, _, camera = jump(body)
    box = partial(gear.box, (0, 1.6, -5.6), (5.4, 3.2, 3.4), "frame", bevel=0.15)
    return want, box, dict(turn=58, height=4)


# --- Mobility --------------------------------------------------------------------------------


def couch_stretch(body):
    want = lunge(lean=0, drop=5.3, ahead=3.8, behind=-3.4)
    foot(want, "R", [-0.85, 4.35, -4.55], [0, -1, 0.2], [0, 0.95, -0.35], [0, -0.35, -0.95])
    want["hip"] = [0, 4.75, -1.0]
    arms(body, want, [0.3, -0.75, 0.8], [-0.6, -0.55, 0.55])
    couch = together(
        partial(gear.box, (0, 1.9, -6.6), (7.9, 3.8, 2.6), "pad", bevel=0.35),
        partial(gear.box, (0, 3.6, -8.4), (8.0, 7.2, 1.5), "pad", bevel=0.35),
    )
    mat = partial(gear.mat, (0, 0.2), (4.6, 10.0))
    return want, together(couch, mat), dict(turn=66, height=7)


def jefferson_curl(body, up=1.8):
    """Rolling down, one part of the back after the other."""
    want = dict(pelvis=turn(X, body.go(0, 44)), chest=turn(X, body.go(0, 126)))
    want["head"] = turn(X, body.go(14, 158))
    want["hip"] = body.go([0, 9.2 + up, 0], [0, 9.0 + up, -1.2])
    feet(want, 0.9, 0, 4, height=ANKLE + up)
    body.place(want)
    under = (body.joint("shoulder", "L") + body.joint("shoulder", "R")) / 2
    at = under + body.go([0, -6.5, 1.4], [0, -6.4, 0.5])
    grips(body, want, at, 0.45, [1, 0, body.go(-0.3, 0.4)])
    box = partial(gear.box, (0, up / 2, 0.3), (4.6, up, 3.8), "frame", bevel=0.15)
    return want, together(partial(gear.dumbbell, at, (1, 0, 0), 0.6, 1.0), box), dict(turn=96)


SPLIT = dict(rear=3.6, behind=-5.2, drop=5.0, lean=14)
POSES = {
    "barbell-floor-press": partial(press, floor=True),
    "single-arm-push-up": one_arm_push_up,
    "typewriter-push-up": typewriter_push_up,
    "weighted-dip": on_a_belt(dip),
    "weighted-pull-up": on_a_belt(pull_up, wide=3.0, turned=136),
    "weighted-chin-up": on_a_belt(pull_up, wide=1.7, under=True, turned=24),
    "l-sit-pull-up": l_sit_pull_up,
    "chest-to-bar-pull-up": chest_to_bar,
    "muscle-up": muscle_up,
    "tuck-front-lever": tuck_front_lever,
    "pendlay-row": pendlay_row,
    "snatch-grip-deadlift": snatch_deadlift,
    "deficit-deadlift": deficit_deadlift,
    "sumo-deadlift": sumo_deadlift,
    "power-clean": power_clean,
    "push-press": push_press,
    "z-press": z_press,
    "half-kneeling-dumbbell-press": half_kneeling_press,
    "bottoms-up-kettlebell-press": bottoms_up_press,
    "dumbbell-thruster": thruster,
    "towel-pull-up": partial(pull_up, wide=1.5, hip=9.6, low=6.0, towel=True),
    "barbell-drag-curl": drag_curl,
    "incline-hammer-curl": incline_hammer,
    "ez-bar-overhead-triceps-extension": ez_overhead,
    "weighted-bench-dip": weighted_bench_dip,
    "sphinx-push-up": partial(bodyweight_extension, knees=False),
    "one-arm-dead-hang": one_arm_hang,
    "standing-ab-wheel-rollout": standing_rollout,
    "windshield-wiper": windshield_wiper,
    "weighted-plank": weighted_plank,
    "long-lever-plank": long_plank,
    "star-plank": star_plank,
    "hanging-oblique-knee-raise": oblique_knee_raise,
    "zercher-squat": zercher_squat,
    "overhead-squat": overhead_squat,
    "barbell-reverse-lunge": partial(barbell_lunge, turned=-46, front="R", step="back"),
    "barbell-bulgarian-split-squat": partial(barbell_lunge, **SPLIT),
    "box-pistol-squat": box_pistol,
    "shrimp-squat": shrimp_squat,
    "barbell-good-morning": bar_good_morning,
    "single-leg-sliding-hamstring-curl": one_leg_slide,
    "barbell-glute-bridge": bar_bridge,
    "single-leg-barbell-hip-thrust": partial(hip_thrust, single=True),
    "curtsy-lunge": curtsy_lunge,
    "weighted-single-leg-calf-raise": weighted_calf,
    "pogo-jump": pogo,
    "single-leg-pogo-jump": partial(pogo, single=True),
    "double-under": double_under,
    "tuck-jump": tuck_jump,
    "depth-jump": depth_jump,
    "couch-stretch": couch_stretch,
    "jefferson-curl": jefferson_curl,
}
