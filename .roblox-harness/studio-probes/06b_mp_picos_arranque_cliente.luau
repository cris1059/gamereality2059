-- Contexto: Client, justo después de 06a (en la misma ventana de ~4 s). SOLO LECTURA.
-- Lista cuadros >60 ms y sus scopes (profundidad <=9, >8 ms). Al terminar, en Edit:
--   require("@rbx/LibMP").Control:EnableProfiler(false)
-- AVISO: execute_luau pesados (escaneos, clonados) también generan picos; no medir en paralelo.
local LibMP = require("@rbx/LibMP")
task.wait(1)
local s = LibMP.Session.OpenFromBuffer(LibMP.Control:CaptureToBufferSync())
local toMs = s:FetchGlobalDesc().TickToMsCpu
local fmin, fmax = s:GetFrameIdMin(), s:GetFrameIdMax()
local spikes = {}
for i = fmin, fmax do
	local fd = s:GetFrameDesc(i)
	if fd then local ms = (fd:TickEndCpu() - fd:TickStartCpu()) * toMs if ms > 60 then spikes[i] = ms end end
end
local agg, mn, tn = {}, {}, {}
local iter = s:CreateLogIterator()
local st = iter:GetState()
iter:RewindTo(0, 0)
while iter:Step() do
	if st:IsExit() and not st:ThreadStackIsUnderflowed() and not st:ThreadStackWasOverflowed() and spikes[st:FrameId()] then
		local depth = st:ThreadStackDepth()
		local el = depth <= 9 and iter:GetCurrentThreadStackElement(depth)
		if el then
			local dt = (st:Timestamp() - el:EnterTimestamp()) * toMs
			local tm, tid = st:TimerId(), st:ThreadId()
			mn[tm] = mn[tm] or tostring(s:FetchTimerDesc(tm).TimerName)
			tn[tid] = tn[tid] or tostring(s:FetchThreadDesc(tid).ThreadName)
			if dt > 8 and not mn[tm]:find("Sleep") and not mn[tm]:find("Idle") then
				local key = st:FrameId() .. " d" .. depth .. " " .. tn[tid] .. " > " .. mn[tm]
				agg[key] = (agg[key] or 0) + dt
			end
		end
	end
end
local out = { string.format("ventana %d..%d", fmin, fmax) }
for id, ms in spikes do table.insert(out, string.format("PICO cuadro %d = %.0f ms", id, ms)) end
local rows = {}
for k, v in agg do table.insert(rows, { k, v }) end
table.sort(rows, function(a, b) return a[1] < b[1] end)
for r = 1, math.min(40, #rows) do table.insert(out, string.format("%6.0f ms  %s", rows[r][2], rows[r][1])) end
return table.concat(out, "\n")
