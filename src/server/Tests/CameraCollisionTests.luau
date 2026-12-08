--!strict

-- Camera collision (shared/Combat/CameraCollision): the shoulder camera stops
-- before invisible colliders, as in the match maps, and grazing a wall keeps
-- its distance. Characters, other humanoids, non-colliding visuals and the
-- map lids let it through. Built on a test stand high above the world,
-- removed at the end.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerStorage = game:GetService("ServerStorage")
local Workspace = game:GetService("Workspace")
local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local CameraCollision = require(root.Combat.CameraCollision)
local ShotPassThrough = require(root.Combat.ShotPassThrough)

local CameraCollisionTests = {}

local BASE = Vector3.new(0, 6000, 0)

local function expect(condition: boolean, message: string)
	if not condition then
		error("Camera collision test failed: " .. message, 2)
	end
end

local function block(parent: Instance, name: string, center: Vector3, size: Vector3, collide: boolean): Part
	local part = Instance.new("Part")
	part.Name = name
	part.Anchored = true
	part.Size = size
	part.Position = BASE + center
	part.CanCollide = collide
	part.Transparency = 1
	part.Parent = parent
	return part
end

function CameraCollisionTests.run(): { passed: number, total: number }
	local passed = 0
	local total = 0
	local function case(name: string, body: () -> ())
		total += 1
		local ok, problem = pcall(body)
		if ok then
			passed += 1
		else
			warn("[REALITY 2059] Camera collision / " .. name .. ": " .. tostring(problem))
		end
	end

	local stand = Instance.new("Folder")
	stand.Name = "_R2059CameraCollisionTest"
	stand.Parent = Workspace
	-- An invisible collider 1 stud thick, its near face 5 studs ahead on +X.
	block(stand, "Pared", Vector3.new(5.5, 0, 0), Vector3.new(1, 20, 20), true)
	local expected = 5 - CameraCollision.RADIUS - CameraCollision.GAP

	case("stops before an invisible collider", function()
		local moved = CameraCollision.clamp(BASE, Vector3.new(10, 0, 0), CameraCollision.params())
		expect(math.abs(moved.X - expected) < 0.05, string.format("moved %.2f, expected %.2f", moved.X, expected))
		expect(moved.Y == 0 and moved.Z == 0, "keeps the direction")
	end)

	case("a free move is kept", function()
		local offset = Vector3.new(-7, 1, 2)
		expect(CameraCollision.clamp(BASE, offset, CameraCollision.params()) == offset, "nothing in the way")
	end)

	case("grazing a wall keeps the radius", function()
		-- Almost along the wall, from 1 stud off its face to 0.2 off: a ray
		-- would never touch it, the sphere stops a radius away.
		local origin = BASE + Vector3.new(4, 0, -6)
		local offset = Vector3.new(0.8, 0, 12)
		local moved = CameraCollision.clamp(origin, offset, CameraCollision.params())
		local face = 5 - CameraCollision.RADIUS
		expect(moved.Magnitude < offset.Magnitude - 1, string.format("moved %.2f of %.2f", moved.Magnitude, offset.Magnitude))
		expect(4 + moved.X <= face + 0.01, string.format("ended %.2f studs off the face", 5 - (4 + moved.X)))
	end)

	case("visuals, humanoids and lids let it through", function()
		local origin = BASE + Vector3.new(0, 0, 30)
		block(stand, "Visual", Vector3.new(3, 0, 30), Vector3.new(1, 6, 6), false)
		local dummy = Instance.new("Model")
		dummy.Name = "Dummy"
		block(dummy, "Torso", Vector3.new(6, 0, 30), Vector3.new(2, 2, 1), true)
		Instance.new("Humanoid").Parent = dummy
		dummy.Parent = stand
		local lid = block(stand, "Techo", Vector3.new(9, 0, 30), Vector3.new(1, 6, 6), true)
		ShotPassThrough.mark(lid)
		local far = block(stand, "Fondo", Vector3.new(12.5, 0, 30), Vector3.new(1, 6, 6), true)
		expect(far.CanCollide, "stand")
		local moved = CameraCollision.clamp(origin, Vector3.new(20, 0, 0), CameraCollision.params())
		local stop = 12 - CameraCollision.RADIUS - CameraCollision.GAP
		expect(math.abs(moved.X - stop) < 0.05, string.format("moved %.2f, expected %.2f (stopped at the back wall)", moved.X, stop))
	end)

	case("built maps: every collider stops the camera", function()
		local maps = ServerStorage:FindFirstChild("Maps")
		local checked = 0
		for _, name in { "ElAliviadero", "FrostZero", "PlazaDesvelo" } do
			local map = maps and maps:FindFirstChild(name)
			local geometry = map and map:FindFirstChild("Geometry")
			if geometry then
				local solid = 0
				for _, part in geometry:GetDescendants() do
					if part:IsA("BasePart") and part.Name ~= "Techo" then
						expect(part.CanCollide, name .. "/" .. part.Name .. " does not collide")
						solid += 1
					end
				end
				expect(solid > 0, name .. " has colliders")
				checked += 1
			end
		end
		expect(checked == 3, "3 built maps, found " .. checked)
	end)

	stand:Destroy()
	return { passed = passed, total = total }
end

return CameraCollisionTests
