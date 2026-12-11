--!strict

-- Animation assets of the game (all combat motion is procedural, in
-- client/Combat: RunPose, AirPose, CrouchPose, SlidePose, ShooterAnimation...).
--
-- LocomotionGraph: an Animation Graph (AnimationGraphDefinition built in
-- Studio's Graph Editor, Avatar tab, and published) that replaces Roblox's
-- default Animate for the local player's character. While `assetId` is ""
-- the default Animate keeps playing (nothing changes). The client
-- (client/Combat/LocomotionGraph) sets the `parameters` below every frame
-- with AnimationTrack:SetParameter; the graph must declare them with these
-- names and types (Graph Editor ⟩ Parameters). Our procedural poses keep
-- layering over the graph as they do over Animate. Steps: LEEME in
-- assets-source/TRAMPAS_ROBLOX.md §Animation Graphs.
--
-- Clips: one-shot animations (client/Combat/ClipPlayer), generated with
-- Roblox's generate_animation and published under the place's creator.

local AnimationConfig = {}

AnimationConfig.LocomotionGraph = table.freeze({
	assetId = "", -- "rbxassetid://<id>" of the published graph; "" = default Animate
	priority = Enum.AnimationPriority.Core,
	fadeIn = 0.2,
	speedStep = 0.5, -- studs/s: speeds are rounded to this (fewer parameter updates to replicate)
	-- Name -> type. Numbers / booleans only, at most 16 (Roblox's guidance).
	parameters = table.freeze({
		Speed = "number", -- flat speed (studs/s)
		ForwardSpeed = "number", -- along the facing (+ forward, - back)
		StrafeSpeed = "number", -- across it (+ right, - left)
		VerticalSpeed = "number", -- up (+) / down (-)
		Grounded = "boolean", -- on the floor (Running / Landed states)
		Sprinting = "boolean", -- running past the walk (RunGait.GAIT.start, 17 studs/s)
		Crouching = "boolean",
		Sliding = "boolean",
		Aiming = "boolean",
		Armed = "boolean", -- a weapon in hand
	}),
})

AnimationConfig.Clips = table.freeze({
	-- Match won (results screen): fists up, pumped, chest out.
	Victory = table.freeze({
		id = "rbxassetid://121482009738202",
		length = 5.4, -- seconds used (the generated clip holds still after this)
		fadeIn = 0.25,
		fadeOut = 0.5,
		priority = Enum.AnimationPriority.Action,
	}),
})

return table.freeze(AnimationConfig)
