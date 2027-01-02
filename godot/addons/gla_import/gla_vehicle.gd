class_name GlaVehicle
extends VehicleBody3D
## A drivable vehicle from a Game Architect model (.glb from Draw a Vehicle's Export .glb, or a Models vehicle).
## Put the imported model under this node (Project > Tools > Make drivable vehicle from .glb... does it) and run:
## at start it finds the wheels and makes the rest itself.
##   Wheel_*               wheels: the front axle steers, every wheel drives
##   *RoadWheel*           road wheels of a track (or Wheel_* next to a Track_* part): skid steering, faster on one side
##   *RailWheel*           the wheels of a railway bogie
##   Hover_*               levitators (and no wheels): a hovercraft, each pad held at its height over ground or water
##   Float_*, Screw_*, Sail_*, or a Propeller_* without wings (and no wheels): a boat on water_level
##   Body / Hull           the box the vehicle collides with (every other part when there is neither)
## The front is +Z, as with every Game Architect model. drive(throttle, steer, brake) from your own code, or turn on
## player_controlled for the arrow keys (ui_up / ui_down / ui_left / ui_right, brake on ui_accept).

## Drive with the arrow keys.
@export var player_controlled: bool = false
## Pushing force of all wheels together, in newtons; 0 means six times the mass.
@export var engine_power: float = 0.0
## The engine stops pushing above this speed (m/s).
@export var top_speed: float = 25.0
@export_range(5.0, 45.0) var max_steer_degrees: float = 30.0
## How fast a tracked vehicle or a hovercraft turns at full steer (a boat at speed), degrees a second.
@export_range(10.0, 180.0) var track_turn_degrees: float = 45.0
## What the vehicle is; Auto reads it from the parts' names.
@export_enum("Auto", "Wheeled", "Tracked", "Hover", "Boat") var vehicle_kind: String = "Auto"
## The water's surface (global Y): boats float on it, hovercraft hover over it.
@export var water_level: float = 0.0
## A hovercraft treats the water as ground; off, it sinks to the bottom.
@export var hover_over_water: bool = true
## Height of the pads over the ground; 0 keeps the height they have in the model.
@export var hover_height: float = 0.0

## "wheeled", "tracked", "hover", "boat", or "" when the model has nothing to move on.
var drive_kind: String = ""
var drive_wheels: Array[VehicleWheel3D] = []
var _power: float = 0.0
var _throttle: float = 0.0
var _steer: float = 0.0
var _brake: float = 0.0
## Hovercraft pads and boat floats: {"at": point in the body (a pad's or float's bottom), "size": height or depth}
var _lift: Array[Dictionary] = []
var _built: bool = false


func _ready() -> void:
	if not _built:
		var error: String = build()
		if error:
			push_warning("GlaVehicle %s: %s" % [name, error])


## Throttle -1..1 (negative reverses), steer -1..1 (positive turns left), brake 0..1.
func drive(throttle: float, steer: float = 0.0, brake_amount: float = 0.0) -> void:
	throttle = clampf(throttle, -1.0, 1.0)
	steer = clampf(steer, -1.0, 1.0)
	_throttle = throttle
	_steer = steer
	_brake = clampf(brake_amount, 0.0, 1.0)
	var fast: bool = linear_velocity.length() > top_speed and signf(throttle) == signf(linear_velocity.dot(global_basis.z))
	var share: float = 0.0 if fast else _power / maxf(drive_wheels.size(), 1)
	for wheel: VehicleWheel3D in drive_wheels:
		var push: float = throttle
		if drive_kind == "tracked":
			# +X is the left side: turning left, the right track pushes harder and the left one holds back
			push = clampf(throttle + (steer if wheel.position.x < 0.0 else -steer), -1.0, 1.0)
		wheel.engine_force = push * share
		wheel.brake = brake_amount * mass * 0.02
		if wheel.use_as_steering:
			wheel.steering = steer * deg_to_rad(max_steer_degrees)
	if drive_kind == "tracked" and _on_ground():
		# the wheels' side grip holds a long hull against turning, so a tracked vehicle is steered by its turn rate:
		# held at the steer's rate, and at none when going straight
		var up: Vector3 = global_basis.y
		var yaw: float = angular_velocity.dot(up)
		angular_velocity += up * (steer * deg_to_rad(track_turn_degrees) - yaw) * 0.5


func _on_ground() -> bool:
	for wheel: VehicleWheel3D in drive_wheels:
		if wheel.is_in_contact():
			return true
	return false


func _physics_process(_delta: float) -> void:
	if player_controlled and drive_kind:
		drive(Input.get_axis("ui_down", "ui_up"), Input.get_axis("ui_right", "ui_left"), 1.0 if Input.is_action_pressed("ui_accept") else 0.0)
	if drive_kind == "hover":
		if _hover():
			_glide(0.6, 0.15, 1.0)
	elif drive_kind == "boat":
		if _float():
			var speed: float = linear_velocity.dot(global_basis.z)
			# a rudder turns the boat by the water flowing past it: little when slow, the other way going backwards
			_glide(1.5, 0.3, clampf(absf(speed) / 3.0, 0.25, 1.0) * (-1.0 if speed < -0.5 else 1.0))


## Each pad pushes up like a spring towards its height over the ground (or the water). -> true when any pad feels ground.
func _hover() -> bool:
	var space: PhysicsDirectSpaceState3D = get_world_3d().direct_space_state
	var share: float = mass * 9.8 / _lift.size()
	var held: bool = false
	for pad: Dictionary in _lift:
		var target: float = pad["size"]
		var at: Vector3 = global_transform * (pad["at"] as Vector3)
		var query := PhysicsRayQueryParameters3D.create(at + Vector3.UP * 0.5, at + Vector3.DOWN * (target * 4.0 + 2.0))
		query.exclude = [get_rid()]
		var hit: Dictionary = space.intersect_ray(query)
		var ground: float = (hit["position"] as Vector3).y if hit else -INF
		if hover_over_water:
			ground = maxf(ground, water_level)
		var height: float = at.y - ground
		if height > target * 3.0 + 1.0:
			continue
		held = true
		var stiffness: float = 4.0 * 9.8 / target
		var rise: float = (linear_velocity + angular_velocity.cross(at - global_position)).y
		var push: float = share * (1.0 + 4.0 * (target - height) / target) - share / 9.8 * rise * 1.2 * sqrt(stiffness)
		apply_force(Vector3.UP * clampf(push, 0.0, share * 5.0), at - global_position)
	return held


## Buoyancy at every float point, as deep as it is in the water. -> true when the boat touches the water.
func _float() -> bool:
	var share: float = mass * 9.8 / _lift.size()
	var wet: bool = false
	for point: Dictionary in _lift:
		var at: Vector3 = global_transform * (point["at"] as Vector3)
		var depth: float = clampf(water_level - at.y, 0.0, point["size"])
		if depth <= 0.0:
			continue
		wet = true
		var draft: float = point["size"] * 0.35
		var rise: float = (linear_velocity + angular_velocity.cross(at - global_position)).y
		var push: float = share * depth / draft - share / 9.8 * rise * sqrt(9.8 / draft)
		apply_force(Vector3.UP * maxf(push, 0.0), at - global_position)
	return wet


## Thrust, drag (`side` against sliding sideways, `along` against going forward), turning, and keeping level.
func _glide(side: float, along: float, turn: float) -> void:
	var forward: Vector3 = global_basis.z
	var across: Vector3 = global_basis.x
	var speed: float = linear_velocity.dot(forward)
	var fast: bool = absf(speed) > top_speed and signf(_throttle) == signf(speed)
	apply_central_force(forward * (0.0 if fast else _throttle * _power))
	apply_central_force(-across * linear_velocity.dot(across) * mass * side - forward * speed * mass * (along + _brake))
	var up: Vector3 = global_basis.y
	var yaw: float = angular_velocity.dot(up)
	angular_velocity += up * (_steer * turn * deg_to_rad(track_turn_degrees) - yaw) * 0.3
	# roll and pitch settle back to level
	apply_torque(up.cross(Vector3.UP) * mass * 6.0 - (angular_velocity - up * yaw) * mass * 1.5)


## Makes the wheels, the collision box, the mass and the centre of mass from the model. Returns "" or what went wrong.
func build() -> String:
	var model: Node3D = null
	for child: Node in get_children():
		if child is Node3D and not child is VehicleWheel3D and not child is CollisionShape3D:
			model = child
			break
	if model == null:
		return "no model under the vehicle"
	var wheel_meshes: Array[MeshInstance3D] = []
	var hull := AABB()
	var rest := AABB()
	var have_hull: bool = false
	var have_rest: bool = false
	var tracked: bool = false
	var pads: Array[AABB] = []
	var floats: Array[AABB] = []
	var afloat: bool = false
	var propeller: bool = false
	var winged: bool = false
	for node: Node in model.find_children("*", "MeshInstance3D", true, false):
		var mesh: MeshInstance3D = node
		var title: String = String(mesh.name)
		var box: AABB = _in_body(mesh) * mesh.get_aabb()
		if title.begins_with("Wheel") or title.contains("RoadWheel") or title.contains("RailWheel"):
			wheel_meshes.append(mesh)
			tracked = tracked or title.contains("RoadWheel")
		elif title.begins_with("Track"):
			tracked = true
		elif title.begins_with("Hover"):
			pads.append(box)
		elif title.begins_with("Float"):
			floats.append(box)
		elif title.begins_with("Screw") or title.begins_with("Sail"):
			afloat = true
		elif title.begins_with("Propeller") or title.begins_with("Wing"):
			propeller = propeller or title.begins_with("Propeller")
			winged = winged or title.begins_with("Wing")
		elif title.begins_with("Body") or title.begins_with("Hull"):
			hull = box if not have_hull else hull.merge(box)
			have_hull = true
		else:
			rest = box if not have_rest else rest.merge(box)
			have_rest = true
	if not have_hull:
		if not have_rest:
			return "the model has no parts"
		hull = rest
	var front: float = -INF
	var back: float = INF
	var lowest: float = INF
	for mesh: MeshInstance3D in wheel_meshes:
		var at: Vector3 = _in_body(mesh).origin
		front = maxf(front, at.z)
		back = minf(back, at.z)
		lowest = minf(lowest, at.y)
	var kind: String = vehicle_kind.to_lower()
	if kind == "auto":
		if not wheel_meshes.is_empty():
			kind = "tracked" if tracked else "wheeled"
		elif not pads.is_empty():
			kind = "hover"
		elif not floats.is_empty() or afloat or (propeller and not winged):
			kind = "boat"
		else:
			kind = ""
	if kind in ["wheeled", "tracked"] and wheel_meshes.is_empty():
		kind = ""
	mass = clampf(hull.size.x * hull.size.y * hull.size.z * 120.0, 150.0, 60000.0)
	_power = engine_power if engine_power > 0.0 else mass * (6.0 if kind in ["wheeled", "tracked"] else 3.0)
	# the box sits on the wheels' axles, so the wheels (and not the box) meet the ground
	var bottom: float = maxf(hull.position.y, lowest + 0.05) if kind in ["wheeled", "tracked"] else hull.position.y
	var top: float = maxf(hull.end.y, bottom + 0.3)
	var shape := CollisionShape3D.new()
	shape.name = "Collision"
	var box_shape := BoxShape3D.new()
	box_shape.size = Vector3(hull.size.x, top - bottom, hull.size.z)
	shape.shape = box_shape
	shape.position = Vector3(hull.get_center().x, (top + bottom) / 2.0, hull.get_center().z)
	add_child(shape)
	center_of_mass_mode = RigidBody3D.CENTER_OF_MASS_MODE_CUSTOM
	center_of_mass = Vector3(hull.get_center().x, lowest if kind in ["wheeled", "tracked"] else hull.position.y + hull.size.y * 0.3,
			hull.get_center().z)
	_built = true
	drive_kind = kind
	if kind == "hover":
		if pads.is_empty():                        # told to hover without pads: the hull's corners lift it
			for corner: Vector3 in _corners(hull):
				_lift.append({"at": corner, "size": hover_height if hover_height > 0.0 else 0.4})
		for pad: AABB in pads:
			var at := Vector3(pad.get_center().x, pad.position.y, pad.get_center().z)
			_lift.append({"at": at, "size": hover_height if hover_height > 0.0 else maxf(pad.position.y, 0.15)})
		angular_damp = 1.0
		return ""
	if kind == "boat":
		var hulls: Array[AABB] = floats.duplicate()
		if hulls.is_empty():
			hulls.append(hull)
		for part: AABB in hulls:
			for corner: Vector3 in _corners(part):
				_lift.append({"at": corner, "size": part.size.y})
		angular_damp = 1.0
		return ""
	if wheel_meshes.is_empty():
		return "nothing to move on: no wheels (Wheel_*, *RoadWheel*, *RailWheel*), levitators (Hover_*) or floats in the model"
	for mesh: MeshInstance3D in wheel_meshes:
		var at: Transform3D = _in_body(mesh)
		var radius: float = maxf((at * mesh.get_aabb()).size.y / 2.0, 0.05)
		var wheel := VehicleWheel3D.new()
		wheel.name = "Drive" + String(mesh.name)
		var travel: float = clampf(radius * 0.35, 0.08, 0.35)
		wheel.position = at.origin + Vector3(0.0, travel, 0.0)
		wheel.wheel_radius = radius
		wheel.wheel_rest_length = travel
		wheel.suspension_travel = travel
		wheel.suspension_stiffness = 30.0
		wheel.damping_compression = 3.0
		wheel.damping_relaxation = 5.0
		wheel.suspension_max_force = mass * 9.8 * 3.0 / wheel_meshes.size()
		wheel.wheel_friction_slip = 1.2 if tracked else 6.0
		wheel.use_as_traction = true
		wheel.use_as_steering = not tracked and front - back > 0.3 and at.origin.z > front - 0.5
		add_child(wheel)
		# the wheel mesh goes with the wheel: it turns, spins and springs
		var spin: Basis = at.basis
		mesh.get_parent().remove_child(mesh)
		wheel.add_child(mesh)
		mesh.transform = Transform3D(spin, Vector3.ZERO)
		drive_wheels.append(wheel)
	return ""


## Four points on the bottom of `box`, a little in from its corners.
static func _corners(box: AABB) -> Array[Vector3]:
	var c: Vector3 = box.get_center()
	var half: Vector3 = box.size * 0.35
	return [Vector3(c.x - half.x, box.position.y, c.z - half.z), Vector3(c.x + half.x, box.position.y, c.z - half.z),
			Vector3(c.x - half.x, box.position.y, c.z + half.z), Vector3(c.x + half.x, box.position.y, c.z + half.z)]


## The transform of `node` relative to this vehicle, without needing the scene tree.
func _in_body(node: Node3D) -> Transform3D:
	var at: Transform3D = node.transform
	var parent: Node = node.get_parent()
	while parent != null and parent != self:
		if parent is Node3D:
			at = (parent as Node3D).transform * at
		parent = parent.get_parent()
	return at


## A new vehicle with `model_scene` (an imported .glb) under it, not in any tree yet.
static func make(model_scene: PackedScene, title: String = "") -> VehicleBody3D:
	var body: VehicleBody3D = load("res://addons/gla_import/gla_vehicle.gd").new()
	var model: Node = model_scene.instantiate(PackedScene.GEN_EDIT_STATE_INSTANCE)
	model.name = "Model"
	body.name = title if title else "Vehicle"
	body.add_child(model)
	model.owner = body
	return body


## Saves a scene with a GlaVehicle and the model of `glb_path`. Returns "" or what went wrong.
static func save_scene(glb_path: String, scene_path: String) -> String:
	var model_scene: PackedScene = load(glb_path) as PackedScene
	if model_scene == null:
		return "cannot load %s (is it imported?)" % glb_path
	var body: VehicleBody3D = make(model_scene, glb_path.get_file().get_basename().to_pascal_case())
	var packed := PackedScene.new()
	var error: String = ""
	if packed.pack(body) != OK or ResourceSaver.save(packed, scene_path) != OK:
		error = "could not save " + scene_path
	body.free()
	return error
