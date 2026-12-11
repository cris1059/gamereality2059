--!strict

-- El Aliviadero · DESBORDE (demo): its generated data, the arena rules it
-- turns on (double jump, kill volumes: Match/HazardZones, client
-- Combat/DoubleJump) and how the game offers it.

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

	case("compact: 128 x 84 m, five spawns a side close to the point", function()
		expect(math.abs(Data.Footprint.X - 128 * spm) < 0.01 and math.abs(Data.Footprint.Z - 84 * spm) < 0.01, "footprint")
		for _, team in { "A", "B" } do
			local info = Data.Spawns[team]
			expect(#info.points == 5, "five spawns " .. team)
			for _, p in info.points do
				local d = Vector3.new(p[1], 0, p[3]).Magnitude / spm
				expect(d > 50 and d < 62, "spawn " .. d .. " m from the point")
			end
		end
		expect(math.abs(Data.Capture.radius - 9 * spm) < 0.01, "capture radius 9 m")
		expect(#Data.Solids == 183 and #Data.Ring == 48, "183 solids, 48 ring segments")
	end)

	case("the spillway kill volume: across the map, below the rims", function()
		expect(#Data.Hazards == 1, "one kill volume")
		local h = Data.Hazards[1]
		local top = h.cframe.Y + h.size.Y / 2
		expect(top < -1.5 * spm and top > -3 * spm, "its top 1.5-3 m under the floor")
		expect(h.size.X >= Data.Footprint.X - 0.01, "spans the whole width")
		expect(h.cframe.Z > 0, "to the south (+Z)")
		for _, team in { "A", "B" } do
			for _, p in Data.Spawns[team].points do
				local spawn = Vector3.new(p[1], 3, p[3])
				expect(math.abs(spawn.Z - h.cframe.Z) > h.size.Z / 2, "no spawn over the spillway")
			end
		end
	end)

	case("heights made for the double jump", function()
		expect(ArenaRules.DoubleJump.velocityShare == 1, "the second jump is a full jump")
		-- JumpPower 50, gravity 196.2: 6.37 studs a jump, 12.74 with the second one
		local reach = 2 * (50 ^ 2 / (2 * 196.2))
		local deckTop = false
		for _, solid in Data.Solids do
			local top = solid.cframe.Y + solid.size.Y / 2
			if math.abs(top - 3 * spm) < 0.05 and solid.size.X > 80 * spm then
				deckTop = true
			end
		end
		expect(deckTop and 3 * spm < reach - 1.5, "the gate deck (+3 m) is one double jump up")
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

	case("DoubleJump: allowed only inside a map with DoubleJump = true", function()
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
	end)

	case("offered: picker, training card, two demo match cards, rotation", function()
		local info = (MapsConfig.Maps :: any).AliviaderoDesborde
		expect(info ~= nil and info.lighting == "tormenta", "MapsConfig entry with the storm")
		expect(table.find(MapsConfig.Order, "AliviaderoDesborde") ~= nil, "in the picker's order")
		expect(table.find(MatchConfig.Maps, "AliviaderoDesborde") ~= nil, "in MatchConfig.Maps (the mode cards need it)")
		local free, modes = false, 0
		for _, entry: any in MatchConfig.Training.Maps do
			if entry.map == "AliviaderoDesborde" then
				if entry.gameMode then
					modes += 1
				else
					free = entry.slot ~= nil and entry.slot < 0
				end
			end
		end
		expect(free and modes == 2, "a free training slot and two mode cards")
	end)

	return { passed = passed, total = total }
end

return Tests
