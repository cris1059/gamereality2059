--!strict

-- Requests for a free mouse cursor while the shooter camera would lock it
-- (Combat/ShooterCamera reads active() each frame). One flag per reason,
-- e.g. the admin bar while it is open.

local FreeCursor = {}

local reasons: { [string]: boolean } = {}

function FreeCursor.set(reason: string, free: boolean)
	reasons[reason] = if free then true else nil
end

function FreeCursor.active(): boolean
	return next(reasons) ~= nil
end

return FreeCursor
