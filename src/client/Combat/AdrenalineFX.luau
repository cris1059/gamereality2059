--!strict

-- PULSO's screen, only for the player who injected (made on this client:
-- nothing replicates). InjectAnimation calls it on its sound marks
-- (AbilityConfig.Cue):
--   boost(endsAt)  colours saturate and the light rises a little, fading in,
--                  held, and fading out until the effect ends (os.clock time)
--   beat()         one heartbeat: the view squeezes in and flashes brighter
-- ShooterCamera adds fovOffset() to its field of view. A ColorCorrectionEffect
-- of its own in Lighting stacks with the map's grade without touching it.

local Lighting = game:GetService("Lighting")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local AbilityConfig = require(root.Config.AbilityConfig)
local AdrenalineScreen = require(root.Combat.AdrenalineScreen)

local AdrenalineFX = {}

local SCREEN = AbilityConfig.Abilities.adrenaline.screen
local GRADE_NAME = "Reality2059AdrenalineGrade"
-- Dying or respawning mid-effect: what is left fades this fast.
local CUT_SECONDS = 0.3

local grade: ColorCorrectionEffect? = nil
local connection: RBXScriptConnection? = nil
local boostStart: number? = nil
local boostEnd = 0
local beats: { number } = {}
local tracked: Model? = nil

local function beatLevel(now: number): number
	if not SCREEN then
		return 0
	end
	local level = 0
	for _, start in beats do
		level = math.max(level, AdrenalineScreen.beat(SCREEN, now - start))
	end
	return level
end

local function stop()
	if connection then
		connection:Disconnect()
		connection = nil
	end
	if grade then
		grade:Destroy()
		grade = nil
	end
	boostStart = nil
	table.clear(beats)
end

local function step()
	local screen = SCREEN
	if not screen then
		stop()
		return
	end
	local now = os.clock()
	local character = Players.LocalPlayer.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if character ~= tracked or not humanoid or humanoid.Health <= 0 then
		boostEnd = math.min(boostEnd, now + CUT_SECONDS)
		table.clear(beats)
	end
	for index = #beats, 1, -1 do
		if now - beats[index] >= screen.beatSeconds then
			table.remove(beats, index)
		end
	end
	local boost = if boostStart then AdrenalineScreen.boost(screen, now - boostStart, boostEnd - now) else 0
	local pulse = beatLevel(now)
	if boost <= 0 and #beats == 0 and (not boostStart or now >= boostEnd) then
		stop()
		return
	end
	if not grade or grade.Parent ~= Lighting then
		local effect = Instance.new("ColorCorrectionEffect")
		effect.Name = GRADE_NAME
		effect.Parent = Lighting
		grade = effect
	end
	local effect = grade :: ColorCorrectionEffect
	effect.Saturation = screen.saturation * boost
	effect.Brightness = screen.brightness * boost + screen.beatBrightness * pulse
	effect.Contrast = screen.contrast * boost + screen.beatContrast * pulse
end

local function run()
	tracked = Players.LocalPlayer.Character
	if not connection then
		connection = RunService.RenderStepped:Connect(step)
	end
end

-- Saturation and light from now until `endsAt` (os.clock()).
function AdrenalineFX.boost(endsAt: number)
	if not SCREEN then
		return
	end
	boostStart = os.clock()
	boostEnd = endsAt
	run()
end

-- One heartbeat, starting now.
function AdrenalineFX.beat()
	if not SCREEN then
		return
	end
	table.insert(beats, os.clock())
	run()
end

-- Degrees to add to the field of view this frame (negative: squeezed in).
function AdrenalineFX.fovOffset(): number
	if not SCREEN or #beats == 0 then
		return 0
	end
	return -SCREEN.beatFov * beatLevel(os.clock())
end

-- Drops it all at once (the shooter mode turned off).
function AdrenalineFX.reset()
	stop()
end

return AdrenalineFX
