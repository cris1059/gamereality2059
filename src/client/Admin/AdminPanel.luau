--!strict

-- Admin bar: only for players the server marks IsAdmin (AdminService). It
-- lives over everything (hub, loading screen, map intro, match) so the
-- options can be set from the menu before entering a match. F2 or the ADMIN
-- tab at the left edge open it; while open the mouse is free (FreeCursor).
--   SIN COOLDOWNS   abilities ready again at once (server-side)
--   SALTAR INTRO    no map flyover when entering a map
--   SALTAR AHORA    ends the intro that is up right now
--   VENTISCA        plays / stops the map's storm where the admin stands
--                   (server answers on AdminCommand with the state)
-- The two options are player attributes only the server sets (AdminCommand);
-- the panel shows what the server has applied.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")

local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local AdminConfig = require(root.Config.AdminConfig)
local RemoteNames = require(root.Network.RemoteNames)
local HUDConfig = require(script.Parent.Parent.HUD.HUDConfig)
local FreeCursor = require(script.Parent.Parent.UI.FreeCursor)

local AdminPanel = {}
AdminPanel.__index = AdminPanel

local PALETTE = HUDConfig.Palette
local FONTS = HUDConfig.Fonts
local CURSOR_REASON = "AdminPanel"
local ON = Color3.fromHex("3DFFA8")
-- VENTISCA button: azul rey
local ROYAL_BLUE = Color3.fromHex("4169E1")

export type Handlers = {
	isIntroActive: () -> boolean,
	skipIntro: () -> boolean,
}

local function new(className: string, props: { [string]: any }, parent: Instance?): any
	local item = Instance.new(className)
	for key, value in props do
		(item :: any)[key] = value
	end
	item.Parent = parent
	return item
end

local function corner(parent: Instance, radius: number)
	new("UICorner", { CornerRadius = UDim.new(0, radius) }, parent)
end

function AdminPanel.new(playerGui: PlayerGui, handlers: Handlers)
	local player = Players.LocalPlayer
	local screen = new("ScreenGui", {
		Name = "Reality2059Admin",
		ResetOnSpawn = false,
		ZIndexBehavior = Enum.ZIndexBehavior.Sibling,
		-- Over the loading screen (200), the intro and every menu.
		DisplayOrder = 210,
		Enabled = false,
	}, playerGui)
	local tab = new("TextButton", {
		Name = "Tab",
		AnchorPoint = Vector2.new(0, 0.5),
		Position = UDim2.new(0, 0, 0.42, 0),
		Size = UDim2.fromOffset(64, 30),
		BackgroundColor3 = PALETTE.Carbon,
		BackgroundTransparency = 0.15,
		AutoButtonColor = true,
		Font = FONTS.Display,
		Text = "ADMIN",
		TextSize = 13,
		TextColor3 = PALETTE.Amber,
	}, screen)
	corner(tab, 4)
	new("UIStroke", { Color = PALETTE.Amber, Thickness = 1, Transparency = 0.4, ApplyStrokeMode = Enum.ApplyStrokeMode.Border }, tab)

	local panel = new("Frame", {
		Name = "Panel",
		AnchorPoint = Vector2.new(0, 0.5),
		Position = UDim2.new(0, 72, 0.42, 0),
		Size = UDim2.fromOffset(260, 264),
		BackgroundColor3 = PALETTE.Carbon,
		BackgroundTransparency = 0.08,
		Visible = false,
	}, screen)
	corner(panel, 6)
	new("UIStroke", { Color = PALETTE.Amber, Thickness = 1, Transparency = 0.35 }, panel)
	new("UIPadding", {
		PaddingLeft = UDim.new(0, 12), PaddingRight = UDim.new(0, 12),
		PaddingTop = UDim.new(0, 10), PaddingBottom = UDim.new(0, 10),
	}, panel)
	new("UIListLayout", { Padding = UDim.new(0, 8), SortOrder = Enum.SortOrder.LayoutOrder }, panel)
	new("TextLabel", {
		Name = "Title",
		LayoutOrder = 1,
		Size = UDim2.new(1, 0, 0, 18),
		BackgroundTransparency = 1,
		Font = FONTS.Display,
		Text = "ADMIN  //  REALITY 2059",
		TextSize = 15,
		TextColor3 = PALETTE.Amber,
		TextXAlignment = Enum.TextXAlignment.Left,
	}, panel)

	local self = setmetatable({
		_screen = screen,
		_tab = tab,
		_panel = panel,
		_handlers = handlers,
		_remote = nil :: RemoteEvent?,
		_rows = {} :: { [string]: TextLabel },
		_skip = nil :: TextButton?,
		_status = nil :: TextLabel?,
		_storm = nil :: TextButton?,
		_stormOn = false,
		_open = false,
		_connections = {} :: { RBXScriptConnection },
	}, AdminPanel)

	local function optionRow(order: number, optionId: string, label: string)
		local row = new("TextButton", {
			Name = optionId,
			LayoutOrder = order,
			Size = UDim2.new(1, 0, 0, 34),
			BackgroundColor3 = PALETTE.Metal,
			AutoButtonColor = true,
			Font = FONTS.Interface,
			Text = "  " .. label,
			TextSize = 15,
			TextColor3 = PALETTE.White,
			TextXAlignment = Enum.TextXAlignment.Left,
		}, panel)
		corner(row, 4)
		local state = new("TextLabel", {
			Name = "State",
			AnchorPoint = Vector2.new(1, 0.5),
			Position = UDim2.new(1, -8, 0.5, 0),
			Size = UDim2.fromOffset(44, 22),
			BackgroundColor3 = PALETTE.Carbon,
			Font = FONTS.Display,
			Text = "OFF",
			TextSize = 13,
			TextColor3 = PALETTE.Muted,
		}, row)
		corner(state, 3)
		self._rows[optionId] = state
		table.insert(self._connections, row.Activated:Connect(function()
			self:_toggle(optionId)
		end))
		local attribute = (AdminConfig.Options :: any)[optionId]
		table.insert(self._connections, player:GetAttributeChangedSignal(attribute):Connect(function()
			self:_refresh()
		end))
	end
	optionRow(2, "noCooldown", "SIN COOLDOWNS")
	optionRow(3, "skipIntro", "SALTAR INTRO")

	local skip = new("TextButton", {
		Name = "SkipNow",
		LayoutOrder = 4,
		Size = UDim2.new(1, 0, 0, 34),
		BackgroundColor3 = PALETTE.MetalLight,
		AutoButtonColor = true,
		Font = FONTS.Display,
		Text = "SALTAR INTRO AHORA",
		TextSize = 14,
		TextColor3 = PALETTE.Cyan,
	}, panel)
	corner(skip, 4)
	self._skip = skip
	table.insert(self._connections, skip.Activated:Connect(function()
		if self._handlers.skipIntro() then
			self:_say("INTRO SALTADA")
		else
			self:_say("NO HAY INTRO EN CURSO")
		end
	end))
	local storm = new("TextButton", {
		Name = "Storm",
		LayoutOrder = 5,
		Size = UDim2.new(1, 0, 0, 46),
		BackgroundColor3 = ROYAL_BLUE,
		AutoButtonColor = true,
		Font = FONTS.Display,
		Text = "REPRODUCIR VENTISCA",
		TextSize = 17,
		TextColor3 = PALETTE.White,
	}, panel)
	corner(storm, 4)
	self._storm = storm
	table.insert(self._connections, storm.Activated:Connect(function()
		local remote = self._remote
		if not remote then
			self:_say("CONECTANDO CON EL SERVIDOR…")
			return
		end
		remote:FireServer("storm", not self._stormOn)
	end))
	self._status = new("TextLabel", {
		Name = "Status",
		LayoutOrder = 6,
		Size = UDim2.new(1, 0, 0, 30),
		BackgroundTransparency = 1,
		Font = FONTS.Technical,
		Text = "F2  ·  ABRIR / CERRAR",
		TextSize = 12,
		TextColor3 = PALETTE.Muted,
		TextWrapped = true,
		TextXAlignment = Enum.TextXAlignment.Left,
		TextYAlignment = Enum.TextYAlignment.Top,
	}, panel)

	table.insert(self._connections, tab.Activated:Connect(function()
		self:SetOpen(not self._open)
	end))
	table.insert(self._connections, UserInputService.InputBegan:Connect(function(input: InputObject)
		if input.KeyCode == AdminConfig.ToggleKey and screen.Enabled and not UserInputService:GetFocusedTextBox() then
			self:SetOpen(not self._open)
		end
	end))
	-- SALTAR AHORA reads live while the panel is open.
	table.insert(self._connections, game:GetService("RunService").Heartbeat:Connect(function()
		if self._open then
			local active = self._handlers.isIntroActive()
			skip.TextTransparency = if active then 0 else 0.55
			skip.BackgroundTransparency = if active then 0 else 0.5
		end
	end))
	-- Shown once the server says this player is an admin.
	local function onAdmin()
		screen.Enabled = player:GetAttribute("IsAdmin") == true
		if not screen.Enabled then
			self:SetOpen(false)
		end
	end
	table.insert(self._connections, player:GetAttributeChangedSignal("IsAdmin"):Connect(onAdmin))
	onAdmin()
	task.spawn(function()
		local remotes = root:WaitForChild("Runtime"):WaitForChild(RemoteNames.Folder)
		local remote = remotes:WaitForChild(RemoteNames.AdminCommand, 30)
		if remote and remote:IsA("RemoteEvent") then
			self._remote = remote
			-- the server's answer to an action: (actionId, active, message)
			table.insert(self._connections, remote.OnClientEvent:Connect(function(action: any, active: any, message: any)
				if action == "storm" and type(active) == "boolean" then
					self:_setStorm(active)
					if type(message) == "string" then
						self:_say(message)
					end
				end
			end))
		end
	end)
	self:_refresh()
	return self
end

function AdminPanel:_say(text: string)
	local status = self._status
	if status then
		status.Text = text
		status.TextColor3 = PALETTE.Amber
	end
end

function AdminPanel:_setStorm(active: boolean)
	self._stormOn = active
	local button = self._storm
	if button then
		button.Text = if active then "DETENER VENTISCA" else "REPRODUCIR VENTISCA"
		button.TextColor3 = if active then PALETTE.Amber else PALETTE.White
	end
end

function AdminPanel:_refresh()
	local player = Players.LocalPlayer
	for optionId, state in self._rows do
		local enabled = player:GetAttribute((AdminConfig.Options :: any)[optionId]) == true
		state.Text = if enabled then "ON" else "OFF"
		state.TextColor3 = if enabled then PALETTE.Carbon else PALETTE.Muted
		state.BackgroundColor3 = if enabled then ON else PALETTE.Carbon
	end
end

function AdminPanel:_toggle(optionId: string)
	local remote = self._remote
	if not remote then
		self:_say("CONECTANDO CON EL SERVIDOR…")
		return
	end
	local attribute = (AdminConfig.Options :: any)[optionId]
	local enabled = Players.LocalPlayer:GetAttribute(attribute) ~= true
	remote:FireServer(optionId, enabled)
	if optionId == "noCooldown" then
		self:_say(if enabled then "COOLDOWNS DESACTIVADOS (Y REINICIADOS)" else "COOLDOWNS NORMALES")
	else
		self:_say(if enabled then "LAS INTROS DE MAPA SE SALTARÁN" else "INTROS DE MAPA ACTIVAS")
	end
end

function AdminPanel:SetOpen(open: boolean)
	self._open = open
	self._panel.Visible = open
	-- A visible modal button frees the mouse in first person; FreeCursor does
	-- it against the shooter camera's lock.
	self._tab.Modal = open
	FreeCursor.set(CURSOR_REASON, open)
	if open then
		self:_refresh()
	end
end

function AdminPanel:IsOpen(): boolean
	return self._open
end

function AdminPanel:Destroy()
	self:SetOpen(false)
	for _, connection in self._connections do
		connection:Disconnect()
	end
	table.clear(self._connections)
	self._screen:Destroy()
end

return AdminPanel
