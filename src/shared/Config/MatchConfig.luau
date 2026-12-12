--!strict

-- Matches played on this server (MatchService): today the private rooms, so
-- several people can test the shooter together (Studio Team Test or a
-- published server) without teleports or a second place.

local MatchConfig = {
	-- Private rooms play their match on the room's own server.
	LocalPrivateMatches = true,
	-- Team deathmatch: first team to ScoreLimit eliminations, or the leader
	-- when the time runs out (a tie is a draw).
	ScoreLimit = 30,
	TimeLimitSeconds = 8 * 60,
	CountdownSeconds = 5,
	ResultsSeconds = 15,
	-- Zone control (maps whose Mode attribute is "control", e.g. Plaza
	-- Desvelo). The point starts neutral and both teams at 0 %. A team alone in
	-- the circle advances its capture (it first undoes a rival's partial
	-- capture); with both teams inside, capture and score pause; an empty
	-- point keeps its owner. The owner gains victory % while no rival stands
	-- on the point; first to ScoreLimit % wins (or the leader at time out).
	Control = table.freeze({
		CaptureSeconds = 8, -- one team alone, neutral -> owned
		ScoreSeconds = 100, -- seconds of holding for 0 -> 100 %
		ScoreLimit = 100,
	}),
	-- Maps in rotation (models in ServerStorage.Maps or Workspace.MapWorkshop).
	-- Missing maps are skipped (Plaza Desvelo exists once its GLBs are imported
	-- and Maps/PlazaDesvelo.Build() has run).
	-- El Aliviadero is AliviaderoDesborde since 2026-12-12 (the original is archived).
	Maps = table.freeze({ "PlazaDesvelo", "AliviaderoDesborde", "FrostZero", "FrostDeshielo" }), -- last: TEST
	-- Where match copies of a map are placed (one slot per running match),
	-- far past the city and the map workshop (z 2500). Slots are 7000 studs
	-- apart so each map's backdrop (El Aliviadero's hills reach 3036 studs
	-- from its centre) never shows another match.
	SlotOrigin = Vector3.new(0, 40, 14000),
	SlotSpacing = 7000,
	Teams = table.freeze({
		A = table.freeze({ name = "CYAN TEAM", color = Color3.fromRGB(0, 200, 255), brick = BrickColor.new("Cyan") }),
		B = table.freeze({ name = "MAGENTA TEAM", color = Color3.fromRGB(255, 60, 170), brick = BrickColor.new("Hot pink") }),
	}),
	-- Weapons every player starts with (Tool names in ServerStorage.Weapons);
	-- empty = a rifle and a pistol picked automatically. These two are built
	-- from code by Weapons/WeaponModels.
	StartingWeapons = table.freeze({ "R2059 Rifle VK-7", "R2059 Pistola Pm-8" }),
	-- MODO ENTRENAMIENTO (TrainingService): one shared practice copy of this
	-- map per server, with every weapon on pedestals and practice dummies.
	-- Its slots are negative, clear of the match slots (0, 1, ...).
	Training = table.freeze({
		-- Default map, and every map the training picker offers with the slot
		-- its shared practice copy uses (negative slots, west of the match
		-- slots and just as far apart). An entry with a `variant` is a card of
		-- its own (`key`, what the picker sends) on that map: "hack" plays the
		-- PROVISIONAL hack round there (MapEventsConfig), with its events.
		Map = "PlazaDesvelo",
		Slot = -2,
		Maps = table.freeze({
			table.freeze({ map = "PlazaDesvelo", slot = -2 }),
			-- El Aliviadero (AliviaderoDesborde since 2026-12-12) in the original's
			-- slot -3: free practice (double jump, the pits kill) and real matches
			-- of two modes on it for the squad.
			table.freeze({ map = "AliviaderoDesborde", slot = -3 }),
			table.freeze({ map = "FrostZero", slot = -4 }),
			-- FROST//ZERO · DESHIELO (TEST rework) in the free slot -6: free
			-- practice (double jump, the pits kill) and two modes for the squad.
			table.freeze({ map = "FrostDeshielo", slot = -6 }),
			table.freeze({
				key = "FrostDeshielo_Deathmatch", map = "FrostDeshielo", gameMode = "team_deathmatch",
				label = "DESHIELO · DUELO",
				description = "Duelo por Equipos en el rework de prueba: reaparición, doble salto y caída mortal a los pozos de hielo.",
			}),
			table.freeze({
				key = "FrostDeshielo_Control", map = "FrostDeshielo", gameMode = "fracture_control",
				label = "DESHIELO · CONTROL",
				description = "Domina la torre de perforación hasta el 100 %, con doble salto y pozos alrededor.",
			}),
			table.freeze({
				key = "AliviaderoDesborde_Deathmatch", map = "AliviaderoDesborde", gameMode = "team_deathmatch",
				label = "DUELO · PRÁCTICA",
				description = "Duelo por Equipos con reaparición, doble salto y caída mortal a los pozos.",
			}),
			table.freeze({
				key = "AliviaderoDesborde_Control", map = "AliviaderoDesborde", gameMode = "fracture_control",
				label = "CONTROL · PRÁCTICA",
				description = "Domina la válvula central hasta el 100 %, con doble salto.",
			}),
			table.freeze({
				key = "FrostZero_Hack", map = "FrostZero", slot = -5, variant = "hack",
				label = "HACK · TEST",
				description = "Provisional hack round: 5 min, a SUPER VENTISCA every 1:30 to hack the console unseen; at 5:00 the VENTISCA CRÍTICA stays until it is hacked.",
			}),
		}),
		Team = "A",
		-- Practice zones beside the spawns (offset from the map's floor centre,
		-- studs, unless the map has a PracticeZoneSpots part with the zone's
		-- name): standing in one takes perSecond health (negative heals).
		Zones = table.freeze({
			table.freeze({
				name = "ZonaDano", label = "DAMAGE ZONE", detail = "-20 HP / SEC  ·  CRITICAL TEST",
				offset = Vector3.new(-84, 0, 150), size = 14, perSecond = 20, color = Color3.fromRGB(255, 54, 94),
			}),
			table.freeze({
				name = "EstacionMedica", label = "MED STATION", detail = "+25 HP / SEC",
				offset = Vector3.new(84, 0, 150), size = 14, perSecond = -25, color = Color3.fromRGB(60, 255, 150),
			}),
		}),
	}),
}

return table.freeze(MatchConfig)
