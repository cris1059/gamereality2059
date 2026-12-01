--!strict

-- Camera moves between the menu scenes: the title's swoop onto the lobby /
-- MORPHLAB and the hub <-> MORPHLAB push-in / pull-back. A curve from one view
-- to another (bent by `lift`; straight with zero), eased in and out, landing
-- exactly on the target view so the next scene's camera takes over without
-- a jump.

local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local CameraFlight = {}

-- How far ahead of each view its look point sits (studs).
local LOOK_AHEAD = 19

-- Smootherstep: leaves and lands gently.
function CameraFlight.ease(progress: number): number
	local p = math.clamp(progress, 0, 1)
	return p * p * p * (p * (p * 6 - 15) + 10)
end

-- The camera at `alpha` (already eased, 0..1) along the curve from
-- `fromPosition` looking at `fromLook` to `target`, bent towards `control`.
function CameraFlight.frame(fromPosition: Vector3, fromLook: Vector3, target: CFrame, control: Vector3, alpha: number): CFrame
	if alpha >= 1 then
		return target
	end
	local a = fromPosition:Lerp(control, alpha)
	local b = control:Lerp(target.Position, alpha)
	local look = fromLook:Lerp(target.Position + target.LookVector * LOOK_AHEAD, alpha)
	return CFrame.lookAt(a:Lerp(b, alpha), look)
end

-- A close-up of a menu avatar (AvatarPreview model, facing its scene's
-- camera): `distance` studs in front of it, the eye `height` above its root,
-- looking at `lookHeight` above the root. The same framing in two scenes
-- matches, so a scene swap at the close-up barely shows.
function CameraFlight.closeUp(model: Model?, distance: number, height: number, lookHeight: number): CFrame?
	local root = model and model:FindFirstChild("HumanoidRootPart")
	if not root or not root:IsA("BasePart") then
		return nil
	end
	local base = root.CFrame
	local flat = Vector3.new(base.LookVector.X, 0, base.LookVector.Z)
	local forward = if flat.Magnitude > 1e-3 then flat.Unit else -Vector3.zAxis
	local eye = base.Position + forward * distance + Vector3.new(0, height, 0)
	return CFrame.lookAt(eye, base.Position + Vector3.new(0, lookHeight, 0))
end

-- Yields while the current camera flies from its view to `target` (field of
-- view to `fov`) over `seconds`; `lift` bends the path from its midpoint.
-- Whatever drove the camera before must be paused by the caller.
function CameraFlight.fly(target: CFrame, fov: number, seconds: number, lift: Vector3)
	local camera = Workspace.CurrentCamera
	if not camera then
		return
	end
	local from = camera.CFrame
	local fromFov = camera.FieldOfView
	local fromLook = from.Position + from.LookVector * LOOK_AHEAD
	local control = (from.Position + target.Position) * 0.5 + lift
	local started = os.clock()
	while true do
		local progress = math.clamp((os.clock() - started) / seconds, 0, 1)
		local eased = CameraFlight.ease(progress)
		if camera.CameraType ~= Enum.CameraType.Scriptable then
			camera.CameraType = Enum.CameraType.Scriptable
		end
		camera.CFrame = CameraFlight.frame(from.Position, fromLook, target, control, eased)
		camera.FieldOfView = fromFov + (fov - fromFov) * eased
		if progress >= 1 then
			break
		end
		RunService.RenderStepped:Wait()
	end
end

return CameraFlight
