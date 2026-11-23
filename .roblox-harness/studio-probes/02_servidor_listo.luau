-- Contexto: Server (durante Play). SOLO LECTURA. Espera ServerReady y resume.
local RS = game:GetService("ReplicatedStorage")
local t0 = os.clock()
local runtime
repeat runtime = RS:FindFirstChild("Runtime", true) task.wait(0.5)
until os.clock() - t0 > 30 or (runtime and runtime:GetAttribute("ServerReady"))
local out = { string.format("espera=%.1fs", os.clock() - t0) }
local n = 0 for _, d in RS:GetDescendants() do if d:IsA("RemoteEvent") or d:IsA("RemoteFunction") or d:IsA("UnreliableRemoteEvent") then n += 1 end end
table.insert(out, "remotes=" .. n .. " (esperado 26 al 2026-11-22)")
if runtime then for k, v in runtime:GetAttributes() do table.insert(out, k .. "=" .. tostring(v)) end end
return table.concat(out, "\n")
