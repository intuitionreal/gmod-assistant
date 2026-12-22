-- gk_precache: removes the hitch when a monster, weapon or prop shows up for the first time.
-- Server: registers the models (this is also what makes util.IsValidModel true on clients).
-- Client: loads model + textures a few per second after joining, instead of all at once in the middle of a fight.
-- Cost: memory for everything listed. List what really appears, not the whole addon.
AddCSLuaFile()
GK_PRECACHE = GK_PRECACHE or {} -- other files: GK_PRECACHE[#GK_PRECACHE + 1] = "models/me/wolf.mdl"

if SERVER then
	hook.Add("InitPostEntity", "gk_precache", function()
		for _, m in ipairs(GK_PRECACHE) do util.PrecacheModel(m) end
	end)
	return
end

local PER_SECOND = CreateClientConVar("gk_precache_rate", "4", true, false, "models loaded per second after joining, 0 = off")
hook.Add("InitPostEntity", "gk_precache", function()
	local i = 0
	timer.Create("gk_precache", 1 / math.max(1, PER_SECOND:GetInt()), 0, function()
		i = i + 1
		local m = GK_PRECACHE[i]
		if not m or PER_SECOND:GetInt() <= 0 then timer.Remove("gk_precache") return end
		local e = ClientsideModel(m, RENDERGROUP_OPAQUE)
		if not IsValid(e) then return end
		e:SetPos(EyePos() + EyeAngles():Forward() * 200) -- must be drawn once: textures load on first draw
		e:SetModelScale(0.001, 0)
		SafeRemoveEntityDelayed(e, 0.2)
	end)
end)
