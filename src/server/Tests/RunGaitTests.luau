--!strict

-- The running gait (shared/Combat/RunGait) that client/Combat/RunPose plays.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local RunGait = require(root.Combat.RunGait)
local RunShake = require(root.Combat.RunShake)
local FreeRoamConfig = require(root.Config.FreeRoamConfig)

local RunGaitTests = {}

local function expect(condition: boolean, message: string)
	if not condition then
		error("Run gait test failed: " .. message, 2)
	end
end

local function near(a: number, b: number, tolerance: number): boolean
	return math.abs(a - b) <= tolerance
end

function RunGaitTests.run(): { passed: number, total: number }
	local GAIT = RunGait.GAIT
	local passed = 0
	-- Speeds of the game: combat walk / sprint (MovementController) and free roam run.
	local walk, sprint, freeRun = 16, 24, FreeRoamConfig.Movement.RunSpeed

	-- 1. Walking stays on the walk animation; sprints are fully the run.
	expect(RunGait.weight(walk) == 0, "walking (16) must not blend the run in")
	expect(RunGait.weight(sprint) == 1 and RunGait.weight(freeRun) == 1, "sprint (24) and free roam run (28) are the full run")
	expect(RunGait.weight(19.5) > 0 and RunGait.weight(19.5) < 1, "17..22 blends in")
	passed += 1

	-- 2. Cadence rises with the speed, steps get longer too, and stays in a
	-- running range (steps per minute).
	local lastHz, lastStride = 0, 0
	for speed = 18, 36, 2 do
		local hz = RunGait.cadence(speed)
		local stride = speed / hz
		expect(hz > lastHz and stride > lastStride, "cadence and stride must rise with speed at " .. speed)
		lastHz, lastStride = hz, stride
	end
	local spm = RunGait.cadence(freeRun) * 120
	expect(spm > 240 and spm < 320, string.format("free roam run cadence %.0f steps/min out of 240..320", spm))
	passed += 1

	-- 3. No skating: while planted the foot moves back under the body exactly
	-- as fast as the body moves (studs per second), whatever the leg's reach.
	for _, speed in { 18, sprint, freeRun, 34 } do
		for _, reach in { 0.6, 1.0, 1.4 } do
			local share, half = RunGait.stance(speed, reach)
			local hz = RunGait.cadence(speed)
			local footSpeed = (2 * half) / (share / hz)
			expect(near(footSpeed, speed, 1e-6), string.format("planted foot at %.2f studs/s while running %d", footSpeed, speed))
			expect(share >= GAIT.minStance and share <= GAIT.maxStance, "stance share out of range")
		end
	end
	passed += 1

	-- 4. The foot path is continuous: landing, toe-off and around the cycle.
	local share, half = RunGait.stance(freeRun, 1.1)
	local kick = 1.2
	for _, at in { share, 1 - 1e-6 } do
		local a1, l1, p1 = RunGait.footStep(at - 1e-5, share, half, kick)
		local a2, l2, p2 = RunGait.footStep((at + 1e-5) % 1, share, half, kick)
		expect(near(a1, a2, 1e-3) and near(l1, l2, 1e-3) and near(p1, p2, 0.05), "foot path jumps at phase " .. at)
	end
	local _, lift = RunGait.footStep(share + (1 - share) * 0.4, share, half, kick)
	expect(lift > 0.8 * kick, "the heel kicks up in the swing")
	passed += 1

	-- 5. Hips: sink over the planted foot, rise in flight, continuous; arms
	-- swing opposite each other, the right one forward with the left leg.
	local sunk = RunGait.hips(share / 2, share)
	local flown = RunGait.hips(0.5 * (share + 0.5), share)
	expect(sunk < 0 and flown > 0, "hips sink in stance and rise in flight")
	local h1 = RunGait.hips(2 * share / 2 - 1e-5, share)
	local h2 = RunGait.hips(2 * share / 2 + 1e-5, share)
	expect(near(h1, h2, 1e-3), "hips jump at toe-off")
	local right = RunGait.arm(0, 1)
	local left = RunGait.arm(0, -1)
	expect(right > 0 and near(left, -right, 1e-6), "arms swing opposite, right forward as the left foot lands")
	passed += 1

	-- 6. Camera shake (RunShake): none standing still, small, keeping time
	-- with the stride (lowest as the hips sink), more in first person than in
	-- third, much less on the sights.
	local still, stillRoll = RunShake.run(0.3, share, 0, 1.7, 1, 0)
	expect(still == Vector3.zero and stillRoll == 0, "no shake without running")
	local biggest, biggestRoll = 0, 0
	for step = 0, 99 do
		local phase = step / 100
		local first, firstRoll = RunShake.run(phase, share, 1, step * 0.031, 1, 0)
		local third, thirdRoll = RunShake.run(phase, share, 1, step * 0.031, 0, 0)
		local aimed = RunShake.run(phase, share, 1, step * 0.031, 1, 1)
		biggest = math.max(biggest, first.Magnitude)
		biggestRoll = math.max(biggestRoll, math.abs(firstRoll))
		expect(aimed.Magnitude <= first.Magnitude * 0.31 + 1e-6, "aiming must cut the shake")
		expect(math.abs(thirdRoll) <= math.rad(1.5), "third person rolls too much")
		expect(third.Magnitude <= 0.3, "third person moves too much")
	end
	expect(biggest > 0.05 and biggest < 0.35, string.format("first person shake %.2f studs out of 0.05..0.35", biggest))
	expect(biggestRoll > math.rad(0.5) and biggestRoll < math.rad(2.5), "first person roll out of 0.5..2.5 degrees")
	local sunkView = RunShake.run(share / 2, share, 1, 0, 1, 0)
	local flownView = RunShake.run(0.5 * (share + 0.5), share, 1, 0, 1, 0)
	expect(sunkView.Y < flownView.Y, "the view dips over the planted foot and rises in flight")
	passed += 1

	-- 7. Landing jolt: nothing for a hop, full for a long fall, fading.
	expect(RunShake.landing(20) == 0 and RunShake.landing(200) == 1, "landing jolt range")
	local dip = RunShake.jolt(1, 0.4, 1)
	local half = RunShake.jolt(0.5, 0.4, 1)
	local none, noneRoll = RunShake.jolt(0, 0.4, 1)
	expect(dip.Y < half.Y and half.Y < 0 and none == Vector3.zero and noneRoll == 0, "the jolt drops the view and fades")
	passed += 1

	-- 8. Soldier's hunch: none at 0, a little at full (not a crouch), clamped.
	local noDrop, noHips, noChest = RunGait.hunch(0)
	expect(noDrop == 0 and noHips == 0 and noChest == 0, "no hunch at 0")
	local drop, hipsTip, chest = RunGait.hunch(1)
	expect(drop > 0.1 and drop < 0.5, "the hips sink a little, not a crouch")
	local bend = RunGait.lean(sprint) + hipsTip + GAIT.torsoLean + chest
	expect(bend > 18 and bend < 40, string.format("whole forward bend %.0f degrees out of 18..40", bend))
	expect(GAIT.hunchHead > 0.5 and GAIT.hunchHead <= 1, "the head comes back up to look ahead")
	expect(RunGait.hunch(2) == RunGait.hunch(1.25) and RunGait.hunch(-1) == 0, "hunch is clamped to 0..1.25")
	passed += 1

	-- 9. The hunch moves: springs ease in with a small overshoot and settle at
	-- any frame rate; the chest dips over landings; leans with speed and turns.
	for _, frame in { 1 / 30, 1 / 60, 1 / 240 } do
		local value, velocity, peak = 0, 0, 0
		for _ = 1, math.floor(3 / frame) do
			value, velocity = RunGait.spring(value, velocity, 1, frame)
			peak = math.max(peak, value)
		end
		expect(near(value, 1, 0.01), "the spring settles on its target")
		expect(peak > 1.02 and peak < 1.25, string.format("overshoot %.2f out of 1.02..1.25", peak))
	end
	-- (mid-contact of the first step and mid-flight after it, RunGait.hips)
	local landing = RunGait.chestBob(GAIT.hunchLag + share / 2, share)
	local flight = RunGait.chestBob(GAIT.hunchLag + (2 * share + 1) / 4, share)
	expect(landing > 0 and landing <= GAIT.hunchBob + 1e-6, "the chest bends more over a landing")
	expect(flight < landing, "and opens up in flight")
	local overLeft = RunGait.chestSway(GAIT.hunchLag + share / 2, share)
	local overRight = RunGait.chestSway(GAIT.hunchLag + share / 2 + 0.5, share)
	expect(near(overLeft, GAIT.hunchSway, 1e-6) and near(overRight, -GAIT.hunchSway, 1e-6), "the chest rocks over the planted foot")
	local speedUp, left = RunGait.sway(10, 1, 1)
	local brake, right = RunGait.sway(-100, -100, 1)
	expect(speedUp > 0 and brake == -GAIT.maxAccelLean, "forward speeding up, back braking (clamped)")
	expect(left > 0 and right == -GAIT.maxTurnRoll, "rolls into the turn (clamped)")
	local idleLean, idleRoll = RunGait.sway(10, 1, 0)
	expect(idleLean == 0 and idleRoll == 0, "no sway out of the run")
	passed += 1

	return { passed = passed, total = 9 }
end

return RunGaitTests
