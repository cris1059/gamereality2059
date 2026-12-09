--!strict

-- Admin bar, server side (shared/Config/AdminConfig). Marks admins with the
-- IsAdmin player attribute and applies their options:
--   AdminCommand (RemoteEvent): optionId: string, enabled: boolean
-- Each option becomes a player attribute (AdminNoCooldown, AdminSkipIntro)
-- only the server sets; non-admin requests are ignored. Turning
-- noCooldown on also clears the cooldowns already running.
-- Actions (AdminConfig.Actions): `storm` plays the map's storm on the copy
-- the admin stands in (MapEventsConfig.AdminAttributes) and answers
-- FireClient("storm", active, message).

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local RemoteNames = require(root.Network.RemoteNames)
local AdminConfig = require(root.Config.AdminConfig)
local MapEventsConfig = require(root.Config.MapEventsConfig)

local MAP_FOLDERS = { "Matches", "MapWorkshop" }
local ADMIN = MapEventsConfig.AdminAttributes
local RateLimiter = require(script.Parent.RateLimiter)

local AdminService = {}
AdminService.__index = AdminService

export type Identity = {
	userId: number,
	creatorType: Enum.CreatorType,
	creatorId: number,
	isStudio: boolean,
	groupRank: number?,
}

-- Pure: is this player an admin.
function AdminService.isAdmin(identity: Identity, config: any?): boolean
	local settings = config or AdminConfig
	if settings.StudioAll and identity.isStudio then
		return true
	end
	if identity.creatorType == Enum.CreatorType.User and identity.creatorId == identity.userId and identity.userId > 0 then
		return true
	end
	if table.find(settings.UserIds, identity.userId) then
		return true
	end
	if settings.GroupId > 0 and identity.groupRank then
		return identity.groupRank >= settings.MinRank
	end
	return false
end

-- Pure: the attribute an AdminCommand sets, or nil if it is malformed.
function AdminService.parse(optionId: any, enabled: any): string?
	if type(optionId) ~= "string" or type(enabled) ~= "boolean" then
		return nil
	end
	return (AdminConfig.Options :: any)[optionId]
end

-- Pure: the MapEventsConfig map a copy's name belongs to ("FrostZero" or
-- "FrostZero_<id>"), or nil if that map has no events.
function AdminService.eventMapOf(copyName: string): string?
	for mapName in MapEventsConfig.Maps :: any do
		if copyName == mapName or string.sub(copyName, 1, #mapName + 1) == mapName .. "_" then
			return mapName
		end
	end
	return nil
end

-- The map copy whose play area holds this position, or nil.
local function copyAt(position: Vector3): Model?
	for _, folderName in MAP_FOLDERS do
		local folder = Workspace:FindFirstChild(folderName)
		for _, model in if folder then folder:GetChildren() else {} do
			local bounds = model:FindFirstChild("Bounds")
			local area = bounds and bounds:FindFirstChild("PlayArea")
			if model:IsA("Model") and area and area:IsA("BasePart") then
				local relative = area.CFrame:PointToObjectSpace(position)
				local half = area.Size / 2
				if math.abs(relative.X) <= half.X and math.abs(relative.Z) <= half.Z and math.abs(relative.Y) <= half.Y + 60 then
					return model
				end
			end
		end
	end
	return nil
end

function AdminService.new(runtime: Folder, abilityService: any)
	local remotes = runtime:WaitForChild(RemoteNames.Folder)
	local remote = remotes:FindFirstChild(RemoteNames.AdminCommand)
	if not remote then
		remote = Instance.new("RemoteEvent")
		remote.Name = RemoteNames.AdminCommand
		remote.Parent = remotes
	end
	return setmetatable({
		_remote = remote :: RemoteEvent,
		_abilities = abilityService,
		_limiter = RateLimiter.new(6, 1),
		-- copy -> token of the admin storm running on it (a stale timer
		-- must not end a newer storm)
		_storms = {} :: { [Model]: number },
		_stormToken = 0,
	}, AdminService)
end

local function identityOf(player: Player): Identity
	local rank: number? = nil
	if AdminConfig.GroupId > 0 then
		local ok, value = pcall(function()
			return player:GetRankInGroup(AdminConfig.GroupId)
		end)
		rank = if ok then value else nil
	end
	return {
		userId = player.UserId,
		creatorType = game.CreatorType,
		creatorId = game.CreatorId,
		isStudio = RunService:IsStudio(),
		groupRank = rank,
	}
end

function AdminService:_onCommand(player: Player, optionId: any, enabled: any)
	if not self._limiter:Allow(player.UserId) or player:GetAttribute("IsAdmin") ~= true then
		return
	end
	if optionId == "storm" and type(enabled) == "boolean" then
		self:_storm(player, enabled)
		return
	end
	local attribute = AdminService.parse(optionId, enabled)
	if not attribute then
		return
	end
	player:SetAttribute(attribute, enabled)
	if optionId == "noCooldown" and enabled and self._abilities then
		self._abilities:ResetCooldowns(player)
	end
end

function AdminService:_reply(player: Player, action: string, active: boolean, message: string)
	if player.Parent then
		self._remote:FireClient(player, action, active, message)
	end
end

local function clearStorm(map: Model)
	map:SetAttribute(ADMIN.Event, nil)
	map:SetAttribute(ADMIN.EndsAt, nil)
end

-- VENTISCA: plays (or stops) the map's storm on the copy the admin is in.
function AdminService:_storm(player: Player, enabled: boolean)
	local character = player.Character
	local rootPart = character and character:FindFirstChild("HumanoidRootPart")
	local map = if rootPart and rootPart:IsA("BasePart") then copyAt(rootPart.Position) else nil
	if not map then
		self:_reply(player, "storm", false, "ENTRA A UN MAPA PARA LA VENTISCA")
		return
	end
	local mapName = AdminService.eventMapOf(map.Name)
	local spec = mapName and MapEventsConfig.adminEvent(mapName)
	if not spec then
		self:_reply(player, "storm", false, "ESTE MAPA NO TIENE VENTISCA")
		return
	end
	if not enabled then
		self._storms[map] = nil
		clearStorm(map)
		self:_reply(player, "storm", false, "VENTISCA DETENIDA")
		return
	end
	local seconds = spec.duration or AdminConfig.StormFallbackSeconds
	self._stormToken += 1
	local token = self._stormToken
	self._storms[map] = token
	map:SetAttribute(ADMIN.EndsAt, Workspace:GetServerTimeNow() + seconds)
	map:SetAttribute(ADMIN.Event, spec.id)
	self:_reply(player, "storm", true, spec.label .. " · " .. seconds .. " s")
	task.delay(seconds, function()
		if self._storms[map] ~= token then
			return
		end
		self._storms[map] = nil
		if map.Parent then
			clearStorm(map)
		end
		self:_reply(player, "storm", false, "VENTISCA TERMINADA")
	end)
end

function AdminService:Start()
	local function mark(player: Player)
		task.spawn(function()
			if AdminService.isAdmin(identityOf(player)) then
				player:SetAttribute("IsAdmin", true)
			end
		end)
	end
	Players.PlayerAdded:Connect(mark)
	for _, player in Players:GetPlayers() do
		mark(player)
	end
	self._remote.OnServerEvent:Connect(function(player: Player, optionId: any, enabled: any)
		self:_onCommand(player, optionId, enabled)
	end)
	Players.PlayerRemoving:Connect(function(player)
		self._limiter:Remove(player.UserId)
	end)
end

return AdminService
