"""Equipment, in the figure's coordinates (see body.py; the floor is y = 0)."""

import math

import bpy
import numpy as np
from mathutils import Matrix, Vector

THINGS = []  # (object, material) of the drawing being made


def blender(p):
    return Vector((float(p[0]), -float(p[2]), float(p[1])))


def _keep(thing, material, bevel=0):
    if bevel:
        edge = thing.modifiers.new("edge", "BEVEL")
        edge.width, edge.segments = bevel, 4
        edge.limit_method, edge.angle_limit = "ANGLE", 0.6
    THINGS.append((thing, material))


def cylinder(a, b, radius, material="steel", bevel=0, sides=64):
    a, b = blender(a), blender(b)
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=sides, radius=radius, depth=(b - a).length, location=(a + b) / 2
    )
    thing = bpy.context.object
    thing.rotation_euler = (b - a).to_track_quat("Z", "Y").to_euler()
    _keep(thing, material, bevel)


def box(center, size, material="pad", turned=None, bevel=0.12):
    """`size` along x, y, z; `turned`: a rotation in the figure's coordinates."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=blender(center))
    thing = bpy.context.object
    thing.scale = (size[0], size[2], size[1])
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if turned is not None:
        swap = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]])
        thing.rotation_euler = Matrix((swap @ turned @ swap.T).tolist()).to_euler()
    _keep(thing, material, bevel)


def tube(points, radius, material="frame"):
    curve = bpy.data.curves.new("tube", "CURVE")
    curve.dimensions, curve.bevel_depth, curve.bevel_resolution = "3D", radius, 6
    curve.use_fill_caps = True
    line = curve.splines.new("POLY")
    line.points.add(len(points) - 1)
    for spot, p in zip(line.points, points):
        spot.co = (*blender(p), 1)
    thing = bpy.data.objects.new("tube", curve)
    bpy.context.collection.objects.link(thing)
    _keep(thing, material)


def fist(center, hand, side):
    """A closed hand around a handle at `center` (`hand` as in rig.hand)."""
    center = np.asarray(center, float) - hand[:, 0] * 0.18
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, location=blender(center))
    thing = bpy.context.object
    fingers, palm, thumb = (blender(v) for v in hand.T)
    turned = Matrix((thumb, fingers, palm)).transposed()
    if turned.determinant() < 0:
        turned.col[2] *= -1
    thing.matrix_world = (
        Matrix.Translation(blender(center))
        @ turned.to_4x4()
        @ Matrix.Diagonal((0.54, 0.72, 0.46, 1))
    )
    _keep(thing, f"hand {side}")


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
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=48, ring_count=24, radius=0.95, location=blender(grip + way * 1.5)
    )
    _keep(bpy.context.object, "rubber")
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
