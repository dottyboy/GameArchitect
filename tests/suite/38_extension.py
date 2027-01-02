# ------------------------------------------------------------------------------
# The extension manifest (Blender 4.2+) stays in step with bl_info
# ------------------------------------------------------------------------------
print("\n--- Extension manifest ---")
import os as _os
import tomllib as _tomllib

_mpath = _os.path.join(_os.path.dirname(addon.__file__), "blender_manifest.toml")
with open(_mpath, "rb") as _f:
    _man = _tomllib.load(_f)
check("Extension: the manifest's version is bl_info's version", _man.get("version") == ".".join(str(n) for n in addon.bl_info["version"]),
      "%s vs %s" % (_man.get("version"), addon.bl_info["version"]))
check("Extension: id, minimum Blender and licence match the add-on",
      _man.get("id") == "game_level_architect" and _man.get("blender_version_min") == "%d.%d.0" % addon.bl_info["blender"][:2]
      and _man.get("license") == ["SPDX:" + addon.bl_info["license"]], str(_man))
check("Extension: tagline and permission texts fit Blender's 64 characters, no closing full stop",
      len(_man["tagline"]) <= 64 and not _man["tagline"].endswith(".")
      and all(len(v) <= 64 and not v.endswith(".") for v in _man.get("permissions", {}).values()), str(_man.get("permissions")))
