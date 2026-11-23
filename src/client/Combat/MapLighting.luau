--!strict

-- Lighting of a multiplayer map: its day or night preset (MapsConfig) while
-- it is played, client-only, with the previous values restored afterwards.

local Lighting = game:GetService("Lighting")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local MapsConfig = require(root.Config.MapsConfig)

local MapLighting = {}
MapLighting.__index = MapLighting

function MapLighting.new()
	return setmetatable({
		_saved = nil :: { [string]: any }?,
		_savedAtmosphere = nil :: { [string]: any }?,
		_atmosphere = nil :: Atmosphere?,
		_createdAtmosphere = false,
		_bloom = nil :: BloomEffect?,
		_savedBloom = nil :: { [string]: any }?,
		_colorCorrection = nil :: ColorCorrectionEffect?,
	}, MapLighting)
end

-- mapName: a key of MapsConfig.Maps (unknown maps are lit as day).
function MapLighting:Apply(mapName: string)
	self:Restore()
	local info = MapsConfig.Maps[mapName]
	local key = if info then (info :: any).lighting or info.timeOfDay else "day"
	local preset: any = MapsConfig.Lighting[key] or MapsConfig.Lighting.day
	local saved = {}
	for property, value in preset.lighting do
		saved[property] = (Lighting :: any)[property]
		;(Lighting :: any)[property] = value
	end
	self._saved = saved
	local atmosphere = Lighting:FindFirstChildOfClass("Atmosphere")
	if not atmosphere then
		atmosphere = Instance.new("Atmosphere")
		atmosphere.Name = "MapAtmosphere"
		atmosphere.Parent = Lighting
		self._createdAtmosphere = true
	end
	local savedAtmosphere = {}
	for property, value in preset.atmosphere do
		savedAtmosphere[property] = (atmosphere :: any)[property]
		;(atmosphere :: any)[property] = value
	end
	self._atmosphere = atmosphere
	self._savedAtmosphere = savedAtmosphere
	if preset.bloom then
		local bloom = Lighting:FindFirstChildOfClass("BloomEffect")
		if bloom then
			local savedBloom = {}
			for property, value in preset.bloom do
				savedBloom[property] = (bloom :: any)[property]
				;(bloom :: any)[property] = value
			end
			self._bloom = bloom
			self._savedBloom = savedBloom
		end
	end
	if preset.colorCorrection then
		local correction = Instance.new("ColorCorrectionEffect")
		correction.Name = "MapColorCorrection"
		for property, value in preset.colorCorrection do
			(correction :: any)[property] = value
		end
		correction.Parent = Lighting
		self._colorCorrection = correction
	end
end

function MapLighting:Restore()
	for property, value in self._saved or {} do
		(Lighting :: any)[property] = value
	end
	self._saved = nil
	local atmosphere = self._atmosphere
	if atmosphere then
		if self._createdAtmosphere then
			atmosphere:Destroy()
		elseif atmosphere.Parent then
			for property, value in self._savedAtmosphere or {} do
				(atmosphere :: any)[property] = value
			end
		end
	end
	self._atmosphere = nil
	self._savedAtmosphere = nil
	self._createdAtmosphere = false
	local bloom = self._bloom
	if bloom and bloom.Parent then
		for property, value in self._savedBloom or {} do
			(bloom :: any)[property] = value
		end
	end
	self._bloom = nil
	self._savedBloom = nil
	if self._colorCorrection then
		self._colorCorrection:Destroy()
		self._colorCorrection = nil
	end
end

return MapLighting
