"""FROST//ZERO · DESHIELO (prueba) · genera src/server/Maps/FrostDeshieloData.luau desde planos/deshielo_layout.py.

python -I make_deshielo_data.py
  - igual que make_frost_data.py de FROST//ZERO (texturas: las mismas imágenes subidas, FrostZero/hq/roblox/FZ_texturas.json),
    más Data.Hazards (volúmenes mortales de los pozos) y Data.Blockers (tapas invisibles de los edificios del borde);
  - colisión invisible: cada elemento con colisión del trazado (las dos mitades, ya reflejadas x -> -x), incluido el
    terreno orgánico (franjas y losas giradas sobre los bordes de la meseta, las lenguas y la grieta);
    rampas y escaleras como WedgePart (lado alto en +Z local), cilindros de pie, cajas giradas;
  - anillo del punto (48 segmentos cian sobre el estrado), volumen de captura, spawns, luces y entrenamiento;
  - Data.Materials: aspecto de cada material de las mallas FZ__<Material>__<código><n>.
Marco Roblox: X = este, Y = arriba, Z = sur; 1 stud = 0,28 m; origen en el centro del punto, suelo a y = 0.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "planos"))
import deshielo_layout as L  # noqa: E402

ROOT = os.path.normpath(os.path.join(HERE, "..", "..", "..", ".."))
OUT = os.path.join(ROOT, "src", "server", "Maps", "FrostDeshieloData.luau")
FZ_HQ = os.path.join(HERE, "..", "..", "FrostZero", "hq")
S = 1 / 0.28


def f(v):
    r = round(v, 3)
    return "0" if r == 0 else ("%g" % r)


def v3(x, y, z):
    return "Vector3.new(%s, %s, %s)" % (f(x), f(y), f(z))


def rb(x, y, z):
    """Plano (m: x este, y norte, z arriba) -> studs Roblox."""
    return (x * S, z * S, -y * S)


def cf(p, X=(1, 0, 0), Y=(0, 1, 0), Z=(0, 0, 1)):
    if X == (1, 0, 0) and Y == (0, 1, 0) and Z == (0, 0, 1):
        return "CFrame.new(%s, %s, %s)" % tuple(f(c) for c in p)
    m = [X[0], Y[0], Z[0], X[1], Y[1], Z[1], X[2], Y[2], Z[2]]
    return "CFrame.new(%s)" % ", ".join(f(c) for c in list(p) + m)


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def unit(a):
    n = math.sqrt(sum(c * c for c in a))
    return tuple(c / n for c in a)


MAT = {  # rol del trazado -> material de la colisión (sonido de pasos / impactos)
    "suelo": "Snow", "glaciar": "Snow", "terraza": "Snow", "grieta": "Glacier", "puente": "Ice", "estrado": "DiamondPlate",
    "rampa": "Snow", "escalera": "Ice", "hielo": "Ice", "serac": "Ice", "muro": "Metal", "edificio": "Metal",
    "techo": "Metal", "estructura": "Metal", "contenedor": "Metal", "tanque": "Metal", "tuberia": "Metal",
    "cob_alta": "Metal", "cob_baja": "Metal", "vehiculo": "Metal", "nucleo": "Metal", "radomo": "Metal",
    "cortavientos": "Metal", "holo": "Glass", "limite": "Concrete",
    "pozo": "Glacier", "pozo_fondo": "Slate", "plataforma": "DiamondPlate",
    "pasarela": "DiamondPlate", "pasarela_baranda": "Metal", "pasarela_maquina": "Metal", "andamio": "Fabric",
    "grua": "DiamondPlate",
}

solids = []


def solid(p, size, mat, X=(1, 0, 0), Y=(0, 1, 0), Z=(0, 0, 1), shape=None):
    extra = ""
    if shape == "cylinder":
        extra = ", cylinder = true"
    elif shape == "wedge":
        extra = ", wedge = true"
    elif shape == "ball":
        extra = ", ball = true"
    solids.append("\t{ cframe = %s, size = %s, material = Enum.Material.%s%s }," % (cf(p, X, Y, Z), v3(*size), mat, extra))


def cylinder(cx, cy, r, z0, z1, mat):
    # Cilindro de pie: el eje del Part (X) apunta arriba.
    solid(rb(cx, cy, (z0 + z1) / 2), ((z1 - z0) * S, 2 * r * S, 2 * r * S), mat, X=(0, 1, 0), Y=(-1, 0, 0), Z=(0, 0, 1),
          shape="cylinder")


for e in L.EL:
    if not e["collide"]:
        continue
    k, g, role, z0, z1 = e["kind"], e["geo"], e["role"], e["z0"], e["z1"]
    mat = MAT.get(role, "Metal")
    if k in ("box", "floor"):
        x0, y0, x1, y1 = g
        solid(rb((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), ((x1 - x0) * S, (z1 - z0) * S, (y1 - y0) * S), mat)
    elif k == "obox":
        cx, cy, w, d, a = g
        c, s = math.cos(a), math.sin(a)
        solid(rb(cx, cy, (z0 + z1) / 2), (w * S, (z1 - z0) * S, d * S), mat, X=(c, 0, -s), Y=(0, 1, 0), Z=(s, 0, c))
    elif k == "cyl":
        cx, cy, r = g
        if role == "radomo":   # tambor de 4 m y cúpula semiesférica encima
            cylinder(cx, cy, r, z0, z0 + 4, mat)
            solid(rb(cx, cy, z0 + 4), (2 * r * S,) * 3, mat, shape="ball")
        elif role in ("serac", "hielo"):   # cristales que se afilan: dos tramos cada vez más finos
            h = z1 - z0
            cylinder(cx, cy, r * .8, z0, z0 + h * .5, mat)
            cylinder(cx, cy, r * .42, z0 + h * .5, z0 + h * .85, mat)
        else:
            cylinder(cx, cy, r, z0, z1, mat)
    elif k in ("ramp", "stairs"):
        x0, y0, x1, y1, d = g
        up = {"N": (0, 1), "S": (0, -1), "E": (1, 0), "W": (-1, 0)}[d]
        Z = (up[0], 0, -up[1])                     # lado alto de la cuña (+Z local) hacia arriba de la rampa
        X = cross((0, 1, 0), Z)
        length = (y1 - y0) if d in "NS" else (x1 - x0)
        width = (x1 - x0) if d in "NS" else (y1 - y0)
        solid(rb((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (width * S, (z1 - z0) * S, length * S), mat,
              X=X, Y=(0, 1, 0), Z=Z, shape="wedge")
    else:
        raise SystemExit("tipo sin colisión conocida: %s" % k)

# Anillo del punto: 48 segmentos sobre el estrado (+0,5 m), radio 9 m.
R = L.CAPTURE["radius"] * S
ring = []
top = L.LEVELS["estrado"] * S
for i in range(48):
    a = (i + .5) / 48 * math.tau
    p = (R * math.cos(a), top + .1, R * math.sin(a))
    Z = (math.cos(a), 0, math.sin(a))      # hacia fuera
    X = cross((0, 1, 0), Z)
    ring.append("\t{ cframe = %s, size = %s }," % (cf(p, X, (0, 1, 0), Z), v3(3.741, .304, 1.286)))

spawn_lines = []
for team in "AB":
    fx, fy = L.SPAWN_FACING[team]
    pts = ", ".join("{%s, 0, %s}" % (f(x * S), f(-y * S)) for x, y in L.SPAWNS[team])
    spawn_lines.append("\t%s = { facing = %s, points = { %s } }," % (team, v3(fx, 0, -fy), pts))

lights = []
for x, y, z, (dx, dy, dz), ang, bri, rng, hexc in L.LIGHTS:
    look = unit((dx, dz, -dy))
    Z = tuple(-c for c in look)
    ref = (0, 0, 1) if abs(look[1]) > .99 else (0, 1, 0)
    X = unit(cross(ref, Z))
    Y = cross(Z, X)
    lights.append("\t{ cframe = %s, angle = %d, brightness = %s, range = %s, color = Color3.fromHex(\"%s\") }," % (
        cf(rb(x, y, z), X, Y, Z), ang, f(bri), f(rng * S), hexc))

T = L.TRAINING


def plan_list(pts):
    return ", ".join("{%s, %s}" % (f(x), f(y)) for x, y in pts)


MATERIALS = [  # (malla, material Roblox, color, neón)
    ("Nieve", "Snow", "E8EFF5", False), ("Hielo", "Glacier", "8FC9E4", False), ("HieloOscuro", "Ice", "5E8FAE", False),
    ("HieloMarino", "Glacier", "B9DDEB", False), ("Roca", "Slate", "4E5664", False),
    ("Panel", "Metal", "C9CED4", False), ("Acero", "Metal", "2C333B", False), ("Placa", "DiamondPlate", "5A6068", False),
    ("Peligro", "SmoothPlastic", "E2862A", False), ("Tanque", "Metal", "D7DEE4", False), ("Vidrio", "Glass", "1C2A34", False),
    ("Contenedor0", "Metal", "A84A35", False), ("Contenedor1", "Metal", "3A6688", False),
    ("Contenedor2", "Metal", "B98530", False), ("Contenedor3", "Metal", "D4D9DD", False),
    ("Ventana", "Neon", "FFD9A8", True), ("Neon_Cian", "Neon", "56DEFF", True), ("Neon_Rojo", "Neon", "FF3B30", True),
    ("Neon_Naranja", "Neon", "FF963C", True), ("Neon_Equipo", "Neon", "00C8FF", True),
    ("Neon_EquipoB", "Neon", "FF3CAA", True), ("PanelOcre", "Metal", "C98A4B", False),
]

out = []
w = out.append
w("--!strict")
w("")
w("-- GENERATED by assets-source/maps/FrostDeshielo/hq/make_deshielo_data.py from planos/deshielo_layout.py (do not edit by hand).")
w("-- FROST//ZERO · DESHIELO (test rework of FROST//ZERO): the same station with deadly pits on the routes, a drill")
w("-- platform and a compressor hut to climb, and double-jump shortcuts for the CORREDOR. Studs, relative to the")
w("-- centre of the drill platform at ground level (y = 0; the crevasse floor sits at -10.7, the glacier shelf at +12.5);")
w("-- X = east, Y = up, Z = south. Mirror-symmetric collision: team B's half is team A's reflected X -> -X (west/east);")
w("-- the meshes draw both halves whole, each with its own look.")
w("")
w("local Data = {}")
w("")
w("Data.StudsPerMetre = 1 / 0.28 -- 1 stud = 0.28 m")
w("Data.Footprint = Vector3.new(685.714, 64, 428.571)")
w("Data.LidHeight = 64")
w("-- Invisible collision (players and shots). wedge = WedgePart with its high side at local +Z.")
w("Data.Solids = {")
out += solids
w("}")
w("-- Neon ring on the drill platform (radius 9 m).")
w("Data.Ring = {")
out += ring
w("}")
w("Data.Capture = { center = Vector3.new(0, 0, 0), radius = %s, height = %s }" % (f(L.CAPTURE["radius"] * S), f(L.CAPTURE["height"] * S)))
w("Data.Spawns = {")
out += spawn_lines
w("}")
w("-- Work lights: SpotLights on the Front face (the beam goes along the frame's LookVector).")
w("Data.Lights = {")
out += lights
w("}")
w("-- MODO ENTRENAMIENTO spots in team A's west yard, in plan metres (x east, y north).")
w("Data.Training = {")
w("\tweapons = { %s }," % plan_list(T["weapons"]))
w("\tdummies = { %s }," % plan_list(T["dummies"]))
w("\tdamage = {%s, %s}," % (f(T["damage"][0]), f(T["damage"][1])))
w("\tmedic = {%s, %s}," % (f(T["medic"][0]), f(T["medic"][1])))
w("}")
# v4: texturas PBR horneadas (hq/textures, frost_materials.py); ids de las imágenes subidas en roblox/FZ_texturas.json
TEXTURED = {"Panel": "Panel", "PanelOcre": "Panel", "Contenedor0": "Corrugado", "Contenedor1": "Corrugado",
            "Contenedor2": "Corrugado", "Contenedor3": "Corrugado", "Acero": "Acero", "Placa": "Placa",
            "Tanque": "Tanque", "Peligro": "Peligro"}
with open(os.path.join(FZ_HQ, "textures", "texturas.json"), encoding="utf-8") as fh:
    TEX_INFO = json.load(fh)
IDS_PATH = os.path.join(FZ_HQ, "roblox", "FZ_texturas.json")
TEX_IDS = json.load(open(IDS_PATH, encoding="utf-8")) if os.path.exists(IDS_PATH) else {}
w("-- PBR textures baked by hq/frost_materials.py (uploaded as Image). The builder adds a SurfaceAppearance to the")
w("-- meshes whose material names one; overlay = the ColorMap's alpha lets Part.Color (the tint) show through.")
w("Data.Textures = {")
for tex in sorted(TEX_IDS):
    ids = TEX_IDS[tex]
    w("\t%s = { color = \"rbxassetid://%s\", normal = \"rbxassetid://%s\", roughness = \"rbxassetid://%s\", "
      "metalness = \"rbxassetid://%s\", overlay = %s }," % (tex, ids["Color"], ids["Normal"], ids["Roughness"],
                                                          ids["Metalness"], "true" if TEX_INFO[tex]["overlay"] else "false"))
w("}")
# v5: props clonados (frost_hq.py escribe roblox/FZ_props.json): una malla por tipo en FZ_Props, muchas colocaciones
PROPS_PATH = os.path.join(HERE, "roblox", "FD_props.json")
PROPS = json.load(open(PROPS_PATH, encoding="utf-8")) if os.path.exists(PROPS_PATH) else {}
w("-- Cloned props (v5): FD_Props holds one copy of each kind at the origin (meshes FD__<Stem>__PR_<Kind>_<n>); the")
w("-- builder clones it to every placement. base = the body material, which each clone tints with its own tint.")
w("Data.Props = {")
for kind in sorted(PROPS):
    info = PROPS[kind]
    w("\t%s = { base = \"%s\", place = {" % (kind, info["base"]))
    for pl in info["place"]:
        c_, s_ = math.cos(pl["yaw"]), math.sin(pl["yaw"])
        w("\t\t{ cframe = %s, tint = \"%s\" }," % (cf(rb(pl["x"], pl["y"], pl["z"]), (c_, 0, -s_), (0, 1, 0), (s_, 0, c_)), pl["tint"]))
    w("\t} },")
w("}")
w("-- Look of every HQ material (mesh name FD__<Stem>__<code><n>): Roblox's material and colour, plus the texture of")
w("-- Data.Textures when it has one. Neon_Equipo (A) and Neon_EquipoB (B) take the team colours in the builder.")
w("Data.Materials = {")
for stem, m, hx, neon in MATERIALS:
    tex = ", texture = \"%s\"" % TEXTURED[stem] if stem in TEXTURED and TEXTURED[stem] in TEX_IDS else ""
    w("\t%s = { material = Enum.Material.%s, color = Color3.fromHex(\"%s\")%s%s }," % (stem, m, hx, ", neon = true" if neon else "", tex))
w("}")
w("-- Kill volumes (Match/HazardZones): a living root inside one dies (falls into the pit). From 2 m under the rim")
w("-- to the bed, inside the 0.3 m walls.")
w("Data.Hazards = {")
for h in L.HAZARDS:
    cx, cy, cz = h["center"]
    sx, sy, sz = h["size"]
    side = "B" if cx > 0 else "A"
    a = h.get("angle", 0.0)            # v2: los tramos del foso del taladro van girados
    c, s_ = math.cos(a), math.sin(a)
    w("\t{ name = \"%s %s\", cframe = %s, size = %s }," % (h["name"], side, cf(rb(cx, cy, cz), (c, 0, -s_), (0, 1, 0), (s_, 0, c)),
                                                          v3(sx * S, sz * S, sy * S)))
w("}")
w("-- Caps over the edge buildings up to the lid: with the double jump nobody climbs onto the map's edge. They stop")
w("-- bodies, not shots (Combat/ShotPassThrough).")
w("Data.Blockers = {")
for b in L.BLOCKERS:
    x0, y0, x1, y1 = b["geo"]
    w("\t{ cframe = %s, size = %s }," % (cf(rb((x0 + x1) / 2, (y0 + y1) / 2, (b["z0"] + b["z1"]) / 2)),
                                        v3((x1 - x0) * S, (b["z1"] - b["z0"]) * S, (y1 - y0) * S)))
w("}")
w("")
w("return Data")

with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
    fh.write("\n".join(out) + "\n")
print("FrostDeshieloData.luau: %d sólidos, %d segmentos, %d luces, %d props, %d pozos, %d tapas, %d bytes" % (len(solids), len(ring), len(lights),
      sum(len(v["place"]) for v in PROPS.values()), len(L.HAZARDS), len(L.BLOCKERS), os.path.getsize(OUT)))
