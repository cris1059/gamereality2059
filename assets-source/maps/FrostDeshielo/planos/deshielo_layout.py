"""FROST//ZERO · DESHIELO (prueba, 2026-12-12) · el trazado de FROST//ZERO con el rework de El Aliviadero · DESBORDE.

FROST//ZERO sigue siendo el mapa por defecto: este archivo NO cambia ../../FrostZero/planos/frost_layout.py, lo importa
y aplica encima el rework (todo lo añadido está marcado DESHIELO):
  - el deshielo abre pozos mortales SOBRE LAS RUTAS (ESTANDARES_MAPAS §3): molino del patio, grieta del glaciar y
    sumidero de la grieta. Cada pozo obliga a elegir: rodear, paso estrecho o doble salto;
  - v2: la torre de la consola es una isla redonda con un foso de 4 m alrededor; a pie solo se entra por cuatro
    pasarelas mecánicas sobre andamios (diagonales), y el CORREDOR de un doble salto desde cualquier punto del borde;
  - v2: más estructuras para el doble salto: dos torres de vigía por mitad y un puente grúa sobre la grieta;
  - más estructuras y alturas con escalera o escalón para todos: plataforma de sondeo (+3 m) y caseta de compresores;
  - atajos de doble salto (solo CORREDOR, ArenaRulesConfig): plataforma -> techo del HAB (+3,2 m a 3 m), y los
    escalones naturales del mapa (grieta -3 m -> suelo, patio -> meseta +3,5 m) que antes pedían rampa;
  - se apartan las piezas que ocupaban el foso del punto (barricada, tolva, tanque de lodo) y una caja del patio.
Mismas unidades que frost_layout: metros, x este, y norte, z arriba; mitad A al oeste, B es su reflejo x -> -x.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "FrostZero", "planos"))
import frost_layout as F  # noqa: E402
from frost_layout import *  # noqa: E402,F401,F403  (EL, TRENCH, GLACIER, ROUTES... son los mismos objetos)

EL = F.EL

# ═════════════════════════ DESHIELO · pozos mortales ═════════════════════════
# (nombre, x0, x1, y0, y1, cota del borde, fondo) en la mitad A; se reflejan x -> -x. Dos pozos que comparten un borde
# dejan entre ellos una viga de 0,6 m (sus dos paredes de 0,3 m): la entrada directa y arriesgada.
WALL_T = 0.3
PITS = [
    # Molino de deshielo en el carril del patio: pasos de 2,5 m al sur (barrera) y al norte (oleoducto), o doble
    # salto de 5 m de este a oeste.
    ("Molino del patio", -62.0, -57.0, -6.5, 3.5, 0.0, -14.0),
    # Grieta abierta en el carril norte de la meseta: pasos de ~3 m al sur (borde de la meseta) y al norte
    # (contenedores), o doble salto de 5 m.
    ("Grieta del glaciar", -44.0, -39.0, 29.0, 41.0, 3.5, -14.0),
    # Sumidero en el cauce de la grieta (ruta baja): paso de ~3,5 m al sur, cornisa de ~1,6 m pegada a la pared norte.
    ("Sumidero de la grieta", -71.0, -66.0, -46.0, -41.0, -3.0, -16.0),
    # (v2: la fractura del taladro ya no son zanjas: es el foso circular de abajo)
]

# Foso del taladro (v2, 2026-12-12): la torre de la consola es una isla redonda. Un anillo de 4 m (de r = 11,2 a 15,2;
# paredes de 0,3 m) la rodea entera; se entra por las cuatro pasarelas mecánicas de las diagonales (sobre andamios) o,
# el CORREDOR, de un doble salto desde cualquier punto del borde.
RING = dict(name="Foso del taladro", r_in=11.2, r_out=15.2, top=0.0, bed=-14.0)
WALKWAY_ANGLES = (135.0, 225.0)   # mitad A (noroeste, suroeste); B: 45 y 315


def pit_rects(side=None):
    """[(nombre, x0, x1, y0, y1, top, bed, lado)] de las dos mitades."""
    out = []
    for name, x0, x1, y0, y1, top, bed in PITS:
        out.append((name, x0, x1, y0, y1, top, bed, "A"))
        out.append((name, -x1, -x0, y0, y1, top, bed, "B"))
    return [p for p in out if side is None or p[7] == side]


_RING_P = (RING["name"], -RING["r_out"], RING["r_out"], -RING["r_out"], RING["r_out"], RING["top"], RING["bed"], "C")


def in_ring(x, y, m=0.0):
    r = math.hypot(x, y)
    return RING["r_in"] - m <= r <= RING["r_out"] + m


def in_pit(x, y, m=0.0):
    """Dentro del hueco de un pozo (con margen m); el foso del taladro devuelve su rectángulo envolvente."""
    if in_ring(x, y, m):
        return _RING_P
    return next((p for p in pit_rects() if p[1] - m <= x <= p[2] + m and p[3] - m <= y <= p[4] + m), None)


def in_kill(x, y):
    """Dentro de la parte mortal (el hueco sin sus paredes de 0,3 m)."""
    if RING["r_in"] + WALL_T < math.hypot(x, y) < RING["r_out"] - WALL_T:
        return _RING_P
    return next((p for p in pit_rects() if p[1] + WALL_T < x < p[2] - WALL_T and p[3] + WALL_T < y < p[4] - WALL_T), None)


_level_at = F.level_at


def level_at(x, y):
    """Cota del terreno; dentro de un pozo, su fondo."""
    p = in_pit(x, y)
    return p[6] if p else _level_at(x, y)


F.level_at = level_at   # frost_hq / scatter usan L.level_at

# ═════════════════════════ DESHIELO · piezas que se apartan ═════════════════════════


def _find(name, geo):
    for e in EL:
        if e["name"] == name and all(abs(a - b) < 1e-6 for a, b in zip(e["geo"], geo)):
            return e
    raise SystemExit("DESHIELO: no encuentro %s %s" % (name, geo))


def move(name_a, geo_a, new_a, mirror=True):
    """Mueve la pieza A (y su reflejo B) a new_a."""
    e = _find(name_a, geo_a)
    e["geo"] = tuple(new_a)
    if mirror:
        b = _find(name_a[:-1] + "B", F.mir_geo(e["kind"], tuple(geo_a)))
        b["geo"] = F.mir_geo(e["kind"], tuple(new_a))


move("Barricada A", (-16, -7, -13, -6), (-21.5, -7.5, -18.5, -6.5))           # estaba en la zanja oeste del punto
move("Tolva de lodos", (-2, 12, 2, 14.4), (-2, 17.6, 2, 20.0), mirror=False)  # estaba en la zanja norte
move("Tanque de lodo A", (-8, 17, 1.8), (-8, 19.0, 1.8))                     # tocaba la zanja norte
move("Caja de muestras A", (-52, -6, -49.6, -3.6), (-54.4, -6, -52, -3.6))   # deja sitio a la escalera de la plataforma
move("Caja de núcleos A", (-14, 10.5, -11.6, 12.9), (-26.4, -4.2, -24.0, -1.8))  # v2: tapaba la pasarela noroeste

# ═════════════════════════ DESHIELO · estructuras nuevas (con escalera o escalón para todos) ═════════════════════════
# Plataforma de sondeo (+3 m, sólida: bancada de bombas con cubierta de chapa). Escalera al norte. Desde su borde este,
# el CORREDOR llega de un doble salto al techo del HAB (6,2 m: +3,2 m a 3 m de distancia).
box("plataforma", -55, -14, -47, -10.5, 0, 3.0, "Plataforma de sondeo {s}", "patio_{s}")
el("stairs", "escalera", (-50, -10.5, -47, -5.5, "S"), 0, 3.0, "Escalera de la plataforma {s}", "patio_{s}")
for _xr in (-49.85, -47.15):
    railing(_xr, -10.5, -5.5, 3.0, 0.0, "Barandal de la plataforma {s}", "patio_{s}")
railing(-54.85, -14, -10.5, 3.0, 3.0, "Barandal de la plataforma {s}", "patio_{s}")
# Caseta de compresores (cubierta transitable a 2,6 m) con un escalón de 1,2 m: todos suben de dos saltos.
box("plataforma", -70, -21, -66, -17, 0, 2.6, "Caseta de compresores {s}", "patio_{s}")
box("plataforma", -66, -19.6, -64.8, -18.4, 0, 1.2, "Escalón de la caseta {s}", "patio_{s}")

# v2 · más estructuras para el doble salto (solo el CORREDOR llega: +3 a +3,8 m sin escalera ni escalón)
# Torres de vigía: andamios forrados de lona (sólidos, se rodean y paran balas) con cubierta de rejilla.
box("andamio", -31.3, -21.3, -28.7, -18.7, 0, 3.6, "Torre de vigía sur {s}", "patio_{s}")
box("andamio", -29.3, 17.7, -26.7, 20.3, 0, 3.8, "Torre de vigía norte {s}", "patio_{s}")
# Puente grúa sobre la grieta: tablero a +3 m sobre las dos orillas (+6 m sobre el cauce, que pasa por debajo), patas en
# las orillas y barandales a los lados; se sube de un doble salto por sus extremos.
box("grua", -38, -53, -36, -38, 2.8, 3.0, "Puente grúa {s}", "grieta_{s}")
for _y0 in (-53.0, -38.6):
    for _x0 in (-38.0, -36.3):
        box("estructura", _x0, _y0, _x0 + .3, _y0 + .6, 0, 2.8, "Pata del puente grúa {s}", "grieta_{s}")
for _xr in (-37.9, -36.1):
    railing(_xr, -52.4, -38.6, 3.0, 3.0, "Barandal del puente grúa {s}", "grieta_{s}")

# ═════════════════════════ DESHIELO · pozos: suelos recortados, paredes y fondo ═════════════════════════
HAZARDS = []


def _cut(e, r):
    """Parte un suelo (caja) quitándole el rectángulo r; devuelve los trozos que quedan."""
    x0, y0, x1, y1 = e["geo"]
    a0, a1, b0, b1 = r
    if a0 >= x1 or a1 <= x0 or b0 >= y1 or b1 <= y0:
        return [e]
    out = []
    for g in ((x0, y0, a0, y1), (a1, y0, x1, y1), (max(x0, a0), y0, min(x1, a1), b0), (max(x0, a0), b1, min(x1, a1), y1)):
        if g[2] - g[0] > 1e-6 and g[3] - g[1] > 1e-6:
            d = dict(e)
            d["geo"] = g
            out.append(d)
    return out


def _overlaps(e, r, m=0.0):
    k, g = e["kind"], e["geo"]
    a0, a1, b0, b1 = r
    if k in ("box", "floor", "ramp", "stairs"):
        return g[0] < a1 + m and g[2] > a0 - m and g[1] < b1 + m and g[3] > b0 - m
    if k == "cyl":
        cx, cy, rr = g
        dx = max(a0 - cx, 0, cx - a1)
        dy = max(b0 - cy, 0, cy - b1)
        return math.hypot(dx, dy) < rr + m
    if k == "obox":   # caja girada contra el rectángulo: ejes separadores
        cx, cy, w, d, a = g
        c, s = math.cos(a), math.sin(a)
        pts = [(cx + u * c - v * s, cy + u * s + v * c) for u in (-w / 2, w / 2) for v in (-d / 2, d / 2)]
        rect = [(a0 - m, b0 - m), (a1 + m, b0 - m), (a1 + m, b1 + m), (a0 - m, b1 + m)]
        for ax in ((1, 0), (0, 1), (c, s), (-s, c)):
            p1 = [px * ax[0] + py * ax[1] for px, py in pts]
            p2 = [px * ax[0] + py * ax[1] for px, py in rect]
            if max(p1) <= min(p2) + 1e-9 or max(p2) <= min(p1) + 1e-9:
                return False
        return True
    if k == "torus":
        return False
    raise ValueError(k)


for name, x0, x1, y0, y1, top, bed, side in pit_rects():
    r = (x0, x1, y0, y1)
    # 1) los suelos que lo cubren se recortan (losa de fondo, suelo a 0 m y franjas de la meseta)
    new = []
    for e in EL:
        if e["kind"] == "floor" and e["collide"] and e["role"] in ("suelo", "glaciar", "terraza", "grieta") \
                and e["z1"] <= top + 1e-6:
            new += _cut(e, r)
        else:
            new.append(e)
    EL[:] = new
    # 2) nada más puede quedar dentro del pozo, ni pisar su borde (1,2 m de las losas de borde del terreno)
    for e in EL:
        if not e["collide"] or e["role"] == "limite":
            continue
        if e["kind"] == "floor" and e["role"] in ("suelo", "glaciar", "terraza", "grieta") and e["z1"] <= top + 1e-6:
            continue
        if e["z1"] <= bed - 1 or e["z0"] >= top + 30:
            continue
        if _overlaps(e, r):
            raise SystemExit("DESHIELO: %s (%s) choca con %s %s" % (e["name"], e["kind"], name, side))
    # 3) paredes de 0,3 m (su cara superior es el borde: se puede pisar) y fondo
    t = WALL_T
    cx, cy, w, d = (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0
    for g in ((x0, y0, x1, y0 + t), (x0, y1 - t, x1, y1), (x0, y0 + t, x0 + t, y1 - t), (x1 - t, y0 + t, x1, y1 - t)):
        EL.append(dict(kind="box", role="pozo", geo=g, z0=bed, z1=top, name=name, zone="pozo", collide=True, side=side))
    EL.append(dict(kind="floor", role="pozo_fondo", geo=(x0 + t, y0 + t, x1 - t, y1 - t), z0=bed - 1, z1=bed, name=name,
                   zone="pozo", collide=True, side=side))
    # 4) volumen mortal: empieza 2 m bajo el borde y llega al fondo (Match/HazardZones)
    HAZARDS.append(dict(name=name, center=(cx, cy, (top - 2 + bed - 1) / 2), size=(w - 2 * t, d - 2 * t, top - 2 - bed + 1)))

# ═════════════════════════ DESHIELO v2 · foso del taladro (anillo) y pasarelas mecánicas ═════════════════════════
RI, RO, RT, RB = RING["r_in"], RING["r_out"], RING["top"], RING["bed"]
RIc, ROc = RI + WALL_T, RO - WALL_T          # caras de las paredes que dan al hueco


def _ring_columns(x0, x1):
    """Columnas norte-sur de x0 a x1, tan estrechas como hace falta para que el escalonado de sus esquinas no deje
    rendija entre el suelo y las paredes del foso: ancho * (|xa| + |xb|) <= 6 (las paredes cubren 6,8 y 9 m²)."""
    out, xa = [], x0
    while xa < x1 - 1e-9:
        w = min(1.0, x1 - xa)
        while w > .12 and w * (abs(xa) + abs(xa + w)) > 6.0:
            w *= .85
        out.append((xa, xa + w))
        xa += w
    return out


def _ring_floor(e):
    """Un suelo a la cota del borde menos el anillo: los trozos fuera del cuadrado envolvente y, dentro, columnas."""
    out = _cut(e, (-RO, RO, -RO, RO))
    x0, y0, x1, y1 = e["geo"]
    cx0, cx1, cy0, cy1 = max(x0, -RO), min(x1, RO), max(y0, -RO), min(y1, RO)
    if cx0 >= cx1 or cy0 >= cy1:
        return out

    def add(ya, yb, xa, xb):
        ya, yb = max(ya, cy0), min(yb, cy1)
        if yb - ya > 1e-6:
            d = dict(e)
            d["geo"] = (xa, ya, xb, yb)
            out.append(d)
    for xa, xb in _ring_columns(cx0, cx1):
        xmax = max(abs(xa), abs(xb))
        xmin = 0.0 if xa < 0 < xb else min(abs(xa), abs(xb))
        if xmax < RIc:                                   # la isla
            h = math.sqrt(RIc ** 2 - xmax ** 2)
            add(-h, h, xa, xb)
        if xmin < ROc:                                   # fuera del anillo, al norte y al sur
            g = math.sqrt(ROc ** 2 - xmin ** 2)
            add(g, RO, xa, xb)
            add(-RO, -g, xa, xb)
        else:
            add(-RO, RO, xa, xb)
    return out


def _radii(e):
    """Distancias mínima y máxima del centro a la planta de un elemento."""
    k, g = e["kind"], e["geo"]
    if k == "cyl":
        d = math.hypot(g[0], g[1])
        return max(0.0, d - g[2]), d + g[2]
    if k == "obox":
        cx, cy, w, dd, a = g
        c, s_ = math.cos(a), math.sin(a)
        pts = [(cx + u * c - v * s_, cy + u * s_ + v * c) for u in (-w / 2, w / 2) for v in (-dd / 2, dd / 2)]
        u, v = -(cx * c + cy * s_), -(-cx * s_ + cy * c)          # el centro del mapa en ejes de la caja
        return math.hypot(max(abs(u) - w / 2, 0), max(abs(v) - dd / 2, 0)), max(math.hypot(*p) for p in pts)
    if k == "torus":
        return 99.0, 99.0
    x0, y0, x1, y1 = g[:4]
    dx, dy = max(x0, 0, -x1), max(y0, 0, -y1)
    return math.hypot(dx, dy), max(math.hypot(x, y) for x in (x0, x1) for y in (y0, y1))


# 1) los suelos: los del borde pierden el anillo; los de debajo (losa de la grieta), el cuadrado entero
new = []
for e in EL:
    if e["kind"] == "floor" and e["collide"] and e["role"] in ("suelo", "glaciar", "terraza", "grieta") \
            and e["z1"] <= RT + 1e-6:
        new += _ring_floor(e) if abs(e["z1"] - RT) < 1e-6 else _cut(e, (-RO, RO, -RO, RO))
    else:
        new.append(e)
EL[:] = new
# 2) nada más dentro del anillo
for e in EL:
    if not e["collide"] or e["role"] == "limite" or e["z1"] <= RB - 1 or e["z0"] >= RT + 30:
        continue
    if e["kind"] == "floor" and e["role"] in ("suelo", "glaciar", "terraza", "grieta") and e["z1"] <= RT + 1e-6:
        continue
    lo, hi = _radii(e)
    if hi > RI + 1e-6 and lo < RO - 1e-6:
        raise SystemExit("DESHIELO: %s (%s) choca con el foso del taladro" % (e["name"], e["kind"]))
# 3) paredes de 0,3 m en 48 tramos (su cara de arriba es el borde) y fondo
NWALL = 48
for i in range(NWALL):
    a = (i + .5) * math.tau / NWALL
    for rc, rf in ((RI + WALL_T / 2, RIc), (RO - WALL_T / 2, RO)):
        EL.append(dict(kind="obox", role="pozo", geo=(rc * math.cos(a), rc * math.sin(a), WALL_T,
                                                       2 * rf * math.tan(math.pi / NWALL) + .02, a),
                       z0=RB, z1=RT, name=RING["name"], zone="pozo", collide=True, side="A" if math.cos(a) < 0 else "B"))
EL.append(dict(kind="floor", role="pozo_fondo", geo=(-ROc, -ROc, ROc, ROc), z0=RB - 1, z1=RB, name=RING["name"],
               zone="pozo", collide=True, side="C"))
# 4) volumen mortal en 24 tramos girados (desde 2 m bajo el borde hasta el fondo)
NHAZ = 24
for i in range(NHAZ):
    a = (i + .5) * math.tau / NHAZ
    rm = (RIc + ROc) / 2
    HAZARDS.append(dict(name=RING["name"], center=(rm * math.cos(a), rm * math.sin(a), (RT - 2 + RB - 1) / 2),
                        size=(ROc - RIc, 2 * ROc * math.tan(math.pi / NHAZ), RT - 2 - RB + 1), angle=a))

# 5) Pasarelas mecánicas: tablero de rejilla a +0,1 m de r = 10,6 (junto al estrado) a 16 (fuera del borde), celosías
# laterales de 1 m sobre el foso (barandal con colisión), un grupo hidráulico a cada lado de la boca y, debajo, un
# andamio que baja al fondo (solo se ve: está en la parte mortal).
WALK_W, WALK_R0, WALK_R1 = 1.8, 10.6, 16.0
for _ang in WALKWAY_ANGLES:
    _a = math.radians(_ang)

    def _at(r, v, a=_a):
        return (r * math.cos(a) - v * math.sin(a), r * math.sin(a) + v * math.cos(a))
    el("obox", "pasarela", (*_at((WALK_R0 + WALK_R1) / 2, 0), WALK_R1 - WALK_R0, WALK_W, _a), -0.2, 0.1,
       "Pasarela mecánica {s}", "centro")
    for _v in (-.85, .85):
        el("obox", "pasarela_baranda", (*_at(13.3, _v), 4.6, .1, _a), 0.1, 1.1, "Celosía de la pasarela {s}", "centro")
    for _v in (-1.35, 1.35):
        el("obox", "pasarela_maquina", (*_at(15.85, _v), 1.2, .6, _a), 0, 0.9, "Grupo hidráulico {s}", "centro")

# ═════════════════════════ DESHIELO · rutas (rodean los pozos) ═════════════════════════
ROUTES["glaciar"]["pts"] = [(-87, 0), (-88.5, 6), (-88.5, 11.5), (-81, 11.5), (-81, 21), (-81, 33), (-71, 33), (-56, 32.8),
                            (-48, 34), (-46, 42.5), (-37, 42.5), (-32.3, 40), (-32.3, 35), (-28, 31), (-22, 29),
                            (-22, 27), (-22, 23.5),
                            (-18, 18), (-18, 14), (-12.2, 12.2), (-7.8, 7.8)]
ROUTES["glaciar"]["text"] = ["Rampa de hielo a la meseta; rodea la grieta del glaciar,", "baja por la lengua y entra a la isla por la pasarela noroeste."]
ROUTES["central"]["pts"] = [(-87, 0), (-78, 0), (-77, -6.5), (-72, -6.5), (-64, -7.8), (-56, -7.8), (-51, -7.5), (-51, -4.5),
                            (-45, -3.5), (-38, -3.5), (-33, 1.5), (-29, 1.5), (-22, 1.5), (-16.5, 0), (-16.3, -6),
                            (-12.2, -12.2), (-7.8, -7.8)]
ROUTES["central"]["text"] = ["Rodea el molino por el paso sur, junto a la plataforma;", "bordea el foso y entra por la pasarela suroeste."]
ROUTES["grieta"]["pts"] = [(-87, 0), (-88.5, -6), (-88.5, -11), (-88.5, -19), (-88.5, -30), (-86, -37), (-80, -40.5),
                           (-76, -44), (-75.5, -47.6), (-64.5, -47.8), (-58, -43.5), (-48, -43.5), (-36, -45), (-24, -44),
                           (-15, -42), (-13.5, -36), (-13.5, -25), (-13.5, -16), (-12.2, -12.2), (-7.8, -7.8)]
ROUTES["grieta"]["text"] = ["Rampa de servicio a la grieta; el sumidero se pasa por el sur;", "sube por el brazo a la pasarela suroeste."]
ALT_ROUTES["plataforma"] = dict(color="#E2862A", dash="4 4",
                                pts=[(-56, -7.8), (-51, -7.5), (-51, -4.8), (-48.5, -4.8), (-48.5, -10), (-51, -12)])
ALT_ROUTES["molino_norte"] = dict(color="#E6F4FA", dash="2 4", pts=[(-64, 4.8), (-55, 4.8)])
ALT_ROUTES["glaciar_sur"] = dict(color="#F2C14E", dash="2 4", pts=[(-48, 34), (-45, 28), (-38, 28), (-34, 34)])
ALT_ROUTES["sumidero_norte"] = dict(color="#9FD8FF", dash="2 4", pts=[(-73, -40.2), (-64, -40.2)])

# Atajos del CORREDOR (doble salto: sube 3,9 m, cruza 6,2-7,1 m): (desde, hasta, qué)
SHORTCUTS = [
    ((-62.5, -1.5, 0.0), (-56.5, -1.5, 0.0), "molino del patio: 5 m de hueco"),
    ((-44.5, 35.0, 3.5), (-38.5, 35.0, 3.5), "grieta del glaciar: 5 m de hueco"),
    ((-71.5, -43.5, -3.0), (-65.5, -43.5, -3.0), "sumidero de la grieta: 5 m de hueco"),
    ((-15.4, 3.0, 0.0), (-11.0, 3.0, 0.0), "foso del taladro: 4 m de hueco a la isla, desde cualquier punto"),
    ((-47.0, -10.5, 3.0), (-43.5, -7.5, 6.2), "plataforma -> techo del HAB: +3,2 m, 4,6 m en diagonal"),
    ((-60.0, -40.0, -3.0), (-60.0, -36.0, 0.0), "la grieta (-3 m) se sale de un doble salto en cualquier punto"),
    ((-60.0, 20.0, 0.0), (-60.0, 26.0, 3.5), "el patio sube a la meseta (+3,5 m) de un doble salto"),
    ((-32.5, -20.0, 0.0), (-31.3, -20.0, 3.6), "torre de vigía sur: +3,6 m"),
    ((-30.5, 19.0, 0.0), (-29.3, 19.0, 3.8), "torre de vigía norte: +3,8 m"),
    ((-37.0, -54.6, 0.0), (-37.0, -53.0, 3.0), "puente grúa sobre la grieta: +3 m por sus extremos"),
    ((-29.3, 19.0, 3.8), (-29.3, 25.0, 3.5), "de la torre norte a la meseta: 6 m"),
]

# ═════════════════════════ DESHIELO · nadie pisa el borde (ESTANDARES_MAPAS §4.5) ═════════════════════════
# Los límites ya son muros invisibles hasta el techo de juego. Con el doble salto, los edificios del borde (zona
# "fuera": refinería, depósito, laboratorio, talud, base de la antena) llevan una tapa invisible desde su cubierta hasta
# el techo: nadie se sube a ellos. Solo en el borde (por dentro se puede subir). Paran cuerpos, no disparos.
BLOCKERS = []
for _e in EL:
    if _e["role"] == "edificio" and _e["zone"] == "fuera" and _e["kind"] == "box":
        _x0, _y0, _x1, _y1 = _e["geo"]
        BLOCKERS.append(dict(name="Tapa de " + _e["name"], geo=(_x0, _y0, _x1, _y1), z0=_e["z1"], z1=LID + .1))

if __name__ == "__main__":
    for k, r in ROUTES.items():
        L_ = route_length(r["pts"])
        print(f"{k:12s} {L_:6.1f} m  {L_ / SPEED:5.1f} s")
    print(len(EL), "elementos", sum(1 for e in EL if e["collide"]), "con colisión;", len(HAZARDS), "volúmenes mortales")
