-- Contexto: Client, DENTRO del modo libre (ciudad). SOLO LECTURA. ~2 s.
-- Requiere MODO LIBRE: en el lobby clic en MODO LIBRE y luego JUGAR (o DevConfig.QuickStart = "FreeRoam").
-- No ejecutar fuera de MODO LIBRE: sin CityLife el resultado no significa nada.
-- Peatones: animación procedural (sin Animator) -> se mide desplazamiento real.
-- Coches: modelos "Auto" (suelo) y "Aeroauto" (aire).
local Players = game:GetService("Players")
local life = workspace:FindFirstChild("CityLife", true)
if not life then return "ABORTADO: no hay CityLife (¿fuera de MODO LIBRE?)" end
local function pivots(name)
	local t = {}
	for _, d in life:GetDescendants() do if d:IsA("Model") and d.Name == name then t[d] = d:GetPivot().Position end end
	return t
end
local function moved(before, minDist)
	local n, total = 0, 0
	for m, p in before do
		total += 1
		if m.Parent and (m:GetPivot().Position - p).Magnitude > minDist then n += 1 end
	end
	return n, total
end
local peds, cars, air = pivots("Peaton"), pivots("Auto"), pivots("Aeroauto")
task.wait(2)
local pm, pt = moved(peds, 0.5)
local cm, ct = moved(cars, 1)
local am, at = moved(air, 1)
local out = { string.format("peatones %d/%d en movimiento | autos %d/%d | aeroautos %d/%d", pm, pt, cm, ct, am, at) }
local hum = Players.LocalPlayer.Character and Players.LocalPlayer.Character:FindFirstChildOfClass("Humanoid")
local animator = hum and hum:FindFirstChildOfClass("Animator")
if animator then
	local t = {}
	for _, tr in animator:GetPlayingAnimationTracks() do table.insert(t, tr.Name .. ":" .. tr.Priority.Name) end
	table.insert(out, string.format("jugador rig=%s salud=%.0f estado=%s pistas=%d [%s]", hum.RigType.Name, hum.Health, hum:GetState().Name, #t, table.concat(t, ", ")))
else
	table.insert(out, "jugador sin Animator/personaje")
end
return table.concat(out, "\n")
