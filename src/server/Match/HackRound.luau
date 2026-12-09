--!strict

-- One HACK round (PROVISIONAL mode, MapEventsConfig) on a placed map copy:
-- its clock, its map events (the SUPER VENTISCA every 90 s, the VENTISCA
-- CRÍTICA once the time is over) and the hack console's prompt (hold F).
-- MatchService runs one per hack match and TrainingService one per hack
-- training room; they decide who may hack (canHack) and what a hack does
-- (onHacked). Call Step every frame while it runs.
-- The clients read the state from attributes of the map copy (Attributes).

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local MapEventsConfig = require(root.Config.MapEventsConfig)
local WeaponConfig = require(root.Config.WeaponConfig)

local HackRound = {}
HackRound.__index = HackRound

-- Attribute names on the map copy.
HackRound.Attributes = table.freeze({
	Round = "HackRound", -- true while a round exists on this copy
	EndsAt = "HackEndsAt", -- server time the round's clock runs out
	ShowClock = "HackShowClock", -- the banner shows the clock (training: no match strip)
	Event = "MapEvent", -- id of the running event ("" = none)
	EventEndsAt = "MapEventEndsAt", -- server time it ends (0 = until the console is hacked)
	NextAt = "MapEventNextAt", -- server time the next event starts (0 = none)
	HackedBy = "HackedBy", -- who hacked the console ("" = nobody yet)
})
local A = HackRound.Attributes

-- A small grace on the hold time (the prompt's clock is the client's).
local HOLD_GRACE = 0.35
-- A hold that ended longer ago than this does not count.
local STALE_HOLD = 0.5
-- Extra reach over the prompt's distance (latency, the root's height).
local REACH_GRACE = 4

export type Options = {
	canHack: (Player) -> boolean,
	onHacked: (Player) -> (),
	showClock: boolean?,
}

-- Which event runs `elapsed` seconds into a round of `limit` seconds: its
-- spec (or nil), the second of the round it ends at (0: until the console is
-- hacked) and the second the next one starts at (nil: none).
function HackRound.eventAt(info: any, elapsed: number, limit: number): (MapEventsConfig.EventSpec?, number, number?)
	if elapsed >= limit then
		return info.overtime, 0, nil
	end
	local current, endsAt, nextAt = nil, 0, nil
	for _, spec in info.events do
		local every, duration = spec.every, spec.duration
		if not every or not duration or every <= 0 then
			continue
		end
		local index = math.floor(elapsed / every)
		if not current and index >= 1 and elapsed < index * every + duration then
			current = spec
			endsAt = math.min(index * every + duration, limit)
		end
		local following = (index + 1) * every
		if following < limit and (nextAt == nil or following < nextAt) then
			nextAt = following
		end
	end
	return current, endsAt, nextAt
end

-- The hit box of the console placed on this copy (Maps/MapProps), or nil.
local function consoleBox(map: Model): BasePart?
	local props = map:FindFirstChild("Props")
	local console = props and props:FindFirstChild("HackConsole")
	local box = console and console:FindFirstChild("Hitbox")
	return if box and box:IsA("BasePart") then box else nil
end

-- nil when the map has no hack mode or its copy has no console.
function HackRound.new(map: Model, mapName: string, options: Options)
	local info = (MapEventsConfig.Maps :: any)[mapName]
	if not info or info.mode ~= "hack" then
		return nil
	end
	local box = consoleBox(map)
	if not box then
		warn("[REALITY 2059] " .. mapName .. ": modo hackeo sin consola (Props.HackConsole); se juega sin hackeo")
		return nil
	end
	local rules = MapEventsConfig.Hack
	local prompt = Instance.new("ProximityPrompt")
	prompt.Name = "HackPrompt"
	prompt.ActionText = "HACK"
	prompt.ObjectText = "CONSOLE"
	prompt.HoldDuration = rules.HoldSeconds
	prompt.MaxActivationDistance = rules.MaxDistance
	prompt.RequiresLineOfSight = false
	prompt.KeyboardKeyCode = WeaponConfig.Pickup.Key
	prompt.GamepadKeyCode = WeaponConfig.Pickup.GamepadKey
	prompt.Enabled = false
	prompt.Parent = box
	local self = setmetatable({
		_map = map,
		_info = info,
		_box = box,
		_prompt = prompt,
		_options = options,
		_holds = {} :: { [Player]: { began: number, ended: number? } },
		_running = false,
		_hacked = false,
		_startedAt = 0,
		_event = "",
		_connections = {} :: { RBXScriptConnection },
	}, HackRound)
	-- The server hears HoldEnded just before Triggered (same frame), so a
	-- hold is judged by how long it lasted, from began to ended.
	table.insert(self._connections, prompt.PromptButtonHoldBegan:Connect(function(player: Player)
		self._holds[player] = { began = os.clock(), ended = nil }
	end))
	table.insert(self._connections, prompt.PromptButtonHoldEnded:Connect(function(player: Player)
		local hold = self._holds[player]
		if hold and not hold.ended then
			hold.ended = os.clock()
		end
	end))
	table.insert(self._connections, prompt.Triggered:Connect(function(player: Player)
		self:_tryHack(player)
	end))
	table.insert(self._connections, Players.PlayerRemoving:Connect(function(player: Player)
		self._holds[player] = nil
	end))
	map:SetAttribute(A.Round, true)
	map:SetAttribute(A.ShowClock, options.showClock == true)
	map:SetAttribute(A.Event, "")
	map:SetAttribute(A.EventEndsAt, 0)
	map:SetAttribute(A.NextAt, 0)
	map:SetAttribute(A.HackedBy, "")
	map:SetAttribute(A.EndsAt, 0)
	return self
end

-- (Re)starts the clock: no event, console armed.
function HackRound:Start(now: number)
	self._running = true
	self._hacked = false
	self._startedAt = now
	self._event = ""
	table.clear(self._holds)
	self._prompt.Enabled = true
	self._map:SetAttribute(A.HackedBy, "")
	self._map:SetAttribute(A.EndsAt, now + MapEventsConfig.Hack.TimeLimitSeconds)
	self:Step(now)
end

function HackRound:Step(now: number)
	if not self._running or self._hacked then
		return
	end
	local limit = MapEventsConfig.Hack.TimeLimitSeconds
	local spec, endsAt, nextAt = HackRound.eventAt(self._info, now - self._startedAt, limit)
	local id = if spec then spec.id else ""
	local map = self._map
	map:SetAttribute(A.NextAt, if nextAt then self._startedAt + nextAt else 0)
	if id ~= self._event then
		self._event = id
		map:SetAttribute(A.EventEndsAt, if spec and endsAt > 0 then self._startedAt + endsAt else 0)
		map:SetAttribute(A.Event, id)
	end
end

function HackRound:Event(): string
	return self._event
end

function HackRound:IsOvertime(): boolean
	return self._running and not self._hacked and self._info.overtime ~= nil
		and self._event == self._info.overtime.id
end

function HackRound:IsHacked(): boolean
	return self._hacked
end

function HackRound:_tryHack(player: Player)
	local hold = self._holds[player]
	self._holds[player] = nil
	if not self._running or self._hacked or not hold then
		return
	end
	-- the hold lasted long enough, and it ended just now (not a stale one)
	local finished = hold.ended or os.clock()
	if finished - hold.began < MapEventsConfig.Hack.HoldSeconds - HOLD_GRACE or os.clock() - finished > STALE_HOLD then
		return
	end
	if not self._options.canHack(player) then
		return
	end
	local character = player.Character
	local rootPart = character and character:FindFirstChild("HumanoidRootPart")
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if not rootPart or not rootPart:IsA("BasePart") or not humanoid or humanoid.Health <= 0 then
		return
	end
	if (rootPart.Position - self._box.Position).Magnitude > MapEventsConfig.Hack.MaxDistance + REACH_GRACE then
		return
	end
	self._hacked = true
	self._prompt.Enabled = false
	-- the storm clears once the console is hacked
	self._event = ""
	self._map:SetAttribute(A.Event, "")
	self._map:SetAttribute(A.EventEndsAt, 0)
	self._map:SetAttribute(A.NextAt, 0)
	self._map:SetAttribute(A.HackedBy, player.DisplayName)
	self._options.onHacked(player)
end

function HackRound:Destroy()
	self._running = false
	for _, connection in self._connections do
		connection:Disconnect()
	end
	table.clear(self._connections)
	if self._prompt.Parent then
		self._prompt:Destroy()
	end
	if self._map.Parent then
		self._map:SetAttribute(A.Round, nil)
		self._map:SetAttribute(A.Event, "")
	end
end

return HackRound
