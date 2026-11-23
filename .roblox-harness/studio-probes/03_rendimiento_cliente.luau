-- Contexto: Client (durante Play). SOLO LECTURA. Muestra de 5 s.
-- AVISO: con Studio sin foco el cliente se limita a ~15 FPS (66 ms); esa cifra no vale.
local RunService, Stats, Players = game:GetService("RunService"), game:GetService("Stats"), game:GetService("Players")
local dts = {}
local c = RunService.RenderStepped:Connect(function(dt) table.insert(dts, dt) end)
task.wait(5) c:Disconnect()
table.sort(dts)
local s = 0 for _, d in dts do s += d end
local mean = s / math.max(#dts, 1)
return string.format("frames=%d fps=%.1f frame_ms=%.1f p95_ms=%.1f max_ms=%.1f mem_MB=%.0f instancias=%d ping_ms=%.0f",
	#dts, 1 / mean, mean * 1000, (dts[math.max(1, math.floor(#dts * 0.95))] or 0) * 1000, (dts[#dts] or 0) * 1000,
	Stats:GetTotalMemoryUsageMb(), Stats.InstanceCount, Players.LocalPlayer:GetNetworkPing() * 1000)
