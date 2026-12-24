"""Overhead presses, raises, upright rows, face pulls."""

from functools import partial

import gear
import numpy as np
from rig import X, Y, Z, turn, unit
from stance import (
    NEAR,
    SIDES,
    arm,
    arms,
    bells,
    foot,
    grip,
    grips,
    middle,
    seated,
    standing,
    together,
)


def overhead(body, load="barbell", sit=False, wide=2.7, up=5.0, turned=14, thumb=None):
    want = seated(-6) if sit else standing(chest=turn(X, -4))
    body.place(want)
    over = (body.joint("shoulder", "L") + body.joint("shoulder", "R")) / 2
    over = over + body.go([0, 1.0, 1.25], [0, up, 0.35], via=[0, 0.5 + up / 2, 1.05])
    seat = partial(gear.slope, want["hip"], 84, long=6.6) if sit else (lambda: None)
    if load == "dumbbell":
        for side, s in SIDES:
            way = [-s, 0, 0] if thumb is None else np.multiply(thumb, (s, 1, 1))
            grip(body, want, side, over + X * s * wide, way, [s, -1, 0.3])
        load = bells(want)
    else:
        grips(body, want, over, wide, [1, -1, 0.35])
        kind = {
            "barbell": partial(gear.barbell, over, 1.6, 5.4),
            "ez": partial(gear.ez_bar, over, half=4.2),
            "smith": partial(gear.smith, over),
        }
        load = kind[load]
    camera = dict(turn=turned, height=2, above=-99 if sit else NEAR)
    return want, together(load, seat), camera


def arnold_press(body):
    """The low position: the dumbbells in front, palms to the face."""
    want = seated(-6)
    upper = body.aim([0.45, 1, 0.05], [0.35, -0.75, 0.75])
    thumb = body.go([-1, 0, 0.1], [1, 0, 0.1], via=[0.2, 0, -1])
    arms(body, want, upper, body.aim([-0.12, 1, 0], [-0.05, 1, 0.12]), thumb)
    seat = partial(gear.slope, want["hip"], 84, long=6.6)
    return want, together(bells(want), seat), dict(turn=20, height=5)


def machine_shoulder_press(body):
    want = seated(-6)
    y, z = body.go([10.7, 1.6], [13.6, 1.4])
    grips(body, want, [0, y, z], 2.6, [1, -1, 0.3])

    def things():
        gear.slope(want["hip"], 84, long=6.4)
        gear.post(0, -2.6, 15.6)
        gear.box((0, 1.9, 0.5), (0.7, 3.6, 0.7), "frame", bevel=0.1)
        for s in (1, -1):
            path = [(s * 1.8, y, z), (s * 3.9, y, z), (s * 3.9, 14.6, -2.0)]
            gear.tube([*path, (0, 14.6, -2.6)], 0.2)

    return want, things, dict(turn=18, height=5, to=1.3)


def alternating_seated_press(body):
    want = seated(-10)
    upper = body.aim([0.85, -0.5, 0.15], [0.12, 1, 0.05])
    arm(body, want, "L", upper, [-0.05, 1, 0.03], [-1, 0, 0.2])
    upper = body.aim([-0.12, 1, 0.05], [-0.85, -0.5, 0.15])
    arm(body, want, "R", upper, [0.03, 1, 0.04], [1, 0, 0.1])
    seat = partial(gear.slope, want["hip"], 80, long=6.6)
    return want, together(bells(want), seat), dict(turn=22, height=8)


def landmine_press(body):
    want = standing(lean=8, wide=1.1)
    foot(want, "R", [-1.1, 1.3, -2.0], [0, 0, 1], [0, -0.45, 0.9], [0, 0.9, 0.45])
    end = body.go([1.7, 12.2, 2.2], [1.7, 14.4, 4.4])
    arm(body, want, "R", [-0.3, -1, 0.1], [0.1, -1, 0.35])
    grip(body, want, "L", end, [-1, 0.3, 0.2], [0.5, -1, 0])

    def things():
        start = np.array([0.2, 0.3, 15.5])
        way = unit(end - start)
        gear.cylinder(start, end + way * 0.7, 0.16)
        gear.cylinder(end - way * 1.5, end - way * 0.8, 1.5, "rubber", 0.07)

    return want, things, dict(turn=58, height=6)


# --- Raises --------------------------------------------------------------------------------


def raised(body, upper, fore, hang=([0.2, -1, 0.05], [0.06, -1, 0.18])):
    """An arm on its way up from where it hangs."""
    return body.aim(hang[0], upper), body.aim(hang[1], fore)


def lateral_raise(body, sit=False, lean=0, load="dumbbell"):
    """From behind, where the shoulder and both hands show."""
    want = seated(6) if sit else standing(lean=5)
    if lean:  # holding on to something, out to one side
        tilt = turn(Z, lean)
        want.update(pelvis=tilt, chest=tilt, head=turn(Z, lean * 0.5), hip=[1.4, 9.0, 0])
        upper, fore = raised(body, [1, -0.25, 0.1], [1, -0.05, 0.2])
        arm(body, want, "L", upper, fore, [0, 0.8, 1])
        grip(body, want, "R", [-3.4, 13.4, 0.8], Y, [-0.4, -1, -0.3])
        rail = partial(gear.cylinder, (-3.4, 0, 0.8), (-3.4, 16.8, 0.8), 0.22, "frame")
        base = partial(gear.box, (-3.4, 0.16, 0.8), (2.4, 0.32, 2.4), "frame", bevel=0.1)
        return want, together(bells(want, "L"), rail, base), dict(turn=158, height=8)
    arms(body, want, *raised(body, [1, -0.55, 0.1], [1, -0.4, 0.2]), [0, 0.8, 1])
    things = [bells(want)]
    if load == "bottle":
        things = [
            partial(gear.cylinder, at - way * 1.0, at + way * 1.0, 0.42, "rubber", 0.12)
            for at, way in ((want["fist" + s], want["palm" + s][:, 2]) for s in "LR")
        ]
    if sit:
        things.append(partial(gear.box, (0, 3.95, 0), (3.0, 0.7, 3.0), bevel=0.2))
        things.append(partial(gear.box, (0, 1.8, 0), (2.4, 3.6, 2.0), "frame", bevel=0.1))
    camera = dict(turn=152, height=12, above=-99 if sit else NEAR, to=1.3)
    return want, together(*things), camera


def cable_lateral_raise(body, lean=0, behind=False):
    """The cable crosses the body from a low pulley on the other side."""
    want = standing()
    if lean:
        tilt = turn(Z, -lean)
        want.update(pelvis=tilt, chest=tilt, head=turn(Z, -lean * 0.4), hip=[1.6, 9.1, 0])
        grip(body, want, "R", [-3.7, 13.0, 0.6], Y, [-0.3, -1, -0.3])
    else:
        arm(body, want, "R", [-0.5, -1, -0.1], [0.55, -0.8, 0.5])
    across = [0.05, -1, 0.3], [-0.2, -1, 0.35]
    if behind:
        across = [0.25, -1, -0.3], [0.05, -1, -0.15]
    upper, fore = raised(body, [1, -0.4, 0.1], [1, -0.25, 0.15], across)
    arm(body, want, "L", upper, fore, [0, 0.8, 1])
    low = [-4.2, 1.0, -1.6 if behind else 1.6]

    def things():
        gear.cable(want["fistL"], low)
        gear.pulley(low, (0, 0, 1))
        gear.box((-4.6, 8.0, 0.4), (0.7, 16.0, 0.7), "frame", bevel=0.1)
        gear.box((-4.6, 0.16, 0.4), (0.7, 0.32, 5.0), "frame", bevel=0.1)

    return want, things, dict(turn=160 if behind else 8, height=6)


def band_lateral_raise(body):
    want = standing(lean=3)
    arms(body, want, *raised(body, [1, -0.45, 0.1], [1, -0.3, 0.2]), [0, 0.8, 1])

    def band():
        for side, s in SIDES:
            gear.cylinder(want["fist" + side], (s * 1.1, 0.2, 0.3), 0.12, "rubber")

    return want, band, dict(turn=158, height=6)


def machine_lateral_raise(body):
    want = seated(0)
    arms(body, want, body.aim([0.35, -1, 0.1], [1, -0.12, 0.1]), [0.12, -0.1, 1], [0, 1, 0])
    want.pop("fistL"), want.pop("fistR")

    def things():
        gear.box((0, 3.95, 0.2), (2.8, 0.7, 2.9), bevel=0.2)
        gear.post(0, -2.6, 13.0)
        gear.slope(want["hip"], 88, long=5.4, seat=False)
        gear.box((0, 1.8, 0.2), (0.6, 3.6, 0.6), "frame", bevel=0.1)
        for side, s in SIDES:
            elbow = body.joint("elbow", side)
            gear.cylinder(elbow + [s * 0.75, 0, -0.5], elbow + [s * 0.75, 0, 1.7], 0.42, "pad", 0.1)
            gear.tube([elbow + [s * 0.75, 0, -0.5], (s * 2.4, 12.2, -2.4), (0, 12.2, -2.6)], 0.2)

    return want, things, dict(turn=14, height=10)


def front_raise(body, load="barbell"):
    """Both arms straight ahead."""
    want = standing(chest=turn(X, -3))
    if load == "plate":
        at = body.go([0, 8.7, 2.6], [0, 13.4, 5.6], via=[0, 10.6, 5.3])
        for side, s in SIDES:
            thumb = body.go([0, 0.35, 1], [0, 1, 0.15])
            grip(body, want, side, at + X * s * 1.7, thumb, [s, -0.5, -0.2])
        disc = together(
            partial(gear.cylinder, at - Z * 0.22, at + Z * 0.22, 1.75, "rubber", 0.08),
            partial(gear.cylinder, at - Z * 0.26, at + Z * 0.26, 0.5, "plate"),
        )
        return want, disc, dict(turn=42, height=6, above=NEAR)
    upper, fore = body.aim([0.12, -1, 0.1], [0.02, -0.08, 1]), body.aim(
        [0, -1, 0.2], [0.02, 0.02, 1]
    )
    arms(body, want, upper, fore, [-1, 0, 0])
    at = middle(want)
    if load == "cable":
        want["footL"], want["footR"] = [1.4, 0.74, -0.1], [-1.4, 0.74, -0.1]
        low = [0, 1.0, -3.4]

        def cable():
            gear.cylinder(at - X * 2.7, at + X * 2.7, 0.17)
            gear.cable(at, low)
            gear.pulley(low)
            gear.post(0, -4.2, 15.6)

        return want, cable, dict(turn=58, height=6)
    if load == "dumbbell":
        return want, bells(want), dict(turn=34, height=8, above=NEAR)
    return want, partial(gear.barbell, at, 1.2, 4.8), dict(turn=36, height=8, above=NEAR)


def alternating_front_raise(body, sit=False):
    want = seated(-3) if sit else standing(chest=turn(X, -2))
    up, down = ([0.18, 0.02, 1], [0.12, 0.06, 1]), ([0.24, -1, 0], [0.12, -1, 0.15])
    upper, fore = (np.multiply(body.aim(a, b), (-1, 1, 1)) for a, b in zip(down, up))
    arm(body, want, "R", upper, fore, body.go([1, 0, 0.6], [0.7, 0.7, 0]))
    upper, fore = (body.aim(a, b) for a, b in zip(up, down))
    arm(body, want, "L", upper, fore, body.go([-0.7, 0.7, 0], [-1, 0, 0.6]))
    things = [bells(want)]
    if sit:
        things.append(partial(gear.slope, want["hip"], 87, long=5.6))
    return want, together(*things), dict(turn=48, height=5, above=-99 if sit else NEAR)


def reverse_fly(body, load="dumbbell"):
    """Bent over, both arms out to the sides."""
    want = dict(pelvis=turn(X, 66), chest=turn(X, 62), head=turn(X, 40), hip=[0, 7.9, -2.0])
    for side, s in SIDES:
        foot(want, side, [s * 1.1, 0.74, 0], [0, 0, 1])
    hang = [0.1, -1, 0.15], [-0.15, -1, 0.2]
    arms(body, want, *raised(body, [1, 0.12, 0.15], [1, 0.05, 0.3], hang), [0.1, 0.7, 1])
    return want, bells(want), dict(turn=150, height=24)


def standing_reverse_fly(body, high=0.0):
    """Between two crossed cables."""
    want = standing()
    start = [0.05, 0, 1], [-0.3, 0.03, 1]
    ends = [1, 0.0 + high, 0.25], [1, 0.05 + high, 0.35]
    arms(body, want, *raised(body, *ends, start), [0, 1, 0])

    def things():
        for side, s in SIDES:
            far = [-s * 5.6, 16.2 - high * 20, 6.0]
            gear.cable(want["fist" + side], far)
            gear.pulley(far, (0, 0, 1))
            gear.box((s * 5.6, 8.2, 6.4), (0.7, 16.4, 0.7), "frame", bevel=0.1)
            gear.box((s * 5.6, 0.16, 6.4), (0.7, 0.32, 3.4), "frame", bevel=0.1)

    return want, things, dict(turn=172, height=6)


def pull_apart(body):
    want = standing()
    start = [0.02, 0, 1], [0.02, 0.02, 1]
    arms(body, want, *raised(body, [1, -0.02, 0.35], [1, 0.02, 0.45], start), [0, 1, 0])
    chest = [0, 13.4, max(2.0, middle(want)[2])]
    band = partial(gear.tube, [want["fistR"], chest, want["fistL"]], 0.14, "rubber")
    return want, band, dict(turn=170, height=8, above=NEAR)


def reverse_pec_deck(body):
    want = seated(3, forward=3.4, wide=1.7)
    start = [0.05, 0, 1], [-0.15, 0, 1]
    arms(body, want, *raised(body, [1, 0, 0.35], [0.9, 0, 0.75], start), [0, 1, 0])

    def things():
        gear.box((0, 3.95, 0.2), (2.6, 0.7, 2.8), bevel=0.2)
        gear.box((0, 1.8, 0.2), (0.6, 3.6, 0.6), "frame", bevel=0.1)
        gear.box((0, 8.4, 1.9), (2.0, 4.6, 0.6), bevel=0.2)
        gear.post(0, 3.6, 14.8)
        for side, s in SIDES:
            x, y, z = want["fist" + side]
            gear.tube([(x, y - 0.9, z), (x, 12.8, z), (s * 3.0, 14.4, 3.2), (0, 14.4, 3.6)], 0.2)

    return want, things, dict(turn=176, height=6)


def on_pad_reverse_fly(body):
    from poses.back import on_pad

    want, bench = on_pad(body)
    hang = [0.1, -1, 0.1], [-0.05, -1, 0.2]
    arms(body, want, *raised(body, [1, 0.1, 0.05], [1, 0, 0.3], hang), [0.1, 0.7, 1])
    return want, together(bells(want), bench), dict(turn=152, height=22)


# --- Pulling up ----------------------------------------------------------------------------


def upright_row(body, load="ez"):
    want = standing()
    at = body.go([0, 8.2, 1.5], [0, 12.6, 1.75])
    grips(body, want, at, 0.95, body.go([1, -0.2, -0.2], [1, 0.35, 0.1]))
    if load == "ez":
        return want, partial(gear.ez_bar, at), dict(turn=12, height=4, above=NEAR)
    low = [0, 1.0, 3.6]

    def cable():
        gear.cylinder(at - X * 1.6, at + X * 1.6, 0.14, "rubber")
        gear.cable(at, low)
        gear.pulley(low)
        gear.box((0, 0.3, 3.8), (3.0, 0.6, 2.0), "frame", bevel=0.1)

    return want, cable, dict(turn=20, height=4)


def face_pull(body, top=15.6):
    want = standing(lean=-5)
    start = 14.9 - (15.6 - top) * 0.12
    ends = [body.go([s * 0.6, start, 5.4], [s * 2.7, 15.3, 1.3]) for _, s in SIDES]
    for (side, s), end in zip(SIDES, ends):
        grip(body, want, side, end, [s * 0.2, 0.5, -1], [s, -0.3, -0.35])
    height = 15.0 - (15.6 - top) * 0.25
    knot, top = body.go([0, height, 6.6], [0, height, 4.4]), [0, top, 10.4]

    def things():
        for end in ends:
            gear.cylinder(end, knot, 0.12, "rubber")
        gear.cable(knot, top)
        gear.pulley(top)
        gear.post(0, 10.9, 17.4)

    return want, things, dict(turn=140, height=6, above=NEAR)


def rotation(body, outward=True):
    """The elbow at the side, the forearm turning out or in against a cable."""
    want = standing()
    inside, outside = [-0.6, 0.05, 0.85], [0.8, 0.05, 0.7]
    fore = body.aim(inside, outside) if outward else body.aim(outside, inside)
    arm(body, want, "L", [0.16, -1, 0.02], fore, Y)
    arm(body, want, "R", [-0.24, -1, 0], [-0.05, -1, 0.15])
    side = -1 if outward else 1
    post = np.array([side * 6.0, 0, 2.4])

    def things():
        at = want["fistL"]
        gear.cable(at, (post[0], at[1], post[2]))
        gear.pulley((post[0], at[1], post[2]), (0, 0, 1))
        gear.box((post[0], 7.6, post[2] - 0.5), (0.7, 15.2, 0.7), "frame", bevel=0.1)
        gear.box((post[0], 0.16, post[2] - 0.5), (2.6, 0.32, 2.4), "frame", bevel=0.1)

    return want, things, dict(turn=164, height=8)


BELLS = dict(load="dumbbell", wide=2.9, up=4.4)
POSES = {
    "barbell-overhead-press": overhead,
    "standing-ez-bar-shoulder-press": partial(overhead, load="ez", wide=1.7),
    "seated-barbell-shoulder-press": partial(overhead, sit=True),
    "seated-ez-bar-shoulder-press": partial(overhead, load="ez", wide=1.7, sit=True),
    "smith-machine-shoulder-press": partial(overhead, load="smith", sit=True, up=4.4),
    "dumbbell-shoulder-press": partial(overhead, sit=True, **BELLS),
    "standing-dumbbell-shoulder-press": partial(overhead, **BELLS),
    "neutral-grip-dumbbell-shoulder-press": partial(
        overhead, load="dumbbell", wide=2.0, up=4.8, thumb=(0, 0, -1), turned=42
    ),
    "arnold-press": arnold_press,
    "machine-shoulder-press": machine_shoulder_press,
    "iso-lateral-machine-shoulder-press": machine_shoulder_press,
    "alternating-seated-dumbbell-shoulder-press": alternating_seated_press,
    "single-arm-landmine-press": landmine_press,
    "dumbbell-lateral-raise": lateral_raise,
    "water-bottle-lateral-raise": partial(lateral_raise, load="bottle"),
    "seated-dumbbell-lateral-raise": partial(lateral_raise, sit=True),
    "leaning-dumbbell-lateral-raise": partial(lateral_raise, lean=-16),
    "cable-lateral-raise": cable_lateral_raise,
    "leaning-cable-lateral-raise": partial(cable_lateral_raise, lean=16),
    "behind-the-back-cable-lateral-raise": partial(cable_lateral_raise, behind=True),
    "band-lateral-raise": band_lateral_raise,
    "machine-lateral-raise": machine_lateral_raise,
    "barbell-front-raise": front_raise,
    "cable-front-raise": partial(front_raise, load="cable"),
    "plate-front-raise": partial(front_raise, load="plate"),
    "dumbbell-front-raise": partial(front_raise, load="dumbbell"),
    "alternating-dumbbell-front-raise": alternating_front_raise,
    "seated-dumbbell-front-raise": partial(alternating_front_raise, sit=True),
    "rear-delt-fly": reverse_fly,
    "cable-reverse-fly": standing_reverse_fly,
    "cable-x-fly": partial(standing_reverse_fly, high=0.25),
    "band-pull-apart": pull_apart,
    "reverse-pec-deck-fly": reverse_pec_deck,
    "chest-supported-dumbbell-reverse-fly": on_pad_reverse_fly,
    "ez-bar-upright-row": upright_row,
    "cable-rope-upright-row": partial(upright_row, load="cable"),
    "cable-rope-face-pull": face_pull,
    "band-face-pull": face_pull,
    "low-cable-face-pull": partial(face_pull, top=6.0),
    "cable-external-rotation": rotation,
    "band-external-rotation": rotation,
    "cable-internal-rotation": partial(rotation, outward=False),
}
