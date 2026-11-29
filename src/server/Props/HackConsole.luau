--!strict

-- HACK CONSOLE: the objective both teams hack in the upcoming hack mode
-- (rules to come). Modelled in Blender: assets-source/props/HackConsole
-- (HackConsole.blend, exported as HackConsole.glb: seven meshes, one per
-- material, named HackConsole_<piece>).
-- After importing the GLB with File > Import 3D (any position, any unit),
-- run once in Studio's Command Bar (edit mode):
--   require(game.ServerScriptService.CyberpunkOnlineServer.Props.HackConsole).Build()
-- It gathers the imported meshes, scales them to the real size (the importer
-- reads metres as studs), gives each piece its colour and Roblox material
-- (the importer drops plain colours), anchors everything, adds an invisible
-- Hitbox (collisions, rays, interaction; the meshes are cosmetic) and a Root
-- part at the centre of the base's floor, facing the screen side, and stores
-- the model in ServerStorage.Props.HackConsole. Save the place afterwards.
-- Maps place copies from there (Maps/MapProps).

local ServerStorage = game:GetService("ServerStorage")
local Workspace = game:GetService("Workspace")

local HackConsole = {}

HackConsole.Name = "HackConsole"
-- Real height in Blender (1.604 m) at 0.28 m per stud.
HackConsole.Height = 1.604 / 0.28

-- Per piece: colour (the Blender linear colours in sRGB) and material.
local PIECES = table.freeze({
	Cuerpo = { color = Color3.fromRGB(78, 79, 81), material = Enum.Material.Metal },
	Paneles = { color = Color3.fromRGB(108, 110, 112), material = Enum.Material.Metal },
	Detalles = { color = Color3.fromRGB(29, 29, 31), material = Enum.Material.SmoothPlastic },
	Cables = { color = Color3.fromRGB(39, 39, 41), material = Enum.Material.SmoothPlastic },
	Amarillo = { color = Color3.fromRGB(231, 191, 39), material = Enum.Material.SmoothPlastic },
	Luz = { color = Color3.fromRGB(255, 230, 190), material = Enum.Material.Neon },
	-- Its colour comes from the HUD texture (SurfaceAppearance).
	Pantalla = { color = Color3.new(1, 1, 1), material = Enum.Material.SmoothPlastic },
})
HackConsole.Pieces = PIECES

local SCREEN_LIGHT = Color3.fromRGB(70, 255, 140)
local STRIP_LIGHT = Color3.fromRGB(255, 220, 170)

-- The imported meshes, by piece name (searched in Workspace).
local function findPieces(): { [string]: MeshPart }
	local found = {}
	for _, item in Workspace:GetDescendants() do
		if item:IsA("MeshPart") then
			local piece = string.match(item.Name, "^HackConsole_(%a+)$")
			if piece and PIECES[piece] and not found[piece] then
				found[piece] = item
			end
		end
	end
	return found
end

-- World-space vertical extent of the parts' boxes.
local function verticalExtent(parts: { BasePart }): (number, number)
	local minY, maxY = math.huge, -math.huge
	for _, part in parts do
		local h = part.Size / 2
		for _, sx in { -1, 1 } do
			for _, sy in { -1, 1 } do
				for _, sz in { -1, 1 } do
					local y = part.CFrame:PointToWorldSpace(Vector3.new(h.X * sx, h.Y * sy, h.Z * sz)).Y
					minY, maxY = math.min(minY, y), math.max(maxY, y)
				end
			end
		end
	end
	return minY, maxY
end

local function light(parent: Instance, color: Color3, brightness: number, range: number)
	local point = Instance.new("PointLight")
	point.Color = color
	point.Brightness = brightness
	point.Range = range
	point.Shadows = false
	point.Parent = parent
end

-- Builds ServerStorage.Props.HackConsole from the imported meshes. Returns
-- the model, or nil and the reason.
function HackConsole.Build(): (Model?, string?)
	local found = findPieces()
	for piece in PIECES do
		if not found[piece] then
			return nil, "falta HackConsole_" .. piece .. " (importa HackConsole.glb con File > Import 3D)"
		end
	end
	-- The importer's top model (Workspace.Scene): Workspace is a Model too,
	-- so stop right under it.
	local importRoot: Instance? = found.Cuerpo:FindFirstAncestorWhichIsA("Model")
	while importRoot and importRoot.Parent and importRoot.Parent ~= Workspace and importRoot.Parent:IsA("Model") do
		importRoot = importRoot.Parent
	end
	if importRoot == Workspace or (importRoot and importRoot.Parent ~= Workspace) then
		importRoot = nil
	end

	local model = Instance.new("Model")
	model.Name = HackConsole.Name
	local parts: { BasePart } = {}
	for piece, style in PIECES do
		local part = found[piece]
		part.Name = piece
		part.Anchored = true
		part.Color = style.color
		part.Material = style.material
		-- Cosmetic: the Hitbox collides and is what rays and interaction hit.
		part.CanCollide = false
		part.CanQuery = false
		part.CanTouch = false
		part.CastShadow = piece ~= "Luz" and piece ~= "Pantalla"
		part.Parent = model
		table.insert(parts, part)
	end

	-- Real size: the importer reads the GLB's metres as studs.
	local minY, maxY = verticalExtent(parts)
	model.Parent = Workspace
	model:ScaleTo(HackConsole.Height / (maxY - minY))
	minY, maxY = verticalExtent(parts)

	-- Front = the screen side; the cables run out of the base that way.
	local body = found.Cuerpo
	local toCables = found.Cables.Position - body.Position
	local front = Vector3.new(toCables.X, 0, toCables.Z)
	front = if front.Magnitude > 1e-3 then front.Unit else Vector3.new(0, 0, -1)
	local base = Vector3.new(body.Position.X, minY, body.Position.Z)

	local root = Instance.new("Part")
	root.Name = "Root"
	root.Size = Vector3.new(1, 0.2, 1)
	root.CFrame = CFrame.lookAt(base + Vector3.new(0, 0.1, 0), base + Vector3.new(0, 0.1, 0) + front)
	root.Anchored = true
	root.Transparency = 1
	root.CanCollide = false
	root.CanQuery = false
	root.CanTouch = false
	root.Parent = model
	model.PrimaryPart = root
	model.WorldPivot = CFrame.lookAt(base, base + front)

	-- Collision / interaction box round the body (not the cables on the floor).
	local bodyTop = maxY - (maxY - minY) * 0.1 -- under the handle
	local hitbox = Instance.new("Part")
	hitbox.Name = "Hitbox"
	hitbox.Size = Vector3.new(body.Size.X, bodyTop - minY, body.Size.Z)
	hitbox.CFrame = CFrame.lookAt(base, base + front) * CFrame.new(0, (bodyTop - minY) / 2, 0)
	hitbox.Anchored = true
	hitbox.Transparency = 1
	hitbox.CanCollide = true
	hitbox.CanQuery = true
	hitbox.CanTouch = true
	hitbox.Parent = model

	-- The screen and the light strip glow.
	light(found.Pantalla, SCREEN_LIGHT, 1.4, 10)
	light(found.Luz, STRIP_LIGHT, 0.8, 7)
	local surface = found.Pantalla:FindFirstChildOfClass("SurfaceAppearance")
	if surface then
		pcall(function()
			(surface :: any).EmissiveStrength = 2
			;(surface :: any).EmissiveTint = SCREEN_LIGHT
		end)
	end

	model:SetAttribute("Prop", HackConsole.Name)
	local props = ServerStorage:FindFirstChild("Props")
	if not props then
		props = Instance.new("Folder")
		props.Name = "Props"
		props.Parent = ServerStorage
	end
	local old = props:FindFirstChild(HackConsole.Name)
	if old then
		old:Destroy()
	end
	model.Parent = props
	-- The importer's leftovers: only removed when nothing but empty nodes remain.
	if importRoot and importRoot.Parent == Workspace then
		local left = 0
		for _, item in importRoot:GetDescendants() do
			if not item:IsA("Model") then
				left += 1
			end
		end
		if left == 0 then
			importRoot:Destroy()
		end
	end
	print(string.format("[REALITY 2059] HackConsole lista en ServerStorage.Props (%.1f studs de alto). Guarda el place.", maxY - minY))
	return model, nil
end

return HackConsole
