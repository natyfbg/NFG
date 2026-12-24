"""What the poses are put together from: how someone stands, sits or lies, and holds things.

Coordinates: x to the figure's left, y up (the floor is 0), z to where it faces. A wrist is
always in line with its forearm (`grip`, `arm`), so nothing looks held wrong.
"""

import gear
import numpy as np
from rig import X, turn, unit

ANKLE = 0.74  # an ankle's height when the foot is flat
SIT = 0.95  # from a seat up to the hips
FIST = 78
NEAR = 4.8  # a camera's `above` for standing arm exercises: from the knees up
SIDES = (("L", 1), ("R", -1))


def _palm(side, fingers, thumb):
    return np.stack([fingers, np.cross(fingers, thumb) * (1 if side == "L" else -1), thumb], 1)


def grip(body, want, side, bar, thumb, elbow):
    """A fist around a bar at `bar`. `thumb`: along the bar, to the thumb's side; `elbow`:
    which way it points."""
    bar, thumb = np.asarray(bar, float), unit(thumb)
    want.setdefault("grip", FIST)
    want["elbow" + side], want["fist" + side] = elbow, bar
    fingers = bar - body.rest(f"upperarm01.{side}")
    for _ in range(6):
        fingers = unit(fingers - thumb * (fingers @ thumb))
        palm = _palm(side, fingers, thumb)
        want["palm" + side] = palm
        want["hand" + side] = bar - fingers * 0.92 - palm[:, 1] * 0.30
        body.place(want)
        fingers = want["hand" + side] - body.joint("elbow", side)


def arm(body, want, side, upper, fore, thumb=None):
    """An arm by where its two halves point; with `thumb` it holds something."""
    upper, fore = unit(upper), unit(fore)
    a, b, c = (body.rest(f"{n}.{side}") for n in ("upperarm01", "lowerarm01", "wrist"))
    long, short = np.linalg.norm(b - a), np.linalg.norm(c - b)
    for _ in range(4):
        body.place(want)
        want["hand" + side] = body.joint("shoulder", side) + upper * long + fore * short
        want["elbow" + side] = upper * long - fore * short
    if thumb is None:
        return
    want.setdefault("grip", FIST)
    thumb = np.asarray(thumb, float)
    thumb = unit(thumb - fore * (fore @ thumb))
    palm = _palm(side, fore, thumb)
    want["palm" + side] = palm
    want["fist" + side] = want["hand" + side] + fore * 0.92 + palm[:, 1] * 0.30


def arms(body, want, upper, fore, thumb=None):
    """Both arms the same way; directions are the left arm's."""
    mirror = lambda v, s: None if v is None else np.multiply(v, (s, 1, 1))  # noqa: E731
    for side, s in SIDES:
        arm(body, want, side, mirror(upper, s), mirror(fore, s), mirror(thumb, s))


def grips(body, want, middle, wide, elbow, under=False):
    """Both hands on a bar across, `wide` from its middle. `elbow` is the left one's."""
    for side, s in SIDES:
        bar = np.asarray(middle, float) + X * s * wide
        grip(body, want, side, bar, X * (s if under else -s), np.multiply(elbow, (s, 1, 1)))


def bells(want, sides="LR", **how):
    """A dumbbell in every fist."""
    return lambda: [
        gear.dumbbell(want["fist" + side], want["palm" + side][:, 2], **how) for side in sides
    ]


def middle(want):
    """Halfway between the fists."""
    return (want["fistL"] + want["fistR"]) / 2


def together(*makers):
    return lambda: [make() for make in makers]


def feet(want, wide, forward, out=8, height=ANKLE, knee=None):
    for side, s in SIDES:
        way = [s * np.sin(np.radians(out)), 0, np.cos(np.radians(out))]
        want["foot" + side] = [s * wide, height, forward]
        want["toe" + side] = way
        want["knee" + side] = way if knee is None else np.multiply(knee, (s, 1, 1))


def foot(want, side, place, knee=(0, 0.1, 1), toe=(0, 0, 1), sole=(0, 1, 0)):
    want["foot" + side], want["knee" + side] = place, knee
    want["toe" + side], want["sole" + side] = unit(toe), sole


def walk(body, want, wide, ahead, behind, lift=0.9, height=ANKLE):
    """The feet of someone walking: the left heel is landing in the picture."""
    spots = [  # place, toe direction
        ([ahead, 0.1], [0.3, 1]),
        ([(ahead - behind) / 2, 0], [0, 1]),
        ([-behind, 0.76], [-0.66, 1]),
        ([(ahead - behind) / 2 + 0.3, lift], [-0.35, 1]),
    ]
    for side, s in SIDES:
        late = 0 if side == "L" else 0.5
        z, y = body.round(*(a for a, _ in spots), late=late)
        up, on = body.round(*(b for _, b in spots), late=late)
        foot(want, side, [s * wide, height + y, z], [0, 0.1, 1], [0, up, on], [0, on, -up])


def standing(lean=0, wide=1.15, out=14, hip=9.26, **more):
    want = {"hip": [0, hip, 0], **more}
    if lean:
        want["pelvis"], want["chest"] = turn(X, lean * 0.5), turn(X, lean)
        want["head"] = turn(X, lean * 0.4)
    feet(want, wide, -0.1, out)
    return want


def seated(lean=0, seat=4.35, wide=1.5, forward=4.0, out=12):
    """Upright on a seat; `lean` below 0 leans back."""
    want = {"hip": [0, seat + SIT, 0], "pelvis": turn(X, lean * 0.7), "chest": turn(X, lean)}
    want["head"] = turn(X, lean * 0.4)
    feet(want, wide, forward, out, knee=[0.1, 1, 0.9])
    return want


def lying(tilt=0, seat=4.3, wide=2.0, forward=3.6, arch=6):
    """On the back; `tilt`: how far the pad is up from flat."""
    back = tilt - 90
    want = {"hip": [0, seat + SIT, 0], "pelvis": turn(X, back + arch)}
    want["chest"], want["head"] = turn(X, back - arch), turn(X, back + arch * 0.4)
    feet(want, wide, forward, 12, knee=[0.1, 1, 0.6])
    return want


def lunge(
    front="L", drop=5.1, lean=6, ahead=2.6, behind=-3.6, wide=0.85, rear=None, body=None, step=None
):
    """One foot ahead, the other knee near the floor. `rear`: how high the back foot is;
    `step`: which foot gets there with a step ("front" or "back"), given a moving `body`."""
    go = body.go if body else lambda start, picture, via=None: np.asarray(picture, float)
    top = [0, 9.2, ahead if step == "back" else behind + 0.4] if step else [0, 7.9, -0.6]
    want = {"hip": go(top, [0, drop, -0.6])}
    want.update(pelvis=turn(X, lean * 0.6), chest=turn(X, lean))
    want["head"] = turn(X, lean * 0.3)
    s = 1 if front == "L" else -1
    back = "R" if front == "L" else "L"
    place = [s * wide, ANKLE, ahead]
    if step == "front":
        place = go([s * wide, ANKLE, behind + 0.4], place, via=[s * wide, 2.6, -0.2])
    foot(want, front, place, [s * 0.05, 0.2, 1], [s * 0.05, 0, 1])
    if rear is None:
        place, toe, knee = [-s * wide, 1.7, behind], [0, -0.75, 0.66], [0, -1, 0.7]
        if step == "back":
            place = go([-s * wide, ANKLE, ahead], place, via=[-s * wide, 2.3, -0.9])
        if step:
            toe, knee = go([0, 0, 1], toe), go([0, 0, 1], knee)
        foot(want, back, place, knee, toe, [0, toe[2], -toe[1]])
    else:
        foot(want, back, [-s * wide, rear, behind], [0, -1, 0.7], [0, -0.3, -1], [0, -1, 0.3])
    return want
