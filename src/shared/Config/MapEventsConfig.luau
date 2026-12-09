--!strict

-- MAP EVENTS and the HACK mode (PROVISIONAL, a test only on FROST//ZERO).
-- A map listed in Maps plays its matches in hack mode (MatchService) and gets
-- a training card of its own (MatchConfig.Training.Maps, variant "hack").
-- Hack mode: both teams fight over the map's hack console (MapsConfig props);
-- holding F at it for HoldSeconds hacks it and wins. The round lasts
-- TimeLimitSeconds; if nobody has hacked the console by then, the map's
-- overtime event starts and stays until somebody does.
-- Events (server/Match/HackRound) run on the clock of the round: one starts
-- every `every` seconds and lasts `duration` (none starts once the round time
-- is over). The state goes to the clients as attributes of the map copy
-- (HackRound.Attributes); the weather (client/Weather) turns each event's
-- `storm` level into its visuals (WeatherConfig preset `.storm`), and
-- HUD/MapEventBanner announces it.

export type EventSpec = {
	id: string,
	label: string,
	hint: string,
	storm: number, -- 0..1: how hard the weather turns (WeatherConfig .storm)
	every: number?,
	duration: number?,
	warning: number?, -- seconds of notice before it starts
}

local MapEventsConfig = {
	Hack = table.freeze({
		-- TEST: a 5-minute round.
		TimeLimitSeconds = 5 * 60,
		-- holding the prompt this long hacks the console
		HoldSeconds = 7,
		MaxDistance = 8,
		-- training: the round starts over this long after a hack
		TrainingRestartSeconds = 8,
	}),
	Maps = table.freeze({
		FrostZero = table.freeze({
			mode = "hack",
			events = table.freeze({
				table.freeze({
					id = "super_ventisca",
					label = "SUPER VENTISCA",
					hint = "VISIBILITY DOWN  ·  HACK THE CONSOLE UNSEEN",
					storm = 0.75,
					every = 90,
					duration = 25,
					warning = 10,
				}) :: EventSpec,
			}),
			overtime = table.freeze({
				id = "ventisca_critica",
				label = "VENTISCA CRÍTICA",
				hint = "UNTIL THE CONSOLE IS HACKED",
				storm = 1,
			}) :: EventSpec,
		}),
	}),
}

-- The event spec with this id on a map, or nil.
function MapEventsConfig.find(mapName: string, id: string?): EventSpec?
	local info = (MapEventsConfig.Maps :: any)[mapName]
	if not info or not id or id == "" then
		return nil
	end
	for _, spec in info.events do
		if spec.id == id then
			return spec
		end
	end
	return if info.overtime and info.overtime.id == id then info.overtime else nil
end

-- ADMIN storm (server/Services/AdminService, panel VENTISCA): an admin plays
-- the map's first event on the copy they stand in. It lives in attributes of
-- its own, so the hack round's clock and events are left alone; while set it
-- wins over the round's event (weather and banner).
MapEventsConfig.AdminAttributes = table.freeze({
	Event = "AdminMapEvent", -- id of the admin's event ("" / nil = none)
	EndsAt = "AdminMapEventEndsAt", -- server time it ends
})

-- The event an admin plays on this map (its first one), or nil.
function MapEventsConfig.adminEvent(mapName: string): EventSpec?
	local info = (MapEventsConfig.Maps :: any)[mapName]
	if not info then
		return nil
	end
	return info.events[1] or info.overtime
end

-- What the copy plays now: the spec (or nil), the server time it ends (0:
-- until the console is hacked) and whether it is an admin's storm.
function MapEventsConfig.current(map: Instance, mapName: string): (EventSpec?, number, boolean)
	local adminId = map:GetAttribute(MapEventsConfig.AdminAttributes.Event)
	local admin = MapEventsConfig.find(mapName, if type(adminId) == "string" then adminId else nil)
	if admin then
		local endsAt = map:GetAttribute(MapEventsConfig.AdminAttributes.EndsAt)
		return admin, if type(endsAt) == "number" then endsAt else 0, true
	end
	local id = map:GetAttribute("MapEvent")
	local endsAt = map:GetAttribute("MapEventEndsAt")
	return MapEventsConfig.find(mapName, if type(id) == "string" then id else nil),
		if type(endsAt) == "number" then endsAt else 0,
		false
end

return table.freeze(MapEventsConfig)
