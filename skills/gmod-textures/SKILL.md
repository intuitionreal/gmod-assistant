---
name: gmod-textures
description: Textures and materials for Garry's Mod - VTF, VMT, purple-black checkerboard, black props, PBR conversion, normal maps, alpha, size reduction, duplicate textures, effect sprites drawn as squares. Use for VTFEdit/VTFCmd problems, texture memory, or converting DDS/PNG/TGA to Source.
---

# Textures and materials

If `python` prints no version, read "No working python" in the gmod-doctor skill.

Tool: `python "${CLAUDE_PLUGIN_ROOT}/tools/gmodkit.py" vtf ...`

## Purple-black

`mdl check --game` or `bsp check --game` tells which .vmt or .vtf is missing and where it was looked for. Then:

- .vmt exists, still purple: wrong `$cdmaterials`, or the texture path inside the .vmt is wrong (no `materials/`, no extension).
- Texture belongs to another game's content that the player has not mounted: ship it or change it. [tool]
- Size not a power of two, or BC7/BC5 data: `vtf check` reports both. [seen]
- Only purple at a distance or only close: another LOD uses a material that was not exported. [seen]
- Copied but skipped by the installer script: compare file counts after installing. [seen]

## Converting

Use VTFEdit Reloaded or VTFCmd. DXT1 without alpha, DXT5 with alpha, BGRA8888 for UI and soft gradients. Traps: VTFCmd fails silently on mixed `/` and `\` in paths; on Turkish Windows it lower-cases I to a dotless i in file names; `x.vtf.png` becomes `x.vtf.vtf`. Count outputs against inputs. [tool]

PBR to Source:

- `$basetexture` = base colour. Metals keep their colour in the specular map and have black base colour: build the base from it. [tool]
- Unreal/DirectX normals fit Source as they are; OpenGL normals need the green channel inverted. Bumps that look like dents are the sign.
- Roughness inverted into the normal map's alpha drives `$phong` with `$phongboost` and `$phongfresnelranges`. Do it on hero objects only.
- Material empty after export: the texture is set in the parent material. Merge the parent chain. [seen]
- Texture alpha may hold height, roughness or a blend mask instead of opacity. Decide by the source material's blend mode, not by the file name. Wrong choice = floors with holes, invisible furniture. [seen]
- `$alphatest 1` for leaves, hair, fences; `$translucent 1` for glass and smoke; `$additive 1` for glow; `$nocull 1` for thin cards.
- Window glass on the edge of a map shows the void behind: make it opaque, it is cheaper too. [seen]

## Effects drawn as squares

- Additive materials ignore alpha: multiply colour by alpha before saving. [seen]
- `Material("x.png")` loses alpha in 3D drawing. Ship effect textures as VTF. [seen]
- 2D UI images that are drawn much smaller look jagged without mips: make a VTF with mips. [seen]

## Memory

1. `vtf check <folder> --max 1024` lists large, uncompressed, mip-less and wasteful files.
2. `vtf dxt1 --apply --backup <folder>` halves DXT5 files whose alpha is fully opaque; colours stay bit-identical. [tool]
3. `vtf shrink --max 512 --apply --backup <folder>` drops the largest mips without re-encoding. Try normal maps and small props first, keep hero buildings.
4. `vtf dupes` finds copies. Point the .vmt files at one, then run the model check before removing anything.

Texture size mostly costs memory, download and loading time. Low FPS usually comes from draw calls (gmod-performance). [tool]

No match here? Read `references/cases.md` for more texture cases.
