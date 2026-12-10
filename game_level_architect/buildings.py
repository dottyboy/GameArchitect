"""Buildings for strategy games: a construction yard, power plants, a refinery, barracks, a war factory, a radar dome, silos, bunkers,
gun and tesla towers, a repair pad, a tech centre, houses and more. Each stands on a footprint of whole cells (a cell is 4 m), faces -Y,
and is painted from the same small atlas as the items (metal, dark, wood, accent, light); the accent is the owner's colour.

A building with a part that turns (the gun tower) has a child object Head with its origin at the pivot, like a turret.
"""

import math

import bpy
from bpy.props import EnumProperty, FloatProperty, FloatVectorProperty
from mathutils import Vector

from .items import _box, _item_mesh, _muzzle, _rod

BUILDING_CELL = 4.0
# key, label, description, footprint in cells (across X, along Y)
BUILDING_ITEMS = (
    ('YARD', "Construction yard", "The main building: a hall with a crane", (3, 3)),
    ('POWER', "Power plant", "Two cooling towers", (2, 2)),
    ('POWER2', "Advanced power plant", "Four cooling towers round a reactor", (3, 3)),
    ('REFINERY', "Refinery", "A hall, storage tanks and a dock for the harvester", (3, 3)),
    ('BARRACKS', "Barracks", "A long hall with a gable roof and a flag", (2, 2)),
    ('TENT', "Tent barracks", "A big tent with poles", (2, 2)),
    ('FACTORY', "War factory", "A wide hall with a vehicle door and a sawtooth roof", (3, 2)),
    ('RADAR', "Radar dome", "A dome with a dish", (2, 2)),
    ('SILO', "Silo", "Two storage cylinders", (1, 1)),
    ('PILLBOX', "Pillbox", "A low bunker with a firing slit", (1, 1)),
    ('BUNKER', "Camouflaged pillbox", "A lower, rounder bunker", (1, 1)),
    ('GUNTOWER', "Gun tower", "A turret that turns (the Head object)", (1, 1)),
    ('FLAMETOWER', "Flame tower", "A tower with a nozzle and a fuel tank", (1, 1)),
    ('TESLA', "Tesla tower", "A coil with rings", (1, 2)),
    ('TECH', "Tech centre", "Two stacked blocks with antennas", (2, 2)),
    ('TECH2', "Advanced tech centre", "A block with a dome and a tall mast", (2, 2)),
    ('REPAIR', "Repair pad", "A flat pad with posts and a crane", (3, 3)),
    ('SHIPYARD', "Shipyard", "A hall with a dock door and cranes", (3, 3)),
    ('GAPGEN', "Gap generator", "A mast with discs", (1, 2)),
    ('HOUSE', "House", "A small house with a gable roof", (2, 2)),
    ('HOUSE2', "Long house", "A long low house", (2, 1)),
    ('SHOP', "Shop", "A flat-roofed shop with an awning", (2, 1)),
    ('AIRFIELD', "Airfield", "A runway with a hangar and a control tower", (3, 2)),
    ('AAGUN', "Anti-aircraft gun", "Twin barrels pointing up, on a turning Head", (1, 2)),
    ('BARREL', "Barrel", "An explosive barrel", (1, 1)),
    ('BIOLAB', "Bio lab", "A research hall with tanks", (2, 2)),
    ('COMMAND', "Forward command", "A bunker hall with antennas", (2, 2)),
    ('HELIPAD', "Helipad", "A pad with an H and corner lights", (2, 2)),
    ('IRON', "Iron curtain", "A dome building with a glowing core", (2, 2)),
    ('KENNEL', "Kennel", "A small hut for dogs", (1, 1)),
    ('MISSILE', "Missile silo", "A pad with a silo hatch and a missile", (2, 1)),
    ('CHRONO', "Chronosphere", "A ring of pylons round a core", (2, 2)),
    ('SAMSITE', "Anti-aircraft missile site", "A rack of angled missile tubes", (2, 1)),
    ('SUBPEN', "Submarine pen", "A big hall with a dock door", (3, 3)),
    ('HOSPITAL', "Hospital", "A white building with a cross", (2, 2)),
    ('COMMS', "Communications centre", "A big hall with a dish and masts", (3, 2)),
    ('HUT', "Hut", "A small hut", (1, 1)),
    ('SHED', "Shed", "A small flat-roofed shed", (1, 1)),
)
FOOTPRINT = {key: size for key, _label, _text, size in BUILDING_ITEMS}
GUN_PIVOT = (0.0, 0.0, 1.5)


def _building_gable(x0, x1, y0, y1, z0, z1):
    """A roof with its ridge along Y: eaves at z0 on the long sides, the ridge at z1."""
    xm = (x0 + x1) / 2
    verts = [Vector(v) for v in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (xm, y0, z1), (xm, y1, z1))]
    faces = [(0, 3, 2, 1), (0, 1, 4), (2, 3, 5), (1, 2, 5, 4), (3, 0, 4, 5)]
    return verts, faces


def _building_dome(cx, cy, z0, r, rings=4, sides=14):
    """Stacked rings that round off to a cap, as rod pieces: [(mesh)]."""
    out = []
    for k in range(rings):
        a0, a1 = math.pi / 2 * k / rings, math.pi / 2 * (k + 1) / rings
        out.append(_rod((cx, cy, z0 + r * math.sin(a0)), (cx, cy, z0 + r * math.sin(a1)), r * math.cos(a0), max(r * math.cos(a1), 0.02), sides))
    return out


def building_pieces(kind, w=None, d=None):
    """-> [(mesh, swatch)]: sizes in metres, the footprint centred on the origin, the ground at z = 0."""
    B, R = _box, _rod
    cw, cd = FOOTPRINT[kind]
    W, D = (w or cw) * BUILDING_CELL, (d or cd) * BUILDING_CELL
    hx, hy = W / 2, D / 2
    slab = [(B(-hx, hx, -hy, hy, 0, .25), 'light')]
    if kind == 'YARD':
        return slab + [(B(-5.2, 5.2, -1, 5.2, .25, 5), 'light'), (B(-5.3, 5.3, -1.1, 5.3, 5, 5.4), 'accent'), (B(-4, 4, -5.2, -1, .25, 3), 'metal'),
                       (B(-1.5, 1.5, -5.25, -5.2, .25, 2.4), 'dark'), (B(-4.2, 4.2, -5.3, -5.2, 3, 3.3), 'accent'),
                       (R((-4, 3, 5.4), (-4, 3, 10), .35, .2), 'dark'), (B(-4.2, 2.5, 2.8, 3.2, 9.6, 10), 'accent'), (R((2.4, 3, 9.8), (2.4, 3, 7.2), .06), 'dark'),
                       (R((3.5, 3.5, 5.4), (3.5, 3.5, 8), .6), 'metal'), (B(.5, 2.5, 0, 2, 5.4, 6.2), 'dark')]
    if kind == 'POWER':
        out = slab + [(B(-3.5, 3.5, -1, 3.5, .25, 3), 'light'), (R((-3, -2.5, .6), (3, -2.5, .6), .3), 'dark'), (B(2.5, 3.5, -3.5, -2, .25, 1.5), 'metal'),
                      (B(-3.6, 3.6, -1.1, 3.6, 3, 3.3), 'accent')]
        for x in (-2.0, 2.0):
            out += [(R((x, 1.8, 3.3), (x, 1.8, 7), 1.7, 1.15, 14), 'light'), (R((x, 1.8, 5), (x, 1.8, 5.5), 1.45, 1.4, 14), 'accent'), (R((x, 1.8, 7), (x, 1.8, 7.15), 1.15, 1.2, 14), 'dark')]
        return out
    if kind == 'POWER2':
        out = slab + [(B(-5.5, 5.5, -1.5, 1.5, .25, 3), 'light'), (B(-5.6, 5.6, -1.6, 1.6, 3, 3.3), 'accent'), (B(-5, 5, -5.2, -2.5, .25, 1.4), 'metal')]
        for x, y in ((-3.6, 3.8), (3.6, 3.8), (-3.6, -3.8), (3.6, -3.8)):
            out += [(R((x, y, .25), (x, y, 6.5), 2.0, 1.3, 14), 'light'), (R((x, y, 4.2), (x, y, 4.8), 1.65, 1.6, 14), 'accent')]
        return out + [(m, 'metal') for m in _building_dome(0, 0, 3.3, 1.7)]
    if kind == 'REFINERY':
        out = slab + [(B(-5.5, 1.5, -.5, 5.5, .25, 5), 'light'), (B(-5.6, 1.6, -.6, 5.6, 5, 5.3), 'accent'), (B(-5.5, -1.5, -5.5, -.5, .25, .5), 'dark'),
                      (B(-5.5, -5.3, -5.5, -.5, .25, 2), 'metal'), (B(-1.7, -1.5, -5.5, -.5, .25, 2), 'metal'),
                      (R((-3.5, 3, 5.3), (-3.5, 3, 8.5), .6), 'metal'), (R((1.5, 1.5, 1.2), (4, 1.5, 1.2), .3), 'dark')]
        for y in (-.4, 3.8):
            out += [(R((4.0, y, .25), (4.0, y, 6), 1.8, 1.6, 14), 'light'), (R((4.0, y, 3.2), (4.0, y, 3.8), 1.85, 1.85, 14), 'accent'), (R((4.0, y, 6), (4.0, y, 6.3), 1.6, .5, 14), 'metal')]
        return out
    if kind == 'BARRACKS':
        return slab + [(B(-3.2, 3.2, -3.4, 3.4, .25, 2.2), 'light'), (_building_gable(-3.5, 3.5, -3.7, 3.7, 2.2, 4), 'accent'), (B(-.9, .9, -3.45, -3.4, .25, 1.8), 'dark'),
                       (R((3.5, -3.5, .25), (3.5, -3.5, 5), .08), 'metal'), (B(3.5, 3.5 + .05, -3.5, -2.3, 4, 4.8), 'accent')]
    if kind == 'TENT':
        return slab + [(_building_gable(-3.4, 3.4, -3.4, 3.4, .25, 3.6), 'wood'), (B(-.8, .8, -3.45, -3.4, .25, 2), 'dark'), (R((-3.4, -3.4, .25), (-3.4, -3.4, 1.2), .08), 'metal'),
                       (R((3.4, -3.4, .25), (3.4, -3.4, 1.2), .08), 'metal'), (B(-1.2, 1.2, -3.5, -3.4, 3.4, 3.7), 'accent')]
    if kind == 'FACTORY':
        out = slab + [(B(-5.5, 5.5, -2.5, 3.5, .25, 3.8), 'light'), (B(-3.5, 3.5, -2.6, -2.5, .25, 3), 'dark'), (B(-4, 4, -3.8, -2.5, .25, .35), 'metal'),
                      (B(-5.6, 5.6, -2.6, -2.4, 3.8, 4.1), 'accent'), (R((4.5, 2.5, 4.1), (4.5, 2.5, 7.5), .3), 'dark'), (B(2.5, 4.7, 2.3, 2.7, 7.2, 7.6), 'accent')]
        for k in range(3):
            y = -1.5 + k * 1.7
            out.append((_building_gable(-5.4, 5.4, y, y + 1.6, 4.1, 4.9), 'metal'))
        return out
    if kind == 'RADAR':
        out = slab + [(B(-3, 3, -3, 3, .25, 2.2), 'light'), (B(-3.1, 3.1, -3.1, 3.1, 2.2, 2.5), 'accent')]
        out += [(m, 'metal') for m in _building_dome(0, 0, 2.5, 2.6, 4, 16)]
        return out + [(R((0, 0, 5.1), (0, 0, 6.2), .12), 'dark'), (R((0, .5, 6.2), (0, -.3, 6.2), 1.1, .9, 16), 'light')]
    if kind == 'SILO':
        out = slab + [(B(-1.8, 1.8, -.2, .2, .25, .5), 'metal')]
        for x in (-.95, .95):
            out += [(R((x, 0, .25), (x, 0, 3.2), .9, .9, 12), 'light'), (R((x, 0, 2.6), (x, 0, 3), .95, .95, 12), 'accent'), (R((x, 0, 3.2), (x, 0, 3.5), .9, .35, 12), 'metal')]
        return out
    if kind == 'PILLBOX':
        return slab + [(B(-1.8, 1.8, -1.8, 1.8, .25, 1.4), 'metal'), (B(-1, 1, -1.85, -1.8, .8, 1.1), 'dark'), (B(-2, 2, -2, 2, 1.4, 1.7), 'accent')]
    if kind == 'BUNKER':
        out = slab + [(B(-1.6, 1.6, -1.6, 1.6, .25, .9), 'wood'), (B(-1, 1, -1.65, -1.6, .45, .75), 'dark')]
        return out + [(m, 'wood') for m in _building_dome(0, 0, .9, 1.7, 3, 12)]
    if kind == 'GUNTOWER':
        return slab + [(R((0, 0, .25), (0, 0, 1.2), 1.6, 1.2, 12), 'metal'), (R((0, 0, .5), (0, 0, .8), 1.5, 1.5, 12), 'accent'), (R((0, 0, 1.2), (0, 0, GUN_PIVOT[2] - .3), .6, sides=12), 'dark')]
    if kind == 'FLAMETOWER':
        return slab + [(R((0, 0, .25), (0, 0, 2.6), 1.0, .75, 10), 'metal'), (R((0, 0, 1.4), (0, 0, 1.7), 1.05, 1.05, 10), 'accent'),
                       (R((0, -.7, 2.9), (0, -1.9, 2.9), .3, .45, 8), 'dark'), (B(-.7, .7, -.7, .9, 2.6, 3.4), 'metal'), (R((.9, .9, .25), (.9, .9, 1.6), .45, sides=10), 'accent')]
    if kind == 'TESLA':
        out = slab + [(B(-1.6, 1.6, -1.6, 1.6, .25, 1.0), 'metal'), (B(-1.2, 1.2, -1.2, 1.2, 1.0, 1.3), 'accent'), (R((0, 0, 1.3), (0, 0, 6), .6, .35, 10), 'light'),
                      (R((0, 0, 6), (0, 0, 6.5), .9, .5, 10), 'accent'), (B(-1.3, 1.3, 2.4, 3.4, .25, 1.0), 'dark')]
        for z in (2.2, 3.4, 4.6):
            out.append((R((0, 0, z), (0, 0, z + .25), 1.0, 1.0, 12), 'accent'))
        return out
    if kind == 'TECH':
        return slab + [(B(-3.4, 3.4, -3.2, 3.2, .25, 3.2), 'light'), (B(-3.5, 3.5, -3.3, 3.3, 3.2, 3.5), 'accent'), (B(-2, 2, -2, 2, 3.5, 4.8), 'metal'),
                       (R((1.5, 1.5, 4.8), (1.5, 1.5, 7.5), .1), 'dark'), (R((-1.5, -1, 4.8), (-1.5, -1, 6.5), .1), 'dark'), (B(-1, 1, -3.25, -3.2, .25, 2), 'dark'),
                       (R((2.6, -2.4, 3.5), (2.6, -2.4, 4.4), .6, .4, 8), 'metal')]
    if kind == 'TECH2':
        out = slab + [(B(-3.3, 3.3, -3.3, 3.3, .25, 2.8), 'light'), (B(-3.4, 3.4, -3.4, 3.4, 2.8, 3.1), 'accent'), (B(-1, 1, -3.35, -3.3, .25, 2), 'dark'),
                      (R((2.2, 2.2, 3.1), (2.2, 2.2, 9), .14), 'dark'), (R((2.2, 2.2, 6), (2.2, 2.2, 6.3), .8, .8, 10), 'accent')]
        return out + [(m, 'metal') for m in _building_dome(-.6, 0, 3.1, 2.2, 4, 14)]
    if kind == 'REPAIR':
        out = [(B(-5.5, 5.5, -5.5, 5.5, 0, .2), 'metal'), (B(-4.6, 4.6, -4.6, 4.6, .2, .24), 'dark'), (B(-4.4, 4.4, -4.4, 4.4, .24, .28), 'accent')]
        for x in (-5, 5):
            for y in (-5, 5):
                out += [(R((x, y, .2), (x, y, 2.4), .22), 'light'), (R((x, y, 2.4), (x, y, 2.6), .35, .35, 8), 'accent')]
        return out + [(B(-5.2, 5.2, 4.8, 5.2, 2.4, 2.7), 'metal')]
    if kind == 'SHIPYARD':
        out = slab + [(B(-5.5, 5.5, -.5, 5.5, .25, 4), 'light'), (B(-5.6, 5.6, -.6, 5.6, 4, 4.3), 'accent'), (B(-3.5, 3.5, -.55, -.5, .25, 3.2), 'dark'), (B(-5.5, 5.5, -5.5, -.5, 0, .35), 'metal')]
        for x in (-4.5, 4.5):
            out += [(R((x, -2.5, .35), (x, -2.5, 6), .3, .2), 'dark'), (B(x - .3, x + .3, -2.5, 1, 5.6, 6), 'accent')]
        return out
    if kind == 'GAPGEN':
        out = slab + [(B(-1.4, 1.4, -2, 2, .25, 1.0), 'metal'), (R((0, 0, 1.0), (0, 0, 7), .3, .2), 'light')]
        for k, z in enumerate((3.0, 4.6, 6.2)):
            out.append((R((0, 0, z), (0, 0, z + .2), 1.4 - k * .35, 1.4 - k * .35, 12), 'accent'))
        return out
    if kind == 'HOUSE':
        return slab + [(B(-3.2, 3.2, -3, 3, .25, 2.4), 'light'), (_building_gable(-3.5, 3.5, -3.3, 3.3, 2.4, 4), 'wood'), (B(-.6, .6, -3.05, -3, .25, 1.8), 'dark'),
                       (B(-2.4, -1.2, -3.05, -3, 1, 1.9), 'dark'), (B(1.2, 2.4, -3.05, -3, 1, 1.9), 'dark'), (R((2, 1, 4), (2, 1, 5.2), .45, .4, 8), 'metal')]
    if kind == 'HOUSE2':
        return slab + [(B(-3.4, 3.4, -1.4, 1.4, .25, 2), 'light'), (_building_gable(-3.6, 3.6, -1.7, 1.7, 2, 3.3), 'wood'), (B(-.5, .5, -1.45, -1.4, .25, 1.7), 'dark'),
                       (B(1.2, 2.4, -1.45, -1.4, .9, 1.7), 'dark')]
    if kind == 'SHOP':
        return slab + [(B(-3.4, 3.4, -1.5, 1.5, .25, 2.6), 'light'), (B(-3.5, 3.5, -1.6, 1.6, 2.6, 2.9), 'metal'), (B(-3.4, 3.4, -1.95, -1.5, 2.2, 2.4), 'accent'),
                       (B(-2.4, 2.4, -1.55, -1.5, .6, 1.9), 'dark')]
    if kind == 'AIRFIELD':
        out = slab + [(B(-5.5, 5.5, 1.2, 3.8, .25, .3), 'dark'), (B(-5.4, 5.4, -.1, .1, .3, .33), 'accent'), (B(-5.5, -1.5, -3.8, 0, .25, 3.4), 'light'),
                      (B(-5.6, -1.4, -3.9, .1, 3.4, 3.7), 'accent'), (B(-5, -2, -3.85, -3.8, .25, 2.6), 'dark'), (B(3, 4.4, -3.4, -2, .25, 5.6), 'light'), (B(2.7, 4.7, -3.7, -1.7, 5.6, 6.6), 'metal'),
                      (R((4, -2.7, 6.6), (4, -2.7, 8), .08), 'dark')]
        for x in (-4.5, -1.5, 1.5, 4.5):
            out.append((B(x - .5, x + .5, 2.35, 2.65, .3, .34), 'light'))
        return out
    if kind == 'AAGUN':
        return slab + [(R((0, 0, .25), (0, 0, 1.0), 1.5, 1.0, 12), 'metal'), (R((0, 0, .5), (0, 0, .75), 1.45, 1.45, 12), 'accent'), (R((0, 0, 1.0), (0, 0, GUN_PIVOT[2] - .3), .5, sides=10), 'dark')]
    if kind == 'BARREL':
        return [(R((0, 0, 0), (0, 0, 1.3), .7, .7, 12), 'accent'), (R((0, 0, .3), (0, 0, .4), .74, .74, 12), 'dark'), (R((0, 0, .9), (0, 0, 1.0), .74, .74, 12), 'dark'), (R((0, 0, 1.3), (0, 0, 1.36), .5, .5, 12), 'metal')]
    if kind == 'BIOLAB':
        out = slab + [(B(-3.4, 3.4, -3.2, 2, .25, 3), 'light'), (B(-3.5, 3.5, -3.3, 2.1, 3, 3.3), 'accent'), (B(-1, 1, -3.25, -3.2, .25, 2.2), 'dark')]
        for x in (-2, 0, 2):
            out += [(R((x, 3, .25), (x, 3, 3.4), .8, .8, 10), 'metal'), (R((x, 3, 3.4), (x, 3, 3.7), .8, .3, 10), 'dark'), (R((x, 3, 1.4), (x, 3, 2), .85, .85, 10), 'accent')]
        return out
    if kind == 'COMMAND':
        return slab + [(B(-3.6, 3.6, -3.4, 3.4, .25, 2.4), 'metal'), (B(-3.7, 3.7, -3.5, 3.5, 2.4, 2.7), 'accent'), (B(-1.2, 1.2, -3.45, -3.4, .25, 1.8), 'dark'),
                       (R((2.4, 2.4, 2.7), (2.4, 2.4, 6.5), .1), 'dark'), (R((-2.4, 2.4, 2.7), (-2.4, 2.4, 5), .1), 'dark'), (B(-1.5, 1.5, -.5, 1.5, 2.7, 3.4), 'light')]
    if kind == 'HELIPAD':
        out = [(B(-3.8, 3.8, -3.8, 3.8, 0, .25), 'metal'), (B(-2.6, 2.6, -2.6, 2.6, .25, .3), 'dark'), (B(-1.4, -1.0, -1.6, 1.6, .3, .34), 'accent'), (B(1.0, 1.4, -1.6, 1.6, .3, .34), 'accent'),
               (B(-1.4, 1.4, -.2, .2, .3, .34), 'accent')]
        for x in (-3.6, 3.6):
            for y in (-3.6, 3.6):
                out.append((R((x, y, .25), (x, y, .7), .15, sides=8), 'light'))
        return out
    if kind == 'IRON':
        out = slab + [(B(-3.4, 3.4, -3.4, 3.4, .25, 1.6), 'metal'), (B(-3.5, 3.5, -3.5, 3.5, 1.6, 1.9), 'accent')]
        out += [(m, 'light') for m in _building_dome(0, 0, 1.9, 2.6, 4, 16)]
        return out + [(R((0, 0, 4.4), (0, 0, 5.2), .5, .3, 10), 'accent')]
    if kind == 'KENNEL':
        return slab + [(B(-1.4, 1.4, -1.3, 1.3, .25, 1.1), 'wood'), (_building_gable(-1.6, 1.6, -1.5, 1.5, 1.1, 1.9), 'accent'), (B(-.5, .5, -1.35, -1.3, .25, .9), 'dark')]
    if kind == 'MISSILE':
        return slab + [(B(-3.4, 3.4, -1.6, 1.6, .25, .5), 'metal'), (B(-1.2, 1.2, -1.2, 1.2, .5, .6), 'dark'), (R((0, 0, .6), (0, 0, 3.6), .55, .55, 10), 'light'),
                       (R((0, 0, 3.6), (0, 0, 4.4), .55, .1, 10), 'accent'), (B(-.8, .8, -.05, .05, .6, 1.4), 'dark'), (B(1.8, 3.2, -1.2, .4, .5, 1.4), 'metal')]
    if kind == 'CHRONO':
        out = slab + [(R((0, 0, .25), (0, 0, 1.0), 1.3, 1.3, 12), 'metal'), (R((0, 0, 1.0), (0, 0, 2.4), .55, .55, 10), 'accent')]
        for k in range(8):
            a = 2 * math.pi * k / 8
            x, y = math.cos(a) * 3.0, math.sin(a) * 3.0
            out += [(R((x, y, .25), (x, y, 3.2), .35, .25, 8), 'light'), (R((x, y, 3.2), (x, y, 3.5), .35, .35, 8), 'accent')]
        return out
    if kind == 'SAMSITE':
        out = slab + [(B(-3, 3, -1.4, 1.4, .25, .6), 'metal'), (B(-2.4, 2.4, -.8, .8, .6, 1.0), 'dark')]
        for x in (-1.6, -.5, .5, 1.6):
            out.append((R((x, 0.6, 1.0), (x, -1.4, 2.6), .28, .22, 8), 'light'))
            out.append((R((x, -1.2, 2.45), (x, -1.4, 2.6), .3, .3, 8), 'accent'))
        return out
    if kind == 'SUBPEN':
        return slab + [(B(-5.5, 5.5, -.5, 5.5, .25, 3.4), 'light'), (B(-5.6, 5.6, -.6, 5.6, 3.4, 3.7), 'accent'), (B(-3, 3, -.55, -.5, .25, 2.8), 'dark'), (B(-5.5, 5.5, -5.5, -.5, 0, .35), 'metal'),
                       (B(-5.5, -5.1, -5.5, -.5, .35, 1.2), 'light'), (B(5.1, 5.5, -5.5, -.5, .35, 1.2), 'light'), (R((4.3, 2, 3.7), (4.3, 2, 6.2), .5, .4, 10), 'dark')]
    if kind == 'HOSPITAL':
        return slab + [(B(-3.4, 3.4, -3.2, 3.2, .25, 3), 'light'), (B(-3.5, 3.5, -3.3, 3.3, 3, 3.3), 'metal'), (B(-.5, .5, -3.25, -3.2, 1.2, 2.8), 'accent'), (B(-1.3, 1.3, -3.25, -3.2, 1.7, 2.3), 'accent'),
                       (B(-1, 1, -3.3, -3.2, .25, 1.0), 'dark'), (B(-3.3, -1.5, 1.2, 3.1, 3.3, 3.9), 'light')]
    if kind == 'COMMS':
        out = slab + [(B(-5.4, 5.4, -3.4, 3.4, .25, 3.2), 'light'), (B(-5.5, 5.5, -3.5, 3.5, 3.2, 3.5), 'accent'), (B(-1.5, 1.5, -3.45, -3.4, .25, 2.3), 'dark'),
                      (R((-3.5, 0, 3.5), (-3.5, 0, 4.2), .35, .3, 8), 'metal'), (R((3.5, 1.5, 3.5), (3.5, 1.5, 8.5), .12), 'dark')]
        out += [(m, 'metal') for m in _building_dome(-3.5, 0, 4.2, 1.5, 3, 12)]
        return out + [(R((0, 0, 3.5), (0, 0, 6), .1), 'dark')]
    if kind == 'HUT':
        return slab + [(B(-1.5, 1.5, -1.4, 1.4, .25, 1.4), 'wood'), (_building_gable(-1.7, 1.7, -1.6, 1.6, 1.4, 2.3), 'accent'), (B(-.4, .4, -1.45, -1.4, .25, 1.1), 'dark')]
    if kind == 'SHED':
        return slab + [(B(-1.6, 1.6, -1.4, 1.4, .25, 1.5), 'light'), (B(-1.7, 1.7, -1.5, 1.5, 1.5, 1.7), 'metal'), (B(-.6, .6, -1.45, -1.4, .25, 1.2), 'dark')]
    raise ValueError("Unknown building %r" % kind)


def building_head_pieces(kind):
    """-> the pieces of the part that turns, about its own pivot, and where it fires from; None for a building that has none."""
    B, R = _box, _rod
    if kind == 'AAGUN':
        pieces = [(B(-.9, .9, -.7, .9, -.5, .5), 'metal'), (B(-.85, .85, -.75, -.7, -.3, .3), 'accent')]
        for x in (-.4, .4):
            pieces.append((R((x, -.6, .1), (x, -2.4, 1.9), .16), 'dark'))
            pieces.append((R((x, -2.2, 1.7), (x, -2.4, 1.9), .24), 'accent'))
        return pieces, (0.0, -2.4, 1.9)
    if kind != 'GUNTOWER':
        return None
    pieces = [(B(-1, 1, -.8, 1.1, -.55, .6), 'metal'), (B(-.9, .9, -.85, -.8, -.3, .35), 'accent'), (B(-.4, .4, 1.1, 1.3, -.3, .3), 'dark')]
    for x in (-.4, .4):
        pieces.append((R((x, -.8, .05), (x, -2.9, .05), .2), 'dark'))
        pieces.append((R((x, -2.7, .05), (x, -2.9, .05), .3), 'accent'))
    return pieces, (0.0, -2.9, 0.05)


def build_building(context, kind='YARD', scale=1.0, accent=(0.1, 0.25, 0.6), location=(0, 0, 0)):
    """-> the building's object. A gun tower has a child object Head that turns about its own origin, with the muzzle under it."""
    pieces = building_pieces(kind)
    name = kind.title()
    obj = bpy.data.objects.new(name, _item_mesh(name, pieces, scale, accent))
    obj["gla_building"] = kind
    obj["gla_footprint"] = list(FOOTPRINT[kind])
    context.scene.collection.objects.link(obj)
    obj.location = location
    turning = building_head_pieces(kind)
    if turning:
        head = bpy.data.objects.new("Head", _item_mesh(name + "_Head", turning[0], scale, accent))
        context.scene.collection.objects.link(head)
        head.parent = obj
        head.location = Vector(GUN_PIVOT) * scale
        _muzzle(context, head, turning[1], scale)
    context.view_layer.update()
    return obj


class OBJECT_OT_GLABuilding(bpy.types.Operator):
    """Generate a building at the 3D cursor; its footprint is a whole number of 4 m cells"""
    bl_idname = "object.gla_building"
    bl_label = "Generate Building"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = context.scene
        obj = build_building(context, s.gla_bld_kind, s.gla_bld_scale, tuple(s.gla_bld_accent), s.cursor.location.copy())
        for other in context.view_layer.objects:
            other.select_set(other == obj)
        context.view_layer.objects.active = obj
        return {'FINISHED'}


def _draw_buildings(layout, scene):
    col = layout.column(align=True)
    col.prop(scene, "gla_bld_kind", text="")
    col.prop(scene, "gla_bld_scale")
    col.prop(scene, "gla_bld_accent", text="Owner colour")
    big = layout.row()
    big.scale_y = 1.4
    big.operator("object.gla_building", icon='HOME')
    layout.operator("object.gla_item_export", text="Export Building", icon='EXPORT')


BUILDING_CLASSES = (OBJECT_OT_GLABuilding,)
BUILDING_PROPS = {
    "gla_bld_kind": lambda: EnumProperty(name="Building", items=[(k, label, text, 'HOME', i) for i, (k, label, text, _s) in enumerate(BUILDING_ITEMS)], default='YARD'),
    "gla_bld_scale": lambda: FloatProperty(name="Scale", default=1.0, min=0.1, max=5.0),
    "gla_bld_accent": lambda: FloatVectorProperty(name="Owner colour", subtype='COLOR', size=3, min=0, max=1, default=(0.1, 0.25, 0.6)),
}
