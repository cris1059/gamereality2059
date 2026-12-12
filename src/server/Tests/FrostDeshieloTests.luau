--!strict

-- FROST//ZERO · DESHIELO (test rework, 2026-12-12): its generated data
-- (FROST//ZERO's size and spawns, ice shafts on the routes, v2: the drill tower
-- on an island ringed by a moat with four mechanical walkways, the new platform
-- and hut with stairs or a step, double-jump shortcuts and perches, caps on the
-- edge buildings so nobody climbs out) and
-- how the game offers it next to FROST//ZERO, which stays the default.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local MapsConfig = require(root.Config.MapsConfig)
local MatchConfig = require(root.Config.MatchConfig)
local MapIntroConfig = require(root.Config.MapIntroConfig)
local Data = require(script.Parent.Parent.Maps.FrostDeshieloData) :: any
local FrostZeroData = require(script.Parent.Parent.Maps.FrostZeroData) :: any
local FrostDeshielo = require(script.Parent.Parent.Maps.FrostDeshielo) :: any

local Tests = {}

local function expect(condition: boolean, message: string)
	if not condition then
		error("DESHIELO test failed: " .. message, 2)
	end
end

function Tests.run(): { passed: number, total: number }
	local passed, total = 0, 0
	local function case(name: string, body: () -> ())
		total += 1
		local ok, problem = pcall(body)
		if ok then
			passed += 1
		else
			warn("[REALITY 2059] DESHIELO / " .. name .. ": " .. tostring(problem))
		end
	end
	local spm = Data.StudsPerMetre

	-- the highest level collidable top over the plan point (x east, y north, metres), or nil
	local function topAt(x: number, y: number): number?
		local best: number? = nil
		local at = Vector3.new(x * spm, 0, -y * spm)
		for _, solid in Data.Solids do
			local cf, size = solid.cframe, solid.size
			if solid.wedge or solid.cylinder or solid.ball or math.abs(cf.UpVector.Y) < 0.99 then
				continue
			end
			local flat = CFrame.new(cf.Position.X, 0, cf.Position.Z) * cf.Rotation
			local o = flat:PointToObjectSpace(at)
			if math.abs(o.X) <= size.X / 2 and math.abs(o.Z) <= size.Z / 2 then
				local top = (cf.Position.Y + size.Y / 2) / spm
				if not best or top > (best :: number) then
					best = top
				end
			end
		end
		return best
	end
	local function near(value: number?, target: number, tolerance: number): boolean
		return value ~= nil and math.abs((value :: number) - target) <= tolerance
	end

	case("FROST//ZERO's size, spawns and point", function()
		expect(Data.Footprint == FrostZeroData.Footprint and Data.LidHeight == FrostZeroData.LidHeight, "same footprint and lid")
		for _, team in { "A", "B" } do
			local mine, theirs = Data.Spawns[team].points, FrostZeroData.Spawns[team].points
			expect(#mine == 5 and #mine == #theirs, "five spawns " .. team)
			for i, p in mine do
				expect(p[1] == theirs[i][1] and p[3] == theirs[i][3], "spawn " .. team .. i .. " where FROST//ZERO has it")
			end
		end
		expect(Data.Capture.radius == FrostZeroData.Capture.radius and #Data.Ring == 48, "capture radius 9 m, 48 ring segments")
		expect(#Data.Solids == 1366, "1366 solids (" .. #Data.Solids .. ")")
	end)

	case("ice shafts on the routes, mirrored, none near a spawn", function()
		expect(#Data.Hazards == 30, "thirty kill volumes: six shafts and the moat's 24 (" .. #Data.Hazards .. ")")
		local west, east = 0, 0
		for _, h in Data.Hazards do
			local bottom = (h.cframe.Y - h.size.Y / 2) / spm
			local bed = topAt(h.cframe.X / spm, -h.cframe.Z / spm)
			expect(near(bed, bottom + 1, 0.05), h.name .. ": open over its centre down to the bed")
			expect(h.size.Y / spm >= 11.9, h.name .. ": deep (" .. h.size.Y / spm .. " m)")
			west += if h.cframe.X < 0 then 1 else 0
			east += if h.cframe.X > 0 then 1 else 0
			for _, team in { "A", "B" } do
				for _, p in Data.Spawns[team].points do
					local o = h.cframe:PointToObjectSpace(Vector3.new(p[1], h.cframe.Y, p[3]))
					expect(math.abs(o.X) > h.size.X / 2 + 10 or math.abs(o.Z) > h.size.Z / 2 + 10, "a spawn 3 m+ from " .. h.name)
				end
			end
		end
		expect(west == 15 and east == 15, "fifteen a side")
		for _, s in { -1, 1 } do
			expect((topAt(s * 59.5, -1.5) or 0) < -10, "the mill shaft in the yard")
			expect((topAt(s * 41.5, 35) or 0) < -10, "the crack on the glacier shelf")
			expect((topAt(s * 68.5, -43.5) or 0) < -10, "the sump in the crevasse")
			-- every shaft has a way round on foot
			expect(near(topAt(s * 60, 4.8), 0, 0.05) and near(topAt(s * 60, -7.8), 0, 0.05), "round the mill")
			expect(near(topAt(s * 41.5, 28), 3.5, 0.05), "round the glacier crack")
			expect(near(topAt(s * 68.5, -40.2), -3, 0.05) and near(topAt(s * 68.5, -47.8), -3, 0.05), "round the sump")
		end
	end)

	case("the drill tower is an island: a 4 m moat all round, four walkways in", function()
		local function polar(r: number, degrees: number): (number, number)
			local a = math.rad(degrees)
			return r * math.cos(a), r * math.sin(a)
		end
		local moat = 0
		for degrees = 0, 355, 5 do
			local fromWalkway = (degrees - 45) % 90
			if fromWalkway > 10 and fromWalkway < 80 then
				local ix, iy = polar(11.6, degrees)
				local ox, oy = polar(14.8, degrees)
				local ax, ay = polar(10.95, degrees)
				local bx, by = polar(15.45, degrees)
				expect((topAt(ix, iy) or 0) < -10 and (topAt(ox, oy) or 0) < -10, "moat at " .. degrees .. " degrees")
				expect(near(topAt(ax, ay), 0, 0.05) and near(topAt(bx, by), 0, 0.05), "island and rim at " .. degrees .. " degrees")
				moat += 1
			end
		end
		expect(moat >= 50, "the moat goes all round")
		for _, degrees in { 45, 135, 225, 315 } do
			for _, r in { 11.6, 13.2, 14.8 } do
				local x, y = polar(r, degrees)
				expect(near(topAt(x, y), 0.1, 0.05), "walkway deck at " .. degrees .. " degrees, r " .. r)
			end
		end
		local rails = 0
		for _, solid in Data.Solids do
			local size = solid.size / spm
			if math.abs(size.X - 4.6) < 0.01 and math.abs(size.Y - 1) < 0.01 and math.abs(size.Z - 0.1) < 0.01 then
				rails += 1
			end
		end
		expect(rails == 8, "a railing each side of each walkway (" .. rails .. ")")
		local info = (MapsConfig.Maps :: any).FrostDeshielo
		local at = info.props[1].position
		expect(Vector3.new(at.X, 0, at.Z).Magnitude / spm < 11.2, "the hack console stands on the island")
	end)

	case("more to climb, with stairs or a step for everybody", function()
		local stairs = 0
		for _, solid in Data.Solids do
			local p = solid.cframe.Position / spm
			if solid.wedge and math.abs(math.abs(p.X) - 48.5) < 0.1 and math.abs(p.Z - 8) < 0.1 then
				stairs += 1
			end
		end
		expect(stairs == 2, "stairs up to each drill platform")
		for _, s in { -1, 1 } do
			expect(near(topAt(s * 51, -12), 3, 0.05), "drill platform at +3 m")
			expect(near(topAt(s * 68, -19), 2.6, 0.05), "compressor hut at +2.6 m")
			expect(near(topAt(s * 65.4, -19), 1.2, 0.05), "a 1.2 m step up to the hut")
		end
	end)

	case("double-jump shortcuts (CORREDOR) and nobody climbs out", function()
		local attributes = FrostDeshielo ~= nil and FrostDeshielo.Build ~= nil
		expect(attributes, "the builder")
		for _, s in { -1, 1 } do
			-- platform (+3) to the HAB roof (+6.2): 3.2 m up, 4.6 m across, a double jump
			local roof = topAt(s * 40, -2)
			expect(near(roof, 6.2, 0.05), "HAB roof at 6.2 m")
			expect((roof :: number) - 3 > 2.4 and (roof :: number) - 3 < 3.6, "a double jump up, not a single one")
			-- v2: perches only a double jump reaches (no stairs, nothing to step from)
			for _, perch in { { 30, -20, 3.6, 0, "south lookout" }, { 28, 19, 3.8, 0, "north lookout" }, { 37, -45.5, 3, 0, "gantry crane" } } do
				local top = topAt(s * perch[1], perch[2])
				expect(near(top, perch[3], 0.05), perch[5] .. " at " .. perch[3] .. " m")
				expect(perch[3] - perch[4] > 2.4 and perch[3] - perch[4] < 3.9, perch[5] .. ": a double jump up")
			end
			expect((topAt(s * 37, -45.5 + 0.01) or 0) < 3.05 and near(topAt(s * 37.9, -45), 4, 0.05), "railings along the crane")
		end
		local blockers = Data.Blockers
		expect(#blockers == 9, "one cap per edge building (" .. #blockers .. ")")
		local halfX, halfZ = Data.Footprint.X / 2, Data.Footprint.Z / 2
		for _, b in blockers do
			expect(b.cframe.Y + b.size.Y / 2 >= Data.LidHeight, "a cap meets the lid")
			local p = b.cframe.Position
			expect(math.abs(p.X) > halfX - 30 * spm or math.abs(p.Z) > halfZ - 20 * spm, "only near the edge")
			expect(near(topAt(p.X / spm, -p.Z / spm), (p.Y - b.size.Y / 2) / spm, 0.05), "it sits on its building's top")
		end
	end)

	case("offered as a TEST next to FROST//ZERO, which stays the default", function()
		local info = (MapsConfig.Maps :: any).FrostDeshielo
		local original = (MapsConfig.Maps :: any).FrostZero
		expect(info ~= nil and string.find(info.name, "DESHIELO") ~= nil and string.find(info.mode, "TEST") ~= nil, "named DESHIELO, TEST tag")
		expect(info.lighting == original.lighting and info.weather == "ventisca", "FROST//ZERO's light and blizzard")
		local order = MapsConfig.Order
		local zero, mine = table.find(order, "FrostZero"), table.find(order, "FrostDeshielo")
		expect(zero ~= nil and mine ~= nil and mine > zero, "in the picker, after FROST//ZERO")
		expect(table.find(MatchConfig.Maps, "FrostZero") ~= nil and table.find(MatchConfig.Maps, "FrostDeshielo") ~= nil, "both in MatchConfig.Maps")
		local slot, modes, zeroSlot = nil, 0, nil
		for _, entry: any in MatchConfig.Training.Maps do
			if entry.map == "FrostDeshielo" then
				if entry.gameMode then
					modes += 1
				else
					slot = entry.slot
				end
			elseif entry.map == "FrostZero" and not entry.gameMode and not entry.variant then
				zeroSlot = entry.slot
			end
		end
		expect(slot == -6 and modes == 2, "training slot -6 and two mode cards")
		expect(zeroSlot == -4, "FROST//ZERO keeps its slot -4")
		expect(MatchConfig.SlotSpacing >= 2 * FrostDeshielo.BackdropExtent + 200, "slots far enough apart for its backdrop")
		expect((MapIntroConfig :: any).FrostDeshielo == (MapIntroConfig :: any).FrostZero, "FROST//ZERO's intro")
		expect(info.props ~= nil and #info.props == 1 and info.props[1].prop == "HackConsole", "the hack console")
		local at = info.props[1].position
		expect(Vector3.new(at.X, 0, at.Z).Magnitude < Data.Capture.radius - 4, "the console inside the ring")
	end)

	return { passed = passed, total = total }
end

return Tests
