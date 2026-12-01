--!strict

-- Title screen (INICIAR): the player's character crouched on a parapet at
-- the back edge of the lobby rooftop, watching over City2059, seen from
-- behind and to the side, with the logo over the left of the screen.
-- Offsets are studs from the lobby platform centre (LobbySceneBuilder's
-- origin; the roof's back edge is at Z = -27, the city lies towards -Z).
local TitleConfig = {
	-- Client-only parapet block the character crouches on.
	Perch = table.freeze({
		Offset = Vector3.new(7, 0, -25.4),
		Size = Vector3.new(4.6, 2.4, 2.4),
		-- Turn of the character from facing the city straight on (+ = left).
		YawDegrees = 14,
		Color = Color3.fromRGB(38, 40, 56),
		TrimColor = Color3.fromRGB(255, 40, 190),
	}),
	-- Antenna mast beside the perch, with a slow red beacon.
	Mast = table.freeze({
		Offset = Vector3.new(14.5, 0, -26.2),
		Height = 13,
		BeaconColor = Color3.fromRGB(255, 40, 60),
	}),
	-- Camera behind-left of the character, looking past them into the city.
	-- It starts at Start and settles on Position over IntroSeconds, then drifts.
	Camera = table.freeze({
		Start = Vector3.new(-9, 8.8, -11),
		Position = Vector3.new(-6, 7, -16),
		Look = Vector3.new(12, 4.5, -44),
		FieldOfView = 46,
		IntroSeconds = 3.2,
		DriftStuds = Vector3.new(0.45, 0.18, 0.25),
		DriftSpeed = 0.22,
	}),
	-- Sky vortex, placed from the camera view (see MorphLabConfig.Vortex).
	Vortex = table.freeze({
		Distance = 380,
		YawDegrees = 9,
		PitchDegrees = 15,
		RadiusDegrees = 6,
	}),
	-- Lights on the character: cool rim from the city, soft key from the camera.
	RimColor = Color3.fromRGB(0, 229, 255),
	RimBrightness = 5,
	KeyColor = Color3.fromRGB(255, 150, 220),
	KeyBrightness = 2,
	-- New players have no character yet: a random one shown as a silhouette.
	Silhouette = table.freeze({
		Fill = Color3.fromRGB(4, 4, 10),
		Outline = Color3.fromRGB(255, 40, 190),
	}),
	-- Standing upright on the parapet, chest out and chin up, hands clasped
	-- behind the back (Character/R15Pose stance, degrees): the upper arms
	-- swing back (armForward < 0) and in behind the body (armRaise < 0), the
	-- forearms turn towards the spine (elbowTwist) and bend so the hands meet
	-- behind the back. Measured in Studio: hands ~0.2 studs from the midline,
	-- 0.3 behind the back. The idle adds +4 raise and +8 elbow on top.
	Stance = table.freeze({
		chestPitch = 5,
		headPitch = 6,
		legSpread = 6,
		armForward = table.freeze({ l = -32, r = -32 }),
		armRaise = table.freeze({ l = -39, r = -39 }),
		elbowTwist = table.freeze({ l = 120, r = 120 }),
		elbow = table.freeze({ l = 47, r = 47 }),
	}),
	-- INICIAR -> menu: the UI fades while the camera swoops from this shot to
	-- the lobby's (a curve bent by Control, studs from the path's midpoint),
	-- then a neon flash covers the swap to the lobby scene.
	Exit = table.freeze({
		Seconds = 2.4,
		Control = Vector3.new(-16, 10, 0),
		FlashSeconds = 0.6,
	}),
	Tagline = "NEO-EDEN NUNCA DUERME. TÚ TAMPOCO.",
}

return table.freeze(TitleConfig)
