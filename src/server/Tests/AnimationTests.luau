--!strict

-- Animation: landings and the double-jump flip (shared/Combat/AirGait, played
-- by client/Combat/AirPose), the locomotion graph's parameters
-- (AnimationConfig.LocomotionGraph, shared/Combat/LocomotionParams) and the
-- one-shot clips (AnimationConfig.Clips, client/Combat/ClipPlayer).

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")
local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local AirGait = require(root.Combat.AirGait)
local LocomotionParams = require(root.Combat.LocomotionParams)
local AnimationConfig = require(root.Config.AnimationConfig)
local RunGait = require(root.Combat.RunGait)

local AnimationTests = {}

local function expect(condition: boolean, message: string)
	if not condition then
		error("Animation test failed: " .. message, 2)
	end
end

function AnimationTests.run(): { passed: number, total: number }
	local AIR = AirGait.AIR
	local passed = 0
	local jump = math.sqrt(2 * Workspace.Gravity * 7.2) -- default JumpHeight

	-- 1. Landings: a step down shows nothing, a fall back from a jump a
	-- little, a double-jump drop more; never past the deepest.
	expect(AirGait.landing(10) == 0 and AirGait.landing(AIR.landMinFall - 1) == 0, "small drops must not dip")
	local single, double = AirGait.landing(jump), AirGait.landing(jump * 1.45)
	expect(single > 0 and double > single, string.format("jump %.2f < double %.2f", single, double))
	expect(AirGait.landing(500) == 1, "deepest landing is 1")
	passed += 1

	-- 2. The dip: 0 on touchdown, full at landDown, back to 0 when it ends, never past 1.
	expect(AirGait.absorb(0) == 0 and math.abs(AirGait.absorb(AIR.landDown) - 1) < 1e-6, "dip down")
	expect(AirGait.absorb(AIR.landDown + AIR.landUp) == 0 and AirGait.absorb(-0.1) == 0, "dip ends")
	local last = 1
	for t = AIR.landDown, AIR.landDown + AIR.landUp, 0.02 do
		local d = AirGait.absorb(t)
		expect(d <= last + 1e-6 and d >= 0 and d <= 1, "dip rises monotonically back up")
		last = d
	end
	passed += 1

	-- 3. The flip: a whole turn, always forward, upright at both ends, tucked in the middle.
	local turn0, tuck0 = AirGait.flip(0)
	expect(turn0 == 0 and tuck0 == 0, "flip starts upright")
	local prev = 0
	for t = 0, AIR.flipTime - 0.01, 0.01 do
		local a = AirGait.flip(t)
		expect(a >= prev - 1e-6, "flip turns one way")
		prev = a
	end
	expect(prev > 2 * math.pi - 0.05, string.format("flip reaches a whole turn (%.2f)", prev))
	local mid, tuck = AirGait.flip(AIR.flipTime / 2)
	expect(math.abs(mid - math.pi) < 1e-6 and tuck == 1, "upside down and fully tucked mid-flip")
	expect(select(1, AirGait.flip(AIR.flipTime)) == 0, "flip over")
	passed += 1

	-- 4. Reading the second jump: not from the ground, not gravity, not
	-- landing; yes on a jump's worth of upward speed in mid-air.
	expect(not AirGait.isSecondJump(0, jump, 0, jump), "the first jump (no air time) is not a second")
	expect(not AirGait.isSecondJump(-10, -13, 0.4, jump), "falling is not a jump")
	expect(not AirGait.isSecondJump(-30, 0, 0.4, jump), "touching down (vy to 0) is not a jump")
	expect(AirGait.isSecondJump(-20, jump * 0.9, 0.4, jump), "a double jump falling")
	expect(AirGait.isSecondJump(5, jump * 0.9, 0.3, jump), "a double jump rising")
	expect(not AirGait.isSecondJump(-20, jump, 0.4, 0), "no jump speed (jumping off), no flip")
	passed += 1

	-- 5. Locomotion graph config: Roblox's limits (≤16 number / boolean
	-- parameters, names ≤50 chars), the id empty or an asset id.
	local GRAPH = AnimationConfig.LocomotionGraph
	local count = 0
	for name, kind in GRAPH.parameters do
		count += 1
		expect(#name <= 50 and string.match(name, "^%a%w*$") ~= nil, "parameter name " .. name)
		expect(kind == "number" or kind == "boolean", name .. " must be number or boolean")
	end
	expect(count >= 1 and count <= 16, "1..16 parameters, got " .. count)
	expect(GRAPH.assetId == "" or string.match(GRAPH.assetId, "^rbxassetid://%d+$") ~= nil, "graph id empty or rbxassetid://<n>")
	passed += 1

	-- 6. Parameters: exactly the declared ones with their types; speeds
	-- split along / across the facing; sprint only running on the floor.
	local params = LocomotionParams.compute({
		velocity = Vector3.new(0, -3, -20),
		facing = CFrame.lookAt(Vector3.zero, Vector3.new(0, 0, -1)),
		grounded = true, crouching = false, sliding = false, aiming = true, armed = true,
	})
	for name, kind in GRAPH.parameters do
		expect(typeof(params[name]) == kind, name .. " is a " .. kind)
	end
	for name in params do
		expect(GRAPH.parameters[name] ~= nil, name .. " is not declared")
	end
	expect(params.Speed == 20 and params.ForwardSpeed == 20 and params.StrafeSpeed == 0 and params.VerticalSpeed == -3, "forward run")
	expect(params.Sprinting == true and params.Aiming == true, "20 studs/s on the floor is a sprint")
	local side = LocomotionParams.compute({
		velocity = Vector3.new(10.2, 0, 0),
		facing = CFrame.lookAt(Vector3.zero, Vector3.new(0, 0, -1)),
		grounded = false, crouching = false, sliding = false, aiming = false, armed = false,
	})
	expect(side.StrafeSpeed == 10 and side.ForwardSpeed == 0, "strafe right, rounded to speedStep")
	expect(side.Sprinting == false, "no sprint in the air")
	local crouched = LocomotionParams.compute({
		velocity = Vector3.new(0, 0, -(RunGait.GAIT.start + 2)),
		facing = CFrame.identity, grounded = true, crouching = true, sliding = false, aiming = false, armed = false,
	})
	expect(crouched.Sprinting == false, "no sprint crouched")
	passed += 1

	-- 7. Clips: asset ids, a length, fades shorter than it.
	for name, clip in AnimationConfig.Clips do
		expect(string.match(clip.id, "^rbxassetid://%d+$") ~= nil, name .. " id")
		expect(clip.length > clip.fadeIn + clip.fadeOut and clip.fadeIn >= 0 and clip.fadeOut >= 0, name .. " timing")
		expect(typeof(clip.priority) == "EnumItem", name .. " priority")
	end
	expect(AnimationConfig.Clips.Victory ~= nil, "a victory clip")
	passed += 1

	return { passed = passed, total = 7 }
end

return AnimationTests
