--!strict

local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local gameConfig = require(root.Config.GameConfig)
local morphLabConfig = require(root.Config.MorphLabConfig)
local PlayerState = require(root.State.PlayerState)
local DevConfig = require(root.Config.DevConfig)
local CharacterDraft = require(root.Character.CharacterDraft)
local RemoteNames = require(root.Network.RemoteNames)
local MorphLabController = require(script.MorphLab.MorphLabController)
local LobbyController = require(script.Lobby.LobbyController)
local MapPicker = require(script.Lobby.MapPicker)
local FreeRoamController = require(script.FreeRoam.FreeRoamController)
local CityDressingFX = require(script.FreeRoam.CityDressingFX)
local ModuleLoadingScreen = require(script.Transition.ModuleLoadingScreen)
local BitmapText = require(script.UI.BitmapText)
local TitleScreen = require(script.Title.TitleScreen)
local CameraFlight = require(script.Transition.CameraFlight)
local UIFade = require(script.Transition.UIFade)
local TransitionConfig = require(root.Config.TransitionConfig)
local PartyController = require(script.Party.PartyController)
local MatchOverlay = require(script.Party.MatchOverlay)
local MatchController = require(script.Match.MatchController)
local PerfOverlay = require(script.Debug.PerfOverlay)
local AdminPanel = require(script.Admin.AdminPanel)
local InputTrace = require(script.Debug.InputTrace)
local RunPose = require(script.Combat.RunPose)
local LocomotionGraph = require(script.Combat.LocomotionGraph)
local runtime = root:WaitForChild("Runtime")

if runtime:GetAttribute("ServerReady") ~= true then
	runtime:GetAttributeChangedSignal("ServerReady"):Wait()
end

local remotes = runtime:WaitForChild(RemoteNames.Folder)
local stateChanged = remotes:WaitForChild(RemoteNames.PlayerStateChanged) :: RemoteEvent
local getPlayerState = remotes:WaitForChild(RemoteNames.GetPlayerState) :: RemoteFunction
local saveCharacter = remotes:WaitForChild(RemoteNames.SaveCharacter) :: RemoteFunction
local playerGui = Players.LocalPlayer:WaitForChild("PlayerGui") :: PlayerGui
local morphLab = MorphLabController.new(playerGui, morphLabConfig)
local lobby = LobbyController.new(playerGui, morphLabConfig)
local freeRoam = FreeRoamController.new(playerGui, morphLabConfig)
CityDressingFX.Start()
-- Running stride for every character (ShooterAnimation takes it over in the shooter mode).
RunPose.start()
-- Animation Graph locomotion when one is published (AnimationConfig; else Animate).
LocomotionGraph.start()
PerfOverlay.Start(playerGui, morphLabConfig.Typography.Technical)
-- F2: admin bar (only shown to players the server marks IsAdmin), usable
-- from the hub before a match as well as inside one.
AdminPanel.new(playerGui, {
	isIntroActive = function()
		return freeRoam:IsIntroActive()
	end,
	skipIntro = function()
		return freeRoam:SkipIntro()
	end,
})
-- Studio-only key / movement trace for input-lag reports (DevConfig.InputTrace).
if RunService:IsStudio() and DevConfig.InputTrace then
	InputTrace.Start()
end
local moduleLoading = ModuleLoadingScreen.new(playerGui, morphLabConfig)

-- Title screen (INICIAR): the player's character watching over the city.
local titleScreen = TitleScreen.new(playerGui, morphLabConfig)
local backdrop = titleScreen.Root
local status = titleScreen.Status
local startButton = titleScreen.StartButton
BitmapText.BindTree(titleScreen.Gui, morphLabConfig.Typography)

local hasStarted = false
-- Once the player has been routed (MORPHLAB or the hub), later state pushes
-- (e.g. after saving the character) only refresh latestResult.
local sessionRouted = false
local requestInFlight = false
local latestResult: any = { state = PlayerState.LOADING }
-- The saved character every destination uses.
local currentCharacter: any = nil
-- MORPHLAB opened from PERSONAJE: Esc goes back to the hub without saving.
local editingFromHub = false
local party = PartyController.new(playerGui, morphLabConfig)
local mapPicker = MapPicker.new(playerGui)
lobby:SetParty(party)
local matchOverlay = MatchOverlay.new(playerGui, morphLabConfig, party)

local function showRetry(message: string)
	titleScreen:RestoreUI()
	status.Text = message
	status.TextColor3 = Color3.fromRGB(255, 80, 105)
	backdrop.Visible = true
	startButton.Visible = true
	startButton.Text = "REINTENTAR"
	startButton.Active = true
	startButton.AutoButtonColor = true
end

-- Hub <-> MORPHLAB transition (TransitionConfig), no loading screen: the
-- current menu fades out and the camera pushes in on the character
-- (pushIn), a short blink hides the scene swap, then the camera pulls back
-- from the same close-up in the other scene and its menu fades in
-- (pullBack). While one runs, other scene changes (buttons) are ignored.
local transitioning = false
local function closeUpOf(model: Model?): CFrame?
	local closeUp = TransitionConfig.CloseUp
	return CameraFlight.closeUp(model, closeUp.Distance, closeUp.Height, closeUp.LookHeight)
end
-- `scene` is the controller being left (its camera already paused). Yields
-- until the screen is black; false when there is no character to frame.
local function pushIn(scene: any): boolean
	local closeUp = closeUpOf(scene:GetCharacterModel())
	if not closeUp then
		return false
	end
	UIFade.fade(scene:GetScreen(), false, TransitionConfig.UIFadeSeconds)
	CameraFlight.fly(closeUp, TransitionConfig.CloseUp.FieldOfView, TransitionConfig.ZoomInSeconds, Vector3.zero)
	titleScreen:BlinkIn(TransitionConfig.BlinkInSeconds)
	return true
end
-- `scene` is the controller just activated (under the blink). Yields until
-- its camera is back on `view` and its menu has faded in.
local function pullBack(scene: any, view: CFrame?)
	local screen = scene:GetScreen()
	screen.Enabled = false
	scene:SetCameraPaused(true)
	local camera = workspace.CurrentCamera
	local closeUp = closeUpOf(scene:GetCharacterModel())
	if camera and closeUp then
		camera.CameraType = Enum.CameraType.Scriptable
		camera.CFrame = closeUp
		camera.FieldOfView = TransitionConfig.CloseUp.FieldOfView
	end
	-- The new scene's lights fade in once the camera is there: let them come
	-- on under the black (frames must render meanwhile, so wait on them).
	local warmUntil = os.clock() + TransitionConfig.LightWarmSeconds
	while os.clock() < warmUntil do
		RunService.RenderStepped:Wait()
	end
	titleScreen:BlinkOut(TransitionConfig.BlinkOutSeconds)
	if view then
		CameraFlight.fly(view, morphLabConfig.Camera.FieldOfView, TransitionConfig.ZoomOutSeconds, Vector3.zero)
	end
	scene:SetCameraPaused(false)
	scene:SnapCamera()
	UIFade.fade(screen, true, TransitionConfig.UIFadeSeconds)
end

-- The hub (the lobby with the main menu) is home: after logging in, after
-- MORPHLAB and after free roam.
local function showHub()
	if transitioning then
		return
	end
	-- After the title's swoop the camera is on the lobby view: the menu takes
	-- over under a neon flash. From MORPHLAB: push-in, blink, pull-back.
	local animated = titleScreen:HasExited()
	local zoomed = false
	if not animated and morphLab:IsActive() and not lobby:IsActive() then
		transitioning = true
		morphLab:SetCameraPaused(true)
		zoomed = pushIn(morphLab)
	end
	if animated then
		titleScreen:FlashIn()
	end
	titleScreen:HideScene()
	editingFromHub = false
	morphLab:Deactivate()
	if lobby:IsActive() then
		backdrop.Visible = false
		if animated then
			titleScreen:FlashOut()
		end
		if zoomed then
			titleScreen:BlinkOut(TransitionConfig.BlinkOutSeconds)
		end
		transitioning = false
		return
	end
	if not animated and not zoomed then
		moduleLoading:Show("ENTRANDO AL LOBBY")
		moduleLoading:SetStage("CARGANDO PLATAFORMA CENTRAL", 0.6)
	end
	-- Any error inside the lobby is reported instead of freezing the loading screen.
	local started = os.clock()
	local callOk, entered, lobbyError = xpcall(function()
		return lobby:Activate(currentCharacter, latestResult and latestResult.data)
	end, debug.traceback)
	moduleLoading:Finish()
	if not callOk then
		warn("[REALITY 2059] Lobby error: " .. tostring(entered))
		lobbyError = "ERROR_INTERNO (ver consola F9)"
		entered = false
		lobby:Deactivate()
	end
	print(string.format("[REALITY 2059] Lobby %s en %.1f s", if entered then "listo" else "falló", os.clock() - started))
	if entered then
		if animated then
			lobby:SnapCamera()
		end
		backdrop.Visible = false
	else
		warn("[REALITY 2059] Lobby unavailable: " .. tostring(lobbyError))
		showRetry("NO SE PUDO ABRIR EL LOBBY // " .. tostring(lobbyError))
	end
	if animated then
		titleScreen:FlashOut()
	end
	if zoomed then
		if entered then
			pullBack(lobby, lobby:GetViewCFrame())
		else
			titleScreen:BlinkOut(TransitionConfig.BlinkOutSeconds)
		end
	end
	transitioning = false
end

local function render(result: any)
	-- The title's swoop always lands before the next destination takes over.
	titleScreen:WaitExit()
	local state = result.state
	if state == PlayerState.LOADING then
		morphLab:Deactivate()
		moduleLoading:SetStage("CARGANDO PERFIL SEGURO", 0.24)
		status.Text = "CONECTANDO // CARGANDO PERFIL"
		status.TextColor3 = morphLabConfig.Palette.Cyan
		backdrop.Visible = true
	elseif state == PlayerState.NEW_PLAYER then
		startButton.Visible = false
		status.Text = "INICIALIZANDO MORPHLAB // 2059"
		status.TextColor3 = morphLabConfig.Palette.Magenta
		backdrop.Visible = true
		-- After the title's swoop onto MORPHLAB's view, the editor takes over
		-- under the neon flash (the loading screen only without the shot).
		local animated = titleScreen:HasExited()
		if animated then
			titleScreen:FlashIn()
		end
		moduleLoading:SetStage("DIRIGIENDO A MORPHLAB", 0.34)
		titleScreen:HideScene()
		local activated, activationError = morphLab:Activate(function(stage: string, progress: number)
			moduleLoading:SetStage(stage, progress)
		end)
		moduleLoading:Finish()
		if activated then
			if animated then
				morphLab:SnapCamera()
			end
			sessionRouted = true
			backdrop.Visible = false
		else
			showRetry("FALLÓ LA CONEXIÓN CON MORPHLAB // " .. tostring(activationError or "REINTENTA LA SESIÓN"))
		end
		if animated then
			titleScreen:FlashOut()
		end
	elseif state == PlayerState.EXISTING_PLAYER then
		moduleLoading:SetStage("PREPARANDO NEO-EDEN", 0.88)
		morphLab:Deactivate()
		status.Text = "IDENTIDAD RESTAURADA // ACCESO CONCEDIDO"
		status.TextColor3 = Color3.fromRGB(90, 255, 180)
		startButton.Visible = false
		local character = result.data and result.data.character
		moduleLoading:Finish()
		if character ~= nil then
			currentCharacter = character
			sessionRouted = true
			showHub()
		else
			showRetry("PERFIL SIN PERSONAJE // REINTENTA")
		end
	elseif state == PlayerState.DATA_ERROR then
		morphLab:Deactivate()
		lobby:Deactivate()
		moduleLoading:Finish()
		showRetry("FALLÓ LA CARGA DE DATOS // NO SE SOBRESCRIBIÓ NADA")
	else
		morphLab:Deactivate()
		status.Text = "ESTADO DE SESIÓN DESCONOCIDO"
		status.TextColor3 = Color3.fromRGB(255, 80, 105)
		backdrop.Visible = true
	end
end

stateChanged.OnClientEvent:Connect(function(result)
	latestResult = result
	if hasStarted and not sessionRouted then
		render(result)
	end
end)
local ok, initialResult = pcall(function()
	return getPlayerState:InvokeServer()
end)
if ok then
	latestResult = initialResult
else
	latestResult = { state = PlayerState.DATA_ERROR }
end

local function beginSession()
	if requestInFlight then
		return
	end
	hasStarted = true
	requestInFlight = true
	startButton.Active = false
	startButton.AutoButtonColor = false
	startButton.Text = "CONECTANDO..."
	status.Text = "VERIFICANDO IDENTIDAD // 2059"
	status.TextColor3 = morphLabConfig.Palette.Cyan
	-- With the title shot up, the camera swoops to the menu while the profile
	-- loads; without it (fallback backdrop), the loading screen as before.
	-- The swoop heads for where the profile (known since joining) will go:
	-- MORPHLAB for a new player, the lobby otherwise.
	local exitView = if latestResult.state == PlayerState.NEW_PLAYER then morphLab:GetViewCFrame() else nil
	if not titleScreen:BeginExit(exitView) then
		moduleLoading:Show("PREPARANDO DESTINO")
		moduleLoading:SetStage("VERIFICANDO IDENTIDAD", 0.12)
	end
	task.defer(function()
		local stateOk, result = pcall(function()
			return getPlayerState:InvokeServer()
		end)
		requestInFlight = false
		if stateOk then
			latestResult = result
			render(result)
		else
			latestResult = { state = PlayerState.DATA_ERROR }
			render(latestResult)
		end
	end)
end

-- INICIAR starts the session; after a failed hub load it retries the hub.
titleScreen:SetStartHandler(function()
	if sessionRouted and currentCharacter then
		if titleScreen:BeginExit() then
			titleScreen:WaitExit()
		end
		startButton.Visible = false
		showHub()
	else
		beginSession()
	end
end)

-- MORPHLAB -> hub when the character is finished. The character is saved
-- on the server first; if that fails the player stays in MORPHLAB with the
-- draft intact instead of entering with nothing saved. Then the transition
-- back to the lobby (showHub).
local savingCharacter = false
morphLab:SetConfirmHandler(function(character)
	if savingCharacter then
		return
	end
	savingCharacter = true
	character.creationComplete = true
	party:Toast("GUARDANDO IDENTIDAD...")
	local invokeOk, saveResult = pcall(function()
		return saveCharacter:InvokeServer(character)
	end)
	if not invokeOk or type(saveResult) ~= "table" or not saveResult.ok then
		savingCharacter = false
		local reason = if invokeOk and type(saveResult) == "table" then saveResult.errorCode else saveResult
		warn("[REALITY 2059] No se pudo guardar el personaje: " .. tostring(reason))
		party:Toast("NO SE PUDO GUARDAR TU PERSONAJE // INTÉNTALO DE NUEVO", Color3.fromRGB(255, 80, 105))
		return
	end
	currentCharacter = character
	showHub()
	savingCharacter = false
end)

-- Destinations. Each one comes back to the hub when it ends or fails.
-- options.shooter: the third-person shooter setup (map tests, later matches).
-- options.training: MODO ENTRENAMIENTO (its HUD with MENÚ to leave).
-- options.intro: the map flyover with the controls (shooter maps; a match
-- passes its countdown's end so the flyover fits in it).
local function enterFreeRoam(character, options: { shooter: boolean?, map: string?, training: boolean?, intro: { endsAt: number?, inMatch: boolean? }? }?)
	if freeRoam:IsActive() then
		if not (options and options.shooter) then return end
		-- A private match can launch while a squad member explores the city.
		-- Release the old camera/HUD/character before activating the match map.
		freeRoam:Deactivate()
	end
	titleScreen:HideScene()
	lobby:Deactivate()
	morphLab:Deactivate()
	moduleLoading:Show("ENTRANDO A NEO-EDEN")
	moduleLoading:SetStage(if options and options.shooter then "CARGANDO MAPA" else "CARGANDO MODO LIBRE", 0.5)
	local entered, roamError = freeRoam:Activate(character, options)
	-- Shooter maps: the flyover starts under the loading screen, so it is the
	-- first thing seen of the map (never the character standing on its spawn).
	if entered and options and options.shooter then
		moduleLoading:SetStage("PREPARANDO VISTA DEL MAPA", 0.85)
		-- The loading screen stays until the map's lights are on (PlayIntro waits).
		local intro = table.clone(options.intro or {}) :: any
		intro.onStage = function(text: string, progress: number)
			moduleLoading:SetStage(text, progress)
		end
		freeRoam:PlayIntro(options.map, intro)
	end
	moduleLoading:Finish()
	if entered then
		backdrop.Visible = false
	else
		warn("[REALITY 2059] Free roam unavailable: " .. tostring(roamError))
		showHub()
	end
end
local function enterMorphLab()
	if transitioning then
		return
	end
	titleScreen:HideScene()
	-- From the hub: the menu fades, the camera pushes in on the character, a
	-- blink, and MORPHLAB pulls back from the same close-up.
	transitioning = true
	local zoomed = false
	if lobby:IsActive() then
		lobby:SetCameraPaused(true)
		zoomed = pushIn(lobby)
	end
	lobby:Deactivate()
	morphLab:LoadDraft(currentCharacter)
	local reopened, reopenError = morphLab:Activate()
	if reopened then
		editingFromHub = true
		morphLab:SetBackAvailable(true)
		backdrop.Visible = false
		if zoomed then
			pullBack(morphLab, morphLab:GetViewCFrame())
		end
	elseif zoomed then
		titleScreen:BlinkOut(TransitionConfig.BlinkOutSeconds)
	end
	transitioning = false
	if not reopened then
		warn("[REALITY 2059] MORPHLAB could not reopen: " .. tostring(reopenError))
		showHub()
	end
end

-- JUGAR goes through the squad: the leader (or a solo player) starts —
-- MODO LIBRE launches everyone, the other modes search a match — and
-- members toggle LISTO.
lobby:SetPlayHandler(function(mode: string)
	-- MODO ENTRENAMIENTO: whoever starts it (leader or solo) first picks the
	-- map; the squad follows. Members only toggle LISTO, and a search in
	-- progress is cancelled without the picker.
	local snapshot = party:GetSnapshot()
	local searching = snapshot ~= nil and snapshot.status == "searching"
	if mode == "training" and party:IsLeader() and not searching then
		mapPicker:Open(function(map: string)
			party:Play(mode, map)
		end)
		return
	end
	party:Play(mode)
end)
lobby:SetOperatorHandler(enterMorphLab)
-- MODO ENTRENAMIENTO: the server readies the shared practice map (weapons on
-- pedestals, dummies) and this player's spawn and weapons, then shooter mode
-- on it. MENÚ brings them back (TrainingLeave).
local training = false
local function leaveTraining()
	if not training then
		return
	end
	training = false
	local leave = remotes:FindFirstChild(RemoteNames.TrainingLeave)
	if leave and leave:IsA("RemoteEvent") then
		leave:FireServer()
	end
end
local function enterTraining(character, map: string?)
	local start = remotes:WaitForChild(RemoteNames.TrainingStart, 10) :: RemoteFunction?
	if not start then
		party:Toast("MODO ENTRENAMIENTO NO DISPONIBLE", Color3.fromRGB(255, 80, 105))
		return
	end
	local ok, result = pcall(function()
		return start:InvokeServer(map)
	end)
	if not ok or type(result) ~= "table" or not result.ok then
		local reason = if ok and type(result) == "table" then tostring(result.errorCode) else tostring(result)
		warn("[REALITY 2059] Entrenamiento: " .. reason)
		party:Toast("NO SE PUDO ABRIR EL ENTRENAMIENTO // " .. reason, Color3.fromRGB(255, 80, 105))
		return
	end
	training = true
	enterFreeRoam(character, { shooter = true, map = result.map, training = true })
	if not freeRoam:IsActive() then
		leaveTraining()
	end
end
party:SetLaunchHandler(function(mode, map)
	if not currentCharacter then
		return
	end
	mapPicker:Close()
	if mode == "free" then
		enterFreeRoam(currentCharacter)
	elseif mode == "training" then
		enterTraining(currentCharacter, map)
	end
end)
party:SetChangedHandler(function(snapshot)
	lobby:OnPartyChanged(snapshot)
	matchOverlay:OnPartyChanged(snapshot)
end)
-- Matches on this server (private rooms): the server says when to enter the
-- map (shooter mode) and when it is over (back to the hub, results on top).
local matchController = MatchController.new(playerGui, function(mapKey: string, view: any?)
	if not currentCharacter then
		warn("[REALITY 2059] Partida: no hay personaje guardado")
		return
	end
	-- A private match can start while training: the practice spot is freed.
	leaveTraining()
	-- The flyover fits in the countdown; joining a match already playing skips it.
	local endsAt = if type(view) == "table" and view.phase == "countdown" and type(view.endsAt) == "number" then view.endsAt else 0
	enterFreeRoam(currentCharacter, { shooter = true, map = mapKey, intro = { endsAt = endsAt, inMatch = true } })
end, function()
	if freeRoam:IsActive() then
		freeRoam:Deactivate()
	end
	showHub()
end)
-- MENÚ in the free-roam HUD returns to the hub.
freeRoam:SetExitHandler(function()
	freeRoam:Deactivate()
	leaveTraining()
	showHub()
end)
-- VOLVER in MORPHLAB (only shown when it was opened from the hub): back to
-- the lobby without saving, with the push-in / pull-back transition (showHub).
morphLab:SetBackHandler(function()
	if editingFromHub and morphLab:IsActive() then
		showHub()
	end
end)

-- STUDIO QUICK START (Config/DevConfig.QuickStart): skips the INICIAR menu.
-- Lobby / free roam use DevConfig.Character through the validated setters.
local function devCharacter()
	local draft = CharacterDraft.createDefault()
	local spec = DevConfig.Character or {}
	local function apply(label: string, ok: boolean, problem: string?)
		if not ok then
			warn(string.format("[REALITY 2059] DevConfig.Character.%s rechazado: %s", label, tostring(problem)))
		end
	end
	if spec.bodyBaseId then apply("bodyBaseId", CharacterDraft.setBodyBase(draft, spec.bodyBaseId)) end
	if spec.skinToneId then apply("skinToneId", CharacterDraft.setSkinTone(draft, spec.skinToneId)) end
	if spec.faceId then apply("faceId", CharacterDraft.setFace(draft, spec.faceId)) end
	if spec.hairId then apply("hairId", CharacterDraft.setHair(draft, spec.hairId)) end
	if spec.outfitId then apply("outfitId", CharacterDraft.setOutfit(draft, spec.outfitId)) end
	for _, accessoryId in spec.accessories or {} do
		apply("accessories", CharacterDraft.toggleAccessory(draft, accessoryId))
	end
	if spec.classId then apply("classId", CharacterDraft.setClass(draft, spec.classId)) end
	for _, implantId in spec.implants or {} do
		apply("implants", CharacterDraft.toggleImplant(draft, implantId))
	end
	for slot, colorId in spec.colors or {} do
		apply("colors." .. slot, CharacterDraft.setColor(draft, slot, colorId))
	end
	draft.creationComplete = true
	return draft
end

local quickStart = if RunService:IsStudio() then DevConfig.QuickStart else false
if quickStart then
	print("[REALITY 2059] Inicio rápido de Studio: " .. tostring(quickStart) .. " (Config/DevConfig.QuickStart)")
	task.defer(function()
		if quickStart == "MorphLab" then
			beginSession()
			return
		end
		currentCharacter = devCharacter()
		sessionRouted = true
		startButton.Visible = false
		if quickStart == "FreeRoam" then
			enterFreeRoam(currentCharacter)
		elseif quickStart == "MapTest" then
			-- Free roam on the server, spawning on the map, in shooter mode.
			enterFreeRoam(currentCharacter, { shooter = true, map = DevConfig.MapTest })
		elseif quickStart == "Lobby" then
			showHub()
		elseif quickStart == "Title" then
			-- The title shot with Character; INICIAR goes to the lobby.
			startButton.Visible = true
			titleScreen:ShowScene(currentCharacter)
		else
			warn("[REALITY 2059] Inicio rápido desconocido (" .. tostring(quickStart) .. "); usa el menú")
			startButton.Visible = true
		end
	end)
else
	-- The title shot: the saved character, or a silhouette for a new player.
	task.spawn(function()
		local data = type(latestResult) == "table" and latestResult.data
		local character = if latestResult.state == PlayerState.EXISTING_PLAYER and type(data) == "table" then data.character else nil
		titleScreen:ShowScene(character)
	end)
end

script.Destroying:Connect(function()
	titleScreen:Destroy()
	morphLab:Destroy()
	lobby:Destroy()
	freeRoam:Destroy()
	matchOverlay:Destroy()
	party:Destroy()
	moduleLoading:Destroy()
end)

print(string.format("[%s] Client infrastructure ready; lobby: %s", gameConfig.GameName, gameConfig.LobbyName))
