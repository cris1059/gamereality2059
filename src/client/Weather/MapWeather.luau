--!strict

-- Weather of a multiplayer map (client-only): the preset its MapsConfig entry
-- names in `weather` (WeatherConfig.Presets), from Start to Stop. Maps
-- without one get nothing. El Aliviadero: a thunderstorm in thick fog (the
-- fog itself is its lighting preset in MapsConfig); FROST//ZERO: a light
-- blizzard.
-- Each part plays only if its preset has it:
-- * RainField (`rain`): rain, splashes, curtains and mist around the camera;
--   or SnowField (`snow`): flakes, blown snow and veils in the wind;
-- * Lightning (`lightning`): bolts and flashes, the same on every client;
-- * StormAudio (`sounds`): rain beds and thunder.
-- It also darkens the sky (no sun, no stars, low clouds, no sun rays) and
-- sets the wind, all restored by Stop. FreeRoamController starts it after
-- the map's lighting and stops it before restoring that lighting.
-- MAP EVENTS (MapEventsConfig, PROVISIONAL hack mode): the map copy's
-- MapEvent attribute names an event whose storm level (0..1) eases the
-- weather towards the preset's `.storm` (thicker Atmosphere, close banks of
-- snow, more flakes, stronger wind and cloud); HUD/MapEventBanner announces it.

local Lighting = game:GetService("Lighting")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local MapsConfig = require(root.Config.MapsConfig)
local WeatherConfig = require(root.Config.WeatherConfig)
local MapEventsConfig = require(root.Config.MapEventsConfig)
local StormSchedule = require(root.Weather.StormSchedule)
local RainField = require(script.Parent.RainField)
local Lightning = require(script.Parent.Lightning)
local StormAudio = require(script.Parent.StormAudio)
local SnowField = require(script.Parent.SnowField)
local Beacons = require(script.Parent.Beacons)
local MapEventBanner = require(script.Parent.Parent.HUD.MapEventBanner)

local RENDER_STEP = "Reality2059Weather"
-- How often to look for the map copy until it has arrived.
local FIND_INTERVAL = 0.5

local MapWeather = {}
MapWeather.__index = MapWeather

function MapWeather.new()
	return setmetatable({
		_mapName = nil :: string?,
		_preset = nil :: any,
		_quality = 1,
		_folder = nil :: Folder?,
		_map = nil :: Model?,
		_center = Vector3.zero,
		_seed = 0,
		_rain = nil :: any,
		_lightning = nil :: any,
		_audio = nil :: any,
		_beacons = nil :: any,
		_saved = nil :: { [string]: any }?,
		_clouds = nil :: Clouds?,
		_nextFind = 0,
		_bound = false,
		-- MAP EVENTS
		_cloudsInUse = nil :: Clouds?,
		_stormLevel = 0, -- the level applied
		_stormEase = 0, -- the eased level (applied in 2 % steps)
		_stormBase = nil :: { [string]: any }?,
		_banner = nil :: any,
	}, MapWeather)
end

-- The weather preset a map plays (nil: none).
function MapWeather.PresetFor(mapName: string): any
	local info = (MapsConfig.Maps :: any)[mapName]
	local key = info and info.weather
	return if key then (WeatherConfig.Presets :: any)[key] else nil
end

-- The copy of the map being played: in Workspace.Matches (match or training
-- copy, "<Map>_...") or the workshop (Studio map test), the one nearest the
-- camera. Returns the model and its play area.
local function findCopy(mapName: string, near: Vector3): (Model?, BasePart?)
	local best, bestArea, bestDistance = nil, nil, math.huge
	for _, folderName in { "Matches", "MapWorkshop" } do
		local folder = Workspace:FindFirstChild(folderName)
		for _, model in if folder then folder:GetChildren() else {} do
			if model:IsA("Model") and (model.Name == mapName or string.sub(model.Name, 1, #mapName + 1) == mapName .. "_") then
				local bounds = model:FindFirstChild("Bounds")
				local area = bounds and bounds:FindFirstChild("PlayArea")
				if area and area:IsA("BasePart") then
					local distance = (area.Position - near).Magnitude
					if distance < bestDistance then
						best, bestArea, bestDistance = model, area, distance
					end
				end
			end
		end
	end
	return best, bestArea
end

-- quality: 0..1 (GraphicsConfig profile .weather).
function MapWeather:Start(mapName: string, quality: number?)
	self:Stop()
	local preset = MapWeather.PresetFor(mapName)
	if not preset then
		return
	end
	self._mapName = mapName
	self._preset = preset
	self._quality = quality or 1
	local folder = Instance.new("Folder")
	folder.Name = "ClimaLocal"
	folder.Parent = Workspace
	self._folder = folder
	self:_sky(preset)
	if preset.sounds then
		self._audio = StormAudio.new(preset, folder)
	end
	self._nextFind = 0
	-- after every camera writer (the rig, the shooter camera, the map intro at
	-- Last + 10): the rain must follow the camera of this very frame
	RunService:BindToRenderStep(RENDER_STEP, Enum.RenderPriority.Last.Value + 20, function(dt)
		self:_step(dt)
	end)
	self._bound = true
end

-- Darker sky, low clouds and wind; every value saved for Stop.
function MapWeather:_sky(preset: any)
	local saved: { [string]: any } = {}
	local sky = Lighting:FindFirstChildOfClass("Sky")
	if sky then
		saved.sky = sky
		saved.celestial = sky.CelestialBodiesShown
		saved.stars = sky.StarCount
		sky.CelestialBodiesShown = preset.sky.celestialBodies
		sky.StarCount = preset.sky.stars
	end
	local rays = Lighting:FindFirstChildOfClass("SunRaysEffect")
	if rays then
		saved.rays = rays
		saved.raysEnabled = rays.Enabled
		rays.Enabled = preset.sky.sunRays
	end
	saved.wind = Workspace.GlobalWind
	Workspace.GlobalWind = preset.wind.direction.Unit * preset.wind.globalWind
	local terrain = Workspace.Terrain
	local clouds = terrain:FindFirstChildOfClass("Clouds")
	if clouds then
		saved.clouds = clouds
		saved.cloudValues = { Cover = clouds.Cover, Density = clouds.Density, Color = clouds.Color, Enabled = clouds.Enabled }
	else
		clouds = Instance.new("Clouds")
		clouds.Name = "NubesTormenta"
		self._clouds = clouds
	end
	local made = clouds :: Clouds
	made.Cover = preset.sky.clouds.Cover
	made.Density = preset.sky.clouds.Density
	made.Color = preset.sky.clouds.Color
	made.Enabled = true
	made.Parent = terrain
	self._cloudsInUse = made
	self._saved = saved
end

function MapWeather:_restoreSky()
	local saved = self._saved
	if not saved then
		return
	end
	self._saved = nil
	local sky = saved.sky :: Sky?
	if sky and sky.Parent then
		sky.CelestialBodiesShown = saved.celestial
		sky.StarCount = saved.stars
	end
	local rays = saved.rays :: SunRaysEffect?
	if rays and rays.Parent then
		rays.Enabled = saved.raysEnabled
	end
	Workspace.GlobalWind = saved.wind
	local clouds = saved.clouds :: Clouds?
	if clouds and clouds.Parent then
		for property, value in saved.cloudValues do
			(clouds :: any)[property] = value
		end
	end
	if self._clouds then
		self._clouds:Destroy()
		self._clouds = nil
	end
end

-- Builds the rain and the lightning once the map copy is there.
function MapWeather:_attach(camera: Vector3): boolean
	local model, area = findCopy(self._mapName :: string, camera)
	if not model or not area then
		return false
	end
	local geometry = model:FindFirstChild("Geometry")
	if not geometry then
		return false
	end
	local floorY = area.Position.Y - area.Size.Y / 2
	self._map = model
	self._center = Vector3.new(area.Position.X, floorY, area.Position.Z)
	-- the copy's name: every client of this match or training room shares it
	self._seed = StormSchedule.seed(model.Name)
	local folder = self._folder :: Folder
	self._rain = if self._preset.snow
		then SnowField.new(self._preset, self._quality, folder, geometry, floorY)
		else RainField.new(self._preset, self._quality, folder, geometry, floorY)
	if self._stormLevel > 0 and self._rain.SetStorm then
		self._rain:SetStorm(self._stormLevel)
	end
	if self._preset.beacons then
		self._beacons = Beacons.new(self._preset.beacons, model)
	end
	if self._preset.lightning then
		local audio = self._audio
		local crack = self._preset.lightning.crackDistance
		self._lightning = Lightning.new(self._preset, folder, self._center, self._seed, self._quality, function(strike, distance, at)
			local camera = Workspace.CurrentCamera
			if audio and camera then
				audio:Thunder(strike, distance, at, camera.CFrame.Position, crack)
			end
		end)
	end
	return true
end

-- Sideways push of the wind on the drops, with gusts (and the gust level).
function MapWeather:_wind(now: number): (Vector3, number)
	local wind = self._preset.wind
	local gust = StormSchedule.gust(now, wind.gustPeriod, self._seed)
	local storm = self._preset.storm
	local boost = if storm then 1 + ((storm.gust or 1) - 1) * self._stormLevel else 1
	return wind.direction.Unit * (wind.base + wind.gust * gust) * boost, gust
end

-- MAP EVENTS: eases the storm level towards what the map copy's event asks.
function MapWeather:_stormStep(dt: number)
	local storm = self._preset.storm
	local map = self._map
	if not storm or not map then
		return
	end
	local spec = MapEventsConfig.current(map, self._mapName :: string)
	local target = if spec then spec.storm else 0
	local level = self._stormEase
	local step = dt / math.max(storm.fade or 4, 0.1)
	if level < target then
		level = math.min(target, level + step)
	elseif level > target then
		level = math.max(target, level - step)
	end
	self._stormEase = level
	-- Lighting and cloud writes are not free: in steps of 2 %, and the last one
	-- exactly on the target
	if level ~= self._stormLevel and (math.abs(level - self._stormLevel) >= 0.02 or level == target) then
		self:_applyStorm(level)
	end
end

-- The weather at storm level `level` (0: the calm values, saved when the
-- storm began, are put back).
function MapWeather:_applyStorm(level: number)
	self._stormLevel = level
	local storm = self._preset and self._preset.storm
	if self._rain and self._rain.SetStorm then
		self._rain:SetStorm(level)
	end
	if not storm then
		return
	end
	local atmosphere = Lighting:FindFirstChildOfClass("Atmosphere")
	local clouds = self._cloudsInUse
	if level > 0 and not self._stormBase then
		local base: { [string]: any } = { wind = Workspace.GlobalWind }
		if atmosphere and storm.atmosphere then
			base.atmosphere = {}
			for property in storm.atmosphere do
				base.atmosphere[property] = (atmosphere :: any)[property]
			end
			base.instance = atmosphere
		end
		if clouds and storm.clouds then
			base.clouds = {}
			for property in storm.clouds do
				base.clouds[property] = (clouds :: any)[property]
			end
		end
		if storm.lighting then
			base.lighting = {}
			for property in storm.lighting do
				base.lighting[property] = (Lighting :: any)[property]
			end
		end
		self._stormBase = base
	end
	local base = self._stormBase
	if not base then
		return
	end
	local function blend(target: any, from: { [string]: any }?, to: { [string]: any }?)
		if not target or not from or not to then
			return
		end
		for property, value in to do
			local start = from[property]
			if typeof(value) == "number" and typeof(start) == "number" then
				target[property] = start + (value - start) * level
			elseif typeof(value) == "Color3" and typeof(start) == "Color3" then
				target[property] = start:Lerp(value, level)
			end
		end
	end
	local instance = base.instance
	if instance and instance.Parent then
		blend(instance, base.atmosphere, storm.atmosphere)
	end
	if clouds and clouds.Parent then
		blend(clouds, base.clouds, storm.clouds)
	end
	blend(Lighting, base.lighting, storm.lighting)
	if storm.globalWind then
		local wind = self._preset.wind
		Workspace.GlobalWind = base.wind:Lerp(wind.direction.Unit * storm.globalWind, level)
	end
	if level == 0 then
		self._stormBase = nil
	end
end

-- Back to the calm weather at once (the map went away, or Stop).
function MapWeather:_resetStorm()
	self._stormEase = 0
	if self._stormLevel > 0 or self._stormBase then
		self:_applyStorm(0)
	end
end

-- The event banner, while the map copy runs a hack round or an admin's storm.
function MapWeather:_bannerStep(now: number)
	local map = self._map
	local admin = map and map:GetAttribute(MapEventsConfig.AdminAttributes.Event)
	if map and (map:GetAttribute("HackRound") == true or (type(admin) == "string" and admin ~= "")) then
		if not self._banner then
			self._banner = MapEventBanner.new()
		end
		self._banner:Update(map, self._mapName, now)
	elseif self._banner then
		self._banner:Update(nil, nil, now)
	end
end

function MapWeather:_step(dt: number)
	local camera = Workspace.CurrentCamera
	if not camera then
		return
	end
	local cframe = camera.CFrame
	local now = Workspace:GetServerTimeNow()
	if not self._rain then
		if os.clock() < self._nextFind then
			return
		end
		self._nextFind = os.clock() + FIND_INTERVAL
		if not self:_attach(cframe.Position) then
			return
		end
	end
	if self._map and not self._map.Parent then
		-- the copy went away (match over): wait for the next one
		self:_resetStorm()
		self:_detach()
		return
	end
	self:_stormStep(dt)
	self:_bannerStep(now)
	local push, gust = self:_wind(now)
	local storm = self._preset.storm
	local flakes = if storm then 1 + ((storm.flakes or 1) - 1) * self._stormLevel else 1
	self._rain:Update(cframe, flakes, push)
	if self._lightning then
		self._lightning:Update(now, cframe.Position)
	end
	if self._beacons then
		self._beacons:Update(now)
	end
	if self._audio then
		self._audio:Update(dt, self._rain:Covered(cframe.Position), gust)
	end
end

function MapWeather:_detach()
	if self._beacons then
		self._beacons:Destroy()
		self._beacons = nil
	end
	if self._lightning then
		self._lightning:Destroy()
		self._lightning = nil
	end
	if self._rain then
		self._rain:Destroy()
		self._rain = nil
	end
	if self._banner then
		self._banner:Update(nil, nil, 0)
	end
	self._map = nil
end

-- Graphics quality changed: rebuild the rain at the new scale.
function MapWeather:SetQuality(quality: number)
	if quality == self._quality then
		return
	end
	self._quality = quality
	if self._rain then
		self:_detach()
		self._nextFind = 0
	end
end

function MapWeather:IsActive(): boolean
	return self._preset ~= nil
end

function MapWeather:Stop()
	if self._bound then
		RunService:UnbindFromRenderStep(RENDER_STEP)
		self._bound = false
	end
	self:_resetStorm()
	self:_detach()
	if self._banner then
		self._banner:Destroy()
		self._banner = nil
	end
	if self._audio then
		self._audio:Destroy()
		self._audio = nil
	end
	self:_restoreSky()
	if self._folder then
		self._folder:Destroy()
		self._folder = nil
	end
	self._preset = nil
	self._mapName = nil
	self._cloudsInUse = nil
end

return MapWeather
