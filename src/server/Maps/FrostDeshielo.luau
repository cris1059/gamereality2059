--!strict

-- FROST//ZERO · DESHIELO (TEST rework of FROST//ZERO; the original stays the
-- default map and is untouched). The same station (5 vs 5, zone control,
-- 192 x 120 m) reworked like El Aliviadero's DESBORDE:
--   * deadly pits on the routes (the yard's mill, the glacier's crack and the
--     crevasse's sump in each half) and, v2, a 4 m ring moat round the drill
--     tower with the hack console: the tower stands on a round island reached
--     on foot only over four mechanical walkways (on scaffolds, on the
--     diagonals), or by a CORREDOR's double jump from anywhere on the rim.
--     Each pit is a shaft with 0.3 m walls; its kill volume (Data.Hazards ->
--     folder Hazards, Match/HazardZones; the moat's 24 are turned) starts 2 m
--     under the rim. Every pit can be walked around.
--   * more to climb, with stairs or a step for everybody: the drill platform
--     (+3 m) and the compressor hut (+2.6 m) in each yard.
--   * arena rules (ArenaRulesConfig): DoubleJump = true (CORREDOR only) opens
--     shortcuts over the pits and the moat, onto the HAB roof, up the glacier
--     shelf and, v2, onto perches only it reaches: two scaffold lookouts per
--     half (+3.6 and +3.8 m) and a gantry crane over the crevasse (+3 m);
--     Hazards = true.
--   * nobody leaves the map: the limit walls reach the lid, and the edge
--     buildings carry invisible caps up to it (Data.Blockers; bodies, not shots).
--   * the look: the six FD_<Sector> models plus FD_Props (assets-source/maps/
--     FrostDeshielo/hq/roblox/FD_*.glb), adopted by their FD_Ancla_0/X/N
--     anchors; the backdrop is FROST//ZERO's (its Visual.Fondo is cloned here).
-- After inserting the models, run once in Studio's Command Bar (edit mode):
--   require(game.ServerScriptService.CyberpunkOnlineServer.Maps.FrostDeshielo).Build(true)
-- Save the place afterwards.

local ServerStorage = game:GetService("ServerStorage")
local Workspace = game:GetService("Workspace")

local Data = require(script.Parent.FrostDeshieloData)
local Shared = game:GetService("ReplicatedStorage"):WaitForChild("CyberpunkOnline")
local ShotPassThrough = require(Shared.Combat.ShotPassThrough)
local ArenaRules = require(Shared.Config.ArenaRulesConfig)

local FrostDeshielo = {}

local NAME = "FrostDeshielo"
local PREFIX = "FD"
-- Where the template sits (inside ServerStorage it is never drawn; matches
-- and training move their copy to their own slot).
local ORIGIN = Vector3.new(0, 40, 4000)
-- Anchor markers exported with every GLB: origin, 30 studs east, 30 north.
local ANCHOR_SPAN = 30
local SECTORS = { "Terreno", "Hangar", "Patios", "Glaciar", "Grieta", "Centro" }
-- The cloned props' model (FD_Props) and their folder in Visual.
local PROPS = "Props"
-- Sectors exported as one half and cloned turned for team B (none since v3:
-- every sector is exported whole).
local MIRRORED: { [string]: boolean } = {}
-- Suffix of the folder holding team B's turned copy of a mirrored sector.
local B_SUFFIX = "_B"
local TURN = CFrame.Angles(0, math.pi, 0)
FrostDeshielo.TeamColors = { A = Color3.fromHex("00C8FF"), B = Color3.fromHex("FF3CAA") }
-- The backdrop past the fences (snowfield, towers, wind farm, ice crystals): FROST//ZERO's, cloned; no shadows.
local BACKDROP = "Fondo"
local BACKDROP_SOURCE = "FrostZero"
-- How far it reaches from the map's centre (560 m): match slots must be at
-- least twice this apart (MatchConfig.SlotSpacing).
FrostDeshielo.BackdropExtent = 560 / 0.28

local function folder(parent: Instance, name: string): Folder
	local existing = parent:FindFirstChild(name)
	if existing and existing:IsA("Folder") then
		return existing
	end
	local created = Instance.new("Folder")
	created.Name = name
	created.Parent = parent
	return created
end

local function invisible(name: string, size: Vector3, cframe: CFrame, parent: Instance, collide: boolean, class: string?): BasePart
	local part = Instance.new((class or "Part") :: any) :: BasePart
	part.Name = name
	part.Anchored = true
	part.Size = size
	part.CFrame = cframe
	part.Transparency = 1
	part.CanCollide = collide
	part.CanQuery = collide
	part.CanTouch = false
	part.CastShadow = false
	part.Material = Enum.Material.Concrete
	part.TopSurface = Enum.SurfaceType.Smooth
	part.BottomSurface = Enum.SurfaceType.Smooth
	part.Parent = parent
	return part
end

-- Anchor marker `tag` (0, X, N) of sector `key`: FD_Ancla_<tag>_<key> (object),
-- FD_Ancla_<tag> (mesh) or a Model of that name holding the MeshPart.
local function anchor(model: Instance, tag: string, key: string): BasePart?
	for _, name in { PREFIX .. "_Ancla_" .. tag .. "_" .. key, PREFIX .. "_Ancla_" .. tag } do
		local found = model:FindFirstChild(name, true)
		if found and found:IsA("BasePart") then
			return found
		elseif found then
			local inner = found:FindFirstChildWhichIsA("BasePart", true)
			if inner then
				return inner
			end
		end
	end
	return nil
end

-- The frame the sector's meshes were exported in (X = east, Z = south) and the
-- importer's scale, from its anchors.
local function frameOf(model: Instance, key: string): (CFrame?, number, string?)
	local a0, ax, an = anchor(model, "0", key), anchor(model, "X", key), anchor(model, "N", key)
	if not (a0 and ax and an) then
		return nil, 1, key .. ": faltan las anclas FD_Ancla_*"
	end
	local east = ax.Position - a0.Position
	local north = an.Position - a0.Position
	local scale = east.Magnitude / ANCHOR_SPAN
	if scale < 1e-3 then
		return nil, 1, key .. ": anclas superpuestas"
	end
	local xAxis = east.Unit
	local zAxis = -north.Unit
	return CFrame.fromMatrix(a0.Position, xAxis, zAxis:Cross(xAxis), zAxis), scale, nil
end

local function findImports(): { { key: string, model: Instance } }
	local found = {}
	for _, key in SECTORS do
		local model = Workspace:FindFirstChild(PREFIX .. "_" .. key)
		if model then
			table.insert(found, { key = key, model = model })
		end
	end
	return found
end

-- Material and colour of a mesh from its name; team B's copies get the magenta trim.
local function paint(part: BasePart, teamB: boolean, backdrop: boolean)
	local key = string.match(part.Name, "^F[DZ]__(.-)__")
	local info = key and (Data.Materials :: any)[key]
	part.Anchored = true
	part.CanCollide = false
	part.CanQuery = false
	part.CanTouch = false
	if part:IsA("MeshPart") then
		pcall(function()
			part.CollisionFidelity = Enum.CollisionFidelity.Box
			part.RenderFidelity = Enum.RenderFidelity.Precise
		end)
	end
	-- the GLBs carry no textures: drop any importer-made SurfaceAppearance and add ours from Data.Textures
	local appearance = part:FindFirstChildOfClass("SurfaceAppearance")
	if appearance then
		appearance:Destroy()
	end
	local texture = info and info.texture and (Data.Textures :: any)[info.texture]
	if texture and part:IsA("MeshPart") then
		-- SurfaceAppearance's maps are plugin-only to write: Build runs from Studio (command bar or MCP)
		pcall(function()
			local surface = Instance.new("SurfaceAppearance")
			surface.ColorMap = texture.color
			surface.NormalMap = texture.normal
			surface.RoughnessMap = texture.roughness
			surface.MetalnessMap = texture.metalness
			surface.AlphaMode = if texture.overlay then Enum.AlphaMode.Overlay else Enum.AlphaMode.Transparency
			surface.Parent = part
		end)
	end
	if info then
		part.Material = info.material
		part.Color = if key == "Neon_EquipoB" then FrostDeshielo.TeamColors.B
			elseif key == "Neon_Equipo" then (if teamB then FrostDeshielo.TeamColors.B else FrostDeshielo.TeamColors.A)
			else info.color
	end
	part.CastShadow = not backdrop and not (info and info.neon)
end

-- Moves the meshes of one sector into `target` (and, if mirrored, a turned copy
-- into `targetB`), undoing the importer's offset, rotation and scale.
local function adopt(entry: { key: string, model: Instance }, target: Folder, targetB: Folder?, origin: CFrame): (number, string?)
	local frame, scale, problem = frameOf(entry.model, entry.key)
	if not frame then
		return 0, problem
	end
	local moved = 0
	local backdrop = entry.key == BACKDROP
	for _, item in entry.model:GetDescendants() do
		if not item:IsA("BasePart") or string.match(item.Name, "^FD_Ancla") then
			continue
		end
		local relative = frame:ToObjectSpace(item.CFrame)
		if math.abs(scale - 1) > 1e-3 then
			item.Size /= scale
		end
		local local_ = CFrame.new(relative.Position / scale) * relative.Rotation
		item.CFrame = origin * local_
		paint(item, false, backdrop)
		if targetB then
			local copy = item:Clone()
			copy.CFrame = origin * TURN * local_
			paint(copy, true, backdrop)
			copy.Parent = targetB
			moved += 1
		end
		item.Parent = target
		moved += 1
	end
	entry.model:Destroy()
	return moved, nil
end

-- Clones every prop of FD_Props (meshes FD__<Stem>__PR_<Kind>_<n>, exported at the
-- origin) to its placements in Data.Props, one Model per placement in `target`.
-- The body (the kind's base material) takes the placement's tint; the clones use
-- automatic LOD, since there are many of them.
local function buildProps(template: Instance, target: Folder, origin: CFrame): (number, string?)
	local frame, scale, problem = frameOf(template, PROPS)
	if not frame then
		return 0, problem
	end
	local kinds: { [string]: { { part: BasePart, offset: CFrame } } } = {}
	for _, item in template:GetDescendants() do
		if not item:IsA("BasePart") then
			continue
		end
		local kind = string.match(item.Name, "__PR_(.-)_%d+$")
		if kind then
			local relative = frame:ToObjectSpace(item.CFrame)
			if math.abs(scale - 1) > 1e-3 then
				item.Size /= scale
			end
			kinds[kind] = kinds[kind] or {}
			table.insert(kinds[kind], { part = item, offset = CFrame.new(relative.Position / scale) * relative.Rotation })
		end
	end
	local made = 0
	local materials = Data.Materials :: any
	for kind, info in Data.Props :: any do
		local parts = kinds[kind]
		if not parts then
			warn("[REALITY 2059] DESHIELO: FD_Props no tiene el prop " .. kind)
			continue
		end
		for index, place in info.place do
			local holder = Instance.new("Model")
			holder.Name = kind .. "_" .. index
			for _, entry in parts do
				local copy = entry.part:Clone()
				copy.CFrame = origin * place.cframe * entry.offset
				paint(copy, false, false)
				if string.match(copy.Name, "^FD__(.-)__") == info.base and materials[place.tint] then
					copy.Color = materials[place.tint].color
				end
				if copy:IsA("MeshPart") then
					pcall(function()
						copy.RenderFidelity = Enum.RenderFidelity.Automatic
					end)
				end
				copy.Parent = holder
				made += 1
			end
			holder.Parent = target
		end
	end
	template:Destroy()
	return made, nil
end

-- Clones FROST//ZERO's built backdrop (Visual.Fondo) into `visual`, moved
-- from that template's origin to `origin`. Returns the parts cloned.
local function borrowBackdrop(visual: Folder, origin: CFrame): number
	local maps = ServerStorage:FindFirstChild("Maps")
	local source = maps and maps:FindFirstChild(BACKDROP_SOURCE)
	local fondo = source and source:FindFirstChild("Visual") and (source :: any).Visual:FindFirstChild(BACKDROP)
	if not (source and source:IsA("Model") and fondo) then
		warn("[REALITY 2059] DESHIELO: sin fondo (falta ServerStorage.Maps.FrostZero con su Visual.Fondo).")
		return 0
	end
	local old = visual:FindFirstChild(BACKDROP)
	if old then
		old:Destroy()
	end
	local copy = fondo:Clone()
	local shift = origin * (source :: Model).WorldPivot:Inverse()
	local n = 0
	for _, part in copy:GetDescendants() do
		if part:IsA("BasePart") then
			part.CFrame = shift * part.CFrame
			n += 1
		end
	end
	copy.Parent = visual
	return n
end

-- Builds ServerStorage.Maps.FrostDeshielo. With `overwrite` an existing map is
-- rebuilt: the sectors found again replace their old meshes, the rest are kept.
function FrostDeshielo.Build(overwrite: boolean?): Model?
	local maps = folder(ServerStorage, "Maps")
	local existing = maps:FindFirstChild(NAME)
	local imports = findImports()
	local oldVisual: Instance? = nil
	if existing then
		if not overwrite then
			warn("[REALITY 2059] ServerStorage.Maps.FrostDeshielo ya existe; usa Build(true) para rehacerlo.")
			return nil
		end
		oldVisual = existing:FindFirstChild("Visual")
		if oldVisual then
			oldVisual.Parent = nil
		end
		existing:Destroy()
	end
	if #imports == 0 and not oldVisual and not Workspace:FindFirstChild(PREFIX .. "_" .. PROPS) then
		warn("[REALITY 2059] No encuentro los modelos FD_* de DESHIELO: insértalos (ids en assets-source/maps/FrostDeshielo/hq/roblox/LEEME_IMPORTAR.md).")
	end

	local model = Instance.new("Model")
	model.Name = NAME
	model:SetAttribute("MapId", "frost_deshielo")
	model:SetAttribute("DisplayName", "FROST//ZERO · DESHIELO")
	model:SetAttribute("Mode", "control")
	model:SetAttribute("TeamSize", 5)
	model:SetAttribute("TimeOfDay", "day")
	model:SetAttribute("Test", true) -- test rework: FROST//ZERO stays the default
	-- arena rules of the rework (ArenaRulesConfig)
	model:SetAttribute(ArenaRules.DoubleJump.attribute, true)
	model:SetAttribute(ArenaRules.Hazards.attribute, true)
	local origin = CFrame.new(ORIGIN)

	local visual: Folder
	if oldVisual and oldVisual:IsA("Folder") then
		visual = oldVisual
		visual.Parent = model
	else
		visual = folder(model, "Visual")
	end
	local total = 0
	for _, entry in imports do
		for _, name in { entry.key, entry.key .. B_SUFFIX } do
			local old = visual:FindFirstChild(name)
			if old then
				old:Destroy()
			end
		end
		local targetB = if MIRRORED[entry.key] then folder(visual, entry.key .. B_SUFFIX) else nil
		local moved, problem = adopt(entry, folder(visual, entry.key), targetB, origin)
		if problem then
			warn("[REALITY 2059] DESHIELO " .. problem)
		end
		total += moved
	end
	local propsTemplate = Workspace:FindFirstChild(PREFIX .. "_" .. PROPS)
	if propsTemplate then
		local old = visual:FindFirstChild(PROPS)
		if old then
			old:Destroy()
		end
		local made, problem = buildProps(propsTemplate, folder(visual, PROPS), origin)
		if problem then
			warn("[REALITY 2059] DESHIELO " .. problem)
		end
		total += made
	end
	borrowBackdrop(visual, origin)
	for _, sector in visual:GetChildren() do
		if sector.Name == PROPS then
			continue -- already painted and tinted by buildProps
		end
		local teamB = string.sub(sector.Name, -#B_SUFFIX) == B_SUFFIX
		for _, part in sector:GetDescendants() do
			if part:IsA("BasePart") then
				paint(part, teamB, sector.Name == BACKDROP)
			end
		end
	end

	-- Collision: the meshes draw the map; these parts are what players and bullets hit.
	local geometry = folder(model, "Geometry")
	for _, solid in Data.Solids :: { any } do
		local class = if solid.wedge then "WedgePart" else "Part"
		local part = invisible("Solido", solid.size, origin * solid.cframe:Orthonormalize(), geometry, true, class)
		part.Material = solid.material
		if solid.cylinder then
			(part :: Part).Shape = Enum.PartType.Cylinder
		elseif solid.ball then
			(part :: Part).Shape = Enum.PartType.Ball
		end
	end
	-- Lid over the whole map so nobody climbs onto the roofs past the walls; shots pass.
	local footprint = Data.Footprint
	local lid = invisible("Techo", Vector3.new(footprint.X, 1, footprint.Z), origin * CFrame.new(0, Data.LidHeight + 0.5, 0), geometry, true)
	lid.CanQuery = false
	ShotPassThrough.mark(lid)
	-- Caps over the edge buildings up to the lid (with the double jump nobody climbs onto the edge); shots pass.
	for _, b in (Data :: any).Blockers do
		local part = invisible("Tapa", b.size, origin * b.cframe, geometry, true)
		part.CanQuery = false
		ShotPassThrough.mark(part)
	end
	-- Kill volumes of the pits (Match/HazardZones).
	local hazards = folder(model, ArenaRules.Hazards.folder)
	for _, h in (Data :: any).Hazards do
		local part = invisible(h.name, h.size, origin * h.cframe, hazards, false)
		part.CanQuery = false
	end

	-- Spawns (Blockout convention: Spawns/TeamA, Spawns/TeamB), in each hangar.
	local spawns = folder(model, "Spawns")
	for team, info in Data.Spawns :: any do
		local teamFolder = folder(spawns, "Team" .. team)
		for index, p in info.points do
			local at = origin.Position + Vector3.new(p[1], p[2] + 0.2, p[3])
			local pad = invisible("Spawn" .. index, Vector3.new(4, 0.4, 4), CFrame.lookAt(at, at + info.facing), teamFolder, false)
			pad.Transparency = 0.5
			pad.Color = (FrostDeshielo.TeamColors :: any)[team]
		end
	end

	-- Capture zone (MatchService reads its attributes) and its neon ring on the platform.
	local objectives = folder(model, "Objectives")
	local capture = Data.Capture
	local zone = invisible("CaptureZone", Vector3.new(capture.height, capture.radius * 2, capture.radius * 2),
		origin * CFrame.new(capture.center + Vector3.new(0, capture.height / 2, 0)) * CFrame.Angles(0, 0, math.rad(90)), objectives, false)
	;(zone :: Part).Shape = Enum.PartType.Cylinder
	zone:SetAttribute("Radius", capture.radius)
	zone:SetAttribute("Height", capture.height)
	local ring = folder(objectives, "CaptureRing")
	for _, segment in Data.Ring :: { any } do
		local part = Instance.new("Part")
		part.Name = "Segmento"
		part.Anchored = true
		part.CanCollide = false
		part.CanQuery = false
		part.CanTouch = false
		part.CastShadow = false
		part.Material = Enum.Material.Neon
		part.Color = Color3.fromHex("56DEFF")
		part.Size = segment.size
		part.CFrame = origin * segment.cframe:Orthonormalize()
		part.Parent = ring
	end

	-- MODO ENTRENAMIENTO spots (invisible; WeaponService / CombatService /
	-- TrainingService read them), in team A's west yard, out of the routes.
	local spm = Data.StudsPerMetre
	local function plan(p: { number }): Vector3
		return origin.Position + Vector3.new(p[1] * spm, 0, -p[2] * spm)
	end
	local function spot(parent: Instance, name: string, at: Vector3, facing: Vector3)
		local part = invisible(name, Vector3.new(2, 0.2, 2), CFrame.lookAt(at + Vector3.new(0, 0.1, 0), at + Vector3.new(0, 0.1, 0) + facing), parent, false)
		part.CanQuery = false
	end
	local training = Data.Training
	local weaponSpots = folder(model, "WeaponSpawns")
	for n, p in training.weapons do
		spot(weaponSpots, string.format("Arma%02d", n), plan(p), Vector3.new(1, 0, 0))
	end
	local dummySpots = folder(model, "DummySpawns")
	for k, p in training.dummies do
		spot(dummySpots, "Maniqui" .. k, plan(p), Vector3.new(-1, 0, 0))
	end
	local zoneSpots = folder(model, "PracticeZoneSpots")
	spot(zoneSpots, "ZonaDano", plan(training.damage), Vector3.new(1, 0, 0))
	spot(zoneSpots, "EstacionMedica", plan(training.medic), Vector3.new(1, 0, 0))

	-- Work lights (SpotLights on the holder's front face).
	local lights = folder(model, "Lights")
	for _, l in Data.Lights :: { any } do
		local holder = invisible("Luz", Vector3.new(0.2, 0.2, 0.2), origin * l.cframe:Orthonormalize(), lights, false)
		local light = Instance.new("SpotLight")
		light.Face = Enum.NormalId.Front
		light.Angle = l.angle
		light.Brightness = l.brightness
		light.Range = math.min(60, l.range)
		light.Color = l.color
		light.Shadows = false
		light.Parent = holder
	end

	-- Play area (MatchService measures the floor from it: ground level, y = 0).
	local bounds = folder(model, "Bounds")
	invisible("PlayArea", footprint, origin * CFrame.new(0, footprint.Y / 2, 0), bounds, false)

	model.PrimaryPart = nil
	model.WorldPivot = origin
	model.Parent = maps
	local meshes = 0
	for _, part in visual:GetDescendants() do
		if part:IsA("MeshPart") then
			meshes += 1
		end
	end
	print(string.format("[REALITY 2059] FROST//ZERO · DESHIELO lista en ServerStorage.Maps: %d mallas (%d nuevas), %d sólidos, %d pozos, %d luces. Guarda el place (Ctrl+S).",
		meshes, total, #Data.Solids, #(Data :: any).Hazards, #Data.Lights))
	return model
end

return FrostDeshielo
