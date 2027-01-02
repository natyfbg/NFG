"""A pose as pictures to draw from: for every pixel what it is, the way it faces, its light and
shadow, the muscle there and which way its fibres run. Also what the flat pictures didn't need:
clothes, shoes, hair, and equipment with rims and rounded edges."""

import math

import bodyglyphs
import cv2
import gear
import geo
import hands
import mesh
import numpy as np
import parts
import rig
import scene
from draw import roles, who
from poses import POSES
from scipy.ndimage import distance_transform_edt
from scipy.sparse import coo_matrix
from scipy.spatial import cKDTree
from rig import X, unit
from skin import Skin, build_full

SKIN, LOW, TOP, SHOE, SOLE, SOCK, HAIR, EYE, FLOOR = 1, 2, 3, 4, 5, 6, 7, 8, 9
MAT = {
    "steel": 20,
    "rubber": 21,
    "iron": 22,
    "plate": 23,
    "frame": 24,
    "pad": 25,
    "mat": 26,
    "grip": 27,
    "accent": 28,
    "cloth": 29,
    "bag": 30,
    "strap": 31,
    "bottle": 32,
}


# ---------------------------------------------------------------- better equipment
def lathe(c, axis, profile, sides=72, phase=0):
    """profile: (along, radius) from one end to the other"""
    c = np.asarray(c, float)
    w, u, v = mesh._frame(np.asarray(axis, float))
    t = np.linspace(0, 2 * np.pi, sides, endpoint=False) + phase
    P = np.concatenate(
        [c + w * a + r * (np.cos(t)[:, None] * u + np.sin(t)[:, None] * v) for a, r in profile]
    )
    n = len(profile)
    i = np.arange(sides)
    j = (i + 1) % sides
    F = []
    for k in range(n - 1):
        A, B = k * sides, (k + 1) * sides
        F += [np.stack([A + i, A + j, B + j], 1), np.stack([A + i, B + j, B + i], 1)]
    P = np.vstack([P, c + w * profile[0][0], c + w * profile[-1][0]])
    F += [
        np.stack([np.full(sides, len(P) - 2), j, i], 1),
        np.stack([np.full(sides, len(P) - 1), (n - 1) * sides + i, (n - 1) * sides + j], 1),
    ]
    return P, np.vstack(F)


def rbox(center, size, turned=None, bevel=0.12, n=5):
    s = np.asarray(size, float) / 2
    r = min(bevel, s.min() * 0.98)
    # a grid on each side of a cube, pushed to a rounded box
    P = []
    F = []
    k = 0
    steps = np.r_[-np.cos(np.linspace(0, np.pi / 2, n)), np.cos(np.linspace(np.pi / 2, 0, n))]
    for ax in range(3):
        for sg in (-1, 1):
            u, v = np.meshgrid(steps, steps, indexing="ij")
            core = np.zeros(u.shape + (3,))
            d = np.zeros_like(core)
            o = [(ax + 1) % 3, (ax + 2) % 3]
            half = np.r_[np.full(n, -1), np.full(n, 1)]
            hu, hv = np.meshgrid(half, half, indexing="ij")
            ang = np.r_[np.linspace(-np.pi / 4, 0, n), np.linspace(0, np.pi / 4, n)]
            au, av = np.meshgrid(np.tan(ang), np.tan(ang), indexing="ij")
            d[..., ax] = sg
            d[..., o[0]] = au
            d[..., o[1]] = av
            d /= np.linalg.norm(d, axis=-1, keepdims=True)
            core[..., ax] = sg * (s[ax] - r)
            core[..., o[0]] = hu * (s[o[0]] - r)
            core[..., o[1]] = hv * (s[o[1]] - r)
            q = (core + d * r).reshape(-1, 3)
            m = 2 * n
            i, j = np.meshgrid(np.arange(m - 1), np.arange(m - 1), indexing="ij")
            a0 = (i * m + j).ravel()
            quad = np.stack([a0, a0 + m, a0 + m + 1, a0 + 1], 1)
            if sg < 0:
                quad = quad[:, ::-1]
            P.append(q)
            F.append(mesh.triangles(quad) + k)
            k += len(q)
    P = np.vstack(P)
    if turned is not None:
        P = P @ np.asarray(turned, float).T
    return P + np.asarray(center, float), np.vstack(F)


def _cyl(a, b, radius, material="steel", bevel=0, sides=48):
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = np.linalg.norm(b - a)
    e = min(0.05, radius * 0.3, L * 0.2)
    gear._keep(
        lathe(
            a,
            b - a,
            [(0, radius - e), (e, radius), (L - e, radius), (L, radius - e)],
            max(24, sides),
        ),
        material,
    )


def _box(center, size, material="pad", turned=None, bevel=0):
    b = {"pad": 0.2, "frame": 0.09, "mat": 0.08}.get(material, 0.08)
    gear._keep(rbox(center, size, turned, b), material)


def _plate(c, x, s, inner, outer, plate):
    w = outer - inner
    m = (inner + outer) / 2
    h = w / 2
    # rim, dish, hub: seen from outside and inside alike
    side = [
        (-h * 0.55, 0.27),
        (-h * 0.62, plate * 0.30),
        (-h * 0.62, plate * 0.33),
        (-h * 0.35, plate * 0.37),
        (-h * 0.35, plate * 0.74),
        (-h * 0.95, plate * 0.79),
        (-h, plate * 0.82),
        (-h, plate * 0.96),
        (-h * 0.8, plate),
    ]
    prof = side + [(-a, r) for a, r in side[::-1]]
    gear._keep(lathe(np.asarray(c, float) + x * s * m, x, prof, 112), "rubber")


def _barbell(center, plate=2.25, half=6.4):
    c, x = np.asarray(center, float), np.array([1.0, 0, 0])
    gear._keep(lathe(c, x, [(-half + 1.5, 0.13), (half - 1.5, 0.13)], 32), "steel")
    for s in (1, -1):
        e = half - 1.55
        gear._keep(
            lathe(
                c,
                x * s,
                [
                    (e - 0.12, 0.14),
                    (e - 0.1, 0.33),
                    (e + 0.08, 0.33),
                    (e + 0.1, 0.24),
                    (half + 0.98, 0.24),
                    (half + 1, 0.2),
                ],
                40,
            ),
            "steel",
        )
        _plate(c, x, s, half - 1.45, half - 1.1, plate)
        gear._keep(
            lathe(
                c,
                x * s,
                [
                    (half - 1.02, 0.25),
                    (half - 1.02, 0.42),
                    (half - 0.72, 0.42),
                    (half - 0.72, 0.25),
                ],
                32,
            ),
            "frame",
        )


def _dumbbell(center, along=(1, 0, 0), radius=0.6, half=0.68):
    c, x = np.asarray(center, float), np.asarray(along, float) / math.hypot(*along)
    gear._keep(
        lathe(
            c,
            x,
            [
                (-half * 1.12, 0.12),
                (-half * 0.55, 0.15),
                (0, 0.165),
                (half * 0.55, 0.15),
                (half * 1.12, 0.12),
            ],
            32,
        ),
        "steel",
    )
    for s in (1, -1):
        r = radius * 1.06
        gear._keep(
            lathe(
                c + x * s * half * 1.10,
                x * s,
                [
                    (-0.02, r * 0.62),
                    (0.08, r * 0.96),
                    (0.12, r),
                    (0.52, r),
                    (0.58, r * 0.94),
                    (0.66, r * 0.6),
                ],
                6,
            ),
            "rubber",
        )


# Where the hands are on an EZ bar and which way it bends: set by `build` for every picture.
EZ = dict(wide=1.0, up=np.array([0, 1.0, 0]))


def _ez(center, plate=0.9, half=3.4):
    c, x = np.asarray(center, float), np.array([1.0, 0, 0])
    w, up = EZ["wide"], EZ["up"]
    bends = [(-w + 0.52, 0.24), (-w - 0.46, -0.24), (-w - 0.92, 0), (-half, 0)]
    half_bar = [(0, 0.24), *((-a, b) for a, b in bends)]
    path = [(-a, b) for a, b in half_bar[:0:-1]] + half_bar
    gear.tube([c + x * a + up * b for a, b in path], 0.13, "steel")
    for s in (1, -1):
        _plate(c, x, s, half - 0.75, half - 0.4, plate)
        gear._keep(
            lathe(
                c,
                x * s,
                [
                    (half - 0.86, 0.14),
                    (half - 0.84, 0.28),
                    (half - 0.76, 0.28),
                    (half - 0.74, 0.2),
                    (half, 0.2),
                ],
                32,
            ),
            "steel",
        )


def _tube(points, radius, material="frame"):
    pts = [np.asarray(p, float) for p in points]
    parts_ = [mesh.cylinder(a, b, radius, 24) for a, b in zip(pts, pts[1:])] + [
        mesh.ball(p, radius, 10, 24) for p in pts
    ]
    gear._keep(mesh.join(*parts_), material)


def _kettle(grip, along=(0, -1, 0)):
    g, w = np.asarray(grip, float), np.asarray(along, float) / math.hypot(*along)
    gear._keep(mesh.ball(g + w * 1.5, 0.95, 28, 48), "rubber")
    t = np.linspace(0, np.pi, 17)
    gear.tube(
        [
            g
            + w * 0.95
            + np.array([1, 0, 0]) * (-0.66 * math.cos(a))
            + w * (-0.95 * math.sin(a) ** 0.7)
            for a in t
        ],
        0.17,
        "rubber",
    )


gear.cylinder, gear.box, gear.barbell, gear.dumbbell, gear.ez_bar, gear.tube, gear.kettlebell = (
    _cyl,
    _box,
    _barbell,
    _dumbbell,
    _ez,
    _tube,
    _kettle,
)


def crease(P, F, deg=38):
    """Corners of their own, with normals that stop at sharp edges."""
    c = P.mean(0)
    F = np.asarray(F)
    if np.einsum("ij,ij->i", P[F[:, 0]] - c, np.cross(P[F[:, 1]] - c, P[F[:, 2]] - c)).sum() < 0:
        F = F[:, ::-1]
    n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    ln = np.linalg.norm(n, axis=1, keepdims=True)
    u = n / np.maximum(ln, 1e-12)
    key = np.unique(np.round(P, 4), axis=0, return_inverse=True)[1].ravel()[F]
    corner = key.ravel()
    face = np.repeat(np.arange(len(F)), 3)
    order = np.argsort(corner, kind="stable")
    starts = np.r_[0, np.flatnonzero(np.diff(corner[order])) + 1, len(order)]
    N = np.zeros((len(corner), 3))
    cos = math.cos(math.radians(deg))
    for a, b in zip(starts[:-1], starts[1:]):
        o = order[a:b]
        f = face[o]
        near = (u[f] @ u[f].T) > cos
        N[o] = near @ n[f]
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    return P[F].reshape(-1, 3), np.arange(len(F) * 3).reshape(-1, 3), N


# ---------------------------------------------------------------- clothes and hair
def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Cut:
    """The part of a skin where keep(rest)>0, its edge cut exactly; `off(rest)`: how far it stands out."""

    def __init__(s, skin, keep, off, ease=0):
        P = skin.rest
        F = mesh.triangles(skin.quads)
        v = keep(P)
        k = v[F]
        full = (k > 0).all(1)
        mix = (k > 0).any(1) & ~full
        rows = []
        cols = []
        vals = []
        n = len(P)
        extra = {}
        out = [F[full]]

        def mid(a, b):
            key = (min(a, b), max(a, b))
            if key not in extra:
                t = v[a] / (v[a] - v[b])
                i = n + len(extra)
                extra[key] = i
                rows.extend([i, i])
                cols.extend([a, b])
                vals.extend([1 - t, t])
            return extra[key]

        for f in F[mix]:
            poly = []
            for a, b in zip(f, np.roll(f, -1)):
                if v[a] > 0:
                    poly.append(a)
                if (v[a] > 0) != (v[b] > 0):
                    poly.append(mid(a, b))
            for i in range(1, len(poly) - 1):
                out.append(np.array([[poly[0], poly[i], poly[i + 1]]]))
        F = np.vstack(out)
        M = coo_matrix(
            (np.r_[np.ones(n), vals], (np.r_[np.arange(n), rows], np.r_[np.arange(n), cols])),
            (n + len(extra), n),
        ).tocsr()
        used, inv = np.unique(F, return_inverse=True)
        s.M = M[used]
        s.F = inv.reshape(F.shape)
        s.rest = s.M @ P
        s.off = off(s.rest)[:, None]
        s.skin = skin
        s.S = None
        if ease:
            e = np.vstack([s.F[:, [0, 1]], s.F[:, [1, 2]], s.F[:, [2, 0]]])
            e = np.unique(np.sort(e, 1), axis=0, return_counts=True)
            E, c = e
            rim = np.unique(E[c == 1])
            m = len(s.rest)
            A = coo_matrix(
                (np.ones(len(E) * 2), (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), (m, m)
            ).tocsr()
            d = np.asarray(A.sum(1)).ravel()
            lam = np.full(m, 0.6)
            lam[rim] = 0.0
            s.S = (
                coo_matrix((1 - lam, (range(m), range(m))), (m, m))
                + coo_matrix((lam / np.maximum(d, 1), (range(m), range(m))), (m, m)) @ A
            ).tocsr()
            s.ease = ease

    def posed(s, P):
        p = s.M @ P
        if s.S is not None:
            for _ in range(s.ease):
                p = s.S @ p
        n = geo.normals(p, s.F)
        return p + n * s.off


def low_male(r):
    """Shorts. Every such shape is above 0 where the cloth is, in the resting body's own axes."""
    x, y = np.abs(r[:, 0]), r[:, 1]
    top = 1.95 + 0.42 * smoothstep(0.1, -0.7, r[:, 2])  # higher behind, for who bends over
    return np.minimum(np.minimum(top - y, y - (-1.75)), 2.9 - x)


def low_female(r):
    y = r[:, 1]
    return np.minimum(np.minimum(2.35 - y, y - (-6.35)), 2.9 - np.abs(r[:, 0]))


def top_female(r):
    x, y, z = np.abs(r[:, 0]), r[:, 1], r[:, 2]
    body = np.minimum(y - 3.62, np.where(z > 0, 5.30 + 0.25 * smoothstep(0.2, 1.0, x), 5.1) - y)
    arm = 1.62 - x - 0.25 * (y - 4.5) * (y > 4.5)
    strap = np.minimum(0.24 - np.abs(x - (1.02)), y - 4.6)
    return np.maximum(np.minimum(body, arm), strap * 0.8)


def hair_cut(r, front=8.74):
    x, y, z = np.abs(r[:, 0]), r[:, 1], r[:, 2] - 0.25
    a = np.degrees(np.arctan2(x, z))  # 0 front, 90 side, 180 back
    line = np.interp(
        a,
        [0, 22, 38, 52, 64, 78, 92, 104, 118, 140, 180],
        [front, front + 0.01, front - 0.05, front - 0.22, 8.22, 8.12, 8.28, 8.18, 7.72, 7.42, 7.36],
    )
    return y - line


def shoe(r):
    z = r[:, 2]
    return -7.44 + 0.20 * smoothstep(0.20, 0.50, z) + 0.10 * smoothstep(-0.10, -0.40, z) - r[:, 1]


def sock(r):
    return np.minimum(-7.0 - r[:, 1], r[:, 1] + 7.62)


BODIES = {}
TAME = (0.32, 0.94)
BUN = [0, 9.50, -0.62]
MUSCLE = dict(male=1.0, female=0.75)


def tame(W, names, P):
    """The side of the chest stays with the chest when an arm goes up (it was drawn along like a cape)."""
    W = W.copy()
    for sd in "LR":
        c = [
            i
            for i, n in enumerate(names)
            if n.endswith("." + sd) and n.startswith(("upperarm", "lowerarm", "shoulder01"))
        ]
        a = W[:, c].sum(1)
        low = 1 - smoothstep(5.0, 6.0, P[:, 1])
        k = np.where(a > 1e-6, smoothstep(*TAME, a), 1)
        k = 1 - low * (1 - k)
        W[:, c] *= k[:, None]
    rest = [i for i, n in enumerate(names) if n.startswith(("spine", "breast", "pelvis"))]
    miss = 1 - W.sum(1)
    t = W[:, rest].sum(1)
    ok = t > 0.02
    f = np.where(ok, 1 + np.where(ok, miss, 0) / np.maximum(t, 1e-9), 1)
    W[:, rest] *= f[:, None]
    return W / np.maximum(W.sum(1, keepdims=True), 1e-9)


def person(sex):
    if sex in BODIES:
        return BODIES[sex]
    scene.Body = lambda s="male": rig.Body(s, muscle=MUSCLE[s])
    b = scene.figure(sex)
    p, f, g, w = build_full(sex, MUSCLE[sex])
    p0 = build_full("male", 1.0)[0]

    def S(n, t):
        k = Skin(b, p, f, g, w, {n}, t)
        used = sorted({q for i, gg in enumerate(g) if gg == n for q in f[i]})
        k.rest = k.matrix @ p0[used]
        k.weights = tame(k.weights, b.names, p0[used]) if n == "helper-tights" else k.weights
        return k

    body_used = sorted({q for i, gg in enumerate(g) if gg == "body" for q in f[i]})
    b.tights = S("helper-tights", 3)
    b.eyes = [S("helper-l-eye", 1), S("helper-r-eye", 1)]
    b.rest_skin = b.matrix @ p0[body_used]
    b.weights = tame(b.weights, b.names, p0[body_used])
    body = type("K", (), {})()
    body.rest = b.rest_skin
    body.quads = b.quads
    if sex == "male":
        low = Cut(
            b.tights,
            low_male,
            lambda r: 0.07
            + 0.20 * (1 - smoothstep(-1.8, 0.6, r[:, 1]))
            + 0.02 * smoothstep(1.6, 1.95, r[:, 1]),
            14,
        )
        b.wear = [(LOW, low)]
        cover = lambda r: low_male(r)
    else:
        low = Cut(b.tights, low_female, lambda r: 0.035 + 0 * r[:, 1], 2)
        top = Cut(b.tights, top_female, lambda r: 0.05 + 0 * r[:, 1], 8)
        b.wear = [(LOW, low), (TOP, top)]
        cover = lambda r: np.maximum(
            low_female(r), top_female(r) * (np.abs(r[:, 0]) < 1.6) * (r[:, 1] < 4.7)
        )
    b.wear.append(
        (SHOE, Cut(b.tights, shoe, lambda r: 0.13 + 0.05 * smoothstep(-7.75, -7.95, r[:, 1]), 20))
    )
    b.wear.append((SOCK, Cut(b.tights, sock, lambda r: 0.05 + 0 * r[:, 1], 0)))
    b.wear.append(
        (
            HAIR,
            Cut(
                body,
                lambda r: hair_cut(r, 8.74 if sex == "male" else 8.70),
                lambda r: 0.03
                + (0.17 if sex == "female" else 0.05 + 0.13 * smoothstep(8.5, 9.0, r[:, 1]))
                * smoothstep(0, 0.55, hair_cut(r)),
                3,
            ),
        )
    )
    c = np.maximum.reduce([cover(b.rest_skin), shoe(b.rest_skin) - 0.1, sock(b.rest_skin)])
    if sex == "male":  # the legs of the shorts are wide: one can look into them
        c = np.where(b.rest_skin[:, 1] < -0.65, np.minimum(c, b.rest_skin[:, 1] + 1.14), c)
    # Bent back, one can look down behind the waistband too: the skin goes on a while there.
    waist = smoothstep(0.2, 0.7, b.rest_skin[:, 1]) * (b.rest_skin[:, 1] < 3)
    b.hidden = ((c - 0.6 * waist)[b.quads] > 0.34).all(1)
    b.hidden |= (shoe(b.rest_skin)[b.quads] > 0.05).all(1)
    # What's left of the skin near the edge of the cloth steps back, or it comes through.
    b.under = 0.13 * smoothstep(0.0, 0.14, cover(b.rest_skin))[:, None]
    # fibres: the way each muscle runs, on the body in the map's pose
    mp = b.matrix @ parts.map_pose(b)
    arm = parts._share(b, ("shoulder01", "upperarm", "lowerarm", "wrist", "finger", "metacarpal"))
    leg = parts._share(b, ("upperleg", "lowerleg", "foot", "toe", "pelvis"))
    gi = parts._share(b, ("shoulder01",))
    W = {"arm": b.matrix @ arm, "leg": b.matrix @ leg, "torso": b.matrix @ (1 - arm - leg + gi)}
    st = parts._strands(mp, W)
    cen = mp[b.quads].mean(1)
    d = np.zeros_like(cen)
    mus = b.muscle
    for i in range(parts.COUNT):
        for off, mir in ((0, 1), (parts.COUNT, -1)):
            here = np.flatnonzero(mus == i + off)
            lines = [l * [mir, 1, 1] for k, _, _, l in st if k == i]
            if len(here) and lines:
                a = np.vstack([l[:-1] for l in lines])
                t = np.vstack([l[1:] - l[:-1] for l in lines])
                m = (a + np.vstack([l[1:] for l in lines])) / 2
                t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9
                dist, j = cKDTree(m).query(cen[here], k=min(4, len(m)))
                if j.ndim == 1:
                    j = j[:, None]
                    dist = dist[:, None]
                ww = 1 / (dist + 0.05)
                d[here] = (t[j] * ww[..., None]).sum(1)
    q = mp[b.quads]
    e1 = q[:, 2] - q[:, 0]
    e2 = q[:, 3] - q[:, 1]
    G = np.stack([(e1 * e1).sum(1), (e1 * e2).sum(1), (e2 * e2).sum(1)], 1)
    r1, r2 = (d * e1).sum(1), (d * e2).sum(1)
    det = G[:, 0] * G[:, 2] - G[:, 1] ** 2 + 1e-12
    b.fib = np.stack([(G[:, 2] * r1 - G[:, 1] * r2) / det, (G[:, 0] * r2 - G[:, 1] * r1) / det], 1)
    BODIES[sex] = b
    return b


def gaps(pid, more, px, pos):
    """Small see-through gaps between body and cloth belong to the body."""
    bg = (pid == 0) | (pid == FLOOR)
    c, lab, st, _ = cv2.connectedComponentsWithStats(bg.astype(np.uint8), connectivity=4)
    small = np.flatnonzero(st[:, 4] < 38 * px * px)
    small = small[small > 0]
    if not len(small):
        return
    hole = np.isin(lab, small)
    near = distance_transform_edt(
        ~((pid == SKIN) | (pid == LOW) | (pid == TOP) | (pid == HAIR) | (pid == SHOE)),
        return_indices=True,
    )
    far = near[0] > px * 5
    hole &= ~far
    y, x = near[1][0][hole], near[1][1][hole]
    pos[hole] = pos[y, x]
    pid[hole] = pid[y, x]
    for a in more:
        a[hole] = a[y, x]


def frame_of(b, pose, size):
    """The camera, close to whoever it is: a mat may run off the paper (pencil.py fades it)."""
    points, hair, solids, _, view = scene.posed(b, pose)
    seen = [points[::20], hair, *(p for p, _, m in solids if m != "mat")]
    return scene.camera_of(view, np.vstack(seen), size)


def build(name, D, size=(400, 500), px=4, persp=70.0):
    main, helping, color = bodyglyphs.exercise_args(D[name])
    b = person(who(main, helping))
    pose = POSES[name]
    b.t = 1.0
    look, tall, toward = frame_of(b, pose, size)
    gear.THINGS.clear()
    want, things, view = pose(b)
    b.place(want)
    if "fistL" in want and "fistR" in want:
        EZ["wide"] = float(np.clip(abs(want["fistL"][0] - want["fistR"][0]) / 2, 0.75, 1.9))
        EZ["up"] = unit(np.cross(toward, X))
    things()
    solids = list(gear.THINGS)
    mats = [(p, m) for p, f, m in solids if m in ("mat", "frame", "pad") and p[:, 1].max() < 3]
    top = max([p[:, 1].max() for p, m in mats if m == "mat"] or [0.0])
    hands.settle(b, want, top, [p for p, f, m in solids])
    pts = b.matrix @ b._skin()
    mid = [p for p, m in mats if m == "mat"]
    for q in mid:  # mats reach under everything that lies on them
        lo, hi = q.min(0), q.max(0)
        v = pts[pts[:, 1] < hi[1] + 0.08]
        for a in (0, 2):
            o = 2 - a
            w = v[(v[:, o] > lo[o] - 0.6) & (v[:, o] < hi[o] + 0.6)]
            if not len(w):
                continue
            m_ = (lo[a] + hi[a]) / 2
            dn = min(0, max(-2.4, w[:, a].min() - 0.45 - lo[a]))
            up_ = max(0, min(2.4, w[:, a].max() + 0.45 - hi[a]))
            left = q[:, a] < m_
            q[left, a] += dn
            q[~left, a] += up_

    def rest_on(p):
        """Nothing goes through the floor or a mat."""
        if hang:
            return p
        t = np.zeros(len(p))
        for q in mid:
            inside = (
                (p[:, 0] > q[:, 0].min())
                & (p[:, 0] < q[:, 0].max())
                & (p[:, 2] > q[:, 2].min())
                & (p[:, 2] < q[:, 2].max())
            )
            t = np.where(inside, q[:, 1].max(), t)
        p = p.copy()
        p[:, 1] = np.maximum(p[:, 1], t + 0.012)
        return p

    ft = b.rest_skin[:, 1] < -7.6
    hang = bool(ft.any() and pts[ft][:, 1].mean() < 0.05)
    pts = rest_on(pts)
    W, H = size[0] * px, size[1] * px
    k = H / tall
    P = []
    N = []
    F = []
    part = []
    R = []
    src = []
    tot = 0

    def add(p, f, n, q, rest=None, s=None):
        nonlocal tot
        P.append(p)
        N.append(n)
        F.append(f + tot)
        part.append(np.broadcast_to(q, len(f)))
        R.append(rest if rest is not None else np.zeros_like(p))
        src.append(np.full(len(f), -1) if s is None else s)
        tot += len(p)

    keep = ~b.hidden
    Fb = b.quads[keep][:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3)
    nb = geo.normals(pts, mesh.triangles(b.quads))
    pts = pts - nb * b.under
    add(pts, Fb, nb, SKIN, b.rest_skin, np.repeat(np.flatnonzero(keep), 2))
    tp = b.tights.posed()
    for q, c in b.wear:
        p = c.posed(tp if q != HAIR else pts)
        rr = c.rest
        if q == SHOE:
            rr = c.rest.copy()
            w = 1 - smoothstep(-8.06, -7.86, rr[:, 1])
            drop = w * np.maximum(rr[:, 1] + 8.22, 0)
            rr[:, 1] -= drop
            for side, sg in (("L", 1), ("R", -1)):
                m = c.rest[:, 0] * sg > 0
                if not m.any():
                    continue
                dn = np.array([0, -1.0, 0]) @ b.turns["foot." + side].T
                p[m] += dn * drop[m][:, None]
            p = rest_on(p)
        add(p, c.F, geo.normals(p, c.F), q, rr)
    for e in b.eyes:
        p = e.posed()
        f = mesh.triangles(e.quads)
        add(p, f, geo.normals(p, f), EYE, e.rest)
    if b.hair is not None:
        ball = mesh.ball(BUN, np.diag([0.47, 0.43, 0.45]), 24, 44)
        ball = (ball[0], np.asarray(ball[1])[:, ::-1])
        p = ball[0] @ b.turns["head"].T + b.moves["head"]
        add(p, ball[1], geo.normals(p, ball[1]), HAIR, ball[0])
    for i, (p, f, m) in enumerate(solids):
        q, g2, n = crease(p, f)
        add(q, g2, n, MAT[m], None, np.full(len(g2), 1000000 + i))
    P, N, F, part, R, src = (
        np.vstack(P),
        np.vstack(N),
        np.vstack(F),
        np.concatenate(part),
        np.vstack(R),
        np.concatenate(src),
    )

    def cam(p):
        q = look(p)
        w = tall * size[0] / size[1]
        c = np.array([w / 2, tall / 2])
        s = persp / (persp + (q[:, 2] - 50))
        return np.c_[((q[:, :2] - c) * s[:, None] + c) * k, q[:, 2]]

    # What's near the eye is drawn bigger, and could run off the paper: then all of it smaller.
    flat_ = np.zeros(len(P), bool)
    flat_[F[np.isin(part, MAT["mat"])]] = True
    seen = cam(P[(P[:, 1] > view.get("above", -99)) & ~flat_])[:, :2] / [W, H]
    over = max(-seen.min(), seen[:, 0].max() - 1, 0 if "above" in view else seen[:, 1].max() - 1)
    if over > -0.03:
        grown, flat = 1 + 2 * (over + 0.03), look
        shift = np.array([size[0] / size[1], 1, 0]) * (grown - 1) * tall / 2
        tall, k = tall * grown, k / grown

        def look(p):
            return flat(p) + shift

    s = cam(P)
    d, T, U, V = geo.raster(s, F, W, H)
    n = geo.interp(N, F, T, U, V)
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-9)
    pos = geo.interp(P, F, T, U, V)
    rest = geo.interp(R, F, T, U, V)
    right = np.array(
        [math.cos(math.radians(view["turn"])), 0, -math.sin(math.radians(view["turn"]))]
    )
    up = np.cross(toward, right)
    ok = T >= 0
    pid = np.where(ok, part[T], 0)
    sid = np.where(ok, src[T], -1)
    # floor behind everything
    yy, xx = np.mgrid[0:H, 0:W]
    w = tall * size[0] / size[1]
    qx = (xx + 0.5) / k
    qy = (yy + 0.5) / k
    floor = np.zeros((H, W), bool)
    fpos = np.zeros((H, W, 3), np.float32)
    if toward[1] > 0.02 and not hang:  # a ray per pixel to y=0
        # solve for depth z: p = right*x3+up*y3+toward*(50-z)... with perspective s
        o = look(np.zeros((1, 3)))[0]
        cx, cy = w / 2, tall / 2
        X0 = qx - cx
        Y0 = qy - cy
        # x=cx+X0/s, y=cy+Y0/s, s=persp/(persp+z-50): both linear in z
        # y_screen = -p.up + oy ; z=50 - p.toward ; right.y=0
        a = (persp - 50) / persp
        b1 = 1 / persp  # 1/s = a + b1*z
        # p.y = up.y*(oy-y)+toward.y*(50-z)=0
        oy = o[1]
        A = up[1] * (oy - cy - Y0 * a) + toward[1] * 50
        B = -(up[1] * Y0 * b1 + toward[1])
        z = -A / B
        x = cx + X0 * (a + b1 * z)
        y = cy + Y0 * (a + b1 * z)
        fpos = (
            right * (x - o[0])[..., None] + up * (oy - y)[..., None] + toward * (50 - z)[..., None]
        ).astype(np.float32)
        floor = ~ok & (z > 0) & (z < 400)
    pid[floor] = FLOOR
    gaps(pid, [sid, n, rest, d], px, pos)
    pos = np.where((pid == FLOOR)[..., None], fpos, pos)
    n[pid == FLOOR] = [0, 1, 0]
    away = (pid >= MAT["steel"]) & (n @ toward < 0)  # what's seen of a thing faces us
    n[away] *= -1
    # muscles
    role = roles(main, helping)
    lit = np.zeros(2 * parts.COUNT + 300, int)
    for i, key in enumerate(parts.KEYS):
        for off in (0, parts.COUNT):
            lit[i + off] = {"base": 0, "helping": 1, "main": 2}[role(key)]
    # muscles also show through clothes: the nearest spot of skin
    face = np.full((H, W), -1)
    sk = pid == SKIN
    face[sk] = sid[sk]
    cl = (pid == LOW) | (pid == TOP)
    if cl.any():
        rq = b.rest_skin[b.quads].mean(1)
        body_ = np.flatnonzero(np.abs(rq[:, 0]) < np.where(rq[:, 1] > 2.6, 1.95, 2.75))
        face[cl] = body_[cKDTree(pts[b.quads[body_]].mean(1)).query(pos[cl], workers=2)[1]]
    mus = np.where(face >= 0, b.muscle[face], 255)
    L = np.where(face >= 0, lit[mus], 0)
    keys = np.array(
        [1 if any(k.startswith(x) for x in ("abs", "obl", "serr")) else 0 for k in parts.KEYS] * 2
        + [0] * 300
    )
    L = np.where((keys[mus] > 0) & ((pid == TOP) | (L == 1)), 0, L)
    L = np.where((pid == TOP) & (L == 1), 0, L)
    L = np.where((keys[mus] > 0) & (pid == LOW), 0, L)
    back = np.array([k in ("erector", "erector2", "sacrum") for k in parts.KEYS] * 2 + [0] * 300)
    L = np.where((back[mus] > 0) & (pid == LOW), 0, L)
    if b.hair is None:  # loose shorts: these would be a stain on them
        small = np.array([k in ("tfl", "sart") for k in parts.KEYS] * 2 + [0] * 300)
        L = np.where((small[mus] > 0) & ((pid == LOW) | (L == 1)), 0, L)
    q = pts[b.quads]
    e1 = q[:, 2] - q[:, 0]
    e2 = q[:, 3] - q[:, 1]
    fw = b.fib[:, :1] * e1 + b.fib[:, 1:] * e2
    fs = np.stack([fw @ right, -(fw @ up)], 1)
    fs /= np.linalg.norm(fs, axis=1, keepdims=True) + 1e-9
    fib = np.where((face >= 0)[..., None], fs[face], 0)
    L = np.where((pid == SKIN) & (rest[..., 1] > 7.25), 0, L)
    hm = pid == HAIR
    if hm.any():
        crown = (
            np.array([BUN if b.hair is not None else [0, 9.25, -0.35]]) @ b.turns["head"].T
            + b.moves["head"]
        )
        v = crown - pos[hm]
        nn = n[hm]
        v = v - nn * (v * nn).sum(1, keepdims=True)
        f2 = np.stack([v @ right, -(v @ up)], 1)
        fib[hm] = f2 / (np.linalg.norm(f2, axis=1, keepdims=True) + 1e-9)
    if lit[parts.KEYS.index("chest_up")] == 2 and lit[parts.KEYS.index("chest")] == 0:
        ck = np.isin(mus, [parts.KEYS.index("chest"), parts.KEYS.index("chest") + parts.COUNT])
        L = np.where(ck & (face >= 0), 1, L)
    return dict(
        name=name,
        W=W,
        H=H,
        px=px,
        k=k,
        depth=d,
        pid=pid,
        sid=sid,
        n=n,
        pos=pos,
        rest=rest,
        nv=np.stack([n @ right, -(n @ up), n @ toward], -1).astype(np.float32),
        toward=toward,
        right=right,
        up=up,
        mus=mus,
        lit=L,
        fib=fib,
        color=color,
        P=P,
        F=F,
        Fpart=part,
        sex=who(main, helping),
        b=b,
        want=want,
        cam=cam,
    )


def smooth_in(x, pid, sig, size=None):
    out = np.zeros(size if size is not None else x.shape, np.float32)
    H, W = out.shape
    big = (
        cv2.resize(pid.astype(np.float32), (W, H), interpolation=cv2.INTER_NEAREST)
        if size is None
        else size_pid
    )
    for p in np.unique(pid):
        if not p:
            continue
        m = (pid == p).astype(np.float32)
        a = cv2.GaussianBlur(x * m, (0, 0), sig)
        w = cv2.GaussianBlur(m, (0, 0), sig)
        if size is not None:
            a = cv2.resize(a, (W, H), interpolation=cv2.INTER_LINEAR)
            w = cv2.resize(w, (W, H), interpolation=cv2.INTER_LINEAR)
        k = big == p
        out[k] = (a / np.maximum(w, 1e-4))[k]
    return out


def lit(name, D, B, **kw):
    global size_pid
    b = build(name, D, px=2, **{k: v for k, v in kw.items() if k in ("size", "persp")})
    lam, sh, ao = light(b, **{k: v for k, v in kw.items() if k in ("way", "count", "res")})
    group = lambda B: np.where(B["pid"] >= 20, B["pid"] * 100 + B["sid"] % 100, B["pid"])
    size_pid = group(B).astype(np.float32)
    g = group(b)
    B["sh"] = smooth_in(sh.astype(np.float32), g, 0.9, B["pid"].shape)
    B["ao"] = smooth_in(ao, g, 2.0, B["pid"].shape)
    r, u, t = B["right"], B["up"], B["toward"]
    way = kw.get("way", (-0.55, 0.75, 0.6))
    l = r * way[0] + u * way[1] + t * way[2]
    l /= np.linalg.norm(l)
    B["lam"] = (B["n"] @ l).astype(np.float32)
    return B


def light(B, way=(-0.55, 0.75, 0.6), count=40, res=900):
    """Sun and sky: (lambert, shadow, how open the spot is to the sky)."""
    r, u, t = B["right"], B["up"], B["toward"]
    l = r * way[0] + u * way[1] + t * way[2]
    l /= np.linalg.norm(l)
    P, F = B["P"], B["F"]
    ok = B["pid"] > 0
    pos, n = B["pos"][ok].astype(np.float64), B["n"][ok].astype(np.float64)
    lo, hi = P.min(0), P.max(0)
    mid = (lo + hi) / 2
    rad = np.linalg.norm(hi - lo) / 2 * 1.02

    def seen(d, bias=0.05, soft=0):
        a = np.cross(d, [0, 1, 0] if abs(d[1]) < 0.95 else [1, 0, 0])
        a /= np.linalg.norm(a)
        c = np.cross(d, a)
        k = res / (2 * rad)
        f = lambda p: np.stack(
            [((p - mid) @ a + rad) * k, ((p - mid) @ c + rad) * k, rad - (p - mid) @ d], 1
        )
        D = geo.raster(f(P), F, res, res)[0]
        q = f(pos + n * 0.06)
        x = q[:, 0] - 0.5
        y = q[:, 1] - 0.5
        m = q[:, 2] - bias
        inb = (x > 1) & (y > 1) & (x < res - 2) & (y < res - 2)
        at = [np.clip(v + 0.5, 0, res - 1).astype(int) for v in (y, x)]
        D = np.where(inb, D[tuple(at)], 1e9)
        return D >= m

    lam = np.zeros(B["pid"].shape, np.float32)
    lam[ok] = n @ l
    sh = np.zeros_like(lam)
    s = np.zeros(len(pos))
    for j in range(5):
        g = l + np.array([r, u, -r, -u, l * 0])[j] * 0.05
        s += seen(g / np.linalg.norm(g))
    sh[ok] = s / 5
    sky = np.zeros(len(pos))
    W = np.zeros(len(pos))
    for i in range(count):  # evenly over the sphere, more from above
        z = 1 - 2 * (i + 0.5) / count
        ph = i * 2.399963
        d = np.array([math.sqrt(1 - z * z) * math.cos(ph), z, math.sqrt(1 - z * z) * math.sin(ph)])
        c = n @ d
        m = c > 0
        w = np.where(m, c, 0) * (1.0 if z > 0 else 0.55)
        sky += w * seen(d)
        W += w
    ao = np.zeros_like(lam)
    ao[ok] = sky / np.maximum(W, 1e-9)
    return lam, sh, ao
