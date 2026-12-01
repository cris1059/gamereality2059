--!strict

-- Admin bar, server side (shared/Config/AdminConfig). Marks admins with the
-- IsAdmin player attribute and applies their options:
--   AdminCommand (RemoteEvent): optionId: string, enabled: boolean
-- Each option becomes a player attribute (AdminNoCooldown, AdminSkipIntro)
-- only the server sets; non-admin requests are ignored. Turning
-- noCooldown on also clears the cooldowns already running.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local RemoteNames = require(root.Network.RemoteNames)
local AdminConfig = require(root.Config.AdminConfig)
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
	local attribute = AdminService.parse(optionId, enabled)
	if not attribute then
		return
	end
	player:SetAttribute(attribute, enabled)
	if optionId == "noCooldown" and enabled and self._abilities then
		self._abilities:ResetCooldowns(player)
	end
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
