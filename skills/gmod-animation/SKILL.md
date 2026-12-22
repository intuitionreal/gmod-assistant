---
name: gmod-animation
description: Animations for Garry's Mod playermodels, weapons, NPCs and emotes. Use for SMD/FBX/PSA animation export, retargeting to ValveBiped, $includemodel animation packs, T-pose, character facing sideways, sliding feet, root motion, hit timing, emotes on any playermodel.
---

# Animation

If `python` prints no version, read "No working python" in the gmod-doctor skill.

Tool: `python "${CLAUDE_PLUGIN_ROOT}/tools/gmodkit.py" smd ...`

## Shared animation packs

A model can load sequences from another model with `$includemodel "me/anims/pack.mdl"`. The pack holds only a skeleton, a tiny dummy mesh and the sequences. A hundred characters then share one pack, and a new emote is one compile instead of a hundred.

- Bone names and parents must match between pack and model.
- Every variant of the character needs the include (male, female, merged body, LOD variant). A forgotten variant stands in T-pose. [tool]
- Server and client need the same pack, and clients must restart the game after it changes. [seen]
- Sequence names must be unique over all packs.
- `m_anm.mdl` / `f_anm.mdl` overrides reach all standard playermodels, but conflict with every other addon that does the same (wOS, for example). Say this to the user. [tool]

## Retarget to another skeleton

`smd retarget anim.smd --from-ref source_rest.smd --to-ref target_rest.smd out.smd`

- Unreal mannequin and Mixamo names map to ValveBiped automatically; other skeletons need `--map map.json`.
- Both rest files must show the same pose. A-pose against T-pose gives arms that are off by exactly that difference.
- Proportions stay those of the target; hip movement scales with the height of the hips. Hands may not meet on a two-handed weapon afterwards: correct the off hand with IK in Blender or in the QC (`$ikchain`, `ikrule`).
- Test with an animation retargeted onto its own skeleton: the result must be identical.

## Traps

- Character walks sideways: studiomdl rotates sequences by 90 degrees relative to the reference. Correct the animation frames (root yaw -90), not the rest pose. [tool]
- Look at one frame in the middle, not only frame 0: many exports have the rest pose there.
- Upper-body gestures need a weight list (`$weightlist`) and `AddVCDSequenceToGestureSlot` or `AddLayeredSequence`; without it the legs freeze.
- Bone manipulation (`ManipulateBonePosition`) works in the parent's axes. Scaling a bone does not scale its children. [seen]
- A playermodel that has no matching sequence returns -1 from `LookupSequence`: check it and fall back.
- Blend in and out 0.15-0.25 s; hard cuts are what people call "robotic".

## Movement and hit timing

`smd rootmotion anim.smd --bone pelvis --fps 30` prints distance, speed and the frame where movement ends. GMod does not move players by root motion:

1. Make an in-place copy (`--out`).
2. Move the player in code over the same window (`SetupMove`/`FinishMove` with a predicted velocity, not `SetPos` per tick).
3. Apply damage at the hit frame / total frames x duration / playback rate.
4. Footsteps, swings and effects at their frames: `{ event 5004 frame "sound" }` in the QC, or a Lua table by cycle.

A leap that ends inside the enemy: stop at the target's hull radius instead of the full distance. [seen]
