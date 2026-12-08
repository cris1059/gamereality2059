--!strict

-- MODO LIBRE on the client: asks the server to spawn the player's R15 avatar
-- in City2059, follows it with the default camera, runs the day/night cycle
-- (FreeRoamLighting) and the HUD. SHIFT (or the CORRER button) switches
-- between walking and running.

local ContextActionService = game:GetService("ContextActionService")
local ContentProvider = game:GetService("ContentProvider")
local Lighting = game:GetService("Lighting")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local FreeRoamConfig = require(root.Config.FreeRoamConfig)
local LeanConfig = require(root.Config.LeanConfig)
local LeanPose = require(root.Combat.LeanPose)
local RemoteNames = require(root.Network.RemoteNames)
local FreeRoamLighting = require(script.Parent.FreeRoamLighting)
local FreeRoamHUD = require(script.Parent.FreeRoamHUD)
local InventoryController = require(script.Parent.Parent.Inventory.InventoryController)
local CityLife = require(script.Parent.CityLife)
local GraphicsSettings = require(script.Parent.Parent.Settings.GraphicsSettings)
local ShooterCamera = require(script.Parent.Parent.Combat.ShooterCamera)
local WeaponController = require(script.Parent.Parent.Combat.WeaponController)
local MapLighting = require(script.Parent.Parent.Combat.MapLighting)
local MapWeather = require(script.Parent.Parent.Weather.MapWeather)
local ShooterAnimation = require(script.Parent.Parent.Combat.ShooterAnimation)
local MovementController = require(script.Parent.Parent.Combat.MovementController)
local CombatController = require(script.Parent.Parent.Combat.CombatController)
local AbilityController = require(script.Parent.Parent.Combat.AbilityController)
local CombatHUD = require(script.Parent.Parent.HUD.CombatHUD)
local CameraShake = require(script.Parent.Parent.Combat.CameraShake)
local Profiled = require(script.Parent.Parent.Debug.Profiled)
local MapIntro = require(script.Parent.Parent.Intro.MapIntro)
local MapIntroShots = require(root.Intro.MapIntroShots)
local MapsConfig = require(root.Config.MapsConfig)
local MapIntroConfig = require(root.Config.MapIntroConfig)

local FreeRoamController = {}
FreeRoamController.__index = FreeRoamController

local SPRINT_ACTION = "Reality2059Sprint"
local CAMERA_ACTION = "Reality2059CameraMode"

function FreeRoamController.new(playerGui: PlayerGui, morphLabConfig)
	local runtime = root:WaitForChild("Runtime")
	local self = setmetatable({
		_runtime = runtime,
		_lighting = FreeRoamLighting.new(FreeRoamConfig, runtime),
		_hud = FreeRoamHUD.new(playerGui, morphLabConfig),
		_inventory = InventoryController.new(playerGui, morphLabConfig),
		_cityLife = CityLife.new(morphLabConfig),
		_shooterCamera = ShooterCamera.new(playerGui),
		_weapons = WeaponController.new(playerGui),
		_mapLighting = MapLighting.new(),
		-- the map's weather (El Aliviadero's storm), on top of its lighting
		_weather = MapWeather.new(),
		-- Flyover of the map on entering it (shooter mode); while it plays the
		-- camera rig stands aside (_cinematic).
		_intro = MapIntro.new(playerGui),
		_cinematic = false,
		-- Admin bar asked to skip the intro still loading (SkipIntro).
		_skipIntro = false,
		-- MODO ENTRENAMIENTO (its MENÚ button is this controller's HUD).
		_training = false,
		_animation = nil :: any,
		_movement = nil :: any,
		_combat = nil :: any,
		_ability = nil :: any,
		-- Shooter mode (map tests, later matches): no city HUD, clock,
		-- inventory or city life; the camera follows the mouse.
		_shooter = false,
		_active = false,
		_sprinting = false,
		_firstPerson = false,
		_onExit = nil,
		_connections = {},
		_clockConnection = nil,
	}, FreeRoamController)
	local function isAiming(): boolean
		return self._shooterCamera:IsAiming()
	end
	-- 0..1 into the sights over the weapon's aim time (pose and accuracy).
	local function aimProgress(): number
		return self._shooterCamera:GetAimProgress()
	end
	self._animation = ShooterAnimation.new(isAiming, aimProgress)
	self._movement = MovementController.new(playerGui, self._animation, isAiming)
	-- The camera widens a little in a slide.
	self._shooterCamera:SetSlideSource(function(): number
		local amount = self._animation:GetSlide()
		return amount
	end)
	self._combat = CombatController.new(playerGui, self._animation, isAiming, function()
		self._movement:StopSprint()
	end, aimProgress)
	-- Class abilities (X / RB) in the shooter mode.
	self._ability = AbilityController.new()
	self._hud:Bind({
		exit = function()
			if self._onExit then
				self._onExit()
			end
		end,
		toggleSprint = function()
			self:_setSprint(not self._sprinting)
		end,
	})
	return self
end

function FreeRoamController:SetExitHandler(handler: () -> ())
	self._onExit = handler
end

function FreeRoamController:_humanoid(): Humanoid?
	local character = Players.LocalPlayer.Character
	return character and character:FindFirstChildOfClass("Humanoid")
end

function FreeRoamController:_setSprint(sprinting: boolean)
	self._sprinting = sprinting
	local humanoid = self:_humanoid()
	if humanoid then
		humanoid.WalkSpeed = if sprinting then FreeRoamConfig.Movement.RunSpeed else FreeRoamConfig.Movement.WalkSpeed
	end
	self._hud:SetSprinting(sprinting)
end

-- Locks the zoom to the current mode (Roblox fades the avatar itself when
-- the camera reaches first person).
function FreeRoamController:_applyCameraMode()
	local settings = FreeRoamConfig.Camera
	local distance = if self._firstPerson then settings.FirstPersonDistance else settings.ThirdPersonDistance
	local player = Players.LocalPlayer
	-- Max first so Min never exceeds it while switching.
	player.CameraMaxZoomDistance = math.max(distance, player.CameraMinZoomDistance)
	player.CameraMinZoomDistance = distance
	player.CameraMaxZoomDistance = distance
end

-- Over-the-shoulder rig, run right after the default camera each frame:
-- 1. shift the orbit pivot sideways in camera space, over the right shoulder
--    (character on the left of the screen), plus the lean (shooter mode,
--    Q / E, LeanConfig) with a slight roll;
-- 2. collide both the shoulder shift and the orbit arm against
--    City2059/Colisiones, because Roblox's own occlusion only stops at
--    visible solid parts and the city's colliders are invisible.
-- In first person a lean shifts and rolls the view the same way (no orbit).
local CAMERA_RIG = "Reality2059CameraRig"
local LEAN_LEFT_ACTION = "Reality2059LeanLeft"
local LEAN_RIGHT_ACTION = "Reality2059LeanRight"
local OCCLUSION_MARGIN = 0.6

-- Shooter mode: the body turns with the view at once. Roblox turns the
-- character towards the camera at a limited rate, so on fast turns the body,
-- and with it the weapon and hands, trailed the view (in first person they
-- swung off the screen). Done right after the camera moves each frame, before
-- the pose and physics, so the weapon is drawn where the view is.
local function faceDirection(direction: Vector3)
	local character = Players.LocalPlayer.Character
	local root = character and character:FindFirstChild("HumanoidRootPart")
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if not root or not root:IsA("BasePart") or not humanoid or humanoid.Health <= 0 or humanoid.Sit then
		return
	end
	-- Studio checks only: lets a test camera orbit the character.
	if Workspace:GetAttribute("R2059FreeFacing") == true then
		return
	end
	local flat = Vector3.new(direction.X, 0, direction.Z)
	if flat.Magnitude < 1e-3 then
		return
	end
	local position = root.Position
	root.CFrame = CFrame.lookAt(position, position + flat.Unit)
end

local function clampRay(origin: Vector3, offset: Vector3, params: RaycastParams?): Vector3
	if not params or offset.Magnitude < 1e-3 then
		return offset
	end
	local hit = Workspace:Raycast(origin, offset, params)
	if not hit then
		return offset
	end
	return offset.Unit * math.max(hit.Distance - OCCLUSION_MARGIN, 0)
end

-- Camera shake (CameraShake: the stride, hard landings), last thing each
-- frame: a move in the view plane, never through a wall, and a roll about the
-- view axis. The focus moves along so Roblox does not turn the character.
local function applyShake(camera: Camera, offset: Vector3, roll: number, params: RaycastParams?)
	if offset.Magnitude < 1e-4 and math.abs(roll) < 1e-5 then
		return
	end
	local frame = camera.CFrame
	local move = clampRay(frame.Position, frame:VectorToWorldSpace(offset), params)
	camera.CFrame = (frame + move) * CFrame.Angles(0, 0, roll)
	camera.Focus = camera.Focus + move
end

function FreeRoamController:_bindCameraRig()
	local settings = FreeRoamConfig.Camera
	local city = Workspace:FindFirstChild(FreeRoamConfig.CityModelName, true)
	-- Streamed colliders live in their own model (FreeRoamConfig.StreamCollisions);
	-- the Include filter covers the parts that stream in later.
	local colliders = Workspace:FindFirstChild(FreeRoamConfig.StreamedCollisionModelName)
		or (city and city:FindFirstChild(FreeRoamConfig.CollisionFolderName))
	local params: RaycastParams? = nil
	if colliders then
		params = RaycastParams.new()
		params.FilterType = Enum.RaycastFilterType.Include
		params.FilterDescendantsInstances = { colliders }
	else
		warn("[REALITY 2059] Camera collision off: City2059/Colisiones not found")
	end
	RunService:BindToRenderStep(CAMERA_RIG, Enum.RenderPriority.Camera.Value + 1, Profiled("R2059 CameraRig", function(deltaTime: number)
		local camera = Workspace.CurrentCamera
		if not camera or self._cinematic then
			return
		end
		local shakeOffset, shakeRoll = CameraShake.step(deltaTime, self._firstPerson, self._shooterCamera:GetAimProgress())
		local lean = if self._shooter then self._animation:GetLean() else 0
		-- Sliding, the view leans into a turn a little (about the view axis).
		local slideRoll = 0
		if self._shooter then
			local _, roll = self._animation:GetSlide()
			slideRoll = roll
		end
		local cameraFrame = camera.CFrame
		if self._firstPerson then
			-- The eye moves with the upper body about the waist (LeanPose), as
			-- the head does, and rolls by the same angle, so the weapon and
			-- hands keep their place on screen. The roll is about the view
			-- axis: the default camera starts each frame from this one, and
			-- any change to where it looks would build up. The focus moves by
			-- the same amount: Roblox turns the character along focus - camera,
			-- and with the camera only half a stud from it a lone sideways
			-- shift spun the body. The move never goes through a wall.
			local character = Players.LocalPlayer.Character
			local lowerTorso = character and character:FindFirstChild("LowerTorso")
			if math.abs(lean) > 1e-3 and lowerTorso and lowerTorso:IsA("BasePart") then
				local leaned = LeanPose.upperBodyTransform(lowerTorso.CFrame, lowerTorso.Size, lean) * cameraFrame.Position
				local offset = clampRay(cameraFrame.Position, leaned - cameraFrame.Position, params)
				camera.CFrame = (cameraFrame.Rotation + (cameraFrame.Position + offset)) * CFrame.Angles(0, 0, LeanPose.roll(lean) + slideRoll)
				camera.Focus = camera.Focus + offset
			elseif math.abs(slideRoll) > 1e-4 then
				camera.CFrame = cameraFrame * CFrame.Angles(0, 0, slideRoll)
			end
			if self._shooter then
				faceDirection(camera.CFrame.LookVector)
			end
			applyShake(camera, shakeOffset, shakeRoll, params)
			return
		end
		local focus = camera.Focus.Position
		local arm = cameraFrame.Position - focus
		local shift = cameraFrame.RightVector * (settings.ShoulderOffset.X + LeanConfig.ThirdPersonShift * lean)
			+ Vector3.yAxis * settings.ShoulderOffset.Y
		local pivot = focus + clampRay(focus, shift, params)
		local position = pivot + clampRay(pivot, arm, params)
		camera.CFrame = (cameraFrame.Rotation + position) * CFrame.Angles(0, 0, -lean * math.rad(LeanConfig.ThirdPersonRoll) + slideRoll)
		-- Roblox turns the character along focus - camera: moving the focus
		-- with the shoulder shift keeps the body facing the crosshair (it was
		-- turned ~16 degrees off it, more while leaning).
		camera.Focus = CFrame.new(pivot)
		if self._shooter then
			faceDirection(pivot - camera.CFrame.Position)
		end
		applyShake(camera, shakeOffset, shakeRoll, params)
	end))
	if self._shooter then
		for _, entry in { { LEAN_LEFT_ACTION, -1, LeanConfig.LeftKeys }, { LEAN_RIGHT_ACTION, 1, LeanConfig.RightKeys } } do
			local side = entry[2] :: number
			ContextActionService:BindAction(entry[1] :: string, function(_, state)
				if state == Enum.UserInputState.Begin then
					self._animation:ToggleLean(side)
				end
				return Enum.ContextActionResult.Sink
			end, false, table.unpack(entry[3] :: { Enum.KeyCode }))
		end
	end
end

-- Default custom camera on the avatar's humanoid.
function FreeRoamController:_attachCamera(character: Model)
	local humanoid = character:WaitForChild("Humanoid", 10)
	local camera = Workspace.CurrentCamera
	if camera and humanoid then
		camera.CameraType = Enum.CameraType.Custom
		camera.CameraSubject = humanoid
	end
	self:_applyCameraMode()
	self:_setSprint(self._sprinting)
end

-- character: the validated draft from MORPHLAB / the profile.
-- options.shooter: shooter mode (see _shooter); options.map: the map being
-- played (MapsConfig: its day / night lighting replaces the city's cycle).
function FreeRoamController:Activate(character, options: { shooter: boolean?, map: string?, training: boolean? }?): (boolean, string?)
	if self._active then
		return true, nil
	end
	local shooter = options ~= nil and options.shooter == true
	local remotes = self._runtime:WaitForChild(RemoteNames.Folder)
	local enter = remotes:WaitForChild(RemoteNames.EnterFreeRoam, 10) :: RemoteFunction?
	if not enter then
		return false, "FREE_ROAM_UNAVAILABLE"
	end
	local ok, result = pcall(function()
		return enter:InvokeServer(character)
	end)
	if not ok or type(result) ~= "table" or not result.ok then
		return false, if ok and type(result) == "table" then tostring(result.errorCode) else "FREE_ROAM_REQUEST_FAILED"
	end
	local player = Players.LocalPlayer
	local spawned = player.Character or player.CharacterAdded:Wait()
	self._active = true
	self._shooter = shooter
	self._sprinting = false
	local quality = GraphicsSettings.Get()
	local mapName = options and options.map
	if mapName then
		self._mapLighting:Apply(mapName)
		self._weather:Start(mapName, quality.weather)
	else
		self._lighting:SetQuality(quality)
		self._lighting:Start()
	end
	if not shooter then
		self._cityLife:Start(quality.cityLife)
	end
	-- CONFIGURACIÓN can change the profile while roaming.
	table.insert(self._connections, GraphicsSettings.Changed:Connect(function(profile)
		if not mapName then
			self._lighting:SetQuality(profile)
		else
			self._weather:SetQuality(profile.weather)
		end
		if not self._shooter then
			self._cityLife:Stop()
			self._cityLife:Start(profile.cityLife)
		end
	end))
	self:_attachCamera(spawned)
	table.insert(self._connections, player.CharacterAdded:Connect(function(newCharacter)
		-- Respawn after a fall: same camera and speed.
		self:_attachCamera(newCharacter)
	end))
	-- Shooter mode has its own sprint (with stamina) in MovementController.
	if not shooter then
		ContextActionService:BindAction(SPRINT_ACTION, function(_, state)
			if state == Enum.UserInputState.Begin then
				self:_setSprint(true)
			elseif state == Enum.UserInputState.End then
				self:_setSprint(false)
			end
			-- Sink: SHIFT would otherwise also toggle shift-lock.
			return Enum.ContextActionResult.Sink
		end, false, Enum.KeyCode.LeftShift, Enum.KeyCode.RightShift, Enum.KeyCode.ButtonL3)
	end
	self:_bindCameraRig()
	ContextActionService:BindAction(CAMERA_ACTION, function(_, state)
		if state == Enum.UserInputState.Begin then
			self._firstPerson = not self._firstPerson
			self:_applyCameraMode()
		end
		return Enum.ContextActionResult.Sink
	end, false, table.unpack(FreeRoamConfig.Camera.ToggleKeys))
	if shooter then
		-- The combat HUD (health, weapon, crosshair, match strip) first, so the
		-- controllers below feed a live HUD.
		local combatHud = CombatHUD.get()
		combatHud:SetProfile(character)
		combatHud:Enable({ training = options ~= nil and options.training == true })
		self._shooterCamera:Enable()
		self._weapons:Enable()
		self._animation:Enable()
		self._movement:Enable()
		self._combat:Enable()
		self._ability:Enable(if type(character) == "table" then character.classId else nil)
		if options and options.training then
			-- MODO ENTRENAMIENTO: only the MENÚ button of this HUD (the title is
			-- in the combat HUD's top strip).
			self._training = true
			self._hud:SetTraining(true)
			self._hud:Show()
		end
	else
		self._clockConnection = RunService.Heartbeat:Connect(function()
			local hour = self._lighting:GetClockTime()
			self._hud:SetClock(hour, self._lighting:IsNight(hour))
		end)
		self._hud:Show()
		self._inventory:Enable()
	end
	return true, nil
end

-- The map the player stands in: a match / training copy (Workspace.Matches)
-- or the workshop map (Studio map test), with its Bounds/PlayArea.
local function mapAround(position: Vector3): (Model?, BasePart?)
	for _, folderName in { "Matches", "MapWorkshop" } do
		local folder = Workspace:FindFirstChild(folderName)
		for _, model in if folder then folder:GetChildren() else {} do
			local bounds = model:FindFirstChild("Bounds")
			local area = bounds and bounds:FindFirstChild("PlayArea")
			if model:IsA("Model") and area and area:IsA("BasePart") then
				local offset = area.CFrame:PointToObjectSpace(position)
				local half = area.Size / 2
				if math.abs(offset.X) <= half.X + 4 and math.abs(offset.Z) <= half.Z + 4 and math.abs(offset.Y) <= half.Y + 20 then
					return model, area
				end
			end
		end
	end
	return nil, nil
end

local function centroid(folder: Instance?): Vector3?
	if not folder then
		return nil
	end
	local sum, count = Vector3.zero, 0
	for _, part in folder:GetDescendants() do
		if part:IsA("BasePart") then
			sum += part.Position
			count += 1
		end
	end
	return if count > 0 then sum / count else nil
end

-- Yields (camera already on the first shot, loading screen up) until the
-- map's content has loaded — meshes, textures, signs — and the asset queue is
-- empty (at most Timing.maxLoad), then Timing.warmup more so the engine has
-- drawn its lights in: the first shot never opens on a map still switched off.
-- The engine does not relight a map copy that appears after the lighting
-- was set: its lights stay off (shops, windows and floor dark) until some
-- Lighting property changes, and with the city streaming in the relight
-- takes seconds. An unnoticeable exposure change starts it.
local function relight()
	local exposure = Lighting.ExposureCompensation
	Lighting.ExposureCompensation = exposure + 0.001
	task.wait(0.1)
	Lighting.ExposureCompensation = exposure
end

local function waitForMap(model: Model, onStage: ((string, number) -> ())?)
	local timing = MapIntroShots.Timing
	local started = os.clock()
	-- At once, so the relight runs while the content loads.
	relight()
	if onStage then
		onStage("CARGANDO TEXTURAS DEL MAPA", 0.9)
	end
	local content = {}
	for _, item in model:GetDescendants() do
		if item:IsA("MeshPart") or item:IsA("Decal") or item:IsA("Texture") or item:IsA("SurfaceAppearance")
			or item:IsA("ImageLabel") or item:IsA("ImageButton") then
			table.insert(content, item)
		end
	end
	local loaded = false
	task.spawn(function()
		pcall(function()
			ContentProvider:PreloadAsync(content)
		end)
		loaded = true
	end)
	while not loaded and os.clock() - started < timing.maxLoad do
		task.wait(0.1)
	end
	while ContentProvider.RequestQueueSize > 0 and os.clock() - started < timing.maxLoad do
		task.wait(0.1)
	end
	if onStage then
		onStage("ENCENDIENDO LUCES", 0.97)
	end
	-- Again with everything loaded (seen in Studio 2026-11-24: without this
	-- the first shot opened on a dark map), then time for it to be drawn.
	relight()
	-- The relight is drawn over several frames (fewer per second on a slow
	-- machine): wait for drawn frames, not only seconds.
	local frames = 0
	local counter = RunService.RenderStepped:Connect(function()
		frames += 1
	end)
	local lit = os.clock()
	while (frames < timing.warmupFrames or os.clock() - lit < timing.warmup) and os.clock() - started < timing.maxLoad do
		task.wait()
	end
	counter:Disconnect()
end

-- Race-style flyover of the map the player has just entered (Intro/MapIntro),
-- then control. Call it while the loading screen is still up: the intro's
-- black screen goes up first (input locked), the map streams in, and the
-- flyover is what the loading screen opens onto. options.endsAt: server time
-- the match starts (the intro fits in the countdown, or there is none when
-- too little is left); options.inMatch adds the match-only controls to the
-- panel; options.onStage(text, progress) reports the wait to the loading
-- screen. Returns once the flyover has started (streaming + waitForMap).
function FreeRoamController:PlayIntro(mapKey: string?, options: { endsAt: number?, inMatch: boolean?, onStage: ((string, number) -> ())? }?)
	if not self._active or not self._shooter or self._intro:IsActive() then
		return
	end
	-- Match countdown: nobody moves before the match starts, whether the
	-- flyover plays whole, is cut to fit or is skipped.
	if options and options.endsAt then
		self._intro:HoldUntil(options.endsAt)
	end
	local player = Players.LocalPlayer
	-- Admin bar: SALTAR INTRO (attribute set by the server's AdminService).
	if player:GetAttribute("AdminSkipIntro") == true then
		return
	end
	self._skipIntro = false
	local character = player.Character
	local rootPart = character and character:FindFirstChild("HumanoidRootPart")
	if not character or not rootPart or not rootPart:IsA("BasePart") then
		return
	end
	self._intro:Prepare()
	-- The camera rig stands aside from now on: it would turn the character
	-- towards wherever the camera happens to be.
	self._cinematic = true
	local function abort()
		self._intro:Cancel()
		self._cinematic = false
	end
	-- The map around the player has to be there before the camera flies over it.
	pcall(function()
		player:RequestStreamAroundAsync(rootPart.Position, 2)
	end)
	if not self._active or self._skipIntro then
		abort()
		return
	end
	local model, area = mapAround(rootPart.Position)
	if not model or not area then
		warn("[REALITY 2059] Intro del mapa: no se encontró el mapa (Bounds/PlayArea) alrededor del jugador")
		abort()
		return
	end
	-- The character faces where its spawn pad faces (the reveal starts on its face).
	local nearest: BasePart? = nil
	local spawnFolder = model:FindFirstChild("Spawns")
	for _, pad in if spawnFolder then spawnFolder:GetDescendants() else {} do
		if pad:IsA("BasePart") and (not nearest or (pad.Position - rootPart.Position).Magnitude < (nearest.Position - rootPart.Position).Magnitude) then
			nearest = pad
		end
	end
	if nearest then
		local look = Vector3.new(nearest.CFrame.LookVector.X, 0, nearest.CFrame.LookVector.Z)
		if look.Magnitude > 1e-3 then
			rootPart.CFrame = CFrame.lookAt(rootPart.Position, rootPart.Position + look.Unit)
		end
	end
	local spawns = model:FindFirstChild("Spawns")
	local teamA = centroid(spawns and spawns:FindFirstChild("TeamA"))
	local teamB = centroid(spawns and spawns:FindFirstChild("TeamB"))
	local home, rival = teamA, teamB
	if teamA and teamB and (teamB - rootPart.Position).Magnitude < (teamA - rootPart.Position).Magnitude then
		home, rival = teamB, teamA
	end
	local floor = area.Position - Vector3.new(0, area.Size.Y / 2, 0)
	-- Maps with a hand-placed intro (Config/MapIntroConfig) use it, mirrored
	-- for the east-side team; the rest get the procedural flyover.
	local authored = if mapKey then (MapIntroConfig :: any)[mapKey] else nil
	local shots
	if authored then
		local mirror = home ~= nil and home.X > floor.X
		shots = MapIntroShots.authored(authored, floor, mirror, rootPart.CFrame)
	else
		shots = MapIntroShots.build({
			floor = floor,
			size = area.Size,
			home = home,
			rival = rival,
			player = rootPart.CFrame,
		})
		-- The last shot ends behind the player: never inside a wall.
		local last = shots[#shots]
		if last and last.name == "home" and not last.orbit then
			local params = RaycastParams.new()
			params.FilterType = Enum.RaycastFilterType.Exclude
			params.FilterDescendantsInstances = { character }
			local head = rootPart.Position + Vector3.new(0, 2, 0)
			local reach = last.to - head
			local hit = Workspace:Raycast(head, reach, params)
			if hit then
				last.to = head + reach.Unit * math.max(hit.Distance - 1, 2)
			end
		end
	end
	-- The reveal round the player stays inside their room: rays against the
	-- map's collision walls (the visible meshes are not queryable).
	local clampParams = RaycastParams.new()
	clampParams.FilterType = Enum.RaycastFilterType.Include
	clampParams.FilterDescendantsInstances = { model:FindFirstChild("Geometry") or model }
	-- The loading screen stays up until the first shot looks right: the
	-- camera waits there while the map's content loads and its lights come on.
	if shots[1] then
		self._intro:Stage(shots[1])
		waitForMap(model, options and options.onStage)
		if not self._active or self._skipIntro then
			abort()
			return
		end
	end
	local budget: number? = nil
	if options and options.endsAt then
		budget = options.endsAt - Workspace:GetServerTimeNow() - 0.3
	end
	shots = MapIntroShots.fit(shots, budget)
	if #shots == 0 then
		abort()
		return
	end
	local info = mapKey and (MapsConfig.Maps :: any)[mapKey]
	local subtitle = if info then string.format("%s  ·  %s", info.district or "", info.mode or "") else nil
	local hud = CombatHUD.get()
	-- Nothing of the gameplay HUD over the intro (combat HUD, training MENÚ).
	local function showHud(visible: boolean)
		hud:SetSuppressed(not visible)
		if self._training then
			if visible then
				self._hud:Show()
			else
				self._hud:Hide()
			end
		end
	end
	showHud(false)
	local played = self._intro:Play({
		shots = shots,
		title = if info then info.name else string.upper(mapKey or model.Name),
		subtitle = subtitle,
		accent = info and info.accent,
		inMatch = options ~= nil and options.inMatch == true,
		clampParams = clampParams,
		onFinished = function()
			self._cinematic = false
			if self._active then
				showHud(true)
			end
		end,
	})
	if not played then
		self._cinematic = false
		showHud(true)
	end
end

-- A map intro is up (behind the loading screen or playing).
function FreeRoamController:IsIntroActive(): boolean
	return self._intro:IsActive()
end

-- Admin bar: SALTAR AHORA. A playing flyover ends now; one still waiting for
-- the map to load is called off before it plays.
function FreeRoamController:SkipIntro(): boolean
	if self._intro:Skip() then
		return true
	end
	if self._intro:IsActive() then
		self._skipIntro = true
		return true
	end
	return false
end

function FreeRoamController:Deactivate()
	if not self._active then
		return
	end
	self._active = false
	self._intro:Stop()
	self._cinematic = false
	CombatHUD.get():SetSuppressed(false)
	ContextActionService:UnbindAction(SPRINT_ACTION)
	ContextActionService:UnbindAction(CAMERA_ACTION)
	pcall(RunService.UnbindFromRenderStep, RunService, CAMERA_RIG)
	ContextActionService:UnbindAction(LEAN_LEFT_ACTION)
	ContextActionService:UnbindAction(LEAN_RIGHT_ACTION)
	self._firstPerson = false
	Players.LocalPlayer.CameraMaxZoomDistance = FreeRoamConfig.Camera.DefaultMaxZoom
	Players.LocalPlayer.CameraMinZoomDistance = FreeRoamConfig.Camera.DefaultMinZoom
	for _, connection in self._connections do
		connection:Disconnect()
	end
	self._connections = {}
	if self._clockConnection then
		self._clockConnection:Disconnect()
		self._clockConnection = nil
	end
	self._hud:Hide()
	self._hud:SetTraining(false)
	self._training = false
	CombatHUD.get():Disable()
	self._inventory:Disable()
	self._shooterCamera:Disable()
	self._weapons:Disable()
	self._combat:Disable()
	self._ability:Disable()
	self._movement:Disable()
	self._animation:Disable()
	self._shooter = false
	self._lighting:Stop()
	-- the storm's flashes and sky first: they sit on the map's lighting
	self._weather:Stop()
	self._mapLighting:Restore()
	self._cityLife:Stop()
	local remotes = self._runtime:FindFirstChild(RemoteNames.Folder)
	local leave = remotes and remotes:FindFirstChild(RemoteNames.LeaveFreeRoam)
	if leave and leave:IsA("RemoteFunction") then
		pcall(function()
			leave:InvokeServer()
		end)
	end
end

function FreeRoamController:IsActive(): boolean
	return self._active
end

function FreeRoamController:Destroy()
	self:Deactivate()
	self._intro:Destroy()
	self._hud:Destroy()
	self._inventory:Destroy()
	self._shooterCamera:Destroy()
	self._weapons:Destroy()
	self._combat:Destroy()
	self._movement:Destroy()
end

return FreeRoamController
