---
name: gmod-models
description: Diagnose, compile and repair Source models for Garry's Mod. Use for ERROR models, 0-byte .mdl, inside-out or invisible faces, studiomdl errors, QC files, bone/vertex limits, eyeballindex, black props, $collisionmodel, missing or welded collision, invisible walls.
---

# Models

If `python` prints no version, read "No working python" in the gmod-doctor skill.

Tool: `python "${CLAUDE_PLUGIN_ROOT}/tools/gmodkit.py"` (`mdl`, `smd`, `phy`).

## Diagnose a compiled model

`mdl check <file or folder> --game <GarrysMod>` reads .mdl/.vvd/.vtx and says what is wrong. `mdl info` lists bones, materials, LODs. Findings and what they mean:

- **broken-mdl, 0 bytes**: the compile failed, usually too many vertices. [tool]
- **eyeballindex**: a merge or patch tool left a negative offset. Newer GMod validates offsets and shows ERROR for the whole body, without face and animation, while clothes stay fine. Recompile, or patch the offset of that model record to a valid non-negative value. [seen]
- **checksum**: files of two different compiles are mixed. Copy all files of one compile. [tool]
- **missing-include**: an animation pack is not shipped; the model stands in T-pose. [tool]
- **inside-out**: `mdl winding <folder>` lists them; `--apply --backup <folder>` swaps the triangle order in the .vtx, no recompile needed. Never flip normals to fix this: lighting turns wrong as well. Thin cards (hair, leaves) are double-sided and show as "mixed", that is normal. [seen]

`util.IsValidModel` on the client is false for models the server never precached. That alone does not mean the file is broken. [tool]

## Compile

`smd check` first, then `smd qc mesh.smd out.qc --model me/thing.mdl --materials models/me/thing --kind static|prop|character --collision col.smd --lod lod1.smd`.

Compile with `bin/win64/studiomdl.exe -nop4 -game <GarrysMod>/garrysmod file.qc`, and compile into a test folder that has its own `gameinfo.txt` when trying things out. studiomdl can print "Completed" and still write a useless file, so run `mdl check` on the result.

Limits: our compiles failed above 65,536 vertices counted over ALL LODs (finished models with more exist, so for a compiled file it is a warning, not an error); 128 bones in Valve's compiler, current GMod loads up to 256; 3 bone weights per vertex; 96 flex controllers; "int24 conversion out of range" means too big, split. [tool]

- Too many vertices: split into several `$body` parts or models, or start from a lower source LOD.
- `$lod` needs its braces on separate lines. The number is not a distance: distance is about number x 9.6. `smd qc` picks it from the size of the mesh. [tool]
- studiomdl turns static meshes by 90 degrees. If merged pieces are scattered on the map, use `$origin 0 0 0 -90` or correct the yaw. [tool]
- A prop that swings around a far point in Hammer has its origin outside the mesh: centre the mesh, move the entity by the same amount. [tool]
- Static prop black or half black: the light sample point is below ground. Set `$illumposition` to a point above it. [seen]
- Material names above ~60 characters get cut and collide: shorten and add a hash. [tool]
- Windows paths above 260 characters break compilers: work in a short folder. [tool]

## Collision

1. A static prop needs its own simple mesh. For furniture and buildings made of loose parts: `smd boxes mesh.smd col.smd`. For one organic shape use CoACD or V-HACD and join the pieces.
2. The collision mesh must be **smooth shaded**. studiomdl joins triangles by position and normal; with flat normals every face becomes a separate flat piece ("2-dimensional geometry") and the collision is lost. [tool]
3. QC: `$collisionmodel "col.smd" { $concave $maxconvexpieces N }`, braces on own lines, N at least the number of pieces.
4. Compare with `phy info model.phy --smd col.smd`. Fewer pieces than written means studiomdl welded neighbours into one big solid: invisible walls. Leave a small gap (0.05-0.1 units) between pieces. [seen]
5. Keep it cheap. 17,000 pieces cost 533-1240 microseconds per player trace, 900 pieces 134-244. [tool]
6. vbsp or the game fails on one model with an IVP error: halve the pieces until the bad one is found, then drop or thicken it. [tool]

No match here? Read `references/cases.md` for more model and collision cases.
