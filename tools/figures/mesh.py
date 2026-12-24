"""Splitting the body's faces, and simple solids, as plain arrays (points, triangles)."""

import numpy as np
from scipy.sparse import coo_matrix


def split(count, faces):
    """One round of Catmull-Clark: the matrix that gives the new points, the new faces, and
    which old face each came from."""
    edges, edge_faces = {}, []
    for f, corners in enumerate(faces):
        for a, b in zip(corners, corners[1:] + corners[:1]):
            key = (min(a, b), max(a, b))
            if key not in edges:
                edges[key] = len(edges)
                edge_faces.append([])
            edge_faces[edges[key]].append(f)
    first_edge, first_face = count, count + len(edges)
    rows, columns, values = [], [], []

    def add(row, column, value):
        rows.append(row), columns.append(column), values.append(value)

    around_faces, around_edges = [[] for _ in range(count)], [[] for _ in range(count)]
    for f, corners in enumerate(faces):
        for c in corners:
            add(first_face + f, c, 1 / len(corners))
            around_faces[c].append(f)
    for (a, b), e in edges.items():
        around_edges[a].append((e, b)), around_edges[b].append((e, a))
        near = edge_faces[e]
        share = 0.25 if len(near) == 2 else 0.5
        add(first_edge + e, a, share), add(first_edge + e, b, share)
        if len(near) == 2:
            for f in near:
                for c in faces[f]:
                    add(first_edge + e, c, 0.25 / len(faces[f]))
    for p in range(count):
        rim = [b for e, b in around_edges[p] if len(edge_faces[e]) < 2]
        n = len(around_faces[p])
        if rim or n < 3:
            add(p, p, 1 - 0.125 * len(rim))
            for b in rim:
                add(p, b, 0.125)
            continue
        add(p, p, (n - 3) / n + 1 / n)  # its own share, and half of every edge's middle
        for _, b in around_edges[p]:
            add(p, b, 1 / n**2)
        for f in around_faces[p]:
            for c in faces[f]:
                add(p, c, 1 / (n**2 * len(faces[f])))
    size = (first_face + len(faces), count)
    matrix = coo_matrix((values, (rows, columns)), size).tocsr()
    fine, source = [], []
    for f, corners in enumerate(faces):
        spots = [
            first_edge + edges[(min(a, b), max(a, b))]
            for a, b in zip(corners, corners[1:] + corners[:1])
        ]
        for i, c in enumerate(corners):
            fine.append([c, spots[i], first_face + f, spots[i - 1]])
            source.append(f)
    return matrix, fine, np.array(source)


def smooth(count, faces, times):
    matrix, source = None, np.arange(len(faces))
    for _ in range(times):
        step, faces, came = split(count, [list(f) for f in faces])
        matrix = step if matrix is None else step @ matrix
        source, count = source[came], step.shape[0]
    return matrix, np.array(faces), source


def triangles(quads):
    return quads[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3)


def _frame(way):
    way = way / np.linalg.norm(way)
    side = np.cross(way, [0, 1, 0] if abs(way[1]) < 0.9 else [1, 0, 0])
    side /= np.linalg.norm(side)
    return way, side, np.cross(way, side)


def cylinder(a, b, radius, sides=40):
    a, b = np.asarray(a, float), np.asarray(b, float)
    _, u, v = _frame(b - a)
    turn = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    ring = radius * (np.cos(turn)[:, None] * u + np.sin(turn)[:, None] * v)
    points = np.vstack([a + ring, b + ring, a, b])
    i = np.arange(sides)
    j = (i + 1) % sides
    faces = np.vstack(
        [
            np.stack([i, j, j + sides], 1),
            np.stack([i, j + sides, i + sides], 1),
            np.stack([np.full(sides, 2 * sides), j, i], 1),
            np.stack([np.full(sides, 2 * sides + 1), i + sides, j + sides], 1),
        ]
    )
    return points, faces


def ball(center, axes, rings=12, sides=24):
    """`axes`: the three half-axes as columns (a number: a sphere)."""
    if np.ndim(axes) == 0:
        axes = np.eye(3) * axes
    t, p = np.meshgrid(np.linspace(0, np.pi, rings + 1), np.linspace(0, 2 * np.pi, sides + 1))
    unit = np.stack([np.sin(t) * np.cos(p), np.cos(t), np.sin(t) * np.sin(p)], -1).reshape(-1, 3)
    a = (np.arange(sides)[:, None] * (rings + 1) + np.arange(rings)).ravel()
    b = a + rings + 1
    faces = np.vstack([np.stack([a, a + 1, b + 1], 1), np.stack([a, b + 1, b], 1)])
    return np.asarray(center, float) + unit @ np.asarray(axes, float).T, faces


def box(center, size, turned=None):
    corners = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]) / 2
    points = corners * np.asarray(size, float)
    if turned is not None:
        points = points @ np.asarray(turned, float).T
    quads = [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]]
    return points + np.asarray(center, float), triangles(np.array(quads))


def join(*solids):
    points, faces, start = [], [], 0
    for p, f in solids:
        points.append(p), faces.append(f + start)
        start += len(p)
    return np.vstack(points), np.vstack(faces)
