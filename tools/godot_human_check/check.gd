extends SceneTree
## Loads the exported characters, checks materials, eyes and skinning, and saves frames of their animations.

var failed := 0

func check(title: String, ok: bool, detail: String = "") -> void:
	print(("[PASS] " if ok else "[FAIL] ") + title + ("" if ok else " -- " + detail))
	failed += 0 if ok else 1

func mats(node: Node) -> Array:
	var out: Array = []
	for m: Node in node.find_children("*", "MeshInstance3D", true, false):
		var mi := m as MeshInstance3D
		for i in mi.mesh.get_surface_count():
			out.append([mi.name, mi.mesh.surface_get_material(i)])
	return out

func _initialize() -> void:
	var env := WorldEnvironment.new()
	var e := Environment.new()
	e.background_mode = Environment.BG_COLOR
	e.background_color = Color(0.35, 0.37, 0.4)
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Color(0.6, 0.6, 0.65)
	e.ambient_light_energy = 0.7
	env.environment = e
	root.add_child(env)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-45, 30, 0)
	root.add_child(sun)
	var cam := Camera3D.new()
	root.add_child(cam)
	var chars: Array = []
	var x := 0.0
	for name: String in ["woman", "man"]:
		var scene: PackedScene = load("res://%s.glb" % name)
		check(name + ": the GLB loads", scene != null)
		if scene == null:
			continue
		var c: Node3D = scene.instantiate()
		c.position = Vector3(x, 0, 0)
		x += 1.2
		root.add_child(c)
		chars.append(c)
		var springs: SpringBoneSimulator3D = load("res://gla_model.gd").add_springs(c)
		check(name + ": spring chains simulated", springs != null and springs.setting_count >= 10, str(springs.setting_count if springs else 0))
		var cards := 0
		var scissor := 0
		for pair: Array in mats(c):
			var m: Material = pair[1]
			if m and (m.resource_name.begins_with("GLA_HairCards") or m.resource_name.begins_with("GLA_Brows")):
				cards += 1
				if m is BaseMaterial3D and (m as BaseMaterial3D).transparency == BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR \
						and (m as BaseMaterial3D).cull_mode == BaseMaterial3D.CULL_DISABLED:
					scissor += 1
		check(name + ": hair strands and brows are alpha scissor, two-sided", cards >= 2 and scissor == cards, "%d of %d" % [scissor, cards])
		var player: AnimationPlayer = c.find_children("*", "AnimationPlayer", true, false)[0]
		check(name + ": animations", player.get_animation_list().size() >= 4, str(player.get_animation_list()))
	await process_frame
	await process_frame
	for c: Node3D in chars:
		var skel: Skeleton3D = c.find_children("*", "Skeleton3D", true, false)[0]
		var head := skel.global_transform * skel.get_bone_global_pose(skel.find_bone("mixamorig_Head") if skel.find_bone("mixamorig_Head") >= 0 else skel.find_bone("mixamorig:Head"))
		var eye: MeshInstance3D = c.find_child("Eye_L", true, false)
		var eye_at := eye.global_transform * eye.get_aabb().get_center() if eye else Vector3.ZERO
		check(c.name + ": the left eye is in the head (%.2f m from the head bone)" % eye_at.distance_to(head.origin), eye != null and eye_at.distance_to(head.origin) < 0.2, str(eye_at) + " vs " + str(head.origin))
	var shots := [["walk", 0.3], ["walk", 0.7], ["run", 0.4], ["sit", 0.8], ["cheer", 0.5], ["idle_neutral", 0.5]]
	var k := 0
	for shot: Array in shots:
		for c: Node3D in chars:
			var player: AnimationPlayer = c.find_children("*", "AnimationPlayer", true, false)[0]
			var anim: String = shot[0]
			if player.has_animation(anim):
				player.play(anim)
				player.seek(maxf(0.0, player.get_animation(anim).length * shot[1] - 0.6), true)
		for i in 36:
			await process_frame
		for c: Node3D in chars:
			(c.find_children("*", "AnimationPlayer", true, false)[0] as AnimationPlayer).pause()
		await process_frame
		for view: Array in [["front", Vector3(0.6, 1.1, 2.3)], ["back", Vector3(0.6, 1.1, -2.3)]]:
			cam.position = view[1]
			cam.look_at(Vector3(0.6, 0.9, 0))
			await process_frame
			await process_frame
			root.get_viewport().get_texture().get_image().save_png("res://shot_%02d_%s_%s.png" % [k, shot[0], view[0]])
		k += 1
	print("GODOT CHECK " + ("OK" if failed == 0 else "FAILED %d" % failed))
	quit(failed)
