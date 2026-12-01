--!strict

-- Title screen (INICIAR). The UI: logo, tagline, INICIAR and the session
-- status over a cinematic shot. The shot (ShowScene): the lobby rooftop and
-- City2059 at night, with the player's character crouched on a parapet at
-- the roof's edge watching over the city (TitleConfig). Everything in the
-- shot is client-only and undone by HideScene (lighting, camera, parts), so
-- MORPHLAB and the lobby find the world as they left it.
--
-- Until the shot is ready, and whenever it is not shown (retry after a
-- failed load), the backdrop stays opaque behind the UI.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local UserInputService = game:GetService("UserInputService")
local Workspace = game:GetService("Workspace")

local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local LobbyConfig = require(root.Config.LobbyConfig)
local TitleConfig = require(root.Config.TitleConfig)
local RandomCharacter = require(root.Character.RandomCharacter)
local CharacterValidator = require(root.Validation.CharacterValidator)

local MorphLab = script.Parent.Parent.MorphLab
local AvatarPreview = require(MorphLab.AvatarPreview)
local MorphLabVortex = require(MorphLab.MorphLabVortex)
local CityPreload = require(MorphLab.CityPreload)
local CameraFlight = require(script.Parent.Parent.Transition.CameraFlight)
local HubLook = require(script.Parent.Parent.Lobby.HubLook)

local TitleScreen = {}
TitleScreen.__index = TitleScreen

local FADE = TweenInfo.new(1.4, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut)
local START_KEYS = table.freeze({
	[Enum.KeyCode.Return] = true,
	[Enum.KeyCode.KeypadEnter] = true,
	[Enum.KeyCode.Space] = true,
	[Enum.KeyCode.ButtonA] = true,
	[Enum.KeyCode.ButtonStart] = true,
})

local function label(parent: Instance, name: string, text: string, font: Enum.Font, color: Color3, zIndex: number): TextLabel
	local item = Instance.new("TextLabel")
	item.Name = name
	item.BackgroundTransparency = 1
	item.Font = font
	item.Text = text
	item.TextColor3 = color
	item.TextXAlignment = Enum.TextXAlignment.Left
	item.ZIndex = zIndex
	item.Parent = parent
	return item
end

local function shade(parent: Instance, name: string, size: UDim2, position: UDim2, rotation: number, keys: { NumberSequenceKeypoint }): Frame
	local frame = Instance.new("Frame")
	frame.Name = name
	frame.Size = size
	frame.Position = position
	frame.BackgroundColor3 = Color3.new(0, 0, 0)
	frame.BorderSizePixel = 0
	frame.ZIndex = 2
	frame.Parent = parent
	local gradient = Instance.new("UIGradient")
	gradient.Rotation = rotation
	gradient.Transparency = NumberSequence.new(keys)
	gradient.Parent = frame
	return frame
end

local function block(parent: Instance, name: string, size: Vector3, frame: CFrame, color: Color3, material: Enum.Material): Part
	local part = Instance.new("Part")
	part.Name = name
	part.Anchored = true
	part.CanCollide = false
	part.CanQuery = false
	part.CanTouch = false
	part.Size = size
	part.CFrame = frame
	part.Color = color
	part.Material = material
	part.TopSurface = Enum.SurfaceType.Smooth
	part.BottomSurface = Enum.SurfaceType.Smooth
	part.Parent = parent
	return part
end

function TitleScreen.new(playerGui: PlayerGui, config)
	local palette, typography = config.Palette, config.Typography
	local gui = Instance.new("ScreenGui")
	-- Name kept: it is a documented internal identifier (README).
	gui.Name = "CyberpunkBootstrapUI"
	gui.ResetOnSpawn = false
	gui.IgnoreGuiInset = true
	gui.DisplayOrder = 100

	local backdrop = Instance.new("Frame")
	backdrop.Name = "Backdrop"
	backdrop.Size = UDim2.fromScale(1, 1)
	backdrop.BackgroundColor3 = Color3.fromRGB(4, 5, 12)
	backdrop.BackgroundTransparency = 0
	backdrop.BorderSizePixel = 0
	backdrop.Parent = gui
	local backdropGradient = Instance.new("UIGradient")
	backdropGradient.Color = ColorSequence.new({
		ColorSequenceKeypoint.new(0, Color3.fromRGB(8, 6, 20)),
		ColorSequenceKeypoint.new(0.6, Color3.fromRGB(4, 5, 12)),
		ColorSequenceKeypoint.new(1, Color3.fromRGB(14, 3, 18)),
	})
	backdropGradient.Rotation = 90
	backdropGradient.Parent = backdrop

	-- Everything over the shot, in one group so INICIAR can fade it out.
	local content = Instance.new("CanvasGroup")
	content.Name = "Content"
	content.Size = UDim2.fromScale(1, 1)
	content.BackgroundTransparency = 1
	content.ZIndex = 2
	content.Parent = backdrop

	-- Cinematic grade over the shot: dark on the left for the logo, a floor
	-- shade for the button and a thin one at the top.
	shade(content, "ShadeLeft", UDim2.fromScale(0.68, 1), UDim2.new(), 0, {
		NumberSequenceKeypoint.new(0, 0.12),
		NumberSequenceKeypoint.new(0.45, 0.45),
		NumberSequenceKeypoint.new(1, 1),
	})
	shade(content, "ShadeBottom", UDim2.fromScale(1, 0.4), UDim2.fromScale(0, 0.6), 90, {
		NumberSequenceKeypoint.new(0, 1),
		NumberSequenceKeypoint.new(1, 0.2),
	})
	shade(content, "ShadeTop", UDim2.fromScale(1, 0.16), UDim2.new(), 90, {
		NumberSequenceKeypoint.new(0, 0.35),
		NumberSequenceKeypoint.new(1, 1),
	})

	local logo = Instance.new("Frame")
	logo.Name = "Logo"
	logo.BackgroundTransparency = 1
	logo.Position = UDim2.fromScale(0.065, 0.22)
	logo.Size = UDim2.fromScale(0.4, 0.4)
	logo.ZIndex = 3
	logo.Parent = content
	local logoAspect = Instance.new("UIAspectRatioConstraint")
	logoAspect.AspectRatio = 1.6
	logoAspect.DominantAxis = Enum.DominantAxis.Width
	logoAspect.Parent = logo

	local kicker = label(logo, "Kicker", "// SECTOR 7  ·  NEO-EDEN", typography.Technical, palette.Cyan, 3)
	kicker.Size = UDim2.fromScale(1, 0.07)
	kicker.TextScaled = true
	local title = label(logo, "Title", "REALITY", typography.Display, palette.Text, 3)
	title.Position = UDim2.fromScale(0, 0.09)
	title.Size = UDim2.fromScale(1, 0.36)
	title.TextScaled = true
	title:SetAttribute("BlankaGlow", true)
	local year = label(logo, "Year", "2059", typography.Display, palette.Magenta, 3)
	year.Position = UDim2.fromScale(0, 0.43)
	year.Size = UDim2.fromScale(0.62, 0.3)
	year.TextScaled = true
	year.TextStrokeColor3 = Color3.fromRGB(60, 0, 40)
	year.TextStrokeTransparency = 0.4
	local rule = Instance.new("Frame")
	rule.Name = "Rule"
	rule.Position = UDim2.fromScale(0, 0.77)
	rule.Size = UDim2.new(0.62, 0, 0, 2)
	rule.BackgroundColor3 = Color3.new(1, 1, 1)
	rule.BorderSizePixel = 0
	rule.ZIndex = 3
	rule.Parent = logo
	local ruleGradient = Instance.new("UIGradient")
	ruleGradient.Color = ColorSequence.new(palette.Magenta, palette.Cyan)
	ruleGradient.Transparency = NumberSequence.new(0, 0.8)
	ruleGradient.Parent = rule
	local tagline = label(logo, "Tagline", TitleConfig.Tagline, typography.Interface, Color3.fromRGB(200, 196, 225), 3)
	tagline.Position = UDim2.fromScale(0, 0.82)
	tagline.Size = UDim2.fromScale(1, 0.09)
	tagline.TextScaled = true

	local status = label(content, "Status", "", typography.Interface, palette.Cyan, 3)
	status.Position = UDim2.fromScale(0.065, 0.665)
	status.Size = UDim2.new(0.6, 0, 0, 30)
	status.TextScaled = true
	local statusSize = Instance.new("UITextSizeConstraint")
	statusSize.MaxTextSize = 22
	statusSize.MinTextSize = 12
	statusSize.Parent = status

	local startButton = Instance.new("TextButton")
	startButton.Name = "Start"
	startButton.Position = UDim2.fromScale(0.065, 0.72)
	startButton.Size = UDim2.fromOffset(320, 54)
	startButton.BackgroundColor3 = Color3.fromRGB(10, 10, 22)
	startButton.BackgroundTransparency = 0.2
	startButton.BorderSizePixel = 0
	startButton.AutoButtonColor = true
	startButton.Font = typography.Display
	startButton.Text = "INICIAR"
	startButton.TextColor3 = palette.Text
	startButton.TextSize = 22
	startButton.ZIndex = 3
	startButton:SetAttribute("BlankaGlow", false)
	startButton.Parent = content
	local startStroke = Instance.new("UIStroke")
	startStroke.ApplyStrokeMode = Enum.ApplyStrokeMode.Border
	startStroke.Color = palette.Magenta
	startStroke.Thickness = 1.5
	startStroke.Parent = startButton
	local startBar = Instance.new("Frame")
	startBar.Name = "Accent"
	startBar.Size = UDim2.new(0, 4, 1, 0)
	startBar.BackgroundColor3 = palette.Magenta
	startBar.BorderSizePixel = 0
	startBar.ZIndex = 4
	startBar.Parent = startButton

	local hint = label(content, "Hint", "ENTER  ·  ESPACIO  ·  Ⓐ", typography.Technical, Color3.fromRGB(150, 146, 175), 3)
	hint.Position = UDim2.new(0.065, 0, 0.72, 62)
	hint.Size = UDim2.fromOffset(320, 18)
	hint.TextSize = 14

	local operator = label(content, "Operator", "OPERADOR // " .. string.upper(Players.LocalPlayer.DisplayName), typography.Technical, Color3.fromRGB(190, 186, 215), 3)
	operator.AnchorPoint = Vector2.new(1, 1)
	operator.Position = UDim2.new(1, -28, 1, -44)
	operator.Size = UDim2.fromOffset(420, 18)
	operator.TextSize = 15
	operator.TextXAlignment = Enum.TextXAlignment.Right
	local version = label(content, "Version", "CONEXIÓN SEGURA  ·  2059", typography.Technical, Color3.fromRGB(110, 106, 135), 3)
	version.AnchorPoint = Vector2.new(1, 1)
	version.Position = UDim2.new(1, -28, 1, -24)
	version.Size = UDim2.fromOffset(420, 16)
	version.TextSize = 13
	version.TextXAlignment = Enum.TextXAlignment.Right

	-- Neon flash that covers the swap from the title shot to the lobby.
	-- Outside the backdrop so it outlives it.
	local flash = Instance.new("CanvasGroup")
	flash.Name = "Flash"
	flash.Size = UDim2.fromScale(1, 1)
	flash.BackgroundColor3 = Color3.fromRGB(255, 230, 250)
	flash.BorderSizePixel = 0
	flash.GroupTransparency = 1
	flash.Visible = false
	flash.ZIndex = 20
	flash.Parent = gui
	local flashGradient = Instance.new("UIGradient")
	flashGradient.Color = ColorSequence.new({
		ColorSequenceKeypoint.new(0, palette.Magenta),
		ColorSequenceKeypoint.new(0.5, Color3.fromRGB(255, 235, 250)),
		ColorSequenceKeypoint.new(1, palette.Cyan),
	})
	flashGradient.Rotation = 20
	flashGradient.Parent = flash
	for index = 1, 7 do
		local bar = Instance.new("Frame")
		bar.Name = "Scanline"
		bar.Position = UDim2.fromScale(0, (index - 0.5) / 7 + (index % 2) * 0.03)
		bar.Size = UDim2.new(1, 0, 0, 2 + index % 3 * 3)
		bar.BackgroundColor3 = if index % 2 == 0 then palette.Cyan else palette.Magenta
		bar.BorderSizePixel = 0
		bar.ZIndex = 21
		bar.Parent = flash
	end

	-- Short black blink that hides a scene swap at a close-up (hub <-> MORPHLAB).
	local blink = Instance.new("Frame")
	blink.Name = "Blink"
	blink.Size = UDim2.fromScale(1, 1)
	blink.BackgroundColor3 = Color3.new(0, 0, 0)
	blink.BackgroundTransparency = 1
	blink.BorderSizePixel = 0
	blink.Visible = false
	blink.ZIndex = 30
	blink.Parent = gui

	gui.Parent = playerGui

	local self = setmetatable({
		Gui = gui,
		Root = backdrop,
		Status = status,
		StartButton = startButton,
		_config = config,
		_stroke = startStroke,
		_handler = nil :: (() -> ())?,
		_connections = {} :: { RBXScriptConnection },
		_token = 0,
		_sceneActive = false,
		_sceneReady = false,
		_scene = nil :: Model?,
		_origin = Vector3.zero,
		_preview = nil :: any,
		_vortex = MorphLabVortex.new(TitleConfig.Vortex),
		_beacon = nil :: Part?,
		_beaconLight = nil :: PointLight?,
		_skyline = nil :: Instance?,
		_savedCamera = nil :: any,
		_look = nil :: any,
		_introStart = 0,
		_fade = nil :: Tween?,
		_content = content,
		_flash = flash,
		_flashTween = nil :: Tween?,
		_blink = blink,
		_blinkTween = nil :: Tween?,
		-- INICIAR exit: the swoop to the lobby view (BeginExit).
		_lobbyView = nil :: CFrame?,
		_exitTarget = nil :: CFrame?,
		_exiting = false,
		_exitDone = false,
		_exitStart = 0,
		_exitFrom = CFrame.new(),
		_exitFov = 70,
		_uiTween = nil :: Tween?,
	}, TitleScreen)

	table.insert(self._connections, startButton.Activated:Connect(function()
		self:_start()
	end))
	table.insert(self._connections, UserInputService.InputBegan:Connect(function(input, processed)
		if not processed and START_KEYS[input.KeyCode] then
			self:_start()
		end
	end))
	table.insert(self._connections, RunService.RenderStepped:Connect(function()
		if backdrop.Visible then
			self:_step()
		end
	end))
	return self
end

-- INICIAR (button, Enter, Space or the gamepad's A / Start).
function TitleScreen:SetStartHandler(handler: () -> ())
	self._handler = handler
end

function TitleScreen:_start()
	local button = self.StartButton
	if self._handler and self.Root.Visible and button.Visible and button.Active then
		self._handler()
	end
end

function TitleScreen:_step()
	local t = os.clock()
	self._stroke.Transparency = 0.05 + 0.6 * (0.5 + 0.5 * math.sin(t * 3))
	if not self._sceneReady then
		return
	end
	local beacon, light = self._beacon, self._beaconLight
	if beacon and light then
		local on = (t % 2.4) < 0.5
		beacon.Transparency = if on then 0 else 0.75
		light.Brightness = if on then 2 else 0.2
	end
	local camera = Workspace.CurrentCamera
	if not camera then
		return
	end
	-- The shot owns the camera while it is up (anything resetting the type
	-- would otherwise freeze the shot and the INICIAR swoop with it).
	if camera.CameraType ~= Enum.CameraType.Scriptable then
		camera.CameraType = Enum.CameraType.Scriptable
	end
	if self._exiting then
		self:_stepExit(camera, t)
	else
		camera.CFrame = self:_cameraFrame(t)
	end
end

-- The swoop: a curve from the title shot (bent out to the side and up by
-- Exit.Control) ending exactly on the lobby's camera, so the menu takes
-- over without a jump.
function TitleScreen:_stepExit(camera: Camera, t: number)
	local target = self._exitTarget
	if not target then
		return
	end
	local settings = TitleConfig.Exit
	local progress = math.clamp((t - self._exitStart) / settings.Seconds, 0, 1)
	local eased = CameraFlight.ease(progress)
	local from = self._exitFrom.Position
	local control = (from + target.Position) * 0.5 + settings.Control
	camera.CFrame = CameraFlight.frame(from, self._origin + TitleConfig.Camera.Look, target, control, eased)
	camera.FieldOfView = self._exitFov + (self._config.Camera.FieldOfView - self._exitFov) * eased
	if progress >= 1 then
		self._exitDone = true
	end
end

-- Starts the INICIAR exit (UI out, camera swoop) towards `target` (a scene's
-- camera view; the lobby's by default). False when there is no shot to
-- leave from (the caller falls back to the loading screen).
function TitleScreen:BeginExit(target: CFrame?): boolean
	local destination = target or self._lobbyView
	if not self._sceneReady or not destination then
		return false
	end
	if self._exiting then
		return true
	end
	local camera = Workspace.CurrentCamera
	self._exitTarget = destination
	self._exiting = true
	self._exitDone = false
	self._exitStart = os.clock()
	self._exitFrom = if camera then camera.CFrame else self:_cameraFrame(os.clock())
	self._exitFov = if camera then camera.FieldOfView else TitleConfig.Camera.FieldOfView
	self.StartButton.Active = false
	if self._uiTween then
		self._uiTween:Cancel()
	end
	self._uiTween = TweenService:Create(self._content, TweenInfo.new(0.7, Enum.EasingStyle.Quad, Enum.EasingDirection.In), {
		GroupTransparency = 1,
		Position = UDim2.fromScale(-0.04, 0),
	})
	self._uiTween:Play()
	return true
end

-- Yields until the swoop has landed (or the shot was taken down).
function TitleScreen:WaitExit()
	-- The deadline keeps the session moving even if frames stall.
	local deadline = self._exitStart + TitleConfig.Exit.Seconds + 1.5
	while self._exiting and not self._exitDone and self._sceneActive do
		if os.clock() > deadline then
			self._exitDone = true
			break
		end
		task.wait()
	end
end

-- The swoop landed on the lobby view: the caller swaps to the lobby now.
function TitleScreen:HasExited(): boolean
	return self._sceneActive and self._exitDone
end

-- Back to the title after a failed start (retry): UI in, camera pushes in again.
function TitleScreen:RestoreUI()
	if self._uiTween then
		self._uiTween:Cancel()
		self._uiTween = nil
	end
	self._content.GroupTransparency = 0
	self._content.Position = UDim2.new()
	self.StartButton.Active = true
	if self._exiting then
		self._exiting = false
		self._exitDone = false
		self._introStart = os.clock()
		local camera = Workspace.CurrentCamera
		if camera and self._sceneActive then
			camera.FieldOfView = TitleConfig.Camera.FieldOfView
		end
	end
end

-- Black blink over a scene swap: BlinkIn yields until the screen is black...
function TitleScreen:BlinkIn(seconds: number)
	if self._blinkTween then
		self._blinkTween:Cancel()
	end
	self._blink.Visible = true
	local tween = TweenService:Create(self._blink, TweenInfo.new(seconds, Enum.EasingStyle.Quad, Enum.EasingDirection.In), { BackgroundTransparency = 0 })
	self._blinkTween = tween
	tween:Play()
	tween.Completed:Wait()
end

-- ...and BlinkOut fades it away over the new scene (does not yield).
function TitleScreen:BlinkOut(seconds: number)
	if self._blinkTween then
		self._blinkTween:Cancel()
	end
	local tween = TweenService:Create(self._blink, TweenInfo.new(seconds, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { BackgroundTransparency = 1 })
	self._blinkTween = tween
	tween.Completed:Connect(function(state)
		if state == Enum.PlaybackState.Completed then
			self._blink.Visible = false
		end
	end)
	tween:Play()
end

-- Covers the screen at once (call before swapping scenes)...
function TitleScreen:FlashIn()
	if self._flashTween then
		self._flashTween:Cancel()
	end
	self._flash.GroupTransparency = 0
	self._flash.Visible = true
end

-- ...and fades the flash out over the new scene.
function TitleScreen:FlashOut()
	if self._flashTween then
		self._flashTween:Cancel()
	end
	local tween = TweenService:Create(self._flash, TweenInfo.new(TitleConfig.Exit.FlashSeconds, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { GroupTransparency = 1 })
	self._flashTween = tween
	tween.Completed:Connect(function(state)
		if state == Enum.PlaybackState.Completed then
			self._flash.Visible = false
		end
	end)
	tween:Play()
end

-- Push-in from Camera.Start to Camera.Position, then a slow drift.
function TitleScreen:_cameraFrame(t: number): CFrame
	local settings = TitleConfig.Camera
	local o = self._origin
	local progress = math.clamp((t - self._introStart) / settings.IntroSeconds, 0, 1)
	local eased = 1 - (1 - progress) ^ 3
	local speed = settings.DriftSpeed
	local drift = Vector3.new(
		math.sin(t * speed) * settings.DriftStuds.X,
		math.sin(t * speed * 1.3) * settings.DriftStuds.Y,
		math.cos(t * speed * 0.8) * settings.DriftStuds.Z
	)
	local position = settings.Start:Lerp(settings.Position, eased) + drift
	return CFrame.lookAt(o + position, o + settings.Look)
end

-- ------------------------------------------------------------------ scene --

-- The menus' look (HubLook), focused on the character on the parapet.
function TitleScreen:_applyLook(focusDistance: number)
	self._look = HubLook.apply({ FocusDistance = focusDistance, InFocusRadius = 18, FarIntensity = 0.2 })
end

function TitleScreen:_restoreLook()
	if self._look then
		self._look:Restore()
		self._look = nil
	end
end

-- The parapet the character crouches on, its neon trim, the mast and the
-- lights on the character. Returns the perch's cap (the character stands on it).
function TitleScreen:_buildSet(scene: Model, o: Vector3): Part
	local perchSettings = TitleConfig.Perch
	local size = perchSettings.Size
	local center = o + perchSettings.Offset + Vector3.new(0, 0.5 + size.Y * 0.5, 0)
	local facing = CFrame.new(center) * CFrame.Angles(0, math.rad(perchSettings.YawDegrees), 0)
	block(scene, "Perch", size, facing, perchSettings.Color, Enum.Material.Concrete)
	local trimFrame = facing * CFrame.new(0, size.Y * 0.5 - 0.1, size.Z * 0.5 + 0.02)
	local trim = block(scene, "PerchTrim", Vector3.new(size.X, 0.12, 0.08), trimFrame, perchSettings.TrimColor, Enum.Material.Neon)
	trim.CastShadow = false
	local cap = block(scene, "PerchCap", Vector3.new(size.X + 0.2, 0.2, size.Z + 0.2), facing * CFrame.new(0, size.Y * 0.5 + 0.1, 0), Color3.fromRGB(26, 28, 40), Enum.Material.Metal)

	local mast = TitleConfig.Mast
	local base = o + mast.Offset + Vector3.new(0, 0.5, 0)
	block(scene, "Mast", Vector3.new(0.45, mast.Height, 0.45), CFrame.new(base + Vector3.new(0, mast.Height * 0.5, 0)), Color3.fromRGB(20, 21, 30), Enum.Material.Metal)
	for index = 1, 3 do
		local y = mast.Height * (0.35 + index * 0.17)
		block(scene, "MastBar", Vector3.new(2.2 - index * 0.4, 0.15, 0.15), CFrame.new(base + Vector3.new(0, y, 0)), Color3.fromRGB(20, 21, 30), Enum.Material.Metal)
	end
	local beacon = block(scene, "Beacon", Vector3.new(0.5, 0.5, 0.5), CFrame.new(base + Vector3.new(0, mast.Height + 0.3, 0)), mast.BeaconColor, Enum.Material.Neon)
	beacon.Shape = Enum.PartType.Ball
	beacon.CastShadow = false
	local beaconLight = Instance.new("PointLight")
	beaconLight.Color = mast.BeaconColor
	beaconLight.Range = 14
	beaconLight.Parent = beacon
	self._beacon = beacon
	self._beaconLight = beaconLight

	-- Lights on the character: rim from the city side, key from the camera.
	local chest = center + Vector3.new(0, size.Y * 0.5 + 2.2, 0)
	local rimHolder = block(scene, "RimLight", Vector3.one, CFrame.lookAt(chest + Vector3.new(3, 4, -7), chest), Color3.new(), Enum.Material.SmoothPlastic)
	rimHolder.Transparency = 1
	local rim = Instance.new("SpotLight")
	rim.Color = TitleConfig.RimColor
	rim.Brightness = TitleConfig.RimBrightness
	rim.Range = 16
	rim.Angle = 50
	rim.Parent = rimHolder
	local cameraSide = o + TitleConfig.Camera.Position
	local keyHolder = block(scene, "KeyLight", Vector3.one, CFrame.lookAt(chest:Lerp(cameraSide, 0.45) + Vector3.new(0, 3, 0), chest), Color3.new(), Enum.Material.SmoothPlastic)
	keyHolder.Transparency = 1
	local key = Instance.new("SpotLight")
	key.Color = TitleConfig.KeyColor
	key.Brightness = TitleConfig.KeyBrightness
	key.Range = 18
	key.Angle = 60
	key.Shadows = true
	key.Parent = keyHolder
	-- The cap is the top surface the character's feet stand on.
	return cap
end

-- The lobby's lit city dressing (windows, signs), cloned while the title
-- is shown; its sky rift is replaced by the vortex.
function TitleScreen:_attachSkyline(scene: Model, token: number)
	task.spawn(function()
		local runtime = root:WaitForChild("Runtime", 10)
		local template = runtime and runtime:WaitForChild(LobbyConfig.SkylineName, 10)
		if template and token == self._token and self._scene == scene and not self._skyline then
			local skyline = template:Clone()
			local portal = skyline:FindFirstChild("Portal")
			if portal then
				portal:Destroy()
			end
			skyline.Parent = scene
			self._skyline = skyline
		end
	end)
end

-- Builds and shows the shot (yields while the city and the character load).
-- character: the saved character, or nil for a new player (a random one in
-- silhouette). Returns false if the shot could not be shown; the UI stays
-- over the opaque backdrop then.
function TitleScreen:ShowScene(character: any?): (boolean, string?)
	if self._sceneActive then
		return true, nil
	end
	self._token += 1
	local token = self._token
	self._sceneActive = true
	local runtime = Workspace:WaitForChild(self._config.RuntimeFolderName, 10)
	local lobby = runtime and runtime:WaitForChild(LobbyConfig.ModelName, 10)
	local platform = lobby and lobby:WaitForChild("Platform", 10)
	local spawn = platform and platform:WaitForChild("CharacterSpawn", 10)
	if token ~= self._token then
		return false, "SUPERSEDED"
	end
	if not spawn or not spawn:IsA("BasePart") then
		self._sceneActive = false
		return false, "LOBBY_SCENE_UNAVAILABLE"
	end
	CityPreload.Run(nil, 8)
	local camera = Workspace.CurrentCamera
	if token ~= self._token then
		return false, "SUPERSEDED"
	end
	if not camera then
		self._sceneActive = false
		return false, "NO_CAMERA"
	end

	local o = spawn.Position - Vector3.new(0, 0.55, 0)
	self._origin = o
	-- Where the INICIAR swoop lands: the lobby's own camera anchor.
	local cameras = lobby and lobby:FindFirstChild("Cameras")
	local anchor = cameras and cameras:FindFirstChild("CinematicCamera")
	self._lobbyView = if anchor and anchor:IsA("BasePart") then anchor.CFrame else nil
	local scene = Instance.new("Model")
	scene.Name = "TitleScene"
	scene.Parent = Workspace
	self._scene = scene
	local perch = self:_buildSet(scene, o)

	self._savedCamera = {
		cameraType = camera.CameraType,
		cameraSubject = camera.CameraSubject,
		cframe = camera.CFrame,
		fieldOfView = camera.FieldOfView,
	}
	camera.CameraType = Enum.CameraType.Scriptable
	camera.FieldOfView = TitleConfig.Camera.FieldOfView
	self._introStart = os.clock()
	camera.CFrame = self:_cameraFrame(self._introStart)
	local view = CFrame.lookAt(o + TitleConfig.Camera.Position, o + TitleConfig.Camera.Look)
	self:_applyLook((perch.Position - view.Position).Magnitude)
	self:_attachSkyline(scene, token)
	self._vortex:Attach(scene, view)

	local valid = character ~= nil and CharacterValidator.validate(character)
	local draft = if valid then character else RandomCharacter.create(Random.new(Players.LocalPlayer.UserId))
	local preview = AvatarPreview.new(self._config)
	self._preview = preview
	preview:SetSpawn(perch)
	preview:SetStance(TitleConfig.Stance)
	local ok, shown, problem = pcall(preview.Show, preview, scene, draft)
	if token ~= self._token then
		return false, "SUPERSEDED"
	end
	if not ok or not shown then
		warn("[REALITY 2059] Título: personaje no disponible: " .. tostring(if ok then problem else shown))
	end
	local model = preview:GetModel()
	if model and not valid then
		local highlight = Instance.new("Highlight")
		highlight.Name = "TitleSilhouette"
		highlight.DepthMode = Enum.HighlightDepthMode.Occluded
		highlight.FillColor = TitleConfig.Silhouette.Fill
		highlight.FillTransparency = 0
		highlight.OutlineColor = TitleConfig.Silhouette.Outline
		highlight.OutlineTransparency = 0.1
		highlight.Parent = model
	end

	-- Reveal: the push-in starts as the backdrop fades out.
	self._sceneReady = true
	self._introStart = os.clock()
	if self._fade then
		self._fade:Cancel()
	end
	self._fade = TweenService:Create(self.Root, FADE, { BackgroundTransparency = 1 })
	self._fade:Play()
	return true, nil
end

-- Undoes the shot (safe to call any time, also while ShowScene is loading).
function TitleScreen:HideScene()
	self._token += 1
	if not self._sceneActive then
		return
	end
	self._sceneActive = false
	self._sceneReady = false
	-- The UI comes back for whenever the backdrop is shown again (retry).
	self:RestoreUI()
	self._exiting = false
	self._exitDone = false
	self._lobbyView = nil
	if self._fade then
		self._fade:Cancel()
		self._fade = nil
	end
	self.Root.BackgroundTransparency = 0
	if self._preview then
		self._preview:Destroy()
		self._preview = nil
	end
	self._vortex:Detach()
	if self._scene then
		self._scene:Destroy()
		self._scene = nil
	end
	self._skyline = nil
	self._beacon = nil
	self._beaconLight = nil
	self:_restoreLook()
	local camera = Workspace.CurrentCamera
	local saved = self._savedCamera
	if camera and saved then
		camera.CameraType = saved.cameraType
		camera.CameraSubject = saved.cameraSubject
		camera.CFrame = saved.cframe
		camera.FieldOfView = saved.fieldOfView
	end
	self._savedCamera = nil
end

function TitleScreen:Destroy()
	self:HideScene()
	for _, connection in self._connections do
		connection:Disconnect()
	end
	table.clear(self._connections)
	self.Gui:Destroy()
end

return TitleScreen
