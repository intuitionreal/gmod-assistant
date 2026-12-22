"""WAV checks/conversion and game engine detection."""
import array
import os
import struct
import sys

from .common import atomic_write, Backup, is_link, read


class Wav:
    def __init__(self, path):
        d = read(path)
        if d[:4] != b"RIFF" or d[8:12] != b"WAVE":
            raise ValueError("not a WAV file" + (" (Ogg data with a .wav name)" if d[:4] == b"OggS" else ""))
        self.chunks, o = [], 12
        while o + 8 <= len(d):
            t, n = d[o:o + 4], struct.unpack_from("<I", d, o + 4)[0]
            self.chunks.append([t, d[o + 8:o + 8 + n]])
            o += 8 + n + (n & 1)
        g = lambda t: next((c[1] for c in self.chunks if c[0] == t), None)
        if g(b"fmt ") is None or g(b"data") is None:
            raise ValueError("no fmt/data chunk")
        self.tag, self.ch, self.rate, _, _, self.bits = struct.unpack_from("<HHIIHH", g(b"fmt "))
        if self.tag == 0xFFFE:
            self.tag = struct.unpack_from("<H", g(b"fmt "), 24)[0]
        self.data = g(b"data")
        self.loop = g(b"cue ") is not None or (g(b"smpl") is not None and struct.unpack_from("<I", g(b"smpl"), 28)[0] > 0)
        self.seconds = len(self.data) / max(1, self.ch * self.rate * max(1, self.bits // 8))


def wav_check(path, rep):
    try:
        w = Wav(path)
    except (ValueError, struct.error) as e:
        rep.add("E", path, "broken-wav", str(e), "export as PCM 16-bit WAV")
        return
    if w.tag != 1 or w.bits not in (8, 16):
        rep.add("E", path, "wav-format", "format %d, %d bit" % (w.tag, w.bits), "Source plays PCM 8/16-bit (and MS ADPCM): export as PCM 16-bit")
    if w.rate not in (11025, 22050, 44100):
        rep.add("E", path, "wav-rate", "%d Hz" % w.rate, "use 44100, 22050 or 11025: other rates are silent or play at the wrong speed")
    if w.ch > 1:
        rep.add("W", path, "stereo", "%d channels" % w.ch, "stereo has no 3D position: use mono for anything placed in the world")
    if w.rate == 44100 and w.seconds < 4 and w.ch == 1:
        rep.add("I", path, "44khz", "%.1f s" % w.seconds, "22050 Hz halves short effects and is hard to hear in a fight")


def wav_convert(paths, rate, apply, backup_root):
    bk = Backup(backup_root, "wav") if apply else None
    a = b = n = 0
    for p in paths:
        try:
            w = Wav(p)
        except (ValueError, struct.error) as e:
            print("skip %s: %s" % (p, e))
            continue
        if w.tag != 1 or w.bits != 16 or sys.byteorder != "little":
            print("skip %s: only 16-bit PCM can be converted here" % p)
            continue
        step = w.rate // rate if rate and w.rate > rate and w.rate % rate == 0 else 1
        if rate and w.rate != rate and step == 1:
            print("skip %s: %d Hz is not a multiple of %d, use ffmpeg" % (p, w.rate, rate))
            continue
        if w.ch == 1 and step == 1:
            continue
        s = array.array("h")
        s.frombytes(w.data[:len(w.data) // (2 * w.ch) * 2 * w.ch])
        k = w.ch * step                                 # box filter over channels and time
        out = array.array("h", (sum(s[i:i + k]) // k for i in range(0, len(s) - k + 1, k)))
        body, r = out.tobytes(), w.rate // step
        res = b""
        for t, c in w.chunks:
            if t == b"fmt ":
                c = struct.pack("<HHIIHH", 1, 1, r, r * 2, 2, 16)
            elif t == b"data":
                c = body
            elif t == b"cue " and step > 1:             # loop marks count samples
                c = bytearray(c)
                for q in range(struct.unpack_from("<I", c, 0)[0]):
                    for o in (4 + 24 * q + 4, 4 + 24 * q + 20):
                        struct.pack_into("<I", c, o, struct.unpack_from("<I", c, o)[0] // step)
            elif t == b"smpl" and step > 1:
                c = bytearray(c)
                for q in range(struct.unpack_from("<I", c, 28)[0]):
                    for o in (36 + 24 * q + 8, 36 + 24 * q + 12):
                        struct.pack_into("<I", c, o, struct.unpack_from("<I", c, o)[0] // step)
            res += t + struct.pack("<I", len(c)) + bytes(c) + (b"\0" if len(c) & 1 else b"")
        new = b"RIFF" + struct.pack("<I", 4 + len(res)) + b"WAVE" + res
        n, a, b = n + 1, a + os.path.getsize(p), b + len(new)
        print("%d ch %d Hz -> mono %d Hz  %s" % (w.ch, w.rate, r, p))
        if apply:
            bk.save(p)
            atomic_write(p, new)
    print("%d file(s), %.1f MB -> %.1f MB%s" % (n, a / 1048576, b / 1048576, "" if apply else " (dry run, add --apply --backup <folder>)"))


ENGINES = [
    ("Source (GMod can read most of it)", lambda f, d: "gameinfo.txt" in f or any(x.endswith("_dir.vpk") for x in f) and any(x.endswith(".bsp") or x == "gameinfo.txt" for x in f),
     "Maps and models are already Source. Newer branches (L4D2, CS:GO, Portal 2): decompile the BSP with BSPSource, models with Crowbar, recompile for GMod."),
    ("Source 2", lambda f, d: any(x == "gameinfo.gi" for x in f), "Source 2 Viewer (ValveResourceFormat) exports models as glTF and textures as PNG."),
    ("Unreal Engine 4/5", lambda f, d: any(x.endswith((".pak", ".ucas", ".utoc")) for x in f) and "paks" in d,
     "FModel or UModel export .psk/.pskx/.glTF, textures and .psa animations. Encrypted archives need a key that only the game's owner may give you: stop there."),
    ("Unreal Engine 3 or older", lambda f, d: any(x.endswith((".upk", ".ukx", ".utx")) for x in f), "UModel (UE Viewer) exports .psk/.psa and textures."),
    ("Unity", lambda f, d: any(x in ("unityplayer.dll", "globalgamemanagers", "data.unity3d") or x.endswith((".assets", ".unity3d")) for x in f),
     "AssetRipper or AssetStudio export meshes, textures and animations (FBX/glTF)."),
    ("CryEngine / Lumberyard / O3DE", lambda f, d: any(x.endswith((".cgf", ".chr", ".skin", ".cga")) or x in ("crysystem.dll",) for x in f) or ("engine" in d and any(x.endswith(".pak") for x in f) and any("cry" in x for x in f)),
     "Unpack the .pak (ZIP) files, then cgf-converter (CryEngine Converter) to glTF/Collada."),
    ("Godot", lambda f, d: any(x.endswith(".pck") for x in f), "Godot RE Tools (gdsdecomp) recovers the project."),
    ("id Tech / Quake family", lambda f, d: any(x.endswith((".pk3", ".pk4", ".wad", ".resources")) for x in f), "pk3/pk4 are ZIP files; Noesis reads most of the models."),
    ("Creation Engine / Gamebryo", lambda f, d: any(x.endswith((".bsa", ".ba2", ".nif")) for x in f), "BSA/BA2 extractor, then NifSkope or the Blender NIF add-on."),
    ("REDengine", lambda f, d: any(x.endswith((".bundle", ".archive")) for x in f) and any("red" in x or "witcher" in x or "cyberpunk" in x for x in f), "WolvenKit."),
    ("RE Engine", lambda f, d: any(x.startswith("re_chunk") for x in f), "Noesis with the RE Engine plugin, or RE Mesh Editor for Blender."),
]


def engine(root, depth=5):
    files, dirs, ext = set(), set(), {}
    base = root.rstrip("\\/").count(os.sep)
    for dp, ds, fs in os.walk(root):
        ds[:] = [d for d in ds if not is_link(os.path.join(dp, d))] if dp.count(os.sep) - base < depth else []
        dirs.update(d.lower() for d in ds)
        for f in fs:
            files.add(f.lower())
            e = os.path.splitext(f)[1].lower()
            c = ext.setdefault(e, [0, 0])
            c[0] += 1
            c[1] += os.path.getsize(os.path.join(dp, f))
    hit = [(n, a) for n, t, a in ENGINES if t(files, dirs)]
    for n, a in hit:
        print("%s\n   %s" % (n, a))
    if not hit:
        print("Engine not recognised. Try Noesis on the largest file type, or Ninja Ripper for a geometry capture (no skeleton).")
    print("largest types: " + ", ".join("%s %d files %.1f GB" % (e or "-", n, s / 1e9) for e, (n, s) in sorted(ext.items(), key=lambda kv: -kv[1][1])[:6]))
    print("Read the game's licence: private use is one thing, uploading another studio's assets to the Workshop can get the item and the account removed.")
