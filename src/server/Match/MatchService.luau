--!strict

-- Team deathmatch played on this server (private rooms; see MatchConfig).
-- Start(players) copies a map into its own slot, splits the players into two
-- balanced teams (Roblox Teams, so friendly fire is off and the player list
-- shows them), and has FreeRoamService spawn each one at their team's spawns
-- with the starting weapons (WeaponService). Kills come from the attacker
-- CombatService marks on the victim (LastAttacker). The match ends at
-- ScoreLimit or when time runs out, shows the results, then the map is
-- removed and everyone goes back to the lobby.
-- Clients follow MatchState (phase: countdown | playing | ended | closed)
-- and can leave with MatchLeave.
-- Maps whose Mode attribute is "control" (Plaza Desvelo) are played as zone
-- control instead (MatchConfig.Control): the score is each team's victory %,
-- earned by holding the capture zone (Objectives.CaptureZone).
-- Maps in MapEventsConfig.Maps (PROVISIONAL: FROST//ZERO) are played in hack
-- mode: a HackRound runs the clock and the map events; hacking the console
-- wins for the hacker's team; kills only count as score. When the time runs
-- out unhacked the match goes on in overtime (VENTISCA CRÍTICA) until a hack.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local ServerStorage = game:GetService("ServerStorage")
local Teams = game:GetService("Teams")
local Workspace = game:GetService("Workspace")

local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local MatchConfig = require(root.Config.MatchConfig)
local MapsConfig = require(root.Config.MapsConfig)
local MapEventsConfig = require(root.Config.MapEventsConfig)
local RemoteNames = require(root.Network.RemoteNames)
local ShotPassThrough = require(root.Combat.ShotPassThrough)
local MapProps = require(script.Parent.Parent.Maps.MapProps)
local HackRound = require(script.Parent.HackRound)

local MatchService = {}
MatchService.__index = MatchService

type TeamId = string
type Stats = { kills: number, deaths: number }
type Match = {
	id: number,
	mapName: string,
	model: Model,
	slot: number,
	players: { Player },
	team: { [Player]: TeamId },
	stats: { [Player]: Stats },
	score: { [TeamId]: number },
	phase: string,
	endsAt: number,
	result: any?,
	onEnd: ((any) -> ())?,
	connections: { RBXScriptConnection },
	-- zone control
	mode: string,
	zone: BasePart?,
	points: { [TeamId]: number },
	capture: { owner: TeamId?, capturing: TeamId?, progress: number, contested: boolean },
	sent: string,
	sentAt: number,
	-- hack mode
	hack: any?,
	overtime: boolean,
}

local function remote(folder: Instance, className: string, name: string): any
	local existing = folder:FindFirstChild(name)
	if existing then
		return existing
	end
	local created = Instance.new(className)
	created.Name = name
	created.Parent = folder
	return created
end

-- freeRoam: FreeRoamService (spawning); weapons: WeaponService (loadouts).
function MatchService.new(runtime: Folder, freeRoam: any, weapons: any)
	local remotes = runtime:WaitForChild(RemoteNames.Folder)
	local teams = {}
	for teamId, info in MatchConfig.Teams do
		local team = Teams:FindFirstChild(info.name)
		if not team then
			team = Instance.new("Team")
			team.Name = info.name
			team.TeamColor = info.brick
			team.AutoAssignable = false
			team.Parent = Teams
		end
		teams[teamId] = team
	end
	return setmetatable({
		_freeRoam = freeRoam,
		_weapons = weapons,
		_state = remote(remotes, "RemoteEvent", RemoteNames.MatchState) :: RemoteEvent,
		_leave = remote(remotes, "RemoteEvent", RemoteNames.MatchLeave) :: RemoteEvent,
		_teams = teams :: { [TeamId]: Team },
		_matches = {} :: { [number]: Match },
		_playerMatch = {} :: { [Player]: Match },
		_usedSlots = {} :: { [number]: boolean },
		_nextId = 0,
	}, MatchService)
end

-- The map model to copy: ServerStorage.Maps first, then the map workshop.
local function mapTemplate(name: string): Model?
	local maps = ServerStorage:FindFirstChild("Maps")
	local stored = maps and maps:FindFirstChild(name)
	if stored and stored:IsA("Model") then
		return stored
	end
	local workshop = Workspace:FindFirstChild("MapWorkshop")
	local built = workshop and workshop:FindFirstChild(name)
	return if built and built:IsA("Model") then built else nil
end

local function floorOrigin(model: Model): Vector3?
	local bounds = model:FindFirstChild("Bounds")
	local area = bounds and bounds:FindFirstChild("PlayArea")
	if area and area:IsA("BasePart") then
		return area.Position - Vector3.new(0, area.Size.Y / 2, 0)
	end
	return nil
end

function MatchService:_placeMap(template: Model, slot: number): Model?
	local sourceOrigin = floorOrigin(template)
	if not sourceOrigin then
		return nil
	end
	local copy = template:Clone()
	-- Test-only extras built at runtime on the workshop map.
	for _, name in { "Armory", "PracticeDummies" } do
		local extra = copy:FindFirstChild(name)
		if extra then
			extra:Destroy()
		end
	end
	-- The invisible lid stops players, not shots (ShotPassThrough).
	ShotPassThrough.markLids(copy)
	copy.Name = string.format("%s_Partida%d", template.Name, slot)
	copy.ModelStreamingMode = Enum.ModelStreamingMode.Persistent
	local target = MatchConfig.SlotOrigin + Vector3.new(slot * MatchConfig.SlotSpacing, 0, 0)
	copy:PivotTo(copy:GetPivot() + (target - sourceOrigin))
	local spawns = copy:FindFirstChild("Spawns")
	if spawns then
		for _, spawn in spawns:GetDescendants() do
			if spawn:IsA("BasePart") then
				spawn.Transparency = 1
			end
		end
	end
	-- Map props (MapsConfig props: e.g. the hack console) on this copy.
	MapProps.place(copy, template.Name, target)
	local folder = Workspace:FindFirstChild("Matches")
	if not folder then
		folder = Instance.new("Folder")
		folder.Name = "Matches"
		folder.Parent = Workspace
	end
	copy.Parent = folder
	return copy
end

-- A copy of map `name` placed in its own slot, or nil if the map does not
-- exist. TrainingService uses this with a slot of its own (MatchConfig.Training).
function MatchService:PlaceMap(name: string, slot: number): Model?
	local template = mapTemplate(name)
	if not template then
		warn("[REALITY 2059] No existe el mapa " .. name .. " (constrúyelo en Studio y guarda el place)")
		return nil
	end
	return self:_placeMap(template, slot)
end

local function spawnPoints(model: Model, teamId: TeamId): { BasePart }
	local spawns = model:FindFirstChild("Spawns")
	local folder = spawns and spawns:FindFirstChild("Team" .. teamId)
	local list = {}
	if folder then
		for _, spawn in folder:GetChildren() do
			if spawn:IsA("BasePart") then
				table.insert(list, spawn)
			end
		end
	end
	return list
end

-- What every client of the match is told (and the results at the end).
function MatchService:_view(match: Match, viewer: Player?)
	local roster = {}
	for _, player in match.players do
		local stats = match.stats[player]
		table.insert(roster, {
			userId = player.UserId,
			name = player.DisplayName,
			team = match.team[player],
			kills = if stats then stats.kills else 0,
			deaths = if stats then stats.deaths else 0,
		})
	end
	local info = MapsConfig.Maps[match.mapName]
	return {
		id = match.id,
		phase = match.phase,
		map = match.mapName,
		mapName = if info then info.name else string.upper(match.mapName),
		endsAt = match.endsAt,
		scoreLimit = if match.mode == "control" then MatchConfig.Control.ScoreLimit
			elseif match.mode == "hack" then 0
			else MatchConfig.ScoreLimit,
		mode = match.mode,
		overtime = match.overtime,
		capture = if match.mode == "control" then {
			owner = match.capture.owner,
			capturing = match.capture.capturing,
			progress = match.capture.progress,
			contested = match.capture.contested,
		} else nil,
		score = { A = match.score.A, B = match.score.B },
		team = if viewer then match.team[viewer] else nil,
		roster = roster,
		result = match.result,
	}
end

function MatchService:_broadcast(match: Match, event: any?)
	for _, player in match.players do
		local view = self:_view(match, player)
		view.event = event
		self._state:FireClient(player, view)
	end
end

function MatchService:_leaderstats(player: Player, stats: Stats?)
	local folder = player:FindFirstChild("leaderstats")
	if not stats then
		if folder then
			folder:Destroy()
		end
		return
	end
	if not folder then
		folder = Instance.new("Folder")
		folder.Name = "leaderstats"
		folder.Parent = player
	end
	for _, entry in { { "Bajas", stats.kills }, { "Muertes", stats.deaths } } do
		local value: any = folder:FindFirstChild(entry[1])
		if not value then
			value = Instance.new("IntValue")
			value.Name = entry[1]
			value.Parent = folder
		end
		value.Value = entry[2]
	end
end

function MatchService:_watchDeaths(match: Match, player: Player)
	local function hook(character: Model)
		local humanoid = character:WaitForChild("Humanoid", 10)
		if not humanoid or not humanoid:IsA("Humanoid") then
			return
		end
		humanoid.Died:Once(function()
			self:_onDeath(match, player, humanoid)
		end)
	end
	table.insert(match.connections, player.CharacterAdded:Connect(hook))
	if player.Character then
		task.spawn(hook, player.Character)
	end
end

function MatchService:_onDeath(match: Match, victim: Player, humanoid: Humanoid)
	if match.phase ~= "playing" or self._playerMatch[victim] ~= match then
		return
	end
	local victimStats = match.stats[victim]
	victimStats.deaths += 1
	self:_leaderstats(victim, victimStats)
	local attackerId = humanoid:GetAttribute("LastAttacker")
	local killer = if type(attackerId) == "number" then Players:GetPlayerByUserId(attackerId) else nil
	local event = { kind = "kill", victim = victim.DisplayName, victimTeam = match.team[victim] }
	if killer and killer ~= victim and self._playerMatch[killer] == match and match.team[killer] ~= match.team[victim] then
		local killerStats = match.stats[killer]
		killerStats.kills += 1
		self:_leaderstats(killer, killerStats)
		local teamId = match.team[killer]
		if match.mode ~= "control" then
			match.score[teamId] += 1
		end
		event.killer = killer.DisplayName
		event.killerTeam = teamId
	end
	self:_broadcast(match, event)
	if match.mode == "team_deathmatch" and (match.score.A >= MatchConfig.ScoreLimit or match.score.B >= MatchConfig.ScoreLimit) then
		self:_finish(match)
	end
end

-- Starts a match for these players (all on this server). Returns ok, error.
function MatchService:Start(players: { Player }, onEnd: ((any) -> ())?): (boolean, string?)
	if #players == 0 then
		return false, "NO_PLAYERS"
	end
	for _, player in players do
		if self._playerMatch[player] then
			return false, "ALREADY_IN_MATCH"
		end
	end
	local available = {}
	for _, name in MatchConfig.Maps do
		if mapTemplate(name) then
			table.insert(available, name)
		end
	end
	local mapName = if #available > 0 then available[math.random(1, #available)] else MatchConfig.Maps[1]
	local template = mapTemplate(mapName)
	if not template then
		warn("[REALITY 2059] Partida: no existe el mapa " .. mapName .. " (constrúyelo en Studio y guarda el place)")
		return false, "MAP_NOT_FOUND"
	end
	local slot = 0
	while self._usedSlots[slot] do
		slot += 1
	end
	local model = self:_placeMap(template, slot)
	if not model then
		return false, "MAP_NOT_FOUND"
	end
	self._usedSlots[slot] = true
	self._nextId += 1
	local match: Match = {
		id = self._nextId,
		mapName = mapName,
		model = model,
		slot = slot,
		players = table.clone(players),
		team = {},
		stats = {},
		score = { A = 0, B = 0 },
		phase = "countdown",
		endsAt = Workspace:GetServerTimeNow() + MatchConfig.CountdownSeconds,
		result = nil,
		onEnd = onEnd,
		connections = {},
		mode = if model:GetAttribute("Mode") == "control" then "control" else "team_deathmatch",
		zone = nil,
		points = { A = 0, B = 0 },
		capture = { owner = nil, capturing = nil, progress = 0, contested = false },
		sent = "",
		sentAt = 0,
		hack = nil,
		overtime = false,
	}
	local eventsInfo = (MapEventsConfig.Maps :: any)[mapName]
	if eventsInfo and eventsInfo.mode == "hack" then
		match.hack = HackRound.new(model, mapName, {
			canHack = function(player: Player): boolean
				return match.phase == "playing" and self._playerMatch[player] == match
			end,
			onHacked = function(player: Player)
				self:_finish(match, match.team[player], player.DisplayName)
			end,
		})
		if match.hack then
			match.mode = "hack"
		end
	end
	local objectives = model:FindFirstChild("Objectives")
	local zone = objectives and objectives:FindFirstChild("CaptureZone")
	if match.mode == "control" and zone and zone:IsA("BasePart") then
		match.zone = zone
	elseif match.mode == "control" then
		warn("[REALITY 2059] " .. mapName .. ": modo control sin Objectives.CaptureZone; se juega a bajas")
		match.mode = "team_deathmatch"
	end
	self._matches[match.id] = match
	-- Balanced teams in roster order: the first half A, the rest B.
	local half = math.ceil(#players / 2)
	local weapons = MatchConfig.StartingWeapons
	if #weapons == 0 then
		weapons = self._weapons:DefaultWeapons()
	end
	for index, player in players do
		local teamId = if index <= half then "A" else "B"
		match.team[player] = teamId
		match.stats[player] = { kills = 0, deaths = 0 }
		self._playerMatch[player] = match
		player.Team = self._teams[teamId]
		player.Neutral = false
		self:_leaderstats(player, match.stats[player])
		local points = spawnPoints(model, teamId)
		self._freeRoam:SetSpawnProvider(player, function(): CFrame?
			if #points == 0 then
				return nil
			end
			return points[math.random(1, #points)].CFrame
		end)
		self._weapons:SetLoadout(player, weapons)
		self:_watchDeaths(match, player)
	end
	print(string.format("[REALITY 2059] Partida %d: %s, %d jugadores", match.id, mapName, #players))
	self:_broadcast(match)
	task.delay(MatchConfig.CountdownSeconds, function()
		if match.phase == "countdown" then
			match.phase = "playing"
			local now = Workspace:GetServerTimeNow()
			if match.hack then
				match.endsAt = now + MapEventsConfig.Hack.TimeLimitSeconds
				match.hack:Start(now)
			else
				match.endsAt = now + MatchConfig.TimeLimitSeconds
			end
			self:_broadcast(match)
		end
	end)
	return true, nil
end

-- Score limit or time (or a hack: `winner` is the hacker's team and
-- `hackedBy` their name): results for everyone, then the map closes.
function MatchService:_finish(match: Match, winner: TeamId?, hackedBy: string?)
	if match.phase == "ended" or match.phase == "closed" then
		return
	end
	match.phase = "ended"
	local result = winner or (if match.score.A > match.score.B then "A" elseif match.score.B > match.score.A then "B" else "draw")
	match.result = { winner = result, hackedBy = hackedBy }
	match.endsAt = Workspace:GetServerTimeNow() + MatchConfig.ResultsSeconds
	for _, player in match.players do
		self._weapons:ClearLoadout(player)
		self._freeRoam:SetSpawnProvider(player, nil)
		self._freeRoam:Remove(player)
	end
	self:_broadcast(match)
	if match.onEnd then
		task.spawn(match.onEnd, match.result)
	end
	task.delay(MatchConfig.ResultsSeconds, function()
		self:_close(match)
	end)
end

function MatchService:_release(match: Match, player: Player)
	if self._playerMatch[player] ~= match then
		return
	end
	self._playerMatch[player] = nil
	if player.Parent == Players then
		player.Team = nil
		player.Neutral = true
		self:_leaderstats(player, nil)
		self._weapons:ClearLoadout(player)
		self._freeRoam:SetSpawnProvider(player, nil)
		self._freeRoam:Remove(player)
		self._state:FireClient(player, { id = match.id, phase = "closed" })
	end
end

function MatchService:_close(match: Match)
	if match.phase == "closed" then
		return
	end
	match.phase = "closed"
	for _, player in table.clone(match.players) do
		self:_release(match, player)
	end
	for _, connection in match.connections do
		connection:Disconnect()
	end
	if match.hack then
		match.hack:Destroy()
		match.hack = nil
	end
	if match.model.Parent then
		match.model:Destroy()
	end
	self._usedSlots[match.slot] = nil
	self._matches[match.id] = nil
end

-- A player leaves during the match (MatchLeave, or leaving the game).
function MatchService:_removePlayer(player: Player)
	local match = self._playerMatch[player]
	if not match then
		return
	end
	self:_release(match, player)
	local index = table.find(match.players, player)
	if index then
		table.remove(match.players, index)
	end
	if #match.players == 0 then
		self:_close(match)
	elseif match.phase ~= "ended" then
		self:_broadcast(match, { kind = "left", victim = player.DisplayName })
	end
end

-- Who stands in the capture zone: count per team (alive players only).
local function presence(match: Match): { [TeamId]: number }
	local count: { [TeamId]: number } = { A = 0, B = 0 }
	local zone = match.zone
	if not zone then
		return count
	end
	local radius = zone:GetAttribute("Radius")
	local height = zone:GetAttribute("Height")
	local r = if type(radius) == "number" then radius else 18
	local h = if type(height) == "number" then height else 18
	local base = zone.Position - Vector3.new(0, h / 2, 0)
	for _, player in match.players do
		local character = player.Character
		local root = character and character:FindFirstChild("HumanoidRootPart")
		local humanoid = character and character:FindFirstChildOfClass("Humanoid")
		if root and root:IsA("BasePart") and humanoid and humanoid.Health > 0 then
			local offset = root.Position - base
			if Vector2.new(offset.X, offset.Z).Magnitude <= r and offset.Y >= -2 and offset.Y <= h then
				local teamId = match.team[player]
				if teamId then
					count[teamId] += 1
				end
			end
		end
	end
	return count
end

-- Zone control step (rules in MatchConfig.Control).
function MatchService:_controlStep(match: Match, dt: number)
	local rules = MatchConfig.Control
	local count = presence(match)
	local capture = match.capture
	local inside = {}
	for teamId, n in count do
		if n > 0 then
			table.insert(inside, teamId)
		end
	end
	capture.contested = #inside > 1
	if #inside == 1 then
		local team = inside[1]
		if capture.owner ~= team then
			local rate = dt / rules.CaptureSeconds
			if capture.capturing and capture.capturing ~= team then
				-- undo the rival's partial capture first
				capture.progress -= rate
				if capture.progress <= 0 then
					capture.progress = 0
					capture.capturing = nil
				end
			else
				capture.capturing = team
				capture.progress += rate
				if capture.progress >= 1 then
					capture.owner = team
					capture.capturing = nil
					capture.progress = 0
					self:_broadcast(match, { kind = "capture", team = team })
				end
			end
		end
	end
	-- The owner scores while no rival stands on the point.
	local owner = capture.owner
	if owner then
		local rival = if owner == "A" then "B" else "A"
		if count[rival] == 0 then
			match.points[owner] = math.min(rules.ScoreLimit, match.points[owner] + dt * rules.ScoreLimit / rules.ScoreSeconds)
			match.score[owner] = math.floor(match.points[owner])
		end
	end
	if match.score.A >= rules.ScoreLimit or match.score.B >= rules.ScoreLimit then
		self:_finish(match)
		return
	end
	-- Tell the clients when something visible changed (at most 8 times a second).
	local signature = string.format("%s|%s|%d|%s|%d|%d", tostring(capture.owner), tostring(capture.capturing),
		math.floor(capture.progress * 50), tostring(capture.contested), match.score.A, match.score.B)
	local now = os.clock()
	if signature ~= match.sent and now - match.sentAt >= 0.125 then
		match.sent = signature
		match.sentAt = now
		self:_broadcast(match)
	end
end

-- Hack mode step: the round's events; past the time limit, overtime (the
-- VENTISCA CRÍTICA) until somebody hacks the console. Clients hear of each
-- new event (and of the overtime) in the feed.
function MatchService:_hackStep(match: Match, now: number)
	local hack = match.hack
	local before = hack:Event()
	hack:Step(now)
	local after = hack:Event()
	if hack:IsOvertime() and not match.overtime then
		match.overtime = true
		self:_broadcast(match, { kind = "overtime", id = after })
	elseif after ~= before and after ~= "" then
		self:_broadcast(match, { kind = "map_event", id = after })
	end
end

function MatchService:IsInMatch(player: Player): boolean
	return self._playerMatch[player] ~= nil
end

function MatchService:Run()
	self._leave.OnServerEvent:Connect(function(player: Player)
		self:_removePlayer(player)
	end)
	Players.PlayerRemoving:Connect(function(player)
		self:_removePlayer(player)
	end)
	-- The clock: end matches whose time ran out.
	RunService.Heartbeat:Connect(function(dt: number)
		local now = Workspace:GetServerTimeNow()
		for _, match in self._matches do
			if match.phase == "playing" and match.hack then
				self:_hackStep(match, now)
			elseif match.phase == "playing" and now >= match.endsAt then
				self:_finish(match)
			elseif match.phase == "playing" and match.mode == "control" then
				self:_controlStep(match, dt)
			end
		end
	end)
end

return MatchService
