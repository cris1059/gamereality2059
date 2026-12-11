--!strict

-- Landing and the double-jump flip for every player's character (local and
-- remote: the root's velocity and the Humanoid state replicate, so nothing
-- extra goes over the network). The motion is shared/Combat/AirGait:
--   * landing after a real fall, the legs give: the hips sink and tip
--     forward, the feet stay exactly where the animation put them (two-bone
--     IK, LimbIK), the chest folds over and free arms swing on, then it all
--     springs back up;
--   * a CORREDOR's second jump (ArenaRulesConfig.DoubleJump) is a tucked
--     front flip about the hips; not for the local player in first person.
-- ShooterAnimation calls update / apply after its legs (crouch, run, slide);
-- RunPose's own loop does when the shooter mode is off.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local AirGait = require(root.Combat.AirGait)
local LimbIK = require(script.Parent.LimbIK)
local DoubleJump = require(script.Parent.DoubleJump)

local AIR = AirGait.AIR
local AirPose = {}

type Joint = Motor6D | AnimationConstraint

export type Track = {
	airSince: number?, -- os.clock() of leaving the ground (nil on it)
	fall: number, -- fastest fall (studs/s) since then (or since the second jump)
	lastVy: number, -- last frame's upward velocity
	landStart: number?, -- os.clock() of the last landing that shows
	landAmount: number, -- 0..1 how deep it is (AirGait.landing)
	flipStart: number?, -- os.clock() of the second jump (flip under way)
}

local AIRBORNE = table.freeze({
	[Enum.HumanoidStateType.Jumping] = true,
	[Enum.HumanoidStateType.Freefall] = true,
})
local LANDED = table.freeze({
	[Enum.HumanoidStateType.Landed] = true,
	[Enum.HumanoidStateType.Running] = true,
	[Enum.HumanoidStateType.RunningNoPhysics] = true,
})

function AirPose.newTrack(): Track
	return { airSince = nil, fall = 0, lastVy = 0, landStart = nil, landAmount = 0, flipStart = nil }
end

local function jumpSpeed(humanoid: Humanoid): number
	if humanoid.UseJumpPower then
		return humanoid.JumpPower
	end
	return math.sqrt(2 * Workspace.Gravity * math.max(humanoid.JumpHeight, 0))
end

-- Follows the character into the air and back down (call every frame).
function AirPose.update(track: Track, character: Model, rootPart: BasePart, humanoid: Humanoid)
	local now = os.clock()
	local state = humanoid:GetState()
	local vy = rootPart.AssemblyLinearVelocity.Y
	if AIRBORNE[state] then
		if not track.airSince then
			track.airSince = now
			track.fall = 0
		end
		track.fall = math.max(track.fall, -vy)
		if not track.flipStart
			and AirGait.isSecondJump(track.lastVy, vy, now - (track.airSince :: number), jumpSpeed(humanoid))
			and DoubleJump.hasClass(character:GetAttribute("ClassId"))
			and DoubleJump.allowedAt(rootPart.Position)
		then
			track.flipStart = now
			track.fall = 0
		end
	else
		if track.airSince and LANDED[state] then
			local amount = AirGait.landing(track.fall)
			if amount > 0 then
				track.landStart = now
				track.landAmount = amount
			end
		end
		track.airSince = nil
		track.flipStart = nil
	end
	track.lastVy = vy
end

local function turn(joint: Joint?, offset: CFrame)
	if joint then
		joint.Transform = offset * joint.Transform
	end
end

local function toward(joint: Joint?, target: CFrame, weight: number)
	if joint and weight > 0 then
		joint.Transform = joint.Transform:Lerp(target, weight)
	end
end

-- Lowers and tips the hips (root joint) and re-solves each leg so its foot
-- stays where it was before.
local function sink(joints: { [string]: Joint }, rootPart: BasePart, drop: number, tilt: number)
	local rootJoint = joints.Root :: Joint
	local before = LimbIK.childFrame(rootPart.CFrame, rootJoint, rootJoint.Transform)
	local legs = {}
	for _, side in { "Left", "Right" } do
		local hip, knee, ankle = joints[side .. "Hip"], joints[side .. "Knee"], joints[side .. "Ankle"]
		if hip and knee and ankle then
			local upper = LimbIK.childFrame(before, hip, hip.Transform)
			local lower = LimbIK.childFrame(upper, knee, knee.Transform)
			table.insert(legs, {
				hip = hip,
				knee = knee,
				ankle = ankle,
				point = (lower * ankle.C0).Position,
				foot = LimbIK.childFrame(lower, ankle, ankle.Transform),
			})
		end
	end
	rootJoint.Transform = CFrame.new(0, -drop, 0) * CFrame.Angles(-tilt, 0, 0) * rootJoint.Transform
	local after = LimbIK.childFrame(rootPart.CFrame, rootJoint, rootJoint.Transform)
	local pole = rootPart.CFrame.LookVector
	for _, leg in legs do
		local hipT, kneeT, ankleT = LimbIK.solve(after, leg.hip, leg.knee, leg.ankle, leg.point, pole, leg.foot, 0)
		leg.hip.Transform = hipT
		leg.knee.Transform = kneeT
		leg.ankle.Transform = ankleT
	end
end

-- Poses the landing (`standing` 0..1: none crouched or sliding) and the
-- flip (`flipShare` 0..1: 0 in first person) over what is there.
function AirPose.apply(track: Track, joints: { [string]: Joint }, rootPart: BasePart, standing: number, flipShare: number)
	local rootJoint = joints.Root
	if not rootJoint then
		return
	end
	local now = os.clock()
	local rad = math.rad

	if track.flipStart then
		local angle, tuck = AirGait.flip(now - track.flipStart)
		if angle <= 0 and tuck <= 0 and now - track.flipStart >= AIR.flipTime then
			track.flipStart = nil
		elseif flipShare > 0.01 then
			local t = tuck * flipShare
			for _, side in { "Left", "Right" } do
				toward(joints[side .. "Hip"], CFrame.Angles(rad(AIR.tuckHip), 0, 0), t)
				toward(joints[side .. "Knee"], CFrame.Angles(rad(AIR.tuckKnee), 0, 0), t)
				toward(joints[side .. "Ankle"], CFrame.Angles(rad(AIR.tuckAnkle), 0, 0), t)
				toward(joints[side .. "Shoulder"], CFrame.Angles(rad(AIR.tuckShoulder), 0, 0), t)
				toward(joints[side .. "Elbow"], CFrame.Angles(rad(AIR.tuckElbow), 0, 0), t)
			end
			turn(joints.Waist, CFrame.Angles(-rad(AIR.tuckChest) * t, 0, 0))
			-- The turn itself, about the hips (ends a whole turn round: upright).
			turn(rootJoint, CFrame.Angles(-angle * flipShare, 0, 0))
		end
	end

	if track.landStart then
		local dip = AirGait.absorb(now - track.landStart)
		if dip <= 0 then
			track.landStart = nil
		elseif standing > 0.01 then
			local a = dip * track.landAmount * standing
			sink(joints, rootPart, AIR.landDrop * a, rad(AIR.landHips) * a)
			turn(joints.Waist, CFrame.Angles(-rad(AIR.landChest) * a, 0, 0))
			turn(joints.Neck, CFrame.Angles(rad(AIR.landChest * AIR.landHead) * a, 0, 0))
			turn(joints.LeftShoulder, CFrame.Angles(rad(AIR.landArms) * a, 0, 0))
			turn(joints.RightShoulder, CFrame.Angles(rad(AIR.landArms) * a, 0, 0))
		end
	end
end

return AirPose
