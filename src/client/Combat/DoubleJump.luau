--!strict

-- Double jump (demo, ArenaRulesConfig.DoubleJump): a second jump in the air,
-- once per air time, on a NEW jump press (JumpRequest repeats while the key is
-- held, so a press needs a short gap). Only for the classes in
-- ArenaRulesConfig.DoubleJump.classes (the character's ClassId: CORREDOR) and
-- only inside a placed match map whose model has DoubleJump = true
-- (Workspace.Matches/<map>, its Bounds.PlayArea).
-- Uses the Humanoid's own jump (ChangeState(Jumping)), so it works with the
-- current movement stack (sprint, slide, crouch) and on touch / gamepad too.
-- `onJump` (optional) gets the humanoid after each second jump (effects).

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")
local Workspace = game:GetService("Workspace")

local ArenaRules = require(ReplicatedStorage:WaitForChild("CyberpunkOnline").Config.ArenaRulesConfig)
local RULE = ArenaRules.DoubleJump

local AIR = {
	[Enum.HumanoidStateType.Jumping] = true,
	[Enum.HumanoidStateType.Freefall] = true,
}

local DoubleJump = {}
DoubleJump.__index = DoubleJump

export type DoubleJump = typeof(setmetatable(
	{} :: {
		_enabled: boolean,
		_used: boolean,
		_airSince: number?,
		_lastRequest: number,
		_connections: { RBXScriptConnection },
		_stateConnection: RBXScriptConnection?,
		_onJump: ((Humanoid) -> ())?,
	},
	DoubleJump
))

-- Whether a character of class `classId` has the double jump.
function DoubleJump.hasClass(classId: any): boolean
	return type(classId) == "string" and table.find(RULE.classes, classId) ~= nil
end

-- Whether `position` is inside a placed match map that allows the double jump.
function DoubleJump.allowedAt(position: Vector3): boolean
	local matches = Workspace:FindFirstChild("Matches")
	if not matches then
		return false
	end
	for _, map in matches:GetChildren() do
		if map:GetAttribute(RULE.attribute) ~= true then
			continue
		end
		local bounds = map:FindFirstChild("Bounds")
		local area = bounds and bounds:FindFirstChild("PlayArea")
		if area and area:IsA("BasePart") then
			local p = area.CFrame:PointToObjectSpace(position)
			local half = area.Size / 2
			if math.abs(p.X) <= half.X and math.abs(p.Z) <= half.Z and p.Y <= half.Y + 20 and p.Y >= -half.Y - 60 then
				return true
			end
		end
	end
	return false
end

function DoubleJump.new(onJump: ((Humanoid) -> ())?): DoubleJump
	return setmetatable({
		_enabled = false,
		_used = false,
		_airSince = nil :: number?,
		_lastRequest = 0,
		_connections = {},
		_stateConnection = nil :: RBXScriptConnection?,
		_onJump = onJump,
	}, DoubleJump)
end

function DoubleJump._hook(self: DoubleJump, character: Model?)
	if self._stateConnection then
		self._stateConnection:Disconnect()
		self._stateConnection = nil
	end
	self._used = false
	self._airSince = nil
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if not humanoid then
		return
	end
	self._stateConnection = humanoid.StateChanged:Connect(function(_, new)
		if AIR[new] then
			if not self._airSince then
				self._airSince = os.clock()
			end
		else
			-- landed, climbing, swimming, seated, dead...: the next air time gets a new second jump
			self._airSince = nil
			self._used = false
		end
	end)
end

function DoubleJump._request(self: DoubleJump)
	local now = os.clock()
	local fresh = now - self._lastRequest > RULE.pressGap
	self._lastRequest = now
	if not fresh or self._used or not self._airSince or now - self._airSince < RULE.minAirTime then
		return
	end
	local character = Players.LocalPlayer.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local root = character and character:FindFirstChild("HumanoidRootPart")
	if not humanoid or not root or not root:IsA("BasePart") or humanoid.Health <= 0 then
		return
	end
	if not DoubleJump.hasClass((character :: Model):GetAttribute("ClassId")) then
		return
	end
	if not AIR[humanoid:GetState()] or not DoubleJump.allowedAt(root.Position) then
		return
	end
	local speed = if humanoid.UseJumpPower
		then humanoid.JumpPower
		else math.sqrt(2 * Workspace.Gravity * humanoid.JumpHeight)
	if speed <= 0 then
		return -- jumping is switched off (map intro, frozen round)
	end
	self._used = true
	local v = root.AssemblyLinearVelocity
	root.AssemblyLinearVelocity = Vector3.new(v.X, speed * RULE.velocityShare, v.Z)
	humanoid:ChangeState(Enum.HumanoidStateType.Jumping)
	if self._onJump then
		task.spawn(self._onJump, humanoid)
	end
end

function DoubleJump.Enable(self: DoubleJump)
	if self._enabled then
		return
	end
	self._enabled = true
	local player = Players.LocalPlayer
	table.insert(self._connections, UserInputService.JumpRequest:Connect(function()
		self:_request()
	end))
	table.insert(self._connections, player.CharacterAdded:Connect(function(character)
		self:_hook(character)
	end))
	self:_hook(player.Character)
end

function DoubleJump.Disable(self: DoubleJump)
	if not self._enabled then
		return
	end
	self._enabled = false
	for _, connection in self._connections do
		connection:Disconnect()
	end
	table.clear(self._connections)
	self:_hook(nil)
end

return DoubleJump
