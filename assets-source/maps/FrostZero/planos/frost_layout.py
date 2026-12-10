"""FROST//ZERO · descripción métrica única del mapa (planos, Blender y datos de Roblox).

v3 (2026-12-08): las dos mitades conectadas, como en El Aliviadero.
  - Simetría ESPECULAR oeste/este (x -> -x), no giro de 180°: spawn A en el hangar oeste, B en el este.
  - Tres carriles que cruzan el mapa entero y unen las mitades:
      norte  · MESETA GLACIAR +3,5 m continua, con dos lenguas de deshielo (+1,75 m) que bajan hacia el punto;
      centro · patios a 0 m con HAB-3 / HAB-7 y el radomo, hasta la plataforma de perforación;
      sur    · GRIETA −3 m continua de hangar a hangar, con dos brazos que suben al punto (como el canal de
               El Aliviadero) y una orilla sur (muelle) que se cruza por los puentes de hielo.
  - Contornos orgánicos: la meseta, las lenguas y la grieta son polígonos suavizados (Chaikin) con tramos rectos
    solo donde apoyan rampas, escaleras y puentes. La colisión se genera aquí mismo (franjas de 1 m + losas
    giradas a lo largo de cada borde), así que planos, Blender y Roblox usan la misma forma.
  - El aspecto de cada mitad es distinto (Blender: frost_hq.py elige variantes por lado); la colisión es simétrica.

Huella y escala heredadas EXACTAMENTE de El Aliviadero (ElAliviaderoData.luau):
  192 x 120 m  ·  1 stud = 0.28 m  ->  685.714 x 428.571 studs  ·  techo de juego 64 studs (17.92 m)
  captura r = 9 m, h = 4 m en el centro  ·  velocidad de prueba 22 studs/s
Origen en el centro del punto, X este, Y norte, Z arriba, metros. Lo que se define con mirror=True se copia
reflejado (x, y) -> (-x, y) para el equipo B; {s} se sustituye por A o B.
"""
import math

LENGTH, WIDTH = 192, 120
STUD = 1 / 0.28
SPEED = 22 * 0.28          # m/s (22 studs/s, igual que la prueba de El Aliviadero)
LID = 64 * 0.28            # 17.92 m
BASE = -3.4                # fondo de las losas de terreno
LEVELS = {"grieta": -3.0, "suelo": 0.0, "estrado": 0.5, "terraza": 1.75, "glaciar": 3.5}
CAPTURE = dict(center=(0.0, 0.0), radius=9.0, height=4.0)
SPAWNS = {
    "A": [(-87.0, 0.0), (-89.5, -3.5), (-89.5, 3.5), (-85.0, -5.5), (-85.0, 5.5)],
}
SPAWNS["B"] = [(-x, y) for x, y in SPAWNS["A"]]
SPAWN_FACING = {"A": (1.0, 0.0), "B": (-1.0, 0.0)}   # hacia la puerta este del hangar (oeste en B)
SYMMETRY = "mirror"        # x -> -x

EL = []  # elementos


def _sub(v, side):
    return v.replace("{s}", side) if isinstance(v, str) else v


def mir_geo(kind, g):
    """Reflejo en el eje norte-sur (x -> -x)."""
    if kind in ("box", "floor", "ramp", "stairs"):
        x0, y0, x1, y1 = g[:4]
        rest = list(g[4:])
        if kind in ("ramp", "stairs"):
            rest[0] = {"E": "W", "W": "E", "N": "N", "S": "S"}[rest[0]]
        return (-x1, y0, -x0, y1, *rest)
    if kind == "cyl":
        cx, cy, r = g
        return (-cx, cy, r)
    if kind == "obox":
        cx, cy, w, d, a = g
        return (-cx, cy, w, d, math.pi - a)
    if kind == "torus":
        cx, cy, R, r = g
        return (-cx, cy, R, r)
    raise ValueError(kind)


def el(kind, role, geo, z0, z1, name, zone, mirror=True, collide=True, **kw):
    """kind: box (x0,y0,x1,y1) · floor (igual, suelo transitable) · cyl (cx,cy,r) · obox (cx,cy,ancho,fondo,ángulo)
    · ramp/stairs (x0,y0,x1,y1,dirección de subida N/S/E/W) con z0 = cota baja y z1 = cota alta · torus (cx,cy,R,r) a z0."""
    d = dict(kind=kind, role=role, geo=tuple(geo), z0=z0, z1=z1, name=_sub(name, "A"), zone=_sub(zone, "A"),
             collide=collide, side="A" if mirror else "C", **kw)
    EL.append(d)
    if mirror:
        m = dict(d)
        m.update(geo=mir_geo(kind, tuple(geo)), name=_sub(name, "B"), zone=_sub(zone, "B"), side="B")
        EL.append(m)
    return d


def box(role, x0, y0, x1, y1, z0, z1, name, zone, **kw):
    return el("box", role, (x0, y0, x1, y1), z0, z1, name, zone, **kw)


# ═════════════════════════ polígonos orgánicos ═════════════════════════
def _lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def chaikin(pts, hard, closed, it=3):
    """Suaviza esquinas; los puntos duros (y los tramos entre dos duros) se conservan exactos."""
    for _ in range(it):
        n = len(pts)
        out, oh = [], []
        segs = range(n) if closed else range(n - 1)
        for i in segs:
            a, b = pts[i], pts[(i + 1) % n]
            ha, hb = hard[i], hard[(i + 1) % n]
            q = a if ha else _lerp(a, b, .25)
            r = b if hb else _lerp(a, b, .75)
            for p, h in ((q, ha), (r, hb)):
                if out and math.dist(out[-1], p) < 1e-9:
                    continue
                out.append(p)
                oh.append(h)
        if not closed:
            if math.dist(out[0], pts[0]) > 1e-9:
                out.insert(0, pts[0]); oh.insert(0, hard[0])
            if math.dist(out[-1], pts[-1]) > 1e-9:
                out.append(pts[-1]); oh.append(hard[-1])
        elif math.dist(out[0], out[-1]) < 1e-9:
            out.pop(); oh.pop()
        pts, hard = out, oh
    return pts, hard


def wobble(pts, hard, amp=.35):
    """Irregularidad leve y simétrica (depende de |x| e y); los puntos duros no se mueven."""
    out = []
    for (x, y), h in zip(pts, hard):
        if h:
            out.append((x, y)); continue
        ax = abs(x)
        k = min(1.0, ax / 2.0)
        dx = amp * k * math.sin(.83 * ax + 1.37 * y + .4) * (1 if x >= 0 else -1)
        dy = amp * math.sin(1.11 * ax - .71 * y + 1.9) * .8
        out.append((x + dx, y + dy))
    return out


def mirror_closed(west, south_west=None):
    """west: lista de (x, y, duro) de oeste a x = 0 (borde norte si hay south_west). Devuelve el polígono entero."""
    if south_west is None:
        east = [(-x, y, h) for x, y, h in reversed(west[:-1])]
        return west + east
    north = west + [(-x, y, h) for x, y, h in reversed(west[:-1])]
    south = [(-x, y, h) for x, y, h in south_west[1:]] + list(reversed(south_west[1:-1]))
    return north + south


def poly_pts(spec, closed=True, it=3, amp=.35):
    pts = [(x, y) for x, y, _ in spec]
    hard = [h for _, _, h in spec]
    pts, hard = chaikin(pts, hard, closed, it)
    return wobble(pts, hard, amp), hard


def simplify(pts, tol=.06, closed=True):
    """Douglas-Peucker (para la colisión: menos losas, misma forma)."""
    def dp(seq):
        if len(seq) < 3:
            return seq
        a, b = seq[0], seq[-1]
        L_ = math.dist(a, b) or 1e-9
        best, k = 0, 0
        for i in range(1, len(seq) - 1):
            p = seq[i]
            d = abs((b[0] - a[0]) * (a[1] - p[1]) - (a[0] - p[0]) * (b[1] - a[1])) / L_
            if d > best:
                best, k = d, i
        if best <= tol:
            return [a, b]
        return dp(seq[:k + 1])[:-1] + dp(seq[k:])
    if closed:
        i = max(range(len(pts)), key=lambda j: math.dist(pts[0], pts[j]))
        return dp(pts[:i + 1])[:-1] + dp(pts[i:] + [pts[0]])[:-1]
    return dp(pts)


def in_poly(p, poly):
    x, y = p
    c = False
    n = len(poly)
    for i in range(n):
        (x0, y0), (x1, y1) = poly[i], poly[(i + 1) % n]
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            c = not c
    return c


def spans(poly, x):
    """Tramos de y dentro del polígono sobre la vertical x."""
    ys = []
    n = len(poly)
    for i in range(n):
        (x0, y0), (x1, y1) = poly[i], poly[(i + 1) % n]
        if (x0 <= x < x1) or (x1 <= x < x0):
            ys.append(y0 + (x - x0) * (y1 - y0) / (x1 - x0))
    ys.sort()
    return [(ys[i], ys[i + 1]) for i in range(0, len(ys) - 1, 2)]


def _isect(a, b):
    out = []
    for (a0, a1) in a:
        for (b0, b1) in b:
            lo, hi = max(a0, b0), min(a1, b1)
            if hi - lo > 1e-6:
                out.append((lo, hi))
    return out


def _union(a, b):
    s = sorted(a + b)
    out = []
    for lo, hi in s:
        if out and lo <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], hi))
        else:
            out.append((lo, hi))
    return out


def area(poly):
    return .5 * sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly)))


# ─── Grieta Tundra: un solo cauce de hangar a hangar, dos brazos que suben al punto ───
H, s_ = True, False
TRENCH_N = [  # borde norte, de oeste a x = 0 (incluye el brazo central)
    (-92, -19, H), (-85, -19, H), (-85, -30, H), (-82, -35, s_), (-76, -38, s_), (-68, -39.5, s_), (-61, -38.6, s_),
    (-57, -38, H), (-49, -38, H), (-44, -39.5, s_), (-38.5, -40.5, s_), (-35, -40.5, H), (-29, -40.5, H),
    (-24, -41, s_), (-19.5, -39.5, s_), (-17, -36, H), (-17, -16, H), (-10, -16, H), (-10, -33, H), (-8.5, -37.5, s_),
    (-5, -39.5, s_), (0, -40, s_)]
TRENCH_S = [  # borde sur, de oeste a x = 0
    (-92, -19, H), (-92, -30, H), (-91, -38, s_), (-86, -44, s_), (-78, -48, s_), (-70, -50, s_), (-62, -48.5, s_),
    (-54, -47.5, s_), (-46, -49, s_), (-40, -50.5, s_), (-35, -49, H), (-29, -49, H), (-22, -51, s_), (-14, -50.5, s_),
    (-6, -52.5, s_), (0, -53, s_)]
_tr = mirror_closed(TRENCH_N, TRENCH_S)
TRENCH, TRENCH_HARD = poly_pts(_tr)

# ─── Meseta glaciar +3,5 m: todo el norte, borde sur orgánico ───
GLACIER_EDGE_W = [
    (-95, 21, H), (-86, 21, H), (-76, 21, H), (-71, 23, s_), (-64, 22, s_), (-58, 25, s_), (-53, 26, H), (-44, 26, H),
    (-39, 25, s_), (-31, 26.5, s_), (-27, 27, H), (-10, 27, H), (-6, 31, s_), (-2, 33.5, s_), (0, 34, s_)]
_edge = GLACIER_EDGE_W + [(-x, y, h) for x, y, h in reversed(GLACIER_EDGE_W[:-1])]
GLACIER_EDGE, GLACIER_EDGE_HARD = poly_pts(_edge, closed=False)
GLACIER = GLACIER_EDGE + [(95, 59), (-95, 59)]

# ─── Lenguas de deshielo +1,75 m (una por lado): bajan del glaciar hacia el punto ───
TONGUE_W = [(-22, 14, H), (-14, 14, H), (-12.5, 18, s_), (-11, 22.5, s_), (-10.5, 27, H), (-10.5, 30.5, H),
            (-25.5, 30.5, H), (-25.5, 27, H), (-25, 22, s_), (-24, 17.5, s_)]
TONGUE_A, _ = poly_pts(TONGUE_W)
TONGUE_B = [(-x, y) for x, y in reversed(TONGUE_A)]

REGIONS = [  # (rol, cota, polígono, nombre, zona)
    ("grieta", -3.0, TRENCH, "Grieta Tundra", "grieta"),
    ("glaciar", 3.5, GLACIER, "Meseta glaciar", "glaciar"),
    ("terraza", 1.75, TONGUE_A, "Lengua de deshielo A", "terrazas_A"),
    ("terraza", 1.75, TONGUE_B, "Lengua de deshielo B", "terrazas_B"),
]


def level_at(x, y):
    """Cota del terreno (sin rampas ni objetos)."""
    if in_poly((x, y), TRENCH):
        return -3.0
    if in_poly((x, y), TONGUE_A) or in_poly((x, y), TONGUE_B):
        if not in_poly((x, y), GLACIER):
            return 1.75
    if in_poly((x, y), GLACIER):
        return 3.5
    return 0.0


def zone_at(x, y):
    ax = abs(x)
    s = "A" if x < 0 else "B"
    if ax > 79 and -10 < y < 10:
        return "spawn_" + s
    if y > 20:
        return "glaciar_" + s if ax > 10 else "glaciar"
    if y < -36:
        return ("grieta_" + s) if ax > 6 else "grieta"
    if ax < 18 and -18 < y < 18:
        return "centro"
    return "patio_" + s


# ─── colisión del terreno: franjas (por dentro) y losas giradas sobre cada borde ───
# Se calcula la mitad oeste y se refleja: la colisión queda exactamente simétrica.
EDGE_T = 1.2
STRIP_TOL = .6


def _terrain(kind, role, geo, z0, z1, name, zone):
    d = dict(kind=kind, role=role, geo=tuple(geo), z0=z0, z1=z1, name=name, zone=zone, collide=True, side="C",
             terrain=True)
    EL.append(d)
    m = dict(d)
    m["geo"] = mir_geo(kind, tuple(geo))
    EL.append(m)


def west_chains(poly):
    """Tramos del contorno cerrado con x <= 0 (con el punto de corte en el eje)."""
    n = len(poly)
    start = next((i for i in range(n) if poly[i][0] > 1e-9), None)
    if start is None:
        return [poly + [poly[0]]]
    chains, cur = [], None
    for k in range(n):
        a, b = poly[(start + k) % n], poly[(start + k + 1) % n]
        aw, bw = a[0] <= 0, b[0] <= 0
        if aw and bw:
            cur.append(b)
        elif aw != bw:
            t = a[0] / (a[0] - b[0])
            p = (0.0, a[1] + t * (b[1] - a[1]))
            if aw:
                cur.append(p)
                chains.append(cur)
                cur = None
            else:
                cur = [p, b]
    return chains


def _edge_slabs(poly, z0, z1, role, name, zone, solid_inside, skip=None):
    ccw = area(poly) > 0
    for chain in west_chains(poly):
        closed = math.dist(chain[0], chain[-1]) < 1e-9
        simple = simplify(chain[:-1], .1, True) + [chain[0]] if closed else simplify(chain, .1, False)
        for a, b in zip(simple, simple[1:]):
            L_ = math.dist(a, b)
            if L_ < 1e-3:
                continue
            mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            if skip and skip(mid, a, b):
                continue
            dx, dy = (b[0] - a[0]) / L_, (b[1] - a[1]) / L_
            inward = (-dy, dx) if ccw else (dy, -dx)
            nrm = inward if solid_inside else (-inward[0], -inward[1])
            c = (mid[0] + nrm[0] * EDGE_T / 2, mid[1] + nrm[1] * EDGE_T / 2)
            _terrain("obox", role, (c[0], c[1], L_ + .12, EDGE_T, math.atan2(dy, dx)), z0, z1, name, zone)


def _strips(columns, z0, z1, role, name, zone):
    """columns: [(x0, x1, [(lo, hi), ...])] de oeste a este; junta columnas vecinas si pierden <= STRIP_TOL."""
    def flush(run):
        if not run:
            return
        x0, x1, st = run
        for (minlo, maxlo, minhi, maxhi) in st:
            if minhi - maxlo > .05:
                _terrain("floor", role, (x0, maxlo, x1, minhi), z0, z1, name, zone)
    run = None
    for x0, x1, iv in columns:
        if run and len(run[2]) == len(iv) and all(
                max(r[1], lo) - min(r[0], lo) <= STRIP_TOL and max(r[3], hi) - min(r[2], hi) <= STRIP_TOL
                and min(r[2], hi) - max(r[1], lo) > .5 for r, (lo, hi) in zip(run[2], iv)):
            run = (run[0], x1, [(min(r[0], lo), max(r[1], lo), min(r[2], hi), max(r[3], hi))
                                for r, (lo, hi) in zip(run[2], iv)])
            continue
        flush(run)
        run = (x0, x1, [(lo, lo, hi, hi) for lo, hi in iv])
    flush(run)


def _terrain_collision():
    # losa de fondo (cota de la grieta) bajo todo el mapa
    _terrain("floor", "grieta", (-95, -59, 0, 59), BASE, -3.0, "Fondo de la grieta", "grieta")
    ty0 = min(p[1] for p in TRENCH) - .5
    ty1 = max(p[1] for p in TRENCH) + .5
    # suelo a 0 m: fuera de la franja de la grieta en losas grandes; dentro, franjas que no pisan el cauce
    _terrain("floor", "suelo", (-95, ty1, 0, 59), -3.0, 0, "Hielo compactado", "suelo")
    _terrain("floor", "suelo", (-95, -59, 0, ty0), -3.0, 0, "Hielo compactado", "suelo")
    cols = []
    for k in range(-95, 0):
        x0, x1 = float(k), float(k + 1)
        hole = []
        for xs in (x0 + .02, x0 + .5, x1 - .02):
            hole = _union(hole, spans(TRENCH, xs))
        iv, y = [], ty0
        for lo, hi in hole + [(ty1, ty1)]:
            if min(lo, ty1) - max(y, ty0) > .05:
                iv.append((max(y, ty0), min(lo, ty1)))
            y = hi
        cols.append((x0, x1, iv))
    _strips(cols, -3.0, 0, "suelo", "Hielo compactado", "suelo")
    _edge_slabs(TRENCH, -3.0, 0, "suelo", "Borde de la grieta", "grieta", solid_inside=False)
    # meseta y lengua oeste (la este es su reflejo): franjas por dentro + losas en el borde
    for role, z, poly, name, zone in REGIONS[1:3]:
        xs_ = [p[0] for p in poly]
        cols = []
        for k in range(math.floor(min(xs_)), min(0, math.ceil(max(xs_)))):
            x0, x1 = float(k), float(k + 1)
            sp = None
            for xs in (x0 + .02, x0 + .5, x1 - .02):
                s2 = spans(poly, xs)
                sp = s2 if sp is None else _isect(sp, s2)
            cols.append((x0, x1, sp))
        _strips(cols, 0, z, role, name, zone)
        if role == "terraza":
            skip = lambda m, a, b: in_poly(m, GLACIER) and in_poly(a, GLACIER) and in_poly(b, GLACIER)
        else:
            skip = lambda m, a, b: abs(m[1]) > 58.9 or abs(m[0]) > 94.9
        _edge_slabs(poly, 0, z, role, name, zone, solid_inside=True, skip=skip)


_terrain_collision()

# ───────────────────────────── 01 · Límites (aire libre: muros invisibles hasta el techo de juego) ─────────────────────────────
box("limite", -97, -61, -95, 61, -4, LID, "Límite oeste {s}", "limite")
box("limite", -97, -61, 0, -59, -4, LID, "Límite sur {s}", "limite")
box("limite", -97, 59, 0, 61, -4, LID, "Límite norte {s}", "limite")
box("valla", -95, -59, -94.8, 21, 0, 1.6, "Valla de balizas {s}", "perimetro")
box("valla", -95, 21, -94.8, 59, 3.5, 5.1, "Valla de balizas {s}", "perimetro")
box("valla", -95, -59, 0, -58.8, 0, 1.6, "Valla de balizas {s}", "perimetro")
box("valla", -95, 58.8, 0, 59, 3.5, 5.1, "Valla de balizas {s}", "perimetro")

# ───────────────────────────── 02 · Hangar Alfa / Bravo (spawn, único interior con techo) ─────────────────────────────
box("muro", -95, 9, -91, 9.6, 0, 6, "Hangar {s}", "spawn_{s}")
box("muro", -86, 9, -79, 9.6, 0, 6, "Hangar {s}", "spawn_{s}")
box("muro", -91, 9, -86, 9.6, 3.8, 6, "Dintel norte {s}", "spawn_{s}")
box("muro", -95, -9.6, -91, -9, 0, 6, "Hangar {s}", "spawn_{s}")
box("muro", -86, -9.6, -79, -9, 0, 6, "Hangar {s}", "spawn_{s}")
box("muro", -91, -9.6, -86, -9, 3.8, 6, "Dintel sur {s}", "spawn_{s}")
box("muro", -79.6, -9, -79, -2.5, 0, 6, "Hangar {s}", "spawn_{s}")
box("muro", -79.6, 2.5, -79, 9, 0, 6, "Hangar {s}", "spawn_{s}")
box("muro", -79.6, -2.5, -79, 2.5, 3.8, 6, "Dintel este {s}", "spawn_{s}")
box("techo", -95, -9.6, -79, 9.6, 6, 6.6, "Cubierta del hangar {s}", "spawn_{s}")
box("muro", -95, -9, -94.6, 9, 0, 6, "Hangar {s}", "spawn_{s}")
box("deco", -94.6, -6, -94, 6, 0, 3.4, "Armería y taquillas {s}", "spawn_{s}")
box("holo", -93.2, -1.5, -91.6, 1.5, 0, 1.1, "Mesa táctica {s}", "spawn_{s}")
box("muro", -75.6, -5, -74.6, 5, 0, 3.2, "Mampara de despliegue {s}", "patio_{s}")

# ───────────────────────────── 03 · Rampas y escaleras entre cotas ─────────────────────────────
el("ramp", "rampa", (-92, -30, -85, -19, "N"), -3.0, 0, "Rampa de servicio {s}", "grieta_{s}")
el("ramp", "rampa", (-84, 9.5, -78, 21, "N"), 0, 3.5, "Rampa de hielo al glaciar {s}", "patio_{s}")
el("stairs", "escalera", (-50, 20, -46, 26, "N"), 0, 3.5, "Escalera al glaciar {s}", "patio_{s}")
el("stairs", "escalera", (-24, 23.5, -20, 27, "N"), 1.75, 3.5, "Escalera lengua-glaciar {s}", "terrazas_{s}")
el("ramp", "rampa", (-21, 7, -15, 14, "N"), 0, 1.75, "Rampa de la lengua {s}", "centro")
el("stairs", "escalera", (-55, -42.5, -51, -38, "N"), -3.0, 0, "Escalones de hielo {s}", "grieta_{s}")
el("ramp", "rampa", (-17, -25, -10, -16, "N"), -3.0, 0, "Rampa de salida de la grieta {s}", "centro")
el("floor", "puente", (-34, -49.3, -30, -40.2), -0.5, 0.12, "Puente de hielo {s}", "grieta_{s}")

# Barandales: postes hasta el suelo o los peldaños y colisión por tramos (la caja sigue la pendiente por escalones).
def railing(x, y0, y1, f0, f1, name, zone, n=None, h=1.0, kind="acero"):
    """Barandal norte-sur en x, de y0 a y1, con el suelo subiendo de f0 a f1 (m)."""
    n = n or max(1, int(round((y1 - y0) / 1.6)))
    for i in range(n):
        ya, yb = y0 + (y1 - y0) * i / n, y0 + (y1 - y0) * (i + 1) / n
        fa, fb = f0 + (f1 - f0) * i / n, f0 + (f1 - f0) * (i + 1) / n
        box("barandal", x - .05, ya, x + .05, yb, min(fa, fb), max(fa, fb) + h, name, zone, fa=fa, fb=fb, rail=kind,
            first=(i == 0), last=(i == n - 1))


for _xr in (-49.85, -46.15):
    railing(_xr, 20, 26, 0, 3.5, "Barandal de la escalera {s}", "patio_{s}")
for _xr in (-23.85, -20.15):
    railing(_xr, 23.5, 27, 1.75, 3.5, "Barandal de la escalera {s}", "terrazas_{s}")
for _xr in (-33.88, -30.12):   # sobre los postes que dibuja el puente (borde + 0,12 m)
    railing(_xr, -49.0, -40.5, .12, .12, "Barandal del puente {s}", "grieta_{s}", kind="puente")

# ───────────────────────────── 04 · Patio (entre el hangar y el punto) ─────────────────────────────
box("contenedor", -72, -30, -66, -27.6, 0, 2.6, "Contenedor {s}", "patio_{s}", tint=0)
box("contenedor", -72, -27.6, -66, -25.2, 0, 2.6, "Contenedor {s}", "patio_{s}", tint=1)
box("contenedor", -72, -30, -66, -27.6, 2.6, 5.2, "Contenedor {s}", "patio_{s}", tint=2)
el("cyl", "tanque", (-74, -16, 2.2), 0, 6, "Tanque criogénico {s}", "patio_{s}")
box("cob_baja", -72, 4, -68, 5, 0, 1.0, "Barrera {s}", "patio_{s}")
box("cob_baja", -62, -10, -58, -9, 0, 1.0, "Barrera {s}", "patio_{s}")
el("cyl", "hielo", (-77, -23, 1.6), 0, 3.2, "Aguja de hielo {s}", "patio_{s}")
el("cyl", "hielo", (-62, -33, 1.6), 0, 3.4, "Aguja de hielo {s}", "patio_{s}")
el("cyl", "radomo", (-58, -21, 6.5), 0, 10.5, "Radomo {s}", "patio_{s}")
el("obox", "vehiculo", (-46, -24, 3.2, 6.2, 0.3), 0, 2.7, "Oruga de nieve {s}", "patio_{s}")
box("cob_alta", -66, -14, -63.6, -11.6, 0, 2.4, "Caja de muestras {s}", "patio_{s}")
box("cob_alta", -50, -32, -47.6, -29.6, 0, 2.4, "Caja de muestras {s}", "patio_{s}")
box("cob_alta", -52, -6, -49.6, -3.6, 0, 2.4, "Caja de muestras {s}", "patio_{s}")
box("cob_alta", -26, -30, -23.6, -27.6, 0, 2.4, "Caja de muestras {s}", "patio_{s}")
el("cyl", "hielo", (-36, -24, 1.8), 0, 3.4, "Aguja de hielo {s}", "patio_{s}")
el("cyl", "hielo", (-24, -20, 1.3), 0, 2.8, "Aguja de hielo {s}", "patio_{s}")
box("contenedor", -40, -16, -34, -13.6, 0, 2.6, "Contenedor {s}", "patio_{s}", tint=1)
# Módulo habitable HAB-3 (A) / HAB-7 (B): interior para corta distancia, cuatro puertas
box("muro", -44, -8, -43.6, -5, 0, 5.8, "HAB {s}", "patio_{s}")
box("muro", -44, -2, -43.6, 4, 0, 5.8, "HAB {s}", "patio_{s}")
box("muro", -30.4, -8, -30, 0, 0, 5.8, "HAB {s}", "patio_{s}")
box("muro", -30.4, 3, -30, 4, 0, 5.8, "HAB {s}", "patio_{s}")
box("muro", -43.6, 3.6, -39, 4, 0, 5.8, "HAB {s}", "patio_{s}")
box("muro", -36, 3.6, -30.4, 4, 0, 5.8, "HAB {s}", "patio_{s}")
box("muro", -43.6, -8, -38, -7.6, 0, 5.8, "HAB {s}", "patio_{s}")
box("muro", -35, -8, -30.4, -7.6, 0, 5.8, "HAB {s}", "patio_{s}")
box("techo", -44, -8, -30, 4, 5.8, 6.2, "Cubierta HAB {s}", "patio_{s}")
box("cob_baja", -42.5, -7.4, -39.5, -6.4, 0, 1.1, "Literas {s}", "patio_{s}")
box("cob_baja", -34, -7.4, -32, -6.0, 0, 1.0, "Banco de laboratorio {s}", "patio_{s}")
box("cob_baja", -42.5, 1.6, -41.3, 3.4, 0, 1.0, "Consola {s}", "patio_{s}")
box("cob_alta", -26, -12, -23.6, -9.6, 0, 2.4, "Caja de muestras {s}", "patio_{s}")
# Oleoducto: tramo bajo (se salta) y rack elevado (se pasa por debajo; corta visuales hacia el glaciar)
box("cob_baja", -60, 6, -46, 7.2, 0, 1.0, "Oleoducto {s}", "patio_{s}")   # dos tubos de 0,38 m sobre su base
box("tuberia", -66, 13, -36, 15, 4.5, 5.2, "Oleoducto elevado {s}", "patio_{s}")
for _x in (-64, -54, -44):
    box("estructura", _x - .25, 13, _x + .25, 13.4, 0, 4.2, "Soporte del oleoducto {s}", "patio_{s}")
    box("estructura", _x - .25, 14.6, _x + .25, 15, 0, 4.2, "Soporte del oleoducto {s}", "patio_{s}")
    box("estructura", _x - .3, 12.9, _x + .3, 15.1, 4.2, 4.5, "Viga del oleoducto {s}", "patio_{s}")
for _x0, _x1 in ((-66.9, -65.6), (-36.4, -35.1)):
    box("estructura", _x0, 13, _x1, 15, 0, 5.2, "Bajante del oleoducto {s}", "patio_{s}")
box("cob_alta", -28, 8, -24, 12, 0, 2.8, "Generador {s}", "patio_{s}")

# ───────────────────────────── 05 · Grieta Tundra (−3 m, de hangar a hangar) ─────────────────────────────
box("hielo", -74, -46, -72, -44.4, -3.0, -1.8, "Bloque caído {s}", "grieta_{s}")
box("hielo", -64, -45.5, -62, -43.8, -3.0, -1.8, "Bloque caído {s}", "grieta_{s}")
box("hielo", -22, -47, -20, -45.4, -3.0, -1.8, "Bloque caído {s}", "grieta_{s}")
el("cyl", "serac", (-46, -47.5, 1.4), -3.0, 2.0, "Serac de la grieta {s}", "grieta_{s}")
el("cyl", "serac", (-80, -42.5, 1.3), -3.0, 1.6, "Serac de la grieta {s}", "grieta_{s}")
box("hielo", -1.1, -50, 1.1, -43, -3.0, 1.5, "Témpano", "grieta", mirror=False)
box("hielo", -2, -40.8, 2, -38.2, -1.0, 2.2, "Bloque del pretil", "centro", mirror=False)

# ───────────────────────────── 06 · Muelle sur (orilla sur de la grieta: une las dos mitades) ─────────────────────────────
box("edificio", -95, -59, -80, -50, 0, 2.5, "Talud de hielo {s}", "fuera")
box("edificio", -62, -59, -50, -55.5, 0, 7, "Depósito {s}", "fuera")
el("cyl", "tanque", (-42, -55.5, 2.0), 0, 5, "Tanque de combustible {s}", "muelle_{s}")
box("cob_baja", -28, -55, -24, -54, 0, 1.0, "Barrera {s}", "muelle_{s}")
box("contenedor", -70, -55, -64, -52.6, 0, 2.6, "Contenedor {s}", "muelle_{s}", tint=3)
box("cob_alta", -14, -57, -11.6, -54.6, 0, 2.4, "Caja de muestras {s}", "muelle_{s}")
box("edificio", -5, -59, 5, -56.5, 0, 7.5, "Base de la antena", "fuera", mirror=False)
el("cyl", "deco", (0, -57.8, 1.1), 7.5, 30, "Mástil de la antena", "fuera", mirror=False, collide=False)
el("torus", "deco", (0, -57.8, 4.5, .3), 22, 22, "Aro de la antena", "fuera", mirror=False, collide=False)

# ───────────────────────────── 07 · Meseta glaciar +3,5 m (carril norte compartido) ─────────────────────────────
box("edificio", -95, 42, -74, 59, 3.5, 14, "Refinería {s}", "fuera")
for _y in (45, 49, 53):   # bajantes de la fachada este (válvula en el suelo, abrazaderas, codo a la cubierta)
    box("estructura", -74, _y - .5, -73.05, _y + .5, 3.5, 14, "Bajante de la refinería {s}", "glaciar_{s}")
el("cyl", "tanque", (-88, 30, 2.6), 3.5, 11, "Tanque criogénico {s}", "glaciar_{s}")
box("cob_baja", -70, 34, -56, 35.2, 3.5, 4.7, "Rack de tuberías {s}", "glaciar_{s}")
box("deco", -70, 34, -56, 35.2, 7.6, 8.4, "Tuberías elevadas {s}", "glaciar_{s}", collide=False)
for _x in (-69, -63, -57):   # pórticos: dos patas por soporte, los tubos apoyan en la traviesa (z 7,7)
    for _ya, _yb in ((34.0, 34.24), (34.96, 35.2)):
        box("estructura", _x - .12, _ya, _x + .12, _yb, 3.5, 7.7, "Soporte de tuberías {s}", "glaciar_{s}")
for _xa, _xb in ((-70.65, -69.95), (-56.05, -55.35)):   # bajantes de los extremos hasta sus válvulas en la meseta
    box("estructura", _xa, 34.0, _xb, 35.2, 3.5, 8.3, "Bajante de las tuberías {s}", "glaciar_{s}")
box("contenedor", -66, 27, -60, 29.4, 3.5, 6.1, "Contenedor {s}", "glaciar_{s}", tint=1)
box("contenedor", -46, 44, -40, 46.4, 3.5, 6.1, "Contenedor {s}", "glaciar_{s}", tint=2)
box("contenedor", -46, 44, -40, 46.4, 6.1, 8.7, "Contenedor {s}", "glaciar_{s}", tint=3)
el("cyl", "hielo", (-68, 44, 1.8), 3.5, 7.5, "Aguja de hielo {s}", "glaciar_{s}")
el("cyl", "serac", (-36, 38, 2.0), 3.5, 10.5, "Serac {s}", "glaciar_{s}")
box("cob_baja", -66, 24.5, -62, 25.3, 3.5, 4.5, "Barrera del borde {s}", "glaciar_{s}")
box("edificio", -48, 53, -34, 59, 3.5, 9.5, "Laboratorio {s}", "fuera")
box("cortavientos", -30.6, 36, -30, 50, 3.5, 7.0, "Cortavientos {s}", "glaciar_{s}")
# Caseta de bombeo: interior pequeño con puertas sur y este
box("muro", -62, 46, -61.6, 54, 3.5, 6.7, "Caseta de bombeo {s}", "glaciar_{s}")
box("muro", -54.4, 46, -54, 49, 3.5, 6.7, "Caseta de bombeo {s}", "glaciar_{s}")
box("muro", -54.4, 52, -54, 54, 3.5, 6.7, "Caseta de bombeo {s}", "glaciar_{s}")
box("muro", -62, 53.6, -54, 54, 3.5, 6.7, "Caseta de bombeo {s}", "glaciar_{s}")
box("muro", -62, 46, -59, 46.4, 3.5, 6.7, "Caseta de bombeo {s}", "glaciar_{s}")
box("muro", -56, 46, -54, 46.4, 3.5, 6.7, "Caseta de bombeo {s}", "glaciar_{s}")
box("techo", -62, 46, -54, 54, 6.7, 7.0, "Caseta de bombeo {s}", "glaciar_{s}")
box("cob_baja", -60.5, 50, -58, 51.2, 3.5, 4.6, "Bomba {s}", "glaciar_{s}")
box("contenedor", -77.5, 21.8, -75.1, 27.8, 3.5, 6.1, "Contenedor {s}", "glaciar_{s}", tint=0)
el("cyl", "serac", (-52, 31, 2.0), 3.5, 9.0, "Serac {s}", "glaciar_{s}")
box("contenedor", -26, 31, -23.6, 37, 3.5, 6.1, "Contenedor {s}", "glaciar_{s}", tint=2)
el("cyl", "serac", (-14, 41, 1.8), 3.5, 9.0, "Serac {s}", "glaciar")
box("contenedor", -22, 50, -16, 52.4, 3.5, 6.1, "Contenedor {s}", "glaciar", tint=0)
# Centro de la meseta: estación de bombeo (corta la visual de punta a punta del carril norte)
box("edificio", -5, 44, 5, 54, 3.5, 9.5, "Estación de bombeo central", "glaciar", mirror=False)
box("cob_baja", -3, 36, 3, 36.8, 3.5, 4.5, "Barrera del mirador", "glaciar", mirror=False)

# ───────────────────────────── 08 · Plataforma de perforación (punto de captura) ─────────────────────────────
el("cyl", "estrado", (0, 0, 10.5), 0, 0.25, "Plataforma de perforación", "centro", mirror=False)
el("cyl", "estrado", (0, 0, 9.6), 0.25, 0.5, "Plataforma de perforación", "centro", mirror=False)
el("cyl", "nucleo", (0, 0, 3.0), 0.5, 1.3, "Bancada del taladro", "centro", mirror=False)
el("cyl", "nucleo", (0, 0, 2.0), 1.3, 5.4, "TALADRO ZERO", "centro", mirror=False)
box("estructura", -4.6, 3.8, -3.8, 4.6, 0.5, 15.5, "Pata de la torre de perforación", "centro")
box("estructura", -4.6, -4.6, -3.8, -3.8, 0.5, 15.5, "Pata de la torre de perforación", "centro")
box("deco", -5, -5, 5, 5, 15.2, 15.7, "Corona de la torre", "centro", mirror=False, collide=False)
el("obox", "cob_baja", (-6.0, 5.4, 3.2, 1.0, 0.0), 0.5, 1.6, "Consola de perforación", "centro")
el("obox", "cob_baja", (-5.6, -6.0, 1.0, 3.2, 0.0), 0.5, 1.6, "Consola de perforación", "centro")
box("cob_baja", -16, -7, -13, -6, 0, 1.0, "Barricada {s}", "centro")
box("cob_alta", -24, 5, -21.6, 7.4, 0, 2.4, "Caja de núcleos {s}", "centro")
box("cob_alta", -14, 10.5, -11.6, 12.9, 0, 2.4, "Caja de núcleos {s}", "centro")
# Cascada de hielo al pie del mirador: corta las visuales de una lengua a otra y de la meseta al patio rival
el("cyl", "serac", (0, 26, 3.0), 0, 9.0, "Cascada de hielo", "centro", mirror=False)
el("cyl", "tanque", (-8, 17, 1.8), 0, 6.5, "Tanque de lodo {s}", "centro")
box("cob_alta", -6, -25, -3.6, -22.6, 0, 2.4, "Caja de núcleos {s}", "centro")
box("cob_alta", -4, -37.5, -1.6, -35.1, 0, 2.4, "Caja de núcleos {s}", "centro")
el("cyl", "hielo", (0, -30, 1.6), 0, 3.4, "Aguja de hielo", "centro", mirror=False)
box("cob_alta", -2, 12, 2, 14.4, 0, 3.4, "Tolva de lodos", "centro", mirror=False)
el("cyl", "tanque", (-40, -35, 1.8), 0, 5, "Tanque de salmuera {s}", "patio_{s}")

# ───────────────────────────── 09 · Ambientación (solo visual, sin colisión) ─────────────────────────────


def neon(color, x0, y0, x1, y1, z0, z1, name="Neón", mirror=True):
    box("neon_" + color, x0, y0, x1, y1, z0, z1, name, "visual", collide=False, mirror=mirror)


neon("equipo", -79.05, -2.5, -78.95, 2.5, 3.85, 4.05, "Dintel de despliegue {s}")
neon("equipo", -91, 9.6, -86, 9.7, 3.85, 4.05, "Dintel de despliegue {s}")
neon("equipo", -91, -9.7, -86, -9.6, 3.85, 4.05, "Dintel de despliegue {s}")
neon("equipo", -79.1, -9.6, -78.9, 9.6, 6.0, 6.15, "Cornisa del hangar {s}")
neon("rojo", -0.3, -58.1, 0.3, -57.5, 29.6, 30.2, "Baliza de la antena", mirror=False)
neon("naranja", -95, 41.9, -74, 42.1, 13.4, 13.7, "Cornisa de la refinería {s}")
neon("cian", -0.15, -10.4, 0.15, -9.6, 0.26, 0.3, "Piloto del estrado", mirror=False)
neon("cian", 4.6, 4.0, 4.65, 4.4, 2.0, 5.0, "Piloto de la torre", mirror=False)   # v5: pegado a la pata (antes a 5 cm)
neon("cian", -4.65, 4.0, -4.6, 4.4, 2.0, 5.0, "Piloto de la torre", mirror=False)
neon("naranja", -44.05, -5, -43.95, -2, 3.0, 3.15, "Puerta HAB {s}")
neon("cian", -44.05, -7.5, -43.95, 3.5, 5.3, 5.45, "Franja HAB {s}")
box("holo", -90, 41.8, -77, 42.0, 7.5, 11.5, "Rótulo GLACIUS {s}", "visual", collide=False)

# ───────────────────────────── Luces de trabajo (SpotLight en Roblox) ─────────────────────────────
# (x, y, z, dirección xyz, ángulo, brillo, alcance m, color hex)
LIGHTS = [
    (-87.0, 0.0, 5.8, (0, 0, -1), 140, 0.6, 9, "CFE8FF"),
    (-78.5, 0.0, 4.6, (1, 0, -.4), 110, 0.5, 10, "BFE6FF"),
    (-88.5, 10.1, 4.6, (0, 1, -.4), 110, 0.5, 10, "BFE6FF"),
    (-80, 40, 12, (.4, -1, -.6), 100, 0.45, 18, "FFC890"),
    (-37, -2, 3.6, (0, 0, -1), 140, 0.4, 6, "D6F4FF"),
    (-58, 50, 6.5, (0, 0, -1), 140, 0.4, 5, "D6F4FF"),
]
for _l in list(LIGHTS):
    x, y, z, (dx, dy, dz), *rest = _l
    LIGHTS.append((-x, y, z, (-dx, dy, dz), *rest))

# ───────────────────────────── Rutas (para el plano y las medidas) ─────────────────────────────
ROUTES = {
    "glaciar": dict(title="Ruta norte · Glaciar", level="0 → +3,5 → +1,75 → 0 m", color="#F2C14E", dash=None,
        pts=[(-87, 0), (-88.5, 6), (-88.5, 11.5), (-81, 11.5), (-81, 21), (-81, 33), (-71, 33), (-56, 32.8), (-48, 34), (-40, 33),
             (-28, 31), (-22, 29), (-22, 27), (-22, 23.5), (-18, 18), (-18, 14), (-18, 7), (-14, 4.5), (-9, 3)],
        text=["Rampa de hielo a la meseta compartida;", "baja por la lengua de deshielo al norte del punto."]),
    "central": dict(title="Ruta central · Patios", level="0 m", color="#E6F4FA", dash="14 8",
        pts=[(-87, 0), (-78, 0), (-77, -6.5), (-72, -6.5), (-56, -3.5), (-45, -3.5), (-38, -3.5), (-33, 1.5), (-29, 1.5),
             (-22, 1.5), (-10.5, 1.0)],
        text=["Mampara, el patio y el módulo HAB;", "el choque principal, de frente al punto."]),
    "grieta": dict(title="Ruta sur · Grieta (flanco)", level="−3 m", color="#9FD8FF", dash="3 7",
        pts=[(-87, 0), (-88.5, -6), (-88.5, -11), (-88.5, -19), (-88.5, -30), (-86, -37), (-80, -40.5), (-70, -44),
             (-58, -43.5), (-48, -43.5), (-36, -45), (-24, -44), (-15, -42), (-13.5, -36), (-13.5, -25), (-13.5, -16),
             (-9, -8)],
        text=["Rampa de servicio a la grieta, a −3 m;", "sube por el brazo al sur del punto."]),
}
ALT_ROUTES = {
    "puentes": dict(color="#7FC8F0", dash="9 6",
        pts=[(-36, -30), (-32, -36), (-32, -40.2), (-32, -49.3), (-30, -53.5), (-20, -53.5), (-8, -54), (0, -54)]),
    "escalones": dict(color="#9FD8FF", dash="2 6",
        pts=[(-56, -32), (-53, -36), (-53, -38), (-53, -42.5), (-50, -44)]),
}


def route_length(pts):
    return sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))


# Conexiones verticales numeradas (plano de alturas)
VERTICAL = [
    (1, (-81, 15), "Rampa de hielo a la meseta", "0 → +3,5 m"),
    (2, (-48, 23), "Escalera a la meseta", "0 → +3,5 m"),
    (3, (-22, 25), "Escalera lengua → meseta", "+1,75 → +3,5 m"),
    (4, (-18, 10.5), "Rampa de la lengua", "0 → +1,75 m"),
    (5, (-88.5, -24.5), "Rampa de servicio a la grieta", "0 → −3 m"),
    (6, (-53, -40), "Escalones de hielo", "−3 → 0 m"),
    (7, (-13.5, -20.5), "Rampa de salida de la grieta", "−3 → 0 m"),
    (8, (-32, -45), "Puente de hielo", "0 m"),
    (9, (0, 0), "Plataforma de perforación", "+0,5 m"),
]

ZONE_LABELS = [
    ((-87, -12.5), "HANGAR ALFA", "spawn A"), ((87, -12.5), "HANGAR BRAVO", "spawn B"),
    ((-62, 0), "PATIO ALFA", ""), ((62, 0), "PATIO BRAVO", ""),
    ((-60, 40), "MESETA GLACIAR", "+3,5 m"), ((0, 40), "ESTACIÓN DE BOMBEO", "+3,5 m"),
    ((-18, 20), "LENGUA", "+1,75 m"), ((18, 20), "LENGUA", "+1,75 m"),
    ((-58, -21), "RADOMO SKADI", ""), ((58, -21), "CÚPULA HEIMDALL", ""),
    ((-37, -2), "HAB-3", ""), ((37, -2), "HAB-7", ""),
    ((-60, -44.5), "GRIETA TUNDRA", "−3 m"), ((0, -55), "MUELLE SUR", ""),
]

# Puestos de MODO ENTRENAMIENTO (en el patio del equipo A)
TRAINING = dict(
    weapons=[(-93.8 + c * 1.5, 10.8 + r * 1.0) for r in range(10) for c in range(3)],
    dummies=[(-66, y) for y in (-4, -1, 2, 5, 8)],
    damage=(-72, 16), medic=(-91, -14),
)

if __name__ == "__main__":
    for k, r in ROUTES.items():
        L = route_length(r["pts"]); print(f"{k:12s} {L:6.1f} m  {L / SPEED:5.1f} s")
    print(len(EL), "elementos", sum(1 for e in EL if e["collide"]), "con colisión",
          sum(1 for e in EL if e.get("terrain")), "de terreno")
    print("grieta", len(TRENCH), "puntos, meseta", len(GLACIER), "lenguas", len(TONGUE_A))
