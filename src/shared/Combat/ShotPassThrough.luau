--!strict

-- Invisible blockers that stop players but must not stop shots (the lid over
-- Plaza Desvelo: it keeps players off the facades). CanQuery = false is not
-- enough for them: Roblox only honours CanQuery on parts with CanCollide off,
-- so a solid invisible lid caught every shot fired into the sky.
-- Instead they go in a collision group that the shots' raycasts (server
-- CombatService, client CombatController) do not collide with; players
-- (Default group) still do.

local PhysicsService = game:GetService("PhysicsService")
local RunService = game:GetService("RunService")

local ShotPassThrough = {}

ShotPassThrough.BLOCKER_GROUP = "R2059_BloqueoSinDisparos"
ShotPassThrough.SHOT_GROUP = "R2059_Disparos"

local ready = false

local function registered(name: string): boolean
	local ok, result = pcall(PhysicsService.IsCollisionGroupRegistered, PhysicsService, name)
	return ok and result == true
end

-- Server: registers both groups (they replicate to clients) once.
function ShotPassThrough.setup()
	if ready or not RunService:IsServer() then
		return
	end
	for _, name in { ShotPassThrough.BLOCKER_GROUP, ShotPassThrough.SHOT_GROUP } do
		if not registered(name) then
			PhysicsService:RegisterCollisionGroup(name)
		end
	end
	PhysicsService:CollisionGroupSetCollidable(ShotPassThrough.BLOCKER_GROUP, ShotPassThrough.SHOT_GROUP, false)
	ready = true
end

-- Server: makes `part` a blocker shots pass through.
function ShotPassThrough.mark(part: BasePart)
	ShotPassThrough.setup()
	part.CollisionGroup = ShotPassThrough.BLOCKER_GROUP
end

-- Marks the invisible lids ("Techo", fully transparent) of a map's Geometry.
function ShotPassThrough.markLids(map: Instance): number
	local geometry = map:FindFirstChild("Geometry")
	local count = 0
	if geometry then
		for _, part in geometry:GetChildren() do
			if part.Name == "Techo" and part:IsA("BasePart") and part.Transparency >= 1 then
				ShotPassThrough.mark(part)
				count += 1
			end
		end
	end
	return count
end

-- Server and client: shot raycasts with these params pass through blockers.
-- (Left in the default group if the groups have not replicated yet.)
function ShotPassThrough.apply(params: RaycastParams): RaycastParams
	if registered(ShotPassThrough.SHOT_GROUP) then
		params.CollisionGroup = ShotPassThrough.SHOT_GROUP
	end
	return params
end

return table.freeze(ShotPassThrough)
