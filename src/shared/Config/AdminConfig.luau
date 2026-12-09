--!strict

-- Admin bar (client/Admin/AdminPanel, server/Services/AdminService). Who is
-- an admin: the experience owner, the UserIds below, members of GroupId at
-- or above MinRank, and (StudioAll) every player in a Studio playtest.
-- The server decides and publishes it as the player's IsAdmin attribute;
-- each option is a player attribute only the server sets.

local AdminConfig = {}

AdminConfig.UserIds = table.freeze({}) :: { number }
AdminConfig.GroupId = 0
AdminConfig.MinRank = 254
AdminConfig.StudioAll = true

-- Opens / closes the bar (also the ADMIN tab at the left edge).
AdminConfig.ToggleKey = Enum.KeyCode.F2

-- Option id (what the client sends) -> player attribute the server sets.
AdminConfig.Options = table.freeze({
	noCooldown = "AdminNoCooldown", -- abilities ready again at once
	skipIntro = "AdminSkipIntro", -- no map flyover on entering a map
})

-- One-shot actions (no attribute): AdminCommand(actionId, enabled). The
-- server answers on the same remote: FireClient(actionId, active, message).
AdminConfig.Actions = table.freeze({
	-- the map's storm (MapEventsConfig.adminEvent) on the copy the admin is
	-- in, for its duration; enabled false stops it
	storm = true,
})
AdminConfig.StormFallbackSeconds = 25

return table.freeze(AdminConfig)
