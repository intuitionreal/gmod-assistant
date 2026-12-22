"""VMF checks and surgical key edits. The file is never re-serialised: edits touch single lines only."""
import math
import os
import re
import struct
import subprocess

from .common import atomic_write, Backup, norm, read
from . import mdl as M

TOKEN = re.compile(r'"([^"]*)"|([{}])|([^\s{}"]+)')
EDGE = 16352
VVD_LIMIT = 2048 * 1048576


class Node:
    __slots__ = ("name", "keys", "kids", "line", "lines", "open")

    def __init__(self, name, line):
        self.name, self.line, self.keys, self.kids, self.lines, self.open = name, line, {}, [], {}, line

    def all(self, name):
        return [k for k in self.kids if k.name == name]


def load(path):
    raw = read(path)
    text = raw.decode("utf-8", "surrogateescape")
    root = Node("root", 0)
    stack, pend = [root], None
    for ln, line in enumerate(text.split("\n")):
        for m in TOKEN.finditer(line):
            if m.group(2) == "{":
                n = Node((pend or "").lower(), ln)
                n.open = ln
                stack[-1].kids.append(n)
                stack.append(n)
                pend = None
            elif m.group(2) == "}":
                if len(stack) > 1:
                    stack.pop()
                pend = None
            else:
                t = m.group(1) if m.group(1) is not None else m.group(3)
                if pend is None:
                    pend = t
                else:
                    top = stack[-1]
                    if top.name == "vertices_plus":     # repeated "v" keys
                        top.keys.setdefault("_list", []).append(t)
                    else:
                        top.keys[pend.lower()] = t
                        top.lines[pend.lower()] = ln
                    pend = None
    if len(stack) != 1:
        raise SystemExit("unbalanced braces: %s is truncated or damaged" % path)
    return text, root


def nums(s):
    return [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?(?:e[-+]?\d+)?", s or "", re.I)]


def triple(s):
    v = nums(s)
    return v[:3] if len(v) >= 3 else [0.0, 0.0, 0.0]


def matrix(a):
    p, y, r = (math.radians(v) for v in a)
    sp, cp, sy, cy, sr, cr = math.sin(p), math.cos(p), math.sin(y), math.cos(y), math.sin(r), math.cos(r)
    return ((cp * cy, sr * sp * cy - cr * sy, cr * sp * cy + sr * sy),
            (cp * sy, sr * sp * sy + cr * cy, cr * sp * sy - sr * cy), (-sp, sr * cp, cr * cp))


def hammer_running():
    try:
        out = subprocess.run(["tasklist"], capture_output=True, text=True, errors="replace").stdout.lower()
    except OSError:
        return False
    return "hammer.exe" in out or "hammerplusplus.exe" in out


def ents(root):
    return [n for n in root.kids if n.name == "entity"]


def check(path, rep, content=None):
    f = os.path.basename(path)
    _, root = load(path)
    world = next((n for n in root.kids if n.name == "world"), None)
    if world is None:
        rep.add("E", f, "no-world", "no world block", "not a complete VMF")
        return
    es = ents(root)
    kinds = [e.keys.get("classname", "") for e in es]
    statics = [e for e in es if e.keys.get("classname", "").startswith("prop_static")]
    compile_only = ("prop_static", "prop_detail", "func_detail", "func_viscluster", "light", "info_overlay", "env_cubemap", "info_no_dynamic", "func_occluder", "func_instance")
    edicts = [k for k in kinds if not k.startswith(compile_only)]
    if len(statics) > 16384:
        rep.add("E", f, "static-props", "%d prop_static, limit 16384" % len(statics), "merge props in a compile copy before vbsp; extra props silently vanish")
    if len(edicts) > 4000:
        rep.add("W", f, "entities", "%d networked entities" % len(edicts), "GMod stops at 8192 with players, weapons and props included")
    models = {}
    seen = {}
    for e in es:
        m = norm(e.keys.get("model", ""))
        if m.endswith(".mdl"):
            models.setdefault(m, []).append(e)
        if e.keys.get("classname", "").startswith("prop_") and m:
            k = (m, tuple(round(v, 1) for v in triple(e.keys.get("origin")) + triple(e.keys.get("angles"))))
            if k in seen:
                rep.add("W", f, "duplicate-prop", "id %s is an exact copy of id %s (%s)" % (e.keys.get("id"), seen[k], m), "delete one: stacked copies flicker")
            seen.setdefault(k, e.keys.get("id"))
    if len(models) > 4000:
        rep.add("I", f, "model-count", "%d different models" % len(models), "static props are fine (a map with 5,298 runs), but only about 4,096 non-static models can be precached")
    sky = norm(world.keys.get("skyname", ""))
    if sky == "painted" and "env_skypaint" not in kinds:
        rep.add("W", f, "black-sky", "skyname is painted but there is no env_skypaint", "add env_skypaint")
    if not any(k.startswith("info_player") for k in kinds):
        rep.add("E", f, "no-spawn", "no info_player_start", "add at least one")
    if "light_environment" not in kinds and not any(k.startswith("light") for k in kinds):
        rep.add("W", f, "no-light", "no light entity", "the map compiles fullbright or black")
    mats, far = set(), 0
    disp = [0, 0, 0, 0, 0]
    for owner in [world] + es:
        for s in owner.all("solid"):
            out = False
            for side in s.all("side"):
                mats.add(norm(side.keys.get("material", "")))
                if any(abs(v) > EDGE for v in nums(side.keys.get("plane"))):
                    out = True
                for di in side.all("dispinfo"):
                    disp[min(4, int(nums(di.keys.get("power", "0"))[0]))] += 1
            if out:
                far += 1
                rep.add("E", f, "map-edge", "solid %s goes past %d units" % (s.keys.get("id"), EDGE), "vbsp reports an unbounded volume close to 16384; pull it in")
    if sum(disp) > 2048:
        rep.add("W", f, "displacements", "%d" % sum(disp), "Valve's vbsp stops at 2048; Hammer++'s compilers accept more (2,880 compiled for us)")
    if disp[4]:
        rep.add("I", f, "power-4", "%d displacements with power 4" % disp[4], "power 3 has a quarter of the triangles and much cheaper physics")
    if content:
        for m, es2 in sorted(models.items()):
            if not content.has(m):
                rep.add("E", f, "missing-model", "%s (x%d)" % (m, len(es2)), "Hammer does not read Workshop .gma files: extract the addon into garrysmod/addons")
        for t in sorted(mats):
            if t and not content.has("materials/" + t + ".vmt"):
                rep.add("E", f, "missing-material", t, "purple-black")
        tot, rows = M.vvd_budget([content.files[m] for m in models if content.has(m) and content.files[m].lower().endswith(".mdl")])
        if tot > VVD_LIMIT * 0.85:
            rep.add("E" if tot > VVD_LIMIT else "W", f, "hammer-memory", "%.0f MB of vertex data, Hammer++ crashed at about 2048" % (tot / 1048576),
                    "edit an unmerged copy, or lower the biggest: " + ", ".join(os.path.basename(p) for _, p in rows[:3]))
        rep.add("I", f, "vertex-data", "%.0f MB in %d models" % (tot / 1048576, len(rows)))
    rep.add("I", f, "summary", "%d static props, %d networked entities, %d models, %d displacements" % (len(statics), len(edicts), len(models), sum(disp)))


def set_keys(path, where, assign, apply, backup_root):
    text, root = load(path)
    lines = text.split("\n")
    conds = [(k.lower(), v.lower()) for k, v in where]
    if not conds:
        raise SystemExit("give at least one --where key=value")
    hits = []
    for e in ents(root):
        if all(norm(e.keys.get(k, "\0")) == norm(v) if not v.endswith("*") else norm(e.keys.get(k, "")).startswith(norm(v[:-1])) for k, v in conds):
            hits.append(e)
    insert = {}
    for e in hits:
        for k, v in assign:
            if '"' in v:
                raise SystemExit("values cannot contain quotes")
            ln = e.lines.get(k.lower())
            if ln is not None:
                lines[ln] = re.sub(r'^(\s*"[^"]*"\s*)"[^"]*"', lambda m: m.group(1) + '"' + v + '"', lines[ln], count=1)
            else:
                insert.setdefault(e.open, []).append('\t"%s" "%s"%s' % (k, v, "\r" if lines[e.open].endswith("\r") else ""))
    out = []
    for i, l in enumerate(lines):
        out.append(l)
        out.extend(insert.get(i, ()))
    print("%d entit%s match" % (len(hits), "y" if len(hits) == 1 else "ies"))
    if not apply or not hits:
        print("dry run, add --apply --backup <folder>" if hits else "nothing to do")
        return
    if hammer_running():
        raise SystemExit("Hammer is open. If this map is loaded there, its next save would undo the edit. Close it and run again.")
    bk = Backup(backup_root, "vmf")
    bk.save(path)
    atomic_write(path, "\n".join(out).encode("utf-8", "surrogateescape"))
    _, r2 = load(path)
    if len(ents(r2)) != len(ents(root)):
        raise SystemExit("entity count changed, restore from " + bk.dir)
    print("written, backup in " + bk.dir)


# ------------------------------------------------------------------ geometry of placed props
class Geo:
    def __init__(self, content):
        self.c, self.cache = content, {}

    def tris(self, model):
        """[(material index, p0, p1, p2)] of LOD0, first model of every bodypart."""
        if model in self.cache:
            return self.cache[model]
        out = []
        p = self.c.files.get(model, "")
        try:
            if p.lower().endswith(".mdl"):
                m, v, x = M.Mdl(p), M.read_vvd(p[:-4] + ".vvd"), M.read_vtx(p[:-4] + ".dx90.vtx")
                pos = [struct.unpack_from("<3f", v["raw"], v["vs"] + 48 * o + 16) for o in v["order"]]
                flat = {(k["bp"], k["m"]): k for k in m.models}
                for l, b, mi, k, vo, io, ni, strip in x["groups"]:
                    if l or mi or strip:
                        continue
                    md = flat[(b, mi)]
                    base = md["vstart"] + md["meshes"][k][2]
                    ids = [base + struct.unpack_from("<H", x["raw"], vo + 9 * q + 4)[0] for q in struct.unpack_from("<%dH" % ni, x["raw"], io)]
                    out += [(md["meshes"][k][0], pos[ids[t]], pos[ids[t + 2]], pos[ids[t + 1]]) for t in range(0, ni, 3)]
        except (M.Bad, OSError, struct.error, IndexError, KeyError):
            pass
        self.cache[model] = out
        return out


def placed(root, content, box, geo):
    """Yields (entity, model, [(material, w0, w1, w2)]) for props whose origin is inside box."""
    for e in ents(root):
        if not e.keys.get("classname", "").startswith("prop_"):
            continue
        o = triple(e.keys.get("origin"))
        if box and any(not box[i] <= o[i] <= box[i + 3] for i in range(3)):
            continue
        m = norm(e.keys.get("model", ""))
        t = geo.tris(m)
        if t:
            R = matrix(triple(e.keys.get("angles")))
            s = (nums(e.keys.get("uniformscale") or "") or nums(e.keys.get("modelscale") or "") or [1])[0] or 1
            w = lambda p: tuple(s * (R[i][0] * p[0] + R[i][1] * p[1] + R[i][2] * p[2]) + o[i] for i in range(3))
            yield e, m, [(a, w(p), w(q), w(r)) for a, p, q, r in t]


def _inside(p, a, b, c, eps):
    d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
    if abs(d) < 1e-9:
        return None
    u = ((b[1] - c[1]) * (p[0] - c[0]) + (c[0] - b[0]) * (p[1] - c[1])) / d
    v = ((c[1] - a[1]) * (p[0] - c[0]) + (a[0] - c[0]) * (p[1] - c[1])) / d
    return (u, v, 1 - u - v) if min(u, v, 1 - u - v) > eps else None


def zfight(path, content, box, tol):
    """Horizontal faces of different props at the same height that overlap: flickering floors."""
    _, root = load(path)
    geo, grid, faces = Geo(content), {}, []
    for e, m, ts in placed(root, content, box, geo):
        for mat, a, b, c in ts:
            nx = (b[1] - a[1]) * (c[2] - a[2]) - (b[2] - a[2]) * (c[1] - a[1])
            ny = (b[2] - a[2]) * (c[0] - a[0]) - (b[0] - a[0]) * (c[2] - a[2])
            nz = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            if abs(nz) < 1 or abs(nx) + abs(ny) > 0.02 * abs(nz):
                continue
            k = len(faces)
            faces.append((e.keys.get("id"), m, nz > 0, a, b, c, abs(nz) / 2))
            z = round((a[2] + b[2] + c[2]) / 3)
            for gx in range(int(min(a[0], b[0], c[0]) // 128), int(max(a[0], b[0], c[0]) // 128) + 1):
                for gy in range(int(min(a[1], b[1], c[1]) // 128), int(max(a[1], b[1], c[1]) // 128) + 1):
                    grid.setdefault((gx, gy, z), []).append(k)
    pairs, seen = {}, set()
    for (gx, gy, z), ks in grid.items():
        near = ks + grid.get((gx, gy, z + 1), [])
        for i in ks:
            fi = faces[i]
            ci = [sum(p[q] for p in fi[3:6]) / 3 for q in range(3)]
            for j in near:
                fj = faces[j]
                if fi[0] == fj[0] or fi[2] != fj[2] or (min(i, j), max(i, j)) in seen:
                    continue
                cj = [sum(p[q] for p in fj[3:6]) / 3 for q in range(3)]
                if abs(ci[2] - cj[2]) > tol:
                    continue
                seen.add((min(i, j), max(i, j)))
                if _inside(ci, *fj[3:6], 0.02) or _inside(cj, *fi[3:6], 0.02):
                    p = pairs.setdefault(tuple(sorted((fi[0], fj[0]))), [0, ci, {fi[0]: fi[1], fj[0]: fj[1]}])
                    p[0] += min(fi[6], fj[6])
    rows = sorted(pairs.items(), key=lambda kv: -kv[1][0])
    for (a, b), (area, at, ms) in rows[:60]:
        print("%8.0f sq units  id %s %s  x  id %s %s  near %s" % (area, a, ms[a], b, ms[b], " ".join("%.0f" % v for v in at)))
    print("%d prop pair(s) flicker, %d horizontal faces checked. Move one of each pair 0.5-1 unit." % (len(rows), len(faces)))


def floating(path, content, box, gap):
    """Props with nothing under their lowest points: compares with brushes, displacements and other props."""
    _, root = load(path)
    geo, grid = Geo(content), {}

    def put(owner, a, b, c):
        for gx in range(int(min(a[0], b[0], c[0]) // 128), int(max(a[0], b[0], c[0]) // 128) + 1):
            for gy in range(int(min(a[1], b[1], c[1]) // 128), int(max(a[1], b[1], c[1]) // 128) + 1):
                grid.setdefault((gx, gy), []).append((owner, a, b, c))

    for owner in [n for n in root.kids if n.name in ("world", "entity")]:
        for s in owner.all("solid"):
            sides = s.all("side")
            dis = [x for x in sides if x.all("dispinfo")]
            for side in dis or sides:
                pl = nums(side.keys.get("plane"))
                if len(pl) < 9:
                    continue
                vp = side.all("vertices_plus")
                poly = []
                if vp:                                  # Hammer++ stores the exact corners
                    poly = [tuple(nums(l)) for l in vp[0].keys.get("_list", [])]
                p0, p1, p2 = (tuple(pl[i:i + 3]) for i in (0, 3, 6))
                p3 = tuple(p0[i] + p2[i] - p1[i] for i in range(3))
                poly = poly or [p0, p1, p2, p3]
                if dis:
                    di = side.all("dispinfo")[0]
                    n = 2 ** int(nums(di.keys.get("power", "2"))[0])
                    st = triple(di.keys.get("startposition"))
                    k = min(range(4), key=lambda i: sum((poly[i][q] - st[q]) ** 2 for q in range(3)))
                    A, B, C, D = (poly[(k + i) % 4] for i in range(4))
                    rows = {t: [nums(di.all(t)[0].keys.get("row%d" % r)) if di.all(t) else [] for r in range(n + 1)] for t in ("normals", "distances", "offsets")}
                    P = []
                    for r in range(n + 1):
                        for c in range(n + 1):
                            u, v = r / n, c / n
                            b0 = [(A[q] * (1 - u) + B[q] * u) * (1 - v) + (D[q] * (1 - u) + C[q] * u) * v for q in range(3)]
                            d = rows["distances"][r][c] if len(rows["distances"][r]) > c else 0
                            nn = rows["normals"][r][3 * c:3 * c + 3] or [0, 0, 0]
                            of = rows["offsets"][r][3 * c:3 * c + 3] or [0, 0, 0]
                            P.append(tuple(b0[q] + nn[q] * d + of[q] for q in range(3)))
                    for r in range(n):
                        for c in range(n):
                            a = r * (n + 1) + c
                            put("w", P[a], P[a + 1], P[a + n + 1])
                            put("w", P[a + 1], P[a + n + 2], P[a + n + 1])
                else:
                    for i in range(1, len(poly) - 1):
                        put("w", poly[0], poly[i], poly[i + 1])
    todo = []
    for e, m, ts in placed(root, content, box, geo):
        i = e.keys.get("id")
        zs = min(p[2] for t in ts for p in t[1:])
        low = [p for t in ts for p in t[1:] if p[2] < zs + 2]
        for t in ts:
            put(i, *t[1:])
        todo.append((i, m, low[::max(1, len(low) // 6)][:6]))
    bad = []
    for i, m, low in todo:
        best = None
        for p in low:
            for owner, a, b, c in grid.get((int(p[0] // 128), int(p[1] // 128)), ()):
                if owner == i:
                    continue
                w = _inside(p, a, b, c, -0.001)
                if w:
                    z = w[0] * a[2] + w[1] * b[2] + w[2] * c[2]
                    if z <= p[2] + 24:
                        best = p[2] - z if best is None else min(best, p[2] - z)
        if best is None or best > gap:
            bad.append((best if best is not None else 1e9, i, m, low[0]))
    for g, i, m, p in sorted(bad, reverse=True)[:80]:
        print("id %-8s gap %-8s %s at %s" % (i, "nothing" if g >= 1e9 else "%.0f" % g, m, " ".join("%.0f" % v for v in p)))
    print("%d of %d props have more than %g units of air below them. Hanging lamps, birds and wall pieces are normal: look before deleting." % (len(bad), len(todo), gap))


def merge_plan(path, content, cell):
    """Where merging static props saves draw calls. Only props with the same materials gain anything."""
    _, root = load(path)
    groups, cache = {}, {}
    for e in ents(root):
        if not e.keys.get("classname", "").startswith("prop_static"):
            continue
        m = norm(e.keys.get("model", ""))
        if m not in cache:
            p = content.files.get(m, "")
            try:
                x = M.Mdl(p) if p.lower().endswith(".mdl") else None
                cache[m] = (tuple(sorted(norm(t) for t in x.textures)), x.verts) if x else None
            except (M.Bad, struct.error):
                cache[m] = None
        if cache[m]:
            o = triple(e.keys.get("origin"))
            groups.setdefault((cache[m][0], tuple(int(v // cell) for v in o)), []).append((e.keys.get("id"), m, cache[m][1]))
    save, rows = 0, []
    for (mats, c), g in groups.items():
        parts = max(1, math.ceil(sum(x[2] for x in g) / 60000))
        s = (len(g) - parts) * len(mats)
        if s > 0:
            save += s
            rows.append((s, len(g), c, mats))
    for s, n, c, mats in sorted(rows, reverse=True)[:40]:
        print("saves %4d draws: %3d props in cell %s with %s" % (s, n, c, ", ".join(mats[:3])))
    print("%d group(s), at most %d draw calls saved. Every merged piece is new vertex data: keep the unmerged VMF for editing." % (len(rows), save))
