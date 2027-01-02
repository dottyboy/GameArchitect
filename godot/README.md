# Godot addon

For Godot 4.4 or newer.

1. Download `gla_import_godot.zip` from the [Releases page](https://github.com/dottyboy/GameArchitect/releases/latest) and unzip it into your project's folder, which puts it into `addons/gla_import` (or copy that folder from this repository), and enable **Game Architect Import** under *Project > Project Settings > Plugins*.
2. In Blender, **Export** mode: **Export Game Package** with *Godot collision* on. Put the `.glb`, `.json` and textures into a folder of your project and let Godot import them.
3. *Project > Tools > Import Game Architect package...*, pick the `.json`. You get `<name>.tscn` next to it: geometry with collision, a baked navmesh, spawn, exit, enemy, loot and key markers, locked doors and torch lights.

The nodes are ordinary ones in groups `gla_player_spawn`, `gla_exit`, `gla_enemy`, `gla_loot`, `gla_key`, `gla_door`, `gla_prop`; each marker's package data is in its `gla` metadata. Importing again overwrites the scene, so put your own additions into a scene that instances it.

**Navmesh:** baked for an agent of radius 0.5 m and height 1.75 m. The default step stairs are too high for it: use the *Ramp* stair style for levels with floors. Locked doors are not cut out of the navmesh.

**Models** (`GlaModel`): `loop_animations(character)`, `add_springs(character)` (for humans made with *Spring bones (Godot)*: a SpringBoneSimulator3D on the skirt, coat-tail and long-hair chains, with capsules around the hips, legs, back, neck, shoulders and upper arms; call it once after adding the character to the scene), and for vehicles `aim(vehicle, yaw, elevation)`, `roll(vehicle, metres)`, `set_team_colour(vehicle, colour)`.

**Drivable vehicles** (`GlaVehicle`, a VehicleBody3D): in Blender, Draw a Vehicle's **Export .glb** (or Models → Vehicle's export) writes the model; in Godot, *Project > Tools > Make drivable vehicle from .glb...* saves `<name>_drivable.tscn` next to it. When the scene starts, the vehicle finds its wheels by name and makes the rest:

- `Wheel_*` are wheels: the front axle steers, every wheel drives. `*RoadWheel*` (and `Wheel_*` beside a `Track_*`) are a track's road wheels: it steers by turning on the spot, at *Track Turn Degrees* a second. `*RailWheel*` are a bogie's wheels.
- `Body` / `Hull` is the collision box, set on the axles so that the wheels meet the ground. The mass comes from its size, the centre of mass sits at axle height.
- `drive(throttle, steer, brake)` each physics frame from your own code (steer positive is left), or tick **Player Controlled** for the arrow keys and ui_accept as the brake. *Engine Power*, *Top Speed* and *Max Steer Degrees* are in the inspector.

- **Hovercraft** (levitators `Hover_*`, no wheels): each pad holds the height it has in the model (or *Hover Height*) over the ground, and over the water when *Hover Over Water* is on. It slides a little in the turns and turns on the spot.
- **Boats** (`Float_*`, `Screw_*`, `Sail_*`, or a propeller without wings, no wheels): they float on *Water Level* (a global Y; the water itself is yours, any mesh at that height), sit in it up to their waterline, hold their course and turn with the rudder, better when faster. A seaplane floats on its floats, a submarine on the surface.
- *Vehicle Kind* overrides what the names say, e.g. *Hover* for a body with no pads (its corners lift it).

A vehicle with nothing to move on (a walker, a helicopter) gets its box and mass but does not drive; `drive_kind` is then empty.

