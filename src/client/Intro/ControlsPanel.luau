--!strict

-- Controls of the shooter mode for the device being used (ControlsConfig):
-- keyboard & mouse, gamepad (the platform's own button art when Roblox has
-- it) or touch. A column at the right edge of the map intro: dark card with
-- a cyan edge and glow, bright action names and key caps, sliding in from
-- the right. It follows the device live: pick up a gamepad and it redraws.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")
local UserInputService = game:GetService("UserInputService")

local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local ControlsConfig = require(root.Config.ControlsConfig)
local HUDConfig = require(script.Parent.Parent.HUD.HUDConfig)

local ControlsPanel = {}
ControlsPanel.__index = ControlsPanel

export type Device = "KeyboardMouse" | "Gamepad" | "Touch"

local PALETTE = HUDConfig.Palette
local FONTS = HUDConfig.Fonts
-- Design pixels (HUDConfig.DesignHeight), scaled with the screen.
local SIZE = table.freeze({
	width = 340,
	row = 32,
	header = 16,
	action = 18,
	key = 16,
	keyHeight = 26,
	button = 30,
	accent = 4,
	slide = 60, -- slides in from this far right
})
local CARD_TRANSPARENCY = 0.18
local FADE = TweenInfo.new(0.45, Enum.EasingStyle.Quint, Enum.EasingDirection.Out)

-- The device the player is using now. PreferredInput (newer engines) knows
-- best; otherwise the last input type, then what the device has.
function ControlsPanel.currentDevice(): Device
	local ok, preferred = pcall(function()
		return (UserInputService :: any).PreferredInput
	end)
	if ok and typeof(preferred) == "EnumItem" then
		if preferred.Name == "Gamepad" then
			return "Gamepad"
		elseif preferred.Name == "Touch" then
			return "Touch"
		end
		return "KeyboardMouse"
	end
	local last = UserInputService:GetLastInputType()
	if last.Name:find("Gamepad") then
		return "Gamepad"
	elseif last == Enum.UserInputType.Touch then
		return "Touch"
	elseif last == Enum.UserInputType.Keyboard or last.Name:find("Mouse") then
		return "KeyboardMouse"
	end
	if UserInputService.TouchEnabled and not UserInputService.KeyboardEnabled then
		return "Touch"
	end
	return "KeyboardMouse"
end

local function new(className: string, props: { [string]: any }, parent: Instance?): any
	local item = Instance.new(className)
	for key, value in props do
		(item :: any)[key] = value
	end
	item.Parent = parent
	return item
end

local function restingPosition(): UDim2
	return UDim2.new(1, -HUDConfig.Margin, 0.5, 0)
end

-- parent: a ScreenGui (or a frame covering the screen). The panel sits at
-- the right edge, vertically centred.
function ControlsPanel.new(parent: Instance)
	local holder = new("Frame", {
		Name = "ControlsPanel",
		AnchorPoint = Vector2.new(1, 0.5),
		Position = restingPosition(),
		Size = UDim2.fromOffset(SIZE.width, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		BackgroundTransparency = 1,
		ZIndex = 20,
	}, parent)
	-- The card (rows in a list); the accent bar sits beside it, outside the list.
	local frame = new("Frame", {
		Name = "Card",
		Size = UDim2.fromOffset(SIZE.width, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		-- White: the gradient below gives the colour (it multiplies this one).
		BackgroundColor3 = Color3.new(1, 1, 1),
		BackgroundTransparency = 1,
		BorderSizePixel = 0,
		ZIndex = 20,
	}, holder)
	new("UICorner", { CornerRadius = UDim.new(0, 8) }, frame)
	new("UIPadding", {
		PaddingTop = UDim.new(0, 14),
		PaddingBottom = UDim.new(0, 16),
		PaddingLeft = UDim.new(0, 20),
		PaddingRight = UDim.new(0, 16),
	}, frame)
	new("UIListLayout", { SortOrder = Enum.SortOrder.LayoutOrder, Padding = UDim.new(0, 4) }, frame)
	new("UIGradient", {
		Rotation = 0,
		Color = ColorSequence.new(PALETTE.Metal, PALETTE.Carbon),
	}, frame)
	-- Cyan edge glow round the card.
	local glow = new("UIStroke", {
		ApplyStrokeMode = Enum.ApplyStrokeMode.Border,
		Color = PALETTE.Cyan,
		Thickness = 1.5,
		Transparency = 1,
	}, frame)
	glow:SetAttribute("Base", 0.45)
	local accent = new("Frame", {
		Name = "Accent",
		Position = UDim2.new(0, 0, 0, 10),
		Size = UDim2.new(0, SIZE.accent, 1, -20),
		BackgroundColor3 = PALETTE.Cyan,
		BackgroundTransparency = 1,
		BorderSizePixel = 0,
		ZIndex = 21,
	}, holder)
	accent:SetAttribute("Base", 0)
	local scale = new("UIScale", { Scale = 1 }, holder)

	local self = setmetatable({
		_holder = holder,
		_scale = scale,
		_frame = frame,
		_accent = accent,
		_device = nil :: Device?,
		_inMatch = false,
		_visible = false,
		_connections = {} :: { RBXScriptConnection },
	}, ControlsPanel)
	holder.Visible = false
	return self
end

-- Every GuiObject of the panel with its resting transparencies, for fades.
local function fadeTargets(rootObject: Instance): { { item: Instance, props: { [string]: number } } }
	local list = {}
	for _, item in rootObject:GetDescendants() do
		local base = item:GetAttribute("Base")
		if item:IsA("TextLabel") then
			table.insert(list, { item = item, props = { TextTransparency = if type(base) == "number" then base else 0 } })
		elseif item:IsA("ImageLabel") then
			table.insert(list, { item = item, props = { ImageTransparency = 0, BackgroundTransparency = if type(base) == "number" then base else 1 } })
		elseif item:IsA("Frame") and type(base) == "number" then
			table.insert(list, { item = item, props = { BackgroundTransparency = base } })
		elseif item:IsA("UIStroke") and type(base) == "number" then
			table.insert(list, { item = item, props = { Transparency = base } })
		end
	end
	return list
end

-- A key cap: bright text on a raised dark cap with a light edge.
local function chip(parent: Instance, text: string, order: number)
	local label = new("TextLabel", {
		Name = "Key",
		LayoutOrder = order,
		Size = UDim2.fromOffset(SIZE.keyHeight, SIZE.keyHeight),
		AutomaticSize = Enum.AutomaticSize.X,
		BackgroundColor3 = PALETTE.MetalLight,
		BackgroundTransparency = 1,
		BorderSizePixel = 0,
		Font = FONTS.Technical,
		Text = text,
		TextSize = SIZE.key,
		TextColor3 = PALETTE.White,
		TextTransparency = 1,
		ZIndex = 22,
	}, parent)
	label:SetAttribute("Base", 0)
	new("UICorner", { CornerRadius = UDim.new(0, 4) }, label)
	new("UIPadding", { PaddingLeft = UDim.new(0, 7), PaddingRight = UDim.new(0, 7) }, label)
	local stroke = new("UIStroke", {
		ApplyStrokeMode = Enum.ApplyStrokeMode.Border,
		Color = PALETTE.Electric,
		Thickness = 1,
		Transparency = 1,
	}, label)
	stroke:SetAttribute("Base", 0.35)
	-- Cap background: its own resting transparency (the text uses Base 0).
	label:SetAttribute("ChipBackground", 0.05)
	return label
end

local function buttonImage(parent: Instance, keyCode: Enum.KeyCode, order: number): boolean
	local ok, image = pcall(function()
		return UserInputService:GetImageForKeyCode(keyCode)
	end)
	if not ok or type(image) ~= "string" or image == "" then
		return false
	end
	new("ImageLabel", {
		Name = "Button",
		LayoutOrder = order,
		Size = UDim2.fromOffset(SIZE.button, SIZE.button),
		BackgroundTransparency = 1,
		Image = image,
		ImageTransparency = 1,
		ScaleType = Enum.ScaleType.Fit,
		ZIndex = 22,
	}, parent)
	return true
end

local function keyText(input: any, device: Device): string
	if device == "Touch" then
		local touch = ControlsConfig.TouchLabels[input]
		if touch then
			return touch
		end
	end
	local label = ControlsConfig.Labels[input]
	if label then
		return label
	end
	if typeof(input) == "EnumItem" and input.EnumType == Enum.KeyCode then
		-- The letter on the player's own layout (AZERTY and the like).
		local ok, text = pcall(function()
			return UserInputService:GetStringForKeyCode(input)
		end)
		if ok and type(text) == "string" and text ~= "" then
			return string.upper(text)
		end
	end
	return string.upper(input.Name)
end

function ControlsPanel:_build(device: Device)
	for _, child in self._frame:GetChildren() do
		if child:IsA("GuiObject") then
			child:Destroy()
		end
	end
	local header = new("TextLabel", {
		Name = "Header",
		LayoutOrder = 0,
		Size = UDim2.new(1, 0, 0, SIZE.header + 6),
		BackgroundTransparency = 1,
		Font = FONTS.Display,
		Text = "CONTROLS  ·  " .. ControlsConfig.DeviceNames[device],
		TextSize = SIZE.header,
		TextColor3 = PALETTE.Cyan,
		TextTransparency = 1,
		TextXAlignment = Enum.TextXAlignment.Left,
		ZIndex = 22,
	}, self._frame)
	header:SetAttribute("Base", 0)
	-- Thin rule under the header.
	local rule = new("Frame", {
		Name = "Rule",
		LayoutOrder = 1,
		Size = UDim2.new(1, 0, 0, 1),
		BackgroundColor3 = PALETTE.Cyan,
		BackgroundTransparency = 1,
		BorderSizePixel = 0,
		ZIndex = 22,
	}, self._frame)
	rule:SetAttribute("Base", 0.6)
	local order = 1
	for _, item in ControlsConfig.Devices[device] do
		if item.matchOnly and not self._inMatch then
			continue
		end
		order += 1
		local row = new("Frame", {
			Name = "Row",
			LayoutOrder = order,
			Size = UDim2.new(1, 0, 0, SIZE.row),
			BackgroundTransparency = 1,
			ZIndex = 21,
		}, self._frame)
		local action = new("TextLabel", {
			Name = "Action",
			Size = UDim2.new(0.5, 0, 1, 0),
			BackgroundTransparency = 1,
			Font = FONTS.Interface,
			Text = item.action,
			TextSize = SIZE.action,
			TextColor3 = PALETTE.White,
			TextTransparency = 1,
			TextXAlignment = Enum.TextXAlignment.Left,
			TextTruncate = Enum.TextTruncate.AtEnd,
			ZIndex = 22,
		}, row)
		action:SetAttribute("Base", 0)
		local keys = new("Frame", {
			Name = "Keys",
			AnchorPoint = Vector2.new(1, 0.5),
			Position = UDim2.new(1, 0, 0.5, 0),
			Size = UDim2.new(0.5, 0, 1, 0),
			BackgroundTransparency = 1,
			ZIndex = 21,
		}, row)
		new("UIListLayout", {
			FillDirection = Enum.FillDirection.Horizontal,
			HorizontalAlignment = Enum.HorizontalAlignment.Right,
			VerticalAlignment = Enum.VerticalAlignment.Center,
			SortOrder = Enum.SortOrder.LayoutOrder,
			Padding = UDim.new(0, 4),
		}, keys)
		for index, input in item.inputs do
			local drawn = false
			if device == "Gamepad" and typeof(input) == "EnumItem" and (input :: any).EnumType == Enum.KeyCode then
				drawn = buttonImage(keys, input :: Enum.KeyCode, index)
			end
			if not drawn then
				chip(keys, keyText(input, device), index)
			end
		end
	end
	self._device = device
end

function ControlsPanel:_fade(visible: boolean)
	for _, target in fadeTargets(self._holder) do
		local goal = {}
		for property, value in target.props do
			goal[property] = if visible then value else 1
		end
		local item = target.item :: any
		local chipBackground = item:GetAttribute("ChipBackground")
		if type(chipBackground) == "number" then
			goal.BackgroundTransparency = if visible then chipBackground else 1
		end
		TweenService:Create(item, FADE, goal):Play()
	end
	TweenService:Create(self._frame, FADE, { BackgroundTransparency = if visible then CARD_TRANSPARENCY else 1 }):Play()
end

-- Design pixels -> screen (HUDConfig.DesignHeight), set by the owner.
function ControlsPanel:SetScale(scale: number)
	self._scale.Scale = scale
end

-- inMatch: shows the match-only controls (leave).
function ControlsPanel:Show(inMatch: boolean?)
	self._inMatch = inMatch == true
	self:_build(ControlsPanel.currentDevice())
	self._holder.Visible = true
	self._visible = true
	self._holder.Position = restingPosition() + UDim2.fromOffset(SIZE.slide, 0)
	TweenService:Create(self._holder, FADE, { Position = restingPosition() }):Play()
	self:_fade(true)
	local function refresh()
		local device = ControlsPanel.currentDevice()
		if self._visible and device ~= self._device then
			self:_build(device)
			self:_fade(true)
		end
	end
	local ok, signal = pcall(function()
		return UserInputService:GetPropertyChangedSignal("PreferredInput" :: any)
	end)
	if ok and signal then
		table.insert(self._connections, signal:Connect(refresh))
	end
	table.insert(self._connections, UserInputService.LastInputTypeChanged:Connect(refresh))
end

function ControlsPanel:Hide()
	if not self._visible then
		return
	end
	self._visible = false
	for _, connection in self._connections do
		connection:Disconnect()
	end
	table.clear(self._connections)
	self:_fade(false)
	task.delay(FADE.Time, function()
		if not self._visible then
			self._holder.Visible = false
		end
	end)
end

function ControlsPanel:Destroy()
	self:Hide()
	self._holder:Destroy()
end

return ControlsPanel
