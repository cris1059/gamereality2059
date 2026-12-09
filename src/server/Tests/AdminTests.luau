--!strict

-- Admin bar: who is an admin (AdminService.isAdmin), the commands the
-- server accepts (AdminService.parse), SIN COOLDOWNS clearing the running
-- cooldowns (AbilityService:ResetCooldowns) and the bar's key.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local AdminConfig = require(root.Config.AdminConfig)
local AbilityConfig = require(root.Config.AbilityConfig)
local RemoteNames = require(root.Network.RemoteNames)
local AdminService = require(script.Parent.Parent.Services.AdminService)
local AbilityService = require(script.Parent.Parent.Services.AbilityService)

local AdminTests = {}

local function expect(condition: boolean, message: string)
	if not condition then
		error("Admin test failed: " .. message, 2)
	end
end

function AdminTests.run(): { passed: number, total: number }
	local passed = 0
	local user = Enum.CreatorType.User
	local published = { UserIds = {}, GroupId = 0, MinRank = 254, StudioAll = true }

	-- 1. Owner, list and Studio are admins; anyone else on a live server is not.
	expect(AdminService.isAdmin({ userId = 7, creatorType = user, creatorId = 7, isStudio = false }, published), "the owner is an admin")
	expect(not AdminService.isAdmin({ userId = 8, creatorType = user, creatorId = 7, isStudio = false }, published), "a stranger is not an admin")
	expect(AdminService.isAdmin({ userId = 8, creatorType = user, creatorId = 7, isStudio = true }, published), "Studio playtests are admins (StudioAll)")
	local listed = { UserIds = { 8 }, GroupId = 0, MinRank = 254, StudioAll = false }
	expect(AdminService.isAdmin({ userId = 8, creatorType = user, creatorId = 7, isStudio = false }, listed), "listed user ids are admins")
	expect(not AdminService.isAdmin({ userId = -1, creatorType = user, creatorId = -1, isStudio = false }, listed), "a guest id never matches the owner")
	passed += 1

	-- 2. Group-owned: rank decides; a failed rank lookup (nil) denies.
	local group = { UserIds = {}, GroupId = 123, MinRank = 254, StudioAll = false }
	local groupCreator = Enum.CreatorType.Group
	expect(AdminService.isAdmin({ userId = 9, creatorType = groupCreator, creatorId = 123, isStudio = false, groupRank = 255 }, group), "group owner rank is an admin")
	expect(not AdminService.isAdmin({ userId = 9, creatorType = groupCreator, creatorId = 123, isStudio = false, groupRank = 10 }, group), "low rank is not an admin")
	expect(not AdminService.isAdmin({ userId = 9, creatorType = groupCreator, creatorId = 123, isStudio = false }, group), "no rank denies")
	passed += 1

	-- 3. Only known options with a boolean are accepted.
	expect(AdminService.parse("noCooldown", true) == "AdminNoCooldown", "noCooldown maps to its attribute")
	expect(AdminService.parse("skipIntro", false) == "AdminSkipIntro", "skipIntro maps to its attribute")
	expect(AdminService.parse("noCooldown", "yes") == nil, "non-boolean value refused")
	expect(AdminService.parse("giveMoney", true) == nil, "unknown option refused")
	expect(AdminService.parse(nil, true) == nil and AdminService.parse({}, true) == nil, "bad option type refused")
	expect(RemoteNames.AdminCommand == "AdminCommand", "remote name")
	passed += 1

	-- 4. SIN COOLDOWNS clears what is running (server table and HUD attributes).
	local attributes: { [string]: any } = { Ability1ReadyAt = 999999 }
	local fakePlayer = {
		GetAttribute = function(_, name: string)
			return attributes[name]
		end,
		SetAttribute = function(_, name: string, value: any)
			attributes[name] = value
		end,
	}
	local service = setmetatable({ _readyAt = { [fakePlayer] = { adrenaline = 999999 } } }, AbilityService) :: any
	service:ResetCooldowns(fakePlayer)
	expect(service._readyAt[fakePlayer] == nil, "server cooldown table cleared")
	expect(attributes.Ability1ReadyAt == 0, "slot ReadyAt back to 0")
	expect(attributes.Ability9ReadyAt == nil, "only existing slot attributes are written")
	-- With no readyAt (what SIN COOLDOWNS passes) a cast mid-cooldown is allowed.
	local pulse = AbilityConfig.Abilities.adrenaline
	local ability = AbilityService.check({
		abilityId = pulse.id, classId = pulse.classId, alive = true, inMap = true, reloading = false, readyAt = nil, now = 10,
	})
	expect(ability == pulse, "no readyAt, no cooldown")
	passed += 1

	-- 5. The bar's key is free (F3 = performance readout).
	expect(AdminConfig.ToggleKey ~= Enum.KeyCode.F3, "F2 does not clash with the perf overlay")
	expect(AdminConfig.Options.noCooldown ~= nil and AdminConfig.Options.skipIntro ~= nil, "both options exist")
	passed += 1

	-- 6. VENTISCA: copy names map to their events; the admin storm wins over
	-- the round's event and leaves it alone once cleared.
	local MapEventsConfig = require(root.Config.MapEventsConfig)
	expect(AdminConfig.Actions.storm == true, "storm action exists")
	expect(AdminService.parse("storm", true) == nil, "storm is an action, not an attribute")
	expect(AdminService.eventMapOf("FrostZero") == "FrostZero", "workshop copy name")
	expect(AdminService.eventMapOf("FrostZero_42") == "FrostZero", "match copy name")
	expect(AdminService.eventMapOf("FrostZeroX") == nil and AdminService.eventMapOf("ElAliviadero") == nil, "maps without events")
	local spec = MapEventsConfig.adminEvent("FrostZero")
	expect(spec ~= nil and spec.id == "super_ventisca", "the admin plays the SUPER VENTISCA")
	local copy = Instance.new("Model")
	copy:SetAttribute("MapEvent", "ventisca_critica")
	copy:SetAttribute("MapEventEndsAt", 0)
	local current, _, admin = MapEventsConfig.current(copy, "FrostZero")
	expect(current ~= nil and current.id == "ventisca_critica" and not admin, "round event without admin storm")
	copy:SetAttribute(MapEventsConfig.AdminAttributes.Event, "super_ventisca")
	copy:SetAttribute(MapEventsConfig.AdminAttributes.EndsAt, 123)
	local forced, endsAt, isAdmin = MapEventsConfig.current(copy, "FrostZero")
	expect(forced ~= nil and forced.id == "super_ventisca" and endsAt == 123 and isAdmin, "admin storm wins")
	copy:SetAttribute(MapEventsConfig.AdminAttributes.Event, nil)
	local back = MapEventsConfig.current(copy, "FrostZero")
	expect(back ~= nil and back.id == "ventisca_critica", "round event back after the admin storm")
	copy:Destroy()
	passed += 1

	return { passed = passed, total = 6 }
end

return AdminTests
