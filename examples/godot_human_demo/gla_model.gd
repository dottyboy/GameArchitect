class_name GlaModel
extends RefCounted
## Helpers for models exported from Game Architect's Models mode. All of them face +Z in Godot.

const LOOPS: Array[String] = ["idle", "walk", "run", "sprint", "crouch", "aim", "jump_loop", "hang"]


## Makes the idle, walk and run kind of clips of a character loop; returns its AnimationPlayer (or null).
static func loop_animations(model: Node) -> AnimationPlayer:
	var players: Array[Node] = model.find_children("*", "AnimationPlayer", true, false)
	if players.is_empty():
		return null
	var player: AnimationPlayer = players[0]
	for title: String in player.get_animation_list():
		for prefix: String in LOOPS:
			if title.begins_with(prefix):
				player.get_animation(title).loop_mode = Animation.LOOP_LINEAR
	return player


static func part(model: Node, title: String) -> Node3D:
	return model.find_child(title, true, false) as Node3D


## yaw turns the turret (radians, 0 = forward), elevation raises the gun.
static func aim(vehicle: Node, yaw: float, elevation: float = 0.0) -> void:
	var turret: Node3D = part(vehicle, "Turret")
	if turret:
		turret.rotation.y = yaw
	var barrel: Node3D = part(vehicle, "Barrel")
	if barrel:
		barrel.rotation.x = -elevation


## Turns every wheel for `distance` metres driven forward.
static func roll(vehicle: Node, distance: float) -> void:
	for wheel: Node in vehicle.find_children("Wheel_*", "MeshInstance3D", true, false):
		var radius: float = maxf((wheel as MeshInstance3D).mesh.get_aabb().size.y / 2.0, 0.01)
		(wheel as MeshInstance3D).rotate_x(distance / radius)


## Paints the team parts (materials named GLA_Team_*) for this one vehicle.
static func set_team_colour(vehicle: Node, colour: Color) -> int:
	var painted: int = 0
	for node: Node in vehicle.find_children("*", "MeshInstance3D", true, false):
		var mesh: MeshInstance3D = node
		for i: int in mesh.mesh.get_surface_count():
			var material: Material = mesh.mesh.surface_get_material(i)
			if material is StandardMaterial3D and material.resource_name.begins_with("GLA_Team_"):
				var own: StandardMaterial3D = material.duplicate()
				own.albedo_color = colour
				mesh.set_surface_override_material(i, own)
				painted += 1
	return painted


## Makes the character's spring chains sway (bones <prefix>_cNN_b0..b2 from Game Architect's Spring bones option:
## skirts and coat tails, long hair): one SpringBoneSimulator3D on its skeleton, with capsules around the legs, the
## hips and the back that push the cloth and hair away, so a stepping leg goes under the skirt, not through it.
## Call once after adding the character to the tree. -> the simulator, or null when there are no chains.
static func add_springs(character: Node) -> SpringBoneSimulator3D:
	var skeletons: Array[Node] = character.find_children("*", "Skeleton3D", true, false)
	if skeletons.is_empty():
		return null
	var skeleton: Skeleton3D = skeletons[0]
	var roots: Array[String] = []
	for i: int in skeleton.get_bone_count():
		var title: String = skeleton.get_bone_name(i)
		if title.ends_with("_b0") and (title.begins_with("cloth_") or title.begins_with("hair_")):
			roots.append(title)
	if roots.is_empty():
		return null
	var simulator := SpringBoneSimulator3D.new()
	simulator.name = "GlaSprings"
	skeleton.add_child(simulator)
	simulator.setting_count = roots.size()
	for i: int in roots.size():
		var root_bone: String = roots[i]
		var hair: bool = root_bone.begins_with("hair_")
		simulator.set_root_bone_name(i, root_bone)
		simulator.set_end_bone_name(i, root_bone.left(-1) + "2")
		simulator.set_extend_end_bone(i, true)          # the last bone swings too (to its own length)
		var last: int = skeleton.find_bone(root_bone.left(-1) + "2")
		simulator.set_end_bone_length(i, skeleton.get_bone_rest(last).origin.length() if last >= 0 else 0.1)
		# cloth keeps its bell (hardly any gravity, stiff) and is pushed off the legs; hair hangs and swings
		simulator.set_stiffness(i, 1.6 if hair else 3.0)
		simulator.set_drag(i, 0.6 if hair else 0.7)
		simulator.set_gravity(i, 0.8 if hair else 0.1)
		simulator.set_radius(i, 0.015 if hair else 0.025)
		simulator.set_enable_all_child_collisions(i, true)
	for spec: Array in [["Hips", 0.14], ["LeftUpLeg", 0.1], ["RightUpLeg", 0.1], ["LeftLeg", 0.075], ["RightLeg", 0.075],
			["Spine", 0.09], ["Spine1", 0.095], ["Spine2", 0.1], ["Neck", 0.055], ["LeftShoulder", 0.06], ["RightShoulder", 0.06],
			["LeftArm", 0.05], ["RightArm", 0.05]]:
		var bone: int = _bone(skeleton, spec[0])
		if bone < 0:
			continue
		var children: PackedInt32Array = skeleton.get_bone_children(bone)
		var length: float = 0.1
		for child: int in children:
			if not skeleton.get_bone_name(child).begins_with("cloth_") and not skeleton.get_bone_name(child).begins_with("hair_"):
				length = skeleton.get_bone_rest(child).origin.length()
				break
		var capsule := SpringBoneCollisionCapsule3D.new()
		capsule.name = "Around" + String(spec[0])
		simulator.add_child(capsule)
		capsule.bone_name = skeleton.get_bone_name(bone)
		capsule.radius = spec[1]
		capsule.height = length + 2.0 * spec[1]
		capsule.position_offset = Vector3(0, length / 2.0, 0)
	return simulator


## A Mixamo bone by its short name, whether the importer kept "mixamorig:" or made it "mixamorig_". -> index or -1.
static func _bone(skeleton: Skeleton3D, short: String) -> int:
	for prefix: String in ["mixamorig_", "mixamorig:", ""]:
		var index: int = skeleton.find_bone(prefix + short)
		if index >= 0:
			return index
	return -1
