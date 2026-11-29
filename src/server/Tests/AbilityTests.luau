--!strict

-- Class abilities: the shared data (AbilityConfig), the server's check of a
-- use (AbilityService.check), the keys against the other shooter controls
-- (ControlsConfig) and, when it has been built, the PULSO injector model.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local AbilityConfig = require(root.Config.AbilityConfig)
local ControlsConfig = require(root.Config.ControlsConfig)
local AdrenalineScreen = require(root.Combat.AdrenalineScreen)
local CharacterCatalog = require(root.Catalog.CharacterCatalog)
local AbilityService = require(script.Parent.Parent.Services.AbilityService)

local AbilityTests = {}

local function expect(condition: boolean, message: string)
	if not condition then
		error("Ability test failed: " .. message, 2)
	end
end

local function near(a: number, b: number, tolerance: number): boolean
	return math.abs(a - b) <= tolerance
end

function AbilityTests.run(): { passed: number, total: number }
	local passed = 0
	local pulse = AbilityConfig.Abilities.adrenaline

	-- 1. Every ability belongs to a real class, has a key and sane numbers.
	for id, ability in AbilityConfig.Abilities do
		expect(ability.id == id, id .. " id mismatch")
		expect(CharacterCatalog.ClassInfo[ability.classId] ~= nil, id .. " has an unknown class")
		expect(AbilityConfig.Slots[ability.slot] ~= nil, id .. " has a slot without keys")
		expect(ability.duration > 0 and ability.cooldown > ability.duration, id .. " cooldown must outlast the effect")
		expect(ability.speedMultiplier >= 1, id .. " cannot slow down")
		for index, cue in ability.sounds do
			expect(string.match(cue.id, "^rbxassetid://%d+$") ~= nil, id .. " sound " .. index .. " needs an rbxassetid")
			expect(cue.volume > 0 and cue.volume <= 1 and cue.maxDistance > 6, id .. " sound " .. index .. " has bad volume/distance")
		end
	end
	expect(#pulse.sounds == 2 and pulse.sounds[1].id ~= pulse.sounds[2].id, "PULSO plays pt1 then pt3 (two different sounds)")
	passed += 1

	-- 2. PULSO: the runner's slot 1, a 0.93 s use (8 + 12 + 8 frames at 30 fps).
	expect(pulse.classId == "runner" and pulse.slot == 1, "PULSO is the runner's first ability")
	expect(near(AbilityConfig.castSeconds(pulse), 28 / 30, 1e-6), "the use lasts 28 frames")
	expect(near(AbilityConfig.contactDelay(pulse), 8 / 30, 1e-6), "the effect starts at the contact (frame 8)")
	expect(AbilityConfig.castSeconds(pulse) < pulse.cooldown, "the use ends well before the cooldown")
	expect(AbilityConfig.forClass("runner")[1] == pulse, "forClass(runner) gives PULSO in slot 1")
	expect(next(AbilityConfig.forClass("enforcer")) == nil and next(AbilityConfig.forClass(nil)) == nil, "no ability for other classes yet")
	passed += 1

	-- 3. The server's check.
	local function request(overrides: { [string]: any }): any
		local base = { abilityId = "adrenaline", classId = "runner", alive = true, inMap = true, reloading = false, readyAt = nil, now = 100 }
		for key, value in overrides do
			base[key] = value
		end
		return base
	end
	expect(AbilityService.check(request({})) == pulse, "a valid use passes")
	local refusals = {
		{ { abilityId = 42 }, "bad id" },
		{ { abilityId = "fly" }, "unknown ability" },
		{ { classId = "ghost" }, "wrong class" },
		{ { classId = false }, "wrong class" }, -- (no ClassId attribute)
		{ { alive = false }, "dead" },
		{ { inMap = false }, "not in a shooter map" },
		{ { reloading = true }, "reloading" },
		{ { readyAt = 100.5 }, "cooldown" },
	}
	for _, case in refusals do
		local ability, reason = AbilityService.check(request(case[1]))
		expect(ability == nil and reason == case[2], "expected refusal '" .. case[2] .. "', got " .. tostring(reason))
	end
	expect(AbilityService.check(request({ readyAt = 100 })) == pulse, "usable again exactly at readyAt")
	passed += 1

	-- 4. Keys: shown in the controls panel and not shared with another action.
	for device, field in { KeyboardMouse = "keyboard", Gamepad = "gamepad" } do
		local key = (AbilityConfig.Slots[1] :: any)[field]
		local owners = 0
		local shown = false
		for _, item in ControlsConfig.Devices[device] do
			for _, input in item.inputs do
				if input == key then
					owners += 1
					shown = shown or item.action == "CLASS ABILITY"
				end
			end
		end
		expect(shown and owners == 1, device .. ": the ability key must be listed once, only for the ability")
	end
	expect(ControlsConfig.Labels[AbilityConfig.Slots[1].gamepad] ~= nil, "the gamepad key needs a chip label")
	passed += 1

	-- 5. The injector model, once built (Props/PulsoInjector.Build).
	local props = ReplicatedStorage:FindFirstChild("Props")
	local model = props and props:FindFirstChild("PulsoInjector")
	if model then
		local handle = model:FindFirstChild("Handle")
		expect(handle ~= nil and handle:IsA("BasePart"), "the injector needs its Handle")
		for _, name in { "PlungerJoint", "LiquidJoint", "EdgeJoint" } do
			local joint = (handle :: BasePart):FindFirstChild(name)
			expect(joint ~= nil and joint:IsA("Weld"), "the injector needs " .. name)
		end
		for index = 1, 3 do
			expect(model:FindFirstChild("Luz_" .. index) ~= nil, "the injector needs Luz_" .. index)
		end
		for _, part in model:GetDescendants() do
			if part:IsA("BasePart") then
				expect(not part.Anchored and not part.CanCollide and part.Massless, part.Name .. " must be loose, ghost and massless")
			end
		end
		expect(type(model:GetAttribute("TipOffset")) == "number", "the injector needs TipOffset")
		-- The drain resizes these along their own axes (Props/PulsoInjector.Aligned).
		local PulsoInjector = require(script.Parent.Parent.Props.PulsoInjector)
		for _, name in { "Liquido", "Liquido_Borde" } do
			local part = model:FindFirstChild(name)
			expect(part ~= nil and part:IsA("BasePart") and PulsoInjector.Aligned(handle :: BasePart, part),
				name .. " is tilted against the injector: re-export the GLB at rest and import again")
		end
	end
	passed += 1

	-- 6. PULSO's screen: the boost as the liquid goes in (pt1), two heartbeat
	-- pulses (pt3), and the math fading in, holding and fading out.
	local screen = pulse.screen
	expect(screen ~= nil, "PULSO needs its screen settings")
	local s = screen :: AbilityConfig.Screen
	expect(pulse.sounds[1].boostAt ~= nil and (pulse.sounds[1].boostAt :: number) < 1.76, "the boost starts during pt1")
	local beatTimes = pulse.sounds[2].beats or {}
	expect(#beatTimes == 2 and beatTimes[1] < beatTimes[2] and beatTimes[2] + s.beatSeconds < 1.76, "pt3 pulses twice, inside the sound")
	expect(s.saturation > 0 and s.saturation <= 1 and s.brightness > 0 and s.brightness <= 0.15, "a strong but bounded boost")
	local lead = pulse.soundLead or 0
	expect(lead >= 0 and lead < pulse.cast.lift, "the sound starts during the lift, ahead of the click")
	expect(s.fadeIn + s.fadeOut < pulse.duration, "the boost holds between its fades")
	expect(s.beatFov > 0 and s.beatFov <= 8, "the beat squeezes the view a little")
	expect(AdrenalineScreen.boost(s, -0.1, 5) == 0 and AdrenalineScreen.boost(s, 1, 0) == 0, "no boost outside it")
	expect(near(AdrenalineScreen.boost(s, 2, 3), 1, 1e-6), "the boost holds at full")
	expect(AdrenalineScreen.boost(s, s.fadeIn / 2, 3) < 1 and AdrenalineScreen.boost(s, 2, s.fadeOut / 2) < 1, "the boost fades in and out")
	local peak = s.beatSeconds * s.beatAttack
	expect(near(AdrenalineScreen.beat(s, peak), 1, 1e-6), "the beat peaks after its attack")
	expect(AdrenalineScreen.beat(s, -0.01) == 0 and AdrenalineScreen.beat(s, s.beatSeconds) == 0, "the beat is over after beatSeconds")
	expect(AdrenalineScreen.beat(s, peak / 2) > 0 and AdrenalineScreen.beat(s, (peak + s.beatSeconds) / 2) > 0, "the beat rises and falls")
	passed += 1

	return { passed = passed, total = 6 }
end

return AbilityTests
