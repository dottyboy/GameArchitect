"""Draw a Vehicle: pictures -- a skeleton from a side view, front and back views, the picture projected onto the model,
and the openings where the background shows through the vehicle."""

import json
import math

import bpy

from .vehicle_skeleton import _add_socket, _add_station


def _picture_data(skel):
    """The side-view picture a skeleton was made from, if its file is still there and the user wants it as the surface."""
    raw = skel.get("gla_picture")
    if not raw or not skel.get("gla_use_picture", True):
        return None
    try:
        info = json.loads(raw)
    except ValueError:
        return None
    return info if bpy.path.abspath(info.get("path", "")) and __import__("os").path.exists(bpy.path.abspath(info["path"])) else None


def _openings(path):
    """-> a (rows, columns) boolean array of the picture (row 0 at the top): True where the background shows through the vehicle
    (a gap in a roll cage, an open side), not where the background lies around it. Only clear background counts."""
    import numpy as np
    img = bpy.data.images.load(path, check_existing=False)
    try:
        w, h = img.size
        px = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
    finally:
        bpy.data.images.remove(img)
    px = px.reshape(h, w, 4)[::-1]
    rgb, alpha = px[..., :3], px[..., 3]
    if alpha.min() < 0.9:
        bg = alpha <= 0.5
    else:
        strip = max(2, int(0.02 * w))
        left = np.median(rgb[:, :strip], axis=1)
        right = np.median(rgb[:, w - strip:], axis=1)
        t = np.linspace(0.0, 1.0, w)[None, :, None]
        bg = np.abs(rgb - (left[:, None, :] * (1 - t) + right[:, None, :] * t)).max(axis=2) < 0.07
    outside = np.zeros_like(bg)
    outside[0], outside[-1], outside[:, 0], outside[:, -1] = bg[0], bg[-1], bg[:, 0], bg[:, -1]
    for _ in range(3000):                                          # the background connected to the edge of the picture
        grown = outside.copy()
        grown[1:] |= outside[:-1]
        grown[:-1] |= outside[1:]
        grown[:, 1:] |= outside[:, :-1]
        grown[:, :-1] |= outside[:, 1:]
        grown &= bg
        if (grown == outside).all():
            break
        outside = grown
    holes = bg & ~outside
    for _ in range(2):                                             # specks are not openings
        holes = holes.copy()
        keep = holes.copy()
        keep[1:] &= holes[:-1]
        keep[:-1] &= holes[1:]
        keep[:, 1:] &= holes[:, :-1]
        keep[:, :-1] &= holes[:, 1:]
        holes = keep
    for _ in range(2):
        grown = holes.copy()
        grown[1:] |= holes[:-1]
        grown[:-1] |= holes[1:]
        grown[:, 1:] |= holes[:, :-1]
        grown[:, :-1] |= holes[:, 1:]
        holes = grown
    return holes


def _end_data(skel, which):
    raw = skel.get("gla_front" if which == 'FRONT' else "gla_back")
    if not raw:
        return None
    try:
        info = json.loads(raw)
    except ValueError:
        return None
    return info if __import__("os").path.exists(bpy.path.abspath(info.get("path", ""))) else None


def picture_uv(info, p):
    """The picture's (u, v) for the point p (skeleton coordinates): the side view projected along X."""
    col = (info['c0'] + (p.y + info['length'] / 2) / info['metre']) if not info['flip'] else (info['c0'] + info['mw'] - 1 - (p.y + info['length'] / 2) / info['metre'])
    row = info['r0'] + (info['mh'] - 1) - p.z / info['metre']
    return (col + 0.5) / info['w'], 1.0 - (row + 0.5) / info['h']


def _picture_material(info):
    path = bpy.path.abspath(info["path"])
    name = "GLA_Picture_" + __import__("os").path.basename(path)
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    bsdf = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
    tex = tree.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(path, check_existing=True)
    tex.image.pack()
    tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.55
    return mat


def _read_silhouette(path):
    """-> (mask, rgb, c0, r0, w, h) of the vehicle in a picture, cropped to its box (row 0 at the top); None if there is nothing."""
    import numpy as np
    img = bpy.data.images.load(path, check_existing=False)
    try:
        w, h = img.size
        px = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
    finally:
        bpy.data.images.remove(img)
    px = px.reshape(h, w, 4)[::-1]                                   # row 0 at the top now
    rgb, alpha = px[..., :3], px[..., 3]
    if alpha.min() < 0.9:
        mask = alpha > 0.5
    else:
        strip = max(2, int(0.02 * w))                                 # the background, row by row, from the left and right edges
        left = np.median(rgb[:, :strip], axis=1)
        right = np.median(rgb[:, w - strip:], axis=1)
        t = np.linspace(0.0, 1.0, w)[None, :, None]
        reference = left[:, None, :] * (1 - t) + right[:, None, :] * t
        mask = np.abs(rgb - reference).max(axis=2) > 0.2
        k = max(3, int(0.02 * h))                                     # thin horizontal lines (a ground shadow) are not the vehicle
        run = np.cumsum(np.vstack([np.zeros((1, w)), mask]), axis=0)
        full = (run[k:] - run[:-k]) == k                             # every window of k rows that is all vehicle
        opened = np.zeros_like(mask)
        for i in range(k):
            opened[i:i + full.shape[0]] |= full
        mask = mask & opened
    rows, cols = np.where(mask)
    if len(rows) < 100:
        return None
    # drop specks: keep the columns and rows that hold a real share of the silhouette
    col_n, row_n = mask.sum(axis=0), mask.sum(axis=1)
    c_ok = np.where(col_n >= max(2, 0.01 * h))[0]
    r_ok = np.where(row_n >= max(2, 0.01 * w))[0]
    c0, c1, r0, r1 = c_ok.min(), c_ok.max(), r_ok.min(), r_ok.max()
    return mask[r0:r1 + 1, c0:c1 + 1], rgb[r0:r1 + 1, c0:c1 + 1], int(c0), int(r0), int(w), int(h)


def skeleton_from_image(context, path, length=4.5, width=1.8, count=12, flip=False, location=(0, 0, 0)):
    """A skeleton from a side view: the silhouette gives the stations, dark round feet at the bottom give the wheels.
    The picture needs a plain background (or transparency). The front is on the left unless `flip`."""
    import numpy as np
    seen = _read_silhouette(path)
    if seen is None:
        return None
    mask, rgb, c0, r0, w, h = seen
    mh, mw = mask.shape
    metre = length / mw
    tops = np.array([np.argmax(mask[:, x]) if mask[:, x].any() else mh for x in range(mw)], dtype=float)
    bots = np.array([mh - 1 - np.argmax(mask[::-1, x]) if mask[:, x].any() else 0 for x in range(mw)], dtype=float)
    up = (mh - 1 - bots) * metre                                     # height of the lowest point above the ground
    clearance = float(np.percentile(up, 60))
    ground = np.maximum(up, clearance)
    if flip:
        tops, ground, up = tops[::-1], ground[::-1], up[::-1]
    roof = (mh - 1 - tops) * metre
    count = max(3, min(40, count))
    stations = []
    hh_max = max(1e-3, max((roof[i] - ground[i]) / 2 for i in range(mw)))
    for k in range(count):
        a = int(round((mw - 1) * k / (count - 1)))
        lo, hi = max(0, a - mw // (count * 4)), min(mw, a + mw // (count * 4) + 1)
        top, bottom = float(roof[lo:hi].mean()), float(ground[lo:hi].mean())
        hh = max(0.03, (top - bottom) / 2)
        stations.append((-length / 2 + length * k / (count - 1), (top + bottom) / 2, width / 2 * (0.55 + 0.45 * min(1.0, hh / hh_max)), hh))
    # wheels: runs of columns whose lowest point sits well below the body
    wheels, x = [], 0
    level = clearance * 0.6                                           # wheel columns reach well below the body
    low = up < level if clearance > 0.01 * length else np.zeros(mw, dtype=bool)
    while x < mw:
        if low[x]:
            e = x
            while e + 1 < mw and low[e + 1]:
                e += 1
            if (e - x + 1) * metre > 0.04 * length:
                h0 = max(0.02, level)                                   # the run is the chord of the wheel at this height
                r = (((e - x + 1) * metre / 2) ** 2 + h0 * h0) / (2 * h0)
                r = min(max(r, 0.1), 0.6 * (hh_max * 2 + clearance))
                wheels.append((-length / 2 + (x + e) / 2 * metre, r))
            x = e + 1
        else:
            x += 1
    colour = np.median(rgb[mask], axis=0)
    root = bpy.data.objects.new("Skeleton", None)
    root.empty_display_type = 'PLAIN_AXES'
    root.empty_display_size = 0.5
    root["gla_skel"] = "PICTURE"
    root["gla_colour"] = [float(c) for c in colour]
    root["gla_picture"] = json.dumps({'path': path, 'c0': int(c0), 'r0': int(r0), 'mw': int(mw), 'mh': int(mh), 'w': int(w), 'h': int(h),
                                      'metre': float(metre), 'length': float(length), 'flip': bool(flip)})
    context.scene.collection.objects.link(root)
    root.location = location
    for y, zc, hw, hh in stations:
        _add_station(context, root, y, 0.0, zc, hw, hh, 3.2)
    for y, r in wheels[:6]:
        _add_socket(context, root, 'WHEEL', (width / 2 * 0.95, y if not flip else -y, r), r)
    context.view_layer.update()
    return root


def skeleton_add_view(context, root, path, which='FRONT'):
    """A front (or back) picture for a skeleton made from a side view. The front gives the real width of every station and
    the wheel positions; both are projected onto the nose / tail of the body. -> True, or False if no vehicle is in the picture."""
    import numpy as np
    side = json.loads(root.get("gla_picture") or "{}")
    if not side:
        raise ValueError("this skeleton was not made from a picture")
    seen = _read_silhouette(path)
    if seen is None:
        return False
    mask, _rgb, c0, r0, w, h = seen
    mh, mw = mask.shape
    metre = side['mh'] * side['metre'] / mh                         # the same height as the side view, so the same scale
    ext = np.full((mh, 2), -1.0)
    for r in range(mh):
        cols = np.where(mask[r])[0]
        if len(cols):
            ext[r] = (cols.min(), cols.max())
    mid = float(np.median([(a + b) / 2 for a, b in ext if a >= 0]))
    if which == 'FRONT':
        def half(z0, z1):
            rows = [int(round((mh - 1) - z / metre)) for z in (z0, z1)]
            lo, hi = max(0, min(rows)), min(mh - 1, max(rows))
            widths = [(ext[r][1] - ext[r][0] + 1) / 2 * metre for r in range(lo, hi + 1) if ext[r][0] >= 0]
            return max(widths) if widths else None
        for obj in root.children:
            if obj.get("gla_station") is not None:
                hw = half(obj.location.z - 0.3 * abs(obj.scale.z), obj.location.z + 0.9 * abs(obj.scale.z))
                if hw:
                    obj.scale.x = max(0.05, hw)
            elif obj.get("gla_socket") == 'WHEEL':
                hw = half(obj.empty_display_size * 0.6, obj.empty_display_size * 1.4)
                if hw:
                    obj.location.x = math.copysign(max(0.05, hw - 0.4 * obj.empty_display_size), obj.location.x or 1.0)
    root["gla_front" if which == 'FRONT' else "gla_back"] = json.dumps({
        'path': path, 'c0': c0, 'r0': r0, 'mw': int(mw), 'mh': int(mh), 'w': w, 'h': h, 'metre': float(metre), 'mid': mid})
    context.view_layer.update()
    return True


def picture_uv_end(info, p, back):
    """The (u, v) of a front or back picture for the point p: projected along Y; a back view is seen mirrored."""
    col = info['c0'] + info['mid'] + (-p.x if back else p.x) / info['metre']
    row = info['r0'] + (info['mh'] - 1) - p.z / info['metre']
    return (col + 0.5) / info['w'], 1.0 - (row + 0.5) / info['h']
