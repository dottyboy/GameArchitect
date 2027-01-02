extends Node3D
## A dressed human from Game Architect (character/heroine.glb, made by tools/make_godot_human_demo.py) walking on a
## plain, her skirt and long hair on spring bones (GlaModel.add_springs), so they sway and keep off her legs.
##
##   godot --path . --import                      once, and after replacing the character
##   godot --path .                               WASD or arrows to walk
##   godot --headless --path . -- --selftest      prints SELFTEST OK
##   godot --path . -- --shot out.png             walks a few steps and saves a screenshot (needs a display)

const GlaModel := preload("res://gla_model.gd")    # a copy of godot/addons/gla_import/gla_model.gd
const SPEED: float = 1.4                           # metres a second: the walk cycle's own pace

var body: CharacterBody3D
var model: Node3D
var player: AnimationPlayer
var camera: Camera3D
var springs: SpringBoneSimulator3D
var auto_walk: float = 0.0                         # seconds of walking ahead, for the self test and the screenshot


func _ready() -> void:
	_add_world()
	body = CharacterBody3D.new()
	var shape := CollisionShape3D.new()
	var capsule := CapsuleShape3D.new()
	capsule.radius = 0.25
	capsule.height = 1.6
	shape.shape = capsule
	shape.position.y = 0.8
	body.add_child(shape)
	model = (load("res://character/heroine.glb") as PackedScene).instantiate()
	body.add_child(model)
	add_child(body)
	springs = GlaModel.add_springs(model)
	player = model.find_children("*", "AnimationPlayer", true, false)[0]
	GlaModel.loop_animations(model)
	player.play("idle")
	camera = Camera3D.new()
	add_child(camera)
	_follow(1.0)
	var args := OS.get_cmdline_user_args()
	if "--selftest" in args:
		_selftest()
	elif "--shot" in args:
		_shot(args[args.find("--shot") + 1] if args.find("--shot") + 1 < args.size() else "shot.png")


func _physics_process(delta: float) -> void:
	var input := Input.get_vector("ui_left", "ui_right", "ui_up", "ui_down")
	input += Vector2(float(Input.is_physical_key_pressed(KEY_D)) - float(Input.is_physical_key_pressed(KEY_A)),
			float(Input.is_physical_key_pressed(KEY_S)) - float(Input.is_physical_key_pressed(KEY_W)))
	if auto_walk > 0.0:
		input = Vector2(0.3, -1.0)
		auto_walk -= delta
	var direction := Vector3(input.x, 0.0, input.y)
	if direction.length() > 0.1:
		direction = direction.normalized()
		body.velocity.x = direction.x * SPEED
		body.velocity.z = direction.z * SPEED
		# the model faces +Z: turn it towards where it goes, smoothly
		model.rotation.y = lerp_angle(model.rotation.y, atan2(direction.x, direction.z), minf(1.0, 10.0 * delta))
		if player.current_animation != "walk":
			player.play("walk", 0.25)
	else:
		body.velocity.x = 0.0
		body.velocity.z = 0.0
		if player.current_animation != "idle":
			player.play("idle", 0.35)
	body.velocity.y = 0.0 if body.is_on_floor() else body.velocity.y - 9.8 * delta
	body.move_and_slide()
	_follow(delta)


func _follow(delta: float) -> void:
	var target := body.position + Vector3(0.9, 1.45, 2.4)
	camera.position = camera.position.lerp(target, minf(1.0, 4.0 * delta))
	camera.look_at(body.position + Vector3(0, 0.95, 0))


func _add_world() -> void:
	var ground := StaticBody3D.new()
	var shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(80, 1, 80)
	shape.shape = box
	shape.position.y = -0.5
	ground.add_child(shape)
	var mesh := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2(80, 80)
	var grass := StandardMaterial3D.new()
	grass.albedo_color = Color(0.32, 0.42, 0.25)
	plane.material = grass
	mesh.mesh = plane
	ground.add_child(mesh)
	add_child(ground)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-50, 35, 0)
	sun.shadow_enabled = true
	add_child(sun)
	var env := WorldEnvironment.new()
	var e := Environment.new()
	e.background_mode = Environment.BG_COLOR
	e.background_color = Color(0.62, 0.72, 0.82)
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Color(0.7, 0.72, 0.78)
	e.ambient_light_energy = 0.6
	env.environment = e
	add_child(env)


func _selftest() -> void:
	var failed: Array[String] = []
	if springs == null or springs.setting_count < 15:
		failed.append("spring chains: %d" % (springs.setting_count if springs else 0))
	for anim: String in ["idle", "walk"]:
		if not player.has_animation(anim):
			failed.append("no " + anim)
	var start := body.position
	auto_walk = 2.0
	for i: int in 150:
		await get_tree().physics_frame
	var moved := body.position - start
	if moved.length() < 2.0 or absf(body.position.y) > 0.05:
		failed.append("walked %s" % str(moved))
	if player.current_animation != "idle":
		failed.append("back to idle: " + player.current_animation)
	print("SELFTEST OK" if failed.is_empty() else "SELFTEST FAILED: " + ", ".join(failed))
	get_tree().quit(0 if failed.is_empty() else 1)


func _shot(path: String) -> void:
	auto_walk = 2.5
	for i: int in 110:
		await get_tree().process_frame
	get_viewport().get_texture().get_image().save_png(path)
	print("SHOT ", path)
	get_tree().quit()
