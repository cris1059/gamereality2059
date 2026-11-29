--!strict

-- Camera shake (pure math), shared by the local camera (client/Combat/
-- CameraShake) and its tests (server/Tests/RunGaitTests).
--   * Running, the view keeps time with the stride (RunGait): it sinks and
--     rises with the hips, sways over the planted foot, rolls a little with
--     the pelvis, plus a small irregular jitter. More in first person (the
--     eyes ride on the body) than in third (a camera following it).
--   * A hard landing jolts it down and rolls it, fading out in a moment.
-- Only an offset in the view plane (studs: right, up) and a roll about the
-- view axis (radians): where the camera looks is never changed, so the aim
-- and the shots stay where the player points.

local RunGait = require(script.Parent.RunGait)

local RunShake = {}

RunShake.SHAKE = table.freeze({
	-- bob: share of the hips' sink / rise the view follows; sway: studs to
	-- each side; roll: degrees; jitter / jitterRoll: irregular studs / degrees.
	first = table.freeze({ bob = 0.75, sway = 0.05, roll = 1.3, jitter = 0.02, jitterRoll = 0.4 }),
	third = table.freeze({ bob = 0.45, sway = 0.035, roll = 0.7, jitter = 0.014, jitterRoll = 0.25 }),
	aiming = 0.3, -- share kept on the sights
	jitterHz = 6, -- how fast the irregular part changes
	landingFrom = 30, -- studs/s of fall speed for the smallest jolt ...
	landingFull = 80, -- ... and for the full one
	landingDip = 0.45, -- studs the view drops on a full jolt
	landingRoll = 2.5, -- degrees it rolls
	landingFade = 3, -- jolts per second it fades out
})

local SHAKE = RunShake.SHAKE

local function mix(key: string, firstPerson: number): number
	local third = (SHAKE.third :: any)[key] :: number
	return third + ((SHAKE.first :: any)[key] - third) * firstPerson
end

-- Running shake: `phase`/`share` of the stride (RunPose's track), `run` 0..1
-- share of the run, `time` (seconds, any running clock), `firstPerson` 0..1,
-- `aim` 0..1 into the sights.
function RunShake.run(phase: number, share: number, run: number, time: number, firstPerson: number, aim: number): (Vector3, number)
	local scale = run * (1 - (1 - SHAKE.aiming) * aim)
	if scale < 1e-3 then
		return Vector3.zero, 0
	end
	local height, _, rollDegrees = RunGait.hips(phase, share)
	-- Over the left foot half way through its contact, then over the right.
	local side = -math.cos(2 * math.pi * (phase - share / 2))
	local n = time * SHAKE.jitterHz
	local jitter = mix("jitter", firstPerson)
	local x = mix("sway", firstPerson) * side + jitter * math.noise(n, 3.1)
	local y = mix("bob", firstPerson) * height + jitter * math.noise(n, 7.7)
	local roll = mix("roll", firstPerson) * rollDegrees / RunGait.GAIT.pelvisRoll + mix("jitterRoll", firstPerson) * math.noise(n, 11.3)
	return Vector3.new(x, y, 0) * scale, math.rad(roll) * scale
end

-- 0..1 jolt for landing at this fall speed (studs/s).
function RunShake.landing(fallSpeed: number): number
	return math.clamp((fallSpeed - SHAKE.landingFrom) / (SHAKE.landingFull - SHAKE.landingFrom), 0, 1)
end

-- The landing jolt, `jolt` 0..1 (fading).
function RunShake.jolt(jolt: number, time: number, firstPerson: number): (Vector3, number)
	if jolt < 1e-3 then
		return Vector3.zero, 0
	end
	local strength = jolt * jolt
	local scale = 0.6 + 0.4 * firstPerson
	local y = -SHAKE.landingDip * strength * scale
	local roll = math.rad(SHAKE.landingRoll) * strength * scale * math.noise(time * 14, 5.3) * 2
	return Vector3.new(0, y, 0), math.clamp(roll, -math.rad(SHAKE.landingRoll), math.rad(SHAKE.landingRoll))
end

return table.freeze(RunShake)
