"""FROST//ZERO · descripción métrica única del mapa (planos, maqueta y, después, Blender/Roblox).

Huella y escala heredadas EXACTAMENTE de El Aliviadero (último 5v5, ElAliviaderoData.luau / arena_layout.py):
  192 x 120 m  ·  1 stud = 0.28 m  ->  685.714 x 428.571 studs  ·  techo de juego 64 studs (17.92 m)
  cotas: suelo 0 m, nivel alto +6 m, nivel bajo -4 m  ·  captura r = 9 m, h = 4 m en el centro
  spawns a x = +-85.2 m (mismas 5 posiciones)  ·  velocidad de prueba 22 studs/s
Origen en el centro del punto, X este, Y norte, Z arriba, metros. Simétrico respecto a x = 0:
equipo A al oeste (x < 0), equipo B al este. Todo lo que se define con {s} se refleja al otro lado.
"""
import math

LENGTH, WIDTH = 192, 120
STUD = 1 / 0.28
SPEED = 22 * 0.28          # m/s (22 studs/s, igual que la prueba de El Aliviadero)
LID = 64 * 0.28            # 17.92 m
LEVELS = {"tunel": -4.0, "suelo": 0.0, "estrado": 1.0, "nucleo": 2.0, "alto": 6.0}
CAPTURE = dict(center=(0.0, 0.0), radius=9.0, height=4.0)
SPAWNS = {
    "A": [(-85.2, 0.0), (-87.2, 3.5), (-87.2, -3.5), (-82.9, 5.2), (-82.9, -5.2)],
    "B": [(85.2, 0.0), (87.2, 3.5), (87.2, -3.5), (82.9, 5.2), (82.9, -5.2)],
}

EL = []  # elementos


def _sub(v, side):
    return v.replace("{s}", side) if isinstance(v, str) else v


def _mirror_geo(kind, g):
    if kind in ("box", "floor", "ramp", "stairs"):
        x0, y0, x1, y1 = g[:4]
        rest = list(g[4:])
        if kind in ("ramp", "stairs"):
            rest[0] = {"E": "W", "W": "E"}.get(rest[0], rest[0])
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
        m.update(geo=_mirror_geo(kind, tuple(geo)), name=_sub(name, "B"), zone=_sub(zone, "B"), side="B")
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


# ───────────────────────────── 01 · Obra civil: perímetro y bloques fuera de juego ─────────────────────────────
box("muro", -96, 59, 96, 60, 0, 12, "Muro perimetral norte", "perimetro", mirror=False)
box("muro", -96, -60, 96, -59, 0, 12, "Muro perimetral sur", "perimetro", mirror=False)
box("muro", -96, -59, -95, 59, 0, 12, "Muro perimetral {s}", "perimetro")
# Banda sur: edificios de la instalación sobre los túneles (sin acceso). Fachadas a y = -22.
box("edificio", -95, -59, -56, -22, 0, 12, "Planta de fusión {s}", "fuera")
box("edificio", -56, -59, -30, -22, 0, 9, "Almacén criogénico {s}", "fuera")
box("edificio", -30, -59, -6, -22, 0, 14, "Ala de investigación {s}", "fuera")
box("edificio", -6, -59, 6, -22, 0, 10, "Archivo central GLACIUS", "fuera", mirror=False)
box("edificio", -95, -22, -91.5, -14, 0, 8, "Subestación {s}", "fuera")
# Banda norte central: base de la torre de comunicaciones (hito vertical)
box("edificio", -8, 42, 8, 59, 0, 7, "Base de la antena ZERO-7", "fuera", mirror=False)
el("cyl", "deco", (0, 52, 1.3), 7, 40, "Mástil de la antena", "fuera", mirror=False, collide=False)
el("torus", "deco", (0, 52, 5.5, .35), 30, 30, "Plato de la antena", "fuera", mirror=False, collide=False)
el("torus", "deco", (0, 52, 3.5, .3), 36, 36, "Anillo de la antena", "fuera", mirror=False, collide=False)
# Torres de refrigeración: rompen el eje spawn -> punto
el("cyl", "edificio", (-56, 0, 5.5), 0, 16, "Torre de refrigeración {s}", "fuera")

# ───────────────────────────── 02 · Suelos transitables ─────────────────────────────
HOLES = [(-30, -22, -22, -16), (-16, -22, -11, -18), (22, -22, 30, -16), (11, -22, 16, -18)]
for r in rect_subtract((-56, -22, 56, 20), HOLES):
    el("floor", "suelo", r, -.4, 0, "Explanada del reactor", "central", mirror=False)
el("floor", "suelo", (-16, 20, 16, 42), -.4, 0, "Explanada norte", "norte", mirror=False)
el("floor", "suelo", (-95, -14, -80, 14), -.4, 0, "Hangar de despliegue {s}", "spawn_{s}")
el("floor", "suelo", (-91.5, -22, -80, -14), -.4, 0, "Acceso a la rampa {s}", "contencion_{s}")
el("floor", "suelo", (-80, -22, -56, 20), -.4, 0, "Patio de contención {s}", "contencion_{s}")
el("floor", "suelo", (-95, 14, -80, 20), -.4, 0, "Salida norte {s}", "carga_{s}")
el("floor", "suelo", (-95, 20, -16, 59), -.4, 0, "Patio de carga {s}", "carga_{s}")

# ───────────────────────────── 03 · Hangar de despliegue (spawn) ─────────────────────────────
box("muro", -95, 14, -90, 14.6, 0, 6, "Hangar {s}", "spawn_{s}")
box("muro", -84, 14, -80, 14.6, 0, 6, "Hangar {s}", "spawn_{s}")
box("muro", -95, -14.6, -91, -14, 0, 6, "Hangar {s}", "spawn_{s}")
box("muro", -85, -14.6, -80, -14, 0, 6, "Hangar {s}", "spawn_{s}")
box("muro", -80.6, 3, -80, 14.6, 0, 6, "Hangar {s}", "spawn_{s}")
box("muro", -80.6, -14.6, -80, -3, 0, 6, "Hangar {s}", "spawn_{s}")
box("muro", -80.6, 14.6, -80, 20.3, 0, 4.5, "Hangar {s}", "spawn_{s}")
box("techo", -95, -14.6, -80, 14.6, 6, 6.6, "Cubierta del hangar {s}", "spawn_{s}")
box("muro", -75.4, -6, -74.6, 6, 0, 4, "Mampara de despliegue {s}", "contencion_{s}")
box("deco", -94.6, -9, -93.8, 9, 1, 4, "Taquillas y armería {s}", "spawn_{s}", collide=False)
box("holo", -90.5, -1.6, -88.5, 1.6, 0, 1.1, "Mesa holográfica {s}", "spawn_{s}")
# Caseta de la rampa de servicio (lleva al túnel)
box("muro", -91.9, -22, -91.5, -14.6, 0, 3.6, "Caseta de rampa {s}", "contencion_{s}")
box("muro", -85, -22, -84.6, -14.6, 0, 3.6, "Caseta de rampa {s}", "contencion_{s}")
box("techo", -91.9, -22, -84.6, -14.6, 3.6, 4, "Caseta de rampa {s}", "contencion_{s}")

# ───────────────────────────── 04 · Patio de contención (salida central) ─────────────────────────────
box("cob_baja", -68, 8, -65, 9, 0, 1, "Barrera {s}", "contencion_{s}")
box("cob_baja", -68, -9, -65, -8, 0, 1, "Barrera {s}", "contencion_{s}")
box("cob_alta", -66, -17, -63.5, -14.5, 0, 2.4, "Caja de transporte {s}", "contencion_{s}")
box("cob_alta", -64, 13, -61.5, 15.5, 0, 2.4, "Caja de transporte {s}", "contencion_{s}")
# Muro de contención norte (separa ruta industrial y central). Huecos: D1 (-64..-60) y la torre de control.
box("muro", -80, 19.7, -64, 20.3, 0, 4.5, "Muro de contención {s}", "contencion_{s}")
box("muro", -60, 19.7, -37, 20.3, 0, 4.5, "Muro de contención {s}", "contencion_{s}")
box("muro", -24, 19.7, -7, 20.3, 0, 4.5, "Muro de contención {s}", "central")
box("deco", -7.6, 19.4, -6.4, 20.6, 0, 9, "Pórtico del reactor", "central", collide=True)
box("deco", -7.6, 19.4, 7.6, 20.6, 8, 9, "Pórtico del reactor (dintel)", "central", mirror=False, collide=False)

# ───────────────────────────── 05 · Explanada del reactor (ruta central) ─────────────────────────────
# Laboratorio criogénico: interior para corta distancia, puertas O, E y N
box("muro", -46, -22, -45.6, -17, 0, 4.5, "Laboratorio criogénico {s}", "central")
box("muro", -46, -14, -45.6, -10, 0, 4.5, "Laboratorio criogénico {s}", "central")
box("muro", -32.4, -22, -32, -17, 0, 4.5, "Laboratorio criogénico {s}", "central")
box("muro", -32.4, -14, -32, -10, 0, 4.5, "Laboratorio criogénico {s}", "central")
box("muro", -46, -10.4, -41, -10, 0, 4.5, "Laboratorio criogénico {s}", "central")
box("muro", -37, -10.4, -32, -10, 0, 4.5, "Laboratorio criogénico {s}", "central")
box("techo", -46, -22, -32, -10, 4.5, 5, "Laboratorio criogénico {s}", "central")
box("cob_baja", -43, -20, -41, -16, 0, 1, "Banco de laboratorio {s}", "central")
box("cob_baja", -37, -19, -35, -13, 0, 1, "Banco de laboratorio {s}", "central")
box("cob_alta", -44, -12.5, -42, -11, 0, 2.4, "Armario criogénico {s}", "central")
box("cob_alta", -40, 4, -34, 10, 0, 2.4, "Generador G-1 {s}", "central")
box("cob_baja", -28, -6, -25, -5, 0, 1, "Barrera {s}", "central")
box("cob_baja", -50, 12, -48, 15, 0, 1, "Barrera {s}", "central")
box("cob_alta", -22, 8, -19.5, 10.5, 0, 2.4, "Caja de transporte {s}", "central")
box("cob_baja", -46, -4, -44, -1, 0, 1, "Consola de campo {s}", "central")
# Grieta: el suelo se hundió sobre el túnel (bajada de 4 m, solo de ida)
box("cob_baja", -29, -19, -26, -17.5, -4, -3, "Escombros de la grieta {s}", "tunel_{s}")
box("cob_baja", -16.4, -22, -16, -18, 0, 1.1, "Pretil del pozo {s}", "central")
box("cob_baja", -11, -22, -10.6, -18, 0, 1.1, "Pretil del pozo {s}", "central")

# ───────────────────────────── 06 · Torre de control (dos plantas, 0 m y +6 m) ─────────────────────────────
# Planta baja: paso interior N-S entre ruta industrial y central. Planta alta: ventanal hacia el punto.
box("muro", -34, 16, -33.6, 22, 0, 9.5, "Torre de control {s}", "central")
box("muro", -34, 22, -33.6, 26, 0, 6, "Torre de control {s}", "central")
box("muro", -34, 25.4, -33.6, 26, 6, 9.5, "Torre de control {s}", "central")
box("muro", -24.4, 16, -24, 26, 0, 6, "Torre de control {s}", "central")
box("muro", -34, 16, -31, 16.4, 0, 6, "Torre de control {s}", "central")
box("muro", -27, 16, -24, 16.4, 0, 6, "Torre de control {s}", "central")
box("muro", -31, 16, -27, 16.4, 3.2, 6, "Torre de control {s}", "central")
box("muro", -34, 25.6, -31, 26, 0, 9.5, "Torre de control {s}", "central")
box("muro", -27, 25.6, -24, 26, 0, 9.5, "Torre de control {s}", "central")
box("muro", -31, 25.6, -27, 26, 3.2, 6, "Torre de control {s}", "central")
el("floor", "alto", (-34, 16, -24, 26), 5.6, 6, "Sala de control (planta alta) {s}", "alto_{s}")
box("cob_baja", -34, 16, -24, 16.4, 6, 7.1, "Ventanal sur {s}", "alto_{s}")
box("cob_baja", -24.4, 16.4, -24, 25.6, 6, 7.1, "Ventanal este {s}", "alto_{s}")
box("cob_alta", -31, 20, -28, 22, 6, 7.2, "Pupitre de control {s}", "alto_{s}")
for px, py in ((-33.8, 16.2), (-24.2, 16.2), (-29, 16.2), (-24.2, 21)):
    box("deco", px - .2, py - .2, px + .2, py + .2, 7.1, 9.5, "Montante del ventanal {s}", "alto_{s}")
box("techo", -34.3, 15.7, -23.7, 26.3, 9.5, 10, "Cubierta de la torre {s}", "alto_{s}")
el("stairs", "escalera", (-37, 12, -34, 22, "N"), 0, 6, "Escalera exterior de la torre {s}", "alto_{s}")
el("floor", "alto", (-37, 22, -34, 26), 5.6, 6, "Rellano de la torre {s}", "alto_{s}")
box("holo", -33.5, 16.5, -30.5, 16.7, 7.4, 9.2, "Pantalla holográfica {s}", "alto_{s}", collide=False)

# ───────────────────────────── 07 · Patio de carga (ruta industrial) ─────────────────────────────
el("floor", "alto", (-79, 54, -20, 57), 5.6, 6, "Pasarela norte {s}", "alto_{s}")
box("cob_baja", -79, 53.85, -31, 54, 6, 7.1, "Baranda de pasarela {s}", "alto_{s}")
box("cob_baja", -27, 53.85, -20, 54, 6, 7.1, "Baranda de pasarela {s}", "alto_{s}")
box("cob_baja", -20.15, 54, -20, 57, 6, 7.1, "Baranda de pasarela {s}", "alto_{s}")
el("stairs", "escalera", (-79, 42, -76, 52, "N"), 0, 6, "Escalera de la pasarela {s}", "alto_{s}")
el("floor", "alto", (-79, 52, -76, 54), 5.6, 6, "Rellano de la pasarela {s}", "alto_{s}")
el("floor", "alto", (-31, 26, -27, 54), 5.6, 6, "Puente grúa {s}", "alto_{s}")
box("cob_baja", -31.15, 26, -31, 54, 6, 7.1, "Baranda del puente {s}", "alto_{s}")
box("cob_baja", -27, 26, -26.85, 54, 6, 7.1, "Baranda del puente {s}", "alto_{s}")
for yy in (38, 50):  # pórticos de la grúa (pilares = cobertura en el patio)
    box("cob_alta", -32.6, yy, -31.4, yy + 1.2, 0, 13, "Pilar de la grúa {s}", "carga_{s}")
    box("cob_alta", -26.6, yy, -25.4, yy + 1.2, 0, 13, "Pilar de la grúa {s}", "carga_{s}")
    box("deco", -33, yy - .2, -25, yy + 1.4, 12, 13.4, "Viga de la grúa {s}", "carga_{s}", collide=False)
box("deco", -33, 26, -32.4, 56, 12.6, 13.4, "Carril de la grúa {s}", "carga_{s}", collide=False)
box("deco", -25.6, 26, -25, 56, 12.6, 13.4, "Carril de la grúa {s}", "carga_{s}", collide=False)
box("contenedor", -72, 30, -65.9, 32.5, 0, 2.6, "Contenedor K1 {s}", "carga_{s}", tint=0)
box("contenedor", -58, 34, -45.8, 36.5, 0, 5.2, "Contenedores K2 (doble) {s}", "carga_{s}", tint=1)
box("contenedor", -50, 23.9, -47.5, 30, 0, 2.6, "Contenedor K3 {s}", "carga_{s}", tint=2)
box("contenedor", -44, 44, -37.9, 46.5, 0, 2.6, "Contenedor K4 {s}", "carga_{s}", tint=0)
box("contenedor", -24, 32, -21.5, 44.2, 0, 5.2, "Contenedores K5 (doble) {s}", "carga_{s}", tint=1)
box("contenedor", -42, 27, -35.9, 29.5, 0, 2.6, "Contenedor K6 {s}", "carga_{s}", tint=2)
el("cyl", "tanque", (-66, 47, 3.2), 0, 10, "Tanque criogénico {s}", "carga_{s}")
el("cyl", "tanque", (-57.5, 47, 3.2), 0, 10, "Tanque criogénico {s}", "carga_{s}")
box("cob_alta", -40, 37, -37.5, 40.5, 0, 2.4, "Carretilla de carga {s}", "carga_{s}")
box("cob_baja", -63, 25, -60, 25.8, 0, 1, "Barrera {s}", "carga_{s}")
box("cob_baja", -72, 40, -69, 40.8, 0, 1, "Barrera {s}", "carga_{s}")
box("cob_baja", -19, 25, -16, 25.8, 0, 1, "Barrera {s}", "carga_{s}")
box("cob_baja", -90, 30, -87, 31, 0, 1, "Barrera {s}", "carga_{s}")

# ───────────────────────────── 08 · Explanada norte (convergencia de la ruta industrial) ─────────────────────────────
box("cob_alta", -3, 27, 3, 33, 0, 3.5, "Transformador T-0", "norte", mirror=False)
box("cob_baja", -12, 36, -9, 36.8, 0, 1, "Barrera {s}", "norte")
box("cob_baja", -5, 13.5, -2, 14.3, 0, 1.1, "Escudo antiexplosión N {s}", "central")

# ───────────────────────────── 09 · NÚCLEO ZERO (punto de captura) ─────────────────────────────
el("cyl", "estrado", (0, 0, 10), 0, .5, "Escalón del estrado", "central", mirror=False)
el("cyl", "estrado", (0, 0, 9), 0, 1, "Estrado del núcleo (+1 m)", "central", mirror=False)
el("cyl", "anillo", (0, 0, 5), 0, 1.5, "Escalón del anillo", "central", mirror=False)
el("cyl", "anillo", (0, 0, 4), 0, 2, "Anillo del núcleo (+2 m)", "central", mirror=False)
el("cyl", "nucleo", (0, 0, 1.8), 0, LID, "Columna de energía", "central", mirror=False)
for k, z in enumerate((9, 12.5, 15.5)):
    el("torus", "neon_cian", (0, 0, 5.2 - k * 1.0, .22), z, z, "Anillo de contención", "central", mirror=False,
       collide=False)
for ang in (0, 90, 180, 270):  # consolas bajas sobre el estrado (tangentes al anillo)
    a = math.radians(ang)
    el("obox", "cob_baja", (6.5 * math.cos(a), 6.5 * math.sin(a), 3, .8, a + math.pi / 2), 1, 2,
       "Consola del núcleo", "central", mirror=False)
PUMP_H, PANEL_ANGLES, PANEL_R, PANEL_W, PANEL_TOP = 4.6, (60, 120), 7.0, 3.2, 3.6
CROWN = dict(r0=13.0, r1=15.0, z0=4.6, z1=6.0, n=32)
for sx in (-1, 1):  # intercambiadores de calor en las diagonales
    for sy in (-1, 1):
        box("cob_alta", sx * 10.5 - 2, sy * 10.5 - 2, sx * 10.5 + 2, sy * 10.5 + 2, 0, PUMP_H,
            "Intercambiador de calor", "central", mirror=False)
        a = math.atan2(sy, sx)
        el("obox", "deco", (7 * math.cos(a), 7 * math.sin(a), 11, .7, a), 10.6, 11.3, "Brazo de contención",
           "central", mirror=False, collide=False)
# Corona de contención: aro de acero apoyado en los cuatro intercambiadores. Por encima del combate a pie,
# pero tapa a cada torre de control la mitad lejana del punto.
for j in range(CROWN["n"]):
    a = (j + .5) * math.tau / CROWN["n"]
    rm = (CROWN["r0"] + CROWN["r1"]) / 2
    el("obox", "corona", (rm * math.cos(a), rm * math.sin(a), 2 * rm * math.tan(math.pi / CROWN["n"]) * 1.03,
                          CROWN["r1"] - CROWN["r0"], a + math.pi / 2), CROWN["z0"], CROWN["z1"],
       "Corona de contención", "central", mirror=False)
for ang in PANEL_ANGLES:  # paneles de blindaje sobre el estrado: sombra frente a las torres de control
    a = math.radians(ang)
    el("obox", "cob_alta", (PANEL_R * math.cos(a), PANEL_R * math.sin(a), PANEL_W, .5, a + math.pi / 2), 1, PANEL_TOP,
       "Panel de blindaje del núcleo", "central", mirror=False)
for ang in (155, 205):  # escudos bajos exteriores
    a = math.radians(ang)
    el("obox", "cob_baja", (17 * math.cos(a), 17 * math.sin(a), 3, .6, a + math.pi / 2), 0, 1.1,
       "Escudo antiexplosión {s}", "central")

# ───────────────────────────── 10 · Túneles de mantenimiento (ruta subterránea, -4 m) ─────────────────────────────
el("ramp", "rampa", (-91, -30, -85, -14, "N"), -4, 0, "Rampa de servicio {s}", "tunel_{s}")
TUNNEL_FLOORS = []


def tunnel(x0, y0, x1, y1, name, zone="tunel_{s}", mirror=True):
    el("floor", "tunel", (x0, y0, x1, y1), -4.4, -4, name, zone, mirror=mirror)


tunnel(-91, -36, -50, -30, "Galería de cables {s}")
tunnel(-50, -46, -36, -26, "Sala de bombas {s}")
tunnel(-36, -34, -6, -28, "Colector norte {s}")
tunnel(-30, -28, -22, -22, "Paso de la grieta {s}")
tunnel(-30, -22, -22, -16, "Fondo de la grieta {s}")
tunnel(-44, -48, -38, -46, "Paso a la bóveda {s}")
tunnel(-44, -54, -10, -48, "Colector sur {s}")
tunnel(-6, -40, 6, -26, "Distribuidor central", "tunel_c", mirror=False)
tunnel(-3, -44, 3, -40, "Paso de la bóveda", "tunel_c", mirror=False)
tunnel(-10, -56, 10, -44, "Bóveda de servidores", "tunel_c", mirror=False)
el("stairs", "escalera", (-16, -28, -11, -18, "N"), -4, 0, "Pozo de acceso {s}", "tunel_{s}")
box("muro", -2, -35, 2, -31, -4, 0, "Pilar del distribuidor", "tunel_c", mirror=False)
el("cyl", "cob_alta", (-46, -32, 1.4), -4, -1.4, "Bomba de achique {s}", "tunel_{s}")
el("cyl", "cob_alta", (-40, -40, 1.4), -4, -1.4, "Bomba de achique {s}", "tunel_{s}")
box("cob_baja", -44, -38, -42, -36, -4, -3, "Colector de válvulas {s}", "tunel_{s}")
box("cob_baja", -70, -36, -68, -33, -4, -3, "Bobinas de cable {s}", "tunel_{s}")
box("cob_baja", -24, -54, -22, -51, -4, -3, "Bobinas de cable {s}", "tunel_{s}")
box("cob_alta", -7, -53, -5, -47, -4, -1.6, "Rack de servidores {s}", "tunel_c")
box("cob_baja", -1.5, -51, 1.5, -50, -4, -3, "Consola de la bóveda", "tunel_c", mirror=False)


def tunnel_cells():
    """Celdas de 1 m del suelo del túnel (incluye rampa y pozo)."""
    cells = set()
    for e in EL:
        if e["role"] in ("tunel",) or (e["zone"].startswith("tunel") and e["kind"] in ("ramp", "stairs")):
            x0, y0, x1, y1 = e["geo"][:4]
            for x in range(math.floor(x0), math.ceil(x1)):
                for y in range(math.floor(y0), math.ceil(y1)):
                    cells.add((x, y))
    return cells


def tunnel_walls():
    """Muros de 1 m alrededor de la red de túneles (de -4 a 0 m), fusionados en tramos."""
    cells = tunnel_cells()
    edge = set()
    for (x, y) in cells:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                n = (x + dx, y + dy)
                if n not in cells:
                    edge.add(n)
    runs = []
    for y in sorted({c[1] for c in edge}):
        xs = sorted(c[0] for c in edge if c[1] == y)
        start = prev = xs[0]
        for x in xs[1:] + [None]:
            if x is not None and x == prev + 1:
                prev = x; continue
            runs.append((start, y, prev + 1, y + 1))
            if x is not None:
                start = prev = x
    return runs


# ───────────────────────────── 11 · Ambientación (solo visual) ─────────────────────────────
NEON = []


def neon(color, x0, y0, x1, y1, z0, z1, name="Neón"):
    box("neon_" + color, x0, y0, x1, y1, z0, z1, name, "visual", collide=False)


neon("cian", -80.1, -14, -79.9, -3, 5.4, 5.7, "Franja del hangar {s}")
neon("cian", -80.1, 3, -79.9, 14, 5.4, 5.7, "Franja del hangar {s}")
neon("cian", -80.15, -3, -79.85, 3, 4.6, 5.0, "Dintel de despliegue {s}")
neon("rojo", -46.1, -21, -45.9, -10.6, 4.1, 4.3, "Luz de emergencia del laboratorio {s}")
neon("naranja", -79, 56.9, -20, 57.1, 6.9, 7.1, "Balizas de la pasarela {s}")
neon("cian", -34.1, 16.1, -23.9, 16.3, 9.2, 9.4, "Cornisa de la torre {s}")
neon("rojo", -90.9, -36, -50, -35.8, -0.9, -.7, "Luces de emergencia del túnel {s}")
neon("rojo", -36, -34, -6, -33.8, -0.9, -.7, "Luces de emergencia del túnel {s}")
neon("rojo", -44, -54, -10, -53.8, -0.9, -.7, "Luces de emergencia del túnel {s}")
neon("naranja", -56.1, -59, -55.9, -22, 10.5, 11, "Cornisa de la planta {s}")
neon("cian", -30, -22.1, -6, -21.9, 12.5, 13, "Rótulo GLACIUS {s}")
neon("naranja", -66, 43.6, -57.5, 43.8, 8, 8.3, "Rótulo CRIO-01 {s}")
neon("cian", -6.4, 19.6, -5.6, 20.4, 8.2, 8.9, "Pórtico (baliza) {s}")
box("holo", -55, -21.9, -47, -21.7, 4, 7.5, "Pantalla holográfica GLACIUS {s}", "visual", collide=False)
box("holo", -95, 30, -94.8, 38, 4, 8, "Pantalla de alerta {s}", "visual", collide=False)

# ───────────────────────────── Rutas (para el plano y las medidas) ─────────────────────────────
ROUTES = {
    "industrial": dict(title="Ruta A · Industrial", level="0 m / +6 m", color="#F2C14E", dash=None,
        pts=[(-85.2, 0), (-87, 12), (-87, 19), (-75, 27), (-61, 32), (-45, 32.5), (-34, 32), (-27, 29.5),
             (-14, 26.5), (-6.5, 22), (-4.5, 7.8)],
        text=["Patio de carga con contenedores, tanques", "y grúa. Media distancia y pasarela a +6 m."]),
    "central": dict(title="Ruta B · Central", level="0 m → +1/+2 m", color="#E6F4FA", dash="14 8",
        pts=[(-85.2, 0), (-78, 0), (-76.5, 8), (-62, 7), (-50, 7), (-44, 2), (-30, 1.5), (-9, 1.2)],
        text=["Salida tras la mampara, torre de frío y", "laboratorio. El choque principal."]),
    "subterranea": dict(title="Ruta C · Subterránea", level="−4 m", color="#B49CFF", dash="3 7",
        pts=[(-85.2, 0), (-88, -10), (-88, -14), (-88, -33), (-50, -33), (-43, -31), (-13.5, -31),
             (-13.5, -18), (-6.5, -6.2)],
        text=["Túneles de mantenimiento a −4 m.", "Sale por el pozo, al sur del punto."]),
}
ALT_ROUTES = {
    "pasarela": dict(color="#3FD6CF", dash="9 6",
        pts=[(-87, 19), (-80, 38), (-77.5, 42), (-77.5, 55.5), (-29, 55.5), (-29, 26), (-29, 21)]),
    "boveda": dict(color="#B49CFF", dash="2 6",
        pts=[(-43, -36), (-41, -47), (-41, -51), (-10, -51), (0, -50), (10, -51), (41, -51), (41, -47),
             (43, -36), (36, -31), (13.5, -31), (13.5, -18), (6.5, -6.2)]),
}


def route_length(pts):
    return sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))


# Conexiones verticales numeradas (plano de alturas)
VERTICAL = [
    (1, (-77.5, 47), "Escalera de la pasarela", "0 → +6 m"),
    (2, (-29, 40), "Puente grúa sobre el patio", "+6 m"),
    (3, (-35.5, 14), "Escalera exterior de la torre", "0 → +6 m"),
    (4, (-29, 21), "Sala de control, ventanal al punto", "+6 m"),
    (5, (-88, -22), "Rampa de servicio (hangar → túnel)", "0 → −4 m"),
    (6, (-26, -19), "Grieta: caída al túnel, solo bajada", "0 → −4 m"),
    (7, (-13.5, -24), "Pozo de acceso al sur del punto", "−4 → 0 m"),
    (8, (0, 0), "Estrado +1 m y anillo del núcleo +2 m", "+1 / +2 m"),
    (9, (0, -50), "Bóveda: cruce subterráneo entre bandos", "−4 m"),
    (10, (0, -33), "Distribuidor central bajo el punto", "−4 m"),
]

ZONE_LABELS = [
    ((-87.5, -9.5), "HANGAR ALFA", "spawn A"), ((87.5, -9.5), "HANGAR BRAVO", "spawn B"),
    ((-48, 52), "PATIO DE CARGA", ""), ((48, 52), "PATIO DE CARGA", ""),
    ((-68, -19.5), "CONTENCIÓN", ""), ((68, -19.5), "CONTENCIÓN", ""),
    ((0, 38.5), "EXPLANADA NORTE", ""), ((-39, -7.5), "LAB. B-2", ""), ((39, -7.5), "LAB. B-2", ""),
    ((-75.5, -45), "BLOQUE SUR", ""), ((-75.5, -49.5), "túneles debajo, −4 m", ""),
]

if __name__ == "__main__":
    for k, r in ROUTES.items():
        L = route_length(r["pts"]); print(f"{k:12s} {L:6.1f} m  {L / SPEED:5.1f} s")
    print(len(EL), "elementos ·", len(tunnel_walls()), "tramos de muro de túnel")
