--!strict

-- Lightning (client-only): the strikes StormSchedule picks for this map
-- copy, the same on every client.
-- * bolts: a branching channel of glowing Beams from the cloud base down
--   behind the map's walls, flickering with each return stroke;
-- * every strike lights its patch of cloud (a soft glow where it flashes),
--   bolt or flash inside the clouds;
-- * and lights the scene: the exposure, the ambient light and the fog's
--   colour jump and fall back with the flash, through a ColorCorrection of
--   its own;
-- * onThunder(strike, distance, position) is called when its sound arrives
--   (StormSchedule.thunderDelay from the camera).
--
-- Thick fog would swallow a bolt 600+ studs away, so the bolt is drawn
-- scaled toward the camera (PROJECT_RADIUS): same direction and same size
-- on screen, as if painted on the sky. Only what stands above the map's
-- walls (HORIZON) is drawn, so it never comes in front of them and never
-- touches the yard. Everything it changes in Lighting is restored by Destroy.

local Lighting = game:GetService("Lighting")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local StormSchedule = require(root.Weather.StormSchedule)

type Strike = StormSchedule.Strike

-- what a beam is: the channel, its branches, the halo around the channel,
-- the lit cloud
type Kind = "main" | "branch" | "halo" | "glow"

type Active = {
	strike: Strike,
	model: Model?,
	beams: { { beam: Beam, kind: Kind } },
	ground: Vector3,
	thunderAt: number,
	thundered: boolean,
	ends: number,
}

-- the sky the bolts are painted on: this far from the camera (studs)
local PROJECT_RADIUS = 260
-- nothing drawn under this height over the floor (the map's walls top out at
-- the lid, 64)
local HORIZON = 66
-- the channel's width at PROJECT_RADIUS (studs) and its halo's
local CHANNEL_WIDTH = 3.2
local HALO_WIDTH = 15
-- half the size of the lit patch of cloud (bolt, cloud flash)
local GLOW_SIZE = { bolt = 62, sheet = 90 }

local Lightning = {}
Lightning.__index = Lightning

-- center: the map's floor centre; seed: StormSchedule.seed(map copy name).
function Lightning.new(preset: any, folder: Instance, center: Vector3, seed: number, quality: number, onThunder: (Strike, number, Vector3) -> ())
	local atmosphere = Lighting:FindFirstChildOfClass("Atmosphere")
	local correction = Instance.new("ColorCorrectionEffect")
	correction.Name = "StormFlash"
	correction.Parent = Lighting
	local self = setmetatable({
		_config = preset.lightning,
		_bolt = preset.textures.bolt,
		_glow = preset.textures.mist,
		_folder = folder,
		_center = center,
		_seed = seed,
		_quality = quality,
		_onThunder = onThunder,
		_active = {} :: { Active },
		_last = workspace:GetServerTimeNow(),
		_correction = correction,
		_atmosphere = atmosphere,
		-- what the flash lifts, as the map's lighting left it
		_base = {
			exposure = Lighting.ExposureCompensation,
			outdoor = Lighting.OutdoorAmbient,
			ambient = Lighting.Ambient,
			fog = if atmosphere then atmosphere.Color else Color3.new(),
			decay = if atmosphere then atmosphere.Decay else Color3.new(),
		},
		_level = 0,
	}, Lightning)
	return self
end

local function beam(a0: Attachment, a1: Attachment, texture: string, width: number, color: Color3, brightness: number): Beam
	local b = Instance.new("Beam")
	b.Attachment0 = a0
	b.Attachment1 = a1
	b.Texture = texture
	b.TextureMode = Enum.TextureMode.Stretch
	b.TextureLength = 1
	b.FaceCamera = true
	b.Segments = 1
	b.Width0 = width
	b.Width1 = width
	b.Color = ColorSequence.new(color)
	b.LightEmission = 1
	b.LightInfluence = 0
	b.Brightness = brightness
	b.Transparency = NumberSequence.new(1)
	return b
end

-- The bolt (if any) and the lit cloud, painted on the sky around `camera`.
function Lightning:_draw(strike: Strike, ground: Vector3, camera: Vector3): (Model, { { beam: Beam, kind: Kind } })
	local config = self._config
	local floorY = self._center.Y
	local cut = floorY + HORIZON
	local horizontal = Vector3.new(ground.X - camera.X, 0, ground.Z - camera.Z).Magnitude
	-- scale about the camera: keeps every direction, so the same picture
	local scale = math.min(1, PROJECT_RADIUS / math.max(horizontal, 1))
	local function project(at: Vector3): Vector3
		return camera + (at - camera) * scale
	end
	local model = Instance.new("Model")
	model.Name = "Rayo"
	local anchor = Instance.new("Part")
	anchor.Name = "Ancla"
	anchor.Anchored = true
	anchor.CanCollide = false
	anchor.CanQuery = false
	anchor.CanTouch = false
	anchor.CastShadow = false
	anchor.Transparency = 1
	anchor.Size = Vector3.one
	anchor.CFrame = CFrame.new(camera)
	anchor.Parent = model
	local points: { [Vector3]: Attachment } = {}
	local function point(at: Vector3): Attachment
		local existing = points[at]
		if existing then
			return existing
		end
		local attachment = Instance.new("Attachment")
		attachment.Position = at - camera
		attachment.Parent = anchor
		points[at] = attachment
		return attachment
	end
	local beams: { { beam: Beam, kind: Kind } } = {}
	local rng = Random.new(strike.seed)
	-- the channel leans: its top drifts up to a sixth of its height
	local drift = Vector3.new(rng:NextNumber() - 0.5, 0, rng:NextNumber() - 0.5) * strike.cloudBase * 0.35
	local top = ground + drift + Vector3.new(0, strike.cloudBase, 0)
	if strike.kind == "bolt" then
		local width = CHANNEL_WIDTH * math.min(horizontal, PROJECT_RADIUS) / PROJECT_RADIUS
		local detail = if strike.close and self._quality >= 0.65 then 6 else 5
		for _, segment in StormSchedule.bolt(strike.seed, top, ground, detail) do
			if segment.level == 2 and self._quality < 0.65 then
				continue
			end
			local a, b = project(segment.a), project(segment.b)
			-- hide what would stand in front of the walls: clip at the horizon
			if a.Y < cut and b.Y < cut then
				continue
			elseif a.Y < cut or b.Y < cut then
				local high, low = if a.Y >= cut then a else b, if a.Y >= cut then b else a
				local t = (high.Y - cut) / (high.Y - low.Y)
				local clipped = high:Lerp(low, t)
				if a.Y < cut then
					a = clipped
				else
					b = clipped
				end
			end
			local a0, a1 = point(a), point(b)
			local main = segment.level == 0
			local core = beam(a0, a1, self._bolt, width * segment.width, config.boltColor, if main then 14 else 8)
			core.Parent = anchor
			table.insert(beams, { beam = core, kind = if main then "main" else "branch" })
			if main then
				local halo = beam(a0, a1, self._bolt, HALO_WIDTH * width / CHANNEL_WIDTH, config.flashColor, 3)
				halo.Parent = anchor
				table.insert(beams, { beam = halo, kind = "halo" })
			end
		end
	end
	-- the patch of cloud the flash lights, kept above the walls
	local size = GLOW_SIZE[strike.kind] * (0.7 + 0.3 * strike.strength)
	local cloud = project(top)
	cloud = Vector3.new(cloud.X, math.max(cloud.Y, cut + size * 0.55), cloud.Z)
	local glow = beam(point(cloud - Vector3.new(0, size, 0)), point(cloud + Vector3.new(0, size, 0)), self._glow, size * 2.8, config.flashColor, 1.6)
	glow.Parent = anchor
	table.insert(beams, { beam = glow, kind = "glow" })
	model.Parent = self._folder
	return model, beams
end

function Lightning:_begin(strike: Strike, camera: Vector3)
	local ground = self._center + StormSchedule.offset(strike)
	local model, beams = self:_draw(strike, ground, camera)
	local distance = (Vector3.new(ground.X, camera.Y, ground.Z) - camera).Magnitude
	table.insert(self._active, {
		strike = strike,
		model = model,
		beams = beams,
		ground = ground,
		thunderAt = strike.time + StormSchedule.thunderDelay(distance, self._config.speedOfSound),
		thundered = false,
		ends = strike.time + StormSchedule.duration(strike),
	})
end

function Lightning:_apply(level: number)
	if math.abs(level - self._level) < 0.002 and not (level == 0 and self._level ~= 0) then
		return
	end
	self._level = level
	local flash = self._config.flash
	local base = self._base
	Lighting.ExposureCompensation = base.exposure + flash.exposure * level
	Lighting.OutdoorAmbient = base.outdoor:Lerp(flash.outdoorAmbient, level)
	Lighting.Ambient = base.ambient:Lerp(flash.outdoorAmbient, level * 0.45)
	local atmosphere = self._atmosphere
	if atmosphere and atmosphere.Parent then
		atmosphere.Color = base.fog:Lerp(flash.atmosphere, level)
		atmosphere.Decay = base.decay:Lerp(flash.atmosphere, level * 0.6)
	end
	local correction = self._correction
	correction.Brightness = flash.brightness * level
	correction.Contrast = 0.12 * level
	correction.TintColor = Color3.new(1, 1, 1):Lerp(self._config.flashColor, math.min(1, level * 1.4))
end

-- How visible each kind of beam is at a flash level (0..1).
local function visibility(kind: Kind, flash: number): number
	if kind == "main" then
		return math.min(1, flash * 1.8) -- keeps an afterglow
	elseif kind == "branch" then
		return math.clamp(flash * 2.2 - 0.5, 0, 1) -- only on the brightest strokes
	elseif kind == "halo" then
		return math.min(0.5, flash * 0.5)
	end
	return math.min(0.6, flash * 0.9) -- a soft lit patch, never a solid sprite
end

-- now: workspace:GetServerTimeNow(); camera: the camera's position.
function Lightning:Update(now: number, camera: Vector3)
	for _, strike in StormSchedule.strikesBetween(self._config, self._seed, self._last, now) do
		-- strikes replayed after a hitch are skipped (their moment has passed)
		if now - strike.time < 0.5 then
			self:_begin(strike, camera)
		end
	end
	self._last = now
	local level = 0
	for index = #self._active, 1, -1 do
		local active = self._active[index]
		local flash = StormSchedule.flash(active.strike, now - active.strike.time)
		level = math.max(level, flash)
		for _, entry in active.beams do
			entry.beam.Transparency = NumberSequence.new(1 - visibility(entry.kind, flash))
		end
		if not active.thundered and now >= active.thunderAt then
			active.thundered = true
			local distance = (Vector3.new(active.ground.X, camera.Y, active.ground.Z) - camera).Magnitude
			task.spawn(self._onThunder, active.strike, distance, active.ground)
		end
		if active.thundered and now > active.ends then
			if active.model then
				active.model:Destroy()
			end
			table.remove(self._active, index)
		end
	end
	self:_apply(level)
end

-- Strikes being drawn or waiting for their thunder (QA).
function Lightning:ActiveCount(): number
	return #self._active
end

function Lightning:Destroy()
	for _, active in self._active do
		if active.model then
			active.model:Destroy()
		end
	end
	self._active = {}
	self:_apply(0)
	self._correction:Destroy()
end

return Lightning
