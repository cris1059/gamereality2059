local Rules = {}

function Rules.step(value, owner, countA, countB, seconds, captureSeconds)
    if countA > 0 and countB > 0 then
        return value, owner, "Disputa"
    end
    if countA == 0 and countB == 0 then
        return value, owner, "Vacío"
    end
    local team = countA > 0 and "A" or "B"
    local sign = team == "A" and 1 or -1
    local updated = math.max(-1, math.min(1, value + sign * seconds / captureSeconds))
    if updated > .999999 then updated = 1 end
    if updated < -.999999 then updated = -1 end
    if math.abs(updated) < .000001 then updated = 0 end
    if (owner == "A" and updated <= 0) or (owner == "B" and updated >= 0) then
        owner = ""
    end
    if updated == sign then
        return updated, team, "Control"
    end
    if sign * updated < 0 then
        return updated, owner, "Neutralizando"
    end
    return updated, owner, "Capturando"
end

return Rules
