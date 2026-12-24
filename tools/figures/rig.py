"""Puts the body in a pose: a few targets in, every bone's rotation out."""

import numpy as np
from body import build
from scipy.spatial.transform import Rotation, Slerp

X, Y, Z = np.eye(3)
SPINE = ["spine05", "spine04", "spine03", "spine02", "spine01"]
NECK = ["neck01", "neck02", "neck03", "head"]


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def turn(axis, degrees):
    return Rotation.from_rotvec(unit(axis) * np.radians(degrees)).as_matrix()


def between(a, b, share):
    return Slerp([0, 1], Rotation.from_matrix([a, b]))(share).as_matrix()


def swing(a, b):
    """The shortest turn that points `a` along `b`."""
    a, b = unit(a), unit(b)
    axis = np.cross(a, b)
    size = np.linalg.norm(axis)
    if size < 1e-8:
        return np.eye(3)
    return Rotation.from_rotvec(axis / size * np.arctan2(size, a @ b)).as_matrix()


def frame(along, normal):
    along = unit(along)
    normal = np.asarray(normal, float)
    normal = unit(normal - along * (normal @ along))
    return np.stack([along, normal, np.cross(along, normal)], 1)


def hand(side, fingers, palm):
    """A hand by where its fingers point and where its palm faces."""
    fingers = unit(fingers)
    palm = np.asarray(palm, float)
    palm = unit(palm - fingers * (palm @ fingers))
    thumb = np.cross(palm, fingers) if side == "L" else np.cross(fingers, palm)
    return np.stack([fingers, palm, thumb], 1)


def two_bones(start, target, upper, lower, pole):
    """Where the elbow or knee and the end land, reaching for `target`, bending to `pole`."""
    reach = np.asarray(target, float) - start
    distance = min(np.linalg.norm(reach), (upper + lower) * 0.9985)
    reach = unit(reach)
    pole = np.asarray(pole, float)
    pole = unit(pole - reach * (pole @ reach))
    cos = (upper**2 + distance**2 - lower**2) / (2 * upper * distance)
    bend = start + reach * upper * cos + pole * upper * np.sqrt(max(0, 1 - cos * cos))
    return bend, start + reach * distance, reach, pole


class Body:
    t = 1.0  # how far into the movement: 0 at its start, 1 in the picture

    def __init__(self, sex="male", **shape):
        body = build(sex, **shape)
        self.points, self.faces, self.bones = body["points"], body["faces"], body["bones"]
        self.names = list(self.bones)
        weights = np.zeros((len(self.points), len(self.names)))
        for i, name in enumerate(self.names):
            for point, weight in body["weights"].get(name, {}).items():
                weights[point, i] = weight
        self.weights = weights / weights.sum(1, keepdims=True)
        self._fingers_of, self.hair, self.thick = {}, None, 1.0

    def fine_fingers(self, side):
        """Which of the little faces are fingers (they go when the hand is a fist)."""
        if side not in self._fingers_of:
            names = [n.startswith("finger") and n.endswith(f".{side}") for n in self.names]
            share = self.matrix @ self.weights[:, names].sum(1)
            self._fingers_of[side] = share[self.quads].mean(1) > 0.5
        return self._fingers_of[side]

    def go(self, start, picture, via=None):
        """A number or a place on the way from the start of the movement to the picture.
        `via`: where it is halfway, if not on a straight line."""
        a, b, t = np.asarray(start, float), np.asarray(picture, float), self.t
        if via is None:
            return a + (b - a) * t
        return (
            a * (1 - t) * (1 - 2 * t)
            + np.asarray(via, float) * 4 * t * (1 - t)
            + b * t * (2 * t - 1)
        )

    def aim(self, start, picture):
        """A direction on the way from the start of the movement to the picture."""
        a, b = unit(start), unit(picture)
        angle = np.arccos(np.clip(a @ b, -1, 1))
        if angle < 1e-3:
            return b
        return (a * np.sin((1 - self.t) * angle) + b * np.sin(self.t * angle)) / np.sin(angle)

    def round(self, *spots, late=0.0):
        """A place in a movement that goes round and round through `spots`, evenly in time; the
        picture is the first. `late`: how much of a round it is behind."""
        spots = np.asarray(spots, float)
        at = (self.t - 1 - late) % 1 * len(spots)
        i, u = int(at), at - int(at)
        p, a, b, n = (spots[(i + k) % len(spots)] for k in (-1, 0, 1, 2))
        return a + 0.5 * u * (b - p + u * (2 * p - 5 * a + 4 * b - n + u * (3 * (a - b) + n - p)))

    def rest(self, bone):
        return self.bones[bone]["head"]

    def rest_hand(self, side):
        wrist, middle, index, little = (
            self.rest(f"{n}.{side}") for n in ("wrist", "finger3-1", "finger2-1", "finger5-1")
        )
        fingers = unit(middle - wrist)
        thumb = index - little
        thumb = unit(thumb - fingers * (thumb @ fingers))
        palm = np.cross(fingers, thumb) * (1 if side == "L" else -1)
        return np.stack([fingers, palm, thumb], 1)

    def pose(self, want):
        """The body's points in a pose (see place)."""
        self.place(want)
        return self._skin()

    def place(self, want):
        """Turns every bone. `want`, all in world coordinates, everything optional:
        hip (point), pelvis, chest, head (rotations), grip (degrees the fingers curl), and per
        side L / R: hand (the wrist's place), elbow (which way it points), palm (`hand()`),
        foot (the ankle's place), knee (which way), toe (direction), sole (its up)."""
        self.turns, self.moves = {}, {}
        get = want.get
        pelvis = get("pelvis", np.eye(3))
        chest = get("chest", pelvis)
        hips = (self.rest("upperleg01.L") + self.rest("upperleg01.R")) / 2
        self.turns["root"] = pelvis
        self.moves["root"] = np.asarray(get("hip", hips)) - pelvis @ hips
        for i, bone in enumerate(SPINE):
            self._put(bone, between(pelvis, chest, min(1, (i + 1) / 4.5)))
        for i, bone in enumerate(NECK):
            self._put(bone, between(chest, get("head", chest), (i + 1) / 4))
        for side, out in (("L", 1), ("R", -1)):
            self._arm(want, side, out, chest)
            self._leg(want, side, pelvis)
        for bone in self.names:  # face, toes: along with whatever holds them
            if bone not in self.turns:
                parent = self.bones[bone]["parent"]
                while parent not in self.turns:
                    parent = self.bones[parent]["parent"]
                self.turns[bone], self.moves[bone] = self.turns[parent], self.moves[parent]

    def joint(self, name, side):
        """Where a shoulder, elbow, hip or knee is in the current pose."""
        bone, held_by = {
            "shoulder": ("upperarm01", "shoulder01"),
            "elbow": ("lowerarm01", "upperarm02"),
            "hip": ("upperleg01", "pelvis"),
            "knee": ("lowerleg01", "upperleg02"),
        }[name]
        return self.where(f"{held_by}.{side}", self.rest(f"{bone}.{side}"))

    def _put(self, bone, rotation):
        head = self.rest(bone)
        self.turns[bone] = rotation
        self.moves[bone] = self.where(self.bones[bone]["parent"], head) - rotation @ head

    def where(self, bone, rest_point):
        """Where a point that goes with `bone` is in the current pose."""
        return self.turns[bone] @ np.asarray(rest_point, float) + self.moves[bone]

    def _arm(self, want, side, out, chest):
        name = lambda n: f"{n}.{side}"  # noqa: E731
        target = want.get("hand" + side)
        lift = 0
        if target is not None:  # the shoulder blade follows an arm that goes up
            shoulder = self.where("spine01", self.rest(name("upperarm01")))
            down = -unit(chest.T @ (np.asarray(target) - shoulder))[1]
            raised = np.degrees(np.arccos(np.clip(down, -1, 1)))
            lift = np.clip((raised - 55) * 0.34, -4, 34) * (1 if down < 0.9 else 0.4)
        lift = want.get("shrug", lift)
        girdle = chest @ turn(Z, out * lift * 0.75)
        self._put(name("clavicle"), girdle)
        self._put(name("shoulder01"), girdle @ turn(Z, out * lift * 0.45))

        a, b, c = (self.rest(name(n)) for n in ("upperarm01", "lowerarm01", "wrist"))
        upper, lower = b - a, c - b
        hinge = np.cross(upper, lower)
        if target is None:
            to_elbow, to_wrist, new_hinge = upper, lower, hinge
        else:
            start = self.where(name("shoulder01"), a)
            elbow, wrist, reach, pole = two_bones(
                start,
                target,
                np.linalg.norm(upper),
                np.linalg.norm(lower),
                want["elbow" + side],
            )
            to_elbow, to_wrist = elbow - start, wrist - elbow
            new_hinge = np.cross(to_elbow, to_wrist)
            if np.linalg.norm(np.cross(unit(to_elbow), unit(to_wrist))) < 0.03:
                new_hinge = np.cross(to_elbow, reach * 1e-3 - pole)
        upper_turn = frame(to_elbow, new_hinge) @ frame(upper, hinge).T
        lower_turn = frame(to_wrist, new_hinge) @ frame(lower, hinge).T
        held = self.turns[name("shoulder01")]
        # The shoulder's own muscles turn with the arm only a little.
        self._put(
            name("upperarm01"), between(swing(held @ upper, to_elbow) @ held, upper_turn, 0.22)
        )
        self._put(name("upperarm02"), upper_turn)
        self._put(name("lowerarm01"), lower_turn)
        palm = want.get("palm" + side)
        wrist_turn = lower_turn if palm is None else np.asarray(palm) @ self.rest_hand(side).T
        # The part of the hand's turn that is about the forearm runs up into it.
        axis = unit(lower)
        q = Rotation.from_matrix(lower_turn.T @ wrist_turn).as_quat()
        twist = np.append(axis * (q[:3] @ axis), q[3])
        twist = Rotation.from_quat(twist / np.linalg.norm(twist)).as_matrix()
        self._put(name("lowerarm02"), lower_turn @ between(np.eye(3), twist, 0.62))
        self._put(name("wrist"), wrist_turn)
        self._fingers(side, want.get("grip", 18))

    def _fingers(self, side, curl):
        fingers, palm, thumb = self.rest_hand(side).T
        axis = np.cross(fingers, palm)
        wrist = self.turns[f"wrist.{side}"]
        for i in range(1, 5):
            self._put(f"metacarpal{i}.{side}", wrist)
        for i in range(2, 6):
            for j, bend in ((1, 1.0), (2, 2.15), (3, 2.9)):
                self._put(f"finger{i}-{j}.{side}", wrist @ turn(axis, curl * bend))
        inward = turn(thumb * 0.4 + fingers, (-1 if side == "L" else 1) * min(curl, 60) * 0.35)
        for j in (1, 2, 3):
            self._put(f"finger1-{j}.{side}", wrist @ inward @ turn(axis, min(curl, 60) * 0.35 * j))

    def _leg(self, want, side, pelvis):
        name = lambda n: f"{n}.{side}"  # noqa: E731
        self._put(name("pelvis"), pelvis)
        a, b, c = (self.rest(name(n)) for n in ("upperleg01", "lowerleg01", "foot"))
        upper, lower = b - a, c - b
        target = want.get("foot" + side)
        if target is None:
            to_knee, to_ankle, hinge = pelvis @ upper, pelvis @ lower, pelvis @ X
        else:
            start = self.where(name("pelvis"), a)
            knee, ankle, reach, pole = two_bones(
                start,
                target,
                np.linalg.norm(upper),
                np.linalg.norm(lower),
                want.get("knee" + side, Z),
            )
            to_knee, to_ankle = knee - start, ankle - knee
            hinge = np.cross(reach, pole)
            if hinge @ (pelvis @ X) < -0.2:
                hinge = -hinge
        upper_turn = frame(to_knee, hinge) @ frame(upper, X).T
        lower_turn = frame(to_ankle, hinge) @ frame(lower, X).T
        self._put(
            name("upperleg01"), between(swing(pelvis @ upper, to_knee) @ pelvis, upper_turn, 0.6)
        )
        self._put(name("upperleg02"), upper_turn)
        self._put(name("lowerleg01"), lower_turn)
        self._put(name("lowerleg02"), lower_turn)
        foot, toe = lower_turn, want.get("toe" + side)
        if toe is not None:
            rest_toe = self.rest(name("toe2-1")) - self.rest(name("foot"))
            foot = frame(toe, want.get("sole" + side, Y)) @ frame(rest_toe * [1, 0, 1], Y).T
        self._put(name("foot"), foot)

    def _skin(self):
        """Dual quaternions: joints bend without collapsing."""
        turns = Rotation.from_matrix([self.turns[b] for b in self.names]).as_quat()
        turns = turns[:, [3, 0, 1, 2]]
        w, xyz = turns[:, :1], turns[:, 1:]
        move = np.array([self.moves[b] for b in self.names])
        dual = 0.5 * np.c_[-(move * xyz).sum(1), move * w + np.cross(move, xyz)]
        main = turns[self.weights.argmax(1)]
        sign = np.where(np.einsum("ik,vk->vi", turns, main) < 0, -1, 1)
        weights = self.weights * sign
        real, dual = weights @ turns, weights @ dual
        size = np.linalg.norm(real, axis=1, keepdims=True)
        real, dual = real / size, dual / size
        w, xyz, p = real[:, :1], real[:, 1:], self.points
        turned = p + 2 * np.cross(xyz, np.cross(xyz, p) + w * p)
        return turned + 2 * (w * dual[:, 1:] - dual[:, :1] * xyz + np.cross(xyz, dual[:, 1:]))
