--!strict

-- FROST//ZERO: its generated data (Maps/FrostZeroData), how the game offers it
-- (MapsConfig, MatchConfig, MapIntroConfig, WeatherConfig) and, once built,
-- the map in ServerStorage.Maps.FrostZero.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerStorage = game:GetService("ServerStorage")
local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local MapsConfig = require(root.Config.MapsConfig)
local MatchConfig = require(root.Config.MatchConfig)
local MapIntroConfig = require(root.Config.MapIntroConfig)
local WeatherConfig = require(root.Config.WeatherConfig)
local MapIntroShots = require(root.Intro.MapIntroShots)
local Data = require(script.Parent.Parent.Maps.FrostZeroData)
local FrostZero = require(script.Parent.Parent.Maps.FrostZero)
local ElAliviaderoData = require(script.Parent.Parent.Maps.ElAliviaderoData)

local FrostZeroTests = {}

local function expect(condition: boolean, message: string)
	if not condition then
		error("FROST//ZERO test failed: " .. message, 2)
	end
end

local function inside(point: Vector3, margin: number): boolean
	local half = Data.Footprint / 2
	return math.abs(point.X) <= half.X + margin and math.abs(point.Z) <= half.Z + margin
end

function FrostZeroTests.run(): { passed: number, total: number }
	local passed = 0
	local total = 0
	local function case(name: string, body: () -> ())
		total += 1
		local ok, problem = pcall(body)
		if ok then
			passed += 1
		else
			warn("[REALITY 2059] FROST//ZERO / " .. name .. ": " .. tostring(problem))
		end
	end

	case("same size and scale as El Aliviadero", function()
		expect(Data.Footprint == ElAliviaderoData.Footprint, "footprint 192 x 120 m")
		expect(Data.LidHeight == ElAliviaderoData.LidHeight, "lid at 64 studs")
		expect(math.abs(Data.StudsPerMetre - 1 / 0.28) < 1e-6, "1 stud = 0.28 m")
		expect(math.abs(Data.Capture.radius - ElAliviaderoData.Capture.radius) < 0.01, "capture radius 9 m")
		expect(math.abs(Data.Capture.height - ElAliviaderoData.Capture.height) < 0.01, "capture height 4 m")
	end)

	case("data counts", function()
		expect(#Data.Solids > 250, "collision solids, got " .. #Data.Solids)
		expect(#Data.Ring == 48, "48 ring segments, got " .. #Data.Ring)
		expect(#Data.Lights == 12, "12 work lights, got " .. #Data.Lights)
		expect(#Data.Training.weapons == 30 and #Data.Training.dummies == 5, "30 weapon pedestals and 5 dummies")
	end)

	case("solids inside the footprint and under the lid", function()
		local wedges = 0
		for index, solid in Data.Solids :: { any } do
			expect(inside(solid.cframe.Position, 4), "solid " .. index .. " outside the footprint")
			expect(solid.size.X > 0 and solid.size.Y > 0 and solid.size.Z > 0, "solid " .. index .. " has no size")
			expect(solid.cframe.Y + solid.size.Y / 2 <= Data.LidHeight + 15, "solid " .. index .. " far above the lid")
			if solid.wedge then
				wedges += 1
			end
		end
		expect(wedges >= 10, "ramps and stairs are wedges (" .. wedges .. ")")
	end)

	case("railings, fences and risers collide (nothing walk-through)", function()
		-- handrail segments are 0.1 m (0.357 stud) thick: stairs and ice bridges, both halves
		local rails, fences = 0, 0
		for _, solid in Data.Solids :: { any } do
			local s = solid.size
			if math.min(s.X, s.Z) < 0.4 and math.max(s.X, s.Z) > 1 and s.Y > 3 then
				rails += 1
			end
			-- the perimeter fence of balizas (0.2 m thick) along the west and east edges
			if math.abs(math.abs(solid.cframe.X) - 338.93) < 0.1 and math.abs(s.X - 0.714) < 0.01 then
				fences += 1
			end
		end
		expect(rails >= 40, "stair and bridge handrails collide, got " .. rails)
		expect(fences >= 4, "perimeter fences collide, got " .. fences)
	end)

	case("mirror-symmetric: every solid has its west-east twin", function()
		local index = {}
		local function key(p: Vector3): string
			return string.format("%d,%d,%d", math.round(p.X * 10), math.round(p.Y * 10), math.round(p.Z * 10))
		end
		for _, solid in Data.Solids :: { any } do
			index[key(solid.cframe.Position)] = true
		end
		for i, solid in Data.Solids :: { any } do
			local p = solid.cframe.Position
			expect(index[key(Vector3.new(-p.X, p.Y, p.Z))] == true, "solid " .. i .. " has no twin")
		end
	end)

	case("five spawns a side, in the west (A) and east (B) hangars, facing the centre", function()
		for team, sign in { A = -1, B = 1 } do
			local info = (Data.Spawns :: any)[team]
			expect(info ~= nil and #info.points == 5, "team " .. team .. " needs 5 spawns")
			expect(info.facing:Dot(Vector3.new(-sign, 0, 0)) > 0.99, "team " .. team .. " faces the centre")
			for _, p in info.points do
				expect(inside(Vector3.new(p[1], p[2], p[3]), 0) and math.abs(p[2]) < 0.01, "spawn on the ground")
				-- A: west end (x < 0); B: east end; both on the middle line (|z| < 10 m)
				expect(math.sign(p[1]) == sign and math.abs(p[1]) > 280 and math.abs(p[3]) < 36, "team " .. team .. " spawns in its hangar")
			end
		end
	end)

	case("capture zone in the middle, ring on the platform", function()
		expect(Data.Capture.center.Magnitude < 0.01, "capture at the centre")
		for _, segment in Data.Ring :: { any } do
			local distance = Vector3.new(segment.cframe.X, 0, segment.cframe.Z).Magnitude
			expect(math.abs(distance - Data.Capture.radius) < 1, "ring segment on the zone's edge")
			expect(segment.cframe.Y > 1.5 and segment.cframe.Y < 2.5, "ring on the platform (+0.5 m)")
		end
	end)

	case("materials: snow, ice and neon", function()
		local materials = Data.Materials :: any
		expect(materials.Nieve.material == Enum.Material.Snow, "snow is Snow")
		expect(materials.Hielo.material == Enum.Material.Glacier, "ice is Glacier")
		expect(materials.Neon_Equipo ~= nil and materials.Neon_Equipo.neon == true, "team trim is neon")
		expect(materials.Neon_Cian.neon == true and materials.Neon_Rojo.neon == true and materials.Neon_Naranja.neon == true, "cyan, red and orange neon")
		expect(FrostZero.TeamColors.A ~= FrostZero.TeamColors.B, "team trims differ")
	end)

	case("textures: every material's texture has its four maps, never on snow, ice or neon", function()
		local materials = Data.Materials :: any
		local textures = Data.Textures :: any
		for stem, info in materials do
			if info.texture then
				local texture = textures[info.texture]
				expect(texture ~= nil, stem .. ": texture " .. info.texture .. " in Data.Textures")
				if texture then
					for _, map in { "color", "normal", "roughness", "metalness" } do
						expect(string.match(texture[map] or "", "^rbxassetid://%d+$") ~= nil, stem .. ": " .. map .. " map id")
					end
				end
				expect(not info.neon and info.material ~= Enum.Material.Snow and info.material ~= Enum.Material.Glacier
					and info.material ~= Enum.Material.Ice, stem .. ": only metal and paint carry textures")
			end
		end
	end)

	case("cloned props (v5): containers and sample crates placed inside the map, each tint a material", function()
		local materials = Data.Materials :: any
		local props = Data.Props :: any
		expect(props.Contenedor ~= nil and #props.Contenedor.place == 22, "22 containers")
		expect(props.Caja ~= nil and #props.Caja.place == 20, "20 sample crates")
		local half = Data.Footprint / 2
		for kind, info in props do
			expect(materials[info.base] ~= nil, kind .. ": base material")
			for index, place in info.place do
				local p = place.cframe.Position
				expect(math.abs(p.X) < half.X and math.abs(p.Z) < half.Z and p.Y > -12 and p.Y < Data.LidHeight, kind .. " " .. index .. " inside the map")
				expect(math.abs(place.cframe.UpVector.Y - 1) < 1e-3, kind .. " " .. index .. " stands upright")
				expect(materials[place.tint] ~= nil, kind .. " " .. index .. ": tint " .. tostring(place.tint))
			end
		end
	end)

	case("offered in matches and training, with its slot, dusk light and blizzard", function()
		local info = (MapsConfig.Maps :: any).FrostZero
		expect(info ~= nil and info.name == "FROST//ZERO" and info.id == "frost_zero", "MapsConfig entry")
		-- PROVISIONAL: its matches play the hack mode (MapEventsTests)
		expect(info.size == "192 × 120" and info.mode == "HACK (TEST)", "same size as El Aliviadero, hack mode")
		local preset = (MapsConfig.Lighting :: any)[info.lighting]
		expect(preset ~= nil and preset.lighting.GeographicLatitude ~= nil and preset.lighting.GeographicLatitude > 60, "polar light")
		-- late afternoon before nightfall: at 78° N the sun sets at 18:00 and
		-- stands ~6° up at 17:18 (measured in Studio, 2026-12-08)
		local clock = preset.lighting.ClockTime
		expect(clock >= 16.8 and clock <= 17.7, "late afternoon, sun low but up (" .. clock .. ")")
		expect(info.timeOfDay == "dusk", "the picker says DUSK")
		local density = preset.atmosphere.Density
		expect(density >= 0.32 and density <= 0.45, "haze that softens the distance, not the yards (" .. density .. ")")
		local weather = (WeatherConfig.Presets :: any)[info.weather]
		expect(weather ~= nil and weather.snow ~= nil and weather.rain == nil and weather.lightning == nil, "snow, no storm")
		local snow = weather.snow
		expect(snow.drift ~= nil and snow.veils ~= nil and weather.wind.globalWind > 0, "a blizzard: wind, blown snow and veils")
		expect(snow.flakesPerCell <= 30 and snow.drift.transparency >= 0.8 and snow.veils.transparency >= 0.85, "light: never a white screen")
		-- thick fog only far away: every bank ring well past the yards
		expect(snow.banks ~= nil and #snow.banks.rings > 0, "fog banks far away")
		for _, ring in snow.banks.rings do
			expect(ring.radius - ring.size / 2 >= 120, "a fog bank ring reaches near the camera (" .. ring.radius .. ")")
		end
		expect(table.find(MapsConfig.Order, "FrostZero") ~= nil, "in the picker's order")
		expect(table.find(MatchConfig.Maps, "FrostZero") ~= nil, "in the match rotation")
		local mine = nil
		for _, entry: any in MatchConfig.Training.Maps do
			if entry.map == "FrostZero" and not entry.variant then
				mine = entry.slot
			end
		end
		expect(mine ~= nil and mine < 0, "a training slot of its own")
		expect(MatchConfig.SlotSpacing >= 2 * FrostZero.BackdropExtent + 200, "slots far enough apart for its backdrop")
		local props = info.props
		expect(props ~= nil and #props == 1 and props[1].prop == "HackConsole", "one hack console")
		local at = props[1].position
		expect(Vector3.new(at.X, 0, at.Z).Magnitude < Data.Capture.radius - 4, "the console inside the ring")
	end)

	case("intro: inside the map, reflected west-east for team B", function()
		local spec = (MapIntroConfig :: any).FrostZero
		expect(spec ~= nil and spec.pointSymmetric ~= true, "authored, mirror-symmetric intro")
		for _, item in spec.shots do
			for _, v in { item.from, item.to } do
				expect(inside(v, 0) and v.Y >= 3 and v.Y <= 40, item.name .. " out of the map")
			end
		end
		local floor = Vector3.new(0, 40, 14000)
		local west = MapIntroShots.authored(spec, floor, false, nil)
		local east = MapIntroShots.authored(spec, floor, true, nil)
		local a, b = west[1].from - floor, east[1].from - floor
		expect(math.abs(a.X + b.X) < 1e-3 and math.abs(a.Z - b.Z) < 1e-3 and math.abs(a.Y - b.Y) < 1e-3, "east = west reflected X -> -X")
	end)

	-- The built map (only once its models are inserted and Build() has run).
	local built = ServerStorage:FindFirstChild("Maps") and (ServerStorage :: any).Maps:FindFirstChild("FrostZero")
	if built then
		case("built map: whole sectors, both team trims, collision, spawns, zone", function()
			local visual = built:FindFirstChild("Visual")
			expect(visual ~= nil, "Visual folder")
			for _, sector in { "Terreno", "Hangar", "Patios", "Glaciar", "Grieta", "Centro", "Fondo" } do
				local folder = visual:FindFirstChild(sector)
				expect(folder ~= nil and #folder:GetChildren() > 0, sector .. ": present")
				expect(visual:FindFirstChild(sector .. "_B") == nil, sector .. ": no turned copy (v3 exports whole sectors)")
			end
			local trims = { A = 0, B = 0 }
			for _, part in visual:GetDescendants() do
				if part:IsA("BasePart") and string.match(part.Name, "^FZ__Neon_EquipoB__") then
					trims.B += 1
					expect(part.Color == FrostZero.TeamColors.B, part.Name .. " in team B's colour")
				elseif part:IsA("BasePart") and string.match(part.Name, "^FZ__Neon_Equipo__") then
					trims.A += 1
					expect(part.Color == FrostZero.TeamColors.A, part.Name .. " in team A's colour")
				end
			end
			expect(trims.A > 0 and trims.B > 0, "both team trims")
			local materials = Data.Materials :: any
			for _, part in visual:GetDescendants() do
				if part:IsA("BasePart") then
					expect(not part.CanCollide and not part.CanQuery, part:GetFullName() .. " must not collide")
					-- a textured material's meshes carry its SurfaceAppearance; the rest carry none
					local key = string.match(part.Name, "^FZ__(.-)__")
					local info = key and materials[key]
					local surface = part:FindFirstChildOfClass("SurfaceAppearance")
					if info and info.texture then
						-- the maps themselves are plugin-only to read; the blend mode tells the texture kinds apart
						local texture = (Data.Textures :: any)[info.texture]
						local mode = if texture.overlay then Enum.AlphaMode.Overlay else Enum.AlphaMode.Transparency
						expect(surface ~= nil and surface.AlphaMode == mode, part.Name .. ": SurfaceAppearance " .. info.texture)
					else
						expect(surface == nil, part.Name .. ": no SurfaceAppearance")
					end
				end
			end
			-- v5: every prop placement is a Model of clones where Data.Props puts it, its body tinted
			local propsFolder = visual:FindFirstChild("Props")
			expect(propsFolder ~= nil, "Props folder")
			for kind, info in Data.Props :: any do
				for index, place in info.place do
					local holder = propsFolder and propsFolder:FindFirstChild(kind .. "_" .. index)
					expect(holder ~= nil and #holder:GetChildren() > 0, kind .. "_" .. index .. ": placed")
					local tinted, near = false, false
					local at = (built:GetPivot() * place.cframe).Position
					for _, part in (holder :: Instance):GetChildren() do
						if part:IsA("BasePart") then
							near = near or (part.Position - at).Magnitude < 12
							if string.match(part.Name, "^FZ__(.-)__") == info.base then
								tinted = part.Color == materials[place.tint].color
							end
						end
					end
					expect(tinted and near, kind .. "_" .. index .. ": at its placement, body in " .. place.tint)
				end
			end
			expect(#built.Geometry:GetChildren() == #Data.Solids + 1, "every solid and the lid")
			expect(#built.Spawns.TeamA:GetChildren() == 5 and #built.Spawns.TeamB:GetChildren() == 5, "spawn pads")
			local zone = built.Objectives:FindFirstChild("CaptureZone")
			expect(zone ~= nil and zone:GetAttribute("Radius") ~= nil, "capture zone")
			expect(#built.WeaponSpawns:GetChildren() == 30, "weapon pedestals")
		end)
	end

	return { passed = passed, total = total }
end

return FrostZeroTests
