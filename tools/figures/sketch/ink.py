"""Lines out of the buffers, and strokes by hand."""

import math

import cairocffi as cairo
import cv2
import numpy as np
from skimage.morphology import skeletonize
from world import FLOOR, HAIR, LOW, SKIN, TOP


def groups(B):
    g = B["pid"].copy()
    m = g >= 20
    g[m] = 100 + (B["sid"][m] % 100000)
    return g


def noise1(n, scale, rng):
    k = max(2, int(n / scale) + 3)
    v = rng.normal(size=k)
    x = np.linspace(0, k - 1.001, n)
    i = x.astype(int)
    f = x - i
    f = f * f * (3 - 2 * f)
    return v[i] * (1 - f) + v[np.minimum(i + 1, k - 1)] * f


def edges(B):
    """(outline, where one thing is in front of another, seams and hems, sharp edges) as thin masks."""
    d = np.where((B["pid"] == 0) | (B["pid"] == FLOOR), 1e4, B["depth"]).astype(np.float32)
    g = np.where(B["pid"] == FLOOR, 0, groups(B))
    nv = B["nv"]
    H, W = d.shape
    out = np.zeros((H, W), bool)
    occ = out.copy()
    hem = out.copy()
    cre = out.copy()
    gear = B["pid"] >= 20
    for ax in (0, 1):
        a = [slice(None)] * 2
        b = [slice(None)] * 2
        a[ax] = slice(0, -1)
        b[ax] = slice(1, None)
        a, b = tuple(a), tuple(b)
        j = d[b] - d[a]
        back = (g[a] == 0) | (g[b] == 0)
        both = g[a] != g[b]
        s = np.abs(np.diff(d, axis=ax))
        s0 = np.roll(s, 1, ax)
        s2 = np.roll(s, -1, ax)
        thr = 0.055 + 2.2 * np.minimum(np.minimum(s0, s2), 0.5)
        jump = np.abs(j) > thr
        for near, far, sg in ((a, b, 1), (b, a, -1)):
            f = j * sg > 0
            m = np.zeros((H, W), bool)
            m[near] = back & both & f
            out |= m
            m = np.zeros((H, W), bool)
            m[near] = jump & ~back & f
            occ |= m
        m = np.zeros((H, W), bool)
        m[a] = both & ~back & ~jump
        if B["sex"] == "male":  # short hair fades into the skin, without a line
            m[a] &= B["pid"][a] + B["pid"][b] != HAIR + SKIN
        hem |= m
        c = (nv[a] * nv[b]).sum(-1) < 0.93
        m = np.zeros((H, W), bool)
        m[a] = c & ~both & ~jump & gear[a] & gear[b] & ~back
        cre |= m
    return out, occ, hem, cre


def folds(B, sig=5.0, parts_=(SKIN, LOW, TOP, HAIR), lo=0.0009):
    """Where the surface turns in: the lines someone draws inside a body."""
    f = B["nv"][..., 2]
    m = np.isin(B["pid"], parts_)
    w = cv2.GaussianBlur(m.astype(np.float32), (0, 0), sig)
    s = cv2.GaussianBlur(np.where(m, f, 0).astype(np.float32), (0, 0), sig) / np.maximum(w, 1e-3)
    xx = cv2.Sobel(s, cv2.CV_32F, 2, 0, ksize=3) / 4
    yy = cv2.Sobel(s, cv2.CV_32F, 0, 2, ksize=3) / 4
    xy = cv2.Sobel(s, cv2.CV_32F, 1, 1, ksize=3) / 4
    t = np.sqrt(((xx - yy) / 2) ** 2 + xy**2)
    l = (xx + yy) / 2 + t
    th = 0.5 * np.arctan2(2 * xy, xx - yy)
    dx, dy = np.cos(th), np.sin(th)
    yy0, xx0 = np.mgrid[0 : f.shape[0], 0 : f.shape[1]].astype(np.float32)
    a = cv2.remap(
        s, xx0 + dx.astype(np.float32) * 1.5, yy0 + dy.astype(np.float32) * 1.5, cv2.INTER_LINEAR
    )
    b = cv2.remap(
        s, xx0 - dx.astype(np.float32) * 1.5, yy0 - dy.astype(np.float32) * 1.5, cv2.INTER_LINEAR
    )
    valley = (s <= a) & (s <= b) & (l > lo)
    inner = cv2.erode(m.astype(np.uint8), np.ones((3, 3)), iterations=int(sig * 1.1)) > 0
    return valley & inner, l


def trace(mask, least=14, smooth=4.0, bend=0.2):
    """A mask of thin lines as smooth paths, as long as they go."""
    sk = skeletonize(mask)
    H, W = sk.shape
    pts = np.argwhere(sk)
    left = set(map(tuple, pts))
    nb = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
    pad = np.pad(sk, 1).astype(np.uint8)
    cnt = sum(np.roll(np.roll(pad, dy, 0), dx, 1) for dy, dx in nb)[1:-1, 1:-1]
    order = sorted(map(tuple, pts), key=lambda p: cnt[p] != 1)
    out = []

    def walk(p):
        line = [p]
        left.discard(p)
        while True:
            y, x = line[-1]
            c = [(y + a, x + b) for a, b in nb if (y + a, x + b) in left]
            if not c:
                break
            if len(line) > 4:
                k = line[-min(len(line), 9)]
                v = np.array([y - k[0], x - k[1]], float)
                v /= np.linalg.norm(v) + 1e-9
                c.sort(
                    key=lambda q: -((q[0] - y) * v[0] + (q[1] - x) * v[1])
                    / math.hypot(q[0] - y, q[1] - x)
                )
            if (
                len(line) > 4
                and ((c[0][0] - y) * v[0] + (c[0][1] - x) * v[1])
                / math.hypot(c[0][0] - y, c[0][1] - x)
                < bend
            ):
                break
            for q in c[1:]:
                if abs(q[0] - c[0][0]) + abs(q[1] - c[0][1]) <= 1 and cnt[q] <= 2:
                    left.discard(q)
            line.append(c[0])
            left.discard(c[0])
        return line

    for p in order:
        if p not in left:
            continue
        a = walk(p)
        if cnt[p] != 1:
            b = walk(p) if any((p[0] + i, p[1] + j) in left for i, j in nb) else [p]
            a = b[::-1] + a[1:]
        if len(a) < least:
            continue
        q = np.array(a, float)[:, ::-1]
        closed = np.hypot(*(q[0] - q[-1])) < 4 and len(q) > 40
        r = int(smooth * 3)
        k = np.exp(-0.5 * (np.arange(-r, r + 1) / smooth) ** 2)
        k /= k.sum()
        if closed:
            e = np.vstack([q[-r:], q, q[:r]]) if len(q) > r else q
        else:
            e = (
                np.vstack([2 * q[0] - q[1 : r + 1][::-1], q, 2 * q[-1] - q[-r - 1 : -1][::-1]])
                if len(q) > r + 1
                else None
            )
        if e is not None and len(e) == len(q) + 2 * r:
            q = np.stack([np.convolve(e[:, i], k, "valid") for i in (0, 1)], 1)
        if closed:
            q = np.vstack([q, q[:1]])
        out.append(q[::2] if len(q) > 8 else q)
    return out


class Layer:
    """One see-through sheet strokes are drawn on (how much of the colour is there)."""

    def __init__(s, W, H):
        s.W, s.H = W, H
        s.surf = cairo.ImageSurface(cairo.FORMAT_A8, W, H)
        s.c = cairo.Context(s.surf)

    def stroke(s, q, w, a=1.0):
        """w: width at every point"""
        if len(q) < 2:
            return
        t = np.gradient(q, axis=0)
        n = np.stack([-t[:, 1], t[:, 0]], 1)
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
        h = np.broadcast_to(w, len(q))[:, None] / 2
        l = np.vstack([q + n * h, (q - n * h)[::-1]])
        c = s.c
        c.set_source_rgba(0, 0, 0, a)
        c.move_to(*l[0])
        [c.line_to(x, y) for x, y in l[1:]]
        c.close_path()
        c.fill()

    def get(s):
        s.surf.flush()
        st = s.surf.get_stride()
        return (
            np.frombuffer(s.surf.get_data(), np.uint8).reshape(s.H, st)[:, : s.W].astype(np.float32)
            / 255
        )


def taper(n, a=0.18, b=0.3, least=0.15):
    x = np.linspace(0, 1, n)
    return least + (1 - least) * np.minimum(
        np.clip(x / a, 0, 1) ** 0.7, np.clip((1 - x) / b, 0, 1) ** 0.7
    )


def by_hand(q, rng, amp=1.0, long=70):
    n = len(q)
    step = np.hypot(*np.diff(q, axis=0).T).mean() if n > 1 else 1
    k = long / max(step, 0.5)
    return (
        q
        + np.stack([noise1(n, k, rng), noise1(n, k, rng)], 1)
        * amp
        * np.sin(np.linspace(0, np.pi, n))[:, None] ** 0.3
    )


def paper(H, W, seed=1, scale=1.0):
    """The tooth of drawing paper, 0..1, flat histogram."""
    r = np.random.default_rng(seed)
    f = np.zeros((H, W), np.float32)
    for s, a in ((0.8, 0.5), (1.6, 1.0), (3.2, 0.8), (7, 0.35)):
        x = cv2.GaussianBlur(r.normal(size=(H, W)).astype(np.float32), (0, 0), s * scale)
        f += a * x / x.std()
    lo = np.quantile(f[::4, ::4], np.linspace(0, 1, 257))
    return np.interp(f, lo, np.linspace(0, 1, 257)).astype(np.float32)


def cloud(H, W, seed, sizes=((40, 1.0), (90, 1.0), (16, 0.4))):
    r = np.random.default_rng(seed)
    f = np.zeros((H, W), np.float32)
    for s, a in sizes:
        h, w = int(H * 4 / s) + 4, int(W * 4 / s) + 4
        x = cv2.GaussianBlur(r.normal(size=(h, w)).astype(np.float32), (0, 0), 1.6)
        x = cv2.resize(x, (W, H), interpolation=cv2.INTER_CUBIC)
        f += a * x / x.std()
    return f / f.std()


def field(B, sig=9, base=52, w=0.10):
    """Which way strokes run: with the fibres on a muscle, evenly slanted elsewhere (degrees)."""
    v = B["fib"].astype(np.float32)
    on = (np.abs(v).sum(-1) > 0) & np.isin(B["pid"], (SKIN, LOW, TOP, HAIR))
    a = np.arctan2(v[..., 1], v[..., 0])
    c, s = np.where(on, np.cos(2 * a), 0).astype(np.float32), np.where(on, np.sin(2 * a), 0).astype(
        np.float32
    )
    b = math.radians(-base)
    c = cv2.GaussianBlur(c, (0, 0), sig) + w * math.cos(2 * b)
    s = cv2.GaussianBlur(s, (0, 0), sig) + w * math.sin(2 * b)
    th = 0.5 * np.arctan2(s, c)
    th = np.where(np.isin(B["pid"], (SKIN, LOW, TOP, HAIR)), th, b)
    return th.astype(np.float32)
