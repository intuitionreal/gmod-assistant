"""Shared helpers: safe directory walking, backups, reports, and a read-only index of game content."""
import json
import os
import re
import shutil
import struct
import sys
import time

REPARSE = 0x400
CONTENT_DIRS = ("models", "materials", "sound", "particles", "maps", "resource", "scripts", "lua", "gamemodes", "data_static")


def read(path):
    with open(path, "rb") as fh:
        return fh.read()


def is_link(path):
    """True for symlinks AND Windows junctions. Deleting or scanning through one touches files somewhere else."""
    try:
        st = os.lstat(path)
    except OSError:
        return False
    return os.path.islink(path) or bool(getattr(st, "st_file_attributes", 0) & REPARSE)


def walk(root, exts=None):
    """os.walk that never enters a link or junction below root. Yields file paths."""
    for dp, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if not is_link(os.path.join(dp, d)) and d not in (".git", "__pycache__")]
        for f in files:
            if exts is None or f.lower().endswith(exts):
                yield os.path.join(dp, f)


def expand(targets, exts):
    out = []
    for t in targets:
        if os.path.isfile(t):
            out.append(t)
        elif os.path.isdir(t):
            out.extend(walk(t, exts))
        else:
            raise SystemExit("not found: %s" % t)
    return sorted(out)


def norm(p):
    p = re.sub(r"/+", "/", p.replace("\\", "/").lower()).strip("/ ")
    return p


class Backup:
    """Copies every file into a fresh, time-stamped folder before it is changed. Never overwrites an older backup."""

    def __init__(self, where, label):
        base = os.path.join(where, time.strftime("%Y%m%d_%H%M%S_") + label)
        self.dir, n = base, 1
        while os.path.exists(self.dir):
            n += 1
            self.dir = "%s_%d" % (base, n)
        self.items = []

    def save(self, path):
        path = os.path.abspath(path)
        dst = os.path.join(self.dir, os.path.splitdrive(path)[1].lstrip("\\/"))
        if os.path.exists(dst):
            return
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(path, dst)
        if os.path.getsize(dst) != os.path.getsize(path):
            raise IOError("backup of %s is incomplete, nothing was changed" % path)
        self.items.append({"original": path, "backup": dst})
        with open(os.path.join(self.dir, "restore.json"), "w", encoding="utf-8") as fh:
            json.dump(self.items, fh, indent=1, ensure_ascii=False)


def restore(folder, apply):
    items = json.load(open(os.path.join(folder, "restore.json"), encoding="utf-8"))
    for it in items:
        print(("restored " if apply else "would restore ") + it["original"])
        if apply:
            shutil.copy2(it["backup"], it["original"])
    print("%d file(s)%s" % (len(items), "" if apply else " - add --apply to do it"))


def atomic_write(path, data):
    tmp = path + ".gk_tmp"
    with open(tmp, "wb") as fh:
        fh.write(data)
    os.replace(tmp, path)


class Report:
    """Collects findings. level: E = will break, W = likely problem, I = information."""

    def __init__(self):
        self.rows = []

    def add(self, level, where, code, text, fix=""):
        self.rows.append({"level": level, "file": where, "code": code, "text": text, "fix": fix})

    def show(self, as_json=False, limit=60):
        if as_json:
            print(json.dumps(self.rows, indent=1, ensure_ascii=False))
            return self.exit_code()
        order = {"E": 0, "W": 1, "I": 2}
        groups = {}
        for r in self.rows:
            groups.setdefault((order[r["level"]], r["level"], r["code"], r["fix"]), []).append(r)
        for (_, lv, code, fix), rs in sorted(groups.items(), key=lambda kv: kv[0]):
            print("\n[%s] %s  x%d" % ({"E": "ERROR", "W": "WARN", "I": "info"}[lv], code, len(rs)))
            if fix:
                print("  fix: " + fix)
            for r in rs[:limit]:
                print("  - %s: %s" % (r["file"], r["text"]))
            if len(rs) > limit:
                print("  ... %d more (use --json for all)" % (len(rs) - limit))
        c = {k: sum(1 for r in self.rows if r["level"] == k) for k in "EWI"}
        print("\n%d error(s), %d warning(s), %d note(s)" % (c["E"], c["W"], c["I"]))
        return self.exit_code()

    def exit_code(self):
        return 1 if any(r["level"] == "E" for r in self.rows) else 0


# ------------------------------------------------------------------ archives (directory listings only)
def _cstr(fh):
    b = bytearray()
    while True:
        c = fh.read(1)
        if not c or c == b"\0":
            return b.decode("utf-8", "replace")
        b += c


def vpk_list(path):
    out = set()
    with open(path, "rb") as fh:
        sig, ver, tree = struct.unpack("<III", fh.read(12))
        if sig != 0x55AA1234:
            return out
        if ver == 2:
            fh.read(16)
        import io
        fh = io.BytesIO(fh.read(tree))
        while True:
            ext = _cstr(fh)
            if not ext:
                return out
            while True:
                folder = _cstr(fh)
                if not folder:
                    break
                while True:
                    name = _cstr(fh)
                    if not name:
                        break
                    pre = struct.unpack("<IHHIIH", fh.read(18))[1]
                    fh.seek(pre, 1)
                    out.add(norm((folder + "/" if folder.strip() else "") + name + "." + ext))


def gma_list(path):
    """[(name, size)] from a .gma header."""
    out = []
    with open(path, "rb") as fh:
        if fh.read(4) != b"GMAD":
            raise ValueError("not an uncompressed GMA (Workshop .bin files must be extracted first)")
        ver = fh.read(1)[0]
        fh.read(16)
        if ver > 1:
            while _cstr(fh):
                pass
        _cstr(fh), _cstr(fh), _cstr(fh)
        fh.read(4)
        while struct.unpack("<I", fh.read(4))[0]:
            name = _cstr(fh)
            size, _ = struct.unpack("<qI", fh.read(12))
            out.append((name, size))
    return out


class Content:
    """Lower-case path -> real file (or archive name). Later roots do not override earlier ones."""

    def __init__(self, addons=(), game=None, workshop=True):
        self.files, self.vmts = {}, {}
        self.notes = []
        for a in addons:
            self._folder(a)
        if game:
            # the install folder is called GarrysMod too, so decide by gameinfo.txt and not by name
            g = next((p for p in (os.path.join(game, "garrysmod"), game) if os.path.isfile(os.path.join(p, "gameinfo.txt"))), None)
            if not g:
                raise SystemExit("--game must point to the GarrysMod install folder: %s" % game)
            ad = os.path.join(g, "addons")
            for e in sorted(os.listdir(ad)) if os.path.isdir(ad) else ():
                p = os.path.join(ad, e)
                if os.path.isdir(p):
                    self._folder(p)
                elif e.lower().endswith(".gma") and workshop:
                    self._archive(p, gma_list)
            for d in CONTENT_DIRS:
                self._folder(os.path.join(g, d), d)
            root = os.path.dirname(g)
            for sub in (g, os.path.join(root, "sourceengine"), os.path.join(root, "platform")):
                for e in os.listdir(sub) if os.path.isdir(sub) else ():
                    if e.lower().endswith("_dir.vpk"):
                        self._archive(os.path.join(sub, e), vpk_list)
            ws = os.path.normpath(os.path.join(root, "..", "..", "workshop", "content", "4000"))
            if workshop and os.path.isdir(ws):
                for p in walk(ws, (".gma",)):
                    self._archive(p, gma_list)

    def _folder(self, root, prefix=""):
        if not os.path.isdir(root):
            return
        for dp, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if not is_link(os.path.join(dp, d)) and d not in (".git", "__pycache__")]
            r = norm(os.path.join(prefix, os.path.relpath(dp, root)))
            r = "" if r in (".", "") else re.sub(r"/\.$", "", r) + "/"
            m = re.match(r"gamemodes/[^/]+/content/(.*)", r)
            r = m.group(1) if m else r
            for f in files:
                self.files.setdefault(r + f.lower(), dp + os.sep + f)

    def _archive(self, path, reader):
        try:
            for e in reader(path):
                self.files.setdefault(norm(e[0] if isinstance(e, tuple) else e), path)
        except Exception as ex:
            self.notes.append("%s: %s" % (path, ex))

    def has(self, rel):
        return norm(rel) in self.files

    def read(self, rel):
        p = self.files.get(norm(rel))
        if p and not p.lower().endswith((".vpk", ".gma")):
            return read(p)
        return None


VMT_TEX = re.compile(r'"?\$(basetexture2?|bumpmap2?|normalmap|phongexponenttexture|envmapmask|selfillummask|detail|lightwarptexture|'
                     r'blendmodulatetexture|parallaxmap|iris|ambientoccltexture|corneatexture)"?\s+"?([^"\s\r\n]+)"?', re.I)


def vmt_missing(content, vmt_rel, depth=0):
    if vmt_rel not in content.vmts:
        content.vmts[vmt_rel] = _vmt_missing(content, vmt_rel, depth)
    return content.vmts[vmt_rel]


def _vmt_missing(content, vmt_rel, depth):
    """Textures a .vmt refers to that no root has. [] also when the file lives in an archive (cannot be read here)."""
    raw = content.read(vmt_rel)
    if raw is None or depth > 4:
        return []
    text = re.sub(r"//[^\n]*", "", raw.decode("utf-8", "replace"))
    out = []
    for key, val in VMT_TEX.findall(text):
        v = norm(val)
        v = v[:-4] if v.endswith(".vtf") else v
        if v.startswith(("_rt_", "env_cubemap")) or v in ("", "error"):
            continue
        if not content.has("materials/" + v + ".vtf"):
            out.append("$%s %s" % (key.lower(), v))
    inc = re.search(r'"?include"?\s+"([^"]+)"', text, re.I)
    if inc:
        if content.has(inc.group(1)):
            out += vmt_missing(content, inc.group(1), depth + 1)
        else:
            out.append("include " + norm(inc.group(1)))
    return out


def stdout_utf8():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
