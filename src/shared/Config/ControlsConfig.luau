--!strict

-- Controls of the shooter mode (maps, training, matches) per device, for the
-- controls panel the map intro shows (client/Intro/ControlsPanel). Keys come
-- from the configs that bind them where there is one, so the panel follows
-- a rebind. Bindings that live in code are listed here and must be kept in
-- step: CombatController (fire MouseButton1/ButtonR2, reload R/ButtonY),
-- ShooterCamera (aim MouseButton2/ButtonL2), MovementController (sprint
-- Shift/ButtonL3, crouch C/ButtonB), WeaponController (1 / 2),
-- MatchController (hold P to leave).
-- Each entry: action (what the player reads) and inputs (KeyCode or
-- UserInputType, drawn as keys / buttons in this order). matchOnly entries
-- are shown only in a match.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local LeanConfig = require(root.Config.LeanConfig)
local WeaponConfig = require(root.Config.WeaponConfig)
local FreeRoamConfig = require(root.Config.FreeRoamConfig)
local AbilityConfig = require(root.Config.AbilityConfig)
local abilityKeys = AbilityConfig.Slots[1]

export type Entry = {
	action: string,
	inputs: { Enum.KeyCode | Enum.UserInputType },
	matchOnly: boolean?,
}

local K = Enum.KeyCode
local cameraKeys = FreeRoamConfig.Camera.ToggleKeys

local function entry(action: string, inputs: { any }, matchOnly: boolean?): Entry
	return table.freeze({ action = action, inputs = table.freeze(inputs), matchOnly = matchOnly }) :: any
end

local ControlsConfig = {
	Devices = table.freeze({
		KeyboardMouse = table.freeze({
			entry("MOVE", { K.W, K.A, K.S, K.D }),
			entry("SHOOT", { Enum.UserInputType.MouseButton1 }),
			entry("AIM", { Enum.UserInputType.MouseButton2 }),
			entry("RELOAD", { K.R }),
			entry("SPRINT", { K.LeftShift }),
			entry("CROUCH / SLIDE", { K.C }),
			entry("JUMP", { K.Space }),
			entry("LEAN", { LeanConfig.LeftKeys[1], LeanConfig.RightKeys[1] }),
			entry("WEAPONS", { K.One, K.Two }),
			entry("PICK UP", { WeaponConfig.Pickup.Key }),
			entry("CLASS ABILITY", { abilityKeys.keyboard }),
			entry("CAMERA", { cameraKeys[1] }),
			entry("FREE CURSOR", { K.LeftAlt }),
			entry("LEAVE (HOLD)", { K.P }, true),
		}),
		Gamepad = table.freeze({
			entry("MOVE", { K.Thumbstick1 }),
			entry("LOOK", { K.Thumbstick2 }),
			entry("SHOOT", { K.ButtonR2 }),
			entry("AIM", { K.ButtonL2 }),
			entry("RELOAD", { K.ButtonY }),
			entry("SPRINT", { K.ButtonL3 }),
			entry("CROUCH / SLIDE", { K.ButtonB }),
			entry("JUMP", { K.ButtonA }),
			entry("LEAN", { LeanConfig.LeftKeys[2], LeanConfig.RightKeys[2] }),
			entry("PICK UP", { WeaponConfig.Pickup.GamepadKey }),
			entry("CLASS ABILITY", { abilityKeys.gamepad }),
			entry("CAMERA", { cameraKeys[2] }),
		}),
		-- Roblox's own touch controls (thumbstick, drag, jump button).
		Touch = table.freeze({
			entry("MOVE", { K.Thumbstick1 }),
			entry("LOOK", { Enum.UserInputType.Touch }),
			entry("JUMP", { K.ButtonA }),
		}),
	}),
	-- Header per device.
	DeviceNames = table.freeze({
		KeyboardMouse = "KEYBOARD & MOUSE",
		Gamepad = "GAMEPAD",
		Touch = "TOUCH",
	}),
	-- How a few inputs read on a key chip (others use their key name).
	Labels = table.freeze({
		[Enum.UserInputType.MouseButton1] = "LMB",
		[Enum.UserInputType.MouseButton2] = "RMB",
		[K.LeftShift] = "SHIFT",
		[K.LeftAlt] = "ALT",
		[K.Space] = "SPACE",
		[K.One] = "1",
		[K.Two] = "2",
		[K.Thumbstick1] = "L STICK",
		[K.Thumbstick2] = "R STICK",
		[K.ButtonR2] = "RT",
		[K.ButtonL2] = "LT",
		[K.ButtonL3] = "L3",
		[K.ButtonR1] = "RB",
		[K.ButtonA] = "A",
		[K.ButtonB] = "B",
		[K.ButtonX] = "X",
		[K.ButtonY] = "Y",
		[K.DPadLeft] = "◀",
		[K.DPadRight] = "▶",
		[K.DPadUp] = "▲",
	}),
	-- Touch reads differently (no keys): what to do on screen.
	TouchLabels = table.freeze({
		[K.Thumbstick1] = "LEFT STICK",
		[Enum.UserInputType.Touch] = "DRAG",
		[K.ButtonA] = "JUMP BUTTON",
	}),
}

return table.freeze(ControlsConfig)
