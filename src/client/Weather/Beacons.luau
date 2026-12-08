--!strict

-- Aviation obstruction lights of a map's backdrop (client-only): the meshes
-- whose name matches the preset's `beacons.pattern` pulse red, timed by the
-- server clock (shared/Weather/BeaconPulse) so every client sees the same
-- flash; each mesh (the lamps of one area) has its own phase. Local look
-- only: the server's parts keep their colour. MapWeather drives it.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local BeaconPulse = require(root.Weather.BeaconPulse)

local Beacons = {}
Beacons.__index = Beacons

export type Spec = { pattern: string, period: number, on: number, color: Color3, dark: Color3 }

function Beacons.new(spec: Spec, model: Instance)
	local lamps = {}
	for _, item in model:GetDescendants() do
		if item:IsA("BasePart") and string.match(item.Name, spec.pattern) then
			table.insert(lamps, { part = item, name = item.Name, original = item.Color, level = -1 })
		end
	end
	return setmetatable({ _spec = spec, _lamps = lamps }, Beacons)
end

function Beacons:Count(): number
	return #self._lamps
end

-- now: server time (Workspace:GetServerTimeNow()).
function Beacons:Update(now: number)
	local spec = self._spec
	for _, lamp in self._lamps do
		local level = BeaconPulse.at(now, lamp.name, spec.period, spec.on)
		-- write only visible steps (and the moment it goes dark)
		if math.abs(level - lamp.level) > 0.04 or (level == 0 and lamp.level ~= 0) then
			lamp.level = level
			lamp.part.Color = spec.dark:Lerp(spec.color, level)
		end
	end
end

-- Back to the map's own colour.
function Beacons:Destroy()
	for _, lamp in self._lamps do
		if lamp.part.Parent then
			lamp.part.Color = lamp.original
		end
	end
	self._lamps = {}
end

return Beacons
