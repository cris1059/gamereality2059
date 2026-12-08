--!strict

-- Graphics quality profiles (CONFIGURACIÓN > CALIDAD GRÁFICA). AUTO follows
-- the Roblox graphics level of the device. weather: how much rain, splashes
-- and lightning detail a map's weather plays (client/Weather, 0..1).

return table.freeze({
	Order = table.freeze({ "auto", "low", "medium", "high" }),
	Default = "auto",
	Profiles = table.freeze({
		low = table.freeze({ name = "BAJA", shadows = false, bloom = 0.4, atmosphere = 0.6, cityLife = 0.35, weather = 0.45 }),
		medium = table.freeze({ name = "MEDIA", shadows = true, bloom = 0.75, atmosphere = 0.85, cityLife = 0.7, weather = 0.75 }),
		high = table.freeze({ name = "ALTA", shadows = true, bloom = 1, atmosphere = 1, cityLife = 1, weather = 1 }),
	}),
	-- AUTO: Roblox quality level (1-10) at or below these picks the profile.
	AutoThresholds = table.freeze({ low = 3, medium = 6 }),
})
