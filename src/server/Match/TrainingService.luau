--!strict

-- MODO ENTRENAMIENTO: practice in shooter mode without a match. The player
-- picks a map (Lobby/MapPicker; one of MatchConfig.Training.Maps). The first
-- player to train on a map places one shared copy of it for the whole server
-- (MatchService:PlaceMap, in that map's own slot), with every weapon on a
-- pedestal (WeaponService armory, pick up with F) and practice dummies that
-- come back after dying (CombatService). Each trainee spawns on the training
-- team's spawns with the starting weapons and respawns there; a map's copy is
-- removed when its last trainee leaves.
-- TrainingStart (RemoteFunction): (mapName?) -> { ok, map | errorCode }; the
-- client then enters free roam in shooter mode on that map. TrainingLeave
-- (RemoteEvent): back to the lobby.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local MatchConfig = require(root.Config.MatchConfig)
local MapEventsConfig = require(root.Config.MapEventsConfig)
local RemoteNames = require(root.Network.RemoteNames)
local HackRound = require(script.Parent.HackRound)

local TrainingService = {}
TrainingService.__index = TrainingService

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

-- freeRoam: FreeRoamService; weapons: WeaponService; combat: CombatService;
-- matches: MatchService (map placement, and nobody trains mid-match).
function TrainingService.new(runtime: Folder, freeRoam: any, weapons: any, combat: any, matches: any)
	local remotes = runtime:WaitForChild(RemoteNames.Folder)
	return setmetatable({
		_freeRoam = freeRoam,
		_weapons = weapons,
		_combat = combat,
		_matches = matches,
		_start = remote(remotes, "RemoteFunction", RemoteNames.TrainingStart) :: RemoteFunction,
		_leave = remote(remotes, "RemoteEvent", RemoteNames.TrainingLeave) :: RemoteEvent,
		-- one shared practice copy per map in use
		_sessions = {} :: { [string]: Session },
		-- map each trainee is on
		_trainees = {} :: { [Player]: string },
	}, TrainingService)
end

type Zone = { pad: BasePart, perSecond: number }
type Session = { map: Model, zones: { Zone }, hack: any? }
type Entry = { key: string, map: string, slot: number, variant: string? }

local function entryOf(raw: any): Entry
	return { key = raw.key or raw.map, map = raw.map, slot = raw.slot, variant = raw.variant }
end

-- The training card asked for (its key: the map name, or a variant's own
-- key), else the default map.
local function trainingMap(name: any): Entry
	local settings = MatchConfig.Training
	for _, raw in settings.Maps do
		local entry = entryOf(raw)
		if entry.key == name then
			return entry
		end
	end
	for _, raw in settings.Maps do
		local entry = entryOf(raw)
		if entry.key == settings.Map then
			return entry
		end
	end
	return { key = settings.Map, map = settings.Map, slot = settings.Slot }
end

-- The shared copy of this training card's map, placed (with armory, dummies
-- and practice zones; a "hack" card also runs a hack round) on first use.
function TrainingService:_ensureMap(entry: Entry): Session?
	local session = self._sessions[entry.key]
	if session and session.map.Parent then
		return session
	end
	local placed = self._matches:PlaceMap(entry.map, entry.slot)
	if not placed then
		return nil
	end
	placed.Name = entry.map .. (if entry.variant == "hack" then "_Hackeo" else "_Entrenamiento")
	self._weapons:_buildArmory(placed)
	self._combat:_dummies(placed)
	local created: Session = { map = placed, zones = {}, hack = nil }
	self:_buildZones(placed, created.zones)
	if entry.variant == "hack" then
		self:_startHack(entry, created)
	end
	self._sessions[entry.key] = created
	print("[REALITY 2059] Modo entrenamiento: mapa " .. entry.key .. " listo")
	return created
end

-- PROVISIONAL hack round on a training copy: any trainee of this card may
-- hack; a hack shows who did it and the round starts over a few seconds later.
function TrainingService:_startHack(entry: Entry, session: Session)
	local round
	round = HackRound.new(session.map, entry.map, {
		showClock = true,
		canHack = function(player: Player): boolean
			return self._trainees[player] == entry.key
		end,
		onHacked = function(player: Player)
			print("[REALITY 2059] Entrenamiento hackeo: consola hackeada por " .. player.DisplayName)
			task.delay(MapEventsConfig.Hack.TrainingRestartSeconds, function()
				if session.hack == round and session.map.Parent then
					round:Start(Workspace:GetServerTimeNow())
				end
			end)
		end,
	})
	session.hack = round
	if round then
		round:Start(Workspace:GetServerTimeNow())
	end
end

-- Practice zones beside the spawns (MatchConfig.Training.Zones): standing in
-- one hurts or heals, applied here on the server like real damage, so the
-- HUD's CRÍTICO / ELIMINADO / healing can be tried without an opponent.
function TrainingService:_buildZones(map: Model, zones: { Zone })
	local bounds = map:FindFirstChild("Bounds")
	local area = bounds and bounds:FindFirstChild("PlayArea")
	if not area or not area:IsA("BasePart") then
		return
	end
	local floor = area.Position - Vector3.new(0, area.Size.Y / 2, 0)
	local folder = Instance.new("Folder")
	folder.Name = "PracticeZones"
	folder.Parent = map
	local spots = map:FindFirstChild("PracticeZoneSpots")
	for _, zone in MatchConfig.Training.Zones do
		local pad = Instance.new("Part")
		pad.Name = zone.name
		pad.Anchored = true
		pad.CanCollide = false
		pad.CanQuery = false
		pad.CanTouch = false
		pad.Material = Enum.Material.Neon
		pad.Color = zone.color
		pad.Transparency = 0.45
		pad.Size = Vector3.new(zone.size, 0.25, zone.size)
		local spot = spots and spots:FindFirstChild(zone.name)
		local at = if spot and spot:IsA("BasePart") then spot.Position - Vector3.new(0, spot.Size.Y / 2, 0) else floor + zone.offset
		pad.CFrame = CFrame.new(at + Vector3.new(0, 0.15, 0))
		pad.Parent = folder
		local light = Instance.new("PointLight")
		light.Color = zone.color
		light.Range = 14
		light.Brightness = 1.5
		light.Parent = pad
		local sign = Instance.new("BillboardGui")
		sign.Size = UDim2.fromOffset(240, 54)
		sign.StudsOffset = Vector3.new(0, 4.5, 0)
		sign.MaxDistance = 140
		sign.LightInfluence = 0
		sign.Parent = pad
		local title = Instance.new("TextLabel")
		title.Size = UDim2.new(1, 0, 0, 30)
		title.BackgroundTransparency = 1
		title.Font = Enum.Font.SciFi
		title.TextSize = 24
		title.TextColor3 = zone.color
		title.TextStrokeTransparency = 0.4
		title.Text = zone.label
		title.Parent = sign
		local detail = Instance.new("TextLabel")
		detail.Position = UDim2.fromOffset(0, 30)
		detail.Size = UDim2.new(1, 0, 0, 20)
		detail.BackgroundTransparency = 1
		detail.Font = Enum.Font.Code
		detail.TextSize = 15
		detail.TextColor3 = Color3.fromRGB(234, 247, 255)
		detail.TextStrokeTransparency = 0.4
		detail.Text = zone.detail
		detail.Parent = sign
		table.insert(zones, { pad = pad, perSecond = zone.perSecond })
	end
end

-- Every tick: trainees standing on a zone take its damage (negative heals).
function TrainingService:_tickZones(seconds: number)
	for player, mapName in self._trainees do
		local session = self._sessions[mapName]
		if not session then
			continue
		end
		local character = player.Character
		local rootPart = character and character:FindFirstChild("HumanoidRootPart")
		local humanoid = character and character:FindFirstChildOfClass("Humanoid")
		if rootPart and rootPart:IsA("BasePart") and humanoid and humanoid.Health > 0 then
			for _, zone in session.zones do
				local pad = zone.pad
				local inside = pad.CFrame:PointToObjectSpace(rootPart.Position)
				if math.abs(inside.X) <= pad.Size.X / 2 and math.abs(inside.Z) <= pad.Size.Z / 2 and inside.Y > -1 and inside.Y < 8 then
					if zone.perSecond > 0 then
						humanoid:TakeDamage(zone.perSecond * seconds)
					else
						humanoid.Health = math.min(humanoid.MaxHealth, humanoid.Health - zone.perSecond * seconds)
					end
				end
			end
		end
	end
end

local function spawnsOf(map: Model, team: string): { BasePart }
	local spawns = map:FindFirstChild("Spawns")
	local folder = spawns and spawns:FindFirstChild("Team" .. team)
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

function TrainingService:_join(player: Player, requested: any): any
	if self._matches:IsInMatch(player) then
		return { ok = false, errorCode = "IN_MATCH" }
	end
	local entry = trainingMap(requested)
	-- Switching cards: leave the previous one first.
	local previous = self._trainees[player]
	if previous and previous ~= entry.key then
		self:_release(player)
	end
	local session = self:_ensureMap(entry)
	if not session then
		return { ok = false, errorCode = "MAP_NOT_FOUND" }
	end
	local points = spawnsOf(session.map, MatchConfig.Training.Team)
	self._trainees[player] = entry.key
	self._freeRoam:SetSpawnProvider(player, function(): CFrame?
		if #points == 0 then
			return nil
		end
		return points[math.random(1, #points)].CFrame
	end)
	local weapons = MatchConfig.StartingWeapons
	if #weapons == 0 then
		weapons = self._weapons:DefaultWeapons()
	end
	self._weapons:SetLoadout(player, weapons)
	return { ok = true, map = entry.map, key = entry.key }
end

-- Back to the lobby (or gone): weapons and spawn point cleared; a map's copy
-- goes when nobody is training on it any more.
function TrainingService:_release(player: Player)
	local mapName = self._trainees[player]
	if not mapName then
		return
	end
	self._trainees[player] = nil
	-- A match that just started owns the spawn point and loadout now.
	if player.Parent == Players and not self._matches:IsInMatch(player) then
		self._weapons:ClearLoadout(player)
		self._freeRoam:SetSpawnProvider(player, nil)
	end
	for _, other in self._trainees do
		if other == mapName then
			return
		end
	end
	local session = self._sessions[mapName]
	if session then
		if session.hack then
			session.hack:Destroy()
			session.hack = nil
		end
		session.map:Destroy()
		self._sessions[mapName] = nil
	end
end

function TrainingService:IsTraining(player: Player): boolean
	return self._trainees[player] ~= nil
end

function TrainingService:Run()
	self._start.OnServerInvoke = function(player: Player, mapName: any)
		return self:_join(player, mapName)
	end
	self._leave.OnServerEvent:Connect(function(player: Player)
		self:_release(player)
	end)
	Players.PlayerRemoving:Connect(function(player)
		self:_release(player)
	end)
	-- Practice zones tick a few times a second.
	local ZONE_TICK = 0.25
	local elapsed = 0
	RunService.Heartbeat:Connect(function(deltaTime: number)
		-- hack rounds (clock and map events) of the hack training cards
		local now = Workspace:GetServerTimeNow()
		for _, session in self._sessions do
			if session.hack then
				session.hack:Step(now)
			end
		end
		elapsed += deltaTime
		if elapsed >= ZONE_TICK then
			self:_tickZones(elapsed)
			elapsed = 0
		end
	end)
end

return TrainingService
