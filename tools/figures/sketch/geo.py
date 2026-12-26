"""Draws triangles with gbuf.c, which is built the first time (needs gcc or clang): what lies in
front at every pixel, and where on its triangle."""

import ctypes
import subprocess
from pathlib import Path

import numpy as np

SOURCE = Path(__file__).resolve().with_name("gbuf.c")
BUILT = Path.home() / ".cache" / "qiltsim-figures" / "gbuf.so"
FAR = 1e9


def _library():
    if not BUILT.exists() or BUILT.stat().st_mtime < SOURCE.stat().st_mtime:
        BUILT.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["cc", "-O3", "-shared", "-fPIC", "-o", str(BUILT), str(SOURCE), "-lm"], check=True
        )
    return ctypes.CDLL(str(BUILT))


L = _library()


def raster(P, F, w, h):
    """(depth, triangle or -1, two of its three corner shares) of every pixel."""
    P = np.ascontiguousarray(P, np.float32)
    F = np.ascontiguousarray(F, np.int32)
    D = np.full((h, w), FAR, np.float32)
    T = np.full((h, w), -1, np.int32)
    U = np.zeros((h, w), np.float32)
    V = np.zeros((h, w), np.float32)
    a = lambda x: x.ctypes.data_as(ctypes.c_void_p)
    L.gbuf(a(P), a(F), ctypes.c_int64(len(F)), w, h, a(D), a(T), a(U), a(V))
    return D, T, U, V


def normals(P, F):
    n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    N = np.zeros_like(P)
    for i in range(3):
        np.add.at(N, F[:, i], n)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)


def interp(A, F, T, U, V):
    """What the corners carry, at every pixel."""
    ok = T >= 0
    f = F[T[ok]]
    u, v = U[ok][:, None], V[ok][:, None]
    out = np.zeros(T.shape + (A.shape[1],), np.float32)
    out[ok] = A[f[:, 0]] * u + A[f[:, 1]] * v + A[f[:, 2]] * (1 - u - v)
    return out
