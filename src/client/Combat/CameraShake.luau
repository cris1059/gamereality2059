--!strict

-- Camera shake for the local player, first and third person (the free roam
-- camera rig applies it after placing the camera each frame). The math is
-- shared/Combat/RunShake: running, the view keeps time with this
-- character's stride (RunPose's track); a hard landing jolts it.
-- It moves the camera only in the view plane and rolls it about the view
-- axis: where it looks never changes (aim, facing and shots are untouched),
-- and nothing builds up, as the default camera rebuilds its position and
-- roll every frame.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local RunShake = require(ReplicatedStorage:WaitForChild("CyberpunkOnline").Combat.RunShake)
local RunPose = require(script.Parent.RunPose)

local CameraShake = {}

local clock = 0
local jolt = 0
local fallSpeed = 0
local tracked: Model? = nil

-- This frame's shake: offset (studs, camera space: right, up) and roll
-- (radians). `firstPerson`; `aim` 0..1 into the sights.
function CameraShake.step(deltaTime: number, firstPerson: boolean, aim: number): (Vector3, number)
	clock += deltaTime
	local character = Players.LocalPlayer.Character
	if character ~= tracked then
		tracked = character
		jolt, fallSpeed = 0, 0
	end
	local rootPart = character and character:FindFirstChild("HumanoidRootPart")
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if not character or not rootPart or not rootPart:IsA("BasePart") or not humanoid or humanoid.Health <= 0 then
		return Vector3.zero, 0
	end
	-- Landing: the fastest fall since leaving the ground decides the jolt.
	local falling = humanoid:GetState() == Enum.HumanoidStateType.Freefall
	if falling then
		fallSpeed = math.max(fallSpeed, -rootPart.AssemblyLinearVelocity.Y)
	elseif fallSpeed > 0 then
		jolt = math.max(jolt, RunShake.landing(fallSpeed))
		fallSpeed = 0
	end
	jolt = math.max(jolt - RunShake.SHAKE.landingFade * deltaTime, 0)
	local view = if firstPerson then 1 else 0
	local offset, roll = Vector3.zero, 0
	local track = RunPose.trackOf(character)
	if track then
		offset, roll = RunShake.run(track.phase, track.share, track.weight, clock, view, aim)
	end
	local joltOffset, joltRoll = RunShake.jolt(jolt, clock, view)
	return offset + joltOffset, roll + joltRoll
end

return CameraShake
