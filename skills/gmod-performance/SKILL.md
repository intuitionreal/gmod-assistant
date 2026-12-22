---
name: gmod-performance
description: Measure and improve Garry's Mod FPS, server tick and stutter. Use for lag, low FPS with many players, bot benchmarks, LOD creation, heavy hooks, many NextBots, first-appearance hitches, draw calls, "is my server ready for 128 players".
---

# Performance

Tool: `python "${CLAUDE_PLUGIN_ROOT}/tools/gmodkit.py" <group> <command>`. If `python` prints no version, read "No working python" in the gmod-doctor skill.

Measure, change one thing, measure again at the same spot. Without numbers the honest answer is "I do not know yet".

## Measure

Copy `${CLAUDE_PLUGIN_ROOT}/templates/lua/gk_bench.lua` to a test addon (ask first).

- Server: `gk_bench_server 20` with `bot` players. Target tick time is 1000/tickrate ms, for example 15.2 ms at 66.
- Client: `gk_bench_client 20` while looking at the crowd. Bots have no client, so FPS needs a real one. Wait 20 seconds after loading. Three runs, compare medians and the 99% value (stutter).
- `gk_hooks 10` / `gk_hooks_sv 10`: which hook handlers cost time.
- FPS stuck at 59, 149 or 300 is a limit (`fps_max`, vsync, driver), not load.
- Engine view: `+showbudget`, `mat_wireframe 1`, `r_drawothermodels 0` to see what a group costs.
- Dead bots, telefrags and spawn piles falsify results. An empty dedicated server sleeps: `sv_hibernate_think 1`. [tool]

3,800-5,100 draw commands per frame gave about 25-50 FPS on our test machine; texture size hardly mattered. [tool]

## Characters

Cost = parts x materials x players. A body with 12 clothing parts and 20 materials is 20 draw calls, plus shadows.

1. LODs for every part, hair first. `blender -b --factory-startup -P ${CLAUDE_PLUGIN_ROOT}/tools/blender/make_lods.py -- mesh.smd out 0.5 0.25 0.1`, then `$lod`.
2. Check that the LODs ever appear: `mdl info` prints `lod_switch`. Distance in units is about value x 9.6 (1920 wide, FOV 90; wider screens and zoom push it out). 100 = 960 units, 250 = 2,400, 1500 = 14,400, which never happens in practice; 12 = 115 pops in your face. [tool]
3. Beyond 1,000-1,500 units hide small parts (rings, belts, eyes, holsters), never the main clothes, or people look naked.
4. Bonemerged parts call Pre/PostPlayerDraw again with flags 0. Hooks that do work there run once per part instead of once per player. Leave early for those calls: 127 bots went from 15 to 21 FPS from this and capped eye/hair drawing. [tool]

## Lua

`lua check` marks work done every frame. Usual cures: cache entity lists in a 0.25-1 s timer, use `player.Iterator()`, create materials and fonts once, compare squared distances, stop HUD work when nothing is visible, send network data on change only.

NW2 variables on every player are cheap to read and expensive to change often. Use net messages to those who need them.

## Monsters and NPCs

- First appearance hitch: nothing was loaded. `gk_precache.lua` loads a list slowly after joining. [guess: helps, measure it]
- Many NextBots: `gk_nextbot_lod.lua` puts far ones to sleep. Stand-ins for far NextBots, together with cleaned-up server hooks, took one 128-bot test from 31 to 15 ms per tick; the share of each was not measured. Spawn them near players only and remove them when nobody is around. [tool]
- Cheap path updates: recompute 2-4 times per second, not every tick; spread bots over ticks.
- Share textures between variants and keep 512 for normal monsters, 1024 for bosses.
- Do not run pathfinding and `FindInSphere` for each bot; build one player list per tick and share it.

## Report

Give before and after in the same table with place, number of players and settings. Say what was not measured.
