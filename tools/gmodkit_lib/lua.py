"""GLua linter for the mistakes that cost the most time, plus syntax check, offline run and menu preview with the
user's own GarrysMod lua_shared library (nothing from the game is bundled)."""
import ctypes
import json
import os
import re

from .common import expand, read

TOK = re.compile(r"""(?P<c>--\[(?P<e1>=*)\[.*?\](?P=e1)\]|--[^\n]*|//[^\n]*|/\*.*?\*/)|(?P<s>\[(?P<e2>=*)\[.*?\](?P=e2)\]|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')"""
                 r"""|(?P<n>[A-Za-z_]\w*)|(?P<d>0[xX][0-9a-fA-F]+|\d+\.?\d*(?:[eE][-+]?\d+)?)|(?P<o>\.\.\.|\.\.|==|~=|!=|<=|>=|&&|\|\||\S)""", re.S)
STARTUP = {"Initialize", "InitPostEntity", "PostGamemodeLoaded", "OnGamemodeLoaded", "DatabaseConnected", "InitializedPlugins", "InitializedSchema"}
FRAME = {"Think", "Tick", "HUDPaint", "HUDPaintBackground", "PreRender", "PostRender", "PostDrawOpaqueRenderables", "PostDrawTranslucentRenderables",
         "PreDrawOpaqueRenderables", "PostDrawHUD", "RenderScreenspaceEffects", "PrePlayerDraw", "PostPlayerDraw", "CalcView", "PreDrawHalos", "PlayerTick"}
HEAVY = {"ents.GetAll": "scans every entity", "ents.FindByClass": "scans every entity", "ents.FindInSphere": "spatial scan",
         "ents.FindInBox": "spatial scan", "Material": "loads a material", "surface.CreateFont": "creates a font",
         "file.Read": "disk access", "file.Exists": "disk access", "file.Find": "disk access", "util.JSONToTable": "parses JSON",
         "sql.Query": "disk access", "vgui.Create": "creates a panel", "ClientsideModel": "creates an entity", "RunString": "compiles code"}
# the default GMod browser is Chromium 86
CSS = [(r"(?<![-\w])inset\s*:", "CSS inset (87)", "write top/right/bottom/left"), (r"aspect-ratio\s*:", "CSS aspect-ratio (88)", "use width + height"),
       (r":has\(", "CSS :has() (105)", "add a class from JavaScript"), (r"@container\b", "container queries (105)", "use @media"),
       (r"\bcolor-mix\(", "color-mix() (111)", "write the colour"), (r"\d(?:dvh|svh|lvh)\b", "dvh/svh (108)", "use vh"),
       (r"\.at\(\s*-?\d", "Array.at() (92)", "use arr[arr.length-1]"), (r"\bstructuredClone\(", "structuredClone (98)", "JSON round trip"),
       (r"\bObject\.hasOwn\(", "Object.hasOwn (93)", "hasOwnProperty.call")]


class T:
    __slots__ = ("k", "v", "line")

    def __init__(self, k, v, line):
        self.k, self.v, self.line = k, v, line


def tokens(src):
    out, pos, line = [], 0, 1
    for m in TOK.finditer(src):
        line += src.count("\n", pos, m.start())
        pos = m.start()
        k = m.lastgroup if m.lastgroup in "snd" or m.lastgroup == "o" else ("c" if m.group("c") else "s")
        if k != "c":
            out.append(T(k, m.group(0), line))
    return out


def body_end(t, i):
    """i = index of `function`; returns the index of its matching `end`."""
    depth = 0
    while i < len(t):
        if t[i].k == "n":
            v = t[i].v
            if v in ("function", "do", "if", "repeat"):
                depth += 1
            elif v in ("end", "until"):
                depth -= 1
                if depth == 0:
                    return i
        i += 1
    return len(t)


def returns(t, a, b):
    """`return <value>` statements that belong to the function a..b itself, not to nested functions."""
    i = a + 1
    while i < b:
        if t[i].k == "n" and t[i].v == "function":
            i = body_end(t, i)
        elif t[i].k == "n" and t[i].v == "return" and i + 1 <= b:
            n = t[i + 1]
            if n.v not in ("end", "else", "elseif", "until", ";", "nil"):
                yield t[i].line, n
        i += 1


def dotted(t, i):
    v = t[i].v
    while i + 2 < len(t) and t[i + 1].v == "." and t[i + 2].k == "n":
        v += "." + t[i + 2].v
        i += 2
    return v, i


def unq(s):
    return s[1:-1] if s[:1] in "\"'" else s


def lint(paths, rep):
    tables, funcs = {}, {}
    for p in paths:
        raw = read(p)
        src = raw.decode("utf-8", "replace")
        name = os.path.basename(p)
        low = p.replace("\\", "/").lower()
        client = name.startswith(("cl_", "sh_")) or "/client/" in low or "/vgui/" in low
        if raw[:3] == b"\xef\xbb\xbf":
            rep.add("I", p, "bom", "file starts with a UTF-8 BOM", "GMod loads it, other tools may not: save as UTF-8 without BOM")
        if len(raw) > 4.5 * 1048576:
            rep.add("E" if client else "W", p, "huge-lua", "%.1f MB" % (len(raw) / 1048576),
                    "a ~6 MB client file never reached players although it worked in singleplayer: split it, or ship data as compressed net chunks / data_static")
        if re.search(r"(^|/)lua/", low) and re.search(r"[A-Z]", p.replace("\\", "/")[low.rfind("lua/"):]):
            rep.add("W", p, "case", "upper-case letters in the path", "Linux servers are case-sensitive")
        t = tokens(src)
        for i, k in enumerate(t):
            nx = t[i + 1].v if i + 1 < len(t) else ""
            if k.k == "s" and re.search(r"[{;]\s*[\w-]+\s*:|<style|<script|<div", k.v):
                scan_web(p, k.v, k.line, rep)
            if k.k != "n":
                continue
            full, e = dotted(t, i) if (i == 0 or t[i - 1].v not in (".", ":")) else (k.v, i)
            if full == "hook.Add" and t[e + 1].v == "(" and t[e + 2].k == "s":
                ev, j, depth = unq(t[e + 2].v), e + 2, 1
                while j < len(t) and depth and not (depth == 1 and t[j].v == "function"):
                    depth += (t[j].v == "(") - (t[j].v == ")")
                    j += 1
                if j < len(t) and t[j].v == "function":
                    handler(p, t, ev, j, body_end(t, j), rep)
            elif full == "function" and i + 2 < len(t) and t[i + 1].k == "n":
                fn, e2 = dotted(t, i + 1)
                if t[e2 + 1].v == ":" and fn in ("PLUGIN", "Schema", "GM", "GAMEMODE"):
                    ev = t[e2 + 2].v
                    if fn in ("PLUGIN", "Schema"):
                        handler(p, t, ev, i, body_end(t, i), rep)
                elif t[e2 + 1].v == "(" and "." not in fn and (i == 0 or t[i - 1].v != "local"):
                    funcs.setdefault(fn, []).append((p, k.line))
            elif full in ("RunString", "RunStringEx", "CompileString") and nx == "(" and (i == 0 or t[i - 1].v != "function"):
                near = " ".join(x.v for x in t[max(0, i - 60):i + 25])
                if re.search(r"http|net \.|body|Fetch|util \. Base64Decode", near):
                    rep.add("E", p, "remote-code", "line %d: %s on downloaded or networked text" % (k.line, full), "typical backdoor pattern; read it before installing")
            elif re.fullmatch(r"SetNW2?String|SetNWString|SetNetworked2?String", k.v) and i and t[i - 1].v == ":":
                seg = " ".join(x.v for x in t[i:i + 25])
                if re.search(r"table \. concat|TableToJSON|util \. Compress", seg):
                    lim = 511 if "2" in k.v else 199
                    rep.add("W", p, "nw-string", "line %d: %s with a joined list" % (k.line, k.v), "cut silently at %d characters: split it or send with net" % lim)
            if (i == 0 or t[i - 1].v not in (".", ":", "local", ",")) and "." not in full and nx == "=" and t[i + 2].v == full and i + 5 < len(t) \
                    and t[i + 3].v in ("or", "||") and t[i + 4].v == "{":
                tables.setdefault(full, []).append((p, k.line))
    for n, where in funcs.items():
        if n in tables:
            rep.add("E", where[0][0], "global-clash", "line %d: function %s() replaces the global table %s from %s:%d" % (
                where[0][1], n, n, os.path.basename(tables[n][0][0]), tables[n][0][1]), "'attempt to index global (a function value)': rename one")


def handler(p, t, ev, a, b, rep):
    if ev in STARTUP or ev in ("Think", "Tick"):
        for line, n in returns(t, a, b):
            sure = n.k in "sd" or n.v in ("true", "false", "{")
            rep.add("E" if ev in STARTUP and sure else "W", p, "hook-return", "line %d: %s handler returns `%s`" % (line, ev, n.v[:20]),
                    "any non-nil return stops every later handler and the gamemode function (Helix then never connects its database): use a bare return")
    if ev in FRAME:
        i = a
        while i < b:
            if t[i].k == "n" and t[i - 1].v not in (".", ":"):
                full, e = dotted(t, i)
                if full in HEAVY and t[e + 1].v == "(":
                    # `if not IsValid(x) then x = ...` and `x = x or ...` run once: only a hint
                    once = not full.startswith("ents.") and any(x.v in ("not", "or", "!", "||") for x in t[max(a, i - 40):i])
                    rep.add("I" if once else "W", p, "per-frame", "line %d: %s in %s" % (t[i].line, full, ev), HEAVY[full] + " every frame: cache it, or run it in a timer")
                i = e
            i += 1
        if ev == "PostPlayerDraw" and any(t[k].v == "DrawModel" for k in range(a, b)):
            rep.add("I", p, "draw-recursion", "line %d: DrawModel inside PostPlayerDraw" % t[a].line, "bonemerged parts fire the player draw hooks again: guard against re-entry")


def scan_web(p, text, line, rep):
    for pat, what, fix in CSS:
        m = re.search(pat, text)
        if m:
            rep.add("W", p, "chromium-86", "line %d: %s" % (line + text.count("\n", 0, m.start()), what), "GMod's default browser is Chromium 86 and ignores it: " + fix)


def lint_web(paths, rep):
    for p in paths:
        scan_web(p, open(p, encoding="utf-8", errors="replace").read(), 1, rep)


# ------------------------------------------------------------------ the game's own Lua
class Lua:
    def __init__(self, game):
        b = os.path.join(game, "bin", "win64")
        dll = os.path.join(b, "lua_shared.dll")
        if os.name != "nt" or not os.path.isfile(dll):
            raise SystemExit("needs Windows and the x86-64 branch of Garry's Mod (bin/win64/lua_shared.dll)")
        os.add_dll_directory(b)
        l = self.l = ctypes.CDLL(dll)
        V, C, S, I = ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_int
        l.luaL_newstate.restype = V
        l.luaL_openlibs.argtypes = [V]
        l.luaL_loadbuffer.argtypes = [V, C, S, C]
        l.lua_pcall.argtypes = [V, I, I, I]
        l.lua_tolstring.restype, l.lua_tolstring.argtypes = C, [V, I, V]
        l.lua_getfield.argtypes = [V, I, C]
        l.lua_settop.argtypes = [V, I]
        self.L = l.luaL_newstate()
        l.luaL_openlibs(self.L)

    def _err(self):
        s = self.l.lua_tolstring(self.L, -1, None)
        self.l.lua_settop(self.L, 0)
        return (s or b"unknown error").decode("utf-8", "replace")

    def syntax(self, code, label):
        r = self.l.luaL_loadbuffer(self.L, code, len(code), ("@" + label).encode())
        e = self._err() if r else None
        self.l.lua_settop(self.L, 0)
        return e

    def run(self, code, label="chunk"):
        code = code.encode("utf-8") if isinstance(code, str) else code
        if self.l.luaL_loadbuffer(self.L, code, len(code), ("@" + label).encode()) or self.l.lua_pcall(self.L, 0, 0, 0):
            raise RuntimeError(self._err())

    def get(self, name):
        self.l.lua_getfield(self.L, -10002, name.encode())
        s = self.l.lua_tolstring(self.L, -1, None)
        self.l.lua_settop(self.L, 0)
        return s.decode("utf-8", "replace") if s is not None else None


def syntax(paths, game, rep):
    L = Lua(game)
    for p in paths:
        src = read(p)
        e = L.syntax(src[3:] if src[:3] == b"\xef\xbb\xbf" else src, os.path.basename(p))
        if e:
            rep.add("E", p, "syntax", e, "")


def offline(files, game, mock, realm):
    L = Lua(game)
    L.run("REALM = %s" % json.dumps(realm))
    L.run(read(mock), "mock.lua")
    for f in files:
        try:
            L.run(read(f), os.path.basename(f))
        except RuntimeError as e:
            print("FAIL %s" % e)
            return 1
    L.run("GK_REPORT = GK.report()")
    print(L.get("GK_REPORT"))
    return 1 if "FAIL" in (L.get("GK_REPORT") or "") else 0


def preview(files, game, mock, out, w, h, call):
    """Runs the UI code against the mock and turns the recorded draw calls into one SVG."""
    from xml.sax.saxutils import escape
    L = Lua(game)
    L.run("REALM = 'client' GK_W, GK_H = %d, %d" % (w, h))
    L.run(read(mock), "mock.lua")
    for f in files:
        L.run(read(f), os.path.basename(f))
    if call:
        L.run(call, "--call")
    L.run("GK_DRAW = GK.paint()")
    ops = json.loads(L.get("GK_DRAW"))
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d"><rect width="100%%" height="100%%" fill="#3a4048"/>' % (w, h, w, h)]
    clips = 0
    for o in ops:
        x0, y0, x1, y1 = o["clip"]
        clips += 1
        fill = 'rgb(%d,%d,%d)" fill-opacity="%.3f' % (*o["c"][:3], o["c"][3] / 255)
        svg.append('<clipPath id="c%d"><rect x="%g" y="%g" width="%g" height="%g"/></clipPath><g clip-path="url(#c%d)">' % (clips, x0, y0, max(0, x1 - x0), max(0, y1 - y0), clips))
        if o["op"] == "rect":
            svg.append('<rect x="%g" y="%g" width="%g" height="%g" rx="%g" fill="%s"/>' % (o["x"], o["y"], max(0, o["w"]), max(0, o["h"]), o.get("r", 0), fill))
        elif o["op"] == "line":
            svg.append('<path d="M%g %gL%g %g" stroke="%s"/>' % (o["x"] + .5, o["y"] + .5, o["w"] + .5, o["h"] + .5, fill.replace("fill-", "stroke-")))
        elif o["op"] == "poly":
            svg.append('<polygon points="%s" fill="%s"/>' % (" ".join("%g,%g" % tuple(p) for p in o["p"]), fill))
        elif o["op"] == "tex":
            svg.append('<rect x="%g" y="%g" width="%g" height="%g" fill="%s" stroke="#c0f" stroke-dasharray="4"/><text x="%g" y="%g" font-size="10" fill="#fff">%s</text>' % (
                o["x"], o["y"], max(0, o["w"]), max(0, o["h"]), fill.replace(re.search(r'"([\d.]+)$', fill).group(1), "0.25"), o["x"] + 2, o["y"] + 11, escape(o["t"])))
        elif o["op"] == "text":
            svg.append('<text x="%g" y="%g" font-family="%s" font-size="%g" font-weight="%d" fill="%s" xml:space="preserve">%s</text>' % (
                o["x"], o["y"] + o["s"] * .8, escape(o["f"], {'"': "&quot;"}), o["s"] * .82, o["wt"], fill, escape(o["t"])))
        svg.append("</g>")
    svg.append("</svg>")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(svg))
    print("%d draw calls -> %s (textures are shown as dashed boxes, text widths are estimates)" % (len(ops), out))
    print(L.get("GK_LOG") or "")


def lua_files(targets):
    return expand(targets, (".lua",))
