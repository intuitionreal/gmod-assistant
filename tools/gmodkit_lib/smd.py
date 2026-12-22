"""SMD checks and transforms, QC writing, animation retargeting, root motion, collision (.phy) inspection."""
import math
import os
import struct

from .common import read

UNITS = {"m": 1 / 0.01905, "cm": 1 / 1.905, "mm": 1 / 19.05, "inch": 2.54 / 1.905, "ue": 1 / 1.905, "source": 1.0}


# ---------------------------------------------------------------- small matrix kit (row lists, column vectors)
def mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def tr(a):
    return [list(r) for r in zip(*a)]


def app(a, v):
    return [sum(a[i][k] * v[k] for k in range(3)) for i in range(3)]


def euler(x, y, z):
    """SMD radians: rotate about X, then Y, then Z."""
    sx, cx, sy, cy, sz, cz = math.sin(x), math.cos(x), math.sin(y), math.cos(y), math.sin(z), math.cos(z)
    return [[cy * cz, sx * sy * cz - cx * sz, cx * sy * cz + sx * sz],
            [cy * sz, sx * sy * sz + cx * cz, cx * sy * sz - sx * cz], [-sy, sx * cy, cx * cy]]


def angles(m):
    sy = max(-1.0, min(1.0, -m[2][0]))
    if abs(sy) > 0.999999:
        return [math.atan2(-m[1][2], m[1][1]), math.asin(sy), 0.0]
    return [math.atan2(m[2][1], m[2][2]), math.asin(sy), math.atan2(m[1][0], m[0][0])]


# ---------------------------------------------------------------- file
class Smd:
    """nodes: [(name, parent)], frames: [{bone: (pos, rot)}] with held values filled in, tris: [(material, [vertex line parts x3])]"""

    def __init__(self, path):
        self.path, self.nodes, self.frames, self.tris, self.bad = path, [], [], [], []
        ids, cur, sec = {}, {}, None
        with open(path, encoding="utf-8", errors="replace") as fh:
            it = iter(enumerate(fh, 1))
            for ln, raw in it:
                l = raw.strip()
                if not l or l.startswith("//") or l.startswith("version"):
                    continue
                if sec is None:
                    sec = l.lower()
                elif l == "end":
                    if sec == "skeleton" and cur:
                        self.frames.append(cur)
                    sec = None
                elif sec == "nodes":
                    a, q = l.split(None, 1)
                    n, p = q.rsplit(None, 1)
                    ids[int(a)] = len(self.nodes)
                    self.nodes.append((n.strip().strip('"'), int(p)))
                elif sec == "skeleton":
                    if l.startswith("time"):
                        if cur:
                            self.frames.append(cur)
                            cur = dict(cur)
                    else:
                        v = l.split()
                        cur[int(v[0])] = ([float(x) for x in v[1:4]], [float(x) for x in v[4:7]])
                elif sec == "triangles":
                    vs = []
                    for _ in range(3):
                        ln, r = next(it, (ln, ""))
                        vs.append(r.split())
                    if any(len(v) < 9 for v in vs):
                        self.bad.append(ln)
                    else:
                        self.tris.append((l, vs))
        if any(k != v for k, v in ids.items()):
            raise SystemExit("%s: bone ids are not 0,1,2...; re-export it" % path)

    def save(self, path):
        if os.path.exists(path):
            raise SystemExit("%s exists; choose another output" % path)
        f = lambda x: ("%.6f" % x).rstrip("0").rstrip(".") if x else "0"
        with open(path, "w", encoding="utf-8", newline="\n") as o:
            o.write("version 1\nnodes\n" + "".join('%d "%s" %d\n' % (i, n, p) for i, (n, p) in enumerate(self.nodes)) + "end\nskeleton\n")
            for t, fr in enumerate(self.frames):
                o.write("time %d\n" % t + "".join("%d %s\n" % (b, " ".join(f(x) for x in fr[b][0] + fr[b][1])) for b in sorted(fr)))
            o.write("end\n")
            if self.tris:
                o.write("triangles\n")
                for m, vs in self.tris:
                    o.write(m + "\n" + "".join(" ".join(v) + "\n" for v in vs))
                o.write("end\n")

    def world(self, fr):
        """[(rotation, position)] in model space"""
        out = []
        for i, (_, p) in enumerate(self.nodes):
            pos, rot = fr[i]
            R = euler(*rot)
            if p >= 0:
                R, pos = mul(out[p][0], R), [a + b for a, b in zip(app(out[p][0], pos), out[p][1])]
            out.append((R, list(pos)))
        return out


def weights(v):
    if len(v) > 9 and int(v[9]):
        return [(int(v[10 + 2 * k]), float(v[11 + 2 * k])) for k in range(int(v[9]))]
    return [(int(v[0]), 1.0)]


def check(path, rep, ref=None):
    s = Smd(path)
    if len(s.nodes) > 128:
        rep.add("W", path, "bones", "%d bones" % len(s.nodes), "Valve's studiomdl stops at 128, the one in current GMod goes to 256: split into bonemerged models or merge helper bones")
    for i, (n, p) in enumerate(s.nodes):
        if p >= i:
            rep.add("E", path, "bone-order", "%s comes before its parent" % n, "re-export")
    if s.bad:
        rep.add("E", path, "broken-triangle", "line %d and %d more" % (s.bad[0], len(s.bad) - 1), "re-export")
    if s.tris:
        uniq, over, zero, good, inv, lo, hi = set(), 0, 0, 0, 0, [1e9] * 3, [-1e9] * 3
        for m, vs in s.tris:
            P = [[float(x) for x in v[1:4]] for v in vs]
            N = [sum(float(v[4 + a]) for v in vs) for a in range(3)]
            for v, p in zip(vs, P):
                uniq.add((m,) + tuple(v[1:9]))
                w = weights(v)
                over += len([1 for _, x in w if x > 0]) > 3
                zero += sum(x for _, x in w) < 0.01
                for a in range(3):
                    lo[a], hi[a] = min(lo[a], p[a]), max(hi[a], p[a])
            a, b = [P[1][k] - P[0][k] for k in range(3)], [P[2][k] - P[0][k] for k in range(3)]
            d = (a[1] * b[2] - a[2] * b[1]) * N[0] + (a[2] * b[0] - a[0] * b[2]) * N[1] + (a[0] * b[1] - a[1] * b[0]) * N[2]
            good, inv = good + (d > 0), inv + (d < 0)
        size = [hi[a] - lo[a] for a in range(3)]
        mats = {m for m, _ in s.tris}
        if len(uniq) > 65000:
            rep.add("E", path, "vertices", "about %d vertices" % len(uniq), "studiomdl stops near 65,536 counted over ALL LODs and may write a 0-byte file: split")
        if len(mats) > 32:
            rep.add("W", path, "materials", "%d materials" % len(mats), "32 per model is the practical limit: atlas or split")
        long = [m for m in mats if len(m) > 63]
        if long:
            rep.add("W", path, "material-name", long[0], "long names are cut and collide: shorten and add a hash")
        if over:
            rep.add("I", path, "weights", "%d vertices with more than 3 bones" % over, "studiomdl keeps 3; clean weights in Blender (Limit Total = 3) to control which")
        if zero:
            rep.add("E", path, "no-weight", "%d vertices without weight" % zero, "they stay at the origin: assign a bone")
        if good + inv and inv > good * 2:
            rep.add("E", path, "inside-out", "%d%% of triangles face inward" % (100 * inv / (good + inv)), "`smd flip`: swap triangle order, keep normals")
        big = max(size)
        if big > 4000 or big < 1:
            rep.add("W", path, "scale", "largest side %.4g units" % big, "a person is 72 units; `smd scale --from cm` and so on")
        if mats <= {"phys", "phy", "collision"}:
            flat = {}
            for _, vs in s.tris:
                for v in vs:
                    flat.setdefault(tuple(round(float(x), 3) for x in v[1:4]), set()).add(tuple(round(float(x), 2) for x in v[4:7]))
            if sum(len(n) > 1 for n in flat.values()) > len(flat) / 2:
                rep.add("E", path, "flat-shaded-collision", "vertices have several normals", "studiomdl then sees separate flat faces and the collision is lost: shade the collision mesh smooth, no sharp edges")
        rep.add("I", path, "summary", "%d triangles, ~%d vertices, %d bones, %d materials, %.0f x %.0f x %.0f units" % ((len(s.tris), len(uniq), len(s.nodes), len(mats)) + tuple(size)))
    else:
        rep.add("I", path, "summary", "animation, %d frames, %d bones" % (len(s.frames), len(s.nodes)))
    if ref:
        r = {n.lower(): (r_p, i) for i, (n, r_p) in enumerate(ref.nodes)}
        for i, (n, p) in enumerate(s.nodes):
            if n.lower() not in r:
                rep.add("W", path, "unknown-bone", n, "not in the reference skeleton: this part will not follow the body")
            else:
                pn = s.nodes[p][0].lower() if p >= 0 else ""
                rp = r[n.lower()][0]
                rn = ref.nodes[rp][0].lower() if rp >= 0 else ""
                if pn != rn:
                    rep.add("E", path, "parent", "%s: parent %s, reference has %s" % (n, pn or "-", rn or "-"), "hierarchies must match")


def scale(src, dst, k):
    s = Smd(src)
    for fr in s.frames:
        for b in fr:
            fr[b] = ([x * k for x in fr[b][0]], fr[b][1])
    for _, vs in s.tris:
        for v in vs:
            v[1:4] = ["%.6f" % (float(x) * k) for x in v[1:4]]
    s.save(dst)
    print("scaled by %.5g -> %s" % (k, dst))


def flip(src, dst):
    s = Smd(src)
    s.tris = [(m, [a, c, b]) for m, (a, b, c) in s.tris]
    s.save(dst)
    print("%d triangles flipped -> %s" % (len(s.tris), dst))


# ---------------------------------------------------------------- retarget
VB = {"pelvis": "ValveBiped.Bip01_Pelvis", "spine_01": "ValveBiped.Bip01_Spine", "spine_02": "ValveBiped.Bip01_Spine1", "spine_03": "ValveBiped.Bip01_Spine2",
      "neck_01": "ValveBiped.Bip01_Neck1", "head": "ValveBiped.Bip01_Head1"}
for _s, _v in (("l", "L"), ("r", "R")):
    for _a, _b in (("clavicle", "Clavicle"), ("upperarm", "UpperArm"), ("lowerarm", "Forearm"), ("hand", "Hand"), ("thigh", "Thigh"), ("calf", "Calf"), ("foot", "Foot"), ("ball", "Toe0")):
        VB["%s_%s" % (_a, _s)] = "ValveBiped.Bip01_%s_%s" % (_v, _b)
    for _i, _f in enumerate(("thumb", "index", "middle", "ring", "pinky")):
        for _j in range(3):
            VB["%s_%02d_%s" % (_f, _j + 1, _s)] = "ValveBiped.Bip01_%s_Finger%d%s" % (_v, _i, "" if _j == 0 else _j)


def guess_map(src, dst):
    """Unreal mannequin and Mixamo names -> target names; equal names map to themselves."""
    mixamo = {"hips": "pelvis", "spine": "spine_01", "spine1": "spine_02", "spine2": "spine_03", "neck": "neck_01", "head": "head"}
    for s, l in (("left", "l"), ("right", "r")):
        mixamo.update({s + "shoulder": "clavicle_" + l, s + "arm": "upperarm_" + l, s + "forearm": "lowerarm_" + l, s + "hand": "hand_" + l,
                       s + "upleg": "thigh_" + l, s + "leg": "calf_" + l, s + "foot": "foot_" + l, s + "toebase": "ball_" + l})
        for f in ("thumb", "index", "middle", "ring", "pinky"):
            for j in (1, 2, 3):
                mixamo["%shand%s%d" % (s, f, j)] = "%s_%02d_%s" % (f, j, l)
    have = {n.lower(): n for n, _ in dst.nodes}
    out = {}
    for n, _ in src.nodes:
        k = n.lower().split(":")[-1]
        k = mixamo.get(k.replace("mixamorig", ""), k)
        t = have.get(n.lower()) or have.get(VB.get(k, "").lower()) or have.get(k)
        if t:
            out[n] = t
    return out


def retarget(anim, src_ref, dst_ref, mapping, dst, root_bone=None):
    """Keeps the target's proportions: copies each mapped bone's world rotation change from its rest pose."""
    A, S, T = Smd(anim), Smd(src_ref), Smd(dst_ref)
    mp = mapping or guess_map(S, T)
    si, ti = {n: i for i, (n, _) in enumerate(S.nodes)}, {n: i for i, (n, _) in enumerate(T.nodes)}
    ai = {n: i for i, (n, _) in enumerate(A.nodes)}
    pairs = {ti[t]: (si[s], ai[s]) for s, t in mp.items() if s in si and t in ti and s in ai}
    if len(pairs) < 3:
        raise SystemExit("only %d bones match; give a --map JSON {\"source bone\": \"target bone\"}" % len(pairs))
    sr, tr0 = S.world(S.frames[0]), T.world(T.frames[0])
    root = ti[root_bone] if root_bone else min(pairs)
    s_root, a_root = pairs[root]
    k = tr0[root][1][2] / sr[s_root][1][2] if abs(sr[s_root][1][2]) > 1e-3 else 1.0
    out = []
    for fr in A.frames:
        w = A.world(fr)
        cur, new = [], {}
        for i, (_, p) in enumerate(T.nodes):
            pos, rot = T.frames[0][i]
            PR, PP = cur[p] if p >= 0 else (euler(0, 0, 0), [0.0, 0.0, 0.0])
            if i in pairs:
                s0, a0 = pairs[i]
                R = mul(mul(w[a0][0], tr(sr[s0][0])), tr0[i][0])        # change since the rest pose, applied to the target rest
            else:
                R = mul(PR, euler(*rot))
            if i == root:
                W = [tr0[i][1][q] + k * (w[a_root][1][q] - sr[s_root][1][q]) for q in range(3)]
            else:
                W = [a + b for a, b in zip(app(PR, pos), PP)]
            cur.append((R, W))
            iR = tr(PR)
            new[i] = (app(iR, [a - b for a, b in zip(W, PP)]), angles(mul(iR, R)))
        out.append(new)
    T.frames, T.tris = out, []
    T.save(dst)
    miss = [n for i, (n, _) in enumerate(T.nodes) if i not in pairs]
    print("%d frames, %d bones driven, height ratio %.3f -> %s" % (len(out), len(pairs), k, dst))
    if miss:
        print("kept in rest pose: " + ", ".join(miss[:20]) + (" ..." if len(miss) > 20 else ""))
    print("Both reference SMDs must show the SAME pose (both T-pose or both A-pose), otherwise the arms are off by the difference.")


def rootmotion(path, bone, fps, dst):
    s = Smd(path)
    i = next((k for k, (n, _) in enumerate(s.nodes) if n.lower() == bone.lower()), 0) if bone else 0
    P = [s.world(f)[i][1] for f in s.frames]
    if len(P) < 2:
        raise SystemExit("needs an animation with at least 2 frames")
    tot = [P[-1][q] - P[0][q] for q in range(3)]
    dur = (len(P) - 1) / fps
    sp = [math.dist(P[k][:2], P[k + 1][:2]) * fps for k in range(len(P) - 1)]
    print("bone %s: moves %.1f %.1f %.1f units in %.2f s = %.0f units/s average, peak %.0f at frame %d" % (
        s.nodes[i][0], *tot, dur, math.hypot(*tot[:2]) / dur, max(sp), sp.index(max(sp))))
    stop = next((k for k in range(len(sp) - 1, -1, -1) if sp[k] > max(sp) * 0.1), 0) + 1 if max(sp) > 1 else 0
    print("movement ends at frame %d of %d (cycle %.2f). Drive the player with SetVelocity/FinishMove over that window." % (stop, len(P) - 1, stop / (len(P) - 1)))
    if dst:
        if s.nodes[i][1] >= 0:
            raise SystemExit("to remove the motion give the top bone (it has no parent)")
        for f, p in zip(s.frames, P):
            f[i] = ([P[0][0], P[0][1], f[i][0][2]], f[i][1])
        s.save(dst)
        print("in-place copy -> " + dst)


# ---------------------------------------------------------------- QC
def qc(mesh, model, cd, kind, anims, collision, lods, out):
    s = Smd(mesh)
    L = ['$modelname "%s"' % model]
    if kind == "static":
        L.append("$staticprop")
    L += ['$cdmaterials "%s"' % c for c in cd]
    base = os.path.basename
    if kind == "character":
        L += ['$model "body" "%s"' % base(mesh)]
    else:
        L += ['$body "body" "%s"' % base(mesh)]
    L += ['$surfaceprop "%s"' % ("flesh" if kind == "character" else "default"), ""]
    if kind == "static":
        L.append("// studiomdl turns meshes by 90 degrees; if merged pieces look scattered use: $origin 0 0 0 -90")
        L.append("// black in places? the light sample point is under ground: $illumposition 0 0 32")
    L.append('$sequence "idle" "%s" fps 30 loop' % base((anims or [mesh])[0]))
    for a in (anims or [])[1:]:
        L.append('$sequence "%s" "%s" fps 30' % (os.path.splitext(base(a))[0].lower(), base(a)))
    # switch value = 100 / pixels per unit, about distance / 9.6 at 1920 wide and FOV 90. First LOD at 14 x the size of the thing
    pts = [[float(x) for x in v[1:4]] for _, vs in s.tris for v in vs] or [[0, 0, 0]]
    size = max(max(c) - min(c) for c in zip(*pts))
    near = min(6000.0, max(300.0, 14 * size))
    for i, l in enumerate(lods or []):
        L.append('$lod %d\n{\n\treplacemodel "%s" "%s"\n}' % (round(near * (1, 2.5, 4.5, 7)[min(i, 3)] / 9.6), os.path.splitext(base(mesh))[0], os.path.splitext(base(l))[0]))
    if collision:
        L += ["", '%s "%s" {' % ("$collisionjoints" if kind == "character" else "$collisionmodel", base(collision)), "\t$concave" if kind != "character" else "\t$mass 90", "\t$maxconvexpieces %d" % max(128, islands(collision)) if kind != "character" else "", "}"]
    if os.path.exists(out):
        raise SystemExit("%s exists; choose another output" % out)
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(x for x in L if x is not None) + "\n")
    print("%d bones, %d triangles -> %s" % (len(s.nodes), len(s.tris), out))


# ---------------------------------------------------------------- collision
def phy_info(path):
    """[(convex pieces, size)] per solid. Compare with the number of pieces you wrote: fewer means studiomdl welded them."""
    d = read(path)
    hs, _, n, _ = struct.unpack_from("<4i", d, 0)
    o, out = hs, []
    for _ in range(n):
        size = struct.unpack_from("<i", d, o)[0]
        surf = o + 32 if d[o + 4:o + 8] == b"VPHY" else o + 4
        root = struct.unpack_from("<i", d, surf + 32)[0]
        cnt, todo = 0, [surf + root]
        while todo:
            q = todo.pop()
            right = struct.unpack_from("<i", d, q)[0]
            if right:
                todo += [q + 28, q + right]
            else:
                cnt += 1
        out.append((cnt, size))
        o += 4 + size
    return out


def islands(path):
    s = Smd(path)
    par = {}

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a

    for _, vs in s.tris:
        k = [tuple(round(float(x), 3) for x in v[1:4]) for v in vs]
        for a in k:
            par.setdefault(a, a)
        for a in k[1:]:
            par[find(a)] = find(k[0])
    return len({find(a) for a in par})


def boxes(src, dst, shrink=0.05, minimum=1.0):
    """One box per loose piece: cheap collision for buildings and furniture made of separate parts."""
    s = Smd(src)
    par, tri = {}, []

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a

    for _, vs in s.tris:
        k = [tuple(round(float(x), 2) for x in v[1:4]) for v in vs]
        for a in k:
            par.setdefault(a, a)
        for a in k[1:]:
            par[find(a)] = find(k[0])
    B = {}
    for a in par:
        b = B.setdefault(find(a), [list(a), list(a)])
        for q in range(3):
            b[0][q], b[1][q] = min(b[0][q], a[q]), max(b[1][q], a[q])
    F = ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5))
    # smooth normals: studiomdl joins triangles by position AND normal, with flat ones every face becomes its own flat piece
    N = [[0.57735 if i >> q & 1 else -0.57735 for q in range(3)] for i in range(8)]
    s.tris, skip = [], 0
    for lo, hi in B.values():
        for q in range(3):
            if hi[q] - lo[q] < minimum:                 # flat pieces give zero-volume hulls
                m = (hi[q] + lo[q]) / 2
                lo[q], hi[q] = m - minimum / 2, m + minimum / 2
            lo[q] += shrink
            hi[q] -= shrink
        c = [[(hi if i >> q & 1 else lo)[q] for q in range(3)] for i in range(8)]
        for f in F:
            for t in ((f[0], f[1], f[2]), (f[0], f[2], f[3])):
                s.tris.append(("phys", [["0"] + ["%.4f" % x for x in c[i]] + ["%.5f" % x for x in N[i]] + ["0", "0"] for i in t]))
    s.nodes, s.frames = s.nodes[:1], [{0: s.frames[0][0]}]
    s.save(dst)
    print("%d boxes -> %s (use $concave and $maxconvexpieces %d)" % (len(B), dst, max(128, len(B))))
    if len(B) > 900:
        print("That is a lot: thousands of pieces make every player move slow. Merge or drop small parts.")
