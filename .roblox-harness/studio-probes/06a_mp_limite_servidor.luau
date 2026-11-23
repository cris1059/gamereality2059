-- Contexto: Server, INMEDIATAMENTE después de start_stop_play(true).
-- Play reinicia el MicroProfiler (~100 cuadros); esto sube el límite antes de que el cliente arranque.
local LibMP = require("@rbx/LibMP")
LibMP.Control:EnableProfiler(true)
LibMP.Control:SetFrameLimit(256)
LibMP.Control:EnableCapture(true)
return "MicroProfiler: límite 256"
