"""Proving grounds: obstacle courses for testing a character (steps, gaps, stepping stones, narrow beams, tunnels, box fields,
floating platforms), each one checked to be crossable by a character with a given jump.

The idea of a set of primitive courses with a difficulty level comes from leggedrobotics/terrain-generator (MIT); the courses and the
check here are written for this add-on.

A course runs along +Y from a start pad to a goal pad; the pads sit at z = 0 and anything below z = -3 (a dark floor in the mesh) means falling out.
"""

import json
import math
import random
from collections import deque

import bpy
from bpy.props import EnumProperty, FloatProperty

from .common import PROVING_OBJECT_NAME
from .humanoid import _flat_material

COURSE_ITEMS = (('MIXED', "Proving ground", "All courses one after the other"), ('STEPS', "Steps", "Up a flight of steps and down again"),
                ('GAPS', "Gaps", "Platforms with gaps to jump"), ('STONES', "Stepping stones", "Small stones across a pit"),
                ('BEAM', "Narrow beam", "A beam over a pit"), ('TUNNEL', "Tunnel", "A low ceiling with side walls"),
                ('BOXES', "Box field", "Low boxes to jump and tall blocks to walk round"),
                ('FLOATING', "Floating platforms", "Platforms at different heights"))
COURSE_KINDS = tuple(item[0] for item in COURSE_ITEMS if item[0] != 'MIXED')
COLOURS = {'ground': (0.42, 0.45, 0.5), 'obstacle': (0.72, 0.42, 0.14), 'start': (0.15, 0.6, 0.25), 'goal': (0.8, 0.15, 0.12), 'ceiling': (0.3, 0.32, 0.38), 'pit': (0.16, 0.17, 0.2)}
ROLES = tuple(COLOURS)
FALL_Z = -3.0
# what the character can do: step up, jump across, stand under
STEP_UP, JUMP_GAP, JUMP_UP, HEIGHT = 0.45, 3.4, 1.2, 1.75
CELL = 0.25


class Box:
    __slots__ = ("x0", "y0", "z0", "x1", "y1", "z1", "role")

    def __init__(self, x0, y0, z0, x1, y1, z1, role):
        self.x0, self.y0, self.z0, self.x1, self.y1, self.z1, self.role = x0, y0, z0, x1, y1, z1, role


def _lerp(a, b, t):
    return a + (b - a) * t


# ---- the courses: each adds boxes from y0 on (level z = 0, centred on x = 0) and returns the y it ends at ----

def _landing(boxes, y0, length, width):
    boxes.append(Box(-width / 2, y0, -0.5, width / 2, y0 + length, 0.0, 'ground'))
    return y0 + length


def _steps(boxes, rng, d, y0, width):
    rise, tread, n = _lerp(0.15, 0.42, d), _lerp(0.9, 0.45, d), 7
    y = _landing(boxes, y0, 2.0, width)
    for k in range(1, n + 1):
        boxes.append(Box(-width / 2, y, -0.5, width / 2, y + tread, rise * k, 'obstacle'))
        y += tread
    boxes.append(Box(-width / 2, y, -0.5, width / 2, y + 2.0, rise * n, 'obstacle'))
    y += 2.0
    for k in range(n - 1, -1, -1):
        boxes.append(Box(-width / 2, y, -0.5, width / 2, y + tread, rise * k if k else 0.0, 'obstacle' if k else 'ground'))
        y += tread
    return _landing(boxes, y, 2.0, width)


def _gaps(boxes, rng, d, y0, width):
    y = _landing(boxes, y0, 2.0, width)
    for _ in range(5):
        gap = _lerp(0.7, 2.5, d) * rng.uniform(0.85, 1.0)
        length = _lerp(3.0, 1.6, d)
        y += gap
        boxes.append(Box(-width / 2, y, -0.5, width / 2, y + length, 0.0, 'obstacle'))
        y += length
    y += _lerp(0.7, 2.5, d) * 0.9
    return _landing(boxes, y, 2.0, width)


def _stones(boxes, rng, d, y0, width):
    y = _landing(boxes, y0, 2.0, width)
    size = _lerp(1.3, 0.7, d)
    x = 0.0
    for _ in range(9):
        y += _lerp(0.8, 1.9, d) * rng.uniform(0.9, 1.0)
        x = max(-width / 2 + size / 2, min(width / 2 - size / 2, x + rng.uniform(-1.4, 1.4) * _lerp(0.4, 1.0, d)))
        top = rng.uniform(-0.25, 0.25) * d
        boxes.append(Box(x - size / 2, y, -0.5, x + size / 2, y + size, top, 'obstacle'))
        y += size
    y += _lerp(0.8, 1.9, d)
    return _landing(boxes, y, 2.0, width)


def _beam(boxes, rng, d, y0, width):
    y = _landing(boxes, y0, 2.0, width)
    w, length = _lerp(1.4, 0.5, d), 14.0
    boxes.append(Box(-w / 2, y, -0.5, w / 2, y + length, 0.0, 'obstacle'))
    return _landing(boxes, y + length, 2.0, width)


def _tunnel(boxes, rng, d, y0, width):
    y = _landing(boxes, y0, 2.0, width)
    length, top = 10.0, _lerp(2.6, 1.95, d)
    boxes.append(Box(-width / 2, y, -0.5, width / 2, y + length, 0.0, 'ground'))
    boxes.append(Box(-width / 2, y, top, width / 2, y + length, top + 0.4, 'ceiling'))
    boxes.append(Box(-width / 2, y, 0.0, -width / 2 + 0.4, y + length, top, 'obstacle'))
    boxes.append(Box(width / 2 - 0.4, y, 0.0, width / 2, y + length, top, 'obstacle'))
    return _landing(boxes, y + length, 2.0, width)


def _boxes(boxes, rng, d, y0, width):
    y = _landing(boxes, y0, 2.0, width)
    columns = max(2, int(width // 1.6))
    pitch = width / columns
    length = 16.0
    boxes.append(Box(-width / 2, y, -0.5, width / 2, y + length, 0.0, 'ground'))
    for row in range(int(length // 2.0)):
        free = rng.randrange(columns)
        for c in range(columns):
            if c == free and rng.random() < 0.8:
                continue
            x0 = -width / 2 + c * pitch + 0.2
            low = rng.random() > d * 0.7
            height = rng.uniform(0.3, _lerp(0.5, 1.0, d)) if low else rng.uniform(1.9, 2.6)
            boxes.append(Box(x0, y + row * 2.0 + 0.5, 0.0, x0 + pitch - 0.4, y + row * 2.0 + 1.5, height, 'obstacle'))
    return _landing(boxes, y + length, 2.0, width)


def _floating(boxes, rng, d, y0, width):
    y = _landing(boxes, y0, 2.0, width)
    z = 0.0
    for _ in range(8):
        y += _lerp(0.8, 1.7, d)
        z = max(0.0, min(1.6, z + rng.uniform(-0.4, 0.4) * (0.4 + d)))
        size = _lerp(2.0, 1.2, d)
        x = rng.uniform(-1, 1) * max(0.0, width / 2 - size / 2) * 0.6
        boxes.append(Box(x - size / 2, y, z - 0.4, x + size / 2, y + size, z, 'obstacle'))
        y += size
    y += _lerp(0.8, 1.7, d)
    return _landing(boxes, y, 2.0, width)


_BUILDERS = {'STEPS': _steps, 'GAPS': _gaps, 'STONES': _stones, 'BEAM': _beam, 'TUNNEL': _tunnel, 'BOXES': _boxes, 'FLOATING': _floating}


def build_course(kind='MIXED', difficulty=0.5, seed=0, width=5.0):
    """-> {"boxes": [Box], "start": (x, y, z), "goal": (x, y, z), "length": m}: start pad first, goal pad last."""
    rng = random.Random(seed * 7919 + sum(map(ord, kind)))
    d = max(0.0, min(1.0, difficulty))
    width = max(3.0, width)
    boxes = [Box(-width / 2, -5.0, -0.5, width / 2, 0.0, 0.0, 'start')]
    y = 0.0
    for part in (COURSE_KINDS if kind == 'MIXED' else (kind,)):
        y = _BUILDERS[part](boxes, rng, d, y, width)
    boxes.append(Box(-width / 2, y, -0.5, width / 2, y + 4.0, 0.0, 'goal'))
    return {"boxes": boxes, "start": (0.0, -2.5, 0.0), "goal": (0.0, y + 2.0, 0.0), "length": y + 4.0}


# ---- the check: a character walks, steps up, jumps and falls over a grid of the tops of all boxes ----

def _cells(boxes):
    cells = {}
    for index, box in enumerate(boxes):
        nx, ny = max(1, round((box.x1 - box.x0) / CELL)), max(1, round((box.y1 - box.y0) / CELL))
        for i in range(nx):
            x = box.x0 + (i + 0.5) * (box.x1 - box.x0) / nx
            for j in range(ny):
                y = box.y0 + (j + 0.5) * (box.y1 - box.y0) / ny
                z = box.z1
                if any(o is not box and o.x0 < x < o.x1 and o.y0 < y < o.y1 and o.z0 < z + HEIGHT and o.z1 > z + 0.05 for o in boxes):
                    continue
                cells[(round(x / CELL), round(y / CELL), round(z * 100))] = (x, y, z, index)
    return cells


def _blocked(boxes, x, y, ox, oy, top):
    """Something solid stands between the two points at the height of the body (sampled every 10 cm, so thin walls count)."""
    steps = max(1, int(math.hypot(ox - x, oy - y) / 0.1))
    low, high = top + 0.3, top + 0.9
    near = [b for b in boxes if b.z1 > low and b.z0 < high and min(x, ox) - 0.01 < b.x1 and max(x, ox) + 0.01 > b.x0
            and min(y, oy) - 0.01 < b.y1 and max(y, oy) + 0.01 > b.y0]
    for k in range(1, steps):
        px, py = x + (ox - x) * k / steps, y + (oy - y) * k / steps
        if any(b.x0 < px < b.x1 and b.y0 < py < b.y1 for b in near):
            return True
    return False


def course_reachable(course, jump_up=JUMP_UP):
    """True when the goal pad can be walked, stepped and jumped to from the start pad."""
    boxes = course["boxes"]
    cells = _cells(boxes)
    reach = int(JUMP_GAP / CELL) + 1
    size = reach
    buckets = {}
    for key, cell in cells.items():
        buckets.setdefault((key[0] // size, key[1] // size), []).append(key)
    start = min((k for k, c in cells.items() if c[3] == 0), key=lambda k: math.hypot(cells[k][0] - course["start"][0], cells[k][1] - course["start"][1]))
    goal_index = len(boxes) - 1
    seen = {start}
    queue = deque([start])
    while queue:
        key = queue.popleft()
        x, y, z, index = cells[key]
        if index == goal_index:
            return True
        bx, by = key[0] // size, key[1] // size
        for gx in (bx - 1, bx, bx + 1):
            for gy in (by - 1, by, by + 1):
                for other in buckets.get((gx, gy), ()):
                    if other in seen:
                        continue
                    ox, oy, oz, _ = cells[other]
                    dist = math.hypot(ox - x, oy - y)
                    if dist > JUMP_GAP:
                        continue
                    rise = oz - z
                    if rise > (STEP_UP if dist <= 0.5 else min(STEP_UP, jump_up - 0.3 * dist) if dist <= 1.2 else jump_up - 0.3 * dist):
                        continue
                    top = max(z, oz)
                    if _blocked(boxes, x, y, ox, oy, top):
                        continue
                    seen.add(other)
                    queue.append(other)
    return False


# ---- the mesh ----

def course_mesh(course, name):
    verts, faces, slots = [], [], []
    width = course["boxes"][0].x1 - course["boxes"][0].x0
    pit = Box(-width * 1.5, -8.0, FALL_Z - 0.4, width * 1.5, course["length"] + 4.0, FALL_Z, 'pit')      # only to be seen: where a fall ends
    for box in course["boxes"] + [pit]:
        base = len(verts)
        x0, y0, z0, x1, y1, z1 = box.x0, box.y0, box.z0, box.x1, box.y1, box.z1
        verts += [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        for face in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            faces.append(tuple(base + i for i in face))
            slots.append(ROLES.index(box.role))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    for role in ROLES:
        mesh.materials.append(_flat_material("GLA_Course_" + role, COLOURS[role]))
    for polygon, slot in zip(mesh.polygons, slots):
        polygon.material_index = slot
    mesh.update()
    return mesh


def build_proving_ground(context, kind='MIXED', difficulty=0.5, seed=0, width=5.0, location=(0, 0, 0)):
    """-> the course object; it replaces an earlier one. Custom property gla_course holds start, goal and the fall level."""
    for old in [o for o in bpy.data.objects if o.name.startswith(PROVING_OBJECT_NAME)]:
        for child in list(old.children):
            bpy.data.objects.remove(child)
        bpy.data.objects.remove(old)
    course = build_course(kind, difficulty, seed, width)
    obj = bpy.data.objects.new(PROVING_OBJECT_NAME, course_mesh(course, PROVING_OBJECT_NAME))
    context.scene.collection.objects.link(obj)
    obj.location = location
    obj["gla_course"] = json.dumps({"kind": kind, "difficulty": difficulty, "seed": seed, "start": course["start"], "goal": course["goal"],
                                    "length": course["length"], "fall_z": FALL_Z})
    for label, point in (("GLA_Start", course["start"]), ("GLA_Goal", course["goal"])):
        marker = bpy.data.objects.new(label, None)
        marker.empty_display_size = 0.5
        context.scene.collection.objects.link(marker)
        marker.parent = obj
        marker.location = point
    context.view_layer.update()
    return obj


class OBJECT_OT_GLAProvingGround(bpy.types.Operator):
    """Builds an obstacle course at the 3D cursor, with a start pad, a goal pad and markers; the same settings and seed make the same course"""
    bl_idname = "object.gla_proving_ground"
    bl_label = "Generate Proving Ground"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        scene = context.scene
        obj = build_proving_ground(context, scene.gla_course_kind, scene.gla_course_difficulty, scene.wfc_seed, scene.gla_course_width,
                                   scene.cursor.location)
        for o in context.selected_objects:
            o.select_set(False)
        obj.select_set(True)
        context.view_layer.objects.active = obj
        ok = course_reachable(build_course(scene.gla_course_kind, scene.gla_course_difficulty, scene.wfc_seed, scene.gla_course_width))
        self.report({'INFO'} if ok else {'WARNING'}, "Course built, crossable" if ok else "Course built, but a jump may be too hard")
        return {'FINISHED'}


def _draw_course(layout, scene):
    col = layout.column(align=True)
    col.prop(scene, "gla_course_kind", text="Course")
    col.prop(scene, "gla_course_difficulty", text="Difficulty")
    col.prop(scene, "gla_course_width", text="Width (m)")
    col.prop(scene, "wfc_seed", text="Seed")
    big = layout.row()
    big.scale_y = 1.4
    big.operator("object.gla_proving_ground", icon='MOD_BUILD')


COURSE_CLASSES = (OBJECT_OT_GLAProvingGround,)
COURSE_PROPS = {
    "gla_course_kind": lambda: EnumProperty(name="Course", items=COURSE_ITEMS, default='MIXED'),
    "gla_course_difficulty": lambda: FloatProperty(name="Difficulty", default=0.5, min=0.0, max=1.0),
    "gla_course_width": lambda: FloatProperty(name="Width", default=5.0, min=3.0, max=12.0, unit='LENGTH'),
}
