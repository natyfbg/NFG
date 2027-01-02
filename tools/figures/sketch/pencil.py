"""Coloured pencil (Nate picked it from four sketches, 2026-12-25): a light rub of the colour,
strokes that run with the muscles, and a pencil line that is heavier where it's dark."""

import math

import cv2
import numpy as np
from ink import Layer, by_hand, cloud, edges, field, folds, groups, noise1, paper, taper, trace
from parts import KEYS
from scipy.ndimage import distance_transform_edt
from world import EYE, FLOOR, HAIR, LOW, MAT, SHOE, SKIN, SOCK, TOP, hair_cut, smoothstep

SOLE_Y = -8.10


def hexc(h):
    return np.array([int(h[i : i + 2], 16) for i in (1, 3, 5)], np.float32) / 255


def iso(B, pids, f, where=None):
    r = B["rest"]
    m = np.isin(B["pid"], pids)
    v = f(r)
    H, W = m.shape
    o = np.zeros((H, W), bool)
    for ax in (0, 1):
        a = [slice(None)] * 2
        b = [slice(None)] * 2
        a[ax] = slice(0, -1)
        b[ax] = slice(1, None)
        a, b = tuple(a), tuple(b)
        z = (v[a] > 0) != (v[b] > 0)
        k = np.zeros((H, W), bool)
        k[a] = z & m[a] & m[b] & (np.abs(v[a] - v[b]) < 0.4)
        o |= k
    if where is not None:
        o &= where(r)
    return o


def X(r):
    return np.abs(r[..., 0])


def details(B):
    """Small things someone would draw: soles, laces, waistbands, brows, eyes, mouth."""
    y = lambda r: r[..., 1]
    z = lambda r: r[..., 2]
    out = []
    side = lambda r: X(r) - (1.83 + 0.09 * z(r))
    out.append((iso(B, (SHOE,), lambda r: y(r) - SOLE_Y - 0.03 * smoothstep(1.2, 2.0, z(r))), 1.0))
    out.append(
        (
            iso(
                B,
                (SHOE,),
                lambda r: z(r) - 1.52 + 0.35 * (side(r) / 0.4) ** 2 + 0.25 * (y(r) + 7.9),
                lambda r: y(r) > -7.88,
            ),
            0.7,
        )
    )
    for k in range(4):
        out.append(
            (
                iso(
                    B,
                    (SHOE,),
                    lambda r, k=k: z(r) - (0.62 + 0.17 * k) + 0.10 * np.abs(side(r)),
                    lambda r: (np.abs(side(r)) < 0.20) & (y(r) > -7.86),
                ),
                0.8,
            )
        )
    for s in (-1, 1):
        out.append(
            (
                iso(
                    B,
                    (SHOE,),
                    lambda r, s=s: side(r) - s * (0.25 - 0.03 * z(r)),
                    lambda r: (z(r) > 0.35) & (z(r) < 1.3) & (y(r) > -7.7),
                ),
                0.7,
            )
        )
    for k in (0, 0.2):
        out.append(
            (
                iso(
                    B,
                    (SHOE,),
                    lambda r, k=k: z(r) - (0.15 + k) + 0.75 * (y(r) + 7.5),
                    lambda r: (np.abs(side(r)) > 0.28) & (y(r) < -7.32) & (y(r) > -7.86),
                ),
                0.7,
            )
        )
    for k in range(9):
        out.append(
            (
                iso(
                    B,
                    (SHOE,),
                    lambda r, k=k: z(r) + 0.18 - 0.27 * k + 0.12 * (side(r) / 0.4) ** 2,
                    lambda r: (y(r) < -8.17) & (np.abs(side(r)) < 0.36),
                ),
                0.75,
            )
        )
    if B["sex"] == "male":
        out.append((iso(B, (LOW,), lambda r: y(r) - 1.68), 0.7))
        out.append((iso(B, (LOW,), lambda r: y(r) + 1.60), 0.5))
        out.append(
            (
                iso(
                    B,
                    (LOW,),
                    lambda r: z(r) + 0.05 + 0.0 * y(r),
                    lambda r: (X(r) > 1.2) & (y(r) < 1.66) & (y(r) > -1.58),
                ),
                0.6,
            )
        )
        out.append(
            (
                iso(
                    B,
                    (LOW,),
                    lambda r: r[..., 0],
                    lambda r: (y(r) > 0.2) & (y(r) < 1.66) & (z(r) > 0.3),
                ),
                0.5,
            )
        )
    else:
        out.append((iso(B, (LOW,), lambda r: y(r) - 1.86), 0.7))
        out.append((iso(B, (TOP,), lambda r: y(r) - 3.90), 0.7))
        out.append(
            (
                iso(
                    B,
                    (LOW,),
                    lambda r: z(r) - 0.02,
                    lambda r: (X(r) > 1.1) & (y(r) < 1.8) & (y(r) > -6.1),
                ),
                0.5,
            )
        )
    return out


def face(B):
    """(brows and lashes, iris, pupil, light in the eye)"""
    r = B["rest"]
    x, y, z = X(r), r[..., 1], r[..., 2]
    sk = (B["pid"] == SKIN) & (z > 0.75) & (y > 7.8)
    band = lambda d, w: 1 - smoothstep(w * 0.75, w * 1.25, np.abs(d))
    t = np.clip((x - 0.12) / 0.40, 0, 1)
    thick = 0.013 if B["sex"] == "female" else 0.022
    arch = 8.262 + 0.050 * np.sin(np.pi * np.clip(t * 1.05, 0, 1) ** 1.2) - 0.02 * t
    brow = (
        band(y - arch, thick + 0.020 * np.sin(np.pi * np.clip(t * 0.9 + 0.12, 0, 1)))
        * (x > 0.12)
        * (x < 0.52)
    )
    lash = (
        band(y - (8.090 - 1.5 * (x - 0.30) ** 2), 0.013)
        * smoothstep(0.16, 0.19, x)
        * (1 - smoothstep(0.43, 0.46, x))
    )
    e = B["pid"] == EYE
    q = np.hypot(x - 0.288, y - 8.022)
    g = lambda a, b: np.where(e, 1 - smoothstep(a, b, q), 0)
    return (
        np.where(sk, np.maximum(brow * 0.80, lash), 0).astype(np.float32),
        g(0.070, 0.082).astype(np.float32),
        g(0.030, 0.040).astype(np.float32),
        np.where(
            e,
            1
            - smoothstep(
                0.012, 0.022, np.hypot(r[..., 0] - np.sign(r[..., 0]) * 0.288 + 0.028, y - 8.052)
            ),
            0,
        ).astype(np.float32),
    )


def lips(B):
    r = B["rest"]
    x, y = X(r), r[..., 1] - 7.30
    tall = np.where(y > 0, 0.075 + 0.02 * np.minimum(x / 0.08, 1) - 0.01, 0.125)
    q = np.hypot(x / 0.25, y / tall)
    on = (B["pid"] == SKIN) & (r[..., 2] > 0.85)
    return np.where(on, 1 - smoothstep(0.75, 1.1, q), 0).astype(np.float32)


def short_hair(B):
    """(where he has hair, how far from its edge 0..1, how far to the side in degrees)"""
    m = (B["pid"] == HAIR) & (B["sex"] == "male")
    far, side = np.zeros(m.shape, np.float32), np.zeros(m.shape, np.float32)
    if m.any():
        r = B["rest"][m]
        side[m] = np.degrees(np.arctan2(np.abs(r[:, 0]), r[:, 2] - 0.25))
        long = np.interp(side[m], [0, 35, 60, 180], [0.10, 0.14, 0.62, 0.55])
        far[m] = smoothstep(0, 1, hair_cut(r) / long)
    return m, far, side


def soft(m, s):
    return cv2.GaussianBlur(m.astype(np.float32), (0, 0), s)


def enclosed(m, c, cl, share):
    """A gap `m` in the colour `c` that isn't meant: small, or with colour (nearly) all round.
    `share` is how much of the figure it takes, `cl` where there's cloth."""
    ring = (cv2.dilate(m.astype(np.uint8), np.ones((5, 5))) > 0) & ~m
    if share < 0.009:
        ring &= cl  # a speck at the edge of a leg
    round_it = c[ring].mean() if ring.any() else 0
    return any(share < most and round_it > least for most, least in GAPS)


GAPS = (0.022, 0.55), (0.036, 0.62), (0.05, 0.85)
WAIST = 1.9  # from here up it's the waistband of the shorts or leggings


def whole(A, Z, cl, area, waist):
    """On clothes the working areas are whole areas: small gaps go to the nearest muscle."""
    u = np.maximum(A, Z) > 0.5
    r = int(math.sqrt(area) * 0.045) * 2 + 1
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (r, r))
    c = (cv2.morphologyEx((u & cl).astype(np.uint8), cv2.MORPH_CLOSE, k) > 0) & cl
    # Gaps, each by itself: a thin neck to a bigger one doesn't count.
    gap = (cl & ~c & ~waist).astype(np.uint8)
    neck = int(math.sqrt(area) * 0.022) * 2 + 1
    neck = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (neck, neck))
    count, lab = cv2.connectedComponents(cv2.erode(gap, neck), connectivity=4)
    fill = np.zeros_like(c)
    for i in range(1, count):
        one = (cv2.dilate((lab == i).astype(np.uint8), neck) > 0) & (gap > 0)
        fill |= one & enclosed(one, c, cl, one.sum() / area)
    c |= fill
    new = c & ~u
    if not new.any():
        return A, Z
    y, x = distance_transform_edt(~u, return_indices=True)[1]
    a = np.where(new, (A[y, x] >= Z[y, x]), A > 0.5)
    z = np.where(new, (A[y, x] < Z[y, x]), Z > 0.5)
    A2 = smoothstep(0.4, 0.6, soft(a, 5))
    Z2 = smoothstep(0.4, 0.6, soft(z, 5)) * (1 - A2)
    return np.where(cl, A2, A).astype(np.float32), np.where(cl, Z2, Z).astype(np.float32)


def lit_masks(B, sig=9):
    """Working and helping muscles with a smooth border, clear of the outline of what's in front.
    If the working one is out of sight the helping ones stand in for it."""
    seen = (B["lit"] == 2).sum() / max(1, np.isin(B["pid"], (SKIN, LOW, TOP)).sum())
    if seen < 0.0015 and (B["lit"] == 1).any():
        B["lit"] = np.where(B["lit"] == 1, 2, B["lit"])
    elif seen < 0.022:
        sig = 5
    body = np.isin(B["pid"], (SKIN, LOW, TOP))
    w = np.maximum(soft(body, sig), 1e-3)
    f = lambda k: np.where(body, soft(body & (B["lit"] == k), sig) / w, 0)
    a, b = f(2), f(1)
    A = smoothstep(0.40, 0.60, a).astype(np.float32)
    Z = (smoothstep(0.40, 0.60, b) * (1 - smoothstep(0.40, 0.60, a))).astype(np.float32)
    area = body.sum()
    cl = np.isin(B["pid"], (LOW, TOP))
    if cl.any():
        waist = (B["pid"] == LOW) & (B["rest"][..., 1] > WAIST)
        A, Z = whole(A, Z, cl, area, waist)

    def big(m, least):
        n, lab, st, _ = cv2.connectedComponentsWithStats((m > 0.15).astype(np.uint8))
        most = st[1:, 4].max(initial=0)
        keep = [
            i
            for i in range(1, n)
            if st[i, 4] >= least * area and st[i, 4] >= min(0.12 * most, 0.009 * area)
        ]
        if B["sex"] == "female" and least > 0.01:
            ry = B["rest"][..., 1]
            keep = [
                i
                for i in keep
                if st[i, 4] >= 0.035 * area
                or np.median(
                    ry[(lab == i) & (B["pid"] == SKIN)]
                    if ((lab == i) & (B["pid"] == SKIN)).any()
                    else [0]
                )
                < 3.4
            ]
        return np.where(np.isin(lab, keep), m, 0)

    return big(A, 0.0012 if seen < 0.022 else 0.004), big(Z, 0.012)


def dips(B):
    """Muscles read on the body: a soft dip along the borders between them."""
    m = B["mus"]
    sk = (B["pid"] == SKIN) & (m < 200)
    e = np.zeros(m.shape, bool)
    d = B["depth"]
    for a, b in ((np.s_[:-1, :], np.s_[1:, :]), (np.s_[:, :-1], np.s_[:, 1:])):
        e[a] |= (m[a] != m[b]) & sk[a] & sk[b] & (np.abs(d[a] - d[b]) < 0.05)
    k = soft(e, 4) * 4 + soft(e, 10) * 5
    return np.where(sk, np.clip(k, 0, 1), 0)


def tone(B):
    """How dark every spot is by its light alone, 0..1."""
    l = (
        0.42 * B["ao"] ** 0.8
        + 0.60 * np.clip(B["lam"] * 0.80 + 0.20, 0, 1) * (0.22 + 0.78 * B["sh"])
        + 0.08
    )
    t = 1 - np.clip(l, 0, 1)
    t = t + dips(B) * (0.17 if B["sex"] == "male" else 0.06)
    c = np.isin(B["pid"], (LOW,)) if B["sex"] == "male" else np.zeros(t.shape, bool)
    if c.any():
        w = np.maximum(soft(c, 14), 1e-3)
        t = np.where(c, t * 0.25 + 0.75 * soft(np.where(c, t, 0), 14) / w, t)
    t[B["pid"] == 0] = 0
    f = B["pid"] == FLOOR
    t[f] = np.clip(1 - (0.55 * B["ao"][f] + 0.45 * B["sh"][f]) - 0.06, 0, 1)
    H, W = t.shape
    r = lambda n: np.clip(np.minimum(np.arange(n), n - 1 - np.arange(n)) / (n * 0.13), 0, 1)
    e = np.minimum(r(W)[None, :], np.maximum(r(H)[:, None], 0))
    wob = cloud(H, W, 21, ((60, 1.0), (25, 0.6))) * 0.09
    t[f] *= smoothstep(0.12, 0.75, e + wob)[f]
    return np.clip(t, 0, 1).astype(np.float32)


def hands_mask(B):
    return (np.isin(B["mus"], (201, 202)) | ((B["mus"] >= 200) & (X(B["rest"]) > 3))) & (
        B["pid"] == SKIN
    )


def lines(B):
    """Every line of the drawing: [(path, kind)...], kind: out, occ, hem, edge, fold, detail"""
    o, c, h, r = edges(B)
    hd = cv2.dilate(hands_mask(B).astype(np.uint8), np.ones((9, 9))) > 0
    f, _ = folds(B, 5.5)
    f &= ~hd & ~((B["rest"][..., 1] > 6.9) & (B["pid"] == SKIN))
    f2, _ = folds(B, 2.2, (SKIN,), lo=0.007)
    f2 &= hands_mask(B)
    hf, _ = folds(B, 2.6, (SKIN,), lo=0.0055)
    r0 = B["rest"]
    hf &= (
        (r0[..., 1] > 6.9)
        & (B["pid"] == SKIN)
        & ~((np.abs(X(r0) - 0.31) < 0.24) & (np.abs(r0[..., 1] - 8.10) < 0.24) & (r0[..., 2] > 0.6))
    )
    # From the side, the line along the nose would run down from the eye like a tear.
    nose = (np.abs(np.abs(X(r0)) - 0.33) < 0.16) & (r0[..., 1] > 7.64) & (r0[..., 2] > 1.1)
    hf &= ~nose
    f &= ~((B["pid"] == LOW) & (B["sex"] == "male"))
    near = (
        cv2.dilate(
            (o | c | h).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13))
        )
        > 0
    )
    near2 = cv2.dilate((o | c).astype(np.uint8), np.ones((5, 5))) > 0
    out = []

    def close(m):
        m = cv2.dilate(m.astype(np.uint8), np.ones((3, 3)))
        n, lab, st, _ = cv2.connectedComponentsWithStats(1 - m, connectivity=4)
        small = np.flatnonzero(st[:, 4] < 90)
        return (m > 0) | np.isin(lab, small)

    for m, k, l, s in (
        (o, "out", 18, 2.4),
        (c & ~cv2.dilate(o.astype(np.uint8), np.ones((3, 3))).astype(bool), "occ", 13, 2.4),
        (h & ~near2, "hem", 18, 3),
        (r, "edge", 22, 3),
        (f & ~near, "fold", 44, 5),
        (f2 & ~near2, "finger", 12, 2),
        (hf & ~near2, "face", 16, 2),
    ):
        for q in trace(close(m), l, s):
            if k in ("occ", "edge", "hem") and np.hypot(*np.diff(q, axis=0).T).sum() < 58:
                i = np.clip(q.astype(int), 0, [m.shape[1] - 1, m.shape[0] - 1])
                if (B["pid"][i[:, 1], i[:, 0]] >= 20).mean() > 0.6:
                    continue
                # A dark speck in an armpit or a groin is no line.
                skin = (B["pid"][i[:, 1], i[:, 0]] == SKIN) & ~hd[i[:, 1], i[:, 0]]
                tall = np.abs(r0[i[:, 1], i[:, 0], 1])
                if k == "occ" and (skin & (tall < 6.4)).mean() > 0.6:
                    continue
            out.append((q, k))
    for m, w in details(B):
        out += [
            (q, "detail")
            for q in trace(cv2.dilate((m & ~near2).astype(np.uint8), np.ones((3, 3))) > 0, 14, 3)
        ]
    return out


def weight(q, t, lo=0.7, hi=1.25):
    """Heavier where it's dark."""
    H, W = t.shape
    x, y = np.clip(q[:, 0].astype(int), 0, W - 1), np.clip(q[:, 1].astype(int), 0, H - 1)
    return lo + (hi - lo) * np.clip(t[y, x] * 1.4, 0, 1)


def streams(seeds, th, ok, rng, long, step=3.0, vary=0.35):
    """Short strokes from seeds along the field, all at once: list of paths."""
    if not len(seeds):
        return []
    H, W = th.shape
    n = len(seeds)
    L = (long * (1 + vary * rng.normal(size=n)).clip(0.4, 1.8) / 2 / step).astype(int).clip(2, 60)
    m = L.max()
    P = np.full((n, 2 * m + 1, 2), np.nan, np.float32)
    P[:, m] = seeds
    for sg in (1, -1):
        p = seeds.astype(np.float32).copy()
        a = th[np.clip(p[:, 1].astype(int), 0, H - 1), np.clip(p[:, 0].astype(int), 0, W - 1)] + (
            0 if sg > 0 else np.pi
        )
        live = np.ones(n, bool)
        c0 = ok[np.clip(p[:, 1].astype(int), 0, H - 1), np.clip(p[:, 0].astype(int), 0, W - 1)]
        for i in range(1, m + 1):
            p = p + step * np.stack([np.cos(a), np.sin(a)], 1)
            x, y = p[:, 0].astype(int), p[:, 1].astype(int)
            inb = (x >= 0) & (y >= 0) & (x < W) & (y < H)
            live &= inb & (i <= L)
            xx, yy = np.clip(x, 0, W - 1), np.clip(y, 0, H - 1)
            live &= ok[yy, xx] == c0
            b = th[yy, xx]
            d = (b - a + np.pi / 2) % np.pi - np.pi / 2
            a = a + np.clip(d, -0.25, 0.25)
            P[live, m + sg * i] = p[live]
    out = []
    for k in range(n):
        q = P[k]
        q = q[~np.isnan(q[:, 0])]
        out.append(q)
    return out


def grid(W, H, gap, rng, mask=None, p=None):
    x, y = np.meshgrid(np.arange(gap / 2, W, gap), np.arange(gap / 2, H, gap))
    s = np.stack([x, y], -1).reshape(-1, 2) + rng.uniform(-0.5, 0.5, (x.size, 2)) * gap
    s = s[(s[:, 0] >= 0) & (s[:, 1] >= 0) & (s[:, 0] < W) & (s[:, 1] < H)]
    i = s.astype(int)
    if mask is not None:
        s = s[mask[i[:, 1], i[:, 0]]]
        i = s.astype(int)
    if p is not None:
        s = s[rng.random(len(s)) < p[i[:, 1], i[:, 0]]]
    rng.shuffle(s)
    return s


def region(B):
    """Numbers for areas a stroke shouldn't cross."""
    g = groups(B).astype(np.int32)
    u = (B["pid"] == SHOE) & (
        B["rest"][..., 1] > SOLE_Y + 0.03 * smoothstep(1.2, 2.0, B["rest"][..., 2])
    )
    g = g.copy()
    g[u] = g.max() + 1
    return g


PAL = dict(
    skin=("#f3cfb0", "#d79b74", "#96593f"),
    skinf=("#f0c5a3", "#cd8c66", "#8a4d39"),
    low=("#66717f", "#3e4753", "#20252d"),
    top=("#66717f", "#3e4753", "#20252d"),
    shoe=("#f6f4ef", "#c3c6ca", "#767b83"),
    upper=("#b9c1ca", "#7d8793", "#454d58"),
    hair=("#5a3c2f", "#38261e", "#1d120e"),
    eye=("#f6eee6", "#d3c5ba", "#8f817a"),
    steel=("#dfe4e8", "#98a1a9", "#525a62"),
    rubber=("#737a82", "#434950", "#1f2327"),
    frame=("#b4bbc2", "#767e87", "#3f454c"),
    pad=("#6a727c", "#3d444d", "#1d2126"),
    mat=("#b7c3cc", "#8494a1", "#4d5b67"),
    cloth=("#f1e9dc", "#cdbfa8", "#84755e"),
    bag=("#a9b48c", "#748059", "#3f4830"),
    bottle=("#a9d3ea", "#5f9fc4", "#2f5f80"),
    strap=("#6d6250", "#463e31", "#27221a"),
)


def paint_of(B):
    """Light, middle and dark colour of everything, per pixel."""
    pid = B["pid"]
    H, W = pid.shape
    out = np.ones((3, H, W, 3), np.float32)
    f = B["sex"] == "female"
    for p, k in (
        (SKIN, "skinf" if f else "skin"),
        (LOW, "low"),
        (TOP, "top"),
        (SHOE, "shoe"),
        (SOCK, "shoe"),
        (HAIR, "hair"),
        (EYE, "eye"),
        (MAT["steel"], "steel"),
        (MAT["rubber"], "rubber"),
        (MAT["iron"], "rubber"),
        (MAT["plate"], "frame"),
        (MAT["frame"], "frame"),
        (MAT["pad"], "pad"),
        (MAT["mat"], "mat"),
        (MAT["cloth"], "cloth"),
        (MAT["bag"], "bag"),
        (MAT["strap"], "strap"),
        (MAT["bottle"], "bottle"),
    ):
        m = pid == p
        for i in range(3):
            out[i][m] = hexc(PAL[k][i])
        if p == SHOE:
            u = m & (B["rest"][..., 1] > SOLE_Y + 0.03 * smoothstep(1.2, 2.0, B["rest"][..., 2]))
            for i in range(3):
                out[i][u] = hexc(PAL["upper"][i])
    m, far, _ = short_hair(B)
    if m.any():  # cut short at the sides: the skin comes through
        k = (0.40 + 0.60 * far[m])[:, None]
        for i in range(3):
            out[i][m] = hexc(PAL["skin"][i]) * (1 - k) + out[i][m] * k
    return out


def ramp(P, t):
    """colour at darkness t from (light, middle, dark)"""
    a = np.clip(t * 2, 0, 1)[..., None]
    b = np.clip(t * 2 - 1, 0, 1)[..., None]
    return P[0] * (1 - a) + P[1] * (a - b) + P[2] * b


def shades(color):
    c = hexc(color)
    w = np.ones(3)
    return np.stack(
        [c * 0.62 + w * 0.38, c, c * 0.55 + np.array([0.05, 0.03, 0.05]) * 0.45]
    ).astype(np.float32)


def helper(c):
    """light, middle and dark of a helping muscle"""
    s = shades(c)
    return np.stack(
        [s[0] * 0.62 + 0.38, s[0] * 0.80 + s[1] * 0.10 + 0.10, s[1] * 0.85 + 0.05]
    ).astype(np.float32)


def with_muscles(B, P, main, help_):
    s = shades(B["color"])
    h = helper(B["color"])
    out = P.copy()
    for i in range(3):
        out[i] = out[i] * (1 - main[..., None]) + s[i] * main[..., None]
        k = (help_ * 0.92)[..., None]
        out[i] = out[i] * (1 - k) + h[i] * k
    return out


def pencil(B, seed=3, grain=0.55, gap=7.0):
    """Coloured pencil: strokes along the muscles, over a light rub of the same colour."""
    H, W = B["pid"].shape
    rng = np.random.default_rng(seed)
    t = tone(B)
    M, E = lit_masks(B)
    P = with_muscles(B, paint_of(B), M, E)
    g = paper(H, W, seed, 1.3)
    th = field(B)
    reg = region(B)
    fig = (B["pid"] > 0) & (B["pid"] != FLOOR)
    rgb = np.ones((H, W, 3), np.float32)
    wob = cloud(H, W, seed) * 0.04
    tt = np.clip(t + wob, 0, 1)
    # the rub: the paper shows through where the light falls
    deep = (
        np.isin(B["pid"], (LOW, TOP, HAIR, MAT["rubber"], MAT["pad"], MAT["iron"]))
        & ~(M > 0.5)
        & ~(E > 0.5)
    )
    dens = np.where(fig, 0.50 + 0.50 * tt + 0.30 * M + 0.10 * E + 0.30 * deep, 0)
    k = dens * smoothstep(-0.15, 0.75, dens * 1.15 + 0.25 - g * grain)
    col = ramp(P, np.clip(tt * 0.8, 0, 1))
    k = k[..., None]
    rgb = rgb * (1 - k) + col * k
    cloth = np.isin(B["pid"], (LOW, TOP, SHOE, SOCK)) & ~(M > 0.5) & ~(E > 0.5)
    fdir = np.where(cloth, math.radians(-52) + 0.10 * (cloud(H, W, 9, ((90, 1.0),))), th).astype(
        np.float32
    )
    fdir = np.where(
        (B["pid"] == SKIN) & ~(M > 0.5) & ~(E > 0.5), field(B, 20, 48, 0.55), fdir
    ).astype(np.float32)
    for step, (gp, long, wd, lo, shift, al) in enumerate(
        (
            (gap, 64, 4.6, 0.0, 0.10, 0.42),
            (gap * 0.92, 52, 3.8, 0.30, 0.34, 0.55),
            (gap * 0.9, 40, 3.2, 0.52, 0.62, 0.62),
        )
    ):
        s = grid(
            W,
            H,
            gp,
            rng,
            fig,
            np.clip((tt - lo) * 2.4 + 0.25 * (M > 0.5) * (step < 2) + 0.08 * (step == 0), 0, 1),
        )
        Q = streams(s, fdir, reg * 4 + (M > 0.5) * 2 + (E > 0.5), rng, long)
        cc = ramp(P, np.clip(tt + shift * 0.6, 0, 1))
        bins = 8
        order = np.arange(len(Q)) % bins
        for b in range(bins):  # a few sheets, so strokes cross with their own colour
            L = Layer(W, H)
            idx = np.flatnonzero(order == b)
            for j in idx:
                q = Q[j]
                if len(q) > 2:
                    L.stroke(q, wd * taper(len(q), 0.25, 0.35, 0.25) * rng.uniform(0.75, 1.2), 0.95)
            a = L.get() * al * smoothstep(0, 0.55, 1.05 - g * grain * 1.25)
            a = a[..., None]
            rgb = rgb * (1 - a) + cc * a
    rgb = hairline(B, rgb, t, rng)
    return rgb, fig, t, g, M, E


WIDTH = dict(
    out=6.2, occ=4.6, hem=3.4, edge=2.6, fold=3.0, finger=3.0, face=2.4, detail=2.6, muscle=2.4
)


def finish_lines(
    B,
    rgb,
    t,
    g,
    rng,
    ink,
    w=WIDTH,
    grain=0.5,
    amp=0.9,
    al=0.92,
    Q=None,
):
    H, W = t.shape
    Q = Q or lines(B)
    L = Layer(W, H)
    wt = soft(t, 6)
    for q, k in Q:
        n = len(q)
        ww = (
            w[k]
            * taper(n, 0.16 if k != "fold" else 0.4, 0.22 if k != "fold" else 0.5, 0.28)
            * weight(q, wt)
            * (1 + 0.10 * noise1(n, 14, rng))
        )
        L.stroke(by_hand(q, rng, amp), ww)
    tufts(B, L, rng)
    a = L.get() * al * smoothstep(0, 0.5, 1.12 - g * grain)
    d, iris, pup, spark = face(B)
    mix = lambda c, h, k: c * (1 - k[..., None]) + hexc(h) * k[..., None]
    female = B["sex"] == "female"
    rgb = mix(rgb, "#a9543f" if female else "#9c5a44", lips(B) * (0.42 if female else 0.24))
    rgb = mix(rgb, "#5a3c2b", iris * 0.95)
    rgb = mix(rgb, "#17100e", pup)
    a0 = a[..., None]
    rgb = rgb * (1 - a0) + hexc(ink) * a0
    rgb = mix(rgb, "#33211b", d * 0.92)
    rgb = mix(rgb, "#ffffff", spark * (1 - a))
    return rgb, 1 - (1 - a) * (1 - d)


def hairline(B, rgb, t, rng):
    """No hard line where the hair starts: short hairs over the edge."""
    H, W = t.shape
    hr = B["pid"] == HAIR
    sk = B["pid"] == SKIN
    e = (
        hr
        & (cv2.dilate(sk.astype(np.uint8), np.ones((3, 3))) > 0)
        & (np.abs(B["depth"] - cv2.blur(B["depth"].astype(np.float32), (5, 5))) < 0.12)
    )
    if B["sex"] == "male":
        e &= short_hair(B)[2] < 50
    ys, xs = np.nonzero(e)
    if not len(xs):
        return rgb
    k = rng.choice(len(xs), max(1, int(len(xs) * 0.42)), replace=False)
    th = field(B, 3)
    L = Layer(W, H)
    for x, y in zip(xs[k], ys[k]):
        a = th[y, x]
        d = np.array([math.cos(a), math.sin(a)])
        gx = soft_hair(hr)[y, x]
        d = d if d @ gx > 0 else -d
        n = rng.uniform(10, 20)
        s = np.linspace(-0.55, 0.8, 7)[:, None] * n
        q = (
            np.array([x, y])
            + d * s
            + np.array([-d[1], d[0]]) * (np.linspace(0, 1, 7)[:, None] ** 2) * rng.normal() * 2
        )
        L.stroke(q.astype(float), 2.4 * np.linspace(0.15, 1, 7), 0.9)
    a = L.get() * np.where(hr | sk, 1, 0) * 0.85
    a = a[..., None]
    return rgb * (1 - a) + hexc(PAL["hair"][1]) * a


_sh = {}


def soft_hair(hr):
    k = id(hr)
    if k not in _sh:
        _sh.clear()
        s = soft(hr, 4)
        _sh[k] = np.stack([cv2.Sobel(s, cv2.CV_32F, 1, 0), cv2.Sobel(s, cv2.CV_32F, 0, 1)], -1)
    return _sh[k]


def tufts(B, L, rng):
    """His hair isn't a cap: short ends stand out of its outline."""
    m, far, _ = short_hair(B)
    if not m.any():
        return
    o, c, _, _ = edges(B)
    ys, xs = np.nonzero((o | c) & m & (far > 0.9))
    if not len(xs):
        return
    th = field(B, 5)
    g = soft_hair(m)
    for i in rng.choice(len(xs), max(1, len(xs) // 7), replace=False):
        x, y = xs[i], ys[i]
        out = -g[y, x]
        size = np.linalg.norm(out)
        if size < 1e-4:
            continue
        out = out / size
        d = np.array([math.cos(th[y, x]), math.sin(th[y, x])])
        d = d if d[1] > 0 or abs(d[1]) < 0.2 else -d  # down and away from the crown
        way = out * 0.55 + d * 0.85
        n = rng.uniform(9, 19)
        s = np.linspace(-0.7, 0.55, 7)[:, None] * n
        bend = np.linspace(0, 1, 7)[:, None] ** 2 * rng.normal() * 2
        L.stroke(np.array([x, y]) + way * s + out[::-1] * bend, 3.4 * np.linspace(1, 0.12, 7), 0.95)


def ground(B, rgb, t, rng, g, color="#4d434b", gap=11, al=0.40, ang=-12):
    """The shadow on the floor, in quick slanted strokes."""
    f = B["pid"] == FLOOR
    H, W = t.shape
    s = soft(np.where(f, t, 0), 10) / np.maximum(soft(f, 10), 1e-2)
    p = (np.clip((s - 0.16) * 2.6, 0, 1) * f).astype(np.float32)
    n_, lab, st, _ = cv2.connectedComponentsWithStats((p > 0.06).astype(np.uint8))
    p = np.where(np.isin(lab, np.flatnonzero(st[:, 4] > 0.012 * H * W)), p, 0)
    q = grid(W, H, gap, rng, p > 0.06, p)
    th = np.full((H, W), math.radians(ang), np.float32)
    L = Layer(W, H)
    for l in streams(q, th, f.astype(np.int32), rng, 95):
        if len(l) > 3:
            L.stroke(by_hand(l, rng, 1.2), 3.6 * taper(len(l), 0.3, 0.4, 0.2), 0.8)
    a = (L.get() * al * smoothstep(0, 0.5, 1.0 - g * 0.55))[..., None]
    return rgb * (1 - a) + hexc(color) * a, a[..., 0]


# Borders between muscles that are drawn on a bare body, as someone who knows anatomy would:
# softly, and only these. "|" stands for the line down the middle.
DRAWN = """chest|chest chest_up|chest_up chest-abs1 chest-serr1 chest-serr2 chest-delt_f
chest_up-delt_f abs1-abs2 abs2-abs3 abs3-abs4 abs1|abs1 abs2|abs2 abs3|abs3 abs4|abs4 abs1-serr2
abs1-serr3 abs2-serr3 abs2-obl1 abs3-obl1 abs3-obl2 abs4-obl2 serr1-serr2 serr2-serr3 delt_f-biceps
delt_f-delt_s delt_s-tri_lat delt_s-biceps delt_s-brachialis biceps-brachialis brachialis-tri_lat
rf-vm rf-vl gast_m-gast_l"""


def definition(B, near):
    """Those borders as paths."""
    at = {k: i for i, k in enumerate(KEYS)}
    n = len(KEYS)
    m = B["mus"]
    sk = (B["pid"] == SKIN) & (m < 2 * n)
    kind, right = np.where(sk, m % n, -1), m >= n
    d = B["depth"]
    out = []
    for pair in DRAWN.split():
        middle = "|" in pair
        p, q = (at[k] for k in pair.split("|" if middle else "-"))
        e = np.zeros(m.shape, bool)
        for a, b in ((np.s_[:-1, :], np.s_[1:, :]), (np.s_[:, :-1], np.s_[:, 1:])):
            if middle:
                hit = (kind[a] == p) & (kind[b] == p) & (right[a] != right[b])
            else:
                hit = (kind[a] == p) & (kind[b] == q) | (kind[a] == q) & (kind[b] == p)
            e[a] |= hit & sk[a] & sk[b] & (np.abs(d[a] - d[b]) < 0.06)
        if e.sum() > 24:
            grown = cv2.dilate((e & ~near).astype(np.uint8), np.ones((3, 3))) > 0
            out += trace(grown, 26, 8)
    return out


def defined(B, rgb, t, rng, M, E):
    """A man's bare muscles get a soft line where one ends and the next begins."""
    if B["sex"] != "male":
        return rgb
    H, W = t.shape
    o, c, h, _ = edges(B)
    near = o | c | h
    for m in (M, E):  # the border of a working muscle has a line of its own
        b = (m > 0.5).astype(np.uint8)
        near |= (cv2.dilate(b, np.ones((3, 3))) - b) > 0
    near = cv2.dilate(near.astype(np.uint8), np.ones((15, 15))) > 0
    L = Layer(W, H)
    for q in definition(B, near):
        n = len(q)
        L.stroke(by_hand(q, rng, 1.2), 7.0 * taper(n, 0.45, 0.45, 0.1), 0.35)
        L.stroke(by_hand(q, rng, 1.2), 2.6 * taper(n, 0.4, 0.4, 0.15), 0.8)
    a = (L.get() * 0.42)[..., None]
    return rgb * (1 - a) + rgb * np.array([0.56, 0.40, 0.34], np.float32) * a


def base_alpha(B):
    return (B["pid"] > 0) & (B["pid"] != FLOOR)


def muscle_lines(B, M, E):
    """The border of the working muscles, as lines."""
    out = []
    near = cv2.dilate((edges(B)[0] | edges(B)[1]).astype(np.uint8), np.ones((9, 9))) > 0
    for m in (M, E):
        b = (m > 0.5).astype(np.uint8)
        e = (b - cv2.erode(b, np.ones((3, 3)))) > 0
        e &= ~near
        out += [(q, "muscle") for q in trace(e, 40, 6)]
    return out


def fade(B, a, ink):
    """Where the frame cuts the figure the drawing thins out, as a sketch would. A mat thins
    out towards every side it runs off, right up to the ink around a hand on it."""
    H, W = a.shape
    mat = B["pid"] == MAT["mat"]
    fig = base_alpha(B) & ~mat
    k = np.ones((H, W), np.float32)
    n = int(H * 0.085)
    if fig[-3:].sum() > 60:
        k[-n:] *= (1 - np.linspace(0, 1, n) ** 1.6)[:, None]
    if mat.any():
        m = int(W * 0.13)
        sides = ((mat[:, :3], 1, 0), (mat[:, -3:], 1, 1), (mat[:3], 0, 0), (mat[-3:], 0, 1))
        out = np.ones((H, W), np.float32)
        for strip, axis, end in sides:
            if strip.sum() < 30:
                continue
            x = np.arange((H, W)[axis]) if not end else np.arange((H, W)[axis])[::-1]
            f = smoothstep(0, m, x.astype(np.float32))
            out *= f[None, :] if axis else f[:, None]
        body = fig | ((cv2.dilate(fig.astype(np.uint8), np.ones((7, 7))) > 0) & (ink > 0.35))
        near = cv2.dilate(mat.astype(np.uint8), np.ones((9, 9))) > 0
        k = np.where(near & ~body, k * out, k)
    return k


def draw(B):
    """(colour times alpha, alpha) at the size of the buffers, to lay on any card."""
    rng = np.random.default_rng(5)
    rgb, fig, t, g, M, E = pencil(B)
    rgb = defined(B, rgb, t, rng, M, E)
    rgb, ground_a = ground(B, rgb, t, rng, g)
    every = lines(B) + muscle_lines(B, M, E)
    rgb, line_a = finish_lines(B, rgb, t, g, rng, "#33272a", Q=every)
    k = fade(B, fig, line_a)
    a = 1 - (1 - fig) * (1 - ground_a) * (1 - line_a)
    rgb = np.clip(rgb - (1 - a)[..., None], 0, 1)
    return (rgb * k[..., None]).astype(np.float32), (a * k).astype(np.float32)
