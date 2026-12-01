--!strict

-- Hub <-> MORPHLAB transition, no loading screen: the menu fades out, the
-- camera pushes in on the character, a short blink hides the scene swap (the
-- rooftops sit side by side, MorphLabConfig.RooftopOffset, with their own
-- lighting), the camera pulls back from the same close-up in the other scene
-- and its menu fades in.
local TransitionConfig = {
	UIFadeSeconds = 0.45,
	ZoomInSeconds = 1.1,
	ZoomOutSeconds = 1.4,
	BlinkInSeconds = 0.18,
	BlinkOutSeconds = 0.35,
	-- Held black after the swap, with the camera already on the new scene:
	-- the engine fades in the lights that come into range when the camera
	-- jumps, so they finish turning on before the blink lifts.
	LightWarmSeconds = 0.5,
	-- Framing of the close-up (CameraFlight.closeUp): studs in front of the
	-- character, eye and look heights above its root, field of view.
	CloseUp = table.freeze({
		Distance = 4.8,
		Height = 1.5,
		LookHeight = 1.2,
		FieldOfView = 32,
	}),
}

return table.freeze(TransitionConfig)
