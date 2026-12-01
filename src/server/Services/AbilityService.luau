--!strict

-- Class abilities (shared/Config/AbilityConfig). The client only asks
-- (AbilityUse: abilityId); the server checks the class (the character's
-- ClassId attribute, set by AvatarService), that the character is alive and
-- inside a shooter map, that the slot is off cooldown and the left hand is
-- free (not mid-reload), then publishes the cast as server-time attributes:
--   Player    Ability<slot>ReadyAt
--   Character <attribute>At / <attribute>Until
-- Cooldowns belong to the player (a respawn does not reset them).

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local RemoteNames = require(root.Network.RemoteNames)
local AbilityConfig = require(root.Config.AbilityConfig)
local RateLimiter = require(script.Parent.RateLimiter)

local AbilityService = {}
AbilityService.__index = AbilityService

-- Map folders whose models have Bounds/PlayArea (MatchService, Blockout).
local MAP_FOLDERS = { "Matches", "MapWorkshop" }

export type Request = {
	abilityId: any,
	classId: any,
	alive: boolean,
	inMap: boolean,
	reloading: boolean,
	readyAt: number?,
	now: number,
}

-- Pure check of one use; returns the ability or nil and why.
function AbilityService.check(request: Request): (any?, string?)
	if type(request.abilityId) ~= "string" then
		return nil, "bad id"
	end
	local ability = AbilityConfig.Abilities[request.abilityId]
	if not ability then
		return nil, "unknown ability"
	end
	if request.classId ~= ability.classId then
		return nil, "wrong class"
	end
	if not request.alive then
		return nil, "dead"
	end
	if not request.inMap then
		return nil, "not in a shooter map"
	end
	if request.reloading then
		return nil, "reloading"
	end
	if request.readyAt and request.now < request.readyAt then
		return nil, "cooldown"
	end
	return ability, nil
end

local function remote(folder: Instance, className: string, name: string): any
	local existing = folder:FindFirstChild(name)
	if existing then
		return existing
	end
	local created = Instance.new(className)
	created.Name = name
	created.Parent = folder
	return created
end

local function inShooterMap(position: Vector3): boolean
	for _, folderName in MAP_FOLDERS do
		local folder = Workspace:FindFirstChild(folderName)
		for _, model in if folder then folder:GetChildren() else {} do
			local bounds = model:FindFirstChild("Bounds")
			local area = bounds and bounds:FindFirstChild("PlayArea")
			if area and area:IsA("BasePart") then
				local relative = area.CFrame:PointToObjectSpace(position)
				local half = area.Size / 2
				-- Height is generous: jumps and upper floors stay inside.
				if math.abs(relative.X) <= half.X and math.abs(relative.Z) <= half.Z and math.abs(relative.Y) <= half.Y + 60 then
					return true
				end
			end
		end
	end
	return false
end

local function reloading(character: Model): boolean
	for _, child in character:GetChildren() do
		if child:IsA("Tool") and child:GetAttribute("Reloading") == true then
			return true
		end
	end
	return false
end

function AbilityService.new(runtime: Folder)
	local remotes = runtime:WaitForChild(RemoteNames.Folder)
	return setmetatable({
		_use = remote(remotes, "RemoteEvent", RemoteNames.AbilityUse) :: RemoteEvent,
		_limiter = RateLimiter.new(8, 1),
		_readyAt = {} :: { [Player]: { [string]: number } },
	}, AbilityService)
end

function AbilityService:_onUse(player: Player, abilityId: any)
	if not self._limiter:Allow(player.UserId) then
		return
	end
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local rootPart = character and character:FindFirstChild("HumanoidRootPart")
	if not character or not humanoid or not rootPart or not rootPart:IsA("BasePart") then
		return
	end
	local now = Workspace:GetServerTimeNow()
	local readyAt = self._readyAt[player]
	-- Admin bar: SIN COOLDOWNS (AdminService sets it, server-side only).
	local noCooldown = player:GetAttribute("AdminNoCooldown") == true
	local ability = AbilityService.check({
		abilityId = abilityId,
		classId = character:GetAttribute("ClassId"),
		alive = humanoid.Health > 0,
		inMap = inShooterMap(rootPart.Position),
		reloading = reloading(character),
		readyAt = if readyAt and not noCooldown and type(abilityId) == "string" then readyAt[abilityId] else nil,
		now = now,
	})
	if not ability then
		return
	end
	if not readyAt then
		readyAt = {}
		self._readyAt[player] = readyAt
	end
	local ready = if noCooldown then now else now + ability.cooldown
	readyAt[ability.id] = ready
	player:SetAttribute("Ability" .. ability.slot .. "ReadyAt", ready)
	character:SetAttribute(ability.attribute .. "At", now)
	character:SetAttribute(ability.attribute .. "Until", now + AbilityConfig.contactDelay(ability) + ability.duration)
end

-- Every running cooldown of the player, finished now (admin bar).
function AbilityService:ResetCooldowns(player: Player)
	self._readyAt[player] = nil
	for slot in AbilityConfig.Slots do
		if player:GetAttribute("Ability" .. slot .. "ReadyAt") ~= nil then
			player:SetAttribute("Ability" .. slot .. "ReadyAt", 0)
		end
	end
end

function AbilityService:Start()
	self._use.OnServerEvent:Connect(function(player: Player, abilityId: any)
		self:_onUse(player, abilityId)
	end)
	Players.PlayerRemoving:Connect(function(player)
		self._readyAt[player] = nil
		self._limiter:Remove(player.UserId)
	end)
end

return AbilityService
