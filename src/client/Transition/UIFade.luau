--!strict

-- Fades a whole ScreenGui in or out (the hub, MORPHLAB) without each UI
-- knowing about it: its GuiObject children move into a temporary
-- CanvasGroup for the fade and move back afterwards. Input is blocked while
-- it fades. A fade-out leaves the ScreenGui disabled.

local TweenService = game:GetService("TweenService")

local UIFade = {}

-- Yields for `seconds` while `screen` fades to `visible`.
function UIFade.fade(screen: ScreenGui, visible: boolean, seconds: number)
	local group = Instance.new("CanvasGroup")
	group.Name = "UIFadeGroup"
	group.Size = UDim2.fromScale(1, 1)
	group.BackgroundTransparency = 1
	group.BorderSizePixel = 0
	group.Interactable = false
	group.GroupTransparency = if visible then 1 else 0
	local moved = {}
	for _, child in screen:GetChildren() do
		if child:IsA("GuiObject") then
			table.insert(moved, child)
		end
	end
	group.Parent = screen
	for _, child in moved do
		child.Parent = group
	end
	screen.Enabled = true
	local tween = TweenService:Create(group, TweenInfo.new(seconds, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut), {
		GroupTransparency = if visible then 0 else 1,
	})
	tween:Play()
	tween.Completed:Wait()
	for _, child in moved do
		-- Something may have destroyed or re-homed it meanwhile.
		if child.Parent == group then
			child.Parent = screen
		end
	end
	group:Destroy()
	if not visible then
		screen.Enabled = false
	end
end

return UIFade
