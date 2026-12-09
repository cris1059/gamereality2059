--!strict

-- Snow around the camera (client-only), for open-air maps (FROST//ZERO's light
-- blizzard). Three layers, all drifting with Workspace.GlobalWind (drag) plus
-- the gusts MapWeather passes to Update:
-- * flakes, in a grid of square cells that follows the camera;
-- * wisps of blown snow low over the open cells (`snow.drift`);
-- * faint veils of snow past the near yards (`snow.veils`);
-- * thick fog banks only far away (`snow.banks`), locked to rings around the
--   camera so they never come near;
-- * in a map event's storm (SetStorm, WeatherConfig `.storm`), close banks
--   of blowing snow, more flakes and a stronger wind.
-- Each cell's flakes die on the highest surface they pass over: the cell's
-- own and those downwind as far as the wind can carry them (found once per
-- world cell with raycasts against the map's collision). So it never snows
-- indoors, even slantwise. Wisps only rise over cells with nothing taller
-- downwind, and live too short to reach a wall.
-- Same interface as RainField (MapWeather drives either one);
-- WeatherConfig.Presets.<name>.snow tunes it.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local ShotPassThrough = require(root.Combat.ShotPassThrough)

local SnowField = {}
SnowField.__index = SnowField

-- Where each cell is measured (fractions of the cell): the centre, four
-- inner points and the four edge midpoints.
local SAMPLES = {
	Vector2.new(0, 0),
	Vector2.new(-0.3, -0.3),
	Vector2.new(0.3, -0.3),
	Vector2.new(-0.3, 0.3),
	Vector2.new(0.3, 0.3),
	Vector2.new(-0.48, 0),
	Vector2.new(0.48, 0),
	Vector2.new(0, -0.48),
	Vector2.new(0, 0.48),
}
local CELLS_PER_FRAME = 24
local RAY_TOP = 320
local RAY_BELOW = 80
-- How strongly a flake follows the wind (ParticleEmitter.Drag, 1/s).
local DRAG = 1
local WISP_DRAG = 3
local VEIL_DRAG = 0.5

type Cell = { part: Part, emitter: ParticleEmitter, driftPart: Part?, drift: ParticleEmitter? }
type Veil = { part: Part, emitter: ParticleEmitter, angle: number, radius: number, rate: number? }

local function cellKey(position: Vector3, cell: number): Vector3
	return Vector3.new(math.floor(position.X / cell + 0.5), 0, math.floor(position.Z / cell + 0.5))
end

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

local function spread(range: NumberRange): NumberSequence
	local mid = (range.Min + range.Max) / 2
	local half = (range.Max - range.Min) / 2
	return NumberSequence.new({
		NumberSequenceKeypoint.new(0, mid, half),
		NumberSequenceKeypoint.new(1, mid, half),
	})
end

-- Fades in over `rise` and out over the last `fall` of the life.
local function fade(transparency: number, rise: number, fall: number): NumberSequence
	return NumberSequence.new({
		NumberSequenceKeypoint.new(0, 1),
		NumberSequenceKeypoint.new(rise, transparency),
		NumberSequenceKeypoint.new(1 - fall, transparency),
		NumberSequenceKeypoint.new(1, 1),
	})
end

function SnowField.new(preset: any, quality: number, folder: Instance, geometry: Instance, floorY: number)
	local snow = preset.snow
	local wind = preset.wind
	local tier = if quality >= 0.95 then "high" elseif quality >= 0.65 then "medium" else "low"
	local direction = Vector3.new(wind.direction.X, 0, wind.direction.Z)
	local self = setmetatable({
		_snow = snow,
		_textures = preset.textures,
		_quality = quality,
		_count = snow.grids[tier] :: number,
		_floorY = floorY,
		_wind = if direction.Magnitude > 1e-3 then direction.Unit else Vector3.zero,
		-- the fastest the wind carries anything sideways (studs/s); a storm
		-- raises it (SetStorm)
		_maxWind = wind.globalWind + wind.base + wind.gust,
		_calmWind = wind.globalWind + wind.base + wind.gust,
		_stormWind = if preset.storm
			then (preset.storm.globalWind or wind.globalWind) + (wind.base + wind.gust) * (preset.storm.gust or 1)
			else wind.globalWind + wind.base + wind.gust,
		-- MAP EVENTS: the preset's storm (WeatherConfig .storm) and its level
		_storm = preset.storm,
		_stormBanks = {} :: { Veil },
		_stormLevel = 0,
		_stormUntil = 0,
		_intensity = 1,
		_folder = Instance.new("Folder"),
		_params = RaycastParams.new(),
		_covers = {} :: { [Vector3]: number },
		_pending = {} :: { Vector3 },
		_queued = {} :: { [Vector3]: boolean },
		_cells = {} :: { Cell },
		_veils = {} :: { Veil },
		_banks = {} :: { Veil },
		_origin = nil :: Vector3?,
		_height = math.huge,
		_push = Vector3.zero,
		_seeded = false,
	}, SnowField)
	self._folder.Name = "Nieve"
	self._params.FilterType = Enum.RaycastFilterType.Include
	self._params.FilterDescendantsInstances = { geometry }
	self._params.RespectCanCollide = false
	ShotPassThrough.apply(self._params)
	self:_build()
	self._folder.Parent = folder
	return self
end

function SnowField:_build()
	local snow = self._snow
	local cell = snow.cellSize
	local drift = snow.drift
	for _ = 1, self._count * self._count do
		local part = invisiblePart("Celda", Vector3.new(cell, 0.2, cell))
		local emitter = Instance.new("ParticleEmitter")
		emitter.Name = "Copos"
		emitter.Texture = self._textures.flake
		emitter.Orientation = Enum.ParticleOrientation.FacingCamera
		emitter.EmissionDirection = Enum.NormalId.Bottom
		emitter.Shape = Enum.ParticleEmitterShape.Box
		emitter.ShapeStyle = Enum.ParticleEmitterShapeStyle.Volume
		emitter.Speed = NumberRange.new(snow.speed * 0.85, snow.speed * 1.15)
		emitter.SpreadAngle = Vector2.new(12, 12)
		-- drag pulls the flakes to the wind's velocity; this pull keeps them falling
		emitter.Drag = DRAG
		emitter.WindAffectsDrag = true
		emitter.Acceleration = Vector3.new(0, -snow.speed * DRAG, 0)
		emitter.Size = spread(snow.size)
		emitter.Rotation = NumberRange.new(0, 360)
		emitter.RotSpeed = NumberRange.new(-snow.spin, snow.spin)
		emitter.Transparency = fade(snow.transparency, 0.08, 0.06)
		emitter.Color = ColorSequence.new(snow.color)
		emitter.LightInfluence = 0.7
		emitter.LightEmission = 0.25
		emitter.Rate = 0
		emitter.Enabled = false
		emitter.Parent = part
		part.Parent = self._folder
		local entry: Cell = { part = part, emitter = emitter }
		if drift then
			local span = drift.height.Max - drift.height.Min
			local driftPart = invisiblePart("Ventisca", Vector3.new(cell, math.max(span, 0.2), cell))
			local wisp = Instance.new("ParticleEmitter")
			wisp.Name = "Ventisca"
			wisp.Texture = self._textures.wisp or self._textures.flake
			wisp.Orientation = Enum.ParticleOrientation.FacingCamera
			wisp.Shape = Enum.ParticleEmitterShape.Box
			wisp.ShapeStyle = Enum.ParticleEmitterShapeStyle.Volume
			wisp.Speed = NumberRange.new(0, 0.5)
			wisp.Drag = WISP_DRAG
			wisp.WindAffectsDrag = true
			wisp.Lifetime = drift.lifetime
			wisp.Size = spread(drift.size)
			-- wide and low: blown snow hugging the ground
			wisp.Squash = NumberSequence.new(-0.9)
			wisp.Rotation = NumberRange.new(-8, 8)
			wisp.Transparency = fade(drift.transparency, 0.3, 0.4)
			wisp.Color = ColorSequence.new(drift.color)
			wisp.LightInfluence = 1
			wisp.Rate = 0
			wisp.Enabled = false
			wisp.Parent = driftPart
			driftPart.Parent = self._folder
			entry.driftPart = driftPart
			entry.drift = wisp
		end
		table.insert(self._cells, entry)
	end
	local veils = snow.veils
	if veils then
		for index = 1, veils.count do
			local part = invisiblePart("Velo", Vector3.new(30, 10, 30))
			local emitter = Instance.new("ParticleEmitter")
			emitter.Name = "Velo"
			emitter.Texture = self._textures.wisp or self._textures.flake
			emitter.Orientation = Enum.ParticleOrientation.FacingCamera
			emitter.Shape = Enum.ParticleEmitterShape.Box
			emitter.ShapeStyle = Enum.ParticleEmitterShapeStyle.Volume
			emitter.Speed = NumberRange.new(0, 1)
			emitter.Drag = VEIL_DRAG
			emitter.WindAffectsDrag = true
			emitter.Lifetime = veils.lifetime
			emitter.Size = spread(veils.size)
			emitter.Rotation = NumberRange.new(0, 360)
			emitter.RotSpeed = NumberRange.new(-4, 4)
			emitter.Transparency = fade(veils.transparency, 0.3, 0.35)
			emitter.Color = ColorSequence.new(veils.color)
			emitter.LightInfluence = 1
			emitter.Rate = veils.rate * math.max(0.5, self._quality)
			emitter.Parent = part
			part.Parent = self._folder
			table.insert(self._veils, { part = part, emitter = emitter, angle = (index - 1) / veils.count * 2 * math.pi, radius = veils.radius })
		end
	end
	if snow.banks then
		self:_buildBanks(snow.banks, self._banks, 1)
	end
	-- the storm's close banks, idle (Rate 0) until SetStorm
	if self._storm and self._storm.banks then
		self:_buildBanks(self._storm.banks, self._stormBanks, 0)
	end
end

-- Rings of fog banks around the camera; `level` scales their rate.
function SnowField:_buildBanks(banks: any, list: { Veil }, level: number)
	local rate = banks.rate * math.max(0.5, self._quality)
	for ringIndex, ring in banks.rings do
		for index = 1, ring.count do
			local part = invisiblePart("Banco", Vector3.new(math.min(70, ring.size / 2), math.min(24, banks.height * 0.8), math.min(70, ring.size / 2)))
			local emitter = Instance.new("ParticleEmitter")
			emitter.Name = "Banco"
			emitter.Texture = self._textures.wisp or self._textures.flake
			emitter.Orientation = Enum.ParticleOrientation.FacingCamera
			emitter.Shape = Enum.ParticleEmitterShape.Box
			emitter.ShapeStyle = Enum.ParticleEmitterShapeStyle.Volume
			emitter.Speed = NumberRange.new(0, 1.5)
			-- they move with the ring, so they keep their distance while the camera runs
			emitter.LockedToPart = true
			emitter.Lifetime = banks.lifetime
			emitter.Size = NumberSequence.new(ring.size, ring.size * banks.shrink)
			emitter.Rotation = NumberRange.new(0, 360)
			emitter.RotSpeed = NumberRange.new(-2, 2)
			emitter.Transparency = fade(ring.transparency, 0.3, 0.3)
			emitter.Color = ColorSequence.new(banks.color)
			emitter.LightInfluence = 1
			emitter.Rate = rate * level
			emitter.Parent = part
			part.Parent = self._folder
			-- staggered rings, so the gaps of one are covered by the other
			local angle = (index - 1 + 0.5 * (ringIndex - 1)) / ring.count * 2 * math.pi
			table.insert(list, { part = part, emitter = emitter, angle = angle, radius = ring.radius, rate = rate })
		end
	end
end

-- The highest surface under a world cell (cached: the map does not move).
function SnowField:_measure(key: Vector3): number
	local cell = self._snow.cellSize
	local top = -math.huge
	for _, sample in SAMPLES do
		local origin = Vector3.new((key.X + sample.X) * cell, self._floorY + RAY_TOP, (key.Z + sample.Y) * cell)
		local result = workspace:Raycast(origin, Vector3.new(0, -(RAY_TOP + RAY_BELOW), 0), self._params)
		if result then
			top = math.max(top, result.Position.Y)
		end
	end
	return if top == -math.huge then self._floorY - RAY_BELOW else top
end

-- The highest surface from cell `key` to `reach` studs downwind (half a cell
-- more: a flake can start at the cell's far edge), or nil while some of
-- those cells are still to be measured (they are queued).
function SnowField:_topAlong(key: Vector3, reach: number): number?
	local cell = self._snow.cellSize
	local centre = Vector3.new(key.X * cell, 0, key.Z * cell)
	local top = -math.huge
	local missing = false
	local steps = math.ceil((reach + cell / 2) / (cell / 2))
	for step = 0, steps do
		local at = if step == 0 then key else cellKey(centre + self._wind * (step * cell / 2), cell)
		local measured = self._covers[at]
		if measured == nil then
			missing = true
			if not self._queued[at] then
				self._queued[at] = true
				table.insert(self._pending, at)
			end
		else
			top = math.max(top, measured)
		end
	end
	return if missing then nil else top
end

function SnowField:_fit(entry: Cell, key: Vector3, height: number, rate: number)
	local snow = self._snow
	local cell = snow.cellSize
	entry.part.CFrame = CFrame.new(key.X * cell, height, key.Z * cell)
	local own = self._covers[key]
	-- how far the wind can carry a flake falling from here to this cell's top
	local reach = if own then self._maxWind * math.max(height - own, 0) / (snow.speed * 0.85) else 0
	local top = self:_topAlong(key, reach)
	if own == nil or top == nil or top >= height - 2 then
		entry.emitter.Enabled = false
	else
		local fall = (height - top) / snow.speed
		entry.emitter.Lifetime = NumberRange.new(fall, fall)
		entry.emitter.Rate = rate
		entry.emitter.Enabled = true
	end
	local drift, driftPart = entry.drift, entry.driftPart
	if drift and driftPart then
		local spec = snow.drift
		-- wisps never reach a wall: nothing downwind may stand taller than them
		local wispReach = self._maxWind * spec.lifetime.Max + spec.size.Max / 2
		local ahead = if own then self:_topAlong(key, wispReach) else nil
		if own == nil or ahead == nil or ahead > own + spec.height.Min then
			drift.Enabled = false
		else
			driftPart.CFrame = CFrame.new(key.X * cell, own + (spec.height.Min + spec.height.Max) / 2, key.Z * cell)
			drift.Rate = spec.perCell * self._quality
			drift.Enabled = rate > 0
		end
	end
end

-- camera: the camera's CFrame; intensity: 0..1; wind: extra sideways push
-- of a gust (studs/s), on top of Workspace.GlobalWind.
function SnowField:Update(camera: CFrame, intensity: number, wind: Vector3)
	local snow = self._snow
	local cell = snow.cellSize
	local position = camera.Position
	local budget = CELLS_PER_FRAME
	local measured = false
	while budget > 0 and #self._pending > 0 do
		local key = table.remove(self._pending, 1) :: Vector3
		self._covers[key] = self:_measure(key)
		self._queued[key] = nil
		budget -= 1
		measured = true
	end
	local look = Vector3.new(camera.LookVector.X, 0, camera.LookVector.Z)
	local ahead = if look.Magnitude > 0.05 then look.Unit * cell else Vector3.zero
	-- upwind a little: the flakes blow across the grid towards the camera
	local origin = cellKey(position + ahead - self._wind * cell * 0.5, cell)
	local height = position.Y + snow.aboveCamera
	local moved = origin ~= self._origin or math.abs(height - self._height) > 4
	-- a storm rolling in or out changes the rate (and the reach of the wind)
	local stormed = math.abs(intensity - self._intensity) > 0.1 or (intensity ~= self._intensity and (intensity == 1 or self._intensity == 1))
	if stormed then
		self._intensity = intensity
	end
	if moved or measured or stormed then
		self._origin = origin
		if math.abs(height - self._height) > 4 then
			self._height = height
		end
		local rate = snow.flakesPerCell * self._quality * intensity
		local half = (self._count - 1) / 2
		local index = 0
		for dz = -half, half do
			for dx = -half, half do
				index += 1
				self:_fit(self._cells[index], origin + Vector3.new(dx, 0, dz), self._height, rate)
			end
		end
	end
	-- gusts: only when the push changed enough to matter (property writes are not free)
	local push = Vector3.new(wind.X, 0, wind.Z)
	if (push - self._push).Magnitude > 0.5 then
		self._push = push
		local fall = Vector3.new(0, -snow.speed * DRAG, 0)
		for _, entry in self._cells do
			entry.emitter.Acceleration = push * DRAG + fall
			if entry.drift then
				entry.drift.Acceleration = push * WISP_DRAG
			end
		end
		for _, veil in self._veils do
			veil.emitter.Acceleration = push * VEIL_DRAG
		end
	end
	local layers = { { self._veils, snow.veils }, { self._banks, snow.banks } }
	-- the storm's banks follow while they have snow in the air
	if self._storm and (self._stormLevel > 0 or os.clock() < self._stormUntil) then
		table.insert(layers, { self._stormBanks, self._storm.banks })
	end
	for _, list in layers do
		local spec = list[2]
		for _, veil in list[1] :: { Veil } do
			local offset = Vector3.new(math.cos(veil.angle), 0, math.sin(veil.angle)) * veil.radius
			veil.part.CFrame = CFrame.new(position.X + offset.X, self._floorY + spec.height, position.Z + offset.Z)
		end
	end
	if not self._seeded then
		-- the far fog is there from the first frame, not built up over seconds
		self._seeded = true
		for _, bank in self._banks do
			bank.emitter:Emit(8)
		end
	end
end

-- MAP EVENTS: storm level 0..1 (MapWeather eases it). The close banks blow
-- in proportion; the wind's reach for the flakes grows with it (MapWeather
-- passes the flake intensity and the stronger push to Update).
function SnowField:SetStorm(level: number)
	local storm = self._storm
	if not storm then
		return
	end
	level = math.clamp(level, 0, 1)
	if math.abs(level - self._stormLevel) < 0.02 and not (level == 0 and self._stormLevel ~= 0) then
		return
	end
	if level == 0 and storm.banks then
		-- the last banks fade out where they are carried, then stop following
		self._stormUntil = os.clock() + storm.banks.lifetime.Max
	end
	self._stormLevel = level
	self._maxWind = self._calmWind + (self._stormWind - self._calmWind) * level
	for _, bank in self._stormBanks do
		bank.emitter.Rate = (bank.rate or 0) * level
	end
end

-- Whether something of the map stands over a point (a roof).
function SnowField:Covered(position: Vector3): boolean
	return workspace:Raycast(position, Vector3.new(0, 140, 0), self._params) ~= nil
end

function SnowField:Destroy()
	self._folder:Destroy()
	self._cells = {}
	self._veils = {}
	self._banks = {}
	self._stormBanks = {}
end

return SnowField
