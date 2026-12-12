--!strict

-- El Aliviadero · DESBORDE (demo v2.1): its generated data (El Aliviadero's
-- size, pits on the routes, the valve's moat, double-jump shortcuts with a way
-- round on foot, caps on the perimeter so nobody climbs out), the arena
-- rules it turns on (double jump for the CORREDOR class, kill volumes:
-- Match/HazardZones, client Combat/DoubleJump) and how the game offers it.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local StarterPlayer = game:GetService("StarterPlayer")
local Workspace = game:GetService("Workspace")

local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local MapsConfig = require(root.Config.MapsConfig)
local MatchConfig = require(root.Config.MatchConfig)
local ArenaRules = require(root.Config.ArenaRulesConfig)
local Data = require(script.Parent.Parent.Maps.AliviaderoDesbordeData) :: any
local HazardZones = require(script.Parent.Parent.Match.HazardZones)

local Tests = {}

local function expect(condition: boolean, message: string)
	if not condition then
		error("DESBORDE test failed: " .. message, 2)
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
			warn("[REALITY 2059] DESBORDE / " .. name .. ": " .. tostring(problem))
		end
	end
	local spm = Data.StudsPerMetre

	-- the highest collidable top over the plan point (x east, y north, metres), or nil
	local function topAt(x: number, y: number): number?
		local best: number? = nil
		local at = Vector3.new(x * spm, 0, -y * spm)
		for _, solid in Data.Solids do
			local cf, size = solid.cframe, solid.size
			local flat = CFrame.new(cf.Position.X, 0, cf.Position.Z) * cf.Rotation
			local o = flat:PointToObjectSpace(at)
			if math.abs(o.X) <= size.X / 2 and math.abs(o.Z) <= size.Z / 2 and math.abs(cf.UpVector.Y) > 0.99 then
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

	case("El Aliviadero's size: 192 x 120 m, five spawns a side", function()
		expect(math.abs(Data.Footprint.X - 192 * spm) < 0.01 and math.abs(Data.Footprint.Z - 120 * spm) < 0.01, "footprint")
		for _, team in { "A", "B" } do
			local info = Data.Spawns[team]
			expect(#info.points == 5, "five spawns " .. team)
			for _, p in info.points do
				local d = Vector3.new(p[1], 0, p[3]).Magnitude / spm
				expect(d > 75 and d < 95, "spawn " .. d .. " m from the point")
			end
		end
		expect(math.abs(Data.Capture.radius - 9 * spm) < 0.01, "capture radius 9 m")
		expect(#Data.Solids == 476 and #Data.Ring == 48, "476 solids, 48 ring segments")
	end)

	case("deadly pits spread over the whole map, none under a spawn", function()
		expect(#Data.Hazards == 18, "eighteen kill volumes")
		local west, east, north, south = 0, 0, 0, 0
		for _, h in Data.Hazards do
			local top = h.cframe.Y + h.size.Y / 2
			expect(top <= -1.9 * spm, h.name .. ": its top 2 m under the rim or lower")
			west += if h.cframe.X < 0 then 1 else 0
			east += if h.cframe.X > 0 then 1 else 0
			north += if h.cframe.Z < -20 * spm then 1 else 0
			south += if h.cframe.Z > 20 * spm then 1 else 0
			expect((topAt(h.cframe.X / spm, -h.cframe.Z / spm) or -99) < -10, h.name .. ": open over its centre")
			for _, team in { "A", "B" } do
				for _, p in Data.Spawns[team].points do
					local o = h.cframe:PointToObjectSpace(Vector3.new(p[1], h.cframe.Y, p[3]))
					expect(math.abs(o.X) > h.size.X / 2 + 10 or math.abs(o.Z) > h.size.Z / 2 + 10, "a spawn 3 m+ from " .. h.name)
				end
			end
		end
		expect(west == 9 and east == 9 and north >= 4 and south >= 4, "both sides, north and south")
	end)

	case("obstacles on the routes: the valve is an island in a moat", function()
		for _, s in { -1, 1 } do
			expect((topAt(s * 14.6, 4) or -99) < -10 and (topAt(4, s * 14.6) or -99) < -10, "trenches round the point")
			expect(near(topAt(s * 14.6, 0.1), 0, 0.05) and near(topAt(0.1, s * 14.6), 0, 0.05), "0.6 m beams straight in")
			for _, t in { -1, 1 } do
				expect(near(topAt(s * 12.5, t * 11), 0, 0.05), "a safe corner way in")
			end
			expect((topAt(s * 45.5, 10) or -99) < -10, "the pump well in the yard lane")
			expect((topAt(s * 42.5, -33) or -99) < -10, "a sinkhole across the low route")
		end
	end)

	case("nobody climbs out: the perimeter walls are capped to the lid, nothing else", function()
		local blockers = (Data :: any).Blockers
		local halfX, halfZ = Data.Footprint.X / 2, Data.Footprint.Z / 2
		expect(#blockers == 4, "one cap per perimeter wall")
		for _, b in blockers do
			expect(b.cframe.Y + b.size.Y / 2 >= Data.LidHeight, "a cap meets the lid")
			expect(math.abs(b.cframe.X) > halfX - 2 * spm or math.abs(b.cframe.Z) > halfZ - 2 * spm, "only on the edge")
		end
		local walls = 0
		for _, solid in Data.Solids do
			local top = solid.cframe.Y + solid.size.Y / 2
			local edge = math.abs(solid.cframe.X) > halfX - 1.5 * spm or math.abs(solid.cframe.Z) > halfZ - 1.5 * spm
			if edge and top > 6 * spm and math.abs(solid.cframe.UpVector.Y) > 0.99 then
				walls += 1
				local above = Vector3.new(solid.cframe.X, top + 0.3 * spm, solid.cframe.Z)
				local covered = false
				for _, b in blockers do
					local o = b.cframe:PointToObjectSpace(above)
					covered = covered or (math.abs(o.X) <= b.size.X / 2 and math.abs(o.Y) <= b.size.Y / 2 and math.abs(o.Z) <= b.size.Z / 2)
				end
				expect(covered, "a perimeter wall top without a cap")
			end
		end
		expect(walls >= 4, "the perimeter walls")
	end)

	case("double-jump shortcuts, each with a way round on foot", function()
		expect(ArenaRules.DoubleJump.velocityShare == 1, "the second jump is a full jump")
		for _, s in { -1, 1 } do
			-- the gallery deck (+6) has a 5 m gap over a pit; the back catwalk goes round it
			expect(near(topAt(s * 41.5, 35), 6, 0.05) and near(topAt(s * 51.5, 35), 6, 0.05), "deck both sides of the gap")
			expect((topAt(s * 46.5, 35) or -99) < -10, "the gap is open")
			expect(near(topAt(s * 46.5, 41.2), 6, 0.05), "the back catwalk crosses it")
			-- container (2.66) under the loading gap: 3.34 m to the deck, a double jump; a 1.2 m step up to it
			local container = topAt(s * 31, 27.5)
			expect(near(container, 2.66, 0.08), "container stack under the loading gap")
			expect(6 - (container :: number) < 3.6 and 6 - (container :: number) > 2.4, "a double jump to the deck, not one")
			expect(near(topAt(s * 35.2, 27.5), 1.2, 0.05), "the step to the container")
			-- pump platform (+3) with stairs; canal ledges 2.4 m over the bed, 1.6 under the yard
			expect(near(topAt(s * 53, -9), 3, 0.05), "pump platform at +3 m")
			expect(near(topAt(s * 36.5, -21), -1.6, 0.05), "canal service ledge")
		end
		expect(Data.LidHeight > 10 * spm, "the lid over the highest wall")
	end)

	case("HazardZones: inside, volumes only of maps that use them, kill credit window", function()
		local part = Instance.new("Part")
		part.Size = Vector3.new(10, 4, 6)
		part.CFrame = CFrame.new(100, 0, 0)
		expect(HazardZones.inside(part, Vector3.new(104, 1.9, -2.9)), "inside")
		expect(not HazardZones.inside(part, Vector3.new(106, 0, 0)), "outside")
		local matches = Workspace:FindFirstChild("Matches")
		local made = matches == nil
		if not matches then
			matches = Instance.new("Folder")
			matches.Name = "Matches"
			matches.Parent = Workspace
		end
		local map = Instance.new("Model")
		map.Name = "_TestHazards"
		local folder = Instance.new("Folder")
		folder.Name = ArenaRules.Hazards.folder
		folder.Parent = map
		part.Parent = folder
		map.Parent = matches
		local before = #HazardZones.volumes()
		map:SetAttribute(ArenaRules.Hazards.attribute, true)
		local after = #HazardZones.volumes()
		map:Destroy()
		if made then
			(matches :: Instance):Destroy()
		end
		expect(after == before + 1, "a map counts only with Hazards = true")
		local dummy = Instance.new("Model")
		local humanoid = Instance.new("Humanoid")
		humanoid.Parent = dummy
		humanoid:SetAttribute("LastAttacker", 42)
		humanoid:SetAttribute("LastAttackedAt", 100)
		HazardZones.kill(humanoid, 100 + ArenaRules.Hazards.creditWindow - 1)
		expect(humanoid.Health == 0 and humanoid:GetAttribute("LastAttacker") == 42, "a recent hit keeps the kill")
		humanoid.Health = 100
		HazardZones.kill(humanoid, 100 + ArenaRules.Hazards.creditWindow + 1)
		expect(humanoid:GetAttribute("LastAttacker") == nil and humanoid:GetAttribute("DiedBy") == "caida", "an old hit does not")
		dummy:Destroy()
	end)

	case("DoubleJump: only the CORREDOR class, only inside a map with DoubleJump = true", function()
		local scripts = StarterPlayer:FindFirstChild("StarterPlayerScripts")
		local client = scripts and scripts:FindFirstChild("CyberpunkOnlineClient")
		local module = client and client:FindFirstChild("Combat") and (client :: any).Combat:FindFirstChild("DoubleJump")
		expect(module ~= nil, "client module Combat/DoubleJump")
		local DoubleJump = require(module :: ModuleScript) :: any
		local matches = Workspace:FindFirstChild("Matches")
		local made = matches == nil
		if not matches then
			matches = Instance.new("Folder")
			matches.Name = "Matches"
			matches.Parent = Workspace
		end
		local map = Instance.new("Model")
		map.Name = "_TestDoubleJump"
		local bounds = Instance.new("Folder")
		bounds.Name = "Bounds"
		bounds.Parent = map
		local area = Instance.new("Part")
		area.Name = "PlayArea"
		area.Anchored = true
		area.Size = Vector3.new(40, 20, 40)
		area.CFrame = CFrame.new(0, -5000, 0)
		area.Parent = bounds
		map.Parent = matches
		local at = Vector3.new(5, -5000, 5)
		local off = DoubleJump.allowedAt(at)
		map:SetAttribute(ArenaRules.DoubleJump.attribute, true)
		local on = DoubleJump.allowedAt(at)
		local outside = DoubleJump.allowedAt(Vector3.new(60, -5000, 0))
		map:Destroy()
		if made then
			(matches :: Instance):Destroy()
		end
		expect(not off and on and not outside, "gated by the attribute and the play area")
		expect(DoubleJump.hasClass("runner") and not DoubleJump.hasClass("enforcer") and not DoubleJump.hasClass(nil), "only CORREDOR")
	end)

	-- The default El Aliviadero since 2026-12-12: the original's name, picker
	-- place, training slot (-3) and template position in ServerStorage.
	case("the default El Aliviadero: picker, slot -3, two match cards, rotation, the original's spot", function()
		local info = (MapsConfig.Maps :: any).AliviaderoDesborde
		expect(info ~= nil and info.lighting == "tormenta", "MapsConfig entry with the storm")
		expect(info.name == "EL ALIVIADERO" and not string.find(info.mode, "DEMO"), "named El Aliviadero, no DEMO tag")
		expect(table.find(MapsConfig.Order, "AliviaderoDesborde") ~= nil, "in the picker's order")
		expect(table.find(MatchConfig.Maps, "AliviaderoDesborde") ~= nil, "in MatchConfig.Maps (the mode cards need it)")
		local slot, modes = nil, 0
		for _, entry: any in MatchConfig.Training.Maps do
			if entry.map == "AliviaderoDesborde" then
				if entry.gameMode then
					modes += 1
				else
					slot = entry.slot
				end
			end
		end
		expect(slot == -3 and modes == 2, "the original's training slot -3 and two mode cards")
		local maps = game:GetService("ServerStorage"):FindFirstChild("Maps")
		local mine = maps and maps:FindFirstChild("AliviaderoDesborde")
		local original = maps and maps:FindFirstChild("ElAliviadero")
		if mine and mine:IsA("Model") and original and original:IsA("Model") then
			local offset = mine:GetPivot().Position - original:GetPivot().Position
			expect(offset.Magnitude < 0.01, "template where the original's is (off by " .. tostring(offset) .. ")")
		end
	end)

	return { passed = passed, total = total }
end

return Tests
