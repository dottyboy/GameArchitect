"""Draw a vehicle: a skeleton of stations and sockets, and a shell generated around it.

A *station* is a box-shaped empty standing across the vehicle: its place along the length (Y, the front is -Y), its width
and height (the scale of the box) and its roundness decide one cross-section. The shell is lofted through the stations
(smoothly), so stretching one box reshapes the car. A *socket* is a typed empty -- wheel, door, light, propeller, coupling
-- and becomes a part of its own (with its pivot) at that place; sockets left of the centre are mirrored to the right.
Everything is coloured with vertex colours, so the result exports to glTF as it is.
"""

import math

import bmesh
import bpy
from bpy.props import EnumProperty, FloatVectorProperty
from mathutils import Vector

from .nature import _select, _set_active_colour, _vertex_colour_material
from .vehicles import _prism, _wheel

SOCKET_ITEMS = (('WHEEL', "Wheel", "A wheel; its size is the radius"), ('DOOR', "Door", "A door that opens around its front edge"),
                ('LIGHT', "Light", "A head or tail light"), ('PROPELLER', "Propeller", "A propeller or fan that spins around Y"),
                ('COUPLING', "Coupling", "Where a trailer or another unit hooks on"),
                ('TRACK', "Track", "A caterpillar track beside the body; size is the sprocket radius, gla_length its length"),
                ('SKI', "Ski", "A ski on a strut; size is half its length; its foot is the point"),
                ('BOGIE', "Rail bogie", "Four rail wheels on a frame; size is the wheel radius, gla_gauge the track gauge"),
                ('LEG', "Leg", "A two-jointed leg; size is its length, the hip is the point"))
PRESET_ITEMS = (('SPORTS', "Sports car", "Low fastback with wide rear wings"), ('SEDAN', "Sedan", "Four doors and a boot"),
                ('BUS', "Bus", "A long tall box with a rounded nose"), ('AIRBOAT', "Airboat", "A flat hull with a fan at the stern"),
                ('TRACKED', "Tracked", "A boxy hull on two caterpillar tracks"), ('SNOW', "Snow sled", "Skis in front, a track behind"),
                ('RAILCAR', "Rail car", "A long car on two bogies with couplings"), ('WALKER', "Walker", "A body on four jointed legs"))
RING = 40
_GLASS = (0.04, 0.08, 0.12)
_TYRE = (0.03, 0.03, 0.035)
_STEEL = (0.18, 0.18, 0.2)
_SIZES = {'WHEEL': 0.35, 'DOOR': 0.9, 'LIGHT': 0.1, 'PROPELLER': 0.7, 'COUPLING': 0.15, 'TRACK': 0.5, 'SKI': 0.8, 'BOGIE': 0.45, 'LEG': 1.5}

# (y, zc, half width, half height, roundness) per station; sockets (kind, x, y, z, size)
_PRESETS = {
    'SPORTS': ([(-2.25, 0.42, 0.55, 0.14, 2.6), (-1.8, 0.5, 0.8, 0.22, 3.0), (-1.0, 0.55, 0.88, 0.3, 3.2), (-0.2, 0.72, 0.9, 0.5, 3.0),
                (0.7, 0.74, 0.92, 0.5, 3.0), (1.5, 0.62, 0.95, 0.4, 3.0), (2.25, 0.45, 0.8, 0.22, 3.0)],
               [('WHEEL', 0.88, -1.45, 0.33, 0.33), ('WHEEL', 0.93, 1.5, 0.35, 0.35), ('DOOR', 0.9, 0.1, 0.72, 0.9),
                ('LIGHT', 0.55, -2.0, 0.58, 0.1), ('LIGHT', 0.6, 2.2, 0.55, 0.08)]),
    'SEDAN': ([(-2.3, 0.5, 0.75, 0.2, 3.0), (-1.7, 0.6, 0.85, 0.3, 3.4), (-0.9, 0.68, 0.9, 0.38, 3.4), (-0.5, 0.88, 0.88, 0.58, 3.4),
               (0.6, 0.88, 0.88, 0.58, 3.4), (1.0, 0.78, 0.9, 0.48, 3.4), (1.7, 0.7, 0.9, 0.4, 3.4), (2.3, 0.62, 0.82, 0.32, 3.0)],
              [('WHEEL', 0.88, -1.4, 0.33, 0.33), ('WHEEL', 0.88, 1.4, 0.33, 0.33), ('DOOR', 0.9, -0.35, 0.85, 0.9),
               ('DOOR', 0.9, 0.6, 0.85, 0.8), ('LIGHT', 0.6, -2.25, 0.62, 0.1), ('LIGHT', 0.6, 2.25, 0.7, 0.08)]),
    'BUS': ([(-5.5, 1.4, 1.1, 1.2, 5.0), (-5.0, 1.65, 1.25, 1.4, 5.0), (0.0, 1.7, 1.28, 1.45, 6.0), (5.0, 1.7, 1.28, 1.45, 6.0),
             (5.5, 1.7, 1.2, 1.4, 5.0)],
            [('WHEEL', 1.15, -3.7, 0.5, 0.5), ('WHEEL', 1.15, 3.4, 0.5, 0.5), ('DOOR', 1.28, -2.0, 1.1, 1.2),
             ('LIGHT', 0.9, -5.45, 0.8, 0.15), ('LIGHT', 0.9, 5.45, 0.9, 0.12)]),
    'AIRBOAT': ([(-2.5, 0.3, 0.25, 0.12, 3.0), (-1.8, 0.38, 0.7, 0.2, 3.0), (-0.8, 0.5, 0.8, 0.32, 3.0), (0.0, 0.6, 0.7, 0.42, 3.0),
                 (1.2, 0.6, 0.62, 0.4, 3.0), (2.0, 0.45, 0.7, 0.28, 3.0), (2.5, 0.4, 0.7, 0.2, 3.0)],
                [('PROPELLER', 0.0, 2.75, 0.95, 0.7)]),
    'TRACKED': ([(-2.6, 0.8, 0.9, 0.28, 4.0), (-2.0, 0.9, 1.2, 0.4, 5.0), (2.0, 0.9, 1.2, 0.4, 5.0), (2.6, 0.85, 1.0, 0.35, 4.0)],
                [('TRACK', 1.75, 0.0, 0.5, 0.5, {'gla_length': 5.4}), ('LIGHT', 0.6, -2.55, 0.85, 0.1)]),
    'SNOW': ([(-1.2, 0.55, 0.3, 0.18, 3.0), (-0.6, 0.65, 0.38, 0.28, 3.0), (0.4, 0.7, 0.4, 0.3, 3.0), (1.2, 0.6, 0.35, 0.22, 3.0)],
             [('SKI', 0.65, -0.7, 0.0, 0.8), ('TRACK', 0.0, 0.7, 0.3, 0.3, {'gla_length': 1.5}), ('LIGHT', 0.25, -1.15, 0.6, 0.08)]),
    'RAILCAR': ([(-7.0, 2.3, 1.1, 1.1, 5.0), (-6.4, 2.4, 1.35, 1.25, 5.0), (0.0, 2.4, 1.4, 1.3, 6.0), (6.4, 2.4, 1.35, 1.25, 5.0),
                 (7.0, 2.3, 1.1, 1.1, 5.0)],
                [('BOGIE', 0.0, -4.8, 0.45, 0.45), ('BOGIE', 0.0, 4.8, 0.45, 0.45), ('COUPLING', 0.0, -7.3, 1.0, 0.2),
                 ('COUPLING', 0.0, 7.3, 1.0, 0.2), ('DOOR', 1.4, -5.0, 1.9, 1.1), ('LIGHT', 0.6, -6.95, 1.4, 0.15)]),
    'WALKER': ([(-1.6, 2.3, 0.6, 0.4, 2.5), (-0.8, 2.3, 1.0, 0.6, 3.0), (0.8, 2.3, 1.0, 0.6, 3.0), (1.6, 2.3, 0.6, 0.4, 2.5)],
               [('LEG', 1.0, -0.8, 2.0, 2.0), ('LEG', 1.0, 0.8, 2.0, 2.0), ('LIGHT', 0.35, -1.55, 2.4, 0.12)]),
}


# ---------------------------------------------------------------------------------------------- reading the skeleton

def find_skeleton(context):
    obj = context.view_layer.objects.active
    while obj is not None and not obj.get("gla_skel"):
        name = obj.get("gla_design_model")
        if name and bpy.data.objects.get(name) is not None:
            return bpy.data.objects[name]
        obj = obj.parent
    return obj


def read_skeleton(root):
    """-> (stations, sockets) as plain data, in the skeleton's own coordinates."""
    stations, sockets = [], []
    for obj in root.children:
        if obj.get("gla_station") is not None:
            stations.append({'y': obj.location.y, 'x': obj.location.x, 'zc': obj.location.z, 'hw': abs(obj.scale.x), 'hh': abs(obj.scale.z),
                             'n': float(obj.get("gla_round", 3.0))})
        elif obj.get("gla_socket"):
            sockets.append({'kind': obj["gla_socket"], 'pos': Vector(obj.location), 'size': obj.empty_display_size,
                            'mirror': bool(obj.get("gla_mirror", True)), 'blades': int(obj.get("gla_blades", 3)),
                            'length': float(obj.get("gla_length", 0.0)), 'gauge': float(obj.get("gla_gauge", 1.435))})
    return stations, sockets


def _prepare(stations):
    st = sorted((dict(s) for s in stations), key=lambda s: s['y'])
    for i in range(1, len(st)):
        if st[i]['y'] <= st[i - 1]['y']:
            st[i]['y'] = st[i - 1]['y'] + 1e-4
    return st


def _hermite(ys, vals, y):
    n = len(ys)
    if y <= ys[0]:
        return vals[0]
    if y >= ys[-1]:
        return vals[-1]
    i = max(k for k in range(n - 1) if ys[k] <= y)
    h = ys[i + 1] - ys[i]
    t = (y - ys[i]) / h

    def slope(k):
        a, b = max(0, k - 1), min(n - 1, k + 1)
        return (vals[b] - vals[a]) / (ys[b] - ys[a]) if ys[b] > ys[a] else 0.0

    m0, m1 = slope(i) * h, slope(i + 1) * h
    t2, t3 = t * t, t * t * t
    return (2 * t3 - 3 * t2 + 1) * vals[i] + (t3 - 2 * t2 + t) * m0 + (-2 * t3 + 3 * t2) * vals[i + 1] + (t3 - t2) * m1


def section(st, y):
    ys = [s['y'] for s in st]
    sec = {k: _hermite(ys, [s[k] for s in st], y) for k in ('x', 'zc', 'hw', 'hh', 'n')}
    sec['y'] = y
    sec['hw'] = max(0.01, sec['hw'])
    sec['hh'] = max(0.01, sec['hh'])
    sec['n'] = min(8.0, max(2.0, sec['n']))
    return sec


def _ring_point(sec, k, m=RING):
    t = 2 * math.pi * k / m
    c, s = math.cos(t), math.sin(t)
    p = 2.0 / sec['n']
    return Vector((sec['x'] + sec['hw'] * math.copysign(abs(c) ** p, c), sec['y'], sec['zc'] + sec['hh'] * math.copysign(abs(s) ** p, s)))


def surface_x(st, y, z, side):
    """Where the shell's side is at height z, at y (side = +1 or -1)."""
    sec = section(st, y)
    u = min(0.98, abs((z - sec['zc']) / sec['hh']))
    return sec['x'] + side * sec['hw'] * (1.0 - u ** sec['n']) ** (1.0 / sec['n'])


# ------------------------------------------------------------------------------------------------ small mesh helpers

def _orient(verts, faces):
    volume = 0.0
    for f in faces:
        for i in range(1, len(f) - 1):
            volume += verts[f[0]].dot(verts[f[i]].cross(verts[f[i + 1]]))
    return [tuple(reversed(f)) for f in faces] if volume < 0 else list(faces)


def _box(x0, x1, y0, y1, z0, z1):
    verts = [Vector((x, y, z)) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return verts, _orient(verts, faces)


def _ellipsoid(rx, ry, rz, seg=10, rings=6):
    verts = [Vector((0, 0, rz)), Vector((0, 0, -rz))]
    for r in range(1, rings):
        a = math.pi * r / rings
        for k in range(seg):
            b = 2 * math.pi * k / seg
            verts.append(Vector((rx * math.sin(a) * math.cos(b), ry * math.sin(a) * math.sin(b), rz * math.cos(a))))
    faces = [(0, 2 + (k + 1) % seg, 2 + k) for k in range(seg)]
    for r in range(rings - 2):
        for k in range(seg):
            a, b = 2 + r * seg + k, 2 + r * seg + (k + 1) % seg
            faces.append((a, b, b + seg, a + seg))
    last = 2 + (rings - 2) * seg
    faces += [(1, last + k, last + (k + 1) % seg) for k in range(seg)]
    return verts, _orient(verts, faces)


def _limb(p0, p1, w0, w1):
    """A square-section post from p0 to p1, w0 wide at p0 and w1 at p1."""
    d = Vector(p1) - Vector(p0)
    d = d.normalized() if d.length > 1e-9 else Vector((0, 0, 1))
    a = d.cross(Vector((1, 0, 0)) if abs(d.x) < 0.9 else Vector((0, 1, 0))).normalized()
    b = d.cross(a)
    verts = [Vector(p) + (a * sx + b * sy) * (w / 2) for p, w in ((p0, w0), (p1, w1)) for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
    faces = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    return verts, _orient(verts, faces)


def _merge(*meshes):
    verts, faces = [], []
    for v, f in meshes:
        faces += [tuple(i + len(verts) for i in face) for face in f]
        verts += v
    return verts, faces


def _band(radius, span, width):
    """The run of a track around two sprockets (open at the sides), seen from +X: (y, z) around the centre."""
    arc = [math.pi / 2 + math.pi * k / 8 for k in range(9)]
    outer = [(-span / 2 + radius * math.cos(a), radius * math.sin(a)) for a in arc] + [(span / 2 - radius * math.cos(a), -radius * math.sin(a)) for a in arc]
    n = len(outer)
    verts = [Vector((x, y, z)) for x in (-width / 2, width / 2) for y, z in outer]
    faces = [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
    return verts, _orient_open(verts, faces)


def _orient_open(verts, faces):
    """Faces of an open band point away from its axis."""
    out = []
    for f in faces:
        c = sum((verts[i] for i in f), Vector()) / len(f)
        n = (verts[f[1]] - verts[f[0]]).cross(verts[f[2]] - verts[f[1]])
        out.append(f if n.dot(Vector((0, c.y, c.z))) >= 0 else tuple(reversed(f)))
    return out


def _door_patch(st, y, z, width, sd, n=6):
    """A door that follows the shell: a thin curved patch around (y, z), hinged on its front edge. -> (pivot, verts, faces)"""
    secs = [section(st, y - width / 2 + width * i / n) for i in range(n + 1)]
    z0 = max([z - width * 0.7] + [c['zc'] - c['hh'] * 0.55 for c in secs])
    z1 = max(z0 + 0.1, min([z + width * 0.7] + [c['zc'] + c['hh'] * 0.6 for c in secs]))
    zm = (z0 + z1) / 2
    hinge = Vector((surface_x(st, y - width / 2, zm, sd), y - width / 2, zm))
    outer = [[None] * (n + 1) for _ in range(n + 1)]
    inner = [[None] * (n + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        for j in range(n + 1):
            yy, zz = y - width / 2 + width * i / n, z0 + (z1 - z0) * j / n
            x = surface_x(st, yy, zz, sd)
            outer[i][j] = Vector((x + sd * 0.03, yy, zz)) - hinge
            inner[i][j] = Vector((x - sd * 0.05, yy, zz)) - hinge
    verts = [outer[i][j] for i in range(n + 1) for j in range(n + 1)] + [inner[i][j] for i in range(n + 1) for j in range(n + 1)]
    o = lambda i, j: i * (n + 1) + j
    q = lambda i, j: (n + 1) ** 2 + i * (n + 1) + j
    faces = []
    for i in range(n):
        for j in range(n):
            faces.append((o(i, j), o(i + 1, j), o(i + 1, j + 1), o(i, j + 1)))
            faces.append((q(i, j), q(i, j + 1), q(i + 1, j + 1), q(i + 1, j)))
    for k in range(n):
        faces += [(o(k, 0), q(k, 0), q(k + 1, 0), o(k + 1, 0)), (o(k, n), o(k + 1, n), q(k + 1, n), q(k, n)),
                  (o(0, k), o(0, k + 1), q(0, k + 1), q(0, k)), (o(n, k), q(n, k), q(n, k + 1), o(n, k + 1))]
    return hinge, verts, _orient(verts, faces), [(z0 + (z1 - z0) * j / n) for j in range(n + 1)], z0, z1


def _propeller(radius, blades):
    verts, faces = [], []
    hub_v, hub_f = _ellipsoid(radius * 0.13, radius * 0.2, radius * 0.13, 8, 4)
    verts += hub_v
    faces += hub_f
    for b in range(blades):
        a = 2 * math.pi * b / blades
        ca, sa = math.cos(a), math.sin(a)
        outline = [(0.1 * radius, -0.07 * radius), (radius, -0.03 * radius), (radius, 0.03 * radius), (0.1 * radius, 0.07 * radius)]
        base = len(verts)
        pts = [Vector((u * ca - w * sa, y, u * sa + w * ca)) for y in (-0.018 * radius, 0.018 * radius) for u, w in outline]
        quads = [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
        verts += pts
        faces += [tuple(base + i for i in q) for q in _orient(pts, quads)]
    return verts, faces


# ----------------------------------------------------------------------------------------------------- the parts

def _expand(sockets):
    """Mirrored sockets as separate (socket, position, side) entries; side is 1, -1 or 0 (on the centre line)."""
    out = []
    for s in sockets:
        x = s['pos'].x
        if abs(x) < 0.02:
            out.append((s, Vector((0, s['pos'].y, s['pos'].z)), 0))
            continue
        out.append((s, Vector(s['pos']), 1 if x > 0 else -1))
        if s['mirror']:
            out.append((s, Vector((-x, s['pos'].y, s['pos'].z)), -1 if x > 0 else 1))
    return out


def design_parts(stations, sockets, colour=(0.55, 0.05, 0.04)):
    """{name: (parent name or None, pivot, verts about the pivot, faces, face colours, smooth)} in the skeleton's frame."""
    st = _prepare(stations)
    colour = tuple(colour)
    entries = _expand(sockets)
    y0, y1 = st[0]['y'], st[-1]['y']
    length = y1 - y0
    count = max(16, min(100, int(round(length / 0.12)) + 1))
    secs = [section(st, y0 + length * i / (count - 1)) for i in range(count)]
    roof = max(s['zc'] + s['hh'] for s in st)
    verts = [_ring_point(sec, k) for sec in secs for k in range(RING)]
    for _s, pos, side in entries:                               # a wheel arch: lift the shell where a wheel is inside it
        if _s['kind'] != 'WHEEL' or side == 0:
            continue
        r, half = _s['size'], _s['size'] * 0.4
        for i, v in enumerate(verts):
            sec = secs[i // RING]
            if v.x * side > abs(pos.x) - half - 0.02 and abs(v.y - pos.y) < r * 1.18:
                top = pos.z + math.sqrt((r * 1.18) ** 2 - (v.y - pos.y) ** 2)
                if v.z < top:
                    v.z = min(top, sec['zc'] + sec['hh'] * 0.35)
    faces, colours = [], []
    for i in range(count - 1):
        f = (i + 0.5) / (count - 1)
        for k in range(RING):
            k1 = (k + 1) % RING
            face = (i * RING + k, i * RING + k1, (i + 1) * RING + k1, (i + 1) * RING + k)
            faces.append(face)
            sec = secs[i]
            mid = sum((verts[j] for j in face), Vector()) / 4
            u, side_ness = (mid.z - sec['zc']) / sec['hh'], abs(mid.x - sec['x']) / sec['hw']
            glass = 0.2 <= u <= 0.65 and side_ness > 0.6 and 0.1 < f < 0.9 and sec['zc'] + sec['hh'] >= 0.8 * roof
            colours.append(_GLASS if glass else colour)
    for end, ring in ((0, 0), (1, count - 1)):
        centre = len(verts)
        sec = secs[ring]
        verts.append(Vector((sec['x'], sec['y'], sec['zc'])))
        for k in range(RING):
            a, b = ring * RING + k, ring * RING + (k + 1) % RING
            faces.append((centre, b, a) if end == 0 else (centre, a, b))
            colours.append(colour)
    faces = _orient(verts, faces)
    parts = {"Body": (None, Vector(), verts, faces, colours, True)}

    def add(name, pivot, mesh, tint, smooth=False):
        parts[name] = ("Body", Vector(pivot), mesh[0], mesh[1], [tint] * len(mesh[1]), smooth)

    def add_child(name, parent, pivot, mesh, tint):
        parts[name] = (parent, Vector(pivot), mesh[0], mesh[1], [tint] * len(mesh[1]), False)

    taken = {}
    for s, pos, side in entries:
        kind = s['kind']
        tag = {1: 'L', -1: 'R', 0: 'C'}[side]
        key = (kind, tag)
        taken[key] = taken.get(key, 0) + 1
        name = "%s_%s%d" % (kind.title(), tag, taken[key])
        size = s['size']
        if kind == 'WHEEL':
            add(name, pos, _wheel(size, size * 0.8, 16), _TYRE)
        elif kind == 'DOOR':
            sd = side or 1
            pivot, dv, df, _rows, z0, z1 = _door_patch(st, pos.y, pos.z, size, sd)
            n = len(_rows) - 1
            tints = [colour] * len(df)
            for k, f in enumerate(df):                          # the upper part of the outer face is the window
                if len(f) == 4 and max(f) < (n + 1) ** 2 and sum(dv[i].z for i in f) / 4 + pivot.z > z0 + (z1 - z0) * 0.55:
                    tints[k] = _GLASS
            parts[name] = ("Body", Vector(pivot), dv, df, tints, False)
        elif kind == 'LIGHT':
            front = pos.y < (y0 + y1) / 2
            add(name, pos, _ellipsoid(size, size * 0.6, size * 0.8), (0.95, 0.9, 0.6) if front else (0.7, 0.03, 0.02))
        elif kind == 'PROPELLER':
            add(name, pos, _propeller(size, s['blades']), _STEEL)
        elif kind == 'TRACK':
            length = s['length'] or size * 5
            span = max(0.2, length - 2 * size)
            w = size * 0.9
            add(name, pos, _band(size, span, w), (0.05, 0.05, 0.05))
            for k, sy in enumerate((-span / 2, span / 2), 1):
                add_child("%s_Wheel%d" % (name, k), name, pos + Vector((0, sy, 0)), _wheel(size * 0.85, w * 0.8, 14), _STEEL)
        elif kind == 'SKI':
            half = size
            w = max(0.1, half * 0.2)
            profile = [(-half, 0.15), (-half * 0.8, 0.0), (half, 0.0), (half, 0.05), (-half * 0.8, 0.06), (-half + 0.02, 0.17)]
            ski = _prism(profile, -w / 2, w / 2)
            sec = section(st, pos.y)
            dx = math.copysign(min(abs(pos.x), sec['hw'] * 0.5), pos.x) - pos.x if side else 0.0
            strut = _limb((0, 0, 0.04), (dx, 0, sec['zc'] - sec['hh'] + 0.1 - pos.z), 0.07, 0.07)
            add(name, pos, _merge((ski[0], _orient(ski[0], ski[1])), strut), _STEEL)
        elif kind == 'BOGIE':
            gauge, axle = s['gauge'], size * 1.6
            frame = _merge(_box(-gauge / 2 - 0.12, gauge / 2 + 0.12, -axle - 0.2, axle + 0.2, size * 0.9, size * 1.25),
                           *[_box(sx * gauge / 2 - 0.04, sx * gauge / 2 + 0.04, -axle, axle, size * 0.75, size * 0.95) for sx in (-1, 1)])
            add(name, pos, frame, _STEEL)
            for k, (sx, sy) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1)), 1):
                add_child("%s_Wheel%d" % (name, k), name, pos + Vector((sx * gauge / 2, sy * axle, 0)), _wheel(size, size * 0.3, 16), _TYRE)
        elif kind == 'LEG':
            a = size * 0.534
            d = a * 0.35
            v = math.sqrt(a * a - d * d)
            w = max(0.1, size * 0.11)
            add(name, pos, _limb((0, 0, 0), (0, -d, -v), w * 1.2, w), _STEEL)
            shin = _merge(_limb((0, 0, 0), (0, d, -v + 0.15 * w), w, w * 0.8), _box(-w * 0.9, w * 0.9, d - 1.6 * w, d + 0.9 * w, -v, -v + 0.3 * w))
            add_child(name + "_Shin", name, pos + Vector((0, -d, -v)), shin, _STEEL)
        elif kind == 'COUPLING':
            add(name, pos, _box(-size * 0.3, size * 0.3, -size, size, -size * 0.3, size * 0.3), _STEEL)
    return parts


def build_design(context, skel, colour=None):
    """Generates (or regenerates) the model of a skeleton -> its root empty."""
    stations, sockets = read_skeleton(skel)
    if len(stations) < 2:
        return None
    colour = tuple(colour if colour is not None else skel.get("gla_colour", (0.55, 0.05, 0.04)))
    old = bpy.data.objects.get(skel.get("gla_model", ""))
    if old is not None:
        for obj in [old] + list(old.children_recursive):
            mesh = obj.data if obj.type == 'MESH' else None
            bpy.data.objects.remove(obj)
            if mesh is not None and mesh.users == 0:
                bpy.data.meshes.remove(mesh)
    parts = design_parts(stations, sockets, colour)
    root = bpy.data.objects.new(skel.name + " Model", None)
    root["gla_design_model"] = skel.name
    context.scene.collection.objects.link(root)
    made, pivots = {None: root}, {None: Vector()}
    material = _vertex_colour_material("GLA_Design")
    for name, (parent, pivot, verts, faces, colours, smooth) in parts.items():
        bm = bmesh.new()
        bverts = [bm.verts.new(v) for v in verts]
        layer = bm.loops.layers.color.new("Col")
        for face, tint in zip(faces, colours):
            f = bm.faces.new([bverts[i] for i in face])
            f.smooth = smooth
            for loop in f.loops:
                loop[layer] = (*tint, 1.0)
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        _set_active_colour(mesh)
        mesh.materials.append(material)
        obj = bpy.data.objects.new(name, mesh)
        obj["gla_part"] = name
        context.scene.collection.objects.link(obj)
        made[name] = obj
        pivots[name] = pivot
    for name, (parent, pivot, *_rest) in parts.items():
        made[name].parent = made[parent]
        made[name].location = pivot - pivots[parent]
    root.location = skel.matrix_world.translation
    skel["gla_model"] = root.name
    context.view_layer.update()
    return root


# ------------------------------------------------------------------------------------------------- the skeleton

def _add_station(context, root, y, x, zc, hw, hh, n):
    obj = bpy.data.objects.new("Station", None)
    obj.empty_display_type = 'CUBE'
    obj.empty_display_size = 1.0
    obj["gla_station"] = 1
    obj["gla_round"] = n
    context.scene.collection.objects.link(obj)
    obj.parent = root
    obj.location = (x, y, zc)
    obj.scale = (hw, 0.03, hh)
    return obj


def _add_socket(context, root, kind, pos, size, mirror=True, extra=None):
    obj = bpy.data.objects.new(kind.title(), None)
    obj.empty_display_type = {'WHEEL': 'CIRCLE', 'DOOR': 'ARROWS', 'LIGHT': 'SPHERE', 'PROPELLER': 'CIRCLE', 'COUPLING': 'PLAIN_AXES',
                                'TRACK': 'CUBE', 'SKI': 'SINGLE_ARROW', 'BOGIE': 'CUBE', 'LEG': 'CONE'}[kind]
    obj.empty_display_size = size
    if kind == 'WHEEL':
        obj.rotation_euler = (0, math.pi / 2, 0)
    elif kind == 'PROPELLER':
        obj.rotation_euler = (math.pi / 2, 0, 0)
        obj["gla_blades"] = 3
    obj["gla_socket"] = kind
    obj["gla_mirror"] = mirror
    if kind == 'TRACK':
        obj["gla_length"] = size * 5
    elif kind == 'BOGIE':
        obj["gla_gauge"] = 1.435
    for key, value in (extra or {}).items():
        obj[key] = value
    context.scene.collection.objects.link(obj)
    obj.parent = root
    obj.location = pos
    return obj


def new_skeleton(context, preset='SPORTS', location=(0, 0, 0), colour=(0.55, 0.05, 0.04)):
    stations, sockets = _PRESETS[preset]
    root = bpy.data.objects.new("Skeleton", None)
    root.empty_display_type = 'PLAIN_AXES'
    root.empty_display_size = 0.5
    root["gla_skel"] = preset
    root["gla_colour"] = list(colour)
    context.scene.collection.objects.link(root)
    root.location = location
    for y, zc, hw, hh, n in stations:
        _add_station(context, root, y, 0.0, zc, hw, hh, n)
    for kind, x, y, z, size, *extra in sockets:
        _add_socket(context, root, kind, (x, y, z), size, extra=extra[0] if extra else None)
    context.view_layer.update()
    return root


class OBJECT_OT_GLASkeletonNew(bpy.types.Operator):
    """Create a skeleton to start from: stretch its boxes and move its points"""
    bl_idname = "object.gla_skel_new"
    bl_label = "New Skeleton"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = context.scene
        _select(context, new_skeleton(context, s.gla_skel_preset, s.cursor.location.copy(), tuple(s.gla_skel_colour)))
        return {'FINISHED'}


class OBJECT_OT_GLASkeletonStation(bpy.types.Operator):
    """Add a station (a cross-section) at the 3D cursor, shaped like the shell is there now"""
    bl_idname = "object.gla_skel_station"
    bl_label = "Add Station"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        root = find_skeleton(context)
        if root is None:
            self.report({'ERROR'}, "Select a skeleton first")
            return {'CANCELLED'}
        stations, _sockets = read_skeleton(root)
        if len(stations) < 2:
            self.report({'ERROR'}, "The skeleton needs at least two stations")
            return {'CANCELLED'}
        local = root.matrix_world.inverted() @ context.scene.cursor.location
        sec = section(_prepare(stations), local.y)
        _select(context, _add_station(context, root, local.y, sec['x'], sec['zc'], sec['hw'], sec['hh'], sec['n']))
        return {'FINISHED'}


class OBJECT_OT_GLASkeletonSocket(bpy.types.Operator):
    """Add a socket (wheel, door, light, propeller, coupling) at the 3D cursor"""
    bl_idname = "object.gla_skel_socket"
    bl_label = "Add Socket"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        root = find_skeleton(context)
        if root is None:
            self.report({'ERROR'}, "Select a skeleton first")
            return {'CANCELLED'}
        kind = context.scene.gla_skel_socket
        local = root.matrix_world.inverted() @ context.scene.cursor.location
        _select(context, _add_socket(context, root, kind, local, _SIZES[kind]))
        return {'FINISHED'}


class OBJECT_OT_GLASkeletonGenerate(bpy.types.Operator):
    """Build the shell and the parts from the skeleton (again, to follow your changes)"""
    bl_idname = "object.gla_skel_generate"
    bl_label = "Generate"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        root = find_skeleton(context)
        if root is None:
            self.report({'ERROR'}, "Select a skeleton first (or one of its boxes and points)")
            return {'CANCELLED'}
        model = build_design(context, root, tuple(context.scene.gla_skel_colour))
        if model is None:
            self.report({'ERROR'}, "The skeleton needs at least two stations")
            return {'CANCELLED'}
        _select(context, model)
        return {'FINISHED'}


def _draw_designer(layout, scene):
    col = layout.column(align=True)
    col.label(text="1. A skeleton to start from")
    col.prop(scene, "gla_skel_preset", text="")
    col.operator("object.gla_skel_new", icon='EMPTY_AXIS')
    col = layout.column(align=True)
    col.label(text="2. Shape it: scale and move the boxes")
    col.operator("object.gla_skel_station", icon='MESH_PLANE')
    row = col.row(align=True)
    row.prop(scene, "gla_skel_socket", text="")
    row.operator("object.gla_skel_socket", icon='EMPTY_ARROWS')
    col = layout.column(align=True)
    col.label(text="3. Generate")
    col.prop(scene, "gla_skel_colour", text="Paint")
    big = layout.row()
    big.scale_y = 1.4
    big.operator("object.gla_skel_generate", icon='AUTO')


DESIGNER_CLASSES = (OBJECT_OT_GLASkeletonNew, OBJECT_OT_GLASkeletonStation, OBJECT_OT_GLASkeletonSocket, OBJECT_OT_GLASkeletonGenerate)
DESIGNER_PROPS = {
    "gla_skel_preset": lambda: EnumProperty(name="Start from", items=PRESET_ITEMS, default='SPORTS'),
    "gla_skel_socket": lambda: EnumProperty(name="Socket", items=SOCKET_ITEMS, default='WHEEL'),
    "gla_skel_colour": lambda: FloatVectorProperty(name="Paint", subtype='COLOR', size=3, min=0, max=1, default=(0.55, 0.05, 0.04)),
}
