# ------------------------------------------------------------------------------
# Door panels in Round rooms: one per opening of the ring, hinged inside the frame, turned along the wall
# ------------------------------------------------------------------------------
import math
print("\n--- Round room door panels ---")
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
_rp_keep = (scene.wfc_room_shape, scene.wfc_seed, scene.wfc_random_seed, scene.wfc_height, scene.wfc_width, scene.wfc_length,
            scene.wfc_tile_size, scene.wfc_generate_door_panels, scene.wfc_door_panel_angle, scene.wfc_round_wall_style)
(scene.wfc_room_shape, scene.wfc_seed, scene.wfc_random_seed, scene.wfc_height, scene.wfc_width, scene.wfc_length,
 scene.wfc_tile_size, scene.wfc_generate_door_panels, scene.wfc_door_panel_angle) = ('ROUND', 21, False, 1, 22, 22, 2.0, True, 0.0)
for _style in ('MASONRY', 'CLASSIC'):
    scene.wfc_round_wall_style = _style
    for _op in ("generate_game_blueprint", "generate_level_walls", "generate_level_doors"):
        getattr(bpy.ops.object, _op)()
    _rp = [o for o in bpy.data.objects if o.name.startswith(addon.DOORS_ROUND_OBJECT_NAME) and "_Panel_" in o.name]
    _frames = [o for o in bpy.data.objects if o.name.startswith(addon.DOORS_ROUND_OBJECT_NAME) and "_Panel_" not in o.name]
    check("Round rooms (%s walls): every opening of the ring gets a door panel with a handle" % _style.lower(),
          len(_rp) >= 2 and all(len(o.data.vertices) == 16 for o in _rp), "%d panels" % len(_rp))
    check("Round rooms (%s walls): frames come from the ring itself when it is masonry, from the doors step otherwise" % _style.lower(),
          (not _frames) if _style == 'MASONRY' else bool(_frames))
    _heights = {round(o.location.z, 3) for o in _rp}
    check("Round rooms (%s walls): the panels stand on the floor" % _style.lower(), all(abs(z % scene.wfc_level_height) < 0.6 for z in _heights), str(_heights))
_closed = {o.name: o.rotation_euler.z for o in _rp}
scene.wfc_door_panel_angle = math.radians(40.0)
bpy.ops.object.generate_level_doors()
_rp2 = [o for o in bpy.data.objects if o.name.startswith(addon.DOORS_ROUND_OBJECT_NAME) and "_Panel_" in o.name]
check("Round rooms: Open turns the panels by the angle on their hinges",
      _rp2 and all(abs(o.rotation_euler.z - _closed[o.name] - math.radians(40.0)) < 1e-5 for o in _rp2 if o.name in _closed))
scene.wfc_generate_door_panels = False
bpy.ops.object.generate_level_doors()
check("Round rooms: no panels when Generate Door Panels is off",
      not [o for o in bpy.data.objects if o.name.startswith(addon.DOORS_ROUND_OBJECT_NAME) and "_Panel_" in o.name])
(scene.wfc_room_shape, scene.wfc_seed, scene.wfc_random_seed, scene.wfc_height, scene.wfc_width, scene.wfc_length,
 scene.wfc_tile_size, scene.wfc_generate_door_panels, scene.wfc_door_panel_angle, scene.wfc_round_wall_style) = _rp_keep
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
