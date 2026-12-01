--!strict

local MorphLabSceneBuilder = require(script.Parent.Parent.Services.MorphLabSceneBuilder)

local PhaseC2Tests = {}

local function expect(condition: boolean, message: string)
	if not condition then
		error(message, 2)
	end
end

function PhaseC2Tests.run(): { passed: number, total: number }
	local scene = MorphLabSceneBuilder.Build()
	local platform = scene:FindFirstChild("Platform")
	local spawn = platform and platform:FindFirstChild("CharacterSpawn")
	expect(spawn ~= nil and spawn:IsA("BasePart"), "C.2 requires a reusable CharacterSpawn anchor")
	expect(spawn:GetAttribute("Purpose") == "UniversalR15Preview", "CharacterSpawn purpose must remain explicit")
	local lighting = scene:FindFirstChild("Lighting")
	-- Lit like the lobby's ring (two keys and a rim), so the light does not change between them.
	expect(lighting ~= nil and lighting:FindFirstChild("AvatarKey1") ~= nil and lighting:FindFirstChild("AvatarKey2") ~= nil, "Avatar key lights (as in the lobby) are required")
	expect(lighting ~= nil and lighting:FindFirstChild("AvatarRim") ~= nil, "Avatar rim light (as in the lobby) is required")
	return { passed = 4, total = 4 }
end

return PhaseC2Tests
