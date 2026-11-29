--!strict

-- Class abilities of the local player in the shooter mode (AbilityConfig):
-- binds each slot's key (slot 1: X / RB), asks the server (AbilityUse) and
-- plays the cast at once (InjectAnimation predicts it; the server's
-- attributes confirm it and drive the effect). The HUD's ability bar shows
-- the class's slots and the server's cooldown (Player Ability<slot>ReadyAt).

local ContextActionService = game:GetService("ContextActionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local AbilityConfig = require(root.Config.AbilityConfig)
local RemoteNames = require(root.Network.RemoteNames)
local InjectAnimation = require(script.Parent.InjectAnimation)
local CombatHUD = require(script.Parent.Parent.HUD.CombatHUD)

local AbilityController = {}
AbilityController.__index = AbilityController

local ACTION = "Reality2059Ability"

function AbilityController.new()
	return setmetatable({
		_abilities = {} :: { [number]: any },
		_remote = nil :: RemoteEvent?,
		_connection = nil :: RBXScriptConnection?,
		_enabled = false,
	}, AbilityController)
end

local function readyAt(slot: number): number
	local value = Players.LocalPlayer:GetAttribute("Ability" .. slot .. "ReadyAt")
	return if type(value) == "number" then value else 0
end

-- Locally obvious refusals (the server checks again).
local function canCast(character: Model?): boolean
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if not character or not humanoid or humanoid.Health <= 0 then
		return false
	end
	for _, child in character:GetChildren() do
		if child:IsA("Tool") and child:GetAttribute("Reloading") == true then
			return false
		end
	end
	return true
end

function AbilityController:_use(slot: number)
	local ability = self._abilities[slot]
	local remote = self._remote
	local character = Players.LocalPlayer.Character
	if not ability or not remote or not character or not canCast(character) then
		return
	end
	if Workspace:GetServerTimeNow() < readyAt(slot) then
		return
	end
	-- One cast at a time (also covers a double press before the server answers).
	if InjectAnimation.progress(character, Workspace:GetServerTimeNow()) then
		return
	end
	remote:FireServer(ability.id)
	InjectAnimation.predict(character)
	CombatHUD.get():AbilityUsed(slot)
end

-- Shooter mode with this class (CharacterCatalog class id).
function AbilityController:Enable(classId: string?)
	self:Disable()
	self._abilities = AbilityConfig.forClass(classId)
	local list, keys = {}, {}
	for slot, ability in self._abilities do
		local keySet = AbilityConfig.Slots[slot]
		if keySet then
			list[slot] = { key = keySet.label, name = ability.name, icon = ability.icon }
			table.insert(keys, keySet.keyboard)
			table.insert(keys, keySet.gamepad)
		end
	end
	CombatHUD.get():SetAbilities(list, nil)
	if #keys == 0 then
		return
	end
	self._enabled = true
	task.spawn(function()
		local remotes = root:WaitForChild("Runtime"):WaitForChild(RemoteNames.Folder)
		local remote = remotes:WaitForChild(RemoteNames.AbilityUse, 30)
		if remote and remote:IsA("RemoteEvent") then
			self._remote = remote
		end
	end)
	ContextActionService:BindAction(ACTION, function(_, state, input)
		if state ~= Enum.UserInputState.Begin then
			return Enum.ContextActionResult.Pass
		end
		for slot, keySet in AbilityConfig.Slots do
			if input.KeyCode == keySet.keyboard or input.KeyCode == keySet.gamepad then
				self:_use(slot)
				return Enum.ContextActionResult.Sink
			end
		end
		return Enum.ContextActionResult.Pass
	end, false, table.unpack(keys))
	self._connection = RunService.Heartbeat:Connect(function()
		local now = Workspace:GetServerTimeNow()
		local hud = CombatHUD.get()
		for slot, ability in self._abilities do
			hud:SetAbilityCooldown(slot, math.max(readyAt(slot) - now, 0), ability.cooldown)
		end
	end)
end

function AbilityController:Disable()
	if self._enabled then
		ContextActionService:UnbindAction(ACTION)
	end
	self._enabled = false
	if self._connection then
		self._connection:Disconnect()
		self._connection = nil
	end
	table.clear(self._abilities)
	CombatHUD.get():SetAbilities({}, nil)
end

function AbilityController:Destroy()
	self:Disable()
end

return AbilityController
