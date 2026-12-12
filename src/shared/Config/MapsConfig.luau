--!strict

-- Multiplayer maps (models built from src/server/Maps) and their lighting.
-- Each map's `timeOfDay` (day, dusk or night) is the picker's tag; its
-- `lighting` preset (or the timeOfDay one) applies while it is played.
-- The rest (mode, size, description, accent) is what the map picker of
-- MODO ENTRENAMIENTO shows (Lobby/MapPicker); Order is the picker's order.

local MapsConfig = {
	Maps = table.freeze({
		PlazaDesvelo = table.freeze({
			id = "plaza_desvelo",
			name = "DESVELO PLAZA",
			timeOfDay = "night",
			-- its own soft night (the generic "night" is purple and blooms a lot)
			lighting = "nocturno",
			mode = "ZONE CONTROL",
			size = "288 × 192",
			district = "NÁCAR-9 · NIGHT DISTRICT",
			description = "A shopping district wide awake in the small hours. Hold the old tram crossing between Prisma Street and the Cinema Passage.",
			accent = Color3.fromRGB(255, 111, 94),
			-- Props placed with every copy of the map (Maps/MapProps); position
			-- in studs from the centre of the play area's floor.
			-- TEST: the hack console on the plaza's compass, until the hack
			-- mode's rules say where its consoles go.
			props = table.freeze({
				table.freeze({ prop = "HackConsole", position = Vector3.new(0, 0, 0), facing = Vector3.new(0, 0, 1) }),
			}),
		}),
		-- ARCHIVED original (v9.1), replaced by AliviaderoDesborde on 2026-12-12:
		-- out of the rotation and the picker. Its built model stays in
		-- ServerStorage.Maps because the new one borrows its backdrop.
		ElAliviadero = table.freeze({
			id = "el_aliviadero",
			name = "EL ALIVIADERO",
			timeOfDay = "day",
			-- a heavy thunderstorm at the end of the day: thick fog that still
			-- lets you see across the yard (this preset), with rain, lightning
			-- and thunder (WeatherConfig.Presets.tormenta, client/Weather).
			-- "crepusculo" is the Blender scene's dry dusk (no storm).
			lighting = "tormenta",
			weather = "tormenta",
			mode = "ZONE CONTROL",
			size = "192 × 120",
			district = "COTA MUERTA · DRAINAGE WORKS",
			description = "A storm spillway under a thunderstorm. Take the valve in the middle: straight through the yard, over the north gallery or low along the drain.",
			accent = Color3.fromRGB(86, 222, 216),
			-- The hack console stands on the valve, in the middle of the capture
			-- ring (0.4: on top of its bolted plates), its front to the drain.
			props = table.freeze({
				table.freeze({ prop = "HackConsole", position = Vector3.new(0, 0.4, 0), facing = Vector3.new(0, 0, 1) }),
			}),
		}),
		-- THE El Aliviadero since 2026-12-12 (was the DESBORDE demo v2.2): more
		-- structures, height changes, double-jump shortcuts (CORREDOR) and deadly
		-- pits all over (ArenaRulesConfig, attributes set by Maps/AliviaderoDesborde).
		AliviaderoDesborde = table.freeze({
			id = "aliviadero_desborde",
			name = "EL ALIVIADERO",
			timeOfDay = "day",
			lighting = "tormenta",
			weather = "tormenta",
			mode = "ZONE CONTROL",
			size = "192 × 120",
			district = "COTA MUERTA · OVERFLOW",
			description = "A storm spillway flooding under a thunderstorm: open wells and sinkholes all over the yard, the gallery and the canal. Stairs for everyone; a CORREDOR double jumps the shortcuts.",
			accent = Color3.fromRGB(255, 172, 98),
			props = table.freeze({
				table.freeze({ prop = "HackConsole", position = Vector3.new(0, 0.4, 0), facing = Vector3.new(0, 0, 1) }),
			}),
		}),
		FrostZero = table.freeze({
			id = "frost_zero",
			name = "FROST//ZERO",
			timeOfDay = "dusk",
			-- late afternoon before nightfall at 78° N, the sun a few degrees
			-- over the horizon, in a light blizzard that veils the distance
			-- (WeatherConfig.Presets.ventisca). The Blender renders in
			-- assets-source/maps/FrostZero/planos show the earlier clear morning.
			lighting = "tarde_polar",
			weather = "ventisca",
			-- PROVISIONAL: its matches play the hack mode with map events
			-- (MapEventsConfig); the capture zone stays in the data.
			mode = "HACK (TEST)",
			size = "192 × 120",
			district = "GLACIUS STATION · POLAR DRILL SITE",
			description = "An open-air drilling station on the ice cap. Take the derrick in the middle: over the glacier shelf and its refinery, through the yards past HAB-3, or low along the crevasse.",
			accent = Color3.fromRGB(86, 222, 255),
			-- The hack console stands on the drill platform (0.5 m up), south
			-- of the drill, facing the crevasse exit.
			props = table.freeze({
				table.freeze({ prop = "HackConsole", position = Vector3.new(0, 1.786, 23.2), facing = Vector3.new(0, 0, 1) }),
			}),
		}),
		-- TEST rework of FROST//ZERO (2026-12-12; the original stays the default):
		-- deadly pits on the routes, a drill platform and a compressor hut to
		-- climb, double-jump shortcuts (CORREDOR), nobody leaves the map
		-- (ArenaRulesConfig, attributes set by Maps/FrostDeshielo).
		FrostDeshielo = table.freeze({
			id = "frost_deshielo",
			name = "FROST//ZERO · DESHIELO",
			timeOfDay = "dusk",
			lighting = "tarde_polar",
			weather = "ventisca",
			mode = "ZONE CONTROL · TEST",
			size = "192 × 120",
			district = "GLACIUS STATION · THAW",
			description = "TEST. The thaw opened the station: the derrick stands on an island ringed by a moat, crossed by four mechanical walkways; ice shafts in the yards, on the glacier and in the crevasse. Stairs for everyone; a CORREDOR double jumps the moat, the shortcuts and the lookouts.",
			accent = Color3.fromRGB(126, 210, 255),
			-- The hack console on the drill platform (0.5 m up), south of the
			-- drill, facing the crevasse exit: the same spot as FROST//ZERO.
			props = table.freeze({
				table.freeze({ prop = "HackConsole", position = Vector3.new(0, 1.786, 23.2), facing = Vector3.new(0, 0, 1) }),
			}),
		}),
	}),
	-- ElAliviadero (the original) is archived: out of the picker since 2026-12-12.
	-- FrostDeshielo is a TEST rework, last.
	Order = table.freeze({ "PlazaDesvelo", "AliviaderoDesborde", "FrostZero", "FrostDeshielo" }),
	-- Presets: lighting (Lighting properties), atmosphere, and optionally
	-- bloom (the existing BloomEffect, restored afterwards) and colorCorrection
	-- (a ColorCorrectionEffect added while the map is played).
	Lighting = table.freeze({
		nocturno = table.freeze({
			lighting = table.freeze({
				ClockTime = 0,
				Brightness = 1.1,
				Ambient = Color3.fromRGB(62, 64, 74),
				OutdoorAmbient = Color3.fromRGB(96, 100, 116),
				ExposureCompensation = 0,
				EnvironmentDiffuseScale = 0.25,
				EnvironmentSpecularScale = 0.25,
				GlobalShadows = true,
				FogStart = 0,
				FogEnd = 100000,
			}),
			atmosphere = table.freeze({
				Density = 0.24,
				Offset = 0.05,
				Color = Color3.fromRGB(78, 84, 104),
				Decay = Color3.fromRGB(26, 28, 40),
				Glare = 0,
				Haze = 0.4,
			}),
			bloom = table.freeze({ Intensity = 0.35, Size = 18, Threshold = 2.6 }),
			colorCorrection = table.freeze({ Saturation = -0.22, Contrast = 0.04, Brightness = -0.02 }),
		}),
		crepusculo = table.freeze({
			lighting = table.freeze({
				ClockTime = 17.85,
				Brightness = 2.05,
				Ambient = Color3.fromRGB(98, 100, 121),
				OutdoorAmbient = Color3.fromRGB(132, 132, 154),
				ExposureCompensation = 0,
				EnvironmentDiffuseScale = 0.42,
				EnvironmentSpecularScale = 0.4,
				GlobalShadows = true,
				FogStart = 0,
				FogEnd = 100000,
			}),
			atmosphere = table.freeze({
				Density = 0.26,
				Offset = 0.15,
				Color = Color3.fromRGB(199, 182, 170),
				Decay = Color3.fromRGB(96, 86, 104),
				Glare = 0.1,
				Haze = 0.8,
			}),
			bloom = table.freeze({ Intensity = 0.4, Size = 20, Threshold = 2.2 }),
		}),
		-- Thunderstorm at night: dense fog (Atmosphere Density 0.36, Haze 1.7)
		-- keeps the backdrop past the walls (dam, plants, hills within 600 m) as
		-- dark misty silhouettes with their lamps. By day (15.6) the sky lit
		-- that fog and the backdrop glowed bright blue; thinner fog showed the
		-- hills' bare low-poly shapes. Ambient and exposure keep the yard
		-- readable without a sun. Wet sheen (EnvironmentSpecularScale), cold
		-- and desaturated. The lightning lifts exposure, ambient and fog
		-- colour from these values.
		tormenta = table.freeze({
			lighting = table.freeze({
				ClockTime = 0,
				Brightness = 0.9,
				Ambient = Color3.fromRGB(110, 114, 126),
				OutdoorAmbient = Color3.fromRGB(160, 166, 180),
				ExposureCompensation = 0.85,
				-- low: the skybox (purple city night) must not tint the storm
				EnvironmentDiffuseScale = 0.3,
				EnvironmentSpecularScale = 0.75,
				GlobalShadows = true,
				FogStart = 0,
				FogEnd = 100000,
			}),
			atmosphere = table.freeze({
				Density = 0.36,
				Offset = 0,
				-- lighter fog (was 128,132,140 / 88,92,102): at this distance the
				-- hills are almost all fog, and the darker one cut them out as
				-- black shapes against the sky (2026-12-08)
				Color = Color3.fromRGB(176, 182, 194),
				Decay = Color3.fromRGB(140, 146, 160),
				Glare = 0,
				Haze = 1.7,
			}),
			bloom = table.freeze({ Intensity = 0.55, Size = 26, Threshold = 1.7 }),
			colorCorrection = table.freeze({
				Saturation = -0.32,
				Contrast = 0.1,
				Brightness = -0.02,
				TintColor = Color3.fromRGB(238, 241, 246),
			}),
		}),
		-- FROST//ZERO: late afternoon at 78° N, before nightfall. The sun sits
		-- about 6° over the horizon (17:18): warm light and long shadows, a
		-- blue-to-rose sky. A light blizzard: the cold grey-lilac haze keeps
		-- the yards clear and softens the far towers, the wind farm and the
		-- hills; the thick fog far away is SnowField's fog banks
		-- (WeatherConfig.ventisca): more Density hazed the middle distance.
		-- The warmth is in the sun only: a warm haze turned the whole map pink
		-- (tuned in Studio, 2026-12-08).
		tarde_polar = table.freeze({
			lighting = table.freeze({
				ClockTime = 17.3,
				GeographicLatitude = 78,
				Brightness = 1.8,
				Ambient = Color3.fromRGB(96, 98, 118),
				OutdoorAmbient = Color3.fromRGB(126, 128, 150),
				ColorShift_Top = Color3.fromRGB(255, 176, 120),
				ExposureCompensation = -0.05,
				EnvironmentDiffuseScale = 0.45,
				EnvironmentSpecularScale = 0.45,
				GlobalShadows = true,
				FogStart = 0,
				FogEnd = 100000,
			}),
			atmosphere = table.freeze({
				Density = 0.44,
				Offset = 0.12,
				Color = Color3.fromRGB(186, 190, 204),
				Decay = Color3.fromRGB(150, 140, 158),
				Glare = 0.35,
				Haze = 2.6,
			}),
			bloom = table.freeze({ Intensity = 0.45, Size = 22, Threshold = 1.9 }),
			colorCorrection = table.freeze({
				Saturation = -0.18,
				Contrast = 0.08,
				Brightness = -0.01,
				TintColor = Color3.fromRGB(255, 240, 230),
			}),
		}),
		day = table.freeze({
			lighting = table.freeze({
				ClockTime = 13.5,
				Brightness = 2.4,
				Ambient = Color3.fromRGB(88, 90, 100),
				OutdoorAmbient = Color3.fromRGB(128, 130, 140),
				ExposureCompensation = 0,
				EnvironmentDiffuseScale = 1,
				EnvironmentSpecularScale = 0.4,
				GlobalShadows = true,
				FogStart = 0,
				FogEnd = 100000,
			}),
			atmosphere = table.freeze({
				Density = 0.28,
				Offset = 0.2,
				Color = Color3.fromRGB(199, 205, 215),
				Decay = Color3.fromRGB(106, 112, 125),
				Glare = 0,
				Haze = 0.5,
			}),
		}),
		night = table.freeze({
			lighting = table.freeze({
				ClockTime = 0,
				Brightness = 1,
				Ambient = Color3.fromRGB(40, 32, 62),
				OutdoorAmbient = Color3.fromRGB(70, 58, 110),
				ExposureCompensation = 0.1,
				EnvironmentDiffuseScale = 0.5,
				EnvironmentSpecularScale = 0.2,
				GlobalShadows = true,
				FogStart = 0,
				FogEnd = 100000,
			}),
			atmosphere = table.freeze({
				Density = 0.3,
				Offset = 0.1,
				Color = Color3.fromRGB(110, 70, 160),
				Decay = Color3.fromRGB(40, 20, 70),
				Glare = 0.2,
				Haze = 1.2,
			}),
		}),
	}),
}

return table.freeze(MapsConfig)
