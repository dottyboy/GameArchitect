extends SceneTree
## Run by tools/test_godot_addon.sh inside a throwaway project.

var failed: int = 0


func check(title: String, ok: bool, detail: String = "") -> void:
	print(("[PASS] " if ok else "[FAIL] ") + title + ("" if ok else " -- " + detail))
	failed += 0 if ok else 1


func _initialize() -> void:
	var error: String = load("res://addons/gla_import/gla_level.gd").save_scene("res://level/demo.json", "res://level/demo.tscn")
	check("the package becomes a scene", error == "", error)
	var level: Node3D = (load("res://level/demo.tscn") as PackedScene).instantiate()
	root.add_child(level)
	await physics_frame
	var data: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://level/demo.json"))
	var gameplay: Dictionary = data["gameplay"]
	check("markers as in the package", level.get_node("Enemies").get_child_count() == gameplay["enemy_spawns"].size()
			and level.get_node("Keys").get_child_count() == gameplay["keys"].size() and level.get_node("Loot").get_child_count() == gameplay["loot"].size()
			and level.get_node("Lights").get_child_count() == data["lights"].size())
	check("doors for the locks", level.get_node("Doors").get_child_count() > 0)
	var region: NavigationRegion3D = level.get_node("Navigation")
	check("a navmesh is baked and saved", region.navigation_mesh.get_polygon_count() > 20, str(region.navigation_mesh.get_polygon_count()))
	var map: RID = region.get_navigation_map()
	NavigationServer3D.map_set_cell_size(map, 0.25)
	NavigationServer3D.map_set_cell_height(map, 0.25)
	var spawn: Vector3 = level.get_node("PlayerSpawn").position
	# the map is built in the background (Godot 4.7): wait until it knows the floor under the spawn, not a fixed number of frames
	for i: int in 180:
		await process_frame
		if NavigationServer3D.map_get_iteration_id(map) == 0:
			continue
		var near: Vector3 = NavigationServer3D.map_get_closest_point(map, spawn)
		if Vector2(near.x - spawn.x, near.z - spawn.z).length() < 1.0:
			break
	var targets: Array = [level.get_node("Exit")]
	for holder: String in ["Keys", "Enemies", "Loot"]:
		targets.append_array(level.get_node(holder).get_children())
	var cut: Array[String] = []
	for target: Node3D in targets:
		var path: PackedVector3Array = NavigationServer3D.map_get_path(map, spawn, target.position, true)
		if path.is_empty() or path[path.size() - 1].distance_to(target.position) > 1.2:
			cut.append("%s %s" % [target.name, target.position])
	check("the navmesh leads from the spawn to the exit (upper floor) and every key, enemy and loot", cut.is_empty(),
			"%d of %d: %s" % [cut.size(), targets.size(), str(cut.slice(0, 6))])
	var again: String = level.build()
	check("building again does not duplicate", again == "" and level.get_child_count() == 10, "%s %d" % [again, level.get_child_count()])
	if FileAccess.file_exists("res://tank.glb"):
		var tank: Node3D = (load("res://tank.glb") as PackedScene).instantiate()
		root.add_child(tank)
		var model: GDScript = load("res://addons/gla_import/gla_model.gd")
		var muzzle: Node3D = model.part(tank, "Barrel")
		var tip := func() -> Vector3: return muzzle.global_transform * Vector3(0, 0, 2.0)
		var level_tip: Vector3 = tip.call()
		check("vehicle: the gun faces +Z", level_tip.z > muzzle.global_position.z + 1.9)
		model.aim(tank, 0.0, 0.3)
		check("vehicle: elevation raises the gun", tip.call().y > level_tip.y + 0.4, str(tip.call()))
		model.aim(tank, PI / 2.0)
		check("vehicle: the turret turns", tip.call().x > muzzle.global_position.x + 1.9, str(tip.call()))
		check("vehicle: team colour is replaced", model.set_team_colour(tank, Color.BLUE) > 0)
	await _drive_tests()
	print("GODOT ADDON OK" if failed == 0 else "GODOT ADDON FAILED: %d" % failed)
	quit(failed)


## Each drive_*.glb becomes a GlaVehicle on flat ground: it settles on its wheels, drives forward (+Z) and turns left.
func _drive_tests() -> void:
	var ground := StaticBody3D.new()
	var floor_shape := CollisionShape3D.new()
	var plane := BoxShape3D.new()
	plane.size = Vector3(400, 2, 400)
	floor_shape.shape = plane
	floor_shape.position.y = -1.0
	ground.add_child(floor_shape)
	root.add_child(ground)
	var vehicle_script: GDScript = load("res://addons/gla_import/gla_vehicle.gd")
	for glb: String in ["tank", "drive_car", "drive_sedan", "drive_v_tank", "drive_truckcab"]:
		if not FileAccess.file_exists("res://%s.glb" % glb):
			check(glb + ": exported", false, "missing")
			continue
		var error: String = vehicle_script.save_scene("res://%s.glb" % glb, "res://%s.tscn" % glb)
		check(glb + ": becomes a drivable scene", error == "", error)
		var car: VehicleBody3D = (load("res://%s.tscn" % glb) as PackedScene).instantiate()
		car.position = Vector3(0, 0.3, 0)
		root.add_child(car)
		var kind: String = car.drive_kind
		check(glb + ": wheels found (%s, %d)" % [kind, car.drive_wheels.size()], car.drive_wheels.size() >= 4)
		for i: int in 90:
			await physics_frame
		var upright: bool = car.global_basis.y.y > 0.95
		var wheel_mesh: MeshInstance3D = car.drive_wheels[0].get_child(0) as MeshInstance3D
		var wheel_low: float = (wheel_mesh.global_transform * wheel_mesh.get_aabb()).position.y
		check(glb + ": settles upright, wheels on the ground", upright and absf(wheel_low) < 0.15 and car.linear_velocity.length() < 0.3,
				"up %.2f, wheel bottom %.2f, speed %.2f" % [car.global_basis.y.y, wheel_low, car.linear_velocity.length()])
		var start: Vector3 = car.global_position
		for i: int in 120:
			car.drive(1.0)
			await physics_frame
		var moved: Vector3 = car.global_position - start
		check(glb + ": drives forward (+Z)", moved.z > 3.0 and absf(moved.x) < moved.z * 0.2 and car.global_basis.y.y > 0.9, str(moved))
		var heading: float = atan2(car.global_basis.z.x, car.global_basis.z.z)
		var turned: float = 0.0
		for i: int in 150:
			car.drive(0.6 if kind == "wheeled" else 0.0, 1.0)
			await physics_frame
			var now: float = atan2(car.global_basis.z.x, car.global_basis.z.z)
			turned += wrapf(now - heading, -PI, PI)
			heading = now
		check(glb + ": turns left (%s)" % ("front wheels" if kind == "wheeled" else "tracks, on the spot"), turned > 0.3 and car.global_basis.y.y > 0.9,
				"%.2f rad" % turned)
		car.queue_free()
		await physics_frame
	# boats on open water far from the ground (water at y = 0), the hovercraft on the ground and then out over the water
	for glb: String in ["drive_airboat", "drive_seaplane", "drive_sub", "drive_future", "drive_walker"]:
		var error: String = vehicle_script.save_scene("res://%s.glb" % glb, "res://%s.tscn" % glb)
		var craft: VehicleBody3D = (load("res://%s.tscn" % glb) as PackedScene).instantiate()
		var hover: bool = glb == "drive_future"
		craft.position = Vector3(0, 0.5, 0) if hover else Vector3(1000, 0.5, 0)
		root.add_child(craft)
		var kind: String = craft.drive_kind
		if glb == "drive_walker":
			check("walker: nothing to drive on, so no drive kind (it still stands as a body)", error == "" and kind == "", kind)
			craft.queue_free()
			continue
		check(glb + ": recognised as a " + ("hovercraft" if hover else "boat"), error == "" and kind == ("hover" if hover else "boat"), kind)
		for i: int in 240:
			await physics_frame
		var body_mesh: MeshInstance3D = craft.find_child("Body", true, false) as MeshInstance3D
		var box: AABB = body_mesh.global_transform * body_mesh.get_aabb()
		var level: bool = craft.global_basis.y.y > 0.97
		var still: bool = craft.linear_velocity.length() < 0.3
		if hover:
			check(glb + ": hovers level over the ground, at rest", level and still and box.position.y > 0.1 and box.position.y < 2.0,
					"up %.3f, speed %.2f, body bottom %.2f" % [craft.global_basis.y.y, craft.linear_velocity.length(), box.position.y])
		else:
			check(glb + ": floats level, at rest, in the water to its waterline", level and still and box.end.y > 0.05 and craft.global_position.y > -3.0
					and (box.position.y < 0.0 or glb == "drive_seaplane"),
					"up %.3f, speed %.2f, body %.2f..%.2f" % [craft.global_basis.y.y, craft.linear_velocity.length(), box.position.y, box.end.y])
		var start: Vector3 = craft.global_position
		for i: int in 180:
			craft.drive(1.0)
			await physics_frame
		var moved: Vector3 = craft.global_position - start
		check(glb + ": goes forward (+Z)", moved.z > 3.0 and absf(moved.x) < moved.z * 0.2 and craft.global_basis.y.y > 0.9, str(moved))
		var heading: float = atan2(craft.global_basis.z.x, craft.global_basis.z.z)
		var turned: float = 0.0
		for i: int in 150:
			craft.drive(0.5, 1.0)
			await physics_frame
			var now: float = atan2(craft.global_basis.z.x, craft.global_basis.z.z)
			turned += wrapf(now - heading, -PI, PI)
			heading = now
		check(glb + ": turns left", turned > 0.3 and craft.global_basis.y.y > 0.9, "%.2f rad" % turned)
		if hover:
			# out over the water: it keeps hovering there
			craft.global_position = Vector3(1000, 0.6, 50)
			craft.linear_velocity = Vector3.ZERO
			for i: int in 180:
				craft.drive(0.0)
				await physics_frame
			box = body_mesh.global_transform * body_mesh.get_aabb()
			check(glb + ": hovers over water too", box.position.y > 0.05 and craft.global_basis.y.y > 0.95, "body bottom %.2f" % box.position.y)
		craft.queue_free()
		await physics_frame
