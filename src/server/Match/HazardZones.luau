--!strict

-- Kill volumes of the placed match maps (ArenaRulesConfig.Hazards, demo of El
-- Aliviadero · DESBORDE): a map whose model has Hazards = true keeps invisible,
-- non-colliding boxes in its Hazards folder (built from its data). A living
-- character whose root enters one dies at once. It is checked by position a few
-- times a second (not Touched: cheap, and nothing to fake from the client).
-- Kill credit: MatchService reads the victim's LastAttacker; it is kept only if
-- that hit came within creditWindow seconds (CombatService stamps
-- LastAttackedAt), so a fall long after a fight is no one's kill.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local ArenaRules = require(ReplicatedStorage:WaitForChild("CyberpunkOnline").Config.ArenaRulesConfig)
local RULE = ArenaRules.Hazards

local HazardZones = {}
HazardZones.__index = HazardZones

-- Whether `position` is inside the box `part`.
function HazardZones.inside(part: BasePart, position: Vector3): boolean
	local p = part.CFrame:PointToObjectSpace(position)
	local half = part.Size / 2
	return math.abs(p.X) <= half.X and math.abs(p.Y) <= half.Y and math.abs(p.Z) <= half.Z
end

-- Every kill volume of the placed maps that use them.
function HazardZones.volumes(): { BasePart }
	local list = {}
	local matches = Workspace:FindFirstChild("Matches")
	if not matches then
		return list
	end
	for _, map in matches:GetChildren() do
		if map:GetAttribute(RULE.attribute) == true then
			local folder = map:FindFirstChild(RULE.folder)
			if folder then
				for _, part in folder:GetChildren() do
					if part:IsA("BasePart") then
						table.insert(list, part)
					end
				end
			end
		end
	end
	return list
end

-- Kills `humanoid` as a fall: the last attacker keeps the credit only within creditWindow.
function HazardZones.kill(humanoid: Humanoid, now: number)
	local at = humanoid:GetAttribute("LastAttackedAt")
	if type(at) ~= "number" or now - at > RULE.creditWindow then
		humanoid:SetAttribute("LastAttacker", nil)
	end
	humanoid:SetAttribute("DiedBy", "caida")
	humanoid.Health = 0
end

function HazardZones.new()
	return setmetatable({ _connection = nil :: RBXScriptConnection?, _elapsed = 0 }, HazardZones)
end

function HazardZones:Step()
	local volumes = HazardZones.volumes()
	if #volumes == 0 then
		return
	end
	local now = Workspace:GetServerTimeNow()
	for _, player in Players:GetPlayers() do
		local character = player.Character
		local humanoid = character and character:FindFirstChildOfClass("Humanoid")
		local root = character and character:FindFirstChild("HumanoidRootPart")
		if not humanoid or not root or not root:IsA("BasePart") or humanoid.Health <= 0 then
			continue
		end
		for _, volume in volumes do
			if HazardZones.inside(volume, root.Position) then
				HazardZones.kill(humanoid, now)
				break
			end
		end
	end
end

function HazardZones:Start()
	if self._connection then
		return
	end
	local period = 1 / RULE.checkHz
	self._connection = RunService.Heartbeat:Connect(function(deltaTime: number)
		self._elapsed += deltaTime
		if self._elapsed < period then
			return
		end
		self._elapsed = 0
		self:Step()
	end)
end

function HazardZones:Stop()
	if self._connection then
		self._connection:Disconnect()
		self._connection = nil
	end
end

return HazardZones
