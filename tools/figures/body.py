"""The MakeHuman base body (CC0): points, faces, bones and how the skin follows them.

x: the figure's left, y: up, z: forward. Units are decimetres; it stands about 1.73 m tall.
"""

import json
import os
from pathlib import Path

import numpy as np

DATA = Path(os.environ.get("MAKEHUMAN", Path.home() / "makehuman")) / "makehuman" / "data"


def _base():
    points, faces, groups, uvs, face_uvs, group = [], [], [], [], [], None
    for line in open(DATA / "3dobjs" / "base.obj"):
        kind, *rest = line.split() or [""]
        if kind == "v":
            points.append([float(x) for x in rest[:3]])
        elif kind == "vt":
            uvs.append([float(x) for x in rest[:2]])
        elif kind == "g":
            group = rest[0]
        elif kind == "f":
            corners = [x.split("/") for x in rest]
            faces.append([int(c[0]) - 1 for c in corners])
            face_uvs.append([int(c[1]) - 1 for c in corners])
            groups.append(group)
    return np.array(points), faces, groups, np.array(uvs), face_uvs


def _shape(points, name, amount):
    for line in open(DATA / "targets" / "macrodetails" / f"{name}.target"):
        if line.startswith("#") or not line.strip():
            continue
        i, x, y, z = line.split()
        points[int(i)] += amount * np.array([float(x), float(y), float(z)])


def build(sex="male", muscle=1.0):
    points, faces, groups, uvs, face_uvs = _base()
    for origin in ("caucasian", "african", "asian"):
        _shape(points, f"{origin}-{sex}-young", 1 / 3)
    _shape(points, f"universal-{sex}-young-maxmuscle-averageweight", muscle)
    if muscle < 1:
        _shape(points, f"universal-{sex}-young-averagemuscle-averageweight", 1 - muscle)
    _shape(points, f"proportions/{sex}-young-maxmuscle-averageweight-idealproportions", 1)

    rig = json.load(open(DATA / "rigs" / "default.mhskel"))
    weights = json.load(open(DATA / "rigs" / "default_weights.mhw"))["weights"]
    joints = {k: points[i].mean(0) for k, i in rig["joints"].items()}
    bones = {
        name: {"parent": b["parent"], "head": joints[b["head"]]} for name, b in rig["bones"].items()
    }
    keep = [i for i, g in enumerate(groups) if g == "body"]  # the rest is for fitting clothes
    used = sorted({p for i in keep for p in faces[i]})
    new = {old: i for i, old in enumerate(used)}
    return {
        "points": points[used],
        "faces": [[new[p] for p in faces[i]] for i in keep],
        "uvs": uvs,
        "face_uvs": [face_uvs[i] for i in keep],
        "bones": bones,
        "weights": {
            n: {new[int(i)]: x for i, x in pairs if int(i) in new} for n, pairs in weights.items()
        },
    }
