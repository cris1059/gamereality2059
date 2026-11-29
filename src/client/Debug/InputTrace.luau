--!strict

-- Studio-only diagnostic for "input lag / stuck movement" reports
-- (DevConfig.InputTrace = true). Prints, prefixed "[TRAZA]", every press and
-- release of the movement / sprint / crouch keys with the state of the
-- character at that moment, and flags:
--   * movement starting late after a key press (RETRASO),
--   * the character still moving after every movement key was released
--     (ATASCADO), with how long it lasted,
--   * keyboard events arriving in a burst (RAFAGA: several within a few ms,
--     i.e. held back and delivered together),
--   * gaps in the DRAWN frames (RenderStepped) while the simulation
--     (Heartbeat) keeps running: input is handled with the drawn frames, so
--     a stalled draw holds the keys back while the character keeps moving,
--   * slow simulated frames, humanoid state changes, window focus changes,
--   * a tap whose press and release arrive together (TECLA RETENIDA), and
--     a key whose real state (IsKeyDown) differs from the events received
--     (DESINCRONIZADO), each with the mouse's events at the time: mouse
--     still flowing = only the keyboard was held back.
-- Incidents are also kept (last 60) in the LocalPlayer attribute
-- "R2059TraceIncidents" so they can be read while the game is still running.

local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local Stats = game:GetService("Stats")
local UserInputService = game:GetService("UserInputService")

local InputTrace = {}

local WATCHED = {
	[Enum.KeyCode.W] = "W",
	[Enum.KeyCode.A] = "A",
	[Enum.KeyCode.S] = "S",
	[Enum.KeyCode.D] = "D",
	[Enum.KeyCode.LeftShift] = "SHIFT",
	[Enum.KeyCode.RightShift] = "SHIFT_D",
	[Enum.KeyCode.C] = "C",
	[Enum.KeyCode.LeftControl] = "CTRL",
	[Enum.KeyCode.Space] = "ESPACIO",
}
local MOVE_KEYS = { Enum.KeyCode.W, Enum.KeyCode.A, Enum.KeyCode.S, Enum.KeyCode.D }

local started = false

function InputTrace.Start()
	if started or not RunService:IsStudio() then
		return
	end
	started = true
	local t0 = os.clock()
	local held: { [Enum.KeyCode]: boolean } = {}
	local lastPress = 0
	local lastPressWasFirst = false
	local lastRelease = 0
	local moving = false
	local stuckSince: number? = nil
	local stuckReported = false
	local lastEvent = 0
	local burst = 0
	local lastRender = os.clock()
	local renderGapReported = false
	local incidents: { string } = {}
	local pressedAt: { [Enum.KeyCode]: number } = {}
	local lastMoveChange = 0 -- any movement key pressed / released
	local mouseTimes: { number } = {} -- mouse movement events, last 0.5 s
	local mismatchSince: { [Enum.KeyCode]: number } = {}
	local mismatchReported: { [Enum.KeyCode]: boolean } = {}
	local focused = true

	-- u = Unix ms, the same clock as the out-of-Studio keyboard probe
	-- (.roblox-harness/studio-probes/10_sonda_teclado_windows.ps1).
	local function line(text: string)
		print(string.format("[TRAZA] %7.3f u=%d %s", os.clock() - t0, DateTime.now().UnixTimestampMillis, text))
	end

	local function incident(text: string)
		line(text)
		table.insert(incidents, string.format("%.1f u=%d %s", os.clock() - t0, DateTime.now().UnixTimestampMillis, text))
		while #incidents > 60 do
			table.remove(incidents, 1)
		end
		Players.LocalPlayer:SetAttribute("R2059TraceIncidents", table.concat(incidents, "\n"))
	end

	local function character(): (Humanoid?, BasePart?)
		local char = Players.LocalPlayer.Character
		local humanoid = char and char:FindFirstChildOfClass("Humanoid")
		local root = char and char:FindFirstChild("HumanoidRootPart")
		return humanoid, if root and root:IsA("BasePart") then root else nil
	end

	local function speedOf(root: BasePart?): number
		if not root then
			return 0
		end
		local v = root.AssemblyLinearVelocity
		return Vector3.new(v.X, 0, v.Z).Magnitude
	end

	local function anyMoveKeyHeld(): boolean
		for _, key in MOVE_KEYS do
			if held[key] then
				return true
			end
		end
		return false
	end

	local function gpuMs(): string
		local ok, value = pcall(function()
			return Stats.RenderGPUFrameTime
		end)
		return if ok and type(value) == "number" then string.format("%.1f", value) else "?"
	end

	local function state(): string
		local humanoid, root = character()
		if not humanoid then
			return "(sin personaje)"
		end
		return string.format("mov=%.2f vel=%.1f walk=%.0f estado=%s", humanoid.MoveDirection.Magnitude, speedOf(root),
			humanoid.WalkSpeed, humanoid:GetState().Name)
	end

	-- Mouse movement around now: if it kept arriving while keys were held
	-- back, only the keyboard was delayed (a program hooking the keyboard);
	-- if it also stopped / came in a lump, all of the input was.
	local function mouse(): string
		local now = os.clock()
		while mouseTimes[1] and now - mouseTimes[1] > 0.5 do
			table.remove(mouseTimes, 1)
		end
		local last = mouseTimes[#mouseTimes]
		return string.format("ratón: %d mov. en 500 ms, último hace %s", #mouseTimes,
			if last then string.format("%.0f ms", (now - last) * 1000) else "más de 500 ms")
	end

	-- Several key events within a few ms: they were held back and delivered together.
	local function noteEvent()
		local now = os.clock()
		if now - lastEvent < 0.006 then
			burst += 1
			if burst == 2 then
				incident(string.format("<<< RAFAGA: teclas entregadas de golpe (dibujo hace %.0f ms, GPU %s ms) | %s | %s",
					(now - lastRender) * 1000, gpuMs(), mouse(), state()))
			end
		else
			burst = 0
		end
		lastEvent = now
	end

	UserInputService.InputBegan:Connect(function(input, processed)
		local name = WATCHED[input.KeyCode]
		if name then
			noteEvent()
			if table.find(MOVE_KEYS, input.KeyCode) then
				lastPressWasFirst = not anyMoveKeyHeld()
				lastPress = os.clock()
				lastMoveChange = lastPress
			end
			pressedAt[input.KeyCode] = os.clock()
			held[input.KeyCode] = true
			line(string.format("PULSA %s%s | %s", name, if processed then " (lo tomó la interfaz)" else "", state()))
		end
	end)
	UserInputService.InputEnded:Connect(function(input, processed)
		local name = WATCHED[input.KeyCode]
		if name then
			noteEvent()
			held[input.KeyCode] = false
			if table.find(MOVE_KEYS, input.KeyCode) then
				lastMoveChange = os.clock()
				if not anyMoveKeyHeld() then
					lastRelease = lastMoveChange
					stuckSince = nil
					stuckReported = false
				end
			end
			line(string.format("SUELTA %s%s | %s", name, if processed then " (lo tomó la interfaz)" else "", state()))
			-- A real tap lasts 30+ ms: press and release this close together were
			-- held back somewhere and delivered at once.
			local pressed = pressedAt[input.KeyCode]
			if pressed and os.clock() - pressed < 0.015 then
				incident(string.format("<<< TECLA RETENIDA: %s pulsada y soltada en %.0f ms (llegaron juntas) | %s | %s",
					name, (os.clock() - pressed) * 1000, mouse(), state()))
			end
			pressedAt[input.KeyCode] = nil
		end
	end)
	UserInputService.InputChanged:Connect(function(input)
		if input.UserInputType == Enum.UserInputType.MouseMovement then
			table.insert(mouseTimes, os.clock())
			if #mouseTimes > 400 then
				table.remove(mouseTimes, 1)
			end
		end
	end)
	UserInputService.WindowFocusReleased:Connect(function()
		focused = false
		incident("VENTANA PIERDE EL FOCO | teclas sostenidas: " .. (if anyMoveKeyHeld() then "sí" else "no") .. " | " .. state())
	end)
	UserInputService.WindowFocused:Connect(function()
		focused = true
		incident("VENTANA RECUPERA EL FOCO | " .. state())
	end)
	UserInputService.TextBoxFocused:Connect(function()
		incident("UN CUADRO DE TEXTO TOMÓ EL TECLADO")
	end)

	local function watchHumanoid(char: Model)
		local humanoid = char:WaitForChild("Humanoid", 10)
		if humanoid and humanoid:IsA("Humanoid") then
			humanoid.StateChanged:Connect(function(old, new)
				if new ~= Enum.HumanoidStateType.Running and new ~= Enum.HumanoidStateType.RunningNoPhysics then
					line(string.format("ESTADO %s -> %s", old.Name, new.Name))
				end
			end)
		end
	end
	Players.LocalPlayer.CharacterAdded:Connect(watchHumanoid)
	if Players.LocalPlayer.Character then
		task.spawn(watchHumanoid, Players.LocalPlayer.Character)
	end

	-- Drawn frames.
	RunService.RenderStepped:Connect(function(dt)
		local now = os.clock()
		if renderGapReported then
			incident(string.format("dibujo reanudado tras %.0f ms sin dibujar", (now - lastRender) * 1000))
			renderGapReported = false
		elseif dt > 0.1 then
			incident(string.format("FOTOGRAMA DIBUJADO LENTO %.0f ms (GPU %s ms)", dt * 1000, gpuMs()))
		end
		lastRender = now
	end)

	-- Simulated frames.
	RunService.Heartbeat:Connect(function(dt)
		local now = os.clock()
		if dt > 0.04 then
			line(string.format("FOTOGRAMA LENTO %.0f ms", dt * 1000))
		end
		if not renderGapReported and now - lastRender > 0.25 then
			renderGapReported = true
			incident(string.format("<<< SIN DIBUJAR desde hace %.0f ms mientras la simulación sigue (GPU %s ms) | %s",
				(now - lastRender) * 1000, gpuMs(), state()))
		end
		local humanoid, root = character()
		if not humanoid then
			return
		end
		local isMoving = humanoid.MoveDirection.Magnitude > 0.1
		if isMoving ~= moving then
			moving = isMoving
			-- (timed from the last change to any movement key: with A and D held
			-- together the input cancels out, and letting one go starts it again)
			if isMoving then
				local delay = (now - lastMoveChange) * 1000
				local late = lastPressWasFirst and delay > 120
				local text = string.format("EMPIEZA A MOVERSE (%.0f ms tras pulsar) | %s", delay, state())
				if late then
					incident("<<< RETRASO " .. text)
				else
					line(text)
				end
			else
				local cause = if anyMoveKeyHeld() then "teclas opuestas se anulan" else "tras soltar"
				line(string.format("DEJA DE MOVERSE (%.0f ms %s) | %s", (now - lastMoveChange) * 1000, cause, state()))
			end
		end
		-- Still moving with every movement key up.
		if not anyMoveKeyHeld() and (isMoving or speedOf(root) > 2) and now - lastRelease > 0.15 then
			stuckSince = stuckSince or now
			if not stuckReported and now - (stuckSince :: number) > 0.1 then
				stuckReported = true
				incident(string.format("<<< ATASCADO: se mueve sin teclas | %s", state()))
			end
		elseif stuckSince and stuckReported then
			incident(string.format("fin del atasco tras %.2f s", now - stuckSince))
			stuckSince = nil
			stuckReported = false
		end
		-- The keyboard's real state against the events received: a release
		-- (or press) not delivered yet shows up here before its event arrives.
		for key, name in WATCHED do
			if focused and (held[key] == true) ~= UserInputService:IsKeyDown(key) then
				mismatchSince[key] = mismatchSince[key] or now
				if not mismatchReported[key] and now - (mismatchSince[key] :: number) > 0.1 then
					mismatchReported[key] = true
					incident(string.format("<<< DESINCRONIZADO: %s %s según el teclado, sin su evento | %s | %s", name,
						if held[key] then "ya suelta" else "pulsada", mouse(), state()))
				end
			elseif mismatchSince[key] then
				if mismatchReported[key] then
					incident(string.format("%s: evento llegó %.0f ms tarde", name, (now - (mismatchSince[key] :: number)) * 1000))
				end
				mismatchSince[key] = nil
				mismatchReported[key] = nil
			end
		end
	end)
	print("[TRAZA] registro de entrada activo (DevConfig.InputTrace)")
end

return InputTrace
