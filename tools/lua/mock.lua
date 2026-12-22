-- Small stand-in for the GMod API, used by `gmodkit lua run` and `gmodkit lua preview`.
-- It is strict on purpose: an unknown global is reported, never invented. A pass here does not prove the code works in game.
GK = { ops = {}, log = {}, unknown = {}, fails = 0, passes = 0, hooks = {}, timers = {}, now = 0 }
local GK, floor = GK, math.floor
CLIENT, SERVER = REALM == "client", REALM ~= "client"
MENU_DLL, NULL = false, { IsValid = function() return false end }
GK_W, GK_H = GK_W or 1920, GK_H or 1080

function GK.note(s) GK.log[#GK.log + 1] = s end
function GK.expect(ok, name)
	if ok then GK.passes = GK.passes + 1 else GK.fails = GK.fails + 1 GK.note("FAIL " .. tostring(name)) end
end
print = function(...) local t = { ... } for i = 1, select("#", ...) do t[i] = tostring(t[i]) end GK.note(table.concat(t, "\t")) end
Msg, MsgN, ErrorNoHalt, ErrorNoHaltWithStack = print, print, print, print
function MsgC(...) end

-- ---------------------------------------------------------------- basics
function IsValid(x) return x ~= nil and x ~= false and type(x) == "table" and x.IsValid ~= nil and x:IsValid() end
function isstring(x) return type(x) == "string" end
function isnumber(x) return type(x) == "number" end
function istable(x) return type(x) == "table" end
function isfunction(x) return type(x) == "function" end
function isbool(x) return type(x) == "boolean" end
function isentity() return false end
function CurTime() return GK.now end
RealTime, SysTime, UnPredictedCurTime = CurTime, CurTime, CurTime
function FrameTime() return 1 / 60 end
RealFrameTime = FrameTime
function Lerp(t, a, b) return a + (b - a) * math.max(0, math.min(1, t)) end
function Color(r, g, b, a) return { r = r, g = g, b = b, a = a or 255 } end
function ColorAlpha(c, a) return Color(c.r, c.g, c.b, a) end
color_white, color_black, color_transparent = Color(255, 255, 255), Color(0, 0, 0), Color(0, 0, 0, 0)
function math.Clamp(v, a, b) return math.max(a, math.min(b, v)) end
function math.Round(v, d) local m = 10 ^ (d or 0) return floor(v * m + 0.5) / m end
function math.Approach(c, t, i) return c < t and math.min(c + math.abs(i), t) or math.max(c - math.abs(i), t) end
function math.Remap(v, a, b, c, d) return c + (v - a) * (d - c) / (b - a) end
function math.Rand(a, b) return a + (b - a) * math.random() end
function math.TimeFraction(a, b, c) return (c - a) / (b - a) end
function math.NormalizeAngle(a) return (a + 180) % 360 - 180 end
function table.Count(t) local n = 0 for _ in pairs(t) do n = n + 1 end return n end
function table.IsEmpty(t) return next(t) == nil end
function table.HasValue(t, v) for _, x in pairs(t) do if x == v then return true end end return false end
function table.Copy(t) local r = {} for k, v in pairs(t) do r[k] = type(v) == "table" and table.Copy(v) or v end return setmetatable(r, getmetatable(t)) end
function table.Merge(a, b) for k, v in pairs(b) do if type(v) == "table" and type(a[k]) == "table" then table.Merge(a[k], v) else a[k] = v end end return a end
function table.Add(a, b) for _, v in pairs(b) do a[#a + 1] = v end return a end
function table.GetKeys(t) local r = {} for k in pairs(t) do r[#r + 1] = k end return r end
function table.Empty(t) for k in pairs(t) do t[k] = nil end end
function table.RemoveByValue(t, v) for i = 1, #t do if t[i] == v then table.remove(t, i) return i end end end
function table.Random(t) local k = table.GetKeys(t) k = k[math.random(#k)] return t[k], k end
function SortedPairs(t, desc)
	local k, i = table.GetKeys(t), 0
	table.sort(k, function(a, b) if desc then a, b = b, a end return a < b end)
	return function() i = i + 1 return k[i], t[k[i]] end
end
function SortedPairsByMemberValue(t, m, desc)
	local k, i = table.GetKeys(t), 0
	table.sort(k, function(a, b) if desc then a, b = b, a end return t[a][m] < t[b][m] end)
	return function() i = i + 1 return k[i], t[k[i]] end
end
function string.Explode(sep, s)
	local r, p = {}, 1
	if sep == "" then for i = 1, #s do r[i] = s:sub(i, i) end return r end
	while true do
		local a, b = s:find(sep, p, true)
		r[#r + 1] = s:sub(p, (a or 0) - 1)
		if not a then return r end
		p = b + 1
	end
end
function string.Split(s, sep) return string.Explode(sep, s) end
function string.Trim(s) return (s:gsub("^%s+", ""):gsub("%s+$", "")) end
function string.StartWith(s, p) return s:sub(1, #p) == p end
string.StartsWith = string.StartWith
function string.EndsWith(s, p) return p == "" or s:sub(-#p) == p end
function string.Replace(s, a, b) return table.concat(string.Explode(a, s), b) end
function string.Comma(n) local s = tostring(floor(n)) repeat local k s, k = s:gsub("^(-?%d+)(%d%d%d)", "%1,%2") until k == 0 return s end
function string.FormattedTime(s, f) if f then return f:format(floor(s / 60), floor(s % 60), floor(s * 100 % 100)) end return { h = floor(s / 3600), m = floor(s / 60) % 60, s = floor(s % 60), ms = 0 } end
local VEC = {}
VEC.__index = VEC
function Vector(x, y, z) if type(x) == "table" then x, y, z = x.x, x.y, x.z end return setmetatable({ x = x or 0, y = y or 0, z = z or 0 }, VEC) end
VEC.__add = function(a, b) return Vector(a.x + b.x, a.y + b.y, a.z + b.z) end
VEC.__sub = function(a, b) return Vector(a.x - b.x, a.y - b.y, a.z - b.z) end
VEC.__mul = function(a, b) if type(a) == "number" then a, b = b, a end if type(b) == "number" then return Vector(a.x * b, a.y * b, a.z * b) end return Vector(a.x * b.x, a.y * b.y, a.z * b.z) end
VEC.__div = function(a, b) return a * (1 / b) end
VEC.__unm = function(a) return a * -1 end
VEC.__eq = function(a, b) return a.x == b.x and a.y == b.y and a.z == b.z end
function VEC:LengthSqr() return self.x ^ 2 + self.y ^ 2 + self.z ^ 2 end
function VEC:Length() return math.sqrt(self:LengthSqr()) end
function VEC:Dot(b) return self.x * b.x + self.y * b.y + self.z * b.z end
function VEC:DistToSqr(b) return (self - b):LengthSqr() end
function VEC:Distance(b) return (self - b):Length() end
function VEC:GetNormalized() local l = self:Length() return l > 0 and self / l or Vector() end
function Angle(p, y, r) return { p = p or 0, y = y or 0, r = r or 0 } end
vector_origin, angle_zero = Vector(), Angle()

-- ---------------------------------------------------------------- hook, timer, net, convars
hook = {}
function hook.Add(e, id, f) GK.hooks[e] = GK.hooks[e] or {} GK.hooks[e][id] = f end
function hook.Remove(e, id) if GK.hooks[e] then GK.hooks[e][id] = nil end end
function hook.GetTable() return GK.hooks end
function hook.Run(e, ...)
	for id, f in pairs(GK.hooks[e] or {}) do
		local a, b, c = f(...)
		if a ~= nil then return a, b, c end
	end
end
function hook.Call(e, _, ...) return hook.Run(e, ...) end
timer = {}
local function add(id, d, n, f) GK.timers[id] = { at = GK.now + d, d = d, n = n, f = f } end
function timer.Create(id, d, n, f) add(id, d, n, f) end
function timer.Simple(d, f) add({}, d, 1, f) end
function timer.Remove(id) GK.timers[id] = nil end
function timer.Exists(id) return GK.timers[id] ~= nil end
function GK.advance(sec) -- run timers for sec seconds
	local stop = GK.now + sec
	for _ = 1, 100000 do
		local id, best
		for k, t in pairs(GK.timers) do if t.at <= stop and (not best or t.at < best.at) then id, best = k, t end end
		if not best then break end
		GK.now = best.at
		if best.n == 1 then GK.timers[id] = nil else best.n = best.n - 1 best.at = best.at + math.max(best.d, 0.015) end
		best.f()
	end
	GK.now = stop
end
net = { Receivers = {} }
local buf
function net.Receive(n, f) net.Receivers[n:lower()] = f end
function net.Start(n) buf = { name = n } end
local function sent() GK.sent = GK.sent or {} GK.sent[#GK.sent + 1] = buf end
net.Send, net.Broadcast, net.SendToServer, net.SendOmit, net.SendPVS = sent, sent, sent, sent, sent
for _, k in ipairs { "String", "Int", "UInt", "Float", "Double", "Bool", "Entity", "Table", "Vector", "Angle", "Color", "Data", "Bit" } do
	net["Write" .. k] = function(v) if not buf then error("net.Write" .. k .. " without net.Start", 2) end buf[#buf + 1] = v end
	net["Read" .. k] = function() return table.remove(GK.incoming or {}, 1) end
end
function GK.receive(name, ply, ...) -- deliver a message to net.Receive
	GK.incoming = { ... }
	local f = net.Receivers[name:lower()]
	if not f then error("no receiver for " .. name, 2) end
	f(0, ply)
end
local CV = {}
CV.__index = CV
function CV:GetBool() return (tonumber(self.v) or 0) ~= 0 end
function CV:GetInt() return floor(tonumber(self.v) or 0) end
function CV:GetFloat() return tonumber(self.v) or 0 end
function CV:GetString() return tostring(self.v) end
local cvars = {}
function CreateConVar(n, d) cvars[n] = cvars[n] or setmetatable({ v = d }, CV) return cvars[n] end
CreateClientConVar = CreateConVar
function GetConVar(n) return cvars[n] end
concommand = { Add = function(n, f) GK.cmds = GK.cmds or {} GK.cmds[n] = f end }
function RunConsoleCommand() end
util = { AddNetworkString = function() end, PrecacheModel = function() end, PrecacheSound = function() end }
function AddCSLuaFile() end
function include() end
cvar_mt = CV
FCVAR_ARCHIVE, FCVAR_REPLICATED, FCVAR_NOTIFY, FCVAR_SERVER_CAN_EXECUTE = 128, 8192, 256, 268435456

-- ---------------------------------------------------------------- drawing
TEXT_ALIGN_LEFT, TEXT_ALIGN_CENTER, TEXT_ALIGN_RIGHT, TEXT_ALIGN_TOP, TEXT_ALIGN_BOTTOM = 0, 1, 2, 3, 4
NODOCK, FILL, LEFT, RIGHT, TOP, BOTTOM = 0, 1, 2, 3, 4, 5
function ScrW() return GK_W end
function ScrH() return GK_H end
function ScreenScale(n) return n * GK_W / 640 end
function ScreenScaleH(n) return n * GK_H / 480 end
local ox, oy, clip, cur, tex, font, tc, tx, ty = 0, 0, { 0, 0, GK_W, GK_H }, color_white, nil, "Default", color_white, 0, 0
local fonts = { Default = { "Tahoma", 13, 500 }, DermaDefault = { "Tahoma", 13, 500 }, DermaDefaultBold = { "Tahoma", 13, 800 }, DermaLarge = { "Roboto", 32, 500 }, Trebuchet24 = { "Trebuchet MS", 24, 900 }, Trebuchet18 = { "Trebuchet MS", 18, 900 } }
local function op(t, c) t.clip = { clip[1], clip[2], clip[3], clip[4] } t.c = { c.r, c.g, c.b, c.a or 255 } GK.ops[#GK.ops + 1] = t end
local function fnt(f) local r = fonts[f] if not r then if not GK.unknown[f] then GK.unknown[f] = true GK.note("unknown font " .. tostring(f)) end return fonts.Default end return r end
local function chars(s) local n = 0 for _ in tostring(s):gmatch("[^\128-\191]") do n = n + 1 end return n end
surface = {}
function surface.SetDrawColor(r, g, b, a) cur = type(r) == "table" and r or Color(r, g, b, a) end
function surface.GetDrawColor() return cur end
function surface.SetMaterial(m) tex = m end
function surface.SetTexture() end
function surface.DrawRect(x, y, w, h) op({ op = "rect", x = x + ox, y = y + oy, w = w, h = h }, cur) end
function surface.DrawOutlinedRect(x, y, w, h, t) t = t or 1 surface.DrawRect(x, y, w, t) surface.DrawRect(x, y + h - t, w, t) surface.DrawRect(x, y + t, t, h - 2 * t) surface.DrawRect(x + w - t, y + t, t, h - 2 * t) end
function surface.DrawLine(a, b, c, d) op({ op = "line", x = a + ox, y = b + oy, w = c + ox, h = d + oy }, cur) end
function surface.DrawTexturedRect(x, y, w, h) op({ op = "tex", x = x + ox, y = y + oy, w = w, h = h, t = tex and tex.n or "?" }, cur) end
function surface.DrawTexturedRectUV(x, y, w, h) surface.DrawTexturedRect(x, y, w, h) end
function surface.DrawTexturedRectRotated(x, y, w, h) surface.DrawTexturedRect(x - w / 2, y - h / 2, w, h) end
function surface.DrawPoly(p) if #p < 3 then error("bad argument #1 to 'DrawPoly' (table must contain at least three vertices)", 2) end local r = {} for i, v in ipairs(p) do r[i] = { v.x + ox, v.y + oy } end op({ op = "poly", p = r }, cur) end
function surface.CreateFont(n, d) fonts[n] = { d.font or "Arial", d.size or 13, d.weight or 500 } end
function surface.SetFont(f) font = f end
function surface.GetTextSize(s) local f = fnt(font) return floor(chars(s) * f[2] * 0.47 + 0.5), f[2] end
function surface.SetTextColor(r, g, b, a) tc = type(r) == "table" and r or Color(r, g, b, a) end
function surface.SetTextPos(x, y) tx, ty = x, y end
function surface.DrawText(s) local f = fnt(font) op({ op = "text", x = tx + ox, y = ty + oy, t = tostring(s), f = f[1], s = f[2], wt = f[3] }, tc) tx = tx + surface.GetTextSize(s) end
function surface.PlaySound() end
function surface.SetAlphaMultiplier() end
function surface.GetTextureID() return 0 end
local MAT = { IsError = function() return false end, Width = function() return 256 end, Height = function() return 256 end, GetName = function(s) return s.n end, SetVector = function() end, SetFloat = function() end, SetTexture = function() end, GetTexture = function() end }
MAT.__index = MAT
function Material(n) return setmetatable({ n = n }, MAT) end
draw = {}
function draw.NoTexture() end
function draw.RoundedBox(r, x, y, w, h, c) op({ op = "rect", x = x + ox, y = y + oy, w = w, h = h, r = r }, c) end
function draw.RoundedBoxEx(r, x, y, w, h, c) draw.RoundedBox(r, x, y, w, h, c) end
function draw.SimpleText(s, f, x, y, c, ax, ay)
	surface.SetFont(f or "Default") surface.SetTextColor(c or color_white)
	local w, h = surface.GetTextSize(s)
	x = ax == 1 and x - w / 2 or ax == 2 and x - w or x
	y = ay == 1 and y - h / 2 or ay == 4 and y - h or y
	surface.SetTextPos(x, y) surface.DrawText(s)
	return w, h
end
function draw.DrawText(s, f, x, y, c, ax) local h = fnt(f or "Default")[2] for i, l in ipairs(string.Explode("\n", tostring(s))) do draw.SimpleText(l, f, x, y + (i - 1) * h, c, ax) end end
function draw.SimpleTextOutlined(s, f, x, y, c, ax, ay) return draw.SimpleText(s, f, x, y, c, ax, ay) end
function draw.GetFontHeight(f) return fnt(f)[2] end
render = { SetScissorRect = function() end, PushFilterMag = function() end, PushFilterMin = function() end, PopFilterMag = function() end, PopFilterMin = function() end, UpdateScreenEffectTexture = function() end }
cam = { Start2D = function() end, End2D = function() end, PushModelMatrix = function() end, PopModelMatrix = function() end, IgnoreZ = function() end }
TEXFILTER = { POINT = 1, LINEAR = 2, ANISOTROPIC = 3 }
gui = { MouseX = function() return 0 end, MouseY = function() return 0 end, EnableScreenClicker = function() end, IsGameUIVisible = function() return false end, HideGameUI = function() end, MousePos = function() return 0, 0 end }
input = { IsKeyDown = function() return false end, IsMouseDown = function() return false end, LookupBinding = function() return "" end, GetCursorPos = function() return 0, 0 end }

-- ---------------------------------------------------------------- panels
local P = {}
P.__index = P
local classes, roots = {}, {}
local function get(t, k) while t do local v = rawget(t, k) if v ~= nil then return v end t = classes[rawget(t, "_base") or ""] end end
local function index(self, k)
	local v = get(classes[rawget(self, "_class")], k)
	if v ~= nil then return v end
	return P[k]
end
vgui = {}
function vgui.Register(n, t, b) t._base, t.Base = b or "Panel", b or "Panel" classes[n] = t t.BaseClass = classes[b or "Panel"] return t end
function vgui.RegisterTable(t, b) local n = "tbl" .. tostring(t) vgui.Register(n, t, b) return n end
derma = { DefineControl = function(n, _, t, b) return vgui.Register(n, t, b) end, SkinHook = function() end }
baseclass = { Get = function(n) return classes[n] or P end, Set = function() end }
function DEFINE_BASECLASS(n) BaseClass = baseclass.Get(n) end
local function init(self, c) if not c then return end init(self, classes[c._base or ""]) if rawget(c, "Init") then c.Init(self) end end
function vgui.Create(n, parent, name)
	if not classes[n] and not GK.unknown[n] then GK.unknown[n] = true GK.note("unknown panel class " .. tostring(n) .. ", drawn as an empty panel") end
	local p = setmetatable({ _class = classes[n] and n or "Panel", _x = 0, _y = 0, _w = 64, _h = 24, _dock = 0, _m = { 0, 0, 0, 0 }, _p = { 0, 0, 0, 0 }, _kids = {}, _vis = true, _alpha = 255, _name = name or n, _z = 0 }, { __index = index })
	if parent then p:SetParent(parent) else roots[#roots + 1] = p end
	init(p, classes[p._class])
	return p
end
function vgui.GetWorldPanel() return NULL end
function vgui.CursorVisible() return false end
local function drop(p) local l = p._parent and p._parent._kids or roots for i = #l, 1, -1 do if l[i] == p then table.remove(l, i) end end end
function P:SetParent(q) drop(self) self._parent = q q = q._canvas or q table.insert(q._kids, self) self._parent = q end
function P:Add(c) return type(c) == "string" and vgui.Create(c, self) or (c:SetParent(self) or c) end
function P:IsValid() return not self._gone end
function P:Remove() if self._gone then return end if self.OnRemove then self:OnRemove() end drop(self) self._gone = true end
function P:Clear() local t = self._canvas or self for i = #t._kids, 1, -1 do t._kids[i]:Remove() end end
function P:GetParent() return self._parent end
function P:GetChildren() return self._kids end
function P:ChildCount() return #self._kids end
function P:SetPos(x, y) self._x, self._y = x, y end
function P:GetPos() return self._x, self._y end
function P:SetX(x) self._x = x end
function P:SetY(y) self._y = y end
function P:GetX() return self._x end
function P:GetY() return self._y end
function P:SetSize(w, h) self._w, self._h = w, h end
function P:GetSize() return self._w, self._h end
P.GetContentSize = function(self) surface.SetFont(self._font or "DermaDefault") return surface.GetTextSize(self._text or "") end
function P:SetWide(w) self._w = w end
function P:SetTall(h) self._h = h end
P.SetWidth, P.SetHeight = P.SetWide, P.SetTall
function P:GetWide() return self._w end
function P:GetTall() return self._h end
function P:Center() local q = self._parent self._x, self._y = ((q and q._w or GK_W) - self._w) / 2, ((q and q._h or GK_H) - self._h) / 2 end
function P:CenterHorizontal() self._x = ((self._parent and self._parent._w or GK_W) - self._w) / 2 end
function P:CenterVertical() self._y = ((self._parent and self._parent._h or GK_H) - self._h) / 2 end
function P:Dock(d) self._dock = d end
function P:DockMargin(a, b, c, d) self._m = { a, b, c, d } end
function P:DockPadding(a, b, c, d) self._p = { a, b, c, d } end
function P:SetVisible(v) self._vis = v end
function P:IsVisible() return self._vis end
function P:Show() self._vis = true end
function P:Hide() self._vis = false end
function P:SetAlpha(a) self._alpha = a end
function P:GetAlpha() return self._alpha end
function P:AlphaTo(a, _, _, f) self._alpha = a if f then f({}, self) end end
function P:MoveTo(x, y) self._x, self._y = x, y end
function P:SizeTo(w, h) self._w, self._h = w < 0 and self._w or w, h < 0 and self._h or h end
function P:SetText(t) self._text = tostring(t) end
function P:GetText() return self._text or "" end
P.SetValue, P.GetValue = P.SetText, P.GetText
function P:SetFont(f) self._font = f end
function P:SetTextColor(c) self._tc = c end
P.SetColor = P.SetTextColor
function P:SetContentAlignment(n) self._ca = n end
function P:SizeToContents() self._w, self._h = self:GetContentSize() end
function P:SizeToContentsX(a) self._w = self:GetContentSize() + (a or 0) end
function P:SizeToContentsY(a) local _, h = self:GetContentSize() self._h = h + (a or 0) end
function P:SetTooltip() end
function P:SetZPos(z) self._z = z end
function P:LocalToScreen(x, y) local p = self while p do x, y, p = x + p._x, y + p._y, p._parent end return x, y end
function P:IsHovered() return false end
function P:GetName() return self._name end
function P:SetImage(i) self._img = i end
P.SetMaterial = function(self, m) self._img = type(m) == "table" and m.n or m end
function P:GetCanvas() return self._canvas or self end
function P:GetVBar() self._bar = self._bar or setmetatable({ btnUp = {}, btnDown = {}, btnGrip = {} }, { __index = P }) return self._bar end
function P:NewAnimation() return {} end
function P:ParentToHUD() end
for _, k in ipairs { "MakePopup", "SetMouseInputEnabled", "SetKeyboardInputEnabled", "SetKeyBoardInputEnabled", "SetCursor", "InvalidateLayout", "InvalidateParent", "MoveToFront", "MoveToBack", "RequestFocus", "KillFocus",
	"SetPaintBackground", "SetDrawBackground", "SetTitle", "ShowCloseButton", "SetDraggable", "SetSizable", "SetScreenLock", "SetWrap", "SetAutoStretchVertical", "SetEnabled", "SetDisabled", "NoClipping", "SetPaintedManually", "MouseCapture",
	"SetMinimumSize", "SetHideButtons", "SetBackgroundBlur", "SetDeleteOnClose", "SetName", "SetSkin", "SetDrawOnTop", "SetPlaceholderText", "SetImageColor", "SetKeepAspect", "SetExpensiveShadow", "SetWorldClicker", "SetPopupStayAtBack", "SetModel", "SetFOV", "SetCamPos", "SetLookAt", "SetHTML", "OpenURL", "AddFunction", "QueueJavascript", "Stop", "SetIsMenu", "SetPaintBackgroundEnabled", "SetPaintBorderEnabled" } do
	P[k] = P[k] or function() end
end
classes.Panel = {}
local function label(self, w, h)
	if not self._text or self._text == "" then return end
	surface.SetFont(self._font or "DermaDefault") surface.SetTextColor(self._tc or color_white)
	local a, tw, th = self._ca or (self._btn and 5 or 4), surface.GetTextSize(self._text)
	local cx, cy = (a - 1) % 3, floor((a - 1) / 3)
	surface.SetTextPos(cx == 0 and 0 or cx == 1 and (w - tw) / 2 or w - tw, cy == 2 and 0 or cy == 1 and (h - th) / 2 or h - th)
	surface.DrawText(self._text)
end
local function class(n, b, init_, paint) classes[n] = { _base = b, Init = init_, Paint = paint } end
class("DPanel", "Panel", nil, function(_, w, h) draw.RoundedBox(4, 0, 0, w, h, Color(230, 230, 230)) end)
class("EditablePanel", "Panel")
class("DLabel", "Panel", nil, label)
class("DButton", "Panel", function(s) s._btn, s._tc = true, color_black end, function(s, w, h) draw.RoundedBox(4, 0, 0, w, h, Color(200, 200, 205)) end)
classes.DButton._text = true
class("DFrame", "Panel", function(s) s._p = { 5, 29, 5, 5 } end, function(_, w, h) draw.RoundedBox(4, 0, 0, w, h, Color(108, 111, 114)) draw.RoundedBox(4, 0, 0, w, 24, Color(60, 62, 66)) end)
function P:Close() self:Remove() end
class("DImage", "Panel", nil, function(s, w, h) surface.SetMaterial({ n = s._img or "?" }) surface.SetDrawColor(255, 255, 255) surface.DrawTexturedRect(0, 0, w, h) end)
class("DImageButton", "DImage")
class("DModelPanel", "Panel", nil, function(_, w, h) surface.SetMaterial({ n = "3D model" }) surface.SetDrawColor(255, 255, 255) surface.DrawTexturedRect(0, 0, w, h) end)
class("DHTML", "Panel", nil, function(_, w, h) surface.SetMaterial({ n = "HTML page" }) surface.SetDrawColor(255, 255, 255) surface.DrawTexturedRect(0, 0, w, h) end)
class("DTextEntry", "Panel", function(s) s._tc = color_black end, function(s, w, h) surface.SetDrawColor(255, 255, 255) surface.DrawRect(0, 0, w, h) label(s, w, h) end)
class("DScrollPanel", "Panel", function(s) local c = vgui.Create("Panel", s) s._canvas = c c:Dock(FILL) end)
class("DIconLayout", "Panel", function(s) s._flow, s._sx, s._sy = true, 0, 0 end)
function P:SetSpaceX(n) self._sx = n end
function P:SetSpaceY(n) self._sy = n end
function P:SetBorder() end

local function layout(p)
	if p.PerformLayout then p:PerformLayout(p._w, p._h) end
	local x0, y0, x1, y1 = p._p[1], p._p[2], p._w - p._p[3], p._h - p._p[4]
	for i, k in ipairs(p._kids) do k._i = i end -- table.sort is not stable: keep creation order for equal z
	table.sort(p._kids, function(a, b) if a._z ~= b._z then return a._z < b._z end return a._i < b._i end)
	local fills = {}
	if p._flow then
		local x, y, row = 0, 0, 0
		for _, k in ipairs(p._kids) do
			if x > 0 and x + k._w > p._w then x, y, row = 0, y + row + p._sy, 0 end
			k._x, k._y, x, row = x, y, x + k._w + p._sx, math.max(row, k._h)
		end
	else
		for _, k in ipairs(p._kids) do
			local m, d = k._m, k._dock
			if not k._vis then -- hidden panels take no space
			elseif d == TOP then k._x, k._y, k._w = x0 + m[1], y0 + m[2], x1 - x0 - m[1] - m[3] y0 = k._y + k._h + m[4]
			elseif d == BOTTOM then k._x, k._w, k._y = x0 + m[1], x1 - x0 - m[1] - m[3], y1 - m[4] - k._h y1 = k._y - m[2]
			elseif d == LEFT then k._x, k._y, k._h = x0 + m[1], y0 + m[2], y1 - y0 - m[2] - m[4] x0 = k._x + k._w + m[3]
			elseif d == RIGHT then k._y, k._h, k._x = y0 + m[2], y1 - y0 - m[2] - m[4], x1 - m[3] - k._w x1 = k._x - m[1]
			elseif d == FILL then fills[#fills + 1] = k end
		end
		for _, k in ipairs(fills) do local m = k._m k._x, k._y, k._w, k._h = x0 + m[1], y0 + m[2], x1 - x0 - m[1] - m[3], y1 - y0 - m[2] - m[4] end
	end
	for _, k in ipairs(p._kids) do layout(k) end
end
local function paint(p, px, py, c)
	if not p._vis or p._alpha <= 0 then return end
	local x, y = px + p._x, py + p._y
	local n = { math.max(c[1], x), math.max(c[2], y), math.min(c[3], x + p._w), math.min(c[4], y + p._h) }
	if n[1] >= n[3] or n[2] >= n[4] then return end
	ox, oy, clip = x, y, n
	if p.Think then p:Think() ox, oy, clip = x, y, n end
	local skip = p.Paint and p:Paint(p._w, p._h)
	if p._btn and not skip then label(p, p._w, p._h) end
	for _, k in ipairs(p._kids) do paint(k, x, y, n) end
	ox, oy, clip = x, y, n
	if p.PaintOver then p:PaintOver(p._w, p._h) end
end

local function esc(s) return (s:gsub('[%c"\\]', function(c) return ("\\u%04x"):format(c:byte()) end)) end
local function json(v)
	local t = type(v)
	if t == "table" then
		local r = {}
		if #v > 0 or next(v) == nil then for i, x in ipairs(v) do r[i] = json(x) end return "[" .. table.concat(r, ",") .. "]" end
		for k, x in pairs(v) do r[#r + 1] = '"' .. esc(tostring(k)) .. '":' .. json(x) end
		return "{" .. table.concat(r, ",") .. "}"
	elseif t == "number" then return (v ~= v or v == math.huge or v == -math.huge) and "0" or ("%.6g"):format(v)
	elseif t == "string" then return '"' .. esc(v) .. '"' end
	return tostring(v)
end
util.TableToJSON = json
function GK.paint()
	GK.advance(0.5)
	for _ = 1, 2 do for _, p in ipairs(roots) do layout(p) end end
	GK.ops = {}
	ox, oy, clip = 0, 0, { 0, 0, GK_W, GK_H }
	hook.Run("HUDPaintBackground")
	hook.Run("HUDPaint")
	for _, p in ipairs(roots) do paint(p, 0, 0, { 0, 0, GK_W, GK_H }) end
	GK_LOG = table.concat(GK.log, "\n")
	return json(GK.ops)
end
function GK.report()
	GK.note(("%d passed, %d failed"):format(GK.passes, GK.fails))
	return table.concat(GK.log, "\n")
end

setmetatable(_G, { __index = function(_, k)
	if type(k) == "string" and not GK.unknown[k] and k:match("^GK_") == nil then GK.unknown[k] = true GK.note("global not in the mock (nil): " .. k) end
end })
