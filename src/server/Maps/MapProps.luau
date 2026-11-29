--!strict

-- Props a map gets when a copy of it is placed (MatchService:_placeMap, so
-- matches and MODO ENTRENAMIENTO alike): MapsConfig.Maps[name].props, each a
-- template from ServerStorage.Props (e.g. Props/HackConsole) set down at a
-- map-local position (studs from the centre of the play area's floor, like
-- the map data), its front turned to `facing`.

local ServerStorage = game:GetService("ServerStorage")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local MapsConfig = require(ReplicatedStorage:WaitForChild("CyberpunkOnline").Config.MapsConfig)

local MapProps = {}

export type PropSpec = { prop: string, position: Vector3, facing: Vector3 }

-- map: the placed copy; floorOrigin: world centre of its play area's floor.
-- Returns how many props were placed.
function MapProps.place(map: Model, mapName: string, floorOrigin: Vector3): number
	local info = (MapsConfig.Maps :: any)[mapName]
	local specs: { PropSpec } = info and info.props or {}
	if #specs == 0 then
		return 0
	end
	local templates = ServerStorage:FindFirstChild("Props")
	local folder = Instance.new("Folder")
	folder.Name = "Props"
	local placed = 0
	for _, spec in specs do
		local template = templates and templates:FindFirstChild(spec.prop)
		if not template or not template:IsA("Model") then
			warn("[REALITY 2059] Falta ServerStorage.Props." .. spec.prop .. " (ejecuta su Build y guarda el place)")
			continue
		end
		local copy = template:Clone()
		local at = floorOrigin + spec.position
		local facing = Vector3.new(spec.facing.X, 0, spec.facing.Z)
		facing = if facing.Magnitude > 1e-3 then facing.Unit else Vector3.new(0, 0, -1)
		copy:PivotTo(CFrame.lookAt(at, at + facing))
		copy.Parent = folder
		placed += 1
	end
	folder.Parent = map
	return placed
end

return MapProps
