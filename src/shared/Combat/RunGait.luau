--!strict

-- Running gait (pure math), shared by the client pose (client/Combat/RunPose)
-- and its tests (server/Tests/RunGaitTests).
--   * The cycle (two steps) runs at a cadence that rises with the speed, and
--     each step gets longer with it: a sprint at 28 studs/s is ~277 steps a
--     minute with long strides and a flight phase, not the default run
--     animation sped up to ~380.
--   * A planted foot slides back under the body exactly as fast as the body
--     moves, so it never skates; how long it stays down depends on how far
--     the leg can reach (RunGait.stance).
--   * Phase 0: the left foot lands ahead; the right one lands at 0.5.

local RunGait = {}

RunGait.GAIT = table.freeze({
	start = 17, -- studs/s: below this the walk animation (Animate) is left alone
	full = 22, -- studs/s: the run is fully blended in from here
	cadenceBase = 0.8, -- cycles per second at speed 0 ...
	cadencePerStud = 0.054, -- ... plus this per stud/s (24 -> 2.10 Hz, 28 -> 2.31 Hz)
	minCadence = 1.6,
	maxCadence = 2.8,
	minStance = 0.15, -- share of the cycle each foot is planted
	maxStance = 0.34,
	compression = 0.2, -- studs the hips sink over the planted foot
	bounce = 0.16, -- studs they rise in flight
	heelKick = 0.62, -- share of the leg's length the heel rises behind in the swing
	recover = 0.5, -- studs the foot keeps going back as it leaves the floor
	kneeDrive = 0.6, -- studs the foot reaches ahead mid-swing (the knee driving up)
	heelLift = 35, -- degrees the heel rises before the toes leave the floor
	toeUp = 14, -- degrees the toes rise before landing
	hipsLean = 9, -- degrees the hips tip forward at full sprint
	torsoLean = 5, -- degrees the upper body adds (no weapon)
	pelvisYaw = 7, -- degrees the hips turn with each stride
	pelvisRoll = 2.5, -- degrees they roll over the planted leg
	torsoCounter = 1.8, -- the upper body turns against the hips (times their turn)
	armSwing = 52, -- degrees each arm swings forward / back (no weapon)
	elbow = 82, -- degrees the elbows stay bent
	elbowSwing = 12, -- more bent on the forward swing
	width = 0.12, -- extra studs between the feet
	reach = 0.97, -- share of the leg's length used at touchdown and toe-off
	-- Soldier's hunch (seen from outside, RunGait.hunch): hips lower, knees
	-- more bent, pelvis and chest forward, the head held up to look ahead.
	hunchDrop = 0.3, -- studs the hips sink
	hunchHips = 4, -- degrees the hips tip forward on top of hipsLean
	hunchChest = 14, -- degrees the chest bends forward over the hips
	hunchHead = 0.85, -- share of the whole forward bend the neck takes back
	-- ... and its motion (RunPose springs), so it is never a fixed pose:
	hunchBob = 6, -- degrees more chest bend over each landing (less in flight)
	hunchLag = 0.08, -- share of the cycle the chest follows the hips behind
	hunchSway = 4, -- degrees the chest rocks over the planted foot, side to side
	headSteady = 0.7, -- share of the chest's bob the neck takes out (steady eyes)
	accelLean = 0.6, -- degrees forward per stud/s² of speeding up (back braking)
	maxAccelLean = 11,
	turnRoll = 9, -- degrees into a turn per rad/s of turning
	maxTurnRoll = 12,
	springHz = 2.2, -- natural frequency of the hunch / lean / roll springs
	springDamping = 0.5, -- under 1: they settle with a small overshoot
})

local GAIT = RunGait.GAIT

local function smooth(t: number): number
	return t * t * (3 - 2 * t)
end

-- 0..1 share of the run for a flat speed (studs/s): 0 below `start`, 1 from `full`.
function RunGait.weight(speed: number): number
	return smooth(math.clamp((speed - GAIT.start) / (GAIT.full - GAIT.start), 0, 1))
end

-- Cycles (two steps) per second at this speed.
function RunGait.cadence(speed: number): number
	return math.clamp(GAIT.cadenceBase + GAIT.cadencePerStud * speed, GAIT.minCadence, GAIT.maxCadence)
end

-- Degrees the hips tip forward at this speed (more the faster).
function RunGait.lean(speed: number): number
	return GAIT.hipsLean * math.clamp((speed - GAIT.start) / (28 - GAIT.start), 0.4, 1.2)
end

-- The soldier's hunch, `amount` (0..1) of it: studs the hips sink, degrees
-- they tip forward and degrees the chest bends over them (extra to the run).
-- (up to 1.25: the spring easing it in dips a little past the full hunch)
function RunGait.hunch(amount: number): (number, number, number)
	local a = math.clamp(amount, 0, 1.25)
	return GAIT.hunchDrop * a, GAIT.hunchHips * a, GAIT.hunchChest * a
end

-- Degrees more chest bend at `phase` (positive = forward): it rides the
-- hips' sink (landing) and rise (flight) a little behind them.
function RunGait.chestBob(phase: number, share: number): number
	local height = RunGait.hips((phase - GAIT.hunchLag) % 1, share)
	return -height / GAIT.compression * GAIT.hunchBob
end

-- Degrees the chest rocks at `phase` (+ left): over the planted foot (left
-- at phase 0, right at 0.5), a little behind the hips.
function RunGait.chestSway(phase: number, share: number): number
	return GAIT.hunchSway * math.cos(2 * math.pi * (phase - share / 2 - GAIT.hunchLag))
end

-- Damped spring step towards `target` (value, velocity), frame-rate safe:
-- substeps of at most 1/120 s.
function RunGait.spring(value: number, velocity: number, target: number, deltaTime: number): (number, number)
	local omega = 2 * math.pi * GAIT.springHz
	local remaining = math.min(deltaTime, 0.25)
	while remaining > 1e-6 do
		local dt = math.min(remaining, 1 / 120)
		velocity += (omega * omega * (target - value) - 2 * GAIT.springDamping * omega * velocity) * dt
		value += velocity * dt
		remaining -= dt
	end
	return value, velocity
end

-- Targets for the hunch's lean (degrees, + forward) from the acceleration
-- along the travel (studs/s²) and roll (degrees, + to the left) from the
-- turn rate (rad/s, + turning left), `weight` (0..1) of the run.
function RunGait.sway(acceleration: number, turnRate: number, weight: number): (number, number)
	local lean = math.clamp(acceleration * GAIT.accelLean, -GAIT.maxAccelLean, GAIT.maxAccelLean)
	local roll = math.clamp(turnRate * GAIT.turnRoll, -GAIT.maxTurnRoll, GAIT.maxTurnRoll)
	return lean * weight, roll * weight
end

-- Share of the cycle a foot stays planted and half the distance it travels
-- under the body meanwhile (studs). `halfReach`: how far ahead / behind the
-- hip the foot can be on the floor. Planted for `share` of a cycle at
-- `cadence`, the foot covers speed * share / cadence: exactly what the body
-- moves, so it does not skate.
function RunGait.stance(speed: number, halfReach: number): (number, number)
	local cadence = RunGait.cadence(speed)
	local share = math.clamp(2 * halfReach * cadence / math.max(speed, 1e-3), GAIT.minStance, GAIT.maxStance)
	return share, speed * share / (2 * cadence)
end

-- One foot at `phase` (0..1, 0 = landing): offset along the travel (studs,
-- + ahead of the hip), lift (studs) and pitch (degrees: negative = heel up,
-- positive = toes up). `kick`: studs the heel rises in the swing.
function RunGait.footStep(phase: number, share: number, half: number, kick: number): (number, number, number)
	if phase < share then
		local s = phase / share
		local heel = math.clamp((s - 0.55) / 0.45, 0, 1)
		return half - 2 * half * s, 0, -GAIT.heelLift * heel
	end
	local q = (phase - share) / (1 - share)
	-- The heel kicks up behind first (peak at ~40 % of the swing), then the
	-- knee drives the foot ahead to land; the toes come back up for landing.
	-- (both extra terms are zero at toe-off and at landing, so the path stays
	-- continuous and the planted part untouched)
	local wave = math.sin(math.pi * q)
	local along = -half + 2 * half * smooth(q) - GAIT.recover * wave * (1 - q) ^ 2 + GAIT.kneeDrive * wave * wave * smooth(q)
	local lift = kick * math.sin(math.pi * q ^ 0.75)
	local pitch = -GAIT.heelLift * (1 - smooth(q)) + GAIT.toeUp * math.sin(math.pi * q)
	return along, lift, pitch
end

-- The hips at `phase`: height (studs: sinking over each planted foot, rising
-- in flight), turn and roll (degrees). The left hip is forward at phase 0.
function RunGait.hips(phase: number, share: number): (number, number, number)
	local step = (phase % 0.5) * 2
	local contact = math.min(2 * share, 0.95)
	local height
	if step < contact then
		height = -GAIT.compression * math.sin(math.pi * step / contact)
	else
		height = GAIT.bounce * math.sin(math.pi * (step - contact) / (1 - contact))
	end
	local cycle = 2 * math.pi * phase
	return height, -GAIT.pelvisYaw * math.cos(cycle), GAIT.pelvisRoll * math.sin(cycle)
end

-- Arm swing at `phase` (degrees forward; the right arm comes forward with the
-- left leg) and the elbow bend for that arm.
function RunGait.arm(phase: number, side: number): (number, number)
	local swing = math.cos(2 * math.pi * phase) * (if side > 0 then 1 else -1)
	return GAIT.armSwing * swing, GAIT.elbow + GAIT.elbowSwing * math.max(swing, 0)
end

return table.freeze(RunGait)
