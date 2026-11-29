--!strict

-- PULSO's screen math (AbilityConfig.Screen), pure functions of time so the
-- server tests can check them; client/Combat/AdrenalineFX applies them.

local AdrenalineScreen = {}

type Screen = {
	fadeIn: number,
	fadeOut: number,
	beatSeconds: number,
	beatAttack: number,
}

local function smooth(x: number): number
	x = math.clamp(x, 0, 1)
	return x * x * (3 - 2 * x)
end

-- 0..1 of the held boost, `since` seconds after it started and `left`
-- seconds before the effect ends.
function AdrenalineScreen.boost(screen: Screen, since: number, left: number): number
	if since < 0 or left <= 0 then
		return 0
	end
	local fadeIn = if screen.fadeIn > 0 then since / screen.fadeIn else 1
	local fadeOut = if screen.fadeOut > 0 then left / screen.fadeOut else 1
	return smooth(math.min(fadeIn, fadeOut))
end

-- 0..1 of one heartbeat, `since` seconds after it: a quick rise, a longer
-- release, 0 outside it.
function AdrenalineScreen.beat(screen: Screen, since: number): number
	if since < 0 or since >= screen.beatSeconds then
		return 0
	end
	local x = since / screen.beatSeconds
	local attack = math.clamp(screen.beatAttack, 0.01, 0.99)
	if x < attack then
		return smooth(x / attack)
	end
	return smooth(1 - (x - attack) / (1 - attack))
end

return AdrenalineScreen
