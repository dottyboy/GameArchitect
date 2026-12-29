"""Railway track: straight, curved or an oval loop, with sleepers, at the standard gauge so the rail bogies of Draw a Vehicle fit.

The top of the rails is at z = 0 (where the wheels touch). The track runs along Y from the 3D cursor.
"""

import math

import bmesh
import bpy
from bpy.props import EnumProperty, FloatProperty
from mathutils import Vector

from .nature import _select, _set_active_colour, _vertex_colour_material

RAIL_ITEMS = (('STRAIGHT', "Straight", "A straight track along Y"), ('CURVE', "Curve", "A bend to the left"),
              ('OVAL', "Oval loop", "Two straights joined by two half circles"))
GAUGE = 1.435
_STEEL = (0.32, 0.32, 0.35)
_WOOD = (0.2, 0.12, 0.07)
_BALLAST = (0.28, 0.27, 0.25)


def centre_line(kind, length, radius, angle, step=0.5):
    """-> ([(point, heading)], closed): points on the centre line, heading as the unit vector along the track."""
    pts = []
    if kind == 'STRAIGHT':
        n = max(1, int(length / step))
        pts = [(Vector((0, length * i / n, 0)), Vector((0, 1, 0))) for i in range(n + 1)]
        return pts, False
    if kind == 'CURVE':
        n = max(2, int(radius * math.radians(angle) / step))
        for i in range(n + 1):
            a = math.radians(angle) * i / n
            pts.append((Vector((radius * (math.cos(a) - 1), radius * math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))))
        return pts, False
    arc = max(8, int(math.pi * radius / step))
    straight = max(1, int(length / step))
    for i in range(straight):                                       # up the right side
        pts.append((Vector((0, length * i / straight, 0)), Vector((0, 1, 0))))
    for i in range(arc):                                            # around the far end
        a = math.pi * i / arc
        pts.append((Vector((-radius + radius * math.cos(a), length + radius * math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))))
    for i in range(straight):                                       # back down the left side
        pts.append((Vector((-2 * radius, length - length * i / straight, 0)), Vector((0, -1, 0))))
    for i in range(arc):
        a = math.pi + math.pi * i / arc
        pts.append((Vector((-radius + radius * math.cos(a), -radius * 0 + radius * math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))))
    return pts, True


def _sweep(bm, layer, pts, closed, lateral, z0, z1, half_width, colour):
    """A box section swept along the centre line, shifted sideways by `lateral`."""
    rings = []
    for p, t in pts:
        side = Vector((t.y, -t.x, 0))
        c = p + side * lateral
        rings.append([bm.verts.new(c + side * sx * half_width + Vector((0, 0, z))) for sx, z in ((-1, z0), (1, z0), (1, z1), (-1, z1))])
    count = len(rings)
    for i in range(count if closed else count - 1):
        a, b = rings[i], rings[(i + 1) % count]
        for k in range(4):
            _face(bm, layer, (a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k]), colour)
    if not closed:
        _face(bm, layer, rings[0][::-1], colour)
        _face(bm, layer, rings[-1], colour)


def _face(bm, layer, verts, colour):
    f = bm.faces.new(verts)
    for loop in f.loops:
        loop[layer] = (*colour, 1.0)
    return f


def build_track(context, kind='STRAIGHT', length=30.0, radius=25.0, angle=90.0, location=(0, 0, 0)):
    pts, closed = centre_line(kind, length, radius, angle)
    bm = bmesh.new()
    layer = bm.loops.layers.color.new("Col")
    _sweep(bm, layer, pts, closed, -GAUGE / 2, -0.17, 0.0, 0.035, _STEEL)
    _sweep(bm, layer, pts, closed, GAUGE / 2, -0.17, 0.0, 0.035, _STEEL)
    every = max(1, int(round(0.65 / 0.5)))
    for i in range(0, len(pts) - (0 if closed else 1), every):
        p, t = pts[i]
        side = Vector((t.y, -t.x, 0))
        verts = [bm.verts.new(p + side * sx * 1.3 + t * sy * 0.13 + Vector((0, 0, z))) for sx, sy, z in
                 ((-1, -1, -0.3), (1, -1, -0.3), (1, 1, -0.3), (-1, 1, -0.3), (-1, -1, -0.17), (1, -1, -0.17), (1, 1, -0.17), (-1, 1, -0.17))]
        for q in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            _face(bm, layer, [verts[k] for k in q], _WOOD)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("Track_" + kind.title())
    bm.to_mesh(mesh)
    bm.free()
    _set_active_colour(mesh)
    mesh.materials.append(_vertex_colour_material("GLA_Design"))
    obj = bpy.data.objects.new(mesh.name, mesh)
    obj.location = location
    obj["gla_rail"] = kind
    context.scene.collection.objects.link(obj)
    return obj


class OBJECT_OT_GLARail(bpy.types.Operator):
    """Lay a railway track at the 3D cursor, at the standard gauge (1.435 m), the rails' top at z = 0"""
    bl_idname = "object.gla_rail"
    bl_label = "Lay Track"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = context.scene
        _select(context, build_track(context, s.gla_rail_kind, s.gla_rail_length, s.gla_rail_radius, s.gla_rail_angle, s.cursor.location.copy()))
        return {'FINISHED'}


def _draw_rails(layout, scene):
    col = layout.column(align=True)
    col.label(text="Railway track")
    col.prop(scene, "gla_rail_kind", text="")
    col.prop(scene, "gla_rail_length")
    col.prop(scene, "gla_rail_radius")
    col.prop(scene, "gla_rail_angle")
    col.operator("object.gla_rail", icon='CURVE_PATH')


RAIL_CLASSES = (OBJECT_OT_GLARail,)
RAIL_PROPS = {
    "gla_rail_kind": lambda: EnumProperty(name="Track", items=RAIL_ITEMS, default='STRAIGHT'),
    "gla_rail_length": lambda: FloatProperty(name="Length (m)", default=40.0, min=1.0, max=500.0),
    "gla_rail_radius": lambda: FloatProperty(name="Radius (m)", default=30.0, min=5.0, max=500.0),
    "gla_rail_angle": lambda: FloatProperty(name="Angle", default=90.0, min=5.0, max=180.0),
}
