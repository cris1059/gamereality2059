--!strict

-- PULSO: the CORREDOR's adrenaline injector (AbilityConfig.adrenaline).
-- Modelled in Blender: assets-source/props/PulsoInyector (PulsoInyector.blend,
-- exported as PulsoInyector.glb: fourteen meshes, Pulso_<piece>).
-- After importing the GLB with File > Import 3D (any position, any unit),
-- run once in Studio's Command Bar (edit mode):
--   require(game.ServerScriptService.CyberpunkOnlineServer.Props.PulsoInjector).Build()
-- It gathers the imported meshes, scales them to the real length (17 cm), gives
-- each piece its colour and Roblox material (the importer drops plain colours),
-- builds a Handle at the centre (LookVector = towards the plunger cap,
-- UpVector = the three lights) with everything welded to it, and stores the
-- model in ReplicatedStorage.Props.PulsoInjector (outside Rojo's tree), where
-- every client clones it for the use animation (client/Combat/InjectAnimation).
-- Save the place afterwards.
-- Joints the animation drives (Weld, Part0 = Handle):
--   PlungerJoint  the cap + amber band (slides in at the contact)
--   LiquidJoint   the blue liquid (its Size shrinks from the bottom)
--   EdgeJoint     the glowing liquid edge (follows the level down)

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local PulsoInjector = {}

PulsoInjector.Name = "PulsoInjector"
-- Real length in Blender (0.170 m) at 0.28 m per stud.
PulsoInjector.Length = 0.170 / 0.28

-- Per piece: colour (Blender's linear colours in sRGB), material, transparency.
local PIECES = table.freeze({
	Carcasa = { color = Color3.fromRGB(77, 79, 82), material = Enum.Material.Metal },
	Empunadura = { color = Color3.fromRGB(36, 36, 38), material = Enum.Material.SmoothPlastic },
	Cabezal_Tapa = { color = Color3.fromRGB(77, 79, 82), material = Enum.Material.Metal },
	Cabezal_Goma = { color = Color3.fromRGB(36, 36, 38), material = Enum.Material.SmoothPlastic },
	Cabezal_Boton = { color = Color3.fromRGB(36, 36, 38), material = Enum.Material.SmoothPlastic },
	Cabezal_FranjaAmbar = { color = Color3.fromRGB(255, 184, 48), material = Enum.Material.SmoothPlastic },
	Cartucho_Vidrio = { color = Color3.fromRGB(215, 235, 255), material = Enum.Material.Glass, transparency = 0.55 },
	Burbuja = { color = Color3.fromRGB(215, 235, 255), material = Enum.Material.Glass, transparency = 0.4 },
	Liquido = { color = Color3.fromRGB(20, 70, 255), material = Enum.Material.SmoothPlastic, transparency = 0.05 },
	Liquido_Borde = { color = Color3.fromRGB(110, 200, 255), material = Enum.Material.Neon },
	Luz_1 = { color = Color3.fromRGB(40, 140, 255), material = Enum.Material.Neon },
	Luz_2 = { color = Color3.fromRGB(40, 140, 255), material = Enum.Material.Neon },
	Luz_3 = { color = Color3.fromRGB(40, 140, 255), material = Enum.Material.Neon },
	Rotulo = { color = Color3.fromRGB(222, 222, 219), material = Enum.Material.SmoothPlastic },
})
PulsoInjector.Pieces = PIECES
local PLUNGER = { "Cabezal_Tapa", "Cabezal_Goma", "Cabezal_Boton", "Cabezal_FranjaAmbar" }

local function findPieces(): { [string]: MeshPart }
	local found = {}
	for _, item in Workspace:GetDescendants() do
		if item:IsA("MeshPart") then
			local piece = string.match(item.Name, "^Pulso_(.+)$")
			if piece and PIECES[piece] and not found[piece] then
				found[piece] = item
			end
		end
	end
	return found
end

local function weld(handle: BasePart, part: BasePart, name: string)
	local joint = Instance.new("Weld")
	joint.Name = name
	joint.Part0 = handle
	joint.Part1 = part
	joint.C0 = handle.CFrame:ToObjectSpace(part.CFrame)
	joint.C1 = CFrame.identity
	joint.Parent = handle
end

-- Whether `part`'s axes run along the handle's (each within ~8 degrees).
function PulsoInjector.Aligned(handle: BasePart, part: BasePart): boolean
	local rotation = handle.CFrame:ToObjectSpace(part.CFrame).Rotation
	for _, axis in { rotation.RightVector, rotation.UpVector, rotation.LookVector } do
		if math.max(math.abs(axis.X), math.abs(axis.Y), math.abs(axis.Z)) < 0.99 then
			return false
		end
	end
	return true
end

-- Builds ReplicatedStorage.Props.PulsoInjector from the imported meshes.
-- Returns the model, or nil and the reason.
function PulsoInjector.Build(): (Model?, string?)
	local found = findPieces()
	for piece in PIECES do
		if not found[piece] then
			return nil, "falta Pulso_" .. piece .. " (importa PulsoInyector.glb con File > Import 3D)"
		end
	end
	local importRoot: Instance? = found.Carcasa:FindFirstAncestorWhichIsA("Model")
	while importRoot and importRoot.Parent and importRoot.Parent ~= Workspace and importRoot.Parent:IsA("Model") do
		importRoot = importRoot.Parent
	end
	if importRoot == Workspace or (importRoot and importRoot.Parent ~= Workspace) then
		importRoot = nil
	end

	local model = Instance.new("Model")
	model.Name = PulsoInjector.Name
	for piece, style in PIECES do
		local part = found[piece]
		part.Name = piece
		part.Anchored = true
		part.Color = style.color
		part.Material = style.material
		part.Transparency = (style :: any).transparency or 0
		part.CanCollide = false
		part.CanQuery = false
		part.CanTouch = false
		part.CastShadow = false
		part.Massless = true
		part.Parent = model
	end
	model.Parent = Workspace

	-- Axes from the pieces: the long axis runs grip -> cap; up = the lights.
	local axis = found.Cabezal_Tapa.Position - found.Empunadura.Position
	-- In Blender the cap's centre sits at x = -0.073 and the grip's at 0.0595
	-- (0.1325 m apart) on a 0.170 m long injector.
	local currentLength = axis.Magnitude / 0.1325 * 0.170
	model:ScaleTo(PulsoInjector.Length / currentLength)
	local forward = (found.Cabezal_Tapa.Position - found.Empunadura.Position).Unit
	local towardsLights = found.Luz_2.Position - found.Carcasa.Position
	local up = (towardsLights - forward * towardsLights:Dot(forward)).Unit
	local centre = (found.Cabezal_Tapa.Position + found.Empunadura.Position) / 2

	local handle = Instance.new("Part")
	handle.Name = "Handle"
	handle.Size = Vector3.new(0.1, 0.1, 0.1)
	handle.CFrame = CFrame.lookAt(centre, centre + forward, up)
	handle.Transparency = 1
	handle.Anchored = true
	handle.CanCollide = false
	handle.CanQuery = false
	handle.CanTouch = false
	handle.Massless = true
	handle.Parent = model
	model.PrimaryPart = handle

	-- The plunger moves as one: its pieces weld to the cap, the cap to the handle.
	local cap = found.Cabezal_Tapa
	for _, piece in PLUNGER do
		if piece ~= "Cabezal_Tapa" then
			local constraint = Instance.new("WeldConstraint")
			constraint.Part0 = cap
			constraint.Part1 = found[piece]
			constraint.Parent = cap
		end
	end
	weld(handle, cap, "PlungerJoint")
	weld(handle, found.Liquido, "LiquidJoint")
	weld(handle, found.Liquido_Borde, "EdgeJoint")
	for piece in PIECES do
		if not table.find(PLUNGER, piece) and piece ~= "Liquido" and piece ~= "Liquido_Borde" then
			weld(handle, found[piece], "Weld_" .. piece)
		end
	end
	for _, item in model:GetDescendants() do
		if item:IsA("BasePart") then
			item.Anchored = false
		end
	end
	-- What the animation needs to know, in the handle's space.
	model:SetAttribute("Prop", PulsoInjector.Name)
	-- The drain animation resizes the liquid along its own axes, so they must
	-- run along the injector's. A GLB exported in a tilted pose (e.g. frame 1
	-- of the .blend's preview animation) bakes that tilt into every piece:
	-- re-export at rest (frame 5, "current frame") and import again.
	if not PulsoInjector.Aligned(handle, found.Liquido) then
		warn("[REALITY 2059] PulsoInjector: las piezas vienen giradas respecto al inyector; "
			.. "reexporta el GLB en reposo (fotograma 5) e impórtalo de nuevo, o el nivel azul se deformará")
	end
	-- Studs from the handle to the cap's face, along LookVector (the button).
	model:SetAttribute("TipOffset", (found.Cabezal_Boton.Position - centre):Dot(forward))

	local props = ReplicatedStorage:FindFirstChild("Props")
	if not props then
		props = Instance.new("Folder")
		props.Name = "Props"
		props.Parent = ReplicatedStorage
	end
	local old = props:FindFirstChild(PulsoInjector.Name)
	if old then
		old:Destroy()
	end
	model.Parent = props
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
	print(string.format("[REALITY 2059] PulsoInjector listo en ReplicatedStorage.Props (%.2f studs de largo). Guarda el place.", PulsoInjector.Length))
	return model, nil
end

return PulsoInjector
