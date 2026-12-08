--!strict

-- Light snowfall around the camera (client-only), for open-air maps (FROST//ZERO):
-- flakes fall slowly in a grid of square cells that follows the camera. Each
-- cell's flakes die on the highest surface under it (roofs, the glacier
-- shelf), found once per world cell with raycasts against the map's
-- collision, so it never snows indoors. The flakes drift with
-- Workspace.GlobalWind (drag), and a downward pull keeps their fall speed.
-- Sparse on purpose: atmosphere, never a screen of white in front of a sight.
-- Same interface as RainField (MapWeather drives either one);
-- WeatherConfig.Presets.<name>.snow tunes it.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local ShotPassThrough = require(root.Combat.ShotPassThrough)

local SnowField = {}
SnowField.__index = SnowField

local SAMPLES = {
	Vector2.new(0, 0),
	Vector2.new(-0.3, -0.3),
	Vector2.new(0.3, -0.3),
	Vector2.new(-0.3, 0.3),
	Vector2.new(0.3, 0.3),
}
local CELLS_PER_FRAME = 32
local RAY_TOP = 320
local RAY_BELOW = 80
-- How strongly a flake follows the wind (ParticleEmitter.Drag, 1/s).
local DRAG = 1

local function cellKey(position: Vector3, cell: number): Vector3
	return Vector3.new(math.floor(position.X / cell + 0.5), 0, math.floor(position.Z / cell + 0.5))
end

function SnowField.new(preset: any, quality: number, folder: Instance, geometry: Instance, floorY: number)
	local snow = preset.snow
	local tier = if quality >= 0.95 then "high" elseif quality >= 0.65 then "medium" else "low"
	local self = setmetatable({
		_snow = snow,
		_texture = preset.textures.flake :: string,
		_quality = quality,
		_count = snow.grids[tier] :: number,
		_floorY = floorY,
		_folder = Instance.new("Folder"),
		_params = RaycastParams.new(),
		_covers = {} :: { [Vector3]: number },
		_pending = {} :: { Vector3 },
		_queued = {} :: { [Vector3]: boolean },
		_cells = {} :: { { part: Part, emitter: ParticleEmitter } },
		_origin = nil :: Vector3?,
		_height = math.huge,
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
	local mid = (snow.size.Min + snow.size.Max) / 2
	for _ = 1, self._count * self._count do
		local part = Instance.new("Part")
		part.Name = "Celda"
		part.Anchored = true
		part.CanCollide = false
		part.CanQuery = false
		part.CanTouch = false
		part.CastShadow = false
		part.Transparency = 1
		part.Size = Vector3.new(cell, 0.2, cell)
		local emitter = Instance.new("ParticleEmitter")
		emitter.Name = "Copos"
		emitter.Texture = self._texture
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
		local spread = (snow.size.Max - snow.size.Min) / 2
		emitter.Size = NumberSequence.new({
			NumberSequenceKeypoint.new(0, mid, spread),
			NumberSequenceKeypoint.new(1, mid, spread),
		})
		emitter.Rotation = NumberRange.new(0, 360)
		emitter.RotSpeed = NumberRange.new(-snow.spin, snow.spin)
		emitter.Transparency = NumberSequence.new({
			NumberSequenceKeypoint.new(0, 1),
			NumberSequenceKeypoint.new(0.08, snow.transparency),
			NumberSequenceKeypoint.new(0.94, snow.transparency),
			NumberSequenceKeypoint.new(1, 1),
		})
		emitter.Color = ColorSequence.new(snow.color)
		emitter.LightInfluence = 0.7
		emitter.LightEmission = 0.25
		emitter.Rate = 0
		emitter.Enabled = false
		emitter.Parent = part
		part.Parent = self._folder
		table.insert(self._cells, { part = part, emitter = emitter })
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

function SnowField:_fit(entry: { part: Part, emitter: ParticleEmitter }, key: Vector3, height: number, rate: number)
	local cell = self._snow.cellSize
	entry.part.CFrame = CFrame.new(key.X * cell, height, key.Z * cell)
	local top = self._covers[key]
	if top == nil and not self._queued[key] then
		self._queued[key] = true
		table.insert(self._pending, key)
	end
	if top == nil or top >= height - 2 then
		entry.emitter.Enabled = false
		return
	end
	local fall = (height - top) / self._snow.speed
	entry.emitter.Lifetime = NumberRange.new(fall, fall)
	entry.emitter.Rate = rate
	entry.emitter.Enabled = true
end

-- camera: the camera's CFrame; intensity: 0..1; wind: unused (the flakes
-- follow Workspace.GlobalWind through their drag).
function SnowField:Update(camera: CFrame, intensity: number, _wind: Vector3)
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
	local origin = cellKey(position + ahead, cell)
	local height = position.Y + snow.aboveCamera
	local moved = origin ~= self._origin or math.abs(height - self._height) > 4
	if moved or measured then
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
end

-- Whether something of the map stands over a point (a roof).
function SnowField:Covered(position: Vector3): boolean
	return workspace:Raycast(position, Vector3.new(0, 140, 0), self._params) ~= nil
end

function SnowField:Destroy()
	self._folder:Destroy()
	self._cells = {}
end

return SnowField
