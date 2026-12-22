---
name: gmod-import
description: Bring models, characters, clothes, weapons, monsters, NPCs, mounts, pets or whole maps from another game or engine (Unreal, Unity, CryEngine, Source 2, Blender, FBX, glTF, PSK) into Garry's Mod. Use when someone asks how to port, rip, convert or import something to GMod.
---

# Import from another game

Tool: `python "${CLAUDE_PLUGIN_ROOT}/tools/gmodkit.py" <group> <command>`. If `python` prints no version, read "No working python" in the gmod-doctor skill.

Read gmod-models for compiling, gmod-textures for materials, gmod-animation for movement.

## 0. Before starting

- `gmodkit.py engine detect "<game folder>"` names the engine and the tool that opens it.
- Ask what it is for. Private use and Workshop publishing are different questions; another studio's assets can get an item removed. Prefer free assets (CC0, CC-BY) when the user wants to publish.
- Encrypted archives: stop. Do not look for keys or bypasses.
- Do one object completely, look at it in game, then automate the rest.

## 1. Units and axes

1 Source unit = 1.905 cm. Unreal centimetres x 0.525. A person is about 72 units, a door 108 high. A map ends at +-16,384 units (about 624 m across). Use `smd scale in.smd out.smd --from cm`. [tool]

Going from a left-handed engine (Unreal, Unity) to Source mirrors one axis. After mirroring, triangle order must be swapped too, or everything is inside-out. Check a good and a bad example with `smd check`. [seen]

## 2. Mesh

- Take the highest source LOD that stays below 65,536 vertices. A lower LOD may use other materials that were never exported, and the last LOD of trees is often a flat card that needs the game's own shader. [seen]
- Decimating walls opens thin cracks. Use the full mesh plus real LODs (`tools/blender/make_lods.py`). [tool]
- Exported material slots can be in a different order than the mesh sections. Check one multi-material object before the batch. [seen]
- Assembled buildings: apply the parent transforms once, not twice; some formats already store world space. [tool]

## 3. Characters and clothes

- Split head, body, hair and each garment into own models. Each has its own bone and vertex budget. Attach with `SetParent(ply)` + `AddEffects(EF_BONEMERGE)`.
- Every part needs the same bone names and hierarchy: `smd check clothes.smd --ref body.smd`. Bones that the body lacks do not follow, so skin pokes through: move their weights to the nearest existing parent. [tool]
- Skin still pokes out: hide body parts below clothing (bodygroups or a masked body texture), do not only inflate the clothes. Check standing, running, crouching and sitting, from behind too. A V-neck must not hide the chest it leaves open. [seen]
- Attached parts drawn before the body use old bones when the body is rotated at draw time: rotate and call `SetupBones` once, before parts are drawn. [seen]
- Bonemerged parts fire Pre/PostPlayerDraw again. Guard against re-entry. [tool]
- Hair needs `$alphatest` for the solid part; pure `$translucent` hair sorts wrongly. Hair that shimmers in the distance has no mips or empty (black) colour behind the alpha. [seen]
- Eyes: a black or white gap means the eye mesh and the lid use different scale or bone; compare rest poses.

## 4. Weapons and items

- Keep the grip at the model origin, blade along one fixed axis, and set the hand offset in Lua, so the same model works in hand, holstered and on the ground.
- World model on the hand: parent to `ValveBiped.Bip01_R_Hand`, get the matrix with `GetBoneMatrix`, draw at the offset.
- Holsters: list the models with short ids, not full paths in one network string (511 characters limit). [seen]
- One effect wrong side: mirrored hand bones have mirrored axes. [seen]

## 5. Monsters, NPCs, mounts, pets

- NextBot: needs a navmesh (`nav_generate`), `ENT:RunBehaviour`, sequences for idle, walk, run, attack, hit, death, and a collision box that fits. Match `loco:SetDesiredSpeed` to the animation speed from `smd rootmotion`, or feet slide.
- Damage at the frame where the weapon hits, not at the start of the sequence. Take it from the source game's notifies or read it off the animation.
- Many of them: see gmod-performance (sleep far ones, precache, one shared animation pack).
- Mount: seat attachment on the back, rider parented to it, rider animation on the rider's skeleton. Test the rider for every playermodel family.

## 6. Whole maps

Use props for buildings, brushes only for floors, simple walls and the sealed outer shell. Terrain: displacements, not one giant model. Continue with gmod-maps. Source games: see `engine detect` (BSPSource, Crowbar).

No match here? Read `references/cases.md` for more import cases and the order for a character.
