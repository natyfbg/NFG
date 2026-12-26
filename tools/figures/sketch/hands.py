"""Hands that hold: every finger bone lies against the bar, the thumb comes round the other way."""

import math

import numpy as np
from rig import swing, turn, unit

SEAT = dict(
    u=-0.13, v=0.20
)  # where the bar's middle is in the hand: from the knuckles, and off the palm (plus its radius)


def local(b, side):
    Rh = b.rest_hand(side)
    w = b.rest(f"wrist.{side}")
    return Rh, w, lambda n: Rh.T @ (b.rest(f"{n}.{side}") - w)


def ends(b, side, i):  # joints of a finger in the hand's own axes, with a tip
    _, _, L = local(b, side)
    j = [L(f"finger{i}-{k}") for k in (1, 2, 3)]
    j.append(j[2] + (j[2] - j[1]) * (0.85 if i > 1 else 0.95))
    return j


def tangent(p, c, R, sense):
    d = c - p
    D = np.hypot(*d)
    base = math.atan2(d[1], d[0])
    a = math.asin(min(1, R / max(D, 1e-6))) if D > R else math.pi / 2 + min(0.5, (R - D) * 2)
    return base - sense * a


def knuckle(b, side):
    return np.mean([ends(b, side, i)[0] for i in (2, 3, 4, 5)], 0)


def grasp(b, side, rb=0.14):
    Rh, _, _ = local(b, side)
    W = b.turns[f"wrist.{side}"]
    k = knuckle(b, side)
    c = np.array([k[0] + SEAT["u"], SEAT["v"] + rb])
    for i in (2, 3, 4, 5):
        J = ends(b, side, i)
        rf = 0.105 if i < 5 else 0.09
        p = J[0][:2].copy()
        for n in range(3):
            v = J[n + 1] - J[n]
            L = np.linalg.norm(v)
            rest = math.atan2(v[1], v[0])
            a = tangent(p, c, rb + rf, 1)
            a = rest + ((a - rest + math.pi) % (2 * math.pi) - math.pi)
            if n == 0:
                a = max(rest - 0.1, min(a, rest + 1.75))
            delta = a - rest
            axis = Rh[:, 2]
            sg = np.sign(np.dot(np.cross(Rh[:, 0], Rh[:, 1]), axis))
            b._put(f"finger{i}-{n+1}.{side}", W @ turn(axis * sg, math.degrees(delta)))
            p = p + L * np.array([math.cos(a), math.sin(a)])
    J = ends(b, side, 1)
    p = J[0].copy()
    rt = 0.125
    t_goal = ends(b, side, 2)[0][2] + 0.24
    for n in range(3):
        v = J[n + 1] - J[n]
        L = np.linalg.norm(v)
        a = tangent(p[:2], c, rb + rt, -1)
        if n == 0:
            d = np.array([0.62, 0.55, 0.42])
        elif n == 1:
            d = np.array([math.cos(a), math.sin(a), np.clip((t_goal - p[2]) / L, -0.35, 0.35)])
        else:
            d = np.array([math.cos(a), math.sin(a), -0.05])
        d = unit(d)

        world = W @ (Rh @ swing(v, d) @ Rh.T)
        b._put(f"finger1-{n+1}.{side}", world)
        p = p + d * L


def flat(b, side, up=np.array([0, 1.0, 0])):
    """Fingers along the floor, a little apart."""
    Rh, _, _ = local(b, side)
    W = b.turns[f"wrist.{side}"]

    for i in range(1, 6):
        J = ends(b, side, i)
        spread = {1: 0, 2: 0.10, 3: 0.02, 4: -0.06, 5: -0.15}[i]
        for n in range(3):
            v = W @ Rh @ (J[n + 1] - J[n])
            d = v - up * (v @ up)
            if i > 1:
                d = unit(d) + spread * unit(W @ Rh[:, 2])
            b._put(f"finger{i}-{n+1}.{side}", swing(v, d) @ W)


def open_(b, side, curl=9):
    """An open hand: fingers nearly straight and together, not limp."""
    Rh, _, _ = local(b, side)
    W = b.turns[f"wrist.{side}"]
    for i in (2, 3, 4, 5):
        J = ends(b, side, i)
        for n in range(3):
            v = J[n + 1] - J[n]
            L = math.hypot(v[0], v[1])
            a = math.radians(curl) * (n + 0.6)
            d = np.array([L * math.cos(a), L * math.sin(a), v[2] * 0.55])
            b._put(f"finger{i}-{n+1}.{side}", W @ Rh @ swing(v, d) @ Rh.T)


def toes(b):
    """Toes that would go through the floor bend up instead."""
    for side in "LR":
        T = [n for n in b.names if n.startswith("toe") and n.endswith("." + side)]
        if not T:
            continue
        who = b.weights[:, [b.names.index(n) for n in T]].sum(1) > 0.5
        F = b.turns["foot." + side]
        ax = F @ np.array([1.0, 0, 0])
        y = lambda: b._skin()[who][:, 1].min()
        if not who.any():
            continue
        y0 = y()
        if y0 > -0.06 or y0 < -2.2:
            continue

        def put(a):
            R = turn(ax, a) @ F
            c = np.mean([b.rest(n) for n in T if n[5:7] == "1." or n.split("-")[1][0] == "1"], 0)
            C = b.where("foot." + side, c)
            for n in T:
                b.turns[n] = R
                b.moves[n] = C - R @ c

        put(6)
        s = 1 if y() > y0 else -1
        lo, hi = 0, 62
        for _ in range(7):
            m = (lo + hi) / 2
            put(s * m)
            if y() < -0.04:
                lo = m
            else:
                hi = m
        put(s * hi)


def fist(b, side, cum):
    """Fingers folded into the palm, all together."""
    Rh, _, _ = local(b, side)
    W = b.turns[f"wrist.{side}"]
    axis = Rh[:, 2]
    sg = np.sign(np.dot(np.cross(Rh[:, 0], Rh[:, 1]), axis))
    for i in (2, 3, 4, 5):
        J = ends(b, side, i)
        for n in range(3):
            v = J[n + 1] - J[n]
            rest = math.atan2(v[1], v[0])
            b._put(f"finger{i}-{n+1}.{side}", W @ turn(axis * sg, cum[n] - math.degrees(rest)))


def held(point, solids):
    """Is there anything in this hand?"""
    p = np.asarray(point, float)
    return any(((p > q.min(0) - 0.3) & (p < q.max(0) + 0.3)).all() for q in solids)


def free(want, side):
    """A hand with nothing to do while the other one holds something: it just hangs."""
    other = "R" if side == "L" else "L"
    alone = "fist" + other in want and "fist" + side not in want and "palm" + side not in want
    return alone or side in want.get("relaxed", "")


def settle(b, want, top=None, solids=()):
    """After a pose: put the hands right."""
    for side in "LR":
        if "fist" + side in want:
            f, p, t = np.asarray(want["palm" + side]).T
            k = knuckle(b, side)
            rb = want.get("bar", 0.14)
            want["hand" + side] = (
                np.asarray(want["fist" + side], float)
                - f * (k[0] + SEAT["u"])
                - p * (SEAT["v"] + rb)
                - t * (k[2] + 0.02)
            )
    b.place(want)
    top = want.get("on", top)
    for side in "LR":
        if (
            "fist" + side in want
            and not want.get("holds")
            and not held(want["fist" + side], solids)
        ):
            grasp(b, side, 0.05)
            fist(
                b,
                side,
                (
                    (78, 168, 222)
                    if want.get("grip", 88) >= 80 or "grip" not in want
                    else (48, 108, 140)
                ),
            )
        elif "fist" + side in want:
            grasp(b, side, want.get("bar", 0.14))
        elif (
            top is not None
            and "palm" + side in want
            and abs(np.asarray(want["palm" + side])[1, 1]) > 0.75
            and want["hand" + side][1] < top + 1.2
        ):
            names = [
                n.startswith(("finger", "metacarpal", "wrist")) and n.endswith("." + side)
                for n in b.names
            ]
            who = b.weights[:, names].sum(1) > 0.6
            for _ in range(2):
                flat(b, side)
                low = np.percentile(b._skin()[who][:, 1], 4)
                want["hand" + side] = np.asarray(want["hand" + side], float) + [
                    0,
                    top + 0.01 - low,
                    0,
                ]
                b.place(want)
            flat(b, side)
        elif free(want, side):
            open_(b, side, 20)
        elif want.get("grip", 0) >= 60:
            grasp(b, side, 0.05 if want["grip"] >= 80 else 0.26)
            fist(b, side, (78, 168, 222) if want["grip"] >= 80 else (42, 98, 130))
        elif not want.get("grip"):
            open_(b, side)
    toes(b)
