--!strict

-- Camera shots of the map intro (client/Intro/MapIntro): a race-style
-- flyover played when the player enters a shooter map, before taking control.
-- Pure math from the map's play area (Bounds/PlayArea) and its spawns, so it
-- works on any map built with the Blockout convention and can be tested on
-- the server.
--   1. aerial    high orbit over the whole map
--   2. sweep     low pass just above the roofs, from the player's side to the rival's
--   3. rival     slow orbit over the rival team's spawns
--   4. home      descends onto the player and ends behind them (gameplay view)
-- Every camera position of shots 1-3 stays above the play area's top, so no
-- shot goes through the geometry; the client clamps the last one with a ray.

local MapIntroShots = {}

export type Orbit = {
	center: Vector3,
	radius: number,
	height: number, -- world Y of the camera
	fromAngle: number, -- radians, around +Y (0 = +X)
	toAngle: number,
}

export type Shot = {
	name: string,
	duration: number,
	fov: number,
	-- A dolly from -> to looking from lookFrom -> lookTo, or an orbit.
	from: Vector3,
	to: Vector3,
	lookFrom: Vector3,
	lookTo: Vector3,
	orbit: Orbit?,
	-- Kept off walls at play time: the client pulls the camera in along a
	-- ray from the orbit's centre (indoor spawns).
	clamp: boolean?,
}

export type Area = {
	floor: Vector3, -- centre of the play area's floor
	size: Vector3, -- play area size (studs)
	home: Vector3?, -- the player's team spawns (centroid)
	rival: Vector3?, -- the other team's spawns (centroid)
	player: CFrame?, -- where the player stands, facing their look
}

MapIntroShots.Timing = table.freeze({
	aerial = 3.4,
	sweep = 3.0,
	rival = 2.6,
	home = 2.4,
	-- Dip to black between shots (seconds at each side of a cut).
	cut = 0.22,
	-- A shot shorter than this is not worth showing (fit drops it).
	minShot = 1.2,
	-- Before the loading screen goes: the camera waits on the first shot
	-- until the map's meshes, textures and lights have loaded (at most
	-- maxLoad seconds in all), then at least `warmup` seconds and
	-- `warmupFrames` drawn frames more so the lights are drawn in.
	-- (The relight took ~3 s in Studio with the city streaming in.)
	warmup = 3,
	warmupFrames = 120,
	maxLoad = 12,
})

-- Half linear, half smoothstep: soft at the ends without stopping dead.
local function ease(t: number): number
	local smooth = t * t * (3 - 2 * t)
	return (t + smooth) * 0.5
end
MapIntroShots.ease = ease

local function flat(v: Vector3): Vector3
	local f = Vector3.new(v.X, 0, v.Z)
	return if f.Magnitude > 1e-3 then f.Unit else Vector3.xAxis
end

local function angleOf(v: Vector3): number
	return math.atan2(v.Z, v.X)
end

local function dolly(name: string, duration: number, fov: number, from: Vector3, to: Vector3, lookFrom: Vector3, lookTo: Vector3): Shot
	return { name = name, duration = duration, fov = fov, from = from, to = to, lookFrom = lookFrom, lookTo = lookTo, orbit = nil }
end

local function orbitShot(name: string, duration: number, fov: number, orbit: Orbit): Shot
	local shot = dolly(name, duration, fov, orbit.center, orbit.center, orbit.center, orbit.center)
	shot.orbit = orbit
	return shot
end

-- The spawn orbits went from FOV 55 to 45: this much farther keeps their framing.
local ORBIT_PULL = math.tan(math.rad(27.5)) / math.tan(math.rad(22.5))

function MapIntroShots.build(area: Area): { Shot }
	local timing = MapIntroShots.Timing
	local size = area.size
	local floor = area.floor
	local height = size.Y
	local top = floor.Y + height
	-- The long side of the map is the sweep's direction.
	local axis = if size.X >= size.Z then Vector3.xAxis else Vector3.zAxis
	local side = if size.X >= size.Z then Vector3.zAxis else Vector3.xAxis
	local halfLong = math.max(size.X, size.Z) / 2
	local halfShort = math.min(size.X, size.Z) / 2
	-- From the player's side towards the rival's.
	if area.home and area.rival and (area.rival - area.home):Dot(axis) < 0 then
		axis = -axis
	end
	local shots: { Shot } = {}

	-- 1. Aerial: the whole map, turning slowly. Starts over the rival side.
	-- Cinema lens (FOV 45): the camera stands PULL times farther than it did
	-- at FOV 60 so the map still fills the frame (assets-source/CINEMATICAS.md).
	local centre = floor + Vector3.new(0, height * 0.15, 0)
	local startDir = if area.rival then flat(area.rival - floor) else axis
	local start = angleOf(startDir) + math.rad(35)
	local pull = math.tan(math.rad(30)) / math.tan(math.rad(22.5))
	table.insert(shots, orbitShot("aerial", timing.aerial, 45, {
		center = centre,
		radius = halfLong * 1.15 * pull,
		height = centre.Y + (top + height * 0.8 - centre.Y) * pull,
		fromAngle = start,
		toAngle = start + math.rad(50),
	}))

	-- 2. Sweep: just above the roofs along the long side, looking ahead and down.
	local sweepY = top + height * 0.25
	local offset = side * halfShort * 0.35
	local from = Vector3.new(floor.X, sweepY, floor.Z) - axis * halfLong * 1.05 + offset
	local to = Vector3.new(floor.X, sweepY, floor.Z) + axis * halfLong * 0.55 + offset
	table.insert(shots, dolly("sweep", timing.sweep, 50, from, to, floor - axis * halfLong * 0.3, floor + axis * halfLong))

	-- 3. Rival: their spawns, from the middle of the map.
	if area.rival then
		local rival = area.rival
		local toward = flat(floor - rival)
		local a = angleOf(toward) - math.rad(20)
		table.insert(shots, orbitShot("rival", timing.rival, 45, {
			center = rival + Vector3.new(0, 2, 0),
			radius = math.max(halfShort * 0.55, 30) * ORBIT_PULL,
			height = top + height * 0.1,
			fromAngle = a,
			toAngle = a + math.rad(40),
		}))
	end

	-- 4. Home: down onto the player, ending behind them where play starts.
	if area.player then
		local player = area.player
		local look = flat(player.LookVector)
		local feet = player.Position
		local high = feet - look * 30 + Vector3.new(0, math.max(top - feet.Y, 0) + height * 0.5, 0)
		local behind = feet - look * 12 + Vector3.new(0, 5, 0)
		table.insert(shots, dolly("home", timing.home, 55, high, behind, feet, feet + look * 20 + Vector3.new(0, 2, 0)))
	elseif area.home then
		local home = area.home
		local a = angleOf(flat(floor - home)) + math.rad(20)
		table.insert(shots, orbitShot("home", timing.home, 45, {
			center = home + Vector3.new(0, 2, 0),
			radius = math.max(halfShort * 0.55, 30) * ORBIT_PULL,
			height = top + height * 0.1,
			fromAngle = a,
			toAngle = a - math.rad(40),
		}))
	end
	return shots
end

-- The last shot of a hand-placed intro: round the player from their face to
-- behind them, looking at their head (Config/MapIntroConfig reveal).
function MapIntroShots.reveal(player: CFrame, spec: { duration: number, fov: number, radius: number, height: number, fromDegrees: number, toDegrees: number }): Shot
	local head = player.Position + Vector3.new(0, 1.5, 0)
	local facing = angleOf(flat(player.LookVector))
	local shot = orbitShot("reveal", spec.duration, spec.fov, {
		center = head,
		radius = spec.radius,
		height = head.Y + spec.height,
		fromAngle = facing + math.rad(spec.fromDegrees),
		toAngle = facing + math.rad(spec.toDegrees),
	})
	shot.clamp = true
	return shot
end

-- A hand-placed intro (Config/MapIntroConfig) in world space: its shots are
-- map-local (from the play area's floor centre) and written for a player on
-- the west side; `mirror` flips them for the east side (X -> -X, or X and Z
-- on a point-symmetric map, spec.pointSymmetric: its east half is the west
-- one turned 180 degrees). The reveal round the player closes it when there
-- is a player.
function MapIntroShots.authored(spec: any, floor: Vector3, mirror: boolean, player: CFrame?): { Shot }
	local turn = mirror and spec.pointSymmetric == true
	local function world(v: Vector3): Vector3
		return floor + Vector3.new(if mirror then -v.X else v.X, v.Y, if turn then -v.Z else v.Z)
	end
	local shots: { Shot } = {}
	for _, item in spec.shots do
		table.insert(shots, dolly(item.name, item.duration, item.fov, world(item.from), world(item.to), world(item.lookFrom), world(item.lookTo)))
	end
	if player and spec.reveal then
		table.insert(shots, MapIntroShots.reveal(player, spec.reveal))
	end
	return shots
end

-- Camera frame of a shot at alpha (0..1, clamped).
function MapIntroShots.sample(shot: Shot, alpha: number): CFrame
	local t = ease(math.clamp(alpha, 0, 1))
	local orbit = shot.orbit
	if orbit then
		local angle = orbit.fromAngle + (orbit.toAngle - orbit.fromAngle) * t
		local position = Vector3.new(orbit.center.X + math.cos(angle) * orbit.radius, orbit.height, orbit.center.Z + math.sin(angle) * orbit.radius)
		return CFrame.lookAt(position, orbit.center)
	end
	return CFrame.lookAt(shot.from:Lerp(shot.to, t), shot.lookFrom:Lerp(shot.lookTo, t))
end

function MapIntroShots.total(shots: { Shot }): number
	local sum = 0
	for _, shot in shots do
		sum += shot.duration
	end
	return sum
end

-- The shots that fit in `budget` seconds (a match countdown): unchanged if
-- they fit, otherwise the first ones are dropped (the last one, onto the
-- player, always stays) and the rest shortened proportionally. Empty if not
-- even one shot fits.
function MapIntroShots.fit(shots: { Shot }, budget: number?): { Shot }
	local list = table.clone(shots)
	if budget == nil then
		return list
	end
	local minShot = MapIntroShots.Timing.minShot
	if budget < minShot or #list == 0 then
		return {}
	end
	if MapIntroShots.total(list) <= budget then
		return list
	end
	while #list > 1 and budget / #list < minShot do
		table.remove(list, 1)
	end
	local scale = budget / MapIntroShots.total(list)
	for index, shot in list do
		local copy = table.clone(shot)
		copy.duration = shot.duration * math.min(scale, 1)
		list[index] = copy
	end
	return list
end

-- Which shot is on screen at `elapsed` seconds, how far into it (0..1) and
-- how dark the dip to black is (0 = clear, 1 = black) around the cuts. Nil
-- once the shots are over.
function MapIntroShots.at(shots: { Shot }, elapsed: number): (number?, number, number)
	local cut = MapIntroShots.Timing.cut
	local start = 0
	for index, shot in shots do
		local finish = start + shot.duration
		if elapsed < finish then
			local into = elapsed - start
			local fadeIn = if into < cut then 1 - into / cut else 0
			local fadeOut = if finish - elapsed < cut then 1 - (finish - elapsed) / cut else 0
			return index, into / shot.duration, math.clamp(math.max(fadeIn, fadeOut), 0, 1)
		end
		start = finish
	end
	return nil, 1, 1
end

return MapIntroShots
