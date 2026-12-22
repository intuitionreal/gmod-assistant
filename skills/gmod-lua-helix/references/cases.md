# Lua and rendering cases

## Drawing players and parts

- **Client crashes with a dump.** `DrawModel` for parts inside `PostPlayerDraw` starts the same hook again. Use bonemerged entities or a guard. [seen]
- **Material override does nothing on a part.** `render.MaterialOverride` does not reach submaterials the same way; use `render.ModelMaterialOverride` or clear the submaterials. [tool]
- **"Once per frame" cache is wrong.** Shadows and mirrors draw first. Key the cache by pass, not by frame number. [tool]
- **Character is off-centre in a preview.** Render bounds include weapon bones. Aim at the chest bone instead. [seen]
- **Black band in a menu.** A render target was painted inside `Paint` and got the panel's offset and clipping. Do it in `PreRender`. [seen]

## Menus

- **Buttons do not react while the C menu is open.** The context menu catches the clicks: raise or parent the panel. [tool]
- **Menu collapses to a thin column.** CSS `inset` does not exist in Chromium 86. Write top, right, bottom, left. [seen]
- **HTML panel is blank.** It was loaded at size 0x0. [tool]

## Network and loading

- **"Trying to send an overflowed net message".** 64 KB limit: `util.Compress`, then chunks. [tool]
- **Works in singleplayer, not on the server.** The file is only on the host's disk, or the client Lua file is too big, or the hook runs on one side only. [seen]
- **Changed client file has no effect.** Restart the server; it sends the list of files at start. [tool]
- **Players time out on first join, second try works.** Raise `sv_timeout`. [tool]

## Helix

- **Hidden bodygroup comes back.** The client hid it, the server's networked value restored it. Set it on the server. [tool]
- **"Schema (a nil value)" or an endless start.** A hook on `Initialize`/`InitPostEntity` returned a value. [seen]
- **Shift, attack or stance behave oddly with empty hands.** Helix holds `ix_hands`, a real weapon. [seen]

## Offline tests

- A mock that answers every unknown name hides real errors. `lua run` prints unknown globals: read that list. [tool]
- Client-only calls on the server do not fail in a mock that offers both. Run the file once with `--realm server` and once with `--realm client`. [tool]

## Crowd tests

- Corpses, telefrags and the first seconds after loading falsify results. Spread bots before measuring. [tool]
