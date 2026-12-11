local Players = game:GetService("Players")
local Teams = game:GetService("Teams")
local RunService = game:GetService("RunService")
local rules = require(script:WaitForChild("Dominio"))
local objective = workspace:WaitForChild("ElAliviadero"):WaitForChild("PuntoCentral")
local zone = objective:WaitForChild("Volumen")
local ring = objective:WaitForChild("Corona neutra"):GetChildren()
local teamA = Teams:WaitForChild("A - Cian")
local teamB = Teams:WaitForChild("B - Ambar")
local captureSeconds = script:WaitForChild("SegundosDeCaptura").Value
local radius = zone.Size.X * .5
local value, owner, lastDraw = 0, "", ""
local colors = {
    A = Color3.fromRGB(86, 222, 216),
    B = Color3.fromRGB(255, 172, 98),
    neutral = Color3.fromRGB(255, 241, 201),
    contested = Color3.fromRGB(204, 155, 239),
}
table.sort(ring, function(a, b) return a.Name < b.Name end)

local sign = Instance.new("BillboardGui")
sign.Name = "Indicador de control"
sign.Adornee = zone
sign.Size = UDim2.fromOffset(176, 28)
sign.StudsOffsetWorldSpace = Vector3.new(0, 8, 0)
sign.MaxDistance = 270
sign.AlwaysOnTop = false
sign.Parent = zone
local caption = Instance.new("TextLabel")
caption.Size = UDim2.fromScale(1, 1)
caption.BackgroundColor3 = Color3.fromRGB(23, 28, 35)
caption.BackgroundTransparency = .16
caption.BorderSizePixel = 0
caption.FontFace = Font.new("rbxasset://fonts/families/RobotoCondensed.json", Enum.FontWeight.Bold)
caption.TextSize = 15
caption.Text = "PUNTO NEUTRAL"
caption.TextColor3 = colors.neutral
caption.Parent = sign

local function occupants()
    local a, b = 0, 0
    for _, player in ipairs(Players:GetPlayers()) do
        local character = player.Character
        local humanoid = character and character:FindFirstChildOfClass("Humanoid")
        local root = character and character:FindFirstChild("HumanoidRootPart")
        if root and humanoid and humanoid.Health > 0 then
            local p = zone.CFrame:PointToObjectSpace(root.Position)
            if math.abs(p.Y) <= zone.Size.Y * .5 and p.X * p.X + p.Z * p.Z <= radius * radius then
                if player.Team == teamA then a = a + 1 end
                if player.Team == teamB then b = b + 1 end
            end
        end
    end
    return a, b
end

local function draw(state, active)
    local percent = math.floor(math.abs(value) * 100 + .5)
    local progressSide = value >= 0 and "A" or "B"
    local stamp = table.concat({state, owner, progressSide, active, tostring(percent)}, "/")
    if stamp == lastDraw then return end
    lastDraw = stamp
    objective:SetAttribute("Equipo", owner)
    objective:SetAttribute("Estado", state)
    objective:SetAttribute("Progreso", math.floor(value * 100 + .5))
    local dispute = state == "Disputa"
    local label, ink = "PUNTO NEUTRAL", colors.neutral
    if dispute then
        label, ink = "EN DISPUTA", colors.contested
    elseif state == "Neutralizando" then
        label, ink = "NEUTRALIZANDO  " .. (100 - percent) .. "%", colors[active]
    elseif state == "Capturando" then
        label, ink = "CAPTURA " .. active .. "  " .. percent .. "%", colors[active]
    elseif state == "Vacío" and percent > 0 and percent < 100 then
        label, ink = "EN PAUSA  " .. percent .. "%", colors[progressSide]
    elseif owner ~= "" then
        label, ink = "CONTROL  " .. owner, colors[owner]
    end
    caption.Text, caption.TextColor3 = label, ink
    local lit = math.floor(#ring * math.abs(value) + .5)
    for i, piece in ipairs(ring) do
        piece.Color = dispute and colors.contested or (i <= lit and colors[progressSide] or colors.neutral)
    end
end

draw("Vacío", "")
local elapsed = 0
RunService.Heartbeat:Connect(function(dt)
    elapsed = elapsed + dt
    if elapsed < .10 then return end
    local a, b = occupants()
    local state
    value, owner, state = rules.step(value, owner, a, b, elapsed, captureSeconds)
    elapsed = 0
    draw(state, a > 0 and "A" or (b > 0 and "B" or ""))
end)
