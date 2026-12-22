"""VTF 7.0-7.5: inspect, shrink by dropping top mips (lossless), DXT5 -> DXT1 when alpha is unused, duplicate report."""
import hashlib
import os
import struct

from .common import atomic_write, Backup, read

NAMES = {0: "RGBA8888", 1: "ABGR8888", 2: "RGB888", 3: "BGR888", 4: "RGB565", 5: "I8", 6: "IA88", 8: "A8", 11: "ARGB8888",
         12: "BGRA8888", 13: "DXT1", 14: "DXT3", 15: "DXT5", 16: "BGRX8888", 20: "DXT1A", 22: "UV88", 24: "RGBA16F", 25: "RGBA16"}
BPP = {0: 4, 1: 4, 2: 3, 3: 3, 4: 2, 5: 1, 6: 2, 7: 1, 8: 1, 9: 3, 10: 3, 11: 4, 12: 4, 16: 4, 17: 2, 18: 2, 19: 2, 21: 2, 22: 2,
       23: 4, 24: 8, 25: 8, 26: 4}
BLOCK = {13: 8, 20: 8, 14: 16, 15: 16}
NOMIP, NOLOD, ONEBIT, EIGHTBIT, ENVMAP = 0x100, 0x200, 0x1000, 0x2000, 0x4000
LOW, HIGH = b"\x01\0\0", b"\x30\0\0"


def size_of(fmt, w, h, d=1):
    if fmt in BLOCK:
        return max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * BLOCK[fmt] * d
    return w * h * BPP[fmt] * d


class Vtf:
    def __init__(self, data):
        if data[:4] != b"VTF\0":
            raise ValueError("not a VTF file")
        self.raw = data
        self.minor = struct.unpack_from("<I", data, 8)[0]
        self.hsize = struct.unpack_from("<I", data, 12)[0]
        self.w, self.h, self.flags, self.frames, first = struct.unpack_from("<HHIHH", data, 16)
        self.fmt = struct.unpack_from("<i", data, 52)[0]
        self.mips = data[56]
        lf = struct.unpack_from("<i", data, 57)[0]
        self.depth = max(1, struct.unpack_from("<H", data, 63)[0]) if self.minor >= 2 else 1
        self.faces = 1 if not self.flags & ENVMAP else (6 if self.minor >= 5 or first == 0xFFFF else 7)
        if self.fmt not in BLOCK and self.fmt not in BPP:
            raise ValueError("image format %d is not one Source knows (BC7?)" % self.fmt)
        self.low = size_of(lf, data[61], data[62]) if lf >= 0 and data[61] and data[62] else 0
        self.res = []
        if self.minor >= 3:
            n = struct.unpack_from("<I", data, 68)[0]
            if n > 32:
                raise ValueError("corrupt resource table")
            self.res = [(data[80 + 8 * k:83 + 8 * k], data[83 + 8 * k], struct.unpack_from("<I", data, 84 + 8 * k)[0]) for k in range(n)]
            self.hi = next((v for t, _, v in self.res if t == HIGH), None)
        else:
            self.hi = self.hsize + self.low
        self.hisize = sum(self.level(i) for i in range(self.mips))
        if self.hi is None or self.hi + self.hisize > len(data):
            raise ValueError("image data is cut off")

    def dims(self, i):
        return max(1, self.w >> i), max(1, self.h >> i), max(1, self.depth >> i)

    def level(self, i, fmt=None):
        return size_of(self.fmt if fmt is None else fmt, *self.dims(i)) * self.frames * self.faces

    def levels(self):
        """Image bytes per mip, index 0 = largest. On disk they are stored smallest first."""
        out, o = {}, self.hi
        for i in range(self.mips - 1, -1, -1):
            out[i] = self.raw[o:o + self.level(i)]
            o += self.level(i)
        return out

    def rebuild(self, high, fmt=None, drop=0, clear=0):
        d = bytearray(self.raw)
        if fmt is not None:
            struct.pack_into("<i", d, 52, fmt)
        w, h, z = self.dims(drop)
        struct.pack_into("<HH", d, 16, w, h)
        struct.pack_into("<I", d, 20, self.flags & ~clear)
        if self.minor >= 2:
            struct.pack_into("<H", d, 63, z)
        d[56] = self.mips - drop
        if self.minor < 3:
            return bytes(d[:self.hi]) + high + bytes(d[self.hi + self.hisize:])
        parts = []
        for k, (t, f, v) in enumerate(self.res):
            if f & 2:                                   # value stored inline, no data block
                continue
            if t == HIGH:
                b = high
            elif t == LOW:
                b = self.raw[v:v + self.low]
            else:
                b = self.raw[v:v + 4 + struct.unpack_from("<I", self.raw, v)[0]]
            parts.append((v, k, b))
        parts.sort()
        out = d[:parts[0][0]]
        for _, k, b in parts:
            struct.pack_into("<I", out, 84 + 8 * k, len(out))
            out += b
        return bytes(out)


def alpha_unused(v):
    """True when every pixel of a DXT5 image is fully opaque. Mips under 4x4 hold padding, so they are not judged."""
    if v.fmt != 15:
        return False
    for i, data in v.levels().items():
        w, h, _ = v.dims(i)
        if w < 4 or h < 4:
            continue
        for a in {data[o:o + 8] for o in range(0, len(data), 16)}:
            a0, a1, bits = a[0], a[1], int.from_bytes(a[2:], "little")
            for _ in range(16):
                k = bits & 7
                bits >>= 3
                if not ((k == 0 and a0 == 255) or (k == 1 and a1 == 255) or (a0 == a1 == 255 and k != 6) or (k == 7 and a0 <= a1)):
                    return False
    return True


def dxt5_to_dxt1(data):
    """Colour stays bit-identical: DXT5 colour blocks are always in 4-colour mode, so order the end points for DXT1."""
    out = bytearray(len(data) // 2)
    for o in range(0, len(data), 16):
        c0, c1, idx = struct.unpack_from("<HHI", data, o + 8)
        if c0 < c1:
            c0, c1, idx = c1, c0, idx ^ 0x55555555
        elif c0 == c1:
            idx = 0
        struct.pack_into("<HHI", out, o // 2, c0, c1, idx)
    return bytes(out)


def pow2(n):
    return n > 0 and n & (n - 1) == 0


def check(path, rep, maxsize=2048):
    try:
        v = Vtf(read(path))
    except (ValueError, struct.error, KeyError) as e:
        rep.add("E", path, "broken-vtf", str(e), "convert again; Source cannot read BC4-BC7, use DXT1/DXT5/BGRA8888")
        return
    mb = v.hisize / 1048576
    if not (pow2(v.w) and pow2(v.h)):
        rep.add("E", path, "not-power-of-two", "%dx%d" % (v.w, v.h), "resize to 256/512/1024/2048; models show purple or black otherwise")
    if max(v.w, v.h) > maxsize:
        rep.add("W", path, "large", "%dx%d %s, %.1f MB" % (v.w, v.h, NAMES.get(v.fmt, v.fmt), mb), "`vtf shrink --max %d`" % maxsize)
    if v.fmt not in BLOCK and mb > 1 and v.fmt not in (24, 25):
        rep.add("W", path, "uncompressed", "%dx%d %s, %.1f MB" % (v.w, v.h, NAMES.get(v.fmt, v.fmt), mb), "use DXT1/DXT5 unless it is UI or a gradient")
    if v.mips == 1 and max(v.w, v.h) > 64 and not v.flags & NOMIP:
        rep.add("W", path, "no-mips", "%dx%d" % (v.w, v.h), "world textures without mips shimmer in the distance")
    if alpha_unused(v):
        rep.add("I", path, "unused-alpha", "DXT5 with opaque alpha, %.1f MB could be %.1f" % (mb, mb / 2), "`vtf dxt1` halves it without quality loss")


def convert(paths, mode, maxsize, apply, backup_root):
    before = after = n = 0
    bk = Backup(backup_root, "vtf") if apply else None
    for p in paths:
        try:
            v = Vtf(read(p))
        except (ValueError, struct.error, KeyError) as e:
            print("skip %s: %s" % (p, e))
            continue
        if mode == "shrink":
            drop = 0
            while max(v.w, v.h) >> drop > maxsize and drop < v.mips - 1:
                drop += 1
            if not drop:
                if max(v.w, v.h) > maxsize:
                    print("skip %s: no smaller mips stored, resize the source image" % p)
                continue
            lv = v.levels()
            new = v.rebuild(b"".join(lv[i] for i in range(v.mips - 1, drop - 1, -1)), drop=drop)
            note = "%dx%d -> %dx%d" % ((v.w, v.h) + v.dims(drop)[:2])
        else:
            if not alpha_unused(v):
                continue
            lv = v.levels()
            new = v.rebuild(b"".join(dxt5_to_dxt1(lv[i]) for i in range(v.mips - 1, -1, -1)), fmt=13, clear=ONEBIT | EIGHTBIT)
            note = "DXT5 -> DXT1"
        Vtf(new)                                        # must parse again before it replaces anything
        n += 1
        before += len(v.raw)
        after += len(new)
        print("%s  %s" % (note, p))
        if apply:
            bk.save(p)
            atomic_write(p, new)
    print("%d texture(s), %.1f MB -> %.1f MB%s" % (n, before / 1048576, after / 1048576,
          (", backup in " + bk.dir) if apply and n else "" if apply else " (dry run, add --apply --backup <folder>)"))


def duplicates(paths):
    sizes = {}
    for p in paths:
        sizes.setdefault(os.path.getsize(p), []).append(p)
    waste, groups = 0, []
    for s, ps in sizes.items():
        if len(ps) < 2:
            continue
        by = {}
        for p in ps:
            by.setdefault(hashlib.md5(read(p)).digest(), []).append(p)
        for g in by.values():
            if len(g) > 1:
                groups.append((s * (len(g) - 1), g))
                waste += s * (len(g) - 1)
    for w, g in sorted(groups, reverse=True):
        print("%.1f MB wasted:" % (w / 1048576))
        for p in g:
            print("   " + p)
    print("%d group(s), %.1f MB of copies. Point the .vmt files at one copy; delete the others only after `mdl check --game` is clean." % (len(groups), waste / 1048576))
