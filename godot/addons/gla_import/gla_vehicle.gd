class_name GlaVehicle
extends VehicleBody3D
## A drivable vehicle from a Game Architect model (.glb from Draw a Vehicle's Export .glb, or a Models vehicle).
## Put the imported model under this node (Project > Tools > Make drivable vehicle from .glb... does it) and run:
## at start it finds the wheels and makes the rest itself.
##   Wheel_*               wheels: the front axle steers, every wheel drives
##   *RoadWheel*           road wheels of a track (or Wheel_* next to a Track_* part): skid steering, faster on one side
##   *RailWheel*           the wheels of a railway bogie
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
## How fast a tracked vehicle turns at full steer, degrees a second (on the spot, or while driving).
@export_range(10.0, 180.0) var track_turn_degrees: float = 45.0

## "wheeled", "tracked", or "" when no wheels were found.
var drive_kind: String = ""
var drive_wheels: Array[VehicleWheel3D] = []
var _power: float = 0.0


func _ready() -> void:
	if drive_wheels.is_empty():
		var error: String = build()
		if error:
			push_warning("GlaVehicle %s: %s" % [name, error])


## Throttle -1..1 (negative reverses), steer -1..1 (positive turns left), brake 0..1.
func drive(throttle: float, steer: float = 0.0, brake_amount: float = 0.0) -> void:
	throttle = clampf(throttle, -1.0, 1.0)
	steer = clampf(steer, -1.0, 1.0)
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
	if player_controlled and not drive_wheels.is_empty():
		drive(Input.get_axis("ui_down", "ui_up"), Input.get_axis("ui_right", "ui_left"), 1.0 if Input.is_action_pressed("ui_accept") else 0.0)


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
	for node: Node in model.find_children("*", "MeshInstance3D", true, false):
		var mesh: MeshInstance3D = node
		var title: String = String(mesh.name)
		var box: AABB = _in_body(mesh) * mesh.get_aabb()
		if title.begins_with("Wheel") or title.contains("RoadWheel") or title.contains("RailWheel"):
			wheel_meshes.append(mesh)
			tracked = tracked or title.contains("RoadWheel")
		elif title.begins_with("Track"):
			tracked = true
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
	mass = clampf(hull.size.x * hull.size.y * hull.size.z * 120.0, 150.0, 60000.0)
	_power = engine_power if engine_power > 0.0 else mass * 6.0
	# the box sits on the wheels' axles, so the wheels (and not the box) meet the ground
	var bottom: float = maxf(hull.position.y, lowest + 0.05) if not wheel_meshes.is_empty() else hull.position.y
	var top: float = maxf(hull.end.y, bottom + 0.3)
	var shape := CollisionShape3D.new()
	shape.name = "Collision"
	var box_shape := BoxShape3D.new()
	box_shape.size = Vector3(hull.size.x, top - bottom, hull.size.z)
	shape.shape = box_shape
	shape.position = Vector3(hull.get_center().x, (top + bottom) / 2.0, hull.get_center().z)
	add_child(shape)
	center_of_mass_mode = RigidBody3D.CENTER_OF_MASS_MODE_CUSTOM
	center_of_mass = Vector3(hull.get_center().x, lowest if not wheel_meshes.is_empty() else hull.get_center().y, hull.get_center().z)
	if wheel_meshes.is_empty():
		return "no wheels (Wheel_*, *RoadWheel*, *RailWheel*) in the model"
	drive_kind = "tracked" if tracked else "wheeled"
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
