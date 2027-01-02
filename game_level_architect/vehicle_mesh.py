"""Draw a Vehicle: the meshes -- the shell lofted through the cross-sections and every kind of part (wheels, tracks, wings,
rotors, drills, turrets...), as {name: (parent, pivot, verts, faces, face colours, smooth)}."""

import math

from mathutils import Matrix, Vector

from .vehicles import _prism, _slab, _wheel
from .vehicle_skeleton import RING, _prepare, _ring_point, section, surface_x


_GLASS = (0.04, 0.08, 0.12)


_TYRE = (0.03, 0.03, 0.035)


_STEEL = (0.18, 0.18, 0.2)


_GLOW = (0.2, 0.9, 1.0)


_BRASS = (0.45, 0.28, 0.09)


_FIRE = (1.0, 0.45, 0.1)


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


def _cyl_z(r0, r1, z0, z1, sides=16):
    """A frustum standing on z0 (radius r0) up to z1 (radius r1), closed."""
    verts = [Vector((r * math.cos(2 * math.pi * k / sides), r * math.sin(2 * math.pi * k / sides), z)) for r, z in ((r0, z0), (r1, z1)) for k in range(sides)]
    verts += [Vector((0, 0, z0)), Vector((0, 0, z1))]
    faces = [(k, (k + 1) % sides, sides + (k + 1) % sides, sides + k) for k in range(sides)]
    faces += [(2 * sides, (k + 1) % sides, k) for k in range(sides)] + [(2 * sides + 1, sides + k, sides + (k + 1) % sides) for k in range(sides)]
    return verts, _orient(verts, faces)


def _coloured(*pairs):
    """Merge ((verts, faces), colour) pairs into verts, faces, face colours."""
    verts, faces, colours = [], [], []
    for (v, f), colour in pairs:
        faces += [tuple(i + len(verts) for i in face) for face in f]
        colours += [colour] * len(f)
        verts += v
    return verts, faces, colours


def _loft(sections, close_ends=True):
    """Sections (lists of equally many points) joined into a closed solid."""
    n = len(sections[0])
    verts = [p for sec in sections for p in sec]
    faces = []
    for i in range(len(sections) - 1):
        for k in range(n):
            faces.append((i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k))
    if close_ends:
        faces.append(tuple(range(n)))
        faces.append(tuple(range((len(sections) - 1) * n + n - 1, (len(sections) - 1) * n - 1, -1)))
    return verts, _orient(verts, faces)


def _drill(radius, length, flutes):
    """A cone with helical flutes, tip towards -Y."""
    rings, steps = 26, max(24, flutes * 12)
    sections = []
    for i in range(rings + 1):
        t = i / rings
        r = radius * (1.0 - t * 0.97)
        sections.append([Vector((r * (1 + 0.16 * math.cos(flutes * (2 * math.pi * k / steps) - 6.0 * t)) * math.cos(2 * math.pi * k / steps),
                                 -t * length,
                                 r * (1 + 0.16 * math.cos(flutes * (2 * math.pi * k / steps) - 6.0 * t)) * math.sin(2 * math.pi * k / steps)))
                         for k in range(steps)])
    return _loft(sections)


def _wing(span, chord, sweep, dihedral, sd, thick=None):
    """-> (wing mesh, aileron (pivot, mesh)); the root is at x = 0, the leading edge ahead (-Y)."""
    thick = thick or 0.12 * chord
    sections, count = [], 7

    def at(u):
        c = chord * (1.0 - 0.5 * u)
        le = -0.35 * chord + sweep * u
        return c, le, dihedral * u, thick * (1.0 - 0.55 * u)

    for i in range(count):
        u = i / (count - 1)
        c, le, zc, t = at(u)
        x = sd * span * u
        sections.append([Vector((x, le, zc)), Vector((x, le + 0.3 * c, zc + t / 2)), Vector((x, le + c, zc)), Vector((x, le + 0.3 * c, zc - t / 2))])
    wing = _loft(sections)
    u = 0.735
    c, le, zc, t = at(u)
    depth = 0.22 * c
    hinge = Vector((sd * span * u, le + c - depth, zc))
    x0, x1 = sorted((sd * span * 0.55 - hinge.x, sd * span * 0.92 - hinge.x))
    return wing, (hinge, _box(x0, x1, 0.0, depth, -t * 0.2, t * 0.2))


def _fin(height, chord, sweep):
    sections = []
    for i in range(5):
        u = i / 4
        c = chord * (1.0 - 0.4 * u)
        le = -0.4 * chord + sweep * u
        w = 0.07 * chord * (1.0 - 0.4 * u)
        z = height * u
        sections.append([Vector((0, le, z)), Vector((w / 2, le + 0.3 * c, z)), Vector((0, le + c, z)), Vector((-w / 2, le + 0.3 * c, z))])
    mid = 0.5
    c = chord * (1.0 - 0.4 * mid)
    hinge = Vector((0, -0.4 * chord + sweep * mid + c - 0.25 * c, height * 0.1))
    return _loft(sections), (hinge, _box(-0.03 * chord, 0.03 * chord, 0.0, 0.25 * c, 0.0, height * 0.85))


def _tube_y(r_out, r_in, y0, y1, sides=18):
    ring = lambda r, y: [Vector((r * math.cos(2 * math.pi * k / sides), y, r * math.sin(2 * math.pi * k / sides))) for k in range(sides)]
    verts = ring(r_out, y0) + ring(r_out, y1) + ring(r_in, y1) + ring(r_in, y0)
    faces = []
    for a, b in ((0, 1), (1, 2), (2, 3), (3, 0)):
        for k in range(sides):
            faces.append((a * sides + k, a * sides + (k + 1) % sides, b * sides + (k + 1) % sides, b * sides + k))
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


def design_parts(stations, sockets, colour=(0.55, 0.05, 0.04), glass_bands=True):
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
            glass = glass_bands and 0.2 <= u <= 0.65 and side_ness > 0.6 and 0.1 < f < 0.9 and sec['zc'] + sec['hh'] >= 0.8 * roof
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
    turrets = []
    entries = sorted(entries, key=lambda e: e[0]['kind'] == 'GUN')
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
            total = max(2, s['roadwheels'])
            for k in range(total):
                add_child("%s_RoadWheel%d" % (name, k + 1), name, pos + Vector((0, -span / 2 + span * k / (total - 1), 0)), _wheel(size * 0.85, w * 0.8, 14), _STEEL)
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
                add_child("%s_RailWheel%d" % (name, k), name, pos + Vector((sx * gauge / 2, sy * axle, 0)), _wheel(size, size * 0.3, 16), _TYRE)
        elif kind == 'LEG':
            a = size * 0.534
            d = a * 0.35
            v = math.sqrt(a * a - d * d)
            w = max(0.1, size * 0.11)
            add(name, pos, _limb((0, 0, 0), (0, -d, -v), w * 1.2, w), _STEEL)
            shin = _merge(_limb((0, 0, 0), (0, d, -v + 0.15 * w), w, w * 0.8), _box(-w * 0.9, w * 0.9, d - 1.6 * w, d + 0.9 * w, -v, -v + 0.3 * w))
            add_child(name + "_Shin", name, pos + Vector((0, -d, -v)), shin, _STEEL)
        elif kind == 'HOVER':
            sec = section(st, pos.y)
            dx = math.copysign(min(abs(pos.x), sec['hw'] * 0.5), pos.x) - pos.x if side else 0.0
            strut = _limb((0, 0, size * 0.12), (dx, 0, sec['zc'] - sec['hh'] + 0.1 - pos.z), 0.08, 0.08)
            parts[name] = ("Body", Vector(pos), *_coloured((_cyl_z(size, size * 0.9, -size * 0.12, size * 0.12), _STEEL),
                                                           (_cyl_z(size * 0.7, size * 0.7, -size * 0.14, -size * 0.12), _GLOW), (strut, _STEEL)), False)
        elif kind == 'CHIMNEY':
            parts[name] = ("Body", Vector(pos), *_coloured((_cyl_z(size, size * 0.8, 0, size * 5), _BRASS),
                                                           (_cyl_z(size * 1.3, size * 1.3, size * 4.7, size * 5.2), _BRASS)), False)
        elif kind == 'THRUSTER':
            nozzle = _cyl_z(size * 0.55, size, 0, size * 2.2, 14)
            glow = _cyl_z(size * 0.8, size * 0.8, size * 2.2, size * 2.25, 14)
            v, f, c = _coloured((nozzle, _STEEL), (glow, _FIRE))
            parts[name] = ("Body", Vector(pos), [Vector((p.x, p.z, -p.y)) for p in v], f, c, False)
        elif kind == 'DRILL':
            length = s['length'] or size * 2.5
            v, f = _drill(size, length, max(2, s['blades']))
            add(name, pos, (v, f), _STEEL)
        elif kind == 'WING':
            for sd in ((side,) if side else (1, -1)):
                nm = name if side else name + ("L" if sd > 0 else "R")
                chord = s['chord'] or size * 0.4
                (wv, wf), (hinge, (av, af)) = _wing(size, chord, s['sweep'] or size * 0.2, s['dihedral'] or size * 0.05, sd)
                add(nm, pos, (wv, wf), colour)
                parts[nm + "_Aileron"] = (nm, pos + hinge, av, af, [_STEEL] * len(af), False)
        elif kind == 'VFIN':
            (fv, ff), (hinge, (rv, rf)) = _fin(size, size * 0.8, size * 0.5)
            add(name, pos, (fv, ff), colour)
            parts[name + "_Rudder"] = (name, pos + hinge, rv, rf, [_STEEL] * len(rf), False)
        elif kind == 'ROTOR':
            pv, pf = _propeller(size, max(2, s['blades'] if s['blades'] != 3 else 4))
            blades = [Vector((p.x, -p.z, p.y + size * 0.3)) for p in pv]
            mast = _cyl_z(size * 0.04, size * 0.04, 0, size * 0.3, 8)
            v, f, c = _coloured(((blades, pf), _STEEL), (mast, _STEEL))
            parts[name] = ("Body", Vector(pos), v, f, c, False)
        elif kind == 'SCREW':
            pv, pf = _propeller(size, max(3, s['blades'] if s['blades'] != 3 else 4))
            ring = _tube_y(size * 1.12, size * 1.0, -size * 0.18, size * 0.18)
            v, f, c = _coloured(((pv, pf), _BRASS), (ring, _STEEL))
            parts[name] = ("Body", Vector(pos), v, f, c, False)
        elif kind == 'SAIL':
            height = s['height'] or size * 0.8
            tower = _ellipsoid(size * 0.16, size, height * 0.5, 10, 6)
            tower = ([Vector((p.x, p.y, p.z + height * 0.35)) for p in tower[0]], tower[1])
            mast = _cyl_z(0.04, 0.04, height * 0.5, height * 1.3, 8)
            mast = ([Vector((p.x, p.y - size * 0.3, p.z)) for p in mast[0]], mast[1])
            v, f, c = _coloured((tower, colour), (mast, _STEEL))
            parts[name] = ("Body", Vector(pos), v, f, c, False)
        elif kind == 'FLOAT':
            sd = side or 1
            sec = section(st, pos.y)
            zt = sec['zc'] - sec['hh'] * 0.4
            tx = surface_x(st, pos.y, zt, sd) - pos.x
            body = _ellipsoid(size * 0.14, size, size * 0.12, 12, 6)
            strut = _limb((0, -size * 0.3, size * 0.05), (tx, -size * 0.3, zt - pos.z), 0.07, 0.07)
            strut2 = _limb((0, size * 0.3, size * 0.05), (tx, size * 0.3, zt - pos.z), 0.07, 0.07)
            v, f, c = _coloured((body, colour), (strut, _STEEL), (strut2, _STEEL))
            parts[name] = ("Body", Vector(pos), v, f, c, False)
        elif kind == 'TURRET':
            t_w = s['width'] or size * 0.9
            t_h = s['height'] or size * 0.3
            add(name, pos, _slab(size, t_h, t_w, t_h * 0.55, t_h * 0.2, 0.82), colour)
            turrets.append((name, pos, size, t_w))
        elif kind == 'GUN':
            r = size
            g = s['length'] or size * 25
            sides = 8
            tilt = Matrix.Rotation(-math.radians(s['pitch']), 3, 'X')
            turn = Matrix.Rotation(-math.pi / 2, 3, 'Z')
            bv, bf = _prism([(r * math.cos(2 * math.pi * k / sides), r * math.sin(2 * math.pi * k / sides)) for k in range(sides)], 0, g)
            owner = next((t for t in turrets if abs(pos.x - t[1].x) < t[3] / 2 + 0.1 and abs(pos.y - t[1].y) < t[2] / 2 + 0.2), None)
            parts[name] = (owner[0] if owner else "Body", Vector(pos), [tilt @ turn @ v for v in bv], bf, [_STEEL] * len(bf), False)
        elif kind == 'COUPLING':
            add(name, pos, _box(-size * 0.3, size * 0.3, -size, size, -size * 0.3, size * 0.3), _STEEL)
    return parts
