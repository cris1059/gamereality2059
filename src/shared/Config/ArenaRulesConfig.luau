--!strict

-- Per-map arena rules (demo of El Aliviadero · DESBORDE, 2026-12-10). A map
-- turns them on with attributes on its model (set by its Build):
--   DoubleJump = true   a second jump in the air (client: Combat/DoubleJump),
--                       only for the classes listed below: it is an edge the
--                       maps offer (shortcuts), never the only way up
--   Hazards = true      its Hazards folder holds kill volumes (server:
--                       Match/HazardZones): falling into the spillway kills.
-- The numbers below are what the map geometry is designed around
-- (assets-source/maps/AliviaderoDesborde/LEEME.md). Measured in Play
-- (JumpPower 50, sprint 24, 2026-12-10): one jump lifts the root 2.04 m and
-- crosses 3.56 m; the double jump 3.90 m up (~4.1 at the apex) and 6.2-7.1 m
-- across. Every height and gap a double jump takes also has a way round on
-- foot (stairs, ramps, bridges).

return table.freeze({
	DoubleJump = table.freeze({
		attribute = "DoubleJump",
		-- the character's ClassId (AvatarService) that has it: CORREDOR
		classes = table.freeze({ "runner" }),
		velocityShare = 1.0, -- second jump speed / normal jump speed
		minAirTime = 0.12, -- seconds in the air before the second jump is allowed
		pressGap = 0.12, -- JumpRequest repeats while the key is held: a new press needs this gap
	}),
	Hazards = table.freeze({
		attribute = "Hazards",
		folder = "Hazards",
		checkHz = 15,
		creditWindow = 6, -- seconds: the last hit within this window gets the kill
	}),
})
