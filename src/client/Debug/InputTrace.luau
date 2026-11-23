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
--   * slow simulated frames, humanoid state changes, window focus changes.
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

	local function line(text: string)
		print(string.format("[TRAZA] %7.3f %s", os.clock() - t0, text))
	end

	local function incident(text: string)
		line(text)
		table.insert(incidents, string.format("%.1f %s", os.clock() - t0, text))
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

	-- Several key events within a few ms: they were held back and delivered together.
	local function noteEvent()
		local now = os.clock()
		if now - lastEvent < 0.006 then
			burst += 1
			if burst == 2 then
				incident(string.format("<<< RAFAGA: teclas entregadas de golpe (dibujo hace %.0f ms, GPU %s ms) | %s",
					(now - lastRender) * 1000, gpuMs(), state()))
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
			end
			held[input.KeyCode] = true
			line(string.format("PULSA %s%s | %s", name, if processed then " (lo tomó la interfaz)" else "", state()))
		end
	end)
	UserInputService.InputEnded:Connect(function(input, processed)
		local name = WATCHED[input.KeyCode]
		if name then
			noteEvent()
			held[input.KeyCode] = false
			if table.find(MOVE_KEYS, input.KeyCode) and not anyMoveKeyHeld() then
				lastRelease = os.clock()
				stuckSince = nil
				stuckReported = false
			end
			line(string.format("SUELTA %s%s | %s", name, if processed then " (lo tomó la interfaz)" else "", state()))
		end
	end)
	UserInputService.WindowFocusReleased:Connect(function()
		incident("VENTANA PIERDE EL FOCO | teclas sostenidas: " .. (if anyMoveKeyHeld() then "sí" else "no") .. " | " .. state())
	end)
	UserInputService.WindowFocused:Connect(function()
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
			if isMoving then
				local delay = (now - lastPress) * 1000
				local late = lastPressWasFirst and delay > 120
				local text = string.format("EMPIEZA A MOVERSE (%.0f ms tras pulsar) | %s", delay, state())
				if late then
					incident("<<< RETRASO " .. text)
				else
					line(text)
				end
			else
				line(string.format("DEJA DE MOVERSE (%.0f ms tras soltar) | %s", (now - lastRelease) * 1000, state()))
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
	end)
	print("[TRAZA] registro de entrada activo (DevConfig.InputTrace)")
end

return InputTrace
