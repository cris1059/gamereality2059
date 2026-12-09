--!strict

-- MAP EVENTS and the PROVISIONAL hack mode (MapEventsConfig, Match/HackRound):
-- only FROST//ZERO plays it; a SUPER VENTISCA every 90 s of a 5-minute round;
-- past the time the VENTISCA CRÍTICA until the console is hacked; the round's
-- state on the map copy's attributes; a training card of its own. The round
-- runs on a stand-in map (a console hit box), removed at the end.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local MapEventsConfig = require(root.Config.MapEventsConfig)
local MatchConfig = require(root.Config.MatchConfig)
local MapsConfig = require(root.Config.MapsConfig)
local WeatherConfig = require(root.Config.WeatherConfig)
local HackRound = require(script.Parent.Parent.Match.HackRound)

local MapEventsTests = {}

local function expect(condition: boolean, message: string)
	if not condition then
		error("Map events test failed: " .. message, 2)
	end
end

function MapEventsTests.run(): { passed: number, total: number }
	local passed = 0
	local total = 0
	local function case(name: string, body: () -> ())
		total += 1
		local ok, problem = pcall(body)
		if ok then
			passed += 1
		else
			warn("[REALITY 2059] Map events / " .. name .. ": " .. tostring(problem))
		end
	end

	local info = (MapEventsConfig.Maps :: any).FrostZero
	local limit = MapEventsConfig.Hack.TimeLimitSeconds

	case("only FROST//ZERO plays the provisional hack mode, 5 minutes", function()
		local count = 0
		for name in MapEventsConfig.Maps :: any do
			count += 1
			expect(name == "FrostZero", "unexpected map with events: " .. name)
		end
		expect(count == 1 and info.mode == "hack", "FROST//ZERO in hack mode")
		expect(limit == 300, "a 5-minute round (" .. limit .. ")")
		expect(MapEventsConfig.Hack.HoldSeconds >= 3 and MapEventsConfig.Hack.HoldSeconds <= 12, "a hack takes a few seconds")
		expect(((MapsConfig.Maps :: any).FrostZero.props or {})[1].prop == "HackConsole", "the map has its console")
	end)

	case("a SUPER VENTISCA every 1:30, then the VENTISCA CRÍTICA", function()
		local super, critical = info.events[1], info.overtime
		expect(super.id == "super_ventisca" and super.every == 90, "super every 90 s")
		expect(super.duration > 0 and super.duration < super.every, "it ends before the next")
		expect(critical.id == "ventisca_critica" and critical.storm == 1 and super.storm < critical.storm, "critical is the worst")
		local spec, endsAt, nextAt = HackRound.eventAt(info, 10, limit)
		expect(spec == nil and nextAt == 90, "calm at the start, the first at 1:30")
		spec, endsAt, nextAt = HackRound.eventAt(info, 90, limit)
		expect(spec == super and endsAt == 90 + super.duration and nextAt == 180, "the first at 1:30")
		spec = HackRound.eventAt(info, 90 + super.duration + 0.1, limit)
		expect(spec == nil, "it clears")
		local starts = 0
		for t = 0, limit - 1 do
			local at = HackRound.eventAt(info, t, limit)
			local before = if t > 0 then HackRound.eventAt(info, t - 1, limit) else nil
			if at == super and before ~= super then
				starts += 1
			end
		end
		expect(starts == 3, "three in 5 minutes (" .. starts .. ")")
		spec, endsAt, nextAt = HackRound.eventAt(info, 270, limit)
		expect(spec == super and endsAt <= limit and nextAt == nil, "the last ends in time, none after")
		for _, t in { limit, limit + 1, limit + 900 } do
			spec, endsAt = HackRound.eventAt(info, t, limit)
			expect(spec == critical and endsAt == 0, "critical from 5:00 on, with no end (" .. t .. ")")
		end
	end)

	case("the blizzard's storm: thicker air and close snow, eased", function()
		local preset = (WeatherConfig.Presets :: any)[(MapsConfig.Maps :: any).FrostZero.weather]
		local storm = preset.storm
		expect(storm ~= nil and storm.fade > 0, "a storm that eases in")
		local calm = (MapsConfig.Lighting :: any)[(MapsConfig.Maps :: any).FrostZero.lighting].atmosphere.Density
		expect(storm.atmosphere.Density > calm + 0.15, "much thicker air in a storm")
		expect(storm.banks ~= nil and #storm.banks.rings > 0, "close banks of snow")
		local nearest = math.huge
		for _, ring in storm.banks.rings do
			nearest = math.min(nearest, ring.radius)
		end
		expect(nearest < 60, "the storm closes in on the player (" .. nearest .. ")")
		expect(storm.flakes > 1 and storm.gust > 1, "more snow and wind")
	end)

	case("a training card of its own on FROST//ZERO", function()
		local slots, keys, card = {}, {}, nil
		for _, entry: any in MatchConfig.Training.Maps do
			local key = entry.key or entry.map
			expect(not keys[key], "repeated training key " .. key)
			expect(not slots[entry.slot], "repeated training slot " .. entry.slot)
			keys[key], slots[entry.slot] = true, true
			if entry.variant == "hack" then
				card = entry
			end
		end
		expect(card ~= nil and card.map == "FrostZero" and card.key ~= "FrostZero", "the hack card")
		expect(keys.FrostZero == true, "plain FROST//ZERO training stays")
	end)

	case("the round: attributes, events, overtime and the console prompt", function()
		local map = Instance.new("Model")
		map.Name = "_R2059MapEventsTest"
		local props = Instance.new("Folder")
		props.Name = "Props"
		props.Parent = map
		local console = Instance.new("Model")
		console.Name = "HackConsole"
		console.Parent = props
		local box = Instance.new("Part")
		box.Name = "Hitbox"
		box.Anchored = true
		box.Position = Vector3.new(0, 7000, 0)
		box.Parent = console
		map.Parent = workspace
		local hacked = false
		local asked = 0
		local ok, problem = pcall(function()
			expect(HackRound.new(map, "ElAliviadero", { canHack = function() return true end, onHacked = function() end }) == nil,
				"no round on a map without hack mode")
			local round = HackRound.new(map, "FrostZero", {
				canHack = function()
					asked += 1
					return false
				end,
				onHacked = function() hacked = true end,
				showClock = true,
			})
			expect(round ~= nil, "a round on FROST//ZERO")
			local prompt = box:FindFirstChild("HackPrompt")
			expect(prompt ~= nil and prompt:IsA("ProximityPrompt") and prompt.HoldDuration == MapEventsConfig.Hack.HoldSeconds, "hold-to-hack prompt")
			expect(not (prompt :: ProximityPrompt).Enabled, "disarmed until the round starts")
			local now = 1000
			round:Start(now)
			expect((prompt :: ProximityPrompt).Enabled, "armed")
			expect(map:GetAttribute("HackRound") == true and map:GetAttribute("HackEndsAt") == now + limit, "clock on the map")
			expect(map:GetAttribute("MapEvent") == "" and map:GetAttribute("MapEventNextAt") == now + 90, "calm, next at 1:30")
			round:Step(now + 95)
			expect(map:GetAttribute("MapEvent") == "super_ventisca", "SUPER VENTISCA on the map")
			expect(map:GetAttribute("MapEventEndsAt") == now + 90 + info.events[1].duration, "with its end")
			round:Step(now + 130)
			expect(map:GetAttribute("MapEvent") == "" and not round:IsOvertime(), "calm again")
			round:Step(now + limit + 2)
			expect(map:GetAttribute("MapEvent") == "ventisca_critica" and map:GetAttribute("MapEventEndsAt") == 0, "VENTISCA CRÍTICA")
			expect(round:IsOvertime(), "overtime")
			-- a trigger without a hold (an exploit firing the prompt) does nothing
			local someone = {} :: any
			round:_tryHack(someone)
			expect(not hacked and not round:IsHacked() and asked == 0, "no hack without holding")
			-- a hold shorter than HoldSeconds is refused before asking who it is
			local clock = os.clock()
			round._holds[someone] = { began = clock - 2, ended = clock }
			round:_tryHack(someone)
			expect(asked == 0, "a short hold counts")
			-- a full hold whose HoldEnded came just before Triggered (the
			-- server's order) passes the timing, then canHack decides (no)
			round._holds[someone] = { began = clock - MapEventsConfig.Hack.HoldSeconds - 0.1, ended = clock }
			round:_tryHack(someone)
			expect(asked == 1 and not hacked and not round:IsHacked(), "a full hold is judged, and refused by canHack")
			round:Destroy()
			expect(box:FindFirstChild("HackPrompt") == nil and map:GetAttribute("HackRound") == nil, "cleaned up")
		end)
		map:Destroy()
		if not ok then
			error(problem, 0)
		end
	end)

	return { passed = passed, total = total }
end

return MapEventsTests
