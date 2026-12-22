---
name: gmod-maps
description: Check, repair, optimise and publish Garry's Mod maps (VMF and BSP). Use for missing content in a map, renaming a compiled map, Hammer++ crashes, static prop limits, flickering surfaces, floating props, prop merging, dull or fullbright lighting, vbsp/vvis/vrad settings, displacements, comparing two compiles.
---

# Maps

If `python` prints no version, read "No working python" in the gmod-doctor skill.

Tool: `python "${CLAUDE_PLUGIN_ROOT}/tools/gmodkit.py"` (`vmf`, `bsp`). For drawing brushwork, leaks and running compiles, the separate project hammer-mcp fits; this skill covers what goes wrong around it.

## Before compiling: `vmf check map.vmf --game <GarrysMod>`

- **static-props**: 16,384 `prop_static` at most. The rest silently disappears, FPS looks great and is wrong. [tool]
- **hammer-memory**: Hammer++ crashed every time when all loaded models together passed about 2,048 MB of .vvd data (2,209 crashed, 1,904 did not). It is not RAM or VRAM. Keep an unmerged VMF for editing and merge only in the compile copy. [tool]
- **map-edge**: brushes beyond 16,352 units give "unbounded volume". [tool]
- **black-sky**: `sky_painted`/`painted` needs an `env_skypaint`. [tool]
- **duplicate-prop**, `vmf zfight`: flicker. Move one of the pair by 0.5-1 unit. Both geometry commands take `--box`, use it on large maps.
- `vmf floating` lists props with air below. Lamps and wall pieces are normal, let the user decide.
- **missing-model** although the Workshop addon is installed: Hammer does not read .gma files. Extract the addon to `garrysmod/addons/<name>`. The game itself reads them. [seen]

Edit values with `vmf set map.vmf --where model=models/x/tree* --set fademaxdist=3000 --apply --backup <folder>`: only those lines change. Hammer rewrites key order and brush format on save, so never edit by text position.

## Compile

`vbsp` -> `vvis` -> `vrad`. Final: `-final -StaticPropLighting -StaticPropPolys -TextureShadows` for vrad. Fast test: `vvis -fast`, `vrad -fast`. The 64-bit Hammer++ tools live in `bin/win64`.

Buildings look flat, dull or "low quality" after a new compile although textures did not change: the static prop lighting switches were missing. `bsp compare old.bsp new.bsp` shows "prop light files" dropping to 0. First rule out `mat_picmip` and `r_lod` on the user's side. [tool]

- Props black: see `$illumposition` in gmod-models. With `$bumpmap` static props use ambient light instead of vertex light. [guess]
- Displacements: Valve's vbsp stops at 2,048, Hammer++'s accepts more. Power 3 instead of 4 has a quarter of the triangles and cheaper physics. Holes are impossible: leave the tile out and cover the gap with a model. [tool]
- Two linked `prop_door_rotating` leaves that open the same way: "opens away from player" gives both the same turn; set a fixed direction per leaf. [seen]
- One model crashes vbsp or the game: replace half of the models with a small one, repeat until it is found. [tool]

## After compiling

1. `bsp check map.bsp --game <GarrysMod>`: missing models, materials, sounds, spawn, sky, lighting.
2. `bsp compare last_public.bsp new.bsp` before every upload. A map that is suddenly a third of the size lost something.
3. `bsp files map.bsp --addon <packed content>` lists what the map needs; `--missing` what is absent.
4. Keep one BSP per step so a change can be rolled back.

**Rename** with `bsp rename old.bsp new.bsp`. Renaming the file by hand breaks water and cubemap materials (they contain the map name). Rename .nav, .ain, the thumbnail and Lua references too. Server and clients need the identical file ("map differs from server"). [seen]

## Performance on the map

Order of value: draw calls, then visibility, then fog distance, then texture size.

- `vmf mergeplan` shows where merging props saves draw calls. It only helps when they share materials, so build texture atlases first. Merged pieces need new collision and must keep the shadow settings. Cells of 1,000-1,500 units keep culling useful. [tool]
- `fademindist`/`fademaxdist` on small props; no fade on silhouettes (towers, big trees).
- `env_fog_controller` with `farz` a little behind full fog cuts everything behind it.
- `func_occluder` on large walls, areaportals in doors, hint brushes for vvis; `func_detail` for small brushwork.
- Decorations as client-side models or static props, not entities: 8,192 edicts is the end of the server. [tool]

No match here? Read `references/cases.md` for more map cases.
