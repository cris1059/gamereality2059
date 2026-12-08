--!strict

-- El Aliviadero: its generated data (Maps/ElAliviaderoData) and how the game
-- offers it (MapsConfig, MatchConfig.Training). The built map itself is
-- checked by the Play QA (ServerStorage.Maps.ElAliviadero).

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local MapsConfig = require(root.Config.MapsConfig)
local MatchConfig = require(root.Config.MatchConfig)
local Data = require(script.Parent.Parent.Maps.ElAliviaderoData)
local ElAliviadero = require(script.Parent.Parent.Maps.ElAliviadero)

local ElAliviaderoTests = {}

local function expect(condition: boolean, message: string)
	if not condition then
		error("El Aliviadero test failed: " .. message, 2)
	end
end

local function inside(point: Vector3, margin: number): boolean
	local half = Data.Footprint / 2
	return math.abs(point.X) <= half.X + margin and math.abs(point.Z) <= half.Z + margin
end

function ElAliviaderoTests.run(): { passed: number, total: number }
	local passed = 0
	local total = 0
	local function case(name: string, body: () -> ())
		total += 1
		local ok, problem = pcall(body)
		if ok then
			passed += 1
		else
			warn("[REALITY 2059] El Aliviadero / " .. name .. ": " .. tostring(problem))
		end
	end

	case("data counts", function()
		expect(#Data.Solids == 200, "200 collision solids, got " .. #Data.Solids)
		expect(#Data.Ring == 48, "48 ring segments, got " .. #Data.Ring)
		expect(#Data.Lights == 26, "26 work lights, got " .. #Data.Lights)
		expect(math.abs(Data.StudsPerMetre - 1 / 0.28) < 1e-6, "1 stud = 0.28 m")
	end)

	case("solids inside the footprint", function()
		for index, solid in Data.Solids :: { any } do
			expect(inside(solid.cframe.Position, 2), "solid " .. index .. " outside the footprint")
			expect(solid.size.X > 0 and solid.size.Y > 0 and solid.size.Z > 0, "solid " .. index .. " has no size")
		end
	end)

	case("five spawns a side, on the floor, facing the point", function()
		for team, sign in { A = -1, B = 1 } do
			local info = (Data.Spawns :: any)[team]
			expect(info ~= nil and #info.points == 5, "team " .. team .. " needs 5 spawns")
			expect(info.facing:Dot(Vector3.new(-sign, 0, 0)) > 0.99, "team " .. team .. " faces the centre")
			for _, p in info.points do
				local at = Vector3.new(p[1], p[2], p[3])
				expect(inside(at, 0) and math.abs(p[2]) < 0.01, "spawn on the yard floor")
				expect(math.sign(p[1]) == sign and math.abs(p[1]) > 250, "team " .. team .. " spawns in its own room")
			end
		end
	end)

	case("capture zone in the middle, inside its ring", function()
		local capture = Data.Capture
		expect(capture.center.Magnitude < 0.01, "capture at the centre")
		expect(capture.radius > 25 and capture.radius < 40, "radius about 32 studs (9 m)")
		for _, segment in Data.Ring :: { any } do
			local distance = Vector3.new(segment.cframe.X, 0, segment.cframe.Z).Magnitude
			expect(math.abs(distance - capture.radius) < 2, "ring segment on the zone's edge")
		end
	end)

	case("lid above every solid", function()
		for _, solid in Data.Solids :: { any } do
			local top = solid.cframe.Y + solid.size.Y / 2
			expect(top <= Data.LidHeight + 0.01, "a solid pokes through the lid")
		end
		expect(Data.LidHeight <= Data.Footprint.Y, "lid inside the play area")
	end)

	case("materials: neon ones flagged, textured ones not", function()
		local materials = Data.Materials :: any
		expect(materials.Hormigon ~= nil and not materials.Hormigon.neon, "Hormigon is textured")
		expect(materials.Neon_Cian ~= nil and materials.Neon_Cian.neon == true, "Neon_Cian is neon")
		expect(materials.Neon_LED ~= nil and materials.Neon_Lampara ~= nil, "the yard lights' neon")
	end)

	case("offered in training, with its own slot and lighting", function()
		local info = (MapsConfig.Maps :: any).ElAliviadero
		expect(info ~= nil and info.name == "EL ALIVIADERO", "MapsConfig entry")
		local preset = (MapsConfig.Lighting :: any)[info.lighting]
		expect(preset ~= nil and preset.lighting ~= nil and preset.atmosphere ~= nil, "its lighting preset")
		expect(table.find(MapsConfig.Order, "ElAliviadero") ~= nil, "in the picker's order")
		local slots = {}
		local mine = nil
		for _, entry in MatchConfig.Training.Maps do
			expect(slots[entry.slot] == nil, "training slot " .. entry.slot .. " used twice")
			slots[entry.slot] = true
			if entry.map == "ElAliviadero" then
				mine = entry.slot
			end
		end
		expect(mine ~= nil and mine < 0, "a training slot of its own (negative: clear of the match slots)")
		expect(MatchConfig.SlotSpacing >= Data.Footprint.X + 200, "slots far enough apart for its width")
		-- its backdrop (hills up to BackdropExtent from the centre) must not reach the next slot's
		expect(MatchConfig.SlotSpacing >= 2 * ElAliviadero.BackdropExtent + 200, "slots far enough apart for its backdrop")
		-- and no slot near the city or the map workshop (z 2500)
		expect(MatchConfig.SlotOrigin.Z - ElAliviadero.BackdropExtent > 2500 + 1000, "match slots clear of the workshop")
	end)

	case("in the match rotation, with the hack console on the point", function()
		expect(table.find(MatchConfig.Maps, "ElAliviadero") ~= nil, "MatchConfig.Maps lists it")
		local props = (MapsConfig.Maps :: any).ElAliviadero.props
		expect(props ~= nil and #props == 1 and props[1].prop == "HackConsole", "one hack console")
		local at = props[1].position
		expect(Vector3.new(at.X, 0, at.Z).Magnitude < Data.Capture.radius - 4, "inside the capture ring")
		expect(at.Y >= 0 and at.Y < 1, "standing on the valve plates")
	end)

	case("its hills are repainted light enough to read in the storm", function()
		-- a stand-in backdrop: one dark hill mesh and one textured part left alone
		local map = Instance.new("Model")
		local visual = Instance.new("Folder")
		visual.Name = "Visual"
		visual.Parent = map
		local backdrop = Instance.new("Folder")
		backdrop.Name = "Fondo"
		backdrop.Parent = visual
		local hill = Instance.new("Part")
		hill.Name = "AL__Roca__1"
		hill.Color = Color3.fromRGB(74, 76, 80)
		hill.Parent = backdrop
		local textured = Instance.new("MeshPart")
		textured.Name = "AL__Roca__2"
		textured.Color = Color3.fromRGB(10, 10, 10)
		Instance.new("SurfaceAppearance").Parent = textured
		textured.Parent = backdrop
		expect(ElAliviadero.RepaintBackdrop(map) == 1, "one part repainted")
		local _, _, v = hill.Color:ToHSV()
		expect(v >= 0.5, "the hill is light grey")
		expect(hill.Material == Enum.Material.Slate, "still rock")
		expect(textured.Color == Color3.fromRGB(10, 10, 10), "textured parts keep their look")
		expect(ElAliviadero.RepaintBackdrop(map) == 0, "a second pass changes nothing")
		map:Destroy()
	end)

	return { passed = passed, total = total }
end

return ElAliviaderoTests
