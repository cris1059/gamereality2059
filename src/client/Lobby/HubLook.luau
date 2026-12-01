--!strict

-- The menus' night-rooftop look, shared by the hub, the title screen and
-- MORPHLAB so moving between them never changes the light: LobbyConfig.Look
-- (Lighting values, bloom, colour grade, a soft depth of field on the far
-- city) and LobbyConfig.Atmosphere (violet haze). Client-only; Restore puts
-- back exactly what was there before.

local Lighting = game:GetService("Lighting")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local LobbyConfig = require(root.Config.LobbyConfig)

local HubLook = {}
HubLook.__index = HubLook

export type DepthOverride = { FocusDistance: number?, InFocusRadius: number?, FarIntensity: number? }

-- Applies the look. `depth` overrides the depth of field (the title frames
-- its character from another distance).
function HubLook.apply(depth: DepthOverride?)
	local look = LobbyConfig.Look
	local savedLighting = {}
	for property, value in look.Lighting do
		savedLighting[property] = (Lighting :: any)[property];
		(Lighting :: any)[property] = value
	end
	local bloom = Instance.new("BloomEffect")
	bloom.Name = "HubBloom"
	bloom.Intensity, bloom.Size, bloom.Threshold = look.Bloom.Intensity, look.Bloom.Size, look.Bloom.Threshold
	local grade = Instance.new("ColorCorrectionEffect")
	grade.Name = "HubGrade"
	grade.Contrast, grade.Saturation, grade.Brightness, grade.TintColor = look.Grade.Contrast, look.Grade.Saturation, look.Grade.Brightness, look.Grade.Tint
	local field = Instance.new("DepthOfFieldEffect")
	field.Name = "HubDepth"
	field.FarIntensity = if depth and depth.FarIntensity then depth.FarIntensity else look.Depth.FarIntensity
	field.FocusDistance = if depth and depth.FocusDistance then depth.FocusDistance else look.Depth.FocusDistance
	field.InFocusRadius = if depth and depth.InFocusRadius then depth.InFocusRadius else look.Depth.InFocusRadius
	field.NearIntensity = look.Depth.NearIntensity
	local effects = { bloom, grade, field }
	for _, effect in effects do
		effect.Parent = Lighting
	end

	local settings = LobbyConfig.Atmosphere
	local atmosphere = Lighting:FindFirstChildOfClass("Atmosphere")
	local savedAtmosphere = nil
	local createdAtmosphere = nil
	if atmosphere then
		local values = {}
		for property in settings do
			values[property] = (atmosphere :: any)[property]
		end
		savedAtmosphere = { instance = atmosphere, values = values }
	else
		atmosphere = Instance.new("Atmosphere")
		atmosphere.Name = "HubAtmosphere"
		atmosphere.Parent = Lighting
		createdAtmosphere = atmosphere
	end
	for property, value in settings do
		(atmosphere :: any)[property] = value
	end

	return setmetatable({
		_savedLighting = savedLighting,
		_effects = effects,
		_atmosphere = atmosphere,
		_savedAtmosphere = savedAtmosphere,
		_createdAtmosphere = createdAtmosphere,
	}, HubLook)
end

-- The haze in use (the hub tints it with the selected mode).
function HubLook:GetAtmosphere(): Atmosphere?
	return self._atmosphere
end

function HubLook:Restore()
	for _, effect in self._effects do
		effect:Destroy()
	end
	table.clear(self._effects)
	for property, value in self._savedLighting do
		(Lighting :: any)[property] = value
	end
	table.clear(self._savedLighting)
	if self._createdAtmosphere then
		self._createdAtmosphere:Destroy()
		self._createdAtmosphere = nil
	end
	local saved = self._savedAtmosphere
	if saved and saved.instance.Parent then
		for property, value in saved.values do
			(saved.instance :: any)[property] = value
		end
	end
	self._savedAtmosphere = nil
	self._atmosphere = nil
end

return HubLook
