--!strict

-- PLAZA DESVELO: its generated data (Maps/PlazaDesveloData), how the game
-- offers it (MapsConfig, MatchConfig, MapIntroConfig) and, once built, the map
-- in ServerStorage.Maps.PlazaDesvelo. It predates the map standard
-- (assets-source/maps/ESTANDARES_MAPAS.md): 3 studs per metre, 96 x 64 m, one
-- floor and not mirror-symmetric. These cases pin what it does follow.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerStorage = game:GetService("ServerStorage")
local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local MapsConfig = require(root.Config.MapsConfig)
local MatchConfig = require(root.Config.MatchConfig)
local MapIntroConfig = require(root.Config.MapIntroConfig)
local Data = require(script.Parent.Parent.Maps.PlazaDesveloData)
local PlazaDesvelo = require(script.Parent.Parent.Maps.PlazaDesvelo)

local PlazaDesveloTests = {}

local function expect(condition: boolean, message: string)
	if not condition then
		error("Plaza Desvelo test failed: " .. message, 2)
	end
end

local function inside(point: Vector3, margin: number): boolean
	local half = Data.Footprint / 2
	return math.abs(point.X) <= half.X + margin and math.abs(point.Z) <= half.Z + margin
end

local function same(a: Color3, b: Color3): boolean
	return math.abs(a.R - b.R) < 0.01 and math.abs(a.G - b.G) < 0.01 and math.abs(a.B - b.B) < 0.01
end

function PlazaDesveloTests.run(): { passed: number, total: number }
	local passed = 0
	local total = 0
	local function case(name: string, body: () -> ())
		total += 1
		local ok, problem = pcall(body)
		if ok then
			passed += 1
		else
			warn("[REALITY 2059] Plaza Desvelo / " .. name .. ": " .. tostring(problem))
		end
	end

	case("data: scale, footprint and counts", function()
		expect(Data.StudsPerMetre == 3, "3 studs per metre")
		expect(Data.Footprint.X == 288 and Data.Footprint.Z == 192, "96 x 64 m")
		expect(#Data.Walls > 50 and #Data.Floors > 10, "walls and floors")
		expect(#Data.LowCover > 0 and #Data.HighCover > 0, "low and high cover")
		expect(#Data.Lights > 0, "lights")
	end)

	case("solids inside the footprint and under the lid", function()
		for _, list in { Data.Walls, Data.Floors, Data.LowCover, Data.HighCover, Data.Props } :: { any } do
			for index, b in list do
				expect(inside(Vector3.new(b[1], 0, b[3]), 2), "box " .. index .. " outside the footprint")
				expect(b[4] > 0 and b[5] > 0 and b[6] > 0, "box " .. index .. " has no size")
				expect(b[2] + b[5] / 2 <= Data.WallHeight + 0.01, "box " .. index .. " pokes through the lid")
			end
		end
	end)

	case("mirror-symmetric collision outside the spawn lobbies (what it covers, not how it is cut)", function()
		-- 1-stud cells: the highest obstacle on each; the hotel and cinema lobbies
		-- (|x| > 105 studs, 35 m) keep their own furniture
		local heights: { [number]: number } = {}
		local half = Data.Footprint / 2
		local columns = math.floor(Data.Footprint.X)
		for _, list in { Data.Walls, Data.LowCover, Data.HighCover, Data.Props } :: { any } do
			for _, b in list do
				local topY = b[2] + b[5] / 2
				for i = math.floor(b[1] - b[4] / 2 + half.X + 0.5), math.ceil(b[1] + b[4] / 2 + half.X - 0.5) - 1 do
					for j = math.floor(b[3] - b[6] / 2 + half.Z + 0.5), math.ceil(b[3] + b[6] / 2 + half.Z - 0.5) - 1 do
						local k = j * columns + i
						heights[k] = math.max(heights[k] or 0, topY)
					end
				end
			end
		end
		local different = 0
		for j = 0, math.floor(Data.Footprint.Z) - 1 do
			for i = 0, columns - 1 do
				local x = i + 0.5 - half.X
				if math.abs(x) <= 105 then
					local a = heights[j * columns + i] or 0
					local b = heights[j * columns + (columns - 1 - i)] or 0
					if math.abs(a - b) > 0.1 then
						different += 1
					end
				end
			end
		end
		expect(different == 0, different .. " cells differ from their x -> -x twin")
	end)

	case("five spawns a side, A west and B east, facing the centre", function()
		for team, sign in { A = -1, B = 1 } do
			local info = (Data.Spawns :: any)[team]
			expect(info ~= nil and #info.points == 5, "team " .. team .. " needs 5 spawns")
			expect(info.facing:Dot(Vector3.new(-sign, 0, 0)) > 0.99, "team " .. team .. " faces the centre")
			for _, p in info.points do
				expect(inside(Vector3.new(p[1], p[2], p[3]), 0) and math.abs(p[2]) < 0.01, "spawn on the floor")
				expect(math.sign(p[1]) == sign and math.abs(p[1]) > 100, "team " .. team .. " spawns at its own end")
			end
		end
	end)

	case("capture zone in the middle", function()
		expect(Data.Capture.center.Magnitude < 0.01, "capture at the centre")
		expect(Data.Capture.radius > 10 and Data.Capture.radius < 30, "radius about 6 m")
	end)

	case("team trims in the game's team colours (A cyan west, B magenta east)", function()
		expect(same(PlazaDesvelo.TeamColors.A, MatchConfig.Teams.A.color), "team A's colour")
		expect(same(PlazaDesvelo.TeamColors.B, MatchConfig.Teams.B.color), "team B's colour")
		-- a stand-in map: one trim of each side and a mesh that is not a trim
		local map = Instance.new("Model")
		local visual = Instance.new("Folder")
		visual.Name = "Visual"
		visual.Parent = map
		local west = Instance.new("Part")
		west.Name = "PD__Equipo_O__Su011"
		west.Parent = visual
		local east = Instance.new("Part")
		east.Name = "PD__Equipo_E__Su009"
		east.Parent = visual
		local other = Instance.new("Part")
		other.Name = "PD__Charco__Su005"
		other.Color = Color3.fromRGB(1, 2, 3)
		other.Parent = visual
		expect(PlazaDesvelo.PaintTeams(map) == 2, "two trims painted")
		expect(same(west.Color, MatchConfig.Teams.A.color) and west.Material == Enum.Material.Neon, "west trim: team A neon")
		expect(same(east.Color, MatchConfig.Teams.B.color) and east.Material == Enum.Material.Neon, "east trim: team B neon")
		expect(other.Color == Color3.fromRGB(1, 2, 3), "other meshes left alone")
		map:Destroy()
	end)

	case("offered in matches and training, with the hack console on the plaza", function()
		local info = (MapsConfig.Maps :: any).PlazaDesvelo
		expect(info ~= nil and info.id == "plaza_desvelo", "MapsConfig entry")
		expect((MapsConfig.Lighting :: any)[info.lighting] ~= nil, "its lighting preset")
		expect(table.find(MapsConfig.Order, "PlazaDesvelo") ~= nil, "in the picker's order")
		expect(table.find(MatchConfig.Maps, "PlazaDesvelo") ~= nil, "in the match rotation")
		local mine = nil
		for _, entry in MatchConfig.Training.Maps do
			if entry.map == "PlazaDesvelo" then
				mine = entry.slot
			end
		end
		expect(mine ~= nil and mine < 0, "a training slot of its own")
		local props = info.props
		expect(props ~= nil and #props == 1 and props[1].prop == "HackConsole", "one hack console")
		local at = props[1].position
		expect(Vector3.new(at.X, 0, at.Z).Magnitude < Data.Capture.radius, "the console inside the zone")
	end)

	case("intro: shots inside the map, under the facades", function()
		local spec = (MapIntroConfig :: any).PlazaDesvelo
		expect(spec ~= nil and #spec.shots > 0, "intro shots")
		for _, item in spec.shots do
			for _, v in { item.from, item.to } do
				expect(inside(v, 0) and v.Y >= 0 and v.Y <= 40, item.name .. " out of the map")
			end
		end
	end)

	case("cloned props (v5): on a facade wall, upright, above the street", function()
		local counts = {}
		for kind, places in (Data :: any).Clones do
			counts[kind] = #places
			for index, place in places do
				local at = place.Position
				local name = kind .. " " .. index
				expect(inside(at, 0) and at.Y >= 9, name .. " inside the map, above the shops")
				expect(place.UpVector.Y > 0.999, name .. " upright")
				local near = math.huge
				for _, w in Data.Walls do
					local dx = math.max(math.abs(at.X - w[1]) - w[4] / 2, 0)
					local dz = math.max(math.abs(at.Z - w[3]) - w[6] / 2, 0)
					near = math.min(near, math.sqrt(dx * dx + dz * dz))
				end
				expect(near < 0.5, name .. " against a facade wall")
			end
		end
		expect(counts.Balcon == 32 and (counts.Aire or 0) + (counts.AireSoporte or 0) == 25, "32 balconies, 25 AC units")
	end)

	-- The built map (only once its models are inserted and Build() has run).
	local maps = ServerStorage:FindFirstChild("Maps")
	local built = maps and maps:FindFirstChild("PlazaDesvelo")
	if built then
		case("built map: meshes, team trims, collision, spawns, zone", function()
			local visual = built:FindFirstChild("Visual")
			expect(visual ~= nil and #visual:GetChildren() > 400, "Visual meshes")
			local trims = { A = 0, B = 0 }
			for _, part in visual:GetDescendants() do
				if part:IsA("BasePart") then
					expect(not part.CanCollide and not part.CanQuery, part:GetFullName() .. " must not collide")
					if string.match(part.Name, "^PD__Equipo_O__") then
						trims.A += 1
						expect(same(part.Color, MatchConfig.Teams.A.color), part.Name .. " in team A's colour")
					elseif string.match(part.Name, "^PD__Equipo_E__") then
						trims.B += 1
						expect(same(part.Color, MatchConfig.Teams.B.color), part.Name .. " in team B's colour")
					end
				end
			end
			expect(trims.A > 0 and trims.B > 0, "both team trims")
			local lid = built.Geometry:FindFirstChild("Techo") :: BasePart
			local origin = CFrame.new(lid.Position - Vector3.new(0, Data.WallHeight + 0.5, 0))
			local clones = visual:FindFirstChild("Clones")
			expect(clones ~= nil and #clones:GetChildren() == 57, "57 cloned props in Visual.Clones")
			for _, holder in (clones :: Instance):GetChildren() do
				local kind, index = string.match(holder.Name, "^(%a+)_(%d+)$")
				local place = kind and ((Data :: any).Clones[kind] or {})[tonumber(index)]
				expect(place ~= nil, holder.Name .. " has a frame in Data.Clones")
				local centre = (holder :: Model):GetBoundingBox().Position
				local offset = (origin * place).Position - centre
				expect(Vector3.new(offset.X, 0, offset.Z).Magnitude < 6, holder.Name .. " at its frame")
			end
			expect(#built.Spawns.TeamA:GetChildren() == 5 and #built.Spawns.TeamB:GetChildren() == 5, "spawn pads")
			expect(built.Objectives:FindFirstChild("CaptureZone") ~= nil, "capture zone")
		end)
	end

	return { passed = passed, total = total }
end

return PlazaDesveloTests
