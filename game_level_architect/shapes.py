# Game Architect -- shape modelling: a model is an ordered list of simple shapes that are added, cut out or
# intersected with a soft blend, evaluated as signed distances and meshed (surface nets).
#
# SPDX-License-Identifier: GPL-3.0-or-later
import bmesh
import bpy
import numpy as np
from bpy.app.handlers import persistent
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, StringProperty
from mathutils import Matrix, Vector

SHAPE_ITEMS = (('BOX', "Box", "", 'MESH_CUBE', 0), ('SPHERE', "Sphere", "", 'MESH_UVSPHERE', 1),
               ('CYLINDER', "Cylinder", "", 'MESH_CYLINDER', 2), ('CONE', "Cone", "", 'MESH_CONE', 3),
               ('TORUS', "Torus", "", 'MESH_TORUS', 4))
SHAPE_OPS = (('ADD', "Add", "Join the shape to the model", 'SELECT_EXTEND', 0),
             ('SUBTRACT', "Cut", "Cut the shape out of what is above it in the list", 'SELECT_SUBTRACT', 1),
             ('INTERSECT', "Intersect", "Keep only what is inside both", 'SELECT_INTERSECT', 2))
_FAR = 1.0e6


# ------------------------------------------------------------------------------
# Signed distances. q is (3, ...) in the shape's own axes, s its half sizes.
def _box(q, s):
    d = [np.abs(q[i]) - s[i] for i in range(3)]
    out = np.sqrt(sum(np.maximum(a, 0) ** 2 for a in d))
    return out + np.minimum(np.maximum(d[0], np.maximum(d[1], d[2])), 0)


def _sphere(q, s):
    k0 = np.sqrt(sum((q[i] / s[i]) ** 2 for i in range(3)))
    k1 = np.sqrt(sum((q[i] / s[i] ** 2) ** 2 for i in range(3)))
    return np.where(k1 > 1e-9, k0 * (k0 - 1) / np.maximum(k1, 1e-9), -min(s))


def _cylinder(q, s):
    r = min(s[0], s[1])
    a = (np.sqrt((q[0] / s[0]) ** 2 + (q[1] / s[1]) ** 2) - 1) * r
    b = np.abs(q[2]) - s[2]
    return np.sqrt(np.maximum(a, 0) ** 2 + np.maximum(b, 0) ** 2) + np.minimum(np.maximum(a, b), 0)


def _cone(q, s):
    r, h = min(s[0], s[1]), s[2]
    x = np.sqrt((q[0] / s[0]) ** 2 + (q[1] / s[1]) ** 2) * r
    y = q[2]
    ax = x - np.minimum(x, np.where(y < 0, r, 0.0))
    ay = np.abs(y) - h
    t = np.clip((-x * -r + (h - y) * 2 * h) / (r * r + 4 * h * h), 0, 1)
    bx = x - r * t
    by = y - h + 2 * h * t
    sign = np.where((bx < 0) & (ay < 0), -1.0, 1.0)
    return sign * np.sqrt(np.minimum(ax * ax + ay * ay, bx * bx + by * by))


def _torus(q, s, tube):
    major = s[0]
    rho = np.sqrt(q[0] ** 2 + (q[1] * s[0] / s[1]) ** 2)
    z = q[2] * s[0] / s[2]
    return np.sqrt((rho - major) ** 2 + z ** 2) - major * tube


def _half_extent(kind, s, tube):
    if kind == 'TORUS':
        return Vector((s[0] * (1 + tube), s[1] * (1 + tube), s[2] * tube))
    return Vector(s)


def _smooth_min(a, b, k):
    if k <= 1e-6:
        return np.minimum(a, b)
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def _combine(d, sd, op, k):
    if op == 'ADD':
        return _smooth_min(d, sd, k)
    if op == 'SUBTRACT':
        return -_smooth_min(-d, sd, k)
    return -_smooth_min(-d, -sd, k)


# ------------------------------------------------------------------------------
def surface_nets(d, origin, step):
    """Quads around the zero level of the sampled field d (negative inside). Returns (vertices, faces)."""
    inside = d < 0
    cells = tuple(n - 1 for n in d.shape)
    acc = np.zeros(cells + (3,), np.float64)
    count = np.zeros(cells, np.int32)
    crossings = []
    for axis in range(3):
        lo = [slice(None)] * 3
        hi = [slice(None)] * 3
        lo[axis], hi[axis] = slice(0, -1), slice(1, None)
        lo, hi = tuple(lo), tuple(hi)
        cross = inside[lo] != inside[hi]
        idx = np.nonzero(cross)
        a, b = d[lo][idx], d[hi][idx]
        point = np.stack(idx, axis=1).astype(np.float64)
        point[:, axis] += a / (a - b)
        crossings.append((idx, inside[lo][idx]))
        u, v = (axis + 1) % 3, (axis + 2) % 3
        for du in (0, 1):
            for dv in (0, 1):
                c = list(idx)
                c[u] = c[u] - du
                c[v] = c[v] - dv
                ok = (c[u] >= 0) & (c[u] < cells[u]) & (c[v] >= 0) & (c[v] < cells[v])
                key = tuple(x[ok] for x in c)
                np.add.at(acc, key, point[ok])
                np.add.at(count, key, 1)
    used = count > 0
    number = np.full(cells, -1, np.int64)
    number[used] = np.arange(int(used.sum()))
    verts = np.asarray(origin) + acc[used] / count[used][:, None] * step
    faces = []
    for axis, (idx, low_inside) in enumerate(crossings):
        u, v = (axis + 1) % 3, (axis + 2) % 3
        ok = (idx[u] > 0) & (idx[u] < cells[u]) & (idx[v] > 0) & (idx[v] < cells[v])
        corners = []
        for du, dv in ((1, 1), (0, 1), (0, 0), (1, 0)):
            c = [x[ok] for x in idx]
            c[u] = c[u] - du
            c[v] = c[v] - dv
            corners.append(number[tuple(c)])
        quad = np.stack(corners, axis=1)
        quad[~low_inside[ok]] = quad[~low_inside[ok]][:, ::-1]
        faces.append(quad)
    return verts, np.concatenate(faces) if faces else np.zeros((0, 4), np.int64)


# ------------------------------------------------------------------------------
def shape_objects(model):
    return sorted((o for o in model.children if o.gla_shape_kind), key=lambda o: (o.gla_shape_order, o.name))


def _placement(model, obj):
    loc, rot, scale = (model.matrix_world.inverted_safe() @ obj.matrix_world).decompose()
    return loc, rot.to_matrix(), [max(abs(v), 1e-4) for v in scale]


def evaluate(model, resolution):
    """(vertices, faces) of the model in its own space."""
    shapes = []
    lo, hi = Vector((_FAR,) * 3), Vector((-_FAR,) * 3)
    for obj in shape_objects(model):
        loc, rot, s = _placement(model, obj)
        half = _half_extent(obj.gla_shape_kind, s, obj.gla_shape_tube)
        reach = Vector([sum(abs(rot[i][j]) * half[j] for j in range(3)) for i in range(3)])
        blend = obj.gla_shape_blend
        shapes.append((obj, loc, rot, s, reach, blend))
        if obj.gla_shape_op == 'ADD':
            for i in range(3):
                lo[i] = min(lo[i], loc[i] - reach[i] - blend)
                hi[i] = max(hi[i], loc[i] + reach[i] + blend)
    if lo[0] > hi[0]:
        return np.zeros((0, 3)), np.zeros((0, 4), np.int64)
    step = max(hi[i] - lo[i] for i in range(3)) / resolution
    lo = lo - Vector((2.0 * step,) * 3)
    hi = hi + Vector((2.0 * step,) * 3)
    axes = [lo[i] + step * np.arange(int(np.ceil((hi[i] - lo[i]) / step)) + 1) for i in range(3)]
    d = np.full([len(a) for a in axes], _FAR, np.float32)
    for obj, loc, rot, s, reach, blend in shapes:
        if obj.gla_shape_op == 'INTERSECT':
            window = (slice(None),) * 3
        else:
            margin = blend + 3 * step
            window = tuple(slice(int(np.searchsorted(axes[i], loc[i] - reach[i] - margin)),
                                 int(np.searchsorted(axes[i], loc[i] + reach[i] + margin, 'right'))) for i in range(3))
        if d[window].size == 0:
            continue
        x, y, z = np.meshgrid(*(axes[i][window[i]] - loc[i] for i in range(3)), indexing='ij', sparse=True)
        q = [rot[0][j] * x + rot[1][j] * y + rot[2][j] * z for j in range(3)]
        kind = obj.gla_shape_kind
        if kind == 'TORUS':
            sd = _torus(q, s, obj.gla_shape_tube)
        else:
            sd = {'BOX': _box, 'SPHERE': _sphere, 'CYLINDER': _cylinder, 'CONE': _cone}[kind](q, s)
        d[window] = _combine(d[window], sd.astype(np.float32), obj.gla_shape_op, blend)
    d[d == 0] = 1e-7
    return surface_nets(d, (lo[0], lo[1], lo[2]), step)


def _write_mesh(mesh, verts, faces, smooth):
    mesh.clear_geometry()
    mesh.from_pydata(verts.tolist(), [], faces.tolist())
    if smooth and len(mesh.polygons):
        mesh.polygons.foreach_set("use_smooth", np.ones(len(mesh.polygons), bool))
    mesh.update()


def _signature(model):
    parts = [model.gla_shape_res]
    for obj in shape_objects(model):
        loc, rot, s = _placement(model, obj)
        parts.append((obj.gla_shape_kind, obj.gla_shape_op, round(obj.gla_shape_blend, 4), round(obj.gla_shape_tube, 4),
                      tuple(round(v, 4) for v in loc), tuple(round(v, 4) for row in rot for v in row),
                      tuple(round(v, 4) for v in s)))
    return repr(parts)


def rebuild(model, force=False):
    signature = _signature(model)
    if not force and model.get("gla_shape_signature") == signature:
        return False
    model["gla_shape_signature"] = signature
    verts, faces = evaluate(model, model.gla_shape_res)
    _write_mesh(model.data, verts, faces, True)
    return True


_busy = False


def _changed_models(depsgraph):
    """Only the models the depsgraph says changed: a model itself, or one of its shapes."""
    found = {}
    for update in depsgraph.updates:
        if not isinstance(update.id, bpy.types.Object):
            continue
        obj = update.id.original
        if obj.gla_shape_model:
            found[obj.name] = obj
        elif obj.gla_shape_kind and obj.parent and obj.parent.gla_shape_model:
            found[obj.parent.name] = obj.parent
    return found.values()


@persistent
def _update_models(scene, depsgraph=None):
    global _busy
    if _busy or not scene.gla_shape_live:
        return
    _busy = True
    try:
        if depsgraph is not None:
            models = _changed_models(depsgraph)
        else:
            models = [o for o in scene.objects if o.gla_shape_model]
        for obj in models:
            if obj.type == 'MESH' and obj.mode == 'OBJECT':
                rebuild(obj)
    finally:
        _busy = False


def active_model(context):
    obj = context.view_layer.objects.active
    if obj is not None:
        if obj.gla_shape_model:
            return obj
        if obj.gla_shape_kind and obj.parent and obj.parent.gla_shape_model:
            return obj.parent
    return next((o for o in context.scene.objects if o.gla_shape_model and o.visible_get()), None)


def _outline_mesh(kind, tube):
    mesh = bpy.data.meshes.new("Shape" + kind.title())
    bm = bmesh.new()
    if kind == 'BOX':
        bmesh.ops.create_cube(bm, size=2.0)
    elif kind == 'SPHERE':
        bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=8, radius=1.0)
    elif kind in ('CYLINDER', 'CONE'):
        bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=1.0, radius2=1.0 if kind == 'CYLINDER' else 0.0, depth=2.0)
    else:
        a = np.linspace(0, 2 * np.pi, 24, endpoint=False)
        b = np.linspace(0, 2 * np.pi, 8, endpoint=False)
        rings = [[bm.verts.new(((1 + tube * np.cos(v)) * np.cos(u), (1 + tube * np.cos(v)) * np.sin(u), tube * np.sin(v)))
                  for v in b] for u in a]
        for i in range(24):
            for j in range(8):
                bm.faces.new((rings[i][j], rings[(i + 1) % 24][j], rings[(i + 1) % 24][(j + 1) % 8], rings[i][(j + 1) % 8]))
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def new_model(context, location=None):
    obj = bpy.data.objects.new("ShapeModel", bpy.data.meshes.new("ShapeModel"))
    obj.gla_shape_model = True
    obj.location = context.scene.cursor.location if location is None else location
    context.collection.objects.link(obj)
    context.view_layer.update()
    return obj


def add_shape(context, model, kind, op='ADD', location=None, scale=None, blend=0.0):
    obj = bpy.data.objects.new(kind.title(), _outline_mesh(kind, 0.25))
    obj.gla_shape_kind = kind
    obj.gla_shape_op = op
    obj.gla_shape_blend = blend
    obj.gla_shape_order = max((o.gla_shape_order for o in shape_objects(model)), default=-1) + 1
    obj.display_type = 'WIRE'
    obj.hide_render = True
    context.collection.objects.link(obj)
    obj.parent = model
    world = Vector(context.scene.cursor.location if location is None else location)
    obj.location = model.matrix_world.inverted_safe() @ world
    if scale is not None:
        obj.scale = scale
    context.view_layer.update()
    return obj


def bake(context, model, resolution):
    """A plain mesh copy of the model at the given resolution."""
    mesh = bpy.data.meshes.new("ShapeBake")
    verts, faces = evaluate(model, resolution)
    _write_mesh(mesh, verts, faces, True)
    obj = bpy.data.objects.new("ShapeBake", mesh)
    obj.matrix_world = model.matrix_world.copy()
    context.collection.objects.link(obj)
    context.view_layer.update()
    return obj


def _activate(context, obj):
    for other in context.selected_objects:
        other.select_set(False)
    obj.select_set(True)
    context.view_layer.objects.active = obj


# ------------------------------------------------------------------------------
class OBJECT_OT_GLAShapeNew(bpy.types.Operator):
    """Start a new shape model at the 3D cursor"""
    bl_idname = "object.gla_shape_new"
    bl_label = "New Shape Model"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        model = new_model(context)
        add_shape(context, model, 'BOX')
        rebuild(model, force=True)
        _activate(context, model)
        return {'FINISHED'}


class OBJECT_OT_GLAShapeAdd(bpy.types.Operator):
    """Add a shape at the 3D cursor. Move, rotate and scale it like any object"""
    bl_idname = "object.gla_shape_add"
    bl_label = "Add Shape"
    bl_options = {'REGISTER', 'UNDO'}

    kind: EnumProperty(name="Shape", items=SHAPE_ITEMS)

    def execute(self, context):
        model = active_model(context) or new_model(context)
        obj = add_shape(context, model, self.kind)
        rebuild(model)
        _activate(context, obj)
        return {'FINISHED'}


class OBJECT_OT_GLAShapeEdit(bpy.types.Operator):
    """Select, reorder or remove a shape of the model"""
    bl_idname = "object.gla_shape_edit"
    bl_label = "Edit Shape List"
    bl_options = {'REGISTER', 'UNDO'}

    name: StringProperty()
    action: EnumProperty(items=(('SELECT', "Select", ""), ('UP', "Up", ""), ('DOWN', "Down", ""), ('REMOVE', "Remove", "")))

    def execute(self, context):
        obj = context.scene.objects.get(self.name)
        if obj is None or not obj.gla_shape_kind or obj.parent is None:
            return {'CANCELLED'}
        model = obj.parent
        if self.action == 'SELECT':
            _activate(context, obj)
            return {'FINISHED'}
        if self.action == 'REMOVE':
            bpy.data.objects.remove(obj)
            _activate(context, model)
        else:
            order = shape_objects(model)
            i = order.index(obj)
            j = i - 1 if self.action == 'UP' else i + 1
            if not 0 <= j < len(order):
                return {'CANCELLED'}
            order[i], order[j] = order[j], order[i]
            for n, shape in enumerate(order):
                shape.gla_shape_order = n
        context.view_layer.update()
        rebuild(model)
        return {'FINISHED'}


class OBJECT_OT_GLAShapeBake(bpy.types.Operator):
    """Make an ordinary mesh from the model, ready for painting and Game-Ready export. The shapes are hidden, not deleted"""
    bl_idname = "object.gla_shape_bake"
    bl_label = "Bake to Mesh"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        model = active_model(context)
        if model is None:
            self.report({'WARNING'}, "No shape model")
            return {'CANCELLED'}
        obj = bake(context, model, context.scene.gla_shape_bake_res)
        for o in [model] + shape_objects(model):
            o.hide_set(True)
        _activate(context, obj)
        self.report({'INFO'}, "Baked %d faces" % len(obj.data.polygons))
        return {'FINISHED'}


def _draw_shapes(layout, scene):
    context = bpy.context
    model = active_model(context)
    layout.operator("object.gla_shape_new", icon='ADD')
    row = layout.row(align=True)
    for kind, label, _tip, icon, _n in SHAPE_ITEMS:
        row.operator("object.gla_shape_add", text="", icon=icon).kind = kind
    if model is None:
        return
    box = layout.box()
    for obj in shape_objects(model):
        row = box.row(align=True)
        op = row.operator("object.gla_shape_edit", text=obj.name, depress=context.view_layer.objects.active == obj)
        op.name, op.action = obj.name, 'SELECT'
        row.prop(obj, "gla_shape_op", text="")
        for action, icon in (('UP', 'TRIA_UP'), ('DOWN', 'TRIA_DOWN'), ('REMOVE', 'X')):
            op = row.operator("object.gla_shape_edit", text="", icon=icon)
            op.name, op.action = obj.name, action
    active = context.view_layer.objects.active
    if active is not None and active.gla_shape_kind:
        layout.prop(active, "gla_shape_blend")
        if active.gla_shape_kind == 'TORUS':
            layout.prop(active, "gla_shape_tube")
    col = layout.column(align=True)
    col.prop(model, "gla_shape_res")
    col.prop(scene, "gla_shape_live")
    col.prop(scene, "gla_shape_bake_res")
    big = layout.row()
    big.scale_y = 1.4
    big.operator("object.gla_shape_bake", icon='MESH_DATA')


def _changed(self, context):
    _update_models(context.scene)


def _tube_changed(self, context):
    if self.gla_shape_kind == 'TORUS':
        old = self.data
        self.data = _outline_mesh('TORUS', self.gla_shape_tube)
        if old.users == 0:
            bpy.data.meshes.remove(old)
    _update_models(context.scene)


SHAPE_CLASSES = (OBJECT_OT_GLAShapeNew, OBJECT_OT_GLAShapeAdd, OBJECT_OT_GLAShapeEdit, OBJECT_OT_GLAShapeBake)
SHAPE_PROPS = {
    "gla_shape_live": lambda: BoolProperty(name="Live Update", default=True, description="Rebuild the model while shapes are moved", update=_changed),
    "gla_shape_bake_res": lambda: IntProperty(name="Bake Detail", default=128, min=16, max=256,
                                              description="Cells along the longest side of the baked mesh"),
}
SHAPE_OBJECT_PROPS = {
    "gla_shape_model": lambda: BoolProperty(default=False),
    "gla_shape_kind": lambda: StringProperty(default=""),
    "gla_shape_order": lambda: IntProperty(default=0),
    "gla_shape_op": lambda: EnumProperty(name="Operation", items=SHAPE_OPS, default='ADD', update=_changed),
    "gla_shape_blend": lambda: FloatProperty(name="Blend", default=0.0, min=0.0, soft_max=2.0, subtype='DISTANCE',
                                             description="How softly this shape flows into the ones above it", update=_changed),
    "gla_shape_tube": lambda: FloatProperty(name="Tube", default=0.25, min=0.02, max=0.9, description="Thickness of the torus", update=_tube_changed),
    "gla_shape_res": lambda: IntProperty(name="Preview Detail", default=48, min=16, max=192,
                                         description="Cells along the longest side while modelling", update=_changed),
}


def register_shapes():
    for name, make in SHAPE_OBJECT_PROPS.items():
        setattr(bpy.types.Object, name, make())
    bpy.app.handlers.depsgraph_update_post.append(_update_models)


def unregister_shapes():
    for handler in list(bpy.app.handlers.depsgraph_update_post):
        if handler.__name__ == "_update_models" and handler.__module__ == __name__:
            bpy.app.handlers.depsgraph_update_post.remove(handler)
    for name in SHAPE_OBJECT_PROPS:
        delattr(bpy.types.Object, name)
