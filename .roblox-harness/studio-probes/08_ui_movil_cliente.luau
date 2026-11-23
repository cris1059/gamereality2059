-- Contexto: Client, en el lobby, con un dispositivo activo en el Device Simulator.
-- Antes de Play (Edit): StudioDeviceSimulatorService:SetDeviceAsync(<id de "iPhone 17 Pro" o "iPhone 7">)
-- Al terminar (Edit): StudioDeviceSimulatorService:StopSimulationAsync()
-- SOLO LECTURA. Esperado (2026-11-22): fuera=0, texto_cortado=0, IgnoreGuiInset=false en teléfonos.
local pg = game:GetService("Players").LocalPlayer.PlayerGui
local hub = pg:WaitForChild("HubUI", 10)
if not hub or not hub.Enabled then return "ABORTADO: HubUI no visible (¿no estás en el lobby?)" end
local function shown(o)
	local x = o
	while x and x ~= pg do
		if x:IsA("GuiObject") and not x.Visible then return false end
		if x:IsA("LayerCollector") and not x.Enabled then return false end
		x = x.Parent
	end
	return true
end
local off, cut, small = {}, {}, {}
for _, o in hub:GetDescendants() do
	if o:IsA("GuiObject") and shown(o) and o.AbsoluteSize.X > 1 then
		local p, s = o.AbsolutePosition, o.AbsoluteSize
		if p.X + s.X > hub.AbsoluteSize.X + 2 or p.Y + s.Y > hub.AbsoluteSize.Y + 2 or p.X < -2 or p.Y < -2 then table.insert(off, o.Name) end
		if (o:IsA("TextLabel") or o:IsA("TextButton")) and o.Text ~= "" and not o.TextFits and not o.TextScaled then table.insert(cut, o.Name) end
		if o:IsA("GuiButton") and (s.X < 44 or s.Y < 44) then table.insert(small, o.Name) end
	end
end
return string.format("viewport=%s hub=%s IgnoreGuiInset=%s UIScale=%.3f | fuera=%d %s | texto_cortado=%d %s | botones<44px=%d",
	tostring(workspace.CurrentCamera.ViewportSize), tostring(hub.AbsoluteSize), tostring(hub.IgnoreGuiInset), hub:FindFirstChildOfClass("UIScale").Scale,
	#off, table.concat(off, ","):sub(1, 200), #cut, table.concat(cut, ","):sub(1, 200), #small)
