---
name: gmod-lua-helix
description: Garry's Mod Lua traps, Helix framework problems, DHTML and VGUI menus, offline testing without starting the game, and Lua error logging. Use for GLua errors, hooks that break the gamemode, Helix characters not loading, menus that look wrong, files that do not reach clients, network strings that get cut.
---

# Lua, Helix and menus

If `python` prints no version, read "No working python" in the gmod-doctor skill.

Tool: `python "${CLAUDE_PLUGIN_ROOT}/tools/gmodkit.py" lua ...`

1. `lua check <addon> --game <GarrysMod>`: syntax with the game's own Lua, plus the traps below.
2. `lua run file.lua test.lua --game ... --realm server`: offline with a small API mock. Tests use `GK.expect(ok, "name")`, `GK.advance(seconds)`, `GK.receive("msg", ply, ...)`. Unknown globals are printed, not invented. A pass is not proof: client-only calls on the server and engine behaviour do not show here. [tool]
3. `lua preview menu.lua --game ... --call "OpenMenu()" --out menu.svg`: draws a VGUI or HUD script without the game. Open the SVG in a browser and look at it. Fonts are estimated, textures are dashed boxes, HTML panels are empty.
4. `templates/lua/gk_errorlog.lua` collects server and player errors in `data/gk_errors.txt`. `-condebug` writes everything to `console.log`.

## Traps

- **A hook that returns a value stops everybody after it.** On `Initialize` or `InitPostEntity` this keeps Helix from connecting its database; the server hangs or prints "Schema (a nil value)". Use a bare `return`. Return values only where you mean to override. [seen]
- Helix plugin hooks run before `hook.Add` ones: a third-person plugin wins against your `CalcView`. [tool]
- Client Lua of about 6 MB never arrived on players while singleplayer worked. Split data files. A single file with more than 65,536 constants does not compile: put records into several functions, with `;` between them. [seen]
- NW2 strings are cut at 511 characters and NW strings at 199, without an error. The last path in a list turns into ERROR. [seen]
- Net messages stop at 64 KB: compress, split, and send only to who needs it. Check permission, distance and value ranges on the server for every `net.Receive`.
- `X = X or {}` in one file and `function X()` in another: "attempt to index global X (a function value)". [seen]
- Changing the default of an archived convar does not reach people who already have it: use a new name or a version check. [tool]
- `PlayerButtonDown` runs on the server only in singleplayer; for client keys use `Think` with `input.IsKeyDown`. [tool]
- `SWEP.Category` is not inherited from the base. [tool]
- `player:SetRenderAngles(nil)` errors. [tool]
- New client files need a server restart; an empty server hibernates and timers stop. [tool]
- `sv_timeout` 65 kicks players who need longer for a big map; the second try works because files are cached. Raise it. [tool]
- Upper-case paths work on Windows and fail on Linux servers.

## Helix

- It lowers the weapon and eats the attack; empty hands are the weapon `ix_hands`, so treat it as unarmed. [seen]
- Bodygroups are reset when a character loads: set them after `CharacterLoaded` / `PlayerLoadedCharacter`, on the server. [tool]
- Menu plugins add own tabs that can close or cover a custom menu. With the context menu open, custom panels below it get no clicks. [seen]
- Do not edit the framework's files. Override in the schema or a plugin, so updates stay possible.
- "DrawPoly must contain at least three vertices" from the pickup circle: wrap the function in the schema. [tool]

## HTML menus (DHTML)

- The default browser is Chromium 86. `inset`, `aspect-ratio`, `:has()`, `color-mix()`, `Array.at()` do not exist there: a menu shrinks to a thin column or stays empty. `lua check` lists them. [seen]
- Set the size before `SetHTML`/`OpenURL`; a page loaded at 0x0 stays blank. [tool]
- Pass data with `QueueJavascript("fn(" .. util.TableToJSON(t) .. ")")`; a string concatenated into HTML breaks on quotes and allows script injection by player names.
- One panel that hides is cheaper than creating it every time; hide it with `SetVisible(false)`, which also stops its animations.

## Drawing

- Preparing a render target inside `Paint` or the HUD shifts and clips it: do it in `PreRender`. Clear a target without depth with `render.Clear(r,g,b,a)` only. [seen]
- Target textures have no mips: small copies shimmer. [tool]
- Custom cameras must return `drawviewer = true`, otherwise only a bald head or nothing of the player is visible. [seen]
- `cl_drawhud 0` does not hide Lua HUDs; use `HUDShouldDraw` and your own switch. [seen]
- Once-per-frame caches break when shadows are drawn first; key them by draw pass. [tool]

No match here? Read `references/cases.md` for more Lua, menu, network and Helix cases.
