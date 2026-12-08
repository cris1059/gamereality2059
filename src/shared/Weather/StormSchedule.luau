--!strict

-- Pure, deterministic storm maths (no instances): when and where lightning
-- strikes, the shape of a bolt, how its flash flickers, when its thunder
-- arrives and how the wind gusts. Every client computes the same storm from
-- the same seed (the map copy's name) and the server clock, so nothing is
-- sent over the network. Tested by server/Tests/WeatherTests.

local StormSchedule = {}

export type Pulse = { at: number, level: number }

export type Strike = {
	slot: number,
	time: number, -- server time of the first stroke
	kind: "bolt" | "sheet",
	angle: number, -- radians, around the map's centre
	distance: number, -- studs from the map's centre
	close: boolean,
	strength: number, -- 0..1
	cloudBase: number, -- studs above the floor where the bolt leaves the clouds
	seed: number, -- the bolt's shape
	pulses: { Pulse },
}

export type Segment = { a: Vector3, b: Vector3, width: number, level: number }

local TAU = 2 * math.pi
local METRES_PER_STUD = 0.28
-- Slots older than this are never replayed (a hitch or a long pause).
local MAX_CATCH_UP = 30

-- FNV-1a: a stable 31-bit number for a string (the map copy's name).
function StormSchedule.seed(text: string): number
	local hash = 2166136261
	for index = 1, #text do
		hash = bit32.bxor(hash, string.byte(text, index))
		hash = (hash * 16777619) % 4294967296
	end
	return hash % 2147483647
end

-- a * b mod 2^32, exact in doubles (16-bit halves).
local function mul32(a: number, b: number): number
	local aLow, aHigh = a % 65536, a // 65536
	local bLow, bHigh = b % 65536, b // 65536
	return ((aHigh * bLow + aLow * bHigh) % 65536 * 65536 + aLow * bLow) % 4294967296
end

-- murmur3's finaliser: neighbouring inputs give unrelated outputs.
local function mix(h: number): number
	h = bit32.bxor(h, bit32.rshift(h, 16))
	h = mul32(h, 0x85EBCA6B)
	h = bit32.bxor(h, bit32.rshift(h, 13))
	h = mul32(h, 0xC2B2AE35)
	return bit32.bxor(h, bit32.rshift(h, 16))
end

-- Random.new with nearby seeds starts with nearby numbers: hash the
-- (seed, slot, salt) triple first so consecutive slots are independent.
local function random(seed: number, slot: number, salt: number): Random
	local h = mix(bit32.bxor(seed % 4294967296, mix(slot % 4294967296)))
	h = mix(bit32.bxor(h, salt * 0x9E3779B1 % 4294967296))
	return Random.new(h)
end

local function between(rng: Random, range: NumberRange): number
	return range.Min + rng:NextNumber() * (range.Max - range.Min)
end

-- 0 (calm) .. 1 (busy) at a slot: slow noise, the same on every client.
function StormSchedule.spell(config: any, seed: number, slot: number): number
	-- math.noise works in single precision: keep its input small (wraps every ~28 h)
	local n = math.noise((slot % 100000) / config.spellSeconds, (seed % 997) + 0.37, 0.61)
	return math.clamp(0.5 + n * 1.6, 0, 1)
end

-- Strikes per second at a slot.
function StormSchedule.rate(config: any, seed: number, slot: number): number
	local spell = StormSchedule.spell(config, seed, slot)
	return config.rate.calm + (config.rate.busy - config.rate.calm) * spell
end

-- The strike that starts in the one-second slot [slot, slot + 1), if any.
function StormSchedule.strikeAt(config: any, seed: number, slot: number): Strike?
	local rng = random(seed, slot, 1)
	local chance = 1 - math.exp(-StormSchedule.rate(config, seed, slot))
	if rng:NextNumber() >= chance then
		return nil
	end
	local time = slot + rng:NextNumber()
	local bolt = rng:NextNumber() < config.boltShare
	local close = bolt and rng:NextNumber() < config.closeShare
	local distance = if close
		then between(rng, config.closeDistance)
		elseif bolt then between(rng, config.distance)
		else between(rng, config.sheetDistance)
	local strength = if bolt
		then 0.7 + 0.3 * (1 - (distance - config.closeDistance.Min) / (config.distance.Max - config.closeDistance.Min))
		else 0.3 + 0.4 * rng:NextNumber()
	-- return strokes: the first is the brightest, the next ones come 40..140 ms apart
	local strokes = if bolt
		then rng:NextInteger(config.strokes.Min, config.strokes.Max)
		else rng:NextInteger(1, 3)
	local pulses: { Pulse } = {}
	local at = 0
	for index = 1, strokes do
		local level = if index == 1 then 1 else 0.45 + 0.5 * rng:NextNumber()
		table.insert(pulses, { at = at, level = level * strength })
		at += 0.04 + 0.1 * rng:NextNumber()
	end
	return {
		slot = slot,
		time = time,
		kind = if bolt then "bolt" else "sheet",
		angle = rng:NextNumber() * TAU,
		distance = distance,
		close = close,
		strength = strength,
		cloudBase = between(rng, config.cloudBase),
		seed = rng:NextInteger(1, 1073741823),
		pulses = pulses,
	}
end

-- Strikes whose first stroke falls in (fromTime, toTime], oldest first.
function StormSchedule.strikesBetween(config: any, seed: number, fromTime: number, toTime: number): { Strike }
	local strikes = {}
	fromTime = math.max(fromTime, toTime - MAX_CATCH_UP)
	for slot = math.floor(fromTime), math.floor(toTime) do
		local strike = StormSchedule.strikeAt(config, seed, slot)
		if strike and strike.time > fromTime and strike.time <= toTime then
			table.insert(strikes, strike)
		end
	end
	return strikes
end

-- Where the strike lands, from the map's centre (horizontal).
function StormSchedule.offset(strike: Strike): Vector3
	return Vector3.new(math.cos(strike.angle), 0, math.sin(strike.angle)) * strike.distance
end

-- Brightness of the flash `age` seconds after the first stroke (0..1): each
-- stroke rises in ~12 ms and decays in ~70 ms; a bolt leaves a short afterglow.
function StormSchedule.flash(strike: Strike, age: number): number
	if age < 0 then
		return 0
	end
	local level = 0
	for _, pulse in strike.pulses do
		local since = age - pulse.at
		if since >= 0 then
			local rise = math.min(1, since / 0.012)
			local decay = math.exp(-since / (if strike.kind == "bolt" then 0.07 else 0.11))
			level = math.max(level, pulse.level * rise * decay)
		end
	end
	if strike.kind == "bolt" then
		local last = strike.pulses[#strike.pulses].at
		local glow = age - last
		if glow >= 0 then
			level = math.max(level, 0.16 * strike.strength * math.exp(-glow / 0.22))
		end
	end
	return math.clamp(level, 0, 1)
end

-- Seconds until the flash has died out.
function StormSchedule.duration(strike: Strike): number
	return strike.pulses[#strike.pulses].at + (if strike.kind == "bolt" then 1.1 else 0.7)
end

-- Seconds between seeing a strike `distance` studs away and hearing it.
function StormSchedule.thunderDelay(distance: number, speedOfSound: number): number
	return distance * METRES_PER_STUD / speedOfSound
end

-- 0..1 gust strength at time `t` (irregular, two layers of noise).
function StormSchedule.gust(t: number, period: number, seed: number): number
	t = t % 10000
	local slow = math.noise(t / period, (seed % 389) + 0.21, 0.13)
	local quick = math.noise(t / (period * 0.31), (seed % 389) + 7.7, 0.83)
	return math.clamp(0.5 + slow * 1.4 + quick * 0.5, 0, 1)
end

-- Splits a -> b by midpoint displacement into 2^depth pieces, each midpoint
-- pushed sideways by up to `roughness` of the piece's length.
local function channel(rng: Random, a: Vector3, b: Vector3, depth: number, roughness: number): { Vector3 }
	local points = { a, b }
	for _ = 1, depth do
		local refined = { points[1] }
		for index = 1, #points - 1 do
			local p, q = points[index], points[index + 1]
			local along = q - p
			local length = along.Magnitude
			local axis = if length > 1e-6 then along / length else Vector3.yAxis
			local side = axis:Cross(if math.abs(axis.Y) > 0.95 then Vector3.xAxis else Vector3.yAxis).Unit
			local up = axis:Cross(side).Unit
			local swing = rng:NextNumber() * TAU
			local push = (side * math.cos(swing) + up * math.sin(swing)) * length * roughness * (rng:NextNumber() - 0.15)
			table.insert(refined, (p + q) / 2 + push)
			table.insert(refined, q)
		end
		points = refined
	end
	return points
end

-- The bolt from `top` (cloud base) to `bottom` (the ground): its main channel
-- (level 0, width 1), branches (level 1) and their twigs (level 2), as
-- straight segments. Same seed, same bolt.
function StormSchedule.bolt(seed: number, top: Vector3, bottom: Vector3, detail: number?): { Segment }
	local rng = Random.new(seed)
	local depth = detail or 6
	local segments: { Segment } = {}
	local main = channel(rng, top, bottom, depth, 0.3)
	for index = 1, #main - 1 do
		table.insert(segments, { a = main[index], b = main[index + 1], width = 1, level = 0 })
	end
	local height = top.Y - bottom.Y
	local function branch(points: { Vector3 }, level: number, chance: number)
		for index = 2, #points - 2 do
			if rng:NextNumber() < chance then
				local from = points[index]
				local down = (points[index + 1] - from).Unit
				local swing = rng:NextNumber() * TAU
				local outward = Vector3.new(math.cos(swing), 0, math.sin(swing))
				local direction = (down * 0.55 + outward * 0.65 + Vector3.new(0, -0.35, 0)).Unit
				local reach = height * (if level == 1 then 0.12 + 0.2 * rng:NextNumber() else 0.05 + 0.08 * rng:NextNumber())
				local to = from + direction * reach
				local twig = channel(rng, from, to, if level == 1 then 4 else 3, 0.34)
				local width = if level == 1 then 0.42 else 0.2
				for k = 1, #twig - 1 do
					-- branches thin out toward their tips
					local taper = 1 - 0.6 * (k - 1) / math.max(1, #twig - 2)
					table.insert(segments, { a = twig[k], b = twig[k + 1], width = width * taper, level = level })
				end
				if level == 1 then
					branch(twig, 2, 0.16)
				end
			end
		end
	end
	branch(main, 1, 0.075)
	return segments
end

return StormSchedule
