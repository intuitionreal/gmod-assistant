# GMod Assistant – Your dev partner for Garry's Mod addons, maps, models & Lua

**Models, characters, animations, textures, sounds, effects, maps, GLua, Helix, performance and Workshop. Say what you want to make or what is broken. Claude checks your real files and works through it with you.**

[Türkçe açıklama](README.tr.md) · MIT license · Python 3.9+, no other packages

---

## What is this?

A plugin with **10 skills** and a **command line tool** (`gmodkit`) for people who make models, maps, addons or servers for Garry's Mod.

Claude already knows Lua. What it does not know is why *your* model shows ERROR on your friend's PC. That answer is inside binary files: a missing material, a reversed triangle, a string cut at 511 characters. `gmodkit` reads those files, and the skills tell Claude what the result means and what to do next.

The skills come from the problems met while building a large Garry's Mod roleplay server: characters, clothes, monsters, houses, a big map, crowds of bots and Workshop releases. Most notes say how sure they are: **[seen]** confirmed in game, **[tool]** confirmed by a compiler or measurement, **[guess]** not confirmed.

## Things you can ask

**Import and build**

> Bring this armoured character from Unreal into GMod. Body, hair and armour as separate parts, no skin poking through, and lighter versions for the distance.

> Make the ready-made animations I downloaded work on normal GMod playermodels. Put them all in one pack and find the exact moment the sword hits.

> Make a NextBot from this monster model that walks, chases and attacks. Damage should land when the weapon does.

**Find the cause**

> I recompiled my map and the buildings look dull. Compare the old and the new BSP: what changed?

> Scan every model in my addon: which will be ERROR, which are inside-out, which textures are missing? Make a backup and repair what you can.

> Players stand in mid-air in some places and hit invisible walls in others. Which model has broken collision?

**Performance**

> With 60 players my FPS drops to 20. Measure first, find what costs the most, then fix one thing at a time and show me the difference.

**Release**

> Split my 6 GB of content into Workshop parts. Before I upload, find the files my friends would miss and any password or webhook I left inside.

**These are only examples.** Ask anything about Garry's Mod: something you want to make, an error you cannot solve, a topic you do not understand, or just an idea. You do not need the technical terms, use your own words. A screenshot or the error from the console helps to find the cause faster.

Some jobs the tool does directly. For big jobs, such as a character or a NextBot, Claude follows the guides and works through it with you step by step. It is not one click, and you check the result in game.

## Install

In Claude Code:

```
/plugin marketplace add intuitionreal/gmod-assistant
/plugin install gmod-assistant@gmod-assistant
```

These commands need [Git](https://git-scm.com). On Windows: `winget install Git.Git`, then restart Claude Code.

**Without Git:** Code > Download ZIP, unpack it to a folder you keep, then:

```
/plugin marketplace add C:\path\to\gmod-assistant-main
/plugin install gmod-assistant@gmod-assistant
```

Open a new session and describe your problem. You do not have to name a skill.

Windows is the main target, because the Garry's Mod compilers are Windows programs. If `python` only opens the Microsoft Store, install Python from python.org.

## The skills

| Skill | Helps with |
|---|---|
| **gmod-doctor** | Start: from the symptom to the cause, safety rules, setup errors |
| **gmod-models** | ERROR, inside-out or invisible faces, studiomdl, QC, limits, collision, invisible walls |
| **gmod-import** | Characters, clothes, weapons, monsters, mounts, pets and maps from Unreal, Unity, CryEngine, Source or Blender |
| **gmod-animation** | Retargeting to ValveBiped, `$includemodel` packs, T-pose, sideways walking, root motion, hit timing |
| **gmod-textures** | VTF/VMT, purple-black, PBR to Source, alpha, normal maps, memory |
| **gmod-audio-fx** | WAV problems, loops, rebuilding particle effects in Lua |
| **gmod-maps** | Missing content, renaming a BSP, Hammer++ crashes, flicker, prop limits, dull lighting |
| **gmod-performance** | Measuring with bots, LODs, heavy hooks, many NextBots, first-appearance hitches |
| **gmod-lua-helix** | GLua and Helix traps, HTML menus, tests and menu previews without starting the game |
| **gmod-workshop** | Whitelist errors, splitting large addons, "works only on my PC", safe updates |

## The tool works without Claude too

```
python tools/gmodkit.py mdl check   <addon>  --game "C:\...\GarrysMod"    ERROR causes, missing textures, limits
python tools/gmodkit.py mdl winding <addon>                               inside-out models, can repair them
python tools/gmodkit.py vtf check   <addon>                               broken, huge or wasteful textures
python tools/gmodkit.py bsp check   map.bsp  --game "C:\...\GarrysMod"    what the map needs and what is missing
python tools/gmodkit.py bsp compare old.bsp new.bsp                       what changed between two compiles
python tools/gmodkit.py bsp rename  old.bsp new.bsp                       rename without recompiling
python tools/gmodkit.py vmf check   map.vmf  --game "C:\...\GarrysMod"    limits, duplicates, Hammer memory
python tools/gmodkit.py smd retarget anim.smd --from-ref a.smd --to-ref b.smd out.smd
python tools/gmodkit.py lua check   <addon>  --game "C:\...\GarrysMod"    syntax and known traps
python tools/gmodkit.py lua preview menu.lua --game "C:\...\GarrysMod" --call "OpenMenu()" --out menu.svg
python tools/gmodkit.py addon check <addon>                               ready for the Workshop? any leaked keys?
```

`--help` lists every command. Also included: `templates/lua` (benchmark, error log, precache, NextBot sleep) and `tools/blender/make_lods.py` (LOD meshes).

## Is it safe?

- Checks only read.
- Commands that change your files do nothing until you add `--apply`, and they copy the originals to a backup folder first. `safe restore` puts them back.
- The skills tell Claude to ask before deleting, overwriting or uploading anything.
- `gmodkit` never uses the internet. It never uploads to the Workshop.

## Limits

- It cannot see your game. "The tool finds nothing" is not the same as "it looks right in game".
- The Lua test mode imitates a part of the GMod API. Menu previews estimate fonts and do not show textures.
- Version 0.1: the files in `templates/lua` were checked offline but not on a live server. LOD meshes compile, but how they look in game is not tested yet.
- No encrypted games, no copy protection, and no game assets in this repository. You are responsible for the rights to what you import and publish.

## Works well with

Drawing brushwork and compiling maps: hammer-mcp. Decompiling: Crowbar and BSPSource. Unpacking engines: FModel (Unreal), AssetRipper (Unity).

## Help improve it

Open an issue with the console line, a screenshot and the output of the matching `check` command. Do not attach files you have no rights to. `python -m unittest discover tests` runs without Garry's Mod; it builds its own tiny models, textures and maps.

Not affiliated with Facepunch, Valve or Anthropic.
