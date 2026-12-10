"""Caves: a cellular-automaton map (random fill, smoothing), every chamber joined by corridors, and a floor, walls and ceiling built from
it. The start and the goal are the two ends of the longest walk, and a check walks the finished cave to prove it can be crossed.

The method (random fill and smoothing, union-find to join the chambers) is the one described by AK-Saigyouji/Procedural-Cave-Generator
(MIT); the code is written for this add-on.
"""

import json
import math
import random
from collections import deque

import bpy
from bpy.props import FloatProperty, IntProperty

from .common import CAVE_OBJECT_NAME
from .humanoid import _flat_material

COLOURS = {'floor': (0.34, 0.3, 0.26), 'wall': (0.55, 0.46, 0.36), 'ceiling': (0.26, 0.24, 0.23)}
ROLES = tuple(COLOURS)
CELL_SIZE = 1.0
HEIGHT = 1.75                  # the character; a cell needs this much room above the floor
MAX_SLOPE = 0.84               # the character climbs about 40 degrees
NEIGHBOURS = ((1, 0), (-1, 0), (0, 1), (0, -1))


def _neighbour_walls(grid, size, i, j):
    return sum(1 for di in (-1, 0, 1) for dj in (-1, 0, 1) if (di or dj) and not (0 < i + di < size - 1 and 0 < j + dj < size - 1 and grid[i + di][j + dj]))


def _smooth(grid, size, rounds=5):
    for _ in range(rounds):
        new = [[False] * size for _ in range(size)]
        for i in range(1, size - 1):
            for j in range(1, size - 1):
                walls = _neighbour_walls(grid, size, i, j)
                new[i][j] = grid[i][j] if walls == 4 else walls < 4
        grid = new
    return grid


def _regions(grid, size):
    """-> list of lists of open cells, each one 4-connected."""
    seen, found = set(), []
    for i in range(size):
        for j in range(size):
            if grid[i][j] and (i, j) not in seen:
                seen.add((i, j))
                queue, region = deque([(i, j)]), []
                while queue:
                    ci, cj = queue.popleft()
                    region.append((ci, cj))
                    for di, dj in NEIGHBOURS:
                        n = (ci + di, cj + dj)
                        if n not in seen and 0 <= n[0] < size and 0 <= n[1] < size and grid[n[0]][n[1]]:
                            seen.add(n)
                            queue.append(n)
                found.append(region)
    return found


def _carve(grid, size, a, b):
    """A corridor two cells wide from a to b."""
    steps = max(abs(b[0] - a[0]), abs(b[1] - a[1]), 1)
    for k in range(steps + 1):
        i, j = round(a[0] + (b[0] - a[0]) * k / steps), round(a[1] + (b[1] - a[1]) * k / steps)
        for di in (0, 1):
            for dj in (0, 1):
                if 0 < i + di < size - 1 and 0 < j + dj < size - 1:
                    grid[i + di][j + dj] = True


def _join(grid, size, rng):
    """Join every chamber to the others by the shortest corridors (a minimum spanning tree, with union-find)."""
    rooms = _regions(grid, size)
    if len(rooms) < 2:
        return
    samples = [rng.sample(r, min(len(r), 60)) for r in rooms]
    edges = []
    for a in range(len(rooms)):
        for b in range(a + 1, len(rooms)):
            best = min(((math.hypot(p[0] - q[0], p[1] - q[1]), p, q) for p in samples[a] for q in samples[b]), key=lambda e: e[0])
            edges.append((best[0], a, b, best[1], best[2]))
    parent = list(range(len(rooms)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for _, a, b, p, q in sorted(edges):
        if find(a) != find(b):
            parent[find(a)] = find(b)
            _carve(grid, size, p, q)


def _walkable(grid, size):
    """Cells that lie in a 2x2 block of open cells: the character fits there."""
    ok = set()
    for i in range(size - 1):
        for j in range(size - 1):
            if grid[i][j] and grid[i + 1][j] and grid[i][j + 1] and grid[i + 1][j + 1]:
                ok.update(((i, j), (i + 1, j), (i, j + 1), (i + 1, j + 1)))
    return ok


def _bfs(cells, start):
    dist = {start: 0}
    queue = deque([start])
    while queue:
        i, j = queue.popleft()
        for di, dj in NEIGHBOURS:
            n = (i + di, j + dj)
            if n in cells and n not in dist:
                dist[n] = dist[(i, j)] + 1
                queue.append(n)
    return dist


def _noise(rng, size, step, amount):
    """Smooth noise on a grid of (size + 1)^2 points: random values every `step` points, blended in between."""
    n = size // step + 2
    coarse = [[rng.uniform(0, amount) for _ in range(n)] for _ in range(n)]
    out = []
    for i in range(size + 1):
        row = []
        for j in range(size + 1):
            fi, fj = i / step, j / step
            i0, j0 = int(fi), int(fj)
            ti, tj = fi - i0, fj - j0
            ti, tj = ti * ti * (3 - 2 * ti), tj * tj * (3 - 2 * tj)
            top = coarse[i0][j0] * (1 - tj) + coarse[i0][j0 + 1] * tj
            bottom = coarse[i0 + 1][j0] * (1 - tj) + coarse[i0 + 1][j0 + 1] * tj
            row.append(top * (1 - ti) + bottom * ti)
        out.append(row)
    return out


def build_cave(size=48, density=0.46, roughness=0.5, seed=0):
    """-> {"size", "open": 2D bools, "floor", "ceil": (size + 1)^2 heights, "start", "goal" (cells), "cells": walkable cells}.
    Every open cell is joined to every other one; start and goal are the two ends of the longest walk."""
    size = max(16, size)
    for attempt in range(20):
        rng = random.Random(seed * 7919 + attempt * 104729 + size)
        grid = [[0 < i < size - 1 and 0 < j < size - 1 and rng.random() >= density for j in range(size)] for i in range(size)]
        grid = _smooth(grid, size)
        for region in _regions(grid, size):
            if len(region) < 12:
                for i, j in region:
                    grid[i][j] = False
        _join(grid, size, rng)
        ok = _walkable(grid, size)
        if not ok:
            continue
        start = next(iter(sorted(ok)))
        main = _bfs(ok, start)
        ok = set(main)
        for i in range(size):
            for j in range(size):
                grid[i][j] = (i, j) in ok
        if len(ok) >= size * size * 0.12:
            break
    far = max(main, key=lambda c: (main[c], c))
    from_far = _bfs(ok, far)
    goal = max(from_far, key=lambda c: (from_far[c], c))
    rough = max(0.0, min(1.0, roughness))
    floor = _noise(rng, size, 4, 1.6 * rough)
    shift = floor[far[0]][far[1]]
    floor = [[z - shift for z in row] for row in floor]
    ceil = _noise(rng, size, 6, 1.2)
    ceil = [[floor[i][j] + HEIGHT + 1.4 + ceil[i][j] for j in range(size + 1)] for i in range(size + 1)]
    wobble = [[(rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3)) for _ in range(size + 1)] for _ in range(size + 1)]
    return {"size": size, "open": grid, "floor": floor, "ceil": ceil, "start": far, "goal": goal, "cells": ok, "wobble": wobble}


def _centre(cave, cell):
    """World position of the middle of a floor cell (the cave is centred on the origin)."""
    i, j = cell
    f = cave["floor"]
    half = cave["size"] * CELL_SIZE / 2
    return ((i + 0.5) * CELL_SIZE - half, (j + 0.5) * CELL_SIZE - half, (f[i][j] + f[i + 1][j] + f[i][j + 1] + f[i + 1][j + 1]) / 4)


def cave_reachable(cave):
    """True when the character can walk from start to goal: through cells with room to stand, over slopes it can climb."""
    f, c = cave["floor"], cave["ceil"]
    grid = cave["open"]
    mid = lambda i, j: (f[i][j] + f[i + 1][j] + f[i][j + 1] + f[i + 1][j + 1]) / 4
    roomy = {cell for cell in cave["cells"] if all(c[cell[0] + a][cell[1] + b] - f[cell[0] + a][cell[1] + b] >= HEIGHT + 0.2 for a in (0, 1) for b in (0, 1))}
    start, goal = cave["start"], cave["goal"]
    if start not in roomy or goal not in roomy:
        return False
    seen = {start}
    queue = deque([start])
    while queue:
        i, j = queue.popleft()
        if (i, j) == goal:
            return True
        for di, dj in NEIGHBOURS:
            n = (i + di, j + dj)
            if n in roomy and n not in seen and grid[n[0]][n[1]] and abs(mid(*n) - mid(i, j)) <= MAX_SLOPE * CELL_SIZE:
                seen.add(n)
                queue.append(n)
    return False


# ---- the mesh ----

def cave_mesh(cave, name):
    size, grid, f, c = cave["size"], cave["open"], cave["floor"], cave["ceil"]
    half = size * CELL_SIZE / 2
    verts, index, faces, slots = [], {}, [], []

    def vert(kind, i, j):
        key = (kind, i, j)
        if key not in index:
            index[key] = len(verts)
            wx, wy = cave["wobble"][i][j]      # the walls are not straight: every corner is pushed a little aside
            verts.append((i * CELL_SIZE - half + wx, j * CELL_SIZE - half + wy, (f if kind == 'f' else c)[i][j]))
        return index[key]

    def quad(corners, role, toward):
        """Add the face with its front turned to `toward` (a point inside the cave)."""
        ids = [vert(*k) for k in corners]
        p = [verts[v] for v in ids]
        n = ((p[1][1] - p[0][1]) * (p[2][2] - p[0][2]) - (p[1][2] - p[0][2]) * (p[2][1] - p[0][1]),
             (p[1][2] - p[0][2]) * (p[2][0] - p[0][0]) - (p[1][0] - p[0][0]) * (p[2][2] - p[0][2]),
             (p[1][0] - p[0][0]) * (p[2][1] - p[0][1]) - (p[1][1] - p[0][1]) * (p[2][0] - p[0][0]))
        away = sum(n[k] * (toward[k] - p[0][k]) for k in range(3))
        faces.append(tuple(ids) if away >= 0 else tuple(reversed(ids)))
        slots.append(ROLES.index(role))

    for i in range(size):
        for j in range(size):
            if not grid[i][j]:
                continue
            mx, my = (i + 0.5) * CELL_SIZE - half, (j + 0.5) * CELL_SIZE - half
            zf = (f[i][j] + f[i + 1][j] + f[i][j + 1] + f[i + 1][j + 1]) / 4
            zc = (c[i][j] + c[i + 1][j] + c[i][j + 1] + c[i + 1][j + 1]) / 4
            quad([('f', i, j), ('f', i + 1, j), ('f', i + 1, j + 1), ('f', i, j + 1)], 'floor', (mx, my, zf + 1.0))
            quad([('c', i, j), ('c', i + 1, j), ('c', i + 1, j + 1), ('c', i, j + 1)], 'ceiling', (mx, my, zc - 1.0))
            here = (mx, my, (zf + zc) / 2)
            for di, dj, ends in ((1, 0, ((i + 1, j), (i + 1, j + 1))), (-1, 0, ((i, j), (i, j + 1))),
                                 (0, 1, ((i, j + 1), (i + 1, j + 1))), (0, -1, ((i, j), (i + 1, j)))):
                if not (0 <= i + di < size and 0 <= j + dj < size and grid[i + di][j + dj]):
                    (a0, a1), (b0, b1) = ends
                    quad([('f', a0, a1), ('f', b0, b1), ('c', b0, b1), ('c', a0, a1)], 'wall', here)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    for role in ROLES:
        mesh.materials.append(_flat_material("GLA_Cave_" + role, COLOURS[role]))
    for polygon, slot in zip(mesh.polygons, slots):
        polygon.material_index = slot
    mesh.update()
    return mesh


def build_cave_object(context, size=48, density=0.46, roughness=0.5, seed=0, location=(0, 0, 0)):
    """-> the cave object; it replaces an earlier one. Custom property gla_cave holds the start and the goal."""
    for old in [o for o in bpy.data.objects if o.name.startswith(CAVE_OBJECT_NAME)]:
        for child in list(old.children):
            bpy.data.objects.remove(child)
        bpy.data.objects.remove(old)
    cave = build_cave(size, density, roughness, seed)
    obj = bpy.data.objects.new(CAVE_OBJECT_NAME, cave_mesh(cave, CAVE_OBJECT_NAME))
    context.scene.collection.objects.link(obj)
    obj.location = location
    start, goal = _centre(cave, cave["start"]), _centre(cave, cave["goal"])
    obj["gla_cave"] = json.dumps({"size": cave["size"], "density": density, "roughness": roughness, "seed": seed, "start": start, "goal": goal,
                                  "crossable": cave_reachable(cave)})
    for label, point in (("GLA_Start", start), ("GLA_Goal", goal)):
        marker = bpy.data.objects.new(label, None)
        marker.empty_display_size = 0.5
        context.scene.collection.objects.link(marker)
        marker.parent = obj
        marker.location = point
    context.view_layer.update()
    return obj


class OBJECT_OT_GLACave(bpy.types.Operator):
    """Builds a cave at the 3D cursor: chambers joined by corridors, with a start and a goal at its two far ends; the same settings and seed make the same cave"""
    bl_idname = "object.gla_cave"
    bl_label = "Generate Cave"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        scene = context.scene
        obj = build_cave_object(context, scene.gla_cave_size, scene.gla_cave_density, scene.gla_cave_roughness, scene.wfc_seed, scene.cursor.location)
        for o in context.selected_objects:
            o.select_set(False)
        obj.select_set(True)
        context.view_layer.objects.active = obj
        ok = json.loads(obj["gla_cave"])["crossable"]
        self.report({'INFO'} if ok else {'WARNING'}, "Cave built, crossable" if ok else "Cave built, but it may not be crossable")
        return {'FINISHED'}


def _draw_cave(layout, scene):
    col = layout.column(align=True)
    col.prop(scene, "gla_cave_size", text="Size (cells)")
    col.prop(scene, "gla_cave_density", text="Rock")
    col.prop(scene, "gla_cave_roughness", text="Rough floor")
    col.prop(scene, "wfc_seed", text="Seed")
    big = layout.row()
    big.scale_y = 1.4
    big.operator("object.gla_cave", icon='MOD_BUILD')


CAVE_CLASSES = (OBJECT_OT_GLACave,)
CAVE_PROPS = {
    "gla_cave_size": lambda: IntProperty(name="Size", default=48, min=16, max=120, description="Cells along each side; a cell is 1 m"),
    "gla_cave_density": lambda: FloatProperty(name="Rock", default=0.46, min=0.38, max=0.55,
                                              description="How much of the map starts as rock: more rock makes narrower, more broken caves"),
    "gla_cave_roughness": lambda: FloatProperty(name="Rough floor", default=0.5, min=0.0, max=1.0, description="How uneven the floor is"),
}
