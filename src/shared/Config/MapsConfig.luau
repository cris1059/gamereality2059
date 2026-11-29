--!strict

-- Multiplayer maps (models built from src/server/Maps) and their lighting.
-- Each map is lit as day or night; the preset applies while it is played.
-- The rest (mode, size, description, accent) is what the map picker of
-- MODO ENTRENAMIENTO shows (Lobby/MapPicker); Order is the picker's order.

local MapsConfig = {
	Maps = table.freeze({
		DistritoNexus = table.freeze({
			id = "nexus_grid",
			name = "NEXUS DISTRICT",
			timeOfDay = "day",
			mode = "TEAM DEATHMATCH",
			size = "280 × 340",
			district = "NEXUS · CENTRAL DISTRICT",
			description = "Three lanes: an open street with cars, a raised plaza in the middle and a covered colonnade.",
			accent = Color3.fromRGB(0, 229, 255),
		}),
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
	}),
	Order = table.freeze({ "PlazaDesvelo", "DistritoNexus" }),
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
