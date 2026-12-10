"""Ships and aircraft for strategy games: a gunboat, destroyer, cruiser, submarine and landing ship, fighters, bombers and helicopters.

They face -Y and are painted from the item atlas (metal, dark, wood, accent, light); the accent is the owner's colour. A ship stands on z = 0
(its keel is below, down to about -1 m); an aircraft's lowest point is z = 0. Parts that move are child objects with their origin at the pivot:
`Turret` (turns about Z) on ships with a main gun, `Rotor` (spins about Z) on helicopters and `Propeller` (spins about Y) on propeller planes.
"""

import math

import bpy
from bpy.props import EnumProperty, FloatProperty, FloatVectorProperty
from mathutils import Vector

from .items import _box, _item_mesh, _muzzle, _rod

CRAFT_ITEMS = (
    ('PT', "Gunboat", "A small fast boat with a gun forward", 'SHIP', 12.0),
    ('DESTROYER', "Destroyer", "A destroyer with a turret forward, a gun aft and a funnel", 'SHIP', 24.0),
    ('CRUISER', "Cruiser", "A cruiser with a tall bridge, two funnels and three gun turrets", 'SHIP', 34.0),
    ('SUBMARINE', "Submarine", "A cigar hull with a conning tower", 'SHIP', 22.0),
    ('LANDING', "Landing ship", "A boxy ship with a bow door and a stern house", 'SHIP', 28.0),
    ('FIGHTER', "Jet fighter", "A swept-wing jet", 'AIR', 14.0),
    ('PROP', "Propeller fighter", "A straight-wing plane with a propeller", 'AIR', 10.0),
    ('BOMBER', "Bomber", "A big bomber with four engines", 'AIR', 22.0),
    ('SPYPLANE', "Spy plane", "A slender plane with very long wings", 'AIR', 18.0),
    ('GUNSHIP', "Attack helicopter", "A narrow gunship with stub wings", 'AIR', 13.0),
    ('HELICOPTER', "Helicopter", "A bulky helicopter with a tail boom", 'AIR', 12.0),
    ('TRANSPORT', "Transport helicopter", "A long helicopter with a rotor at each end", 'AIR', 17.0),
)
CRAFT_KINDS = tuple(item[0] for item in CRAFT_ITEMS)
CRAFT_SHIPS = tuple(item[0] for item in CRAFT_ITEMS if item[3] == 'SHIP')
CRAFT_AIRCRAFT = tuple(item[0] for item in CRAFT_ITEMS if item[3] == 'AIR')
CRAFT_LENGTH = {item[0]: item[4] for item in CRAFT_ITEMS}


def _craft_plan(outline, z0, z1):
    """A plan outline [(x, y)] counter-clockwise seen from above, extruded from z0 to z1."""
    n = len(outline)
    verts = [Vector((x, y, z)) for z in (z0, z1) for x, y in outline]
    faces = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
    return verts, faces


def _craft_hull(half, length, bow, z0, z1, stern=0.0):
    """A ship's hull in plan: straight sides, a pointed bow at -Y and a stern that may be cut in."""
    y0, y1 = -length / 2, length / 2
    return _craft_plan([(-half, y1), (-half, y0 + bow), (0, y0), (half, y0 + bow), (half, y1)] if not stern else
                 [(-half + stern, y1), (-half, y1 - stern), (-half, y0 + bow), (0, y0), (half, y0 + bow), (half, y1 - stern), (half - stern, y1)], z0, z1)


def _craft_gun(x, y, z, length=2.2, radius=0.14):
    return _rod((x, y - .4, z), (x, y - .4 - length, z), radius)


def craft_pieces(kind):
    """-> ([(mesh, swatch)] of the body, [(name, pivot, [(mesh, swatch)], muzzle or None)] of the parts that move)."""
    B, R = _box, _rod
    if kind == 'PT':
        body = [(_craft_hull(1.5, 12, 4, -.5, 1), 'dark'), (_craft_hull(1.55, 12, 4, 0.7, 1.0), 'accent'), (_craft_plan([(-1.3, 5.9), (-1.3, -3.6), (0, -5.8), (1.3, -3.6), (1.3, 5.9)], 1.0, 1.15), 'metal'),
                (B(-1, 1, 0, 3.6, 1.15, 2.6), 'light'), (B(-1.05, 1.05, -.1, 3.7, 2.6, 2.8), 'accent'), (R((0, 3.2, 2.8), (0, 3.2, 5), .08), 'dark'),
                (B(-.6, .6, 5.9, 6, -.2, .9), 'metal')]
        return body, [("Turret", (0, -2.2, 1.15), [(B(-.7, .7, -.8, .8, 0, .7), 'metal'), (_craft_gun(-.25, -.8, .35, 1.8), 'dark'), (_craft_gun(.25, -.8, .35, 1.8), 'dark')], (0, -2.9, .35))]
    if kind == 'DESTROYER':
        body = [(_craft_hull(2.4, 24, 7, -.8, 2), 'dark'), (_craft_hull(2.45, 24, 7, 1.4, 1.7), 'accent'), (_craft_plan([(-2.2, 11.9), (-2.2, -4.1), (0, -11.8), (2.2, -4.1), (2.2, 11.9)], 2.0, 2.25), 'metal'),
                (B(-1.6, 1.6, -2.5, 3.5, 2.25, 4.6), 'light'), (B(-1.65, 1.65, -2.55, 3.55, 4.6, 4.9), 'accent'), (B(-1.2, 1.2, -4.8, -2.4, 2.25, 5.6), 'light'),
                (R((0, 5.5, 2.25), (0, 5.5, 7), .9, .7, 10), 'dark'), (R((0, 5.5, 6.6), (0, 5.5, 6.9), .95, .95, 10), 'accent'), (R((0, -3.5, 5.6), (0, -3.5, 9.5), .1), 'dark'),
                (B(-.9, .9, -3.6, -3.3, 8.6, 8.8), 'light'), (B(-.8, .8, 8, 9.4, 2.25, 3.1), 'metal'), (R((0, 9.4, 3.1), (0, 9.4 + 1.8, 3.1), .13), 'dark'),
                (B(-1.2, 1.2, 10.2, 11.6, 2.25, 3.2), 'metal')]
        return body, [("Turret", (0, -7.5, 2.25), [(B(-1, 1, -1.1, 1.1, 0, 1), 'metal'), (_craft_gun(-.35, -1.1, .5, 2.8), 'dark'), (_craft_gun(.35, -1.1, .5, 2.8), 'dark')], (0, -4.3, .5))]
    if kind == 'CRUISER':
        body = [(_craft_hull(3.4, 34, 9, -1, 2.6), 'dark'), (_craft_hull(3.45, 34, 9, 1.9, 2.3), 'accent'), (_craft_plan([(-3.2, 16.9), (-3.2, -7.5), (0, -16.8), (3.2, -7.5), (3.2, 16.9)], 2.6, 2.9), 'metal'),
                (B(-2.4, 2.4, -3, 7, 2.9, 5.6), 'light'), (B(-2.45, 2.45, -3.05, 7.05, 5.6, 5.9), 'accent'), (B(-1.7, 1.7, -6.2, -2.5, 2.9, 8), 'light'),
                (B(-1.2, 1.2, -5.4, -3.2, 8, 9.4), 'metal'), (R((0, -4.3, 9.4), (0, -4.3, 13), .1), 'dark'), (B(-1, 1, -4.4, -4.2, 11.6, 11.8), 'light'),
                (R((0, 1.5, 5.9), (0, 1.5, 11), 1.0, .8, 10), 'dark'), (R((0, 4.5, 5.9), (0, 4.5, 10), 1.0, .8, 10), 'dark'),
                (B(-1.3, 1.3, -11.8, -9.4, 2.9, 3.9), 'metal'), (_craft_gun(-.45, -11.8, 3.4, 3.2), 'dark'), (_craft_gun(.45, -11.8, 3.4, 3.2), 'dark'),
                (B(-1.4, 1.4, 11.5, 14, 2.9, 4.1), 'metal'), (_craft_gun(-.5, 11.5, 3.5, -3.0), 'dark'), (_craft_gun(.5, 11.5, 3.5, -3.0), 'dark')]
        return body, [("Turret", (0, -13.5, 2.9), [(B(-1.4, 1.4, -1.4, 1.4, 0, 1.2), 'metal'), (_craft_gun(-.5, -1.4, .6, 3.4), 'dark'), (_craft_gun(.5, -1.4, .6, 3.4), 'dark'), (B(-1.45, 1.45, -1.5, -1.4, .3, .9), 'accent')], (0, -5.2, .6))]
    if kind == 'SUBMARINE':
        z = 1.45
        body = [(R((0, -11, z), (0, -8, z), .5, 1.5, 12), 'dark'), (R((0, -8, z), (0, 7, z), 1.5, 1.5, 12), 'dark'), (R((0, 7, z), (0, 11, z), 1.5, .45, 12), 'dark'),
                (R((0, -8, z + 1.1), (0, 7, z + 1.1), 1.0, 1.0, 12), 'accent'), (B(-.55, .55, -1.5, 2.5, z + 1.2, z + 3.2), 'metal'), (R((0, -.4, z + 3.2), (0, -.4, z + 4.5), .07), 'dark'),
                (B(-2.6, 2.6, 8.4, 9.4, z - .1, z + .1), 'metal'), (B(-.1, .1, 8.4, 9.4, z, z + 1.3), 'metal')]
        return body, []
    if kind == 'LANDING':
        body = [(_craft_hull(3.2, 28, 3, -.5, 2.2), 'dark'), (_craft_hull(3.25, 28, 3, 1.6, 2.0), 'accent'), (_craft_plan([(-2.9, 13.8), (-2.9, -10.2), (2.9, -10.2), (2.9, 13.8)], 1.0, 1.1), 'metal'),
                (B(-3.2, 3.2, -14, -13.6, .5, 3.2), 'metal'), (B(-3.3, -2.9, -13.6, 13.9, 2.2, 3.1), 'light'), (B(2.9, 3.3, -13.6, 13.9, 2.2, 3.1), 'light'),
                (B(-2.7, 2.7, 8, 13.4, 2.2, 6), 'light'), (B(-2.75, 2.75, 7.95, 13.45, 6, 6.3), 'accent'), (R((0, 10, 6.3), (0, 10, 9.5), .8, .6, 10), 'dark'),
                (B(-2.5, 2.5, -13.9, -13.5, 1.1, 3), 'dark')]
        return body, []
    if kind == 'FIGHTER':
        z = 1.2
        body = [(R((0, -7, z), (0, -3, z), .12, .6, 10), 'metal'), (R((0, -3, z), (0, 5, z), .6, .6, 10), 'light'), (R((0, 5, z), (0, 7, z), .6, .4, 10), 'dark'),
                (_craft_plan([(0, -3), (-6, 4), (-6, 5.2), (0, 3.5), (6, 5.2), (6, 4)][::-1], z - .15, z + .1), 'accent'), (B(-.07, .07, 3, 6.9, z + .4, z + 2.8), 'accent'),
                (_craft_plan([(0, 5), (-2.4, 7), (-2.4, 7.7), (0, 6.6), (2.4, 7.7), (2.4, 7)][::-1], z - .1, z + .08), 'metal'), (R((0, -2.6, z + .5), (0, -.8, z + .5), .4, .35, 8), 'dark'),
                (R((0, -.5, 0), (0, -.5, z - .5), .08), 'dark'), (R((-1, 3, 0), (-1, 3, z - .5), .08), 'dark'), (R((1, 3, 0), (1, 3, z - .5), .08), 'dark')]
        return body, []
    if kind == 'PROP':
        z = 1.3
        body = [(R((0, -4, z), (0, 3, z), .65, .6, 10), 'light'), (R((0, 3, z), (0, 5, z), .6, .25, 10), 'light'), (B(-5, 5, -.8, .8, z - .1, z + .12), 'accent'), (B(-.07, .07, 3.2, 5, z + .3, z + 2), 'accent'),
                (B(-1.8, 1.8, 4, 5, z - .05, z + .08), 'metal'), (B(-.4, .4, -.2, 1.6, z + .5, z + 1.1), 'dark'),
                (R((0, -.5, 0), (0, -.5, z - .4), .08), 'dark'), (R((-1.5, -.2, 0), (-1.5, -.2, z - .3), .08), 'dark'), (R((1.5, -.2, 0), (1.5, -.2, z - .3), .08), 'dark')]
        return body, [("Propeller", (0, -4.2, z), [(R((0, 0, 0), (0, -.25, 0), .18, .15, 8), 'dark'), (B(-1.3, 1.3, -.15, 0, -.1, .1), 'metal'), (B(-.1, .1, -.15, 0, -1.3, 1.3), 'metal')], None)]
    if kind == 'BOMBER':
        z = 1.6
        body = [(R((0, -11, z), (0, -6, z), .2, 1.2, 12), 'metal'), (R((0, -6, z), (0, 7, z), 1.2, 1.2, 12), 'light'), (R((0, 7, z), (0, 11, z), 1.2, .35, 12), 'light'),
                (B(-10, 10, -2.4, 1.6, z - .3, z + .25), 'accent'), (B(-.1, .1, 7, 11, z + .5, z + 3.6), 'accent'), (B(-4, 4, 8, 10, z - .1, z + .15), 'metal'), (R((0, -9.2, z + .7), (0, -7.5, z + .7), .5, .4, 8), 'dark')]
        for x in (-7, -3.4, 3.4, 7):
            body += [(R((x, -2.6, z - .1), (x, -.6, z - .1), .5, .5, 8), 'dark'), (R((x, -2.8, z - .1), (x, -2.6, z - .1), .3, .5, 8), 'metal')]
        body += [(R((0, -4, 0), (0, -4, z - .8), .1), 'dark'), (R((-3.4, -1, 0), (-3.4, -1, z - .6), .12), 'dark'), (R((3.4, -1, 0), (3.4, -1, z - .6), .12), 'dark')]
        return body, []
    if kind == 'SPYPLANE':
        z = 1.2
        body = [(R((0, -9, z), (0, -4, z), .1, .55, 10), 'dark'), (R((0, -4, z), (0, 6, z), .55, .55, 10), 'dark'), (R((0, 6, z), (0, 9, z), .55, .2, 10), 'dark'),
                (B(-13, 13, -1.4, 0.2, z, z + .12), 'accent'), (B(-.07, .07, 6, 8.8, z + .3, z + 2.2), 'accent'), (B(-3, 3, 7, 8.2, z, z + .1), 'metal'),
                (R((0, -.5, 0), (0, -.5, z - .4), .08), 'dark'), (R((-3.2, -.5, 0), (-3.2, -.5, z - .2), .06), 'dark'), (R((3.2, -.5, 0), (3.2, -.5, z - .2), .06), 'dark')]
        return body, []
    if kind in ('GUNSHIP', 'HELICOPTER'):
        wide = kind == 'HELICOPTER'
        w, z = (1.3, 1.3) if wide else (.8, .9)
        body = [(R((0, -4.4, z + .1), (0, -3, z + .1), .2, w * .9, 10), 'dark'), (R((0, -3, z + .1), (0, 1.8, z + .1), w * .9, w * .8, 10), 'light'), (R((0, 1.8, z + .1), (0, 7, z + .5), .35, .15, 8), 'light'),
                (B(-.06, .06, 6, 7.2, z + .3, z + 1.7), 'accent'), (B(-w * .5, w * .5, -3.4, -1.4, z + w * .6, z + w * .9), 'accent'), (R((0, 0, z + w * .8), (0, 0, z + w * .8 + .5), .25), 'dark'),
                (B(-1.1, 1.1, -.3, 1, 0, .1), 'dark'), (B(-1.1, -.9, -3, 1, 0, .15), 'dark'), (B(.9, 1.1, -3, 1, 0, .15), 'dark')]
        if not wide:
            body += [(B(-2.2, 2.2, -.6, .6, z + .1, z + .35), 'metal'), (R((-1.9, -.6, z + .2), (-1.9, -1.6, z + .2), .12), 'dark'), (R((1.9, -.6, z + .2), (1.9, -1.6, z + .2), .12), 'dark')]
        top = z + w * .8 + .5
        return body, [("Rotor", (0, 0, top), [(R((0, 0, 0), (0, 0, .12), .3, .25, 8), 'dark'), (B(-5.2, 5.2, -.2, .2, 0, .05), 'metal'), (B(-.2, .2, -5.2, 5.2, 0, .05), 'metal')], None)]
    if kind == 'TRANSPORT':
        z = 1.1
        body = [(R((0, -8.5, z + .4), (0, -7, z + .4), .5, 1.3, 10), 'dark'), (B(-1.3, 1.3, -7, 5.5, z - .9, z + 1.7), 'light'), (B(-1.35, 1.35, -7, 5.5, z + .5, z + .8), 'accent'),
                (B(-.9, .9, 5.5, 7.7, z + .7, z + 2.5), 'light'), (B(-.07, .07, 6.5, 8.4, z + 1.7, z + 3.3), 'accent'), (B(-1.1, -.9, -6, 5, 0, z - .8), 'dark'), (B(.9, 1.1, -6, 5, 0, z - .8), 'dark'),
                (R((0, -5, z + 1.7), (0, -5, z + 2.6), .3), 'dark'), (R((0, 6.3, z + 2.5), (0, 6.3, z + 3.4), .3), 'dark')]
        rot = lambda: [(R((0, 0, 0), (0, 0, .1), .35, .3, 8), 'dark'), (B(-3.6, 3.6, -.17, .17, 0, .05), 'metal'), (B(-.17, .17, -3.6, 3.6, 0, .05), 'metal')]
        return body, [("Rotor", (0, -5, z + 2.6), rot(), None), ("Rotor_Aft", (0, 6.3, z + 3.4), rot(), None)]
    raise ValueError("Unknown craft %r" % kind)


def build_craft(context, kind='DESTROYER', scale=1.0, accent=(0.1, 0.25, 0.6), location=(0, 0, 0)):
    """-> the craft's object, with moving parts as child objects whose origin is the pivot (a muzzle under the part that carries a gun)."""
    pieces, parts = craft_pieces(kind)
    name = kind.title()
    obj = bpy.data.objects.new(name, _item_mesh(name, pieces, scale, accent))
    obj["gla_craft"] = kind
    context.scene.collection.objects.link(obj)
    obj.location = location
    for part_name, pivot, part_pieces, muzzle in parts:
        child = bpy.data.objects.new(part_name, _item_mesh(name + "_" + part_name, part_pieces, scale, accent))
        context.scene.collection.objects.link(child)
        child.parent = obj
        child.location = Vector(pivot) * scale
        if muzzle:
            _muzzle(context, child, muzzle, scale)
    context.view_layer.update()
    return obj


class OBJECT_OT_GLACraft(bpy.types.Operator):
    """Generate a ship or an aircraft at the 3D cursor"""
    bl_idname = "object.gla_craft"
    bl_label = "Generate Ship or Aircraft"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = context.scene
        obj = build_craft(context, s.gla_craft_kind, s.gla_craft_scale, tuple(s.gla_craft_accent), s.cursor.location.copy())
        for other in context.view_layer.objects:
            other.select_set(other == obj)
        context.view_layer.objects.active = obj
        return {'FINISHED'}


def _draw_craft(layout, scene):
    col = layout.column(align=True)
    col.prop(scene, "gla_craft_kind", text="")
    col.prop(scene, "gla_craft_scale")
    col.prop(scene, "gla_craft_accent", text="Owner colour")
    big = layout.row()
    big.scale_y = 1.4
    big.operator("object.gla_craft", icon='MOD_WAVE')
    layout.operator("object.gla_item_export", text="Export Ship or Aircraft", icon='EXPORT')


CRAFT_CLASSES = (OBJECT_OT_GLACraft,)
CRAFT_PROPS = {
    "gla_craft_kind": lambda: EnumProperty(name="Craft", items=[(k, label, text, 'MOD_WAVE' if group == 'SHIP' else 'FORCE_WIND', i)
                                                                 for i, (k, label, text, group, _n) in enumerate(CRAFT_ITEMS)], default='DESTROYER'),
    "gla_craft_scale": lambda: FloatProperty(name="Scale", default=1.0, min=0.1, max=5.0),
    "gla_craft_accent": lambda: FloatVectorProperty(name="Owner colour", subtype='COLOR', size=3, min=0, max=1, default=(0.1, 0.25, 0.6)),
}
