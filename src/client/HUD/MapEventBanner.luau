--!strict

-- MAP EVENTS banner (PROVISIONAL hack mode, MapEventsConfig): under the match
-- strip it announces the map's event (SUPER VENTISCA with its seconds left,
-- VENTISCA CRÍTICA until the hack), warns a few seconds before the next one,
-- and says who hacked the console. In training (no match strip) it also shows
-- the round's clock. Everything comes from the map copy's attributes
-- (server/Match/HackRound); MapWeather updates it every frame.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local MapEventsConfig = require(root.Config.MapEventsConfig)

local MapEventBanner = {}
MapEventBanner.__index = MapEventBanner

local PANEL = Color3.fromRGB(8, 10, 20)
local TEXT = Color3.fromRGB(236, 240, 255)
local MUTED = Color3.fromRGB(150, 158, 182)
local ICE = Color3.fromRGB(170, 228, 255)
local DANGER = Color3.fromRGB(255, 92, 92)
local AMBER = Color3.fromRGB(255, 190, 60)
local HACKED = Color3.fromRGB(70, 255, 140)

local function label(parent: Instance, name: string, font: Enum.Font, size: number, y: number, height: number): TextLabel
	local item = Instance.new("TextLabel")
	item.Name = name
	item.BackgroundTransparency = 1
	item.Position = UDim2.fromOffset(0, y)
	item.Size = UDim2.new(1, 0, 0, height)
	item.Font = font
	item.TextSize = size
	item.TextColor3 = TEXT
	item.TextStrokeTransparency = 0.55
	item.Text = ""
	item.Parent = parent
	return item
end

local function clock(seconds: number): string
	local left = math.max(0, math.ceil(seconds))
	return string.format("%d:%02d", left // 60, left % 60)
end

function MapEventBanner.new()
	local playerGui = Players.LocalPlayer:WaitForChild("PlayerGui")
	local screen = Instance.new("ScreenGui")
	screen.Name = "MapEventBanner"
	screen.ResetOnSpawn = false
	screen.IgnoreGuiInset = true
	screen.DisplayOrder = 90
	screen.Parent = playerGui
	local holder = Instance.new("Frame")
	holder.Name = "Banner"
	holder.AnchorPoint = Vector2.new(0.5, 0)
	holder.Position = UDim2.new(0.5, 0, 0, 104)
	holder.Size = UDim2.fromOffset(560, 92)
	holder.BackgroundTransparency = 1
	holder.Parent = screen
	local scale = Instance.new("UIScale")
	scale.Parent = holder
	local back = Instance.new("Frame")
	back.Name = "Back"
	back.AnchorPoint = Vector2.new(0.5, 0)
	back.Position = UDim2.new(0.5, 0, 0, 20)
	back.Size = UDim2.new(1, 0, 0, 62)
	back.BackgroundColor3 = PANEL
	back.BackgroundTransparency = 0.35
	back.BorderSizePixel = 0
	back.Parent = holder
	local round = Instance.new("UICorner")
	round.CornerRadius = UDim.new(0, 6)
	round.Parent = back
	local stroke = Instance.new("UIStroke")
	stroke.Thickness = 1
	stroke.Transparency = 0.3
	stroke.Parent = back
	local roundClock = label(holder, "Clock", Enum.Font.Code, 14, 0, 18)
	roundClock.TextColor3 = MUTED
	local title = label(back, "Title", Enum.Font.SciFi, 28, 4, 32)
	local hint = label(back, "Hint", Enum.Font.Code, 13, 38, 18)
	hint.TextColor3 = MUTED
	return setmetatable({
		_screen = screen,
		_holder = holder,
		_scale = scale,
		_back = back,
		_stroke = stroke,
		_clock = roundClock,
		_title = title,
		_hint = hint,
	}, MapEventBanner)
end

function MapEventBanner:_show(title: string, hint: string, color: Color3, pulse: boolean, now: number)
	self._back.Visible = true
	self._title.Text = title
	self._title.TextColor3 = color
	self._hint.Text = hint
	self._stroke.Color = color
	local glow = if pulse then 0.5 + 0.5 * math.sin(now * 5) else 1
	self._stroke.Transparency = 0.6 - 0.5 * glow
	self._back.BackgroundTransparency = if pulse then 0.25 + 0.15 * (1 - glow) else 0.35
end

-- map: the copy being played (nil hides it); mapName: its MapsConfig key.
function MapEventBanner:Update(map: Model?, mapName: string?, now: number)
	local info = mapName and (MapEventsConfig.Maps :: any)[mapName]
	local spec: MapEventsConfig.EventSpec?, eventEnds: number, admin: boolean = nil, 0, false
	if map and info then
		spec, eventEnds, admin = MapEventsConfig.current(map, mapName :: string)
	end
	if not map or not info or (map:GetAttribute("HackRound") ~= true and not admin) then
		self._screen.Enabled = false
		return
	end
	self._screen.Enabled = true
	local camera = workspace.CurrentCamera
	if camera then
		self._scale.Scale = math.clamp(camera.ViewportSize.Y / 960, 0.6, 1.4)
	end
	local endsAt = map:GetAttribute("HackEndsAt")
	local nextAt = map:GetAttribute("MapEventNextAt")
	local hackedBy = map:GetAttribute("HackedBy")

	-- the round's clock (training: there is no match strip)
	if map:GetAttribute("HackShowClock") == true and type(endsAt) == "number" and endsAt > 0 then
		local overtime = spec ~= nil and info.overtime ~= nil and spec.id == info.overtime.id
		self._clock.Text = if type(hackedBy) == "string" and hackedBy ~= "" then "HACK ROUND  ·  OVER"
			elseif overtime then "HACK ROUND  ·  OVERTIME"
			else "HACK ROUND  ·  " .. clock(endsAt - now)
		self._clock.Visible = true
	else
		self._clock.Visible = false
	end

	if type(hackedBy) == "string" and hackedBy ~= "" and not admin then
		self:_show("CONSOLE HACKED", "BY " .. string.upper(hackedBy), HACKED, false, now)
	elseif spec then
		local left = if eventEnds > 0 then "  ·  " .. clock(eventEnds - now) else ""
		local hint = if admin then "ADMIN" else spec.hint
		self:_show(spec.label, hint .. left, if spec.storm >= 1 then DANGER else ICE, true, now)
	else
		-- a warning a few seconds before the next event
		local upcoming = info.events[1]
		local warning = upcoming and upcoming.warning or 0
		if upcoming and type(nextAt) == "number" and nextAt > 0 and nextAt - now <= warning then
			self:_show(upcoming.label .. " IN " .. clock(nextAt - now), "GET READY TO HACK THE CONSOLE  ·  HOLD F", AMBER, false, now)
		else
			self._back.Visible = false
		end
	end
end

function MapEventBanner:Destroy()
	self._screen:Destroy()
end

return MapEventBanner
