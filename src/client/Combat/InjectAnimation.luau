--!strict

-- PULSO use animation (AbilityConfig.adrenaline), for every character on every
-- client, driven by ShooterAnimation. It starts when the server's
-- "<attribute>At" changes (or at once for the local player, who predicts it)
-- and lasts the cast (AbilityConfig cast frames; 0.93 s at 30 fps for PULSO):
--   frames 0-8   the left hand leaves the weapon and lifts the injector
--   frames 8-20  cap onto the left side of the neck (it comes in from out
--                to the left and ahead); at frame 9 the click: the plunger
--                sinks (the amber band disappears), the blue level drains
--                over the hold and the three lights go out one per frame
--   frames 20-28 back to the weapon.
-- In first person the local player sees it held up across the lower left of
-- the screen instead (the neck is out of sight), the blue level draining
-- (VIEW_* below).
-- The injector is a local copy of ReplicatedStorage.Props.PulsoInjector
-- (server/Props/PulsoInjector) welded to the left hand; nothing replicates.
-- Without that model the hand still plays the motion.
-- At the click the ability's sounds play one after another, 3D on the
-- character (local Sounds: each client plays them for every character).
-- For the local player's own cast, the sounds' marks drive the screen
-- (AdrenalineFX): the boost as the liquid goes in, a pulse on each heartbeat.

local ContentProvider = game:GetService("ContentProvider")
local Debris = game:GetService("Debris")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local AbilityConfig = require(root.Config.AbilityConfig)
local CombatAudio = require(root.Config.CombatAudioConfig)
local AdrenalineFX = require(script.Parent.AdrenalineFX)

local InjectAnimation = {}

local ABILITY = AbilityConfig.Abilities.adrenaline
local ATTRIBUTE = ABILITY.attribute .. "At"
local CAST = AbilityConfig.castSeconds(ABILITY)
local FRAME = (1 / 30) / CAST -- one animation frame, as a fraction of the cast
local LIFT = ABILITY.cast.lift / CAST -- lifted, above the forearm
local TOUCH = LIFT + FRAME -- cap on the forearm: the click
local LEAVE = (ABILITY.cast.lift + ABILITY.cast.contact) / CAST -- leaves the forearm
-- The first sound starts soundLead before the click (audio latency), from
-- Sounds made at the cast's start so they are loaded and ready.
local VOICE = math.max(TOUCH - (ABILITY.soundLead or 0) / CAST, 0)
local DRAIN_LEVEL = 0.12 -- share of the blue left after the shot
local PLUNGER_TRAVEL = 0.0055 / 0.28 -- 5.5 mm: the amber band goes inside
local DEFAULT_TIP = 0.26 -- studs from the injector's centre to its cap face
-- The injector's Handle in the left hand's frame: a little below the hand's
-- centre (in the fist) and ahead of it, the cap pointing where the hand looks.
local GRIP_OFFSET = CFrame.new(0, -0.06, -0.05)
local LIGHT_OFF = Color3.fromRGB(18, 22, 34)
local FX_FOLDER = "Reality2059InjectFX"

type Joint = { weld: Weld, base: CFrame }
type Carry = {
	start: number, -- os.clock() the animation started
	model: Model?,
	hold: Weld?, -- the hand's weld (GRIP_OFFSET, VIEW_GRIP in first person)
	plunger: Joint?,
	liquid: Joint?,
	edge: Joint?,
	liquidSize: Vector3,
	liquidAxis: Vector3, -- the liquid's local axis along the handle's up (unit, one of X/Y/Z)
	edgeSize: Vector3,
	edgeAxis: Vector3, -- the edge's local axis across the injector
	lights: { BasePart },
	clicked: boolean,
	primed: boolean, -- the sounds are made (not yet playing)
	sounds: { Sound },
	startVoice: (() -> ())?,
	voiced: boolean, -- the sounds started
}

local carries: { [Model]: Carry } = {}
-- The last "<attribute>At" seen per character (a new value = a new cast).
local seen: { [Model]: number } = {}
-- Characters whose cast this client started before the server's answer.
local predicted: { [Model]: number } = {}

local function ease(x: number): number
	x = math.clamp(x, 0, 1)
	return x * x * (3 - 2 * x)
end

-- The part's local axis closest to `direction` (given in the handle's space,
-- `rotation` = the part's rotation in that space).
local function localAxis(rotation: CFrame, direction: Vector3): Vector3
	local best, bestDot = Vector3.xAxis, -1
	for _, axis in { Vector3.xAxis, Vector3.yAxis, Vector3.zAxis } do
		local dot = math.abs(rotation:VectorToWorldSpace(axis):Dot(direction))
		if dot > bestDot then
			best, bestDot = axis, dot
		end
	end
	return best
end

local function fxFolder(): Folder
	local folder = Workspace:FindFirstChild(FX_FOLDER)
	if not folder then
		folder = Instance.new("Folder")
		folder.Name = FX_FOLDER
		folder.Parent = Workspace
	end
	return folder :: Folder
end

local function template(): Model?
	local props = ReplicatedStorage:FindFirstChild("Props")
	local model = props and props:FindFirstChild("PulsoInjector")
	return if model and model:IsA("Model") then model else nil
end

local function joint(handle: BasePart, name: string): Joint?
	local weld = handle:FindFirstChild(name)
	return if weld and weld:IsA("Weld") then { weld = weld, base = weld.C0 } else nil
end

local function release(character: Model)
	local carry = carries[character]
	carries[character] = nil
	if carry and carry.model then
		carry.model:Destroy()
	end
	-- Cut before the click: its sounds never play.
	if carry and not carry.voiced then
		for _, sound in carry.sounds do
			sound:Destroy()
		end
	end
end

-- Spawns the injector in the left hand.
local function equip(character: Model, carry: Carry)
	local source = template()
	local hand = character:FindFirstChild("LeftHand")
	if not source or not hand or not hand:IsA("BasePart") then
		return
	end
	local model = source:Clone()
	local handle = model:FindFirstChild("Handle")
	if not handle or not handle:IsA("BasePart") then
		model:Destroy()
		return
	end
	model:PivotTo(hand.CFrame * GRIP_OFFSET)
	local weld = Instance.new("Weld")
	weld.Name = "HandWeld"
	weld.Part0 = hand
	weld.Part1 = handle
	weld.C0 = GRIP_OFFSET
	weld.Parent = handle
	carry.model = model
	carry.hold = weld
	carry.plunger = joint(handle, "PlungerJoint")
	carry.liquid = joint(handle, "LiquidJoint")
	carry.edge = joint(handle, "EdgeJoint")
	local liquid = carry.liquid and carry.liquid.weld.Part1
	if carry.liquid and liquid then
		carry.liquidSize = liquid.Size
		carry.liquidAxis = localAxis(carry.liquid.base.Rotation, Vector3.yAxis)
	end
	local edge = carry.edge and carry.edge.weld.Part1
	if carry.edge and edge then
		carry.edgeSize = edge.Size
		carry.edgeAxis = localAxis(carry.edge.base.Rotation, Vector3.xAxis)
	end
	for index = 1, 3 do
		local light = model:FindFirstChild("Luz_" .. index)
		if light and light:IsA("BasePart") then
			table.insert(carry.lights, light)
		end
	end
	model.Parent = fxFolder()
	-- Never outlives the cast (a character removed mid-cast, a missed frame).
	Debris:AddItem(model, CAST + 1)
end

-- The sound's marks for the caster's screen, from the moment it starts.
-- `endsAt` = when the effect ends (os.clock()). A mark whose sound is gone
-- (character removed) does nothing.
local function scheduleMarks(sound: Sound, cue: AbilityConfig.Cue, endsAt: number)
	local boostAt = cue.boostAt
	if boostAt then
		task.delay(boostAt, function()
			if sound.Parent then
				AdrenalineFX.boost(endsAt)
			end
		end)
	end
	for _, at in cue.beats or {} do
		task.delay(at, function()
			if sound.Parent then
				AdrenalineFX.beat()
			end
		end)
	end
end

-- Makes the cast's sounds on the character (stopped, so they load) and
-- returns what starts them: one after another, each when the previous ends.
-- A sound that never loads never ends: Debris cleans it up. The screen
-- follows the sounds, so with CombatAudio off there is none.
local function prepareVoice(character: Model, endsAt: number): ((() -> ())?, { Sound })
	if not CombatAudio.Enabled or #ABILITY.sounds == 0 then
		return nil, {}
	end
	local anchor = character:FindFirstChild("HumanoidRootPart")
	if not anchor or not anchor:IsA("BasePart") then
		return nil, {}
	end
	local caster = character == Players.LocalPlayer.Character
	local function play(index: number, sound: Sound)
		sound:Play()
		if caster then
			scheduleMarks(sound, ABILITY.sounds[index], endsAt)
		end
	end
	local sounds: { Sound } = {}
	for index, cue in ABILITY.sounds do
		local sound = Instance.new("Sound")
		sound.Name = "PulsoCue" .. index
		sound.SoundId = cue.id
		sound.Volume = cue.volume
		sound.RollOffMinDistance = 6
		sound.RollOffMaxDistance = cue.maxDistance
		sound.Parent = anchor
		Debris:AddItem(sound, 15)
		sounds[index] = sound
	end
	for index, sound in sounds do
		local after = sounds[index + 1]
		sound.Ended:Once(function()
			if after and after.Parent then
				play(index + 1, after)
			end
			sound:Destroy()
		end)
	end
	return function()
		if sounds[1].Parent then
			play(1, sounds[1])
		end
	end, sounds
end

-- Loaded ahead, so the first cast is not silent or late. Sound instances, not
-- id strings: PreloadAsync fetches a bare string as an image ("Asset type
-- does not match requested type").
task.spawn(function()
	local sounds = {}
	for _, cue in ABILITY.sounds do
		local sound = Instance.new("Sound")
		sound.SoundId = cue.id
		table.insert(sounds, sound)
	end
	pcall(ContentProvider.PreloadAsync, ContentProvider, sounds)
	for _, sound in sounds do
		sound:Destroy()
	end
end)

local function newCarry(character: Model): Carry
	release(character)
	local carry: Carry = {
		start = os.clock(),
		model = nil,
		hold = nil,
		plunger = nil,
		liquid = nil,
		edge = nil,
		liquidSize = Vector3.one,
		liquidAxis = Vector3.yAxis,
		edgeSize = Vector3.one,
		edgeAxis = Vector3.xAxis,
		lights = {},
		clicked = false,
		primed = false,
		sounds = {},
		startVoice = nil,
		voiced = false,
	}
	carries[character] = carry
	return carry
end

-- The local player used the ability: play it now, without waiting for the
-- server's attribute (which then only confirms it).
function InjectAnimation.predict(character: Model)
	predicted[character] = os.clock()
	newCarry(character)
end

-- 0..1 into this character's cast, or nil when none is playing.
function InjectAnimation.progress(character: Model, serverNow: number): number?
	local at = character:GetAttribute(ATTRIBUTE)
	if type(at) == "number" and seen[character] ~= at then
		local first = seen[character] == nil
		seen[character] = at
		local guess = predicted[character]
		predicted[character] = nil
		local fresh = serverNow - at < CAST
		if guess and os.clock() - guess < CAST + 0.5 then
			-- Our own prediction, confirmed: keep playing it.
		elseif fresh and not (first and serverNow - at > CAST * 0.5) then
			newCarry(character)
		end
	end
	local carry = carries[character]
	if not carry then
		return nil
	end
	local t = (os.clock() - carry.start) / CAST
	if t >= 1 then
		release(character)
		return nil
	end
	return t
end

-- 0..1 weight of the hand's departure from the weapon (0 at both ends).
function InjectAnimation.weight(t: number?): number
	return if t then math.sin(math.pi * math.clamp(t, 0, 1)) else 0
end

export type Context = {
	support: CFrame, -- the left hand's place on the weapon
	neck: Vector3, -- the base of the neck (Neck joint, top of the torso)
	up: Vector3,
	right: Vector3,
	forward: Vector3,
	view: CFrame?, -- the local player's camera
	firstPerson: number, -- 0..1 blend to the first-person hold (needs view)
}

-- First person: the neck is under the camera, out of sight, so the injector
-- is held up across the lower left of the screen instead, gripped by its
-- back end (the fist would hide the window), its side (the window, the
-- handle's +X) to the camera and the lights on top, the cap pointing right,
-- a little down and back towards the neck: the blue level (it drains towards
-- the side opposite the lights) is seen going down. Camera space (studs;
-- -Z ahead).
local VIEW_GRIP = CFrame.new(0, -0.06, -0.29) -- the handle in the hand's frame (grip end in the fist)
local VIEW_HOLD = Vector3.new(-0.22, -0.3, -0.78) -- the handle's centre
local VIEW_CAP = Vector3.new(0.85, -0.25, 0.45).Unit -- where the cap points
local VIEW_RISE = Vector3.new(-0.05, -0.35, 0.15) -- comes up from below the screen

local function viewHold(view: CFrame): CFrame
	local back = -VIEW_CAP
	local side = (Vector3.zAxis - back * back.Z).Unit -- +X towards the camera
	local handle = view * CFrame.fromMatrix(VIEW_HOLD, side, back:Cross(side), back)
	return handle * VIEW_GRIP:Inverse()
end

-- The injection point: the left side of the neck, a little ahead of its
-- middle (studs from the Neck joint).
local NECK_UP = 0.22
local NECK_SIDE = 0.28
local NECK_FRONT = 0.06

-- Where the left hand goes at `t`.
function InjectAnimation.leftHand(t: number, context: Context): CFrame
	local centre = context.neck + context.up * NECK_UP
	local contact = centre - context.right * NECK_SIDE + context.forward * NECK_FRONT
	-- Pushes in towards the neck's centre, coming from out to the left,
	-- ahead and a little below (up from the weapon).
	local direction = (centre - contact).Unit
	local lifted = contact - direction * 0.4 + context.forward * 0.2 - context.up * 0.1
	local source = template()
	local tip = if source then source:GetAttribute("TipOffset") else nil
	local reach = -GRIP_OFFSET.Z + (if type(tip) == "number" then tip else DEFAULT_TIP)
	local touchPoint = contact - direction * reach + context.up * -GRIP_OFFSET.Y
	local touch = CFrame.lookAt(touchPoint, touchPoint + direction, context.up)
	local lift = touch + (lifted - contact)
	local view = context.view
	if view and context.firstPerson > 0.001 then
		local held = viewHold(view)
		touch = touch:Lerp(held, context.firstPerson)
		lift = lift:Lerp(held + view:VectorToWorldSpace(VIEW_RISE), context.firstPerson)
		direction = touch.LookVector
	end
	if t < LIFT then
		return context.support:Lerp(lift, ease(t / LIFT))
	elseif t < TOUCH then
		return lift:Lerp(touch, ease((t - LIFT) / (TOUCH - LIFT)))
	elseif t < LEAVE then
		-- Pressed in: a short push along the injector.
		local press = math.sin(math.pi * (t - TOUCH) / (LEAVE - TOUCH))
		return touch + direction * (0.03 * press)
	end
	return touch:Lerp(context.support, ease((t - LEAVE) / (1 - LEAVE)))
end

-- The injector in the hand and its click, for `t` (nil: none).
-- `firstPerson` (0..1): how far towards the grip-end hold (VIEW_GRIP).
function InjectAnimation.update(character: Model, t: number?, firstPerson: number?)
	local carry = carries[character]
	if t == nil or not carry then
		if carry then
			release(character)
		end
		return
	end
	-- The sounds, made at the cast's start and started soundLead before the
	-- click (heard even without the injector model). The effect lasts
	-- `duration` from the contact (as MovementController).
	if not carry.primed then
		carry.primed = true
		carry.startVoice, carry.sounds = prepareVoice(character, carry.start + AbilityConfig.contactDelay(ABILITY) + ABILITY.duration)
	end
	if t >= VOICE and not carry.voiced then
		carry.voiced = true
		if carry.startVoice then
			carry.startVoice()
		end
	end
	if not carry.model then
		equip(character, carry)
		if not carry.model then
			return
		end
	end
	if carry.hold then
		carry.hold.C0 = GRIP_OFFSET:Lerp(VIEW_GRIP, math.clamp(firstPerson or 0, 0, 1))
	end
	local pressed = t >= TOUCH
	if carry.plunger then
		carry.plunger.weld.C0 = CFrame.new(0, 0, if pressed then PLUNGER_TRAVEL else 0) * carry.plunger.base
	end
	local drain = ease((t - TOUCH) / (LEAVE - TOUCH))
	local level = 1 - (1 - DRAIN_LEVEL) * drain
	local liquid = carry.liquid
	local liquidPart = liquid and liquid.weld.Part1
	if liquid and liquidPart then
		local axis = carry.liquidAxis
		local height = carry.liquidSize:Dot(axis)
		liquidPart.Size = carry.liquidSize - axis * (height * (1 - level))
		liquid.weld.C0 = CFrame.new(0, -height * (1 - level) / 2, 0) * liquid.base
		local edge = carry.edge
		local edgePart = edge and edge.weld.Part1
		if edge and edgePart then
			-- The glowing edge rides the level down, narrower lower in the tube.
			edge.weld.C0 = CFrame.new(0, -height * (1 - level), 0) * edge.base
			local width = carry.edgeSize:Dot(carry.edgeAxis)
			edgePart.Size = carry.edgeSize - carry.edgeAxis * (width * 0.38 * drain)
		end
	end
	for index, light in carry.lights do
		if t >= TOUCH + (index - 1) * FRAME and light.Material ~= Enum.Material.SmoothPlastic then
			light.Material = Enum.Material.SmoothPlastic
			light.Color = LIGHT_OFF
		end
	end
	carry.clicked = carry.clicked or pressed
end

-- Drops every carry (ShooterAnimation disabled).
function InjectAnimation.reset()
	for character in carries do
		release(character)
	end
	table.clear(seen)
	table.clear(predicted)
	AdrenalineFX.reset()
end

-- A character is gone.
function InjectAnimation.forget(character: Model)
	release(character)
	seen[character] = nil
	predicted[character] = nil
end

return InjectAnimation
