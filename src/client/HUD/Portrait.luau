--!strict

-- The character portrait inside the health module: by default a live 3D
-- bust of the player's own avatar (a copy in a ViewportFrame, framed on head
-- and shoulders, that takes the real character's pose every frame: head
-- turns, aim, crouch, slide, the ability's injection), so every outfit, hair
-- and implant shows and it moves with the game. If
-- HUDConfig.Portrait.Images has art for the class, that image is used
-- instead (one per state). States change the framing and the light:
--   normal   - steady cool light, straight framing
--   gloat    - closer, slightly low and turned, violet key light
--   critical - red light, darker ambient, head lowered (the glitch is drawn
--              by the health module on top)

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local RunGait = require(ReplicatedStorage:WaitForChild("CyberpunkOnline").Combat.RunGait)
local RunPose = require(script.Parent.Parent.Combat.RunPose)
local HUDConfig = require(script.Parent.HUDConfig)

local Portrait = {}
Portrait.__index = Portrait

export type State = "normal" | "gloat" | "critical"

-- One joint of the copy and the live one it follows (nil: kept at rest).
type Joint = {
	name: string,
	part0: BasePart,
	part1: BasePart,
	c0: CFrame,
	c1: CFrame,
	live: (Motor6D | AnimationConstraint)?,
	shoulder: boolean,
	forward: boolean, -- part1 placed from part0 (false: the other way)
}
type Piece = { base: BasePart, piece: BasePart, offset: CFrame }

local SHOULDERS = { LeftShoulder = true, RightShoulder = true }
-- Camera this close to the head = first person (as ShooterCamera).
local FIRST_PERSON_RANGE = 1.5
-- The framing follows this share of the head's move (the rest shows as
-- movement inside the frame), easing at FOLLOW_SPEED.
local FOLLOW_SHARE = 0.75
local FOLLOW_SPEED = 6

type Look = { distance: number, height: number, yaw: number, pitch: number, light: Color3, ambient: Color3 }

local LOOKS: { [string]: Look } = {
	normal = { distance = 4.6, height = -0.1, yaw = 20, pitch = 4, light = Color3.fromRGB(215, 240, 255), ambient = Color3.fromRGB(120, 136, 156) },
	gloat = { distance = 3.9, height = -0.15, yaw = 28, pitch = 10, light = Color3.fromRGB(200, 150, 255), ambient = Color3.fromRGB(96, 84, 140) },
	critical = { distance = 4.4, height = 0.0, yaw = 14, pitch = -6, light = Color3.fromRGB(255, 110, 125), ambient = Color3.fromRGB(96, 58, 66) },
}

local STRIP = { "LuaSourceContainer", "Tool", "Sound", "ForceField", "BillboardGui", "ParticleEmitter", "Trail", "Beam" }

function Portrait.new(parent: GuiObject, size: Vector2, position: Vector2, zIndex: number)
	local viewport = Instance.new("ViewportFrame")
	viewport.Name = "PortraitView"
	viewport.BackgroundTransparency = 1
	viewport.Size = UDim2.fromOffset(size.X, size.Y)
	viewport.Position = UDim2.fromOffset(position.X, position.Y)
	viewport.ZIndex = zIndex
	viewport.LightDirection = Vector3.new(-0.6, -0.4, -0.7)
	viewport.Parent = parent
	local world = Instance.new("WorldModel")
	world.Parent = viewport
	local camera = Instance.new("Camera")
	camera.FieldOfView = 30
	camera.Parent = viewport
	viewport.CurrentCamera = camera

	local image = Instance.new("ImageLabel")
	image.Name = "PortraitArt"
	image.BackgroundTransparency = 1
	image.Size = viewport.Size
	image.Position = viewport.Position
	image.ScaleType = Enum.ScaleType.Crop
	image.ZIndex = zIndex
	image.Visible = false
	image.Parent = parent

	return setmetatable({
		_viewport = viewport,
		_world = world,
		_camera = camera,
		_image = image,
		_model = nil :: Model?,
		_source = nil :: Model?, -- the real character the copy follows
		_joints = {} :: { Joint },
		_held = {} :: { Piece },
		_accessories = {} :: { Piece },
		_restHead = nil :: Vector3?, -- the copy's head and face at rest (framing)
		_restFront = Vector3.new(0, 0, -1),
		_follow = Vector3.zero, -- how far the framing has followed the head
		_classId = "",
		_state = "normal" :: State,
		_look = table.clone(LOOKS.normal),
	}, Portrait)
end

-- The art configured for the current class and state, if any.
function Portrait:_art(): string?
	local images = HUDConfig.Portrait.Images[self._classId]
	if not images then
		return nil
	end
	return (images :: any)[self._state] or images.normal
end

-- Pairs every instance of `copy` with its original in `real` (same name and
-- class, in order), so the copy's joints can read the live ones.
local function pairUp(real: Instance, copy: Instance, twins: { [Instance]: Instance })
	local used: { [Instance]: boolean } = {}
	local originals = real:GetChildren()
	for _, child in copy:GetChildren() do
		for _, original in originals do
			if not used[original] and original.Name == child.Name and original.ClassName == child.ClassName then
				used[original] = true
				twins[child] = original
				pairUp(original, child, twins)
				break
			end
		end
	end
end

-- A copy of `character` for the bust (rebuilt on respawn or a new outfit),
-- posed live after the real one every frame (Update).
function Portrait:SetCharacter(character: Model?, classId: string?)
	self._classId = classId or ""
	self._source = nil
	self._joints = {}
	self._held = {}
	self._accessories = {}
	if self._model then
		self._model:Destroy()
		self._model = nil
	end
	local art = self:_art()
	self._image.Visible = art ~= nil
	self._viewport.Visible = art == nil
	if art then
		self._image.Image = art
		return
	end
	if not character then
		return
	end
	local wasArchivable = character.Archivable
	character.Archivable = true
	local ok, copy = pcall(function()
		return character:Clone()
	end)
	character.Archivable = wasArchivable
	if not ok or not copy then
		return
	end
	local twins: { [Instance]: Instance } = {}
	pairUp(character, copy, twins)
	for _, descendant in copy:GetDescendants() do
		for _, className in STRIP do
			if descendant:IsA(className) then
				descendant:Destroy()
				break
			end
		end
	end
	-- The joints, walked out from the root: avatars use Motor6Ds
	-- (Part1 = Part0 * C0 * Transform * C1^-1) or AnimationConstraints /
	-- RigidConstraints (Part1 = Attachment0 * Transform * Attachment1^-1).
	-- Each keeps the live joint it copies (its Transform is the real pose).
	local found: { Joint } = {}
	for _, descendant in copy:GetDescendants() do
		if descendant:IsA("BasePart") then
			descendant.Anchored = true
			descendant.LocalTransparencyModifier = 0
		elseif descendant:IsA("Motor6D") and descendant.Part0 and descendant.Part1 then
			local motor = descendant
			local live = twins[motor]
			table.insert(found, {
				name = motor.Name,
				part0 = motor.Part0 :: BasePart,
				part1 = motor.Part1 :: BasePart,
				c0 = motor.C0,
				c1 = motor.C1,
				live = if live and live:IsA("Motor6D") then live else nil,
				shoulder = SHOULDERS[motor.Name] == true,
				forward = true,
			})
		elseif descendant:IsA("AnimationConstraint") or descendant:IsA("RigidConstraint") then
			local a0, a1 = descendant.Attachment0, descendant.Attachment1
			local p0 = a0 and a0.Parent
			local p1 = a1 and a1.Parent
			if a0 and a1 and p0 and p1 and p0:IsA("BasePart") and p1:IsA("BasePart") then
				local live = twins[descendant]
				table.insert(found, {
					name = descendant.Name,
					part0 = p0,
					part1 = p1,
					c0 = a0.CFrame,
					c1 = a1.CFrame,
					live = if live and live:IsA("AnimationConstraint") then live else nil,
					shoulder = SHOULDERS[descendant.Name] == true,
					forward = true,
				})
			end
		end
	end
	local rootPart = copy:FindFirstChild("HumanoidRootPart")
	local placed: { [BasePart]: boolean } = {}
	if rootPart and rootPart:IsA("BasePart") then
		placed[rootPart] = true
	end
	local ordered: { Joint } = {}
	for _ = 1, #found do
		local progress = false
		for _, joint in found do
			if placed[joint.part0] and not placed[joint.part1] then
				placed[joint.part1] = true
				table.insert(ordered, joint)
				progress = true
			elseif placed[joint.part1] and not placed[joint.part0] then
				joint.forward = false
				placed[joint.part0] = true
				table.insert(ordered, joint)
				progress = true
			end
		end
		if not progress then
			break
		end
	end
	self._joints = ordered
	-- Pieces held by WeldConstraints (implants, outfit parts) keep their
	-- offset from the part they are welded to (offsets taken as cloned).
	for _, constraint in copy:GetDescendants() do
		if constraint:IsA("WeldConstraint") and constraint.Part0 and constraint.Part1 then
			table.insert(self._held, { base = constraint.Part0, piece = constraint.Part1, offset = constraint.Part0.CFrame:ToObjectSpace(constraint.Part1.CFrame) })
		end
	end
	-- Accessories follow the part they are welded to.
	for _, accessory in copy:GetChildren() do
		if accessory:IsA("Accessory") then
			local handle = accessory:FindFirstChild("Handle")
			local weld = handle and handle:FindFirstChildWhichIsA("Weld")
			if handle and handle:IsA("BasePart") and weld and weld.Part0 and weld.Part1 then
				local other = if weld.Part0 == handle then weld.Part1 else weld.Part0
				local offset = if weld.Part0 == handle then weld.C1 * weld.C0:Inverse() else weld.C0 * weld.C1:Inverse()
				table.insert(self._accessories, { base = other, piece = handle, offset = offset })
			end
		end
	end
	local humanoid = copy:FindFirstChildOfClass("Humanoid")
	if humanoid then
		humanoid.DisplayDistanceType = Enum.HumanoidDisplayDistanceType.None
		humanoid.HealthDisplayType = Enum.HumanoidHealthDisplayType.AlwaysOff
	end
	if rootPart and rootPart:IsA("BasePart") then
		rootPart.CFrame = CFrame.identity
	end
	-- Framed once on the rest pose: the live pose then moves inside the frame.
	self:_pose(false)
	local head = copy:FindFirstChild("Head")
	if head and head:IsA("BasePart") then
		local faceFront = head:FindFirstChild("FaceFrontAttachment")
		local front = if faceFront and faceFront:IsA("Attachment") then faceFront.WorldPosition - head.Position else head.CFrame.LookVector
		self._restHead = head.Position
		self._restFront = front
		self._follow = Vector3.zero
	end
	copy.Parent = self._world
	self._model = copy
	self._source = character
	self:_frame()
end

-- What first person takes out of the real pose (ShooterAnimation keeps the
-- camera steady), put back on the copy so it moves as seen from outside:
-- the run's hunch (RunPose.hunchPose: the hips sink and tip, the chest bends
-- and bobs with each stride, the body rolls into turns, the head held up),
-- in studs / degrees.
type Hunch = { drop: number, hips: number, chest: number, roll: number }

-- Places every part from the joints: the live pose (`live`) or the rest one.
-- In first person (`hunch` given) the real shoulders slide the arms out to
-- the weapon and the waist cancels the hips' bounce: the copy keeps only
-- their turn, and gets the hunch back.
function Portrait:_pose(live: boolean, hunch: Hunch?)
	for _, joint in self._joints do
		local transform = CFrame.identity
		local source = joint.live
		if live and source and source.Parent then
			transform = source.Transform
			if hunch then
				if joint.shoulder then
					transform = transform.Rotation
				elseif joint.name == "Root" then
					transform = CFrame.new(0, -hunch.drop, 0) * transform * CFrame.Angles(-math.rad(hunch.hips), 0, math.rad(hunch.roll * 0.5))
				elseif joint.name == "Waist" then
					transform = transform.Rotation * CFrame.Angles(-math.rad(hunch.chest), 0, math.rad(hunch.roll))
				elseif joint.name == "Neck" then
					local bend = (hunch.hips + hunch.chest) * RunGait.GAIT.hunchHead
					transform *= CFrame.Angles(math.rad(bend), 0, -math.rad(hunch.roll * 0.6))
				end
			end
		end
		if joint.forward then
			joint.part1.CFrame = joint.part0.CFrame * joint.c0 * transform * joint.c1:Inverse()
		else
			joint.part0.CFrame = joint.part1.CFrame * joint.c1 * transform:Inverse() * joint.c0:Inverse()
		end
	end
	for _, entry in self._held do
		entry.piece.CFrame = entry.base.CFrame * entry.offset
	end
	for _, entry in self._accessories do
		entry.piece.CFrame = entry.base.CFrame * entry.offset
	end
end

-- Each frame (HUD step): the bust takes the real character's pose (head
-- turns, breathing, aim, crouch, slide, the PULSO injection), and the camera
-- follows part of the head's move so the bust stays in frame. Kept as it is
-- once the character dies or is gone.
function Portrait:Update(deltaTime: number)
	local source = self._source
	local model = self._model
	if not source or not model or not source.Parent then
		return
	end
	local humanoid = source:FindFirstChildOfClass("Humanoid")
	if humanoid and humanoid.Health <= 0 then
		return
	end
	local camera = Workspace.CurrentCamera
	local realHead = source:FindFirstChild("Head")
	local firstPerson = camera ~= nil and realHead ~= nil and realHead:IsA("BasePart")
		and (camera.CFrame.Position - realHead.Position).Magnitude <= FIRST_PERSON_RANGE
	local hunch: Hunch? = nil
	if firstPerson then
		local track = RunPose.trackOf(source)
		local drop, hips, chest, roll = 0, 0, 0, 0
		if track then
			drop, hips, chest, roll = RunPose.hunchPose(track, 1)
		end
		hunch = { drop = drop, hips = hips, chest = chest, roll = roll }
	end
	self:_pose(true, hunch)
	local head = model:FindFirstChild("Head")
	local restHead = self._restHead
	if head and head:IsA("BasePart") and restHead then
		local target = (head.Position - restHead) * FOLLOW_SHARE
		self._follow += (target - self._follow) * (1 - math.exp(-FOLLOW_SPEED * deltaTime))
		self:_frame()
	end
end

-- Camera on head and shoulders for the current look: aimed at the head at
-- rest plus the share of its live move followed so far.
function Portrait:_frame()
	local restHead = self._restHead
	if not self._model or not restHead then
		return
	end
	local look = self._look
	-- Where the face points at rest (the head's FaceFrontAttachment on R15,
	-- else its LookVector); flattened so the bust stays upright.
	local front = self._restFront
	front = Vector3.new(front.X, 0, front.Z)
	front = if front.Magnitude > 1e-3 then front.Unit else Vector3.new(0, 0, -1)
	local target = restHead + self._follow + Vector3.new(0, -0.35 + look.height, 0)
	local facing = CFrame.lookAt(Vector3.zero, front)
	local orbit = facing * CFrame.Angles(0, math.rad(look.yaw), 0) * CFrame.Angles(math.rad(look.pitch), 0, 0)
	local offset = orbit:VectorToWorldSpace(Vector3.new(0, 0, -look.distance))
	self._camera.CFrame = CFrame.lookAt(target + offset, target)
	-- Key light from the camera's side, a little above and to one side, so
	-- the face is lit whatever way the avatar faces.
	local side = orbit:VectorToWorldSpace(Vector3.new(1, 0, 0))
	self._viewport.LightDirection = (-offset.Unit + Vector3.new(0, -0.55, 0) + side * 0.35).Unit
	self._viewport.LightColor = look.light
	self._viewport.Ambient = look.ambient
end

-- Eases framing and light to `state` over `seconds`.
function Portrait:SetState(state: State)
	if self._state == state then
		return
	end
	self._state = state
	local art = self:_art()
	if art then
		self._image.Image = art
	end
	local from = table.clone(self._look)
	local to = LOOKS[state]
	local duration = HUDConfig.Portrait.TransitionTime
	local started = os.clock()
	task.spawn(function()
		while self._state == state do
			local t = math.clamp((os.clock() - started) / duration, 0, 1)
			local e = 1 - (1 - t) * (1 - t)
			self._look = {
				distance = from.distance + (to.distance - from.distance) * e,
				height = from.height + (to.height - from.height) * e,
				yaw = from.yaw + (to.yaw - from.yaw) * e,
				pitch = from.pitch + (to.pitch - from.pitch) * e,
				light = from.light:Lerp(to.light, e),
				ambient = from.ambient:Lerp(to.ambient, e),
			}
			self:_frame()
			if t >= 1 then
				break
			end
			task.wait()
		end
	end)
end

-- Tint over the portrait (the critical glitch flickers it).
function Portrait:SetTint(color: Color3)
	self._viewport.ImageColor3 = color
	self._image.ImageColor3 = color
end

-- Small sideways jolt of the picture (glitch), in design pixels.
function Portrait:SetOffset(offset: Vector2, base: Vector2)
	local position = UDim2.fromOffset(base.X + offset.X, base.Y + offset.Y)
	self._viewport.Position = position
	self._image.Position = position
end

function Portrait:Destroy()
	self._viewport:Destroy()
	self._image:Destroy()
end

return Portrait
