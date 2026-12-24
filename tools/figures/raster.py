"""Draws triangles with raster.c, which is built the first time (needs gcc or clang)."""

import ctypes
import subprocess
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
BUILT = Path.home() / ".cache" / "qiltsim-figures" / "raster.so"


def _library():
    source = HERE / "raster.c"
    if not BUILT.exists() or BUILT.stat().st_mtime < source.stat().st_mtime:
        BUILT.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["cc", "-O3", "-shared", "-fPIC", "-o", str(BUILT), str(source), "-lm"], check=True
        )
    return ctypes.CDLL(str(BUILT))


class Canvas:
    """`what` starts as 255 (nothing), `depth` as far away."""

    def __init__(self, width, height):
        self.what = np.full((height, width), 255, np.uint8)
        self.depth = np.full((height, width), 1e9, np.float32)
        self._draw = _library().raster

    def add(self, points, triangles, number=0, layout=None, atlas=None):
        """`points`: x, y (pixels, down) and depth. With `layout` (every corner's place on the
        atlas) the numbers come from there."""
        points = np.ascontiguousarray(points, np.float32)
        triangles = np.ascontiguousarray(triangles, np.int32)
        if layout is not None:
            layout = np.ascontiguousarray(layout, np.float32)
        at = lambda a: None if a is None else a.ctypes.data_as(ctypes.c_void_p)  # noqa: E731
        height, width = self.what.shape
        self._draw(
            at(points),
            at(triangles),
            at(layout),
            ctypes.c_int64(len(triangles)),
            at(atlas),
            ctypes.c_int(0 if atlas is None else len(atlas)),
            ctypes.c_int(number),
            ctypes.c_int(width),
            ctypes.c_int(height),
            at(self.depth),
            at(self.what),
        )
