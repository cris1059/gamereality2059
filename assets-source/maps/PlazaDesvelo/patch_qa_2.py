# Quality pass 2 (2026-11-22): corner shops whose interiors overlapped get a stepped room (deep where
# there is room, a shallow display case in front of the neighbour), and the two lobby clerks stand
# where they fit. RNG sequence preserved (state saved / restored around the shop contents).
p = r"C:\Users\Willis\Documents\Juego C\Modelos\Plaza Desvelo\build_plaza.py"
s = open(p, encoding="utf-8").read()


def rep(a, b, n=1):
    global s
    assert s.count(a) == n, (s.count(a), a[:90])
    s = s.replace(a, b)


rep('''def shop_contents(l, kind, s0, s1, D, h, name):''', '''def room_plan(l, s0, s1, D):
    """Depth of the room along its width: full depth, except in front of rooms built before it
    (corner shops), where it stops 5 cm short of them. Returns [(sa, sb, depth)]."""
    segs = [(s0, s1, D)]
    for (x0, y0, x1, y1) in ROOMS:
        ts, ns = [], []
        for (x, y) in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
            v = Vector((x, y, 0)) - l.c
            ts.append(v.dot(l.t))
            ns.append(v.dot(l.n))
        et0, et1, en0, en1 = min(ts), max(ts), min(ns), max(ns)
        if en0 >= 0:
            continue                       # in front of the facade: not ours
        limit = max(0.05, -en1 - 0.05)     # stop before its nearest edge
        out = []
        for (a, b, d) in segs:
            if et1 <= a + 1e-6 or et0 >= b - 1e-6 or -en1 >= d:
                out.append((a, b, d))
                continue
            cut0, cut1 = max(a, et0), min(b, et1)
            if cut0 > a:
                out.append((a, cut0, d))
            out.append((cut0, cut1, min(d, limit)))
            if cut1 < b:
                out.append((cut1, b, d))
        segs = out
    merged = []
    for g in segs:
        if merged and abs(merged[-1][2] - g[2]) < 1e-6 and abs(merged[-1][1] - g[0]) < 1e-6:
            merged[-1] = (merged[-1][0], g[1], g[2])
        else:
            merged.append(g)
    return merged


def room_segments(l, segs, h, wm, fm):
    """A shop room whose depth can change along its width (stepped back wall)."""
    A = lambda s, z, d: P(l, s, z, d)
    a = interior
    for (s0, s1, D) in segs:
        c0, c1 = A(s0, 0, -D), A(s1, 0, 0)
        ROOMS.append((round(min(c0.x, c1.x), 3), round(min(c0.y, c1.y), 3), round(max(c0.x, c1.x), 3), round(max(c0.y, c1.y), 3)))
        a.poly([A(s1, 0, -D), A(s0, 0, -D), A(s0, h, -D), A(s1, h, -D)], wm)
        a.poly([A(s0, 0.005, -D), A(s1, 0.005, -D), A(s1, 0.005, 0), A(s0, 0.005, 0)], fm)
        a.poly([A(s0, h, 0), A(s1, h, 0), A(s1, h, -D), A(s0, h, -D)], "Interior_Techo")
        if D >= 1.0:
            for k in range(max(1, int((s1 - s0) / 2.2))):
                sc = s0 + (k + 0.5) * (s1 - s0) / max(1, int((s1 - s0) / 2.2))
                a.poly([A(sc - 0.5, h - 0.02, -D * 0.3), A(sc + 0.5, h - 0.02, -D * 0.3), A(sc + 0.5, h - 0.02, -D * 0.7),
                        A(sc - 0.5, h - 0.02, -D * 0.7)], "Lampara_Techo")
    # outer side walls
    s0, _, d0 = segs[0]
    _, s1, d1 = segs[-1]
    a.poly([A(s0, 0, -d0), A(s0, 0, 0), A(s0, h, 0), A(s0, h, -d0)], wm)
    a.poly([A(s1, 0, 0), A(s1, 0, -d1), A(s1, h, -d1), A(s1, h, 0)], wm)
    # steps between segments, facing the deeper side
    for (g0, g1) in zip(segs, segs[1:]):
        k = g0[1]
        da, db = g0[2], g1[2]
        if da > db:      # deeper on the left: face -t
            a.poly([A(k, 0, -db), A(k, 0, -da), A(k, h, -da), A(k, h, -db)], wm)
        elif db > da:    # deeper on the right: face +t
            a.poly([A(k, 0, -db), A(k, 0, -da), A(k, h, -da), A(k, h, -db)][::-1], wm)


def shop_contents(l, kind, s0, s1, D, h, name):''')

rep('''        hroom = 2.95
        room(l, -inner / 2 - 0.05, inner / 2 + 0.05, D, hroom,
             {"karaoke": "Interior_Pared_Violeta", "tech": "Interior_Pared_Fria", "arcade": "Interior_Pared_Violeta",
              "clinica": "Interior_Pared_Clara", "optica": "Interior_Pared_Clara"}.get(kind, "Interior_Pared"),
             "Interior_Suelo")
        # sill under the window opening (the skin below it is the wall)
        shop_contents(l, kind, -inner / 2 + 0.02, inner / 2 - 0.02, D, hroom, name)''', '''        hroom = 2.95
        segs = room_plan(l, -inner / 2 - 0.05, inner / 2 + 0.05, D)
        room_segments(l, segs, hroom,
                      {"karaoke": "Interior_Pared_Violeta", "tech": "Interior_Pared_Fria", "arcade": "Interior_Pared_Violeta",
                       "clinica": "Interior_Pared_Clara", "optica": "Interior_Pared_Clara"}.get(kind, "Interior_Pared"),
                      "Interior_Suelo")
        if len(segs) == 1:
            shop_contents(l, kind, -inner / 2 + 0.02, inner / 2 - 0.02, D, hroom, name)
        else:
            # Corner shop: furniture only in its widest deep part. The random choices continue as if
            # the room were whole, so the rest of the map is dressed exactly as before.
            global interior, people, glass_acc
            keep = (interior, people, glass_acc)
            state = RNG.getstate()
            interior, people, glass_acc = Acc(), Acc(), Acc()
            shop_contents(l, kind, -inner / 2 + 0.02, inner / 2 - 0.02, D, hroom, name)
            after = RNG.getstate()
            interior, people, glass_acc = keep
            RNG.setstate(state)
            deep = [g for g in segs if g[2] >= 1.0]
            if deep:
                ga, gb, gd = max(deep, key=lambda g: g[1] - g[0])
                if gb - ga >= 1.2:
                    shop_contents(l, kind, ga + 0.07, gb - 0.07, gd, hroom, name)
            RNG.setstate(after)''')

# lobby clerks where they fit (the hotel's stood in the 20 cm between desk and key cabinet,
# the cinema's inside the candy counter)
rep('''person2(people, Vector((3.3, 32.0, 0)), Vector((1, 0, 0)), "Terciopelo")''',
    '''person2(people, Vector((3.75, 29.0, 0)), Vector((1, 0, 0)), "Terciopelo")
COLLIDE.append((3.45, 28.7, 4.05, 29.3, 1.8))''')
rep('''person2(people, Vector((92.0, 32.0, 0)), Vector((-1, 0, 0)), "Ropa_1")''',
    '''person2(people, Vector((91.85, 28.85, 0)), Vector((-1, 0, 0)), "Ropa_1")
COLLIDE.append((91.55, 28.55, 92.15, 29.15, 1.8))''')
open(p, "w", encoding="utf-8").write(s)
print("ok")
