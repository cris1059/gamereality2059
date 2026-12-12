--!strict

-- Hand-placed map intros (client/Intro/MapIntro), per map key of MapsConfig.
-- A map listed here plays these shots instead of the procedural ones
-- (shared/Intro/MapIntroShots.build), which only suit open maps.
--   shots   dollies in map-local studs: relative to the centre of the play
--           area's floor (X east, Y up, Z south, like the map's data). They
--           are written for a player whose spawn is on the WEST side (-X) and
--           mirrored (X -> -X) for the east side.
--   reveal  last shot: an orbit round the player from their face to behind
--           them, kept off the walls by a ray (spawns can be indoors).
--   fov     cinema lenses (assets-source/CINEMATICAS.md): 44-48 on open maps
--           (about a 24 mm lens), 52-55 in Plaza Desvelo's narrow streets, where
--           a longer lens only shows a wall. Roblox's 70 is the gameplay look.
--           Narrowing a shot means pulling the camera back to keep its framing
--           (d = h / (2 tan(fov/2))); each one checked in Studio 2026-12-10.
--           The reveal keeps 60: it hands over to the gameplay camera.
-- The map keeps its own lighting (MapsConfig); the loading screen stays up
-- until the first shot's lights have loaded (FreeRoamController:PlayIntro).

export type ShotSpec = {
	name: string,
	duration: number,
	fov: number,
	from: Vector3,
	to: Vector3,
	lookFrom: Vector3,
	lookTo: Vector3,
}

export type RevealSpec = {
	duration: number,
	fov: number,
	radius: number,
	height: number, -- above the player's head
	fromDegrees: number, -- from the facing direction (0 = right in front)
	toDegrees: number, -- 180 = right behind
}

export type MapIntro = {
	shots: { ShotSpec },
	reveal: RevealSpec,
	-- the east half is the west one turned 180 degrees: the east team's
	-- shots flip X and Z (MapIntroShots.authored)
	pointSymmetric: boolean?,
}

local V = Vector3.new

local function shot(name: string, duration: number, fov: number, from: Vector3, to: Vector3, lookFrom: Vector3, lookTo: Vector3): ShotSpec
	return table.freeze({ name = name, duration = duration, fov = fov, from = from, to = to, lookFrom = lookFrom, lookTo = lookTo })
end

local MapIntroConfig: { [string]: MapIntro } = {
	-- Night shopping district: the camera stays at street level among the
	-- neon signs and shopfronts (the facades rise ~85 studs; above them there
	-- is only roof and the backdrop towers). Checked in Studio 2026-11-24.
	PlazaDesvelo = table.freeze({
		shots = table.freeze({
			-- The plaza: down on the compass mosaic, rising to show the shops
			-- and the billboards round it.
			shot("plaza", 4.0, 55, V(0, 23.5, 27), V(0, 38, 41), V(0, 1, -6), V(0, 6, -12)),
			-- The way to the rival: a push down the shop street towards the kiosk
			-- at its end (starts inside the street: from x = 20 the camera began
			-- in front of the plaza's east facade and went through it).
			shot("rival", 3.2, 52, V(40, 10, -2), V(52, 9.5, -2), V(93, 5, -2), V(93, 4, -2)),
			-- The own side: towards the plaza, starting past the planter (it
			-- filled the bottom of the frame) and a little off the middle.
			shot("home", 3.0, 55, V(-68, 9.5, -4), V(-50, 9, -3), V(0, 7, 0), V(0, 6, 0)),
		}),
		reveal = table.freeze({
			duration = 3.0,
			fov = 60,
			-- Ends at the gameplay camera's distance (FreeRoamConfig: 7), at
			-- face height so the face shows at the start.
			radius = 7,
			height = 1,
			fromDegrees = 30,
			toDegrees = 180,
		}),
	}),
	-- Storm over the spillway: close shots inside the walls and under the lid,
	-- each from another angle (the north gallery, the dry canal, back from the
	-- rival's side, low by the point), then the arch dam of the backdrop
	-- (assets-source/.../hq/fondo_build.py: north, -Z, crest ~330 studs up)
	-- rising behind the gate houses. Map-local studs (floor = the yard, 0;
	-- the canal floor is ~-14..-23). A match countdown drops shots from the
	-- front: the point, the dam and the reveal stay.
	ElAliviadero = table.freeze({
		shots = table.freeze({
			-- Over the gallery's west arm (deck at 21, its cabinets up to 32),
			-- gliding towards the ramp that drops to the point.
			shot("galeria", 2.5, 46, V(-175, 46, -134), V(-85, 39, -126), V(0, 6, -10), V(0, 2, 10)),
			-- Skimming the dry canal eastwards, just over the yard's edge.
			shot("canal", 2.5, 48, V(-250, 6, 125), V(-150, 5, 122), V(40, -10, 120), V(140, -12, 124)),
			-- Reverse angle from in front of the rival spawn, back over the yard
			-- towards the point and the gallery.
			shot("rival", 2.5, 44, V(250, 30, 80), V(200, 34, 40), V(0, 6, 0), V(-40, 6, -20)),
			-- Low by the point, looking up past the capture disc at the gallery.
			shot("punto", 2.5, 46, V(-70, 4, 52), V(-48, 6, 38), V(0, 8, -15), V(0, 16, -70)),
			-- Low over the point, rising: the dam lifts over the gate houses.
			shot("presa", 3.2, 44, V(-30, 10, 120), V(10, 38, 50), V(0, 330, -1600), V(0, 260, -1600)),
		}),
		reveal = table.freeze({
			duration = 3.0,
			fov = 60,
			radius = 7,
			height = 1,
			fromDegrees = 30,
			toDegrees = 180,
		}),
	}),
	-- FROST//ZERO, open air at the pole: over the shared glacier shelf towards
	-- the derrick, skimming the crevasse that crosses the map towards its ice
	-- bridge, back from in front of the rival hangar, then up the derrick from
	-- the platform. Mirror-symmetric like El Aliviadero: team B sees the same
	-- shots reflected X -> -X (MapIntroShots.authored). Map-local studs (floor =
	-- the ground, 0; the shelf is at +12.5, the crevasse floor at -10.7).
	FrostZero = table.freeze({
		shots = table.freeze({
			-- Over the west end of the glacier shelf, past the pipe rack, gliding
			-- east with the derrick ahead.
			shot("glaciar", 2.6, 46, V(-286, 34, -132), V(-221, 36, -129), V(0, 20, 0), V(0, 26, 0)),
			-- Skimming the crevasse eastwards towards its stairs and ice bridge.
			shot("grieta", 2.6, 48, V(-271, 5, 155), V(-236, 5, 155), V(-143, -5.4, 157), V(-114, -3.6, 161)),
			-- Reverse angle from in front of the rival hangar, back to the point.
			shot("rival", 2.5, 44, V(257, 29, -29), V(207, 30, -18), V(0, 10, 0), V(-30, 8, 10)),
			-- Low by the platform, rising up the derrick.
			shot("torre", 3.0, 46, V(-70, 6, 70), V(-44, 22, 44), V(0, 8, 0), V(0, 50, 0)),
		}),
		reveal = table.freeze({
			duration = 3.0,
			fov = 60,
			radius = 7,
			height = 1,
			fromDegrees = 30,
			toDegrees = 180,
		}),
	}),
}

-- The new El Aliviadero (AliviaderoDesborde, default since 2026-12-12) plays
-- the original's intro: same layout and centre, the same shots, order,
-- lenses, timing and reveal. One change, checked in Play with captures on both
-- sides (2026-12-12): "punto" flies 6 studs higher (10-11 instead of 4-6),
-- because a new 8.6-stud wall at x -75..-54, z ~28 filled the left half of
-- its frame; lifted, it frames the gallery past the disc as the original does.
do
	local original = MapIntroConfig.ElAliviadero
	local shots = table.clone(original.shots)
	for i, item in shots do
		if item.name == "punto" then
			shots[i] = shot("punto", item.duration, item.fov, V(-70, 10, 52), V(-48, 11, 38), item.lookFrom, item.lookTo)
		end
	end
	MapIntroConfig.AliviaderoDesborde = table.freeze({ shots = table.freeze(shots), reveal = original.reveal })
end
-- FROST//ZERO · DESHIELO (test rework, 2026-12-12) plays FROST//ZERO's intro
-- unchanged: same centre and layout, and its new pieces (pits, platform, hut,
-- all under 3 m) stay below every shot's path.
MapIntroConfig.FrostDeshielo = MapIntroConfig.FrostZero

return table.freeze(MapIntroConfig)
