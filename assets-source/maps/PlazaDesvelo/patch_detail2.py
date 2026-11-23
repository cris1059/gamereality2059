import re
p = r"C:\Users\Willis\Documents\Juego C\Modelos\Plaza Desvelo\build_plaza.py"
s = open(p, encoding="utf-8").read()


def rep(a, b, count=1):
    global s
    assert s.count(a) == count, (s.count(a), a[:80])
    s = s.replace(a, b)


# ---------------------------------------------------------------- rooftops
rep('''    # rooftop clutter
    area = (i1 - i0) * (j1 - j0)
    for _ in range(min(3, area // 12)):
        x = RNG.uniform(i0 + 0.8, i1 - 0.8)
        y = RNG.uniform(j0 + 0.8, j1 - 0.8)
        if RNG.random() < 0.5:
            roof.abox(x - 0.6, y - 0.45, h, x + 0.6, y + 0.45, h + 0.8, "Maquina")
        else:
            roof.abox(x - 0.5, y - 0.5, h, x + 0.5, y + 0.5, h + 1.6, "Tejado")''',
    '''    rooftop(i0, j0, i1, j1, h)''')

rep('''mass = Acc()
roof = Acc()''', '''mass = Acc()
roof = Acc()


def rooftop(x0, y0, x1, y1, h):
    """Parapet, roof finish and clutter: water tanks, AC units, antennas, dishes, stair huts."""
    t = 0.22
    roof.abox(x0, y0, h, x1, y0 + t, h + 0.6, "Hormigon")
    roof.abox(x0, y1 - t, h, x1, y1, h + 0.6, "Hormigon")
    roof.abox(x0, y0 + t, h, x0 + t, y1 - t, h + 0.6, "Hormigon")
    roof.abox(x1 - t, y0 + t, h, x1, y1 - t, h + 0.6, "Hormigon")
    roof.abox(x0 - 0.03, y0 - 0.03, h + 0.6, x1 + 0.03, y1 + 0.03, h + 0.66, "Cornisa")
    area = (x1 - x0) * (y1 - y0)
    if x1 - x0 < 2.2 or y1 - y0 < 2.2:
        return
    for _ in range(min(7, int(area // 9))):
        x = RNG.uniform(x0 + 1.1, x1 - 1.1)
        y = RNG.uniform(y0 + 1.1, y1 - 1.1)
        r = RNG.random()
        if r < 0.3:
            roof.abox(x - 0.6, y - 0.45, h, x + 0.6, y + 0.45, h + 0.8, "Maquina")
            roof.cyl(Vector((x, y, h + 0.8)), 0.3, 0.03, "Marco", seg=14)
            for k in range(5):
                roof.abox(x - 0.62, y - 0.4 + k * 0.18, h + 0.15, x - 0.6, y - 0.32 + k * 0.18, h + 0.65, "Marco")
        elif r < 0.48:
            for (dx, dy) in ((-0.55, -0.55), (0.55, -0.55), (-0.55, 0.55), (0.55, 0.55)):
                roof.cyl(Vector((x + dx, y + dy, h)), 0.05, 1.2, "Oxido", seg=6)
            roof.abox(x - 0.75, y - 0.75, h + 1.2, x + 0.75, y + 0.75, h + 1.3, "Oxido")
            roof.cyl(Vector((x, y, h + 1.3)), 0.85, 1.8, "Madera", seg=18)
            roof.cyl(Vector((x, y, h + 3.1)), 0.45, 0.5, "Oxido", seg=18)
            for k in range(3):
                roof.cyl(Vector((x, y, h + 1.6 + k * 0.6)), 0.87, 0.05, "Oxido", seg=18, cap=False)
        elif r < 0.62:
            roof.cyl(Vector((x, y, h)), 0.035, RNG.uniform(2.5, 4.5), "Acero", seg=6)
            top = roof.v[-1].z if False else None
            hh = h + 3.0
            roof.abox(x - 0.5, y - 0.02, hh - 0.6, x + 0.5, y + 0.02, hh - 0.56, "Acero")
            roof.abox(x - 0.35, y - 0.02, hh - 0.2, x + 0.35, y + 0.02, hh - 0.16, "Acero")
            roof.sphere(Vector((x, y, hh + 1.5)), 0.08, "Baliza", seg=8, rings=5)
        elif r < 0.75:
            roof.cyl(Vector((x, y, h)), 0.06, 0.8, "Acero", seg=6)
            roof.sphere(Vector((x, y, h + 1.05)), 0.5, "Acero", seg=14, rings=6, sz=0.35)
        elif r < 0.88:
            roof.abox(x - 1.0, y - 1.0, h, x + 1.0, y + 1.0, h + 2.4, "Hormigon")
            roof.abox(x - 1.08, y - 1.08, h + 2.4, x + 1.08, y + 1.08, h + 2.5, "Cornisa")
            roof.abox(x - 0.4, y - 1.02, h, x + 0.4, y - 1.0, h + 2.0, "Marco")
            roof.abox(x - 0.15, y - 1.08, h + 2.05, x + 0.15, y - 1.0, h + 2.2, "Bombilla")
        else:
            roof.abox(x - 0.8, y - 0.5, h, x + 0.8, y + 0.5, h + 0.4, "Hormigon")
            roof.abox(x - 0.7, y - 0.4, h + 0.4, x + 0.7, y + 0.4, h + 0.45, "Luz_Tenue")''')

# ---------------------------------------------------------------- background towers with real windows
rep('''bg = Acc()
bg.abox(-150, -150, -0.6, W + 150, H + 150, -0.31, "Tejado")''', '''bg = Acc()


def tower(acc, x0, y0, x1, y1, h, z0=-0.3):
    acc.abox(x0, y0, z0, x1, y1, h, "Fondo_Base")
    tops = [(x0, y0, x1, y1, z0, h)]
    if h > 30 and RNG.random() < 0.55:
        ix, iy = (x1 - x0) * 0.18, (y1 - y0) * 0.18
        h2 = h + RNG.uniform(4, 10)
        acc.abox(x0 + ix, y0 + iy, h, x1 - ix, y1 - iy, h2, "Fondo_Base")
        tops.append((x0 + ix, y0 + iy, x1 - ix, y1 - iy, h, h2))
    lit = RNG.uniform(0.15, 0.45)
    cool = RNG.random() < 0.3
    for (a0, b0, a1, b1, zb, zt) in tops:
        for (pa, pb, nrm) in (((a0, b0), (a1, b0), (0, -1)), ((a1, b0), (a1, b1), (1, 0)),
                              ((a1, b1), (a0, b1), (0, 1)), ((a0, b1), (a0, b0), (-1, 0))):
            A = Vector((pa[0], pa[1], 0))
            B = Vector((pb[0], pb[1], 0))
            n = Vector((nrm[0], nrm[1], 0))
            L = (B - A).length
            t = (B - A) / L
            cols = max(1, int(L / 2.2))
            for r in range(int((zt - zb - 2.5) / 3.2)):
                z = max(zb, 0) + 1.5 + r * 3.2
                for c in range(cols):
                    if RNG.random() < lit:
                        q = A + t * ((c + 0.5) * L / cols) + n * 0.03
                        mn = "Ventana_Fondo_Fria" if (cool or RNG.random() < 0.15) else "Ventana_Fondo_On"
                        acc.poly([q - t * 0.6 + Z * z, q + t * 0.6 + Z * z, q + t * 0.6 + Z * (z + 1.7),
                                  q - t * 0.6 + Z * (z + 1.7)], mn)
    x0_, y0_, x1_, y1_, _, ht = tops[-1]
    if RNG.random() < 0.5:
        acc.cyl(Vector(((x0_ + x1_) / 2, (y0_ + y1_) / 2, ht)), 0.15, RNG.uniform(4, 12), "Acero", seg=6)
    acc.sphere(Vector((x0_ + 0.5, y0_ + 0.5, ht + 0.3)), 0.25, "Baliza", seg=8, rings=5)
    # vertical neon strip on some
    if RNG.random() < 0.25:
        col = RNG.choice(("Neon_Magenta", "Neon_Cian", "Neon_Violeta"))
        acc.abox(x0 - 0.15, y0 - 0.15, 3, x0 + 0.15, y0 + 0.15, h, col)


bg.abox(-150, -150, -0.6, W + 150, H + 150, -0.31, "Tejado")''')
rep('''    bg.abox(x - w / 2, y - d / 2, -0.3, x + w / 2, y + d / 2, h, "Fondo_Torre")''',
    '''    tower(bg, x - w / 2, y - d / 2, x + w / 2, y + d / 2, h)''')
s = re.sub(r'ring\.abox\(([^\n]*), "Fondo_Torre"\)', r'tower(ring, \1)', s)
rep('''    mat("Junta", "#141418", 0.6)''', '''    mat("Junta", "#141418", 0.6)
    mat("Fondo_Base", "#121520", 0.75)''')

# ---------------------------------------------------------------- cables with lanterns over the streets
rep('''for l in lots:
    upper_floors(l)
    ground_floor(l)''', '''for l in lots:
    upper_floors(l)
    ground_floor(l)

# Overhead cables strung between facing facades in Calle Prisma (red paper lanterns) and
# Pasaje del Cine (warm bulbs), high above the players.
overhead = Acc()


def catenary(a, b, sag, seg=12):
    pts = []
    for k in range(seg + 1):
        u = k / seg
        pts.append(a.lerp(b, u) - Z * (sag * 4 * u * (1 - u)))
    for k in range(seg):
        d = pts[k + 1] - pts[k]
        overhead.cyl(pts[k], 0.012, d.length, "Cable", seg=4, cap=False, axis=d.normalized())
    return pts


def wall_at(i, j):
    return not is_walk(i, j)


for zn, lamp in (("Calle Prisma", "lantern"), ("Pasaje del Cine", "bulb")):
    for (x0, y0, x1, y1) in G["zones"][zn]:
        w_, h_ = x1 - x0, y1 - y0
        if w_ <= 8 and h_ > w_:
            spans = [(Vector((x0, y + 0.5, 0)), Vector((x1, y + 0.5, 0)))
                     for y in range(int(y0) + 1, int(y1) - 1, 3)
                     if wall_at(int(x0) - 1, y) and wall_at(int(x1), y)]
        elif h_ <= 8:
            spans = [(Vector((x + 0.5, y0, 0)), Vector((x + 0.5, y1, 0)))
                     for x in range(int(x0) + 1, int(x1) - 1, 3)
                     if wall_at(x, int(y0) - 1) and wall_at(x, int(y1))]
        else:
            spans = []
        for (a, b) in spans:
            z = RNG.uniform(6.2, 7.6)
            pts = catenary(a + Z * z, b + Z * (z + RNG.uniform(-0.4, 0.4)), RNG.uniform(0.5, 0.9))
            L = (b - a).length
            step = 0.9 if lamp == "lantern" else 0.45
            for k in range(1, int(L / step)):
                u = k * step / L
                q = a.lerp(b, u) + Z * z - Z * (0.7 * 4 * u * (1 - u))
                if lamp == "lantern":
                    overhead.cyl(q - Z * 0.18, 0.006, 0.18, "Cable", seg=4, cap=False)
                    overhead.sphere(q - Z * 0.42, 0.17, RNG.choice(("Farol_Rojo", "Farol_Rojo", "Neon_Ambar")),
                                    seg=10, rings=6, sz=1.3)
                    overhead.cyl(q - Z * 0.22, 0.09, 0.03, "Marco", seg=8)
                else:
                    overhead.sphere(q - Z * 0.08, 0.05, "Bombilla", seg=6, rings=4)
build(overhead, "Cables_Farolillos", COLL["Props"])''')

# ---------------------------------------------------------------- covers dressing upgrade
rep('''    dress.abox(x0 + 0.1, y0 + 0.1, 0.82, x1 - 0.1, y1 - 0.1, 1.02, "Planta")''',
    '''    dress.abox(x0 + 0.1, y0 + 0.1, 0.78, x1 - 0.1, y1 - 0.1, 0.8, "Tronco")
    # shrubs, kept below 1.25 m so the cover still reads as low
    nx_, ny_ = max(1, int((x1 - x0) / 0.5)), max(1, int((y1 - y0) / 0.5))
    for a_ in range(nx_):
        for b_ in range(ny_):
            px = x0 + (a_ + 0.5) * (x1 - x0) / nx_
            py = y0 + (b_ + 0.5) * (y1 - y0) / ny_
            dress.sphere(Vector((px, py, 0.95)), RNG.uniform(0.22, 0.3), RNG.choice(("Hoja", "Hoja_B")), seg=8, rings=5,
                         sz=0.8)
    # bench seat on the long side
    if (x1 - x0) > (y1 - y0):
        dress.abox(x0 + 0.2, y0 - 0.38, 0.42, x1 - 0.2, y0 - 0.04, 0.48, "Madera")
    else:
        dress.abox(x0 - 0.38, y0 + 0.2, 0.42, x0 - 0.04, y1 - 0.2, 0.48, "Madera")''')
rep('''    dress.abox(x0 - 0.1, y0 - 0.1, 2.08, x1 + 0.1, y1 + 0.1, 2.42, "Letrero_Base")''',
    '''    dress.abox(x0 - 0.1, y0 - 0.1, 2.08, x1 + 0.1, y1 + 0.1, 2.42, "Letrero_Base")
    dress.abox(x0 - 0.35, y0 - 0.35, 2.42, x1 + 0.35, y1 + 0.35, 2.5, "Acero")
    for (px, py) in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
        dress.cyl(Vector((px, py, 0.3)), 0.04, 2.1, "Acero", seg=8)
    # chaser bulbs under the canopy edge
    for k in range(int((x1 - x0) / 0.3)):
        for yy in (y0 - 0.33, y1 + 0.33):
            dress.sphere(Vector((x0 + 0.15 + k * 0.3, yy, 2.4)), 0.035, "Bombilla", seg=6, rings=4)
    # antenna + little rooftop sign
    dress.cyl(Vector(((x0 + x1) / 2, (y0 + y1) / 2, 2.5)), 0.02, 0.6, "Acero", seg=6)''')

# ---------------------------------------------------------------- refuge extras
rep('''build(props, "Refugios_Mobiliario", COLL["Props"])''', '''# Hotel extras: brass luggage cart, potted palms, armchairs, framed painting, desk bell.
for (px, py) in ((11.3, 26.8), (11.3, 37.2), (3.8, 27.2), (3.8, 36.8)):
    props.cyl(Vector((px, py, 0)), 0.28, 0.5, "Maceta", seg=12)
    props.cyl(Vector((px, py, 0.5)), 0.05, 1.2, "Tronco", seg=6)
    for k in range(8):
        a = k * math.pi / 4
        d = Vector((math.cos(a), math.sin(a), 0))
        base = Vector((px, py, 1.7))
        tipp = base + d * 0.75 - Z * 0.35
        side = d.cross(Z) * 0.12
        props.poly([base, tipp + side, tipp, tipp - side], "Hoja")
        props.poly([tipp - side, tipp, tipp + side, base], "Hoja")
cart = Vector((5.0, 27.4, 0))
props.abox(cart.x - 0.5, cart.y - 0.3, 0.15, cart.x + 0.5, cart.y + 0.3, 0.2, "Laton")
for dx in (-0.45, 0.45):
    props.cyl(cart + Vector((dx, 0, 0.2)), 0.025, 1.5, "Laton", seg=8)
props.cyl(cart + Vector((-0.45, 0, 1.7)), 0.025, 0.9, "Laton", seg=8, axis=Vector((1, 0, 0)))
for k in range(3):
    props.abox(cart.x - 0.35 + k * 0.25, cart.y - 0.2, 0.2, cart.x - 0.15 + k * 0.25, cart.y + 0.2,
               0.55 + k * 0.1, RNG.choice(("Terciopelo", "Madera", "Oxido")))
for k, (px, py) in enumerate(((5.0, 36.9), (6.4, 36.9))):
    props.abox(px - 0.45, py - 0.4, 0.0, px + 0.45, py + 0.4, 0.45, "Terciopelo")
    props.abox(px - 0.45, py + 0.25, 0.45, px + 0.45, py + 0.4, 1.0, "Terciopelo")
props.abox(3.0, 26.4, 1.6, 3.06, 28.2, 2.8, "Laton")
props.abox(3.06, 26.5, 1.7, 3.08, 28.1, 2.7, "Cartel_C")
props.cyl(Vector((4.2, 33.6, 1.18)), 0.07, 0.05, "Laton", seg=10)
props.sphere(Vector((4.2, 33.6, 1.24)), 0.06, "Laton", seg=8, rings=4, sz=0.7)
props.abox(4.0, 30.6, 1.18, 4.3, 31.1, 1.45, "Marco")
props.abox(4.02, 30.65, 1.2, 4.04, 31.05, 1.43, "Luz_TV")
person2(people, Vector((3.3, 32.0, 0)), Vector((1, 0, 0)), "Terciopelo")
# Cinema extras: popcorn machine, glass candy displays, stanchions with velvet rope.
props.abox(92.2, 34.9, 0, 92.9, 35.6, 0.9, "Neon_Rojo")
props.abox(92.25, 34.95, 0.9, 92.85, 35.55, 1.7, "Vidrio_Oscuro")
props.abox(92.25, 34.95, 0.9, 92.85, 35.55, 1.2, "Cortina_Ambar")
props.abox(92.2, 34.9, 1.7, 92.9, 35.6, 1.85, "Neon_Rojo")
for k in range(6):
    props.abox(91.45, 29.6 + k * 0.82, 0.3, 91.48, 30.3 + k * 0.82, 0.95,
               RNG.choice(("Cartel_A", "Cartel_B", "Cartel_C", "Luz_Calida")))
person2(people, Vector((92.0, 32.0, 0)), Vector((-1, 0, 0)), "Ropa_1")
for k in range(5):
    p = Vector((90.7, 29.3 + k * 1.35, 0))
    props.cyl(p, 0.18, 0.04, "Laton", seg=12)
    props.cyl(p, 0.035, 0.95, "Laton", seg=8)
    props.sphere(p + Z * 0.98, 0.05, "Laton", seg=6, rings=4)
    if k < 4:
        a = p + Z * 0.8
        b = p + Vector((0, 1.35, 0.8))
        mid = (a + b) / 2 - Z * 0.15
        props.cyl(a, 0.025, (mid - a).length, "Terciopelo", seg=6, cap=False, axis=(mid - a).normalized())
        props.cyl(mid, 0.025, (b - mid).length, "Terciopelo", seg=6, cap=False, axis=(b - mid).normalized())
build(props, "Refugios_Mobiliario", COLL["Props"])''')

# softer violet interiors
rep('emit="#a040ff", strength=0.4)', 'emit="#a040ff", strength=0.18)')
open(p, "w", encoding="utf-8").write(s)
print("ok")
