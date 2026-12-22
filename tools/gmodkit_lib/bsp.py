"""Compiled map tools: missing content, content list for packing, rename without recompiling, before/after comparison."""
import io
import lzma
import os
import re
import struct
import zipfile

from .common import norm, read, vmt_missing
from . import mdl as M

SPRP = 0x73707270
MAX_STATIC = 16384


def unlzma(b):
    """Source wraps LZMA streams in its own 17-byte header."""
    if b[:4] != b"LZMA":
        return b
    size, _ = struct.unpack_from("<II", b, 4)
    return lzma.LZMADecompressor(lzma.FORMAT_ALONE).decompress(b[12:17] + struct.pack("<Q", size) + b[17:], size)


class Bsp:
    def __init__(self, path):
        self.path = path
        self.d = d = read(path)
        if d[:4] != b"VBSP":
            raise SystemExit("%s is not a Source BSP" % path)
        self.version = struct.unpack_from("<i", d, 4)[0]
        self.lumps = [struct.unpack_from("<iiii", d, 8 + 16 * i) for i in range(64)]
        self.name = os.path.splitext(os.path.basename(path))[0].lower()
        text = self.lump(0).decode("latin-1", "replace")
        self.ents = [re.findall(r'"([^"]*)"\s+"([^"]*)"', b) for b in re.findall(r"\{(.*?)\}", text, re.S)]
        raw, tab = self.lump(43), self.lump(44)
        self.texnames = []
        for o in struct.unpack("<%di" % (len(tab) // 4), tab):
            self.texnames.append(raw[o:raw.find(b"\0", o)].decode("latin-1"))
        self.pak = zipfile.ZipFile(io.BytesIO(self.lump(40))) if self.lumps[40][1] else None
        self.statics()

    def lump(self, i):
        o, n, _, _ = self.lumps[i]
        return unlzma(self.d[o:o + n])

    def statics(self):
        self.static_models, self.static_count = [], 0
        g = self.lump(35)
        if len(g) < 4:
            return
        e = [struct.unpack_from("<iHHii", g, 4 + 16 * i) for i in range(struct.unpack_from("<i", g, 0)[0])]
        ends = sorted([x[3] for x in e if x[3]] + [self.lumps[35][0] + self.lumps[35][1]])
        for gid, flags, _, o, n in e:
            if gid != SPRP:
                continue
            end = next((x for x in ends if x > o), o + n)
            b = unlzma(self.d[o:end] if flags & 1 else self.d[o:o + n])
            c = struct.unpack_from("<i", b, 0)[0]
            self.static_models = [b[4 + 128 * j:132 + 128 * j].split(b"\0")[0].decode("latin-1") for j in range(c)]
            p = 4 + 128 * c
            p += 4 + 2 * struct.unpack_from("<i", b, p)[0]
            self.static_count = struct.unpack_from("<i", b, p)[0]

    def pakfiles(self):
        return {norm(n) for n in self.pak.namelist()} if self.pak else set()

    def refs(self):
        models, mats, sounds = set(map(norm, self.static_models)), set(), set()
        for e in self.ents:
            for k, v in e:
                k, lv = k.lower(), norm(v)
                if lv.endswith(".mdl"):
                    models.add(lv)
                elif lv.endswith((".wav", ".mp3", ".ogg")):
                    sounds.add("sound/" + lv.lstrip("*#@<>^)}$!?"))
                elif k == "skyname" and lv and lv != "painted":
                    mats.update("skybox/" + lv + s for s in ("bk", "dn", "ft", "lf", "rt", "up"))
                elif k in ("material", "texture", "detailmaterial", "overlaymaterial") and lv:
                    mats.add(re.sub(r"\.(vmt|vtf|spr)$", "", lv))
                elif k == "model" and lv.endswith((".vmt", ".spr")):
                    mats.add(re.sub(r"\.(vmt|spr)$", "", lv))
        mats.update(norm(t) for t in self.texnames)
        return models, {re.sub(r"^materials/", "", m) for m in mats}, sounds


def check(path, rep, content=None):
    b = Bsp(path)
    f = os.path.basename(path)
    if b.static_count > MAX_STATIC:
        rep.add("E", f, "static-props", "%d static props, limit is %d" % (b.static_count, MAX_STATIC), "the extra ones are silently not drawn; merge props")
    cls = [dict((k.lower(), v) for k, v in e) for e in b.ents]
    kinds = [c.get("classname", "") for c in cls]
    if not any(k.startswith(("info_player", "gmod_player_start")) for k in kinds):
        rep.add("E", f, "no-spawn", "no player start entity", "add info_player_start")
    if any(norm(c.get("skyname", "")) == "painted" for c in cls) and "env_skypaint" not in kinds:
        rep.add("W", f, "black-sky", "skyname is painted but there is no env_skypaint", "add env_skypaint or use a normal skybox")
    foreign = {m.group(1) for m in (re.match(r"maps/([^/]+)/", norm(t)) for t in b.texnames) if m} - {b.name}
    if foreign:
        rep.add("E", f, "renamed-file", "materials still point to maps/%s/" % ", ".join(sorted(foreign)), "the file was renamed by hand; use `bsp rename`")
    if not b.lumps[8][1] and not b.lumps[53][1]:
        rep.add("W", f, "no-lighting", "no lightmaps", "run vrad, or the map is fullbright")
    pak = b.pakfiles()
    if b.static_count and not any(p.endswith(".vhv") for p in pak):
        rep.add("W", f, "static-prop-light", "no baked light for static props", "vrad: -StaticPropLighting -StaticPropPolys -TextureShadows")
    if content:
        models, mats, sounds = b.refs()
        have = lambda r: r in pak or content.has(r)
        for m in sorted(models):
            if not have(m):
                rep.add("E", f, "missing-model", m, "ERROR in game: add it to the addon or pack it")
        for t in sorted(mats):
            if t.startswith("tools/") or not t:
                continue
            r = "materials/" + t + ".vmt"
            if not have(r):
                rep.add("E", f, "missing-material", t, "purple-black in game: add it to the addon or pack it")
            elif r not in pak:
                for x in vmt_missing(content, r):
                    rep.add("E" if "basetexture" in x else "W", f, "missing-vtf", "%s -> %s" % (t, x), "add the .vtf")
        for s in sorted(sounds):
            if not have(s):
                rep.add("W", f, "missing-sound", s, "add the sound file")
    rep.add("I", f, "summary", "%d static props, %d entities, %d models, %d materials, %d packed files, %.0f MB" % (
        b.static_count, len(b.ents), len(set(b.static_models)), len(b.texnames), len(pak), len(b.d) / 1048576))


def files_needed(path, content):
    """Everything the map needs outside the BSP: {relative path: real file or archive}."""
    b = Bsp(path)
    pak = b.pakfiles()
    models, mats, sounds = b.refs()
    out, missing = {}, set()

    def take(rel):
        rel = norm(rel)
        if rel in out or rel in pak:
            return False
        if not content.has(rel):
            missing.add(rel)
            return False
        out[rel] = content.files[rel]
        return True

    def material(rel):
        if take(rel):
            raw = content.read(rel)
            if raw is None:
                return
            from .common import VMT_TEX
            t = raw.decode("utf-8", "replace")
            for _, v in VMT_TEX.findall(re.sub(r"//[^\n]*", "", t)):
                v = re.sub(r"\.vtf$", "", norm(v))
                if v and not v.startswith(("_rt_", "env_cubemap")):
                    take("materials/" + v + ".vtf")
            for inc in re.findall(r'"?include"?\s+"([^"]+)"', t, re.I):
                material(norm(inc))

    todo = list(models)
    while todo:
        m = norm(todo.pop())
        if not take(m):
            continue
        real = out[m]
        for ext in (".vvd", ".dx90.vtx", ".phy", ".ani"):
            if content.has(m[:-4] + ext):
                take(m[:-4] + ext)
        if real.lower().endswith(".mdl"):
            try:
                x = M.Mdl(real)
            except (M.Bad, struct.error):
                continue
            todo += x.includes
            for t in x.textures:
                hit = next((p for p in x.material_paths(t) if content.has(p) or p in pak), None)
                if hit:
                    material(hit)
                else:
                    missing.add(x.material_paths(t)[0])
    for t in mats:
        if t and not t.startswith("tools/"):
            material("materials/" + t + ".vmt")
    for s in sounds:
        take(s)
    return out, missing


def compare(a, b):
    x, y = Bsp(a), Bsp(b)
    rows = [("file MB", len(x.d) / 1048576, len(y.d) / 1048576), ("static props", x.static_count, y.static_count),
            ("static models", len(set(x.static_models)), len(set(y.static_models))), ("entities", len(x.ents), len(y.ents)),
            ("brushes", x.lumps[18][1] // 12, y.lumps[18][1] // 12), ("displacements", x.lumps[26][1] // 176, y.lumps[26][1] // 176),
            ("lightmap MB", (x.lumps[8][1] + x.lumps[53][1]) / 1048576, (y.lumps[8][1] + y.lumps[53][1]) / 1048576),
            ("prop light files", sum(n.endswith(".vhv") for n in x.pakfiles()), sum(n.endswith(".vhv") for n in y.pakfiles())),
            ("cubemaps", x.lumps[42][1] // 16, y.lumps[42][1] // 16), ("pak files", len(x.pakfiles()), len(y.pakfiles()))]
    bad = 0
    print("%-18s %12s %12s" % ("", "old", "new"))
    for n, p, q in rows:
        flag = p > 0 and q < p * 0.7
        bad += flag
        print("%-18s %12.10g %12.10g%s" % (n, round(p, 1), round(q, 1), "   <-- dropped, check before publishing" if flag else ""))
    for t, i in (("models", 0), ("materials", 1)):
        p, q = x.refs()[i], y.refs()[i]
        for s, l in (("new", sorted(q - p)), ("gone", sorted(p - q))):
            print("%s %s: %d %s" % (s, t, len(l), ", ".join(l[:15]) + (" ..." if len(l) > 15 else "")))
    return 1 if bad else 0


def rename(src, dst):
    """Rewrites maps/<old>/ paths in entities, material names and the pakfile. Always writes a new file."""
    if os.path.exists(dst):
        raise SystemExit("%s already exists; choose another output" % dst)
    b = Bsp(src)
    new = os.path.splitext(os.path.basename(dst))[0]
    if new != new.lower() or not re.fullmatch(r"[a-z0-9_\-]+", new):
        raise SystemExit("use a lower-case map name (Linux servers are case-sensitive)")
    old = {m.group(1) for m in (re.match(r"maps/([^/]+)/", norm(t)) for t in b.texnames) if m} | {b.name}
    if any(b.lumps[i][3] for i in (0, 40, 43, 44)):
        raise SystemExit("the BSP is compressed; run `bspzip -repack <map>` first")
    pat = re.compile(rb"(maps[/\\])(?:" + b"|".join(re.escape(o.encode()) for o in sorted(old, key=len, reverse=True)) + rb")(?=[/\\])", re.I)
    nb = new.encode()
    sub = lambda s: pat.sub(lambda m: m.group(1) + nb, s)
    d, add, stat = bytearray(b.d), [], {}
    ent = b.lump(0)
    if sub(ent) != ent:
        add.append((0, sub(ent)))
    stat["entity refs"] = len(pat.findall(ent))
    names = [sub(t.encode("latin-1")) for t in b.texnames]
    stat["materials"] = sum(n.decode("latin-1") != t for n, t in zip(names, b.texnames))
    if stat["materials"]:
        blob, ofs = bytearray(), []
        for n in names:
            ofs.append(len(blob))
            blob += n + b"\0"
        add += [(43, bytes(blob)), (44, struct.pack("<%di" % len(ofs), *ofs))]
    n = 0
    if b.pak:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
            for i in b.pak.infolist():
                body = b.pak.read(i)
                nn = sub(i.filename.encode("latin-1", "replace")).decode("latin-1")
                nbody = sub(body) if i.filename.lower().endswith((".vmt", ".txt")) else body
                n += nn != i.filename or nbody != body
                z.writestr(zipfile.ZipInfo(nn, date_time=i.date_time), nbody)
        if n:
            add.append((40, buf.getvalue()))
    stat["packed files"] = n
    o, ln = b.lumps[40][:2]
    # the pakfile is normally last: cut it off, otherwise the map grows by a dead copy
    if n and all(p[0] + p[1] <= o for i, p in enumerate(b.lumps) if i != 40 and p[1]) and o + ln >= len(d) - 16:
        del d[o:]
    for l, _ in add:                                    # blank the replaced text so the old name is really gone
        if l != 40:
            d[b.lumps[l][0]:b.lumps[l][0] + b.lumps[l][1]] = bytes(b.lumps[l][1])
    for l, v in sorted(add, key=lambda t: t[0] == 40):
        while len(d) % 4:
            d.append(0)
        struct.pack_into("<iiii", d, 8 + 16 * l, len(d), len(v), b.lumps[l][2], 0)
        d += v
    with open(dst, "xb") as fh:
        fh.write(d)
    left = Bsp(dst)
    rest = [t for t in left.texnames if pat.search(t.encode("latin-1"))]
    print("%s -> %s  %s, %.0f MB, old name left in %d material(s)" % (b.name, new, stat, len(d) / 1048576, len(rest)))
    print("Also rename: .nav, .ain, maps/thumb/<map>.png, and every Lua/config line that names the map. Server and clients need the same file.")
