"""What changed after all 377 were looked at one by one (2027-01-01): cameras that come closer
to who lies down, and poses or equipment that weren't right. Like fixes.py, on top of it."""

import gear
import numpy as np
import world as W
from fixes import instead, view
from rig import hand
from stance import SIDES, arms, grip, grips

Y, Z = np.array([0, 1.0, 0]), np.array([0, 0, 1.0])


# --- legs that should be straight
def straight(at, mat=None):
    """The feet at `at` (height, forward); `mat`: the mat's (middle, length)."""

    def change(b, w, t, v):
        for side in "LR":
            w["foot" + side] = [w["foot" + side][0], *at]
        return w, t, v

    return change


instead("pike-push-up", straight((1.45, -6.5)))
instead("dive-bomber-push-up", straight((1.45, -8.4)))
instead("downward-dog", straight((0.85, -5.35)))
instead("inchworm", straight((0.8, -4.6)))


def feet_up(b, w, t, v):
    for side in "LR":
        w["foot" + side] = [w["foot" + side][0], 4.45, -7.9]

    def draw():
        gear.mat((0, -1.6), (6.0, 15.0))
        gear.box((0, 1.5, -8.1), (4.4, 3.0, 2.6), "frame")

    return w, draw, v


instead("feet-elevated-pike-push-up", feet_up)


# --- lying on the side, seen from behind: the top hand on the hip
def clam(b, w, t, v):
    w["handR"], w["elbowR"] = [1.0, 3.35, 0.15], [0.5, 1, -0.9]
    w["palmR"] = hand("R", [-1, -0.25, 0.35], [-0.1, -1, 0])
    w["grip"] = 8


instead("clamshell", clam)


# --- the chin over the bar, not behind it
def higher(b, w, t, v):
    fists = {k: w[k] for k in list(w) if k[:4] in ("fist", "palm", "hand", "elbo")}
    w["hip"] = np.asarray(w["hip"], float) + [0, 1.15, -0.45]
    for side in "LR":
        w["foot" + side] = np.asarray(w["foot" + side], float) + [0, 1.15, -0.2]
    w.update(fists)
    bar = (np.asarray(w["fistL"]) + np.asarray(w["fistR"])) / 2
    grips(b, w, bar, abs(float(w["fistL"][0])), [0.6, -1, 0.5], True)


instead("weighted-chin-up", higher)


# --- the bar in front of the shins
def in_front(b, w, t, v):
    bar = np.array([0, 3.2, 1.75])
    grips(b, w, bar, 1.0, [0.4, 0, -1])
    return w, (lambda: gear.barbell(bar, 2.1, 6.2)), v


instead("sumo-deadlift", in_front)


# --- a rope: the thumbs up, and it hangs in a V from its clip
def rope(w, knot, low, post=None):
    def draw():
        for s in "LR":
            at, way = np.asarray(w["fist" + s], float), np.asarray(w["palm" + s])[:, 2]
            way = way if way @ (at - knot) > 0 else -way
            gear.tube([knot, at - way * 0.5, at + way * 0.62], 0.13, "strap")
            gear.THINGS.append((*W.mesh.ball(at + way * 0.72, 0.24, 12, 24), "strap"))
        gear.cable(knot, low)
        gear.pulley(low)
        gear.box((0, 0.25, low[2] + 0.2), (3.0, 0.5, 2.0), "frame")
        if post:
            gear.post(*post)

    return draw


def hammer(b, w, t, v):
    for side, s in SIDES:
        w.pop("fist" + side, None)
    arms(b, w, [0.14, -1, 0.02], [-0.12, 0.28, 1], [0.12, 1, 0.1])
    knot = (np.asarray(w["fistL"]) + np.asarray(w["fistR"])) / 2 + [0, -1.15, 0.45]
    return w, rope(w, knot, (0, 0.9, 6.4)), v


instead("cable-rope-hammer-curl", hammer)


def rope_row(b, w, t, v):
    at = (np.asarray(w["fistL"]) + np.asarray(w["fistR"])) / 2
    for side, s in SIDES:
        grip(b, w, side, at + [s * 0.95, 0, 0], [-s, -0.55, 0], [s, 0.35, 0.1])
    return w, rope(w, at + [0, -1.0, 0.1], (0, 1.0, 3.6)), v


instead("cable-rope-upright-row", rope_row)
for n in ("band-face-pull", "cable-rope-face-pull"):
    instead(n, view(turn=114, height=8))


# --- arms crossed on the chest: nothing in front of the face
def crossed(b, w, t, v):
    for side in "LR":
        for k in ("hand", "palm", "elbow", "fist"):
            w.pop(k + side, None)
    b.place(w)
    for side, s in SIDES:
        other = b.joint("shoulder", "R" if side == "L" else "L")
        chest = b.turns["spine01"]
        w["hand" + side] = other + chest @ np.array([s * 0.55, -0.85, 1.0 + 0.28 * (s > 0)])
        w["palm" + side] = chest @ hand(side, [-s, 0.5, 0], [0, 0, -1])
        w["elbow" + side] = chest @ np.array([s * 0.5, -1, 0.4])
    w["grip"] = 8


instead("bodyweight-good-morning", crossed)


# --- the free hand rests on the lower back
def on_the_back(b, w, t, v):
    b.place(w)
    w["handR"] = b.where("spine04", [-0.35, 0.9, -0.95])
    w["palmR"] = hand("R", [1, 0, 0.15], [0, 1, 0.1])
    w["elbowR"] = [-1, 0.25, 0.2]


instead("single-arm-push-up", on_the_back)


# --- walls as wide and as high as whoever uses them
def wall(at, size):
    return lambda b, w, t, v: (w, (lambda: gear.box(at, size, "frame")), v)


instead("knee-to-wall-ankle-mobilization", wall((0, 7.6, 6.2), (11.0, 15.2, 0.5)))
instead("standing-calf-stretch", wall((0, 8.6, 6.4), (11.0, 17.2, 0.5)))
instead("wall-push-up", wall((0, 8.6, 5.0), (12.5, 17.2, 0.5)))
instead("wall-push-up", view(turn=118, height=10))
instead("wall-handstand-hold", wall((0, 10.9, 1.9), (8.0, 21.8, 0.5)))
instead("wall-handstand-push-up", wall((0, 10.0, 1.9), (8.0, 20.0, 0.5)))


# --- the roller that holds the ankles stands on something
def held(b, w, t, v):
    def draw():
        t()
        for s in (1, -1):
            gear.box((s * 2.1, 0.85, -4.2), (0.35, 1.7, 0.6), "frame")
            gear.box((s * 2.1, 0.16, -4.2), (0.7, 0.32, 2.4), "frame")

    return w, draw, v


instead("nordic-hamstring-curl", held)


# --- the arms of an air bike go to and fro
def levers(b, w, t, v):
    ends = {"L": np.array([1.75, 10.4, 3.1]), "R": np.array([-1.75, 11.0, 5.2])}
    for side, s in SIDES:
        grip(b, w, side, ends[side], [0, 1, -0.1], [s * 0.6, -1, -0.2])

    def draw():
        t()
        # no handlebar here: the levers instead
        keep = [(p, f, m) for p, f, m in gear.THINGS if not (p[:, 1].min() > 9.9 and m != "pad")]
        gear.THINGS[:] = keep
        for side, s in SIDES:
            e = ends[side]
            gear.tube([(s * 1.1, 2.9, 4.5), (s * 1.75, 6.4, 4.4), e - Y * 0.8], 0.17, "steel")
            gear.cylinder(e - Y * 0.85, e + Y * 0.95, 0.19, "rubber")
        gear.cylinder((-1.1, 2.9, 4.5), (1.1, 2.9, 4.5), 0.2, "steel")

    return w, draw, v


instead("assault-bike", levers)


# --- the plate sits in the small of the back
def deeper(b, w, t, v):
    def draw():
        n = len(gear.THINGS)
        t()
        for p, f, m in gear.THINGS[n:]:
            if m == "rubber":
                p[:, 1] -= 0.16

    return w, draw, v


instead("weighted-push-up", deeper)


# --- down to the floor: the frame went through the shoes
for n in ("dumbbell-lateral-raise", "water-bottle-lateral-raise"):
    instead(n, lambda b, w, t, v: (w, t, {k: x for k, x in v.items() if k != "above"}))


# --- the near hand on the mat beside the hip: the arm went through the thigh
def beside(b, w, t, v):
    w["handL"], w["elbowL"] = [3.1, 0.45, 0.2], [1, 0, -0.5]
    w["palmL"] = hand("L", [0.45, 0, 1], [0, -1, 0])
    w["handR"] = [-2.3, 0.45, 1.7]
    return w, t, v


instead("pigeon-pose", beside)


# --- seen from where it shows
def closer(b, w, t, v):
    """Fingers around the bar on the front of the shoulders."""
    for side in "LR":
        w["hand" + side] = np.asarray(w["hand" + side], float) + [0, -0.34, 0.12]
    w["grip"] = 62


for n in ("power-clean", "barbell-front-squat"):
    instead(n, closer)

VIEWS = """ez-bar-skull-crusher 104 20  dumbbell-skull-crusher 104 20  deep-squat 58 4
smith-machine-row 158 12  standing-cable-chest-press 52 11  band-chest-press 52 11
long-lever-plank 34 18  sliding-hamstring-curl 56 16  flutter-kicks 42 28  child-s-pose 128 24
frog-pump 94 10  superman 152 30  standing-ab-wheel-rollout 26 16  weighted-plank 34 18
plank 30 14  bird-dog 44 20  typewriter-push-up 14 18  archer-push-up 22 14
hollow-body-hold 38 30  glute-bridge 64 13  single-arm-push-up -28 15  ab-wheel-rollout 24 8
mountain-climber 50 14  dead-bug 38 32  cat-cow 50 15
reverse-snow-angel 150 34  lying-towel-pull 152 36  sphinx-push-up 154 28
straight-leg-triceps-extension 154 28  kneeling-triceps-extension 152 28  cobra-push-up 150 32
bicycle-crunch 38 28  butterfly 150 34  prone-y-raise 150 34  prone-t-raise 150 34
iron-man-fly 150 34  dumbbell-hip-thrust 44 12  barbell-hip-thrust 44 10
single-leg-barbell-hip-thrust 46 12  single-leg-hip-thrust 46 12  smith-machine-hip-thrust 48 10
leg-press 44 15  leg-press-calf-raise 44 15  rowing-machine 46 15  table-inverted-row 126 -6
smith-machine-inverted-row 128 2  sled-push 54 12  nordic-hamstring-curl 58 8
figure-four-glute-stretch 44 18  decline-push-up 24 12  clamshell 180 36
seated-cable-row 138 10  lying-leg-curl 46 16  dumbbell-pullover 52 20
close-grip-push-up 148 20  diamond-push-up 148 20  bear-crawl 52 13  fire-hydrant 56 16
reverse-crunch 122 26  seated-spinal-twist -38 18  tuck-front-lever 112 6""".split()
for n, turned, height in zip(VIEWS[::3], VIEWS[1::3], VIEWS[2::3]):
    instead(n, view(turn=float(turned), height=float(height)))
