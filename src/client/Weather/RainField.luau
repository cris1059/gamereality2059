--!strict

-- Rain around the camera (client-only):
-- * drops fall in a grid of square cells that follows the camera (a little
--   ahead of it). Each cell's drops die on the highest surface under it
--   (roofs, the gallery, ledges), found once per world cell with raycasts
--   against the map's collision, so it never rains indoors;
-- * near the camera, splash crowns and ripples on the flat ground they land on;
-- * curtains of rain past the grid and low mist drifting with the wind.
-- MapWeather drives it; WeatherConfig.Presets.<name>.rain / .mist tune it.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local ShotPassThrough = require(root.Combat.ShotPassThrough)

local RainField = {}
RainField.__index = RainField

-- Ray samples in a cell (fractions of the cell from its centre): the highest
-- hit is where the cell's rain stops.
local SAMPLES = {
	Vector2.new(0, 0),
	Vector2.new(-0.3, -0.3),
	Vector2.new(0.3, -0.3),
	Vector2.new(-0.3, 0.3),
	Vector2.new(0.3, 0.3),
}
-- Raycasts per frame for cells never seen before (a full grid in ~3 frames).
local CELLS_PER_FRAME = 48
-- Rays start this far above the floor (over the lid of any map).
local RAY_TOP = 320
local RAY_BELOW = 80

type Cover = { top: number, flat: boolean, open: boolean }

local function invisiblePart(name: string, size: Vector3): Part
	local part = Instance.new("Part")
	part.Name = name
	part.Anchored = true
	part.CanCollide = false
	part.CanQuery = false
	part.CanTouch = false
	part.CastShadow = false
	part.Transparency = 1
	part.Size = size
	return part
end

local function fade(opacity: number, fadeIn: number, fadeOut: number): NumberSequence
	return NumberSequence.new({
		NumberSequenceKeypoint.new(0, 1),
		NumberSequenceKeypoint.new(fadeIn, opacity),
		NumberSequenceKeypoint.new(1 - fadeOut, opacity),
		NumberSequenceKeypoint.new(1, 1),
	})
end

local function size(range: NumberRange): NumberSequence
	local mid = (range.Min + range.Max) / 2
	return NumberSequence.new({
		NumberSequenceKeypoint.new(0, mid, (range.Max - range.Min) / 2),
		NumberSequenceKeypoint.new(1, mid, (range.Max - range.Min) / 2),
	})
end

-- quality: 0..1 (GraphicsConfig profile .weather). geometry: the map's
-- collision (Geometry folder); floorY: the play area's floor.
function RainField.new(preset: any, quality: number, folder: Instance, geometry: Instance, floorY: number)
	local rain = preset.rain
	local tier = if quality >= 0.95 then "high" elseif quality >= 0.65 then "medium" else "low"
	local self = setmetatable({
		_rain = rain,
		_mist = preset.mist,
		_textures = preset.textures,
		_quality = quality,
		_count = rain.grids[tier] :: number,
		_splashCount = if quality >= 0.65 then rain.splashCells :: number else 0,
		_floorY = floorY,
		_folder = Instance.new("Folder"),
		_params = RaycastParams.new(),
		_covers = {} :: { [Vector3]: Cover },
		_pending = {} :: { Vector3 },
		_queued = {} :: { [Vector3]: boolean },
		_cells = {} :: { { part: Part, emitter: ParticleEmitter, key: Vector3? } },
		_splashes = {} :: { { part: Part, ripplePart: Part, splash: ParticleEmitter, ripple: ParticleEmitter, key: Vector3? } },
		_sheets = {} :: { { part: Part, emitter: ParticleEmitter, angle: number } },
		_mistPart = nil :: Part?,
		_mistEmitter = nil :: ParticleEmitter?,
		_origin = nil :: Vector3?,
		_splashOrigin = nil :: Vector3?,
		_height = math.huge,
		_accel = Vector3.zero,
	}, RainField)
	self._folder.Name = "Lluvia"
	self._params.FilterType = Enum.RaycastFilterType.Include
	self._params.FilterDescendantsInstances = { geometry }
	self._params.RespectCanCollide = false
	-- the map's invisible lid collides (CanQuery is ignored then): rays use the
	-- shots' collision group, which passes through it
	ShotPassThrough.apply(self._params)
	self:_build()
	self._folder.Parent = folder
	return self
end

function RainField:_build()
	local rain = self._rain
	local textures = self._textures
	local cell = rain.cellSize
	for _ = 1, self._count * self._count do
		local part = invisiblePart("Celda", Vector3.new(cell, 0.2, cell))
		local emitter = Instance.new("ParticleEmitter")
		emitter.Name = "Gotas"
		emitter.Texture = textures.drop
		-- FacingCameraWorldUp keeps the streak upright on screen (VelocityParallel
		-- lays the image's X along the velocity: the drops would fall sideways)
		emitter.Orientation = Enum.ParticleOrientation.FacingCameraWorldUp
		emitter.EmissionDirection = Enum.NormalId.Bottom
		emitter.Shape = Enum.ParticleEmitterShape.Box
		emitter.ShapeStyle = Enum.ParticleEmitterShapeStyle.Volume
		emitter.Speed = NumberRange.new(rain.speed * 0.96, rain.speed * 1.06)
		emitter.SpreadAngle = Vector2.new(2, 2)
		emitter.Size = size(rain.dropLength)
		emitter.Transparency = fade(rain.transparency, 0.06, 0.04)
		emitter.Color = ColorSequence.new(rain.color)
		emitter.LightInfluence = 0.85
		emitter.LightEmission = rain.lightEmission or 0.12
		emitter.Brightness = 1
		emitter.Rate = 0
		emitter.Enabled = false
		emitter.Parent = part
		part.Parent = self._folder
		table.insert(self._cells, { part = part, emitter = emitter, key = nil })
	end
	for _ = 1, self._splashCount * self._splashCount do
		local part = invisiblePart("Suelo", Vector3.new(cell, 0.05, cell))
		local splash = Instance.new("ParticleEmitter")
		splash.Name = "Salpicadura"
		splash.Texture = textures.splash
		splash.FlipbookLayout = Enum.ParticleFlipbookLayout.Grid4x4
		splash.FlipbookMode = Enum.ParticleFlipbookMode.OneShot
		splash.Orientation = Enum.ParticleOrientation.FacingCameraWorldUp
		splash.EmissionDirection = Enum.NormalId.Top
		splash.Shape = Enum.ParticleEmitterShape.Box
		splash.ShapeStyle = Enum.ParticleEmitterShapeStyle.Volume
		splash.Speed = NumberRange.new(0)
		splash.Lifetime = NumberRange.new(0.3, 0.42)
		splash.Size = size(NumberRange.new(0.45, 0.8))
		splash.Transparency = NumberSequence.new(0.5)
		splash.Color = ColorSequence.new(rain.color)
		splash.LightInfluence = 0.9
		splash.LightEmission = 0.1
		splash.Rate = 0
		splash.Enabled = false
		splash.Parent = part
		-- flat rings: VelocityPerpendicular with an almost still upward
		-- velocity lays the particle on the ground
		local ripple = Instance.new("ParticleEmitter")
		ripple.Name = "Onda"
		ripple.Texture = textures.ripple
		ripple.Orientation = Enum.ParticleOrientation.VelocityPerpendicular
		ripple.EmissionDirection = Enum.NormalId.Top
		ripple.Shape = Enum.ParticleEmitterShape.Box
		ripple.ShapeStyle = Enum.ParticleEmitterShapeStyle.Volume
		ripple.Speed = NumberRange.new(0.01)
		ripple.Lifetime = NumberRange.new(0.55, 0.8)
		ripple.Size = NumberSequence.new({
			NumberSequenceKeypoint.new(0, 0.15),
			NumberSequenceKeypoint.new(1, 2.1, 0.5),
		})
		ripple.Transparency = NumberSequence.new({
			NumberSequenceKeypoint.new(0, 0.45),
			NumberSequenceKeypoint.new(1, 1),
		})
		ripple.Color = ColorSequence.new(rain.color)
		ripple.LightInfluence = 1
		ripple.Rate = 0
		ripple.Enabled = false
		local ripplePart = invisiblePart("Charco", Vector3.new(cell, 0.05, cell))
		ripple.Parent = ripplePart
		part.Parent = self._folder
		ripplePart.Parent = self._folder
		table.insert(self._splashes, { part = part, ripplePart = ripplePart, splash = splash, ripple = ripple, key = nil })
	end
	local sheets = math.max(4, math.floor(rain.sheets * math.max(0.5, self._quality) + 0.5))
	for index = 1, sheets do
		local part = invisiblePart("Cortina", Vector3.new(44, 1, 44))
		local emitter = Instance.new("ParticleEmitter")
		emitter.Name = "Cortina"
		emitter.Texture = textures.sheet
		emitter.Orientation = Enum.ParticleOrientation.FacingCameraWorldUp
		emitter.EmissionDirection = Enum.NormalId.Bottom
		emitter.Shape = Enum.ParticleEmitterShape.Box
		emitter.ShapeStyle = Enum.ParticleEmitterShapeStyle.Volume
		emitter.Speed = NumberRange.new(64, 74)
		emitter.Lifetime = NumberRange.new(1.2, 1.6)
		emitter.Size = size(NumberRange.new(44, 64))
		emitter.Transparency = fade(rain.sheetTransparency or 0.7, 0.25, 0.3)
		emitter.Color = ColorSequence.new(rain.color)
		emitter.LightInfluence = 1
		emitter.Rate = rain.sheetRate * math.max(0.5, self._quality)
		emitter.Parent = part
		part.Parent = self._folder
		table.insert(self._sheets, { part = part, emitter = emitter, angle = (index - 1) / sheets * 2 * math.pi })
	end
	local mist = self._mist
	local mistPart = invisiblePart("Niebla", Vector3.new(mist.radius * 2, 2, mist.radius * 2))
	local mistEmitter = Instance.new("ParticleEmitter")
	mistEmitter.Name = "Niebla"
	mistEmitter.Texture = textures.mist
	mistEmitter.Orientation = Enum.ParticleOrientation.FacingCamera
	mistEmitter.Shape = Enum.ParticleEmitterShape.Box
	mistEmitter.ShapeStyle = Enum.ParticleEmitterShapeStyle.Volume
	mistEmitter.Speed = NumberRange.new(0, 1.5)
	mistEmitter.Lifetime = mist.lifetime
	mistEmitter.Size = size(mist.size)
	mistEmitter.Rotation = NumberRange.new(0, 360)
	mistEmitter.RotSpeed = NumberRange.new(-5, 5)
	mistEmitter.Transparency = fade(mist.transparency, 0.3, 0.35)
	mistEmitter.Color = ColorSequence.new(mist.color)
	mistEmitter.LightInfluence = 1
	mistEmitter.Drag = 0.35
	mistEmitter.WindAffectsDrag = true
	mistEmitter.Rate = mist.rate * math.max(0.4, self._quality)
	mistEmitter.Parent = mistPart
	mistPart.Parent = self._folder
	self._mistPart = mistPart
	self._mistEmitter = mistEmitter
end

-- The highest surface under a world cell (cached: the map does not move).
-- Keys are Vector3 (x, 0, z) cell indices: vectors hash by value, Vector2 does not.
function RainField:_measure(key: Vector3): Cover
	local cell = self._rain.cellSize
	local top, low = -math.huge, math.huge
	local flat, hits = true, 0
	for _, sample in SAMPLES do
		local x = (key.X + sample.X) * cell
		local z = (key.Z + sample.Y) * cell
		local origin = Vector3.new(x, self._floorY + RAY_TOP, z)
		local result = workspace:Raycast(origin, Vector3.new(0, -(RAY_TOP + RAY_BELOW), 0), self._params)
		if result then
			hits += 1
			top = math.max(top, result.Position.Y)
			low = math.min(low, result.Position.Y)
			if result.Normal.Y < 0.9 then
				flat = false
			end
		end
	end
	if hits == 0 then
		return { top = self._floorY - RAY_BELOW, flat = false, open = false }
	end
	-- splashes and ripples only where the whole cell is one flat surface
	return { top = top, flat = flat and hits == #SAMPLES and top - low < 0.6, open = true }
end

function RainField:_cover(key: Vector3): Cover?
	local cover = self._covers[key]
	if cover == nil and not self._queued[key] then
		self._queued[key] = true
		table.insert(self._pending, key)
	end
	return cover
end

local function cellKey(position: Vector3, cell: number): Vector3
	return Vector3.new(math.floor(position.X / cell + 0.5), 0, math.floor(position.Z / cell + 0.5))
end

-- Point a drop cell at a world cell and set how long its drops fall.
function RainField:_fit(entry: { part: Part, emitter: ParticleEmitter, key: Vector3? }, key: Vector3, height: number, rate: number)
	local cell = self._rain.cellSize
	entry.key = key
	entry.part.CFrame = CFrame.new(key.X * cell, height, key.Z * cell)
	local cover = self:_cover(key)
	if not cover or cover.top >= height - 2 then
		-- unknown yet, or the camera is under a roof taller than the rain
		entry.emitter.Enabled = false
		return
	end
	local fall = (height - cover.top) / self._rain.speed
	entry.emitter.Lifetime = NumberRange.new(fall, fall)
	entry.emitter.Rate = rate
	entry.emitter.Enabled = true
end

function RainField:_fitSplash(entry: { part: Part, ripplePart: Part, splash: ParticleEmitter, ripple: ParticleEmitter, key: Vector3? }, key: Vector3)
	local cell = self._rain.cellSize
	local rain = self._rain
	entry.key = key
	local cover = self:_cover(key)
	if not cover or not cover.flat then
		entry.splash.Enabled = false
		entry.ripple.Enabled = false
		return
	end
	-- the flipbook's crown stands on a line 30 % below the particle's centre
	entry.part.CFrame = CFrame.new(key.X * cell, cover.top + 0.2, key.Z * cell)
	entry.ripplePart.CFrame = CFrame.new(key.X * cell, cover.top + 0.06, key.Z * cell)
	entry.ripple.Rate = rain.ripplesPerCell * self._quality
	entry.splash.Rate = rain.splashesPerCell * self._quality
	entry.splash.Enabled = true
	entry.ripple.Enabled = true
end

-- camera: the camera's CFrame; intensity: 0..1 of the full rain; wind:
-- sideways acceleration of the drops (studs/s²).
function RainField:Update(camera: CFrame, intensity: number, wind: Vector3)
	local rain = self._rain
	local cell = rain.cellSize
	local position = camera.Position
	-- measure a few new cells per frame
	local budget = CELLS_PER_FRAME
	local measured = false
	while budget > 0 and #self._pending > 0 do
		local key = table.remove(self._pending, 1) :: Vector3
		self._covers[key] = self:_measure(key)
		self._queued[key] = nil
		budget -= 1
		measured = true
	end
	-- the grid sits two cells ahead of where the camera looks
	local look = Vector3.new(camera.LookVector.X, 0, camera.LookVector.Z)
	local ahead = if look.Magnitude > 0.05 then look.Unit * cell * 2 else Vector3.zero
	local origin = cellKey(position + ahead, cell)
	local height = position.Y + rain.aboveCamera
	local rate = rain.dropsPerCell * self._quality * intensity
	local moved = origin ~= self._origin or math.abs(height - self._height) > 4
	if moved or measured then
		self._origin = origin
		if math.abs(height - self._height) > 4 then
			self._height = height
		end
		local half = (self._count - 1) / 2
		local index = 0
		for dz = -half, half do
			for dx = -half, half do
				index += 1
				self:_fit(self._cells[index], origin + Vector3.new(dx, 0, dz), self._height, rate)
			end
		end
	end
	local splashOrigin = cellKey(position + ahead * 0.5, cell)
	if self._splashCount > 0 and (splashOrigin ~= self._splashOrigin or measured) then
		self._splashOrigin = splashOrigin
		local half = (self._splashCount - 1) / 2
		local index = 0
		for dz = -half, half do
			for dx = -half, half do
				index += 1
				self:_fitSplash(self._splashes[index], splashOrigin + Vector3.new(dx, 0, dz))
			end
		end
	end
	-- wind: only when it changed enough to matter (property writes are not free)
	if (wind - self._accel).Magnitude > 0.75 then
		self._accel = wind
		for _, entry in self._cells do
			entry.emitter.Acceleration = wind
		end
		for _, sheet in self._sheets do
			sheet.emitter.Acceleration = wind * 0.6
		end
	end
	for _, sheet in self._sheets do
		local offset = Vector3.new(math.cos(sheet.angle), 0, math.sin(sheet.angle)) * rain.sheetRadius
		sheet.part.CFrame = CFrame.new(position + offset + Vector3.new(0, 34, 0))
	end
	local mistPart = self._mistPart
	if mistPart then
		mistPart.CFrame = CFrame.new(position.X, self._floorY + self._mist.height, position.Z)
	end
end

-- Lets the rain change strength (drops per cell) without moving the grid.
function RainField:SetIntensity(intensity: number)
	local rate = self._rain.dropsPerCell * self._quality * intensity
	for _, entry in self._cells do
		entry.emitter.Rate = rate
	end
end

-- Whether something of the map stands over a point (a roof, the gallery).
function RainField:Covered(position: Vector3): boolean
	return workspace:Raycast(position, Vector3.new(0, 140, 0), self._params) ~= nil
end

function RainField:Destroy()
	self._folder:Destroy()
	self._cells = {}
	self._splashes = {}
	self._sheets = {}
end

return RainField
