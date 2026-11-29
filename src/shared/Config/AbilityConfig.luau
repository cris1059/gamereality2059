--!strict

-- Class abilities for the shooter mode (maps, training, matches). Every class
-- shares the same keys per slot; the class decides what the slot does.
-- The server (AbilityService) validates each use and publishes server-time
-- attributes; every client animates every character from them
-- (InjectAnimation) and the local player's movement reads the effect
-- (MovementController).
--
-- Attributes (Workspace:GetServerTimeNow() seconds):
--   Player    Ability<slot>ReadyAt  when that slot can be used again (HUD).
--   Character <Ability.attribute>At     the cast started (animation, all clients).
--   Character <Ability.attribute>Until  the effect ends (local movement).

export type Slot = { keyboard: Enum.KeyCode, gamepad: Enum.KeyCode, label: string }

-- One sound of the cast, 3D on the character (every client hears it).
-- Marks, in seconds into this sound, only for the player who cast it:
--   boostAt  the screen boost starts (Screen: saturation and light)
--   beats    each heartbeat pulses the screen
export type Cue = { id: string, volume: number, maxDistance: number, boostAt: number?, beats: { number }? }

-- The caster's screen while the effect lasts (client/Combat/AdrenalineFX,
-- math in shared/Combat/AdrenalineScreen). ColorCorrection amounts.
export type Screen = {
	saturation: number, -- held boost
	brightness: number,
	contrast: number,
	fadeIn: number, -- seconds to reach the held boost
	fadeOut: number, -- seconds to fade before the effect ends
	beatSeconds: number, -- one heartbeat pulse, attack + release
	beatAttack: number, -- share of beatSeconds rising
	beatFov: number, -- degrees the view squeezes in at the beat's peak
	beatBrightness: number,
	beatContrast: number,
}

export type Ability = {
	id: string,
	classId: string,
	slot: number,
	name: string,
	icon: string,
	attribute: string,
	duration: number, -- seconds of effect, from the contact
	cooldown: number, -- seconds from the cast until it can be used again
	speedMultiplier: number, -- walk / sprint / crouch / aim speeds (not the slide)
	staminaFree: boolean, -- stamina refilled at the contact and no drain while active
	-- Use animation at 30 fps (PULSO): 8 frames lifting the injector, 12 on
	-- the neck (the click: plunger in, blue level drops, lights out), 8 back.
	cast: { lift: number, contact: number, retire: number },
	-- Played in order from the click (the contact): each one when the
	-- previous ends. Empty = silent.
	sounds: { Cue },
	-- Seconds before the click the first sound starts: makes up for the audio
	-- latency so the click is heard as the needle touches.
	soundLead: number?,
	screen: Screen?,
}

local AbilityConfig = {}

-- X sits under the movement hand and is free in the shooter mode (taken:
-- WASD, Q/E lean, R, F, C, V, I, P, 1/2, Shift, Ctrl, Alt, Space). RB is free
-- in combat (the lobby uses it only for its own tabs).
AbilityConfig.Slots = table.freeze({
	[1] = table.freeze({ keyboard = Enum.KeyCode.X, gamepad = Enum.KeyCode.ButtonR1, label = "X" }) :: Slot,
})

local FRAME = 1 / 30

AbilityConfig.Abilities = table.freeze({
	-- CORREDOR: PULSO adrenaline injector (assets-source/props/PulsoInyector).
	adrenaline = table.freeze({
		id = "adrenaline",
		classId = "runner",
		slot = 1,
		name = "Pulso",
		icon = "pulse",
		attribute = "Adrenaline",
		duration = 6,
		cooldown = 30,
		speedMultiplier = 1.25,
		staminaFree = true,
		cast = table.freeze({ lift = 8 * FRAME, contact = 12 * FRAME, retire = 8 * FRAME }),
		-- "Adreno pt1" then "adreno pt3" (oasistro; pt3 replaced pt2), 1.76 s
		-- each. pt1: the click, then the liquid rushing in from ~0.1 s (the
		-- boost starts there). pt3: one heartbeat, lub at 0.18 s, dub at 0.50 s
		-- (measured from the waveforms).
		sounds = table.freeze({
			table.freeze({ id = "rbxassetid://136956926715106", volume = 0.8, maxDistance = 60, boostAt = 0.1 }) :: Cue,
			table.freeze({ id = "rbxassetid://92555057701463", volume = 0.8, maxDistance = 60, beats = table.freeze({ 0.18, 0.5 }) }) :: Cue,
		}),
		soundLead = 0.1,
		screen = table.freeze({
			saturation = 0.7,
			brightness = 0.07,
			contrast = 0.12,
			fadeIn = 0.5,
			fadeOut = 1.2,
			beatSeconds = 0.3,
			beatAttack = 0.2,
			beatFov = 4,
			beatBrightness = 0.05,
			beatContrast = 0.12,
		}) :: Screen,
	}) :: Ability,
})

-- Seconds the whole use animation lasts (0.93 s for PULSO).
function AbilityConfig.castSeconds(ability: Ability): number
	return ability.cast.lift + ability.cast.contact + ability.cast.retire
end

-- Seconds from the cast to the contact (when the effect starts).
function AbilityConfig.contactDelay(ability: Ability): number
	return ability.cast.lift
end

-- The class's abilities, by slot.
function AbilityConfig.forClass(classId: string?): { [number]: Ability }
	local result = {}
	for _, ability in AbilityConfig.Abilities do
		if ability.classId == classId then
			result[ability.slot] = ability
		end
	end
	return result
end

return table.freeze(AbilityConfig)
