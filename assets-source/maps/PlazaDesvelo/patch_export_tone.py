# Softer look in Roblox (2026-11-20): neon only for real tubes / signs, glowing surfaces dimmed and
# desaturated, much weaker point lights.
p = r"C:\Users\Willis\Documents\Juego C\Modelos\Plaza Desvelo\export_roblox.py"
s = open(p, encoding="utf-8").read()


def rep(a, b):
    global s
    assert s.count(a) == 1, (s.count(a), a[:80])
    s = s.replace(a, b)


rep('''    p = R(*ob.location)
    c = ob.data.color
    e = ob.data.energy
    rng = max(12, min(60, math.sqrt(e) * 2.2))
    lights.append("{%s, %s, %s, %d, %d, %d, %s, %s}" % (fmt(p[0]), fmt(p[1]), fmt(p[2]), int(min(1, c[0]) ** (1 / 2.2) * 255),
                                                       int(min(1, c[1]) ** (1 / 2.2) * 255), int(min(1, c[2]) ** (1 / 2.2) * 255),
                                                       fmt(min(4.0, 1.0 + e / 600.0)), fmt(rng)))''', '''    loc = ob.location.copy()
    loc.z = min(loc.z, 6.0)          # lights high over the plaza would not reach the floor
    p = R(*loc)
    c = [min(1, ch) ** (1 / 2.2) for ch in ob.data.color]
    c = [0.55 * ch + 0.45 for ch in c]   # mostly white: tinted, not saturated
    e = ob.data.energy
    rng = max(10, min(26, math.sqrt(e) * 1.1))
    lights.append("{%s, %s, %s, %d, %d, %d, %s, %s}" % (fmt(p[0]), fmt(p[1]), fmt(p[2]), int(c[0] * 255), int(c[1] * 255),
                                                       int(c[2] * 255), fmt(min(1.1, 0.35 + e / 2500.0)), fmt(rng)))''')
rep('''        lights.append("{%s, %s, %s, 255, 196, 140, 1.8, 18}" % (fmt(p[0]), fmt(p[1]), fmt(p[2])))''',
    '''        lights.append("{%s, %s, %s, 255, 226, 196, 0.45, 12}" % (fmt(p[0]), fmt(p[1]), fmt(p[2])))''')

rep('''    emissive = strength > 0 and max(emit) > 0
    if emissive and strength >= 1.0:
        col, rmat = emit, "Neon"
    elif emissive:
        k = min(1.0, strength)
        col = [base[i] * (1 - k) + emit[i] * k for i in range(3)]
        rmat = "SmoothPlastic"
    else:
        col = base
        rmat = "Metal" if metal > 0.6 else ("Glass" if alpha < 0.5 else ("SmoothPlastic" if rough < 0.5 else "Concrete" if rough > 0.84 else "SmoothPlastic"))
    srgb = [int(round(255 * (max(0.0, min(1.0, c)) ** (1 / 2.2)))) for c in col]''', '''    emissive = strength > 0 and max(emit) > 0
    name = m.name
    # Roblox Neon glows with the brightness of its colour, so a glowing surface is tamed by
    # darkening and desaturating its colour: (desaturation, value) per family.
    if name.startswith("Neon_") or name in ("Arco_Ambar", "Baliza"):
        tone = (0.2, 0.8)            # real neon tubes and lettering
    elif name in ("Bombilla", "Farol_Rojo"):
        tone = (0.35, 0.55)          # bulbs and paper lanterns
    elif name.startswith(("LED_", "Cartel_")) or name in ("Pantalla_Arcade", "Luz_TV"):
        tone = (0.4, 0.42)           # screens, posters, marquee fronts
    elif name in ("Luz_Calida", "Luz_Fria", "Lampara_Techo") or name.startswith("Ventana_Fondo"):
        tone = (0.5, 0.4)            # lit windows and ceiling panels
    else:
        tone = (0.4, 0.5)
    if emissive and strength >= 1.0:
        col, rmat = emit, "Neon"
    elif emissive:
        k = min(1.0, strength)
        col = [base[i] * (1 - k) + emit[i] * k for i in range(3)]
        rmat = "SmoothPlastic"
    else:
        col = base
        rmat = "Metal" if metal > 0.6 else ("Glass" if alpha < 0.5 else ("SmoothPlastic" if rough < 0.5 else "Concrete" if rough > 0.84 else "SmoothPlastic"))
    srgb_f = [max(0.0, min(1.0, c)) ** (1 / 2.2) for c in col]
    grey = sum(srgb_f) / 3
    if rmat == "Neon":
        desat, value = tone
        srgb_f = [(ch * (1 - desat) + grey * desat) for ch in srgb_f]
        peak = max(srgb_f) or 1
        srgb_f = [ch / peak * value for ch in srgb_f]
    elif name.startswith("Equipo_"):
        srgb_f = [(ch * 0.6 + grey * 0.4) * 0.7 for ch in srgb_f]
        rmat = "SmoothPlastic"
    else:
        srgb_f = [ch * 0.85 + grey * 0.15 for ch in srgb_f]   # slightly calmer surfaces
    srgb = [int(round(255 * ch)) for ch in srgb_f]''')
open(p, "w", encoding="utf-8").write(s)
print("ok")
