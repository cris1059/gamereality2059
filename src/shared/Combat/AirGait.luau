--!strict

-- Air and landing motion (pure math), shared by the client pose
-- (client/Combat/AirPose) and its tests (server/Tests/AnimationTests).
--   * Landing: the legs give under the body (the feet stay where they
--     landed), the hips and chest fold forward and everything springs back
--     up. How deep depends on how fast the character was falling: a step
--     down shows nothing, a double-jump drop is the deepest.
--   * Double jump (CORREDOR): a tucked front flip, knees to the chest, a
--     whole turn eased in and out so it starts and ends upright.
--   * The second jump is read from the root's velocity (it gains a jump's
--     worth upwards in mid-air), so remote players flip too with no extra
--     network data.

local AirGait = {}

AirGait.AIR = table.freeze({
	-- Landing
	landMinFall = 30, -- studs/s of fall before a landing shows (steps, small drops: nothing)
	landFullFall = 90, -- studs/s: the deepest landing from here
	landDrop = 0.75, -- studs the hips sink at the deepest landing
	landHips = 10, -- degrees the hips tip forward with them
	landChest = 14, -- degrees the chest folds forward over the hips
	landHead = 0.6, -- share of that the neck takes back (eyes stay level)
	landArms = 22, -- degrees free arms swing forward (follow-through)
	landDown = 0.07, -- seconds down into the dip
	landUp = 0.38, -- seconds back up
	-- Front flip on the double jump
	flipTime = 0.55, -- seconds for the whole turn
	tuckHip = 100, -- degrees the thighs come up at the full tuck
	tuckKnee = -125, -- degrees the knees fold
	tuckAnkle = 20,
	tuckShoulder = 55, -- free arms reach for the shins
	tuckElbow = 70,
	tuckChest = 20, -- the back rounds over the knees
	-- Reading a second jump from the velocity
	minAirTime = 0.12, -- seconds in the air before a second jump can count
	kick = 0.5, -- share of the jump speed the upward velocity must gain at once
})

local AIR = AirGait.AIR

local function smoothstep(u: number): number
	u = math.clamp(u, 0, 1)
	return u * u * (3 - 2 * u)
end

-- 0..1: how deep a landing after falling at `fallSpeed` (studs/s) is.
function AirGait.landing(fallSpeed: number): number
	if fallSpeed < AIR.landMinFall then
		return 0
	end
	return math.clamp((fallSpeed - AIR.landMinFall) / (AIR.landFullFall - AIR.landMinFall), 0, 1)
end

-- 0..1: how far into the dip, `t` seconds after touching down (quick down,
-- eased back up, 0 once it is over).
function AirGait.absorb(t: number): number
	if t < 0 or t >= AIR.landDown + AIR.landUp then
		return 0
	end
	if t < AIR.landDown then
		return smoothstep(t / AIR.landDown)
	end
	return 1 - smoothstep((t - AIR.landDown) / AIR.landUp)
end

-- The flip `t` seconds after the second jump: the forward turn (radians,
-- 0..2π, eased in and out) and the tuck (0..1, full through the middle).
-- (0, 0) before and after it.
function AirGait.flip(t: number): (number, number)
	if t < 0 or t >= AIR.flipTime then
		return 0, 0
	end
	local u = t / AIR.flipTime
	local turn = 2 * math.pi * smoothstep(u)
	local tuck = math.min(1, 1.8 * math.sin(math.pi * u))
	return turn, tuck
end

-- Whether the upward velocity going from `lastVy` to `vy` (studs/s) after
-- `airTime` seconds in the air is a second jump for a jump of `jumpSpeed`.
function AirGait.isSecondJump(lastVy: number, vy: number, airTime: number, jumpSpeed: number): boolean
	if jumpSpeed <= 0 or airTime < AIR.minAirTime or vy <= 0 then
		return false
	end
	return vy - lastVy >= AIR.kick * jumpSpeed
end

return AirGait
