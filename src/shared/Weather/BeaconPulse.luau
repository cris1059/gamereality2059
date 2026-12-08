--!strict

-- Timing of the backdrop's red obstruction lights (client/Weather/Beacons):
-- pure math so it is the same on every client and testable on the server.

local BeaconPulse = {}

-- 0..1 from a name, stable across clients and sessions (no math.random).
function BeaconPulse.phase(name: string): number
	local hash = 5381
	for index = 1, #name do
		hash = (hash * 33 + string.byte(name, index)) % 2147483647
	end
	-- names differ in their last digits (FO070, FO071): spread them by the
	-- golden ratio so neighbours never flash together
	return ((hash % 997) * 0.6180339887) % 1
end

-- Brightness `t` seconds into a flash lasting `on` seconds: a quick rise,
-- a hold, a softer fall; 0 outside it.
function BeaconPulse.level(t: number, on: number): number
	if t < 0 or t >= on then
		return 0
	end
	local x = t / on
	if x < 0.2 then
		return x / 0.2
	elseif x < 0.55 then
		return 1
	end
	return 1 - (x - 0.55) / 0.45
end

-- Brightness of a lamp named `name` at server time `now` (seconds).
function BeaconPulse.at(now: number, name: string, period: number, on: number): number
	return BeaconPulse.level((now + BeaconPulse.phase(name) * period) % period, on)
end

return BeaconPulse
