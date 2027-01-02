"""Draw a vehicle: a skeleton of stations and sockets, and a shell generated around it.

A *station* is a box-shaped empty standing across the vehicle: its place along the length (Y, the front is -Y), its width
and height (the scale of the box) and its roundness decide one cross-section. The shell is lofted through the stations
(smoothly), so stretching one box reshapes the car. A *socket* is a typed empty -- wheel, door, light, propeller, coupling
-- and becomes a part of its own (with its pivot) at that place; sockets left of the centre are mirrored to the right.
Everything is coloured with vertex colours, so the result exports to glTF as it is.
"""

import json

import bmesh
import bpy
from bpy.app.handlers import persistent
from bpy.props import BoolProperty, EnumProperty, FloatProperty, FloatVectorProperty, IntProperty, StringProperty
from mathutils import Vector

from .nature import _select, _set_active_colour, _vertex_colour_material
from .vehicle_skeleton import PRESET_ITEMS, SOCKET_ITEMS, STYLE_ITEMS, _SIZES, _add_socket, _add_station, _prepare, find_skeleton, new_skeleton, random_skeleton, read_skeleton, section, skeleton_from_dict, skeleton_to_dict
from .vehicle_mesh import design_parts
from .vehicle_picture import _end_data, _openings, _picture_data, _picture_material, picture_uv, picture_uv_end, skeleton_add_view, skeleton_from_image
from .vehicle_chain import CHAIN_ITEMS, _CHAINS, _unit_model, _unit_parts, attach_unit


def build_design(context, skel, colour=None, location=None):
    """Generates (or regenerates) the model of a skeleton -> its root empty."""
    stations, sockets = read_skeleton(skel)
    if len(stations) < 2:
        return None
    colour = tuple(colour if colour is not None else skel.get("gla_colour", (0.55, 0.05, 0.04)))
    old = bpy.data.objects.get(skel.get("gla_model", ""))
    before = after = None
    chain = 0
    if old is not None:
        before = bpy.data.objects.get(old.get("gla_chain_previous", ""))
        after = bpy.data.objects.get(old.get("gla_chain_next", ""))
        chain = old.get("gla_chain", 0)
        for obj in [old] + _unit_parts(old):
            mesh = obj.data if obj.type == 'MESH' else None
            bpy.data.objects.remove(obj)
            if mesh is not None and mesh.users == 0:
                bpy.data.meshes.remove(mesh)
    picture = _picture_data(skel)
    holes = _openings(bpy.path.abspath(picture["path"])) if picture is not None and skel.get("gla_cut") else None
    ends = {k: _end_data(skel, k) if picture is not None else None for k in ('FRONT', 'BACK')}
    parts = design_parts(stations, sockets, colour, glass_bands=picture is None and bool(skel.get("gla_glass", True)))
    root = bpy.data.objects.new(skel.name + " Model", None)
    root["gla_design_model"] = skel.name
    context.scene.collection.objects.link(root)
    made, pivots = {None: root}, {None: Vector()}
    material = _vertex_colour_material("GLA_Design")
    for name, (parent, pivot, verts, faces, colours, smooth) in parts.items():
        textured = picture is not None and (name.split(".")[0] == "Body" or name.startswith(("Door_", "Wheel_")))
        bm = bmesh.new()
        bverts = [bm.verts.new(v) for v in verts]
        layer = bm.loops.layers.color.new("Col")
        uvs = bm.loops.layers.uv.new("UVMap") if textured else None
        for face, tint in zip(faces, colours):
            f = bm.faces.new([bverts[i] for i in face])
            f.smooth = smooth
            for loop in f.loops:
                loop[layer] = (*tint, 1.0)
        if textured:
            if holes is not None and name.split(".")[0] == "Body":        # finer faces, so that the openings follow the picture
                bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=2, use_grid_fill=True)
            bm.normal_update()
            for f in bm.faces:
                end = None
                if name.split(".")[0] == "Body":
                    if f.normal.y < -0.35 and ends['FRONT'] is not None:
                        end = 'FRONT'
                    elif f.normal.y > 0.35 and ends['BACK'] is not None:
                        end = 'BACK'
                f.material_index = 0 if end is None else (1 if end == 'FRONT' else 2)
                for loop in f.loops:
                    p = pivot + loop.vert.co
                    loop[uvs].uv = picture_uv(picture, p) if end is None else picture_uv_end(ends[end], p, end == 'BACK')
            if holes is not None and name.split(".")[0] == "Body":    # openings of the picture are openings of the shell
                gone = []
                for f in bm.faces:
                    if abs(f.normal.x) > 0.5:
                        u = sum(l[uvs].uv.x for l in f.loops) / len(f.loops)
                        v = sum(l[uvs].uv.y for l in f.loops) / len(f.loops)
                        col, row = int(u * picture['w']), int((1.0 - v) * picture['h'])
                        if 0 <= row < holes.shape[0] and 0 <= col < holes.shape[1] and holes[row, col]:
                            gone.append(f)
                bmesh.ops.delete(bm, geom=gone, context='FACES')
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        _set_active_colour(mesh)
        mesh.materials.append(_picture_material(picture) if textured else material)
        if textured and name.split(".")[0] == "Body":
            mesh.materials.append(_picture_material(ends['FRONT']) if ends['FRONT'] else _picture_material(picture))
            mesh.materials.append(_picture_material(ends['BACK']) if ends['BACK'] else _picture_material(picture))
        obj = bpy.data.objects.new(name, mesh)
        obj["gla_part"] = name
        context.scene.collection.objects.link(obj)
        made[name] = obj
        pivots[name] = pivot
    for name, (parent, pivot, *_rest) in parts.items():
        made[name].parent = made[parent]
        made[name].location = pivot - pivots[parent]
    root.location = location if location is not None else skel.matrix_world.translation
    skel["gla_model"] = root.name
    _live_seen[skel.name] = _skeleton_key(skel)
    context.view_layer.update()
    if chain:
        root["gla_chain"] = chain
    if before is not None:                                         # the unit stays hooked on where it was
        attach_unit(context, before, root)
    if after is not None:
        attach_unit(context, root, after)
    return root


def build_chain(context, skeletons, colours=None, gap=0.0):
    """Builds every skeleton and hooks the units on one behind the other -> the first unit's model."""
    models = [build_design(context, sk, colours[i] if colours else None) for i, sk in enumerate(skeletons)]
    for i in range(1, len(models)):
        attach_unit(context, models[i - 1], models[i], gap)
    models[0]["gla_chain"] = len(models)
    return models[0]


class OBJECT_OT_GLAChainBuild(bpy.types.Operator):
    """Build a train, road train or car with caravan: units hooked on one behind the other, each swinging on its coupling"""
    bl_idname = "object.gla_chain_build"
    bl_label = "Build Chain"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = context.scene
        head, tail = _CHAINS[s.gla_chain_recipe]
        colour = tuple(s.gla_skel_colour)
        skeletons = [new_skeleton(context, head, s.cursor.location.copy(), colour)]
        for i in range(s.gla_chain_count):
            skeletons.append(new_skeleton(context, tail, (s.cursor.location.x - 12.0 * (i + 1), s.cursor.location.y, s.cursor.location.z),
                                          tuple(c * 0.85 for c in colour)))
        _select(context, build_chain(context, skeletons, [tuple(sk["gla_colour"]) for sk in skeletons]))
        return {'FINISHED'}


class OBJECT_OT_GLAChainAdd(bpy.types.Operator):
    """Hook one more unit (the skeleton chosen in 'Start from') on behind the selected vehicle or the end of its chain"""
    bl_idname = "object.gla_chain_add"
    bl_label = "Hook On a Unit"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = context.scene
        last = _unit_model(context.view_layer.objects.active)
        if last is None:
            self.report({'ERROR'}, "Select a generated vehicle first")
            return {'CANCELLED'}
        while last.get("gla_chain_next") and bpy.data.objects.get(last["gla_chain_next"]) is not None:
            last = bpy.data.objects[last["gla_chain_next"]]
        sk = new_skeleton(context, s.gla_skel_preset, (last.matrix_world.translation.x - 12.0, last.matrix_world.translation.y, 0), tuple(s.gla_skel_colour))
        unit = build_design(context, sk, tuple(sk["gla_colour"]))
        attach_unit(context, last, unit)
        _select(context, unit)
        return {'FINISHED'}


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
        root["gla_use_picture"] = bool(context.scene.gla_skel_texture)
        root["gla_cut"] = bool(context.scene.gla_skel_cut)
        root["gla_colour"] = list(context.scene.gla_skel_colour)
        model = build_design(context, root)
        if model is None:
            self.report({'ERROR'}, "The skeleton needs at least two stations")
            return {'CANCELLED'}
        _select(context, model)
        return {'FINISHED'}


class OBJECT_OT_GLASkeletonRandom(bpy.types.Operator):
    """Make a random mixed-up vehicle (and build it): tracks, wheels, levitators, legs, fans, chimneys"""
    bl_idname = "object.gla_skel_random"
    bl_label = "Random Franken Vehicle"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = context.scene
        root = random_skeleton(context, s.gla_skel_seed, s.gla_skel_style, s.cursor.location.copy())
        s.gla_skel_seed += 1
        model = build_design(context, root, tuple(root["gla_colour"]))
        _select(context, model)
        return {'FINISHED'}


class OBJECT_OT_GLASkeletonView(bpy.types.Operator):
    """Add a front or back picture to a skeleton made from a side view: it gives the real width and the look of the nose or tail"""
    bl_idname = "object.gla_skel_view"
    bl_label = "Add Front / Back Picture"
    bl_options = {'REGISTER', 'UNDO'}
    filepath: StringProperty(subtype='FILE_PATH')
    filter_glob: StringProperty(default="*.png;*.jpg;*.jpeg;*.webp;*.bmp", options={'HIDDEN'})
    which: EnumProperty(items=(('FRONT', "Front", ""), ('BACK', "Back", "")), default='FRONT')

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        root = find_skeleton(context)
        if root is None or not root.get("gla_picture"):
            self.report({'ERROR'}, "Select a skeleton made with Skeleton from Picture")
            return {'CANCELLED'}
        try:
            ok = skeleton_add_view(context, root, bpy.path.abspath(self.filepath), self.which)
        except (RuntimeError, OSError, ValueError) as exc:
            self.report({'ERROR'}, "Cannot use the picture: %s" % exc)
            return {'CANCELLED'}
        if not ok:
            self.report({'ERROR'}, "No vehicle found: use a front or back view on a plain background")
            return {'CANCELLED'}
        return {'FINISHED'}


class OBJECT_OT_GLASkeletonSave(bpy.types.Operator):
    """Save the skeleton (stations and sockets) to a file, to use again or share"""
    bl_idname = "object.gla_skel_save"
    bl_label = "Save Skeleton"
    filepath: StringProperty(subtype='FILE_PATH')
    filter_glob: StringProperty(default="*.json", options={'HIDDEN'})

    def invoke(self, context, event):
        if not self.filepath:
            self.filepath = "skeleton.json"
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        root = find_skeleton(context)
        if root is None:
            self.report({'ERROR'}, "Select a skeleton first")
            return {'CANCELLED'}
        with open(bpy.path.abspath(self.filepath), "w") as f:
            json.dump(skeleton_to_dict(root), f, indent=1)
        return {'FINISHED'}


def export_design(context, skel, path):
    """Writes the generated model of `skel` (not the skeleton) to a .glb at the origin, front towards +Z in Godot.
    Wheels are Wheel_*, a track's road wheels Track_*_RoadWheel* (not *_Wheel<n>: Godot's importer reads a name ending
    in "_wheel" as a hint and makes a VehicleWheel3D of it), so GlaVehicle in Godot can drive it."""
    model = bpy.data.objects.get(skel.get("gla_model", "")) if skel is not None else None
    if model is None:
        raise ValueError("Generate the vehicle first")
    tree = [model] + list(model.children_recursive)
    for obj in context.view_layer.objects:
        obj.select_set(obj in tree)
    context.view_layer.objects.active = model
    at = model.location.copy()
    model.location = (0, 0, 0)
    try:
        bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_animations=False)
    finally:
        model.location = at
    return model


class OBJECT_OT_GLASkeletonExport(bpy.types.Operator):
    """Export the generated vehicle as a .glb; in Godot, Make drivable vehicle turns it into a VehicleBody3D"""
    bl_idname = "object.gla_skel_export"
    bl_label = "Export .glb"
    filepath: StringProperty(subtype='FILE_PATH')
    filter_glob: StringProperty(default="*.glb", options={'HIDDEN'})

    def invoke(self, context, event):
        if not self.filepath:
            root = find_skeleton(context)
            self.filepath = bpy.path.clean_name(root.name if root else "vehicle").lower() + ".glb"
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        path = bpy.path.ensure_ext(bpy.path.abspath(self.filepath), ".glb")
        try:
            export_design(context, find_skeleton(context), path)
        except (ValueError, RuntimeError) as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        self.report({'INFO'}, "Exported %s" % path)
        return {'FINISHED'}


class OBJECT_OT_GLASkeletonLoad(bpy.types.Operator):
    """Load a saved skeleton at the 3D cursor"""
    bl_idname = "object.gla_skel_load"
    bl_label = "Load Skeleton"
    bl_options = {'REGISTER', 'UNDO'}
    filepath: StringProperty(subtype='FILE_PATH')
    filter_glob: StringProperty(default="*.json", options={'HIDDEN'})

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        try:
            with open(bpy.path.abspath(self.filepath)) as f:
                data = json.load(f)
            root = skeleton_from_dict(context, data, context.scene.cursor.location.copy())
        except (OSError, ValueError, KeyError) as exc:
            self.report({'ERROR'}, "Cannot load the skeleton: %s" % exc)
            return {'CANCELLED'}
        _select(context, root)
        return {'FINISHED'}


class OBJECT_OT_GLASkeletonPicture(bpy.types.Operator):
    """Make a skeleton from a side view of a vehicle: the silhouette gives the cross-sections, the round feet the wheels"""
    bl_idname = "object.gla_skel_picture"
    bl_label = "Skeleton from Picture"
    bl_options = {'REGISTER', 'UNDO'}
    filepath: StringProperty(subtype='FILE_PATH')
    filter_glob: StringProperty(default="*.png;*.jpg;*.jpeg;*.webp;*.bmp", options={'HIDDEN'})

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        s = context.scene
        try:
            root = skeleton_from_image(context, bpy.path.abspath(self.filepath), s.gla_skel_length, s.gla_skel_width, s.gla_skel_count,
                                       s.gla_skel_flip, s.cursor.location.copy())
        except (RuntimeError, OSError) as exc:
            self.report({'ERROR'}, "Cannot read the picture: %s" % exc)
            return {'CANCELLED'}
        if root is None:
            self.report({'ERROR'}, "No silhouette found: use a side view on a plain background")
            return {'CANCELLED'}
        _select(context, root)
        return {'FINISHED'}


_SOCKET_PROPS = {'TRACK': (("gla_length", "Length"), ("gla_wheels", "Wheels")), 'BOGIE': (("gla_gauge", "Gauge"),), 'DRILL': (("gla_length", "Length"), ("gla_blades", "Flutes")),
                 'TURRET': (("gla_width", "Width"), ("gla_height", "Height")), 'GUN': (("gla_length", "Barrel length"), ("gla_pitch", "Pitch (degrees)")),
                 'WING': (("gla_chord", "Chord"), ("gla_sweep", "Sweep"), ("gla_dihedral", "Dihedral")), 'PROPELLER': (("gla_blades", "Blades"),),
                 'ROTOR': (("gla_blades", "Blades"),), 'SCREW': (("gla_blades", "Blades"),), 'SAIL': (("gla_height", "Height"),)}


def _draw_selected(layout):
    """The settings of the selected box or point, as sliders (they are custom properties of the object)."""
    obj = bpy.context.view_layer.objects.active
    if obj is None:
        return
    if obj.get("gla_station") is not None:
        box = layout.box()
        box.label(text="Selected cross-section")
        box.prop(obj, '["gla_round"]', text="Roundness (2 = oval, 8 = box)", slider=True)
    elif obj.get("gla_socket"):
        kind = obj["gla_socket"]
        box = layout.box()
        box.label(text="Selected point: " + kind.title())
        box.prop(obj, "empty_display_size", text="Size")
        for key, label in _SOCKET_PROPS.get(kind, ()):
            if key in obj:
                box.prop(obj, '["%s"]' % key, text=label)
        if "gla_mirror" in obj:
            box.prop(obj, '["gla_mirror"]', text="Also on the other side")


# ------------------------------------------------------------------------------------------------ live update

_live_busy = False


_live_seen = {}


def _skeleton_key(root):
    data = skeleton_to_dict(root)
    data['cut'], data['use'] = bool(root.get("gla_cut")), bool(root.get("gla_use_picture", True))
    return json.dumps(data, sort_keys=True, default=str)


@persistent
def _live_update(scene, depsgraph=None):
    """A generated skeleton follows its boxes and points: change one and the model is built again (only when it really changed)."""
    global _live_busy
    if _live_busy or depsgraph is None or not getattr(scene, "gla_skel_live", False):
        return
    roots = set()
    for update in depsgraph.updates:
        obj = getattr(update.id, "original", None)
        if not isinstance(obj, bpy.types.Object):
            continue
        if obj.get("gla_skel"):
            roots.add(obj.name)
        elif obj.parent is not None and obj.parent.get("gla_skel") and (obj.get("gla_station") is not None or obj.get("gla_socket")):
            roots.add(obj.parent.name)
    _live_busy = True
    try:
        for name in roots:
            root = bpy.data.objects.get(name)
            model = bpy.data.objects.get(root.get("gla_model", "")) if root is not None else None
            if model is None:
                continue
            if model.parent is None:                                 # moving the skeleton moves its model
                model.location = root.matrix_world.translation
            key = _skeleton_key(root)
            if _live_seen.get(root.name) != key:
                if root.name in _live_seen:
                    build_design(bpy.context, root)
                _live_seen[root.name] = key
    finally:
        _live_busy = False


def register_designer():
    bpy.app.handlers.depsgraph_update_post.append(_live_update)


def unregister_designer():
    for handler in list(bpy.app.handlers.depsgraph_update_post):
        if handler.__name__ == "_live_update" and handler.__module__ == __name__:
            bpy.app.handlers.depsgraph_update_post.remove(handler)


def _draw_designer(layout, scene):
    from .rails import _draw_rails
    from .ui import _section
    col = layout.column(align=True)
    row = col.row(align=True)
    row.prop(scene, "gla_skel_preset", text="")
    row.operator("object.gla_skel_new", text="New Skeleton", icon='EMPTY_AXIS')
    row = col.row(align=True)
    row.prop(scene, "gla_skel_style", text="")
    row.operator("object.gla_skel_random", text="Random Franken", icon='FILE_REFRESH')
    row = col.row(align=True)
    row.operator("object.gla_skel_load", text="Load", icon='FILE_FOLDER')
    row.operator("object.gla_skel_save", text="Save", icon='FILE_TICK')
    _draw_selected(layout)
    col = layout.column(align=True)
    col.label(text="Stretch and move the boxes, then:")
    col.operator("object.gla_skel_station", icon='MESH_PLANE')
    row = col.row(align=True)
    row.prop(scene, "gla_skel_socket", text="")
    row.operator("object.gla_skel_socket", text="Add Point", icon='EMPTY_ARROWS')
    row = layout.row(align=True)
    row.prop(scene, "gla_skel_colour", text="")
    row.prop(scene, "gla_skel_live", text="Live", toggle=True)
    big = layout.row()
    big.scale_y = 1.4
    big.operator("object.gla_skel_generate", icon='AUTO')
    layout.operator("object.gla_skel_export", icon='EXPORT')
    body = _section(layout, "GLA_design_picture", "From a picture", 'IMAGE_DATA', default_closed=True)
    if body is not None:
        col = body.column(align=True)
        col.prop(scene, "gla_skel_length")
        col.prop(scene, "gla_skel_width")
        col.operator("object.gla_skel_picture", icon='IMAGE_DATA')
        row = col.row(align=True)
        row.operator("object.gla_skel_view", text="Front", icon='IMAGE_DATA').which = 'FRONT'
        row.operator("object.gla_skel_view", text="Back", icon='IMAGE_DATA').which = 'BACK'
        col = body.column(align=True)
        col.prop(scene, "gla_skel_count")
        col.prop(scene, "gla_skel_flip")
        col.prop(scene, "gla_skel_texture")
        col.prop(scene, "gla_skel_cut")
    body = _section(layout, "GLA_design_chain", "Trains and trailers", 'LINKED', default_closed=True)
    if body is not None:
        col = body.column(align=True)
        row = col.row(align=True)
        row.prop(scene, "gla_chain_recipe", text="")
        row.prop(scene, "gla_chain_count", text="")
        col.operator("object.gla_chain_build", icon='LINKED')
        col.operator("object.gla_chain_add", icon='PLUS')
    body = _section(layout, "GLA_design_rails", "Railway track", 'CURVE_PATH', default_closed=True)
    if body is not None:
        _draw_rails(body, scene)


DESIGNER_CLASSES = (OBJECT_OT_GLASkeletonExport, OBJECT_OT_GLASkeletonView, OBJECT_OT_GLAChainBuild, OBJECT_OT_GLAChainAdd, OBJECT_OT_GLASkeletonRandom, OBJECT_OT_GLASkeletonSave, OBJECT_OT_GLASkeletonLoad, OBJECT_OT_GLASkeletonPicture, OBJECT_OT_GLASkeletonNew, OBJECT_OT_GLASkeletonStation, OBJECT_OT_GLASkeletonSocket, OBJECT_OT_GLASkeletonGenerate)


DESIGNER_PROPS = {
    "gla_skel_preset": lambda: EnumProperty(name="Start from", items=PRESET_ITEMS, default='SPORTS'),
    "gla_skel_socket": lambda: EnumProperty(name="Socket", items=SOCKET_ITEMS, default='WHEEL'),
    "gla_skel_length": lambda: FloatProperty(name="Length (m)", default=4.5, min=0.5, max=60.0),
    "gla_skel_width": lambda: FloatProperty(name="Width (m)", default=1.8, min=0.2, max=8.0),
    "gla_skel_count": lambda: IntProperty(name="Stations", default=24, min=3, max=40),
    "gla_skel_live": lambda: BoolProperty(name="Live update", description="Build the model again as soon as a box or point of its skeleton changes", default=True),
    "gla_skel_cut": lambda: BoolProperty(name="Cut openings", description="Cut the gaps where the picture shows the plain background through the vehicle (an open side, a roll cage). Needs a vehicle clearly different from the background", default=False),
    "gla_skel_texture": lambda: BoolProperty(name="Picture as the surface", description="Project the picture onto the model, so it looks like it", default=True),
    "gla_skel_flip": lambda: BoolProperty(name="Front on the right", default=False),
    "gla_chain_recipe": lambda: EnumProperty(name="Chain", items=CHAIN_ITEMS, default='TRAIN'),
    "gla_chain_count": lambda: IntProperty(name="Units behind", default=3, min=1, max=12),
    "gla_skel_style": lambda: EnumProperty(name="Style", items=STYLE_ITEMS, default='ANY'),
    "gla_skel_seed": lambda: IntProperty(name="Seed", default=1, min=0),
    "gla_skel_colour": lambda: FloatVectorProperty(name="Paint", subtype='COLOR', size=3, min=0, max=1, default=(0.55, 0.05, 0.04)),
}
