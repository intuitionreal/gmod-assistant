-- gk_errorlog: writes every Lua error of the server and of the players to garrysmod/data/gk_errors.txt, once per kind with a counter.
-- Put it in garrysmod/addons/<addon>/lua/autorun/. Players' errors arrive over a rate-limited net message.
-- Privacy: only the error text, realm and SteamID64 are stored. Delete the SteamID line below if you do not want it.
AddCSLuaFile()
local NET, MAXKINDS = "gk_errorlog", 300

if CLIENT then
	local sent, n = {}, 0
	hook.Add("OnLuaError", "gk_errorlog", function(err)
		err = tostring(err):sub(1, 900)
		if sent[err] or n >= 20 then return end
		sent[err], n = true, n + 1
		timer.Simple(1, function() net.Start(NET) net.WriteString(err) net.SendToServer() end) -- not inside the failing call
	end)
	return
end

util.AddNetworkString(NET)
local seen, kinds, dirty = {}, 0, false
local function add(realm, err, who)
	local key = realm .. " " .. err
	local e = seen[key]
	if not e then
		if kinds >= MAXKINDS then return end
		kinds = kinds + 1
		e = { n = 0, first = os.date("%Y-%m-%d %H:%M:%S"), who = who }
		seen[key] = e
	end
	e.n, dirty = e.n + 1, true
end
hook.Add("OnLuaError", "gk_errorlog", function(err) add("SERVER", tostring(err):sub(1, 900), "") end)
local budget = {}
net.Receive(NET, function(len, ply)
	if len > 8 * 1000 then return end
	budget[ply] = (budget[ply] or 0) + 1
	if budget[ply] > 25 then return end
	add("CLIENT", (net.ReadString():gsub("[%c]", " ")), ply:SteamID64() or "")
end)
hook.Add("PlayerDisconnected", "gk_errorlog", function(ply) budget[ply] = nil end)
timer.Create("gk_errorlog", 10, 0, function()
	if not dirty then return end
	dirty = false
	local out = {}
	for k, e in pairs(seen) do out[#out + 1] = ("%5dx  %s  %s  %s"):format(e.n, e.first, k, e.who) end
	table.sort(out, function(a, b) return a > b end)
	file.Write("gk_errors.txt", table.concat(out, "\n") .. "\n")
end)
