-- Contexto: Edit. SOLO LECTURA. Inventario del lugar y mapas guardados.
local SS = game:GetService("ServerStorage")
local function count(root, class) local n = 0 for _, d in root:GetDescendants() do if d:IsA(class) then n += 1 end end return n end
local out = { "PlaceId=" .. game.PlaceId .. " StreamingEnabled=" .. tostring(workspace.StreamingEnabled) }
for _, s in { game:GetService("ServerScriptService"), game:GetService("ReplicatedStorage"), game:GetService("StarterPlayer") } do
	table.insert(out, string.format("%s: scripts=%d modules=%d", s.Name, count(s, "BaseScript"), count(s, "ModuleScript")))
end
table.insert(out, "Workspace partes=" .. count(workspace, "BasePart"))
local function mapInfo(m)
	local parts, loose, spawns, scripts = 0, 0, 0, 0
	for _, d in m:GetDescendants() do
		if d:IsA("BasePart") then parts += 1 if not d.Anchored then loose += 1 end end
		if d:IsA("SpawnLocation") or d.Name:lower():find("spawn") then spawns += 1 end
		if d:IsA("LuaSourceContainer") then scripts += 1 end
	end
	return string.format("%s partes=%d sin_anclar=%d spawns=%d scripts=%d MapId=%s", m:GetFullName(), parts, loose, spawns, scripts, tostring(m:GetAttribute("MapId")))
end
for _, root in { SS:FindFirstChild("Maps"), workspace:FindFirstChild("MapWorkshop") } do
	if root then for _, m in root:GetChildren() do if m:IsA("Model") then table.insert(out, mapInfo(m)) end end end
end
local w = SS:FindFirstChild("Weapons")
table.insert(out, "ServerStorage.Weapons=" .. (w and #w:GetChildren() or 0) .. " scripts_dentro=" .. (w and count(w, "LuaSourceContainer") or 0))
return table.concat(out, "\n")
