# ------------------------------------------------------------------ upper floors
WINDOW_STATES = ("calida", "calida", "oscura", "persiana", "cortina", "cortina", "balcon", "tv", "calida", "ac")
interior = Acc()    # shop rooms seen through the glass
glass_acc = Acc()   # transparent glass, its own object (one transparency per Roblox part)
people = Acc()      # people inside shops / on balconies


def person2(acc, base, facing, shirt, seated=False, scale=1.0):
    """Low-poly person (~150 tris): legs, torso, arms, head."""
    f = facing.normalized()
    side = f.cross(Z)
    k = scale
    if seated:
        for sd in (-1, 1):
            acc.obox(base + side * (0.1 * sd * k) + f * (0.22 * k) + Z * (0.5 * k), side, f, Z, 0.07 * k, 0.24 * k, 0.07 * k, "Ropa_Oscura")
            acc.obox(base + side * (0.1 * sd * k) + f * (0.44 * k) + Z * (0.24 * k), side, f, Z, 0.06 * k, 0.06 * k, 0.24 * k, "Ropa_Oscura")
        hip = 0.5 * k
    else:
        for sd in (-1, 1):
            acc.obox(base + side * (0.1 * sd * k) + Z * (0.43 * k), side, f, Z, 0.065 * k, 0.07 * k, 0.43 * k, "Ropa_Oscura")
        hip = 0.86 * k
    acc.cyl(base + Z * hip, 0.19 * k, 0.6 * k, shirt, seg=8)
    for sd in (-1, 1):
        acc.obox(base + side * (0.25 * sd * k) + Z * (hip + 0.3 * k), side, f, Z, 0.05 * k, 0.05 * k, 0.29 * k, shirt)
    acc.sphere(base + Z * (hip + 0.78 * k), 0.12 * k, "Piel", seg=8, rings=5, sz=1.15)


def cornice(l, top):
    L = l.L
    fbox(fac, l, 0, top - 0.8, 0, L, 0.5, 0.2, "Cornisa")
    fbox(fac, l, 0, top - 0.3, 0, L, 0.12, 0.42, "Cornisa")
    fbox(fac, l, 0, top - 0.18, 0, L, 0.18, 0.3, "Hormigon")
    n = max(1, int(L / 0.34))
    for k in range(n):
        fbox(fac, l, -L / 2 + (k + 0.5) * L / n, top - 0.46, 0, 0.14, 0.16, 0.32, "Cornisa")


def window(l, s, z0, w, h, st, base):
    D = 0.22
    fbox(fac, l, s, z0 - 0.12, 0, w + 0.36, 0.12, D, "Marco")
    fbox(fac, l, s, z0 + h, 0, w + 0.36, 0.14, D, "Marco")
    fbox(fac, l, s - w / 2 - 0.09, z0, 0, 0.18, h, D, "Marco")
    fbox(fac, l, s + w / 2 + 0.09, z0, 0, 0.18, h, D, "Marco")
    # stone lintel with keystone, and the sill
    fbox(fac, l, s, z0 + h + 0.14, 0, w + 0.62, 0.17, 0.12, "Cornisa")
    fbox(fac, l, s, z0 + h + 0.06, 0, 0.26, 0.32, 0.17, "Hormigon")
    fbox(fac, l, s, z0 - 0.21, 0, w + 0.52, 0.09, 0.3, "Cornisa")
    glass = {"calida": "Luz_Calida", "oscura": "Vidrio_Oscuro", "tv": "Luz_TV", "persiana": "Luz_Tenue",
             "cortina": "Luz_Calida", "balcon": "Luz_Tenue", "ac": "Luz_Calida"}[st]
    fquad(fac, l, s, z0, 0.03, w, h, glass)
    # mullion + transom
    fbox(fac, l, s, z0, 0.03, 0.05, h, 0.04, "Marco")
    fbox(fac, l, s, z0 + h * 0.72, 0.03, w, 0.05, 0.04, "Marco")


def ac_unit(l, s, z):
    fbox(fac, l, s, z, 0, 0.8, 0.5, 0.42, "Maquina")
    for k in range(6):
        fbox(fac, l, s + 0.1, z + 0.06 + k * 0.065, 0.42, 0.45, 0.02, 0.02, "Marco")
    fac.cyl(P(l, s - 0.24, z + 0.25, 0.42), 0.15, 0.015, "Marco", seg=14, axis=l.n)
    if RNG.random() < 0.5:  # drip stain / bracket
        fbox(fac, l, s - 0.3, z - 0.08, 0, 0.04, 0.08, 0.4, "Oxido")
        fbox(fac, l, s + 0.3, z - 0.08, 0, 0.04, 0.08, 0.4, "Oxido")


def balcony(l, s, base):
    fbox(fac, l, s, base - 0.06, 0, 1.9, 0.12, 0.95, "Cornisa")
    fbox(fac, l, s, base - 0.14, 0.05, 1.8, 0.08, 0.86, "Hormigon")
    fbox(fac, l, s, base + 0.98, 0.84, 1.86, 0.06, 0.08, "Barandilla")
    for b in range(11):
        fac.cyl(P(l, s - 0.86 + b * 0.172, base + 0.06, 0.88), 0.018, 0.92, "Barandilla", seg=6, cap=False)
    for e in (-0.9, 0.9):
        fbox(fac, l, s + e, base + 0.98, 0.08, 0.06, 0.06, 0.8, "Barandilla")
        fac.cyl(P(l, s + e, base + 0.06, 0.88), 0.03, 0.95, "Barandilla", seg=8)
    if RNG.random() < 0.6:
        for cl in range(RNG.randint(2, 4)):
            cs = s - 0.7 + cl * 0.42 + RNG.uniform(-0.05, 0.05)
            ch = RNG.uniform(0.35, 0.7)
            fquad(life, l, cs, base + 1.01 - ch, 0.93, 0.32, ch, "Ropa_%d" % RNG.randint(0, 4))
            fquad(life, l, cs, base + 1.01 - ch * 0.6, 0.83, 0.32, ch * 0.6, "Ropa_%d" % RNG.randint(0, 4))
    if RNG.random() < 0.6:
        pp = P(l, s + RNG.choice((-0.6, 0.6)), base + 0.0, 0.5)
        life.cyl(pp, 0.16, 0.32, "Maceta", seg=10)
        for _ in range(4):
            life.sphere(pp + Vector((RNG.uniform(-0.12, 0.12), RNG.uniform(-0.12, 0.12), RNG.uniform(0.4, 0.6))),
                        RNG.uniform(0.14, 0.22), RNG.choice(("Hoja", "Hoja_B")), seg=7, rings=4)
    if RNG.random() < 0.35:
        person2(people, P(l, s + RNG.uniform(-0.4, 0.4), base, 0.45), l.n, "Ropa_%d" % RNG.randint(0, 4))


def fire_escape(l, s, floors):
    for k in range(floors):
        base = WALL_H + k * FLOOR_H
        fbox(fac, l, s, base - 0.05, 0, 2.6, 0.05, 1.0, "Acero")
        for g in range(9):
            fbox(fac, l, s - 1.2 + g * 0.3, base - 0.06, 0.05, 0.03, 0.03, 0.9, "Barandilla")
        fbox(fac, l, s, base + 0.95, 0.96, 2.6, 0.04, 0.04, "Barandilla")
        fbox(fac, l, s, base + 0.5, 0.96, 2.6, 0.03, 0.04, "Barandilla")
        for e in (-1.28, 0, 1.28):
            fbox(fac, l, s + e, base, 0.96, 0.04, 0.95, 0.04, "Barandilla")
        if k + 1 < floors:
            sd = 1 if k % 2 == 0 else -1
            a = P(l, s - sd * 1.1, base, 0.55)
            b = P(l, s + sd * 0.9, base + FLOOR_H, 0.55)
            mid = (a + b) / 2
            dirv = (b - a).normalized()
            up = dirv.cross(l.n).normalized()
            fac.obox(mid, dirv, l.n, up if up.z > 0 else -up, (b - a).length / 2, 0.32, 0.03, "Acero")
            for sd2 in (-1, 1):
                fac.obox(mid + l.n * (0.34 * sd2) + Z * 0.45, dirv, l.n, up if up.z > 0 else -up, (b - a).length / 2, 0.02, 0.02, "Barandilla")


def upper_floors(l):
    L = l.L
    if l.zone in TOWER:
        return
    top = lot_height(l)
    cornice(l, top)
    for k in range(1, l.floors):
        fbox(fac, l, 0, WALL_H + k * FLOOR_H - 0.1, 0, L, 0.16, 0.12, "Cornisa")
    fbox(fac, l, 0, WALL_H - 0.02, 0, L, 0.25, 0.2, "Cornisa")
    if L < 2.4:
        return
    ncol = max(1, int((L - 1.6) // 2.6))
    if L < 3.2:
        ncol = 1
    span = L - (2.0 if ncol > 1 else 0.0)
    # pilasters between the bays and at the ends
    if ncol > 1:
        for c in range(ncol + 1):
            s = -span / 2 + span * c / ncol
            fbox(fac, l, s, WALL_H + 0.2, 0, 0.32, top - 0.8 - WALL_H - 0.2, 0.08, "Hormigon")
    # downpipe at one end
    if RNG.random() < 0.6:
        fac.cyl(P(l, RNG.choice((-1, 1)) * (L / 2 - 0.25), 3.0, 0.14), 0.06, top - 3.6, "Oxido", seg=8)
    skip = set()
    if l.role == "landmark":
        skip = set(range(1, 6))
    elif l.role in ("anuncio", "desalojo"):
        skip = {1, 2}
    elif l.floors >= 3 and L >= 5 and RNG.random() < 0.22:
        skip = {l.floors - 1}
        led_panel(l, 0, WALL_H + (l.floors - 1) * FLOOR_H + 0.4, min(L - 1.4, 7), FLOOR_H - 0.8,
                  RNG.choice(("LED_Anuncio", "LED_Cobalto", "Cartel_A", "Cartel_B")), 0.0)
    escape_col = None
    if l.floors >= 3 and ncol >= 2 and not skip and RNG.random() < 0.3:
        escape_col = RNG.randrange(ncol)
    for k in range(l.floors):
        if k in skip:
            continue
        base = WALL_H + k * FLOOR_H
        for c in range(ncol):
            s = (-span / 2 + span * (c + 0.5) / ncol) if ncol > 1 else 0.0
            st = RNG.choice(WINDOW_STATES)
            if c == escape_col and st == "balcon":
                st = "calida"
            if st == "balcon":
                w, z0, h = 1.1, base + 0.05, 2.35
            else:
                w, z0, h = 1.3, base + 0.85, 1.75
            window(l, s, z0, w, h, st, base)
            if st == "persiana":
                cover = RNG.uniform(0.35, 0.65)
                fquad(fac, l, s, z0 + h * (1 - cover), 0.08, w, h * cover, "Persiana")
                for b in range(int(h * cover / 0.1)):
                    fbox(fac, l, s, z0 + h - 0.1 * (b + 1), 0.08, w, 0.02, 0.02, "Marco")
                fbox(fac, l, s, z0 + h - 0.12, 0.06, w + 0.1, 0.12, 0.14, "Persiana")
            elif st == "cortina":
                cm = RNG.choice(("Cortina_Roja", "Cortina_Ambar", "Cortina_Verde"))
                gap = RNG.uniform(0.1, 0.4)
                cw = (w - gap) / 2
                for sd in (-1, 1):
                    # folds: three slanted strips per curtain
                    for fo in range(3):
                        fs = s + sd * (gap / 2 + cw * (fo + 0.5) / 3)
                        fquad(fac, l, fs, z0, 0.06 + 0.02 * (fo % 2), cw / 3 + 0.01, h, cm)
                fbox(fac, l, s, z0 + h - 0.06, 0.05, w + 0.2, 0.03, 0.03, "Laton")
                if RNG.random() < 0.35:
                    fbox(fac, l, s, z0 - 0.35, 0, w + 0.1, 0.22, 0.24, "Maceta")
                    for q_ in range(4):
                        fac.sphere(P(l, s - w / 2 + 0.2 + q_ * (w - 0.4) / 3, z0 - 0.08, 0.14), 0.13,
                                   RNG.choice(("Hoja", "Hoja_B", "Cortina_Roja")), seg=7, rings=4)
                if RNG.random() < 0.3:
                    person2(people, P(l, s, z0 - 0.86, -0.35), l.n, "Ropa_%d" % RNG.randint(0, 4))
            elif st == "ac":
                ac_unit(l, s + RNG.uniform(-0.2, 0.2), z0 - 0.85)
            elif st == "balcon":
                balcony(l, s, base)
    if escape_col is not None:
        s = (-span / 2 + span * (escape_col + 0.5) / ncol)
        fire_escape(l, s, l.floors)


# ------------------------------------------------------------------ ground floor (visual skin over the 4 m walls)
SHOPS = {
    "Calle Prisma": [("KARAOKE", "karaoke"), ("FIDEOS NOCTURNOS", "comida"), ("ELECTRÓNICA", "tech"),
                     ("RAMEN NÁCAR-9", "comida"), ("PRISMA", "karaoke"), ("REPARACIÓN TOUCHPHONE", "tech"),
                     ("BAR DESVELO", "comida"), ("ARCADE", "arcade"), ("LIBROS · CÓMICS", "tech"),
                     ("TALLARINES", "comida")],
    "Pasaje del Cine": [("CINE DESVELO", "cine"), ("CAFÉ LUMEN", "comida"), ("TAQUILLA", "cine"),
                        ("VINILOS", "tech"), ("PALOMITAS", "comida"), ("ESTRENOS", "cine"), ("ARCADE", "arcade"),
                        ("BAR DESVELO", "comida")],
    "Cruce del tranvía": [("CLÍNICA BARRIAL", "tech"), ("FIDEOS DEL CENTRO", "comida"), ("ARCADIA", "arcade"),
                          ("CÓCTELES", "comida"), ("CAFÉ", "comida"), ("VINILOS", "tech")],
    "Paseos de acceso": [("ÓPTICA", "tech"), ("LAVANDERÍA", "cerrada"), ("FARMACIA", "tech"),
                         ("DPTOS EN RENTA", "cerrada"), ("CAFÉ", "comida")],
    "Vestíbulos en recodo": [("CONSULTORIO", "cerrada"), ("FIDEOS 24 H", "comida"), ("LIBROS", "tech"),
                             ("TINTORERÍA", "cerrada")],
}
WALL_MAT = {"Calle Prisma": "Muro_Azulejo", "Pasaje del Cine": "Muro_Cine", "Cruce del tranvía": "Muro_Crema",
            "Paseos de acceso": "Muro", "Vestíbulos en recodo": "Muro"}
# Cladding per zone: (tile width, tile height, materials) - Prisma glazed tiles, Pasaje teal tiles,
# plaza stone blocks, plain plaster elsewhere.
CLAD = {"Calle Prisma": (0.25, 0.25, ("Muro_Azulejo", "Muro_Azulejo_B", "Muro_Crema")),
        "Pasaje del Cine": (0.3, 0.15, ("Muro_Cine", "Muro_Cine_B")),
        "Cruce del tranvía": (0.6, 0.3, ("Muro_Crema", "Muro_Crema_B"))}
shop_i = {k: 0 for k in SHOPS}
eviction_posters = 0


def door_sign_mat(l):
    if l.zone == "Calle Prisma":
        return "Neon_Ambar"
    if l.zone == "Pasaje del Cine":
        return RNG.choice(("Neon_Cian", "Neon_Violeta"))
    return RNG.choice(("Neon_Ambar", "Neon_Cian", "Neon_Magenta", "Neon_Blanco"))


def avail_depth(l):
    best = 99
    for frac in (0.1, 0.5, 0.9):
        s = l.s0 + (l.s1 - l.s0) * frac
        di, dj = int(-l.n.x), int(-l.n.y)
        if l.kind == "h":
            i, j = int(s), (l.line if l.n.y < 0 else l.line - 1)
        else:
            i, j = (l.line if l.n.x < 0 else l.line - 1), int(s)
        k = 0
        while 0 <= i < W and 0 <= j < H and not walk[i][j] and k < 12:
            k += 1
            i += di
            j += dj
        hit_walk = 0 <= i < W and 0 <= j < H and walk[i][j]
        best = min(best, (k / 2.0 - 0.2) if hit_walk else k - 0.5)
    return best


def skin(l, holes, zone_name):
    """Wall skin at d=0.01 around rectangular openings (s0, s1, z0, z1), plus cladding tiles."""
    L = l.L
    rects = []
    cur = -L / 2
    for (a, b, z0, z1) in sorted(holes):
        if a > cur:
            rects.append((cur, a, 0, WALL_H))
        if z0 > 0:
            rects.append((a, b, 0, z0))
        rects.append((a, b, z1, WALL_H))
        cur = b
    if cur < L / 2:
        rects.append((cur, L / 2, 0, WALL_H))
    clad = CLAD.get(zone_name)
    base_mat = "Junta" if clad else WALL_MAT.get(zone_name, "Muro")
    for (a, b, z0, z1) in rects:
        if b - a < 0.01 or z1 - z0 < 0.01:
            continue
        fquad(fac, l, (a + b) / 2, z0, 0.01, b - a, z1 - z0, base_mat)
        if not clad:
            continue
        tw, th, mats = clad
        g = 0.01
        row = 0
        z = z0
        while z < min(z1, 3.0) - 1e-6:   # tiles up to the lintel band
            zz = min(z + th, z1, 3.0)
            off = (tw / 2) if row % 2 else 0
            s = a - off
            col = 0
            while s < b - 1e-6:
                s0, s1 = max(s, a), min(s + tw, b)
                if s1 - s0 > 0.03:
                    if zone_name == "Calle Prisma" and z < 1.3:
                        mn = mats[(row + col) % 2]           # checker dado
                    elif zone_name == "Calle Prisma":
                        mn = mats[2] if row % 4 == 0 else mats[0]
                    else:
                        mn = RNG.choice(mats)
                    fquad(fac, l, (s0 + s1) / 2, z + g, 0.016, s1 - s0 - 2 * g, zz - z - 2 * g, mn)
                s += tw
                col += 1
            z = zz
            row += 1
    # plinth
    for (a, b, z0, z1) in rects:
        if z0 == 0 and b - a > 0.05:
            fbox(fac, l, (a + b) / 2, 0, 0, b - a, 0.22, 0.05, "Marco")


def room(l, s0, s1, D, h, wm, fm):
    A = lambda s, z, d: P(l, s, z, d)
    a = interior
    a.poly([A(s1, 0, -D), A(s0, 0, -D), A(s0, h, -D), A(s1, h, -D)], wm)
    a.poly([A(s0, 0, -D), A(s0, 0, 0), A(s0, h, 0), A(s0, h, -D)], wm)
    a.poly([A(s1, 0, 0), A(s1, 0, -D), A(s1, h, -D), A(s1, h, 0)], wm)
    a.poly([A(s0, 0.005, -D), A(s1, 0.005, -D), A(s1, 0.005, 0), A(s0, 0.005, 0)], fm)
    a.poly([A(s0, h, 0), A(s1, h, 0), A(s1, h, -D), A(s0, h, -D)], "Interior_Techo")
    # ceiling light strips (face down)
    for k in range(max(1, int((s1 - s0) / 2.2))):
        sc = s0 + (k + 0.5) * (s1 - s0) / max(1, int((s1 - s0) / 2.2))
        a.poly([A(sc - 0.5, h - 0.02, -D * 0.3), A(sc + 0.5, h - 0.02, -D * 0.3), A(sc + 0.5, h - 0.02, -D * 0.7),
                A(sc - 0.5, h - 0.02, -D * 0.7)], "Lampara_Techo")


def shop_contents(l, kind, s0, s1, D, h, name):
    a = interior
    w = s1 - s0
    sm = (s0 + s1) / 2
    shirt = lambda: "Ropa_%d" % RNG.randint(0, 4)
    back = -D
    if kind == "comida":
        cw = w * 0.7
        fbox(a, l, sm, 0, back + 0.55, cw, 1.0, 0.6, "Madera")
        fbox(a, l, sm, 1.0, back + 0.5, cw + 0.1, 0.06, 0.72, "Laton")
        # back shelf with bottles and a lit menu
        fbox(a, l, sm, 1.3, back, cw, 0.04, 0.3, "Madera")
        fbox(a, l, sm, 1.7, back, cw, 0.04, 0.3, "Madera")
        for b in range(int(cw / 0.16)):
            for sh in (1.34, 1.74):
                if RNG.random() < 0.8:
                    a.cyl(P(l, sm - cw / 2 + 0.1 + b * 0.16, sh, back + 0.15), 0.035, RNG.uniform(0.18, 0.3),
                          RNG.choice(("Vidrio_Oscuro", "Cortina_Verde", "Laton", "Cortina_Ambar")), seg=6)
        fquad(a, l, sm, 2.0, back + 0.01, min(cw, 2.4), 0.7, "Cartel_Papel")
        # cook / bartender and customers on stools
        person2(people, P(l, sm + RNG.uniform(-cw / 3, cw / 3), 0, back + 0.35), l.n, "Ropa_0")
        for k in range(max(1, int(cw / 0.8))):
            ss = sm - cw / 2 + 0.4 + k * 0.8
            a.cyl(P(l, ss, 0, back + 1.35), 0.03, 0.6, "Acero", seg=6)
            a.cyl(P(l, ss, 0.6, back + 1.35), 0.18, 0.06, "Terciopelo", seg=10)
            if RNG.random() < 0.5:
                person2(people, P(l, ss, 0.1, back + 1.25), -l.n, shirt(), seated=True)
        # hanging lanterns
        for k in range(max(1, int(w / 1.2))):
            p = P(l, s0 + 0.6 + k * 1.2, h - 0.55, -min(0.8, D * 0.4))
            a.cyl(p + Z * 0.2, 0.006, 0.35, "Cable", seg=4, cap=False)
            a.sphere(p, 0.17, "Farol_Rojo", seg=10, rings=6, sz=1.25)
    elif kind in ("tech",):
        for sh in (0.5, 1.0, 1.5, 2.0):
            fbox(a, l, sm, sh, back, w - 0.2, 0.04, 0.4, "Marco")
            for b in range(int((w - 0.3) / 0.36)):
                if RNG.random() < 0.75:
                    ps = s0 + 0.3 + b * 0.36
                    fbox(a, l, ps, sh + 0.04, back + 0.12, 0.26, 0.18, 0.04, "Marco")
                    fquad(a, l, ps, sh + 0.06, back + 0.165, 0.22, 0.14,
                          RNG.choice(("Luz_TV", "Cartel_A", "Cartel_B", "Luz_Fria", "Pantalla_Arcade")))
        # glass display counter with phones
        cw = min(w * 0.6, 3.0)
        fbox(a, l, sm, 0, back + 1.2, cw, 0.9, 0.55, "Marco")
        fbox(glass_acc, l, sm, 0.9, back + 1.2, cw, 0.25, 0.55, "Vidrio")
        for b in range(int(cw / 0.3)):
            fbox(a, l, sm - cw / 2 + 0.15 + b * 0.3, 0.9, back + 1.4, 0.08, 0.15, 0.03,
                 RNG.choice(("Luz_TV", "Cartel_A", "Pantalla_Arcade")))
        person2(people, P(l, sm + 0.5, 0, back + 0.75), l.n, shirt())
        if RNG.random() < 0.6:
            person2(people, P(l, sm - 0.6, 0, back + 1.85), -l.n, shirt())
    elif kind == "arcade":
        n = max(1, int((w - 0.4) / 0.85))
        for k in range(n):
            ps = s0 + 0.45 + k * 0.85
            fbox(a, l, ps, 0, back + 0.05, 0.7, 1.85, 0.7, "Maquina")
            fbox(a, l, ps, 1.85, back + 0.05, 0.7, 0.25, 0.75, RNG.choice(("Neon_Magenta", "Neon_Cian", "Neon_Violeta")))
            fquad(a, l, ps, 1.1, back + 0.76, 0.55, 0.55, "Pantalla_Arcade")
            fbox(a, l, ps, 0.9, back + 0.75, 0.6, 0.08, 0.25, "Marco")
            if RNG.random() < 0.5:
                person2(people, P(l, ps, 0, back + 1.35), -l.n, shirt())
        fquad(a, l, sm, 0.004, -D * 0.5, w - 0.2, 0.001, "Neon_Violeta")
    elif kind == "karaoke":
        fquad(a, l, sm, 0.9, back + 0.01, min(w - 0.6, 2.6), 1.5, "LED_Anuncio")
        for sd in (-1, 1):
            fbox(a, l, sm + sd * (w / 2 - 0.5), 0, back + 0.1, 0.8, 0.45, 1.6, "Terciopelo")
            fbox(a, l, sm + sd * (w / 2 - 0.5), 0.45, back + 0.1, 0.8, 0.5, 0.2, "Terciopelo")
        a.sphere(P(l, sm, h - 0.45, -D * 0.5), 0.2, "Acero", seg=12, rings=8)
        for k in range(3):
            person2(people, P(l, sm - 0.8 + k * 0.8, 0, back + 1.3 + RNG.uniform(-0.2, 0.2)), -l.n, shirt())
        fbox(a, l, sm, h - 0.1, -D + 0.05, w - 0.1, 0.05, 0.05, "Neon_Magenta")
    elif kind == "cine":
        n = max(1, int((w - 0.4) / 1.2))
        for k in range(n):
            ps = s0 + 0.6 + k * 1.2
            fbox(a, l, ps, 0.7, back, 1.0, 1.6, 0.08, "Laton")
            fquad(a, l, ps, 0.78, back + 0.085, 0.86, 1.44, RNG.choice(("Cartel_A", "Cartel_B", "Cartel_C")))
        # velvet rope stanchions
        for k in range(4):
            p = P(l, s0 + 0.5 + k * (w - 1.0) / 3, 0, -D * 0.45)
            a.cyl(p, 0.035, 0.95, "Laton", seg=8)
            a.sphere(p + Z * 0.98, 0.05, "Laton", seg=6, rings=4)
        fbox(a, l, sm, 0.75, -D * 0.45, w - 1.0, 0.04, 0.04, "Terciopelo")
        person2(people, P(l, sm + 0.3, 0, -D * 0.25), -l.n, shirt())


def ground_floor(l):
    global eviction_posters
    if l.zone in TOWER:
        sk = "Muro_Hotel" if l.zone == "Hotel Insomnio" else "Muro_Cine"
        fquad(fac, l, 0, 0, 0.01, l.L, WALL_H, sk)
        fbox(fac, l, 0, 0, 0, l.L, 0.25, 0.04, "Marco")
        fbox(fac, l, 0, 1.0, 0, l.L, 0.06, 0.04, "Laton")
        fbox(fac, l, 0, 3.75, 0, l.L, 0.25, 0.1, "Laton")
        # panelled wainscot
        for k in range(int(l.L / 0.9)):
            fbox(fac, l, -l.L / 2 + 0.45 + k * 0.9, 0.3, 0.01, 0.7, 0.6, 0.03, "Madera")
        sc = "Neon_Ambar" if l.zone == "Hotel Insomnio" else "Neon_Cian"
        for k in range(int(l.L // 3.5)):
            s = -l.L / 2 + 1.75 + k * 3.5
            fbox(fac, l, s, 2.1, 0, 0.18, 0.5, 0.14, "Laton")
            fac.cyl(P(l, s, 2.35, 0.14), 0.09, 0.3, sc, seg=10)
        return
    if l.L < 2.6:
        skin(l, [], l.zone)
        return
    L = l.L
    names = SHOPS[l.zone]
    name, kind = names[shop_i[l.zone] % len(names)]
    shop_i[l.zone] += 1
    inner = L - 0.6
    door_w = 1.3
    door_s = RNG.choice((-1, 1)) * (inner / 2 - door_w / 2 - 0.2)
    D = min(3.2, avail_depth(l))
    rest_l = -inner / 2 if door_s > 0 else door_s + door_w / 2 + 0.15
    rest_r = door_s - door_w / 2 - 0.15 if door_s > 0 else inner / 2
    ww = rest_r - rest_l
    ws = (rest_l + rest_r) / 2
    deep = kind != "cerrada" and D >= 1.0
    if kind == "cerrada" or not deep:
        hole = (-inner / 2, inner / 2, 0, 2.7)
        skin(l, [hole], l.zone)
        if kind == "cerrada":
            fquad(fac, l, 0, 0.0, 0.0, inner, 2.7, "Luz_Tenue")
            h = RNG.uniform(1.4, 2.4)
            fquad(fac, l, 0, 2.7 - h, 0.06, inner, h, "Persiana")
            for b in range(int(h / 0.1)):
                fbox(fac, l, 0, 2.7 - 0.1 * (b + 1), 0.06, inner, 0.02, 0.02, "Marco")
            fbox(fac, l, 0, 2.7 - h - 0.06, 0.05, inner + 0.05, 0.08, 0.06, "Acero")
            fbox(fac, l, 0, 2.7, 0, inner + 0.2, 0.3, 0.3, "Persiana")
            if RNG.random() < 0.5:   # graffiti tag strip
                fquad(fac, l, RNG.uniform(-inner / 4, inner / 4), 0.6, 0.085, min(1.6, inner * 0.5), 0.5,
                      RNG.choice(("Cartel_A", "Cartel_B")))
        else:
            fquad(fac, l, 0, 0.0, 0.0, inner, 2.7, {"comida": "Luz_Calida", "tech": "Luz_Fria"}.get(kind, "Vidrio_Oscuro"))
    else:
        holes = [(door_s - door_w / 2, door_s + door_w / 2, 0, 2.55)]
        if ww > 0.6:
            holes.append((rest_l, rest_r, 0.5, 2.6))
        skin(l, holes, l.zone)
        hroom = 2.95
        room(l, -inner / 2 + 0.02, inner / 2 - 0.02, D, hroom,
             {"karaoke": "Interior_Pared_Violeta", "tech": "Interior_Pared_Fria", "arcade": "Interior_Pared_Violeta"}.get(kind, "Interior_Pared"),
             "Interior_Suelo")
        # sill under the window opening (the skin below it is the wall)
        shop_contents(l, kind, -inner / 2 + 0.02, inner / 2 - 0.02, D, hroom, name)
        # door: frame, glass leaf, handle, step
        fbox(fac, l, door_s - door_w / 2 - 0.06, 0, 0, 0.12, 2.62, 0.14, "Marco")
        fbox(fac, l, door_s + door_w / 2 + 0.06, 0, 0, 0.12, 2.62, 0.14, "Marco")
        fbox(fac, l, door_s, 2.55, 0, door_w + 0.24, 0.12, 0.14, "Marco")
        fbox(fac, l, door_s, 0, -0.02, door_w, 0.1, 0.04, "Marco")
        fbox(fac, l, door_s, 2.0, -0.02, door_w, 0.06, 0.04, "Marco")
        fquad(glass_acc, l, door_s, 0.1, 0.0, door_w - 0.06, 2.4, "Vidrio")
        fac.cyl(P(l, door_s + RNG.choice((-1, 1)) * (door_w / 2 - 0.15), 0.85, 0.06), 0.02, 0.5, "Acero", seg=6)
        if ww > 0.6:
            fbox(fac, l, ws, 0.38, 0, ww + 0.1, 0.12, 0.28, "Marco")
            fbox(fac, l, ws, 2.6, 0, ww + 0.1, 0.1, 0.12, "Marco")
            nmull = int(ww // 1.6)
            for m in range(nmull):
                fbox(fac, l, rest_l + ww * (m + 1) / (nmull + 1), 0.5, 0, 0.06, 2.1, 0.08, "Marco")
            fquad(glass_acc, l, ws, 0.5, 0.0, ww, 2.1, "Vidrio")
            if kind == "comida":
                # menu on a stand inside the window and vinyl lettering
                fquad(fac, l, rest_l + 0.45, 1.0, -0.03, 0.55, 0.8, "Cartel_Papel")
            if kind == "karaoke":
                for dz in (0.0, 2.62):
                    fbox(signs, l, door_s, dz, 0.12, door_w + 0.5, 0.06, 0.05, "Neon_Magenta")
                for ds in (-1, 1):
                    fbox(signs, l, door_s + ds * (door_w / 2 + 0.22), 0, 0.12, 0.06, 2.68, 0.05, "Neon_Magenta")
    # awning (toldo) over food shops, above head height: scalloped edge
    if kind == "comida" and l.zone != "Pasaje del Cine":
        aw = min(inner, 6)
        tm = "Toldo_Rojo" if RNG.random() < 0.6 else "Toldo_Magenta"
        a0 = P(l, -aw / 2, 2.95, 0.0)
        a1 = P(l, aw / 2, 2.95, 0.0)
        b0 = P(l, -aw / 2, 2.55, 1.0)
        b1 = P(l, aw / 2, 2.55, 1.0)
        fac.poly([b0, b1, a1, a0], tm)
        fac.poly([a0, a1, b1, b0], tm)
        n = int(aw / 0.3)
        for k in range(n):
            s = -aw / 2 + (k + 0.5) * aw / n
            pa = P(l, s - aw / n / 2, 2.55, 1.0)
            pb = P(l, s + aw / n / 2, 2.55, 1.0)
            pc = P(l, s, 2.35, 1.0)
            fac.poly([pa, pb, pc], tm)
            fac.poly([pc, pb, pa], tm)
        for sd in (-1, 1):
            fac.cyl(P(l, sd * aw / 2, 2.55, 1.0), 0.015, 0.42, "Acero", seg=4, axis=(Z * 0.4 - l.n).normalized())
    # lintel sign at door height with neon outline and brackets
    sw = min(inner - 0.2, 7.0)
    fbox(signs, l, 0, 3.0, 0.0, sw, 0.7, 0.18, "Letrero_Base")
    nm = door_sign_mat(l)
    for dz in (2.98, 3.68):
        fbox(signs, l, 0, dz, 0.17, sw + 0.04, 0.03, 0.03, nm)
    for sd in (-1, 1):
        fbox(signs, l, sd * (sw / 2 + 0.005), 2.98, 0.17, 0.03, 0.73, 0.03, nm)
    ftext(l, name, 0, 3.35, 0.2, 0.42, nm, maxw=sw - 0.3)
    # gooseneck lamps over the sign
    for sd in (-1, 1):
        if sw > 2.5:
            p = P(l, sd * sw / 3, 3.85, 0.0)
            fac.cyl(p, 0.025, 0.45, "Marco", seg=6, axis=l.n)
            fac.sphere(P(l, sd * sw / 3, 3.8, 0.45), 0.1, "Marco", seg=8, rings=4, sz=0.6)
            fac.sphere(P(l, sd * sw / 3, 3.74, 0.45), 0.05, "Bombilla", seg=6, rings=4)
    # small projecting sign above the door
    if RNG.random() < 0.45 and L >= 4:
        ps = door_s
        p0 = P(l, ps, 3.85, 0.0)
        fbox(signs, l, ps, 3.9, 0.0, 0.05, 0.05, 0.85, "Acero")
        fbox(signs, l, ps, 3.25, 0.25, 0.06, 0.6, 0.55, "Letrero_Base")
        word = name.split(" ")[0][:8]
        for sd in (1, -1):
            text(word, P(l, ps + sd * 0.04, 3.55, 0.525), l.t * sd, 0.14, nm, COLL["Anuncios"], name="Banderin_" + word)
    # Prisma: tall magenta blade signs
    if l.zone == "Calle Prisma" and L >= 4.5 and RNG.random() < 0.65:
        word = RNG.choice(("KARAOKE", "PRISMA", "HOTEL", "BAR", "RAMEN", "LIBROS", "ARCADE"))
        hh = 0.62 * len(word) + 0.6
        bs = RNG.choice((-1, 1)) * (L / 2 - 0.7)
        z0 = 4.7
        fbox(signs, l, bs, z0, 0.0, 0.22, hh, 1.0, "Letrero_Base")
        for dz in (z0 - 0.06, z0 + hh):
            fbox(signs, l, bs, dz, 0.0, 0.26, 0.06, 1.04, "Neon_Magenta")
        fbox(signs, l, bs, z0, 1.0, 0.26, hh, 0.05, "Neon_Magenta")
        # bulb chaser along the front edge
        for k in range(int(hh / 0.25)):
            signs.sphere(P(l, bs, z0 + 0.12 + k * 0.25, 1.08), 0.04, "Bombilla", seg=6, rings=4)
        for k in range(3):
            fbox(signs, l, bs, z0 + 0.3 + k * (hh - 0.6) / 2, 0.0, 0.08, 0.06, 0.25, "Acero")
        vert = "\n".join(word)
        for sd in (1, -1):
            loc = P(l, bs + sd * 0.12, z0 + hh / 2, 0.52)
            text(vert, loc, l.t * sd, 0.5, "Neon_Magenta", COLL["Anuncios"], name="Bandera_" + word)
    # Pasaje: marquees from Z 4.5 with the sign above them
    if l.zone == "Pasaje del Cine" and L >= 4.5:
        mw = L - 1.0
        col = RNG.choice(("Neon_Cian", "Neon_Violeta"))
        fbox(signs, l, 0, 4.5, 0.0, mw, 0.75, 1.6, "Letrero_Base")
        fquad(signs, l, 0, 4.5, 1.61, mw, 0.75, "Cartel_Papel")
        fbox(signs, l, 0, 4.47, 1.55, mw + 0.06, 0.06, 0.1, col)
        fbox(signs, l, 0, 5.22, 1.55, mw + 0.06, 0.06, 0.1, col)
        # chaser bulbs on the underside rim and soffit lamps
        for k in range(int(mw / 0.3)):
            signs.sphere(P(l, -mw / 2 + 0.15 + k * 0.3, 4.45, 1.5), 0.045, "Bombilla", seg=6, rings=4)
        p = [P(l, -mw / 2 + 0.1, 4.49, 0.1), P(l, mw / 2 - 0.1, 4.49, 0.1), P(l, mw / 2 - 0.1, 4.49, 1.4),
             P(l, -mw / 2 + 0.1, 4.49, 1.4)]
        signs.poly(p, "Luz_Tenue")
        for k in range(int(mw / 0.8)):
            signs.cyl(P(l, -mw / 2 + 0.4 + k * 0.8, 4.47, 0.75), 0.1, 0.02, "Bombilla", seg=10)
        # tie rods to the wall
        for sd in (-1, 1):
            a_ = P(l, sd * mw / 3, 5.25, 1.5)
            b_ = P(l, sd * mw / 3, 7.0, 0.0)
            signs.cyl(a_, 0.025, (b_ - a_).length, "Acero", seg=6, axis=(b_ - a_).normalized())
        title = RNG.choice(("HOY 21:00 · BARRIO SIN SUEÑO", "EL GATO DEL NOVENO", "LA ÓRBITA DE ELISA",
                            "ESTRENO · DESVELO", "CICLO CINE INSÓLITO"))
        ftext(l, title, 0, 4.87, 1.64, 0.36, "Tinta", maxw=mw - 0.3)
        rw = min(mw, 6)
        fbox(signs, l, 0, 5.4, 0.0, rw, 1.1, 0.3, "Letrero_Base")
        ftext(l, name, 0, 5.95, 0.32, 0.75, col, maxw=rw - 0.3)
    # Eviction notices pasted near doors (paper)
    if RNG.random() < 0.18 and kind != "cerrada":
        ps = -door_s * 0.2
        fquad(fac, l, ps, 1.3, 0.05, 0.45, 0.6, "Cartel_Papel")
        ftext(l, "AVISO DE\nDESALOJO", ps, 1.75, 0.07, 0.07, "Tinta_Roja")
        eviction_posters += 1

