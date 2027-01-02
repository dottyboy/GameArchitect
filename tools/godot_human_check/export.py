import bpy, sys, os, importlib.util
addon_dir, lib, out = sys.argv[sys.argv.index("--") + 1:][:3]
spec = importlib.util.spec_from_file_location("game_level_architect", os.path.join(addon_dir, "__init__.py"))
a = importlib.util.module_from_spec(spec); sys.modules[spec.name] = a; spec.loader.exec_module(a); a.register()
for name, g, hair, hc, top, bottom, feet, eyes in (("woman", 0.0, "WAIST", (0.45, 0.28, 0.1), "SHIRT", "SKIRT", "BOOTS", "GREEN"),
                                                  ("man", 1.0, "SHORT", (0.08, 0.05, 0.03), "COAT", "TROUSERS", "SHOES", "BLUE")):
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    rig = a.human_body.build_human(bpy.context, sliders={"gender": g}, eye_colour=eyes)
    rig["gla_springs"] = os.environ.get("GLA_SPRINGS", "1") == "1"
    a.human_hair.add_hair(bpy.context, rig, hair, hc)
    a.human_clothes.dress(bpy.context, rig, top, bottom, feet, {"top": (0.35, 0.05, 0.05) if g < 0.5 else (0.2, 0.15, 0.08), "bottom": (0.05, 0.06, 0.15), "feet": (0.05, 0.03, 0.02)})
    names = a.animate_humanoid(bpy.context, rig, lib)
    # keep the export small: a few clips
    keep = {"idle_neutral", "walk", "run", "sit", "cheer"}
    for t in list(rig.animation_data.nla_tracks):
        if t.name not in keep:
            rig.animation_data.nla_tracks.remove(t)
    a.export_humanoid(bpy.context, rig, os.path.join(out, name + ".glb"))
    print("EXPORTED", name, sorted(keep & set(names)))
