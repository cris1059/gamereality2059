--!strict

-- Storm sound (client-only, classic Sound like the rest of the game):
-- * two 2D beds of heavy rain in the open and a muffled one from under a
--   roof, crossfaded by how covered the camera is;
-- * thunder from the strike's direction, after the delay the distance gives
--   it: a hissing crack when close, a low rolling rumble (duller with
--   distance) when far.
-- All of it plays through the "Clima" SoundGroup.

local ContentProvider = game:GetService("ContentProvider")
local SoundService = game:GetService("SoundService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")

local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local StormSchedule = require(root.Weather.StormSchedule)

local StormAudio = {}
StormAudio.__index = StormAudio

-- Thunder plays from this far along the strike's direction: close enough not
-- to roll off, far enough to pan.
local THUNDER_RADIUS = 70
local FADE_IN = 2.5
-- A thunder is cut after this long (some recordings carry ~50 s of rain that
-- would pile up under the rain beds), fading over THUNDER_FADE.
local THUNDER_SECONDS = 7
local THUNDER_FADE = 2.5

local function loop(id: string, group: SoundGroup, parent: Instance): Sound
	local sound = Instance.new("Sound")
	sound.SoundId = id
	sound.Looped = true
	sound.Volume = 0
	sound.SoundGroup = group
	sound.Parent = parent
	sound:Play()
	return sound
end

function StormAudio.new(preset: any, folder: Instance)
	local sounds = preset.sounds
	local group = Instance.new("SoundGroup")
	group.Name = "Clima"
	group.Volume = 1
	group.Parent = SoundService
	local beds = Instance.new("Folder")
	beds.Name = "LluviaSonido"
	beds.Parent = SoundService
	local outside = loop(sounds.rainOutside[1], group, beds)
	local water = loop(sounds.rainOnWater, group, beds)
	local covered = loop(sounds.rainCovered, group, beds)
	-- under a roof: the highs go, a little room comes in
	local muffle = Instance.new("EqualizerSoundEffect")
	muffle.LowGain = 3
	muffle.MidGain = -7
	muffle.HighGain = -22
	muffle.Parent = covered
	local room = Instance.new("ReverbSoundEffect")
	room.DecayTime = 1.1
	room.Density = 0.8
	room.WetLevel = -10
	room.DryLevel = 0
	room.Parent = covered
	-- thunder must be in memory before the first strike: a crack that loads
	-- late lands seconds after its flash
	task.spawn(function()
		local preload = {}
		for _, list in { sounds.cracks, sounds.rumbles } do
			for _, id in list do
				local probe = Instance.new("Sound")
				probe.SoundId = id
				table.insert(preload, probe)
			end
		end
		pcall(ContentProvider.PreloadAsync, ContentProvider, preload)
		for _, probe in preload do
			probe:Destroy()
		end
	end)
	return setmetatable({
		_sounds = sounds,
		_folder = folder,
		_group = group,
		_beds = beds,
		_outside = outside,
		_water = water,
		_covered = covered,
		_coveredLevel = 0,
		_started = os.clock(),
		_destroyed = false,
	}, StormAudio)
end

-- covered: whether the camera is under a roof; gust: 0..1.
function StormAudio:Update(dt: number, covered: boolean, gust: number)
	local sounds = self._sounds
	-- ~0.35 s to step in or out from under a roof
	local target = if covered then 1 else 0
	self._coveredLevel += (target - self._coveredLevel) * math.min(1, dt * 6)
	local open = 1 - self._coveredLevel
	local fadeIn = math.min(1, (os.clock() - self._started) / FADE_IN)
	local swell = 0.88 + 0.24 * gust
	self._outside.Volume = sounds.outsideVolume * open * swell * fadeIn
	self._water.Volume = sounds.waterVolume * open * fadeIn
	self._covered.Volume = sounds.coveredVolume * (0.25 + 0.75 * self._coveredLevel) * fadeIn
end

local function pick(list: { string }, seed: number): string
	return list[seed % #list + 1]
end

function StormAudio:_play(id: string, camera: Vector3, direction: Vector3, volume: number, speed: number, dull: number)
	local holder = Instance.new("Part")
	holder.Name = "Trueno"
	holder.Anchored = true
	holder.CanCollide = false
	holder.CanQuery = false
	holder.CanTouch = false
	holder.Transparency = 1
	holder.Size = Vector3.one
	holder.CFrame = CFrame.new(camera + direction * THUNDER_RADIUS + Vector3.new(0, 25, 0))
	local sound = Instance.new("Sound")
	sound.SoundId = id
	sound.Volume = volume
	sound.PlaybackSpeed = speed
	sound.RollOffMode = Enum.RollOffMode.InverseTapered
	sound.RollOffMinDistance = 400
	sound.RollOffMaxDistance = 4000
	sound.SoundGroup = self._group
	if dull > 0 then
		local eq = Instance.new("EqualizerSoundEffect")
		eq.LowGain = 2
		eq.MidGain = -dull * 0.4
		eq.HighGain = -dull
		eq.Parent = sound
	end
	sound.Parent = holder
	holder.Parent = self._folder
	sound.Ended:Once(function()
		holder:Destroy()
	end)
	task.delay(THUNDER_SECONDS, function()
		if holder.Parent then
			TweenService:Create(sound, TweenInfo.new(THUNDER_FADE, Enum.EasingStyle.Sine), { Volume = 0 }):Play()
			task.delay(THUNDER_FADE, function()
				holder:Destroy()
			end)
		end
	end)
	sound:Play()
end

-- distance: studs from the camera to the strike; at: where it landed.
function StormAudio:Thunder(strike: StormSchedule.Strike, distance: number, at: Vector3, camera: Vector3, crackDistance: number)
	if self._destroyed then
		return
	end
	local sounds = self._sounds
	local flat = Vector3.new(at.X - camera.X, 0, at.Z - camera.Z)
	local direction = if flat.Magnitude > 1 then flat.Unit else Vector3.xAxis
	local rng = Random.new(strike.seed + 17)
	if strike.kind == "bolt" and distance < crackDistance then
		-- close: the crack, then the roll of the same strike
		self:_play(pick(sounds.cracks, strike.seed), camera, direction, sounds.thunderVolume, 0.94 + rng:NextNumber() * 0.1, 0)
		task.delay(0.18 + rng:NextNumber() * 0.2, function()
			if not self._destroyed then
				self:_play(pick(sounds.rumbles, strike.seed // 7), camera, direction, sounds.thunderVolume * 0.75, 0.92, 2)
			end
		end)
		return
	end
	-- far: quieter, lower and duller with distance
	local far = math.clamp((distance - crackDistance) / 3500, 0, 1)
	local volume = sounds.thunderVolume * (0.95 - 0.55 * far) * (0.7 + 0.3 * strike.strength)
	local speed = 0.95 - 0.17 * far + (rng:NextNumber() - 0.5) * 0.06
	self:_play(pick(sounds.rumbles, strike.seed), camera, direction, volume, speed, 4 + 14 * far)
end

function StormAudio:Destroy()
	self._destroyed = true
	self._beds:Destroy()
	self._group:Destroy()
end

return StormAudio
