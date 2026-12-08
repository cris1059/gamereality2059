"""FROST//ZERO · escena HQ en Blender y exportación a Roblox (GLB en studs).

blender -b --factory-startup --python frost_hq.py -- [--render] [--no-export] [--shot oleoducto]

Lee ../planos/frost_layout.py (la única descripción métrica) y construye, en metros:
  - el terreno de la mitad A (nieve arriba, acantilados de hielo con relieve hacia dentro del sólido);
  - cada pieza de juego con su aspecto (hangar, módulos, contenedores, tanques, seracs, radomo, taladro, torre...);
  - detalles mínimos sin colisión: capas de nieve, ventisqueros bajos (<= 0,25 m), carámbanos, montoncitos de nieve,
    esquirlas de hielo, vallas de balizas;
  - el fondo polar (8 cuñas hasta 600 m: banco de nieve, crestas de presión, mar helado, montañas, torres GLACIUS).
Simetría central: solo se exporta la mitad A (sectores Terreno, Hangar, Patios, Glaciar, Grieta) y el Centro; Roblox
coloca la mitad B girando 180° la copia (Maps/FrostZero.luau). La escena de Blender muestra las dos mitades.

Mallas `FZ__<Material>__<código><n>`, un material por malla, < 19 500 triángulos. Anclas `FZ_Ancla_0/X/N` en
(0,0,0), (30,0,0) y (0,0,-30) studs. Escribe FrostZero_HQ.blend, roblox/FZ_<Sector>.glb, roblox/FZ_manifest.json y,
con --render, ../planos/render_*.png y render_rotulos.json.
"""
import json
import math
import os
import random
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector, noise

HERE = os.path.dirname(os.path.abspath(__file__))
PLANOS = os.path.join(os.path.dirname(HERE), "planos")
sys.path.insert(0, PLANOS)
import frost_layout as L  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DO_RENDER = "--render" in ARGS
DO_EXPORT = "--no-export" not in ARGS
S = 1 / 0.28
OUT_BLEND = os.path.join(HERE, "FrostZero_HQ.blend")
OUT_RBX = os.path.join(HERE, "roblox")
MAX_TRIS = 18000
RNG = random.Random(2059)

SECTORS = {"Terreno": "TE", "Hangar": "HG", "Patios": "PT", "Glaciar": "GL", "Grieta": "GR", "Centro": "CE", "Fondo": "FO"}
MIRRORED = ("Terreno", "Hangar", "Patios", "Glaciar", "Grieta")

# Material -> (color sRGB hex, metálico, rugosidad, emisión)
MATS = {
    "Nieve": ("E8EFF5", 0, .78, 0), "Hielo": ("8FC9E4", 0, .12, 0), "HieloOscuro": ("5E8FAE", 0, .2, 0),
    "Panel": ("C9CED4", .35, .42, 0), "Acero": ("2C333B", .8, .38, 0), "Placa": ("5A6068", .9, .32, 0),
    "Peligro": ("E2862A", 0, .5, 0), "Tanque": ("D7DEE4", .55, .3, 0), "Vidrio": ("1C2A34", .2, .05, 0),
    "Ventana": ("FFD9A8", 0, .5, 3.5), "Contenedor0": ("A84A35", .5, .5, 0), "Contenedor1": ("3A6688", .5, .5, 0),
    "Contenedor2": ("B98530", .5, .5, 0), "Contenedor3": ("D4D9DD", .5, .5, 0),
    "Neon_Cian": ("56DEFF", 0, .5, 9), "Neon_Rojo": ("FF3B30", 0, .5, 9), "Neon_Naranja": ("FF963C", 0, .5, 8),
    "Neon_Equipo": ("00C8FF", 0, .5, 9), "Roca": ("4E5664", 0, .85, 0), "HieloMarino": ("B9DDEB", 0, .3, 0),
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
    a.v.extend(tuple(p) for p in pts)
    a.f.append(tuple(range(i, i + len(pts))))
    a.smooth.append(smooth)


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


def torus(sec, mat, cx, cy, z, R, r, n=48, m=8):
    for i in range(n):
        for j in range(m):
            pts = []
            for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                u, v = a * math.tau / n, b * math.tau / m
                pts.append((cx + (R + r * math.cos(v)) * math.cos(u), cy + (R + r * math.cos(v)) * math.sin(u), z + r * math.sin(v)))
            u, v = (i + .5) * math.tau / n, (j + .5) * math.tau / m
            face(sec, mat, pts, (math.cos(v) * math.cos(u), math.cos(v) * math.sin(u), math.sin(v)), True)


def dome(sec, mat, cx, cy, z0, r, seg=32, rings=10, squash=1.0):
    for k in range(rings):
        a0, a1 = k * math.pi / 2 / rings, (k + 1) * math.pi / 2 / rings
        for i in range(seg):
            u0, u1 = i * math.tau / seg, (i + 1) * math.tau / seg
            p = lambda u, a: (cx + r * math.cos(a) * math.cos(u), cy + r * math.cos(a) * math.sin(u), z0 + r * squash * math.sin(a))
            pts = [p(u0, a0), p(u1, a0), p(u1, a1), p(u0, a1)] if k < rings - 1 else [p(u0, a0), p(u1, a0), p(u0, a1)]
            um, am = (u0 + u1) / 2, (a0 + a1) / 2
            face(sec, mat, pts, (math.cos(am) * math.cos(um), math.cos(am) * math.sin(um), math.sin(am)), True)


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


# ═════════════════════════ terreno (campo de alturas de la mitad A) ═════════════════════════
RES = .5
NX, NY = int(190 / RES), int(118 / RES)
X0, Y0 = -95.0, -59.0
FLOOR_ROLES = ("suelo", "glaciar", "terraza", "grieta")


def inside2(e, x, y):
    g = e["geo"]
    return g[0] <= x <= g[2] and g[1] <= y <= g[3]


def heightfield():
    H = [[None] * NY for _ in range(NX)]
    floors = [e for e in L.EL if e["kind"] == "floor" and e["role"] in FLOOR_ROLES]
    for e in floors:
        x0, y0, x1, y1 = e["geo"]
        for i in range(max(0, int((x0 - X0) / RES)), min(NX, int(math.ceil((x1 - X0) / RES)))):
            x = X0 + (i + .5) * RES
            if not x0 <= x <= x1:
                continue
            for j in range(max(0, int((y0 - Y0) / RES)), min(NY, int(math.ceil((y1 - Y0) / RES)))):
                y = Y0 + (j + .5) * RES
                if y0 <= y <= y1 and (H[i][j] is None or e["z1"] > H[i][j]):
                    H[i][j] = e["z1"]
    return H


def top_mat(x, y, h):
    if h <= -2.9:
        return "HieloOscuro"
    if -95 <= x <= -78 and -51 <= y <= -30:
        return "Placa"
    return "Nieve"


def wall_disp(x, y, z):
    n1 = noise.noise(Vector((x * .45, y * .45, z * .7)))
    n2 = noise.noise(Vector((x * 1.7, y * 1.7, z * 2.1)))
    return .08 + .32 * (.5 + .5 * n1) + .1 * (.5 + .5 * n2)


def build_terrain(H):
    half = NX // 2
    # tapas: mallado voraz por (cota, material)
    done = [[False] * NY for _ in range(half)]
    for i in range(half):
        for j in range(NY):
            if done[i][j] or H[i][j] is None:
                continue
            h = H[i][j]
            m = top_mat(X0 + (i + .5) * RES, Y0 + (j + .5) * RES, h)
            same = lambda a, b: (not done[a][b] and H[a][b] == h and top_mat(X0 + (a + .5) * RES, Y0 + (b + .5) * RES, h) == m)
            j1 = j
            while j1 + 1 < NY and same(i, j1 + 1) and j1 - j < 60:
                j1 += 1
            i1 = i
            while i1 + 1 < half and i1 - i < 60 and all(same(i1 + 1, b) for b in range(j, j1 + 1)):
                i1 += 1
            for a in range(i, i1 + 1):
                for b in range(j, j1 + 1):
                    done[a][b] = True
            x0, x1 = X0 + i * RES, X0 + (i1 + 1) * RES
            y0, y1 = Y0 + j * RES, Y0 + (j1 + 1) * RES
            face("Terreno", m, [(x0, y0, h), (x1, y0, h), (x1, y1, h), (x0, y1, h)], (0, 0, 1))
    # paredes: tramos donde el vecino está más bajo (acantilado de hielo con relieve hacia dentro)
    runs = {}
    for i in range(half):
        for j in range(NY):
            h = H[i][j]
            if h is None:
                continue
            for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                a, b = i + di, j + dj
                if not (0 <= a < NX and 0 <= b < NY) or H[a][b] is None or H[a][b] >= h:
                    continue
                lo = H[a][b]
                if di:
                    xe = X0 + (i + (1 if di > 0 else 0)) * RES
                    runs.setdefault(("x", xe, di, lo, h), []).append(j)
                else:
                    ye = Y0 + (j + (1 if dj > 0 else 0)) * RES
                    runs.setdefault(("y", ye, dj, lo, h), []).append(i)
    for (ax, c, sgn, lo, hi), idx in runs.items():
        idx.sort()
        start = prev = idx[0]
        segs = []
        for k in idx[1:] + [None]:
            if k is not None and k == prev + 1:
                prev = k
                continue
            segs.append((start, prev + 1))
            if k is not None:
                start = prev = k
        for a, b in segs:
            u0 = (Y0 if ax == "x" else X0) + a * RES
            u1 = (Y0 if ax == "x" else X0) + b * RES
            cliff(ax, c, sgn, lo, hi, u0, u1)


def cliff(ax, c, sgn, lo, hi, u0, u1):
    """Pared vertical en x = c (ax 'x') o y = c, mirando hacia `sgn`; relieve hacia dentro del sólido."""
    L_ = u1 - u0
    nu = max(1, int(round(L_ / 1.1)))
    nz = max(2, int(round((hi - lo) / .7)))
    n = Vector((sgn, 0, 0)) if ax == "x" else Vector((0, sgn, 0))
    mat = "Hielo"
    grid = []
    for k in range(nz + 1):
        z = lo + (hi - lo) * k / nz
        row = []
        for q in range(nu + 1):
            u = u0 + L_ * q / nu
            taper = min(1.0, (u - u0) / .6, (u1 - u) / .6) if L_ > 1.3 else 0.0
            ztaper = 0.35 if k in (0, nz) else 1.0
            p = Vector((c, u, z)) if ax == "x" else Vector((u, c, z))
            d = wall_disp(p.x, p.y, p.z) * taper * ztaper
            row.append(p - n * d)
        grid.append(row)
    for k in range(nz):
        for q in range(nu):
            face("Terreno", mat, [grid[k][q], grid[k][q + 1], grid[k + 1][q + 1], grid[k + 1][q]], n)
    # cornisa de nieve: labio de 0,14 m que asoma sobre el borde (sin colisión)
    a = (Vector((c, u0, hi)) if ax == "x" else Vector((u0, c, hi)))
    b = (Vector((c, u1, hi)) if ax == "x" else Vector((u1, c, hi)))
    o = n * .14
    dz = Vector((0, 0, -.16))
    face("Terreno", "Nieve", [a, b, b + o + dz * .4, a + o + dz * .4], n + Vector((0, 0, 1)))
    face("Terreno", "Nieve", [a + o + dz * .4, b + o + dz * .4, b + dz, a + dz], n)


# ═════════════════════════ piezas ═════════════════════════
def sector_of(e):
    if e["side"] == "C":
        return "Centro"
    z = e["zone"]
    if z.startswith("spawn_"):
        return "Hangar"
    if z.startswith(("glaciar_", "terrazas_", "plaza_norte_")):
        return "Glaciar"
    if z.startswith(("grieta_", "muelle_sur_")):
        return "Grieta"
    if z.startswith(("patio_oeste_", "perforacion_", "centro")):
        return "Patios"
    # fuera / perímetro / visual: por posición
    g = e["geo"]
    cx = (g[0] + g[2]) / 2 if e["kind"] in ("box", "floor") else g[0]
    cy = (g[1] + g[3]) / 2 if e["kind"] in ("box", "floor") else g[1]
    if cy >= 14:
        return "Glaciar"
    if cy < -41:
        return "Grieta"
    if cx < -78 and cy < -30:
        return "Hangar"
    return "Patios"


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


def piece(e):
    k, r, g, z0, z1 = e["kind"], e["role"], e["geo"], e["z0"], e["z1"]
    sec = sector_of(e)
    name = e["name"]
    if r in ("limite",) or (k == "floor" and r in FLOOR_ROLES):
        return
    if r.startswith("neon_"):
        mat = {"neon_cian": "Neon_Cian", "neon_rojo": "Neon_Rojo", "neon_naranja": "Neon_Naranja", "neon_equipo": "Neon_Equipo"}[r]
        box(sec, mat, *g, z0, z1, bottom=True)
        return
    if r == "holo":
        if "GLACIUS" in name:
            box(sec, "Acero", g[0], g[1] - .25, g[2], g[1], z0 - .3, z1 + .3)
            text_mesh(sec, "Neon_Cian", "GLACIUS", Vector(((g[0] + g[2]) / 2, g[1] - .3, z0 + .6)), 0, 3.1)
            box(sec, "Neon_Cian", g[0], g[1] - .32, g[2], g[1] - .26, z0 - .25, z0 - .15)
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
        if metal:  # barandillas laterales
            if d in "NS":
                for xr in (x0 + .05, x1 - .05):
                    beam(sec, "Peligro", (xr, y0 if d == "N" else y1, lo + 1.0), (xr, y1 if d == "N" else y0, hi + 1.0), .07)
            else:
                for yr in (y0 + .05, y1 - .05):
                    beam(sec, "Peligro", (x0 if d == "E" else x1, yr, lo + 1.0), (x1 if d == "E" else x0, yr, hi + 1.0), .07)
        return
    if r == "muro":
        x0, y0, x1, y1 = g
        hangar = "Hangar" in name or "Dintel" in name or "Mampara" in name
        if "HAB-3" in name or "Caseta" in name:
            box(sec, "Panel", x0, y0, x1, y1, z0 + .35, z1, bottom=False)
            box(sec, "Acero", x0 - .02, y0 - .02, x1 + .02, y1 + .02, z0, z0 + .35)
        elif "Dintel" in name:
            box(sec, "Acero", x0, y0, x1, y1, z0, z1, bottom=True)
            box(sec, "Peligro", x0 - .03, y0 - .03, x1 + .03, y1 + .03, z0, z0 + .2, bottom=True)
        else:
            box(sec, "Panel", x0, y0, x1, y1, z0 + .5, z1)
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
        m = "Contenedor%d" % e.get("tint", 0)
        box(sec, m, x0, y0, x1, y1, z0, z1, bottom=z0 > 0.01 and not on_floor(z0))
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
        snow_cap(sec, x0, y0, x1, y1, z1, .12)
        if on_floor(z0):
            drift(sec, x0, y0, x1, y1, z0, "N" if along_x else "W", .8, .22)
        return
    if r == "tanque":
        cx, cy, rr = g
        cyl(sec, "Tanque", cx, cy, rr, z0, z1 - .2, 28, top=False)
        dome(sec, "Tanque", cx, cy, z1 - .2, rr, 28, 5, .12 / max(rr, .1) * 2)
        for zz in (z0 + .3, z0 + (z1 - z0) * .5, z1 - .6):
            cyl(sec, "Acero", cx, cy, rr + .04, zz, zz + .14, 28, top=False)
        cyl(sec, "Peligro", cx, cy, rr + .03, z0 + .9, z0 + 1.15, 28, top=False)
        cyl(sec, "Nieve", cx, cy, rr * .8, z1 - .2 + .24 * rr * .12, z1 - .1 + .24, 20)
        a = RNG.random() * math.tau
        box(sec, "Neon_Cian", cx + (rr + .02) * math.cos(a) - .05, cy + (rr + .02) * math.sin(a) - .05,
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
        text_mesh(sec, "Neon_Cian", "SKADI", Vector((px + .5 * math.cos(a + 1.2), py + .5 * math.sin(a + 1.2), z0 + 2.7)),
                  a + math.pi / 2, .7, .03)
        drift(sec, cx - rr * .7, cy + rr * .6, cx + rr * .7, cy + rr * .95, z0, "N", 1.0, .24)
        return
    if r == "vehiculo":
        cx, cy, w, d, a = g
        u, v = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
        c = Vector((cx, cy, 0))
        for s in (-1, 1):
            p = c + u * s * (w / 2 - .35)
            obox(sec, "Acero", p.x, p.y, .7, d, a, z0, z0 + .9)
        obox(sec, "Peligro", cx, cy, w - 1.0, d - .4, a, z0 + .5, z0 + 1.6)
        p = c + v * (d / 2 - 1.5)
        obox(sec, "Panel", p.x, p.y, w - 1.1, 2.4, a, z0 + 1.6, z1)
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
            box(sec, "Acero", x0, y0, x1, y1, z0, z1)
            snow_cap(sec, x0 + .02, y0 + .05, x0 + .12, y1 - .05, z1, .06)
            cx = (x0 + x1) / 2
            for ya, yb in ((y0 + .3, y0 + .9), (y1 - .3, y1 - .9)):
                beam(sec, "Acero", (cx, ya, z0 - .7), (cx, yb, z0), .14)
            return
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
            for k_ in range(2):
                off = (k_ - .5) * .5
                if along_x:
                    tube(sec, "Tanque", (x0, (y0 + y1) / 2 + off, z0 + .55 + k_ * .1), (x1, (y0 + y1) / 2 + off, z0 + .55 + k_ * .1), .32, 10)
                else:
                    tube(sec, "Tanque", ((x0 + x1) / 2 + off, y0, z0 + .55), ((x0 + x1) / 2 + off, y1, z0 + .55), .32, 10)
            box(sec, "Acero", x0, y0, x1, y1, z0, z0 + .2)
            box(sec, "Nieve", x0 + .1, y0 + .1, x1 - .1, y1 - .1, z1 - .05, z1 + .04)
            return
        if any(t in name for t in ("Literas", "Banco", "Consola", "Bomba")):
            box(sec, "Acero", x0, y0, x1, y1, z0, z1)
            box(sec, "Neon_Cian", x0 + .1, y0 - .02, x1 - .1, y0 + .02, z1 - .3, z1 - .2) if "Consola" in name or "Banco" in name else None
            return
        # barrera tipo jersey de acero con franja de peligro
        box(sec, "Acero", x0, y0, x1, y1, z0, z1 - .15)
        box(sec, "Peligro", x0 + .05, y0 + .05, x1 - .05, y1 - .05, z1 - .15, z1)
        snow_cap(sec, x0 + .1, y0 + .1, x1 - .1, y1 - .1, z1, .06)
        if on_floor(z0):
            drift(sec, x0, y0, x1, y1, z0, "N" if (x1 - x0) > (y1 - y0) else "W", .6, .18)
        return
    if r == "cob_alta":
        x0, y0, x1, y1 = g
        box(sec, "Panel", x0 + .06, y0 + .06, x1 - .06, y1 - .06, z0, z1)
        for zz in (z0, z1 - .12):
            box(sec, "Acero", x0, y0, x1, y1, zz, zz + .12)
        for (xa, ya) in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            box(sec, "Acero", xa - .07 + (.07 if xa == x0 else -.07), ya - .07 + (.07 if ya == y0 else -.07),
                xa + .07 + (.07 if xa == x0 else -.07), ya + .07 + (.07 if ya == y0 else -.07), z0, z1)
        if "Generador" in name:
            box(sec, "Neon_Naranja", x0 + .3, y0 - .03, x1 - .3, y0 + .01, z1 - .6, z1 - .5)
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
            box(sec, "Acero", px - .06, py - .06, px + .06, py + .06, 0, 1.6)
            if t % 4 == 0:
                box(sec, "Neon_Naranja", px - .08, py - .08, px + .08, py + .08, 1.6, 1.72)
        for zz in (.7, 1.35):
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
                box(sec, "Neon_Cian", x - .32, y - .02, x + .32, y + .02, z0 - .35, z0 - .25)
            return
        if "Tuberías" in name:
            for k_, off in enumerate((-.3, .3)):
                tube(sec, "Tanque", (x0, (y0 + y1) / 2 + off, (z0 + z1) / 2), (x1, (y0 + y1) / 2 + off, (z0 + z1) / 2), .3, 10)
            for xx in (x0 + 1, (x0 + x1) / 2, x1 - 1):
                box(sec, "Acero", xx - .12, y0 - .2, xx + .12, y0, 3.5, z1)
            icicles(sec, (x0, y0, 0), (x1, y0, 0), z0, (0, -1, 0), 1.5, .45)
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
    print("sin aspecto:", r, k, name)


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
    if "Depósito" in name:
        box(sec, "Acero", x0, y0, x1, y1, z0, .4)
        for (cx, cy, rr, h) in ((x0 + 3.2, y0 + 3.5, 2.7, 6.5), (x0 + 8.8, y0 + 3.5, 2.7, 6.5), (x1 - 2.6, y0 + 3.6, 2.2, 5.2)):
            cyl(sec, "Tanque", cx, cy, rr, .4, h, 28, top=False)
            dome(sec, "Tanque", cx, cy, h, rr, 28, 5, .25)
            cyl(sec, "Peligro", cx, cy, rr + .02, 1.2, 1.5, 28, top=False)
            cyl(sec, "Nieve", cx, cy, rr * .75, h + .45, h + .62, 20)
        beam(sec, "Acero", (x0 + 3.2, y0 + 6.3, 3.8), (x1 - 2.6, y0 + 6.3, 3.8), .3)
        text_mesh(sec, "Neon_Naranja", "FUEL · GLC", Vector(((x0 + x1) / 2, y1 + .02, 5.4)), math.pi, .9, .03)
        return
    # bloques de la instalación: refinería y laboratorio
    box(sec, "Panel", x0, y0, x1, y1, z0 + .8, z1)
    box(sec, "Acero", x0 - .06, y0 - .06, x1 + .06, y1 + .06, z0, z0 + .8)
    box(sec, "Acero", x0 - .3, y0 - .3, x1 + .3, y1 + .3, z1, z1 + .35)
    box(sec, "Nieve", x0 - .2, y0 - .2, x1 + .2, y1 + .2, z1 + .35, z1 + .55)
    # ventanales iluminados y franjas por fachada (hacia el juego: sur y este de la mitad A)
    for (fx0, fy0, fx1, fy1, nrm) in ((x0, y0, x1, y0, (0, -1, 0)), (x1, y0, x1, y1, (1, 0, 0))):
        Lf = math.hypot(fx1 - fx0, fy1 - fy0)
        nwin = int(Lf / 2.6)
        for zz in [z0 + 2.2 + q * 3.2 for q in range(int((z1 - z0 - 2.5) / 3.2))]:
            for t in range(nwin):
                u0, u1 = (t + .2) / nwin, (t + .8) / nwin
                a = (fx0 + (fx1 - fx0) * u0, fy0 + (fy1 - fy0) * u0)
                b = (fx0 + (fx1 - fx0) * u1, fy0 + (fy1 - fy0) * u1)
                o = Vector(nrm) * .02
                m = "Ventana" if RNG.random() < .35 else "Vidrio"
                face(sec, m, [(a[0] + o.x, a[1] + o.y, zz), (b[0] + o.x, b[1] + o.y, zz), (b[0] + o.x, b[1] + o.y, zz + 1.3),
                              (a[0] + o.x, a[1] + o.y, zz + 1.3)], nrm)
        o = Vector(nrm) * .03
        face(sec, "Neon_Cian" if "Lab" in name else "Neon_Naranja",
             [(fx0 + o.x, fy0 + o.y, z0 + 1.0), (fx1 + o.x, fy1 + o.y, z0 + 1.0), (fx1 + o.x, fy1 + o.y, z0 + 1.12), (fx0 + o.x, fy0 + o.y, z0 + 1.12)], nrm)
    icicles(sec, (x0 - .3, y0 - .3, 0), (x1 + .3, y0 - .3, 0), z1, (0, -1, 0), 1.4, .7)
    icicles(sec, (x1 + .3, y0 - .3, 0), (x1 + .3, y1 + .3, 0), z1, (1, 0, 0), 1.4, .7)
    if "Refinería" in name:
        for (cx, cy, rr, h) in ((x0 + 4, y1 - 4, 1.6, 26), (x0 + 9, y1 - 5, 1.2, 22), (x0 + 15, y1 - 3.5, 2.4, 17)):
            cyl(sec, "Acero", cx, cy, rr, z1, h, 20, r1=rr * .85)
            cyl(sec, "Peligro", cx, cy, rr * .9, h - 2.2, h - 1.6, 20, top=False)
            box(sec, "Neon_Rojo", cx - .2, cy - .2, cx + .2, cy + .2, h, h + .35)
        for t in range(3):
            tube(sec, "Tanque", (x1 + .2, y0 + 3 + t * 4, 7 + t), (x1 + .2, y0 + 3 + t * 4, z1 + 3), .35, 10)
        box(sec, "Acero", x1 - 6, y0 + 1, x1 - 1, y0 + 6, z1 + .35, z1 + 2.2)
    else:
        for t in range(3):
            cyl(sec, "Acero", x0 + 2 + t * 4, (y0 + y1) / 2, .5, z1 + .35, z1 + 1.1, 10)
        cyl(sec, "Acero", x1 - 2, y1 - 1.5, .06, z1 + .35, z1 + 5, 6)
        box(sec, "Neon_Rojo", x1 - 2.1, y1 - 1.6, x1 - 1.9, y1 - 1.4, z1 + 5, z1 + 5.25)


# ═════════════════════════ detalles sueltos (sin colisión) ═════════════════════════
def scatter(H):
    """Montoncitos de nieve, esquirlas de hielo en la grieta y marcas de pisadas de vehículos: todo < 0,3 m."""
    solids = [e for e in L.EL if e["collide"] and e["side"] in ("A", "C") and e["kind"] in ("box", "cyl", "obox")
              and e["role"] not in ("limite",)]

    def free(x, y, h):
        for e in solids:
            g = e["geo"]
            if e["z1"] < h + .05 or e["z0"] > h + 2:
                continue
            if e["kind"] == "box" and g[0] - .8 <= x <= g[2] + .8 and g[1] - .8 <= y <= g[3] + .8:
                return False
            if e["kind"] == "cyl" and math.hypot(x - g[0], y - g[1]) < g[2] + .8:
                return False
            if e["kind"] == "obox" and math.hypot(x - g[0], y - g[1]) < max(g[2], g[3]) / 2 + .8:
                return False
        return True
    n = 0
    tries = 0
    while n < 170 and tries < 4000:
        tries += 1
        x, y = RNG.uniform(-94, -.5), RNG.uniform(-58, 58)
        i, j = int((x - X0) / RES), int((y - Y0) / RES)
        h = H[i][j]
        if h is None or h < -1 or (-95 <= x <= -78 and -51 <= y <= -30) or math.hypot(x, y) < 11:
            continue
        if not free(x, y, h):
            continue
        sec = "Glaciar" if y >= 14 else ("Grieta" if y < -41 else "Patios")
        lump(sec, "Nieve", x, y, h, RNG.uniform(.18, .45), RNG.uniform(.06, .14))
        n += 1
    # esquirlas de hielo al pie de las paredes de la grieta
    for (x0, y0, x1, y1) in L.CREVASSE:
        for _ in range(int((x1 - x0 + y1 - y0) / 2.5)):
            side = RNG.choice("NSEW")
            if side in "NS":
                x, y = RNG.uniform(x0 + .5, x1 - .5), (y1 - .35 if side == "N" else y0 + .35)
            else:
                x, y = (x1 - .35 if side == "E" else x0 + .35), RNG.uniform(y0 + .5, y1 - .5)
            i, j = int((x - X0) / RES), int((y - Y0) / RES)
            if H[i][j] is None or H[i][j] > -2.9:
                continue
            crystal("Grieta", "Hielo", x, y, -3.0, RNG.uniform(.08, .18), RNG.uniform(.15, .3), (0, 0), 5, RNG.random())
    # rodadas de la oruga en el patio oeste (franjas de nieve pisada, 1 cm)
    for t in range(14):
        y = -30 + t * 2.6
        for xo in (-71.2, -68.8):
            box("Patios", "HieloOscuro", xo - .3 + .05 * math.sin(t), y, xo + .3 + .05 * math.sin(t), y + 2.4, 0, .012)


# ═════════════════════════ fondo polar (8 cuñas, hasta 600 m) ═════════════════════════
EXTENT = 560.0   # 2000 studs: cada cuña cabe en una MeshPart (lado < 2048)


def edge_height(H, x, y):
    x = max(-94.75, min(94.75, x))
    y = max(-58.75, min(58.75, y))
    i, j = int((x - X0) / RES), int((y - Y0) / RES)
    return H[i][j] if H[i][j] is not None else 0.0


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
    ridges = 6 * max(0, noise.noise(Vector((x * .03, y * .03, 7.7)))) * min(1, max(0, (r - 70) / 40))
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
                    r = r0 + .2 + (EXTENT - r0) * (t ** 1.9)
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
    m.diffuse_color = srgb(col)
    return m


def uv_box(me):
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
            uv.data[li].uv = (u / 4.0, v / 4.0)


def realize():
    made = []
    coll = {}
    for sec in list(SECTORS) + ["Fondo_%d" % w for w in range(8)]:
        c = bpy.data.collections.new("FZ_" + sec)
        bpy.context.scene.collection.children.link(c)
        coll[sec] = c
    counters = {}
    for (sec, mat), lst in sorted(BUCKETS.items()):
        base = sec.split("_")[0]
        code = SECTORS[base]
        for a in lst:
            if not a.f:
                continue
            if base == "Fondo":   # triángulo escondido bajo el mapa: acerca el centro de la caja al juego (LOD)
                i = len(a.v)
                a.v += [(-1, -1, -30), (1, -1, -30), (0, 1, -30)]
                a.f.append((i, i + 1, i + 2))
                a.smooth.append(False)
            counters[code] = counters.get(code, 0) + 1
            nm = "FZ__%s__%s%d" % (mat, code, counters[code])
            me = bpy.data.meshes.new(nm)
            me.from_pydata(a.v, [], a.f)
            me.validate()
            for p, s in zip(me.polygons, a.smooth):
                p.use_smooth = s
            uv_box(me)
            me.materials.append(make_mat(mat))
            ob = bpy.data.objects.new(nm, me)
            coll[sec].objects.link(ob)
            made.append((ob, base, mat, sum(len(f) - 2 for f in a.f)))
    return made, coll


def mirror_preview(coll):
    """Copia girada 180° (equipo B) solo para la vista en Blender; no se exporta."""
    c = bpy.data.collections.new("FZ_MitadB_vista")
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
        if not mine:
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
            objects.append(dict(name=nm, file="FZ_" + sec, material=mat, tris=tris))
            ob["_orig"] = nm
        for nm, p in (("0", (0, 0, 0)), ("X", (30, 0, 0)), ("N", (0, 30, 0))):
            me = bpy.data.meshes.new("FZ_Ancla_" + nm)
            h = .15
            me.from_pydata([(x, y, z) for x in (-h, h) for y in (-h, h) for z in (-h, h)], [],
                           [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
            a = bpy.data.objects.new("FZ_Ancla_%s_%s" % (nm, sec), me)
            a.location = p
            tmp.objects.link(a)
            temps.append(a)
        bpy.ops.object.select_all(action="DESELECT")
        for t in temps:
            t.select_set(True)
        bpy.context.view_layer.objects.active = temps[0]
        path = os.path.join(OUT_RBX, "FZ_%s.glb" % sec)
        bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_materials="EXPORT",
                                  export_apply=False, export_yup=True, export_normals=True, export_texcoords=True)
        report["FZ_" + sec] = dict(meshes=len(mine), tris=sum(m[3] for m in mine), max_tris=max(m[3] for m in mine),
                                   mb=round(os.path.getsize(path) / 1e6, 2))
        for t in temps:
            me = t.data
            bpy.data.objects.remove(t, do_unlink=True)
            bpy.data.meshes.remove(me)
        for ob, *_ in mine:
            ob.name = ob["_orig"]
            del ob["_orig"]
    bpy.data.collections.remove(tmp)
    man = dict(map="FROST//ZERO", studs_per_metre=S, symmetry="point (rotate 180° about Y in Roblox) for " + ", ".join(MIRRORED),
               files=report, objects=objects, materials={k: dict(color="#" + v[0], neon=k in NEON) for k, v in MATS.items()})
    with open(os.path.join(OUT_RBX, "FZ_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(man, f, ensure_ascii=False, indent=1)
    print("EXPORT", json.dumps(report))


# ═════════════════════════ render de revisión ═════════════════════════
RES_R = (2560, 1317)
LABELS = [
    ((-86.5, -40.5, 7.5), "HANGAR ALFA", "A"), ((86.5, 40.5, 7.5), "HANGAR BRAVO", "B"),
    ((-54, -24, 11), "RADOMO SKADI", ""), ((54, 24, 11), "RADOMO SKADI", ""),
    ((-35, -12, 6.8), "HAB-3", ""), ((35, 12, 6.8), "HAB-3", ""),
    ((-60, 30, 5), "GLACIAR +3,5", ""), ((60, -30, 5), "GLACIAR +3,5", ""),
    ((-25, 40, 3.5), "TERRAZAS +1,75", ""), ((25, -40, 3.5), "TERRAZAS +1,75", ""),
    ((-48, -48.5, -1), "GRIETA −3", ""), ((48, 48.5, -1), "GRIETA −3", ""),
    ((-29, -42.5, .6), "PUENTE DE HIELO", ""), ((29, 42.5, .6), "PUENTE DE HIELO", ""),
    ((0, 0, 16.5), "TORRE DE PERFORACIÓN", "P"), ((0, -6, 1.5), "PUNTO · TALADRO ZERO", "P"),
    ((-83, 50, 15), "REFINERÍA CRIO-1", ""), ((83, -50, 15), "REFINERÍA CRIO-1", ""),
    ((-39, 16.5, 10), "LABORATORIO", ""), ((39, -16.5, 10), "LABORATORIO", ""),
    ((-45, 3.6, 6.8), "OLEODUCTO ELEVADO", ""), ((45, -3.6, 6.8), "OLEODUCTO ELEVADO", ""),
    ((-24, 20.5, 10.8), "SERAC", ""), ((-10, -20, 0.3), "SALIDA DE LA GRIETA", ""),
    ((0, -53, 30), "ANTENA ZERO-7", ""), ((-70, -14, 3), "ORUGA DE NIEVE", ""),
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
    shots = (("aerea", (-170, -150, 105), (8, 6, -6), 31),
             ("centro", (-20.5, 31, 3.55), (0, 0, 3.2), 22),
             ("grieta", (-21.6, -41.6, -1.25), (-47, -48.5, -2.3), 20),
             ("oleoducto", (-66, -1.5, 1.7), (-44, 4.2, 4.4), 22))
    only = ARGS[ARGS.index("--shot") + 1] if "--shot" in ARGS else None
    for name, loc, tgt, lens in shots:
        if (only and name != only) or (not only and name == "oleoducto"):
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
    H = heightfield()
    build_terrain(H)
    for e in L.EL:
        if e["side"] in ("A", "C"):
            piece(e)
    scatter(H)
    build_backdrop(H)
    made, coll = realize()
    tot = {}
    for _, sec, _, t in made:
        tot[sec] = tot.get(sec, 0) + t
    print("TRIS", tot, "max", max(m[3] for m in made), "mallas", len(made))
    if DO_EXPORT:
        export(made)
    mirror_preview(coll)
    if DO_RENDER:
        render_all()
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND, compress=True)
    print("HQ OK")


main()
