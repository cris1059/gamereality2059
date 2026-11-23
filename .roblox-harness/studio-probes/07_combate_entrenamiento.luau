-- Contexto: Client, DENTRO de MODO ENTRENAMIENTO con un arma en la mano (Play, persistencia Mock).
-- Entrar: lobby > MULTIJUGADOR > MODO ENTRENAMIENTO > ENTRENAR > tarjeta del mapa.
-- Si no hay línea de visión, coloca al personaje a 25 studs de un maniquí (solo en Play).
-- Envía 5 disparos legítimos por WeaponFire; el servidor valida y aplica daño.
-- Esperado: munición -5 y daño al maniquí (VK-7: 100 -> 0).
local Players, RS = game:GetService("Players"), game:GetService("ReplicatedStorage")
local char = Players.LocalPlayer.Character
local root = char and char:FindFirstChild("HumanoidRootPart")
local head = char and char:FindFirstChild("Head")
local tool = char and char:FindFirstChildOfClass("Tool")
if not (root and head and tool) then return "ABORTADO: sin personaje o sin arma en la mano" end
local fire for _, d in RS:GetDescendants() do if d.Name == "WeaponFire" then fire = d end end
local map = workspace:FindFirstChild("Matches") and workspace.Matches:FindFirstChildWhichIsA("Model")
if not map then return "ABORTADO: no hay mapa de entrenamiento" end
local params = RaycastParams.new()
params.FilterType = Enum.RaycastFilterType.Exclude
params.FilterDescendantsInstances = { char }
local function visible(h: Humanoid): boolean
	local target = h.Parent.HumanoidRootPart.Position
	local r = workspace:Raycast(head.Position, target - head.Position, params)
	return r ~= nil and r.Instance:IsDescendantOf(h.Parent)
end
local dummies = {}
for _, h in map:GetDescendants() do
	if h:IsA("Humanoid") and h.Health > 0 and h.Parent:FindFirstChild("HumanoidRootPart") then table.insert(dummies, h) end
end
local best
for _, h in dummies do if visible(h) then best = h break end end
if not best then
	for _, h in dummies do
		local t = h.Parent.HumanoidRootPart
		for _, dir in { t.CFrame.LookVector, -t.CFrame.LookVector, t.CFrame.RightVector, -t.CFrame.RightVector } do
			local spot = t.Position + dir * 25
			root.CFrame = CFrame.lookAt(spot, Vector3.new(t.Position.X, spot.Y, t.Position.Z))
			task.wait(1.5)
			if visible(h) then best = h break end
		end
		if best then break end
	end
end
if not best then return "mapa=" .. map.Name .. ": sin línea de visión a ningún maniquí" end
local target = best.Parent.HumanoidRootPart
local before, ammo = best.Health, tool:GetAttribute("Ammo")
task.wait(1.2)
for _ = 1, 5 do
	fire:FireServer(head.Position, { (target.Position - head.Position).Unit }, workspace:GetServerTimeNow())
	task.wait(0.35)
end
task.wait(1)
return string.format("mapa=%s | %s a %.0f studs: salud %.0f -> %.0f | munición %s -> %s | %s", map.Name, best.Parent.Name,
	(target.Position - head.Position).Magnitude, before, best.Health, tostring(ammo), tostring(tool:GetAttribute("Ammo")), tool.Name)
