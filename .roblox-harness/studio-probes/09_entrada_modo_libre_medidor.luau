-- Contexto: Client, en el LOBBY (antes de pulsar MODO LIBRE > JUGAR). SOLO LECTURA.
-- Deja un medidor 15 s; después lee _G.R2059Entry. Mide los cuadros lentos que pagaría el jugador al
-- entrar a la ciudad (cada cuadro lento retrasa las teclas: es input lag en ese momento).
local RunService = game:GetService("RunService")
_G.R2059Entry = nil
task.spawn(function()
	local frames, slow, worst, over = 0, 0, 0, 0
	local c = RunService.Heartbeat:Connect(function(dt)
		frames += 1
		if dt > 0.05 then slow += 1 over += dt end
		if dt > worst then worst = dt end
	end)
	task.wait(15)
	c:Disconnect()
	local m = workspace:FindFirstChild("City2059Colisiones")
	local n = 0
	if m then for _, d in m:GetDescendants() do if d:IsA("BasePart") then n += 1 end end end
	_G.R2059Entry = string.format("cuadros=%d lentos(>50ms)=%d peor=%.0f ms tiempo_en_lentos=%.0f ms | colisiones transmitidas=%d", frames, slow, worst * 1000, over * 1000, n)
end)
return "medidor de entrada activo (15 s): pulsa MODO LIBRE > JUGAR ahora"
