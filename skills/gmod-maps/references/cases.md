# Map cases

- **Game crashes while loading a map.** Replace half of the models by a small one, load, repeat. What counts is what is visible in one frame and the total vertex data. Help: chunks, `farz`, lower LODs. [tool]
- **"no free edicts".** 8,192 entities. Make decoration static or client-side. [tool]
- **MAX_MAP_ENTITIES in vbsp.** Props are still entities instead of `prop_static`. [tool]
- **About 4,096 different models per map** is where trouble was expected; maps with 5,298 static model names ran. Treat it as a warning. [tool]
- **More than 16,384 props in the VMF** is fine only when a merge step runs before vbsp. [tool]
- **Map grew from 370 to 569 MB after editing packed files.** The tool appended a second copy of the pakfile. Repack so that the old one is dropped. [tool]
- **New map is much smaller than the old one.** Compare prop count and lighting before publishing. [tool]
- **Baked shadows gone after merging props.** The merged prop lost the shadow settings of the originals. [tool]
- **Merging did not help FPS.** The pieces use different textures. `r_colorstaticprops 1` colours them by batch. [tool]
- **Purple ground for players only.** A material is in no Workshop part. Run `bsp check` against exactly those parts. [seen]
- **BSP cannot be replaced.** The game has it open. Change map or close the game. [seen]
- **Prop or terrain edits by script vanished.** Hammer was open and saved over them. [seen]
- **Deleting in a 2D view removed more than expected.** The selection box goes through the whole height. Limit it in a second view. [tool]
- **Do not delete compiled files first while Hammer is open.** Compile over them. [seen]
- **Never regenerate a VMF somebody edited by hand.** Read the latest save and change only what is needed.
