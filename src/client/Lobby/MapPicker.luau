--!strict

-- MODO ENTRENAMIENTO map picker: when the leader (or a solo player) starts
-- training, a full-screen overlay shows one card per training map
-- (MatchConfig.Training.Maps, in MapsConfig.Order) with a schematic of its
-- layout, name, district, description, mode, time of day and size. Picking
-- one calls onPick(mapKey); ESC, B or VOLVER closes it.

local ContextActionService = game:GetService("ContextActionService")
local GuiService = game:GetService("GuiService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")
local Workspace = game:GetService("Workspace")

local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local MapsConfig = require(root.Config.MapsConfig)
local MatchConfig = require(root.Config.MatchConfig)

local MapPicker = {}
MapPicker.__index = MapPicker

local CLOSE_ACTION = "Reality2059CloseMapPicker"
local DESIGN_HEIGHT = 960
local CARD_W, CARD_H = 430, 470
local ART_H = 210

local INK = Color3.fromRGB(7, 9, 16)
local PANEL = Color3.fromRGB(13, 17, 28)
local LINE = Color3.fromRGB(46, 56, 78)
local TEXT = Color3.fromRGB(234, 247, 255)
local MUTED = Color3.fromRGB(143, 169, 192)
local AMBER = Color3.fromRGB(255, 190, 60)

local function make(className: string, props: { [string]: any }, parent: Instance?): any
	local item = Instance.new(className)
	for key, value in props do
		(item :: any)[key] = value
	end
	if parent then
		item.Parent = parent
	end
	return item
end

local function corner(parent: Instance, radius: number)
	make("UICorner", { CornerRadius = UDim.new(0, radius) }, parent)
end

local function label(parent: Instance, text: string, font: Enum.Font, size: number, color: Color3, position: UDim2, extent: UDim2, props: { [string]: any }?): TextLabel
	local item = make("TextLabel", {
		BackgroundTransparency = 1,
		Font = font,
		Text = text,
		TextSize = size,
		TextColor3 = color,
		TextXAlignment = Enum.TextXAlignment.Left,
		TextYAlignment = Enum.TextYAlignment.Top,
		Position = position,
		Size = extent,
	}, parent)
	for key, value in props or {} do
		(item :: any)[key] = value
	end
	return item
end

-- Thin filled rectangle in art-space (0..1 of the art box).
local function bar(parent: Instance, x: number, y: number, w: number, h: number, color: Color3, transparency: number?, rotation: number?)
	return make("Frame", {
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(x, y),
		Size = UDim2.fromScale(w, h),
		BackgroundColor3 = color,
		BackgroundTransparency = transparency or 0,
		BorderSizePixel = 0,
		Rotation = rotation or 0,
	}, parent)
end

-- Schematic plans (top view) for the card art, keyed by map.
local ART = {}

-- Plaza Desvelo: the crossing with its capture circle and the coral star, the
-- two refuges, Calle Prisma (north, magenta) and Pasaje del Cine (south, violet).
ART.PlazaDesvelo = function(box: Frame, accent: Color3)
	local magenta = Color3.fromRGB(214, 80, 170)
	local violet = Color3.fromRGB(120, 110, 230)
	bar(box, 0.5, 0.17, 0.62, 0.08, magenta, 0.25)
	bar(box, 0.24, 0.3, 0.06, 0.3, magenta, 0.25)
	bar(box, 0.76, 0.3, 0.06, 0.3, magenta, 0.25)
	bar(box, 0.5, 0.28, 0.06, 0.2, magenta, 0.25)
	bar(box, 0.5, 0.84, 0.62, 0.08, violet, 0.25)
	bar(box, 0.24, 0.7, 0.06, 0.3, violet, 0.25)
	bar(box, 0.76, 0.7, 0.06, 0.3, violet, 0.25)
	bar(box, 0.5, 0.72, 0.06, 0.2, violet, 0.25)
	bar(box, 0.5, 0.5, 0.82, 0.07, Color3.fromRGB(70, 90, 120), 0.2) -- the promenades
	bar(box, 0.5, 0.5, 0.26, 0.38, Color3.fromRGB(80, 86, 100), 0.15) -- the crossing
	bar(box, 0.07, 0.5, 0.09, 0.3, Color3.fromRGB(230, 140, 60), 0.1) -- Hotel Insomnio
	bar(box, 0.93, 0.5, 0.09, 0.3, Color3.fromRGB(40, 200, 230), 0.1) -- Cine Lumen
	local ring = make("Frame", {
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(0.15, 0.15),
		BackgroundTransparency = 1,
	}, box)
	make("UIAspectRatioConstraint", { AspectRatio = 1 }, ring)
	corner(ring, 999)
	make("UIStroke", { Color = Color3.fromRGB(255, 200, 90), Thickness = 2 }, ring)
	-- four-point star (two thin rhombi)
	for _, rotation in { 0, 90 } do
		local point = bar(box, 0.5, 0.5, 0.012, 0.13, accent, 0, rotation)
		make("UIAspectRatioConstraint", { AspectRatio = 0.12 }, point)
	end
	bar(box, 0.5, 0.5, 0.82, 0.004, Color3.fromRGB(200, 205, 215), 0.3) -- tram rails
end

-- Distrito Nexus: three lanes (open street, raised plaza, roofed arcade), the
-- alleys between them and the spawn rooms at both ends.
ART.DistritoNexus = function(box: Frame, accent: Color3)
	local grey = Color3.fromRGB(70, 78, 96)
	bar(box, 0.2, 0.5, 0.18, 0.8, grey, 0.2)
	bar(box, 0.8, 0.5, 0.18, 0.8, Color3.fromRGB(60, 66, 84), 0.1)
	bar(box, 0.5, 0.5, 0.22, 0.8, grey, 0.35)
	bar(box, 0.5, 0.5, 0.1, 0.16, accent, 0.2) -- platform
	bar(box, 0.5, 0.32, 0.62, 0.03, grey, 0.3)
	bar(box, 0.5, 0.68, 0.62, 0.03, grey, 0.3)
	bar(box, 0.5, 0.06, 0.6, 0.05, Color3.fromRGB(0, 200, 255), 0.2)
	bar(box, 0.5, 0.94, 0.6, 0.05, Color3.fromRGB(255, 60, 170), 0.2)
	for _, y in { 0.25, 0.42, 0.58, 0.75 } do
		bar(box, 0.8, y, 0.025, 0.04, Color3.fromRGB(110, 120, 140), 0)
	end
end

-- El Aliviadero: the yard with its valve ring, the raised north gallery and
-- its two ramps, the sunken drain to the south, spawn A (teal) and B (copper).
ART.ElAliviadero = function(box: Frame, accent: Color3)
	local teal = Color3.fromRGB(56, 110, 112)
	local copper = Color3.fromRGB(176, 112, 84)
	local violet = Color3.fromRGB(96, 82, 140)
	bar(box, 0.5, 0.5, 0.98, 0.96, Color3.fromRGB(46, 54, 68), 0.2) -- the yard
	bar(box, 0.5, 0.07, 0.62, 0.06, Color3.fromRGB(170, 160, 140), 0.35) -- north gates
	bar(box, 0.5, 0.2, 0.86, 0.1, teal, 0.15) -- the gallery
	bar(box, 0.405, 0.34, 0.035, 0.18, teal, 0.15)
	bar(box, 0.595, 0.34, 0.035, 0.18, teal, 0.15)
	bar(box, 0.5, 0.81, 0.72, 0.29, violet, 0.2) -- the drain
	bar(box, 0.255, 0.5, 0.07, 0.085, Color3.fromRGB(100, 150, 150), 0.1)
	bar(box, 0.745, 0.5, 0.07, 0.085, copper, 0.1)
	bar(box, 0.05, 0.5, 0.09, 0.22, Color3.fromRGB(40, 200, 190), 0.25) -- spawn A
	bar(box, 0.95, 0.5, 0.09, 0.22, Color3.fromRGB(230, 140, 90), 0.25) -- spawn B
	local ring = make("Frame", {
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(0.15, 0.15),
		BackgroundColor3 = Color3.fromRGB(70, 80, 92),
		BackgroundTransparency = 0.2,
	}, box)
	make("UIAspectRatioConstraint", { AspectRatio = 1 }, ring)
	corner(ring, 999)
	make("UIStroke", { Color = Color3.fromRGB(255, 241, 201), Thickness = 2 }, ring)
	for _, rotation in { 0, 60, 120 } do
		local spoke = bar(box, 0.5, 0.5, 0.006, 0.12, accent, 0.3, rotation)
		make("UIAspectRatioConstraint", { AspectRatio = 0.05 }, spoke)
	end
end

-- FROST//ZERO: mirror-symmetric (B is A reflected west-east), halves joined
-- like El Aliviadero: one glacier shelf across the north with a meltwater
-- tongue down to the point on each side, the yards with HAB-3 / HAB-7, one
-- crevasse across the south with an arm up to the point on each side, the
-- hangars at the west (cyan A) and east (magenta B) ends and the drill
-- platform's ring in the middle. Plan metres (x east -96..96, y north -60..60).
ART.FrostZero = function(box: Frame, accent: Color3)
	local function rect(x0: number, y0: number, x1: number, y1: number, color: Color3, transparency: number, both: boolean?)
		for _, sign in if both == false then { 1 } else { 1, -1 } do
			local cx, cy = sign * (x0 + x1) / 2, (y0 + y1) / 2
			bar(box, (cx + 96) / 192, (60 - cy) / 120, math.abs(x1 - x0) / 192, math.abs(y1 - y0) / 120, color, transparency)
		end
	end
	rect(-96, -60, 96, 60, Color3.fromRGB(58, 70, 88), 0.2, false) -- the snowfield
	rect(-95, 23, 95, 59, Color3.fromRGB(150, 178, 204), 0.35, false) -- glacier shelf (+3.5 m)
	rect(-25.5, 14, -10.5, 27, Color3.fromRGB(112, 136, 160), 0.35) -- meltwater tongues (+1.75 m)
	rect(-95, 42, -74, 59, Color3.fromRGB(196, 150, 110), 0.3, false) -- refinery (A)
	rect(74, 42, 95, 59, Color3.fromRGB(150, 120, 170), 0.3, false) -- comms tower (B)
	rect(-44, -8, -30, 4, Color3.fromRGB(120, 130, 150), 0.25) -- HAB-3 / HAB-7
	rect(-88, -51, 88, -40, Color3.fromRGB(40, 92, 150), 0.1, false) -- the crevasse (-3 m)
	rect(-92, -40, -85, -19, Color3.fromRGB(40, 92, 150), 0.1) -- service ramps down to it
	rect(-17, -40, -10, -16, Color3.fromRGB(40, 92, 150), 0.1) -- arms up to the point
	rect(-95, -9.6, -79, 9.6, Color3.fromRGB(0, 200, 255), 0.25, false) -- hangar A
	rect(79, -9.6, 95, 9.6, Color3.fromRGB(255, 60, 170), 0.25, false) -- hangar B
	local ring = make("Frame", {
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(0.13, 0.13),
		BackgroundColor3 = Color3.fromRGB(70, 82, 100),
		BackgroundTransparency = 0.2,
	}, box)
	make("UIAspectRatioConstraint", { AspectRatio = 1 }, ring)
	corner(ring, 999)
	make("UIStroke", { Color = accent, Thickness = 2 }, ring)
end

local function genericArt(box: Frame, accent: Color3)
	for k = 1, 7 do
		bar(box, k / 8, 0.5, 0.004, 1, LINE, 0.3)
		bar(box, 0.5, k / 8, 1, 0.006, LINE, 0.3)
	end
	bar(box, 0.5, 0.5, 0.2, 0.2, accent, 0.3)
end

-- Cards offered, in MapsConfig.Order (then any other training map); a
-- variant (e.g. FROST//ZERO's provisional hack round) right after its map.
-- Each: key (what the pick sends), map, and the entry's own label and text.
type Card = { key: string, map: string, label: string?, description: string? }
local function trainingMaps(): { Card }
	local cards: { Card } = {}
	for _, entry: any in MatchConfig.Training.Maps or {} do
		table.insert(cards, { key = entry.key or entry.map, map = entry.map, label = entry.label, description = entry.description })
	end
	if #cards == 0 then
		for key in MapsConfig.Maps do
			table.insert(cards, { key = key, map = key })
		end
	end
	local rank = {}
	for index, key in MapsConfig.Order or {} do
		rank[key] = index
	end
	for index, card in cards do
		(card :: any)._order = index
	end
	table.sort(cards, function(a: any, b: any)
		local ra, rb = rank[a.map] or math.huge, rank[b.map] or math.huge
		if ra ~= rb then
			return ra < rb
		end
		return a._order < b._order
	end)
	return cards
end

function MapPicker.new(playerGui: PlayerGui)
	-- wide enough for one card per training map (28 px apart, 20 px margins)
	local count = #trainingMaps()
	local holderWidth = math.max(980, count * CARD_W + (count - 1) * 28 + 40)
	local screen = make("ScreenGui", {
		Name = "MapPicker",
		ResetOnSpawn = false,
		IgnoreGuiInset = true,
		DisplayOrder = 120,
		Enabled = false,
		ZIndexBehavior = Enum.ZIndexBehavior.Sibling,
	}, playerGui)
	local shade = make("TextButton", {
		Name = "Shade",
		Text = "",
		AutoButtonColor = false,
		Size = UDim2.fromScale(1, 1),
		BackgroundColor3 = INK,
		BackgroundTransparency = 0.2,
		BorderSizePixel = 0,
	}, screen)
	local holder = make("Frame", {
		Name = "Holder",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromOffset(holderWidth, 640),
		BackgroundTransparency = 1,
	}, screen)
	local scale = make("UIScale", { Scale = 1 }, holder)

	label(holder, "TRAINING MODE", Enum.Font.Code, 14, AMBER, UDim2.fromOffset(10, 0), UDim2.fromOffset(400, 18))
	label(holder, "CHOOSE A MAP", Enum.Font.SciFi, 40, TEXT, UDim2.fromOffset(8, 20), UDim2.fromOffset(600, 46))
	label(holder, "Practise on any map in the game: weapons on pedestals, dummies, and damage and healing zones.",
		Enum.Font.Jura, 16, MUTED, UDim2.fromOffset(10, 70), UDim2.fromOffset(760, 22))
	local back = make("TextButton", {
		Name = "Back",
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.new(1, -10, 0, 22),
		Size = UDim2.fromOffset(150, 40),
		BackgroundColor3 = PANEL,
		BorderSizePixel = 0,
		Font = Enum.Font.SciFi,
		Text = "BACK  ·  ESC",
		TextSize = 16,
		TextColor3 = MUTED,
		AutoButtonColor = true,
	}, holder)
	corner(back, 6)
	make("UIStroke", { Color = LINE, Thickness = 1, ApplyStrokeMode = Enum.ApplyStrokeMode.Border }, back)

	local row = make("Frame", {
		Name = "Cards",
		Position = UDim2.fromOffset(0, 120),
		Size = UDim2.new(1, 0, 0, CARD_H + 20),
		BackgroundTransparency = 1,
	}, holder)
	make("UIListLayout", {
		FillDirection = Enum.FillDirection.Horizontal,
		HorizontalAlignment = Enum.HorizontalAlignment.Center,
		Padding = UDim.new(0, 28),
		SortOrder = Enum.SortOrder.LayoutOrder,
	}, row)

	local self = setmetatable({
		_screen = screen,
		_holder = holder,
		_scale = scale,
		_row = row,
		_buttons = {} :: { GuiButton },
		_onPick = nil :: ((string) -> ())?,
		_open = false,
	}, MapPicker)

	for index, card in trainingMaps() do
		self:_card(index, card)
	end
	back.Activated:Connect(function()
		self:Close()
	end)
	shade.Activated:Connect(function()
		self:Close()
	end)
	local function fit()
		local camera = Workspace.CurrentCamera
		local height = if camera then camera.ViewportSize.Y else DESIGN_HEIGHT
		local width = if camera then camera.ViewportSize.X else 1600
		scale.Scale = math.clamp(math.min(height / DESIGN_HEIGHT, width / (holderWidth + 100)), 0.5, 1.5)
	end
	fit()
	if Workspace.CurrentCamera then
		Workspace.CurrentCamera:GetPropertyChangedSignal("ViewportSize"):Connect(fit)
	end
	return self
end

function MapPicker:_card(index: number, entry: Card)
	local key = entry.key
	local info: any = MapsConfig.Maps[entry.map] or { name = string.upper(entry.map) }
	local variant = entry.key ~= entry.map
	if variant then
		-- a variant card: the map's own card with the entry's mode and text
		info = table.clone(info)
		info.mode = entry.label or info.mode
		info.description = entry.description or info.description
	end
	local accent: Color3 = if variant then AMBER else info.accent or AMBER
	local card = make("TextButton", {
		Name = key,
		LayoutOrder = index,
		Size = UDim2.fromOffset(CARD_W, CARD_H),
		BackgroundColor3 = PANEL,
		BorderSizePixel = 0,
		AutoButtonColor = false,
		Text = "",
		Selectable = true,
	}, self._row)
	corner(card, 10)
	local stroke = make("UIStroke", { Color = LINE, Thickness = 1, ApplyStrokeMode = Enum.ApplyStrokeMode.Border }, card)
	local cardScale = make("UIScale", { Scale = 1 }, card)

	-- art: schematic plan over a gradient in the map's accent
	local art = make("Frame", {
		Name = "Art",
		Position = UDim2.fromOffset(10, 10),
		Size = UDim2.new(1, -20, 0, ART_H),
		BackgroundColor3 = Color3.new(1, 1, 1),
		BorderSizePixel = 0,
		ClipsDescendants = true,
	}, card)
	corner(art, 8)
	make("UIGradient", {
		Color = ColorSequence.new(accent:Lerp(INK, 0.72), INK),
		Rotation = 90,
	}, art)
	local plan = make("Frame", {
		Name = "Plan",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.new(1, -40, 1, -36),
		BackgroundTransparency = 1,
	}, art)
	local draw = ART[entry.map] or genericArt
	draw(plan, accent)
	local tag = label(art, if info.timeOfDay == "night" then "NIGHT" elseif info.timeOfDay == "dusk" then "DUSK" else "DAY", Enum.Font.Code, 12, TEXT,
		UDim2.new(1, -74, 0, 10), UDim2.fromOffset(64, 20), { TextXAlignment = Enum.TextXAlignment.Center, TextYAlignment = Enum.TextYAlignment.Center, BackgroundTransparency = 0.3, BackgroundColor3 = INK })
	corner(tag, 4)

	label(card, info.district or "", Enum.Font.Code, 12, accent, UDim2.fromOffset(20, ART_H + 24), UDim2.new(1, -40, 0, 16))
	label(card, info.name or key, Enum.Font.SciFi, 30, TEXT, UDim2.fromOffset(18, ART_H + 40), UDim2.new(1, -36, 0, 36))
	label(card, info.description or "", Enum.Font.Jura, 15, MUTED, UDim2.fromOffset(20, ART_H + 80), UDim2.new(1, -40, 0, 62), { TextWrapped = true })
	local facts = {}
	if info.mode then
		table.insert(facts, info.mode)
	end
	table.insert(facts, "5 VS 5")
	if info.size then
		table.insert(facts, info.size .. " STUDS")
	end
	label(card, table.concat(facts, "  ·  "), Enum.Font.Code, 12, TEXT, UDim2.fromOffset(20, ART_H + 150), UDim2.new(1, -40, 0, 16))

	local go = make("Frame", {
		Name = "Go",
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, -16),
		Size = UDim2.new(1, -40, 0, 46),
		BackgroundColor3 = accent,
		BackgroundTransparency = 0.82,
		BorderSizePixel = 0,
	}, card)
	corner(go, 6)
	make("UIStroke", { Color = accent, Thickness = 1, ApplyStrokeMode = Enum.ApplyStrokeMode.Border }, go)
	local goText = label(go, "TRAIN HERE", Enum.Font.SciFi, 20, TEXT, UDim2.fromScale(0, 0), UDim2.fromScale(1, 1),
		{ TextXAlignment = Enum.TextXAlignment.Center, TextYAlignment = Enum.TextYAlignment.Center })

	local function focus(on: boolean)
		local info_ = TweenInfo.new(0.15, Enum.EasingStyle.Quad)
		TweenService:Create(cardScale, info_, { Scale = if on then 1.03 else 1 }):Play()
		TweenService:Create(go, info_, { BackgroundTransparency = if on then 0.35 else 0.82 }):Play()
		stroke.Color = if on then accent else LINE
		stroke.Thickness = if on then 2 else 1
		goText.TextColor3 = if on then INK else TEXT
	end
	card.MouseEnter:Connect(function()
		focus(true)
	end)
	card.MouseLeave:Connect(function()
		focus(false)
	end)
	card.SelectionGained:Connect(function()
		focus(true)
	end)
	card.SelectionLost:Connect(function()
		focus(false)
	end)
	card.Activated:Connect(function()
		local pick = self._onPick
		self:Close()
		if pick then
			pick(key)
		end
	end)
	table.insert(self._buttons, card)
end

function MapPicker:IsOpen(): boolean
	return self._open
end

-- Shows the picker; onPick(mapKey) runs when a map is chosen.
function MapPicker:Open(onPick: (string) -> ())
	self._onPick = onPick
	self._open = true
	self._screen.Enabled = true
	self._holder.Position = UDim2.new(0.5, 0, 0.5, 24)
	TweenService:Create(self._holder, TweenInfo.new(0.22, Enum.EasingStyle.Quad), { Position = UDim2.fromScale(0.5, 0.5) }):Play()
	ContextActionService:BindActionAtPriority(CLOSE_ACTION, function(_, state)
		if state == Enum.UserInputState.Begin then
			self:Close()
		end
		return Enum.ContextActionResult.Sink
	end, false, Enum.ContextActionPriority.High.Value, Enum.KeyCode.Escape, Enum.KeyCode.ButtonB)
	if GuiService:IsTenFootInterface() or GuiService.SelectedObject ~= nil then
		GuiService.SelectedObject = self._buttons[1]
	end
end

function MapPicker:Close()
	if not self._open then
		return
	end
	self._open = false
	self._onPick = nil
	self._screen.Enabled = false
	ContextActionService:UnbindAction(CLOSE_ACTION)
	if GuiService.SelectedObject and GuiService.SelectedObject:IsDescendantOf(self._screen) then
		GuiService.SelectedObject = nil
	end
end

return MapPicker
