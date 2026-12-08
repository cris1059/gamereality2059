--!strict

-- Keeps the camera out of walls. The shoulder rig (FreeRoamController) moves
-- the camera after Roblox's own camera, and Roblox's occlusion stops only at
-- visible solid parts. Every map's walls are invisible colliders under visual
-- meshes, so before this the camera went straight through them: into the
-- concrete, showing the far side.
-- The camera is a sphere swept along each move. It stops at anything the
-- player collides with: CanCollide parts, visible or not, in the city or in a
-- match map. These pass: characters and other humanoids, so a body behind you
-- does not pull the view in; and the invisible lids over the maps
-- (ShotPassThrough), which only keep players off the roofs.

local Players = game:GetService("Players")
local Workspace = game:GetService("Workspace")

local ShotPassThrough = require(script.Parent.ShotPassThrough)

local CameraCollision = {}

-- Radius of the camera sphere: wider than the near plane, so the view does
-- not cut into a wall it runs alongside.
CameraCollision.RADIUS = 0.45
-- Extra room left in front of what stopped the sphere.
CameraCollision.GAP = 0.1
-- Humanoids skipped in one move before giving up (the move is then kept).
local MAX_SKIPS = 6

local function humanoidModel(part: BasePart): Model?
	local model = part:FindFirstAncestorOfClass("Model")
	while model do
		if model:FindFirstChildOfClass("Humanoid") then
			return model
		end
		model = model:FindFirstAncestorOfClass("Model")
	end
	return nil
end

-- Params for one frame: solid parts only, every player's character left out,
-- in the shot group so the lids let the camera through.
function CameraCollision.params(): RaycastParams
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.RespectCanCollide = true
	params.IgnoreWater = true
	local characters = {}
	for _, player in Players:GetPlayers() do
		if player.Character then
			table.insert(characters, player.Character)
		end
	end
	params.FilterDescendantsInstances = characters
	return ShotPassThrough.apply(params)
end

-- How far the camera can move from `origin` along `offset`: `offset` when
-- nothing is in the way, otherwise as far as the sphere gets, minus GAP.
function CameraCollision.clamp(origin: Vector3, offset: Vector3, params: RaycastParams?): Vector3
	local length = offset.Magnitude
	if not params or length < 1e-3 then
		return offset
	end
	for _ = 1, MAX_SKIPS do
		local hit = Workspace:Spherecast(origin, CameraCollision.RADIUS, offset, params)
		if not hit then
			return offset
		end
		local body = humanoidModel(hit.Instance)
		if not body then
			return offset * (math.max(hit.Distance - CameraCollision.GAP, 0) / length)
		end
		params:AddToFilter(body)
	end
	return offset
end

return table.freeze(CameraCollision)
