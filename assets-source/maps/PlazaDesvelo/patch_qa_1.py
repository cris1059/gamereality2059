# Quality pass 1 (2026-11-22). Fixes only; the design is unchanged and every RNG call is kept in the
# same order (so the random dressing of the map stays identical).
p = r"C:\Users\Willis\Documents\Juego C\Modelos\Plaza Desvelo\build_plaza.py"
s = open(p, encoding="utf-8").read()


def rep(a, b, n=1):
    global s
    assert s.count(a) == n, (s.count(a), a[:90])
    s = s.replace(a, b)


# ---------------------------------------------------------------- 0. bookkeeping for the QA / export
rep('''# ------------------------------------------------------------------ walkable grid (1 m)''',
    '''# Furniture that needs collision in the game (x0, y0, x1, y1, height; metres) and the plan
# rectangle of every shop interior. Written to qa_collision_extra.json / qa_rooms.json at the end;
# export_roblox.py turns the first into invisible collision boxes.
COLLIDE = []
ROOMS = []

# ------------------------------------------------------------------ walkable grid (1 m)''')

# ---------------------------------------------------------------- 1. floor art: offsets that do not z-fight
rep('''        a.disc(c, 0.32, 0.45, 0, 2 * math.pi, 0.012, mn, 32)''', '''        a.disc(c, 0.32, 0.45, 0, 2 * math.pi, 0.04, mn, 32)''')
rep('''        tip = Vector((c[0], c[1], 0.012)) + face * 0.3''', '''        tip = Vector((c[0], c[1], 0.04)) + face * 0.3''')
rep('''art.disc((cx, cy), 0, 5.58, 0, 2 * math.pi, 0.004, "Junta", 96)''', '''art.disc((cx, cy), 0, 5.58, 0, 2 * math.pi, 0.012, "Junta", 96)''')
rep('''        p = lambda rr, aa: (cx + rr * math.cos(aa), cy + rr * math.sin(aa), 0.005)''',
    '''        p = lambda rr, aa: (cx + rr * math.cos(aa), cy + rr * math.sin(aa), 0.018)''')
rep('''    c = Vector((cx, cy, 0.007))''', '''    c = Vector((cx, cy, 0.024))''')
rep('''mid + math.radians(26), 0.008, "Arco_Ambar", 96)''', '''mid + math.radians(26), 0.026, "Arco_Ambar", 96)''')
rep('''    art.poly([(24, y - 0.04, 0.009), (72, y - 0.04, 0.009), (72, y + 0.04, 0.009), (24, y + 0.04, 0.009)], "Riel")''',
    '''    art.poly([(24, y - 0.04, 0.03), (72, y - 0.04, 0.03), (72, y + 0.04, 0.03), (24, y + 0.04, 0.03)], "Riel")''')
rep('''        art.poly([(x, y0, 0.006), (x + 0.42, y0, 0.006), (x + 0.42, y0 + 1.5, 0.006), (x, y0 + 1.5, 0.006)], "Franja")''',
    '''        art.poly([(x, y0, 0.02), (x + 0.42, y0, 0.02), (x + 0.42, y0 + 1.5, 0.02), (x, y0 + 1.5, 0.02)], "Franja")''')
rep('''        art.poly([(x0, y, 0.006), (x0 + 1.5, y, 0.006), (x0 + 1.5, y + 0.42, 0.006), (x0, y + 0.42, 0.006)], "Franja")''',
    '''        art.poly([(x0, y, 0.02), (x0 + 1.5, y, 0.02), (x0 + 1.5, y + 0.42, 0.02), (x0, y + 0.42, 0.02)], "Franja")''')
rep('''    c = Vector((sx, sy, 0.005))''', '''    c = Vector((sx, sy, 0.02))''')
rep('''                    pave.poly([(p0 + J, y0 + J, 0.002), (p1 - J, y0 + J, 0.002), (p1 - J, y0 + size - J, 0.002),
                               (p0 + J, y0 + size - J, 0.002)], mn)''', '''                    pave.poly([(p0 + J, y0 + J, 0.008), (p1 - J, y0 + J, 0.008), (p1 - J, y0 + size - J, 0.008),
                               (p0 + J, y0 + size - J, 0.008)], mn)''')
rep('''        pts.append((x + math.cos(a) * q * 1.4, y + math.sin(a) * q, 0.003))''',
    '''        pts.append((x + math.cos(a) * q * 1.4, y + math.sin(a) * q, 0.014))''')
# facade cladding further off the grout skin
rep('''                    fquad(fac, l, (s0 + s1) / 2, z + g, 0.016, s1 - s0 - 2 * g, zz - z - 2 * g, mn)''',
    '''                    fquad(fac, l, (s0 + s1) / 2, z + g, 0.025, s1 - s0 - 2 * g, zz - z - 2 * g, mn)''')
# roof trim flush with its block (it overlapped the neighbouring roofs' trim)
rep('''    roof.abox(x0 - 0.03, y0 - 0.03, h + 0.6, x1 + 0.03, y1 + 0.03, h + 0.66, "Cornisa")''',
    '''    roof.abox(x0, y0, h + 0.6, x1, y1, h + 0.66, "Cornisa")''')

# ---------------------------------------------------------------- 2. faces that pointed the wrong way
# (Roblox draws one side only: the NÁCAR ÓPTIMA seal and the marquee soffits were invisible)
rep('''        signs.poly([o1, o0, i0, i1], "Neon_Blanco")''', '''        signs.poly([o0, o1, i1, i0], "Neon_Blanco")''')
rep('''    signs.poly([c + l.t * e, c - Z * e * 0.5, c - l.t * e, c + Z * e * 0.5][::-1], "Neon_Blanco")''',
    '''    signs.poly([c + l.t * e, c - Z * e * 0.5, c - l.t * e, c + Z * e * 0.5], "Neon_Blanco")''')
rep('''        signs.poly(p, "Luz_Tenue")''', '''        signs.poly(p[::-1], "Luz_Tenue")   # faces down, seen from the street''')
# fire-escape flights: half of them were built inside out (left-handed axes)
rep('''            dirv = (b - a).normalized()
            up = dirv.cross(l.n).normalized()
            fac.obox(mid, dirv, l.n, up if up.z > 0 else -up, (b - a).length / 2, 0.32, 0.03, "Acero")
            for sd2 in (-1, 1):
                fac.obox(mid + l.n * (0.34 * sd2) + Z * 0.45, dirv, l.n, up if up.z > 0 else -up, (b - a).length / 2, 0.02, 0.02, "Barandilla")''',
    '''            dirv = (b - a).normalized()
            side = l.n if dirv.cross(l.n).z > 0 else -l.n   # keeps the box right-handed
            up = dirv.cross(side).normalized()
            fac.obox(mid, dirv, side, up, (b - a).length / 2, 0.32, 0.03, "Acero")
            for sd2 in (-1, 1):
                fac.obox(mid + l.n * (0.34 * sd2) + Z * 0.45, dirv, side, up, (b - a).length / 2, 0.02, 0.02, "Barandilla")''')

# ---------------------------------------------------------------- 3. hidden geometry: people inside the solid blocks
rep('''                if RNG.random() < 0.3:
                    person2(people, P(l, s, z0 - 0.86, -0.35), l.n, "Ropa_%d" % RNG.randint(0, 4))''',
    '''                if RNG.random() < 0.3:
                    RNG.randint(0, 4)   # (a figure here would sit inside the building: none, same RNG)''')

# ---------------------------------------------------------------- 4. shop interiors
# rooms a bit wider than the openings (no slit at the edge of the glass), recorded for the QA
rep('''def room(l, s0, s1, D, h, wm, fm):
    A = lambda s, z, d: P(l, s, z, d)
    a = interior''', '''def room(l, s0, s1, D, h, wm, fm):
    A = lambda s, z, d: P(l, s, z, d)
    a = interior
    c0, c1 = A(s0, 0, -D), A(s1, 0, 0)
    ROOMS.append((round(min(c0.x, c1.x), 3), round(min(c0.y, c1.y), 3), round(max(c0.x, c1.x), 3), round(max(c0.y, c1.y), 3)))''')
rep('''        room(l, -inner / 2 + 0.02, inner / 2 - 0.02, D, hroom,''', '''        room(l, -inner / 2 - 0.05, inner / 2 + 0.05, D, hroom,''')
# front furniture only where the room is deep enough (it went through the glass into the street)
rep('''    shirt = lambda: "Ropa_%d" % RNG.randint(0, 4)
    back = -D''', '''    shirt = lambda: "Ropa_%d" % RNG.randint(0, 4)
    back = -D
    fits = lambda reach: reach <= D - 0.15     # depth from the back wall that stays behind the glass''')
# comida
rep('''        cw = w * 0.7
        fbox(a, l, sm, 0, back + 0.55, cw, 1.0, 0.6, "Madera")
        fbox(a, l, sm, 1.0, back + 0.5, cw + 0.1, 0.06, 0.72, "Laton")''', '''        cw = w * 0.7
        if fits(1.25):
            fbox(a, l, sm, 0, back + 0.55, cw, 1.0, 0.6, "Madera")
            fbox(a, l, sm, 1.0, back + 0.5, cw + 0.1, 0.06, 0.72, "Laton")''')
rep('''            ss = sm - cw / 2 + 0.4 + k * 0.8
            a.cyl(P(l, ss, 0, back + 1.35), 0.03, 0.6, "Acero", seg=6)
            a.cyl(P(l, ss, 0.6, back + 1.35), 0.18, 0.06, "Terciopelo", seg=10)
            if RNG.random() < 0.5:
                person2(people, P(l, ss, 0.1, back + 1.25), -l.n, shirt(), seated=True)''', '''            ss = sm - cw / 2 + 0.4 + k * 0.8
            if fits(1.55):
                a.cyl(P(l, ss, 0, back + 1.35), 0.03, 0.6, "Acero", seg=6)
                a.cyl(P(l, ss, 0.6, back + 1.35), 0.18, 0.06, "Terciopelo", seg=10)
            if RNG.random() < 0.5:
                look = shirt()
                if fits(1.55):
                    person2(people, P(l, ss, 0.1, back + 1.25), -l.n, look, seated=True)''')
# tech
rep('''        cw = min(w * 0.6, 3.0)
        fbox(a, l, sm, 0, back + 1.2, cw, 0.9, 0.55, "Marco")
        fbox(glass_acc, l, sm, 0.9, back + 1.2, cw, 0.25, 0.55, "Vidrio")
        for b in range(int(cw / 0.3)):
            fbox(a, l, sm - cw / 2 + 0.15 + b * 0.3, 0.9, back + 1.4, 0.08, 0.15, 0.03,
                 RNG.choice(("Luz_TV", "Cartel_A", "Pantalla_Arcade")))
        person2(people, P(l, sm + 0.5, 0, back + 0.75), l.n, shirt())
        if RNG.random() < 0.6:
            person2(people, P(l, sm - 0.6, 0, back + 1.85), -l.n, shirt())''', '''        cw = min(w * 0.6, 3.0)
        counter = fits(1.75)
        if counter:
            fbox(a, l, sm, 0, back + 1.2, cw, 0.9, 0.55, "Marco")
            fbox(glass_acc, l, sm, 0.9, back + 1.2, cw, 0.25, 0.55, "Vidrio")
        for b in range(int(cw / 0.3)):
            mn = RNG.choice(("Luz_TV", "Cartel_A", "Pantalla_Arcade"))
            if counter:
                fbox(a, l, sm - cw / 2 + 0.15 + b * 0.3, 0.9, back + 1.4, 0.08, 0.15, 0.03, mn)
        person2(people, P(l, sm + 0.5, 0, back + 0.75), l.n, shirt())
        if RNG.random() < 0.6:
            look = shirt()
            if fits(2.1):
                person2(people, P(l, sm - 0.6, 0, back + 1.85), -l.n, look)''')
# arcade
rep('''            if RNG.random() < 0.5:
                person2(people, P(l, ps, 0, back + 1.35), -l.n, shirt())''', '''            if RNG.random() < 0.5:
                look = shirt()
                if fits(1.6):
                    person2(people, P(l, ps, 0, back + 1.35), -l.n, look)''')
# karaoke
rep('''        for sd in (-1, 1):
            fbox(a, l, sm + sd * (w / 2 - 0.5), 0, back + 0.1, 0.8, 0.45, 1.6, "Terciopelo")
            fbox(a, l, sm + sd * (w / 2 - 0.5), 0.45, back + 0.1, 0.8, 0.5, 0.2, "Terciopelo")
        a.sphere(P(l, sm, h - 0.45, -D * 0.5), 0.2, "Acero", seg=12, rings=8)
        for k in range(3):
            person2(people, P(l, sm - 0.8 + k * 0.8, 0, back + 1.3 + RNG.uniform(-0.2, 0.2)), -l.n, shirt())''',
    '''        sofa = min(1.6, D - 0.35)
        for sd in (-1, 1):
            fbox(a, l, sm + sd * (w / 2 - 0.5), 0, back + 0.1, 0.8, 0.45, sofa, "Terciopelo")
            fbox(a, l, sm + sd * (w / 2 - 0.5), 0.45, back + 0.1, 0.8, 0.5, 0.2, "Terciopelo")
        a.sphere(P(l, sm, h - 0.45, -D * 0.5), 0.2, "Acero", seg=12, rings=8)
        for k in range(3):
            at = back + 1.3 + RNG.uniform(-0.2, 0.2)
            look = shirt()
            if fits(1.75):
                person2(people, P(l, sm - 0.8 + k * 0.8, 0, at), -l.n, look)''')
# libros
rep('''        fbox(a, l, sm, 0, back + 1.3, min(w * 0.5, 2.0), 0.85, 0.7, "Madera")
        for k in range(6):
            fbox(a, l, sm - 0.6 + k * 0.24, 0.85, back + 1.35, 0.18, 0.06 * RNG.randint(1, 4), 0.26,
                 RNG.choice(("Ropa_1", "Ropa_2", "Ropa_3", "Cartel_C")))''', '''        table = fits(2.0)
        if table:
            fbox(a, l, sm, 0, back + 1.3, min(w * 0.5, 2.0), 0.85, 0.7, "Madera")
        for k in range(6):
            bh = 0.06 * RNG.randint(1, 4)
            mn = RNG.choice(("Ropa_1", "Ropa_2", "Ropa_3", "Cartel_C"))
            if table:
                fbox(a, l, sm - 0.6 + k * 0.24, 0.85, back + 1.35, 0.18, bh, 0.26, mn)''')
# vinilos
rep('''            cs = s0 + 0.7 + c * 0.9
            fbox(a, l, cs, 0, back + 1.4, 0.7, 0.7, 0.45, "Madera")
            for r in range(8):
                fbox(a, l, cs - 0.3 + r * 0.085, 0.7, back + 1.42, 0.02, 0.3, 0.4, "Vidrio_Oscuro")''', '''            cs = s0 + 0.7 + c * 0.9
            if fits(1.85):
                fbox(a, l, cs, 0, back + 1.4, 0.7, 0.7, 0.45, "Madera")
                for r in range(8):
                    fbox(a, l, cs - 0.3 + r * 0.085, 0.7, back + 1.42, 0.02, 0.3, 0.4, "Vidrio_Oscuro")''')
# clinica
rep('''            cs = s0 + 0.5 + k * 0.6
            fbox(a, l, cs, 0.42, back + 1.6, 0.48, 0.06, 0.48, "Acero")
            fbox(a, l, cs, 0.48, back + 1.82, 0.48, 0.45, 0.05, "Acero")
            for e in (-0.2, 0.2):
                fbox(a, l, cs + e, 0, back + 1.6, 0.04, 0.42, 0.04, "Acero")
            if RNG.random() < 0.4:
                person2(people, P(l, cs, 0.08, back + 1.7), -l.n, shirt(), seated=True)''', '''            cs = s0 + 0.5 + k * 0.6
            chairs = fits(2.1)
            if chairs:
                fbox(a, l, cs, 0.42, back + 1.6, 0.48, 0.06, 0.48, "Acero")
                fbox(a, l, cs, 0.48, back + 1.82, 0.48, 0.45, 0.05, "Acero")
                for e in (-0.2, 0.2):
                    fbox(a, l, cs + e, 0, back + 1.6, 0.04, 0.42, 0.04, "Acero")
            if RNG.random() < 0.4:
                look = shirt()
                if chairs:
                    person2(people, P(l, cs, 0.08, back + 1.7), -l.n, look, seated=True)''')
# optica
rep('''        fbox(a, l, sm, 0, back + 1.4, min(w * 0.4, 1.4), 0.78, 0.6, "Madera")
        person2(people, P(l, sm - 0.4, 0, back + 1.0), l.n, "Ropa_0")
        person2(people, P(l, sm + 0.2, 0.1, back + 1.9), -l.n, shirt(), seated=True)''', '''        if fits(2.0):
            fbox(a, l, sm, 0, back + 1.4, min(w * 0.4, 1.4), 0.78, 0.6, "Madera")
        if fits(1.25):
            person2(people, P(l, sm - 0.4, 0, back + 1.0), l.n, "Ropa_0")
        look = shirt()
        if fits(2.3):
            person2(people, P(l, sm + 0.2, 0.1, back + 1.9), -l.n, look, seated=True)''')

# ---------------------------------------------------------------- 5. things sticking into the walkway
rep('''            fbox(fac, l, ws, 0.38, 0, ww + 0.1, 0.12, 0.28, "Marco")''', '''            fbox(fac, l, ws, 0.38, 0, ww + 0.1, 0.12, 0.12, "Marco")   # sill (was 28 cm deep at knee height)''')
rep('''                    fbox(signs, l, door_s, dz, 0.12, door_w + 0.5, 0.06, 0.05, "Neon_Magenta")''',
    '''                    fbox(signs, l, door_s, dz, 0.04, door_w + 0.5, 0.06, 0.05, "Neon_Magenta")''')
rep('''                    fbox(signs, l, door_s + ds * (door_w / 2 + 0.22), 0, 0.12, 0.06, 2.68, 0.05, "Neon_Magenta")''',
    '''                    fbox(signs, l, door_s + ds * (door_w / 2 + 0.22), 0, 0.04, 0.06, 2.68, 0.05, "Neon_Magenta")''')

# ---------------------------------------------------------------- 6. projecting signs: whole words (they were cut at 8 letters)
rep('''        word = name.split(" ")[0][:8]''', '''        word = name.split(" ")[0]''')
rep('''            text(word, P(l, ps + sd * 0.04, 3.55, 0.525), l.t * sd, 0.14, nm, COLL["Anuncios"], name="Banderin_" + word)''',
    '''            text(word, P(l, ps + sd * 0.04, 3.55, 0.525), l.t * sd, 0.14, nm, COLL["Anuncios"], maxw=0.48,
                 name="Banderin_" + word)''')

# ---------------------------------------------------------------- 7. refuge signs: on the tower roofs
# The blocks in front of both towers are exactly as tall as the towers, so the facade signs were
# buried inside them. Same boards, letters and moon / star, now standing on the roof edge.
rep('''# Hotel: amber letters on the east face, above the corridor roofs, plus the crescent moon.
x = hr[2] + 0.4
signs.abox(x, 28.5, htop - 5.2, x + 0.25, 35.5, htop - 1.0, "Letrero_Base")
text("HOTEL", Vector((x + 0.3, 32, htop - 1.9)), east, 1.1, "Neon_Ambar", COLL["Anuncios"])
text("INSOMNIO", Vector((x + 0.3, 32, htop - 3.5)), east, 1.25, "Neon_Ambar", COLL["Anuncios"], maxw=6.6)
for k in range(14):
    u0 = math.radians(60 + k * 17)
    u1 = math.radians(60 + (k + 1) * 17)
    mc = Vector((x + 0.35, 34.6, htop - 4.6))''', '''# Hotel: amber letters on a board standing on the tower's east roof edge, plus the crescent moon.
x = hr[2] - 0.2
zb = htop + 0.9
signs.abox(x, 28.5, zb, x + 0.25, 35.5, zb + 4.2, "Letrero_Base")
for yy in (29.0, 32.0, 35.0):
    signs.abox(x + 0.04, yy - 0.08, htop, x + 0.2, yy + 0.08, zb, "Acero")           # legs
    signs.abox(x - 1.0, yy - 0.06, htop, x - 0.86, yy + 0.06, zb + 2.0, "Acero")     # back strut
    signs.abox(x - 1.0, yy - 0.05, zb + 1.9, x, yy + 0.05, zb + 2.0, "Acero")        # tie
text("HOTEL", Vector((x + 0.3, 32, zb + 3.3)), east, 1.1, "Neon_Ambar", COLL["Anuncios"])
text("INSOMNIO", Vector((x + 0.3, 32, zb + 1.7)), east, 1.25, "Neon_Ambar", COLL["Anuncios"], maxw=6.6)
for k in range(14):
    u0 = math.radians(60 + k * 17)
    u1 = math.radians(60 + (k + 1) * 17)
    mc = Vector((x + 0.35, 34.6, zb + 0.6))''')
rep('''# Cinema: cyan marquee on the west face.
x = cr_[0] - 0.4
signs.abox(x - 0.25, 28.0, ctop - 4.6, x, 36.0, ctop - 1.0, "Letrero_Base")
text("CINE", Vector((x - 0.3, 32, ctop - 1.8)), west, 1.0, "Neon_Cian", COLL["Anuncios"])
text("LUMEN", Vector((x - 0.3, 32, ctop - 3.4)), west, 1.5, "Neon_Cian", COLL["Anuncios"])
signs.abox(x - 0.4, 28.0, ctop - 4.7, x - 0.25, 36.0, ctop - 4.6, "Neon_Cian")
star(signs, Vector((x - 0.31, 32, ctop - 0.2)), Vector((0, -1, 0)), Z, 0.9, 0.18, "Neon_Cian")''', '''# Cinema: cyan marquee board standing on the tower's west roof edge.
x = cr_[0] + 0.2
zb = ctop + 0.9
signs.abox(x - 0.25, 28.0, zb, x, 36.0, zb + 3.6, "Letrero_Base")
for yy in (28.5, 32.0, 35.5):
    signs.abox(x - 0.2, yy - 0.08, ctop, x - 0.04, yy + 0.08, zb, "Acero")
    signs.abox(x + 0.86, yy - 0.06, ctop, x + 1.0, yy + 0.06, zb + 1.8, "Acero")
    signs.abox(x, yy - 0.05, zb + 1.7, x + 1.0, yy + 0.05, zb + 1.8, "Acero")
text("CINE", Vector((x - 0.3, 32, zb + 2.8)), west, 1.0, "Neon_Cian", COLL["Anuncios"])
text("LUMEN", Vector((x - 0.3, 32, zb + 1.2)), west, 1.5, "Neon_Cian", COLL["Anuncios"])
signs.abox(x - 0.4, 28.0, zb - 0.1, x - 0.25, 36.0, zb, "Neon_Cian")
star(signs, Vector((x - 0.31, 32, zb + 4.4)), Vector((0, -1, 0)), Z, 0.9, 0.18, "Neon_Cian")''')

# ---------------------------------------------------------------- 8. refuge furniture: out of the exits, with collision
rep('''props.abox(5.2, 28.0, 0, 11.6, 36.0, 0.01, "Terciopelo")  # rug
for y0 in (26.1, 37.0):
    props.abox(9.2, y0, 0, 11.2, y0 + 0.85, 0.75, "Terciopelo")''', '''props.abox(5.2, 28.0, 0, 11.6, 36.0, 0.03, "Terciopelo")  # rug
# sofas against the east wall (they stood in the two exits to the elbow lobbies)
for y0 in (29.0, 33.0):
    props.abox(12.15, y0, 0, 13.0, y0 + 2.0, 0.45, "Terciopelo")
    props.abox(12.8, y0, 0.45, 13.0, y0 + 2.0, 0.95, "Terciopelo")
    COLLIDE.append((12.15, y0, 13.0, y0 + 2.0, 0.95))
COLLIDE.append((3.0, 28.6, 3.3, 35.4, 3.6))  # key cabinet''')
rep('''props.abox(87.7, 31.7, 3.3, 88.3, 32.3, 3.6, "Neon_Cian")''', '''props.abox(87.7, 31.7, 3.3, 88.3, 32.3, 3.6, "Neon_Cian")
props.abox(87.97, 31.97, 3.6, 88.03, 32.03, 4.0, "Laton")  # its rod (it floated under the ceiling)''')
rep('''star(signs, Vector((92.82, 32, 3.95 - 0.05)), Vector((0, -1, 0)), Z, 0.0, 0.0, "Neon_Cian")
''', '')
rep('''for y in (27.2, 36.8):
    for xx in (85.5, 90.5):
        props.abox(xx - 0.7, y - 0.45 if y < 30 else y - 0.4, 0, xx + 0.7, y + 0.4, 0.75, "Terciopelo")
for y, s_ in ((26.05, 1), (37.95, -1)):
    for xx in (86.5, 89.5):''', '''# red sofas: two beside the counter, two against the west wall (two used to stand in the exits)
for y in (27.2, 36.8):
    y0_, y1_ = (y - 0.45 if y < 30 else y - 0.4), y + 0.4
    props.abox(89.8, y0_, 0, 91.2, y1_, 0.75, "Terciopelo")
    COLLIDE.append((89.8, y0_, 91.2, y1_, 0.75))
for y0 in (28.6, 33.4):
    props.abox(83.0, y0, 0, 83.85, y0 + 2.0, 0.45, "Terciopelo")
    props.abox(83.0, y0, 0.45, 83.2, y0 + 2.0, 0.95, "Terciopelo")
    COLLIDE.append((83.0, y0, 83.85, y0 + 2.0, 0.95))
COLLIDE.append((92.6, 29.0, 93.0, 35.0, 3.0))  # shuttered stand behind the counter
# posters on the stretches of wall that exist (the old ones hung in the exits)
for y, s_ in ((26.05, 1), (37.95, -1)):
    for xx in (90.3, 91.9):''')
rep('''for (px, py) in ((11.3, 26.8), (11.3, 37.2), (3.8, 27.2), (3.8, 36.8)):
    props.cyl(Vector((px, py, 0)), 0.28, 0.5, "Maceta", seg=12)''', '''for (px, py) in ((12.5, 26.5), (12.5, 37.5), (3.8, 27.2), (3.8, 36.8)):
    COLLIDE.append((px - 0.3, py - 0.3, px + 0.3, py + 0.3, 1.7))
    props.cyl(Vector((px, py, 0)), 0.28, 0.5, "Maceta", seg=12)''')
rep('''cart = Vector((5.0, 27.4, 0))''', '''cart = Vector((5.0, 27.4, 0))
COLLIDE.append((4.45, 27.05, 5.55, 27.75, 1.7))''')
rep('''for k, (px, py) in enumerate(((5.0, 36.9), (6.4, 36.9))):''', '''COLLIDE.append((4.55, 36.5, 6.85, 37.3, 1.0))
for k, (px, py) in enumerate(((5.0, 36.9), (6.4, 36.9))):''')
rep('''props.abox(92.2, 34.9, 0, 92.9, 35.6, 0.9, "Neon_Rojo")''', '''props.abox(92.2, 34.9, 0, 92.9, 35.6, 0.9, "Neon_Rojo")
COLLIDE.append((92.2, 34.9, 92.9, 35.6, 1.85))
COLLIDE.append((90.6, 29.25, 90.8, 34.75, 1.0))   # stanchions and rope''')

# ---------------------------------------------------------------- 9. benches by the planters: legs and collision
rep('''    if (x1 - x0) > (y1 - y0):
        dress.abox(x0 + 0.2, y0 - 0.38, 0.42, x1 - 0.2, y0 - 0.04, 0.48, "Madera")
    else:
        dress.abox(x0 - 0.38, y0 + 0.2, 0.42, x0 - 0.04, y1 - 0.2, 0.48, "Madera")''', '''    if (x1 - x0) > (y1 - y0):
        bench = (x0 + 0.2, y0 - 0.38, x1 - 0.2, y0 - 0.04)
    else:
        bench = (x0 - 0.38, y0 + 0.2, x0 - 0.04, y1 - 0.2)
    bx0, by0, bx1, by1 = bench
    dress.abox(bx0, by0, 0.42, bx1, by1, 0.48, "Madera")
    # two legs (it used to float)
    if (x1 - x0) > (y1 - y0):
        for lx in (bx0 + 0.1, bx1 - 0.16):
            dress.abox(lx, by0 + 0.04, 0, lx + 0.06, by1 - 0.04, 0.42, "Marco")
    else:
        for ly in (by0 + 0.1, by1 - 0.16):
            dress.abox(bx0 + 0.04, ly, 0, bx1 - 0.04, ly + 0.06, 0.42, "Marco")
    COLLIDE.append((bx0, by0, bx1, by1, 0.48))''')

# ---------------------------------------------------------------- 10. write the bookkeeping
rep('''print("lots", len(lots), "runs", len(runs), "eviction posters", eviction_posters)''',
    '''json.dump([list(b) for b in COLLIDE], open(os.path.join(ROOT, "qa_collision_extra.json"), "w"))
json.dump(ROOMS, open(os.path.join(ROOT, "qa_rooms.json"), "w"))
print("lots", len(lots), "runs", len(runs), "eviction posters", eviction_posters)''')
open(p, "w", encoding="utf-8").write(s)
print("ok")
