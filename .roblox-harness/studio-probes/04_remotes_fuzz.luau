-- Contexto: Client (durante Play, persistencia Mock). Envía argumentos inválidos.
-- Después: get_console_output. Esperado: ningún error/stack del servidor.
-- Mensajes del motor "Unreliable Event dropped ... too large" y "WeaponShots ... OnServerEvent"
-- son normales (WeaponShots es solo servidor->cliente).
local RS = game:GetService("ReplicatedStorage")
local function find(name) for _, d in RS:GetDescendants() do if d.Name == name then return d end end end
local nan = 0 / 0
local big = {} for i = 1, 5000 do big[i] = i end
local payloads = { {}, { nan }, { math.huge, -math.huge }, { "x" }, { string.rep("A", 100000) }, { big }, { Vector3.new(nan, nan, nan) }, { workspace }, { { a = { b = nan } } } }
local sent = 0
for _, name in { "WeaponFire", "WeaponHit", "WeaponReload", "WeaponEquip", "WeaponAim", "InventoryAction", "MatchLeave", "TrainingLeave" } do
	local r = find(name)
	if r and (r:IsA("RemoteEvent") or r:IsA("UnreliableRemoteEvent")) then
		for _, p in payloads do r:FireServer(table.unpack(p, 1, 4)) sent += 1 end
	end
end
local errs = {}
for _, name in { "GetInventory", "GetPlayerState", "ValidateCharacterDraft" } do
	local r = find(name)
	if r and r:IsA("RemoteFunction") then
		for _, p in { { nan }, { "x" }, { big } } do
			local ok, e = pcall(function() return r:InvokeServer(table.unpack(p)) end)
			if not ok then table.insert(errs, name .. ": " .. tostring(e)) end
		end
	end
end
task.wait(2)
return "eventos=" .. sent .. " errores_RF=" .. (#errs == 0 and "0" or table.concat(errs, " ; "))
