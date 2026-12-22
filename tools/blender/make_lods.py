"""Makes LOD meshes of an SMD with Blender's Decimate and keeps weights, normals and material names. No add-ons needed.

    blender -b --factory-startup -P make_lods.py -- body.smd out_folder 0.5 0.25 0.1

Border edges are protected, because collapsing them opens thin cracks between parts. Always look at the result from the
distance where the LOD switches, and compare the outline, not the triangle count."""
import os
import sys

import bpy
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree

argv = sys.argv[sys.argv.index("--") + 1:]
src, out, ratios = argv[0], argv[1], [float(x) for x in argv[2:]]
os.makedirs(out, exist_ok=True)
L = open(src, encoding="utf-8", errors="replace").read().splitlines()
cut = next(i for i, l in enumerate(L) if l.strip() == "triangles")
head, V, F, MAT, mats, key = L[:cut], [], [], [], [], {}
i = cut + 1
while i + 3 < len(L) + 1 and L[i].strip() != "end":
    m = L[i].strip()
    if m not in mats:
        mats.append(m)
    f = []
    for k in (1, 2, 3):
        p = L[i + k].split()
        w = [(int(p[10 + 2 * j]), float(p[11 + 2 * j])) for j in range(int(p[9]))] if len(p) > 9 and int(p[9]) else [(int(p[0]), 1.0)]
        co, no, uv = tuple(map(float, p[1:4])), tuple(map(float, p[4:7])), tuple(map(float, p[7:9]))
        q = tuple(round(c, 4) for c in co)              # weld by position: normals and UVs live on the corners
        if q not in key:
            key[q] = len(V)
            V.append((co, w))
        f.append((key[q], no, uv))
    if len({c[0] for c in f}) == 3:
        F.append(f)
        MAT.append(mats.index(m))
    i += 4

me = bpy.data.meshes.new("m")
me.from_pydata([v[0] for v in V], [], [[c[0] for c in f] for f in F])
for m in mats:
    me.materials.append(bpy.data.materials.new("x"))
me.polygons.foreach_set("material_index", MAT)
me.polygons.foreach_set("use_smooth", [True] * len(F))
uvl = me.uv_layers.new(name="uv")
uvl.data.foreach_set("uv", [x for f in F for c in f for x in c[2]])
ob = bpy.data.objects.new("m", me)
bpy.context.scene.collection.objects.link(ob)
bpy.context.view_layer.objects.active = ob
bones = max(b for _, w in V for b, _ in w) + 1
vg = [ob.vertex_groups.new(name=str(b)) for b in range(bones)]
for n, (_, w) in enumerate(V):
    for b, x in w:
        vg[b].add([n], x, "REPLACE")
edges = {}
for f in F:
    a = [c[0] for c in f]
    for e in ((a[0], a[1]), (a[1], a[2]), (a[2], a[0])):
        edges[tuple(sorted(e))] = edges.get(tuple(sorted(e)), 0) + 1
border = sorted({v for e, n in edges.items() if n == 1 for v in e})
keep = ob.vertex_groups.new(name="gk_free")
keep.add(list(range(len(V))), 1.0, "REPLACE")
if border and len(border) < len(V) * 0.6:
    keep.add(border, 0.0, "REPLACE")
# original corner normals, looked up again after decimation: recomputed normals show seams
kd = KDTree(len(F) * 3)
norms = []
for f in F:
    for c in f:
        kd.insert(V[c[0]][0], len(norms))
        norms.append(Vector(c[1]))
kd.balance()
mod = ob.modifiers.new("d", "DECIMATE")
mod.vertex_group = "gk_free"
mod.use_collapse_triangulate = True
stem = os.path.splitext(os.path.basename(src))[0]
for n, r in enumerate(ratios, 1):
    mod.ratio = r
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    m2 = ev.to_mesh()
    m2.calc_loop_triangles()
    uv = m2.uv_layers[0].data
    names = [g.name for g in ob.vertex_groups]
    lines = list(head) + ["triangles"]
    for t in m2.loop_triangles:
        lines.append(mats[t.material_index])
        fn = t.normal
        for li, vi in zip(t.loops, t.vertices):
            v = m2.vertices[vi]
            best, bn = -2.0, fn
            for _, idx, _ in kd.find_n(v.co, 8):
                d = norms[idx].dot(fn)
                if d > best:
                    best, bn = d, norms[idx]
            w = sorted(((g.weight, int(names[g.group])) for g in v.groups if names[g.group] != "gk_free" and g.weight > 0.001), reverse=True)[:3]
            s = sum(x for x, _ in w) or 1.0
            w = w or [(1.0, 0)]
            lines.append("%d %.6f %.6f %.6f %.6f %.6f %.6f %.6f %.6f %d %s" % (w[0][1], *v.co, *bn, *uv[li].uv, len(w), " ".join("%d %.6f" % (b, x / s) for x, b in w)))
    lines.append("end")
    p = os.path.join(out, "%s_lod%d.smd" % (stem, n))
    if os.path.exists(p):
        raise SystemExit(p + " exists")
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
    print("LOD%d ratio %.2f: %d -> %d triangles  %s" % (n, r, len(F), len(m2.loop_triangles), p))
    if len(m2.loop_triangles) > len(F) * r * 1.15:
        print("   could not reach the ratio: open borders are protected. Delete small hidden parts first, or accept it")
    ev.to_mesh_clear()
