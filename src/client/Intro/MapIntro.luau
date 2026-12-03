--!strict

-- Map intro: a race-style flyover of the map (shared/Intro/MapIntroShots)
-- when the player enters a shooter map, before they take control. Cinema
-- bars, the map's name at the bottom left, the controls for the device in
-- use at the right edge (ControlsPanel) and dips to black between shots.
-- Only the admin bar can skip it (Skip). Prepare() puts it up (black, input
-- locked) while the loading screen is still on, so the flyover is the first
-- thing the player sees of the map; while it plays they cannot move, jump,
-- shoot or aim: the movement controls are off, gameplay keys are sunk and
-- the character is held still before every physics step (WalkSpeed 0, no
-- jump), whatever another controller sets. At the end the gameplay camera
-- comes back from black.

local ContextActionService = game:GetService("ContextActionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local Workspace = game:GetService("Workspace")

local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local MapIntroShots = require(root.Intro.MapIntroShots)
local HUDConfig = require(script.Parent.Parent.HUD.HUDConfig)
local ControlsPanel = require(script.Parent.ControlsPanel)

local MapIntro = {}
MapIntro.__index = MapIntro

local STEP_NAME = "Reality2059MapIntro"
local BLOCK_ACTION = "Reality2059MapIntroBlock"
local PALETTE = HUDConfig.Palette
local FONTS = HUDConfig.Fonts
local BAR = 0.1 -- cinema bars, share of the screen height each
local OUT_TIME = 0.45 -- back to gameplay, from black
local TITLE_DELAY = 0.5

-- Gameplay inputs sunk while the intro plays (above their own bindings).
local BLOCKED = {
	Enum.UserInputType.MouseButton1, Enum.UserInputType.MouseButton2,
	Enum.KeyCode.R, Enum.KeyCode.F, Enum.KeyCode.C, Enum.KeyCode.V, Enum.KeyCode.Q, Enum.KeyCode.E,
	Enum.KeyCode.LeftControl, Enum.KeyCode.LeftShift, Enum.KeyCode.RightShift, Enum.KeyCode.Space,
	Enum.KeyCode.One, Enum.KeyCode.Two, Enum.KeyCode.I, Enum.KeyCode.P,
	Enum.KeyCode.ButtonR2, Enum.KeyCode.ButtonL2, Enum.KeyCode.ButtonA, Enum.KeyCode.ButtonX, Enum.KeyCode.ButtonY,
	Enum.KeyCode.ButtonB, Enum.KeyCode.ButtonL3, Enum.KeyCode.DPadUp, Enum.KeyCode.DPadLeft, Enum.KeyCode.DPadRight,
	-- Movement too, in case the movement controls come back on mid-intro.
	Enum.KeyCode.W, Enum.KeyCode.A, Enum.KeyCode.S, Enum.KeyCode.D,
	Enum.KeyCode.Up, Enum.KeyCode.Down, Enum.KeyCode.Left, Enum.KeyCode.Right, Enum.KeyCode.Thumbstick1,
}
MapIntro.Blocked = BLOCKED

export type PlayParams = {
	shots: { MapIntroShots.Shot },
	title: string,
	subtitle: string?,
	accent: Color3?,
	inMatch: boolean?,
	onFinished: (() -> ())?,
	-- What a `clamp` shot keeps off (the map's collision walls).
	clampParams: RaycastParams?,
}

local WALL_MARGIN = 0.8

local function new(className: string, props: { [string]: any }, parent: Instance?): any
	local item = Instance.new(className)
	for key, value in props do
		(item :: any)[key] = value
	end
	item.Parent = parent
	return item
end

-- Roblox's own movement controls (thumbstick, WASD, jump), or nil.
local function playerControls(): any?
	local ok, controls = pcall(function()
		local scripts = Players.LocalPlayer:FindFirstChildOfClass("PlayerScripts")
		local module = scripts and scripts:FindFirstChild("PlayerModule")
		return if module then (require :: any)(module):GetControls() else nil
	end)
	return if ok then controls else nil
end

function MapIntro.new(playerGui: PlayerGui)
	local screen = new("ScreenGui", {
		Name = "MapIntro2059",
		IgnoreGuiInset = true,
		ResetOnSpawn = false,
		ZIndexBehavior = Enum.ZIndexBehavior.Sibling,
		DisplayOrder = 95,
		Enabled = false,
	}, playerGui)
	-- Dips to black (under the bars and text).
	local fade = new("Frame", {
		Name = "Fade",
		Size = UDim2.fromScale(1, 1),
		BackgroundColor3 = Color3.new(0, 0, 0),
		BackgroundTransparency = 0,
		BorderSizePixel = 0,
		ZIndex = 1,
	}, screen)
	local top = new("Frame", {
		Name = "TopBar",
		AnchorPoint = Vector2.new(0, 1),
		Position = UDim2.fromScale(0, 0),
		Size = UDim2.fromScale(1, BAR),
		BackgroundColor3 = Color3.new(0, 0, 0),
		BorderSizePixel = 0,
		ZIndex = 5,
	}, screen)
	local bottom = new("Frame", {
		Name = "BottomBar",
		AnchorPoint = Vector2.new(0, 0),
		Position = UDim2.fromScale(0, 1),
		Size = UDim2.fromScale(1, BAR),
		BackgroundColor3 = Color3.new(0, 0, 0),
		BorderSizePixel = 0,
		ZIndex = 5,
	}, screen)

	-- Map name, bottom left, standing on the lower bar.
	local titleBlock = new("Frame", {
		Name = "Title",
		AnchorPoint = Vector2.new(0, 1),
		Position = UDim2.new(0, HUDConfig.Margin * 2, 1 - BAR, -14),
		Size = UDim2.fromOffset(560, 74),
		BackgroundTransparency = 1,
		ZIndex = 10,
	}, screen)
	local titleScale = new("UIScale", { Scale = 1 }, titleBlock)
	local accentLine = new("Frame", {
		Name = "Accent",
		Position = UDim2.fromOffset(0, 6),
		Size = UDim2.fromOffset(3, 62),
		BackgroundColor3 = PALETTE.Cyan,
		BorderSizePixel = 0,
		ZIndex = 11,
	}, titleBlock)
	local mapName = new("TextLabel", {
		Name = "MapName",
		Position = UDim2.fromOffset(16, 0),
		Size = UDim2.new(1, -16, 0, 46),
		BackgroundTransparency = 1,
		Font = FONTS.Display,
		Text = "",
		TextSize = 42,
		TextColor3 = PALETTE.White,
		TextXAlignment = Enum.TextXAlignment.Left,
		TextYAlignment = Enum.TextYAlignment.Bottom,
		ZIndex = 11,
	}, titleBlock)
	new("UIStroke", { Color = Color3.new(0, 0, 0), Thickness = 1.5, Transparency = 0.4 }, mapName)
	local subtitle = new("TextLabel", {
		Name = "Subtitle",
		Position = UDim2.fromOffset(17, 50),
		Size = UDim2.new(1, -17, 0, 18),
		BackgroundTransparency = 1,
		Font = FONTS.Technical,
		Text = "",
		TextSize = 13,
		TextColor3 = PALETTE.Muted,
		TextXAlignment = Enum.TextXAlignment.Left,
		ZIndex = 11,
	}, titleBlock)

	return setmetatable({
		_screen = screen,
		_fade = fade,
		_top = top,
		_bottom = bottom,
		_title = titleBlock,
		_titleScale = titleScale,
		_accent = accentLine,
		_mapName = mapName,
		_subtitle = subtitle,
		_panel = ControlsPanel.new(screen),
		_prepared = false,
		_playing = false,
		_params = nil :: PlayParams?,
		_elapsed = 0,
		_autoRotate = nil :: { humanoid: Humanoid, value: boolean }?,
		_controls = nil :: any,
		_hold = nil :: RBXScriptConnection?,
		-- Server time until which the input stays locked even with no intro
		-- up (a match countdown: nobody moves before it starts).
		_holdUntil = 0,
		_holdToken = 0,
		_jump = nil :: { humanoid: Humanoid, power: number, height: number, walk: number }?,
		_connections = {} :: { RBXScriptConnection },
	}, MapIntro)
end

function MapIntro:IsPlaying(): boolean
	return self._playing
end

-- Up at all: prepared behind the loading screen, or playing.
function MapIntro:IsActive(): boolean
	return self._playing or self._prepared
end

-- Admin bar: ends a playing flyover now, back to gameplay as at its end
-- (a prepared one is cancelled by FreeRoamController before it plays).
function MapIntro:Skip(): boolean
	if not self._playing then
		return false
	end
	self:_finish()
	return true
end

function MapIntro:_scale()
	local camera = Workspace.CurrentCamera
	local height = if camera then camera.ViewportSize.Y else HUDConfig.DesignHeight
	local scale = math.clamp(height / HUDConfig.DesignHeight, HUDConfig.MinScale, HUDConfig.MaxScale)
	self._titleScale.Scale = scale
	self._panel:SetScale(scale)
end

local function tween(item: Instance, seconds: number, goal: { [string]: any }, style: Enum.EasingStyle?)
	TweenService:Create(item, TweenInfo.new(seconds, style or Enum.EasingStyle.Quad, Enum.EasingDirection.Out), goal):Play()
end

function MapIntro:_lockInput()
	-- Once per lock (_controls is false, not nil, when there are no controls).
	if self._hold then
		return
	end
	self._controls = playerControls() or false
	if self._controls then
		pcall(function()
			self._controls:Disable()
		end)
	end
	ContextActionService:BindActionAtPriority(BLOCK_ACTION, function()
		return Enum.ContextActionResult.Sink
	end, false, Enum.ContextActionPriority.High.Value, table.unpack(BLOCKED))
	-- The shooter turns the body with the camera (camera-relative rotation):
	-- the character would face away from every shot. It keeps its spawn
	-- facing until play starts.
	local character = Players.LocalPlayer.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if humanoid then
		self._autoRotate = { humanoid = humanoid, value = humanoid.AutoRotate }
		humanoid.AutoRotate = false
	end
	-- Held still before every physics step: the shooter's MovementController
	-- sets WalkSpeed each Heartbeat, and the controls can come back on by
	-- themselves (device change, respawn). Jump power is kept to restore.
	self._hold = RunService.PreSimulation:Connect(function()
		local current = Players.LocalPlayer.Character
		local held = current and current:FindFirstChildOfClass("Humanoid")
		if not held then
			return
		end
		local jump = self._jump
		if not jump or jump.humanoid ~= held then
			if jump and jump.humanoid.Parent then
				jump.humanoid.JumpPower = jump.power
				jump.humanoid.JumpHeight = jump.height
				jump.humanoid.WalkSpeed = jump.walk
			end
			self._jump = { humanoid = held, power = held.JumpPower, height = held.JumpHeight, walk = held.WalkSpeed }
		end
		held.WalkSpeed = 0
		held.JumpPower = 0
		held.JumpHeight = 0
		held.Jump = false
		held:Move(Vector3.zero, false)
	end)
end

function MapIntro:_unlockInput()
	ContextActionService:UnbindAction(BLOCK_ACTION)
	if self._hold then
		self._hold:Disconnect()
		self._hold = nil
	end
	local jump = self._jump
	self._jump = nil
	if jump and jump.humanoid.Parent then
		jump.humanoid.JumpPower = jump.power
		jump.humanoid.JumpHeight = jump.height
		-- The speed it had (the shooter's controller then keeps setting its own).
		jump.humanoid.WalkSpeed = jump.walk
	end
	local saved = self._autoRotate
	self._autoRotate = nil
	if saved and saved.humanoid.Parent then
		saved.humanoid.AutoRotate = saved.value
	end
	if self._controls then
		pcall(function()
			self._controls:Enable()
		end)
	end
	self._controls = nil
end

-- Unlocks unless the intro is still up or a hold (HoldUntil) has time left.
function MapIntro:_release()
	if self._playing or self._prepared or not self._hold then
		return
	end
	if Workspace:GetServerTimeNow() < self._holdUntil then
		return
	end
	self:_unlockInput()
end

-- Match countdown: the input stays locked until `serverTime` (the match
-- start), however long the intro turns out (cut to fit, or none at all).
function MapIntro:HoldUntil(serverTime: number)
	local left = serverTime - Workspace:GetServerTimeNow()
	if left <= 0 then
		return
	end
	self._holdUntil = math.max(self._holdUntil, serverTime)
	self._holdToken += 1
	local token = self._holdToken
	self:_lockInput()
	task.spawn(function()
		-- Waits again for whatever is left (the local clock can run ahead).
		while self._holdToken == token do
			local remaining = self._holdUntil - Workspace:GetServerTimeNow()
			if remaining <= 0 then
				self:_release()
				return
			end
			task.wait(remaining)
		end
	end)
end

-- Behind the loading screen (after Prepare): the camera already where the
-- first shot starts, so the engine loads and lights what that shot shows
-- (meshes, textures, the map's lights) before the player sees it.
function MapIntro:Stage(shot: MapIntroShots.Shot)
	if not self._prepared then
		return
	end
	local frame = MapIntroShots.sample(shot, 0)
	pcall(RunService.UnbindFromRenderStep, RunService, STEP_NAME)
	RunService:BindToRenderStep(STEP_NAME, Enum.RenderPriority.Last.Value + 10, function()
		local camera = Workspace.CurrentCamera
		if camera then
			camera.CameraType = Enum.CameraType.Scriptable
			camera.CFrame = frame
			camera.FieldOfView = shot.fov
		end
	end)
end

-- Black screen and input locked, ready for Play (call it before the
-- loading screen goes, so the player never sees the map before the intro).
function MapIntro:Prepare()
	if self._playing or self._prepared then
		return
	end
	self._prepared = true
	self._fade.BackgroundTransparency = 0
	self._top.Position = UDim2.fromScale(0, 0)
	self._bottom.Position = UDim2.fromScale(0, 1)
	self._mapName.TextTransparency = 1
	self._subtitle.TextTransparency = 1
	self._accent.BackgroundTransparency = 1
	self._screen.Enabled = true
	self:_lockInput()
end

-- Prepared but there is no intro to play after all: straight to gameplay.
function MapIntro:Cancel()
	if not self._prepared or self._playing then
		return
	end
	self._prepared = false
	pcall(RunService.UnbindFromRenderStep, RunService, STEP_NAME)
	local camera = Workspace.CurrentCamera
	if camera and camera.CameraType == Enum.CameraType.Scriptable then
		camera.CameraType = Enum.CameraType.Custom
	end
	self:_release()
	self._screen.Enabled = false
end

-- Plays the shots; returns false (and cancels a Prepare) if there are none.
function MapIntro:Play(params: PlayParams): boolean
	local camera = Workspace.CurrentCamera
	if self._playing or #params.shots == 0 or not camera then
		self:Cancel()
		return false
	end
	self:Prepare()
	self._prepared = false
	self._playing = true
	self._params = params
	self._elapsed = 0
	self:_scale()
	table.insert(self._connections, camera:GetPropertyChangedSignal("ViewportSize"):Connect(function()
		self:_scale()
	end))

	-- Title (slides in a little later), bars in, controls panel.
	self._accent.BackgroundColor3 = params.accent or PALETTE.Cyan
	self._mapName.Text = params.title
	self._subtitle.Text = params.subtitle or ""
	self._title.Position = UDim2.new(0, HUDConfig.Margin * 2 - 40, 1 - BAR, -14)
	tween(self._top, 0.5, { Position = UDim2.fromScale(0, BAR) })
	tween(self._bottom, 0.5, { Position = UDim2.fromScale(0, 1 - BAR) })
	task.delay(TITLE_DELAY, function()
		if not self._playing then
			return
		end
		tween(self._title, 0.6, { Position = UDim2.new(0, HUDConfig.Margin * 2, 1 - BAR, -14) }, Enum.EasingStyle.Quint)
		tween(self._mapName, 0.6, { TextTransparency = 0 })
		tween(self._subtitle, 0.8, { TextTransparency = 0.1 })
		tween(self._accent, 0.6, { BackgroundTransparency = 0 })
	end)
	self._panel:Show(params.inMatch)

	pcall(RunService.UnbindFromRenderStep, RunService, STEP_NAME)
	camera.CameraType = Enum.CameraType.Scriptable
	local shots = params.shots
	local clampParams = params.clampParams
	-- After every other camera step (the shooter camera sets the FOV each frame).
	RunService:BindToRenderStep(STEP_NAME, Enum.RenderPriority.Last.Value + 10, function(deltaTime: number)
		local current = Workspace.CurrentCamera
		if not current then
			return
		end
		self._elapsed += deltaTime
		local index, alpha, dark = MapIntroShots.at(shots, self._elapsed)
		if not index then
			self:_finish()
			return
		end
		local shot = shots[index]
		current.CameraType = Enum.CameraType.Scriptable
		local frame = MapIntroShots.sample(shot, alpha)
		-- Indoors (the reveal round the player): never through a wall.
		local orbit = shot.orbit
		if shot.clamp and orbit and clampParams then
			local reach = frame.Position - orbit.center
			local hit = if reach.Magnitude > 1e-3 then Workspace:Raycast(orbit.center, reach, clampParams) else nil
			if hit then
				frame = frame.Rotation + (orbit.center + reach.Unit * math.max(hit.Distance - WALL_MARGIN, 1))
			end
		end
		current.CFrame = frame
		current.FieldOfView = shot.fov
		self._fade.BackgroundTransparency = 1 - dark
	end)
	return true
end

-- Back to gameplay: the camera returns to the character under black, which
-- then clears; bars, title and controls leave.
function MapIntro:_finish()
	if not self._playing then
		return
	end
	self._playing = false
	pcall(RunService.UnbindFromRenderStep, RunService, STEP_NAME)
	self:_release()
	for _, connection in self._connections do
		connection:Disconnect()
	end
	table.clear(self._connections)
	local camera = Workspace.CurrentCamera
	if camera then
		camera.CameraType = Enum.CameraType.Custom
		local character = Players.LocalPlayer.Character
		local humanoid = character and character:FindFirstChildOfClass("Humanoid")
		if humanoid then
			camera.CameraSubject = humanoid
		end
	end
	self._fade.BackgroundTransparency = 0
	tween(self._fade, OUT_TIME, { BackgroundTransparency = 1 })
	tween(self._top, OUT_TIME, { Position = UDim2.fromScale(0, 0) })
	tween(self._bottom, OUT_TIME, { Position = UDim2.fromScale(0, 1) })
	tween(self._mapName, OUT_TIME, { TextTransparency = 1 })
	tween(self._subtitle, OUT_TIME, { TextTransparency = 1 })
	tween(self._accent, OUT_TIME, { BackgroundTransparency = 1 })
	self._panel:Hide()
	local params = self._params
	self._params = nil
	task.delay(OUT_TIME, function()
		if not self._playing and not self._prepared then
			self._screen.Enabled = false
		end
	end)
	if params and params.onFinished then
		task.spawn(params.onFinished)
	end
end

-- Ends it now (leaving the map mid-intro): same clean-up, no fade.
-- Any countdown hold goes too.
function MapIntro:Stop()
	self._holdUntil = 0
	self._holdToken += 1
	self:Cancel()
	if self._playing then
		self:_finish()
		self._screen.Enabled = false
	end
	self:_release()
end

function MapIntro:Destroy()
	self:Stop()
	self._panel:Destroy()
	self._screen:Destroy()
end

return MapIntro
