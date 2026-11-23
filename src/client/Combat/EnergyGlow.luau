--!strict

-- Energy weapons (Tool attribute "Energy", WeaponModels: the VK-7) glow with
-- their charge, for every character this client draws:
--   * the neon parts dim as the magazine empties, flicker when it is nearly
--     dry and go out at zero;
--   * on a reload they die out as the cell comes out, then light up again
--     progressively, stuttering like a tube starting, until fully lit when
--     the reload ends.
-- The charge is the Tool's "Ammo" attribute (the server's count) out of the
-- weapon's magazine (WeaponStats). ShooterAnimation calls update each frame.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local WeaponStats = require(ReplicatedStorage:WaitForChild("CyberpunkOnline").Combat.WeaponStats)

local EnergyGlow = {}

local OFF_BELOW = 0.04 -- light level under which a part stops glowing
local DARK = 0.07 -- share of its colour an unlit part keeps
local LOW = 0.25 -- charge share under which the light starts to flicker

type Base = { color: Color3, material: Enum.Material, transparency: number }

local bases: { [BasePart]: Base } = setmetatable({}, { __mode = "k" }) :: any
local lastLevel: { [Tool]: number } = setmetatable({}, { __mode = "k" }) :: any
local glowParts: { [Tool]: { BasePart } } = setmetatable({}, { __mode = "k" }) :: any

local function smooth(t: number, a: number, b: number): number
	local x = math.clamp((t - a) / (b - a), 0, 1)
	return x * x * (3 - 2 * x)
end

local function partsOf(tool: Tool): { BasePart }
	local cached = glowParts[tool]
	if cached then
		return cached
	end
	local list = {}
	for _, part in tool:GetDescendants() do
		if part:IsA("BasePart") and (part.Material == Enum.Material.Neon or string.find(part.Name, "Lente")) then
			bases[part] = { color = part.Color, material = part.Material, transparency = part.Transparency }
			table.insert(list, part)
		end
	end
	glowParts[tool] = list
	return list
end

function EnergyGlow.isEnergy(tool: Tool?): boolean
	return tool ~= nil and tool:GetAttribute("Energy") == true
end

-- `reloadT`: the character's reload progress (0..1, ReloadAnimation) or nil.
function EnergyGlow.update(tool: Tool, reloadT: number?, time: number)
	if not EnergyGlow.isEnergy(tool) then
		return
	end
	local magazine = math.max(WeaponStats.Get(tool).magazine, 1)
	local ammo = tool:GetAttribute("Ammo")
	local charge = if type(ammo) == "number" then math.clamp(ammo / magazine, 0, 1) else 1
	-- Lit share from the charge: a full cell glows fully, the last shots dimly.
	local level = if charge <= 0 then 0 else 0.25 + 0.75 * charge
	if charge > 0 and charge < LOW then
		-- Nearly dry: an unsteady, sputtering light.
		local sputter = math.noise(time * 9, tool:GetAttribute("PoseLength") or 0.5) * 0.5 + 0.5
		level *= 0.45 + 0.55 * sputter
	end
	if reloadT then
		-- The cell comes out: what is left dies away; then the new one lights
		-- the weapon up again, stuttering at first.
		local out = 1 - smooth(reloadT, 0.08, 0.28)
		local relit = smooth(reloadT, 0.35, 0.95)
		if relit > 0 and relit < 0.7 and math.noise(time * 23, 3.3) > 0.15 then
			relit *= 0.25
		end
		level = math.max(level * out, relit)
	end
	local previous = lastLevel[tool]
	if previous and math.abs(previous - level) < 0.01 then
		return
	end
	lastLevel[tool] = level
	for _, part in partsOf(tool) do
		local base = bases[part]
		if base and part.Parent then
			local lit = DARK + (1 - DARK) * level
			part.Color = Color3.new(base.color.R * lit, base.color.G * lit, base.color.B * lit)
			if base.material == Enum.Material.Neon then
				part.Material = if level < OFF_BELOW then Enum.Material.Glass else Enum.Material.Neon
			end
		end
	end
end

return EnergyGlow
