"""FROST//ZERO · descripción métrica única del mapa (planos, Blender y datos de Roblox).

v2 (2026-12-08): estructura nueva, distinta de El Aliviadero.
  - Simetría CENTRAL (giro de 180° alrededor del punto), no especular: spawns en esquinas opuestas
    (A al suroeste, B al noreste) y cada mitad del mapa mezcla lo alto de un equipo con lo bajo del otro.
  - Alturas por TERRENO, no por pasarelas: plataforma glaciar +3,5 m y terrazas de deshielo +1,75 m que bajan
    en escalones hacia el punto; grieta abierta al cielo a −3 m que cruza en diagonal, con puentes de hielo.
  - Al aire libre, polo norte: suelo de nieve compactada, sin techo salvo en los hangares.
  - Centro: plataforma de perforación con el TALADRO ZERO y su torre de celosía (sin columna de luz).

Huella y escala heredadas EXACTAMENTE de El Aliviadero (ElAliviaderoData.luau):
  192 x 120 m  ·  1 stud = 0.28 m  ->  685.714 x 428.571 studs  ·  techo de juego 64 studs (17.92 m)
  captura r = 9 m, h = 4 m en el centro  ·  velocidad de prueba 22 studs/s
Origen en el centro del punto, X este, Y norte, Z arriba, metros. Lo que se define con mirror=True se copia
girado 180° (x, y) -> (-x, -y) para el equipo B; {s} se sustituye por A o B.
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
    "A": [(-86.5, -40.5), (-89.5, -37.0), (-89.5, -44.0), (-83.5, -36.0), (-83.5, -45.0)],
}
SPAWNS["B"] = [(-x, -y) for x, y in SPAWNS["A"]]
SPAWN_FACING = {"A": (1.0, 0.0), "B": (-1.0, 0.0)}   # hacia la puerta este del hangar (oeste en B)

EL = []  # elementos


def _sub(v, side):
    return v.replace("{s}", side) if isinstance(v, str) else v


def rot_geo(kind, g):
    """Giro de 180° alrededor del origen."""
    if kind in ("box", "floor", "ramp", "stairs"):
        x0, y0, x1, y1 = g[:4]
        rest = list(g[4:])
        if kind in ("ramp", "stairs"):
            rest[0] = {"E": "W", "W": "E", "N": "S", "S": "N"}[rest[0]]
        return (-x1, -y1, -x0, -y0, *rest)
    if kind == "cyl":
        cx, cy, r = g
        return (-cx, -cy, r)
    if kind == "obox":
        cx, cy, w, d, a = g
        return (-cx, -cy, w, d, a + math.pi)
    if kind == "torus":
        cx, cy, R, r = g
        return (-cx, -cy, R, r)
    raise ValueError(kind)


def el(kind, role, geo, z0, z1, name, zone, mirror=True, collide=True, **kw):
    """kind: box (x0,y0,x1,y1) · floor (igual, suelo transitable) · cyl (cx,cy,r) · obox (cx,cy,ancho,fondo,ángulo)
    · ramp/stairs (x0,y0,x1,y1,dirección de subida N/S/E/W) con z0 = cota baja y z1 = cota alta · torus (cx,cy,R,r) a z0."""
    d = dict(kind=kind, role=role, geo=tuple(geo), z0=z0, z1=z1, name=_sub(name, "A"), zone=_sub(zone, "A"),
             collide=collide, side="A" if mirror else "C", **kw)
    EL.append(d)
    if mirror:
        m = dict(d)
        m.update(geo=rot_geo(kind, tuple(geo)), name=_sub(name, "B"), zone=_sub(zone, "B"), side="B")
        EL.append(m)
    return d


def box(role, x0, y0, x1, y1, z0, z1, name, zone, **kw):
    return el("box", role, (x0, y0, x1, y1), z0, z1, name, zone, **kw)


def rect_subtract(r, holes):
    """Rectángulo menos agujeros -> lista de rectángulos (corte en franjas)."""
    out = [r]
    for h in holes:
        nxt = []
        for (x0, y0, x1, y1) in out:
            hx0, hy0, hx1, hy1 = max(x0, h[0]), max(y0, h[1]), min(x1, h[2]), min(y1, h[3])
            if hx0 >= hx1 or hy0 >= hy1:
                nxt.append((x0, y0, x1, y1)); continue
            if y0 < hy0: nxt.append((x0, y0, x1, hy0))
            if hy1 < y1: nxt.append((x0, hy1, x1, y1))
            if x0 < hx0: nxt.append((x0, hy0, hx0, hy1))
            if hx1 < x1: nxt.append((hx1, hy0, x1, hy1))
        out = nxt
    return out


def zone_at(x, y):
    """Zona de la mitad A que contiene (x, y) (para los suelos troceados)."""
    if x < -78 and y < -30: return "spawn_{s}"
    if y >= 14: return "glaciar_{s}" if x < -32 else ("terrazas_{s}" if x < -18 else "plaza_norte_{s}")
    if x < -60 and y > -30: return "patio_oeste_{s}"
    if y < -41 or (x > -42 and y < -39 and x < -20) or (x > -6 and y < -14): return "muelle_sur_{s}"
    if x > -18 and y > -15: return "centro"
    return "perforacion_{s}"


# ───────────────────────────── 01 · Límites (aire libre: muros invisibles hasta el techo de juego) ─────────────────────────────
box("limite", -97, -61, -95, 61, -4, LID, "Límite oeste {s}", "limite", collide=True)
box("limite", -97, -61, 0, -59, -4, LID, "Límite sur {s}", "limite", collide=True)
box("limite", -97, 59, 0, 61, -4, LID, "Límite norte {s}", "limite", collide=True)
box("valla", -95, -59, -94.8, 59, 0, 1.6, "Valla de balizas {s}", "perimetro", collide=False)
box("valla", -95, -59, 0, -58.8, 0, 1.6, "Valla de balizas {s}", "perimetro", collide=False)

# ───────────────────────────── 02 · Terreno: plataforma glaciar, terrazas, suelo y grieta ─────────────────────────────
CREVASSE = [(-78, -57, -56, -50), (-60, -52, -38, -45), (-42, -46, -20, -39), (-24, -41, -10, -33), (-14, -35, -6, -15)]
RAMP_LANE = (-92, -57, -78, -51)
for r in rect_subtract((-95, -59, 0, 14), CREVASSE + [RAMP_LANE]):
    el("floor", "suelo", r, BASE, 0, "Hielo compactado", zone_at((r[0] + r[2]) / 2, (r[1] + r[3]) / 2))
el("floor", "suelo", (-18, 14, 0, 59), BASE, 0, "Plaza norte {s}", "plaza_norte_{s}")
el("floor", "glaciar", (-95, 14, -32, 59), BASE, 3.5, "Plataforma glaciar {s}", "glaciar_{s}")
el("floor", "terraza", (-32, 14, -18, 59), BASE, 1.75, "Terraza de deshielo {s}", "terrazas_{s}")
for i, r in enumerate(CREVASSE):
    el("floor", "grieta", r, BASE, -3.0, "Grieta Tundra-{s}", "grieta_{s}")
el("floor", "grieta", RAMP_LANE, BASE, -3.0, "Rampa del hangar {s}", "grieta_{s}")

# ───────────────────────────── 03 · Hangar Alfa / Bravo (spawn, único interior con techo) ─────────────────────────────
box("muro", -95, -30.6, -90, -30, 0, 6, "Hangar {s}", "spawn_{s}")
box("muro", -85, -30.6, -78, -30, 0, 6, "Hangar {s}", "spawn_{s}")
box("muro", -90, -30.6, -85, -30, 3.8, 6, "Dintel norte {s}", "spawn_{s}")
box("muro", -78.6, -50.4, -78, -43, 0, 6, "Hangar {s}", "spawn_{s}")
box("muro", -78.6, -38, -78, -30.6, 0, 6, "Hangar {s}", "spawn_{s}")
box("muro", -78.6, -43, -78, -38, 3.8, 6, "Dintel este {s}", "spawn_{s}")
box("muro", -92, -51, -78, -50.4, 0, 6, "Hangar {s}", "spawn_{s}")
box("techo", -95, -51, -78, -30, 6, 6.6, "Cubierta del hangar {s}", "spawn_{s}")
box("muro", -92, -26.6, -84, -26, 0, 3.2, "Mampara norte {s}", "patio_oeste_{s}")
box("deco", -94.6, -49, -94, -36, 0.6, 3.4, "Armería y taquillas {s}", "spawn_{s}", collide=False)
box("holo", -93.2, -42, -91.6, -39, 0, 1.1, "Mesa táctica {s}", "spawn_{s}")
el("ramp", "rampa", (-92, -57, -78, -51, "W"), -3.0, 0, "Rampa de servicio {s}", "grieta_{s}")
box("muro", -74.6, -47, -73.6, -35, 0, 3.2, "Mampara de despliegue {s}", "perforacion_{s}")

# ───────────────────────────── 04 · Patio oeste (salida norte: ruta industrial) ─────────────────────────────
el("ramp", "rampa", (-82, 2, -76, 14, "N"), 0, 3.5, "Rampa de hielo al glaciar {s}", "patio_oeste_{s}")
el("stairs", "escalera", (-66, 8, -62, 14, "N"), 0, 3.5, "Escalera al glaciar {s}", "patio_oeste_{s}")
box("contenedor", -93, -22, -87, -19.6, 0, 2.6, "Contenedor {s}", "patio_oeste_{s}", tint=0)
box("contenedor", -93, -19.6, -87, -17.2, 0, 2.6, "Contenedor {s}", "patio_oeste_{s}", tint=1)
box("contenedor", -93, -22, -87, -19.6, 2.6, 5.2, "Contenedor {s}", "patio_oeste_{s}", tint=2)
el("obox", "vehiculo", (-70, -14, 3.2, 6.2, 0.3), 0, 2.7, "Oruga de nieve {s}", "patio_oeste_{s}")
el("cyl", "tanque", (-88, -2, 2.2), 0, 6, "Tanque criogénico {s}", "patio_oeste_{s}")
box("cob_baja", -77, -6, -73, -5, 0, 1.0, "Barrera {s}", "patio_oeste_{s}")
box("cob_baja", -86, 6, -82, 7, 0, 1.0, "Barrera {s}", "patio_oeste_{s}")
box("contenedor", -72, -2, -66, 0.4, 0, 2.6, "Contenedor {s}", "patio_oeste_{s}", tint=3)
el("cyl", "hielo", (-63, -25, 1.6), 0, 3.2, "Aguja de hielo {s}", "perforacion_{s}")
el("cyl", "hielo", (-60, -42, 1.6), 0, 3.4, "Aguja de hielo {s}", "perforacion_{s}")
el("cyl", "serac", (-62, -47.2, 1.6), 0, 5.5, "Serac {s}", "perforacion_{s}")

# ───────────────────────────── 05 · Patio de perforación (salida este: ruta central) ─────────────────────────────
el("cyl", "radomo", (-54, -24, 6.5), 0, 10.5, "Radomo SKADI {s}", "perforacion_{s}")
# Módulo habitable HAB-3: interior para corta distancia, cuatro puertas
box("muro", -42, -18, -41.6, -14, 0, 5.8, "HAB-3 {s}", "perforacion_{s}")
box("muro", -42, -11, -41.6, -6, 0, 5.8, "HAB-3 {s}", "perforacion_{s}")
box("muro", -28.4, -18, -28, -13, 0, 5.8, "HAB-3 {s}", "perforacion_{s}")
box("muro", -28.4, -10, -28, -6, 0, 5.8, "HAB-3 {s}", "perforacion_{s}")
box("muro", -41.6, -6.4, -37, -6, 0, 5.8, "HAB-3 {s}", "perforacion_{s}")
box("muro", -34, -6.4, -28.4, -6, 0, 5.8, "HAB-3 {s}", "perforacion_{s}")
box("muro", -41.6, -18, -36, -17.6, 0, 5.8, "HAB-3 {s}", "perforacion_{s}")
box("muro", -33, -18, -28.4, -17.6, 0, 5.8, "HAB-3 {s}", "perforacion_{s}")
box("techo", -42, -18, -28, -6, 5.8, 6.2, "Cubierta HAB-3 {s}", "perforacion_{s}")
box("cob_baja", -40.5, -16.6, -37.5, -15.6, 0, 1.1, "Literas {s}", "perforacion_{s}")
box("cob_baja", -32, -9, -30, -7.6, 0, 1.0, "Banco de laboratorio {s}", "perforacion_{s}")
box("cob_baja", -36, -13, -34.8, -11.2, 0, 1.0, "Consola {s}", "perforacion_{s}")
box("cob_alta", -66, -40, -63.6, -37.6, 0, 2.4, "Caja de muestras {s}", "perforacion_{s}")
box("cob_alta", -68.6, -36.8, -66.2, -34.4, 0, 2.4, "Caja de muestras {s}", "perforacion_{s}")
box("cob_alta", -48, -36, -45.6, -33.6, 0, 2.4, "Caja de muestras {s}", "perforacion_{s}")
box("cob_baja", -60, -31, -56, -30, 0, 1.0, "Barrera {s}", "perforacion_{s}")
el("cyl", "hielo", (-36, -29, 1.8), 0, 3.4, "Aguja de hielo {s}", "perforacion_{s}")
el("cyl", "hielo", (-22, -27, 1.3), 0, 2.8, "Aguja de hielo {s}", "perforacion_{s}")
box("cob_baja", -56, 3, -40, 4.2, 0, 1.2, "Oleoducto {s}", "perforacion_{s}")
# Oleoducto elevado: se pasa por debajo; corta las visuales largas entre plataformas glaciares
# Rack de tuberías: tres tubos apoyados sobre las vigas de cuatro pórticos (columnas + viga a 4,2-4,5 m),
# con un codo que baja al suelo en cada extremo hasta un bloque de válvulas.
box("tuberia", -62, 2.6, -28, 4.6, 4.5, 5.2, "Oleoducto elevado {s}", "perforacion_{s}")
for _x in (-60, -50, -40, -30):
    box("estructura", _x - .25, 2.6, _x + .25, 3.0, 0, 4.2, "Soporte del oleoducto {s}", "perforacion_{s}")
    box("estructura", _x - .25, 4.2, _x + .25, 4.6, 0, 4.2, "Soporte del oleoducto {s}", "perforacion_{s}")
    box("estructura", _x - .3, 2.5, _x + .3, 4.7, 4.2, 4.5, "Viga del oleoducto {s}", "perforacion_{s}")
for _x0, _x1 in ((-62.9, -61.6), (-28.4, -27.1)):
    box("estructura", _x0, 2.6, _x1, 4.6, 0, 5.2, "Bajante del oleoducto {s}", "perforacion_{s}")
box("cob_alta", -26, -1, -22, 3, 0, 2.8, "Generador {s}", "perforacion_{s}")
box("cob_alta", -21, -5.5, -18.6, -3.1, 0, 2.4, "Caja de núcleos {s}", "centro")
box("cob_alta", -50, -12, -47.6, -9.6, 0, 2.4, "Caja de muestras {s}", "perforacion_{s}")
box("contenedor", -38, -3.6, -32, -1.2, 0, 2.6, "Contenedor {s}", "perforacion_{s}", tint=1)

# ───────────────────────────── 06 · Grieta Tundra (flanco a −3 m, abierta al cielo) ─────────────────────────────
el("stairs", "escalera", (-52, -49.5, -48, -45, "N"), -3.0, 0, "Escalones de hielo {s}", "grieta_{s}")
el("ramp", "rampa", (-14, -24, -6, -15, "N"), -3.0, 0, "Rampa de salida de la grieta {s}", "grieta_{s}")
el("floor", "puente", (-31, -46, -27, -39), -0.5, 0, "Puente de hielo {s}", "grieta_{s}")
el("floor", "puente", (-19, -41, -15, -33), -0.5, 0, "Puente de hielo {s}", "grieta_{s}")
box("hielo", -67, -55.5, -65, -53.5, -3.0, -1.8, "Bloque caído {s}", "grieta_{s}")
box("hielo", -45, -51, -43, -49.4, -3.0, -1.8, "Bloque caído {s}", "grieta_{s}")
box("hielo", -36, -44.5, -34, -42.6, -3.0, -1.8, "Bloque caído {s}", "grieta_{s}")
box("hielo", -11, -31, -9, -29.4, -3.0, -1.8, "Bloque caído {s}", "grieta_{s}")

# ───────────────────────────── 07 · Muelle sur (orilla sur de la grieta, se cruza con el bando rival) ─────────────────────────────
box("edificio", -92, -59, -56, -57, 0, 2.5, "Talud de hielo {s}", "fuera")
box("edificio", -56, -59, -40, -52, 0, 7, "Depósito de combustible {s}", "fuera")
el("cyl", "tanque", (-34, -54, 2.2), 0, 5, "Tanque de combustible {s}", "muelle_sur_{s}")
el("cyl", "tanque", (-27, -55, 1.8), 0, 4.2, "Tanque de combustible {s}", "muelle_sur_{s}")
box("cob_baja", -22, -50, -18, -49, 0, 1.0, "Barrera {s}", "muelle_sur_{s}")
box("cob_alta", -13, -47, -10.6, -44.6, 0, 2.4, "Caja de muestras {s}", "muelle_sur_{s}")
box("cob_baja", -4, -30, -2, -26, 0, 1.0, "Barrera {s}", "muelle_sur_{s}")
box("edificio", -6, -59, 6, -41, 0, 7.5, "Base de la antena {s}", "fuera")
el("cyl", "deco", (0, -53, 1.1), 7, 30, "Mástil de la antena {s}", "fuera", collide=False)
el("torus", "deco", (0, -53, 4.5, .3), 22, 22, "Aro de la antena {s}", "fuera", collide=False)

# ───────────────────────────── 08 · Plataforma glaciar +3,5 m (ruta industrial) ─────────────────────────────
box("edificio", -95, 40, -72, 59, 3.5, 14, "Refinería CRIO-1 {s}", "fuera")
el("cyl", "tanque", (-86, 26, 2.6), 3.5, 11, "Tanque criogénico {s}", "glaciar_{s}")
box("cob_baja", -70, 32, -54, 33.2, 3.5, 4.7, "Rack de tuberías {s}", "glaciar_{s}")
box("deco", -70, 32, -54, 33.2, 7.6, 8.4, "Tuberías elevadas {s}", "glaciar_{s}", collide=False)
box("contenedor", -68, 20, -62, 22.4, 3.5, 6.1, "Contenedor {s}", "glaciar_{s}", tint=1)
box("contenedor", -50, 26, -47.6, 32, 3.5, 6.1, "Contenedor {s}", "glaciar_{s}", tint=0)
box("contenedor", -48, 44, -42, 46.4, 3.5, 6.1, "Contenedor {s}", "glaciar_{s}", tint=2)
box("contenedor", -48, 44, -42, 46.4, 6.1, 8.7, "Contenedor {s}", "glaciar_{s}", tint=3)
el("cyl", "hielo", (-66, 42, 1.8), 3.5, 7.5, "Aguja de hielo {s}", "glaciar_{s}")
el("cyl", "tanque", (-38, 53, 2.0), 3.5, 8, "Tanque criogénico {s}", "glaciar_{s}")
box("cob_baja", -58, 14, -54, 14.8, 3.5, 4.5, "Barrera del borde {s}", "glaciar_{s}")
# Laboratorio de testigos de hielo: ocupa la esquina sureste del glaciar, la que dominaba todo el mapa
box("edificio", -46, 14, -32, 19, 3.5, 9.5, "Laboratorio de testigos {s}", "fuera")
# Cortavientos (vallas de nieve) en el borde este del glaciar
box("cortavientos", -33.2, 27, -32.6, 43, 3.5, 7.0, "Cortavientos {s}", "glaciar_{s}")
# Caseta de bombeo: interior pequeño con puertas sur y este
box("muro", -62, 48, -61.6, 56, 3.5, 6.7, "Caseta de bombeo {s}", "glaciar_{s}")
box("muro", -54.4, 48, -54, 51, 3.5, 6.7, "Caseta de bombeo {s}", "glaciar_{s}")
box("muro", -54.4, 54, -54, 56, 3.5, 6.7, "Caseta de bombeo {s}", "glaciar_{s}")
box("muro", -62, 55.6, -54, 56, 3.5, 6.7, "Caseta de bombeo {s}", "glaciar_{s}")
box("muro", -62, 48, -59, 48.4, 3.5, 6.7, "Caseta de bombeo {s}", "glaciar_{s}")
box("muro", -56, 48, -54, 48.4, 3.5, 6.7, "Caseta de bombeo {s}", "glaciar_{s}")
box("techo", -62, 48, -54, 56, 6.7, 7.0, "Caseta de bombeo {s}", "glaciar_{s}")
box("cob_baja", -60.5, 52, -58, 53.2, 3.5, 4.6, "Bomba {s}", "glaciar_{s}")

# ───────────────────────────── 09 · Terrazas de deshielo +1,75 m y plaza norte ─────────────────────────────
el("stairs", "escalera", (-32, 20, -28, 24, "W"), 1.75, 3.5, "Escalera glaciar-terraza {s}", "terrazas_{s}")
el("ramp", "rampa", (-32, 44, -26, 50, "W"), 1.75, 3.5, "Rampa glaciar-terraza {s}", "terrazas_{s}")
el("ramp", "rampa", (-18, 16, -12, 22, "W"), 0, 1.75, "Rampa terraza-plaza {s}", "plaza_norte_{s}")
el("stairs", "escalera", (-18, 34, -15, 38, "W"), 0, 1.75, "Escalera terraza-plaza {s}", "plaza_norte_{s}")
el("cyl", "serac", (-25, 28, 1.6), 1.75, 7.5, "Serac {s}", "terrazas_{s}")
box("contenedor", -29, 32, -26.6, 38, 1.75, 4.35, "Contenedor {s}", "terrazas_{s}", tint=2)
el("cyl", "serac", (-24, 20.5, 2.0), 1.75, 10.5, "Serac {s}", "terrazas_{s}")
el("cyl", "serac", (-22, 46, 1.7), 1.75, 8.5, "Serac {s}", "terrazas_{s}")
box("cob_alta", -10, 40, -7.6, 44, 0, 2.4, "Repetidor {s}", "plaza_norte_{s}")
box("cob_baja", -14, 26, -10, 27, 0, 1.0, "Barrera {s}", "plaza_norte_{s}")
box("cob_alta", -8, 20, -3, 22.4, 0, 2.6, "Haz de tuberías {s}", "plaza_norte_{s}")
box("contenedor", -16, 50, -10, 52.4, 0, 2.6, "Contenedor {s}", "plaza_norte_{s}", tint=0)

# ───────────────────────────── 10 · Plataforma de perforación (punto de captura) ─────────────────────────────
el("cyl", "estrado", (0, 0, 10.5), 0, 0.25, "Plataforma de perforación", "centro", mirror=False)
el("cyl", "estrado", (0, 0, 9.6), 0.25, 0.5, "Plataforma de perforación", "centro", mirror=False)
el("cyl", "nucleo", (0, 0, 3.0), 0.5, 1.3, "Bancada del taladro", "centro", mirror=False)
el("cyl", "nucleo", (0, 0, 2.0), 1.3, 5.4, "TALADRO ZERO", "centro", mirror=False)
box("estructura", 3.8, 3.8, 4.6, 4.6, 0.5, 15.5, "Pata de la torre de perforación", "centro")
box("estructura", -4.6, 3.8, -3.8, 4.6, 0.5, 15.5, "Pata de la torre de perforación", "centro")
box("deco", -5, -5, 5, 5, 15.2, 15.7, "Corona de la torre", "centro", mirror=False, collide=False)
el("obox", "cob_baja", (-6.0, 5.4, 3.2, 1.0, 0.0), 0.5, 1.6, "Consola de perforación", "centro")
el("obox", "cob_baja", (6.0, 5.6, 1.0, 3.2, 0.0), 0.5, 1.6, "Consola de perforación", "centro")
box("cob_baja", -16, -8, -13, -7, 0, 1.0, "Barricada {s}", "centro")
box("cob_alta", -20, 5, -17.6, 7.4, 0, 2.4, "Caja de núcleos {s}", "centro")
box("cob_alta", -17, 7.8, -14.6, 10.2, 0, 2.4, "Caja de núcleos {s}", "centro")
el("cyl", "tanque", (-12, 12.2, 1.8), 0, 6.5, "Tanque de lodo {s}", "centro")

# ───────────────────────────── 11 · Ambientación (solo visual, sin colisión) ─────────────────────────────


def neon(color, x0, y0, x1, y1, z0, z1, name="Neón"):
    box("neon_" + color, x0, y0, x1, y1, z0, z1, name, "visual", collide=False)


neon("equipo", -78.05, -43, -77.95, -38, 3.85, 4.05, "Dintel de despliegue {s}")
neon("equipo", -90, -30.05, -85, -29.95, 3.85, 4.05, "Dintel de despliegue {s}")
neon("equipo", -95, -51.1, -78, -50.9, 6.0, 6.15, "Cornisa del hangar {s}")
neon("rojo", -0.3, -53.3, 0.3, -52.7, 29.6, 30.2, "Baliza de la antena {s}")
neon("naranja", -95, 39.9, -72, 40.1, 13.4, 13.7, "Cornisa de la refinería {s}")
neon("cian", -0.15, -10.4, 0.15, -9.6, 0.26, 0.3, "Piloto del estrado")
neon("cian", 4.65, 4.0, 4.7, 4.4, 2.0, 5.0, "Piloto de la torre")
neon("cian", -4.7, 4.0, -4.65, 4.4, 2.0, 5.0, "Piloto de la torre")
neon("naranja", -42.05, -14, -41.95, -11, 3.0, 3.15, "Puerta HAB-3 {s}")
neon("cian", -42.05, -17.5, -41.95, -6.5, 5.3, 5.45, "Franja HAB-3 {s}")
box("holo", -90, 39.8, -77, 40.0, 7.5, 11.5, "Rótulo GLACIUS {s}", "visual", collide=False)

# ───────────────────────────── Luces de trabajo (SpotLight en Roblox) ─────────────────────────────
# (x, y, z, dirección xyz, ángulo, brillo, alcance m, color hex)
LIGHTS = [
    (-86.5, -40.5, 5.8, (0, 0, -1), 140, 0.6, 9, "CFE8FF"),
    (-78.5, -40.5, 4.6, (1, 0, -.4), 110, 0.5, 10, "BFE6FF"),
    (-87.5, -29.6, 4.6, (0, 1, -.4), 110, 0.5, 10, "BFE6FF"),
    (-80, 38, 12, (.4, -1, -.6), 100, 0.45, 18, "FFC890"),
    (-35, -12, 3.6, (0, 0, -1), 140, 0.4, 6, "D6F4FF"),
    (-58, 52, 6.5, (0, 0, -1), 140, 0.4, 5, "D6F4FF"),
]
for _l in list(LIGHTS):
    x, y, z, (dx, dy, dz), *rest = _l
    LIGHTS.append((-x, -y, z, (-dx, -dy, dz), *rest))

# ───────────────────────────── Rutas (para el plano y las medidas) ─────────────────────────────
ROUTES = {
    "industrial": dict(title="Ruta A · Industrial", level="0 → +3,5 → +1,75 → 0 m", color="#F2C14E", dash=None,
        pts=[(-86.5, -40.5), (-87.5, -32), (-82.5, -27), (-80, -4), (-70, 2), (-64, 8), (-64, 14), (-55, 20), (-40, 22),
             (-32, 22), (-28, 22), (-26.5, 24.2), (-21, 24), (-18, 19), (-12, 19), (-6.5, 9)],
        text=["Patio oeste, escalera al glaciar y refinería", "a +3,5 m; baja por las terrazas al norte del punto."]),
    "central": dict(title="Ruta B · Central", level="0 m", color="#E6F4FA", dash="14 8",
        pts=[(-86.5, -40.5), (-77, -40.5), (-76, -33.5), (-72, -32.5), (-64, -33), (-52, -34), (-44, -26), (-44, -12.5), (-41, -12.5), (-37, -13.8),
             (-33, -13.8), (-28, -11.5), (-16, -4), (-9, -2)],
        text=["Mampara, radomo SKADI y el módulo HAB-3.", "El choque principal, al suroeste del punto."]),
    "grieta": dict(title="Ruta C · Grieta (flanco)", level="−3 m", color="#9FD8FF", dash="3 7",
        pts=[(-86.5, -40.5), (-93, -48), (-93, -54), (-78, -54), (-62, -51), (-52, -48.5), (-39, -45.5), (-33, -45.2),
             (-30, -42.5), (-20, -37), (-12, -33), (-10, -24), (-10, -15), (-7, -6)],
        text=["Baja por la rampa del hangar a la grieta,", "a −3 m. Sale por la rampa al sur del punto."]),
}
ALT_ROUTES = {
    "puentes": dict(color="#7FC8F0", dash="9 6",
        pts=[(-50, -30), (-50, -44), (-50, -49), (-46, -49.5), (-40, -48), (-29, -47), (-29, -38), (-29, -32)]),
    "muelle": dict(color="#9FD8FF", dash="2 6",
        pts=[(-17, -30), (-17, -42), (-12, -50), (-8, -42), (-8, -37), (-0.8, -33), (-1, -20), (2, -12)]),
}


def route_length(pts):
    return sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))


# Conexiones verticales numeradas (plano de alturas)
VERTICAL = [
    (1, (-79, 8), "Rampa de hielo al glaciar", "0 → +3,5 m"),
    (2, (-64, 11), "Escalera al glaciar", "0 → +3,5 m"),
    (3, (-30, 22), "Escalera glaciar → terraza", "+3,5 → +1,75 m"),
    (4, (-29, 47), "Rampa glaciar → terraza", "+3,5 → +1,75 m"),
    (5, (-15, 19), "Rampa terraza → plaza norte", "+1,75 → 0 m"),
    (6, (-16.5, 36), "Escalera terraza → plaza", "+1,75 → 0 m"),
    (7, (-85, -54), "Rampa del hangar a la grieta", "0 → −3 m"),
    (8, (-50, -47), "Escalones de hielo", "−3 → 0 m"),
    (9, (-10, -20), "Rampa de salida de la grieta", "−3 → 0 m"),
    (10, (-29, -42.5), "Puentes de hielo sobre la grieta", "0 m"),
    (11, (0, 0), "Plataforma de perforación", "+0,5 m"),
]

ZONE_LABELS = [
    ((-86.5, -47.5), "HANGAR ALFA", "spawn A"), ((86.5, 47.5), "HANGAR BRAVO", "spawn B"),
    ((-75, -14), "PATIO OESTE", ""), ((75, 14), "PATIO ESTE", ""),
    ((-56, 27), "GLACIAR · REFINERÍA", "+3,5 m"), ((56, -27), "GLACIAR · REFINERÍA", "+3,5 m"),
    ((-25, 42), "TERRAZAS", "+1,75 m"), ((25, -42), "TERRAZAS", "+1,75 m"),
    ((-60, -38), "PATIO DE PERFORACIÓN", ""), ((60, 38), "PATIO DE PERFORACIÓN", ""),
    ((-35, -2), "HAB-3", ""), ((35, 2), "HAB-3", ""),
    ((-49, -49.5), "GRIETA TUNDRA", "−3 m"), ((49, 49.5), "GRIETA TUNDRA", "−3 m"),
]

# Puestos de MODO ENTRENAMIENTO (en el patio oeste del equipo A)
TRAINING = dict(
    weapons=[(-93.8 + c * 1.5, -13 + r * 1.4) for r in range(10) for c in range(3)],
    dummies=[(-76, y) for y in (-27, -24, -21, -18, -15)],
    damage=(-80, -26), medic=(-91, 9),
)

if __name__ == "__main__":
    for k, r in ROUTES.items():
        L = route_length(r["pts"]); print(f"{k:12s} {L:6.1f} m  {L / SPEED:5.1f} s")
    print(len(EL), "elementos", sum(1 for e in EL if e["collide"]), "con colisión")
