-- FROST//ZERO · montaje en Studio (barra de comandos, modo Edit).
-- Carga los 7 modelos FZ_* subidos (si no están ya en Workspace) y construye
-- ServerStorage.Maps.FrostZero con src/server/Maps/FrostZero.luau. Después, guarda el place.

local InsertService = game:GetService("InsertService")
local IDS = {
	Terreno = 111373827899616,
	Hangar = 136023128148312,
	Patios = 108409343578065,
	Glaciar = 119399814872331,
	Grieta = 105012618716736,
	Centro = 111556191297227,
	Fondo = 110832226501136,
}
for key, id in IDS do
	local name = "FZ_" .. key
	local existing = workspace:FindFirstChild(name)
	if existing and not existing:FindFirstChild("FZ_Ancla_0_" .. key, true) then
		existing:Destroy() -- inserción a medias
		existing = nil
	end
	if not existing then
		local ok, loaded = pcall(InsertService.LoadAsset, InsertService, id)
		if ok then
			loaded.Name = name
			loaded.Parent = workspace
			print("[FROST//ZERO] cargado " .. name)
		else
			warn("[FROST//ZERO] no se pudo cargar " .. name .. ": " .. tostring(loaded))
		end
	end
end
local maps = game.ServerStorage:FindFirstChild("Maps")
local rebuild = maps ~= nil and maps:FindFirstChild("FrostZero") ~= nil
require(game.ServerScriptService.CyberpunkOnlineServer.Maps.FrostZero).Build(rebuild)
