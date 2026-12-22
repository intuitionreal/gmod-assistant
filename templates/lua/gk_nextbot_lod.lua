-- gk_nextbot_lod: many NextBots cost server time even when nobody is near. This puts far ones to sleep and wakes them again.
-- It needs help from the entity: ENT:GKSleep(asleep) may stop its coroutine work. Without it only thinking and drawing are reduced.
-- Usage in the entity: function ENT:Initialize() ... GK_NBLOD.Register(self) end
--                      function ENT:RunBehaviour() while true do if self.GKAsleep then coroutine.wait(1) else ... end end end
if CLIENT then return end
GK_NBLOD = GK_NBLOD or { list = {} }
local M = GK_NBLOD
local WAKE = CreateConVar("gk_nblod_wake", "3000", FCVAR_ARCHIVE, "a player closer than this wakes the bot")
local SLEEP = CreateConVar("gk_nblod_sleep", "3600", FCVAR_ARCHIVE, "nobody closer than this: sleep (keep it above wake, or it flickers)")

function M.Register(e) M.list[e] = true end

local function set(e, asleep)
	if e.GKAsleep == asleep then return end
	e.GKAsleep = asleep
	if asleep and e.loco then e.loco:SetVelocity(vector_origin) end
	e:NextThink(CurTime() + (asleep and 1 or 0))
	if e.GKSleep then e:GKSleep(asleep) end
end

timer.Create("gk_nblod", 0.5, 0, function()
	local eyes = {}
	for _, p in player.Iterator() do if p:Alive() then eyes[#eyes + 1] = p:GetPos() end end
	local w, s = WAKE:GetFloat() ^ 2, SLEEP:GetFloat() ^ 2
	for e in pairs(M.list) do
		if not IsValid(e) then
			M.list[e] = nil
		else
			local pos, best = e:GetPos(), math.huge
			for i = 1, #eyes do best = math.min(best, pos:DistToSqr(eyes[i])) end
			local busy = e.GetEnemy and IsValid(e:GetEnemy()) or e.GKNoSleep -- never freeze a fight or a boss
			if busy or best < w then set(e, false) elseif best > s then set(e, true) end
		end
	end
end)
hook.Add("EntityTakeDamage", "gk_nblod", function(e) if M.list[e] then set(e, false) end end)
