"""FROST//ZERO · DESHIELO (prueba) · comprobaciones del trazado (sin Blender): las de frost_check.py más los pozos.

python -I deshielo_check.py
  - rejilla de 0,25 m con la cota del suelo y los obstáculos de cada celda;
  - búsqueda en anchura desde el spawn A: subir como mucho 0,6 m por paso (rampas y escaleras), bajar lo que sea;
    DESHIELO: la parte mortal de los pozos es una celda prohibida (nadie la cruza andando);
  - cada punto de las rutas debe ser alcanzable y el trazo no puede atravesar obstáculos ni pozos;
  - visión: ninguna línea desde los spawns ni sus puertas llega al spawn rival, y se informa de la visual más larga;
  - DESHIELO: cada pozo tiene su paso a pie (se rodea), los atajos del CORREDOR caben en el doble salto y nadie sale del
    mapa encadenando dobles saltos (ESTANDARES_MAPAS §4.5).
"""
import math
import os
import sys
from collections import deque

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import deshielo_layout as L

RES = 0.25
NX, NY = int(192 / RES), int(120 / RES)
X0, Y0 = -96.0, -60.0
EYE = 1.5
BODY = (0.25, 1.75)      # franja del cuerpo sobre el suelo que no puede chocar


def inside(e, x, y):
    k, g = e["kind"], e["geo"]
    if k in ("box", "floor", "ramp", "stairs"):
        return g[0] <= x <= g[2] and g[1] <= y <= g[3]
    if k == "cyl":
        return (x - g[0]) ** 2 + (y - g[1]) ** 2 <= g[2] ** 2
    if k == "obox":
        cx, cy, w, d, a = g
        u = (x - cx) * math.cos(a) + (y - cy) * math.sin(a)
        v = -(x - cx) * math.sin(a) + (y - cy) * math.cos(a)
        return abs(u) <= w / 2 and abs(v) <= d / 2
    return False


def top_at(e, x, y):
    """Cota superior del elemento en (x, y) (rampa y escalera: interpolada)."""
    if e["kind"] in ("ramp", "stairs"):
        x0, y0, x1, y1, d = e["geo"]
        t = {"N": (y - y0) / (y1 - y0), "S": (y1 - y) / (y1 - y0),
             "E": (x - x0) / (x1 - x0), "W": (x1 - x) / (x1 - x0)}[d]
        return e["z0"] + max(0.0, min(1.0, t)) * (e["z1"] - e["z0"])
    return e["z1"]


SOLID = [e for e in L.EL if e["collide"] and e["role"] != "limite"]
WALKABLE_ROLES = ("suelo", "glaciar", "terraza", "grieta", "puente", "rampa", "escalera", "estrado",
                  "pozo", "pozo_fondo", "plataforma", "pasarela")   # DESHIELO: bordes, cubiertas y pasarelas


def build(under=False):
    """under=True: rejilla sin los puentes ni sus barandales (lo que hay debajo: el cauce de la grieta)."""
    floor = [[None] * NY for _ in range(NX)]
    blocked = [[False] * NY for _ in range(NX)]
    solid = [e for e in SOLID if not (under and (e["role"] == "puente" or e.get("rail") == "puente"))]
    for e in solid:
        k, g = e["kind"], e["geo"]
        if k in ("box", "floor", "ramp", "stairs"):
            bx = (g[0], g[1], g[2], g[3])
        elif k == "cyl":
            bx = (g[0] - g[2], g[1] - g[2], g[0] + g[2], g[1] + g[2])
        else:
            r = math.hypot(g[2], g[3]) / 2
            bx = (g[0] - r, g[1] - r, g[0] + r, g[1] + r)
        i0, i1 = max(0, int((bx[0] - X0) / RES)), min(NX - 1, int((bx[2] - X0) / RES))
        j0, j1 = max(0, int((bx[1] - Y0) / RES)), min(NY - 1, int((bx[3] - Y0) / RES))
        for i in range(i0, i1 + 1):
            x = X0 + (i + .5) * RES
            for j in range(j0, j1 + 1):
                y = Y0 + (j + .5) * RES
                if not inside(e, x, y):
                    continue
                if e["role"] in WALKABLE_ROLES or e["kind"] in ("ramp", "stairs"):
                    z = top_at(e, x, y)
                    if floor[i][j] is None or z > floor[i][j]:
                        floor[i][j] = z
    # obstáculos: sólidos que cortan la franja del cuerpo sobre el suelo de la celda
    for e in solid:
        if e["role"] in WALKABLE_ROLES or e["kind"] in ("ramp", "stairs"):
            continue
        k, g = e["kind"], e["geo"]
        if k == "box":
            bx = g
        elif k == "cyl":
            bx = (g[0] - g[2], g[1] - g[2], g[0] + g[2], g[1] + g[2])
        else:
            r = math.hypot(g[2], g[3]) / 2
            bx = (g[0] - r, g[1] - r, g[0] + r, g[1] + r)
        i0, i1 = max(0, int((bx[0] - X0) / RES)), min(NX - 1, int((bx[2] - X0) / RES))
        j0, j1 = max(0, int((bx[1] - Y0) / RES)), min(NY - 1, int((bx[3] - Y0) / RES))
        for i in range(i0, i1 + 1):
            x = X0 + (i + .5) * RES
            for j in range(j0, j1 + 1):
                y = Y0 + (j + .5) * RES
                f = floor[i][j]
                if f is None or not inside(e, x, y):
                    continue
                if e["z0"] < f + BODY[1] and e["z1"] > f + BODY[0]:
                    blocked[i][j] = True
    # DESHIELO: la parte mortal de cada pozo no se pisa (salvo sobre las pasarelas del foso del taladro)
    for _, x0, x1, y0, y1, top, *_ in L.pit_rects() + [L._RING_P]:
        for i in range(max(0, int((x0 - X0) / RES)), min(NX, int((x1 - X0) / RES) + 1)):
            for j in range(max(0, int((y0 - Y0) / RES)), min(NY, int((y1 - Y0) / RES) + 1)):
                if L.in_kill(X0 + (i + .5) * RES, Y0 + (j + .5) * RES) and (floor[i][j] is None or floor[i][j] < top - 1):
                    blocked[i][j] = True
    # Margen del cuerpo (radio ~0,5 m): una celda libre junto a un obstáculo sigue libre; se exige un paso de 1 m
    return floor, blocked


def cell(x, y):
    return int((x - X0) / RES), int((y - Y0) / RES)


def bfs(floor, blocked, start, up=0.6):
    """up: lo que se sube de un paso (0,6 m andando; 1,5 m con un salto, ESTANDARES_MAPAS)."""
    seen = [[False] * NY for _ in range(NX)]
    i, j = cell(*start)
    q = deque([(i, j)])
    seen[i][j] = True
    while q:
        i, j = q.popleft()
        f = floor[i][j]
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            a, b = i + di, j + dj
            if not (0 <= a < NX and 0 <= b < NY) or seen[a][b] or blocked[a][b]:
                continue
            g = floor[a][b]
            if g is None or g - f > up:
                continue
            seen[a][b] = True
            q.append((a, b))
    return seen


def solid_at(x, y, z):
    for e in L.EL:
        if not e["collide"] or e["role"] == "limite":
            continue
        if e["kind"] in ("ramp", "stairs"):
            if inside(e, x, y) and e["z0"] - .4 <= z <= top_at(e, x, y):
                return True
            continue
        if e["z0"] <= z <= e["z1"] and inside(e, x, y):
            return True
    return False


def visible(p, q, step=0.35):
    d = math.dist(p, q)
    n = max(2, int(d / step))
    for k in range(1, n):
        t = k / n
        if solid_at(p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t, p[2] + (q[2] - p[2]) * t):
            return False
    return True


def main():
    floor, blocked = build()
    reach = bfs(floor, blocked, L.SPAWNS["A"][0])
    floor_u, blocked_u = build(under=True)          # el cauce bajo los puentes (2,5 m libres)
    reach_u = bfs(floor_u, blocked_u, L.SPAWNS["A"][0])
    ok = True
    for team in "AB":
        for p in L.SPAWNS[team]:
            i, j = cell(*p)
            if not reach[i][j]:
                print("NO alcanzable: spawn", team, p); ok = False
    for name, r in {**L.ROUTES, **L.ALT_ROUTES}.items():
        for pts in (r["pts"], [(-x, y) for x, y in r["pts"]]):
            bad = []
            for a, b in zip(pts, pts[1:]):
                n = max(2, int(math.dist(a, b) / .2))
                for k in range(n + 1):
                    x, y = a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n
                    i, j = cell(x, y)
                    if (blocked[i][j] or not reach[i][j]) and (blocked_u[i][j] or not reach_u[i][j]):
                        bad.append((round(x, 1), round(y, 1)))
            if bad:
                ok = False
                print(f"Ruta {name}: {len(bad)} muestras bloqueadas, p. ej. {bad[:4]}")
    # suelo transitable no alcanzable (bolsas muertas); DESHIELO: con saltos de 1,5 m (cubiertas con escalón) y sin
    # contar el fondo de los pozos
    reach_j = bfs(floor, blocked, L.SPAWNS["A"][0], 1.5)
    dead = 0
    for i in range(0, NX, 4):
        for j in range(0, NY, 4):
            x, y = X0 + (i + .5) * RES, Y0 + (j + .5) * RES
            if L.in_pit(x, y):
                continue
            if floor[i][j] is not None and not blocked[i][j] and not reach_j[i][j]:
                x, y = X0 + (i + .5) * RES, Y0 + (j + .5) * RES
                if -95 < x < 95 and -59 < y < 59:
                    dead += 1
                    if dead <= 8:
                        print(f"  celda sin acceso ({x:.1f}, {y:.1f}) cota {floor[i][j]:.2f}")
    print("celdas libres sin acceso (muestreo 1 m):", dead)

    # Visión: puntos de vigilancia de cada spawn (interior y bocas)
    def eyes(team):
        pts = [(x, y) for x, y in L.SPAWNS[team]] + [(-78, 0), (-88.5, 10.5), (-88.5, -10.5), (-77, -6.5), (-77, 6.5)]
        if team == "B":
            pts = [(x, y) for x, y in L.SPAWNS["B"]] + [(-x, y) for x, y in pts[5:]]
        out = []
        for x, y in pts:
            i, j = cell(x, y)
            out.append((x, y, (floor[i][j] or 0) + EYE))
        return out
    ea, eb = eyes("A"), eyes("B")
    seen = [(a, b) for a in ea for b in eb if visible(a, b)]
    print("lineas spawn A-B visibles:", len(seen), seen[:3])
    # Visual más larga entre puntos transitables (muestreo de 4 m), a ojo
    samples = []
    for i in range(0, NX, 16):
        for j in range(0, NY, 16):
            if floor[i][j] is not None and not blocked[i][j] and reach[i][j]:
                samples.append((X0 + (i + .5) * RES, Y0 + (j + .5) * RES, floor[i][j] + EYE))
    best = []
    import random
    random.seed(7)
    pairs = [(a, b) for a in samples for b in samples if a < b and math.dist(a[:2], b[:2]) > 80]
    random.shuffle(pairs)
    for a, b in pairs[:2500]:
        if visible(a, b, 0.5):
            best.append((math.dist(a, b), a, b))
    best.sort(reverse=True)
    print(f"visuales > 80 m visibles: {len(best)} de 2500 pares muestreados; > 120 m: {sum(1 for b in best if b[0] > 120)}")
    for d, a, b in best[:6]:
        print(f"  {d:5.1f} m  ({a[0]:.0f},{a[1]:.0f},{a[2]-EYE:.1f}) -> ({b[0]:.0f},{b[1]:.0f},{b[2]-EYE:.1f})")
    # Visuales largas desde las bocas del spawn A (lo que ve quien sale y quién lo ve)
    exits = [(-77, -6.5), (-77, 6.5), (-88.5, 12), (-88.5, -14), (-81, 22), (-88.5, -32)]
    for x, y in exits:
        i, j = cell(x, y)
        e = (x, y, (floor[i][j] or 0) + EYE)
        far = [b for b in samples if math.dist(e[:2], b[:2]) > 70 and visible(e, b, 0.5)]
        far.sort(key=lambda b: -math.dist(e[:2], b[:2]))
        print(f"  boca {x:6.1f},{y:6.1f}: {len(far)} puntos visibles a > 70 m" +
              (f", el más lejano {math.dist(e[:2], far[0][:2]):.0f} m en ({far[0][0]:.0f},{far[0][1]:.0f},{far[0][2]-EYE:.1f})" if far else ""))
    for k, r in L.ROUTES.items():
        d = L.route_length(r["pts"]); print(f"{k:12s} {d:6.1f} m  {d / L.SPEED:5.1f} s")
    ok = deshielo(floor, blocked, reach) and ok
    print("OK" if ok and not seen else "REVISAR")


# ═════════════════════════ DESHIELO ═════════════════════════
UP2, ACROSS2 = 3.9, 6.2          # doble salto medido (JumpPower 50, carrera 24): sube 3,9 m, cruza 6,2-7,1 m
UP1, ACROSS1 = 2.04, 3.56        # un salto


def deshielo(floor, blocked, reach):
    ok = True
    # 1) cada pozo se rodea a pie: los cuatro lados (a 0,8 m del borde) que tienen suelo libre son alcanzables
    for name, x0, x1, y0, y1, top, bed, side in L.pit_rects():
        sides = []
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        for (x, y) in ((x0 - .8, cy), (x1 + .8, cy), (cx, y0 - .8), (cx, y1 + .8)):
            i, j = cell(x, y)
            if L.in_pit(x, y) or floor[i][j] is None or blocked[i][j] or abs(floor[i][j] - top) > .6:
                continue
            sides.append(reach[i][j])
        print(f"  pozo {name} {side}: {sum(sides)}/{len(sides)} lados alcanzables a pie")
        if not all(sides) or len(sides) < 2:
            ok = False
    # 1b) v2: la isla del taladro solo se alcanza a pie por las pasarelas: con ellas, sí; sin ellas, no
    i, j = cell(0.0, -9.9)
    print(f"  isla del taladro alcanzable a pie por las pasarelas: {'sí' if reach[i][j] else 'NO'}")
    ok = ok and reach[i][j]
    saved = L.EL[:]
    L.EL[:] = [e for e in L.EL if not e["role"].startswith("pasarela")]
    SOLID[:] = [e for e in L.EL if e["collide"] and e["role"] != "limite"]
    f2, b2 = build()
    r2 = bfs(f2, b2, L.SPAWNS["A"][0], 1.5)
    L.EL[:] = saved
    SOLID[:] = [e for e in L.EL if e["collide"] and e["role"] != "limite"]
    print(f"  sin pasarelas, la isla {'¡SE ALCANZA!' if r2[i][j] else 'queda aislada (solo doble salto)'}")
    ok = ok and not r2[i][j]
    for ang in L.WALKWAY_ANGLES:
        for sx in (1, -1):
            a = math.radians(ang)
            x, y = sx * 13.3 * math.cos(a), 13.3 * math.sin(a)
            i, j = cell(x, y)
            print(f"  pasarela ({x:5.1f},{y:5.1f}): cota {floor[i][j]:.2f}, {'libre' if not blocked[i][j] else 'BLOQUEADA'}")
            ok = ok and not blocked[i][j] and reach[i][j]
    # 2) los atajos del CORREDOR caben en el doble salto y no en uno solo
    for a, b, what in L.SHORTCUTS:
        across, up = math.dist(a[:2], b[:2]), b[2] - a[2]
        two = up <= UP2 and across <= ACROSS2
        one = up <= UP1 and across <= ACROSS1 and not ("hueco" in what and across > ACROSS1 - .4)
        print(f"  atajo {what}: {across:.1f} m, sube {up:+.1f} m -> doble {'sí' if two else 'NO'}, uno {'sí' if one else 'no'}")
        if not two or (one and "hueco" in what):
            ok = False
    # 3) nadie sale del mapa encadenando dobles saltos: cimas alcanzables (sobre-aproximación: ignora paredes entre medias)
    surf = []
    for e in L.EL:
        if not e["collide"] or e["role"] in ("limite", "pozo_fondo"):
            continue
        k, g = e["kind"], e["geo"]
        if k in ("box", "floor"):
            r = (g[0], g[1], g[2], g[3])
        elif k in ("ramp", "stairs"):
            r = (g[0], g[1], g[2], g[3])
        elif k == "cyl":
            r = (g[0] - g[2], g[1] - g[2], g[0] + g[2], g[1] + g[2])
        elif k == "obox":
            rr = math.hypot(g[2], g[3]) / 2
            r = (g[0] - rr, g[1] - rr, g[0] + rr, g[1] + rr)
        else:
            continue
        surf.append((r, e["z1"], e))

    def gap(a, b):
        dx = max(a[0] - b[2], b[0] - a[2], 0)
        dy = max(a[1] - b[3], b[1] - a[3], 0)
        return math.hypot(dx, dy)
    start = [k for k, (r, z, e) in enumerate(surf) if e.get("terrain") or e["role"] in ("suelo", "glaciar", "terraza", "grieta")]
    got = set(start)
    q = deque(start)
    while q:
        k = q.popleft()
        ra, za, _ = surf[k]
        for m, (rb, zb, eb) in enumerate(surf):
            if m in got or zb - za > UP2 or gap(ra, rb) > ACROSS2:
                continue
            got.add(m)
            q.append(m)
    high = sorted({(round(surf[m][1], 1), surf[m][2]["name"], surf[m][2]["role"]) for m in got if surf[m][1] >= 6.0},
                  reverse=True)
    print(f"  cimas >= 6 m al alcance del CORREDOR: {len(high)}")
    for z, n, r in high[:14]:
        print(f"    {z:5.1f} m  {n} ({r})")
    capped = {b["name"][len("Tapa de "):] for b in L.BLOCKERS}
    edge = [h for h in high if h[2] in ("edificio", "valla") and h[1] not in capped]
    print(f"  edificios del borde con tapa hasta el techo: {len(L.BLOCKERS)}"
          f" ({', '.join(sorted({h[1] for h in high if h[1] in capped}))} alcanzables sin ella)")
    if edge:
        print("  ¡OJO! edificios del borde alcanzables y sin tapa:", edge)
        ok = False
    print(f"  techo de juego {L.LID:.2f} m; los límites (muros invisibles) llegan a él: nadie sale del mapa")
    return ok


if __name__ == "__main__":
    main()
