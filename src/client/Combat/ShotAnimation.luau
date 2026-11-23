--!strict

-- What a weapon does on each shot, for any shooter (local and others), on
-- this client only:
--   * the slide (pistol) or the bolt carrier with its charging handle
--     (rifle) — the part on the "BoltJoint" Motor6D (WeaponModels) — slams
--     back and returns;
--   * a brass casing flies out of the ejection port to the right, spinning,
--     bounces on the floor and fades away.
-- The reload (ReloadAnimation) drives the same joint; no shot fires during it.

local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local Workspace = game:GetService("Workspace")

local ShotAnimation = {}

local CYCLE = table.freeze({
	back = 0.022, -- seconds to slam back
	home = 0.065, -- seconds to return
})
-- Per weapon class: how far the slide / carrier travels (studs) and the
-- casing (length, diameter in studs).
local CLASS = table.freeze({
	pistol = table.freeze({ travel = 0.17, length = 0.085, diameter = 0.036 }),
	rifle = table.freeze({ travel = 0.15, length = 0.16, diameter = 0.045 }),
})
local CASING_COLOR = Color3.fromRGB(196, 146, 58)
local CASING_LIFE = 2.4
local MAX_CASINGS = 40

type Cycle = { motor: Motor6D, start: number, travel: number, direction: Vector3 }

local cycles: { [Motor6D]: Cycle } = {}
local casings: { BasePart } = {}
local folder: Folder? = nil
local connection: RBXScriptConnection? = nil

local function classOf(tool: Tool): typeof(CLASS.pistol)
	return if tool:GetAttribute("WeaponClass") == "pistol" or tool:GetAttribute("PoseKind") == "pistol" then CLASS.pistol else CLASS.rifle
end

local function boltOf(tool: Tool): Motor6D?
	local found = tool:FindFirstChild("BoltJoint", true)
	return if found and found:IsA("Motor6D") and found.Part0 and found.Part1 then found else nil
end

local function step()
	local now = os.clock()
	for motor, cycle in cycles do
		local t = now - cycle.start
		local pull
		if t < CYCLE.back then
			pull = t / CYCLE.back
		elseif t < CYCLE.back + CYCLE.home then
			local u = (t - CYCLE.back) / CYCLE.home
			pull = 1 - u * u * (3 - 2 * u)
		else
			pull = 0
		end
		if motor.Parent then
			motor.Transform = CFrame.new(cycle.direction * (cycle.travel * pull))
		end
		if pull <= 0 and t >= CYCLE.back then
			cycles[motor] = nil
		end
	end
	if not next(cycles) and connection then
		connection:Disconnect()
		connection = nil
	end
end

-- Where the casing leaves: the ejection port on the right of the slide's
-- rear half (pistol), at the charging handle (rifle), or behind the muzzle.
local function ejectionPort(tool: Tool, grip: CFrame, bolt: Motor6D?, pistol: boolean): Vector3
	local barrel, up, right = grip.LookVector, grip.UpVector, grip.RightVector
	if bolt then
		local part = bolt.Part1 :: BasePart
		if pistol then
			local size = part.Size
			local function along(axis: Vector3): number
				local l = part.CFrame:VectorToObjectSpace(axis)
				return math.abs(l.X) * size.X + math.abs(l.Y) * size.Y + math.abs(l.Z) * size.Z
			end
			return part.Position - barrel * (along(barrel) * 0.2) + up * (along(up) * 0.35) + right * (along(right) * 0.5)
		end
		return part.Position + right * 0.03
	end
	local length = tool:GetAttribute("PoseLength")
	return (grip * CFrame.new(0.06, 0.12, -(if type(length) == "number" then length else 1.5) * 0.3)).Position
end

local function spawnCasing(at: Vector3, grip: CFrame, size: typeof(CLASS.pistol), carrier: Vector3)
	if not folder or not folder.Parent then
		local f = Instance.new("Folder")
		f.Name = "R2059Casings"
		f.Parent = Workspace
		folder = f
	end
	local barrel, up, right = grip.LookVector, grip.UpVector, grip.RightVector
	local casing = Instance.new("Part")
	casing.Name = "Casquillo"
	casing.Shape = Enum.PartType.Cylinder
	casing.Size = Vector3.new(size.length, size.diameter, size.diameter)
	casing.Color = CASING_COLOR
	casing.Material = Enum.Material.Metal
	casing.Reflectance = 0.1
	casing.CanQuery = false
	casing.CanTouch = false
	casing.CastShadow = false
	casing.CFrame = CFrame.fromMatrix(at, barrel, up)
	casing.Parent = folder
	local jitter = Vector3.new(math.random() - 0.5, math.random() - 0.5, math.random() - 0.5)
	casing.AssemblyLinearVelocity = carrier + right * (7 + math.random() * 2) + up * (4.5 + math.random() * 2) - barrel * 1.2 + jitter * 1.5
	casing.AssemblyAngularVelocity = up * (18 + math.random() * 10) + barrel * (math.random() - 0.5) * 20
	table.insert(casings, casing)
	while #casings > MAX_CASINGS do
		local oldest = table.remove(casings, 1)
		if oldest then
			oldest:Destroy()
		end
	end
	task.delay(CASING_LIFE - 0.6, function()
		if casing.Parent then
			TweenService:Create(casing, TweenInfo.new(0.6), { Transparency = 1 }):Play()
		end
	end)
	task.delay(CASING_LIFE, function()
		local index = table.find(casings, casing)
		if index then
			table.remove(casings, index)
		end
		casing:Destroy()
	end)
end

-- One shot of `tool`; `velocity`: the shooter's (the casing keeps it).
function ShotAnimation.fire(tool: Tool, velocity: Vector3?)
	-- Energy weapons (the VK-7) fire no cartridges and cycle nothing.
	if tool:GetAttribute("Energy") == true then
		return
	end
	local handle = tool:FindFirstChild("Handle")
	if not handle or not handle:IsA("BasePart") then
		return
	end
	local class = classOf(tool)
	local grip = handle.CFrame * tool.Grip
	local bolt = boltOf(tool)
	if bolt then
		-- Back along the barrel, in the joint's C0 space.
		local direction = bolt.C0:VectorToObjectSpace(-tool.Grip.LookVector)
		cycles[bolt] = { motor = bolt, start = os.clock(), travel = class.travel, direction = direction }
		if not connection then
			connection = RunService.PreSimulation:Connect(step)
		end
	end
	spawnCasing(ejectionPort(tool, grip, bolt, class == CLASS.pistol), grip, class, velocity or Vector3.zero)
end

return ShotAnimation
