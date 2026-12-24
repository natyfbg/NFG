"""Makes the exercises' moving pictures: `python move.py [slug ...]` (none: all). See README.md.

A moving picture is the picture's shapes at a few moments of the movement. Whoever plays it
(static/js/moving.js, the app's MovingPicture.tsx) goes from one moment to the next.
"""

import json
import sys

import cv2
import draw
import numpy as np
import scene
from poses import HOLD, POSES, QUICK, ROUND

OUT = draw.OUT / "a"
SIZE = (400, 500)
SCALE = 2  # points are whole numbers, this many for every unit of the picture
THERE, AROUND = 6, 8  # moments of a movement that goes there and back, or round and round
STEP = 0.5  # decimetres between two points of an outline
PAINTS = draw.paints("")  # "" stands for the exercise's own colour
NUMBERS = list(PAINTS)


def moments(name, pose, body):
    if name in ROUND:
        return 1 + np.arange(AROUND) / AROUND
    body.t = 1
    return np.linspace(0, pose(body)[2].get("to", 1), THERE)


def evenly(ring, count):
    """A ring as `count` evenly spaced points on its curve."""
    line = scene.curve(ring)
    ends = np.vstack([line, line[:1]])
    along = np.r_[0, np.cumsum(np.hypot(*np.diff(ends, axis=0).T))]
    at = np.linspace(0, along[-1], count, endpoint=False)
    return np.stack([np.interp(at, along, ends[:, i]) for i in (0, 1)], 1), along[-1]


def along_with(rings, closed):
    """The rings of one shape (None where it isn't there), each with the same number of
    points, starting at the same spot of the outline."""
    longest = max(evenly(r, 8)[1] for r in rings if r is not None)
    count = max(7, round(longest / STEP))
    fine = 6 * count
    dense = [None if r is None else evenly(r, fine)[0] for r in rings]
    there = [i for i, d in enumerate(dense) if d is not None]
    # How far every ring is turned against the one before it.
    flat = {i: (d := dense[i] - dense[i].mean(0))[:, 0] + 1j * d[:, 1] for i in there}

    def turned(a, b):
        match = np.fft.ifft(np.fft.fft(flat[b]) * np.conj(np.fft.fft(flat[a]))).real
        by = int(match.argmax())
        return by if by <= fine / 2 else by - fine

    starts, at = {there[0]: 0}, 0
    for a, b in zip(there, there[1:]):
        at += turned(a, b)
        starts[b] = at
    if closed and len(there) > 1:  # the last one has to meet the first one again
        off = at + turned(there[-1], there[0])
        off = (off + fine / 2) % fine - fine / 2
        for i, b in enumerate(there):
            starts[b] -= round(off * i / len(there))
    out = [None] * len(rings)
    for i in there:
        ring = np.roll(dense[i], -starts[i], 0)[::6]
        before, after = np.roll(ring, 1, 0), np.roll(ring, -1, 0)
        out[i] = ring + (2 * ring - before - after) / 6
    return out


def gone(rings, homes):
    """Where a shape isn't there it is a dot, on its limb where it was last seen."""
    there = [i for i, r in enumerate(rings) if r is not None]
    for i, ring in enumerate(rings):
        if ring is None:
            near = min(there, key=lambda j: abs(j - i))
            spot = rings[near].mean(0) + homes[i] - homes[near]
            rings[i] = np.repeat(spot[None], len(rings[near]), 0)
    return rings


def moving(body, name, pose, role):
    times, closed = moments(name, pose, body), name in ROUND
    frame = scene.frame_of(body, pose, SIZE, times)
    scale = SIZE[1] * SCALE / frame[1]
    seen = []
    for body.t in times:
        seen.append(scene.layers_of(body, pose, role, SIZE, frame))
    body.t = 1
    names = list(dict.fromkeys(n for layers, _ in seen for n, *_ in layers))
    layers = [{n: rest for n, *rest in some} for some, _ in seen]
    if not any(
        s.paint == "main" for some in layers for shapes, *_ in some.values() for s in shapes
    ):
        for some in layers:
            for rest in some.values():
                rest[0] = [s._replace(paint="main") if s.paint == "helping" else s for s in rest[0]]

    # The shapes: every limb's own, then the joints.
    shapes, of = [], {}
    for n in names:
        homes = []
        for some in layers:
            home = some[n][0][0].ring.mean(0) if n in some and some[n][0] else None
            homes.append(home)
        first = next((h for h in homes if h is not None), None)
        if first is None:
            continue
        homes = [first if h is None else h for h in homes]
        kinds = {}
        for i, some in enumerate(layers):
            for s in some[n][0] if n in some else ():
                kinds.setdefault(s.name, [None] * len(times))[i] = s
        of[n] = []
        for one in kinds.values():
            real = [s for s in one if s is not None]
            size = max(cv2.contourArea(s.ring.astype(np.float32)) for s in real)
            if len(real) == 1 and len(times) > 2 and size < 0.4:
                continue  # a glimpse
            paint = max({s.paint for s in real}, key=[s.paint for s in real].count)
            rings = along_with([None if s is None else s.ring for s in one], closed)
            of[n].append(len(shapes))
            shapes.append((paint, gone(rings, homes)))
    of["joints"] = []
    for spots in zip(*(fillers for _, fillers in seen)):
        of["joints"].append(len(shapes))
        # a dot's third number is its radius
        shapes.append(("base", [np.r_[s.ring[0], s.ring[1]][None] for s in spots]))

    names = [n for n in names if of.get(n)]
    data = dict(
        size=[n * SCALE for n in SIZE],
        round=closed,
        still=0 if closed else int(np.abs(times - 1).argmin()),
        seconds=QUICK.get(name, 1.2),
        halo=round(2 * scene.HALO * scale, 1),
        paints=list(PAINTS.values()),
        body=len(PAINTS) - len(draw.GEAR),  # paints from here on are equipment
        paint=[NUMBERS.index(p) for p, _ in shapes],
        order=_orders(names, layers, of),
    )
    # Every shape's points at the first moment, then how far each moves to the next.
    points = []
    for _, rings in shapes:
        whole = [np.rint(r * scale).astype(int).ravel() for r in rings]
        points.append([w.tolist() for w in [whole[0], *(b - a for a, b in zip(whole, whole[1:]))]])
    data["points"] = [["" if not any(m) else m for m in p] for p in points]
    return data


def _orders(names, layers, of):
    """What to draw at every moment (see scene.stacked): shape numbers, and for the clear
    space around a shape its number below zero (-1 - number). Left out where nothing changes."""
    n = len(names)
    sums = np.zeros((len(layers), n, n))
    away = np.zeros(n)
    touching = set()
    for k, some in enumerate(layers):
        have = [i for i, name in enumerate(names) if name in some]
        depths = [some[names[i]][2] for i in have]
        sums[k][np.ix_(have, have)] = scene.votes(depths)
        away[have] += [scene.depth_of(d) for d in depths]
        for a in have:
            for b in have:
                if ":" in names[a] and ":" not in names[b]:
                    over = some[names[a]][1] & some[names[b]][1]
                    if over.any():
                        touching.add((names[a], names[b]))
    whole = sums.sum(0)
    out, before = [], None
    for k in range(len(layers)):
        # A moment has its own say only where it's clear, so that nothing flickers.
        clear = np.abs(sums[k]) > 0.25 * np.abs(sums).max(0)
        order = scene.sort(np.where(clear & (sums[k] != 0), sums[k], whole), away, names)
        now = []
        for name in scene.stacked(names, order, lambda a, b: (a, b) in touching):
            now += [-1 - of[name[1:]][0]] if name[0] == "-" else of[name]
        out.append(0 if now == before else now)
        before = now
    return out


def run(names):
    bodies = {sex: scene.figure(sex) for sex in ("male", "female")}
    docs = draw.exercises()
    OUT.mkdir(exist_ok=True)
    for name in names or [n for n in POSES if n not in HOLD]:
        main, helping, _ = draw.bodyglyphs.exercise_args(docs[name])
        body = bodies[draw.who(main, helping)]
        data = moving(body, name, POSES[name], draw.roles(main, helping))
        text = json.dumps(data, separators=(",", ":"))
        (OUT / f"{name}.json").write_text(text + "\n", encoding="utf-8")
        print(name, f"{len(text) / 1024:.1f} KB", flush=True)


if __name__ == "__main__":
    run(sys.argv[1:])
