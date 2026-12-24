"""Draws triangles with raster.c, which is built the first time (needs gcc or clang)."""

import ctypes
import subprocess
from pathlib import Path

import numpy as np

SOURCE = Path(__file__).resolve().with_name("raster.c")
BUILT = Path.home() / ".cache" / "qiltsim-figures" / "raster.so"
NOTHING, FAR = 255, 1e9


def _library():
    if not BUILT.exists() or BUILT.stat().st_mtime < SOURCE.stat().st_mtime:
        BUILT.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["cc", "-O3", "-shared", "-fPIC", "-o", str(BUILT), str(SOURCE), "-lm"], check=True
        )
    return ctypes.CDLL(str(BUILT))


def raster(points, triangles, numbers, width, height):
    """(what, depth) of every pixel. `points`: x, y (pixels, down) and depth."""
    what = np.full((height, width), NOTHING, np.uint8)
    depth = np.full((height, width), FAR, np.float32)
    points = np.ascontiguousarray(points, np.float32)
    triangles = np.ascontiguousarray(triangles, np.int32)
    numbers = np.ascontiguousarray(np.broadcast_to(numbers, len(triangles)), np.uint8)
    at = lambda a: a.ctypes.data_as(ctypes.c_void_p)  # noqa: E731
    _library().raster(
        at(points),
        at(triangles),
        at(numbers),
        ctypes.c_int64(len(triangles)),
        ctypes.c_int(width),
        ctypes.c_int(height),
        at(depth),
        at(what),
    )
    return what, depth
