#!/usr/bin/env python3
"""gmodkit - command line tools for Garry's Mod content. Python 3.9+, standard library only.

Checking commands never write. Changing commands are dry runs until --apply is given, and need --backup <folder>
(or write to a new file that must not exist yet)."""
import argparse
import json
import os
import struct
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gmodkit_lib import addon, bsp, common, lua, mdl, misc, smd, vmf, vtf  # noqa: E402

MOCK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lua", "mock.lua")


def main():
    common.stdout_utf8()
    ap = argparse.ArgumentParser(prog="gmodkit", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    top = ap.add_subparsers(dest="group", required=True)
    G = {}

    def cmd(group, name, help_, *opts):
        if group not in G:
            G[group] = top.add_parser(group).add_subparsers(dest="cmd", required=True)
        p = G[group].add_parser(name, help=help_, description=help_)
        for o in opts:
            for flags, kw in o if isinstance(o, list) else [o]:
                p.add_argument(*flags, **kw)

    A = lambda *f, **k: (f, k)
    many, one, out = A("targets", nargs="+", help="files or folders"), A("target"), A("out", help="new file (must not exist)")
    content = [A("--game", help="GarrysMod install folder"), A("--addon", action="append", default=[], help="extra content folder, repeatable"),
               A("--no-workshop", action="store_true", help="ignore Workshop downloads: shows what other players will miss")]
    js = A("--json", action="store_true")
    write = [A("--apply", action="store_true"), A("--backup", help="folder for the backup")]
    box = A("--box", type=float, nargs=6, metavar="N", help="xmin ymin zmin xmax ymax zmax: check only this area")

    cmd("mdl", "check", "find why models are ERROR, purple, inside-out or in T-pose", many, content, js)
    cmd("mdl", "info", "bones, materials, LODs, bodygroups", one)
    cmd("mdl", "winding", "find or repair inside-out models", many, write)
    cmd("vtf", "check", "find textures that break or waste memory", many, A("--max", type=int, default=2048), js)
    cmd("vtf", "shrink", "lower the resolution by dropping the largest mips", many, A("--max", type=int, required=True), write)
    cmd("vtf", "dxt1", "DXT5 with unused alpha to DXT1, colours unchanged", many, write)
    cmd("vtf", "dupes", "list identical textures", many)
    cmd("bsp", "check", "missing models/materials/sounds, spawn, sky, lighting", one, content, js)
    cmd("bsp", "files", "list every file the map needs", one, content, A("--missing", action="store_true"))
    cmd("bsp", "compare", "compare two versions before publishing", A("old"), A("new"))
    cmd("bsp", "rename", "rename a compiled map without recompiling", one, out)
    cmd("vmf", "check", "limits, missing content, duplicates, Hammer memory", one, content, js)
    cmd("vmf", "set", "change key values of matching entities, nothing else", one, A("--where", action="append", default=[], metavar="K=V", help="end the value with * for a prefix"),
        A("--set", action="append", default=[], metavar="K=V", dest="assign"), write)
    cmd("vmf", "zfight", "flickering floors: overlapping prop faces at one height", one, content, box, A("--tol", type=float, default=0.4))
    cmd("vmf", "floating", "props with air below them", one, content, box, A("--gap", type=float, default=6))
    cmd("vmf", "mergeplan", "where merging props saves draw calls", one, content, A("--cell", type=float, default=1024))
    cmd("smd", "check", "weights, bones, scale, triangle direction", many, A("--ref", help="reference skeleton SMD"), js)
    cmd("smd", "scale", "scale mesh, skeleton and animation", one, out, A("--from", dest="unit", choices=sorted(smd.UNITS)), A("--factor", type=float))
    cmd("smd", "flip", "turn an inside-out mesh the right way", one, out)
    cmd("smd", "retarget", "move an animation to another skeleton", one, A("--from-ref", required=True), A("--to-ref", required=True), A("--map", help="JSON {source bone: target bone}"),
        A("--root", help="target bone that carries movement"), out)
    cmd("smd", "rootmotion", "speed and end of the movement; optional in-place copy", one, A("--bone"), A("--fps", type=float, default=30), A("--out"))
    cmd("smd", "qc", "write a starting .qc", one, out, A("--model", required=True), A("--materials", action="append", required=True), A("--kind", choices=("static", "prop", "character"), default="static"),
        A("--anim", action="append"), A("--collision"), A("--lod", action="append"))
    cmd("smd", "boxes", "simple box collision from loose pieces", one, out)
    cmd("phy", "info", "count convex pieces; compare with the source mesh", one, A("--smd", help="collision SMD that was compiled"))
    cmd("lua", "check", "hooks that break the gamemode, per-frame work, old browser CSS, backdoors", many, A("--game", help="also check syntax with the game's own Lua"), js)
    cmd("lua", "run", "run files offline against a small mock of the GMod API", many, A("--game", required=True), A("--realm", choices=("client", "server"), default="server"), A("--mock", default=MOCK))
    cmd("lua", "preview", "draw a VGUI/HUD script as SVG without starting the game", many, A("--game", required=True), A("--out", required=True), A("--size", type=int, nargs=2, default=(1920, 1080)),
        A("--call", help="Lua to run afterwards, e.g. OpenMyMenu()"), A("--mock", default=MOCK))
    cmd("wav", "check", "format, sample rate, stereo", many, js)
    cmd("wav", "convert", "to mono, optionally lower rate; loop marks are kept", many, A("--rate", type=int, choices=(44100, 22050, 11025)), write)
    cmd("addon", "check", "what gmad rejects, leaked secrets, empty files", one, js)
    cmd("addon", "overlap", "same file in several parts or .gma files", many)
    cmd("addon", "split", "split into Workshop parts", one, A("out"), A("--gb", type=float, default=1.8), A("--apply", action="store_true"))
    cmd("addon", "list", "list a .gma", one)
    cmd("safe", "links", "junctions/symlinks below a folder; run before deleting it", one)
    cmd("safe", "restore", "put files from a gmodkit backup back", one, A("--apply", action="store_true"))
    cmd("engine", "detect", "which engine a game uses and which tool opens it", one)
    a = ap.parse_args()
    k = a.group, a.cmd
    if getattr(a, "apply", False) and hasattr(a, "backup") and not a.backup:
        ap.error("--apply needs --backup <folder>")
    rep = common.Report()
    con = None
    if hasattr(a, "addon"):
        if not (a.game or a.addon):
            if k in (("bsp", "files"), ("vmf", "zfight"), ("vmf", "floating"), ("vmf", "mergeplan")):
                ap.error("needs --game or --addon to find the models")
            print("note: without --game missing files cannot be found")
        else:
            con = common.Content(a.addon, a.game, not a.no_workshop)
            for n in con.notes[:5]:
                print("note: unreadable archive " + n)
    kv = lambda xs: [tuple(x.split("=", 1)) if "=" in x else ap.error("expected key=value: " + x) for x in xs]

    if k == ("mdl", "check"):
        with ThreadPoolExecutor(8) as ex:               # most of the time is spent opening files
            mdl.excuse_packs(list(ex.map(lambda p: mdl.check(p, rep, con), common.expand(a.targets, (".mdl",)))), rep)
    elif k == ("mdl", "info"):
        print(json.dumps(mdl.info(a.target), indent=1, ensure_ascii=False))
    elif k == ("mdl", "winding"):
        mdl.fix_winding(common.expand(a.targets, (".mdl",)), a.apply, a.backup)
    elif k == ("vtf", "check"):
        with ThreadPoolExecutor(8) as ex:
            list(ex.map(lambda p: vtf.check(p, rep, a.max), common.expand(a.targets, (".vtf",))))
    elif k[0] == "vtf" and k[1] in ("shrink", "dxt1"):
        vtf.convert(common.expand(a.targets, (".vtf",)), k[1], getattr(a, "max", 0), a.apply, a.backup)
    elif k == ("vtf", "dupes"):
        vtf.duplicates(common.expand(a.targets, (".vtf",)))
    elif k == ("bsp", "check"):
        bsp.check(a.target, rep, con)
    elif k == ("bsp", "files"):
        have, miss = bsp.files_needed(a.target, con)
        for r in sorted(miss if a.missing else have):
            print(r if a.missing else "%s\t%s" % (r, have[r]))
        print("%d file(s) found, %d missing" % (len(have), len(miss)), file=sys.stderr)
    elif k == ("bsp", "compare"):
        return bsp.compare(a.old, a.new)
    elif k == ("bsp", "rename"):
        bsp.rename(a.target, a.out)
    elif k == ("vmf", "check"):
        vmf.check(a.target, rep, con)
    elif k == ("vmf", "set"):
        vmf.set_keys(a.target, kv(a.where), kv(a.assign), a.apply, a.backup)
    elif k == ("vmf", "zfight"):
        vmf.zfight(a.target, con, a.box, a.tol)
    elif k == ("vmf", "floating"):
        vmf.floating(a.target, con, a.box, a.gap)
    elif k == ("vmf", "mergeplan"):
        vmf.merge_plan(a.target, con, a.cell)
    elif k == ("smd", "check"):
        ref = smd.Smd(a.ref) if a.ref else None
        for p in common.expand(a.targets, (".smd",)):
            smd.check(p, rep, ref)
    elif k == ("smd", "scale"):
        if (a.unit is None) == (a.factor is None):
            ap.error("give --from <unit> or --factor <number>")
        smd.scale(a.target, a.out, a.factor or smd.UNITS[a.unit])
    elif k == ("smd", "flip"):
        smd.flip(a.target, a.out)
    elif k == ("smd", "retarget"):
        smd.retarget(a.target, a.from_ref, a.to_ref, json.load(open(a.map, encoding="utf-8")) if a.map else None, a.out, a.root)
    elif k == ("smd", "rootmotion"):
        smd.rootmotion(a.target, a.bone, a.fps, a.out)
    elif k == ("smd", "qc"):
        smd.qc(a.target, a.model, a.materials, a.kind, a.anim, a.collision, a.lod, a.out)
    elif k == ("smd", "boxes"):
        smd.boxes(a.target, a.out)
    elif k == ("phy", "info"):
        s = smd.phy_info(a.target)
        n = sum(c for c, _ in s)
        print("%d solid(s), %d convex piece(s), %.0f KB" % (len(s), n, sum(z for _, z in s) / 1024))
        if a.smd:
            m = smd.islands(a.smd)
            print("source mesh: %d loose piece(s)%s" % (m, "" if n >= m else " -> %d were welded or dropped: invisible walls are likely. Leave a small gap between pieces" % (m - n)))
    elif k == ("lua", "check"):
        fs = common.expand(a.targets, (".lua",))
        lua.lint(fs, rep)
        lua.lint_web(common.expand([t for t in a.targets if os.path.isdir(t)], (".html", ".css", ".js")), rep)
        if a.game:
            lua.syntax(fs, a.game, rep)
        print("%d Lua file(s)" % len(fs))
    elif k == ("lua", "run"):
        return lua.offline(common.expand(a.targets, (".lua",)), a.game, a.mock, a.realm)
    elif k == ("lua", "preview"):
        lua.preview(common.expand(a.targets, (".lua",)), a.game, a.mock, a.out, a.size[0], a.size[1], a.call)
    elif k == ("wav", "check"):
        for p in common.expand(a.targets, (".wav",)):
            misc.wav_check(p, rep)
    elif k == ("wav", "convert"):
        misc.wav_convert(common.expand(a.targets, (".wav",)), a.rate, a.apply, a.backup)
    elif k == ("addon", "check"):
        addon.check(a.target, rep)
    elif k == ("addon", "overlap"):
        addon.overlap(a.targets)
    elif k == ("addon", "split"):
        addon.split(a.target, a.out, a.gb, a.apply)
    elif k == ("addon", "list"):
        for n, s in common.gma_list(a.target):
            print("%10d %s" % (s, n))
    elif k == ("safe", "links"):
        return addon.links(a.target)
    elif k == ("safe", "restore"):
        common.restore(a.target, a.apply)
    elif k == ("engine", "detect"):
        misc.engine(a.target)
    if rep.rows or a.cmd == "check":
        return rep.show(getattr(a, "json", False))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (mdl.Bad, OSError, ValueError, struct.error, RuntimeError) as e:
        sys.exit("error: %s" % e)
