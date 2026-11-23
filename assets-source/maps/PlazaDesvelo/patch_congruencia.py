# Congruence pass (2026-11-20): interiors that match their sign, Prisma blade signs that name
# their own shop, background towers with visible bodies (no floating windows / neon strips).
p = r"C:\Users\Willis\Documents\Juego C\Modelos\Plaza Desvelo\build_plaza.py"
s = open(p, encoding="utf-8").read()


def rep(a, b):
    global s
    assert s.count(a) == 1, (s.count(a), a[:80])
    s = s.replace(a, b)


# ---- shop kinds that match the names
rep('''("LIBROS · CÓMICS", "tech"),''', '''("LIBROS · CÓMICS", "libros"),''')
rep('''("VINILOS", "tech"), ("PALOMITAS", "comida")''', '''("VINILOS", "vinilos"), ("PALOMITAS", "comida")''')
rep('''"Cruce del tranvía": [("CLÍNICA BARRIAL", "tech"),''', '''"Cruce del tranvía": [("CLÍNICA BARRIAL", "clinica"),''')
rep('''("CAFÉ", "comida"), ("VINILOS", "tech")],''', '''("CAFÉ", "comida"), ("VINILOS", "vinilos")],''')
rep('''"Paseos de acceso": [("ÓPTICA", "tech"), ("LAVANDERÍA", "cerrada"), ("FARMACIA", "tech"),''',
    '''"Paseos de acceso": [("ÓPTICA", "optica"), ("LAVANDERÍA", "cerrada"), ("FARMACIA", "clinica"),''')
rep('''("FIDEOS 24 H", "comida"), ("LIBROS", "tech"),''', '''("FIDEOS 24 H", "comida"), ("LIBROS", "libros"),''')
rep('''{"karaoke": "Interior_Pared_Violeta", "tech": "Interior_Pared_Fria", "arcade": "Interior_Pared_Violeta"}.get(kind, "Interior_Pared"),''',
    '''{"karaoke": "Interior_Pared_Violeta", "tech": "Interior_Pared_Fria", "arcade": "Interior_Pared_Violeta",
              "clinica": "Interior_Pared_Clara", "optica": "Interior_Pared_Clara"}.get(kind, "Interior_Pared"),''')

# ---- new interiors
rep('''    elif kind == "cine":
        n = max(1, int((w - 0.4) / 1.2))''', '''    elif kind == "libros":
        # bookcases on the back wall full of spines, a table of stacked books
        for sh in (0.35, 0.8, 1.25, 1.7, 2.15):
            fbox(a, l, sm, sh, back, w - 0.2, 0.04, 0.32, "Madera")
            x = s0 + 0.15
            while x < s1 - 0.2:
                bw = RNG.uniform(0.04, 0.08)
                bh = RNG.uniform(0.22, 0.36)
                fbox(a, l, x + bw / 2, sh + 0.04, back + 0.04, bw, bh, 0.24,
                     RNG.choice(("Ropa_1", "Ropa_2", "Ropa_3", "Ropa_4", "Madera", "Cortina_Verde", "Ropa_0")))
                x += bw + 0.008
        fbox(a, l, sm, 0, back + 1.3, min(w * 0.5, 2.0), 0.85, 0.7, "Madera")
        for k in range(6):
            fbox(a, l, sm - 0.6 + k * 0.24, 0.85, back + 1.35, 0.18, 0.06 * RNG.randint(1, 4), 0.26,
                 RNG.choice(("Ropa_1", "Ropa_2", "Ropa_3", "Cartel_C")))
        person2(people, P(l, sm + 0.8, 0, back + 0.8), -l.n, shirt())
    elif kind == "vinilos":
        # album covers on the back wall, crates of records, a turntable counter
        for row in range(3):
            for k in range(int((w - 0.4) / 0.42)):
                fquad(a, l, s0 + 0.4 + k * 0.42, 1.0 + row * 0.45, back + 0.01, 0.34, 0.34,
                      RNG.choice(("Cartel_A", "Cartel_B", "Cartel_C", "Ropa_2", "Ropa_3")))
        for c in range(max(1, int((w - 1.0) / 0.9))):
            cs = s0 + 0.7 + c * 0.9
            fbox(a, l, cs, 0, back + 1.4, 0.7, 0.7, 0.45, "Madera")
            for r in range(8):
                fbox(a, l, cs - 0.3 + r * 0.085, 0.7, back + 1.42, 0.02, 0.3, 0.4, "Vidrio_Oscuro")
        fbox(a, l, sm, 0, back + 0.35, min(w * 0.4, 1.6), 1.0, 0.55, "Marco")
        a.cyl(P(l, sm - 0.25, 1.0, back + 0.62), 0.16, 0.02, "Vidrio_Oscuro", seg=16)
        person2(people, P(l, sm + 0.3, 0, back + 0.15), l.n, shirt())
    elif kind == "clinica":
        # white consulting room: green cross, counter, waiting chairs, white shelves
        fbox(a, l, sm, 1.8, back, 0.5, 0.16, 0.04, "Neon_Verde")
        fbox(a, l, sm, 1.63, back, 0.16, 0.5, 0.04, "Neon_Verde")
        fbox(a, l, sm, 0, back + 0.4, min(w * 0.5, 2.2), 1.0, 0.6, "Marmol")
        for k in range(max(1, int((w - 0.6) / 0.6))):
            cs = s0 + 0.5 + k * 0.6
            fbox(a, l, cs, 0.42, back + 1.6, 0.48, 0.06, 0.48, "Acero")
            fbox(a, l, cs, 0.48, back + 1.82, 0.48, 0.45, 0.05, "Acero")
            for e in (-0.2, 0.2):
                fbox(a, l, cs + e, 0, back + 1.6, 0.04, 0.42, 0.04, "Acero")
            if RNG.random() < 0.4:
                person2(people, P(l, cs, 0.08, back + 1.7), -l.n, shirt(), seated=True)
        for sh in (1.3, 1.75, 2.2):
            fbox(a, l, sm + w * 0.3, sh, back, w * 0.3, 0.03, 0.28, "Marmol")
        person2(people, P(l, sm, 0, back + 0.15), l.n, "Ropa_0")
    elif kind == "optica":
        # rows of frames on the back wall, a mirror, a fitting table
        for sh in (1.0, 1.35, 1.7, 2.05):
            fbox(a, l, sm, sh, back, w - 0.4, 0.03, 0.2, "Marmol")
            for k in range(int((w - 0.6) / 0.3)):
                gx = s0 + 0.45 + k * 0.3
                for e in (-0.055, 0.055):
                    a.cyl(P(l, gx + e, sh + 0.09, back + 0.12), 0.045, 0.01, "Marco", seg=10, axis=l.n)
        fquad(a, l, s1 - 0.45, 0.6, back + 0.02, 0.6, 1.6, "Vidrio_Oscuro")
        fbox(a, l, sm, 0, back + 1.4, min(w * 0.4, 1.4), 0.78, 0.6, "Madera")
        person2(people, P(l, sm - 0.4, 0, back + 1.0), l.n, "Ropa_0")
        person2(people, P(l, sm + 0.2, 0.1, back + 1.9), -l.n, shirt(), seated=True)
    elif kind == "cine":
        n = max(1, int((w - 0.4) / 1.2))''')

# ---- materials for the new interiors
rep('''    mat("Interior_Pared_Violeta",''', '''    mat("Interior_Pared_Clara", "#e8eef2", 0.6, emit="#f4fbff", strength=0.35)
    mat("Neon_Verde", "#000000", emit="#38ff7a", strength=8)
    mat("Interior_Pared_Violeta",''')

# ---- Prisma blade signs name their own shop
rep('''        word = RNG.choice(("KARAOKE", "PRISMA", "HOTEL", "BAR", "RAMEN", "LIBROS", "ARCADE"))''',
    '''        first = name.split(" ")[0]
        word = first if len(first) <= 8 else {"karaoke": "KARAOKE", "comida": "FIDEOS", "tech": "MÓVILES",
                                                "libros": "LIBROS", "arcade": "ARCADE"}.get(kind, "PRISMA")''')

# ---- background towers: visible bodies, fewer and dimmer windows, no floating strips
rep('''    mat("Fondo_Base", "#1c2030", 0.75)''', '''    mat("Fondo_Base", "#3a4152", 0.8)''')
rep('''    lit = RNG.uniform(0.15, 0.45)''', '''    lit = RNG.uniform(0.06, 0.22)''')
rep('''    acc.sphere(Vector((x0_ + 0.5, y0_ + 0.5, ht + 0.3)), 0.25, "Baliza", seg=8, rings=5)
    # vertical neon strip on some
    if RNG.random() < 0.25:
        col = RNG.choice(("Neon_Magenta", "Neon_Cian", "Neon_Violeta"))
        acc.abox(x0 - 0.15, y0 - 0.15, 3, x0 + 0.15, y0 + 0.15, h, col)''', '''    if ht > 60:
        # aircraft beacon on top of the antenna mast of the tallest towers
        acc.sphere(Vector(((x0_ + x1_) / 2, (y0_ + y1_) / 2, ht + 0.4)), 0.25, "Baliza", seg=8, rings=5)''')
open(p, "w", encoding="utf-8").write(s)
print("ok")
