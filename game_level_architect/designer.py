"""Draw a vehicle: a skeleton of stations and sockets, and a shell generated around it.

A *station* is a box-shaped empty standing across the vehicle: its place along the length (Y, the front is -Y), its width
and height (the scale of the box) and its roundness decide one cross-section. The shell is lofted through the stations
(smoothly), so stretching one box reshapes the car. A *socket* is a typed empty -- wheel, door, light, propeller, coupling
-- and becomes a part of its own (with its pivot) at that place; sockets left of the centre are mirrored to the right.
Everything is coloured with vertex colours, so the result exports to glTF as it is.
"""

import json
import math
import random

import bmesh
import bpy
from bpy.app.handlers import persistent
from bpy.props import BoolProperty, EnumProperty, FloatProperty, FloatVectorProperty, IntProperty, StringProperty
from mathutils import Matrix, Vector

from .nature import _select, _set_active_colour, _vertex_colour_material
from .vehicles import _CABS, _DEFAULTS, _OUTER, _SPECS, _WEAPONS, _prism, _slab, _wheel

SOCKET_ITEMS = (('WHEEL', "Wheel", "A wheel; its size is the radius"), ('DOOR', "Door", "A door that opens around its front edge"),
                ('LIGHT', "Light", "A head or tail light"), ('PROPELLER', "Propeller", "A propeller or fan that spins around Y"),
                ('COUPLING', "Coupling", "Where a trailer or another unit hooks on"),
                ('TRACK', "Track", "A caterpillar track beside the body; size is the sprocket radius, gla_length its length"),
                ('SKI', "Ski", "A ski on a strut; size is half its length; its foot is the point"),
                ('BOGIE', "Rail bogie", "Four rail wheels on a frame; size is the wheel radius, gla_gauge the track gauge"),
                ('LEG', "Leg", "A two-jointed leg; size is its length, the hip is the point"),
                ('HOVER', "Levitator", "A hover pad on a strut; size is its radius, the point is the middle of the pad"),
                ('CHIMNEY', "Chimney", "A smokestack; size is its radius, the point is its foot"),
                ('THRUSTER', "Thruster", "A rocket nozzle pointing backwards; size is its radius"),
                ('DRILL', "Drill", "A spiral drill cone at the nose; size is its radius, gla_length its length"),
                ('WING', "Wing", "A wing or tail plane; size is the half span, gla_chord, gla_sweep and gla_dihedral shape it; the outer part carries an aileron"),
                ('VFIN', "Fin", "A vertical tail fin with a rudder; size is its height"),
                ('ROTOR', "Rotor", "A helicopter rotor turning around Z; size is the blade length"),
                ('SCREW', "Ship screw", "A propeller in a shroud, for ships and submarines; size is its radius"),
                ('SAIL', "Conning tower", "A submarine's sail with a periscope; size is half its length"),
                ('FLOAT', "Float", "A pontoon on struts beside the body; size is half its length"),
                ('TURRET', "Turret", "A turret that turns around Z; size is its length, gla_width and gla_height its other sizes"),
                ('GUN', "Gun", "A barrel that raises around X, on the turret it stands in; size is its radius, gla_length and gla_pitch shape it"))
PRESET_ITEMS = (('SPORTS', "Sports car", "Low fastback with wide rear wings"), ('SEDAN', "Sedan", "Four doors and a boot"),
                ('BUS', "Bus", "A long tall box with a rounded nose"), ('AIRBOAT', "Airboat", "A flat hull with a fan at the stern"),
                ('TRACKED', "Tracked", "A boxy hull on two caterpillar tracks"), ('SNOW', "Snow sled", "Skis in front, a track behind"),
                ('RAILCAR', "Rail car", "A long car on two bogies with couplings"), ('WALKER', "Walker", "A body on four jointed legs"),
                ('MOLE', "Mole", "An underground vehicle: a drill nose on tracks"), ('PLANE', "Airplane", "Fuselage, wings, tail and a propeller"),
                ('SEAPLANE', "Seaplane", "An airplane on two floats"), ('SUB', "Submarine", "A round hull with a conning tower and a screw"),
                ('HELI', "Helicopter", "A rotor, a tail rotor and skids"), ('XPLORER', "Drill-plane-sub", "A drill, wings, a conning tower, a screw and tracks on one hull"),
                ('LOCO', "Locomotive", "A rail unit with a cab, two bogies and couplings at both ends"),
                ('TRUCKCAB', "Truck cab", "A tractor unit with a hitch at the back"), ('TRAILER', "Trailer", "A long box on rear axles, hitch in front and behind"),
                ('CARAVAN', "Caravan", "A small trailer on one axle"),
                ('FUTURE', "Hover wedge", "A flat wedge on levitators with thrusters"), ('STEAMPUNK', "Steam wagon", "A boiler body, big wheels, chimneys and a fan"),
                ('FRANKEN', "Franken", "Tracks, wheels, levitators, a fan, a chimney and thrusters on one body"))
RING = 40
_GLASS = (0.04, 0.08, 0.12)
_TYRE = (0.03, 0.03, 0.035)
_STEEL = (0.18, 0.18, 0.2)
_GLOW = (0.2, 0.9, 1.0)
_BRASS = (0.45, 0.28, 0.09)
_FIRE = (1.0, 0.45, 0.1)
_SIZES = {'WHEEL': 0.35, 'DOOR': 0.9, 'LIGHT': 0.1, 'PROPELLER': 0.7, 'COUPLING': 0.15, 'TRACK': 0.5, 'SKI': 0.8, 'BOGIE': 0.45, 'LEG': 1.5, 'HOVER': 0.4, 'CHIMNEY': 0.25, 'THRUSTER': 0.25, 'DRILL': 0.9, 'WING': 3.0, 'VFIN': 1.2, 'ROTOR': 3.0, 'SCREW': 0.5, 'SAIL': 1.2, 'FLOAT': 1.8, 'TURRET': 2.0, 'GUN': 0.1}

# (y, zc, half width, half height, roundness) per station; sockets (kind, x, y, z, size)
_PRESETS = {
    'SPORTS': ([(-2.25, 0.42, 0.55, 0.14, 2.6), (-1.8, 0.5, 0.8, 0.22, 3.0), (-1.0, 0.55, 0.88, 0.3, 3.2), (-0.2, 0.72, 0.9, 0.5, 3.0),
                (0.7, 0.74, 0.92, 0.5, 3.0), (1.5, 0.62, 0.95, 0.4, 3.0), (2.25, 0.45, 0.8, 0.22, 3.0)],
               [('WHEEL', 0.88, -1.45, 0.33, 0.33), ('WHEEL', 0.93, 1.5, 0.35, 0.35), ('DOOR', 0.9, 0.1, 0.72, 0.9),
                ('LIGHT', 0.55, -2.0, 0.58, 0.1), ('LIGHT', 0.6, 2.2, 0.55, 0.08)]),
    'SEDAN': ([(-2.3, 0.5, 0.75, 0.2, 3.0), (-1.7, 0.6, 0.85, 0.3, 3.4), (-0.9, 0.68, 0.9, 0.38, 3.4), (-0.5, 0.88, 0.88, 0.58, 3.4),
               (0.6, 0.88, 0.88, 0.58, 3.4), (1.0, 0.78, 0.9, 0.48, 3.4), (1.7, 0.7, 0.9, 0.4, 3.4), (2.3, 0.62, 0.82, 0.32, 3.0)],
              [('WHEEL', 0.88, -1.4, 0.33, 0.33), ('WHEEL', 0.88, 1.4, 0.33, 0.33), ('DOOR', 0.9, -0.35, 0.85, 0.9),
               ('DOOR', 0.9, 0.6, 0.85, 0.8), ('LIGHT', 0.6, -2.25, 0.62, 0.1), ('LIGHT', 0.6, 2.25, 0.7, 0.08), ('COUPLING', 0.0, 2.45, 0.5, 0.15)]),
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
    'MOLE': ([(-2.6, 1.2, 0.9, 0.8, 2.3), (-1.6, 1.2, 1.0, 0.85, 2.3), (1.5, 1.25, 1.0, 0.85, 2.4), (3.2, 1.2, 0.8, 0.7, 2.4), (3.8, 1.2, 0.4, 0.4, 2.4)],
              [('DRILL', 0.0, -2.6, 1.2, 0.9, {'gla_length': 2.6}), ('TRACK', 1.6, 0.2, 0.5, 0.5, {'gla_length': 5.2}), ('LIGHT', 0.5, -2.0, 1.6, 0.1)]),
    'PLANE': ([(-5.0, 1.0, 0.3, 0.3, 2.3), (-3.5, 1.0, 0.6, 0.65, 2.2), (-1.0, 1.0, 0.72, 0.7, 2.2), (3.0, 1.05, 0.55, 0.55, 2.3), (5.0, 1.2, 0.2, 0.25, 2.4)],
              [('PROPELLER', 0.0, -5.2, 1.0, 1.3), ('WING', 0.6, -0.3, 0.9, 5.5, {'gla_chord': 2.4, 'gla_sweep': 1.0, 'gla_dihedral': 0.4}),
               ('WING', 0.3, 4.4, 1.15, 2.0, {'gla_chord': 1.1, 'gla_sweep': 0.5, 'gla_dihedral': 0.1}), ('VFIN', 0.0, 4.2, 1.2, 1.6),
               ('WHEEL', 1.0, -0.8, 0.45, 0.45), ('WHEEL', 0.0, 4.4, 0.3, 0.3), ('DOOR', 0.72, -0.3, 1.0, 0.8), ('LIGHT', 0.3, -4.6, 1.0, 0.07)]),
    'SEAPLANE': ([(-5.0, 1.6, 0.3, 0.3, 2.3), (-3.5, 1.6, 0.6, 0.65, 2.2), (-1.0, 1.6, 0.72, 0.7, 2.2), (3.0, 1.65, 0.55, 0.55, 2.3), (5.0, 1.8, 0.2, 0.25, 2.4)],
                 [('PROPELLER', 0.0, -5.2, 1.6, 1.3), ('WING', 0.6, -0.3, 1.5, 5.5, {'gla_chord': 2.4, 'gla_sweep': 1.0, 'gla_dihedral': 0.4}),
                  ('WING', 0.3, 4.4, 1.75, 2.0, {'gla_chord': 1.1, 'gla_sweep': 0.5, 'gla_dihedral': 0.1}), ('VFIN', 0.0, 4.2, 1.8, 1.6),
                  ('FLOAT', 1.9, 0.0, 0.5, 2.6), ('DOOR', 0.72, -0.3, 1.6, 0.8)]),
    'SUB': ([(-6.0, 1.6, 0.25, 0.25, 2.0), (-4.5, 1.6, 0.85, 0.85, 2.0), (3.0, 1.6, 0.9, 0.9, 2.0), (5.2, 1.6, 0.5, 0.5, 2.0), (6.0, 1.6, 0.15, 0.15, 2.0)],
            [('SAIL', 0.0, -0.5, 2.4, 1.5), ('SCREW', 0.0, 6.0, 1.6, 0.6), ('WING', 0.8, -3.0, 1.6, 1.2, {'gla_chord': 0.7, 'gla_sweep': 0.2, 'gla_dihedral': 0.0}),
             ('WING', 0.4, 5.2, 1.6, 1.2, {'gla_chord': 0.8, 'gla_sweep': 0.3, 'gla_dihedral': 0.0}), ('VFIN', 0.0, 5.0, 2.0, 1.1), ('LIGHT', 0.3, -5.6, 1.6, 0.1)]),
    'HELI': ([(-2.5, 1.5, 0.5, 0.5, 2.3), (-1.5, 1.6, 0.9, 0.9, 2.3), (1.0, 1.7, 0.8, 0.8, 2.3), (3.0, 1.9, 0.35, 0.35, 2.4), (5.5, 2.3, 0.12, 0.2, 2.4)],
             [('ROTOR', 0.0, -0.3, 2.5, 4.5, {'gla_blades': 4}), ('PROPELLER', 0.25, 5.4, 2.4, 0.8), ('SKI', 0.8, 0.0, 0.0, 2.0), ('DOOR', 0.9, -0.2, 1.7, 0.9)]),
    'XPLORER': ([(-3.0, 1.5, 0.7, 0.7, 2.2), (-2.0, 1.5, 1.0, 0.95, 2.2), (2.5, 1.55, 1.0, 0.95, 2.2), (4.0, 1.5, 0.6, 0.6, 2.3), (4.6, 1.5, 0.2, 0.25, 2.4)],
                [('DRILL', 0.0, -3.0, 1.5, 0.8, {'gla_length': 2.4}), ('TRACK', 1.65, 0.3, 0.6, 0.6, {'gla_length': 4.4}),
                 ('WING', 0.9, 0.5, 1.8, 3.8, {'gla_chord': 1.8, 'gla_sweep': 0.6, 'gla_dihedral': 0.3}), ('SAIL', 0.0, 0.0, 2.45, 1.0),
                 ('SCREW', 0.0, 4.6, 1.5, 0.5), ('VFIN', 0.0, 4.0, 2.0, 1.0)]),
    'LOCO': ([(-7.0, 2.3, 1.1, 1.1, 5.0), (-6.4, 2.4, 1.35, 1.25, 5.0), (-4.5, 2.7, 1.45, 1.55, 6.0), (0.0, 2.45, 1.45, 1.35, 6.0),
              (6.4, 2.4, 1.35, 1.25, 5.0), (7.0, 2.3, 1.1, 1.1, 5.0)],
             [('BOGIE', 0.0, -4.5, 0.45, 0.45), ('BOGIE', 0.0, 4.5, 0.45, 0.45), ('COUPLING', 0.0, -7.3, 1.0, 0.2), ('COUPLING', 0.0, 7.3, 1.0, 0.2),
              ('DOOR', 1.45, -4.5, 2.0, 1.1), ('LIGHT', 0.6, -6.95, 1.5, 0.18)]),
    'TRUCKCAB': ([(-3.0, 1.5, 1.2, 1.0, 4.0), (-2.4, 1.7, 1.3, 1.2, 5.0), (-1.0, 1.7, 1.3, 1.2, 5.0), (-0.7, 0.95, 1.2, 0.35, 5.0), (3.0, 0.95, 1.2, 0.3, 4.0)],
                 [('WHEEL', 1.2, -2.0, 0.55, 0.55), ('WHEEL', 1.2, 2.0, 0.55, 0.55), ('WHEEL', 1.2, 2.8, 0.55, 0.55), ('DOOR', 1.3, -1.7, 1.7, 1.0),
                  ('LIGHT', 0.8, -2.95, 1.0, 0.12), ('COUPLING', 0.0, 2.4, 1.3, 0.2)]),
    'TRAILER': ([(-6.0, 2.3, 1.25, 1.2, 8.0), (6.0, 2.3, 1.25, 1.2, 8.0)],
                [('WHEEL', 1.2, 4.0, 0.5, 0.5), ('WHEEL', 1.2, 5.0, 0.5, 0.5), ('COUPLING', 0.0, -6.2, 1.2, 0.2), ('COUPLING', 0.0, 6.2, 1.0, 0.2),
                 ('LIGHT', 0.9, 6.0, 1.2, 0.1)]),
    'CARAVAN': ([(-2.5, 1.4, 0.9, 0.8, 4.0), (-2.2, 1.5, 1.05, 0.95, 5.0), (2.2, 1.5, 1.05, 0.95, 5.0), (2.5, 1.4, 0.9, 0.8, 4.0)],
                [('WHEEL', 1.12, 0.4, 0.38, 0.38), ('COUPLING', 0.0, -2.7, 0.6, 0.15), ('DOOR', 1.05, 1.0, 1.3, 0.8), ('LIGHT', 0.7, 2.45, 0.9, 0.08)]),
    'FUTURE': ([(-3.2, 0.5, 0.6, 0.14, 2.6), (-1.5, 0.55, 1.0, 0.2, 3.0), (1.0, 0.6, 1.1, 0.25, 3.0), (3.0, 0.6, 0.9, 0.22, 2.6)],
               [('HOVER', 0.8, -1.9, 0.3, 0.45), ('HOVER', 0.8, 1.9, 0.3, 0.45), ('THRUSTER', 0.5, 3.0, 0.6, 0.22), ('LIGHT', 0.3, -3.1, 0.5, 0.07)]),
    'STEAMPUNK': ([(-2.2, 1.4, 0.8, 0.7, 2.2), (-1.2, 1.5, 1.0, 0.9, 2.2), (1.0, 1.5, 1.0, 0.9, 2.2), (2.2, 1.3, 0.8, 0.7, 2.2)],
                  [('WHEEL', 1.1, 1.2, 1.0, 1.0), ('WHEEL', 1.0, -1.5, 0.6, 0.6), ('CHIMNEY', 0.0, -1.4, 2.25, 0.28),
                   ('CHIMNEY', 0.0, -0.5, 2.3, 0.2), ('PROPELLER', 0.0, 2.6, 1.7, 0.9), ('DOOR', 1.0, 0.0, 1.5, 0.8), ('LIGHT', 0.4, -2.15, 1.3, 0.14)]),
    'FRANKEN': ([(-3.0, 0.7, 0.8, 0.35, 3.0), (-1.8, 0.9, 1.2, 0.5, 4.0), (0.0, 1.2, 1.3, 0.7, 5.0), (1.8, 1.0, 1.2, 0.55, 4.0), (3.0, 0.8, 0.8, 0.4, 3.0)],
                [('TRACK', 1.75, -1.0, 0.5, 0.5, {'gla_length': 2.4}), ('WHEEL', 1.5, 1.8, 0.6, 0.6), ('HOVER', 0.8, 0.2, 0.45, 0.3),
                 ('PROPELLER', 0.0, 3.3, 1.2, 0.8), ('CHIMNEY', 0.0, 0.8, 1.9, 0.2), ('THRUSTER', 0.5, 3.1, 0.8, 0.2), ('LIGHT', 0.5, -2.95, 0.75, 0.1)]),
    'WALKER': ([(-1.6, 2.3, 0.6, 0.4, 2.5), (-0.8, 2.3, 1.0, 0.6, 3.0), (0.8, 2.3, 1.0, 0.6, 3.0), (1.6, 2.3, 0.6, 0.4, 2.5)],
               [('LEG', 1.0, -0.8, 2.0, 2.0), ('LEG', 1.0, 0.8, 2.0, 2.0), ('LIGHT', 0.35, -1.55, 2.4, 0.12)]),
}



def _interp(points, y):
    for (y0, z0), (y1, z1) in zip(points, points[1:]):
        if y0 <= y <= y1:
            return z0 if y1 <= y0 else z0 + (z1 - z0) * (y - y0) / (y1 - y0)
    return None


def _classic(kind):
    """The skeleton of one of the classic vehicles of Models -> Vehicle: the same hull, wheels or tracks, cab, bed and turret."""
    L, W, H, R, wheels, tracks, tur, gun = _SPECS[kind]
    body, weapon = _DEFAULTS[kind]
    track_w = 0.18 * W
    wheel_w = track_w * (0.8 if tracks else 1.0)
    hull_w = W - 2 * track_w * 1.02 if tracks or kind in _OUTER else W - 2 * wheel_w * 1.05
    floor = R * (1.0 if tracks else 0.9)
    top = floor + H
    plain = kind not in ('TRUCK', 'BUS', 'LAUNCHER')
    hull = [(-L / 2, floor + 0.12 * H), (-L / 2 + 0.9 * H, top), (L / 2 - 0.25 * H, top), (L / 2, floor + 0.75 * H)] if plain else \
        [(-L / 2, top), (L / 2, top)]
    shapes = [hull]
    cab_rear, cab_h = -L / 2, 0.0
    if kind in _CABS:
        share, height, front, back, shift = _CABS[kind]
        start = -L / 2 + L * shift
        end = start + L * share
        cab_h, cab_rear = height, end
        shapes.append([(start, top), (start + max(0.02, height * front), top + height), (end - max(0.02, height * back), top + height), (end, top)])
    body_top, bed_y = 0.0, 0.0
    if body != 'NONE':
        bed_l = min(L * 0.64, L / 2 - cab_rear - 0.02 * L) if kind in _CABS else L * 0.94
        bed_y = L / 2 - bed_l / 2 - (0.0 if kind in _CABS else 0.03 * L)
        body_top = 2 * min(W * 0.4, 1.0) if body == 'TANK' else {'CARGO': 1.2, 'FLAT': 0.25, 'BOX': 1.5 if kind in _CABS else 1.8}[body]
        shapes.append([(bed_y - bed_l / 2, top), (bed_y - bed_l / 2 + 0.03, top + body_top), (bed_y + bed_l / 2 - 0.03, top + body_top), (bed_y + bed_l / 2, top)])
    ys = sorted(set(round(y, 4) for shape in shapes for y, _z in shape))
    stations = []
    for y in ys:
        t = max(v for v in (_interp(shape, y) for shape in shapes) if v is not None)
        stations.append((y, (floor + t) / 2, hull_w / 2 * (0.9 if y in (ys[0], ys[-1]) else 1.0), max(0.03, (t - floor) / 2), 5.0))
    sockets = []
    if tracks:
        for _ in (0,):
            sockets.append(('TRACK', W / 2 - R * 0.45, 0.0, R, R, {'gla_length': L * 0.96, 'gla_wheels': wheels}))
    else:
        span = L - 2 * R * 1.25
        for i in range(wheels):
            sockets.append(('WHEEL', W / 2 - wheel_w / 2, -span / 2 + span * i / max(1, wheels - 1), R, R))
    if tur:
        t_l, t_w, t_h, t_y = tur
        lift = 0.55 if kind == 'JEEP' else 0.0
        base = top + lift
        sockets.append(('TURRET', 0.0, t_y, base, t_l, {'gla_width': t_w, 'gla_height': t_h}))
        sockets.append(('GUN', 0.0, t_y - t_l / 2 + t_h * 0.3, base + t_h * 0.5, 0.05 if kind == 'JEEP' else 0.11, {'gla_length': gun, 'gla_pitch': 0.0}))
    elif weapon != 'NONE':
        t_l, t_w, t_h, g, r = _WEAPONS[weapon]
        y = bed_y if body != 'NONE' else ((cab_rear + L / 2) / 2 if kind in _CABS else 0.0)
        base = top + body_top
        sockets.append(('TURRET', 0.0, y, base, t_l, {'gla_width': t_w, 'gla_height': t_h}))
        for dx in ((-0.28 * t_w, 0.28 * t_w) if weapon in ('TWIN', 'ROCKETS') else (0.0,)):
            sockets.append(('GUN', dx, y - t_l / 2 + t_h * 0.3, base + t_h * 0.5, r, {'gla_length': g, 'gla_pitch': 30.0 if weapon == 'ROCKETS' else 0.0}))
    sockets.append(('LIGHT', hull_w * 0.3, -L / 2 + 0.05, floor + H * 0.5, 0.07))
    return stations, sockets


_CLASSIC = (('TANK', "Classic tank"), ('APC', "Classic armoured carrier"), ('JEEP', "Classic jeep"), ('TRUCK', "Classic truck"),
            ('ARTILLERY', "Classic artillery"), ('AA', "Classic anti-aircraft"), ('LAUNCHER', "Classic rocket launcher"),
            ('VAN', "Classic van"), ('TRACTOR', "Classic tractor"))
for _kind, _label in _CLASSIC:
    _PRESETS['V_' + _kind] = _classic(_kind)
PRESET_ITEMS = PRESET_ITEMS + tuple(('V_' + k, label, "The same vehicle as in Models -> Vehicle, as a skeleton you can reshape") for k, label in _CLASSIC)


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
                            'length': float(obj.get("gla_length", 0.0)), 'gauge': float(obj.get("gla_gauge", 1.435)),
                            'chord': float(obj.get("gla_chord", 0.0)), 'sweep': float(obj.get("gla_sweep", 0.0)),
                            'dihedral': float(obj.get("gla_dihedral", 0.0)), 'height': float(obj.get("gla_height", 0.0)),
                            'width': float(obj.get("gla_width", 0.0)), 'pitch': float(obj.get("gla_pitch", 0.0)),
                            'roadwheels': int(obj.get("gla_wheels", 2))})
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
                add_child("%s_Wheel%d" % (name, k + 1), name, pos + Vector((0, -span / 2 + span * k / (total - 1), 0)), _wheel(size * 0.85, w * 0.8, 14), _STEEL)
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


# ------------------------------------------------------------------------------------------------- the skeleton

_RANGES = {"gla_round": (2.0, 8.0), "gla_blades": (2, 8), "gla_length": (0.2, 100.0), "gla_gauge": (0.5, 3.0), "gla_chord": (0.1, 30.0),
           "gla_sweep": (-10.0, 20.0), "gla_dihedral": (-5.0, 10.0), "gla_height": (0.1, 10.0), "gla_width": (0.2, 10.0), "gla_pitch": (-10.0, 80.0), "gla_wheels": (2, 14)}


def _ranges(obj):
    """Sliders with sensible limits for the custom properties of a station or a socket."""
    for key, (lo, hi) in _RANGES.items():
        if key in obj:
            try:
                obj.id_properties_ui(key).update(min=lo, max=hi, soft_min=lo, soft_max=hi)
            except (TypeError, ValueError):
                pass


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
    _ranges(obj)
    return obj


def _add_socket(context, root, kind, pos, size, mirror=True, extra=None):
    obj = bpy.data.objects.new(kind.title(), None)
    obj.empty_display_type = {'WHEEL': 'CIRCLE', 'DOOR': 'ARROWS', 'LIGHT': 'SPHERE', 'PROPELLER': 'CIRCLE', 'COUPLING': 'PLAIN_AXES',
                                'TRACK': 'CUBE', 'SKI': 'SINGLE_ARROW', 'BOGIE': 'CUBE', 'LEG': 'CONE', 'HOVER': 'CIRCLE',
                                'CHIMNEY': 'SINGLE_ARROW', 'THRUSTER': 'CONE', 'DRILL': 'CONE', 'WING': 'ARROWS', 'VFIN': 'SINGLE_ARROW',
                                'ROTOR': 'CIRCLE', 'SCREW': 'CIRCLE', 'SAIL': 'CUBE', 'FLOAT': 'CUBE', 'TURRET': 'CUBE', 'GUN': 'SINGLE_ARROW'}[kind]
    obj.empty_display_size = size
    if kind == 'WHEEL':
        obj.rotation_euler = (0, math.pi / 2, 0)
    elif kind == 'THRUSTER':
        obj.rotation_euler = (-math.pi / 2, 0, 0)
    elif kind in ('DRILL', 'GUN'):
        obj.rotation_euler = (math.pi / 2, 0, 0)
    elif kind == 'SCREW':
        obj.rotation_euler = (math.pi / 2, 0, 0)
    elif kind == 'PROPELLER':
        obj.rotation_euler = (math.pi / 2, 0, 0)
        obj["gla_blades"] = 3
    obj["gla_socket"] = kind
    obj["gla_mirror"] = mirror
    if kind == 'TRACK':
        obj["gla_length"] = size * 5
        obj["gla_wheels"] = 2
    elif kind == 'BOGIE':
        obj["gla_gauge"] = 1.435
    elif kind == 'DRILL':
        obj["gla_length"] = size * 2.5
        obj["gla_blades"] = 3
    elif kind == 'WING':
        obj["gla_chord"], obj["gla_sweep"], obj["gla_dihedral"] = size * 0.4, size * 0.2, size * 0.05
    elif kind == 'ROTOR':
        obj["gla_blades"] = 4
    elif kind == 'SCREW':
        obj["gla_blades"] = 4
    if kind == 'SAIL':
        obj["gla_height"] = size * 0.8
    elif kind == 'TURRET':
        obj["gla_width"], obj["gla_height"] = size * 0.9, size * 0.3
        obj["gla_mirror"] = False
    elif kind == 'GUN':
        obj["gla_length"], obj["gla_pitch"] = size * 25, 0.0
        obj["gla_mirror"] = False
    for key, value in (extra or {}).items():
        obj[key] = value
    _ranges(obj)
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
    if preset.startswith("V_"):
        root["gla_glass"] = False                                  # the classic vehicles have no window bands
    context.scene.collection.objects.link(root)
    root.location = location
    for y, zc, hw, hh, n in stations:
        _add_station(context, root, y, 0.0, zc, hw, hh, n)
    for kind, x, y, z, size, *extra in sockets:
        _add_socket(context, root, kind, (x, y, z), size, extra=extra[0] if extra else None)
    context.view_layer.update()
    return root


# ------------------------------------------------------------------------------------- chains: trailers and trains

def _unit_parts(model):
    """The parts of one unit (not of the units hooked on behind it)."""
    out, todo = [], list(model.children)
    while todo:
        o = todo.pop()
        if o.get("gla_design_model") is not None:
            continue
        out.append(o)
        todo += list(o.children)
    return out


def _body_span(model):
    body = next((o for o in _unit_parts(model) if o.name.split(".")[0] == "Body"), None)
    ys = [v.co.y for v in body.data.vertices]
    return min(ys), max(ys)


def unit_couplings(model):
    """-> (front coupling part, rear coupling part), None where the unit has none."""
    lo, hi = _body_span(model)
    mid = (lo + hi) / 2
    parts = [o for o in _unit_parts(model) if o.name.startswith("Coupling_")]
    front = min((o for o in parts if o.location.y < mid), key=lambda o: o.location.y, default=None)
    rear = max((o for o in parts if o.location.y >= mid), key=lambda o: o.location.y, default=None)
    return front, rear


def attach_unit(context, previous, unit, gap=0.0):
    """Hook `unit` on behind `previous`: its front coupling sits on the rear coupling of the one before, and it swings around it."""
    _front_prev, rear = unit_couplings(previous)
    front, _rear = unit_couplings(unit)
    context.view_layer.update()
    if rear is None or front is None:                              # no couplings: butt the bodies together
        unit.parent = previous
        unit.matrix_parent_inverse = Matrix.Identity(4)
        unit.location = (0, _body_span(previous)[1] - _body_span(unit)[0] + gap, 0)
    else:
        unit.parent = rear
        unit.matrix_parent_inverse = Matrix.Identity(4)
        unit.location = (-front.location.x, -front.location.y + gap, 0)
        context.view_layer.update()
        top = previous
        while top.parent is not None:
            top = top.parent
        unit.location.z = top.matrix_world.translation.z - rear.matrix_world.translation.z
    previous["gla_chain_next"] = unit.name
    unit["gla_chain_previous"] = previous.name
    context.view_layer.update()


def build_chain(context, skeletons, colours=None, gap=0.0):
    """Builds every skeleton and hooks the units on one behind the other -> the first unit's model."""
    models = [build_design(context, sk, colours[i] if colours else None) for i, sk in enumerate(skeletons)]
    for i in range(1, len(models)):
        attach_unit(context, models[i - 1], models[i], gap)
    models[0]["gla_chain"] = len(models)
    return models[0]


CHAIN_ITEMS = (('TRAIN', "Train", "A locomotive and rail cars"), ('ROADTRAIN', "Road train", "A truck cab and trailers"),
               ('CARAVAN', "Car and caravan", "A sedan pulling a caravan"))
_CHAINS = {'TRAIN': ('LOCO', 'RAILCAR'), 'ROADTRAIN': ('TRUCKCAB', 'TRAILER'), 'CARAVAN': ('SEDAN', 'CARAVAN')}


def _unit_model(obj):
    while obj is not None and obj.get("gla_design_model") is None:
        obj = obj.parent
    return obj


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


# ------------------------------------------------------------------------------------------ save, load, from a picture

def skeleton_to_dict(root):
    stations, sockets = [], []
    for obj in root.children:
        if obj.get("gla_station") is not None:
            stations.append({'location': list(obj.location), 'scale': list(obj.scale), 'round': float(obj.get("gla_round", 3.0))})
        elif obj.get("gla_socket"):
            sockets.append({'kind': obj["gla_socket"], 'location': list(obj.location), 'size': obj.empty_display_size,
                            'mirror': bool(obj.get("gla_mirror", True)),
                            'extra': {k: obj[k] for k in ("gla_blades", "gla_length", "gla_gauge", "gla_chord", "gla_sweep", "gla_dihedral", "gla_height", "gla_width", "gla_pitch", "gla_wheels") if k in obj}})
    return {'format': 'game_architect_skeleton', 'version': 1, 'colour': list(root.get("gla_colour", (0.55, 0.05, 0.04))),
            'stations': stations, 'sockets': sockets, 'picture': root.get("gla_picture"),
            'front': root.get("gla_front"), 'back': root.get("gla_back")}


def skeleton_from_dict(context, data, location=(0, 0, 0)):
    if data.get('format') != 'game_architect_skeleton':
        raise ValueError("not a Game Architect skeleton file")
    root = bpy.data.objects.new("Skeleton", None)
    root.empty_display_type = 'PLAIN_AXES'
    root.empty_display_size = 0.5
    root["gla_skel"] = "FILE"
    root["gla_colour"] = list(data.get('colour', (0.55, 0.05, 0.04)))
    for key, prop in (('picture', "gla_picture"), ('front', "gla_front"), ('back', "gla_back")):
        if data.get(key):
            root[prop] = data[key]
    context.scene.collection.objects.link(root)
    root.location = location
    for st in data['stations']:
        obj = _add_station(context, root, st['location'][1], st['location'][0], st['location'][2], st['scale'][0], st['scale'][2], st['round'])
        obj.scale = st['scale']
    for so in data['sockets']:
        _add_socket(context, root, so['kind'], so['location'], so['size'], so.get('mirror', True), so.get('extra'))
    context.view_layer.update()
    return root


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


STYLE_ITEMS = (('ANY', "Anything", "Any mix"), ('FUTURE', "Futuristic", "Levitators, thrusters, a smooth wedge"),
               ('STEAMPUNK', "Steampunk", "Boiler body, big wheels, chimneys, a fan"))


def random_skeleton(context, seed, style='ANY', location=(0, 0, 0)):
    """A mixed-up vehicle: a random body with random running gear (wheels, tracks, levitators, legs, skis) and extras."""
    rng = random.Random(seed * 7919 + len(style))
    length = rng.uniform(3.5, 9.0) * (1.0 if style != 'STEAMPUNK' else 0.8)
    bottom = rng.uniform(0.55, 0.95)
    height = rng.uniform(0.7, 1.6) if style != 'FUTURE' else rng.uniform(0.3, 0.7)
    width = rng.uniform(1.4, 2.6)
    boxy = rng.uniform(2.2, 5.5) if style != 'STEAMPUNK' else 2.2
    count = rng.randint(5, 7)
    cab = rng.randint(1, count - 2)
    stations = []
    for k in range(count):
        t = k / (count - 1)
        f = max(0.0, 1.0 - abs(2 * t - 1) ** (2.2 if style == 'FUTURE' else 3.0))
        hh = height / 2 * (0.4 + 0.6 * f) * (1.5 if k == cab and style != 'FUTURE' else 1.0)
        stations.append((-length / 2 + length * t, bottom + hh, width / 2 * (0.5 + 0.5 * f), hh, boxy))
    secs = _prepare([{'y': y, 'x': 0.0, 'zc': zc, 'hw': hw, 'hh': hh, 'n': n} for y, zc, hw, hh, n in stations])
    gear = {'FUTURE': ['HOVER'], 'STEAMPUNK': ['WHEEL', 'WHEEL', 'TRACK']}.get(style, ['WHEEL', 'TRACK', 'HOVER', 'LEG', 'SKI'])
    sockets = []
    for kind in rng.sample(gear, min(len(gear), rng.randint(1, 2))) if style == 'ANY' else [rng.choice(gear)] + ([rng.choice(gear)] if style == 'STEAMPUNK' else []):
        spots = rng.choice([[-0.3], [-0.3, 0.3], [-0.35, 0.0, 0.35]]) if kind != 'TRACK' else [rng.choice([-0.15, 0.0, 0.15])]
        for f in spots:
            y = length * f
            sec = section(secs, y)
            if kind == 'WHEEL':
                r = bottom * rng.uniform(0.9, 1.4)
                sockets.append(('WHEEL', sec['hw'] * 0.95, y, r, r))
            elif kind == 'TRACK':
                r = bottom * rng.uniform(0.8, 1.0)
                sockets.append(('TRACK', sec['hw'] + r * 0.45, y, r, r, {'gla_length': length * rng.uniform(0.5, 0.75)}))
            elif kind == 'HOVER':
                sockets.append(('HOVER', sec['hw'] * 0.7, y, bottom * 0.55, min(0.5, width * 0.25)))
            elif kind == 'LEG':
                sockets.append(('LEG', sec['hw'] * 0.8, y, bottom + 0.5, bottom + 0.5))
            else:
                sockets.append(('SKI', sec['hw'] * 0.7, y, 0.0, 0.7))
    top = max(zc + hh for _y, zc, _hw, hh, _n in stations)
    if style in ('STEAMPUNK', 'ANY') and rng.random() < (0.9 if style == 'STEAMPUNK' else 0.4):
        for _ in range(rng.randint(1, 2)):
            y = length * rng.uniform(-0.35, 0.1)
            sec = section(secs, y)
            sockets.append(('CHIMNEY', 0.0, y, sec['zc'] + sec['hh'] * 0.95, rng.uniform(0.15, 0.3)))
    if style == 'FUTURE' or (style == 'ANY' and rng.random() < 0.4):
        sec = section(secs, length * 0.45)
        sockets.append(('THRUSTER', sec['hw'] * 0.4, length * 0.5, sec['zc'], rng.uniform(0.15, 0.3)))
    if style == 'STEAMPUNK' and rng.random() < 0.7 or style == 'ANY' and rng.random() < 0.3:
        sockets.append(('PROPELLER', 0.0, length / 2 + 0.3, top * 0.8, rng.uniform(0.6, 1.1)))
    sockets.append(('LIGHT', width * 0.2, -length / 2 + 0.05, bottom + height * 0.4, 0.08))
    colour = {'STEAMPUNK': (0.4, 0.25, 0.1), 'FUTURE': (0.75, 0.8, 0.85)}.get(style) or tuple(rng.uniform(0.1, 0.8) for _ in range(3))
    data = {'format': 'game_architect_skeleton', 'version': 1, 'colour': list(colour),
            'stations': [{'location': [0.0, y, zc], 'scale': [hw, 0.03, hh], 'round': n} for y, zc, hw, hh, n in stations],
            'sockets': [{'kind': k, 'location': [x, y, z], 'size': size, 'mirror': True, 'extra': (rest[0] if rest else {})}
                        for k, x, y, z, size, *rest in sockets]}
    for so in data['sockets']:
        if so['kind'] == 'TRACK':
            so['extra'] = dict(so['extra'])
    root = skeleton_from_dict(context, data, location)
    root["gla_skel"] = "RANDOM"
    return root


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


DESIGNER_CLASSES = (OBJECT_OT_GLASkeletonView, OBJECT_OT_GLAChainBuild, OBJECT_OT_GLAChainAdd, OBJECT_OT_GLASkeletonRandom, OBJECT_OT_GLASkeletonSave, OBJECT_OT_GLASkeletonLoad, OBJECT_OT_GLASkeletonPicture, OBJECT_OT_GLASkeletonNew, OBJECT_OT_GLASkeletonStation, OBJECT_OT_GLASkeletonSocket, OBJECT_OT_GLASkeletonGenerate)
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
