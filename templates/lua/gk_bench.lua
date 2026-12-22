-- gk_bench: measure before and after a change. Put it in garrysmod/addons/gk_dev/lua/autorun/ on a TEST server.
-- Server console: gk_bench_server [seconds]      tick time with the players/bots that are there now (bots: `bot`, needs maxplayers > 1)
-- Client console: gk_bench_client [seconds]      frame time from where you stand. Do not move, keep the window focused.
--                 gk_hooks [seconds] [Event ...] time per hook handler, slowest first (client: gk_hooks, server: gk_hooks_sv)
-- Rules that keep numbers honest: same spot, same angle, same bots, wait 20 s after loading, three runs, compare medians.
-- Bots cost the server like players, but they have no client: client FPS must be measured on a real client looking at them.
AddCSLuaFile()

local function stats(t)
	table.sort(t)
	local sum = 0
	for _, v in ipairs(t) do sum = sum + v end
	local at = function(p) return t[math.max(1, math.ceil(#t * p))] or 0 end
	return sum / math.max(1, #t), at(0.5), at(0.95), at(0.99)
end

local function run(event, what, seconds, extra)
	seconds = math.Clamp(tonumber(seconds) or 15, 3, 120)
	local t, last, stop = {}, nil, SysTime() + seconds
	print(("[gk] measuring %s for %d s ..."):format(what, seconds))
	hook.Add(event, "gk_bench", function()
		local now = SysTime()
		if last then t[#t + 1] = (now - last) * 1000 end
		last = now
		if now < stop then return end
		hook.Remove(event, "gk_bench")
		local mean, p50, p95, p99 = stats(t)
		print(("[gk] %s: mean %.2f ms (%.0f/s)  median %.2f  95%% %.2f  99%% %.2f  samples %d%s"):format(what, mean, 1000 / mean, p50, p95, p99, #t, extra()))
	end)
end

local function profile(args, realm)
	local seconds, only = math.Clamp(tonumber(args[1]) or 10, 2, 60), {}
	for i = 2, #args do only[args[i]] = true end
	local cost, saved = {}, {}
	for ev, list in pairs(hook.GetTable()) do
		if next(only) == nil or only[ev] then
			for id, fn in pairs(list) do
				if isfunction(fn) then
					local key = ev .. " / " .. tostring(id)
					cost[key] = { 0, 0 }
					saved[#saved + 1] = { ev, id, fn }
					local c = cost[key]
					hook.Add(ev, id, function(...)
						local s = SysTime()
						local a, b, d, e, f, g = fn(...)
						c[1], c[2] = c[1] + SysTime() - s, c[2] + 1
						return a, b, d, e, f, g
					end)
				end
			end
		end
	end
	print(("[gk] timing %d hook handlers for %d s (gamemode and plugin functions are not hooks and are not listed)"):format(#saved, seconds))
	timer.Simple(seconds, function()
		for _, h in ipairs(saved) do
			local now = hook.GetTable()[h[1]]
			if now and now[h[2]] then hook.Add(h[1], h[2], h[3]) end -- leave handlers alone that were removed meanwhile
		end
		local rows = {}
		for k, c in pairs(cost) do if c[2] > 0 then rows[#rows + 1] = { k, c[1] * 1000 / seconds, c[1] * 1000 / c[2], c[2] / seconds } end end
		table.sort(rows, function(a, b) return a[2] > b[2] end)
		print(("[gk] %s: ms per second | ms per call | calls per second"):format(realm))
		for i = 1, math.min(25, #rows) do print(("%8.2f  %8.4f  %7.0f  %s"):format(rows[i][2], rows[i][3], rows[i][4], rows[i][1])) end
	end)
end

if SERVER then
	local function ok(p) return not IsValid(p) or p:IsSuperAdmin() end
	concommand.Add("gk_bench_server", function(p, _, a)
		if not ok(p) then return end
		run("Tick", "server tick", a[1], function() return ("  target %.2f ms, %d players (%d bots), %d entities"):format(engine.TickInterval() * 1000, player.GetCount(), #player.GetBots(), #ents.GetAll()) end)
	end)
	concommand.Add("gk_hooks_sv", function(p, _, a) if ok(p) then profile(a, "server") end end)
else
	concommand.Add("gk_bench_client", function(_, _, a)
		run("PostRender", "client frame", a[1], function()
			local e = EyePos()
			return ("  at %d %d %d, fps_max %s, %d players"):format(e.x, e.y, e.z, GetConVar("fps_max"):GetString(), player.GetCount())
		end)
	end)
	concommand.Add("gk_hooks", function(_, _, a) profile(a, "client") end)
end
