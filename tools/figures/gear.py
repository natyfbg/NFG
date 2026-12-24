"""Equipment, in the figure's coordinates (see body.py; the floor is y = 0)."""

import math

import mesh
import numpy as np

THINGS = []  # (points, triangles, material) of the drawing being made


def _keep(solid, material):
    THINGS.append((*solid, material))


def cylinder(a, b, radius, material="steel", bevel=0, sides=40):
    _keep(mesh.cylinder(a, b, radius, sides), material)


def box(center, size, material="pad", turned=None, bevel=0):
    """`size` along x, y, z; `turned`: a rotation. (Corners are rounded in the drawing.)"""
    _keep(mesh.box(center, size, turned), material)


def tube(points, radius, material="frame"):
    points = [np.asarray(p, float) for p in points]
    parts = [mesh.cylinder(a, b, radius, 16) for a, b in zip(points, points[1:])]
    parts += [mesh.ball(p, radius, 6, 12) for p in points]
    _keep(mesh.join(*parts), material)


def mat(center, size):
    box((center[0], 0.09, center[1]), (size[0], 0.18, size[1]), "mat", bevel=0.06)


def barbell(center, plate=2.25, half=6.4):
    c, x = np.asarray(center, float), np.array([1.0, 0, 0])
    cylinder(c - x * half, c + x * half, 0.15)
    for s in (1, -1):
        cylinder(c + x * s * (half - 1.55), c + x * s * (half + 1), 0.25)
        inner, outer = half - 1.45, half - 1.1
        cylinder(c + x * s * inner, c + x * s * outer, plate, "rubber", 0.07, 96)
        for face in (inner - 0.03, outer + 0.03):
            cylinder(c + x * s * (face - 0.02), c + x * s * (face + 0.02), plate * 0.68, "plate")


def dumbbell(center, along=(1, 0, 0), radius=0.6, half=0.68):
    """`half`: from the middle to each head."""
    c, x = np.asarray(center, float), np.asarray(along, float) / math.hypot(*along)
    cylinder(c - x * half, c + x * half, 0.16)
    for s in (1, -1):
        cylinder(c + x * s * half, c + x * s * (half + 0.57), radius, "rubber", 0.1)


def smith(center, top=None, plate=1.5):
    """A barbell on two rails."""
    c = np.asarray(center, float)
    barbell(c, plate, 6.2)
    top = top or max(16.0, c[1] + 1.6)
    for s in (1, -1):
        box((s * 4.2, top / 2, c[2] - 0.45), (0.45, top, 0.45), "frame", bevel=0.08)
        box((s * 4.2, 0.16, c[2] - 0.45), (0.8, 0.32, 5.0), "frame", bevel=0.1)


def ez_bar(center, plate=0.9, half=3.4):
    c, x = np.asarray(center, float), np.array([1.0, 0, 0])
    cylinder(c - x * half, c + x * half, 0.15)
    for s in (1, -1):
        cylinder(c + x * s * (half - 0.75), c + x * s * (half - 0.35), plate, "rubber", 0.07)


def kettlebell(grip, along=(0, -1, 0)):
    """The ball is off to `along` from the hands at `grip`."""
    grip, way = np.asarray(grip, float), np.asarray(along, float) / math.hypot(*along)
    _keep(mesh.ball(grip + way * 1.5, 0.95), "rubber")
    side = [(-0.55, 0.9), (-0.7, 0.35), (-0.5, 0), (0.5, 0), (0.7, 0.35), (0.55, 0.9)]
    tube([grip + np.array([a, 0, 0]) + way * b for a, b in side], 0.17, "rubber")


def cable(a, b):
    cylinder(a, b, 0.07, "iron")


def pulley(center, along=(1, 0, 0)):
    c, x = np.asarray(center, float), np.asarray(along, float) / math.hypot(*along)
    cylinder(c - x * 0.15, c + x * 0.15, 0.42, "rubber")


def post(x, z, top, wide=0.7):
    """An upright of a machine, with its foot."""
    box((x, top / 2, z), (wide, top, 0.7), "frame", bevel=0.1)
    box((x, 0.16, z), (wide + 1.5, 0.32, 2.4), "frame", bevel=0.1)


def slope(hip, tilt, long=7.2, wide=2.6, seat=True, thick=0.7):
    """A pad behind someone leaning back: `tilt` 0 lying, 90 upright, with the seat."""
    a = math.radians(tilt)
    along, out = np.array([0, math.sin(a), -math.cos(a)]), np.array([0, math.cos(a), math.sin(a)])
    hip = np.asarray(hip, float)
    turned = np.array([[1, 0, 0], [0, along[1], out[1]], [0, along[2], out[2]]])
    box(hip + along * (long / 2 - 0.4) - out * 1.38, (wide, long, thick), turned=turned, bevel=0.2)
    if seat:
        box(hip + [0, -1.32, 0.9], (wide, 0.7, 2.6), bevel=0.2)


def bench(front, back, top=4.3, wide=2.7):
    middle, long = (front + back) / 2, abs(back - front)
    way = np.sign(back - front)
    box((0, top - 0.35, middle), (wide, 0.7, long), bevel=0.22)
    for z in (front + way * 1.3, back - way * 1.3):
        box((0, top / 2 - 0.25, z), (0.42, top - 0.9, 0.5), "frame", bevel=0.08)
        box((0, 0.14, z), (3.4, 0.28, 0.55), "frame", bevel=0.1)
    box((0, 0.55, middle), (0.4, 0.4, long - 3), "frame", bevel=0.08)
