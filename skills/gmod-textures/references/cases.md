# Texture cases

- **Floors and walls with holes.** The alpha channel holds height or roughness. Decide by the blend mode of the source material. [tool]
- **Furniture body invisible.** A blend mask was used as opacity. [seen]
- **Straw or grass is black.** One-bit alpha of BC1 was lost in conversion. [tool]
- **Texture is an 8x8 placeholder.** The converter does not know BC7. Decode it with a current tool first. [tool]
- **Many materials become few, or black.** Names were cut at a length limit and overwrote each other. Shorten and add a hash. [tool]
- **Hair shimmers in the distance.** A render target or texture without mips. Build mips and fill the empty area with the hair colour. [tool]
- **UI picture is jagged.** Drawn much smaller than it is, without mips. The auto-mip flag of render targets did not help; a VTF with mips and a `$color2` tint did. [seen]
- **Coloured square around an effect.** Additive material with colour behind a transparent alpha. Multiply. [seen]
- **Black square under a character.** A decal material drawn as a sprite. [seen]
- **DXT5 to DXT1.** Judge the alpha only on mips of 4x4 and larger; the padding of smaller ones is junk. `vtf dxt1` does this. [tool]
- **Purple for some players.** The material points to a texture of another game's mount. [tool]
- **Everything blurry for one person.** Check `mat_picmip` and texture quality before touching files. [guess]
