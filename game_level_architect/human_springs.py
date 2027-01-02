"""Spring-bone chains for the human body's loose parts (skirts, coat tails, long hair): a ring of short bone chains
hanging from the hips (or the head) down the cloth or hair, and the loose vertices weighted to them. In Godot,
GlaModel.add_springs() puts a SpringBoneSimulator3D on every chain, with capsules around the legs and the back that
push the cloth and hair away, so it sways and lets the legs through instead of being pierced by them.

Chain bones are named <prefix>_c<column>_b<0..2>; <prefix> is cloth_skirt, cloth_coat or hair. Without a simulation
they just follow their parent bone, which is why springs are an option (Body: Human > Spring bones).
Everything is in the character's own (armature) space: it faces -Y, up is +Z.
"""

import math

import bpy
from mathutils import Vector

LINKS = 3                                                  # bones in a chain


def _activate(context, obj):
    for other in context.view_layer.objects:
        other.select_set(False)
    context.view_layer.objects.active = obj
    obj.select_set(True)


def remove_chains(context, rig, prefix):
    """Deletes the chain bones <prefix>_c*; -> how many."""
    doomed = [b.name for b in rig.data.bones if b.name.startswith(prefix + "_c")]
    if not doomed:
        return 0
    mode = rig.mode
    _activate(context, rig)
    bpy.ops.object.mode_set(mode='EDIT')
    for name in doomed:
        bone = rig.data.edit_bones.get(name)
        if bone is not None:
            rig.data.edit_bones.remove(bone)
    bpy.ops.object.mode_set(mode='OBJECT' if mode == 'EDIT' else mode)
    return len(doomed)


def make_chains(context, rig, prefix, lines, parent, centre):
    """One chain of LINKS bones along every (top, bottom) in `lines`, parented to the bone `parent` (a name, or a
    function of the chain's top giving one). `centre` (x, y) is the axis the chains hang around.
    -> [(angle, top, bottom, [bone names])], by angle."""
    remove_chains(context, rig, prefix)
    active = context.view_layer.objects.active
    _activate(context, rig)
    bpy.ops.object.mode_set(mode='EDIT')
    bones = rig.data.edit_bones
    chains = []
    for c, (top, bottom) in enumerate(lines):
        names, previous = [], bones.get(parent(top) if callable(parent) else parent)
        for k in range(LINKS):
            bone = bones.new("%s_c%02d_b%d" % (prefix, c, k))
            bone.head = top.lerp(bottom, k / LINKS)
            bone.tail = top.lerp(bottom, (k + 1) / LINKS)
            bone.parent = previous
            bone.use_connect = k > 0
            bone.use_deform = True
            names.append(bone.name)
            previous = bone
        angle = math.atan2(top.x - centre[0], -(top.y - centre[1]))
        chains.append((angle, top.copy(), bottom.copy(), names))
    bpy.ops.object.mode_set(mode='OBJECT')
    if active is not None:
        context.view_layer.objects.active = active
    return sorted(chains, key=lambda ch: ch[0])


def chain_weights(co, chains, centre):
    """Bone weights for a loose vertex at `co`: the two chains either side of it around the axis, and along each the
    bone it is at, blended with its neighbour near a joint. -> {bone name: weight}."""
    if not chains:
        return {}
    angle = math.atan2(co.x - centre[0], -(co.y - centre[1]))
    n = len(chains)
    angles = [ch[0] for ch in chains]
    # the chain just below and just above this angle (around the circle)
    after = next((i for i, a in enumerate(angles) if a >= angle), 0)
    before = (after - 1) % n
    a0, a1 = angles[before], angles[after]
    span = (a1 - a0) % (2 * math.pi) or 2 * math.pi
    f = ((angle - a0) % (2 * math.pi)) / span if n > 1 else 0.0
    weights = {}
    for index, share in ((before, 1.0 - f), (after, f)):
        if share <= 1e-3:
            continue
        _a, top, bottom, names = chains[index]
        t = max(0.0, min(1.0, (top.z - co.z) / max(top.z - bottom.z, 1e-6)))
        along = [max(0.0, 1.0 - abs(t * LINKS - (k + 0.5))) for k in range(LINKS)]
        if t * LINKS <= 0.5:
            along[0] = 1.0
        if t * LINKS >= LINKS - 0.5:
            along[-1] = 1.0
        total = sum(along) or 1.0
        for name, w in zip(names, along):
            if w > 0:
                weights[name] = weights.get(name, 0.0) + share * w / total
    return weights
