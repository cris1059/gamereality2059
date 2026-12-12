--!strict

-- Map weather: WeatherConfig, which maps play it (MapsConfig) and the pure
-- storm maths every client shares (Weather/StormSchedule). The rain, bolts
-- and sound themselves are client-side and checked by the Play QA.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local MapsConfig = require(root.Config.MapsConfig)
local GraphicsConfig = require(root.Config.GraphicsConfig)
local WeatherConfig = require(root.Config.WeatherConfig)
local StormSchedule = require(root.Weather.StormSchedule)
local BeaconPulse = require(root.Weather.BeaconPulse)

local WeatherTests = {}

local function expect(condition: boolean, message: string)
	if not condition then
		error("Weather test failed: " .. message, 2)
	end
end

local function near(a: number, b: number, tolerance: number): boolean
	return math.abs(a - b) <= tolerance
end

function WeatherTests.run(): { passed: number, total: number }
	local passed = 0
	local total = 0
	local function case(name: string, body: () -> ())
		total += 1
		local ok, problem = pcall(body)
		if ok then
			passed += 1
		else
			warn("[REALITY 2059] Weather / " .. name .. ": " .. tostring(problem))
		end
	end

	local storm = (WeatherConfig.Presets :: any).tormenta
	local lightning = storm.lightning
	-- a fixed, realistic server time (Dec 2026) and two copy names
	local T0 = 1796400000
	local seedA = StormSchedule.seed("ElAliviadero_Partida1")
	local seedB = StormSchedule.seed("ElAliviadero_Entrenamiento")
	-- every strike of a long stretch (strikesBetween replays only the last 30 s)
	local function allStrikes(seed: number, from: number, to: number): { StormSchedule.Strike }
		local list = {}
		for slot = from, to - 1 do
			local strike = StormSchedule.strikeAt(lightning, seed, slot)
			if strike then
				table.insert(list, strike)
			end
		end
		return list
	end

	case("only El Aliviadero plays a storm (FROST//ZERO a light blizzard), with its own dark, foggy light", function()
		for name, info in MapsConfig.Maps :: any do
			if name == "ElAliviadero" or name == "AliviaderoDesborde" then -- the demo keeps its storm
				expect(info.weather == "tormenta", name .. " plays the storm")
			elseif name == "FrostZero" or name == "FrostDeshielo" then -- its test rework keeps the blizzard
				expect(info.weather == "ventisca", name .. " plays a light blizzard")
			else
				expect(info.weather == nil, name .. " has no weather")
			end
		end
		local preset = (MapsConfig.Lighting :: any)[(MapsConfig.Maps :: any).ElAliviadero.lighting]
		expect(preset ~= nil, "its lighting preset exists")
		local density = preset.atmosphere.Density
		expect(density >= 0.36 and density <= 0.5, "thick fog that still lets you see mid distance (" .. density .. ")")
		-- By day the sky lights that fog and the backdrop glows bright blue
		-- (checked 2026-12-06): the storm is at night.
		local clock = preset.lighting.ClockTime
		expect(clock >= 20 or clock <= 4, "the storm is at night (" .. clock .. ")")
		expect(preset.lighting.Brightness < 1.2, "overcast: weak sun")
		expect(preset.colorCorrection ~= nil and preset.colorCorrection.Saturation < 0, "storm colours are muted")
	end)

	case("textures and sounds are asset ids", function()
		for key, id in storm.textures do
			expect(string.match(id, "^rbxassetid://%d+$") ~= nil, "texture " .. key)
		end
		local count = 0
		for _, list in { storm.sounds.rainOutside, storm.sounds.cracks, storm.sounds.rumbles } do
			for _, id in list do
				expect(string.match(id, "^rbxassetid://%d+$") ~= nil, "sound " .. id)
				count += 1
			end
		end
		expect(count >= 10, "enough thunder variety")
		for _, profile in GraphicsConfig.Profiles :: any do
			expect(type(profile.weather) == "number" and profile.weather > 0 and profile.weather <= 1, profile.name .. " weather scale")
		end
	end)

	case("the schedule is deterministic per copy", function()
		local a = allStrikes(seedA, T0, T0 + 300)
		local again = allStrikes(seedA, T0, T0 + 300)
		local b = allStrikes(seedB, T0, T0 + 300)
		expect(#a == #again, "same strikes twice")
		for index, strike in a do
			local other = again[index]
			expect(strike.time == other.time and strike.angle == other.angle and strike.seed == other.seed, "strike " .. index)
		end
		local same = #a == #b
		if same then
			for index, strike in a do
				same = same and strike.time == b[index].time
			end
		end
		expect(not same, "two copies get different storms")
		expect(StormSchedule.seed("abc") == StormSchedule.seed("abc"), "stable seed")
	end)

	case("a strong storm: lightning every few seconds, never a flood", function()
		local count, bolts, close = 0, 0, 0
		local minute = {}
		for copy, seed in { seedA, seedB } do
			for _, strike in allStrikes(seed, T0, T0 + 1800) do
				count += 1
				if strike.kind == "bolt" then
					bolts += 1
				end
				if strike.close then
					close += 1
				end
				-- per copy: each map copy has its own storm
				local m = copy * 1000 + math.floor((strike.time - T0) / 60)
				minute[m] = (minute[m] or 0) + 1
			end
		end
		local perMinute = count / 60
		expect(perMinute >= 3 and perMinute <= 14, string.format("%.1f strikes a minute", perMinute))
		expect(bolts > count * 0.3 and bolts < count * 0.6, "about half are visible bolts")
		expect(close > 0 and close < bolts * 0.3, "a few close strikes")
		for m, n in minute do
			expect(n <= 24, "minute " .. m .. " has " .. n .. " strikes")
		end
	end)

	case("strikes land outside the play area, at sane distances", function()
		for _, strike in allStrikes(seedA, T0, T0 + 3600) do
			local d = StormSchedule.offset(strike).Magnitude
			expect(near(d, strike.distance, 1e-3), "offset matches distance")
			if strike.kind == "bolt" then
				-- El Aliviadero's corner is ~404 studs from its centre
				expect(d >= 420 and d <= lightning.distance.Max + 1, "bolt at " .. d)
				expect(strike.cloudBase >= lightning.cloudBase.Min and strike.cloudBase <= lightning.cloudBase.Max, "cloud base")
			else
				expect(d >= lightning.sheetDistance.Min, "cloud flash far away")
			end
			expect(strike.strength > 0 and strike.strength <= 1, "strength 0..1")
			expect(#strike.pulses >= 1 and #strike.pulses <= 4, "1..4 strokes")
		end
	end)

	case("strikesBetween splits cleanly and catches up only 30 s", function()
		-- every slot's strike, straight from strikeAt
		local whole = {}
		for slot = T0, T0 + 119 do
			local strike = StormSchedule.strikeAt(lightning, seedA, slot)
			if strike then
				table.insert(whole, strike)
			end
		end
		expect(#whole > 0, "some strikes in two minutes")
		local parts = 0
		local t = T0
		while t < T0 + 120 do
			local step = 0.0167 * (1 + (t * 7) % 3)
			parts += #StormSchedule.strikesBetween(lightning, seedA, t, math.min(t + step, T0 + 120))
			t += step
		end
		expect(parts == #whole, "frame by frame = all at once (" .. parts .. " vs " .. #whole .. ")")
		local late = StormSchedule.strikesBetween(lightning, seedA, T0, T0 + 3600)
		for _, strike in late do
			expect(strike.time > T0 + 3600 - 31, "no replay older than 30 s")
		end
	end)

	case("the flash flickers with its strokes and dies out", function()
		local strike = nil
		for _, candidate in allStrikes(seedA, T0, T0 + 600) do
			if candidate.kind == "bolt" and #candidate.pulses >= 2 then
				strike = candidate
				break
			end
		end
		expect(strike ~= nil, "a multi-stroke bolt in ten minutes")
		local s = strike :: StormSchedule.Strike
		expect(StormSchedule.flash(s, -0.01) == 0, "dark before")
		expect(StormSchedule.flash(s, 0.012) > 0.6, "bright at the first stroke")
		local second = s.pulses[2].at
		local dip = StormSchedule.flash(s, second - 0.001)
		local peak = StormSchedule.flash(s, second + 0.012)
		expect(peak > dip, "the next stroke flashes again")
		expect(StormSchedule.flash(s, StormSchedule.duration(s)) < 0.02, "dark at the end")
		for i = 0, 100 do
			local level = StormSchedule.flash(s, i * 0.02)
			expect(level >= 0 and level <= 1, "0..1")
		end
	end)

	case("thunder arrives at the speed of sound", function()
		-- 1225 studs = 343 m: one second
		expect(near(StormSchedule.thunderDelay(1225, 343), 1, 1e-3), "343 m in 1 s")
		expect(StormSchedule.thunderDelay(0, 343) == 0, "no delay at 0")
		local far = StormSchedule.thunderDelay(lightning.sheetDistance.Max, lightning.speedOfSound)
		expect(far > 2 and far < 6, "distant rumble a few seconds late")
	end)

	case("a bolt is one connected channel from cloud to ground, with branches", function()
		local top = Vector3.new(500, 520, 0)
		local bottom = Vector3.new(560, 0, 30)
		local segments = StormSchedule.bolt(12345, top, bottom, 6)
		local again = StormSchedule.bolt(12345, top, bottom, 6)
		expect(#segments == #again, "same seed, same bolt")
		local main = {}
		local branches = 0
		for _, segment in segments do
			if segment.level == 0 then
				table.insert(main, segment)
			else
				branches += 1
				expect(segment.width < 1, "branches are thinner")
			end
		end
		expect(#main == 64, "2^6 main pieces, got " .. #main)
		expect((main[1].a - top).Magnitude < 1e-3, "starts at the cloud base")
		expect((main[#main].b - bottom).Magnitude < 1e-3, "ends on the ground")
		for index = 2, #main do
			expect((main[index].a - main[index - 1].b).Magnitude < 1e-3, "connected at " .. index)
		end
		for _, segment in main do
			local side = Vector3.new(segment.a.X - 530, 0, segment.a.Z - 15).Magnitude
			expect(side < 260, "the channel wanders, it does not fly off")
		end
		expect(#segments < 400, "bounded beam count, got " .. #segments)
		local total = 0
		for seed = 1, 20 do
			for _, segment in StormSchedule.bolt(seed, top, bottom, 6) do
				if segment.level > 0 then
					total += 1
				end
			end
		end
		expect(total > 20, "bolts branch")
		expect(branches >= 0, "branches counted")
	end)

	case("gusts vary between calm and strong", function()
		local low, high = 1, 0
		for i = 0, 600 do
			local g = StormSchedule.gust(T0 + i * 0.5, storm.wind.gustPeriod, seedA)
			expect(g >= 0 and g <= 1, "0..1")
			low = math.min(low, g)
			high = math.max(high, g)
		end
		expect(high - low > 0.4, "gusts come and go")
	end)

	case("red obstruction lights flash, each mesh in its own phase", function()
		local beacons = storm.beacons
		expect(beacons ~= nil and beacons.on < beacons.period, "a flash is shorter than its cycle")
		expect(BeaconPulse.level(-0.1, beacons.on) == 0 and BeaconPulse.level(beacons.on, beacons.on) == 0, "dark outside the flash")
		expect(BeaconPulse.level(beacons.on * 0.4, beacons.on) == 1, "full in the middle of the flash")
		local lit, samples = 0, 400
		for i = 0, samples - 1 do
			local level = BeaconPulse.at(T0 + i * beacons.period / samples, "AL__Neon_Rojo__FO070", beacons.period, beacons.on)
			expect(level >= 0 and level <= 1, "0..1")
			if level > 0 then
				lit += 1
			end
		end
		expect(math.abs(lit / samples - beacons.on / beacons.period) < 0.03, "lit for `on` seconds of every cycle")
		expect(BeaconPulse.phase("AL__Neon_Rojo__FO070") == BeaconPulse.phase("AL__Neon_Rojo__FO070"), "phase is stable")
		local gap = math.abs(BeaconPulse.phase("AL__Neon_Rojo__FO070") - BeaconPulse.phase("AL__Neon_Rojo__FO071"))
		expect(math.min(gap, 1 - gap) > 0.15, "neighbouring meshes flash at different times")
		expect(string.match("AL__Neon_Rojo__FO070", beacons.pattern) ~= nil and string.match("PD__Neon_Rojo__Pr073", beacons.pattern) == nil, "only El Aliviadero's red lamps")
	end)

	return { passed = passed, total = total }
end

return WeatherTests
