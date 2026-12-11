--!strict

-- The local player's locomotion as an Animation Graph
-- (AnimationConfig.LocomotionGraph). While its assetId is "" this does
-- nothing and Roblox's Animate plays walk / run / jump as always.
-- With an id: on each character the default Animate is switched off, the
-- graph is loaded on the Animator and played (Core priority, looped), and
-- every frame (PreAnimation) its parameters (LocomotionParams) are set with
-- AnimationTrack:SetParameter, only the ones that changed. Tracks played on
-- the own character replicate, and so do graph parameters (automatic
-- authority: the owning client sets them), so everyone sees the same.
-- If the graph does not load, Animate is switched back on (warning once).
-- The procedural poses (RunPose, AirPose, ShooterAnimation...) keep
-- layering over the graph through the joints' Transform, as over Animate.

local ContentProvider = game:GetService("ContentProvider")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local AnimationConfig = require(root.Config.AnimationConfig)
local LocomotionParams = require(root.Combat.LocomotionParams)

local GRAPH = AnimationConfig.LocomotionGraph
local GROUNDED = table.freeze({
	[Enum.HumanoidStateType.Running] = true,
	[Enum.HumanoidStateType.RunningNoPhysics] = true,
	[Enum.HumanoidStateType.Landed] = true,
})

local LocomotionGraph = {}

local connections: { RBXScriptConnection } = {}
local frame: RBXScriptConnection? = nil
local warned = false

local function warnOnce(message: string)
	if not warned then
		warned = true
		warn("[LocomotionGraph] " .. message .. " — se usa el Animate por defecto")
	end
end

local function setAnimate(character: Model, enabled: boolean)
	local animate = character:FindFirstChild("Animate")
	if animate and animate:IsA("LocalScript") then
		animate.Enabled = enabled
	end
end

local function attach(character: Model)
	if frame then
		frame:Disconnect()
		frame = nil
	end
	local humanoid = character:WaitForChild("Humanoid", 10)
	local rootPart = character:WaitForChild("HumanoidRootPart", 10)
	local animator = humanoid and humanoid:WaitForChild("Animator", 10)
	if not humanoid or not humanoid:IsA("Humanoid") or not rootPart or not rootPart:IsA("BasePart") or not animator or not animator:IsA("Animator") then
		return
	end
	local animation = Instance.new("Animation")
	animation.AnimationId = GRAPH.assetId
	local loaded = true
	ContentProvider:PreloadAsync({ animation }, function(_, status)
		loaded = status == Enum.AssetFetchStatus.Success
	end)
	if not loaded or character.Parent == nil then
		warnOnce("no se pudo cargar " .. GRAPH.assetId)
		return
	end
	local ok, track = pcall(function()
		return animator:LoadAnimation(animation)
	end)
	if not ok or not track then
		warnOnce("LoadAnimation falló: " .. tostring(track))
		return
	end
	local defaults = track:GetParameterDefaults()
	local missing = {}
	for name in GRAPH.parameters do
		if defaults[name] == nil then
			table.insert(missing, name)
		end
	end
	if next(defaults) == nil then
		warnOnce(GRAPH.assetId .. " no es un grafo con parámetros")
		track:Destroy()
		return
	end
	if #missing > 0 then
		table.sort(missing)
		warn("[LocomotionGraph] el grafo no declara: " .. table.concat(missing, ", "))
	end

	-- Take over from Animate.
	setAnimate(character, false)
	for _, playing in animator:GetPlayingAnimationTracks() do
		if playing.Priority == Enum.AnimationPriority.Core or playing.Priority == Enum.AnimationPriority.Idle or playing.Priority == Enum.AnimationPriority.Movement then
			playing:Stop(GRAPH.fadeIn)
		end
	end
	track.Priority = GRAPH.priority
	track.Looped = true
	track:Play(GRAPH.fadeIn)

	local last: { [string]: number | boolean } = {}
	frame = RunService.PreAnimation:Connect(function()
		if character.Parent == nil or humanoid.Health <= 0 then
			return
		end
		local tool = character:FindFirstChildOfClass("Tool")
		local params = LocomotionParams.compute({
			velocity = rootPart.AssemblyLinearVelocity,
			facing = rootPart.CFrame,
			grounded = GROUNDED[humanoid:GetState()] == true,
			crouching = character:GetAttribute("Crouching") == true,
			sliding = character:GetAttribute("Sliding") == true,
			aiming = character:GetAttribute("Aiming") == true,
			armed = tool ~= nil and tool:FindFirstChild("Handle") ~= nil,
		})
		for name, value in params do
			if last[name] ~= value then
				last[name] = value
				track:SetParameter(name, value)
			end
		end
	end)
	character.Destroying:Once(function()
		if frame then
			frame:Disconnect()
			frame = nil
		end
	end)
end

-- Whether a graph is configured (else this module does nothing).
function LocomotionGraph.configured(): boolean
	return string.match(GRAPH.assetId, "^rbxassetid://%d+$") ~= nil
end

function LocomotionGraph.start()
	if #connections > 0 or not LocomotionGraph.configured() then
		return
	end
	local player = Players.LocalPlayer
	table.insert(connections, player.CharacterAdded:Connect(function(character)
		task.spawn(attach, character)
	end))
	if player.Character then
		task.spawn(attach, player.Character)
	end
end

function LocomotionGraph.stop()
	for _, connection in connections do
		connection:Disconnect()
	end
	table.clear(connections)
	if frame then
		frame:Disconnect()
		frame = nil
	end
	local character = Players.LocalPlayer.Character
	if character then
		setAnimate(character, true)
	end
end

return LocomotionGraph
