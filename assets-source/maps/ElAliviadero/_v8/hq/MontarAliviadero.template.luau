-- GENERADO por hq/hq_build.py desde MontarAliviadero.template.luau: no lo edites a mano (salvo la tabla IDS).
-- El Aliviadero HQ: montaje en Roblox Studio. Pégalo en la barra de comandos (View > Command Bar) en modo Edit,
-- después de abrir El_Aliviadero_5v5.rbxlx e importar los 8 AL_*.glb (File > Import 3D).
-- 1. Alinea y escala cada GLB con sus anclas AL_Ancla_0/X/N y los agrupa en Workspace.ElAliviadero_HQ.
-- 2. Mallas: ancladas, sin colisión, consulta ni toque, RenderFidelity Precise, material y color de respaldo.
--    Si el importador no creó SurfaceAppearance y la tabla IDS tiene ids, crea el SurfaceAppearance.
-- 3. Workspace.ElAliviadero (.rbxlx) queda como colisión invisible. Se mantienen visibles la corona del punto
--    (el servidor cambia su color), las apariciones y las luces.
-- Ctrl+Z lo deshace todo.

local ChangeHistoryService = game:GetService("ChangeHistoryService")
-- Centro del patio, cota 0 (igual que el .rbxlx). Cámbialo para montar el mapa en otro sitio del lugar.
local ORIGIN = CFrame.new(0, 0, 0)

-- Opcional: rbxassetid://... de las texturas subidas a mano, por material.
local IDS = {
%IDS%
}

local MATS = {
%MATS%
}

local SECTORS = { %SECTORS% }

local recording = ChangeHistoryService:TryBeginRecording("Montar El Aliviadero HQ")
local root = workspace:FindFirstChild("ElAliviadero_HQ") or Instance.new("Model")
root.Name = "ElAliviadero_HQ"
root:SetAttribute("Origen", ORIGIN.Position) -- Maps/ElAliviadero.Build() reads it
root.WorldPivot = ORIGIN
root.Parent = workspace

-- The importer names the anchors either "AL_Ancla_<t>_<key>" (object name) or just "AL_Ancla_<t>" (mesh name,
-- inside the model "AL_<key>"); both are accepted.
local function anchorIn(node, tag, key)
	local a = node:FindFirstChild("AL_Ancla_" .. tag .. "_" .. key, true)
	if not a and node.Name == "AL_" .. key then
		a = node:FindFirstChild("AL_Ancla_" .. tag, true)
	end
	return a
end

local function findAnchor(key, tag)
	for _, d in workspace:GetDescendants() do
		if d:IsA("BasePart") and d.Name == "AL_Ancla_" .. tag .. "_" .. key and not d:IsDescendantOf(root) then
			return d
		end
	end
	for _, m in workspace:GetChildren() do
		if m.Name == "AL_" .. key and m ~= root then
			local a = anchorIn(m, tag, key)
			if a and a:IsA("BasePart") then
				return a
			end
		end
	end
	return nil
end

local function containerOf(part, key)
	-- the smallest ancestor that holds all three anchors of this file
	local node = part.Parent
	while node and node ~= workspace do
		if anchorIn(node, "X", key) and anchorIn(node, "N", key) then
			return node
		end
		node = node.Parent
	end
	return nil
end

local report, missing = {}, {}
for _, key in SECTORS do
	local a0 = findAnchor(key, "0")
	if not a0 then
		if root:FindFirstChild("AL_" .. key) then
			table.insert(report, key .. ": ya estaba montado")
		else
			table.insert(report, key .. ": no encontrado (¿importaste AL_" .. key .. ".glb?)")
		end
		continue
	end
	local box = containerOf(a0, key)
	if not box then
		table.insert(report, key .. ": faltan anclas X/N")
		continue
	end
	local model = box
	if not box:IsA("Model") then -- a Folder: wrap it so it can be pivoted and scaled
		model = Instance.new("Model")
		model.Name = box.Name
		model.Parent = box.Parent
		for _, c in box:GetChildren() do
			c.Parent = model
		end
		box:Destroy()
	end
	local function frame()
		local p0 = anchorIn(model, "0", key).Position
		local px = anchorIn(model, "X", key).Position
		local pn = anchorIn(model, "N", key).Position
		return p0, px, pn
	end
	local p0, px = frame()
	local k = 30 / (px - p0).Magnitude
	if math.abs(k - 1) > 0.002 then
		model:ScaleTo(model:GetScale() * k)
	end
	local q0, qx, qn = frame()
	local x = (qx - q0).Unit
	local z = -(qn - q0).Unit -- the N anchor lies 30 studs to the north (-Z)
	local y = z:Cross(x)
	if y.Magnitude < 0.9 then
		table.insert(report, key .. ": anclas no ortogonales")
	end
	local current = CFrame.fromMatrix(q0, x, y.Unit, z)
	model:PivotTo(ORIGIN * current:Inverse() * model:GetPivot())
	for _, t in { "0", "X", "N" } do
		local a = anchorIn(model, t, key)
		if a then
			a:Destroy()
		end
	end
	model.Name = "AL_" .. key
	model.Parent = root
	table.insert(report, string.format("%s: alineado (escala x%.3f)", key, k))
end

local meshes, neon, withSA = 0, 0, 0
for _, d in root:GetDescendants() do
	if not d:IsA("MeshPart") then
		continue
	end
	local stem = d.Name:match("^AL__(.-)__")
	local info = stem and MATS[stem]
	if not info then
		continue
	end
	if stem == "Neon_Blanco" then -- the capture ring of the .rbxlx is the live one
		d:Destroy()
		continue
	end
	meshes += 1
	d.Anchored = true
	d.CanCollide = false
	d.CanQuery = false
	d.CanTouch = false
	d.Massless = true
	d.CollisionFidelity = Enum.CollisionFidelity.Box
	d.RenderFidelity = Enum.RenderFidelity.Precise
	d.Material = info.material
	d.Color = info.color
	if info.neon then
		neon += 1
		d.CastShadow = false
		for _, sa in d:GetChildren() do
			if sa:IsA("SurfaceAppearance") then
				sa:Destroy()
			end
		end
	else
		d.CastShadow = true
		local ids = IDS[stem]
		if ids and ids.Color ~= "" then
			local old = d:FindFirstChildOfClass("SurfaceAppearance")
			if old then
				old:Destroy()
			end
			local sa = Instance.new("SurfaceAppearance")
			sa.ColorMap, sa.NormalMap = ids.Color, ids.Normal
			sa.RoughnessMap, sa.MetalnessMap = ids.Roughness, ids.Metalness
			sa.Parent = d
		end
		if d:FindFirstChildOfClass("SurfaceAppearance") then
			withSA += 1
		else
			missing[stem] = true
		end
	end
end

local base = workspace:FindFirstChild("ElAliviadero")
local hidden = 0
if base then
	local ring = base:FindFirstChild("Corona neutra", true)
	for _, d in base:GetDescendants() do
		if d:IsA("SurfaceGui") then
			d.Enabled = false
		elseif d:IsA("BasePart") and not d:IsA("SpawnLocation") and d.Transparency < 1
			and not (ring and d:IsDescendantOf(ring)) then
			d.Transparency = 1
			d.CastShadow = false
			hidden += 1
		end
	end
else
	table.insert(report, "No hay Workspace.ElAliviadero: abre El_Aliviadero_5v5.rbxlx (colisión, spawns, punto y luces)")
end

if recording then
	ChangeHistoryService:FinishRecording(recording, Enum.FinishRecordingOperation.Commit)
end
for _, line in report do
	print("[Aliviadero] " .. line)
end
local list = {}
for stem in missing do
	table.insert(list, stem)
end
table.sort(list)
print(string.format("[Aliviadero] %d mallas (%d neón), %d con SurfaceAppearance; %d piezas del .rbxlx como colisión invisible",
	meshes, neon, withSA, hidden))
if #list > 0 then
	warn("[Aliviadero] Sin texturas PBR (usan material y color de respaldo): " .. table.concat(list, ", ")
		.. ". Sube hq/textures/AL_<Material>_*.png, llena IDS y vuelve a ejecutar.")
end
print("[Aliviadero] Falta a mano: Lighting > Technology = Future. Guarda el lugar.")
