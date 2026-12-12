"""Painted texture atlases for generated models.

One atlas and one material per model. Every part has a fixed cell, so a texture painted by hand stays valid after
regeneration. Left and right limbs share a cell (mirrored); one-sided gear has cells of its own.

Inside a cell the lower strip holds the two end caps, the rest is the side surface unrolled (u around, v along).
"""

import math

import bpy
import numpy as np

GRID = 6
CELLS = ("Hips", "Spine", "Spine1", "Spine2", "Neck", "Head", "Shoulder", "Arm", "ForeArm", "Hand", "UpLeg", "Leg", "Foot",
         "ShoulderPad", "ArmGun", "Backpack", "Antenna", "Holster")
CAP_STRIP = 0.2
_MARGIN = 0.02
PATTERN_ITEMS = (('PLAIN', "Plain", "One colour with a little wear"), ('PANELS', "Panels", "Armour panels with seams and rivets"),
                 ('STRIPES', "Stripes", "A band in the gear colour"), ('CAMO', "Camouflage", "Blotches in darker and lighter tones"))


def cell_name(part):
    """'ExtraLeftArm', 'RightArm' -> 'Arm'."""
    name = part[5:] if part.startswith("Extra") else part
    for side in ("Left", "Right"):
        if name.startswith(side):
            name = name[len(side):]
    return name


def cell_uv(part, u, v):
    """A part's own 0..1 coordinates -> the atlas."""
    index = CELLS.index(cell_name(part))
    column, row = index % GRID, index // GRID
    inner = 1.0 - 2 * _MARGIN
    return ((column + _MARGIN + u * inner) / GRID, (row + _MARGIN + v * inner) / GRID)


def _to_srgb(colour):
    return np.array([c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055 for c in colour], dtype=np.float32)


def _noise(rng, size, cells):
    """Smooth value noise in -1..1."""
    grid = rng.random((cells + 1, cells + 1)).astype(np.float32) * 2 - 1
    t = np.linspace(0, cells, size, endpoint=False, dtype=np.float32)
    i = t.astype(int)
    f = t - i
    f = f * f * (3 - 2 * f)
    top = grid[i][:, i] * (1 - f) + grid[i][:, i + 1] * f
    bottom = grid[i + 1][:, i] * (1 - f) + grid[i + 1][:, i + 1] * f
    return top * (1 - f[:, None]) + bottom * f[:, None]


def paint_atlas(parts, colours, pattern='PANELS', seed=0, size=1024):
    """parts = {part name: slot}; colours = linear colours per slot. -> (size, size, 4) floats, row 0 at the bottom."""
    atlas = np.zeros((size, size, 4), dtype=np.float32)
    atlas[..., 3] = 1.0
    step = size // GRID
    rng = np.random.default_rng(seed)
    cells = {}
    for part, slot in parts.items():
        cells.setdefault(cell_name(part), slot)
    for name, slot in sorted(cells.items(), key=lambda c: CELLS.index(c[0])):
        index = CELLS.index(name)
        column, row = index % GRID, index // GRID
        u = np.tile((np.arange(step) + 0.5) / step, (step, 1))
        v = u.T
        base = _to_srgb(colours[slot])
        tile = np.ones((step, step, 3), dtype=np.float32) * base
        shade = 1.0 + 0.05 * _noise(rng, step, 24) + 0.04 * _noise(rng, step, 6)
        side = v > CAP_STRIP
        along = np.clip((v - CAP_STRIP) / (1 - CAP_STRIP), 0, 1)
        if slot != 'skin':
            if pattern == 'CAMO':
                blot = _noise(rng, step, 7)
                tile[blot > 0.2] = base * 0.55
                tile[blot < -0.25] = np.clip(base * 1.5 + 0.04, 0, 1)
            elif pattern == 'PANELS':
                seam = side & ((np.abs(along - 0.12) < 0.012) | (np.abs(along - 0.82) < 0.012) | (np.abs((u * 4) % 1 - 0.5) < 0.016))
                shade[seam] *= 0.55
                shade[side & (np.abs(along - 0.135) < 0.006)] *= 1.35
                rivet = (((u * 8) % 1 - 0.5) / 8) ** 2 + (along - 0.88) ** 2 < 0.018 ** 2
                shade[side & rivet] *= 1.5
            elif pattern == 'STRIPES' and slot == 'primary':
                tile[side & (np.abs(along - 0.62) < 0.09)] = _to_srgb(colours['accent'])
        shade[side] *= (0.82 + 0.18 * np.minimum(1.0, np.minimum(along, 1 - along) * 6))[side]       # darker at the joints
        shade[~side] *= 0.8
        if name == "Head":
            # the face looks along -Y; the head has ten sides, so u = 0 sits half a side past the +X axis
            for eye in (0.65, 0.75):
                white = ((u - eye) / 0.035) ** 2 + ((along - 0.55) / 0.045) ** 2 < 1
                tile[white] = (0.9, 0.9, 0.88)
                tile[((u - eye) / 0.014) ** 2 + ((along - 0.55) / 0.028) ** 2 < 1] = (0.06, 0.05, 0.05)
                shade[(np.abs(u - eye) < 0.045) & (np.abs(along - 0.64) < 0.016)] *= 0.45
            tile[(np.abs(u - 0.70) < 0.06) & (np.abs(along - 0.24) < 0.016)] = base * 0.45
            tile[side & (along > 0.8)] = base * 0.28                                                   # hair
        atlas[row * step:(row + 1) * step, column * step:(column + 1) * step, :3] = np.clip(tile * shade[..., None], 0, 1)
    return atlas


def atlas_material(name, pixels):
    """A material showing the atlas; the image is packed into the .blend."""
    size = pixels.shape[0]
    image = bpy.data.images.new(name, size, size, alpha=True)
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    bsdf = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs["Roughness"].default_value = 0.8
    texture = nodes.new("ShaderNodeTexImage")
    texture.image = image
    texture.location = (-320, 300)
    material.node_tree.links.new(texture.outputs["Color"], bsdf.inputs["Base Color"])
    nodes.active = texture                                       # Texture Paint picks it up
    return material


def material_image(material):
    if material is None or not material.use_nodes:
        return None
    return next((n.image for n in material.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image), None)


# ---- painting by hand: Texture Paint on a generated model, with mirror
PAINT_ROOTS = ("gla_character", "gla_vehicle", "gla_item", "gla_building", "gla_craft")
_PAINT_SWATCH_ROOTS = ("gla_item", "gla_building", "gla_craft")        # their one shared swatch atlas gets a texture of its own first
PAINT_SIZES = (('512', "512", ""), ('1024', "1024", ""), ('2048', "2048", ""))


def paint_root(obj):
    while obj is not None:
        if any(obj.get(key) is not None for key in PAINT_ROOTS):
            return obj
        obj = obj.parent
    return None


def paint_targets(context):
    """The meshes of the model(s) of the active and selected objects; else the selected meshes."""
    roots = []
    for obj in [context.active_object] + list(context.selected_objects):
        root = paint_root(obj) if obj is not None else None
        if root is not None and root not in roots:
            roots.append(root)
    meshes = []
    for root in roots:
        for obj in [root] + list(root.children_recursive):
            if obj.type == 'MESH' and obj.data.uv_layers and obj not in meshes:
                meshes.append(obj)
    if not meshes:
        meshes = [obj for obj in context.selected_objects if obj.type == 'MESH' and obj.data.uv_layers]
    return meshes, roots


def _face_colours(obj):
    """One colour per polygon from the material's image at the polygon's centre in the texture."""
    image = material_image(obj.active_material)
    mesh = obj.data
    colours = np.full((len(mesh.polygons), 3), 0.5, dtype=np.float32)
    if image is None or not mesh.uv_layers:
        return colours
    width, height = image.size
    pixels = np.empty(width * height * 4, dtype=np.float32)
    image.pixels.foreach_get(pixels)
    pixels = pixels.reshape(height, width, 4)
    uv = np.empty(len(mesh.loops) * 2, dtype=np.float32)
    mesh.uv_layers.active.data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    for poly in mesh.polygons:
        centre = uv[poly.loop_start:poly.loop_start + poly.loop_total].mean(axis=0)
        x = min(max(int(centre[0] * width), 0), width - 1)
        y = min(max(int(centre[1] * height), 0), height - 1)
        colours[poly.index] = pixels[y, x, :3]
    return colours


def _raster_faces(meshes, colours, size):
    """Fill the UV triangles of every polygon with its colour; the border is grown a few pixels against seams."""
    texture = np.full((size, size, 4), 0.5, dtype=np.float32)
    texture[..., 3] = 1.0
    covered = np.zeros((size, size), dtype=bool)
    for obj, face_colours in zip(meshes, colours):
        mesh = obj.data
        mesh.calc_loop_triangles()
        uv = np.empty(len(mesh.loops) * 2, dtype=np.float32)
        mesh.uv_layers.active.data.foreach_get("uv", uv)
        uv = uv.reshape(-1, 2) * size
        for tri in mesh.loop_triangles:
            a, b, c = (uv[i] for i in tri.loops)
            x0, x1 = int(max(min(a[0], b[0], c[0]) - 1, 0)), int(min(max(a[0], b[0], c[0]) + 2, size))
            y0, y1 = int(max(min(a[1], b[1], c[1]) - 1, 0)), int(min(max(a[1], b[1], c[1]) + 2, size))
            if x1 <= x0 or y1 <= y0:
                continue
            det = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
            if abs(det) < 1e-9:
                continue
            xs, ys = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
            w1 = ((b[1] - c[1]) * (xs - c[0]) + (c[0] - b[0]) * (ys - c[1])) / det
            w2 = ((c[1] - a[1]) * (xs - c[0]) + (a[0] - c[0]) * (ys - c[1])) / det
            inside = (w1 >= -0.02) & (w2 >= -0.02) & (1 - w1 - w2 >= -0.02)
            texture[y0:y1, x0:x1, :3][inside] = face_colours[tri.polygon_index]
            covered[y0:y1, x0:x1] |= inside
    for _ in range(3):
        grown = covered.copy()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            shifted = np.roll(covered, (dy, dx), axis=(0, 1))
            source = np.roll(texture, (dy, dx), axis=(0, 1))
            fresh = shifted & ~grown
            texture[fresh] = source[fresh]
            grown |= fresh
        covered = grown
    return texture


def paint_own_texture(context, meshes, name, size):
    """Unwrap the model's meshes into one shared texture of their own and paint the present colours into it."""
    colours = [_face_colours(obj) for obj in meshes]
    bpy.ops.object.select_all(action='DESELECT')
    for obj in meshes:
        obj.select_set(True)
    context.view_layer.objects.active = meshes[0]
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.004)
    bpy.ops.object.mode_set(mode='OBJECT')
    material = atlas_material(name + "_paint", _raster_faces(meshes, colours, size))
    for obj in meshes:
        obj.data.materials.clear()
        obj.data.materials.append(material)
        obj.data.polygons.foreach_set("material_index", [0] * len(obj.data.polygons))
    return material


def paint_prepare(context, size=1024):
    """Gives the model a texture that can be painted; -> (meshes, roots)."""
    meshes, roots = paint_targets(context)
    if not meshes:
        return [], []
    swatch = [root for root in roots if any(root.get(key) is not None for key in _PAINT_SWATCH_ROOTS) and not root.get("gla_painted")]
    if swatch:
        own = [obj for obj in meshes if paint_root(obj) in swatch]
        paint_own_texture(context, own, swatch[0].name, size)
        for root in swatch:
            root["gla_painted"] = True
    for obj in meshes:
        material = obj.active_material
        if material is not None and material.use_nodes:
            node = next((n for n in material.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image), None)
            if node is not None:
                material.node_tree.nodes.active = node               # the slot Texture Paint paints into
    return meshes, roots


class OBJECT_OT_GLAPaintStart(bpy.types.Operator):
    bl_idname = "object.gla_paint_start"
    bl_label = "Paint on the Model"
    bl_description = ("Texture Paint on the selected model with the mirror settings below. Weapons, buildings, ships and aircraft get a "
                      "texture of their own first (the present colours are kept)")
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        if context.object is not None and context.object.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        meshes, _roots = paint_prepare(context, int(context.scene.gla_paint_size))
        if not meshes:
            self.report({'ERROR'}, "Select a generated model (or any mesh with a UV map) first")
            return {'CANCELLED'}
        bpy.ops.object.select_all(action='DESELECT')
        for obj in meshes:
            obj.select_set(True)
        context.view_layer.objects.active = meshes[0]
        bpy.ops.object.mode_set(mode='TEXTURE_PAINT')
        for obj in meshes:
            obj.data.use_paint_mask = True                       # the brush paints only the selected faces once some are selected
        paint = context.tool_settings.image_paint
        scene = context.scene
        paint.use_symmetry_x, paint.use_symmetry_y, paint.use_symmetry_z = scene.gla_paint_mirror_x, scene.gla_paint_mirror_y, scene.gla_paint_mirror_z
        return {'FINISHED'}


class OBJECT_OT_GLAPaintFinish(bpy.types.Operator):
    bl_idname = "object.gla_paint_finish"
    bl_label = "Finish Painting"
    bl_description = "Back to Object mode and keep the painted textures in the .blend (they also go into the exported GLB)"

    def execute(self, context):
        if context.object is not None and context.object.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        packed = 0
        meshes, _roots = paint_targets(context)
        for obj in meshes:
            image = material_image(obj.active_material)
            if image is not None and image.is_dirty:
                image.pack()
                packed += 1
        self.report({'INFO'}, "Painting finished (%d texture(s) kept)" % packed)
        return {'FINISHED'}


def _mirror_partners(meshes, roots, selected, flags):
    """Adds to `selected` ((mesh index, polygon index) pairs) the polygons on the other side of the model for each mirror axis."""
    from mathutils.kdtree import KDTree
    origin = roots[0].matrix_world if roots else meshes[0].matrix_world
    inverse = origin.inverted()
    entries, centres = [], []
    for mi, obj in enumerate(meshes):
        to_local = inverse @ obj.matrix_world
        for poly in obj.data.polygons:
            entries.append((mi, poly.index))
            centres.append(to_local @ poly.center)
    if not centres:
        return selected
    span = max((max(c[i] for c in centres) - min(c[i] for c in centres)) for i in range(3)) or 1.0
    tree = KDTree(len(centres))
    for i, c in enumerate(centres):
        tree.insert(c, i)
    tree.balance()
    lookup = {entry: i for i, entry in enumerate(entries)}
    result = set(selected)
    for axis, on in enumerate(flags):
        if not on:
            continue
        for entry in list(result):
            c = centres[lookup[entry]].copy()
            c[axis] = -c[axis]
            _co, index, dist = tree.find(c)
            if dist <= span * 0.02:
                result.add(entries[index])
    return result


class OBJECT_OT_GLAPaintFill(bpy.types.Operator):
    bl_idname = "object.gla_paint_fill"
    bl_label = "Fill Selected Faces"
    bl_description = ("Fill every selected face with the brush colour in one go (select faces with the face mask in Texture Paint, or in Edit "
                      "mode). The Mirror buttons fill the matching faces on the other side too")
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        scene = context.scene
        if context.object is not None and context.object.mode == 'EDIT':
            bpy.ops.object.mode_set(mode='OBJECT')                # writes the edit selection back to the mesh
        meshes, roots = paint_prepare(context, int(scene.gla_paint_size))
        brush = context.tool_settings.image_paint.brush
        if not meshes or brush is None:
            self.report({'ERROR'}, "Start painting on a model first")
            return {'CANCELLED'}
        selected = {(mi, poly.index) for mi, obj in enumerate(meshes) for poly in obj.data.polygons if poly.select}
        if not selected:
            self.report({'ERROR'}, "No faces selected")
            return {'CANCELLED'}
        flags = (scene.gla_paint_mirror_x, scene.gla_paint_mirror_y, scene.gla_paint_mirror_z)
        selected = _mirror_partners(meshes, roots, selected, flags)
        colour = tuple(brush.color)[:3]
        images = {}
        for mi, obj in enumerate(meshes):
            image = material_image(obj.active_material)
            if image is not None:
                images.setdefault(image, []).append(mi)
        filled = 0
        for image, indices in images.items():
            width, height = image.size
            pixels = np.empty(width * height * 4, dtype=np.float32)
            image.pixels.foreach_get(pixels)
            pixels = pixels.reshape(height, width, 4)
            for mi in indices:
                mesh = meshes[mi].data
                mesh.calc_loop_triangles()
                uv = np.empty(len(mesh.loops) * 2, dtype=np.float32)
                mesh.uv_layers.active.data.foreach_get("uv", uv)
                uv = uv.reshape(-1, 2) * (width, height)
                for tri in mesh.loop_triangles:
                    if (mi, tri.polygon_index) not in selected:
                        continue
                    a, b, c = (uv[i] for i in tri.loops)
                    x0, x1 = int(max(min(a[0], b[0], c[0]) - 1, 0)), int(min(max(a[0], b[0], c[0]) + 2, width))
                    y0, y1 = int(max(min(a[1], b[1], c[1]) - 1, 0)), int(min(max(a[1], b[1], c[1]) + 2, height))
                    det = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
                    if x1 <= x0 or y1 <= y0 or abs(det) < 1e-9:
                        continue
                    xs, ys = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
                    w1 = ((b[1] - c[1]) * (xs - c[0]) + (c[0] - b[0]) * (ys - c[1])) / det
                    w2 = ((c[1] - a[1]) * (xs - c[0]) + (a[0] - c[0]) * (ys - c[1])) / det
                    inside = (w1 >= -0.02) & (w2 >= -0.02) & (1 - w1 - w2 >= -0.02)
                    pixels[y0:y1, x0:x1, :3][inside] = colour
                    filled += 1
            image.pixels.foreach_set(pixels.reshape(-1))
            image.update()
        self.report({'INFO'}, "Filled %d face(s)" % len({e for e in selected}))
        return {'FINISHED'}


def _sym_islands(mesh, uv, loop_vertex):
    """UV islands of one mesh as lists of polygon indices: faces that share a vertex at the same UV position belong together."""
    parent = list(range(len(mesh.polygons)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    seen = {}
    for poly in mesh.polygons:
        for loop in range(poly.loop_start, poly.loop_start + poly.loop_total):
            key = (int(loop_vertex[loop]), round(float(uv[loop][0]), 4), round(float(uv[loop][1]), 4))
            if key in seen:
                parent[find(poly.index)] = find(seen[key])
            else:
                seen[key] = poly.index
    groups = {}
    for poly in mesh.polygons:
        groups.setdefault(find(poly.index), []).append(poly.index)
    return list(groups.values())


def sym_overlap_islands(meshes, origin, flags):
    """Lays the UV island of each mirrored face group exactly over its mirror image (per enabled axis), so one stroke paints both.
    `origin` is the matrix whose axes and centre the mirror uses; -> number of island pairs overlapped."""
    from mathutils.kdtree import KDTree
    inverse = origin.inverted()
    uvs, loop_vertex, islands, faces, face_centres, verts, vert_co = [], [], [], [], [], [], []
    for mi, obj in enumerate(meshes):
        mesh = obj.data
        to_local = inverse @ obj.matrix_world
        uv = np.empty(len(mesh.loops) * 2, dtype=np.float32)
        mesh.uv_layers.active.data.foreach_get("uv", uv)
        uvs.append(uv.reshape(-1, 2))
        lv = np.empty(len(mesh.loops), dtype=np.int32)
        mesh.loops.foreach_get("vertex_index", lv)
        loop_vertex.append(lv)
        for isl in _sym_islands(mesh, uvs[-1], lv):
            islands.append((mi, isl))
        for poly in mesh.polygons:
            faces.append((mi, poly.index))
            face_centres.append(to_local @ poly.center)
        for vert in mesh.vertices:
            verts.append((mi, vert.index))
            vert_co.append(to_local @ vert.co)
    if not faces:
        return 0
    span = max(max(c[i] for c in vert_co) - min(c[i] for c in vert_co) for i in range(3)) or 1.0
    ftree, vtree = KDTree(len(faces)), KDTree(len(verts))
    for i, c in enumerate(face_centres):
        ftree.insert(c, i)
    for i, c in enumerate(vert_co):
        vtree.insert(c, i)
    ftree.balance()
    vtree.balance()
    face_index = {entry: i for i, entry in enumerate(faces)}
    vert_index = {entry: i for i, entry in enumerate(verts)}
    island_of = {}
    for n, (mi, isl) in enumerate(islands):
        for f in isl:
            island_of[(mi, f)] = n
    pairs = 0
    for axis, on in enumerate(flags):
        if not on:
            continue
        done = set()
        for n, (mi, isl) in enumerate(islands):
            if n in done:
                continue
            votes, partner = {}, {}
            for f in isl:
                c = face_centres[face_index[(mi, f)]].copy()
                c[axis] = -c[axis]
                _co, index, dist = ftree.find(c)
                if dist <= span * 0.02:
                    other = faces[index]
                    partner[f] = other
                    votes[island_of[other]] = votes.get(island_of[other], 0) + 1
            if not votes:
                continue
            best = max(votes, key=votes.get)
            if best == n or best in done or votes[best] < 0.9 * len(isl) or len(islands[best][1]) != len(isl):
                continue
            for f, (gm, g) in partner.items():
                if island_of[(gm, g)] != best:
                    continue
                src_mesh, dst_mesh = meshes[mi].data, meshes[gm].data
                src = src_mesh.polygons[f]
                by_vertex = {(mi, int(loop_vertex[mi][l])): l for l in range(src.loop_start, src.loop_start + src.loop_total)}
                dst = dst_mesh.polygons[g]
                for l in range(dst.loop_start, dst.loop_start + dst.loop_total):
                    vi = (gm, int(loop_vertex[gm][l]))
                    c = vert_co[vert_index[vi]].copy()
                    c[axis] = -c[axis]
                    _co, index, dist = vtree.find(c)
                    source_loop = by_vertex.get(verts[index])
                    if source_loop is not None and dist <= span * 0.01:
                        uvs[gm][l] = uvs[mi][source_loop]
            done.update((n, best))
            pairs += 1
    for obj, uv in zip(meshes, uvs):
        obj.data.uv_layers.active.data.foreach_set("uv", uv.reshape(-1))
    return pairs


class OBJECT_OT_GLAUnwrapSymmetric(bpy.types.Operator):
    bl_idname = "object.gla_unwrap_symmetric"
    bl_label = "Unwrap Symmetric"
    bl_description = ("Unwrap the selected meshes (along the seams you marked, or automatically when there are none) and lay the UV islands of "
                      "mirrored parts exactly over each other, so one stroke paints both sides. Uses the Mirror buttons; for your own meshes, "
                      "not for generated characters and vehicles, which have their own atlas layout")
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        scene = context.scene
        previous = context.object.mode if context.object is not None else 'OBJECT'
        if previous != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        meshes = [obj for obj in context.selected_objects if obj.type == 'MESH']
        if not meshes and context.object is not None and context.object.type == 'MESH':
            meshes = [context.object]
        if not meshes:
            self.report({'ERROR'}, "Select the mesh to unwrap first")
            return {'CANCELLED'}
        for obj in meshes:
            if not obj.data.uv_layers:
                obj.data.uv_layers.new(name="UVMap")
        bpy.ops.object.select_all(action='DESELECT')
        for obj in meshes:
            obj.select_set(True)
        context.view_layer.objects.active = meshes[0]
        seams = any(edge.use_seam for obj in meshes for edge in obj.data.edges)
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        if seams:
            bpy.ops.uv.unwrap(method='ANGLE_BASED', margin=0.004)
        else:
            bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.004)
        bpy.ops.object.mode_set(mode='OBJECT')
        flags = (scene.gla_paint_mirror_x, scene.gla_paint_mirror_y, scene.gla_paint_mirror_z)
        pairs = sym_overlap_islands(meshes, meshes[0].matrix_world, flags)
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        try:
            bpy.ops.uv.select_all(action='SELECT')
        except RuntimeError:
            pass
        try:
            bpy.ops.uv.pack_islands(rotate=False, margin=0.004, merge_overlap=True)
        except TypeError:
            bpy.ops.uv.pack_islands(rotate=False, margin=0.004)
        bpy.ops.object.mode_set(mode='OBJECT')
        if previous == 'TEXTURE_PAINT':
            bpy.ops.object.mode_set(mode='TEXTURE_PAINT')
        self.report({'INFO'}, "Unwrapped (%s): %d mirrored pair(s) of islands overlap" % ("seams" if seams else "automatic", pairs))
        return {'FINISHED'}


def _update_paint_mirror(scene, context):
    paint = context.tool_settings.image_paint
    paint.use_symmetry_x, paint.use_symmetry_y, paint.use_symmetry_z = scene.gla_paint_mirror_x, scene.gla_paint_mirror_y, scene.gla_paint_mirror_z


def _draw_paint(layout, scene, context=None):
    box = layout.box()
    box.label(text="Paint by hand", icon='BRUSH_DATA')
    row = box.row(align=True)
    row.label(text="Mirror")
    for axis in "xyz":
        row.prop(scene, "gla_paint_mirror_" + axis, text=axis.upper(), toggle=True)
    box.prop(scene, "gla_paint_size", text="New texture")
    box.operator("object.gla_unwrap_symmetric", icon='UV')
    if context is not None and context.object is not None and context.object.mode == 'TEXTURE_PAINT':
        brush = context.tool_settings.image_paint.brush
        if brush is not None:
            box.prop(brush, "color", text="Colour")
            if hasattr(brush, "size"):
                box.prop(brush, "size")
        box.operator("object.gla_paint_fill", icon='SNAP_FACE')
        box.operator("object.gla_paint_finish", icon='CHECKMARK')
    else:
        box.operator("object.gla_paint_start", icon='TPAINT_HLT')


PAINT_CLASSES = (OBJECT_OT_GLAPaintStart, OBJECT_OT_GLAPaintFinish, OBJECT_OT_GLAPaintFill, OBJECT_OT_GLAUnwrapSymmetric)
PAINT_PROPS = {
    "gla_paint_mirror_x": lambda: bpy.props.BoolProperty(name="Mirror X", default=True, update=_update_paint_mirror,
                                                         description="Paint on the other side too (left-right), across the object's centre"),
    "gla_paint_mirror_y": lambda: bpy.props.BoolProperty(name="Mirror Y", default=False, update=_update_paint_mirror),
    "gla_paint_mirror_z": lambda: bpy.props.BoolProperty(name="Mirror Z", default=False, update=_update_paint_mirror),
    "gla_paint_size": lambda: bpy.props.EnumProperty(name="Texture size", items=PAINT_SIZES, default='1024',
                                                      description="Size of the texture a weapon, building, ship or aircraft gets for painting"),
}
