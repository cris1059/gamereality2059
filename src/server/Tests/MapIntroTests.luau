--!strict

-- The map intro's shots (shared/Intro/MapIntroShots) and the controls the
-- panel lists (shared/Config/ControlsConfig).

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local MapIntroShots = require(root.Intro.MapIntroShots)
local ControlsConfig = require(root.Config.ControlsConfig)
local LeanConfig = require(root.Config.LeanConfig)
local WeaponConfig = require(root.Config.WeaponConfig)
local FreeRoamConfig = require(root.Config.FreeRoamConfig)
local MapIntroConfig = require(root.Config.MapIntroConfig)
local MapsConfig = require(root.Config.MapsConfig)
local PlazaDesveloData = require(script.Parent.Parent.Maps.PlazaDesveloData)
local ElAliviaderoData = require(script.Parent.Parent.Maps.ElAliviaderoData)

local MapIntroTests = {}

local function expect(condition: boolean, message: string)
	if not condition then
		error("Map intro test failed: " .. message, 2)
	end
end

local function near(a: number, b: number, tolerance: number): boolean
	return math.abs(a - b) <= tolerance
end

local function has(list: { any }, value: any): boolean
	return table.find(list, value) ~= nil
end

function MapIntroTests.run(): { passed: number, total: number }
	local passed = 0
	-- A generic play area (280 x 60 x 340) on the workshop origin,
	-- team A at +Z, team B at -Z, the player on a team A spawn facing -Z.
	local floor = Vector3.new(0, 40, 2500)
	local size = Vector3.new(280, 60, 340)
	local home = floor + Vector3.new(0, 0, 150)
	local rival = floor + Vector3.new(0, 0, -150)
	local player = CFrame.lookAt(home + Vector3.new(0, 3, 0), home + Vector3.new(0, 3, -10))
	local area = { floor = floor, size = size, home = home, rival = rival, player = player }
	local shots = MapIntroShots.build(area)
	local top = floor.Y + size.Y

	-- 1. Four shots in order, a race-style length.
	expect(#shots == 4, "expected 4 shots, got " .. #shots)
	local names = {}
	for _, shot in shots do
		table.insert(names, shot.name)
	end
	expect(table.concat(names, ",") == "aerial,sweep,rival,home", "shot order: " .. table.concat(names, ","))
	local total = MapIntroShots.total(shots)
	expect(total >= 9 and total <= 14, string.format("intro lasts %.1f s (9..14)", total))
	passed += 1

	-- 2. Shots 1-3 stay above the play area's top (never through buildings)
	-- and look down into it.
	for index = 1, 3 do
		for _, alpha in { 0, 0.25, 0.5, 0.75, 1 } do
			local frame = MapIntroShots.sample(shots[index], alpha)
			expect(frame.Position.Y > top, string.format("%s at %.2f is below the top (%.1f)", shots[index].name, alpha, frame.Position.Y))
			expect(frame.LookVector.Y < 0, shots[index].name .. " must look down")
		end
	end
	passed += 1

	-- 3. The sweep runs from the player's side towards the rival's, and the
	-- rival shot frames the rival spawns.
	local sweepStart = MapIntroShots.sample(shots[2], 0).Position
	local sweepEnd = MapIntroShots.sample(shots[2], 1).Position
	expect(sweepEnd.Z < sweepStart.Z, "the sweep must head to the rival side (-Z)")
	local rivalFrame = MapIntroShots.sample(shots[3], 0.5)
	local toRival = (rival - rivalFrame.Position).Unit
	expect(rivalFrame.LookVector:Dot(toRival) > 0.99, "the rival shot looks at the rival spawns")
	passed += 1

	-- 4. The last shot ends behind the player, close, looking where they look.
	local last = MapIntroShots.sample(shots[4], 1)
	local behind = last.Position - player.Position
	expect(behind.Magnitude < 20, string.format("the last frame is %.1f studs from the player", behind.Magnitude))
	expect(behind:Dot(player.LookVector) < 0, "the last frame is behind the player")
	expect(last.LookVector:Dot(player.LookVector) > 0.8, "the last frame looks where the player looks")
	passed += 1

	-- 5. Sampling clamps alpha and eases (no jump at the ends).
	local before = MapIntroShots.sample(shots[2], -1)
	local after = MapIntroShots.sample(shots[2], 2)
	expect(before.Position:FuzzyEq(sweepStart, 1e-3) and after.Position:FuzzyEq(sweepEnd, 1e-3), "alpha must clamp to 0..1")
	expect(MapIntroShots.ease(0) == 0 and MapIntroShots.ease(1) == 1, "ease keeps the ends")
	expect(MapIntroShots.ease(0.05) < 0.05, "ease starts softly")
	passed += 1

	-- 6. Fitting into a match countdown: unchanged when it fits, shortened
	-- keeping the shot onto the player, empty when nothing fits.
	expect(#MapIntroShots.fit(shots, nil) == 4 and #MapIntroShots.fit(shots, 60) == 4, "no budget / a big one keeps every shot")
	local short = MapIntroShots.fit(shots, 4.5)
	expect(#short >= 1 and near(MapIntroShots.total(short), 4.5, 1e-6), string.format("4.5 s budget gives %.2f s", MapIntroShots.total(short)))
	expect(short[#short].name == "home", "the shot onto the player always stays")
	for _, shot in short do
		expect(shot.duration >= MapIntroShots.Timing.minShot - 1e-6, "no shot shorter than minShot")
	end
	expect(shots[1].duration == MapIntroShots.Timing.aerial, "fit must not change the original shots")
	expect(#MapIntroShots.fit(shots, 0.5) == 0 and #MapIntroShots.fit(shots, -2) == 0, "too little time: no intro")
	passed += 1

	-- 7. Timeline: dips to black at the cuts, clear mid-shot, over at the end.
	local index, alpha, dark = MapIntroShots.at(shots, 0)
	expect(index == 1 and alpha == 0 and dark == 1, "starts on shot 1 from black")
	index, alpha, dark = MapIntroShots.at(shots, shots[1].duration / 2)
	expect(index == 1 and near(alpha, 0.5, 1e-6) and dark == 0, "clear in the middle of a shot")
	index, _, dark = MapIntroShots.at(shots, shots[1].duration - 0.01)
	expect(index == 1 and dark > 0.9, "dark right before a cut")
	index = MapIntroShots.at(shots, shots[1].duration + 0.01)
	expect(index == 2, "the next shot after the cut")
	index = MapIntroShots.at(shots, total + 0.01)
	expect(index == nil, "over after the last shot")
	passed += 1

	-- 8. A map without spawns or player still gets an intro (aerial + sweep),
	-- and a square-ish map sweeps along its longer side.
	local bare = MapIntroShots.build({ floor = floor, size = Vector3.new(300, 40, 120) })
	expect(#bare == 2, "a bare map gets aerial + sweep, got " .. #bare)
	local a = MapIntroShots.sample(bare[2], 0).Position
	local b = MapIntroShots.sample(bare[2], 1).Position
	expect(math.abs(b.X - a.X) > math.abs(b.Z - a.Z), "the sweep follows the long (X) side")
	local homeOnly = MapIntroShots.build({ floor = floor, size = size, home = home })
	expect(homeOnly[#homeOnly].name == "home" and homeOnly[#homeOnly].orbit ~= nil, "no player: the home spawns get an orbit")
	passed += 1

	-- 9. Controls: every device has entries with inputs and a header, and the
	-- keys match the configs that bind them.
	for device, entries in ControlsConfig.Devices do
		expect(#entries >= 3, device .. " needs controls")
		expect(type(ControlsConfig.DeviceNames[device]) == "string", device .. " needs a header")
		for _, item in entries do
			expect(#item.action > 0 and #item.inputs > 0, device .. " entry without action or inputs")
		end
	end
	local function inputsOf(device: string, action: string): { any }
		for _, item in ControlsConfig.Devices[device] do
			if item.action == action then
				return item.inputs
			end
		end
		return {}
	end
	expect(has(inputsOf("KeyboardMouse", "LEAN"), LeanConfig.LeftKeys[1]) and has(inputsOf("KeyboardMouse", "LEAN"), LeanConfig.RightKeys[1]), "keyboard lean keys = LeanConfig")
	expect(has(inputsOf("Gamepad", "LEAN"), LeanConfig.LeftKeys[2]), "gamepad lean = LeanConfig")
	expect(has(inputsOf("KeyboardMouse", "PICK UP"), WeaponConfig.Pickup.Key) and has(inputsOf("Gamepad", "PICK UP"), WeaponConfig.Pickup.GamepadKey), "pick up = WeaponConfig")
	expect(has(inputsOf("KeyboardMouse", "CAMERA"), FreeRoamConfig.Camera.ToggleKeys[1]), "camera = FreeRoamConfig")
	expect(has(inputsOf("KeyboardMouse", "SHOOT"), Enum.UserInputType.MouseButton1) and has(inputsOf("Gamepad", "SHOOT"), Enum.KeyCode.ButtonR2), "shoot bindings")
	expect((ControlsConfig :: any).SkipKeys == nil, "the intro cannot be skipped")
	passed += 1

	-- 10. Hand-placed intros (Plaza Desvelo): a real map, every shot inside
	-- the play area at street height, mirrored for the east team, closing
	-- with the reveal round the player (kept off walls).
	for key, spec in MapIntroConfig do
		local info = MapsConfig.Maps[key]
		expect(info ~= nil, key .. " is not a map in MapsConfig")
		local footprint = if key == "PlazaDesvelo"
			then PlazaDesveloData.Footprint
			elseif key == "ElAliviadero" or key == "AliviaderoDesborde" then ElAliviaderoData.Footprint
			else Vector3.new(1e4, 1e4, 1e4)
		-- the ceiling: Plaza Desvelo's roofs (40); the lidded yards (El
		-- Aliviadero, FROST//ZERO: lid at 64) keep 8 studs under the lid, where
		-- the cinema lenses need some height to clear the gallery's cabinets
		local ceiling = if key == "ElAliviadero" or key == "AliviaderoDesborde" then ElAliviaderoData.LidHeight - 8
			elseif key == "FrostZero" or key == "FrostDeshielo" then 64 - 8
			else 40
		for _, item in spec.shots do
			for _, v in { item.from, item.to } do
				expect(math.abs(v.X) <= footprint.X / 2 and math.abs(v.Z) <= footprint.Z / 2, key .. "/" .. item.name .. " leaves the play area")
				expect(v.Y >= 3 and v.Y <= ceiling, string.format("%s/%s camera height out of 3..%d (under the roofs or the lid)", key, item.name, ceiling))
			end
			expect(item.duration >= MapIntroShots.Timing.minShot, key .. "/" .. item.name .. " too short")
		end
	end
	local plaza = MapIntroConfig.PlazaDesvelo
	local pdFloor = Vector3.new(-800, 40, 2500)
	local westPlayer = CFrame.lookAt(pdFloor + Vector3.new(-120, 3, 0), pdFloor + Vector3.new(-100, 3, 0))
	local west = MapIntroShots.authored(plaza, pdFloor, false, westPlayer)
	local east = MapIntroShots.authored(plaza, pdFloor, true, nil)
	expect(#west == #plaza.shots + 1 and west[#west].name == "reveal" and west[#west].clamp == true, "the reveal closes the intro and is clamped")
	expect(#east == #plaza.shots, "no player: no reveal")
	expect(near(west[2].from.X - pdFloor.X, -(east[2].from.X - pdFloor.X), 1e-4) and near(west[2].from.Z, east[2].from.Z, 1e-4), "east side is the mirror (X)")
	local revealStart = MapIntroShots.sample(west[#west], 0)
	local revealEnd = MapIntroShots.sample(west[#west], 1)
	local facing = westPlayer.LookVector
	expect((revealStart.Position - westPlayer.Position):Dot(facing) > 0, "the reveal starts in front of the player")
	expect((revealEnd.Position - westPlayer.Position):Dot(facing) < 0 and revealEnd.LookVector:Dot(facing) > 0.8, "the reveal ends behind the player, looking ahead")
	expect(near((revealEnd.Position - (westPlayer.Position + Vector3.new(0, 1.5, 0))).Magnitude, math.sqrt(plaza.reveal.radius ^ 2 + plaza.reveal.height ^ 2), 1e-3), "reveal radius / height")
	expect((plaza :: any).grade == nil, "the intro keeps the map's own lighting")
	-- El Aliviadero: close shots of the map from different angles, then the
	-- dam, then the reveal; a 5 s countdown keeps the dam and the reveal.
	local aliviadero = MapIntroConfig.ElAliviadero
	-- the new El Aliviadero (DESBORDE, default since 2026-12-12) plays the same
	-- intro; only "punto" flies higher, over its new 8.6-stud wall
	local desborde = (MapIntroConfig :: any).AliviaderoDesborde
	expect(desborde ~= nil and #desborde.shots == #aliviadero.shots and desborde.reveal == aliviadero.reveal, "the new El Aliviadero plays the original's intro")
	for i, item in aliviadero.shots do
		local copy = desborde.shots[i]
		expect(copy.name == item.name and copy.duration == item.duration and copy.fov == item.fov
			and copy.lookFrom == item.lookFrom and copy.lookTo == item.lookTo, "same shot " .. item.name)
		if item.name == "punto" then
			expect(copy.from.Y >= 10 and copy.to.Y >= 10 and copy.from.X == item.from.X and copy.to.Z == item.to.Z, "punto lifted over the new wall, same path")
		else
			expect(copy == item, "shot " .. item.name .. " unchanged")
		end
	end
	local alFloor = Vector3.new(0, 40, 14000)
	local alPlayer = CFrame.lookAt(alFloor + Vector3.new(-300, 3, 0), alFloor + Vector3.new(-280, 3, 0))
	local alShots = MapIntroShots.authored(aliviadero, alFloor, false, alPlayer)
	local order = {}
	local looks = {}
	for _, item in alShots do
		table.insert(order, item.name)
		if item.name ~= "reveal" then
			table.insert(looks, MapIntroShots.sample(item, 0.5).LookVector)
		end
	end
	expect(order[#order] == "reveal" and order[#order - 1] == "presa", "the dam, then the reveal: " .. table.concat(order, ","))
	expect(#alShots >= 5, "several shots of the map before the dam")
	for i = 2, #looks do
		expect(looks[i]:Dot(looks[i - 1]) < 0.9, order[i] .. " looks the same way as " .. order[i - 1])
	end
	local dam = alShots[#alShots - 1]
	expect(MapIntroShots.sample(dam, 1).LookVector.Z < -0.8, "the dam shot looks north (-Z) at the dam")
	local fitted = MapIntroShots.fit(alShots, 5)
	expect(fitted[#fitted].name == "reveal" and fitted[#fitted - 1].name == "presa", "a 5 s countdown keeps the dam and the reveal")
	expect(MapIntroShots.Timing.warmup > 0 and MapIntroShots.Timing.maxLoad >= MapIntroShots.Timing.warmup, "the loading screen waits for the map's lights")
	passed += 1

	-- 11. Cinema lenses (assets-source/CINEMATICAS.md): the flyovers use 44-55
	-- (Roblox's 70 is the gameplay look); only the reveal, which hands over to
	-- the gameplay camera, stays wider. The narrower aerial was pulled back
	-- (it never framed the whole floor: the near corner sits below the frame)
	-- so the map's centre stays well inside the frame through the orbit.
	for key, spec in MapIntroConfig :: { [string]: any } do
		for _, item in spec.shots do
			expect(item.fov >= 40 and item.fov <= 56, string.format("%s/%s: FOV %d is not a cinema lens", key, item.name, item.fov))
		end
	end
	for _, shot in shots do
		expect(shot.fov <= 55, string.format("procedural %s: FOV %d is not a cinema lens", shot.name, shot.fov))
	end
	local tanHalf = math.tan(math.rad(shots[1].fov / 2))
	for _, alpha in { 0, 0.5, 1 } do
		local relative = MapIntroShots.sample(shots[1], alpha):PointToObjectSpace(floor)
		expect(relative.Z < 0 and math.abs(relative.Y / -relative.Z) <= tanHalf * 0.6, string.format("the aerial keeps the map's centre in frame at %.1f", alpha))
	end
	local halfLong = math.max(size.X, size.Z) / 2
	expect((shots[1].orbit :: any).radius >= halfLong * 1.15 * 1.3, "the narrower aerial stands farther back")
	passed += 1

	return { passed = passed, total = 11 }
end

return MapIntroTests
