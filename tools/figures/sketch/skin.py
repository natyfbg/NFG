"""The posed body with everything MakeHuman's base has: skin, tights and hair shapes, eyes."""

import json

import body as B
import mesh
import numpy as np


def build_full(sex, muscle):
    """(points, faces, their groups, weights) of the whole base mesh, helpers included."""
    points, faces, groups = B._base()
    for o in ("caucasian", "african", "asian"):
        B._shape(points, f"{o}-{sex}-young", 1 / 3)
    B._shape(points, f"universal-{sex}-young-maxmuscle-averageweight", muscle)
    if muscle < 1:
        B._shape(points, f"universal-{sex}-young-averagemuscle-averageweight", 1 - muscle)
    B._shape(points, f"proportions/{sex}-young-maxmuscle-averageweight-idealproportions", 1)
    r = json.load(open(B.DATA / "rigs" / "default.mhskel"))
    w = json.load(open(B.DATA / "rigs" / "default_weights.mhw"))["weights"]
    if sex == "female":
        points = B._to_size(points, r["joints"], w)
    return points, faces, groups, w


class Skin:
    """One group of the base mesh, split finer, that follows a rig.Body."""

    def __init__(s, body, points, faces, groups, w, names, times=2):
        keep = [i for i, g in enumerate(groups) if g in names]
        used = sorted({p for i in keep for p in faces[i]})
        new = {o: i for i, o in enumerate(used)}
        s.points = points[used]
        W = np.zeros((len(used), len(body.names)))
        for n, pairs in w.items():
            if n in body.names:
                j = body.names.index(n)
                for i, x in pairs:
                    if int(i) in new:
                        W[new[int(i)], j] = x
        tot = W.sum(1, keepdims=True)
        s.weights = W / np.maximum(tot, 1e-9)
        s.body = body
        f = [[new[p] for p in faces[i]] for i in keep]
        s.matrix, s.quads, s.source = mesh.smooth(len(used), f, times)
        s.rest = s.matrix @ s.points

    def posed(s):
        b = s.body
        keep = (b.points, b.weights)
        b.points, b.weights = s.points, s.weights
        try:
            return s.matrix @ b._skin()
        finally:
            b.points, b.weights = keep
