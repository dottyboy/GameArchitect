# Human demo

A dressed human from Game Architect walking on a plain in Godot 4.7 or newer: WASD or the arrow keys.
Her skirt and long hair hang on spring bones, which `GlaModel.add_springs()` (a copy of
`godot/addons/gla_import/gla_model.gd`) sets up, so they sway and keep off her legs.

    godot --path . --import     # once
    godot --path .

`character/heroine.glb` comes from `tools/make_godot_human_demo.py` (Blender with the MPFB extension): the body is
MPFB's (CC0), the hair, clothes, spring chains and the two animations (idle, walk) are Game Architect's own.
