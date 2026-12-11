--!strict

-- The locomotion graph's parameters (AnimationConfig.LocomotionGraph) from
-- the character's movement (pure math), shared by client/Combat/
-- LocomotionGraph and its tests (server/Tests/AnimationTests).

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local AnimationConfig = require(root.Config.AnimationConfig)
local RunGait = require(root.Combat.RunGait)

local GRAPH = AnimationConfig.LocomotionGraph

local LocomotionParams = {}

export type Input = {
	velocity: Vector3,
	facing: CFrame,
	grounded: boolean,
	crouching: boolean,
	sliding: boolean,
	aiming: boolean,
	armed: boolean,
}

local function step(value: number): number
	local s = GRAPH.speedStep
	return math.round(value / s) * s
end

function LocomotionParams.compute(input: Input): { [string]: number | boolean }
	local v = input.velocity
	local flat = Vector3.new(v.X, 0, v.Z)
	local look = Vector3.new(input.facing.LookVector.X, 0, input.facing.LookVector.Z)
	look = if look.Magnitude > 1e-4 then look.Unit else Vector3.new(0, 0, -1)
	local right = look:Cross(Vector3.yAxis)
	local speed = flat.Magnitude
	return {
		Speed = step(speed),
		ForwardSpeed = step(flat:Dot(look)),
		StrafeSpeed = step(flat:Dot(right)),
		VerticalSpeed = step(v.Y),
		Grounded = input.grounded,
		Sprinting = input.grounded and speed >= RunGait.GAIT.start and not input.crouching and not input.sliding,
		Crouching = input.crouching,
		Sliding = input.sliding,
		Aiming = input.aiming,
		Armed = input.armed,
	}
end

return LocomotionParams
