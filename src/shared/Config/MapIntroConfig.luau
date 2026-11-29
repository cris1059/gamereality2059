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
			shot("plaza", 4.0, 70, V(0, 16, 16), V(0, 34, 34), V(0, 1, -6), V(0, 6, -12)),
			-- The way to the rival: along the neon street towards the far spawn.
			-- (Ends before the planter and kiosk at the end of the street.)
			shot("rival", 3.2, 70, V(20, 7, -3), V(44, 8, -2), V(125, 9, 0), V(125, 8, 0)),
			-- The own side: towards the plaza, starting past the planter (it
			-- filled the bottom of the frame) and a little off the middle.
			shot("home", 3.0, 70, V(-68, 9.5, -4), V(-50, 9, -3), V(0, 7, 0), V(0, 6, 0)),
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
}

return table.freeze(MapIntroConfig)
