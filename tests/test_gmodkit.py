"""Runs without Garry's Mod: every fixture is generated here. `python -m unittest discover tests`"""
import contextlib
import io
import math
import os
import struct
import sys
import tempfile
import unittest
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from gmodkit_lib import addon, bsp, common, lua, mdl, misc, smd, vmf, vtf  # noqa: E402

CUBE = [((0, 0, -1), (0, 2, 3, 1)), ((0, 0, 1), (4, 5, 7, 6)), ((0, -1, 0), (0, 1, 5, 4)), ((0, 1, 0), (2, 6, 7, 3)), ((-1, 0, 0), (0, 4, 6, 2)), ((1, 0, 0), (1, 3, 7, 5))]


def corner(i, s=16.0):
    return tuple(s if i >> q & 1 else -s for q in range(3))


def dump(path, data):
    with open(path, "wb") as fh:
        fh.write(data)


def make_model(folder, name="box", material="wall", inside_out=False, eye=0, checksum=7):
    """A cube as MDL v48 + VVD v4 + VTX v7."""
    verts, idx = [], []
    for n, f in CUBE:
        b = len(verts)
        verts += [(corner(i), n) for i in f]
        # SMD order is outward; a VTX stores it reversed
        for t in ((0, 1, 2), (0, 2, 3)):
            t = t if inside_out else (t[0], t[2], t[1])
            idx += [b + k for k in t]
    d = bytearray(408)
    d[0:12] = struct.pack("<4sii", b"IDST", 48, checksum)
    d[12:12 + len(name) + 4] = (name + ".mdl").encode()

    def blob(b):
        while len(d) % 4:
            d.append(0)
        o = len(d)
        d.extend(b)
        return o
    bone = blob(bytes(216))
    struct.pack_into("<ii", d, bone, blob(b"root\0") - bone, -1)
    tex = blob(bytes(64))
    struct.pack_into("<i", d, tex, blob(material.encode() + b"\0") - tex)
    cd = blob(struct.pack("<i", blob(b"models/test/\0")))
    bp = blob(bytes(16))
    mo = blob(bytes(148))
    me = blob(bytes(116))
    struct.pack_into("<4i", d, bp, blob(b"body\0") - bp, 1, 1, mo - bp)
    struct.pack_into("<4i", d, mo + 72, 1, me - mo, len(verts), 0)
    struct.pack_into("<ii", d, mo + 100, 0, eye)
    struct.pack_into("<4i", d, me, 0, mo - me, len(verts), 0)
    for o, n, p in ((156, 1, bone), (204, 1, tex), (212, 1, cd), (232, 1, bp)):
        struct.pack_into("<ii", d, o, n, p)
    struct.pack_into("<i", d, 76, len(d))
    base = os.path.join(folder, name)
    dump(base + ".mdl", d)
    n = len(verts)
    v = struct.pack("<4s3i8i4i", b"IDSV", 4, checksum, 1, *([n] * 8), 0, 64, 64, 64 + 48 * n)
    for p, no in verts:
        v += struct.pack("<3f3bB3f3f2f", 1, 0, 0, 0, 0, 0, 1, *p, *no, 0, 0)
    dump(base + ".vvd", v)
    x = struct.pack("<iiHHi", 7, 24, 53, 9, 3) + struct.pack("<5i", checksum, 1, 0, 1, 36)
    x += struct.pack("<ii", 1, 8) + struct.pack("<ii", 1, 8) + struct.pack("<iif", 1, 12, 0) + struct.pack("<iiB", 1, 9, 0)
    vo = 25
    io_ = vo + 9 * n
    so = io_ + 2 * len(idx)
    x += struct.pack("<6iB", n, vo, len(idx), io_, 1, so, 0)
    x += b"".join(struct.pack("<3BBH3b", 0, 0, 0, 1, i, 0, 0, 0) for i in range(n))
    x += struct.pack("<%dH" % len(idx), *idx)
    x += struct.pack("<4ihB2i", len(idx), 0, n, 0, 1, 1, 0, 0)
    dump(base + ".dx90.vtx", x)
    return base + ".mdl"


def make_vtf(w, h, fmt, alpha=b"\xff\xff" + bytes(6), minor=2, mips=None):
    mips = mips or max(w, h).bit_length()
    body = b""
    for i in range(mips - 1, -1, -1):
        mw, mh = max(1, w >> i), max(1, h >> i)
        blk = struct.pack("<HHI", i + 1, 5000, 0x1B1B1B1B)
        body += (alpha + blk if fmt == 15 else blk) * (max(1, (mw + 3) // 4) * max(1, (mh + 3) // 4))
    hs = 96 if minor >= 3 else 80
    d = bytearray(hs)
    struct.pack_into("<4s3I2HI2H", d, 0, b"VTF\0", 7, minor, hs, w, h, 0x2000, 1, 0)
    struct.pack_into("<i", d, 52, fmt)
    d[56] = mips
    struct.pack_into("<i", d, 57, -1)
    struct.pack_into("<H", d, 63, 1)
    if minor >= 3:
        struct.pack_into("<I", d, 68, 1)
        d[80:88] = vtf.HIGH + b"\0" + struct.pack("<I", hs)
    return bytes(d) + body


def make_bsp(path, name, props=("models/a.mdl",), skypaint=False):
    lump = {}
    ents = '{\n"classname" "worldspawn"\n"skyname" "painted"\n}\n{\n"classname" "info_player_start"\n}\n'
    lump[0] = (ents + ('{\n"classname" "env_skypaint"\n}\n' if skypaint else "") + '{\n"classname" "prop_dynamic"\n"model" "models/b.mdl"\n}\n').encode() + b"\0"
    names = ["brick/wall01", "maps/%s/brick/water_0_0_0" % name]
    blob, ofs = b"", []
    for n in names:
        ofs.append(len(blob))
        blob += n.encode() + b"\0"
    lump[43], lump[44] = blob, struct.pack("<%di" % len(ofs), *ofs)
    z = io.BytesIO()
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("materials/maps/%s/brick/water_0_0_0.vmt" % name, '"patch" { "include" "materials/maps/%s/x.vmt" }' % name)
    s = struct.pack("<i", len(props)) + b"".join(p.encode().ljust(128, b"\0") for p in props) + struct.pack("<i", 0) + struct.pack("<i", 5)
    d = bytearray(1036)
    d[0:8] = struct.pack("<4si", b"VBSP", 20)

    def put(i, b):
        while len(d) % 4:
            d.append(0)
        struct.pack_into("<iiii", d, 8 + 16 * i, len(d), len(b), 0, 0)
        d.extend(b)
    for i, b in lump.items():
        put(i, b)
    o = len(d) + (-len(d) % 4)
    put(35, struct.pack("<iiHHii", 1, bsp.SPRP, 0, 6, o + 20, len(s)) + s)
    put(8, bytes(64))
    put(40, z.getvalue())
    dump(path, d)


def side(plane, mat="brick/wall01"):
    return 'side\n{\n"id" "1"\n"plane" "%s"\n"material" "%s"\n}\n' % (plane, mat)


def box_solid(z0, z1, r=64):
    P = {k: "(%d %d %d)" % (x * r, y * r, z) for k, (x, y, z) in {"a": (-1, 1, z1), "b": (1, 1, z1), "c": (1, -1, z1), "d": (-1, -1, z1), "e": (-1, -1, z0), "f": (1, -1, z0), "g": (1, 1, z0), "h": (-1, 1, z0)}.items()}
    return "solid\n{\n\"id\" \"9\"\n" + "".join(side("%s %s %s" % tuple(P[c] for c in f)) for f in ("abc", "efg", "adc", "gfc", "had", "fec")) + "}\n"


SMD_HEAD = 'version 1\nnodes\n0 "pelvis" -1\n1 "upperarm_l" 0\n2 "lowerarm_l" 1\n3 "hand_l" 2\nend\nskeleton\ntime 0\n0 0 0 40 0 0 0\n1 5 0 20 0 0 0.3\n2 10 0 0 0 0.2 0\n3 9 0 0 0 0 0\n'


class Base(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.t = self._t.name
        self.bk = os.path.join(self.t, "_backup")

    def tearDown(self):
        self._t.cleanup()

    def p(self, *a):
        q = os.path.join(self.t, *a)
        os.makedirs(os.path.dirname(q), exist_ok=True)
        return q

    def write(self, rel, data):
        dump(self.p(*rel.split("/")), data if isinstance(data, bytes) else data.encode())
        return self.p(*rel.split("/"))

    def quiet(self, f, *a, **k):
        o = io.StringIO()
        with contextlib.redirect_stdout(o):
            r = f(*a, **k)
        self.out = o.getvalue()
        return r

    def codes(self, rep, levels="EW"):
        return {r["code"] for r in rep.rows if r["level"] in levels}


class Models(Base):
    def content(self):
        self.write("materials/models/test/wall.vmt", '"VertexLitGeneric" { "$basetexture" "models/test/wall" }')
        self.write("materials/models/test/wall.vtf", make_vtf(16, 16, 13))
        return common.Content([self.t])

    def test_clean_model(self):
        p, r = make_model(self.t), common.Report()
        mdl.check(p, r, self.content())
        self.assertEqual(self.codes(r), set(), r.rows)

    def test_missing_material_and_texture(self):
        r = common.Report()
        mdl.check(make_model(self.t, "a", "nope"), r, self.content())
        self.assertEqual(self.codes(r), {"missing-vmt"})
        os.remove(self.p("materials", "models", "test", "wall.vtf"))
        r = common.Report()
        mdl.check(make_model(self.t, "b"), r, common.Content([self.t]))
        self.assertEqual(self.codes(r), {"missing-vtf"})

    def test_eyeball_empty_checksum(self):
        for kw, code in (({"eye": -4736}, "eyeballindex"),):
            r = common.Report()
            mdl.check(make_model(self.t, "e", **kw), r)
            self.assertIn(code, self.codes(r))
        r = common.Report()
        mdl.check(self.write("zero.mdl", b""), r)
        self.assertEqual(self.codes(r), {"broken-mdl"})
        p = make_model(self.t, "c", checksum=1)
        q = make_model(self.t, "d", checksum=2)
        os.replace(q[:-4] + ".vvd", p[:-4] + ".vvd")
        r = common.Report()
        mdl.check(p, r)
        self.assertIn("checksum", self.codes(r))

    def test_winding_repair_and_restore(self):
        p, good = make_model(self.t, "w", inside_out=True), make_model(self.t, "ok")
        before = common.read(p[:-4] + ".dx90.vtx")
        r = common.Report()
        mdl.check(p, r)
        self.assertIn("inside-out", self.codes(r))
        self.quiet(mdl.fix_winding, [p, good], False, None)
        self.assertEqual(before, common.read(p[:-4] + ".dx90.vtx"), "dry run must not write")
        ok = common.read(good[:-4] + ".dx90.vtx")
        self.quiet(mdl.fix_winding, [p, good], True, self.bk)
        self.assertIn("still wrong 0", self.out)
        self.assertEqual(ok, common.read(good[:-4] + ".dx90.vtx"))
        r = common.Report()
        mdl.check(p, r)
        self.assertNotIn("inside-out", self.codes(r))
        self.quiet(common.restore, os.path.join(self.bk, os.listdir(self.bk)[0]), True)
        self.assertEqual(before, common.read(p[:-4] + ".dx90.vtx"))


class Textures(Base):
    def test_shrink_keeps_small_mips(self):
        for minor in (2, 5):
            p = self.write("t%d.vtf" % minor, make_vtf(64, 32, 13, minor=minor))
            old = vtf.Vtf(common.read(p))
            self.quiet(vtf.convert, [p], "shrink", 16, True, self.bk)
            new = vtf.Vtf(common.read(p))
            self.assertEqual((new.w, new.h, new.mips), (16, 8, old.mips - 2))
            self.assertEqual(new.levels()[0], old.levels()[2])

    def test_dxt1_only_when_alpha_unused(self):
        a = self.write("a.vtf", make_vtf(16, 16, 15, minor=3))
        b = self.write("b.vtf", make_vtf(16, 16, 15, alpha=b"\x80\xff" + bytes(6)))
        self.quiet(vtf.convert, [a, b], "dxt1", 0, True, self.bk)
        self.assertEqual([vtf.Vtf(common.read(p)).fmt for p in (a, b)], [13, 15])

    def test_dxt1_colours_identical(self):
        def pal(c0, c1, i, four):
            e = lambda c: ((c >> 11) * 255 / 31, (c >> 5 & 63) * 255 / 63, (c & 31) * 255 / 31)
            a, b = e(c0), e(c1)
            if i < 2:
                return (a, b)[i]
            self.assertTrue(four)
            return tuple((x * (4 - i) + y * (i - 1)) / 3 for x, y in zip(a, b))
        for c0, c1 in ((100, 60000), (60000, 100), (777, 777)):
            src = b"\xff" * 8 + struct.pack("<HHI", c0, c1, 0xE4E4E4E4)
            d0, d1, idx = struct.unpack("<HHI", vtf.dxt5_to_dxt1(src))
            for k in range(16):
                want = pal(c0, c1, 0xE4E4E4E4 >> 2 * k & 3, True)
                got = pal(d0, d1, idx >> 2 * k & 3, d0 > d1)
                for x, y in zip(want, got):
                    self.assertAlmostEqual(x, y, places=6)

    def test_problems(self):
        r = common.Report()
        vtf.check(self.write("n.vtf", make_vtf(48, 16, 13)), r)
        vtf.check(self.write("x.vtf", b"PNG"), r)
        vtf.check(self.write("cut.vtf", make_vtf(64, 64, 13)[:-50]), r)
        self.assertEqual(self.codes(r), {"not-power-of-two", "broken-vtf"})


class Maps(Base):
    def test_bsp(self):
        p, r = self.p("old_map.bsp"), common.Report()
        make_bsp(p, "old_map")
        self.write("addon/models/a.mdl", b"x")
        bsp.check(p, r, common.Content([self.p("addon", "x")[:-2]]))
        miss = {x["text"] for x in r.rows if x["code"].startswith("missing")}
        self.assertEqual(miss, {"models/b.mdl", "brick/wall01"})
        self.assertIn("black-sky", self.codes(r))
        self.assertEqual(bsp.Bsp(p).static_count, 5)

    def test_rename(self):
        p, q = self.p("old_map.bsp"), self.p("new_map.bsp")
        make_bsp(p, "old_map", skypaint=True)
        src = common.read(p)
        self.quiet(bsp.rename, p, q)
        self.assertEqual(src, common.read(p))
        b = bsp.Bsp(q)
        self.assertIn("maps/new_map/brick/water_0_0_0", b.texnames)
        self.assertEqual(b.pakfiles(), {"materials/maps/new_map/brick/water_0_0_0.vmt"})
        self.assertIn(b"maps/new_map/x.vmt", b.pak.read(b.pak.namelist()[0]))
        self.assertNotIn(b"old_map", common.read(q))
        r = common.Report()
        bsp.check(q, r)
        self.assertNotIn("renamed-file", self.codes(r))
        os.replace(q, self.p("other.bsp"))
        r = common.Report()
        bsp.check(self.p("other.bsp"), r)
        self.assertIn("renamed-file", self.codes(r))
        with self.assertRaises(SystemExit):
            self.quiet(bsp.rename, p, self.p("other.bsp"))

    def vmf(self, props, world=""):
        e = "".join('entity\r\n{\r\n\t"id" "%d"\r\n\t"classname" "prop_static"\r\n\t"angles" "0 0 0"\r\n\t"model" "models/%s"\r\n\t"origin" "%s"\r\n}\r\n' % (i + 10, m, o) for i, (m, o) in enumerate(props))
        return self.write("m.vmf", 'versioninfo\r\n{\r\n}\r\nworld\r\n{\r\n"id" "1"\r\n"skyname" "painted"\r\n' + world + "}\r\n" + e)

    def test_vmf_check(self):
        p, r = self.vmf([("box.mdl", "0 0 0"), ("box.mdl", "0 0 0")], box_solid(0, 16384)), common.Report()
        vmf.check(p, r)
        self.assertLessEqual({"duplicate-prop", "map-edge", "black-sky", "no-spawn"}, self.codes(r))

    def test_set_touches_only_target_lines(self):
        p = self.vmf([("box.mdl", "0 0 0"), ("tree.mdl", "9 9 9")])
        a = common.read(p)
        with contextlib.ExitStack() as st:
            st.enter_context(_patched(vmf, "hammer_running", lambda: False))
            self.quiet(vmf.set_keys, p, [("model", "models/tr*")], [("angles", "0 90 0"), ("fademaxdist", "3000")], True, self.bk)
        b = common.read(p)
        x, y = a.split(b"\n"), b.split(b"\n")
        self.assertEqual(len(y), len(x) + 1)
        self.assertEqual(sorted(set(y) - set(x)), [b'\t"angles" "0 90 0"\r', b'\t"fademaxdist" "3000"\r'])

    def test_geometry(self):
        make_model(os.path.dirname(self.p("models", "x")))
        c = common.Content([self.t])
        p = self.vmf([("box.mdl", "0 0 16"), ("box.mdl", "8 0 16.2"), ("box.mdl", "0 0 200")], box_solid(-16, 0))
        self.quiet(vmf.zfight, p, c, None, 0.4)
        self.assertIn("1 prop pair(s)", self.out)
        self.quiet(vmf.floating, p, c, None, 6)
        self.assertIn("1 of 3 props", self.out)
        self.assertIn("id 12", self.out)

    def test_matrix_matches_source(self):
        m = vmf.matrix((0, 90, 0))
        self.assertAlmostEqual(m[1][0], 1)              # yaw 90 turns +x into +y
        m = vmf.matrix((90, 0, 0))
        self.assertAlmostEqual(m[2][0], -1)             # pitch 90 looks down


@contextlib.contextmanager
def _patched(o, n, v):
    old = getattr(o, n)
    setattr(o, n, v)
    try:
        yield
    finally:
        setattr(o, n, old)


class Animation(Base):
    def test_self_retarget_is_identity(self):
        ref = self.write("ref.smd", SMD_HEAD + "end\n")
        anim = self.write("anim.smd", SMD_HEAD + "time 1\n0 3 1 38 0.1 0.2 0.3\n1 5 0 20 0.5 -0.4 1.1\n2 10 0 0 0 1.2 0\nend\n")
        self.quiet(smd.retarget, anim, ref, ref, None, self.p("out.smd"))
        a, b = smd.Smd(anim), smd.Smd(self.p("out.smd"))
        for f in (0, 1):
            for (ra, pa), (rb, pb) in zip(a.world(a.frames[f]), b.world(b.frames[f])):
                for x, y in zip(pa + sum(ra, []), pb + sum(rb, [])):
                    self.assertAlmostEqual(x, y, places=3)

    def test_retarget_keeps_target_proportions(self):
        ref = self.write("ref.smd", SMD_HEAD + "end\n")
        big = self.write("big.smd", SMD_HEAD.replace("0 0 0 40", "0 0 0 80").replace("2 10 0 0", "2 22 0 0") + "end\n")
        anim = self.write("anim.smd", SMD_HEAD.replace("0 0 0 40", "0 4 0 40") + "end\n")
        self.quiet(smd.retarget, anim, ref, big, None, self.p("out.smd"))
        f = smd.Smd(self.p("out.smd")).frames[0]
        self.assertAlmostEqual(f[0][0][0], 8, places=3)  # movement scales with height
        self.assertAlmostEqual(f[2][0][0], 22, places=3)

    def test_euler_round_trip(self):
        for a in ((0.3, -1.2, 2.9), (1, 0.1, -3), (0, 0, 0)):
            for x, y in zip(sum(smd.euler(*smd.angles(smd.euler(*a))), []), sum(smd.euler(*a), [])):
                self.assertAlmostEqual(x, y, places=9)

    def test_rootmotion(self):
        body = "".join("time %d\n0 %d 0 40 0 0 0\n" % (t, min(t, 5) * 10) for t in range(1, 11))
        p = self.write("a.smd", SMD_HEAD + body + "end\n")
        self.quiet(smd.rootmotion, p, None, 30, self.p("still.smd"))
        self.assertIn("moves 50.0", self.out)
        self.assertIn("ends at frame 5 of 10", self.out)
        self.assertEqual({f[0][0][0] for f in smd.Smd(self.p("still.smd")).frames}, {0.0})

    def tri(self, weights="1 0 1", flip=False):
        out = "triangles\n"
        for n, f in CUBE:
            for t in ((0, 1, 2), (0, 2, 3)):
                t = (t[0], t[2], t[1]) if flip else t
                out += "wall\n" + "".join("0 %g %g %g %d %d %d 0 0 %s\n" % (corner(f[k]) + n + (weights,)) for k in t)
        return SMD_HEAD + "end\n" + out + "end\n"

    def test_mesh_checks_flip_boxes_qc(self):
        r = common.Report()
        smd.check(self.write("ok.smd", self.tri()), r)
        self.assertEqual(self.codes(r), set())
        p = self.write("bad.smd", self.tri("1 0 0", True))
        r = common.Report()
        smd.check(p, r)
        self.assertEqual(self.codes(r), {"inside-out", "no-weight"})
        self.quiet(smd.flip, p, self.p("fixed.smd"))
        r = common.Report()
        smd.check(self.p("fixed.smd"), r)
        self.assertNotIn("inside-out", self.codes(r))
        self.quiet(smd.boxes, self.p("ok.smd"), self.p("col.smd"))
        r = common.Report()
        smd.check(self.p("col.smd"), r)
        self.assertEqual(self.codes(r), set())
        self.quiet(smd.qc, self.p("ok.smd"), "test/box.mdl", ["models/test"], "static", None, self.p("col.smd"), None, self.p("box.qc"))
        q = common.read(self.p("box.qc")).decode()
        self.assertIn("$staticprop", q)
        self.quiet(smd.qc, self.p("ok.smd"), "test/box.mdl", ["models/test"], "prop", None, None, ["l1.smd", "l2.smd"], self.p("lod.qc"))
        self.assertIn("$lod 47\n{\n", common.read(self.p("lod.qc")).decode().replace("\r", ""))   # 32 units x 14 / 9.6


class LuaLint(Base):
    def lint(self, src, name="lua/autorun/client/cl_x.lua"):
        r = common.Report()
        lua.lint([self.write(name, src)], r)
        return r

    def test_hook_return(self):
        r = self.lint('hook.Add("InitPostEntity", "a", function() if x then return end foo(function() return 5 end) return true end)')
        self.assertEqual([x["code"] for x in r.rows if x["level"] == "E"], ["hook-return"])
        self.assertEqual(self.lint('hook.Add("InitPostEntity", "a", function() if x then return end foo(function() return 5 end) end)').rows, [])
        self.assertEqual(self.lint('-- hook.Add("Initialize","a",function() return true end)\nlocal s = [[hook.Add("Initialize","a",function() return true end)]]').rows, [])
        self.assertIn("hook-return", self.codes(self.lint("function PLUGIN:InitPostEntity() return false end")))

    def test_others(self):
        self.assertIn("per-frame", self.codes(self.lint('hook.Add("Think","a",function() for _, e in ipairs(ents.GetAll()) do end end)')))
        self.assertNotIn("per-frame", self.codes(self.lint('hook.Add("Think","a",function() x = x or Material("a") end)')))
        self.assertIn("nw-string", self.codes(self.lint('ply:SetNW2String("a", table.concat(t, ";"))')))
        self.assertIn("global-clash", self.codes(self.lint("SHOP = SHOP or {}\nfunction SHOP() end")))
        self.assertIn("remote-code", self.codes(self.lint('http.Fetch(u, function(body) RunString(body) end)')))
        self.assertIn("chromium-86", self.codes(self.lint("p:SetHTML([[<style>.a{position:absolute;inset:0}</style>]])")))
        self.assertNotIn("chromium-86", self.codes(self.lint("p:SetHTML([[<style>.a{box-shadow:inset 0 0 4px red}</style>]])")))


class Rest(Base):
    def wav(self, ch, rate, n=4410):
        s = b"".join(struct.pack("<h", int(8000 * math.sin(i * 0.05))) * ch for i in range(n))
        cue = struct.pack("<I6I", 1, 1, 400, 0x61746164, 0, 0, 400)
        fmt = struct.pack("<HHIIHH", 1, ch, rate, rate * ch * 2, ch * 2, 16)
        body = b"WAVE" + b"".join(t + struct.pack("<I", len(c)) + c for t, c in ((b"fmt ", fmt), (b"data", s), (b"cue ", cue)))
        return b"RIFF" + struct.pack("<I", len(body)) + body

    def test_wav(self):
        p, r = self.write("s.wav", self.wav(2, 44100)), common.Report()
        misc.wav_check(p, r)
        self.assertEqual(self.codes(r), {"stereo"})
        self.quiet(misc.wav_convert, [p], 22050, True, self.bk)
        w = misc.Wav(p)
        self.assertEqual((w.ch, w.rate, len(w.data) // 2, w.loop), (1, 22050, 2205, True))
        self.assertEqual(struct.unpack_from("<I", next(c for t, c in w.chunks if t == b"cue "), 8)[0], 200)

    def test_addon(self):
        self.write("ad/addon.json", '{"title":"x","type":"map","tags":["fun","fun2"]}')
        self.write("ad/lua/autorun/a.lua", 'local u = "https://discord.com/api/webhooks/1234/abcdEFG"')
        self.write("ad/models/a.sw.vtx", b"1")
        self.write("ad/readme.md", b"1")
        r = common.Report()
        addon.check(self.p("ad", "x")[:-2], r)
        self.assertEqual(self.codes(r), {"addon-json", "leak", "not-allowed"})
        self.assertTrue(addon.allowed("gamemodes/a/content/models/x/y.mdl"))
        self.assertFalse(addon.allowed("gamemodes/a/b/c.txt"))

    def test_split_keeps_model_files_together(self):
        for n in "abc":
            for e in (".mdl", ".vvd", ".dx90.vtx"):
                self.write("big/models/%s%s" % (n, e), b"0" * 1000)
        self.quiet(addon.split, self.p("big", "x")[:-2], self.p("parts", "x")[:-2], 7e-6, True)
        got = {d: {f.split(".")[0] for _, _, fs in os.walk(self.p("parts", d)) for f in fs} for d in os.listdir(self.p("parts", "x")[:-2])}
        self.assertEqual(sorted(x for s in got.values() for x in s), ["a", "b", "c"])

    @unittest.skipUnless(os.name == "nt", "junctions are a Windows feature")
    def test_junctions_are_not_followed(self):
        import _winapi
        self.write("real/keep.txt", b"1")
        os.makedirs(self.p("build", "x"))
        _winapi.CreateJunction(self.p("real", "x")[:-2], self.p("build", "link"))
        self.assertEqual(list(common.walk(self.p("build", "x")[:-2])), [])
        self.assertEqual(self.quiet(addon.links, self.p("build", "x")[:-2]), 1)
        os.rmdir(self.p("build", "link"))               # removes the link only
        self.assertTrue(os.path.exists(self.p("real", "keep.txt")))


if __name__ == "__main__":
    unittest.main()
