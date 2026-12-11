--!strict

-- Client side of matches played on this server (MatchService). Follows
-- MatchState: on the first countdown / playing state it asks the game to
-- enter the map in shooter mode; it shows the score (both teams, time left,
-- the score limit), the countdown, the kill feed and, at the end, the
-- results; on "closed" (or after leaving) the game goes back to the lobby.
-- Hold P to leave a match early.

local ContextActionService = game:GetService("ContextActionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local RemoteNames = require(root.Network.RemoteNames)
local MatchConfig = require(root.Config.MatchConfig)
local CombatHUD = require(script.Parent.Parent.HUD.CombatHUD)
local ClipPlayer = require(script.Parent.Parent.Combat.ClipPlayer)

local MatchController = {}
MatchController.__index = MatchController

local LEAVE_ACTION = "Reality2059LeaveMatch"
local LEAVE_HOLD = 1.5
local TEXT = Color3.fromRGB(236, 240, 255)
local MUTED = Color3.fromRGB(150, 158, 182)
local PANEL = Color3.fromRGB(8, 10, 20)

local function label(parent: Instance, name: string, text: string, size: UDim2, position: UDim2, font: Enum.Font, textSize: number, color: Color3): TextLabel
	local item = Instance.new("TextLabel")
	item.Name = name
	item.Size = size
	item.Position = position
	item.BackgroundTransparency = 1
	item.Font = font
	item.Text = text
	item.TextSize = textSize
	item.TextColor3 = color
	item.TextStrokeTransparency = 0.6
	item.Parent = parent
	return item
end

local function panel(parent: Instance, name: string, size: UDim2, position: UDim2, anchor: Vector2): Frame
	local frame = Instance.new("Frame")
	frame.Name = name
	frame.AnchorPoint = anchor
	frame.Size = size
	frame.Position = position
	frame.BackgroundColor3 = PANEL
	frame.BackgroundTransparency = 0.25
	frame.BorderSizePixel = 0
	frame.Parent = parent
	local round = Instance.new("UICorner")
	round.CornerRadius = UDim.new(0, 6)
	round.Parent = frame
	return frame
end

local function teamColor(teamId: string?): Color3
	local info = teamId and MatchConfig.Teams[teamId]
	return if info then info.color else MUTED
end

local function teamName(teamId: string?): string
	local info = teamId and MatchConfig.Teams[teamId]
	return if info then info.name else ""
end

-- onEnter(mapKey, view): enter the map in shooter mode (view: the MatchState
-- that started it, for the countdown); onExit(): back to the lobby.
function MatchController.new(playerGui: PlayerGui, onEnter: (string, any) -> (), onExit: () -> ())
	local screen = Instance.new("ScreenGui")
	screen.Name = "MatchHUD"
	screen.ResetOnSpawn = false
	screen.IgnoreGuiInset = true
	screen.DisplayOrder = 95
	screen.Enabled = false
	screen.Parent = playerGui

	-- Score bar (top centre): A score · time · B score.
	local bar = panel(screen, "Score", UDim2.fromOffset(360, 62), UDim2.new(0.5, 0, 0, 10), Vector2.new(0.5, 0))
	local scoreA = label(bar, "ScoreA", "0", UDim2.fromOffset(90, 40), UDim2.fromOffset(10, 4), Enum.Font.SciFi, 34, teamColor("A"))
	local clock = label(bar, "Clock", "--:--", UDim2.fromOffset(160, 30), UDim2.fromOffset(100, 4), Enum.Font.SciFi, 26, TEXT)
	local scoreB = label(bar, "ScoreB", "0", UDim2.fromOffset(90, 40), UDim2.fromOffset(260, 4), Enum.Font.SciFi, 34, teamColor("B"))
	local subtitle = label(bar, "Subtitle", "", UDim2.new(1, -20, 0, 16), UDim2.fromOffset(10, 42), Enum.Font.Code, 11, MUTED)
	local yourTeam = label(screen, "YourTeam", "", UDim2.fromOffset(360, 18), UDim2.new(0.5, -180, 0, 76), Enum.Font.Code, 12, TEXT)
	local leaveHint = label(screen, "LeaveHint", "HOLD P TO LEAVE THE MATCH", UDim2.fromOffset(320, 16), UDim2.new(0, 16, 0, 60), Enum.Font.Code, 11, MUTED)
	leaveHint.TextXAlignment = Enum.TextXAlignment.Left

	-- Zone control: who holds the point, capture progress, contested.
	local point = panel(screen, "Point", UDim2.fromOffset(280, 42), UDim2.new(0.5, 0, 0, 104), Vector2.new(0.5, 0))
	point.Visible = false
	local pointLabel = label(point, "State", "", UDim2.new(1, -16, 0, 18), UDim2.fromOffset(8, 4), Enum.Font.Code, 13, TEXT)
	local track = Instance.new("Frame")
	track.Name = "Track"
	track.Position = UDim2.fromOffset(10, 28)
	track.Size = UDim2.new(1, -20, 0, 6)
	track.BackgroundColor3 = Color3.fromRGB(40, 44, 60)
	track.BorderSizePixel = 0
	track.Parent = point
	local fill = Instance.new("Frame")
	fill.Name = "Fill"
	fill.Size = UDim2.fromScale(0, 1)
	fill.BorderSizePixel = 0
	fill.Parent = track

	-- Countdown (centre).
	local countdown = label(screen, "Countdown", "", UDim2.fromOffset(600, 60), UDim2.new(0.5, -300, 0.3, 0), Enum.Font.SciFi, 40, TEXT)

	-- Kill feed (top right).
	local feed = Instance.new("Frame")
	feed.Name = "KillFeed"
	feed.AnchorPoint = Vector2.new(1, 0)
	feed.Position = UDim2.new(1, -16, 0, 60)
	feed.Size = UDim2.fromOffset(340, 180)
	feed.BackgroundTransparency = 1
	feed.Parent = screen
	local feedLayout = Instance.new("UIListLayout")
	feedLayout.Padding = UDim.new(0, 4)
	feedLayout.HorizontalAlignment = Enum.HorizontalAlignment.Right
	feedLayout.SortOrder = Enum.SortOrder.LayoutOrder
	feedLayout.Parent = feed

	-- Results (full panel).
	local results = panel(screen, "Results", UDim2.fromOffset(560, 420), UDim2.fromScale(0.5, 0.5), Vector2.new(0.5, 0.5))
	results.BackgroundTransparency = 0.08
	results.Visible = false
	local resultTitle = label(results, "Title", "", UDim2.new(1, 0, 0, 50), UDim2.fromOffset(0, 18), Enum.Font.SciFi, 40, TEXT)
	local resultScore = label(results, "Score", "", UDim2.new(1, 0, 0, 26), UDim2.fromOffset(0, 68), Enum.Font.SciFi, 22, MUTED)
	local table_ = Instance.new("Frame")
	table_.Name = "Players"
	table_.Position = UDim2.fromOffset(24, 108)
	table_.Size = UDim2.new(1, -48, 0, 250)
	table_.BackgroundTransparency = 1
	table_.Parent = results
	local tableLayout = Instance.new("UIListLayout")
	tableLayout.Padding = UDim.new(0, 2)
	tableLayout.SortOrder = Enum.SortOrder.LayoutOrder
	tableLayout.Parent = table_
	local back = Instance.new("TextButton")
	back.Name = "Back"
	back.AnchorPoint = Vector2.new(0.5, 1)
	back.Position = UDim2.new(0.5, 0, 1, -14)
	back.Size = UDim2.fromOffset(240, 40)
	back.BackgroundColor3 = Color3.fromRGB(30, 60, 90)
	back.Font = Enum.Font.SciFi
	back.Text = "BACK TO LOBBY"
	back.TextSize = 18
	back.TextColor3 = TEXT
	back.Parent = results
	local backRound = Instance.new("UICorner")
	backRound.CornerRadius = UDim.new(0, 6)
	backRound.Parent = back

	-- Score strip and elimination feed are drawn by the HUD (MatchBar /
	-- KillFeed); this screen keeps the countdown, the leave hint and results.
	bar.Visible = false
	yourTeam.Visible = false
	feed.Visible = false
	local self = setmetatable({
		_screen = screen,
		_hud = CombatHUD.get(),
		_scoreA = scoreA,
		_scoreB = scoreB,
		_clock = clock,
		_subtitle = subtitle,
		_yourTeam = yourTeam,
		_countdown = countdown,
		_point = point,
		_pointLabel = pointLabel,
		_pointFill = fill,
		_feed = feed,
		_results = results,
		_resultTitle = resultTitle,
		_resultScore = resultScore,
		_table = table_,
		_onEnter = onEnter,
		_onExit = onExit,
		_state = nil :: any,
		_celebrated = nil :: any, -- match id of the last victory celebrated (ClipPlayer)
		_inMatch = false,
		_leaveRemote = nil :: RemoteEvent?,
		_leaveStarted = nil :: number?,
	}, MatchController)
	back.Activated:Connect(function()
		self._results.Visible = false
		self._screen.Enabled = false
	end)
	task.spawn(function()
		local remotes = root:WaitForChild("Runtime"):WaitForChild(RemoteNames.Folder)
		local state = remotes:WaitForChild(RemoteNames.MatchState)
		self._leaveRemote = remotes:WaitForChild(RemoteNames.MatchLeave) :: RemoteEvent
		if state:IsA("RemoteEvent") then
			state.OnClientEvent:Connect(function(view)
				self:_onState(view)
			end)
		end
	end)
	RunService.RenderStepped:Connect(function()
		self:_tick()
	end)
	return self
end

function MatchController:IsInMatch(): boolean
	return self._inMatch
end

function MatchController:_showResults(view)
	local result = view.result or {}
	local mine = view.team
	local title = if result.winner == "draw" then "DRAW"
		elseif result.winner == mine then "VICTORY"
		else "DEFEAT"
	self._resultTitle.Text = title
	self._resultTitle.TextColor3 = if result.winner == mine then teamColor(mine) else TEXT
	-- Won: the character celebrates (AnimationConfig.Clips.Victory), once a match.
	if result.winner == mine and mine ~= nil and self._celebrated ~= view.id then
		self._celebrated = view.id
		ClipPlayer.play("Victory")
	end
	self._resultScore.Text = if type(result.hackedBy) == "string"
		then string.format("CONSOLE HACKED BY %s  ·  %s", string.upper(result.hackedBy), teamName(result.winner))
		else string.format("%s  %d  —  %d  %s", teamName("A"), view.score.A, view.score.B, teamName("B"))
	for _, child in self._table:GetChildren() do
		if child:IsA("GuiObject") then
			child:Destroy()
		end
	end
	local header = label(self._table, "Header", "PLAYER                                    KILLS   DEATHS", UDim2.new(1, 0, 0, 20), UDim2.new(), Enum.Font.Code, 12, MUTED)
	header.TextXAlignment = Enum.TextXAlignment.Left
	header.LayoutOrder = 0
	local roster = table.clone(view.roster)
	table.sort(roster, function(a, b)
		if a.team ~= b.team then
			return a.team < b.team
		end
		return a.kills > b.kills
	end)
	for index, entry in roster do
		local row = label(self._table, "Row", "", UDim2.new(1, 0, 0, 20), UDim2.new(), Enum.Font.Code, 14, teamColor(entry.team))
		row.TextXAlignment = Enum.TextXAlignment.Left
		row.LayoutOrder = index
		row.Text = string.format("%-36s %5d   %7d", string.sub(entry.name, 1, 36), entry.kills, entry.deaths)
	end
	self._results.Visible = true
end

function MatchController:_onState(view)
	if type(view) ~= "table" then
		return
	end
	if view.phase == "closed" then
		self._state = nil
		self._hud:SetMatch(nil)
		self._point.Visible = false
		self:_unbindLeave()
		if self._inMatch then
			self._inMatch = false
			self._onExit()
		end
		-- The results stay up until VOLVER AL LOBBY.
		if not self._results.Visible then
			self._screen.Enabled = false
		end
		return
	end
	self._state = view
	self._screen.Enabled = true
	if (view.phase == "countdown" or view.phase == "playing") and not self._inMatch then
		self._inMatch = true
		self._results.Visible = false
		self:_bindLeave()
		task.spawn(self._onEnter, view.map, view)
	end
	self._scoreA.Text = tostring(view.score.A)
	self._scoreB.Text = tostring(view.score.B)
	self._subtitle.Text = string.format("%s  ·  FIRST TO %d", view.mapName or "", view.scoreLimit or 0)
	self._yourTeam.Text = if view.team then "YOUR TEAM: " .. teamName(view.team) else ""
	self._yourTeam.TextColor3 = teamColor(view.team)
	self._hud:SetMatch(view, { A = teamName("A"), B = teamName("B") })
	self:_showPoint(view)
	if view.phase == "ended" then
		self:_unbindLeave()
		if self._inMatch then
			self._inMatch = false
			self._onExit()
		end
		self:_showResults(view)
	end
end

function MatchController:_showPoint(view)
	local capture = view.capture
	self._point.Visible = capture ~= nil and (view.phase == "playing" or view.phase == "countdown")
	if not capture then
		return
	end
	local text, color, amount, barColor
	if capture.contested then
		text, color = "POINT CONTESTED", Color3.fromRGB(255, 80, 80)
	elseif capture.capturing then
		text, color = "CAPTURING · " .. teamName(capture.capturing), teamColor(capture.capturing)
	elseif capture.owner then
		text, color = teamName(capture.owner) .. " HOLDS THE POINT", teamColor(capture.owner)
	else
		text, color = "NEUTRAL POINT", TEXT
	end
	if capture.capturing then
		amount, barColor = capture.progress, teamColor(capture.capturing)
	elseif capture.owner then
		amount, barColor = 1, teamColor(capture.owner)
	else
		amount, barColor = 0, MUTED
	end
	self._pointLabel.Text = text
	self._pointLabel.TextColor3 = color
	self._pointFill.Size = UDim2.fromScale(math.clamp(amount, 0, 1), 1)
	self._pointFill.BackgroundColor3 = barColor
end

function MatchController:_tick()
	local view = self._state
	if not view then
		return
	end
	local left = math.max(0, math.ceil((view.endsAt or 0) - Workspace:GetServerTimeNow()))
	if view.phase == "countdown" then
		self._countdown.Text = string.format("MATCH STARTS IN %d", left)
		self._clock.Text = "--:--"
	elseif view.phase == "playing" then
		self._countdown.Text = ""
		self._clock.Text = string.format("%d:%02d", left // 60, left % 60)
	else
		self._countdown.Text = ""
		self._clock.Text = "END"
	end
	if self._leaveStarted then
		local held = os.clock() - self._leaveStarted
		self._countdown.Text = string.format("LEAVING… %d", math.max(0, math.ceil(LEAVE_HOLD - held)))
		if held >= LEAVE_HOLD then
			self._leaveStarted = nil
			if self._leaveRemote then
				self._leaveRemote:FireServer()
			end
		end
	end
end

function MatchController:_bindLeave()
	ContextActionService:BindAction(LEAVE_ACTION, function(_, state)
		if state == Enum.UserInputState.Begin then
			self._leaveStarted = os.clock()
		elseif state == Enum.UserInputState.End or state == Enum.UserInputState.Cancel then
			self._leaveStarted = nil
		end
		return Enum.ContextActionResult.Sink
	end, false, Enum.KeyCode.P)
end

function MatchController:_unbindLeave()
	self._leaveStarted = nil
	ContextActionService:UnbindAction(LEAVE_ACTION)
end

return MatchController
