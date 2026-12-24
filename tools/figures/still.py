"""A pile of shapes painted flat, without what's covered: {paint: mask}."""

import cv2
import numpy as np
from scene import HALO, curve

BODY = {"base": 1, "gray": 2, "far": 3, "helping": 4, "main": 5, "hair": 6}


def paint(shapes, tall, size, fine):
    """`fine`: pixels for every unit of the picture."""
    from draw import GEAR

    scale = size[1] * fine / tall
    canvas = np.zeros((round(size[1] * fine), round(size[0] * fine)), np.uint8)
    for shape in shapes:
        color = 0 if shape.paint == "halo" else BODY.get(shape.paint) or GEAR[shape.paint][0]
        if isinstance(shape.ring, tuple):
            (x, y), radius = shape.ring
            cv2.circle(
                canvas, (round(x * scale), round(y * scale)), round(radius * scale), color, -1
            )
            continue
        line = np.rint(curve(shape.ring) * scale * 16).astype(np.int32)
        if shape.halo or shape.paint == "halo":
            cv2.polylines(canvas, [line], True, 0, max(1, round(2 * HALO * scale)), cv2.LINE_8, 4)
            cv2.fillPoly(canvas, [line], 0, cv2.LINE_8, 4)
        if shape.paint != "halo":
            cv2.fillPoly(canvas, [line], color, cv2.LINE_8, 4)
    return {int(n): canvas == n for n in np.unique(canvas) if n}
