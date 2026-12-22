"""Workshop preparation: what gmad will reject, leaks, duplicates between parts, splitting into parts. Never uploads."""
import fnmatch
import hashlib
import json
import os
import re
import shutil

from .common import expand, gma_list, is_link, norm, read, walk

_C = ("models/*.mdl models/*.phy models/*.ani models/*.vvd models/*.vtx !models/*.sw.vtx !models/*.360.vtx !models/*.xbox.vtx materials/*.vmt materials/*.vtf "
      "materials/*.png materials/*.jpg materials/*.jpeg materials/colorcorrection/*.raw scenes/*.vcd particles/*.pcf resource/fonts/*.ttf scripts/vehicles/*.txt "
      "resource/localization/*/*.properties maps/*.bsp maps/*.nav maps/*.ain maps/thumb/*.png sound/*.wav sound/*.mp3 sound/*.ogg").split()
ALLOW = _C + ("lua/*.lua maps/*.lmp gamemodes/*/*.txt !gamemodes/*/*/*.txt gamemodes/*/*.fgd !gamemodes/*/*/*.fgd gamemodes/*/logo.png gamemodes/*/icon24.png "
              "gamemodes/*/gamemode/*.lua gamemodes/*/entities/effects/*.lua gamemodes/*/entities/weapons/*.lua gamemodes/*/entities/entities/*.lua "
              "gamemodes/*/backgrounds/*.png gamemodes/*/backgrounds/*.jpg gamemodes/*/backgrounds/*.jpeg data_static/*.txt data_static/*.dat data_static/*.json "
              "data_static/*.xml data_static/*.csv shaders/fxc/*.vcs").split() + [("!gamemodes/*/content/" + c[1:]) if c[0] == "!" else "gamemodes/*/content/" + c for c in _C]
TYPES = {"gamemode", "map", "weapon", "vehicle", "npc", "tool", "effects", "model", "entity", "servercontent"}
TAGS = {"fun", "roleplay", "scenic", "movie", "realism", "cartoon", "water", "comic", "build"}
SECRETS = [(r"discord(?:app)?\.com/api/webhooks/\d+/[\w-]+", "Discord webhook"), (r"rcon_password\s+\"?[^\s\"]{3,}", "rcon password"),
           (r"(?i)(?:password|passwd|api_?key|secret|token)\s*=\s*[\"'][^\"'\s]{6,}[\"']", "password or key"),
           (r"\b(?:ghp|gho|github_pat)_\w{20,}", "GitHub token"), (r"\bAKIA[0-9A-Z]{16}\b", "AWS key"),
           (r"(?i)[a-z]:[\\/]+users[\\/]+[^\\/\s\"']+", "private folder path")]


def allowed(rel):
    """Same rule as gmad: the last matching pattern wins; * also crosses folders."""
    ok = False
    for p in ALLOW:
        if p[0] == "!":
            if fnmatch.fnmatchcase(rel, p[1:]):
                ok = False
        elif fnmatch.fnmatchcase(rel, p):
            ok = True
    return ok


def check(root, rep):
    aj = os.path.join(root, "addon.json")
    ignore = []
    if not os.path.isfile(aj):
        rep.add("W", root, "addon-json", "no addon.json", 'needed by gmad: {"title": "...", "type": "servercontent", "tags": ["roleplay"], "ignore": []}')
    else:
        try:
            j = json.load(open(aj, encoding="utf-8-sig"))
            if str(j.get("type", "")).lower() not in TYPES:
                rep.add("E", aj, "addon-json", "type %r" % j.get("type"), "one of " + ", ".join(sorted(TYPES)))
            tg = [str(t).lower() for t in j.get("tags", [])]
            if len(tg) > 2 or set(tg) - TAGS:
                rep.add("E", aj, "addon-json", "tags %s" % tg, "at most two of " + ", ".join(sorted(TAGS)))
            ignore = [norm(x) for x in j.get("ignore", [])]
        except ValueError as e:
            rep.add("E", aj, "addon-json", "not valid JSON: %s" % e, "")
    total, bad, names = 0, {}, set()
    for p in walk(root):
        rel = os.path.relpath(p, root).replace("\\", "/")
        r = rel.lower()
        if r == "addon.json" or any(fnmatch.fnmatchcase(r, i) for i in ignore):
            continue
        n = os.path.getsize(p)
        total += n
        names.add(r)
        if rel != r:
            rep.add("W", rel, "case", "upper-case letters", "Linux servers are case-sensitive and gmad lowers names: rename to lower case")
        if n == 0:
            rep.add("E", rel, "empty-file", "0 bytes", "a failed compile or copy")
        if not allowed(r):
            bad.setdefault(os.path.splitext(r)[1] or "(no extension)", []).append(rel)
        if r.endswith((".lua", ".txt", ".json", ".cfg", ".ini")) and n < 8 * 1048576:
            t = open(p, encoding="utf-8", errors="replace").read()
            for pat, what in SECRETS:
                m = re.search(pat, t)
                if m:
                    rep.add("E" if "folder" not in what else "W", rel, "leak", "%s in line %d" % (what, t.count("\n", 0, m.start()) + 1), "everyone can unpack a Workshop addon: remove it first")
        if len(p) > 250:
            rep.add("W", rel, "long-path", "%d characters" % len(p), "Windows tools fail above 260")
    for r in sorted(names):
        if r.endswith(".mdl"):
            has = [ext for ext in (".vvd", ".dx90.vtx") if r[:-4] + ext in names]
            if len(has) == 1:                           # neither = animation-only model, that is fine
                rep.add("E", r, "companion", "only %s is next to it" % has[0], "ship .mdl, .vvd, .dx90.vtx and .phy together")
    for ext, fs in sorted(bad.items()):
        rep.add("W", root, "not-allowed", "%d %s file(s), e.g. %s" % (len(fs), ext, fs[0]), "gmad refuses them: list them in addon.json `ignore`, or run gmad with -warninvalid to skip them")
    if total > 1.9e9:
        rep.add("W", root, "size", "%.2f GB" % (total / 1e9), "`addon split` into parts below about 1.8 GB")
    for d in os.listdir(root):
        if is_link(os.path.join(root, d)):
            rep.add("I", root, "link", "%s is a junction/symlink and was not scanned" % d, "copy the real files if they belong to the addon")
    rep.add("I", root, "summary", "%d files, %.1f MB" % (len(names), total / 1048576))


def listing(target):
    if os.path.isfile(target):
        return {norm(n): (s, None) for n, s in gma_list(target)}
    return {norm(os.path.relpath(p, target)): (os.path.getsize(p), p) for p in walk(target) if os.path.basename(p) != "addon.json"}


def overlap(targets):
    parts = {t: listing(t) for t in targets}
    seen, n = {}, 0
    for t, fs in parts.items():
        for r, (s, p) in fs.items():
            if r in seen:
                t0, s0, p0 = seen[r]
                same = s == s0 and (p is None or p0 is None or hashlib.md5(read(p)).digest() == hashlib.md5(read(p0)).digest())
                n += 1
                print("%s %s: %s | %s" % ("same     " if same else "DIFFERENT", r, os.path.basename(t0), os.path.basename(t)))
            else:
                seen[r] = (t, s, p)
    print("%d file(s) are in more than one part, %d parts, %.1f MB in total" % (n, len(parts), sum(s for f in parts.values() for s, _ in f.values()) / 1048576))
    print("With different copies the winner depends on mount order. A loose file in garrysmod/addons always wins over the Workshop: test on a clean install.")


def split(root, out, limit_gb, apply):
    """Greedy parts. Files of one model and one material folder stay together."""
    fam = {}
    for p in walk(root):
        r = norm(os.path.relpath(p, root))
        if r == "addon.json" or not allowed(r):
            continue
        k = re.sub(r"\.(mdl|vvd|phy|ani|dx80\.vtx|dx90\.vtx|vtx)$", "", r) if r.startswith("models/") else os.path.dirname(r)
        fam.setdefault(k, []).append((p, r, os.path.getsize(p)))
    limit = limit_gb * 1e9
    bins = []
    for k, fs in sorted(fam.items(), key=lambda kv: -sum(f[2] for f in kv[1])):
        s = sum(f[2] for f in fs)
        chunks = [fs] if s <= limit else [[f] for f in fs]
        for c in chunks:
            cs = sum(f[2] for f in c)
            if cs > limit:
                raise SystemExit("%s alone is larger than the limit" % c[0][1])
            b = next((b for b in bins if b[0] + cs <= limit), None)
            if b is None:
                b = [0, []]
                bins.append(b)
            b[0] += cs
            b[1] += c
    for i, (s, fs) in enumerate(bins, 1):
        print("part %02d: %6.2f GB, %d files" % (i, s / 1e9, len(fs)))
    if not apply:
        print("dry run, add --apply to copy into %s" % out)
        return
    if os.path.exists(out) and os.listdir(out):
        raise SystemExit("%s is not empty" % out)
    need = sum(b[0] for b in bins)
    os.makedirs(out, exist_ok=True)
    if shutil.disk_usage(out).free < need * 1.1:
        raise SystemExit("not enough free space: %.1f GB needed" % (need / 1e9))
    for i, (_, fs) in enumerate(bins, 1):
        for p, r, _ in fs:
            d = os.path.join(out, "part%02d" % i, r)
            os.makedirs(os.path.dirname(d), exist_ok=True)
            shutil.copy2(p, d)
    print("copied. Add an addon.json to every part, then `addon check` each one.")


def links(root):
    n = 0
    for dp, dirs, files in os.walk(root):
        for d in list(dirs):
            p = os.path.join(dp, d)
            if is_link(p):
                n += 1
                print("%s -> %s" % (p, os.path.realpath(p)))
                dirs.remove(d)
    print("%d junction(s)/symlink(s) below %s." % (n, root))
    if n:
        print("Do NOT delete this folder recursively: remove each link itself first (cmd: rmdir \"<link>\", without /s), then the folder.")
    return 1 if n else 0


def content_total(targets):
    return sum(os.path.getsize(p) for t in targets for p in expand([t], ("",)))
