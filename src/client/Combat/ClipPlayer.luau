--!strict

-- One-shot animation clips on the local player's character
-- (AnimationConfig.Clips): loaded once per Animator, played at their
-- priority and faded out after their `length` (the generated clips loop and
-- hold still at the end). The weapon is put away first so the shooter pose
-- (ShooterAnimation) does not hold the arms. Tracks on the own character
-- replicate: everyone sees it.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local root = ReplicatedStorage:WaitForChild("CyberpunkOnline")
local AnimationConfig = require(root.Config.AnimationConfig)

local ClipPlayer = {}

local cache: { [Animator]: { [string]: AnimationTrack } } = setmetatable({}, { __mode = "k" }) :: any

-- Plays clip `name` on the local character; returns the track (nil if it
-- cannot: no character, dead, unknown clip, asset not loading).
function ClipPlayer.play(name: string): AnimationTrack?
	local clip = AnimationConfig.Clips[name]
	local character = Players.LocalPlayer.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local animator = humanoid and humanoid:FindFirstChildOfClass("Animator")
	if not clip or not humanoid or not animator or humanoid.Health <= 0 then
		return nil
	end
	local tracks = cache[animator]
	if not tracks then
		tracks = {}
		cache[animator] = tracks
	end
	local track = tracks[name]
	if not track then
		local animation = Instance.new("Animation")
		animation.AnimationId = clip.id
		local ok, loaded = pcall(function()
			return animator:LoadAnimation(animation)
		end)
		if not ok or not loaded then
			warn("[ClipPlayer] " .. name .. ": " .. tostring(loaded))
			return nil
		end
		track = loaded
		track.Priority = clip.priority
		track.Looped = false
		tracks[name] = track
	end
	local playing = track :: AnimationTrack
	humanoid:UnequipTools()
	playing:Play(clip.fadeIn)
	task.delay(math.max(clip.length - clip.fadeOut, 0), function()
		if playing.IsPlaying then
			playing:Stop(clip.fadeOut)
		end
	end)
	return playing
end

return ClipPlayer
