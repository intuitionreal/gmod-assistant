# Import cases

- **Stretched bricks, wood on metal.** The order of material slots in the export differs from the order in the mesh. Compare both for each model; one export had it in 163 models. [seen]
- **Material exports empty.** Its textures are set in the parent material. Merge the chain from the top. [seen]
- **The material says `.tif`, the file is `.dds`.** Match by name without extension. [tool]
- **Purple after switching to a higher LOD.** That LOD uses a material that was never exported. [seen]
- **Tree disappears at distance.** The last LOD is a flat card with its own shader. Skip it and make a real LOD. [seen]
- **Holes in a far LOD.** Some game LODs leave out surfaces. Compare the surface area of each LOD with LOD0. [tool]
- **Plants with odd colours.** Vertex colours are wind data there, not colour. [tool]
- **Metals are black.** Their colour is in the specular/reflectance map. [tool]
- **Merged blocks scattered on the map.** studiomdl turned every model by 90 degrees. [tool]
- **Purple although everything was converted.** The install step skipped a texture folder. Compare file counts afterwards. [seen]
- **Attached hair and clothes lag behind when the body turns.** The body is rotated while drawing, the parts copy older bones. Rotate, `SetupBones` once, then draw parts. [seen]
- **Neck is black or shows a seam.** Head and body have different normals at the joint, or the tone textures differ. Copy the normals of the shared ring.

## Order for a character

1. Skeleton and rest pose. 2. Body. 3. Head and eyes. 4. Hair. 5. One garment, tested standing, running, crouching and sitting. 6. The other garments. 7. Animations. 8. LODs. 9. Upload test on another PC.
