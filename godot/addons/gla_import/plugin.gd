@tool
extends EditorPlugin
## Project > Tools > Import Game Architect package...: pick the .json, get <name>.tscn next to it.

const MENU := "Import Game Architect package..."
const VEHICLE_MENU := "Make drivable vehicle from .glb..."
const GlaLevel := preload("gla_level.gd")
const GlaVehicleScript := preload("gla_vehicle.gd")

var dialog: EditorFileDialog
var vehicle_dialog: EditorFileDialog


func _enter_tree() -> void:
	dialog = EditorFileDialog.new()
	dialog.file_mode = EditorFileDialog.FILE_MODE_OPEN_FILE
	dialog.access = EditorFileDialog.ACCESS_RESOURCES
	dialog.filters = PackedStringArray(["*.json ; Game package"])
	dialog.title = MENU
	dialog.file_selected.connect(_import)
	EditorInterface.get_base_control().add_child(dialog)
	add_tool_menu_item(MENU, func() -> void: dialog.popup_centered_ratio(0.6))
	vehicle_dialog = EditorFileDialog.new()
	vehicle_dialog.file_mode = EditorFileDialog.FILE_MODE_OPEN_FILE
	vehicle_dialog.access = EditorFileDialog.ACCESS_RESOURCES
	vehicle_dialog.filters = PackedStringArray(["*.glb ; Game Architect vehicle"])
	vehicle_dialog.title = VEHICLE_MENU
	vehicle_dialog.file_selected.connect(_make_vehicle)
	EditorInterface.get_base_control().add_child(vehicle_dialog)
	add_tool_menu_item(VEHICLE_MENU, func() -> void: vehicle_dialog.popup_centered_ratio(0.6))


func _exit_tree() -> void:
	remove_tool_menu_item(MENU)
	dialog.queue_free()
	remove_tool_menu_item(VEHICLE_MENU)
	vehicle_dialog.queue_free()


## <name>.glb -> <name>_drivable.tscn next to it: a GlaVehicle with the model under it.
func _make_vehicle(glb_path: String) -> void:
	var out: String = glb_path.get_basename() + "_drivable.tscn"
	var error: String = GlaVehicleScript.save_scene(glb_path, out)
	if error:
		push_error("Game Architect: " + error)
		return
	EditorInterface.get_resource_filesystem().scan()
	EditorInterface.open_scene_from_path(out)


func _import(json_path: String) -> void:
	var out: String = json_path.get_basename() + ".tscn"
	var error: String = GlaLevel.save_scene(json_path, out)
	if error:
		push_error("Game Architect: " + error)
		return
	EditorInterface.get_resource_filesystem().scan()
	EditorInterface.open_scene_from_path(out)
