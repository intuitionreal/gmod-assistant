# Model cases

- **Body ERROR, no face, no animation, clothes fine.** A merge tool left a negative eyeballindex. [seen]
- **Half of a building missing, inside walls visible.** Reversed triangle order. Calibrate the check on a model known to be good before changing hundreds. [seen]
- **One of several attached items is ERROR.** The model list was sent in one NW2 string and cut at 511 characters. [seen]
- **.mdl exists with 0 bytes.** Too many vertices over all LODs. Check the size of every output; the compiler's last line is not enough. [tool]
- **More than 64 materials, 96 flex controllers or 128 bones.** Split: head, body, hair and each garment have their own budget. [tool]
- **Two-sided materials of the source game look like holes.** Add `$nocull 1`. [tool]
- **New sequence works on one playermodel only.** Merged, LOD and gender variants need the same include or the character stands in T-pose. [tool]
- **Clothes slip off the limbs.** They are weighted to helper bones the body does not have. [tool]

## Collision cases

- **Standing in mid-air, invisible walls.** Neighbouring hulls share vertices and were welded into one. Compare the written and compiled number of pieces, leave a gap. [seen]
- **One block around the whole model.** Thin sheets as hulls: thicken them or leave them out. [tool]
- **No collision at all.** Hulls are flat, tilted panels without volume, or objects smaller than about 5 mm, or the mesh is flat shaded. [tool]
- **Walk through walls after an import.** The source game stored boxes as another primitive type and the exporter ignored them. Count primitives per type. [tool]
- **Everybody lags when moving near one prop.** Tens of thousands of pieces. Simplify to hundreds. [tool]
- **vbsp stops with an IVP error.** Halve the pieces until the bad one is found. [tool]
