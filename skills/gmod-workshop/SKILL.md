---
name: gmod-workshop
description: Prepare, split, check and update Steam Workshop addons for Garry's Mod with gmad and gmpublish. Use for "file not allowed by whitelist", addon.json, addon too large, collections for servers, friends seeing ERROR or purple, updating an item safely, extracting .gma files.
---

# Workshop

If `python` prints no version, read "No working python" in the gmod-doctor skill.

Tool: `python "${CLAUDE_PLUGIN_ROOT}/tools/gmodkit.py" addon ...` checks and splits. It never uploads. Uploading publishes: ask for a clear yes with the item name each time.

## New addon

1. `addon check <folder>`: whitelist, 0-byte files, upper case, missing model companions, and leaks (webhooks, rcon passwords, tokens, private paths). Everyone can unpack an addon.
2. `addon.json`: `{"title": "...", "type": "map", "tags": ["roleplay"], "ignore": ["*.psd", "*.md"]}`. One type, at most two tags.
3. Too large: `addon split <folder> <out> --gb 1.8 --apply`. Model files stay together. Every part needs its own addon.json. `addon overlap part1 part2 ...` finds files that are in two parts.
4. `gmad create -folder <part> -out part.gma`. With `.sw.vtx` or other extra files either ignore them or add `-warninvalid`. [tool]
5. `gmpublish create -addon part.gma -icon icon.jpg`. The icon must be a 512x512 JPG. Steam shows "Garry's Mod running" meanwhile, that is normal. The item may start visible to everyone; change it on its page. [seen]

## Update

1. Keep the published .gma (`gmpublish` has no undo). Note its hash.
2. `gmpublish update -addon new.gma -id <id> -changes "..."`.
3. For maps run `bsp compare` first. Server and clients need the same BSP, so restart the server after the update.

## Will others see it?

- A loose file in `garrysmod/addons` wins over the Workshop copy. "It works on my PC" proves nothing. [tool]
- `mdl check <folder> --addon <part1> --addon <part2>` or `bsp check map.bsp --addon ...` against exactly the packed parts shows what players will miss. Leave `--game` out, or your own loose files hide the gap; base game files are then listed as missing too, ignore those.
- Private items cannot be downloaded by players. Unlisted works for server collections: not in the search, everyone with the link can open it. [seen]
- Server: `+host_workshop_collection <id>` mounts it on the server; players get the items listed with `resource.AddWorkshop("<id>")`. Check that the user has both.
- Hammer users need the extracted folder, not the .gma: `gmad extract -file x.gma -out <addons>/x`. [seen]

## Tell the user in two lists

**Workshop**: models, materials, sounds, maps, client and shared Lua that everybody needs.
**Server**: server-only Lua, configuration, database settings, keys. These never go to the Workshop.

Other people's content: a mount or a link to the original item is better than a re-upload. Assets of commercial games can be taken down with the whole item.
