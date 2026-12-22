---
name: gmod-doctor
description: Start here for any Garry's Mod problem or project. Maps what people see (ERROR model, purple-black, inside-out, invisible wall, flickering, lag, Hammer crash, "works for me but not for my friend") to a cause and the right tool, and sets the safety rules for changing files. Use for GMod, Garry's Mod, Hammer++, Source SDK, Helix, DarkRP, addon or Workshop troubleshooting.
---

# GMod doctor

The user usually describes a symptom, not a cause. Find the cause in the files before you suggest a fix.

## Tool

`python "${CLAUDE_PLUGIN_ROOT}/tools/gmodkit.py" <group> <command> --help` (Python 3.9+, nothing to install). If the variable is empty, the tool is two folders above this file. Checks never write. `--game` is the GarrysMod install folder; ask for it once, or look in Steam's `libraryfolders.vdf`.

### No working `python`

On Windows `python` is often only a Microsoft Store shortcut: `python --version` prints no version. Then try, in this order, and use the first one that prints 3.9 or newer, with its full path in quotes:

1. `py -3 --version`
2. a path named in the user's or the project's CLAUDE.md, or a `.venv`/`pyvenv` folder there (`Scripts\python.exe`)
3. `%LOCALAPPDATA%\Programs\Python\Python3*\python.exe`
4. Blender's own Python: `<Blender folder>\<version>\python\bin\python.exe` (Blender 3.1 or newer; look in `C:\Program Files\Blender Foundation` and next to a known `blender.exe`)

Nothing found: tell the user to install Python from python.org or with `winget install Python.Python.3.13`, and ask before you run that yourself.

## Symptom table

| User says | Usual causes, in this order | First step | Skill |
|---|---|---|---|
| red ERROR | file missing for that player; .vvd/.vtx missing or from another compile; negative eyeballindex; path cut in a long network string | `mdl check <file> --game` | gmod-models |
| purple-black | .vmt/.vtf not shipped; wrong `$cdmaterials`; texture from a game the player has not mounted; size not a power of two; BC7 | `mdl check` or `bsp check` | gmod-textures |
| "I can see inside it", half a building missing | triangle order reversed; missing `$nocull` on thin cards | `mdl winding` | gmod-models |
| works for me, not for others | loose file on the author's PC, never uploaded | same check with `--no-workshop`, then against the packed parts | gmod-workshop |
| invisible wall, standing on air | collision pieces welded together | `phy info x.phy --smd col.smd` | gmod-models |
| walks sideways, T-pose, limbs apart | 90 degree studiomdl turn; missing `$includemodel`; bone names differ | `mdl check`, `smd check --ref` | gmod-animation |
| skin pokes through clothes | clothes weighted to bones the body does not have; body not hidden under clothes | `smd check --ref body.smd` | gmod-import |
| flickering surfaces | two faces at the same height; duplicate props | `vmf check`, `vmf zfight` | gmod-maps |
| parts pop in when close | LOD or fade distance too short | `mdl info` (lod_switch) | gmod-performance |
| building looks dull or blurry after a new compile | static prop lighting was not compiled | `bsp compare old new` | gmod-maps |
| Hammer++ crashes while loading | more than ~2 GB vertex data in all models together | `vmf check --game` | gmod-maps |
| FPS drop when something appears the first time | nothing was precached | `templates/lua/gk_precache.lua` | gmod-performance |
| general lag | measure first, never guess | `templates/lua/gk_bench.lua` | gmod-performance |
| menu squeezed into a thin column, empty HTML panel | CSS newer than Chromium 86; page loaded at size 0x0 | `lua check` | gmod-lua-helix |
| server hangs at start, Helix characters do not load | a hook on Initialize/InitPostEntity returned a value | `lua check` | gmod-lua-helix |

Ask for: the exact model or material name from the console, a screenshot, whether it happens in singleplayer, on a server or both, and what changed last. A screenshot has settled more cases than any offline test.

## How to work

1. Say the plan in plain words. For big work wait for a yes. "Just a question" means answer, change nothing.
2. Do one sample, show it, then the batch.
3. Change one thing at a time, otherwise nobody knows what helped.
4. Edit the user's latest file. Never regenerate a VMF or script the user has edited by hand.
5. After every change say: does the game need a restart, does the server, what belongs in the Workshop, what on the server, and what to look at in game.
6. "Checked by the tool" and "seen in game" are different things. Only the user can confirm the second. Do not say fixed before that.

Restart rules: Lua autorun files reload on save in singleplayer, but new client files need a server restart; changed models, animations and textures need a full game restart; a BSP cannot be replaced while the game has it open.

## Safety

- Never delete or overwrite the user's files without a clear yes that names the folder and the number of files. Moving to a backup folder is better.
- Run `safe links <folder>` before any recursive delete. Build folders often contain junctions into `garrysmod/addons`; a recursive delete follows them and removes the real files. This has cost a project about 21,000 files.
- Every changing command is a dry run until `--apply`, and `--backup` makes a new time-stamped folder. `safe restore <folder> --apply` puts files back.
- Do not write a VMF while Hammer is open: its next save undoes the edit.
- Free disk space before big jobs. A full disk leaves 0-byte models.
- Do not run Lua, .dll or .exe files from strangers to "see what they do". `lua check` reports downloaded code that is executed.
- Assets of other games: private use is the user's decision, publishing them is not covered by it. Say so once before a Workshop upload. Do not help to break encryption or copy protection.

Notes in these skills carry a source: [seen] confirmed in game, [tool] confirmed by a compiler, parser or measurement, [guess] not confirmed.

No match here? Read `references/setup.md` for tools that do not start, Windows script traps and working method.
