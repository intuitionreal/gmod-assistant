---
name: gmod-audio-fx
description: Sounds and visual effects for Garry's Mod - WAV/OGG problems, silent or wrong-speed sounds, loops, 3D positioning, file size, and rebuilding another engine's particle effects in Lua. Use for sound conversion, particles, skill effects, trails, glow and beams.
---

# Sound

Tool: `python "${CLAUDE_PLUGIN_ROOT}/tools/gmodkit.py" <group> <command>`. If `python` prints no version, read "No working python" in the gmod-doctor skill.

`gmodkit.py wav check <folder>` finds what Source cannot play; `wav convert <folder> --rate 22050 --apply --backup <folder>` makes mono files and keeps loop marks.

- PCM 16-bit WAV at 44100, 22050 or 11025 Hz, or MP3. 48000 Hz plays at the wrong speed or not at all.
- Stereo has no position in the world: mono for everything placed in 3D, stereo for music and UI.
- Loops: the WAV needs a cue point (Wavosaur, Audacity marker export). MP3 cannot loop cleanly. Stop loops yourself with `CSoundPatch` in `OnRemove`, otherwise they stay after the entity is gone.
- 22 kHz is enough for monsters, hits and steps and halves memory. Keep 44 kHz for music and voices.
- Register with `sound.Add` (channel, level, pitch range); three or four variants avoid the machine-gun effect. `level` 60 whisper, 75 normal, 90 loud, 110 across the map.
- First playback hitches: `util.PrecacheSound` on the server.

# Effects

Source particle files (.pcf) from another engine cannot be converted. Rebuild them:

1. List what the original has: emitters, texture sheet, count, lifetime, size and colour over life, blend mode, start delay, attached bone.
2. Take the texture as VTF with premultiplied colour for additive layers (gmod-textures).
3. Write a clientside `EFFECT` with `ParticleEmitter` for sprites, `render.DrawBeam` for trails, `ClientsideModel` for meshes, `DynamicLight` for the flash.
4. Send only the event from the server (`util.Effect`, or one small net message with entity id and effect id), never each particle.
5. Compare side by side with a slowed-down video of the original.

Rules:

- One emitter per effect, call `emitter:Finish()`. Unfinished emitters pile up.
- Create materials once at file level, never inside the draw hook.
- Effect points the wrong way: use the player's aim or body yaw, not the bone's axis; left and right hands are mirrored. [seen]
- A black square below a character is a decal material drawn as a sprite. Black patches in dust come from lit materials without light: use `UnlitGeneric`. [seen]
- Sheets (`$frame` or UV cells): move through all cells over the lifetime, otherwise one still picture is stretched.
- Budget: fewer than 200 sprites and 2 dynamic lights per skill; skip beyond 3,000 units, halve the count beyond 1,500. Give players a convar for it.
- Ragdoll debris that starts inside another object flies into the sky: spawn it apart, or without collision between pieces. [seen]
