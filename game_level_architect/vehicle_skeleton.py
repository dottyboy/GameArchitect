"""Draw a Vehicle: the skeleton -- starting skeletons, reading the boxes and points, the smooth cross-sections between them,
making, saving and loading skeletons, and random mixed-up ones."""

import math
import random

import bpy
from mathutils import Vector

from .vehicles import _CABS, _DEFAULTS, _OUTER, _SPECS, _WEAPONS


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
