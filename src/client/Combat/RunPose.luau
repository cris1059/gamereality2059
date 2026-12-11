--!strict

-- Running for every player's character (local and remote: the root's
-- velocity replicates, so everyone sees the same stride with no extra
-- network data). The gait itself is shared/Combat/RunGait:
--   * driven by the speed: the cadence rises with it and the planted foot
--     slides back exactly as fast as the body moves, so it never skates;
--   * legs by two-bone IK (LimbIK) onto the floor under them (one raycast per
--     foot: steps and slopes work), knees driving forward, heels kicking up;
--   * hips tipped forward, sinking over the planted foot and rising in
--     flight, turning and rolling with the stride;
--   * without a weapon, the upper body turns against the hips, the head stays
--     level and the arms swing bent in time with the legs;
--   * seen from outside, a soldier's hunch (RunGait.hunch): hips lower, pelvis
--     and chest forward, head up (ShooterAnimation bends the armed chest).
-- It blends over Roblox's walk / run animation from RunGait.GAIT.start
-- (17 studs/s) to .full (22), and only on the ground (Running states), never
-- crouched or sliding. Below that the walk animation (Animate) is untouched.
-- ShooterAnimation poses armed characters and calls RunPose.update / apply
-- itself (between its crouch and its upper body); when it is not enabled
-- (free roam without the shooter mode) RunPose.start runs its own loop.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local RunGait = require(root.Combat.RunGait)
local LimbIK = require(script.Parent.LimbIK)
local AirPose = require(script.Parent.AirPose)

local GAIT = RunGait.GAIT
local RunPose = {}

export type Track = {
	phase: number, -- 0..1 through the gait cycle
	weight: number, -- eased 0..1 share of the run
	travel: Vector3, -- eased direction of travel (flat unit)
	yaw: number, -- the hips' turn towards the travel (radians)
	share: number, -- share of the cycle each foot is planted (last apply)
	params: RaycastParams?,
	-- The soldier's hunch in motion (RunGait.spring: value, velocity):
	depth: number, -- 0..1 into the hunch (eases in with a small dip)
	depthVelocity: number,
	lean: number, -- degrees forward speeding up / back braking
	leanVelocity: number,
	roll: number, -- degrees into the turn (+ left)
	rollVelocity: number,
	lastSpeed: number,
	acceleration: number, -- smoothed studs/s² along the travel
	turnRate: number, -- smoothed rad/s (+ turning left)
}

type Joint = Motor6D | AnimationConstraint

local JOINTS = table.freeze({
	Root = "LowerTorso",
	Waist = "UpperTorso",
	Neck = "Head",
	RightShoulder = "RightUpperArm",
	LeftShoulder = "LeftUpperArm",
	RightElbow = "RightLowerArm",
	LeftElbow = "LeftLowerArm",
	RightHip = "RightUpperLeg",
	LeftHip = "LeftUpperLeg",
	RightKnee = "RightLowerLeg",
	LeftKnee = "LeftLowerLeg",
	RightAnkle = "RightFoot",
	LeftAnkle = "LeftFoot",
})
local RUNNING = table.freeze({
	[Enum.HumanoidStateType.Running] = true,
	[Enum.HumanoidStateType.RunningNoPhysics] = true,
})
local MAX_YAW = math.rad(30) -- the hips turn towards the travel up to this far
local FLOOR_PROBE = 4

function RunPose.newTrack(): Track
	return {
		phase = 0, weight = 0, travel = Vector3.new(0, 0, -1), yaw = 0, share = 0.25, params = nil,
		depth = 0, depthVelocity = 0, lean = 0, leanVelocity = 0, roll = 0, rollVelocity = 0,
		lastSpeed = 0, acceleration = 0, turnRate = 0,
	}
end

-- The track posing each character (ShooterAnimation's or the own loop's),
-- for whatever keeps time with the stride (the camera shake).
local tracks: { [Model]: Track } = setmetatable({}, { __mode = "k" }) :: any

function RunPose.register(character: Model, track: Track)
	tracks[character] = track
end

function RunPose.trackOf(character: Model): Track?
	return tracks[character]
end

local function ease(rate: number, deltaTime: number): number
	return 1 - math.exp(-rate * deltaTime)
end

local function wrap(angle: number): number
	return (angle + math.pi) % (2 * math.pi) - math.pi
end

local function flatSpeed(rootPart: BasePart): (number, Vector3)
	local velocity = rootPart.AssemblyLinearVelocity
	local flat = Vector3.new(velocity.X, 0, velocity.Z)
	return flat.Magnitude, flat
end

-- Follows the root's motion every frame. `blocked`: crouching or sliding.
function RunPose.update(track: Track, rootPart: BasePart, humanoid: Humanoid?, blocked: boolean, deltaTime: number)
	local speed, flat = flatSpeed(rootPart)
	local grounded = humanoid ~= nil and RUNNING[humanoid:GetState()] == true
	local target = if blocked or not grounded then 0 else RunGait.weight(speed)
	track.weight += (target - track.weight) * ease(10, deltaTime)
	local dt = math.max(deltaTime, 1e-3)
	local accelerationNow = math.clamp((speed - track.lastSpeed) / dt, -80, 80)
	track.lastSpeed = speed
	track.acceleration += (accelerationNow - track.acceleration) * ease(6, deltaTime)
	local turnNow = 0
	if speed > 0.6 then
		local direction = flat.Unit
		local before = track.travel
		local travel = track.travel + (direction - track.travel) * ease(14, deltaTime)
		track.travel = if travel.Magnitude > 1e-3 then travel.Unit else direction
		-- Signed turn of the travel this frame (+ left, seen from above).
		local cross = before.Z * track.travel.X - before.X * track.travel.Z
		turnNow = math.clamp(math.asin(math.clamp(cross, -1, 1)) / dt, -6, 6)
		track.phase = (track.phase + RunGait.cadence(speed) * deltaTime) % 1
		local look = rootPart.CFrame.LookVector
		local relative = wrap(math.atan2(-direction.X, -direction.Z) - math.atan2(-look.X, -look.Z))
		if math.abs(relative) > math.rad(110) then
			relative = wrap(relative - math.pi)
		end
		track.yaw += (math.clamp(relative, -MAX_YAW, MAX_YAW) - track.yaw) * ease(8, deltaTime)
	else
		track.yaw += (0 - track.yaw) * ease(5, deltaTime)
	end
	track.turnRate += (turnNow - track.turnRate) * ease(8, deltaTime)
	-- The hunch springs in / out with the run and sways with speed and turns.
	local leanTarget, rollTarget = RunGait.sway(track.acceleration, track.turnRate, track.weight)
	track.depth, track.depthVelocity = RunGait.spring(track.depth, track.depthVelocity, track.weight, deltaTime)
	track.lean, track.leanVelocity = RunGait.spring(track.lean, track.leanVelocity, leanTarget, deltaTime)
	track.roll, track.rollVelocity = RunGait.spring(track.roll, track.rollVelocity, rollTarget, deltaTime)
end

-- The hunch this frame, `share` (0..1, 0 in first person) of it: studs the
-- hips sink, degrees they tip forward, degrees the chest bends over them
-- (+ forward) and degrees the body rolls into a turn (+ left).
function RunPose.hunchPose(track: Track, share: number): (number, number, number, number)
	if share < 0.001 then
		return 0, 0, 0, 0
	end
	local depth = math.max(track.depth, 0) * share
	local drop, hips, chest = RunGait.hunch(depth)
	local bob = RunGait.chestBob(track.phase, track.share) * math.clamp(track.depth, 0, 1) * share
	local lean = track.lean * share
	local sway = RunGait.chestSway(track.phase, track.share) * math.clamp(track.depth, 0, 1) * share
	return drop, hips + lean * 0.4, chest + bob + lean * 0.6, track.roll * share + sway
end

local function floorBelow(track: Track, character: Model, point: Vector3, fallback: number): number
	local params = track.params
	if not params then
		params = RaycastParams.new()
		params.FilterType = Enum.RaycastFilterType.Exclude
		params.FilterDescendantsInstances = { character }
		params.IgnoreWater = true
		track.params = params
	end
	local hit = Workspace:Raycast(point + Vector3.new(0, 0.6, 0), Vector3.new(0, -(FLOOR_PROBE + 0.6), 0), params)
	return if hit then hit.Position.Y else fallback
end

local function blend(joint: Joint?, transform: CFrame, weight: number)
	if joint then
		joint.Transform = joint.Transform:Lerp(transform, weight)
	end
end

local function rad(degrees: number): number
	return math.rad(degrees)
end

-- Poses the run, `amount` (0..1) of the way in. Legs and hips always;
-- `upper` (0..1): how much of the torso, head and arm swing (no weapon);
-- `hunch` (0..1): the soldier's hunch (RunGait.hunch), 0 in first person.
function RunPose.apply(track: Track, character: Model, joints: { [string]: Joint }, rootPart: BasePart, humanoid: Humanoid, amount: number, upper: number, hunch: number)
	if amount < 0.01 then
		return
	end
	local rootJoint = joints.Root
	local legs = {
		{ hip = joints.LeftHip, knee = joints.LeftKnee, ankle = joints.LeftAnkle, side = -1, offset = 0 },
		{ hip = joints.RightHip, knee = joints.RightKnee, ankle = joints.RightAnkle, side = 1, offset = 0.5 },
	}
	if not rootJoint then
		return
	end
	for _, leg in legs do
		if not leg.hip or not leg.knee or not leg.ankle then
			return
		end
	end
	local speed = flatSpeed(rootPart)
	local floorRest = rootPart.Position.Y - rootPart.Size.Y / 2 - humanoid.HipHeight

	-- How far the foot can be ahead of / behind the hip on the floor (leg
	-- length against the hip's height, a little compressed), so the stance
	-- never asks the leg for more than it has.
	local left = legs[1]
	local hipJoint, kneeJoint, ankleJoint = left.hip :: Joint, left.knee :: Joint, left.ankle :: Joint
	local legLength = (kneeJoint.C0.Position - hipJoint.C1.Position).Magnitude + (ankleJoint.C0.Position - kneeJoint.C1.Position).Magnitude
	local restHips = LimbIK.childFrame(rootPart.CFrame, rootJoint, CFrame.identity)
	local footPart = ankleJoint.Parent
	local ankleHeight = ankleJoint.C1.Position.Y + (if footPart and footPart:IsA("BasePart") then footPart.Size.Y / 2 else 0.15)
	local drop, hunchHips, hunchChest, hunchRoll = RunPose.hunchPose(track, hunch)
	local hipHeight = (restHips * hipJoint.C0).Position.Y - (floorRest + ankleHeight) - GAIT.compression * 0.5 - drop
	local reach = legLength * GAIT.reach
	local halfReach = math.sqrt(math.max(reach * reach - hipHeight * hipHeight, 0.04))
	local share, half = RunGait.stance(speed, halfReach)
	track.share = share

	-- Hips: towards the travel, tipped forward, sinking / rising, turning and
	-- rolling with the stride.
	local height, yawDegrees, rollDegrees = RunGait.hips(track.phase, share)
	-- (plus the hunch: lower, tipped further, leaning into turns)
	local lean = RunGait.lean(speed) + hunchHips
	local hips = CFrame.new(0, height - drop, 0) * CFrame.Angles(0, track.yaw + rad(yawDegrees), 0) * CFrame.Angles(-rad(lean), 0, rad(rollDegrees + hunchRoll * 0.5))
	blend(rootJoint, hips, amount)
	local lowerTorso = LimbIK.childFrame(rootPart.CFrame, rootJoint, rootJoint.Transform)

	-- Legs along the travel, feet flat to the legs' heading.
	local facing = rootPart.CFrame * CFrame.Angles(0, track.yaw, 0)
	local forward = Vector3.new(facing.LookVector.X, 0, facing.LookVector.Z)
	forward = if forward.Magnitude > 1e-3 then forward.Unit else Vector3.new(0, 0, -1)
	local right = forward:Cross(Vector3.yAxis)
	local travel = track.travel
	local kick = GAIT.heelKick * legLength
	for _, leg in legs do
		local hip, knee, ankle = leg.hip :: Joint, leg.knee :: Joint, leg.ankle :: Joint
		local hipPoint = (lowerTorso * hip.C0).Position
		local foot = ankle.Parent
		local along, lift, pitch = RunGait.footStep((track.phase + leg.offset) % 1, share, half, kick)
		local flatHip = Vector3.new(hipPoint.X, 0, hipPoint.Z)
		local target = flatHip + right * (leg.side * GAIT.width) + travel * along
		local floorY = floorBelow(track, character, Vector3.new(target.X, hipPoint.Y, target.Z), floorRest)
		-- A rising heel turns the foot about its toes (they stay on the floor).
		local halfLength = if foot and foot:IsA("BasePart") then foot.Size.Z / 2 else 0.5
		local heelRaise = if pitch < 0 and lift <= 0 then halfLength * math.sin(rad(-pitch)) else 0
		local anklePoint = Vector3.new(target.X, floorY + ankleHeight + lift + heelRaise, target.Z)
		local footFrame = CFrame.new(anklePoint) * CFrame.lookAt(Vector3.zero, forward) * CFrame.Angles(rad(pitch), 0, 0) * ankle.C1:Inverse()
		local pole = forward + right * (leg.side * 0.08)
		local hipT, kneeT, ankleT = LimbIK.solve(lowerTorso, hip, knee, ankle, anklePoint, pole, footFrame, 0)
		blend(hip, hipT, amount)
		blend(knee, kneeT, amount)
		blend(ankle, ankleT, amount)
	end

	-- Upper body without a weapon: the chest turns against the hips, leans a
	-- little more; the head keeps level and to the front; arms swing bent.
	local upperAmount = amount * upper
	if upperAmount < 0.01 then
		return
	end
	local torsoYaw = -yawDegrees * GAIT.torsoCounter
	-- Hunched, the chest bends over the hips and bobs with the stride; the
	-- neck takes the bend back (eyes ahead) and most of the bob (steady head).
	local chest = GAIT.torsoLean + hunchChest
	local bob = RunGait.chestBob(track.phase, share) * math.clamp(track.depth, 0, 1) * hunch
	local headBack = 0.8 + (GAIT.hunchHead - 0.8) * math.clamp(hunch, 0, 1)
	local neckPitch = (lean + chest - bob) * headBack + bob * GAIT.headSteady
	blend(joints.Waist, CFrame.Angles(-rad(chest), rad(torsoYaw), -rad(rollDegrees) + rad(hunchRoll * 0.5)), upperAmount)
	blend(joints.Neck, CFrame.Angles(rad(neckPitch), -rad(torsoYaw + yawDegrees), -rad(hunchRoll * 0.6)), upperAmount)
	for _, arm in { { shoulder = joints.RightShoulder, elbow = joints.RightElbow, side = 1 }, { shoulder = joints.LeftShoulder, elbow = joints.LeftElbow, side = -1 } } do
		local swing, bend = RunGait.arm(track.phase, arm.side)
		-- Forward swing comes across the body a little, back swing opens out.
		local across = rad(6) * arm.side * math.max(swing, 0) / GAIT.armSwing
		blend(arm.shoulder, CFrame.Angles(rad(swing), 0, across), upperAmount)
		blend(arm.elbow, CFrame.Angles(rad(bend), 0, 0), upperAmount)
	end
end

-- ------------------------------------------------------------ own loop --
-- Characters that ShooterAnimation is not posing (it calls the functions
-- above itself while enabled).

local external = 0
local states: { [Model]: { track: Track, air: AirPose.Track, joints: { [string]: Joint } } } = {}
local connection: RBXScriptConnection? = nil

-- ShooterAnimation:Enable / :Disable.
function RunPose.setExternal(active: boolean)
	external = math.max(0, external + (if active then 1 else -1))
	if active then
		table.clear(states)
	end
end

local function stateFor(character: Model)
	local state = states[character]
	if state then
		return state
	end
	local joints = {}
	for jointName, partName in JOINTS do
		local part = character:FindFirstChild(partName)
		local motor = part and part:FindFirstChild(jointName)
		if motor and (motor:IsA("Motor6D") or motor:IsA("AnimationConstraint")) then
			joints[jointName] = motor
		end
	end
	state = { track = RunPose.newTrack(), air = AirPose.newTrack(), joints = joints }
	states[character] = state
	character.Destroying:Once(function()
		states[character] = nil
	end)
	return state
end

-- 0 while the local player's camera is in their own head (first person), else 1.
local function hunchFor(character: Model): number
	if character ~= Players.LocalPlayer.Character then
		return 1
	end
	local camera = Workspace.CurrentCamera
	local head = character:FindFirstChild("Head")
	if camera and head and head:IsA("BasePart") and (camera.CFrame.Position - head.Position).Magnitude < 1.5 then
		return 0
	end
	return 1
end

function RunPose.start()
	if connection then
		return
	end
	-- PreSimulation: after the Animator has written this frame's poses.
	connection = RunService.PreSimulation:Connect(function(deltaTime: number)
		if external > 0 then
			return
		end
		debug.profilebegin("R2059 RunPose")
		for _, player in Players:GetPlayers() do
			local character = player.Character
			local rootPart = character and character:FindFirstChild("HumanoidRootPart")
			local humanoid = character and character:FindFirstChildOfClass("Humanoid")
			if character and rootPart and rootPart:IsA("BasePart") and humanoid and humanoid.RigType == Enum.HumanoidRigType.R15 then
				local state = stateFor(character)
				RunPose.register(character, state.track)
				local blocked = character:GetAttribute("Crouching") == true or character:GetAttribute("Sliding") == true
				RunPose.update(state.track, rootPart, humanoid, blocked, deltaTime)
				RunPose.apply(state.track, character, state.joints, rootPart, humanoid, state.track.weight, 1, hunchFor(character))
				-- Landings and the double-jump flip (AirPose).
				AirPose.update(state.air, character, rootPart, humanoid)
				AirPose.apply(state.air, state.joints, rootPart, if blocked then 0 else 1, hunchFor(character))
			end
		end
		debug.profileend()
	end)
end

function RunPose.stop()
	if connection then
		connection:Disconnect()
		connection = nil
	end
	table.clear(states)
end

return RunPose
