"""FROST//ZERO · DESHIELO (prueba, 2026-12-12) · escena HQ en Blender y exportación a Roblox (GLB en studs).

blender -b --factory-startup --python deshielo_hq.py -- [--render] [--no-export]

Copia de ../../FrostZero/hq/frost_hq.py (FROST//ZERO v5.1, que no cambia) con lo marcado DESHIELO:
  - lee ../planos/deshielo_layout.py (el trazado de FROST//ZERO con el rework: pozos, plataforma, caseta);
  - el terreno lleva los pozos de verdad: agujero en el suelo, paredes de hielo con relieve hasta el fondo, agua de
    fondo de roca y borde de peligro con balizas (sector Terreno);
  - dibuja las piezas nuevas (roles plataforma, pozo) y apunta texturas a las de FROST//ZERO;
  - mallas `FD__<Material>__<código><n>`, anclas `FD_Ancla_0/X/N`, roblox/FD_<Sector>.glb, FD_manifest.json, FD_props.json.
El fondo polar no cambia: en Roblox se toma el de ServerStorage.Maps.FrostZero (no se exporta).
"""
import json
import math
import os
import random
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector, geometry, noise

HERE = os.path.dirname(os.path.abspath(__file__))
PLANOS = os.path.join(os.path.dirname(HERE), "planos")   # DESHIELO: deshielo_layout (importa el de FROST//ZERO)
sys.path.insert(0, PLANOS)
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "..", "scripts"))   # blend_zfight (común a los mapas)
import re  # noqa: E402
import deshielo_layout as L  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DO_RENDER = "--render" in ARGS
DO_EXPORT = "--no-export" not in ARGS
S = 1 / 0.28
OUT_BLEND = os.path.join(HERE, "FrostDeshielo_HQ.blend")
OUT_RBX = os.path.join(HERE, "roblox")
MAX_TRIS = 8500    # por malla; ESTANDARES_MAPAS §1 pide menos de ~9000
RNG = random.Random(2059)
TEX_DIR = os.path.join(HERE, "..", "..", "FrostZero", "hq", "textures")   # las de FROST//ZERO (frost_materials.py)

# Material -> textura PBR de frost_materials.py (en Roblox, SurfaceAppearance). Panel y Corrugado son "overlay":
# su alfa deja ver el Color de la pieza, así una textura sirve para varios tintes. Lo demás (nieve, hielo, roca,
# vidrio, neón) se queda con los materiales de Roblox.
TEXTURED = {"Panel": "Panel", "PanelOcre": "Panel", "Contenedor0": "Corrugado", "Contenedor1": "Corrugado",
            "Contenedor2": "Corrugado", "Contenedor3": "Corrugado", "Acero": "Acero", "Placa": "Placa",
            "Tanque": "Tanque", "Peligro": "Peligro"}
with open(os.path.join(TEX_DIR, "texturas.json"), encoding="utf-8") as _f:
    TEX_INFO = json.load(_f)

SECTORS = {"Terreno": "TE", "Hangar": "HG", "Patios": "PT", "Glaciar": "GL", "Grieta": "GR", "Centro": "CE", "Fondo": "FO",
           "Props": "PR"}   # v5: Props = una copia de cada prop clonado (FZ_Props.glb)
MIRRORED = ()   # v3: todo se exporta entero

# Material -> (color sRGB hex, metálico, rugosidad, emisión)
MATS = {
    "Nieve": ("E8EFF5", 0, .78, 0), "Hielo": ("8FC9E4", 0, .12, 0), "HieloOscuro": ("5E8FAE", 0, .2, 0),
    "Panel": ("C9CED4", .35, .42, 0), "Acero": ("2C333B", .8, .38, 0), "Placa": ("5A6068", .9, .32, 0),
    "Peligro": ("E2862A", 0, .5, 0), "Tanque": ("D7DEE4", .55, .3, 0), "Vidrio": ("1C2A34", .2, .05, 0),
    "Ventana": ("FFD9A8", 0, .5, 3.5), "Contenedor0": ("A84A35", .5, .5, 0), "Contenedor1": ("3A6688", .5, .5, 0),
    "Contenedor2": ("B98530", .5, .5, 0), "Contenedor3": ("D4D9DD", .5, .5, 0),
    "Neon_Cian": ("56DEFF", 0, .5, 9), "Neon_Rojo": ("FF3B30", 0, .5, 9), "Neon_Naranja": ("FF963C", 0, .5, 8),
    "Neon_Equipo": ("00C8FF", 0, .5, 9), "Neon_EquipoB": ("FF3CAA", 0, .5, 9), "Roca": ("4E5664", 0, .85, 0),
    "HieloMarino": ("B9DDEB", 0, .3, 0), "PanelOcre": ("C98A4B", .3, .5, 0),
}
NEON = {k for k in MATS if k.startswith("Neon")}


def srgb(h, a=1.0):
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple((x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4) for x in c) + (a,)


# ═════════════════════════ acumuladores de geometría ═════════════════════════
class Acc:
    def __init__(self):
        self.v, self.f, self.smooth = [], [], []

    def tris(self):
        return sum(len(f) - 2 for f in self.f)


BUCKETS = {}  # (sector, material) -> [Acc]

# ── comprobación de piezas flotantes (idea de blender-modeler/check_geometry, adaptada a mallas por sector) ──
# Cada llamada de nivel superior a un constructor (box, cyl, tube, lathe...) es una "pieza" con su caja
# envolvente. Las piezas que se tocan (tolerancia FLOAT_TOL) quedan unidas; las que no llegan, por una cadena de
# contactos, al terreno (semilla) se listan como flotantes. Cajas envolventes: puede dejar pasar algo (una barra
# diagonal toca "de más"), pero nunca acusa una pieza que de verdad toca a otra.
FLOAT_TOL = .04
GROUPS = []          # [sector, x0, y0, z0, x1, y1, z1, etiqueta, semilla]
_OPEN = [None, 0, ""]  # grupo abierto por la llamada de nivel superior, profundidad, etiqueta
CUR = ["-"]          # pieza del trazado que se está dibujando
SEED = [False]       # True mientras se dibuja el terreno


def _new_group(sec, label):
    GROUPS.append([sec, 1e9, 1e9, 1e9, -1e9, -1e9, -1e9, label, SEED[0]])
    return GROUPS[-1]


def part(fn):
    """Decorador: todo lo que dibuja una llamada de nivel superior es una sola pieza."""
    def wrap(*a, **k):
        if _OPEN[1] == 0:
            _OPEN[0] = None
            _OPEN[2] = "%s · %s" % (CUR[0], fn.__name__)
        _OPEN[1] += 1
        try:
            return fn(*a, **k)
        finally:
            _OPEN[1] -= 1
            if _OPEN[1] == 0:
                _OPEN[0] = None
    wrap.__name__ = fn.__name__
    return wrap


def acc(sec, mat):
    lst = BUCKETS.setdefault((sec, mat), [Acc()])
    if lst[-1].tris() > MAX_TRIS:
        lst.append(Acc())
    return lst[-1]


def face(sec, mat, pts, normal=None, smooth=False):
    """Polígono convexo; si se da `normal`, se orienta hacia ella."""
    pts = [Vector(p) for p in pts]
    if normal is not None:
        n = (pts[1] - pts[0]).cross(pts[2] - pts[0])
        if n.length > 1e-12 and n.dot(Vector(normal)) < 0:
            pts.reverse()
    a = acc(sec, mat)
    i = len(a.v)
    if not sec.startswith(("Fondo", "Props")):
        g = _OPEN[0] if _OPEN[1] > 0 else None
        if g is None:
            g = _new_group(sec, _OPEN[2] if _OPEN[1] > 0 else "%s · face" % CUR[0])
            if _OPEN[1] > 0:
                _OPEN[0] = g
        for p in pts:
            g[1], g[2], g[3] = min(g[1], p.x), min(g[2], p.y), min(g[3], p.z)
            g[4], g[5], g[6] = max(g[4], p.x), max(g[5], p.y), max(g[6], p.z)
    a.v.extend(tuple(p) for p in pts)
    a.f.append(tuple(range(i, i + len(pts))))
    a.smooth.append(smooth)


@part
def box(sec, mat, x0, y0, x1, y1, z0, z1, top=None, bottom=False, sides=None):
    if x1 - x0 < 1e-4 or y1 - y0 < 1e-4 or z1 - z0 < 1e-4:
        return
    sm = sides or mat
    face(sec, top or mat, [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], (0, 0, 1))
    if bottom:
        face(sec, mat, [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], (0, 0, -1))
    face(sec, sm, [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], (0, -1, 0))
    face(sec, sm, [(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], (0, 1, 0))
    face(sec, sm, [(x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)], (-1, 0, 0))
    face(sec, sm, [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], (1, 0, 0))


@part
def cbox(sec, mat, x0, y0, x1, y1, z0, z1, c=.06, top=None, sides=None):
    """Caja con las aristas verticales y las superiores achaflanadas (c m)."""
    c = min(c, (x1 - x0) / 3, (y1 - y0) / 3, (z1 - z0) / 3)
    if c < .01:
        box(sec, mat, x0, y0, x1, y1, z0, z1, top=top, sides=sides)
        return
    sm, tm = sides or mat, top or mat
    zc = z1 - c
    o = [(x0 + c, y0), (x1 - c, y0), (x1, y0 + c), (x1, y1 - c), (x1 - c, y1), (x0 + c, y1), (x0, y1 - c), (x0, y0 + c)]
    r = [(x0 + c, y0 + c), (x1 - c, y0 + c), (x1 - c, y1 - c), (x0 + c, y1 - c)]
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    for i in range(8):
        a, b = o[i], o[(i + 1) % 8]
        n = ((a[0] + b[0]) / 2 - cx, (a[1] + b[1]) / 2 - cy, 0)
        face(sec, sm, [(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], zc), (a[0], a[1], zc)], n)
    for k in range(4):   # chaflanes superiores: 4 largos (quad) y 4 de esquina (triángulo)
        a, b = o[2 * k], o[2 * k + 1]
        ra, rb = r[k], r[(k + 1) % 4]
        n = ((a[0] + b[0]) / 2 - cx, (a[1] + b[1]) / 2 - cy, 1)
        face(sec, sm, [(a[0], a[1], zc), (b[0], b[1], zc), (rb[0], rb[1], z1), (ra[0], ra[1], z1)], n)
        p, q = o[2 * k + 1], o[(2 * k + 2) % 8]
        face(sec, sm, [(p[0], p[1], zc), (q[0], q[1], zc), (rb[0], rb[1], z1)], ((p[0] + q[0]) / 2 - cx, (p[1] + q[1]) / 2 - cy, 1))
    face(sec, tm, [(p[0], p[1], z1) for p in r], (0, 0, 1))


@part
def sastrugi(sec, x, y, z, length, w, h, ang):
    """Cresta de nieve esculpida por el viento: prisma bajo y afilado en las puntas (sin colisión)."""
    u = Vector((math.cos(ang), math.sin(ang), 0))
    v = Vector((-math.sin(ang), math.cos(ang), 0))
    c = Vector((x, y, z - .01))
    tip0, tip1 = c - u * length / 2, c + u * length / 2
    l0, r0 = c - u * length * .15 - v * w / 2, c - u * length * .15 + v * w / 2
    top = c + u * length * .1 + Vector((0, 0, h))
    for p, q, n in ((tip0, l0, -v - u), (l0, tip1, -v), (tip1, r0, v), (r0, tip0, v - u)):
        face(sec, "Nieve", [p, q, top], tuple(n + Vector((0, 0, .8))), True)


@part
def obox(sec, mat, cx, cy, w, d, a, z0, z1, top=None, bottom=False):
    u, v = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
    c = Vector((cx, cy, 0))
    q = [c + sx * w / 2 * u + sy * d / 2 * v for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    zt, zb = Vector((0, 0, z1)), Vector((0, 0, z0))
    face(sec, top or mat, [p + zt for p in q], (0, 0, 1))
    if bottom:
        face(sec, mat, [p + zb for p in q], (0, 0, -1))
    for i in range(4):
        p0, p1 = q[i], q[(i + 1) % 4]
        n = ((p0 + p1) / 2 - c).normalized()
        face(sec, mat, [p0 + zb, p1 + zb, p1 + zt, p0 + zt], n)


@part
def beam(sec, mat, p0, p1, w, h=None):
    """Barra de sección w x h entre dos puntos."""
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    if d.length < 1e-6:
        return
    t = d.normalized()
    up = Vector((0, 0, 1)) if abs(t.z) < .95 else Vector((1, 0, 0))
    a = t.cross(up).normalized()
    b = a.cross(t).normalized()
    h = h or w
    c = [a * sx * w / 2 + b * sy * h / 2 for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for i in range(4):
        n = (c[i] + c[(i + 1) % 4]).normalized()
        face(sec, mat, [p0 + c[i], p0 + c[(i + 1) % 4], p1 + c[(i + 1) % 4], p1 + c[i]], n)
    face(sec, mat, [p1 + x for x in c], t)
    face(sec, mat, [p0 + x for x in c], -t)


@part
def cyl(sec, mat, cx, cy, r, z0, z1, seg=24, top=True, bottom=False, top_mat=None, r1=None, smooth=True):
    r1 = r if r1 is None else r1
    ring0 = [(cx + r * math.cos(i * math.tau / seg), cy + r * math.sin(i * math.tau / seg), z0) for i in range(seg)]
    ring1 = [(cx + r1 * math.cos(i * math.tau / seg), cy + r1 * math.sin(i * math.tau / seg), z1) for i in range(seg)]
    for i in range(seg):
        j = (i + 1) % seg
        ang = (i + .5) * math.tau / seg
        face(sec, mat, [ring0[i], ring0[j], ring1[j], ring1[i]], (math.cos(ang), math.sin(ang), 0), smooth)
    if top and r1 > 1e-4:
        face(sec, top_mat or mat, ring1, (0, 0, 1))
    if bottom:
        face(sec, mat, ring0, (0, 0, -1))


@part
def tube(sec, mat, p0, p1, r, seg=8):
    p0, p1 = Vector(p0), Vector(p1)
    t = (p1 - p0).normalized()
    up = Vector((0, 0, 1)) if abs(t.z) < .95 else Vector((1, 0, 0))
    a = t.cross(up).normalized()
    b = a.cross(t)
    rim = [a * math.cos(i * math.tau / seg) * r + b * math.sin(i * math.tau / seg) * r for i in range(seg)]
    for i in range(seg):
        j = (i + 1) % seg
        face(sec, mat, [p0 + rim[i], p0 + rim[j], p1 + rim[j], p1 + rim[i]], (rim[i] + rim[j]).normalized(), True)
    face(sec, mat, [p1 + x for x in rim], t)
    face(sec, mat, [p0 + x for x in rim], -t)


@part
def torus(sec, mat, cx, cy, z, R, r, n=48, m=8):
    for i in range(n):
        for j in range(m):
            pts = []
            for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                u, v = a * math.tau / n, b * math.tau / m
                pts.append((cx + (R + r * math.cos(v)) * math.cos(u), cy + (R + r * math.cos(v)) * math.sin(u), z + r * math.sin(v)))
            u, v = (i + .5) * math.tau / n, (j + .5) * math.tau / m
            face(sec, mat, pts, (math.cos(v) * math.cos(u), math.cos(v) * math.sin(u), math.sin(v)), True)


@part
def dome(sec, mat, cx, cy, z0, r, seg=32, rings=10, squash=1.0):
    for k in range(rings):
        a0, a1 = k * math.pi / 2 / rings, (k + 1) * math.pi / 2 / rings
        for i in range(seg):
            u0, u1 = i * math.tau / seg, (i + 1) * math.tau / seg
            p = lambda u, a: (cx + r * math.cos(a) * math.cos(u), cy + r * math.cos(a) * math.sin(u), z0 + r * squash * math.sin(a))
            pts = [p(u0, a0), p(u1, a0), p(u1, a1), p(u0, a1)] if k < rings - 1 else [p(u0, a0), p(u1, a0), p(u0, a1)]
            um, am = (u0 + u1) / 2, (a0 + a1) / 2
            face(sec, mat, pts, (math.cos(am) * math.cos(um), math.cos(am) * math.sin(um), math.sin(am)), True)


@part
def cone(sec, mat, cx, cy, z, r, h, seg=5, rot=0.0):
    """Cono (h < 0: cuelga hacia abajo, como un carámbano)."""
    ring = [(cx + r * math.cos(rot + i * math.tau / seg), cy + r * math.sin(rot + i * math.tau / seg), z) for i in range(seg)]
    tip = (cx, cy, z + h)
    sgn = 1 if h > 0 else -1
    for i in range(seg):
        j = (i + 1) % seg
        ang = (i + .5) * math.tau / seg + rot
        face(sec, mat, [ring[i], ring[j], tip], (math.cos(ang), math.sin(ang), .4 * sgn))
    face(sec, mat, ring, (0, 0, -sgn))


@part
def crystal(sec, mat, cx, cy, z0, r, h, lean=(0, 0), seg=6, rot=0.0):
    """Prisma de hielo facetado con punta (aguja / serac)."""
    top = z0 + h * .78
    off = Vector((lean[0], lean[1], 0))
    ring0 = [Vector((cx + r * math.cos(rot + i * math.tau / seg), cy + r * math.sin(rot + i * math.tau / seg), z0)) for i in range(seg)]
    ring1 = [Vector((cx + .82 * r * math.cos(rot + .3 + i * math.tau / seg), cy + .82 * r * math.sin(rot + .3 + i * math.tau / seg), top)) + off for i in range(seg)]
    tip = Vector((cx, cy, z0 + h)) + off * 1.3
    for i in range(seg):
        j = (i + 1) % seg
        ang = rot + (i + .5) * math.tau / seg
        face(sec, mat, [ring0[i], ring0[j], ring1[j], ring1[i]], (math.cos(ang), math.sin(ang), 0))
        face(sec, mat, [ring1[i], ring1[j], tip], (math.cos(ang), math.sin(ang), .7))


@part
def lump(sec, mat, cx, cy, z, r, h, seg=7):
    """Montoncito de nieve: casquete bajo."""
    ring = [(cx + r * math.cos(i * math.tau / seg), cy + r * .8 * math.sin(i * math.tau / seg), z - .02) for i in range(seg)]
    mid = [(cx + r * .6 * math.cos(i * math.tau / seg + .2), cy + r * .48 * math.sin(i * math.tau / seg + .2), z + h * .7) for i in range(seg)]
    top = (cx, cy, z + h)
    for i in range(seg):
        j = (i + 1) % seg
        ang = (i + .5) * math.tau / seg
        face(sec, mat, [ring[i], ring[j], mid[j], mid[i]], (math.cos(ang), math.sin(ang), .5), True)
        face(sec, mat, [mid[i], mid[j], top], (math.cos(ang), math.sin(ang), 1.5), True)


@part
def text_mesh(sec, mat, txt, loc, rot_z, size, depth=.04, facing=(0, -1, 0)):
    """Rótulo extruido (Bahnschrift) de pie, en el plano vertical."""
    cu = bpy.data.curves.new("txt", "FONT")
    cu.body = txt
    font = r"C:\Windows\Fonts\bahnschrift.ttf"
    if os.path.exists(font):
        try:
            cu.font = bpy.data.fonts.load(font, check_existing=True)
        except Exception:
            pass
    cu.size = size
    cu.extrude = depth
    cu.align_x = "CENTER"
    ob = bpy.data.objects.new("txt", cu)
    bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    M = Matrix.Translation(loc) @ Matrix.Rotation(rot_z, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "X")
    me.transform(M)
    for p in me.polygons:
        face(sec, mat, [tuple(me.vertices[i].co) for i in p.vertices])
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    bpy.data.meshes.remove(me)


# ═════════════════════════ perfiles (v5: lathe / prism / molding, ideas de blender-modeler) ═════════════════════════
@part
def lathe(sec, mat, cx, cy, z0, prof, seg=28, smooth=True):
    """Sólido de revolución: `prof` = [(radio, dz), ...] de abajo arriba. Un radio 0 cierra con un vértice
    (fondo o tapa); un tramo horizontal hacia dentro es la cara de arriba de una brida."""
    ang = [i * math.tau / seg for i in range(seg)]
    rings = [[(cx + r * math.cos(a), cy + r * math.sin(a), z0 + dz) for a in ang] for r, dz in prof]
    for k in range(len(prof) - 1):
        (ra, za), (rb, zb) = prof[k], prof[k + 1]
        nr, nz = zb - za, -(rb - ra)            # normal del tramo en el plano (r, z), hacia fuera
        if abs(nr) + abs(nz) < 1e-9:
            continue
        for i in range(seg):
            j = (i + 1) % seg
            am = (i + .5) * math.tau / seg
            n = (nr * math.cos(am), nr * math.sin(am), nz)
            A, B, C, D = rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]
            if ra < 1e-6:
                face(sec, mat, [A, C, D], n, smooth)
            elif rb < 1e-6:
                face(sec, mat, [A, B, D], n, smooth)
            else:
                face(sec, mat, [A, B, C, D], n, smooth)


def _frame(p0, p1, up):
    p0, p1 = Vector(p0), Vector(p1)
    t = (p1 - p0).normalized()
    up = Vector(up)
    if abs(up.normalized().dot(t)) > .99:
        up = Vector((1, 0, 0)) if abs(t.x) < .9 else Vector((0, 1, 0))
    B = (up - t * up.dot(t)).normalized()
    A = B.cross(t)                              # A x B = t: el perfil CCW en (A, B) se ve CCW desde +t
    return p0, p1, t, A, B


@part
def prism(sec, mat, prof, p0, p1, up=(0, 0, 1), caps=True):
    """Extrusión de un perfil 2D (CCW, puede ser cóncavo) de p0 a p1. El perfil vive en el plano (A, B), con B lo
    más parecido a `up` y A = B x t (para una barra horizontal hacia +x con up = z, A apunta a -y)."""
    p0, p1, t, A, B = _frame(p0, p1, up)
    P = [A * u + B * v for u, v in prof]
    n = len(P)
    for i in range(n):
        j = (i + 1) % n
        du, dv = prof[j][0] - prof[i][0], prof[j][1] - prof[i][1]
        face(sec, mat, [p0 + P[i], p0 + P[j], p1 + P[j], p1 + P[i]], A * dv - B * du)
    if caps:
        tris = geometry.tessellate_polygon([[Vector((u, v, 0)) for u, v in prof]])
        for a_, b_, c_ in tris:
            face(sec, mat, [p1 + P[a_], p1 + P[b_], p1 + P[c_]], t)
            face(sec, mat, [p0 + P[a_], p0 + P[b_], p0 + P[c_]], -t)


@part
def molding(sec, mat, loop, prof, z):
    """Moldura alrededor de un contorno de planta `loop` (CCW): el perfil cerrado (u hacia fuera, v hacia arriba)
    se lleva por cada vértice a inglete, así las esquinas no se solapan."""
    loop = [Vector((x, y, 0)) for x, y in loop]
    n = len(loop)
    nrm = []
    for i in range(n):
        d = (loop[(i + 1) % n] - loop[i]).normalized()
        nrm.append(Vector((d.y, -d.x, 0)))       # CCW: la normal exterior queda a la derecha
    rings = []
    for i in range(n):
        a, b = nrm[i - 1], nrm[i]
        m = (a + b).normalized()
        k = 1 / max(m.dot(b), .2)
        rings.append([loop[i] + m * (u * k) + Vector((0, 0, z + v)) for u, v in prof])
    np_ = len(prof)
    for i in range(n):
        i2 = (i + 1) % n
        for q in range(np_):
            q2 = (q + 1) % np_
            du, dv = prof[q2][0] - prof[q][0], prof[q2][1] - prof[q][1]
            face(sec, mat, [rings[i][q], rings[i][q2], rings[i2][q2], rings[i2][q]], nrm[i] * dv + Vector((0, 0, -du)))


def i_profile(w, h, tf, tw):
    """Perfil en I (CCW): alas de ancho w (u), canto h (v), espesor de ala tf y de alma tw."""
    a, b, c, d = w / 2, h / 2, tw / 2, h / 2 - tf
    return [(-a, -b), (a, -b), (a, -d), (c, -d), (c, d), (a, d), (a, b), (-a, b), (-a, d), (-c, d), (-c, -d), (-a, -d)]


def chamfer_profile(w, h, c):
    """Rectángulo w x h con las esquinas achaflanadas c (CCW, centrado)."""
    a, b = w / 2, h / 2
    return [(-a + c, -b), (a - c, -b), (a, -b + c), (a, b - c), (a - c, b), (-a + c, b), (-a, b - c), (-a, -b + c)]


def corrugated(L, depth, pitch, back=.02):
    """Chapa grecada (trapecios) de largo L, en u de -L/2 a L/2; v de -back (dentro) a depth (fuera). CCW."""
    n = max(1, int(round(L / pitch)))
    p = L / n
    pts = [(-L / 2, -back), (L / 2, -back)]
    top = []
    for i in range(n):
        u = -L / 2 + i * p
        top += [(u, 0), (u + p * .15, depth), (u + p * .5, depth), (u + p * .65, 0)]
    top.append((L / 2, 0))
    return pts + top[::-1]


@part
def tank_shell(sec, mat, cx, cy, rr, z0, zt, head=.24, seg=28, skirt=True):
    """Tanque vertical: faldón con brida en la base, virola recta y cabeza toriesférica hasta zt."""
    hb = zt - z0 - head
    prof = ([(rr + .06, 0), (rr + .06, .12), (rr, .2)] if skirt else [(rr, 0)])
    prof.append((rr, hb))
    for q in range(1, 7):
        a = q / 6 * math.pi / 2
        prof.append((rr * math.cos(a) if q < 6 else 0, hb + head * math.sin(a)))
    lathe(sec, mat, cx, cy, z0, prof, seg)


@part
def flange_ring(sec, mat, cx, cy, rr, z, h=.14, out=.04, seg=28):
    """Anillo de refuerzo con canto achaflanado alrededor de una virola de radio rr."""
    lathe(sec, mat, cx, cy, z, [(rr, 0), (rr + out, .02), (rr + out, h - .02), (rr, h)], seg)


# ═════════════════════════ props clonados (v5) ═════════════════════════
# Un prop repetido (contenedor, caja) se dibuja UNA vez, en el origen, en su propio sector "Props_<tipo>", y se
# exporta en FZ_Props.glb. Cada aparición es solo una colocación (roblox/FZ_props.json -> Data.Props) y Build()
# clona sus mallas: Roblox comparte la malla entre los clones, así cada prop puede llevar mucho más detalle que
# si se fundiera en la malla del sector. `base` = material del cuerpo, que cada clon tiñe con su `tint`.
PROPS = {}        # tipo -> dict(base, size, place=[...])


def prop(kind, builder, base, x, y, z, yaw, tint=None):
    if kind not in PROPS:
        PROPS[kind] = dict(base=base, place=[])
        keep, CUR[0] = CUR[0], "prop " + kind
        builder("Props_" + kind)
        CUR[0] = keep
    PROPS[kind]["place"].append(dict(x=x, y=y, z=z, yaw=yaw, tint=tint or base))


def prop_bounds(kind):
    lo, hi = [1e9] * 3, [-1e9] * 3
    for (sec, mat), lst in BUCKETS.items():
        if sec == "Props_" + kind:
            for a in lst:
                for v in a.v:
                    for i in range(3):
                        lo[i], hi[i] = min(lo[i], v[i]), max(hi[i], v[i])
    return lo, hi


def check_floating():
    """Lista las piezas que no llegan al terreno por una cadena de contactos (ver GROUPS)."""
    for kind, info in PROPS.items():   # cada colocación de un prop cuenta como una pieza con su caja girada
        lo, hi = prop_bounds(kind)
        for pl in info["place"]:
            c, s_ = math.cos(pl["yaw"]), math.sin(pl["yaw"])
            xs = [pl["x"] + c * u - s_ * v for u in (lo[0], hi[0]) for v in (lo[1], hi[1])]
            ys = [pl["y"] + s_ * u + c * v for u in (lo[0], hi[0]) for v in (lo[1], hi[1])]
            GROUPS.append(["Props", min(xs), min(ys), pl["z"] + lo[2], max(xs), max(ys), pl["z"] + hi[2], "prop " + kind, False])
    gs = [g for g in GROUPS if g[1] < 1e8]
    n = len(gs)
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    CELL = 4.0
    grid, big = {}, []
    for i, g in enumerate(gs):
        if (g[4] - g[1]) > 40 or (g[5] - g[2]) > 40:
            big.append(i)
            continue
        for cx in range(int(math.floor((g[1] - FLOAT_TOL) / CELL)), int(math.floor((g[4] + FLOAT_TOL) / CELL)) + 1):
            for cy in range(int(math.floor((g[2] - FLOAT_TOL) / CELL)), int(math.floor((g[5] + FLOAT_TOL) / CELL)) + 1):
                grid.setdefault((cx, cy), []).append(i)

    def touch(a, b):
        return all(a[k] <= b[k + 3] + FLOAT_TOL and b[k] <= a[k + 3] + FLOAT_TOL for k in (1, 2, 3))
    for cell in grid.values():
        for x in range(len(cell)):
            for y in range(x + 1, len(cell)):
                i, j = cell[x], cell[y]
                if find(i) != find(j) and touch(gs[i], gs[j]):
                    parent[find(i)] = find(j)
    for i in big:
        for j in range(n):
            if find(i) != find(j) and touch(gs[i], gs[j]):
                parent[find(i)] = find(j)
    grounded = {find(i) for i, g in enumerate(gs) if g[8]}
    out = []
    comps = {}
    for i, g in enumerate(gs):
        r_ = find(i)
        if r_ not in grounded:
            comps.setdefault(r_, []).append(g)
    for members in comps.values():
        lo = [min(g[k] for g in members) for k in (1, 2, 3)]
        hi = [max(g[k] for g in members) for k in (4, 5, 6)]
        out.append(dict(parts=len(members), labels=sorted({g[7] for g in members})[:6],
                        centre=[round((a + b) / 2, 2) for a, b in zip(lo, hi)], size=[round(b - a, 2) for a, b in zip(lo, hi)]))
    out.sort(key=lambda d: d["centre"])
    os.makedirs(os.path.join(OUT_RBX, "_revision"), exist_ok=True)
    with open(os.path.join(OUT_RBX, "_revision", "flotantes.json"), "w", encoding="utf-8") as f:
        json.dump(dict(tolerance=FLOAT_TOL, pieces=n, floating=out), f, ensure_ascii=False, indent=1)
    print("FLOTANTES %d (de %d piezas) -> roblox/_revision/flotantes.json" % (len(out), n))
    for d in out[:40]:
        print("  ", d["centre"], d["size"], d["labels"])
    return out



# ═════════════════════════ props v5: contenedor ISO y caja de muestras (una malla, muchos clones) ═════════════════════════
def build_container(sec):
    """Contenedor de 6 x 2,4 x 2,6 m en el origen (largo en x, puertas en +x). El cuerpo es Contenedor0: cada clon
    lo tiñe con su color. Nada sale más de 5,5 cm de la caja de colisión."""
    m, st = "Contenedor0", "Acero"
    L2, W2, H = 3.0, 1.2, 2.6
    zb, zt = .16, H - .16
    for side in (-1, 1):   # paredes largas: chapa grecada
        prism(sec, m, corrugated(2 * L2 - .3, .035, .28, .03), (0, side * W2, zb), (0, side * W2, zt), up=(0, side, 0))
    prism(sec, m, corrugated(2 * W2 - .3, .035, .28, .03), (-L2, 0, zb), (-L2, 0, zt), up=(-1, 0, 0))   # testero
    box(sec, m, -L2 + .03, -W2 + .03, L2 - .03, W2 - .03, zb, zt)                  # alma interior (cierra el volumen)
    box(sec, m, -L2 + .16, -W2 + .1, L2 - .16, W2 - .1, zt, H)                     # techo
    box(sec, st, -L2, -W2, L2, W2, 0, .02, bottom=True)                             # suelo (se ve si va apilado)
    for sy in (-1, 1):   # largueros inferior y superior
        y0_, y1_ = sorted((sy * (W2 - .1), sy * (W2 + .015)))
        box(sec, st, -L2 + .16, y0_, L2 - .16, y1_, 0, zb)
        box(sec, st, -L2 + .16, y0_, L2 - .16, y1_, zt, H)
        for xf in (-1.05, 1.05):   # bocas de horquilla
            ya_, yb_ = sorted((sy * (W2 + .015), sy * (W2 + .03)))
            box(sec, "Placa", xf - .2, ya_, xf + .2, yb_, .02, .14)
    for sx in (-1, 1):   # travesaños de los extremos
        x0_, x1_ = sorted((sx * (L2 - .1), sx * (L2 + .015)))
        box(sec, st, x0_, -W2 + .16, x1_, W2 - .16, 0, zb)
        box(sec, st, x0_, -W2 + .16, x1_, W2 - .16, zt, H)
    for sx in (-1, 1):   # postes de esquina y cantoneras (cajas de esquina un poco salientes)
        for sy in (-1, 1):
            xa, xb = sorted((sx * (L2 - .16), sx * L2))
            ya, yb = sorted((sy * (W2 - .16), sy * W2))
            box(sec, st, xa, ya, xb, yb, 0, H)
            xa, xb = sorted((sx * (L2 - .18), sx * (L2 + .012)))
            ya, yb = sorted((sy * (W2 - .18), sy * (W2 + .012)))
            for z_, z2 in ((0, .13), (H - .13, H + .012)):
                box(sec, st, xa, ya, xb, yb, z_, z2, bottom=True)
                box(sec, "Placa", (xa + xb) / 2 - .04, (ya + yb) / 2 - .04, (xa + xb) / 2 + .04, (ya + yb) / 2 + .04, z2, z2 + .006)
    # puertas (+x): dos hojas, junta central, nervios, cuatro barras de cierre con guías, levas y manetas
    box(sec, m, L2 - .05, -W2 + .14, L2 + .005, W2 - .14, zb, zt)
    box(sec, st, L2 + .005, -.012, L2 + .015, .012, zb, zt)
    for zz in (.55, 1.25, 1.95):
        for (ya, yb) in ((-W2 + .18, -.05), (.05, W2 - .18)):
            box(sec, m, L2 + .005, ya, L2 + .02, yb, zz, zz + .08)
    for y_ in (-.8, -.35, .35, .8):
        tube(sec, st, (L2 + .035, y_, zb + .02), (L2 + .035, y_, zt - .02), .02, 8)
        for zz in (zb + .02, .9, 1.7, zt - .1):
            box(sec, st, L2 + .005, y_ - .04, L2 + .055, y_ + .04, zz, zz + .06)
        zm = 1.15
        box(sec, st, L2 + .005, y_ - .02, L2 + .05, y_ + .02, zm - .1, zm + .1)
        hy0, hy1 = sorted((y_ + (.02 if y_ > 0 else -.02), y_ + (.14 if y_ > 0 else -.14)))
        box(sec, "Peligro", L2 + .03, hy0, L2 + .055, hy1, zm - .025, zm + .025)
    box(sec, "Placa", L2 + .005, -1.0, L2 + .015, -.55, 2.0, 2.2)                 # placa CSC
    box(sec, "Nieve", -L2 + .04, -W2 + .04, L2 - .04, W2 - .04, H, H + .12)          # nieve en el techo


def build_crate(sec):
    """Caja de muestras de 2,4 m en el origen. Cuerpo Panel (los clones del bando B lo tiñen ocre)."""
    st, c, R = "Acero", 1.14, 1.2
    cbox(sec, "Panel", -c, -c, c, c, 0, 2.4, .05)
    for zz in (0, 2.28):
        box(sec, st, -R, -R, R, R, zz, zz + .12, bottom=zz == 0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            xa, xb = sorted((sx * (R - .14), sx * R))
            ya, yb = sorted((sy * (R - .14), sy * R))
            box(sec, st, xa, ya, xb, yb, 0, 2.4)
    for (n, t) in (((0, -1), (1, 0)), ((0, 1), (1, 0)), ((-1, 0), (0, 1)), ((1, 0), (0, 1))):
        def wb(mat, u0, u1, z0_, z1_, d0, d1):
            pts = [(t[0] * u + n[0] * d, t[1] * u + n[1] * d) for u in (u0, u1) for d in (d0, d1)]
            box(sec, mat, min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts), z0_, z1_, bottom=True)
        for zz in (.8, 1.6):                       # nervios horizontales, de poste a poste
            wb(st, -R + .14, R - .14, zz - .04, zz + .04, c - .01, c + .035)
        if n[0] == 0:                              # asas en las caras largas: soportes metidos en el cuerpo
            for u in (-.3, .3):
                wb(st, u - .03, u + .03, 1.36, 1.42, c - .01, R)
            wb(st, -.33, .33, 1.365, 1.415, R - .025, R)
        else:                                      # cierres de palanca bajo la tapa
            for u in (-.5, .5):
                wb(st, u - .07, u + .07, 1.95, 2.2, c - .01, c + .045)
                wb("Peligro", u - .03, u + .03, 2.05, 2.15, c + .045, c + .055)
        wb(st, -R + .14, R - .14, 2.12, 2.15, c - .01, c + .02)   # junta de la tapa
        for zz in (.06, 2.34):                                  # pernos en los bastidores
            for u in (-.75, -.25, .25, .75):
                p_ = (t[0] * u + n[0] * R, t[1] * u + n[1] * R)
                tube(sec, st, (p_[0], p_[1], zz), (p_[0] + n[0] * .02, p_[1] + n[1] * .02, zz), .025, 6)
    box(sec, "Placa", -.8, -c - .015, -.1, -c + .01, .95, 1.45)                      # placa de identificación
    box(sec, "Peligro", .3, -c - .012, .9, -c + .01, .2, .62)                        # franja de peligro
    for (xa, ya) in ((-.9, -.9), (.9, -.9), (.9, .9), (-.9, .9)):                       # orejetas de izado
        box(sec, st, xa - .06, ya - .06, xa + .06, ya + .06, 2.4, 2.48)
    box(sec, "Nieve", -R + .02, -R + .02, -.05, R - .02, 2.4, 2.5)                     # nieve en media tapa


# ═════════════════════════ terreno (polígonos orgánicos del trazado, mapa entero) ═════════════════════════
X0, Y0 = -95.0, -59.0
FLOOR_ROLES = ("suelo", "glaciar", "terraza", "grieta")
MAP_RECT = [(-95, -59), (95, -59), (95, 59), (-95, 59)]
# rectángulos que apoyan en paredes del terreno (rampas, escaleras, puentes): ahí la pared no lleva relieve
FLUSH = [e["geo"][:4] for e in L.EL if e["kind"] in ("ramp", "stairs") or e["role"] == "puente"]


def height_at(x, y):
    return L.level_at(x, y)


def flush_factor(x, y):
    d = 9.0
    for (x0, y0, x1, y1) in FLUSH:
        dx = max(x0 - x, 0, x - x1)
        dy = max(y0 - y, 0, y - y1)
        d = min(d, math.hypot(dx, dy))
    return max(0.0, min(1.0, (d - .3) / 1.2))


def top_mat(x, y, h):
    if h <= -2.9:
        return "HieloOscuro"
    return "Nieve"


def wall_disp(x, y, z):
    n1 = noise.noise(Vector((x * .45, y * .45, z * .7)))
    n2 = noise.noise(Vector((x * 1.7, y * 1.7, z * 2.1)))
    return .08 + .32 * (.5 + .5 * n1) + .1 * (.5 + .5 * n2)


def fill(sec, mat, loops, z, normal=(0, 0, 1)):
    """Polígono (con agujeros) triangulado a la cota z."""
    vl = [[Vector((p[0], p[1], z)) for p in loop] for loop in loops]
    flat = [v for loop in vl for v in loop]
    for tri in geometry.tessellate_polygon(vl):
        face(sec, mat, [tuple(flat[i]) for i in tri], normal)


def strata(z, lo, hi, kind):
    """Material de una franja de pared: estratos de hielo."""
    t = (z - lo) / max(hi - lo, 1e-6)
    if kind == "pozo":   # DESHIELO: hielo claro solo junto al borde, luego hielo oscuro y roca hasta el fondo
        return "Hielo" if t > .955 else ("HieloOscuro" if t > .78 else "Roca")
    if kind == "grieta":
        return "HieloOscuro" if t < .45 else "Hielo"
    return "Hielo" if (t < .3 or t > .62) else "HieloMarino"


def wall(pts, closed, lo, hi, open_side_left, kind, cornice=True):
    """Pared de hielo a lo largo de una polilínea; la cara mira al lado abierto (izquierda si open_side_left)."""
    n = len(pts)
    P = [Vector((p[0], p[1], 0)) for p in pts]
    segs = range(n) if closed else range(n - 1)
    seg_n = {}
    for i in segs:
        a, b = P[i], P[(i + 1) % n]
        d = (b - a)
        if d.length < 1e-6:
            seg_n[i] = Vector((0, 0, 0)); continue
        d.normalize()
        seg_n[i] = Vector((-d.y, d.x, 0)) if open_side_left else Vector((d.y, -d.x, 0))
    vn = []
    for i in range(n):
        acc_ = Vector((0, 0, 0))
        for j in (i - 1, i):
            if closed or 0 <= j < n - 1:
                acc_ += seg_n.get(j % n, Vector((0, 0, 0)))
        vn.append(acc_.normalized() if acc_.length > 1e-6 else Vector((0, 0, 0)))
    # longitud acumulada para el ahusado en los extremos de las polilíneas abiertas
    s = [0.0]
    for i in range(1, n):
        s.append(s[-1] + (P[i] - P[i - 1]).length)
    total = s[-1]
    nz = max(2, int(round((hi - lo) / .7)))
    grid = []
    for i in range(n):
        taper = 1.0 if closed else min(1.0, s[i] / .8, (total - s[i]) / .8)
        taper *= flush_factor(P[i].x, P[i].y)
        col = []
        for k in range(nz + 1):
            z = lo + (hi - lo) * k / nz
            zt = 0.0 if k in (0, nz) else 1.0   # los bordes coinciden con las tapas: sin rendijas
            p = Vector((P[i].x, P[i].y, z))
            col.append(p - vn[i] * wall_disp(p.x, p.y, z) * taper * zt)
        grid.append(col)
    for i in segs:
        j = (i + 1) % n
        nrm = seg_n[i]
        if nrm.length < .5:
            continue
        for k in range(nz):
            zm = lo + (hi - lo) * (k + .5) / nz
            face("Terreno", strata(zm, lo, hi, kind), [grid[i][k], grid[j][k], grid[j][k + 1], grid[i][k + 1]], tuple(nrm))
    if not cornice:
        return
    # cornisa de nieve: labio irregular que asoma sobre el borde (sin colisión) y carámbanos debajo
    for i in segs:
        j = (i + 1) % n
        a, b = P[i] + Vector((0, 0, hi)), P[j] + Vector((0, 0, hi))
        if flush_factor((a.x + b.x) / 2, (a.y + b.y) / 2) < .99:
            continue
        oa = vn[i] * (.12 + .1 * (.5 + .5 * noise.noise(a * .3)))
        ob = vn[j] * (.12 + .1 * (.5 + .5 * noise.noise(b * .3)))
        dz = Vector((0, 0, -.16))
        nrm = seg_n[i]
        face("Terreno", "Nieve", [a, b, b + ob + dz * .4, a + oa + dz * .4], tuple(nrm + Vector((0, 0, 1))))
        face("Terreno", "Nieve", [a + oa + dz * .4, b + ob + dz * .4, b + dz - vn[j] * .25, a + dz - vn[i] * .25], tuple(nrm))
        if RNG.random() < .22:
            m = (a + b) / 2 + vn[i] * .1
            cone("Terreno", "Hielo", m.x, m.y, hi - .12, RNG.uniform(.04, .08), -RNG.uniform(.15, .55), 4, RNG.random())


def foot_drifts(pts, closed, z, open_side_left, every=2.2):
    """Ventisqueros bajos al pie de una pared, del lado abierto (<= 0,25 m)."""
    n = len(pts)
    segs = range(n) if closed else range(n - 1)
    run = 0.0
    for i in segs:
        a, b = Vector((*pts[i], z)), Vector((*pts[(i + 1) % n], z))
        d = b - a
        if d.length < 1e-6:
            continue
        run += d.length
        if run < every:
            continue
        run = 0.0
        m = (a + b) / 2
        if flush_factor(m.x, m.y) < .99 or RNG.random() < .3:
            continue
        t = d.normalized()
        nrm = Vector((-t.y, t.x, 0)) if open_side_left else Vector((t.y, -t.x, 0))
        L_ = RNG.uniform(1.6, 3.4)
        dep = RNG.uniform(.7, 1.4)
        h = RNG.uniform(.12, .24)
        p0, p1 = m - t * L_ / 2 + nrm * .05, m + t * L_ / 2 + nrm * .05
        q0, q1 = p0 + nrm * dep + t * .4, p1 + nrm * dep - t * .4
        up = Vector((0, 0, h))
        face("Terreno", "Nieve", [p0 + up, p1 + up, q1, q0], tuple(nrm + Vector((0, 0, 2))), True)
        face("Terreno", "Nieve", [p0, p0 + up, q0], tuple(-t), True)
        face("Terreno", "Nieve", [p1, q1, p1 + up], tuple(t), True)


def boundary_skirt():
    """Caras verticales (por las dos caras) en el borde del mapa, entre el suelo del mapa y el anillo interior del
    fondo, allí donde no coinciden (el escalón del glaciar en x = ±95): nada se ve a través del borde."""
    na = 288
    angs = [-math.pi / 8 + k * math.tau / na for k in range(na)]

    def rim(aa):
        r0 = min(95 / max(abs(math.cos(aa)), 1e-6), 59 / max(abs(math.sin(aa)), 1e-6))
        return Vector((r0 * math.cos(aa), r0 * math.sin(aa), ground(None, aa, r0, r0)))

    def map_h(x, y):
        return max(0.0, height_at(max(-94.99, min(94.99, x)), max(-58.99, min(58.99, y))))
    breaks = [Vector((*L.GLACIER_EDGE[0], 0)), Vector((*L.GLACIER_EDGE[-1], 0))]
    for k in range(na):
        p, q = rim(angs[k]), rim(angs[(k + 1) % na])
        seg = q - p
        if seg.length < 1e-6:
            continue
        ts = [i / max(1, int(seg.length / .25)) for i in range(max(1, int(seg.length / .25)) + 1)]
        for b in breaks:   # escalones exactos del suelo del mapa
            t = (b - p).xy.dot(seg.xy) / seg.xy.length_squared
            if 0 < t < 1 and ((p + seg * t) - b).xy.length < .05:
                ts += [t - 1e-4, t + 1e-4]
        ts.sort()
        prev = None
        for t in ts:
            pt = p + seg * t
            cur = (pt, map_h(pt.x + (1e-3 if pt.x < 0 else -1e-3), pt.y + (1e-3 if pt.y < 0 else -1e-3)))
            if prev is not None:
                (a, ha), (b, hb) = prev, cur
                la, ua = sorted((ha, a.z))
                lb, ub = sorted((hb, b.z))
                if max(ua - la, ub - lb) > .01:
                    quad = [(a.x, a.y, la), (b.x, b.y, lb), (b.x, b.y, ub), (a.x, a.y, ua)]
                    if ua - la < 1e-3:
                        quad.pop(3)
                    elif ub - lb < 1e-3:
                        quad.pop(2)
                    nrm = Vector((-(b.y - a.y), b.x - a.x, 0))
                    face("Terreno", "Hielo", quad, tuple(nrm))
                    face("Terreno", "Hielo", quad, tuple(-nrm))
            prev = cur


def poly_ccw(poly):
    return L.area(poly) > 0


def pit_hole(p):
    """Hueco de un pozo (por dentro de sus paredes de colisión de 0,3 m), antihorario."""
    t = L.WALL_T
    return [(p[1] + t, p[3] + t), (p[2] - t, p[3] + t), (p[2] - t, p[4] - t), (p[1] + t, p[4] - t)]


def densify(loop, step=.6):
    """Puntos cada ~step m a lo largo de un contorno cerrado (para el relieve de las paredes)."""
    out = []
    for a, b in zip(loop, loop[1:] + loop[:1]):
        n = max(1, int(math.dist(a, b) / step))
        out += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n)]
    return out


def build_pits():
    """DESHIELO: cada pozo es un agujero de verdad. Paredes de hielo con relieve (hacia dentro del hielo, nunca hacia el
    hueco) desde el borde hasta el fondo (hielo claro, hielo oscuro y roca), cornisa de nieve con carámbanos, fondo de roca,
    y en el borde (la cara de arriba de sus paredes de colisión) una banda de peligro con balizas."""
    t = L.WALL_T
    for name, x0, x1, y0, y1, top, bed, side in L.pit_rects():
        hole = pit_hole((name, x0, x1, y0, y1))
        wall(densify(hole), True, bed, top, open_side_left=True, kind="pozo")
        fill("Terreno", "Roca", [hole], bed)                  # fondo de roca, sin agua que brille: se lee hondo
        # carámbanos colgando del borde (bajo la cornisa de nieve, en la arista: nunca delante de la pared)
        hx0, hy0 = hole[0]
        hx1, hy1 = hole[2]
        for (ax, ay, bx, by, nx, ny) in ((hx0, hy0, hx1, hy0, 0, 1), (hx0, hy1, hx1, hy1, 0, -1),
                                         (hx0, hy0, hx0, hy1, 1, 0), (hx1, hy0, hx1, hy1, -1, 0)):
            Ls = math.dist((ax, ay), (bx, by))
            for k in range(int(Ls / .45)):
                if RNG.random() < .25:
                    continue
                u = (k + RNG.uniform(.2, .8)) * .45 / Ls
                px, py = ax + (bx - ax) * u + nx * .02, ay + (by - ay) * u + ny * .02
                cone("Terreno", "Hielo" if RNG.random() < .7 else "HieloMarino", px, py, top - .1,
                     RNG.uniform(.05, .12), -RNG.uniform(.35, 1.4), 4, RNG.random())
        # banda de peligro sobre el borde (0,3 m) y balizas cada ~3 m
        for (a0, b0, a1, b1) in ((x0, y0, x1, y0 + t), (x0, y1 - t, x1, y1), (x0, y0 + t, x0 + t, y1 - t),
                                 (x1 - t, y0 + t, x1, y1 - t)):
            box("Terreno", "Peligro", a0, b0, a1, b1, top, top + .015)
        for (ax, ay, bx, by) in ((x0, y0 + t / 2, x1, y0 + t / 2), (x0, y1 - t / 2, x1, y1 - t / 2),
                                 (x0 + t / 2, y0, x0 + t / 2, y1), (x1 - t / 2, y0, x1 - t / 2, y1)):
            Ls = math.dist((ax, ay), (bx, by))
            n = max(1, int(Ls / 3.0))
            for k in range(n):
                u = (k + .5) / n
                px, py = ax + (bx - ax) * u, ay + (by - ay) * u
                box("Terreno", "Neon_Naranja", px - .07, py - .07, px + .07, py + .07, top + .015, top + .075)
    build_ring()


def ring_loop(r):
    """Círculo antihorario de ~0,6 m de lado (el mismo para el hueco del suelo y la pared: sin rendijas)."""
    n = max(48, int(math.tau * r / .6))
    return [(r * math.cos(k * math.tau / n), r * math.sin(k * math.tau / n)) for k in range(n)]


def walkway_angles():
    """Ángulos (rad) de las cuatro pasarelas del foso: los de la mitad A y sus reflejos."""
    a = [math.radians(v) for v in L.WALKWAY_ANGLES]
    return a + [math.pi - v for v in a]


def off_walkways(a, m):
    return all(abs((a - w + math.pi) % math.tau - math.pi) > m for w in walkway_angles())


def ring_band(sec, mat, r0, r1, z0, z1, n=160):
    """Corona plana de r0 a r1 con sus cantos (banda de peligro sobre las paredes del foso)."""
    def p(r, a, z):
        return (r * math.cos(a), r * math.sin(a), z)
    for k in range(n):
        a0, a1 = k * math.tau / n, (k + 1) * math.tau / n
        am = (a0 + a1) / 2
        face(sec, mat, [p(r0, a0, z1), p(r1, a0, z1), p(r1, a1, z1), p(r0, a1, z1)], (0, 0, 1))
        face(sec, mat, [p(r1, a0, z0), p(r1, a1, z0), p(r1, a1, z1), p(r1, a0, z1)], (math.cos(am), math.sin(am), 0))
        face(sec, mat, [p(r0, a1, z0), p(r0, a0, z0), p(r0, a0, z1), p(r0, a1, z1)], (-math.cos(am), -math.sin(am), 0))


def build_ring():
    """DESHIELO v2: foso del taladro. Anillo de 4 m alrededor de la isla de la torre: paredes con relieve (la de fuera
    mira al centro, la de la isla hacia fuera), fondo de roca, carámbanos y banda de peligro con balizas en los dos
    bordes (sin carámbanos ni balizas bajo las pasarelas)."""
    R = L.RING
    top, bed = R["top"], R["bed"]
    outer, inner = ring_loop(L.ROc), ring_loop(L.RIc)
    wall(outer, True, bed, top, open_side_left=True, kind="pozo")
    wall(inner[::-1], True, bed, top, open_side_left=True, kind="pozo")
    fill("Terreno", "Roca", [outer, inner], bed)
    for r, sgn in ((L.ROc, -1), (L.RIc, 1)):          # el carámbano asoma 2 cm hacia el hueco
        n = int(math.tau * r / .45)
        for k in range(n):
            if RNG.random() < .25:
                continue
            a = (k + RNG.uniform(.2, .8)) * math.tau / n
            if not off_walkways(a, 1.6 / r):
                continue
            rr = r + sgn * .02
            cone("Terreno", "Hielo" if RNG.random() < .7 else "HieloMarino", rr * math.cos(a), rr * math.sin(a), top - .1,
                 RNG.uniform(.05, .12), -RNG.uniform(.35, 1.4), 4, RNG.random())
    for r0, r1 in ((L.RI, L.RIc), (L.ROc, L.RO)):
        ring_band("Terreno", "Peligro", r0, r1, top, top + .015)
        rm = (r0 + r1) / 2
        n = int(math.tau * rm / 3.0)
        for k in range(n):
            a = (k + .5) * math.tau / n
            if not off_walkways(a, 1.4 / rm):
                continue
            px, py = rm * math.cos(a), rm * math.sin(a)
            box("Terreno", "Neon_Naranja", px - .07, py - .07, px + .07, py + .07, top + .015, top + .075)


def build_terrain():
    boundary_skirt()
    tr, gl, ta, tb = L.TRENCH, L.GLACIER, L.TONGUE_A, L.TONGUE_B
    # tapas (DESHIELO: con los huecos de los pozos; los del glaciar también atraviesan el suelo a 0 m de debajo)
    pits = L.pit_rects()
    fill("Terreno", "Nieve", [MAP_RECT, tr] + [pit_hole(p) for p in pits if p[5] >= 0]
         + [ring_loop(L.ROc), ring_loop(L.RIc)], 0.0)   # v2: foso del taladro (la isla es el lazo de dentro)
    fill("Terreno", "HieloOscuro", [tr] + [pit_hole(p) for p in pits if p[5] < 0], -3.0)
    fill("Terreno", "Nieve", [gl] + [pit_hole(p) for p in pits if p[5] > 3], 3.5)
    build_pits()
    for t in (ta, tb):
        fill("Terreno", "Nieve", [t], 1.75)
    # suelo de chapa de los hangares (sobre la nieve)
    for s in (-1, 1):
        x0, x1 = sorted((s * 95, s * 79))
        box("Hangar", "Placa", x0, -9.6, x1, 9.6, 0, .02)
    # grieta: paredes mirando al cauce (dentro del polígono), relieve hacia el suelo
    ccw = poly_ccw(tr)
    wall(tr, True, -3.0, 0.0, open_side_left=ccw, kind="grieta")
    foot_drifts(tr, True, -3.0, open_side_left=ccw)
    # meseta: borde sur (polilínea abierta), mirando al sur
    edge = L.GLACIER_EDGE
    wall(edge, False, 0.0, 3.5, open_side_left=False, kind="glaciar")
    foot_drifts(edge, False, 0.0, open_side_left=False, every=1.8)
    # lenguas: solo los tramos fuera de la meseta
    for t in (ta, tb):
        ccw_t = poly_ccw(t)
        n = len(t)
        start = next(i for i in range(n) if L.in_poly(t[i], gl))
        run = []
        for k in range(n + 1):
            p = t[(start + k) % n]
            if L.in_poly(p, gl):
                if len(run) > 1:
                    run.append(p)
                    wall(run, False, 0.0, 1.75, open_side_left=not ccw_t, kind="glaciar")
                    foot_drifts(run, False, 0.0, open_side_left=not ccw_t)
                run = [p]
            else:
                run.append(p)


# ═════════════════════════ piezas ═════════════════════════
def sector_of(e):
    if e["side"] == "C":
        return "Centro"
    z = e["zone"]
    if z.startswith("spawn_"):
        return "Hangar"
    if z.startswith(("glaciar", "terrazas_")):
        return "Glaciar"
    if z.startswith(("grieta", "muelle_")):
        return "Grieta"
    if z.startswith(("patio_", "centro")):
        return "Patios"
    # fuera / perímetro / visual: por posición
    g = e["geo"]
    cx = (g[0] + g[2]) / 2 if e["kind"] in ("box", "floor") else g[0]
    cy = (g[1] + g[3]) / 2 if e["kind"] in ("box", "floor") else g[1]
    if cy >= 20:
        return "Glaciar"
    if cy < -38:
        return "Grieta"
    if abs(cx) > 78 and abs(cy) < 10:
        return "Hangar"
    return "Patios"


def is_b(e):
    return e["side"] == "B"


def toward_centre(x0, y0, x1, y1):
    """Fachadas de un bloque que miran hacia el juego (el punto): [(a, b, normal)]."""
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    d = Vector((-cx, -cy, 0))
    d = d.normalized() if d.length > 1e-6 else Vector((0, -1, 0))
    out = []
    for a, b, n in (((x0, y0), (x1, y0), (0, -1, 0)), ((x1, y0), (x1, y1), (1, 0, 0)),
                    ((x1, y1), (x0, y1), (0, 1, 0)), ((x0, y1), (x0, y0), (-1, 0, 0))):
        if Vector(n).dot(d) > .3:
            out.append((a, b, n))
    return out or [((x0, y0), (x1, y0), (0, -1, 0))]


def snow_cap(sec, x0, y0, x1, y1, z, h=.1):
    box(sec, "Nieve", x0 + .03, y0 + .03, x1 - .03, y1 - .03, z, z + h)


def icicles(sec, p0, p1, z, out, dens=2.2, maxlen=.5):
    p0, p1 = Vector(p0), Vector(p1)
    n = max(1, int((p1 - p0).length * dens))
    for k in range(n):
        if RNG.random() < .35:
            continue
        t = (k + RNG.random()) / n
        p = p0 + (p1 - p0) * t + Vector(out) * .05
        cone(sec, "Hielo", p.x, p.y, z, RNG.uniform(.035, .075), -RNG.uniform(.12, maxlen), 4, RNG.random())


def drift(sec, x0, y0, x1, y1, z, side, depth=.9, h=.22):
    """Ventisquero bajo contra una cara (side: 'N','S','E','W'); sin colisión."""
    if side in "NS":
        L_ = x1 - x0
        a = x0 + L_ * RNG.uniform(0, .25)
        b = x1 - L_ * RNG.uniform(0, .25)
        yw = y1 if side == "N" else y0
        s = 1 if side == "N" else -1
        face(sec, "Nieve", [(a, yw, z + h), (b, yw, z + h), (b - .3, yw + s * depth, z), (a + .3, yw + s * depth, z)], (0, s, 2))
        face(sec, "Nieve", [(a, yw, z), (a, yw, z + h), (a + .3, yw + s * depth, z)], (-1, 0, 0))
        face(sec, "Nieve", [(b, yw, z), (b - .3, yw + s * depth, z), (b, yw, z + h)], (1, 0, 0))
    else:
        L_ = y1 - y0
        a = y0 + L_ * RNG.uniform(0, .25)
        b = y1 - L_ * RNG.uniform(0, .25)
        xw = x1 if side == "E" else x0
        s = 1 if side == "E" else -1
        face(sec, "Nieve", [(xw, a, z + h), (xw, b, z + h), (xw + s * depth, b - .3, z), (xw + s * depth, a + .3, z)], (s, 0, 2))
        face(sec, "Nieve", [(xw, a, z), (xw, a, z + h), (xw + s * depth, a + .3, z)], (0, -1, 0))
        face(sec, "Nieve", [(xw, b, z), (xw + s * depth, b - .3, z), (xw, b, z + h)], (0, 1, 0))


def on_floor(z):
    return any(abs(z - v) < 1e-3 for v in (0, 1.75, 3.5, -3.0))


def drum_sign(sec, cx, cy, rr, ang, z, txt, mat, size, panel="Acero"):
    """Rótulo sobre un panel plano tangente a un tambor: los extremos del panel entran en la pared curva."""
    w = len(txt) * size * .62 + .4
    sag = rr - math.sqrt(max(rr * rr - (w / 2) ** 2, 0))
    d = 2 * sag + .35
    u = Vector((math.cos(ang), math.sin(ang), 0))
    pc = Vector((cx, cy, 0)) + u * (rr + .15 - d / 2)
    obox(sec, panel, pc.x, pc.y, d, w, ang, z - .2, z + size * .75 + .2)
    pt = Vector((cx, cy, 0)) + u * (rr + .18)
    text_mesh(sec, mat, txt, Vector((pt.x, pt.y, z)), ang + math.pi / 2, size, .03)


def walkway_piece(e, sec):
    """v2 · pasarela mecánica del foso del taladro (obox radial): tablero de rejilla con cantos de peligro y andamio
    hasta el fondo; celosías laterales (barandal de 1 m: postes, cordones y diagonales dentro de su colisión); grupos
    hidráulicos a los lados de la boca con rueda dentada y brazo que sujeta la celosía."""
    cx, cy, w, d, a = e["geo"]
    z0, z1 = e["z0"], e["z1"]
    u = (math.cos(a), math.sin(a))
    v = (-math.sin(a), math.cos(a))
    rc = cx * u[0] + cy * u[1]                     # radio del centro de la pieza
    vc = cx * v[0] + cy * v[1]                     # desplazamiento lateral
    def P(r, vv, z):
        return (r * u[0] + vv * v[0], r * u[1] + vv * v[1], z)
    b = is_b(e)
    if e["role"] == "pasarela":
        r0, r1 = rc - w / 2, rc + w / 2
        obox(sec, "Acero", cx, cy, w, d, a, z0, z1 - .04, bottom=True)
        obox(sec, "Placa", cx, cy, w, d - .24, a, z1 - .04, z1)
        for s_ in (-1, 1):
            q = P(rc, s_ * (d / 2 - .06), 0)
            obox(sec, "Peligro", q[0], q[1], w, .12, a, z1 - .04, z1)
        # andamio bajo el tablero, en la parte del hueco: dos pórticos de tubo hasta el fondo
        bed = L.RING["bed"]
        rs = (12.4, 14.2)
        for rr in rs:
            for vv in (-.7, .7):
                tube(sec, "Acero", P(rr, vv, bed), P(rr, vv, z0), .05)
                q = P(rr, vv, bed)
                box(sec, "Acero", q[0] - .14, q[1] - .14, q[0] + .14, q[1] + .14, bed, bed + .04)
        zz = bed + 1.0
        k = 0
        while zz < z0 - .6:
            for rr in rs:
                tube(sec, "Acero", P(rr, -.7, zz), P(rr, .7, zz), .035)
            for vv in (-.7, .7):
                tube(sec, "Acero", P(rs[0], vv, zz), P(rs[1], vv, zz), .035)
                z2 = min(zz + 2.0, z0 - .05)
                if k % 2:
                    tube(sec, "Acero", P(rs[0], vv, zz), P(rs[1], vv, z2), .03)
                else:
                    tube(sec, "Acero", P(rs[1], vv, zz), P(rs[0], vv, z2), .03)
            zz += 2.0
            k += 1
        return
    if e["role"] == "pasarela_baranda":            # celosía: 0,1 m de grueso, de z0 (tablero) a z1
        r0, r1 = rc - w / 2, rc + w / 2
        n = max(2, int(round(w / 1.15)))
        for k in range(n + 1):
            q = P(r0 + (r1 - r0) * k / n, vc, 0)
            obox(sec, "Acero", q[0], q[1], .08, .08, a, z0, z1 - .07)
        beam(sec, "Peligro", P(r0, vc, z1 - .035), P(r1, vc, z1 - .035), .07)
        beam(sec, "Acero", P(r0, vc, z0 + .05), P(r1, vc, z0 + .05), .06)
        for k in range(n):
            ra, rb_ = r0 + (r1 - r0) * k / n + .05, r0 + (r1 - r0) * (k + 1) / n - .05
            p0, p1 = (P(ra, vc, z0 + .09), P(rb_, vc, z1 - .1)) if k % 2 == 0 else (P(ra, vc, z1 - .1), P(rb_, vc, z0 + .09))
            beam(sec, "Acero", p0, p1, .04)
        return
    # grupo hidráulico: caja de acero con banda de peligro y baliza; rueda dentada en la cara de fuera; brazo a la celosía
    side = 1 if vc > 0 else -1
    obox(sec, "Acero", cx, cy, w, d, a, z0, z1 - .1)
    obox(sec, "Peligro", cx, cy, w, d, a, z1 - .1, z1)
    q = P(rc, vc, 0)
    obox(sec, "Neon_Cian" if b else "Neon_Naranja", q[0], q[1], .16, .16, a, z1, z1 + .04)
    fo = vc + side * d / 2                         # cara de fuera
    gear_c = (rc, (z0 + z1) / 2 - .05)
    tube(sec, "Placa", P(gear_c[0], fo, gear_c[1]), P(gear_c[0], fo + side * .05, gear_c[1]), .3, 12)
    tube(sec, "Acero", P(gear_c[0], fo, gear_c[1]), P(gear_c[0], fo + side * .06, gear_c[1]), .08, 8)
    for k in range(8):                             # dientes, dentro de los 6 cm que puede asomar
        t = k * math.tau / 8
        rr_, zz = gear_c[0] + .33 * math.cos(t), gear_c[1] + .33 * math.sin(t)
        tube(sec, "Placa", P(rr_, fo, zz), P(rr_, fo + side * .05, zz), .045, 6)
    fi = vc - side * d / 2                         # cara de dentro (hacia el tablero)
    r_in = rc - w / 2
    tube(sec, "Acero", P(r_in + .45, fi, z1 - .2), P(r_in + .2, fi - side * .1, z1 + .05), .06, 8)      # cilindro
    tube(sec, "Placa", P(r_in + .2, fi - side * .1, z1 + .05), P(r_in + .02, side * .85 + side * .05, 1.02), .03, 6)  # vástago
    return


def piece(e):
    k, r, g, z0, z1 = e["kind"], e["role"], e["geo"], e["z0"], e["z1"]
    sec = sector_of(e)
    name = e["name"]
    if r in ("limite",) or e.get("terrain") or (k == "floor" and r in FLOOR_ROLES):
        return
    if r.startswith("neon_"):
        mat = {"neon_cian": "Neon_Cian", "neon_rojo": "Neon_Rojo", "neon_naranja": "Neon_Naranja",
               "neon_equipo": "Neon_EquipoB" if is_b(e) else "Neon_Equipo"}[r]
        if is_b(e) and r == "neon_naranja" and "HAB" in name:
            mat = "Neon_Cian"
        box(sec, mat, *g, z0, z1, bottom=True)
        return
    if r == "holo":
        if "GLACIUS" in name:
            box(sec, "Acero", g[0], g[1] - .25, g[2], g[3] + .05, z0 - .3, z1 + .3)   # bastidor anclado a la fachada
            text_mesh(sec, "Neon_Rojo" if is_b(e) else "Neon_Cian", "COMMS·Z7" if is_b(e) else "GLACIUS",
                      Vector(((g[0] + g[2]) / 2, g[1] - .3, z0 + .6)), 0, 2.6 if is_b(e) else 3.1)
            box(sec, "Neon_Cian", g[0], g[1] - .3, g[2], g[1] - .24, z0 - .25, z0 - .15)
        else:  # mesa táctica
            box(sec, "Acero", *g, z0, z1 - .12)
            box(sec, "Neon_Cian", g[0] + .1, g[1] + .1, g[2] - .1, g[3] - .1, z1 - .12, z1 - .08)
        return
    if k == "floor" and r == "puente":
        x0, y0, x1, y1 = g
        box(sec, "Hielo", x0, y0, x1, y1, z0 - .15, z1, top="Nieve", bottom=True)
        for xr in (x0 + .12, x1 - .12):
            for yy in [y0 + .3 + t * (y1 - y0 - .6) / 4 for t in range(5)]:
                box(sec, "Acero", xr - .05, yy - .05, xr + .05, yy + .05, z1, z1 + 1.0)
            box(sec, "Acero", xr - .04, y0 + .3, xr + .04, y1 - .3, z1 + .95, z1 + 1.03)
            box(sec, "Neon_Cian", xr - .03, y0 + .3, xr + .03, y1 - .3, z1 + .02, z1 + .05)
        for yy in (y0, y1):
            icicles(sec, (x0, yy, 0), (x1, yy, 0), z0 - .15, (0, 0, 0), 3, .35)
        return
    if k in ("ramp", "stairs"):
        x0, y0, x1, y1, d = g
        lo, hi = z0, z1
        metal = k == "stairs" and "hielo" not in name.lower() or "servicio" in name.lower()
        top_m = "Placa" if metal else "Nieve"
        side_m = "Acero" if metal else "Hielo"

        def zt(x, y):
            t = {"N": (y - y0) / (y1 - y0), "S": (y1 - y) / (y1 - y0), "E": (x - x0) / (x1 - x0), "W": (x1 - x) / (x1 - x0)}[d]
            return lo + t * (hi - lo)
        if k == "ramp":
            c = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            face(sec, top_m, [(x, y, zt(x, y)) for x, y in c], (0, 0, 1))
            for a, b, n in ((c[0], c[1], (0, -1, 0)), (c[1], c[2], (1, 0, 0)), (c[2], c[3], (0, 1, 0)), (c[3], c[0], (-1, 0, 0))):
                za, zb = zt(*a), zt(*b)
                if za - lo < 1e-3 and zb - lo < 1e-3:
                    continue
                face(sec, side_m, [(a[0], a[1], lo), (b[0], b[1], lo), (b[0], b[1], zb), (a[0], a[1], za)], n)
            if metal:  # bandas de peligro a los lados
                for xx in ((x0, x0 + .25) if d in "NS" else ()):
                    pass
            return
        along = (y1 - y0) if d in "NS" else (x1 - x0)
        n = max(2, int(round((hi - lo) / .22)))
        for s_ in range(n):
            t0, t1 = s_ / n, (s_ + 1) / n
            zz = lo + (hi - lo) * (s_ + 1) / n
            if d == "N":
                bx = (x0, y0 + along * t0, x1, y0 + along * t1)
            elif d == "S":
                bx = (x0, y1 - along * t1, x1, y1 - along * t0)
            elif d == "E":
                bx = (x0 + along * t0, y0, x0 + along * t1, y1)
            else:
                bx = (x1 - along * t1, y0, x1 - along * t0, y1)
            box(sec, top_m if metal else "Hielo", *bx, lo, zz, top="Placa" if metal else "Nieve")
        return   # barandillas: elementos "barandal" del trazado (postes hasta los peldaños y colisión)
    if r == "barandal":
        if e.get("rail") == "puente":       # postes y pasamanos los dibuja el puente; aquí solo hay colisión
            return
        x0, y0, x1, y1 = g
        xm, fa, fb = (x0 + x1) / 2, e["fa"], e["fb"]
        h = z1 - max(fa, fb)
        posts = [(y0, fa)] + ([(y1, fb)] if e.get("last") else [])
        for (yy, ff) in posts:              # poste anclado al peldaño (entra 5 cm)
            box(sec, "Acero", xm - .05, yy - .05, xm + .05, yy + .05, ff - .05, ff + h)
        beam(sec, "Peligro", (xm, y0, fa + h - .04), (xm, y1, fb + h - .04), .07)    # pasamanos
        beam(sec, "Acero", (xm, y0, fa + h * .5), (xm, y1, fb + h * .5), .035)        # travesaño medio
        return
    if r == "muro":
        x0, y0, x1, y1 = g
        hangar = "Hangar" in name or "Dintel" in name or "Mampara" in name
        if "HAB" in name or "Caseta" in name:
            pm = "PanelOcre" if is_b(e) and "HAB" in name else "Panel"
            cbox(sec, pm, x0, y0, x1, y1, z0 + .35, z1, .05)
            box(sec, "Acero", x0 - .02, y0 - .02, x1 + .02, y1 + .02, z0, z0 + .35)
            if is_b(e) and "HAB" in name and z1 - z0 > 5 and max(x1 - x0, y1 - y0) > 3:   # HAB-7: franjas de peligro
                box(sec, "Peligro", x0 - .03, y0 - .03, x1 + .03, y1 + .03, z0 + 2.2, z0 + 2.45)
            # v4: rejilla arriba y aplique de luz sobre la cabeza, en las dos caras largas
            along_x = (x1 - x0) > (y1 - y0)
            Lw = (x1 - x0) if along_x else (y1 - y0)
            if Lw >= 3.0 and z1 - z0 >= 3.0:
                sides = ((((x0, y0), (x1, y0), (0, -1, 0)), ((x0, y1), (x1, y1), (0, 1, 0))) if along_x else
                         (((x0, y0), (x0, y1), (-1, 0, 0)), ((x1, y0), (x1, y1), (1, 0, 0))))
                for (fa, fb, nrm) in sides:
                    vent(sec, fa, fb, nrm, Lw * .3, z0 + (z1 - z0) * .7)
                    wall_lamp(sec, fa, fb, nrm, Lw * .72, z0 + 2.62, "Neon_Cian" if is_b(e) else "Neon_Naranja")
        elif "Dintel" in name:
            box(sec, "Acero", x0, y0, x1, y1, z0, z1, bottom=True)
            box(sec, "Peligro", x0 - .03, y0 - .03, x1 + .03, y1 + .03, z0, z0 + .2, bottom=True)
            if "este" in name:   # rótulo del hangar sobre la puerta principal, hacia el patio
                sx = 1 if (x0 + x1) < 0 else -1
                text_mesh(sec, "Neon_EquipoB" if is_b(e) else "Neon_Equipo", "BRAVO" if is_b(e) else "ALFA",
                          Vector(((x1 if sx > 0 else x0) + sx * .05, (y0 + y1) / 2, z0 + .6)), sx * math.pi / 2, 1.0, .03)
        else:
            cbox(sec, "Panel", x0, y0, x1, y1, z0 + .5, z1, .05)
            box(sec, "Acero", x0 - .03, y0 - .03, x1 + .03, y1 + .03, z0, z0 + .5)
            if hangar and z1 - z0 > 4 and max(x1 - x0, y1 - y0) > 2:   # costillas del hangar
                along_x = (x1 - x0) > (y1 - y0)
                Lw = (x1 - x0) if along_x else (y1 - y0)
                for t in range(1, int(Lw / 2.4) + 1):
                    u = (x0 if along_x else y0) + t * Lw / (int(Lw / 2.4) + 1)
                    if along_x:
                        box(sec, "Acero", u - .12, y0 - .12, u + .12, y1 + .12, z0 + .5, z1)
                    else:
                        box(sec, "Acero", x0 - .12, u - .12, x1 + .12, u + .12, z0 + .5, z1)
        snow_cap(sec, x0, y0, x1, y1, z1, .08)
        if on_floor(z0) and RNG.random() < .8:
            drift(sec, x0, y0, x1, y1, z0, "N" if (x1 - x0) > (y1 - y0) else "W", .7, .2)
        return
    if r == "techo":
        x0, y0, x1, y1 = g
        box(sec, "Acero", x0 - .3, y0 - .3, x1 + .3, y1 + .3, z0, z1, bottom=True)
        box(sec, "Nieve", x0 - .2, y0 - .2, x1 + .2, y1 + .2, z1, z1 + .18)
        for (a, b, o) in (((x0 - .3, y0 - .3), (x1 + .3, y0 - .3), (0, -1, 0)), ((x0 - .3, y1 + .3), (x1 + .3, y1 + .3), (0, 1, 0)),
                          ((x0 - .3, y0 - .3), (x0 - .3, y1 + .3), (-1, 0, 0)), ((x1 + .3, y0 - .3), (x1 + .3, y1 + .3), (1, 0, 0))):
            icicles(sec, (*a, 0), (*b, 0), z0, o, 1.6, .55)
        if "hangar" in name.lower():   # lucernarios y extractores
            for t in range(3):
                yy = y0 + (t + 1) * (y1 - y0) / 4
                box(sec, "Vidrio", x0 + 3, yy - .8, x1 - 3, yy + .8, z1 + .18, z1 + .35)
            cyl(sec, "Acero", x0 + 3, y1 - 3, .7, z1 + .18, z1 + 1.2, 12)
            cyl(sec, "Acero", x1 - 3, y0 + 3, .7, z1 + .18, z1 + 1.2, 12)
        return
    if r == "contenedor":
        x0, y0, x1, y1 = g
        tint = e.get("tint", 0)
        m = "Contenedor%d" % ((tint + 2) % 4 if is_b(e) else tint)
        along_x = (x1 - x0) > (y1 - y0)
        Lc, Wc = ((x1 - x0), (y1 - y0)) if along_x else ((y1 - y0), (x1 - x0))
        if abs(Lc - 6) < .01 and abs(Wc - 2.4) < .01 and abs(z1 - z0 - 2.6) < .01:   # v5: prop clonado
            yaw = (0 if not is_b(e) else math.pi) if along_x else (math.pi / 2 if not is_b(e) else -math.pi / 2)
            prop("Contenedor", build_container, "Contenedor0", (x0 + x1) / 2, (y0 + y1) / 2, z0, yaw, m)
            if on_floor(z0):
                drift(sec, x0, y0, x1, y1, z0, "N" if along_x else "W", .8, .22)
            return
        cbox(sec, m, x0, y0, x1, y1, z0, z1, .07)
        if z0 > 0.01 and not on_floor(z0):
            face(sec, m, [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], (0, 0, -1))
        along_x = (x1 - x0) > (y1 - y0)
        Lc = (x1 - x0) if along_x else (y1 - y0)
        nr = int(Lc / .5)
        for t in range(1, nr):  # corrugado
            u = (x0 if along_x else y0) + t * Lc / nr
            if along_x:
                for yy, s in ((y0, -1), (y1, 1)):
                    box(sec, m, u - .07, yy + (s - 1) * .03, u + .07, yy + (s + 1) * .03, z0 + .12, z1 - .12)
            else:
                for xx, s in ((x0, -1), (x1, 1)):
                    box(sec, m, xx + (s - 1) * .03, u - .07, xx + (s + 1) * .03, u + .07, z0 + .12, z1 - .12)
        for (xa, ya) in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):  # esquineros
            box(sec, "Acero", xa - .08, ya - .08, xa + .08, ya + .08, z0, z1)
        # v4: puertas en el extremo de mayor coordenada: cuatro barras de cierre con manetas, junta central y carriles
        if along_x:
            fa, fb, nrm, Le = (x1, y0), (x1, y1), (1, 0, 0), y1 - y0
        else:
            fa, fb, nrm, Le = (x0, y1), (x1, y1), (0, 1, 0), x1 - x0
        wbox(sec, "Acero", fa, fb, nrm, Le / 2 - .012, Le / 2 + .012, z0 + .12, z1 - .12, 0, .012)
        for zz in (z0 + .1, z1 - .22):
            wbox(sec, "Acero", fa, fb, nrm, .1, Le - .1, zz, zz + .12, 0, .035)
        for u in (.35, Le / 2 - .32, Le / 2 + .32, Le - .35):
            wbox(sec, "Acero", fa, fb, nrm, u - .025, u + .025, z0 + .22, z1 - .22, 0, .05)
            zm = z0 + (z1 - z0) * .45
            wbox(sec, "Acero", fa, fb, nrm, u - .02, u + .02, zm - .1, zm + .1, .05, .06)
            wbox(sec, "Peligro", fa, fb, nrm, u + .02, u + .14, zm - .025, zm + .025, .045, .06)
        snow_cap(sec, x0, y0, x1, y1, z1, .12)
        if on_floor(z0):
            drift(sec, x0, y0, x1, y1, z0, "N" if along_x else "W", .8, .22)
        return
    if r == "tanque":
        cx, cy, rr = g
        tank_shell(sec, "Tanque", cx, cy, rr, z0, z1 + .04, .24)          # v5: faldón con brida y cabeza toriesférica
        for zz in (z0 + .3, z0 + (z1 - z0) * .5, z1 - .6):
            flange_ring(sec, "Acero", cx, cy, rr, zz)
        lathe(sec, "Acero", cx, cy, z1 - .02, [(.3, 0), (.3, .16), (.36, .16), (.36, .22), (0, .22)], 16)   # boca superior
        for q in range(8):   # pernos de anclaje sobre la brida del faldón
            a_ = q * math.tau / 8 + .2
            cyl(sec, "Acero", cx + (rr + .03) * math.cos(a_), cy + (rr + .03) * math.sin(a_), .035, z0 + .12, z0 + .18, 6)
        cyl(sec, "Contenedor0" if is_b(e) else "Peligro", cx, cy, rr + .03, z0 + .9, z0 + 1.15, 28, top=False)
        if is_b(e):   # bando B: segunda franja y escalerilla
            cyl(sec, "Contenedor0", cx, cy, rr + .03, z0 + 1.35, z0 + 1.5, 28, top=False)
            a2 = math.atan2(-cy, -cx) + .6
            pc = Vector((cx + (rr + .1) * math.cos(a2), cy + (rr + .1) * math.sin(a2), 0))
            tg = Vector((-math.sin(a2), math.cos(a2), 0)) * .22
            for s in (-1, 1):   # largueros
                beam(sec, "Acero", tuple(pc + tg * s + Vector((0, 0, z0 + .2))), tuple(pc + tg * s + Vector((0, 0, z1 - .3))), .05)
            for zz in [z0 + .4 + q * .35 for q in range(int((z1 - z0 - .8) / .35))]:   # peldaños
                beam(sec, "Acero", tuple(pc - tg + Vector((0, 0, zz))), tuple(pc + tg + Vector((0, 0, zz))), .035)
            ctr = Vector((cx, cy, 0))
            for zz in (z0 + .5, (z0 + z1) / 2, z1 - .6):   # ménsulas que la anclan al tanque
                for s in (-1, 1):
                    pa = ctr + (pc - ctr).normalized() * (rr - .05) + tg * s
                    beam(sec, "Acero", tuple(pa + Vector((0, 0, zz))), tuple(pc + tg * s + Vector((0, 0, zz))), .05)
        cyl(sec, "Nieve", cx, cy, rr * .8, z1 - .2 + .24 * rr * .12, z1 - .1 + .24, 20)
        # v4: boca de hombre hacia el centro del mapa y una toma con brida, entre los anillos medio y alto
        ang = math.atan2(-cy, -cx)
        for (aa, zc, r_in, r_out, rad, cover) in ((ang, z0 + (z1 - z0) * .72, rr - .05, rr + .15, .35, .4),
                                                   (ang + 1.2, z1 - 1.2, rr - .05, rr + .32, .12, .2)):
            d = Vector((math.cos(aa), math.sin(aa), 0))
            c0 = Vector((cx, cy, zc))
            tube(sec, "Tanque" if rad < .2 else "Acero", tuple(c0 + d * r_in), tuple(c0 + d * r_out), rad, 16)
            tube(sec, "Acero", tuple(c0 + d * r_out), tuple(c0 + d * (r_out + .05)), cover, 16)
        a = RNG.random() * math.tau
        box(sec, "Neon_Rojo" if is_b(e) else "Neon_Cian", cx + (rr + .02) * math.cos(a) - .05, cy + (rr + .02) * math.sin(a) - .05,
            cx + (rr + .02) * math.cos(a) + .05, cy + (rr + .02) * math.sin(a) + .05, z0 + 1.6, z0 + 2.1)
        if on_floor(z0):
            lump(sec, "Nieve", cx - rr * .5, cy + rr * .9, z0, rr * .7, .2)
        return
    if r in ("hielo", "serac"):
        if k == "cyl":
            cx, cy, rr = g
            if r == "serac":
                crystal(sec, "Hielo", cx, cy, z0, rr * .95, z1 - z0, (RNG.uniform(-.2, .2), RNG.uniform(-.2, .2)), 7, RNG.random())
                for q in range(3):
                    a = q * 2.1 + RNG.random()
                    crystal(sec, "Hielo", cx + rr * .55 * math.cos(a), cy + rr * .55 * math.sin(a), z0, rr * .42,
                            (z1 - z0) * RNG.uniform(.35, .6), (0, 0), 5, RNG.random())
            else:
                crystal(sec, "Hielo", cx, cy, z0, rr * .9, z1 - z0, (0, 0), 6, RNG.random())
                crystal(sec, "Hielo", cx + rr * .45, cy - rr * .3, z0, rr * .45, (z1 - z0) * .6, (.1, -.05), 5, RNG.random())
            lump(sec, "Nieve", cx - rr * .3, cy + rr * .7, z0, rr * .8, .18)
        else:
            x0, y0, x1, y1 = g
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            obox(sec, "Hielo", cx, cy, (x1 - x0) * .95, (y1 - y0) * .95, RNG.uniform(-.1, .1), z0, z1 - .1)
            crystal(sec, "Hielo", cx, cy, z1 - .25, min(x1 - x0, y1 - y0) * .35, .35, (0, 0), 5)
            snow_cap(sec, x0 + .2, y0 + .2, x1 - .2, y1 - .2, z1 - .1, .08)
        return
    if r == "radomo" and is_b(e):
        # Cúpula HEIMDALL (bando B): tambor de chapa ocre y cúpula geodésica facetada con nervios de acero
        cx, cy, rr = g
        cyl(sec, "PanelOcre", cx, cy, rr, z0, z0 + 4, 16, top=False, smooth=False)
        cyl(sec, "Acero", cx, cy, rr + .05, z0, z0 + .6, 16, top=False, smooth=False)
        for q in range(16):
            ang = q * math.tau / 16
            box(sec, "Acero", cx + (rr + .02) * math.cos(ang) - .1, cy + (rr + .02) * math.sin(ang) - .1,
                cx + (rr + .02) * math.cos(ang) + .1, cy + (rr + .02) * math.sin(ang) + .1, z0 + .6, z0 + 4)
        sq = (z1 - z0 - 4) / rr
        rings, seg = 4, 10
        for kq in range(rings):
            a0, a1 = kq * math.pi / 2 / rings, (kq + 1) * math.pi / 2 / rings
            for i in range(seg):
                u0 = (i + .5 * (kq % 2)) * math.tau / seg
                u1 = u0 + math.tau / seg
                p = lambda u, a: (cx + rr * math.cos(a) * math.cos(u), cy + rr * math.cos(a) * math.sin(u), z0 + 4 + rr * sq * math.sin(a))
                um, am = (u0 + u1) / 2, (a0 + a1) / 2
                nn = (math.cos(am) * math.cos(um), math.cos(am) * math.sin(um), math.sin(am))
                if kq < rings - 1:
                    face(sec, "Tanque", [p(u0, a0), p(u1, a0), p(u1, a1), p(u0, a1)], nn)
                    beam(sec, "Acero", p(u0, a0), p(u0, a1), .08)
                else:
                    face(sec, "Tanque", [p(u0, a0), p(u1, a0), p(u0, a1)], nn)
                beam(sec, "Acero", p(u0, a0), p(u1, a0), .08)
        a = math.atan2(-cy, -cx)
        px, py = cx + (rr + .03) * math.cos(a), cy + (rr + .03) * math.sin(a)
        obox(sec, "Acero", px, py, .1, 1.8, a, z0, z0 + 2.4)
        torus(sec, "Neon_Naranja", cx, cy, z0 + 4.02, rr + .02, .04, 32, 4)
        cyl(sec, "Acero", cx, cy, .1, z1 - .1, z1 + 2.2, 6)
        box(sec, "Neon_Rojo", cx - .12, cy - .12, cx + .12, cy + .12, z1 + 2.2, z1 + 2.45)
        drum_sign(sec, cx, cy, rr, a - .5, z0 + 2.7, "HEIMDALL", "Neon_Naranja", .6, "PanelOcre")
        drift(sec, cx - rr * .7, cy + rr * .6, cx + rr * .7, cy + rr * .95, z0, "N", 1.2, .24)
        return
    if r == "radomo":
        cx, cy, rr = g
        cyl(sec, "Panel", cx, cy, rr, z0, z0 + 4, 40, top=False)
        cyl(sec, "Acero", cx, cy, rr + .05, z0, z0 + .6, 40, top=False)
        cyl(sec, "Peligro", cx, cy, rr + .04, z0 + 3.6, z0 + 3.8, 40, top=False)
        dome(sec, "Panel", cx, cy, z0 + 4, rr, 40, 12, (z1 - z0 - 4) / rr)
        # puerta y franja de luz
        a = math.atan2(-cy, -cx)
        px, py = cx + (rr + .03) * math.cos(a), cy + (rr + .03) * math.sin(a)
        obox(sec, "Acero", px, py, .1, 1.8, a, z0, z0 + 2.4)
        torus(sec, "Neon_Rojo", cx, cy, z0 + 4.02, rr + .02, .04, 64, 4)
        cyl(sec, "Neon_Rojo", cx, cy, .15, z1 - .02, z1 + .25, 8)
        drum_sign(sec, cx, cy, rr, a + .5, z0 + 2.7, "SKADI", "Neon_Cian", .7)
        drift(sec, cx - rr * .7, cy + rr * .6, cx + rr * .7, cy + rr * .95, z0, "N", 1.0, .24)
        return
    if r == "vehiculo":
        cx, cy, w, d, a = g
        u, v = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
        c = Vector((cx, cy, 0))
        for s in (-1, 1):
            p = c + u * s * (w / 2 - .35)
            obox(sec, "Acero", p.x, p.y, .7, d, a, z0, z0 + .9)
        obox(sec, "Contenedor1" if is_b(e) else "Peligro", cx, cy, w - 1.0, d - .4, a, z0 + .5, z0 + 1.6)
        p = c + v * (d / 2 - 1.5)
        obox(sec, "PanelOcre" if is_b(e) else "Panel", p.x, p.y, w - 1.1, 2.4, a, z0 + 1.6, z1)
        if is_b(e):   # quitanieves: pala delantera inclinada y faro rotativo
            pf = c + v * (d / 2 + .15)
            obox(sec, "Peligro", pf.x, pf.y, w + .3, .18, a, z0 + .05, z0 + 1.1)
            for s in (-1, 1):
                q = c + v * (d / 2 - .2) + u * s * (w / 2 - .5)
                beam(sec, "Acero", (q.x, q.y, z0 + .5), (pf.x + u.x * s * (w / 2 - .5), pf.y + u.y * s * (w / 2 - .5), z0 + .6), .12)
            cyl(sec, "Neon_Naranja", p.x, p.y, .14, z1, z1 + .22, 8)
        p2 = c + v * (d / 2 - .25)
        obox(sec, "Vidrio", p2.x, p2.y, w - 1.3, .1, a, z0 + 1.8, z1 - .2)
        p3 = c - v * (d / 2 - 1.2)
        obox(sec, "Acero", p3.x, p3.y, w - .9, 1.8, a, z0 + 1.6, z0 + 2.0)
        obox(sec, "Nieve", p.x, p.y, w - 1.2, 2.2, a, z1, z1 + .1)
        p4 = c + v * (d / 2 - .1) + u * (w / 2 - .7)
        obox(sec, "Neon_Naranja", p4.x, p4.y, .3, .06, a, z0 + 1.0, z0 + 1.15)
        return
    if r == "tuberia":
        # Rack de tuberías: los tres tubos descansan sobre las vigas de los pórticos (z0) y en cada extremo
        # bajan con un codo hasta un bloque de válvulas en el suelo (los "Bajante" del trazado).
        x0, y0, x1, y1 = g
        xa, xb = x0 - .25, x1 + .25            # ejes de las bajantes
        bents = [x0 + 2 + 10 * i for i in range(int((x1 - x0 - 2) // 10) + 1)]
        for k_, yy in enumerate((y0 + .38, (y0 + y1) / 2, y1 - .38)):
            rr = .32 if k_ == 1 else .28
            mat = "Acero" if k_ == 1 else "Tanque"
            zc = z0 + rr
            tube(sec, mat, (xa, yy, zc), (xb, yy, zc), rr, 14)
            for xe in (xa, xb):                 # codo: tramo vertical tapado arriba, al ras del tubo
                cyl(sec, mat, xe, yy, rr, .55, zc + rr * .98, 14)
                cyl(sec, "Acero", xe, yy, rr + .07, zc - rr - .25, zc - rr - .1, 14)   # brida
            for xx in bents:                    # abrazadera sobre cada viga
                tube(sec, "Peligro", (xx - .08, yy, zc), (xx + .08, yy, zc), rr + .04, 14)
            for xx in range(int(x0) + 5, int(x1), 5):   # bridas de unión entre tramos
                if all(abs(xx - b) > 1 for b in bents):
                    tube(sec, "Acero", (xx - .05, yy, zc), (xx + .05, yy, zc), rr + .06, 14)
            # costra de nieve sobre cada tubo y carámbanos debajo del exterior
            box(sec, "Nieve", xa + .5, yy - rr * .42, xb - .5, yy + rr * .42, zc + rr * .9, zc + rr + .05)
        icicles(sec, (x0 + .6, y0 + .38, 0), (x1 - .6, y0 + .38, 0), z0 + .03, (0, -1, 0), 1.2, .35)
        # bloques de válvulas al pie de las bajantes
        for xe in (xa, xb):
            box(sec, "Placa", xe - .65, y0 - .1, xe + .65, y1 + .1, 0, .55)
            box(sec, "Peligro", xe - .67, y0 - .12, xe + .67, y1 + .12, .42, .5)
            snow_cap(sec, xe - .6, y0 - .05, xe + .6, y1 + .05, .55, .07)
            box(sec, "Neon_Naranja", xe - .66, y0 - .13, xe - .6, y0 + .3, .15, .3)
        return
    if r == "estructura":
        x0, y0, x1, y1 = g
        if "Bajante" in name:                   # la dibuja el rack de tuberías
            return
        if "Viga del oleoducto" in name:        # viga del pórtico, riostras a las columnas y nieve
            cx_, zc_ = (x0 + x1) / 2, (z0 + z1) / 2   # v5: perfil en I (alma de 12 cm)
            prism(sec, "Acero", i_profile(x1 - x0, z1 - z0, .045, .12), (cx_, y0, zc_), (cx_, y1, zc_), up=(0, 0, 1))
            snow_cap(sec, x0 + .02, y0 + .05, x0 + .12, y1 - .05, z1, .06)
            cx = (x0 + x1) / 2
            for ya, yb in ((y0 + .3, y0 + .9), (y1 - .3, y1 - .9)):
                beam(sec, "Acero", (cx, ya, z0 - .7), (cx, yb, z0), .14)
            return
        cx_, cy_ = (x0 + x1) / 2, (y0 + y1) / 2
        w_, d_ = x1 - x0, y1 - y0
        if z1 > 10:   # v5: pata de la torre achaflanada con zunchos cada 2,5 m
            prism(sec, "Acero", chamfer_profile(w_, d_, .1), (cx_, cy_, z0), (cx_, cy_, z1), up=(0, 1, 0))
            for zz in [z0 + 2.5 * q for q in range(1, int((z1 - z0) / 2.5))]:
                box(sec, "Placa", x0 - .025, y0 - .025, x1 + .025, y1 + .025, zz, zz + .12, bottom=True)
        elif min(w_, d_) >= .2 and z1 - z0 > 2:   # v5: pilar en H con placa base de pernos y placa de cabeza
            up_ = (0, 1, 0) if w_ >= d_ else (1, 0, 0)
            ww, hh = (w_, d_) if w_ >= d_ else (d_, w_)
            prism(sec, "Acero", i_profile(ww, hh, .04, max(.06, ww * .4)), (cx_, cy_, z0), (cx_, cy_, z1 - .05), up=up_)
            box(sec, "Acero", x0, y0, x1, y1, z1 - .05, z1)
            if on_floor(z0):
                box(sec, "Placa", x0 - .1, y0 - .1, x1 + .1, y1 + .1, z0, z0 + .06)
                for (bx, by) in ((x0 - .05, y0 - .05), (x1 + .05, y0 - .05), (x1 + .05, y1 + .05), (x0 - .05, y1 + .05)):
                    cyl(sec, "Acero", bx, by, .03, z0 + .06, z0 + .12, 6)
        else:
            box(sec, "Acero", x0, y0, x1, y1, z0, z1)
        if z1 > 10:  # pata de la torre: placas de anclaje y peligro
            box(sec, "Peligro", x0 - .05, y0 - .05, x1 + .05, y1 + .05, z0, z0 + .6)
        elif on_floor(z0) and "oleoducto" in name:   # columna del rack: placa de anclaje
            box(sec, "Placa", x0 - .12, y0 - .12, x1 + .12, y1 + .12, z0, z0 + .12)
        return
    if r == "cortavientos":
        x0, y0, x1, y1 = g
        n = int((y1 - y0) / 2.0)
        for t in range(n + 1):
            yy = y0 + t * (y1 - y0) / n
            box(sec, "Acero", x0 - .05, yy - .1, x1 + .05, yy + .1, z0, z1 + .2)
        for zz in [z0 + .25 + q * .42 for q in range(int((z1 - z0 - .3) / .42))]:
            box(sec, "Panel", x0 + .1, y0, x1 - .1, y1, zz, zz + .3)
        box(sec, "Acero", x0 + .2, y0, x1 - .2, y1, z0, z1 - .05)
        drift(sec, x0, y0, x1, y1, z0, "W", 1.4, .25)
        return
    if r == "cob_baja":
        if k == "obox":   # consolas de perforación
            cx, cy, w, d, a = g
            obox(sec, "Acero", cx, cy, w, d, a, z0, z1 - .25)
            obox(sec, "Panel", cx, cy, w * .96, d * .9, a, z1 - .25, z1)
            obox(sec, "Neon_Cian", cx, cy, w * .7 if w > d else w * 1.02, d * 1.02 if w > d else d * .7, a, z1 - .45, z1 - .38)
            return
        x0, y0, x1, y1 = g
        if "Oleoducto" in name or "Rack" in name:
            along_x = (x1 - x0) > (y1 - y0)
            zc = z0 + .2 + .38 - .02            # apoyan (2 cm dentro) en la base de 0,2 m
            for k_ in range(2):
                off = (k_ - .5) * .4
                if along_x:
                    yy = (y0 + y1) / 2 + off
                    tube(sec, "Tanque", (x0, yy, zc), (x1, yy, zc), .38, 12)
                    box(sec, "Nieve", x0 + .1, yy - .14, x1 - .1, yy + .14, zc + .32, zc + .4)
                else:
                    xx = (x0 + x1) / 2 + off
                    tube(sec, "Tanque", (xx, y0, zc), (xx, y1, zc), .38, 12)
                    box(sec, "Nieve", xx - .14, y0 + .1, xx + .14, y1 - .1, zc + .32, zc + .4)
            box(sec, "Acero", x0, y0, x1, y1, z0, z0 + .2)
            return
        if any(t in name for t in ("Literas", "Banco", "Consola", "Bomba")):
            box(sec, "Acero", x0, y0, x1, y1, z0, z1)
            box(sec, "Neon_Cian", x0 + .1, y0 - .02, x1 - .1, y0 + .02, z1 - .3, z1 - .2) if "Consola" in name or "Banco" in name else None
            return
        # barrera tipo jersey de acero con franja de peligro (bando B: bloques de hielo cortado con cinta)
        if is_b(e) and "Barrera" in name:
            cbox(sec, "Hielo", x0, y0, x1, y1, z0, z1 - .05, .12)
            box(sec, "Contenedor0", x0 - .02, y0 - .02, x1 + .02, y1 + .02, z1 - .45, z1 - .35)
        else:
            cbox(sec, "Acero", x0, y0, x1, y1, z0, z1 - .15, .06)
            box(sec, "Peligro", x0 + .05, y0 + .05, x1 - .05, y1 - .05, z1 - .15, z1)
        snow_cap(sec, x0 + .1, y0 + .1, x1 - .1, y1 - .1, z1 - (.05 if is_b(e) and "Barrera" in name else 0), .06)   # v5: sobre el hielo
        if on_floor(z0):
            drift(sec, x0, y0, x1, y1, z0, "N" if (x1 - x0) > (y1 - y0) else "W", .6, .18)
        return
    if r == "cob_alta":
        x0, y0, x1, y1 = g
        if "Caja" in name and abs(x1 - x0 - 2.4) < .01 and abs(y1 - y0 - 2.4) < .01 and abs(z1 - z0 - 2.4) < .01:
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2   # v5: prop clonado, girado a cuartos de vuelta para variar
            prop("Caja", build_crate, "Panel", cx, cy, z0, (int(abs(cx * 7 + cy * 3)) % 4) * math.pi / 2,
                 "PanelOcre" if is_b(e) else "Panel")
            if on_floor(z0):
                drift(sec, x0, y0, x1, y1, z0, "N", .7, .2)
            return
        cbox(sec, "PanelOcre" if is_b(e) and "Caja" in name else "Panel", x0 + .06, y0 + .06, x1 - .06, y1 - .06, z0, z1, .05)
        for zz in (z0, z1 - .12):
            box(sec, "Acero", x0, y0, x1, y1, zz, zz + .12)
        for (xa, ya) in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            box(sec, "Acero", xa - .07 + (.07 if xa == x0 else -.07), ya - .07 + (.07 if ya == y0 else -.07),
                xa + .07 + (.07 if xa == x0 else -.07), ya + .07 + (.07 if ya == y0 else -.07), z0, z1)
        # v4: asas laterales con sus soportes y orejetas de izado en la tapa
        along_x = (x1 - x0) >= (y1 - y0)
        sides = ((((x0, y0), (x1, y0), (0, -1, 0)), ((x0, y1), (x1, y1), (0, 1, 0))) if along_x else
                 (((x0, y0), (x0, y1), (-1, 0, 0)), ((x1, y0), (x1, y1), (1, 0, 0))))
        Lb = (x1 - x0) if along_x else (y1 - y0)
        zh = z0 + (z1 - z0) * .58
        for (fa, fb, nrm) in sides:
            for u in (Lb / 2 - .3, Lb / 2 + .3):
                wbox(sec, "Acero", fa, fb, nrm, u - .03, u + .03, zh - .03, zh + .03, -.08, .045)   # v5: entra en el cuerpo
            wbox(sec, "Acero", fa, fb, nrm, Lb / 2 - .33, Lb / 2 + .33, zh - .025, zh + .025, .035, .06)
        for (xa, ya) in ((x0 + .3, y0 + .3), (x1 - .3, y0 + .3), (x1 - .3, y1 - .3), (x0 + .3, y1 - .3)):
            box(sec, "Acero", xa - .06, ya - .06, xa + .06, ya + .06, z1, z1 + .08)
        if "Generador" in name:
            box(sec, "Neon_Naranja", x0 + .3, y0 - .03, x1 - .3, y0 + .07, z1 - .6, z1 - .5)   # v5: entra en el cuerpo
            cyl(sec, "Acero", x1 - .7, y1 - .7, .3, z1, z1 + .9, 10)
        elif "Repetidor" in name:
            cyl(sec, "Acero", (x0 + x1) / 2, (y0 + y1) / 2, .08, z1, z1 + 2.5, 6)
            box(sec, "Neon_Rojo", (x0 + x1) / 2 - .08, (y0 + y1) / 2 - .08, (x0 + x1) / 2 + .08, (y0 + y1) / 2 + .08, z1 + 2.5, z1 + 2.7)
        else:
            box(sec, "Peligro", x0 + .06, y0 - .01, x0 + .7, y0 + .07, z0 + .2, z1 - .2)
        snow_cap(sec, x0, y0, x1, y1, z1, .1)
        if on_floor(z0):
            drift(sec, x0, y0, x1, y1, z0, "N" if (x1 - x0) >= (y1 - y0) else "W", .7, .2)
        return
    if r == "valla":
        x0, y0, x1, y1 = g
        along_x = (x1 - x0) > (y1 - y0)
        Lv = (x1 - x0) if along_x else (y1 - y0)
        n = int(Lv / 3.2)
        xs = lambda t: (x0 + t * Lv / n, (y0 + y1) / 2) if along_x else ((x0 + x1) / 2, y0 + t * Lv / n)
        for t in range(n + 1):
            px, py = xs(t)
            box(sec, "Acero", px - .06, py - .06, px + .06, py + .06, z0, z0 + 1.6)
            if t % 4 == 0:
                box(sec, "Neon_Naranja", px - .08, py - .08, px + .08, py + .08, z0 + 1.6, z0 + 1.72)
        for zz in (z0 + .7, z0 + 1.35):
            p0, p1 = xs(0), xs(n)
            beam(sec, "Acero", (p0[0], p0[1], zz), (p1[0], p1[1], zz), .035)
        return
    if r == "deco":
        if k == "cyl":   # mástil de antena
            cx, cy, rr = g
            cyl(sec, "Acero", cx, cy, rr, z0, z1, 12, r1=rr * .45)
            for zz in range(int(z0) + 3, int(z1), 4):
                for a in (0, math.pi / 2):
                    beam(sec, "Acero", (cx - 1.6 * math.cos(a), cy - 1.6 * math.sin(a), zz), (cx + 1.6 * math.cos(a), cy + 1.6 * math.sin(a), zz), .08)
            cone(sec, "Panel", cx + 1.2, cy, z1 - 6, 1.4, -.8, 16)
            return
        if k == "torus":
            cx, cy, R, rr = g
            torus(sec, "Acero", cx, cy, z0, R, rr, 48, 6)
            for a in range(4):
                beam(sec, "Acero", (cx, cy, z0), (cx + R * math.cos(a * math.pi / 2), cy + R * math.sin(a * math.pi / 2), z0), .1)
            return
        x0, y0, x1, y1 = g
        if "Corona" in name:
            # corona de celosía: marco perimetral, diagonales y bloque de poleas (no una losa)
            c4 = [(4.2, 4.2), (-4.2, 4.2), (-4.2, -4.2), (4.2, -4.2)]
            for i in range(4):
                a, b = c4[i], c4[(i + 1) % 4]
                beam(sec, "Acero", (a[0], a[1], z0 + .2), (b[0], b[1], z0 + .2), .35, .45)
                beam(sec, "Peligro", (a[0], a[1], z0 - .1), (b[0], b[1], z0 - .1), .2, .12)
                # riostras en X en dos tramos por cara
                for za, zb in ((5.0, 10.2), (10.2, 15.2)):
                    beam(sec, "Acero", (a[0], a[1], za), (b[0], b[1], zb), .14)
                    beam(sec, "Acero", (b[0], b[1], za), (a[0], a[1], zb), .14)
                    beam(sec, "Acero", (a[0], a[1], zb), (b[0], b[1], zb), .16)
            beam(sec, "Acero", (4.2, 4.2, z0 + .2), (-4.2, -4.2, z0 + .2), .25)
            beam(sec, "Acero", (-4.2, 4.2, z0 + .2), (4.2, -4.2, z0 + .2), .25)
            box(sec, "Acero", -1.2, -1.2, 1.2, 1.2, z0 - .2, z0 + 1.0, bottom=True)
            cyl(sec, "Peligro", 0, 0, .9, z0 + 1.0, z0 + 1.3, 16)
            cyl(sec, "Acero", 0, 0, .25, z0 + 1.3, z0 + 3.2, 8)
            box(sec, "Neon_Rojo", -.15, -.15, .15, .15, z0 + 3.2, z0 + 3.5)
            snow_cap(sec, -1.2, -1.2, 1.2, 1.2, z0 + 1.0, .1)
            for (x, y) in c4:
                box(sec, "Neon_Cian", x - .32, y - .02, x + .32, y + .02, z0 - .22, z0 - .12)
            return
        if "Tuberías" in name:
            zc = (z0 + z1) / 2
            for off in (-.3, .3):
                yy = (y0 + y1) / 2 + off
                tube(sec, "Tanque", (x0 - .3, yy, zc), (x1 + .3, yy, zc), .3, 10)
                for xr in (x0 - .3, x1 + .3):            # bajante: codo hasta su válvula en la meseta
                    cyl(sec, "Tanque", xr, yy, .3, 4.05, zc + .29, 10)
            for xr in (x0 - .3, x1 + .3):
                box(sec, "Placa", xr - .35, y0, xr + .35, y1, 3.5, 4.05)
                box(sec, "Peligro", xr - .37, y0 - .02, xr + .37, y1 + .02, 3.9, 3.98)
                snow_cap(sec, xr - .33, y0 + .02, xr + .33, y1 - .02, 4.05, .06)
            for xx in (-69, -63, -57) if x0 < 0 else (69, 63, 57):   # traviesas de los pórticos (las patas: trazado)
                box(sec, "Acero", xx - .14, y0, xx + .14, y1, zc - .3 - .25, zc - .3)
            icicles(sec, (x0, y0 + .1, 0), (x1, y0 + .1, 0), zc - .3, (0, -1, 0), 1.5, .45)
            return
        box(sec, "Acero", x0, y0, x1, y1, z0, z1)   # armería
        for t in range(int((y1 - y0) / 1.0)):
            box(sec, "Panel", x1, y0 + t + .05, x1 + .02, y0 + t + .95, z0 + .1, z1 - .2)
        return
    if r == "estrado":
        cx, cy, rr = g
        cyl(sec, "Placa", cx, cy, rr, z0, z1, 64)
        cyl(sec, "Peligro", cx, cy, rr + .01, z1 - .08, z1 - .02, 64, top=False)
        return
    if r == "nucleo":
        cx, cy, rr = g
        if z1 < 2:   # bancada
            cyl(sec, "Acero", cx, cy, rr, z0, z1, 32)
            for a in range(8):
                ang = a * math.tau / 8
                box(sec, "Peligro", cx + (rr - .3) * math.cos(ang) - .12, cy + (rr - .3) * math.sin(ang) - .12,
                    cx + (rr - .3) * math.cos(ang) + .12, cy + (rr - .3) * math.sin(ang) + .12, z1, z1 + .05)
        else:        # cuerpo del taladro
            cyl(sec, "Panel", cx, cy, rr, z0, z1 - .6, 32, top=False)
            cyl(sec, "Acero", cx, cy, rr * .75, z1 - .6, z1, 32, r1=rr * .55)
            for zz in (z0 + .5, z0 + 2.2):
                cyl(sec, "Peligro", cx, cy, rr + .02, zz, zz + .25, 32, top=False)
            for a in range(4):
                ang = a * math.pi / 2 + math.pi / 4
                box(sec, "Neon_Cian", cx + (rr + .01) * math.cos(ang) - .06, cy + (rr + .01) * math.sin(ang) - .06,
                    cx + (rr + .01) * math.cos(ang) + .06, cy + (rr + .01) * math.sin(ang) + .06, z0 + 1.1, z0 + 1.9)
            text_mesh(sec, "Acero", "ZERO", Vector((cx, cy - rr - .02, z0 + 1.45)), 0, .45, .02)
            tube(sec, "Acero", (0, 0, z1), (0, 0, 15.2), .06, 6)   # cable del aparejo
        return
    if r == "edificio":
        building(e, sec)
        return
    if r in ("pozo", "pozo_fondo"):   # DESHIELO: los dibuja el terreno (build_pits)
        return
    if r == "andamio":                # v2: torre de vigía (solo CORREDOR): andamio forrado de lona, cubierta de rejilla
        x0, y0, x1, y1 = g
        b = is_b(e)
        lona = "Contenedor1" if b else "PanelOcre"
        dk = z1 - .22                                  # cara de abajo de la cubierta
        cbox(sec, lona, x0 + .05, y0 + .05, x1 - .05, y1 - .05, z0, dk, .03)
        box(sec, "Acero", x0, y0, x1, y1, dk, z1 - .04, bottom=True)
        box(sec, "Placa", x0 + .1, y0 + .1, x1 - .1, y1 - .1, z1 - .04, z1)
        for (a0, b0, a1, b1) in ((x0, y0, x1, y0 + .1), (x0, y1 - .1, x1, y1), (x0, y0 + .1, x0 + .1, y1 - .1),
                                 (x1 - .1, y0 + .1, x1, y1 - .1)):
            box(sec, "Peligro", a0, b0, a1, b1, z1 - .04, z1)
        for cx, cy in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):   # tubos de las esquinas (dentro de la planta)
            sx, sy = (1 if cx == x0 else -1), (1 if cy == y0 else -1)
            box(sec, "Acero", min(cx, cx + sx * .1), min(cy, cy + sy * .1), max(cx, cx + sx * .1), max(cy, cy + sy * .1), z0, dk)
        for (a, bb, n) in facades(x0, y0, x1, y1):    # largueros y una diagonal por cara, sobre la lona
            ln = math.dist(a, bb)
            for zz in (z0 + .15, z0 + (dk - z0) * .5):
                wbox(sec, "Acero", a, bb, n, .1, ln - .1, zz, zz + .07, -.05, -.01)
            t = ((bb[0] - a[0]) / ln, (bb[1] - a[1]) / ln)
            o = (-n[0] * .03, -n[1] * .03)
            beam(sec, "Acero", (a[0] + t[0] * .12 + o[0], a[1] + t[1] * .12 + o[1], z0 + .25),
                 (bb[0] - t[0] * .12 + o[0], bb[1] - t[1] * .12 + o[1], dk - .1), .05)
        # aplique hacia el punto
        fs = toward_centre(x0, y0, x1, y1)
        if fs:
            a, bb, n = fs[0]
            wall_lamp(sec, a, bb, n, math.dist(a, bb) / 2, dk - .45, "Neon_Cian" if b else "Neon_Naranja")
        if on_floor(z0):
            drift(sec, x0, y0, x1, y1, z0, "W" if not b else "E", .6, .18)
        return
    if r == "grua":                   # v2: puente grúa sobre la grieta: tablero de rejilla con vigas de canto amarillas
        x0, y0, x1, y1 = g
        box(sec, "Peligro", x0, y0, x0 + .12, y1, z0, z1 - .04, bottom=True)          # vigas laterales
        box(sec, "Peligro", x1 - .12, y0, x1, y1, z0, z1 - .04, bottom=True)
        box(sec, "Acero", x0 + .12, y0, x1 - .12, y1, z0 + .04, z1 - .04, bottom=True)
        box(sec, "Placa", x0, y0, x1, y1, z1 - .04, z1)
        for yy in (y0 + .02, y1 - .02):                                             # testeros con baliza
            box(sec, "Acero", x0 + .3, yy - .02, x1 - .3, yy + .02, z0, z1 - .04)
        n = int((y1 - y0) / 1.5)
        for k in range(1, n):                                                       # rigidizadores bajo el tablero
            yy = y0 + (y1 - y0) * k / n
            box(sec, "Acero", x0 + .12, yy - .04, x1 - .12, yy + .04, z0, z0 + .04, bottom=True)
        return
    if r in ("pasarela", "pasarela_baranda", "pasarela_maquina"):
        walkway_piece(e, sec)
        return
    if r == "plataforma":             # DESHIELO: bloques sólidos con cubierta transitable
        x0, y0, x1, y1 = g
        b = is_b(e)
        along_x = (x1 - x0) >= (y1 - y0)
        Lw = (x1 - x0) if along_x else (y1 - y0)
        sides = ((((x0, y0), (x1, y0), (0, -1, 0)), ((x0, y1), (x1, y1), (0, 1, 0))) if along_x else
                 (((x0, y0), (x0, y1), (-1, 0, 0)), ((x1, y0), (x1, y1), (1, 0, 0))))
        if "Escalón" in name:     # bloque de acero con cantos de peligro (se sube de un salto)
            cbox(sec, "Acero", x0, y0, x1, y1, z0, z1 - .08, .05)
            box(sec, "Peligro", x0, y0, x1, y1, z1 - .08, z1)
            if on_floor(z0):
                drift(sec, x0, y0, x1, y1, z0, "W", .5, .15)
            return
        pm = "PanelOcre" if b else "Panel"
        # zócalo de acero, cuerpo de paneles, cubierta de chapa estriada (lo que se pisa) con canto de peligro
        box(sec, "Acero", x0, y0, x1, y1, z0, z0 + .35)
        cbox(sec, pm, x0 + .03, y0 + .03, x1 - .03, y1 - .03, z0 + .35, z1 - .2, .05)
        box(sec, "Acero", x0, y0, x1, y1, z1 - .2, z1 - .06)
        box(sec, "Placa", x0 + .12, y0 + .12, x1 - .12, y1 - .12, z1 - .06, z1)
        for (a0, b0, a1, b1) in ((x0, y0, x1, y0 + .12), (x0, y1 - .12, x1, y1), (x0, y0 + .12, x0 + .12, y1 - .12),
                                 (x1 - .12, y0 + .12, x1, y1 - .12)):
            box(sec, "Peligro", a0, b0, a1, b1, z1 - .06, z1)
        # costillas verticales, rejillas y apliques en las caras largas (pegados al cuerpo)
        for t in range(1, int(Lw / 2.0) + 1):
            u = (x0 if along_x else y0) + t * Lw / (int(Lw / 2.0) + 1)
            if along_x:
                box(sec, "Acero", u - .08, y0 - .04, u + .08, y1 + .04, z0 + .35, z1 - .2)
            else:
                box(sec, "Acero", x0 - .04, u - .08, x1 + .04, u + .08, z0 + .35, z1 - .2)
        for (fa, fb, nrm) in sides:
            vent(sec, fa, fb, nrm, Lw * .3, z0 + (z1 - z0) * .55)
            wall_lamp(sec, fa, fb, nrm, Lw * .7, z0 + (z1 - z0) * .62, "Neon_Cian" if b else "Neon_Naranja")
        if "sondeo" in name:      # rótulo de la bancada
            cx = (x1 - 2.4) if b else (x0 + 2.4)   # en la cara norte, fuera de la escalera
            text_mesh(sec, "Neon_Cian" if b else "Neon_Naranja", "SONDA-7" if b else "SONDA-3",
                      Vector((cx, y1 + .06, z0 + .55)), math.pi, .7, .03)
        if on_floor(z0) and RNG.random() < .8:
            drift(sec, x0, y0, x1, y1, z0, "N" if along_x else "W", .7, .2)
        return
    print("sin aspecto:", r, k, name)


# ═════════════════════════ pasada de detalle (v4) ═════════════════════════
# Relieve sin colisión pegado a superficies que ya existen: sobresale como mucho 6 cm de la colisión (lo que un jugador
# puede rozar) salvo en cubiertas de edificios, que nadie alcanza. Nada flota: cada pieza toca su pared, su techo o su
# cubierta (ESTANDARES_MAPAS §4).

def wbox(sec, mat, a, b, n, u0, u1, z0, z1, d0, d1):
    """Caja pegada a una fachada a→b de normal n (en el plano): de u0 a u1 metros a lo largo, de d0 a d1 hacia fuera."""
    a, b, n = Vector((*a, 0)), Vector((*b, 0)), Vector(n)
    t = (b - a).normalized()
    pts = [a + t * u + n * d for u in (u0, u1) for d in (d0, d1)]
    box(sec, mat, min(p.x for p in pts), min(p.y for p in pts), max(p.x for p in pts), max(p.y for p in pts), z0, z1, bottom=True)  # se ve desde abajo


def facades(x0, y0, x1, y1):
    return [((x0, y0), (x1, y0), (0, -1, 0)), ((x1, y0), (x1, y1), (1, 0, 0)),
            ((x1, y1), (x0, y1), (0, 1, 0)), ((x0, y1), (x0, y0), (-1, 0, 0))]


def window_frame(sec, a, b, n, u0, u1, zz, hh):
    """Marco de acero alrededor de un ventanal de la fachada, con vierteaguas debajo."""
    th, d = .07, .05
    wbox(sec, "Acero", a, b, n, u0 - th, u1 + th, zz + hh, zz + hh + th, 0, d)        # dintel
    wbox(sec, "Acero", a, b, n, u0 - th, u0, zz, zz + hh, 0, d)                       # jambas
    wbox(sec, "Acero", a, b, n, u1, u1 + th, zz, zz + hh, 0, d)
    wbox(sec, "Acero", a, b, n, u0 - th - .04, u1 + th + .04, zz - .07, zz, 0, .12)   # vierteaguas
    wbox(sec, "Nieve", a, b, n, u0 - th, u1 + th, zz, zz + .03, .02, .11)             # nieve sobre el vierteaguas


def pilasters(sec, a, b, n, z0, z1, cuts, w=.18, d=.06):
    """Montantes verticales de acero en las posiciones `cuts` (m a lo largo de la fachada)."""
    for u in cuts:
        wbox(sec, "Acero", a, b, n, u - w / 2, u + w / 2, z0, z1, 0, d)


def vent(sec, a, b, n, u, zc, w=.8, h=.5):
    """Rejilla de ventilación: marco de acero y lamas de chapa estriada inclinadas hacia abajo."""
    wbox(sec, "Acero", a, b, n, u - w / 2, u + w / 2, zc - h / 2, zc + h / 2, 0, .04)
    for q in range(4):
        z = zc - h / 2 + .07 + q * (h - .14) / 3.4
        wbox(sec, "Placa", a, b, n, u - w / 2 + .05, u + w / 2 - .05, z, z + .05, .04, .07)


def wall_lamp(sec, a, b, n, u, zc, mat="Neon_Naranja"):
    """Aplique de luz con su caja y visera de acero, atornillado a la pared."""
    wbox(sec, "Acero", a, b, n, u - .2, u + .2, zc - .12, zc + .12, 0, .1)
    wbox(sec, mat, a, b, n, u - .15, u + .15, zc - .1, zc - .04, .02, .11)
    wbox(sec, "Acero", a, b, n, u - .24, u + .24, zc + .12, zc + .16, 0, .16)


def hvac(sec, cx, cy, z, w=1.6, d=1.1, h=1.0):
    """Climatizador de cubierta: bancada de acero, cuerpo de panel, ventilador con rejilla y nieve encima."""
    box(sec, "Acero", cx - w / 2 - .05, cy - d / 2 - .05, cx + w / 2 + .05, cy + d / 2 + .05, z - .3, z + .12)
    cbox(sec, "Panel", cx - w / 2, cy - d / 2, cx + w / 2, cy + d / 2, z + .12, z + h, .04)
    cyl(sec, "Acero", cx + w / 4, cy, d * .38, z + h, z + h + .08, 16)
    cyl(sec, "Placa", cx + w / 4, cy, d * .3, z + h + .08, z + h + .1, 16)
    box(sec, "Nieve", cx - w / 2 + .05, cy - d / 2 + .05, cx - .05, cy + d / 2 - .05, z + h, z + h + .06)
    box(sec, "Placa", cx - w / 2 - .01, cy - d / 2 + .12, cx - w / 2, cy + d / 2 - .12, z + .3, z + h - .2)   # rejilla lateral


def building(e, sec):
    k, g, z0, z1, name = e["kind"], e["geo"], e["z0"], e["z1"], e["name"]
    x0, y0, x1, y1 = g
    if "Talud" in name:
        box(sec, "Hielo", x0, y0, x1, y1, z0, z1, top="Nieve")
        for t in range(int((x1 - x0) / 3)):
            crystal(sec, "Hielo", x0 + 1.5 + t * 3 + RNG.uniform(-.6, .6), y1 - .4, z1 - .2, .5, RNG.uniform(.6, 1.4), (0, .1), 5, RNG.random())
        return
    if "antena" in name.lower():
        box(sec, "Panel", x0, y0, x1, y1, z0 + .6, z1)
        box(sec, "Acero", x0 - .05, y0 - .05, x1 + .05, y1 + .05, z0, z0 + .6)
        box(sec, "Acero", x0 - .2, y0 - .2, x1 + .2, y1 + .2, z1, z1 + .3)
        box(sec, "Nieve", x0 - .1, y0 - .1, x1 + .1, y1 + .1, z1 + .3, z1 + .45)
        face_y = y1 if y1 > -45 else y0
        yy = y1 + .02
        box(sec, "Neon_Rojo", x0 + 1, yy, x1 - 1, yy + .05, z1 - .7, z1 - .6)
        text_mesh(sec, "Neon_Cian", "ZERO-7", Vector(((x0 + x1) / 2, y1 + .06, z1 - 2.6)), math.pi, 1.2, .03)
        icicles(sec, (x0 - .2, y1 + .2, 0), (x1 + .2, y1 + .2, 0), z1, (0, 1, 0), 2, .5)
        drift(sec, x0, y0, x1, y1, z0, "W", 1.0, .24)
        return
    if "Depósito" in name and is_b(e):
        # Almacén de testigos (B): nave baja de chapa ocre con portón y cajas apiladas delante
        cbox(sec, "PanelOcre", x0, y0, x1, y1, z0, z1 - .6, .1)
        box(sec, "Acero", x0 - .25, y0 - .25, x1 + .25, y1 + .25, z1 - .6, z1 - .3)
        box(sec, "Nieve", x0 - .15, y0 - .15, x1 + .15, y1 + .15, z1 - .3, z1 - .12)
        box(sec, "Acero", x0 + 3, y1, x1 - 3, y1 + .06, z0, z0 + 4.2)
        for t in range(int((x1 - x0 - 6) / .5)):
            box(sec, "Placa", x0 + 3.1 + t * .5, y1 + .06, x0 + 3.3 + t * .5, y1 + .1, z0 + .1, z0 + 4.1)
        text_mesh(sec, "Neon_Naranja", "CORE STORE", Vector(((x0 + x1) / 2, y1 + .03, 5.0)), math.pi, .7, .03)   # v5: pegado
        icicles(sec, (x0 - .25, y1 + .25, 0), (x1 + .25, y1 + .25, 0), z1 - .6, (0, 1, 0), 1.6, .6)
        return
    if "Depósito" in name:
        box(sec, "Acero", x0, y0, x1, y1, z0, .4)
        ym = (y0 + y1) / 2
        rr0 = min(1.65, (y1 - y0) / 2 - .05)
        for (cx, rr, h) in ((x0 + 2.0, rr0, 6.3), (x0 + 6.0, rr0, 6.3), (x0 + 10.0, rr0 * .85, 5.2)):
            tank_shell(sec, "Tanque", cx, ym, rr, .4, h + rr * .25, rr * .25)   # v5
            cyl(sec, "Peligro", cx, ym, rr + .02, 1.2, 1.5, 28, top=False)
            cyl(sec, "Nieve", cx, ym, rr * .75, h + .3, h + .45, 20)
        beam(sec, "Acero", (x0 + 2.0, ym, 6.6), (x0 + 10.0, ym, 5.45), .25)
        box(sec, "Acero", x0 + 1.2, ym, x0 + 6.8, y1, 5.15, 6.25)          # panel del rótulo, entre los tanques 1 y 2
        text_mesh(sec, "Neon_Naranja", "FUEL · GLC", Vector((x0 + 4.0, y1 + .03, 5.4)), math.pi, .9, .03)
        return
    # bloques de la instalación: refinería / torre de comunicaciones, laboratorio / módulo médico, estación central
    isb = is_b(e)
    main = "PanelOcre" if isb and "Laboratorio" in name else "Panel"
    cbox(sec, main, x0, y0, x1, y1, z0 + .8, z1, .12)
    loop = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    # v5: zócalo con vierteaguas inclinado y cornisa con talón y goterón (molduras a inglete)
    molding(sec, "Acero", loop, [(-.3, 0), (.06, 0), (.06, .62), (0, .8), (-.3, .8)], z0)
    molding(sec, "Acero", loop, [(-.3, 0), (0, 0), (.07, .05), (.11, .13), (.2, .17), (.3, .22), (.3, .35), (-.3, .35)], z1)
    box(sec, "Acero", x0 + .25, y0 + .25, x1 - .25, y1 - .25, z1 + .3, z1 + .35)
    cbox(sec, "Nieve", x0 - .2, y0 - .2, x1 + .2, y1 + .2, z1 + .35, z1 + .62, .18)
    fac = toward_centre(x0, y0, x1, y1)
    rows = [z0 + 2.2 + q * 3.2 for q in range(int((z1 - z0 - 2.5) / 3.2))]
    # v4: montantes, impostas entre plantas y, en las fachadas sin ventanas, montantes cada ~3 m
    for (fa, fb, nrm) in facades(x0, y0, x1, y1):
        Lf = math.hypot(fb[0] - fa[0], fb[1] - fa[1])
        if (fa, fb, nrm) in fac:
            nwin = int(Lf / 2.6)
            cuts = [Lf * t / nwin for t in range(1, nwin)]
        else:
            n = max(1, round(Lf / 3.0))
            cuts = [Lf * t / n for t in range(1, n)]
        if "Laboratorio" in name and isb and fac and (fa, fb, nrm) == fac[0]:
            cuts = [u for u in cuts if abs(u - Lf / 2) > 1.0]     # deja libre la cruz roja del módulo médico
        pilasters(sec, fa, fb, nrm, z0 + .8, z1, cuts)
        for zz in rows[1:]:
            wbox(sec, "Acero", fa, fb, nrm, .15, Lf - .15, zz - .62, zz - .5, 0, .04)
    # ventanales iluminados y franjas en las fachadas que miran al juego
    for ((fx0, fy0), (fx1, fy1), nrm) in fac:
        Lf = math.hypot(fx1 - fx0, fy1 - fy0)
        nwin = int(Lf / 2.6)
        for zz in rows:
            for t in range(nwin):
                u0, u1 = (t + .2) / nwin, (t + .8) / nwin
                a = (fx0 + (fx1 - fx0) * u0, fy0 + (fy1 - fy0) * u0)
                b = (fx0 + (fx1 - fx0) * u1, fy0 + (fy1 - fy0) * u1)
                o = Vector(nrm) * .02
                m = "Ventana" if RNG.random() < .35 else "Vidrio"
                face(sec, m, [(a[0] + o.x, a[1] + o.y, zz), (b[0] + o.x, b[1] + o.y, zz), (b[0] + o.x, b[1] + o.y, zz + 1.3),
                              (a[0] + o.x, a[1] + o.y, zz + 1.3)], nrm)
                window_frame(sec, (fx0, fy0), (fx1, fy1), nrm, Lf * u0, Lf * u1, zz, 1.3)
        o = Vector(nrm) * .03
        face(sec, ("Neon_Rojo" if isb else "Neon_Cian") if "Lab" in name else ("Neon_Cian" if isb else "Neon_Naranja"),
             [(fx0 + o.x, fy0 + o.y, z0 + 1.0), (fx1 + o.x, fy1 + o.y, z0 + 1.0), (fx1 + o.x, fy1 + o.y, z0 + 1.12), (fx0 + o.x, fy0 + o.y, z0 + 1.12)], nrm)
        n3 = Vector(nrm)
        icicles(sec, (fx0 + n3.x * .3, fy0 + n3.y * .3, 0), (fx1 + n3.x * .3, fy1 + n3.y * .3, 0), z1, tuple(n3), 1.4, .7)
    hvac(sec, x0 + 5, y0 + 1.25, z1 + .62)   # v4: climatizador en la cubierta (no alcanzable)
    if "Refinería" in name:
        # bajantes de la fachada hacia el centro (colisión en el trazado: "Bajante de la refinería"): A tuberías de
        # proceso, B conductos de cable de acero; de un bloque en el suelo a la cubierta, con abrazaderas
        fx, sx = (x1, 1) if x1 < 0 else (x0, -1)
        for t in range(3):
            yy = y0 + 3 + t * 4
            xr = fx + sx * .45
            pm = "Acero" if isb else "Tanque"
            box(sec, "Placa", *sorted((fx, fx + sx * .95))[:1], yy - .5, *sorted((fx, fx + sx * .95))[1:], yy + .5, z0, z0 + .6)
            box(sec, "Peligro", *sorted((fx, fx + sx * .97))[:1], yy - .52, *sorted((fx, fx + sx * .97))[1:], yy + .52, z0 + .45, z0 + .53)
            cyl(sec, pm, xr, yy, .35, z0 + .6, z1 + 1.0, 12)
            tube(sec, pm, (xr, yy, z1 + .65), (fx - sx * 1.2, yy, z1 + .65), .35, 12)   # codo sobre el pretil
            cyl(sec, "Acero", fx - sx * 1.2, yy, .5, z1 + .35, z1 + 1.1, 12)            # pasamuros de la cubierta
            for zz in [z0 + 2.0 + q * 2.6 for q in range(int((z1 - z0 - 2.0) / 2.6) + 1)]:
                bx0, bx1 = sorted((fx, xr + sx * .42))
                box(sec, "Peligro" if isb else "Acero", bx0, yy - .08, bx1, yy + .08, zz, zz + .14)   # abrazadera
    if "Refinería" in name and isb:
        # Torre de comunicaciones (B): mástil de celosía, antenas parabólicas y balizas
        mx, my = x0 + (x1 - x0) * .35, y0 + (y1 - y0) * .6
        hgt = 32.0
        for (sx, sy) in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            beam(sec, "Acero", (mx + sx * 1.6, my + sy * 1.6, z1 + .35), (mx + sx * .5, my + sy * .5, hgt), .18)
        for zz in range(int(z1) + 3, int(hgt), 3):
            k = (zz - z1) / (hgt - z1)
            r_ = 1.6 - 1.1 * k
            c4 = [(mx - r_, my - r_), (mx + r_, my - r_), (mx + r_, my + r_), (mx - r_, my + r_)]
            for i in range(4):
                a_, b_ = c4[i], c4[(i + 1) % 4]
                beam(sec, "Acero", (a_[0], a_[1], zz), (b_[0], b_[1], zz), .07)
                beam(sec, "Acero", (a_[0], a_[1], zz), (b_[0], b_[1], zz + 3), .05)
        box(sec, "Acero", mx - .75, my - .75, mx + .75, my + .75, hgt - .2, hgt)
        box(sec, "Neon_Rojo", mx - .2, my - .2, mx + .2, my + .2, hgt, hgt + .4)
        lv = list(range(int(z1) + 3, int(hgt), 3))   # v5: las antenas salen de un aro de la celosía (la alta flotaba)
        for (zz, ang, rr) in ((lv[2], -.6, 1.6), (lv[4], .9, 1.2), (lv[-1], -.2, 1.0)):
            d = Vector((math.cos(ang), math.sin(ang), 0))
            c = Vector((mx, my, zz)) + d * 1.4
            beam(sec, "Acero", (mx, my, zz), tuple(c), .08)
            cone(sec, "Panel", c.x + d.x * .2, c.y + d.y * .2, zz - rr * .5, rr, rr * .5, 14, ang)   # v5: el vértice llega al brazo
        for t in range(4):   # armarios de radio en la cubierta
            box(sec, "Acero", x0 + 2 + t * 2.4, y1 - 3, x0 + 3.6 + t * 2.4, y1 - 1.6, z1 + .35, z1 + 2.0)
            box(sec, "Neon_Cian", x0 + 2.1 + t * 2.4, y1 - 3.02, x0 + 3.5 + t * 2.4, y1 - 2.98, z1 + 1.6, z1 + 1.7)
    elif "Refinería" in name:
        for (cx, cy, rr, h) in ((x0 + 4, y1 - 4, 1.6, 26), (x0 + 9, y1 - 5, 1.2, 22), (x0 + 15, y1 - 3.5, 2.4, 17)):
            H_, rt = h - z1, rr * .85   # v5: chimenea por revolución: base con brida, dos juntas, boca hueca
            prof = [(rr + .2, 0), (rr + .2, .3), (rr, .42)]
            for f_ in (.35, .7):
                r_ = rr - (rr - rt) * f_
                prof += [(r_, H_ * f_ - .12), (r_ + .08, H_ * f_ - .07), (r_ + .08, H_ * f_ + .07), (r_, H_ * f_ + .12)]
            prof += [(rt, H_ - .3), (rt + .1, H_ - .24), (rt + .1, H_), (rt * .8, H_), (rt * .8, H_ - .6), (0, H_ - .6)]
            lathe(sec, "Acero", cx, cy, z1, prof, 20)
            cyl(sec, "Peligro", cx, cy, rr * .9, h - 2.2, h - 1.6, 20, top=False)
            bx = cx + rr * .85 * .9               # baliza sobre el borde de la boca (el centro está hueco)
            box(sec, "Neon_Rojo", bx - .1, cy - .15, bx + .1, cy + .15, h, h + .35)
        box(sec, "Acero", x1 - 6, y0 + 1, x1 - 1, y0 + 6, z1 + .35, z1 + 2.2)
    elif "Laboratorio" in name and isb:
        # Módulo médico (B): cruz roja luminosa en la fachada y cúpula de observación
        for ((fx0, fy0), (fx1, fy1), nrm) in fac[:1]:
            mx_, my_ = (fx0 + fx1) / 2 + nrm[0] * .05, (fy0 + fy1) / 2 + nrm[1] * .05
            zc = (z0 + z1) / 2 + .5
            box(sec, "Neon_Rojo", mx_ - .2 if nrm[0] == 0 else mx_ - .03, my_ - .03 if nrm[0] == 0 else my_ - .2,
                mx_ + .2 if nrm[0] == 0 else mx_ + .03, my_ + .03 if nrm[0] == 0 else my_ + .2, zc - .8, zc + .8)
            box(sec, "Neon_Rojo", mx_ - .8 if nrm[0] == 0 else mx_ - .03, my_ - .03 if nrm[0] == 0 else my_ - .8,
                mx_ + .8 if nrm[0] == 0 else mx_ + .03, my_ + .03 if nrm[0] == 0 else my_ + .8, zc - .2, zc + .2)
        dome(sec, "Vidrio", x1 - 3.5, (y0 + y1) / 2, z1 + .35, 1.8, 16, 5)
        cyl(sec, "Acero", x1 - 3.5, (y0 + y1) / 2, 1.85, z1 + .3, z1 + .45, 16)
    else:
        for t in range(3):
            cyl(sec, "Acero", x0 + 2 + t * 4, (y0 + y1) / 2, .5, z1 + .35, z1 + 1.1, 10)
        cyl(sec, "Acero", x1 - 2, y1 - 1.5, .06, z1 + .35, z1 + 5, 6)
        box(sec, "Neon_Rojo", x1 - 2.1, y1 - 1.6, x1 - 1.9, y1 - 1.4, z1 + 5, z1 + 5.25)
        if "central" in name:   # estación de bombeo: depósitos verticales y rótulo
            for t in (-1, 1):
                tank_shell(sec, "Tanque", t * 3.2, y1 - 2.2, 1.1, z1 + .35, z1 + 4.75, .25, 20)   # v5
                cyl(sec, "Peligro", t * 3.2, y1 - 2.2, 1.12, z1 + 3.2, z1 + 3.45, 20, top=False)
            text_mesh(sec, "Neon_Cian", "PUMP-0", Vector(((x0 + x1) / 2, y0 - .06, z1 - 1.6)), 0, .9, .03)


# ═════════════════════════ detalles sueltos (sin colisión) ═════════════════════════
def scatter():
    """Montoncitos de nieve, sastrugi, esquirlas de hielo en la grieta y rodadas: todo < 0,3 m, sin colisión."""
    solids = [e for e in L.EL if e["collide"] and not e.get("terrain") and e["kind"] in ("box", "cyl", "obox", "ramp", "stairs", "floor")
              and e["role"] not in ("limite",)]

    def free(x, y, h, m=.8):
        for e in solids:
            g = e["geo"]
            if e["z1"] < h + .05 or e["z0"] > h + 2:
                continue
            k = e["kind"]
            if k in ("box", "ramp", "stairs", "floor") and g[0] - m <= x <= g[2] + m and g[1] - m <= y <= g[3] + m:
                return False
            if k == "cyl" and math.hypot(x - g[0], y - g[1]) < g[2] + m:
                return False
            if k == "obox" and math.hypot(x - g[0], y - g[1]) < max(g[2], g[3]) / 2 + m:
                return False
        return True

    def sec_at(x, y):
        return "Glaciar" if y >= 20 else ("Grieta" if y < -38 else "Patios")
    n = tries = 0
    while n < 300 and tries < 9000:
        tries += 1
        x, y = RNG.uniform(-94, 94), RNG.uniform(-58, 58)
        h = height_at(x, y)
        if h < -1 or (abs(x) > 78.5 and abs(y) < 10) or math.hypot(x, y) < 11 or flush_factor(x, y) < 1 \
                or L.in_pit(x, y, .6):
            continue
        if not free(x, y, h):
            continue
        if RNG.random() < .45:
            sastrugi(sec_at(x, y), x, y, h, RNG.uniform(1.2, 3.2), RNG.uniform(.25, .55), RNG.uniform(.05, .11),
                     .35 + RNG.uniform(-.25, .25))   # viento del oeste-suroeste
        else:
            lump(sec_at(x, y), "Nieve", x, y, h, RNG.uniform(.18, .45), RNG.uniform(.06, .14))
        n += 1
    # esquirlas y cascotes de hielo al pie de las paredes de la grieta
    tr = L.TRENCH
    ccw = L.area(tr) > 0
    for i in range(0, len(tr), 2):
        a, b = Vector((*tr[i], 0)), Vector((*tr[(i + 1) % len(tr)], 0))
        d = b - a
        if d.length < 1e-6 or RNG.random() < .35:
            continue
        t = d.normalized()
        inward = Vector((-t.y, t.x, 0)) if ccw else Vector((t.y, -t.x, 0))
        p = a + inward * RNG.uniform(.35, .9)
        if flush_factor(p.x, p.y) < 1 or not free(p.x, p.y, -3.0, .3):
            continue
        if RNG.random() < .6:
            crystal("Grieta", "Hielo", p.x, p.y, -3.0, RNG.uniform(.08, .18), RNG.uniform(.15, .3), (0, 0), 5, RNG.random())
        else:
            lump("Grieta", "HieloMarino", p.x, p.y, -3.0, RNG.uniform(.15, .3), RNG.uniform(.08, .16), 6)
    # rodadas de la oruga (A) y del quitanieves (B) por sus patios: franjas de nieve pisada, 1 cm
    for s_, x0_ in ((-1, -45.5), (1, 45.5)):
        for t in range(4):
            y = -20 + t * 2.6
            for xo in (x0_ - 1.2, x0_ + 1.2):
                w = .05 * math.sin(t * (1.3 if s_ < 0 else .7))
                box("Patios", "HieloOscuro", xo - .3 + w, y, xo + .3 + w, y + 2.4, 0, .012)


# ═════════════════════════ fondo polar (8 cuñas, hasta 600 m) ═════════════════════════
EXTENT = 560.0   # 2000 studs: cada cuña cabe en una MeshPart (lado < 2048)


def edge_height(H, x, y):
    x = max(-94.75, min(94.75, x))
    y = max(-58.75, min(58.75, y))
    return max(0.0, height_at(x, y))


def ground(H, ang, r, r0):
    """Altura del fondo a distancia r en la dirección ang (r0: borde del mapa en esa dirección)."""
    x, y = r * math.cos(ang), r * math.sin(ang)
    he = edge_height(H, r0 * math.cos(ang), r0 * math.sin(ang))
    d = r - r0
    berm = 4.2 * (1 - math.exp(-d / 5.0)) * math.exp(-max(0, d - 18) / 30.0)
    base = he + berm
    plain = 2.0 + 3.0 * noise.noise(Vector((x * .012, y * .012, 1.3)))
    w = min(1.0, d / 45.0)
    hgt = base * (1 - w) + (plain + he * .3) * w
    # mar helado al este, cordillera al norte y al oeste
    north = max(0, math.sin(ang)) ** 1.5
    west = max(0, -math.cos(ang)) ** 1.5
    mount = (north * .9 + west * .6) * max(0, (r - 190) / 410) ** 1.4 * (120 + 60 * noise.noise(Vector((x * .006, y * .006, 4.1))))
    ridges = 6 * max(0, noise.noise(Vector((x * .03, y * .03, 7.7)))) * min(1, max(0, (r - 70) / 40)) * min(1.0, max(0.0, d / 15.0))
    sea = max(0, math.cos(ang)) ** 2 * min(1, max(0, (r - 230) / 60))
    hgt = hgt * (1 - sea) + (-1.0) * sea + ridges * (1 - sea) + mount * (1 - sea * .8)
    return hgt


def build_backdrop(H):
    na, nr = 288, 30
    for w in range(8):
        sec = "Fondo"
        a0 = w * math.tau / 8 - math.pi / 8
        for ia in range(na // 8):
            for ir in range(nr):
                angs = (a0 + ia * math.tau / na, a0 + (ia + 1) * math.tau / na)
                quad = []
                for (aa, tt) in ((angs[0], ir), (angs[1], ir), (angs[1], ir + 1), (angs[0], ir + 1)):
                    r0 = min(95 / max(abs(math.cos(aa)), 1e-6), 59 / max(abs(math.sin(aa)), 1e-6))
                    t = tt / nr
                    r = r0 + (EXTENT - r0) * (t ** 1.9)
                    quad.append((r * math.cos(aa), r * math.sin(aa), ground(H, aa, r, r0)))
                zs = [q[2] for q in quad]
                rr = math.hypot(quad[0][0], quad[0][1])
                steep = max(zs) - min(zs)
                sea = max(0, math.cos(angs[0])) ** 2 > .5 and rr > 260 and max(zs) < 1
                m = "HieloMarino" if sea else ("Roca" if steep > 9 and rr > 200 else "Nieve")
                face(sec + "_%d" % w, m, quad, (0, 0, 1))
        # elementos lejanos en la cuña: torres GLACIUS, aerogeneradores y témpanos
        mid = a0 + math.pi / 8
        for q in range(3):
            aa = mid + RNG.uniform(-.3, .3)
            r = RNG.uniform(150, 420)
            x, y = r * math.cos(aa), r * math.sin(aa)
            r0 = min(95 / max(abs(math.cos(aa)), 1e-6), 59 / max(abs(math.sin(aa)), 1e-6))
            z = ground(H, aa, r, r0) - .5
            kind = (w + q) % 3
            sw = sec + "_%d" % w
            if kind == 0:   # torre corporativa
                hgt = RNG.uniform(45, 85)
                box(sw, "Acero", x - 6, y - 6, x + 6, y + 6, z, z + hgt)
                box(sw, "Panel", x - 6.3, y - 6.3, x + 6.3, y + 6.3, z + hgt * .35, z + hgt * .38)
                for zz in range(int(z + 8), int(z + hgt - 4), 7):
                    box(sw, "Neon_Cian", x - 6.05, y - 6.05, x + 6.05, y + 6.05, zz, zz + .5)
                box(sw, "Neon_Rojo", x - .5, y - .5, x + .5, y + .5, z + hgt + 4, z + hgt + 5)
                cyl(sw, "Acero", x, y, .4, z + hgt, z + hgt + 4, 6)
            elif kind == 1:  # aerogenerador
                cyl(sw, "Panel", x, y, 1.6, z, z + 55, 12, r1=.9)
                box(sw, "Panel", x - 1.2, y - 3, x + 1.2, y + 1, z + 54, z + 57)
                for b in range(3):
                    ang = b * math.tau / 3 + RNG.random()
                    beam(sw, "Panel", (x, y - 3.2, z + 55.5), (x + 24 * math.cos(ang), y - 3.4, z + 55.5 + 24 * math.sin(ang)), .9, .25)
                box(sw, "Neon_Rojo", x - .3, y - .3, x + .3, y + .3, z + 57, z + 57.5)
            else:            # cúpula de hielo / témpano
                crystal(sw, "Hielo", x, y, z, RNG.uniform(6, 12), RNG.uniform(10, 22), (RNG.uniform(-2, 2), RNG.uniform(-2, 2)), 7, RNG.random())
        # línea de postes con balizas que sale del mapa
        aa = mid
        for t in range(6):
            r = 110 + t * 30
            r0 = min(95 / max(abs(math.cos(aa)), 1e-6), 59 / max(abs(math.sin(aa)), 1e-6))
            x, y = r * math.cos(aa + .05), r * math.sin(aa + .05)
            z = ground(H, aa + .05, r, r0)
            box(sec + "_%d" % w, "Acero", x - .25, y - .25, x + .25, y + .25, z - 1, z + 9)
            box(sec + "_%d" % w, "Neon_Naranja", x - .35, y - .35, x + .35, y + .35, z + 9, z + 9.5)


# ═════════════════════════ materiales, objetos y escena ═════════════════════════
def make_mat(k):
    m = bpy.data.materials.get(k) or bpy.data.materials.new(k)
    m.use_nodes = True
    col, metal, rough, emit = MATS[k]
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = srgb(col)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    if emit:
        for nm in ("Emission Color", "Emission"):
            if nm in b.inputs:
                b.inputs[nm].default_value = srgb(col)
                break
        if "Emission Strength" in b.inputs:
            b.inputs["Emission Strength"].default_value = emit
    if k in ("Hielo", "HieloOscuro"):
        if "Subsurface Weight" in b.inputs:
            b.inputs["Subsurface Weight"].default_value = .15
        if "Coat Weight" in b.inputs:
            b.inputs["Coat Weight"].default_value = .4
    if k == "Nieve" and "Subsurface Weight" in b.inputs:
        b.inputs["Subsurface Weight"].default_value = .1
    if k in TEXTURED and not m.get("textured"):
        texture_mat(m, b, TEXTURED[k], col)
    m.diffuse_color = srgb(col)
    return m


def texture_mat(m, bsdf, stem, col):
    """Las mismas cuatro texturas que recibe el SurfaceAppearance en Roblox; overlay = mezcla con el color de la pieza."""
    nt = m.node_tree

    def img(suffix, data):
        node = nt.nodes.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(os.path.join(TEX_DIR, "FZ_%s_%s.png" % (stem, suffix)), check_existing=True)
        if data:
            node.image.colorspace_settings.name = "Non-Color"
        return node

    c = img("Color", False)
    if TEX_INFO[stem]["overlay"]:
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        for sock in mix.inputs:
            if sock.identifier == "A_Color":
                sock.default_value = srgb(col)
            elif sock.identifier == "B_Color":
                nt.links.new(c.outputs["Color"], sock)
            elif sock.identifier == "Factor_Float":
                nt.links.new(c.outputs["Alpha"], sock)
        nt.links.new(next(o for o in mix.outputs if o.identifier == "Result_Color"), bsdf.inputs["Base Color"])
    else:
        nt.links.new(c.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(img("Roughness", True).outputs["Color"], bsdf.inputs["Roughness"])
    nt.links.new(img("Metalness", True).outputs["Color"], bsdf.inputs["Metallic"])
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(img("Normal", True).outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    m["textured"] = stem


def tile_of(mat):
    """Metros por tesela: el de su textura, o 4 m para lo que solo lleva material de Roblox."""
    return TEX_INFO[TEXTURED[mat]]["tile_m"] if mat in TEXTURED else 4.0


def uv_box(me, tile=4.0):
    """Proyección de caja anclada al mundo (metros / tesela): la textura sigue de una pieza a la de al lado."""
    uv = me.uv_layers.new(name="UVMap")
    for p in me.polygons:
        n = p.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for li in p.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            if ax == 0:
                u, v = co.y, co.z
            elif ax == 1:
                u, v = co.x, co.z
            else:
                u, v = co.x, co.y
            uv.data[li].uv = (u / tile, v / tile)
    if len(uv.data):   # números pequeños; restar enteros no cambia la repetición
        us = [d.uv[0] for d in uv.data]
        vs = [d.uv[1] for d in uv.data]
        du, dv = math.floor(min(us)), math.floor(min(vs))
        for d in uv.data:
            d.uv = (d.uv[0] - du, d.uv[1] - dv)


def realize():
    made = []
    coll = {}
    for sec in list(SECTORS) + ["Fondo_%d" % w for w in range(8)] + ["Props_" + k for k in PROPS]:
        c = bpy.data.collections.new("FD_" + sec)
        bpy.context.scene.collection.children.link(c)
        coll[sec] = c
    counters = {}
    for (sec, mat), lst in sorted(BUCKETS.items()):
        base = sec.split("_")[0]
        code = SECTORS[base]
        if base == "Props":   # FD__<Material>__PR_<tipo>_<n>: Build() sabe de qué prop es cada malla
            code = "PR_%s_" % sec.split("_", 1)[1]
        for a in lst:
            if not a.f:
                continue
            if base == "Fondo":   # triángulo escondido bajo el mapa: acerca el centro de la caja al juego (LOD)
                i = len(a.v)
                a.v += [(-1, -1, -30), (1, -1, -30), (0, 1, -30)]
                a.f.append((i, i + 1, i + 2))
                a.smooth.append(False)
            counters[code] = counters.get(code, 0) + 1
            nm = "FD__%s__%s%d" % (mat, code, counters[code])
            me = bpy.data.meshes.new(nm)
            me.from_pydata(a.v, [], a.f)
            me.validate()
            for p, s in zip(me.polygons, a.smooth):
                p.use_smooth = s
            uv_box(me, tile_of(mat))
            me.materials.append(make_mat(mat))
            ob = bpy.data.objects.new(nm, me)
            coll[sec].objects.link(ob)
            made.append((ob, base, mat, sum(len(f) - 2 for f in a.f)))
    return made, coll


def props_preview(coll):
    """Coloca copias enlazadas de cada prop en la escena, solo para los renders (no se exportan); oculta la copia
    del origen, que caería sobre la plataforma del taladro."""
    c = bpy.data.collections.new("FD_Props_vista")
    bpy.context.scene.collection.children.link(c)
    for kind, info in PROPS.items():
        src = coll.get("Props_" + kind)
        if src is None:
            continue
        src.hide_render = True
        for ob in src.objects:
            for pl in info["place"]:
                o2 = bpy.data.objects.new(ob.name + "_v", ob.data)
                o2.matrix_world = Matrix.Translation((pl["x"], pl["y"], pl["z"])) @ Matrix.Rotation(pl["yaw"], 4, "Z")
                c.objects.link(o2)
    return c


def mirror_preview(coll):
    """Copia girada 180° (equipo B) solo para la vista en Blender; no se exporta."""
    c = bpy.data.collections.new("FD_MitadB_vista")
    bpy.context.scene.collection.children.link(c)
    teamB = make_mat("Neon_Equipo").copy()
    teamB.name = "Neon_EquipoB_vista"
    b = next(n for n in teamB.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    for nm in ("Base Color", "Emission Color"):
        if nm in b.inputs:
            b.inputs[nm].default_value = srgb("FF3CAA")
    for sec in MIRRORED:
        for ob in coll[sec].objects:
            o2 = bpy.data.objects.new(ob.name + "_B", ob.data if "Neon_Equipo" not in ob.name else ob.data.copy())
            if "Neon_Equipo" in ob.name:
                o2.data.materials[0] = teamB
            o2.rotation_euler = (0, 0, math.pi)
            c.objects.link(o2)
    return c


def export(made):
    os.makedirs(OUT_RBX, exist_ok=True)
    tmp = bpy.data.collections.new("_export_tmp")
    bpy.context.scene.collection.children.link(tmp)
    SM = Matrix.Scale(S, 4)
    report, objects = {}, []
    for sec, code in SECTORS.items():
        mine = [m for m in made if m[1] == sec]
        if not mine or sec == "Fondo":   # DESHIELO: el fondo es el de FROST//ZERO (Build lo toma de su mapa)
            continue
        temps = []
        for ob, _, mat, tris in mine:
            nm = ob.name
            ob.name = nm + "~"
            me = ob.data.copy()
            me.name = nm
            me.transform(SM)
            t = bpy.data.objects.new(nm, me)
            tmp.objects.link(t)
            temps.append(t)
            objects.append(dict(name=nm, file="FD_" + sec, material=mat, tris=tris))
            ob["_orig"] = nm
        for nm, p in (("0", (0, 0, 0)), ("X", (30, 0, 0)), ("N", (0, 30, 0))):
            me = bpy.data.meshes.new("FD_Ancla_" + nm)
            h = .15
            me.from_pydata([(x, y, z) for x in (-h, h) for y in (-h, h) for z in (-h, h)], [],
                           [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
            a = bpy.data.objects.new("FD_Ancla_%s_%s" % (nm, sec), me)
            a.location = p
            tmp.objects.link(a)
            temps.append(a)
        bpy.ops.object.select_all(action="DESELECT")
        for t in temps:
            t.select_set(True)
        bpy.context.view_layer.objects.active = temps[0]
        path = os.path.join(OUT_RBX, "FD_%s.glb" % sec)
        # sin imágenes dentro: las texturas se suben aparte como Image y Build crea el SurfaceAppearance
        kw = dict(filepath=path, export_format="GLB", use_selection=True, export_materials="EXPORT",
                  export_apply=False, export_yup=True, export_normals=True, export_texcoords=True)
        try:
            bpy.ops.export_scene.gltf(export_image_format="NONE", **kw)
        except TypeError:
            bpy.ops.export_scene.gltf(**kw)
        report["FD_" + sec] = dict(meshes=len(mine), tris=sum(m[3] for m in mine), max_tris=max(m[3] for m in mine),
                                   mb=round(os.path.getsize(path) / 1e6, 2))
        for t in temps:
            me = t.data
            bpy.data.objects.remove(t, do_unlink=True)
            bpy.data.meshes.remove(me)
        for ob, *_ in mine:
            ob.name = ob["_orig"]
            del ob["_orig"]
    bpy.data.collections.remove(tmp)
    man = dict(map="FROST//ZERO", studs_per_metre=S, symmetry="mirror x -> -x in the collision; meshes exported whole (no copies in Roblox)",
               files=report, objects=objects, tri_cap=MAX_TRIS,
               materials={k: dict(color="#" + v[0], neon=k in NEON, texture=TEXTURED.get(k)) for k, v in MATS.items()},
               textures=TEX_INFO)
    man["props"] = {k: dict(base=v["base"], count=len(v["place"])) for k, v in PROPS.items()}
    with open(os.path.join(OUT_RBX, "FD_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(man, f, ensure_ascii=False, indent=1)
    # v5: colocaciones de los props clonados (metros del plano; yaw en radianes, CCW visto desde arriba)
    with open(os.path.join(OUT_RBX, "FD_props.json"), "w", encoding="utf-8") as f:
        json.dump({k: dict(base=v["base"], place=[{q: (round(x, 4) if isinstance(x, float) else x) for q, x in pl.items()}
                                                  for pl in v["place"]]) for k, v in PROPS.items()}, f, ensure_ascii=False, indent=1)
    print("EXPORT", json.dumps(report))


# ═════════════════════════ render de revisión ═════════════════════════
RES_R = (2560, 1317)
LABELS = [
    ((-87, 0, 7.5), "HANGAR ALFA", "A"), ((87, 0, 7.5), "HANGAR BRAVO", "B"),
    ((-58, -21, 11), "RADOMO SKADI", ""), ((58, -21, 11), "CÚPULA HEIMDALL", ""),
    ((-37, -2, 6.8), "HAB-3", ""), ((37, -2, 6.8), "HAB-7", ""),
    ((-60, 38, 5), "MESETA GLACIAR +3,5", ""), ((0, 49, 10.5), "ESTACIÓN DE BOMBEO", ""),
    ((-18, 20, 3.2), "LENGUA +1,75", ""), ((18, 20, 3.2), "LENGUA +1,75", ""),
    ((-60, -44, -1), "GRIETA −3", ""), ((-32, -45, .8), "PUENTE DE HIELO", ""), ((32, -45, .8), "PUENTE DE HIELO", ""),
    ((0, 0, 16.5), "TORRE DE PERFORACIÓN", "P"), ((0, -6, 1.5), "PUNTO · TALADRO ZERO", "P"),
    ((-84, 50, 15), "REFINERÍA CRIO-1", ""), ((84, 50, 15), "TORRE COMMS Z7", ""),
    ((-51, 18, 4.5), "OLEODUCTO ELEVADO", ""), ((0, 26, 9.5), "CASCADA DE HIELO", ""),
    ((-13.5, -20, .3), "SALIDA DE LA GRIETA", ""), ((0, -57.8, 30), "ANTENA ZERO-7", ""),
    ((-46, -24, 3), "ORUGA DE NIEVE", ""), ((46, -24, 3), "QUITANIEVES", ""), ((0, -54, 1.5), "MUELLE SUR", ""),
]


def setup_render():
    sc = bpy.context.scene
    for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            sc.render.engine = eng
            break
        except TypeError:
            continue
    try:
        sc.eevee.taa_render_samples = 48
    except Exception:
        pass
    for attr, val in (("use_raytracing", True), ("use_shadows", True), ("use_gtao", True), ("shadow_ray_count", 2)):
        try:
            setattr(sc.eevee, attr, val)
        except Exception:
            pass
    sc.render.resolution_x, sc.render.resolution_y = RES_R
    sc.render.resolution_percentage = 100
    try:
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    w = bpy.data.worlds.new("Polar")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
    sky = nt.nodes.new("ShaderNodeTexSky")
    items = [i.identifier for i in sky.bl_rna.properties["sky_type"].enum_items]
    for want in ("MULTIPLE_SCATTERING", "NISHITA", "SINGLE_SCATTERING", "HOSEK_WILKIE"):
        if want in items:
            sky.sky_type = want
            break
    for attr, val in (("sun_elevation", math.radians(7)), ("sun_rotation", math.radians(215)), ("altitude", 200),
                      ("air_density", 1.2), ("dust_density", 2.5), ("sun_intensity", .6)):
        try:
            setattr(sky, attr, val)
        except Exception:
            pass
    nt.links.new(sky.outputs[0], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = .26
    sun = bpy.data.lights.new("Sol polar", "SUN")
    sun.energy = 5.0
    sun.color = srgb("FFD2A6")[:3]
    sun.angle = math.radians(1.2)
    so = bpy.data.objects.new("Sol polar", sun)
    # sol bajo (11°) desde el suroeste: sombras largas sobre la nieve
    so.rotation_euler = (math.radians(79), 0, math.radians(-125))
    sc.collection.objects.link(so)
    fill = bpy.data.lights.new("Cielo", "SUN")
    fill.energy = .55
    fill.color = srgb("9CC8FF")[:3]
    fo = bpy.data.objects.new("Cielo", fill)
    fo.rotation_euler = (math.radians(30), 0, math.radians(70))
    sc.collection.objects.link(fo)
    try:
        ng = bpy.data.node_groups.new("FrostComp", "CompositorNodeTree")
        ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        rl = ng.nodes.new("CompositorNodeRLayers")
        gl = ng.nodes.new("CompositorNodeGlare")
        out = ng.nodes.new("NodeGroupOutput")
        for name, val in (("Type", "Fog Glow"), ("Quality", "High")):
            if name in gl.inputs:
                gl.inputs[name].default_value = val
        for name, val in (("Threshold", 1.4), ("Strength", .45), ("Size", .6)):
            if name in gl.inputs:
                gl.inputs[name].default_value = val
        ng.links.new(rl.outputs["Image"], gl.inputs["Image"])
        ng.links.new(gl.outputs["Image"], out.inputs[0])
        sc.compositing_node_group = ng
    except Exception as ex:  # noqa: BLE001
        print("GLARE NO:", ex)
    # bruma polar: volumen tenue a ras de suelo
    me = bpy.data.meshes.new("bruma")
    vb = bpy.data.objects.new("bruma", me)
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bm.to_mesh(me)
    bm.free()
    vb.scale = (1300, 1300, 120)
    vb.location = (0, 0, 40)
    mv = bpy.data.materials.new("Bruma")
    mv.use_nodes = True
    nt = mv.node_tree
    for n in list(nt.nodes):
        if n.type == "BSDF_PRINCIPLED":
            nt.nodes.remove(n)
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    vs = nt.nodes.new("ShaderNodeVolumePrincipled")
    vs.inputs["Color"].default_value = srgb("C9DCEB")
    vs.inputs["Density"].default_value = .0009
    nt.links.new(vs.outputs[0], out.inputs["Volume"])
    me.materials.append(mv)
    sc.collection.objects.link(vb)


def camera(loc, target, lens):
    for o in list(bpy.data.objects):
        if o.type == "CAMERA":
            bpy.data.objects.remove(o, do_unlink=True)
    cd = bpy.data.cameras.new("cam")
    cd.lens = lens
    cd.clip_end = 3000
    co = bpy.data.objects.new("cam", cd)
    bpy.context.scene.collection.objects.link(co)
    co.location = loc
    co.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = co
    return co


def project(cam, which):
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    out = []
    bruma = bpy.data.objects.get("bruma")
    if bruma:
        bruma.hide_viewport = True
    dg.update()
    for p, t, k in LABELS:
        v = Vector(p)
        co = world_to_camera_view(sc, cam, v)
        if not (0.03 < co.x < .97 and 0.05 < co.y < .95 and co.z > 0):
            continue
        o = cam.location
        d = v - o
        if which != "aerea" and d.length > 70:
            continue
        hit, *_ = sc.ray_cast(dg, o, d.normalized(), distance=max(0, d.length - 1.5))
        if hit:
            continue
        out.append(dict(text=t, kind=k, x=co.x * RES_R[0], y=(1 - co.y) * RES_R[1]))
    if bruma:
        bruma.hide_viewport = False
    return out


def render_all():
    setup_render()
    data = {}
    # DESHIELO: vista general y cada pieza nueva de cerca (pozos, foso del punto, plataforma, caseta)
    shots = (("aerea", (-150, -170, 110), (0, 4, -6), 30),
             ("foso", (-30, 22, 9), (-6, 0, -1.5), 22),
             ("molino", (-70, -12, 4.5), (-59.5, -1.5, -3), 22),
             ("glaciar", (-52, 22, 8), (-41.5, 35, 0), 22),
             ("sumidero", (-82, -44, 0.5), (-68.5, -43.5, -6), 22),
             ("plataforma", (-64, -2, 4.5), (-51, -11, 2), 22),
             ("caseta", (-76, -9, 3), (-67, -19, 1.2), 22),
             ("rival", (70, 8, 6.5), (0, 0, 3.0), 24),
             ("isla", (-30, -26, 12), (0, 0, -1), 24),
             ("pasarela", (-20.5, -9, 2.2), (-10.5, -10.5, -.8), 22),
             ("vigia", (-40, -12, 3.5), (-30, -20, 2.4), 24),
             ("grua", (-26, -45, 2.0), (-37, -45, 1.0), 24))
    only = ARGS[ARGS.index("--shot") + 1] if "--shot" in ARGS else None
    for name, loc, tgt, lens in shots:
        if (only and name != only) or (not only and name in ("oleoducto",)):
            continue
        cam = camera(loc, tgt, lens)
        bpy.context.view_layer.update()
        data[name] = project(cam, name)
        bpy.context.scene.render.filepath = os.path.join(PLANOS, "render_%s.png" % name)
        bpy.ops.render.render(write_still=True)
        print("RENDER", name)
    if not only:
        with open(os.path.join(PLANOS, "render_rotulos.json"), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    SEED[0], CUR[0] = True, "terreno"
    build_terrain()
    SEED[0] = False
    for e in L.EL:
        CUR[0] = e["name"]
        piece(e)
    CUR[0] = "scatter"
    scatter()
    CUR[0] = "fondo"
    build_backdrop(None)
    check_floating()
    made, coll = realize()
    # v5.1 · Nada parpadea (ESTANDARES_MAPAS §4.3): caras coplanares solapadas de materiales distintos (la tapa de una
    # caja a ras de su marco, placas a ras de la nieve, neones a ras de las vigas) se separan 4 mm; debe quedar 0.
    import blend_zfight as ZF
    assert ZF.resolve([m[0] for m in made if m[1] != "Fondo"],
                      lambda ob: (re.search(r"__PR_([A-Za-z]+)", ob.name) or [None, ""])[1]) == 0
    tot = {}
    for _, sec, _, t in made:
        tot[sec] = tot.get(sec, 0) + t
    print("TRIS", tot, "max", max(m[3] for m in made), "mallas", len(made))
    if DO_EXPORT:
        export(made)
    if DO_RENDER:
        props_preview(coll)
        render_all()
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND, compress=True)
    print("HQ OK")


main()
