"""Compiled model doctor: MDL v44-49 + VVD v4 + VTX v7. Reads only; winding repair is the single writing function."""
import math
import os
import struct

from .common import atomic_write, Backup, norm, read, vmt_missing

COMPANIONS = (".vvd", ".dx90.vtx")


class Bad(Exception):
    pass


class Mdl:
    def __init__(self, path):
        self.path = path
        self.d = d = read(path)
        if len(d) < 408:
            raise Bad("file is %d bytes - the compile failed (usually too many vertices)" % len(d))
        if d[:4] != b"IDST":
            raise Bad("not a Source model (magic %r)" % d[:4])
        self.version, self.checksum = struct.unpack_from("<ii", d, 4)
        self.name = d[12:76].split(b"\0")[0].decode("latin-1")
        self.length = self.i(76)
        self.illum = struct.unpack_from("<3f", d, 92)
        self.flags = self.i(152)
        self.nseq = self.i(188)
        self.nflex = self.i(260)
        n, o = self.i(156), self.i(160)
        self.bones = []
        for k in range(self.count(n, 1024, "bones")):
            b = o + 216 * k
            self.bones.append((self.s(b + self.i(b)), self.i(b + 4)))
        n, o = self.i(204), self.i(208)
        self.textures = [self.s(o + 64 * k + self.i(o + 64 * k)) for k in range(self.count(n, 4096, "materials"))]
        n, o = self.i(212), self.i(216)
        self.cd = [self.s(self.i(o + 4 * k)) for k in range(self.count(n, 256, "material folders"))]
        n, o = self.i(336), self.i(340)
        self.includes = [self.s(o + 8 * k + self.i(o + 8 * k + 4)) for k in range(self.count(n, 1024, "includemodels"))]
        n, o = self.i(232), self.i(236)
        self.models = []       # flat list in (bodypart, model) order
        for b in range(self.count(n, 1024, "bodyparts")):
            bo = o + 16 * b
            nm, mi = self.i(bo + 4), self.i(bo + 12)
            for m in range(self.count(nm, 4096, "models")):
                mo = bo + mi + 148 * m
                nmesh, meshi, nv, vi = struct.unpack_from("<4i", d, self.at(mo + 72, 16))
                meshes = []
                for k in range(self.count(nmesh, 1024, "meshes")):
                    me = mo + meshi + 116 * k
                    mat, _, mnv, voff = struct.unpack_from("<4i", d, self.at(me, 16))
                    meshes.append((mat, mnv, voff))
                self.models.append({"bp": b, "m": m, "name": d[mo:mo + 64].split(b"\0")[0].decode("latin-1"), "verts": nv,
                                    "vstart": vi // 48, "meshes": meshes, "eyes": self.i(mo + 100),
                                    "eyeofs": self.i(mo + 104), "ofs": mo})
        self.verts = sum(m["verts"] for m in self.models)

    def at(self, o, n=4):
        if o < 0 or o + n > len(self.d):
            raise Bad("offset %d points outside the file (%d bytes) - header is corrupt" % (o, len(self.d)))
        return o

    def i(self, o):
        return struct.unpack_from("<i", self.d, self.at(o))[0]

    def s(self, o):
        e = self.d.find(b"\0", self.at(o, 1))
        return self.d[o:e].decode("latin-1")

    def count(self, n, top, what):
        if not 0 <= n <= top:
            raise Bad("impossible number of %s: %d" % (what, n))
        return n

    def material_paths(self, name):
        n = norm(name)
        return ["materials/" + norm(c + "/" + n) + ".vmt" for c in (self.cd or [""])] + ["materials/" + n + ".vmt"]


def read_vvd(path):
    v = read(path)
    if v[:4] != b"IDSV":
        raise Bad("not a VVD file")
    _, ver, cs, nl = struct.unpack_from("<4siii", v, 0)
    lod = struct.unpack_from("<8i", v, 16)
    nfix, fixs, vs, ts = struct.unpack_from("<4i", v, 48)
    total = (ts - vs) // 48 if ts else (len(v) - vs) // 48
    if nfix:
        order = []
        for k in range(nfix):
            _, src, n = struct.unpack_from("<3i", v, fixs + 12 * k)
            order.extend(range(src, src + n))
    else:
        order = range(lod[0])
    return {"raw": v, "checksum": cs, "lods": nl, "lodverts": lod[:max(1, nl)], "total": total, "vs": vs, "order": order}


def read_vtx(path):
    """[(lod, bp, model, mesh, vert offset, index offset, index count, tristrip?)], header, switch distances."""
    x = read(path)
    cs, nl, _, nbp, bpo = struct.unpack_from("<5i", x, 16)
    for sg, st in ((25, 27), (33, 35)):        # v49 branch files carry two more ints per strip group
        try:
            out, sw = [], {}
            for b in range(nbp):
                bo = bpo + 8 * b
                nm, mo = struct.unpack_from("<ii", x, bo)
                for m in range(nm):
                    p = bo + mo + 8 * m
                    n, lo = struct.unpack_from("<ii", x, p)
                    for l in range(n):
                        q = p + lo + 12 * l
                        nme, meo, dist = struct.unpack_from("<iif", x, q)
                        sw[l] = max(sw.get(l, 0), dist)
                        for k in range(nme):
                            r = q + meo + 9 * k
                            ng, go = struct.unpack_from("<ii", x, r)
                            for g in range(ng):
                                h = r + go + sg * g
                                nv, vo, ni, io, ns, so = struct.unpack_from("<6i", x, h)
                                if not (0 <= h + io and h + io + 2 * ni <= len(x) and 0 <= h + vo and h + vo + 9 * nv <= len(x)):
                                    raise struct.error
                                strip = any(x[h + so + st * z + 18] & 2 for z in range(ns))
                                if not strip and ni % 3:
                                    raise struct.error
                                out.append((l, b, m, k, h + vo, h + io, ni, strip))
            return {"raw": x, "checksum": cs, "lods": nl, "groups": out, "switch": [sw[k] for k in sorted(sw)]}
        except struct.error:
            continue
    raise Bad("VTX layout not understood")


def winding(mdl, vvd, vtx, sample=1200):
    """Share of LOD0 triangles that face the right way, or None. In a VTX the front face runs AGAINST (v1-v0)x(v2-v0)."""
    flat = {(m["bp"], m["m"]): m for m in mdl.models}
    order, raw, vs, x = vvd["order"], vvd["raw"], vvd["vs"], vtx["raw"]
    groups = [g for g in vtx["groups"] if g[0] == 0 and not g[7]]
    step = max(1, sum(g[6] // 3 for g in groups) // sample)
    good = bad = 0
    for _, b, m, k, vo, io, ni, _ in groups:
        md = flat[(b, m)]
        base = md["vstart"] + md["meshes"][k][2]
        for t in range(0, ni - 2, 3 * step):
            p, n = [], [0.0, 0.0, 0.0]
            for q in struct.unpack_from("<3H", x, io + 2 * t):
                vi = base + struct.unpack_from("<H", x, vo + 9 * q + 4)[0]
                if vi >= len(order):
                    break
                f = struct.unpack_from("<6f", raw, vs + 48 * order[vi] + 16)
                p.append(f[:3])
                n = [n[a] + f[3 + a] for a in range(3)]
            if len(p) < 3:
                continue
            u = [p[1][a] - p[0][a] for a in range(3)]
            w = [p[2][a] - p[0][a] for a in range(3)]
            dot = ((u[1] * w[2] - u[2] * w[1]) * n[0] + (u[2] * w[0] - u[0] * w[2]) * n[1] + (u[0] * w[1] - u[1] * w[0]) * n[2])
            if dot < 0:
                good += 1
            elif dot > 0:
                bad += 1
    return good / (good + bad) if good + bad >= 4 else None


def check(path, rep, content=None):
    f = path
    try:
        m = Mdl(path)
    except (Bad, struct.error) as e:
        rep.add("E", f, "broken-mdl", str(e), "recompile; if it is 0 bytes split the mesh or use a lower source LOD")
        return None
    if not 44 <= m.version <= 49:
        rep.add("E", f, "mdl-version", "version %d; GMod loads 44-49" % m.version, "decompile and recompile with GMod's studiomdl")
    if m.length != len(m.d):
        rep.add("E", f, "mdl-length", "header says %d bytes, file has %d" % (m.length, len(m.d)), "copy is truncated or was patched without updating the length")
    for md in m.models:
        o = md["ofs"] + md["eyeofs"]
        if md["eyeofs"] < 0 or (md["eyes"] and not 0 <= o < len(m.d)):
            rep.add("E", f, "eyeballindex", "%s: eyeballindex %d with %d eyeballs" % (md["name"], md["eyeofs"], md["eyes"]),
                    "current GMod rejects the whole model (ERROR). Recompile, or write a valid non-negative offset")
    if len(m.bones) > 256:
        rep.add("E", f, "bones", "%d bones" % len(m.bones), "split into bonemerged parts or remove helper bones")
    elif len(m.bones) > 128:
        rep.add("I", f, "bones", "%d bones" % len(m.bones), "above Valve's 128: current GMod loads it (a 234-bone horse runs), other Source tools may refuse")
    if m.nflex > 96:
        rep.add("W", f, "flexes", "%d flexes" % m.nflex, "flex controllers are limited to 96")
    if len(m.textures) > 32:
        rep.add("I", f, "many-materials", "%d materials = at least that many draw calls" % len(m.textures), "atlas textures")
    has_mesh = any(md["meshes"] for md in m.models)
    parts = {}
    if has_mesh:
        for ext, rd in ((".vvd", read_vvd), (".dx90.vtx", read_vtx)):
            p = path[:-4] + ext
            if not os.path.isfile(p):
                rep.add("E", f, "missing-companion", os.path.basename(p), "ship .mdl, .vvd, .dx90.vtx (and .phy) together")
                continue
            try:
                parts[ext] = rd(p)
            except (Bad, struct.error) as e:
                rep.add("E", f, "broken-companion", "%s: %s" % (os.path.basename(p), e), "recompile")
                continue
            if parts[ext]["checksum"] != m.checksum:
                rep.add("E", f, "checksum", "%s belongs to another compile" % os.path.basename(p), "copy all files of the same compile")
    if ".vvd" in parts and parts[".vvd"]["total"] > 65536:
        rep.add("W", f, "vertices", "%d vertices over all LODs" % parts[".vvd"]["total"], "older studiomdl/tools stop at 65,536 per model")
    if len(parts) == 2:
        w = winding(m, parts[".vvd"], parts[".dx90.vtx"])
        if w is not None and w <= 0.3:
            rep.add("E", f, "inside-out", "only %d%% of triangles face outward" % round(w * 100),
                    "run `mdl winding --apply` (flips triangle order). Do not flip normals")
        elif w is not None and w < 0.7:
            rep.add("W", f, "mixed-winding", "%d%% of triangles face outward" % round(w * 100), "double-sided cards are normal; otherwise fix in the source mesh")
        sw = parts[".dx90.vtx"]["switch"]
        tris = sum(g[6] // 3 for g in parts[".dx90.vtx"]["groups"] if g[0] == 0)
        if tris > 15000 and len(sw) < 2:
            rep.add("I", f, "no-lod", "%d triangles, no LOD" % tris, "add $lod blocks")
    if content:
        for t in m.textures:
            hit = next((p for p in m.material_paths(t) if content.has(p)), None)
            if not hit:
                dummy = norm(t) in ("phys", "phy", "collision", "null", "empty")
                rep.add("I" if dummy else "E", f, "missing-vmt", "%s (looked in %s)" % (t, ", ".join(m.cd) or "materials root"), "add the .vmt or fix $cdmaterials")
                continue
            for x in vmt_missing(content, hit):
                rep.add("E" if "basetexture" in x else "W", f, "missing-vtf", "%s -> %s" % (hit, x), "add the .vtf or fix the path in the .vmt")
        for inc in m.includes:
            if not content.has(inc):
                rep.add("E", f, "missing-include", inc, "ship the $includemodel animation pack; without it the model T-poses")
    return m


def excuse_packs(models, rep):
    """Files that other models only $includemodel for animation are never drawn: their missing meshes and materials do not matter."""
    inc = {"/" + norm(i) for m in models if m for i in m.includes}
    if not inc:
        return
    for r in rep.rows:
        p = "/" + norm(r["file"])
        if r["code"] in ("missing-vmt", "missing-vtf", "missing-companion", "vertices", "no-lod") and any(p.endswith(i) for i in inc):
            r.update(level="I", code="animation-pack", fix="only used through $includemodel, never drawn: harmless")


def info(path):
    m = Mdl(path)
    r = {"name": m.name, "version": m.version, "bones": len(m.bones), "vertices": m.verts, "materials": m.textures,
         "cdmaterials": m.cd, "includemodels": m.includes, "sequences": m.nseq, "flexes": m.nflex, "illumposition": m.illum,
         "bodygroup_models": [[x["bp"], x["name"], x["verts"]] for x in m.models]}
    if os.path.isfile(path[:-4] + ".dx90.vtx"):
        x = read_vtx(path[:-4] + ".dx90.vtx")
        r["lod_triangles"] = [sum(g[6] // 3 for g in x["groups"] if g[0] == l) for l in range(x["lods"])]
        r["lod_switch"] = [round(s, 2) for s in x["switch"]]
    return r


def fix_winding(paths, apply, backup_root):
    todo, skipped = [], 0
    for p in paths:
        try:
            m = Mdl(p)
            if not any(md["meshes"] for md in m.models):
                continue
            v, x = read_vvd(p[:-4] + ".vvd"), read_vtx(p[:-4] + ".dx90.vtx")
        except (Bad, struct.error, OSError):
            skipped += 1
            continue
        w = winding(m, v, x)
        if w is not None and w <= 0.3:
            if any(g[7] for g in x["groups"]):
                print("skip (tristrips): " + p)
                continue
            todo.append((p, x))
            print("inside-out: %s (%d%% correct)" % (p, round(w * 100)))
    print("%d model(s) to flip, %d unreadable" % (len(todo), skipped))
    if not apply:
        if todo:
            print("dry run - look at one of them in HLMV first, then add --apply --backup <folder>")
        return
    bk = Backup(backup_root, "winding")
    for p, x in todo:
        f = p[:-4] + ".dx90.vtx"
        bk.save(f)
        d = bytearray(x["raw"])
        seen = set()
        for *_, io, ni, _ in x["groups"]:
            if io in seen:
                continue
            seen.add(io)
            for t in range(io, io + 2 * ni, 6):
                d[t + 2:t + 4], d[t + 4:t + 6] = d[t + 4:t + 6], d[t + 2:t + 4]
        atomic_write(f, bytes(d))
    left = sum(1 for p, _ in todo if (winding(Mdl(p), read_vvd(p[:-4] + ".vvd"), read_vtx(p[:-4] + ".dx90.vtx")) or 1) <= 0.3)
    print("flipped %d, still wrong %d, backup in %s" % (len(todo), left, bk.dir))


def vvd_budget(models):
    """Vertex data bytes of the given .mdl files (Hammer++ dies near 2 GB in total)."""
    tot, rows = 0, []
    for p in models:
        f = p[:-4] + ".vvd"
        if os.path.isfile(f):
            n = os.path.getsize(f)
            tot += n
            rows.append((n, p))
    return tot, sorted(rows, reverse=True)


def lod_distance(switch, size=1.0):
    """Rough distance in units at which a $lod switch value is reached (1080p, 90 fov). metric = 100 / pixels-per-unit."""
    return switch * 960.0 / 100.0 / max(size, 1e-6) if switch > 0 else math.inf
