# Plaza Desvelo · NÁCAR-9 — builds the whole map from Bocetos/04_Geometria_metrica.json.
# 1 Blender unit = 1 m. Origin at the SW corner, +X east, +Y north, +Z up.
# Run inside Blender: exec(open(r"...\build_plaza.py", encoding="utf-8").read())
# It wipes the scene and rebuilds everything (deterministic seed).

import bpy, json, math, random, os, sys
from mathutils import Vector
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "scripts"))
import mapgeo as MG   # perfiles comunes a los mapas (ESTANDARES_MAPAS §5)

ROOT = os.path.dirname(os.path.abspath(__file__))   # assets-source/maps/PlazaDesvelo
G = json.load(open(os.path.join(ROOT, "Bocetos", "04_Geometria_metrica.json"), encoding="utf-8"))
RNG = random.Random(2059)
W, H = G["footprint_m"]
WALL_H, WALL_T = G["wall_height"], G["wall_thickness"]
FLOOR_H = 3.2
Z = Vector((0, 0, 1))
FONT_MAIN = r"C:\Windows\Fonts\bahnschrift.ttf"
FONT_SCRIPT = r"C:\Windows\Fonts\segoesc.ttf"

# ------------------------------------------------------------------ reset
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for c in list(bpy.data.collections):
    bpy.data.collections.remove(c)
for coll in (bpy.data.collections, bpy.data.meshes, bpy.data.materials, bpy.data.curves,
             bpy.data.lights, bpy.data.cameras, bpy.data.images):
    for d in list(coll):
        if getattr(d, "users", 0) == 0 or coll is bpy.data.collections:
            try:
                coll.remove(d)
            except Exception:
                pass

scene = bpy.context.scene
COLL = {}
for name in ("Plantilla", "Colisiones", "Juego", "Suelo", "Fachadas", "Anuncios",
             "Props", "Vida", "Fondo", "Iluminacion", "Camaras"):
    c = bpy.data.collections.new(name)
    scene.collection.children.link(c)
    COLL[name] = c

# ------------------------------------------------------------------ materials
def lin(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)

MATS = {}

def mat(name, color="#000000", rough=0.6, metal=0.0, emit=None, strength=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*lin(color), 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*lin(emit), 1)
        b.inputs["Emission Strength"].default_value = strength
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        try:
            m.surface_render_method = "BLENDED"
        except Exception:
            pass
    m.diffuse_color = (*lin(emit or color), alpha)
    MATS[name] = m
    return m

def make_materials():
    mat("Muro", "#3b3e48", 0.8)
    mat("Muro_Azulejo", "#233a5c", 0.3)
    mat("Muro_Crema", "#8c7c66", 0.7)
    mat("Muro_Cine", "#1c4a4a", 0.35)
    mat("Muro_Hotel", "#4e2330", 0.45)
    mat("Masa", "#45474f", 0.85)
    mat("Masa_Clara", "#7a7064", 0.85)
    mat("Masa_Rojiza", "#6a4744", 0.85)
    mat("Masa_Azul", "#3e4a62", 0.85)
    mat("Cornisa", "#17181e", 0.6)
    mat("Tejado", "#2a2c34", 0.9)
    mat("Suelo_Plaza", "#4d515c", 0.18)
    mat("Suelo_Prisma", "#55384a", 0.18)
    mat("Suelo_Pasaje", "#3b3a5a", 0.18)
    mat("Suelo_Paseo", "#2b384a", 0.2)
    mat("Suelo_Vestibulo", "#363a44", 0.22)
    mat("Suelo_Hotel", "#5a3122", 0.35)
    mat("Suelo_Cine", "#1b4650", 0.25)
    mat("Cobertura", "#59636a", 0.7)
    mat("Marco", "#15161c", 0.45, 0.6)
    mat("Vidrio_Oscuro", "#0a0e16", 0.08, 0.4)
    mat("Luz_Calida", "#000000", emit="#ff9a45", strength=1.6)
    mat("Luz_Tenue", "#000000", emit="#ff8a40", strength=0.6)
    mat("Luz_Fria", "#000000", emit="#bfe2ff", strength=1.4)
    mat("Luz_TV", "#000000", emit="#4f7dff", strength=2.5)
    mat("Persiana", "#5d616b", 0.55, 0.5)
    mat("Cortina_Roja", "#7a1426", 0.8, emit="#ff3048", strength=0.35)
    mat("Cortina_Ambar", "#8a5a1a", 0.8, emit="#ffa040", strength=0.45)
    mat("Cortina_Verde", "#1f4a36", 0.8, emit="#40ffa0", strength=0.15)
    mat("Barandilla", "#101115", 0.4, 0.8)
    for i, c in enumerate(("#d8d4cc", "#b03040", "#2d4f8a", "#c9a23a", "#6a2d7a")):
        mat("Ropa_%d" % i, c, 0.9)
    mat("Planta", "#2a6a30", 0.8)
    mat("Maceta", "#6a3a26", 0.8)
    mat("Neon_Magenta", "#000000", emit="#ff2bd0", strength=9)
    mat("Neon_Ambar", "#000000", emit="#ffa628", strength=9)
    mat("Neon_Cian", "#000000", emit="#2bf0ff", strength=9)
    mat("Neon_Violeta", "#000000", emit="#9a4bff", strength=9)
    mat("Neon_Rojo", "#000000", emit="#ff2436", strength=9)
    mat("Neon_Coral", "#000000", emit="#ff6f5e", strength=9)
    mat("Neon_Blanco", "#000000", emit="#fff4e0", strength=6)
    mat("LED_Cobalto", "#000000", emit="#1c36d8", strength=4)
    mat("LED_Anuncio", "#000000", emit="#b02cff", strength=3.5)
    mat("LED_Desalojo", "#000000", emit="#ff4a18", strength=3.5)
    mat("Letrero_Base", "#111217", 0.4, 0.5)
    mat("Toldo_Rojo", "#7e1a22", 0.75)
    mat("Toldo_Magenta", "#6e1250", 0.75)
    mat("Cartel_Papel", "#000000", emit="#f1e3c2", strength=1.4)
    mat("Cartel_A", "#000000", emit="#d84a7a", strength=2.2)
    mat("Cartel_B", "#000000", emit="#4a5ad8", strength=2.2)
    mat("Cartel_C", "#000000", emit="#e8933a", strength=2.2)
    mat("Tinta", "#1a1010", 0.6)
    mat("Tinta_Roja", "#a01010", 0.6)
    mat("Riel", "#aeb3bb", 0.22, 1.0)
    mat("Franja", "#d9d8d0", 0.45)
    mat("Arco_Ambar", "#000000", emit="#ffad1f", strength=12)
    mat("Mosaico_Coral", "#d9694f", 0.25)
    mat("Mosaico_Marino", "#1b2756", 0.25)
    mat("Mosaico_Turquesa", "#23807f", 0.25)
    mat("Mosaico_Crema", "#e3d3b0", 0.25)
    mat("Madera", "#5a3520", 0.45)
    mat("Laton", "#c9a14a", 0.28, 1.0)
    mat("Terciopelo", "#6b1022", 0.85)
    mat("Marmol", "#cfc7b8", 0.2)
    mat("Silueta", "#0b0b0f", 0.8)
    # spawn rings in the game's team colours (MatchConfig.Teams: A cyan west, B magenta east)
    mat("Equipo_O", "#000000", emit="#00c8ff", strength=5)
    mat("Equipo_E", "#000000", emit="#ff3caa", strength=5)
    mat("Volumen_Captura", "#ffd060", 0.5, alpha=0.15)
    mat("Colision_Gris", "#6a6f78", 0.8)
    mat("Maquina", "#3a3d44", 0.6, 0.4)
    # --- refinement pass materials
    mat("Junta", "#141418", 0.6)
    mat("Fondo_Base", "#3a4152", 0.8)
    mat("Muro_Azulejo_B", "#d8cdb4", 0.3)
    mat("Muro_Cine_B", "#2b6a66", 0.35)
    mat("Muro_Crema_B", "#7a6a56", 0.7)
    mat("Mosaico_Coral_B", "#b85540", 0.25)
    mat("Mosaico_Marino_B", "#2b3a78", 0.25)
    mat("Charco", "#05060a", 0.02, 0.2)
    for nm in ("Suelo_Plaza", "Suelo_Prisma", "Suelo_Pasaje", "Suelo_Paseo", "Suelo_Vestibulo", "Suelo_Hotel",
               "Suelo_Cine"):
        src = MATS[nm]
        b = next(n for n in src.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        col = b.inputs["Base Color"].default_value
        for suf, f, rough in (("_A", 1.25, 0.16), ("_B", 1.05, 0.3), ("_C", 1.5, 0.22)):
            m2 = bpy.data.materials.new(nm + suf)
            m2.use_nodes = True
            b2 = next(n for n in m2.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            b2.inputs["Base Color"].default_value = (col[0] * f, col[1] * f, col[2] * f, 1)
            b2.inputs["Roughness"].default_value = rough
            m2.diffuse_color = (col[0] * f, col[1] * f, col[2] * f, 1)
            MATS[nm + suf] = m2
        b.inputs["Base Color"].default_value = (col[0] * 0.45, col[1] * 0.45, col[2] * 0.45, 1)
    mat("Vidrio", "#203040", 0.04, 0.0, alpha=0.1)
    mat("Interior_Pared", "#c9b8a0", 0.8, emit="#ffd2a0", strength=0.35)
    mat("Interior_Pared_Fria", "#9fb4c8", 0.7, emit="#d8ecff", strength=0.35)
    mat("Interior_Pared_Clara", "#e8eef2", 0.6, emit="#f4fbff", strength=0.35)
    mat("Neon_Verde", "#000000", emit="#38ff7a", strength=8)
    mat("Interior_Pared_Violeta", "#3a1a4e", 0.7, emit="#a040ff", strength=0.18)
    mat("Interior_Suelo", "#5a4a3c", 0.4, emit="#ffb070", strength=0.12)
    mat("Interior_Techo", "#2a2622", 0.9)
    mat("Lampara_Techo", "#000000", emit="#fff0d8", strength=6)
    mat("Acero", "#7a7f88", 0.35, 0.9)
    mat("Oxido", "#5a3a2a", 0.85, 0.3)
    mat("Ladrillo", "#5e3428", 0.85)
    mat("Hormigon", "#62636a", 0.9)
    mat("Cable", "#08080a", 0.6)
    mat("Farol_Rojo", "#000000", emit="#ff3a2a", strength=5)
    mat("Bombilla", "#000000", emit="#ffd08a", strength=8)
    mat("Hoja", "#1f5a26", 0.8)
    mat("Hoja_B", "#2f7a32", 0.8)
    mat("Tronco", "#3a2618", 0.9)
    mat("Ventana_Fondo_On", "#000000", emit="#ffb060", strength=2.2)
    mat("Ventana_Fondo_Fria", "#000000", emit="#9fc8ff", strength=1.8)
    mat("Baliza", "#000000", emit="#ff1020", strength=12)
    mat("Pantalla_Arcade", "#000000", emit="#4dffb0", strength=4)
    mat("Piel", "#8a5a40", 0.7)
    mat("Ropa_Oscura", "#202230", 0.8)
    # Distant towers: procedural lit windows (Blender only; bake for Roblox).
    m = mat("Fondo_Torre", "#11141c", 0.7)
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    add = nt.nodes.new("ShaderNodeMath")
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    brick = nt.nodes.new("ShaderNodeTexBrick")
    nt.links.new(geo.outputs["Position"], sep.inputs[0])
    nt.links.new(sep.outputs[0], add.inputs[0])
    nt.links.new(sep.outputs[1], add.inputs[1])
    nt.links.new(add.outputs[0], comb.inputs[0])
    nt.links.new(sep.outputs[2], comb.inputs[1])
    nt.links.new(comb.outputs[0], brick.inputs["Vector"])
    brick.inputs["Scale"].default_value = 1.0
    brick.inputs["Mortar Size"].default_value = 0.55
    brick.inputs["Brick Width"].default_value = 2.2
    brick.inputs["Row Height"].default_value = 3.2
    brick.inputs["Color1"].default_value = (*lin("#ffb060"), 1)
    brick.inputs["Color2"].default_value = (0.0, 0.0, 0.0, 1)
    brick.inputs["Mortar"].default_value = (0, 0, 0, 1)
    brick.inputs["Bias"].default_value = -0.45
    brick.offset = 0.0
    # only on vertical faces
    sepn = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Normal"], sepn.inputs[0])
    absn = nt.nodes.new("ShaderNodeMath")
    absn.operation = "ABSOLUTE"
    nt.links.new(sepn.outputs[2], absn.inputs[0])
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = "LESS_THAN"
    inv.inputs[1].default_value = 0.5
    nt.links.new(absn.outputs[0], inv.inputs[0])
    mix = nt.nodes.new("ShaderNodeVectorMath")
    mix.operation = "SCALE"
    nt.links.new(brick.outputs["Color"], mix.inputs[0])
    nt.links.new(inv.outputs[0], mix.inputs["Scale"])
    nt.links.new(mix.outputs[0], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = 2.0

make_materials()

# ------------------------------------------------------------------ mesh accumulator
class Acc:
    def __init__(self):
        self.v, self.f, self.m = [], [], []

    def poly(self, pts, mn):
        i = len(self.v)
        self.v += [Vector(p) for p in pts]
        self.f.append(tuple(range(i, i + len(pts))))
        self.m.append(mn)

    def obox(self, c, ax, ay, az, hx, hy, hz, mn):
        i = len(self.v)
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    self.v.append(c + ax * (sx * hx) + ay * (sy * hy) + az * (sz * hz))
        for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
            self.f.append(tuple(i + k for k in f))
            self.m.append(mn)

    def abox(self, x0, y0, z0, x1, y1, z1, mn):
        self.obox(Vector(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)), Vector((1, 0, 0)), Vector((0, 1, 0)), Z,
                  (x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2, mn)

    def disc(self, c, r0, r1, a0, a1, z, mn, seg=48):
        # flat ring sector (r0 = 0 -> pie), facing +Z
        n = max(2, int(seg * (a1 - a0) / (2 * math.pi)))
        for k in range(n):
            u0 = a0 + (a1 - a0) * k / n
            u1 = a0 + (a1 - a0) * (k + 1) / n
            p = lambda r, u: (c[0] + r * math.cos(u), c[1] + r * math.sin(u), z)
            if r0 <= 0:
                self.poly([(c[0], c[1], z), p(r1, u0), p(r1, u1)], mn)
            else:
                self.poly([p(r0, u0), p(r1, u0), p(r1, u1), p(r0, u1)], mn)

    def cyl(self, base, r, h, mn, seg=12, cap=True, axis=None):
        """Cylinder standing on `base` along `axis` (default +Z)."""
        ax = axis or Z
        u = ax.orthogonal().normalized()
        v = ax.cross(u)
        ring0, ring1 = [], []
        for k in range(seg):
            a = 2 * math.pi * k / seg
            o = u * (math.cos(a) * r) + v * (math.sin(a) * r)
            ring0.append(base + o)
            ring1.append(base + o + ax * h)
        for k in range(seg):
            k1 = (k + 1) % seg
            self.poly([ring0[k], ring0[k1], ring1[k1], ring1[k]], mn)
        if cap:
            self.poly(ring1, mn)
            self.poly(ring0[::-1], mn)

    def sphere(self, c, r, mn, seg=10, rings=6, sz=1.0):
        pts = []
        for i in range(1, rings):
            th = math.pi * i / rings
            pts.append([c + Vector((math.sin(th) * math.cos(2 * math.pi * k / seg) * r,
                                    math.sin(th) * math.sin(2 * math.pi * k / seg) * r,
                                    math.cos(th) * r * sz)) for k in range(seg)])
        top, bot = c + Vector((0, 0, r * sz)), c - Vector((0, 0, r * sz))
        for k in range(seg):
            k1 = (k + 1) % seg
            self.poly([top, pts[0][k], pts[0][k1]], mn)
            self.poly([bot, pts[-1][k1], pts[-1][k]], mn)
            for i in range(rings - 2):
                self.poly([pts[i][k], pts[i + 1][k], pts[i + 1][k1], pts[i][k1]], mn)

    def mesh(self, vm, mn):
        """Adds a mapgeo mesh (verts, faces) in metres."""
        verts, faces = vm
        for f in faces:
            self.poly([verts[i] for i in f], mn)

    def tris(self):
        return sum(len(f) - 2 for f in self.f)


TRI_LIMIT = 20000          # Roblox MeshPart triangle limit
TILE = 24.0                # metres per export tile
BUILT = []                 # (object name, triangles) for the budget report

def _make_obj(name, coll, verts, faces, mats, props):
    vmap = {}
    nv, nf = [], []
    for f in faces:
        nf.append(tuple(vmap.setdefault(i, (len(nv), nv.append(tuple(verts[i])))[0]) for i in f))
    me = bpy.data.meshes.new(name)
    me.from_pydata(nv, [], nf)
    names = sorted(set(mats))
    for nm in names:
        me.materials.append(MATS[nm])
    idx = {n: i for i, n in enumerate(names)}
    me.polygons.foreach_set("material_index", [idx[x] for x in mats])
    me.update()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    for k, v in (props or {}).items():
        ob[k] = v
    BUILT.append((name, sum(len(f) - 2 for f in nf)))
    return ob

def build(acc, name, coll, props=None, split=True):
    """Builds the accumulated geometry; big meshes are cut into spatial tiles so that
    no object goes over TRI_LIMIT triangles (each becomes one Roblox MeshPart)."""
    if not acc.f:
        return None
    if not split or acc.tris() <= TRI_LIMIT:
        return _make_obj(name, coll, acc.v, acc.f, acc.m, props)
    groups = {}
    for fi, f in enumerate(acc.f):
        c = sum((acc.v[i] for i in f), Vector()) / len(f)
        groups.setdefault((int(c.x // TILE), int(c.y // TILE)), []).append(fi)
    first = None
    for (tx, ty), fis in sorted(groups.items()):
        chunk, tri = [], 0
        part = 0
        for fi in fis + [None]:
            if fi is not None:
                t = len(acc.f[fi]) - 2
                if tri + t <= TRI_LIMIT - 500:
                    chunk.append(fi)
                    tri += t
                    continue
            if chunk:
                ob = _make_obj("%s_%d_%d%s" % (name, tx, ty, "" if part == 0 else "_%d" % part), coll, acc.v,
                               [acc.f[i] for i in chunk], [acc.m[i] for i in chunk], props)
                first = first or ob
                part += 1
            chunk = [fi] if fi is not None else []
            tri = (len(acc.f[fi]) - 2) if fi is not None else 0
    return first

# ------------------------------------------------------------------ text
FONTS = {}

def font(path):
    if path not in FONTS:
        FONTS[path] = bpy.data.fonts.load(path) if os.path.exists(path) else None
    return FONTS[path]

# Player-facing lettering is English (2026-11-22). The layout still runs on the Spanish names
# (SHOPS, RNG choices, blade heights), so the map's geometry is unchanged; only the letters differ.
# Invented proper names stay: Desvelo, Lumen, Prisma, Arcadia, Nácar-9, Nácar Óptima.
EN = {
    # shops (door signs, marquee names)
    "FIDEOS NOCTURNOS": "NIGHT NOODLES", "ELECTRÓNICA": "ELECTRONICS", "RAMEN NÁCAR-9": "NÁCAR-9 RAMEN",
    "REPARACIÓN TOUCHPHONE": "TOUCHPHONE REPAIR", "LIBROS · CÓMICS": "BOOKS · COMICS", "TALLARINES": "NOODLE BAR",
    "CINE DESVELO": "CINEMA DESVELO", "TAQUILLA": "TICKETS", "VINILOS": "VINYL", "PALOMITAS": "POPCORN",
    "ESTRENOS": "PREMIERES", "CLÍNICA BARRIAL": "COMMUNITY CLINIC", "FIDEOS DEL CENTRO": "DOWNTOWN NOODLES",
    "CÓCTELES": "COCKTAILS", "ÓPTICA": "OPTICIAN", "LAVANDERÍA": "LAUNDROMAT", "FARMACIA": "PHARMACY",
    "DPTOS EN RENTA": "APTS FOR RENT", "CONSULTORIO": "DOCTOR'S OFFICE", "FIDEOS 24 H": "24H NOODLES",
    "LIBROS": "BOOKS", "TINTORERÍA": "DRY CLEANERS",
    # single words (projecting flags, blade signs, tower boards)
    "FIDEOS": "NOODLES", "MÓVILES": "PHONES", "CINE": "CINEMA", "CLÍNICA": "CLINIC", "REPARACIÓN": "REPAIR",
    "DPTOS": "RENT", "INSOMNIO": "INSOMNIA",
    # cinema marquee titles
    "HOY 21:00 · BARRIO SIN SUEÑO": "TONIGHT 9 PM · SLEEPLESS BLOCK", "EL GATO DEL NOVENO": "THE NINTH-FLOOR CAT",
    "LA ÓRBITA DE ELISA": "ELISA'S ORBIT", "ESTRENO · DESVELO": "PREMIERE · DESVELO",
    "CICLO CINE INSÓLITO": "CULT CINEMA SEASON",
    # operator ad and eviction notices
    "AVISO DE\nDESALOJO": "EVICTION\nNOTICE", "VIVE DESPIERTO": "STAY AWAKE",
    "NÁCAR-9 NUNCA DUERME": "NÁCAR-9 NEVER SLEEPS", "AVISO DE DESALOJO": "EVICTION NOTICE",
    "UNIDAD 38 · PLAZO 30 DÍAS": "UNIT 38 · 30 DAYS TO VACATE",
    # refuges
    "HOTEL INSOMNIO": "HOTEL INSOMNIA", "CINE LUMEN": "CINEMA LUMEN",
}
# Tiny projecting flags (0.48 m wide) take one short word.
EN_FLAG = {"CONSULTORIO": "DOCTOR", "TINTORERÍA": "CLEANERS", "LAVANDERÍA": "LAUNDRY", "TALLARINES": "NOODLES"}


def english(body, name=None):
    flat = body.replace("\n", "")
    if "\n" in body and all(len(line) == 1 for line in body.split("\n")):   # vertical blade lettering
        return "\n".join(EN.get(flat, flat))
    if name and name.startswith("Banderin_") and body in EN_FLAG:
        return EN_FLAG[body]
    return EN.get(body, body)


def text(body, loc, facing, size, mn, coll, maxw=None, extrude=0.02, fontpath=FONT_MAIN, name=None):
    """Upright text whose front faces the horizontal direction `facing`, centred on loc."""
    source = body
    body = english(body, name)
    if not maxw and body != source:
        # no width given: keep within the footprint of the original lettering (only ever shrinks)
        sl, bl = source.split("\n"), body.split("\n")
        size *= min(1.0, max(len(l) for l in sl) / max(1, max(len(l) for l in bl)), len(sl) / max(1, len(bl)))
    if maxw:
        lines = body.split("\n")
        longest = max(len(l) for l in lines)
        size = min(size, maxw / max(1, 0.62 * longest))
    cu = bpy.data.curves.new("T_" + (name or body[:16]), "FONT")
    cu.body = body
    f = font(fontpath)
    if f:
        cu.font = f
    cu.size = size
    cu.extrude = extrude if size >= 0.6 else 0.0   # small lettering stays flat (saves ~2/3 of its triangles)
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.resolution_u = 3 if size >= 0.6 else 2
    ob = bpy.data.objects.new("Txt_" + (name or body.replace("\n", "")[:18]), cu)
    ob.data.materials.append(MATS[mn])
    ob.location = loc
    ob.rotation_euler = (math.pi / 2, 0, math.atan2(facing.x, -facing.y))
    coll.objects.link(ob)
    return ob

# Furniture that needs collision in the game (x0, y0, x1, y1, height; metres) and the plan
# rectangle of every shop interior. Written to qa_collision_extra.json / qa_rooms.json at the end;
# export_roblox.py turns the first into invisible collision boxes.
COLLIDE = []
ROOMS = []

# ------------------------------------------------------------------ walkable grid (1 m)
PRIO = ["Cruce del tranvía", "Hotel Insomnio", "Cine Lumen", "Calle Prisma", "Pasaje del Cine",
        "Paseos de acceso", "Vestíbulos en recodo"]
walk = [[False] * H for _ in range(W)]
zone = [[None] * H for _ in range(W)]
for zn in reversed(PRIO):
    for r in G["zones"][zn]:
        for i in range(r[0], r[2]):
            for j in range(r[1], r[3]):
                walk[i][j] = True
                zone[i][j] = zn

def is_walk(i, j):
    return 0 <= i < W and 0 <= j < H and walk[i][j]

def greedy(grid_w, grid_h, key):
    """Merges cells with equal non-None key into rectangles: (i0, j0, i1, j1, key)."""
    used = [[False] * grid_h for _ in range(grid_w)]
    out = []
    for i in range(grid_w):
        for j in range(grid_h):
            k = key(i, j)
            if used[i][j] or k is None:
                continue
            j1 = j
            while j1 + 1 < grid_h and not used[i][j1 + 1] and key(i, j1 + 1) == k:
                j1 += 1
            i1 = i
            while i1 + 1 < grid_w and all(not used[i1 + 1][jj] and key(i1 + 1, jj) == k for jj in range(j, j1 + 1)):
                i1 += 1
            for a in range(i, i1 + 1):
                for b in range(j, j1 + 1):
                    used[a][b] = True
            out.append((i, j, i1 + 1, j1 + 1, k))
    return out

# ------------------------------------------------------------------ collisions: walls, floor, covers
S = 5  # 0.2 m sub-grid for the 0.40 m walls
FW, FH = W * S, H * S
fwalk = [[walk[a // S][b // S] for b in range(FH)] for a in range(FW)]
R = int(round(WALL_T * S))

def wall_key(a, b):
    if fwalk[a][b]:
        return None
    for da in range(-R, R + 1):
        for db in range(-R, R + 1):
            x, y = a + da, b + db
            if 0 <= x < FW and 0 <= y < FH and fwalk[x][y]:
                return 1
    return None

walls = Acc()
for i0, j0, i1, j1, _ in greedy(FW, FH, wall_key):
    walls.abox(i0 / S, j0 / S, 0, i1 / S, j1 / S, WALL_H, "Muro")
for _ob in [build(walls, "Muros_Perimetrales", COLL["Colisiones"], {"rol": "colision", "alto_m": WALL_H,
                                                                      "grosor_m": WALL_T, "roblox_invisible": True},
                   split=False)]:
    # Collision only: invisible in Roblox (Transparency 1); the facades draw the walls.
    _ob.display_type = "WIRE"
    _ob.hide_render = True

FLOOR_MAT = {"Cruce del tranvía": "Suelo_Plaza", "Hotel Insomnio": "Suelo_Hotel", "Cine Lumen": "Suelo_Cine",
             "Calle Prisma": "Suelo_Prisma", "Pasaje del Cine": "Suelo_Pasaje", "Paseos de acceso": "Suelo_Paseo",
             "Vestíbulos en recodo": "Suelo_Vestibulo"}
floor = Acc()
for i0, j0, i1, j1, zn in greedy(W, H, lambda i, j: zone[i][j]):
    floor.abox(i0, j0, -0.3, i1, j1, 0, FLOOR_MAT[zn])
build(floor, "Suelo_Transitable", COLL["Colisiones"], {"rol": "colision_suelo"})

for k, r in enumerate(G["low_1m"]):
    a = Acc()
    a.abox(r[0], r[1], 0, r[2], r[3], 1.0, "Colision_Gris")
    build(a, "Cobertura_Baja_%02d" % (k + 1), COLL["Colisiones"], {"rol": "cobertura_baja", "alto_m": 1.0})
for k, r in enumerate(G["high_2p4m"]):
    a = Acc()
    a.abox(r[0], r[1], 0, r[2], r[3], 2.4, "Colision_Gris")
    build(a, "Cobertura_Alta_%02d" % (k + 1), COLL["Colisiones"], {"rol": "cobertura_alta", "alto_m": 2.4})

# Template plan under everything (hidden in renders).
tpl_img = os.path.join(ROOT, "Bocetos", "02_planta_limpia.png")
if os.path.exists(tpl_img):
    m = bpy.data.materials.new("Plantilla")
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(tpl_img)
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    MATS["Plantilla"] = m
    a = Acc()
    a.poly([(0, 0, -0.05), (W, 0, -0.05), (W, H, -0.05), (0, H, -0.05)], "Plantilla")
    ob = build(a, "Plantilla_96x64", COLL["Plantilla"])
    me = ob.data
    uv = me.uv_layers.new()
    for li, (u, v) in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[li].uv = (u, v)
    COLL["Plantilla"].hide_render = True

# ------------------------------------------------------------------ gameplay
cx, cy = G["capture"]["center"]
cr = G["capture"]["radius"]
bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=cr, depth=6, location=(cx, cy, 3))
cap = bpy.context.active_object
cap.name = "Captura_Volumen"
for c in cap.users_collection:
    c.objects.unlink(cap)
COLL["Juego"].objects.link(cap)
cap.data.materials.append(MATS["Volumen_Captura"])
cap.display_type = "WIRE"
cap.hide_render = True
cap.hide_set(True)
cap["rol"] = "captura"
cap["radio_m"] = cr

SPAWN_OFFSETS = [(0, 0), (-1.6, 2.4), (1.6, 2.4), (-1.6, -2.4), (1.6, -2.4)]
for team, mn in (("O", "Equipo_O"), ("E", "Equipo_E")):
    sx, sy = G["spawns"][team]
    face = Vector((1, 0, 0)) if team == "O" else Vector((-1, 0, 0))
    for k, (ox, oy) in enumerate(SPAWN_OFFSETS):
        a = Acc()
        c = (sx + ox, sy + oy)
        a.disc(c, 0.32, 0.45, 0, 2 * math.pi, 0.04, mn, 32)
        # arrow pointing out of the refuge
        tip = Vector((c[0], c[1], 0.04)) + face * 0.3
        side = Vector((-face.y, face.x, 0)) * 0.14
        a.poly([tip - face * 0.25 + side, tip - face * 0.25 - side, tip], mn)
        ob = build(a, "Reaparicion_%s_%d" % (team, k + 1), COLL["Juego"], {"rol": "reaparicion", "equipo": team})

# ------------------------------------------------------------------ plaza floor art
art = Acc()
# Mosaic disc inside the amber arcs: real tesserae (about 18 cm) over a dark grout disc,
# swirling coral / teal / navy / cream waves like the concept.
art.disc((cx, cy), 0, 5.58, 0, 2 * math.pi, 0.012, "Junta", 96)
TESS = 0.18
GAP = 0.025
r = 0.25
while r < 5.5:
    dr = TESS
    n = max(6, int(2 * math.pi * (r + dr / 2) / TESS))
    for k in range(n):
        a0 = 2 * math.pi * k / n
        a1 = 2 * math.pi * (k + 1) / n
        am = (a0 + a1) / 2
        rm = r + dr / 2
        if 4.7 <= rm < 5.15:
            mn = "Mosaico_Turquesa"
        elif rm >= 5.15:
            mn = "Mosaico_Coral" if k % 2 else "Mosaico_Coral_B"
        elif 2.0 <= rm < 2.25:
            mn = "Mosaico_Crema"
        else:
            w = math.sin(rm * 2.3 + 4 * am) + 0.6 * math.sin(rm * 5.1 - 2 * am) + RNG.uniform(-0.25, 0.25)
            mn = ("Mosaico_Marino", "Mosaico_Marino_B", "Mosaico_Turquesa", "Mosaico_Coral",
                  "Mosaico_Crema")[min(4, max(0, int((w + 1.8) / 0.75)))]
        g0 = GAP / (2 * r) if r > 0 else 0
        p = lambda rr, aa: (cx + rr * math.cos(aa), cy + rr * math.sin(aa), 0.018)
        art.poly([p(r + GAP / 2, a0 + g0), p(r + dr - GAP / 2, a0 + g0), p(r + dr - GAP / 2, a1 - g0),
                  p(r + GAP / 2, a1 - g0)], mn)
    r += dr
# Four-point star: each point split along its axis in two tones.
for k in range(4):
    u = k * math.pi / 2
    d = Vector((math.cos(u), math.sin(u), 0))
    p = Vector((-d.y, d.x, 0))
    c = Vector((cx, cy, 0.024))
    tip = c + d * 5.4
    a1 = c + (d + p).normalized() * 1.05
    a2 = c + (d - p).normalized() * 1.05
    art.poly([c, a2, tip], "Mosaico_Coral")
    art.poly([c, tip, a1], "Mosaico_Crema")
    # small diagonal points
    dd = (d + p).normalized()
    # 3 mm under the star (was the same plane as its halves: z-fighting on the capture point)
    lo = Vector((0, 0, -0.003))
    art.poly([c + lo, c + dd.cross(Z) * -0.0 + (d * 0.55) + lo, c + dd * 2.6 + lo], "Mosaico_Turquesa")
# Four amber arcs on the 12 m circle (diagonals), flush with the paving.
for k in range(4):
    mid = math.pi / 4 + k * math.pi / 2
    art.disc((cx, cy), cr - 0.14, cr + 0.14, mid - math.radians(26), mid + math.radians(26), 0.026, "Arco_Ambar", 96)
# Two rails of the retired tram, east-west, flush.
for y in (cy - 0.7175, cy + 0.7175):
    art.poly([(24, y - 0.04, 0.03), (72, y - 0.04, 0.03), (72, y + 0.04, 0.03), (24, y + 0.04, 0.03)], "Riel")
# Crosswalk stripes (franjas peatonales) at the four plaza mouths.
for k in range(7):
    x = 45.4 + k * 0.85
    for y0 in (39.9, 22.6):
        art.poly([(x, y0, 0.02), (x + 0.42, y0, 0.02), (x + 0.42, y0 + 1.5, 0.02), (x, y0 + 1.5, 0.02)], "Franja")
for k in range(7):
    y = 29.4 + k * 0.85
    for x0 in (36.6, 57.9):
        art.poly([(x0, y, 0.02), (x0 + 1.5, y, 0.02), (x0 + 1.5, y + 0.42, 0.02), (x0, y + 0.42, 0.02)], "Franja")
# Small stars inlaid along Pasaje and Prisma (terrazzo).
for (sx, sy, rr) in ((48, 16.5, 1.2), (30, 11, 0.9), (66, 11, 0.9), (48, 55, 1.2), (24, 46, 0.8), (72, 46, 0.8),
                     (8, 32, 1.4), (88, 32, 1.4)):
    c = Vector((sx, sy, 0.02))
    for k in range(4):
        u = k * math.pi / 2
        d = Vector((math.cos(u), math.sin(u), 0))
        p = Vector((-d.y, d.x, 0))
        art.poly([c, c + (d - p).normalized() * rr * 0.22, c + d * rr], "Mosaico_Crema")
        art.poly([c, c + d * rr, c + (d + p).normalized() * rr * 0.22], "Mosaico_Coral")
build(art, "Cruce_Mosaico", COLL["Suelo"])

# Paving: individual slabs with joints over every walkable cell (the collision floor stays one
# flat slab). Size and bond depend on the zone; the mosaic disc is left clear.
PAVE = {  # zone: (slab size, running bond?, base material)
    "Cruce del tranvía": (0.5, False, "Suelo_Plaza"),
    "Calle Prisma": (0.5, True, "Suelo_Prisma"),
    "Pasaje del Cine": (0.5, True, "Suelo_Pasaje"),
    "Paseos de acceso": (1.0, True, "Suelo_Paseo"),
    "Vestíbulos en recodo": (0.5, False, "Suelo_Vestibulo"),
    "Hotel Insomnio": (1.0, False, "Suelo_Hotel"),
    "Cine Lumen": (1.0, False, "Suelo_Cine"),
}
pave = Acc()
J = 0.012
for i in range(W):
    for j in range(H):
        zn = zone[i][j]
        if zn is None:
            continue
        size, bond, base = PAVE[zn]
        n = int(round(1 / size))
        for a in range(n):
            for b in range(n):
                x0 = i + a * size
                y0 = j + b * size
                if bond and b % 2:
                    x0 += size / 2
                x1 = min(x0 + size, i + 1)
                if (math.hypot(x0 + size / 2 - cx, y0 + size / 2 - cy) < 5.75):
                    continue
                pieces = [(x0, x1)]
                if bond and b % 2:
                    pieces.append((i, i + size / 2))
                for pi_, (p0, p1) in enumerate(pieces):
                    if p1 - p0 < 0.05:
                        continue
                    mn = base + RNG.choice(("_A", "_A", "_B", "_C"))
                    # The bond's west half-slab was appended once per slab of the row, so it was drawn
                    # twice in two random tones (z-fighting). Keep the first copy; the RNG draw above
                    # stays so the rest of the map keeps its layout.
                    if pi_ == 1 and a > 0:
                        continue
                    pave.poly([(p0 + J, y0 + J, 0.008), (p1 - J, y0 + J, 0.008), (p1 - J, y0 + size - J, 0.008),
                               (p0 + J, y0 + size - J, 0.008)], mn)
build(pave, "Pavimento", COLL["Suelo"])

# Rain puddles: irregular glossy patches (the night is wet in every concept).
wet = Acc()
for _ in range(70):
    while True:
        x, y = RNG.uniform(4, 92), RNG.uniform(9, 57)
        if is_walk(int(x), int(y)) and math.hypot(x - cx, y - cy) > 6.3:
            break
    rr = RNG.uniform(0.4, 1.4)
    pts = []
    for k in range(14):
        a = 2 * math.pi * k / 14
        q = rr * RNG.uniform(0.6, 1.0)
        pts.append((x + math.cos(a) * q * 1.4, y + math.sin(a) * q, 0.014))
    wet.poly(pts, "Charco")
build(wet, "Charcos", COLL["Suelo"])

# ------------------------------------------------------------------ frontage: runs and lots
class Lot:
    pass

L0 = Lot()   # the clones' frame: origin, x along the facade, y out of it
L0.c, L0.t, L0.n = Vector((0, 0, 0)), Vector((1, 0, 0)), Vector((0, 1, 0))

edges = {}
DIRS = ((0, 1), (0, -1), (1, 0), (-1, 0))
for i in range(W):
    for j in range(H):
        if not walk[i][j]:
            continue
        for dx, dy in DIRS:
            if is_walk(i + dx, j + dy):
                continue
            if dy:
                line = j + (1 if dy > 0 else 0)
                edges.setdefault(("h", line, -dy), []).append((i, zone[i][j]))
            else:
                line = i + (1 if dx > 0 else 0)
                edges.setdefault(("v", line, -dx), []).append((j, zone[i][j]))

runs = []
for (kind, line, sgn), cells in edges.items():
    cells.sort()
    start = prev = cells[0][0]
    zs = [cells[0][1]]
    for pos, zn in cells[1:] + [(None, None)]:
        if pos is not None and pos == prev + 1:
            prev = pos
            zs.append(zn)
            continue
        a, b = start, prev + 1
        if kind == "h":
            p0, p1, n = Vector((a, line, 0)), Vector((b, line, 0)), Vector((0, sgn, 0))
        else:
            p0, p1, n = Vector((line, a, 0)), Vector((line, b, 0)), Vector((sgn, 0, 0))
        runs.append((p0, p1, n, max(set(zs), key=zs.count), kind, line, a, b))
        if pos is not None:
            start = prev = pos
            zs = [zn]

FLOOR_CHOICES = (1, 2, 2, 3, 3, 4)
MASS_MATS = ("Masa", "Masa_Clara", "Masa_Rojiza", "Masa_Azul")
lots = []
for (p0, p1, n, zn, kind, line, a, b) in runs:
    L = b - a
    nl = max(1, round(L / 7.0))
    for k in range(nl):
        s0 = a + L * k / nl
        s1 = a + L * (k + 1) / nl
        lot = Lot()
        lot.zone = zn
        lot.n = n
        lot.t = n.cross(Z)
        lot.L = s1 - s0
        lot.kind, lot.line = kind, line
        lot.s0, lot.s1 = s0, s1
        mid = (s0 + s1) / 2
        lot.c = Vector((mid, line, 0)) if kind == "h" else Vector((line, mid, 0))
        lot.floors = RNG.choice(FLOOR_CHOICES)
        lot.mass = RNG.choice(MASS_MATS)
        lot.role = None
        lots.append(lot)

# Spawn towers: the hotel and the cinema rise over their lobbies.
TOWER = {"Hotel Insomnio": (5, "Masa_Rojiza"), "Cine Lumen": (4, "Masa_Azul")}
for lot in lots:
    if lot.zone in TOWER:
        lot.floors, lot.mass = TOWER[lot.zone]

# Landmark (coral star on cobalt LED): plaza north facade, east of Calle Prisma, facing the capture.
plaza_lots = [l for l in lots if l.zone == "Cruce del tranvía" and l.L >= 4]
landmark = max((l for l in plaza_lots if l.n.y < -0.5 and l.c.x > cx), key=lambda l: l.L)
landmark.role = "landmark"
landmark.floors = 7
ad = max((l for l in plaza_lots if l.n.x > 0.5), key=lambda l: l.L + (l.c.y > cy) * 0.1)
ad.role = "anuncio"
ad.floors = max(ad.floors, 4)
evict = max((l for l in plaza_lots if l.n.x < -0.5), key=lambda l: l.L + (l.c.y < cy) * 0.1)
evict.role = "desalojo"
evict.floors = max(evict.floors, 4)

def lot_height(l):
    return WALL_H + l.floors * FLOOR_H + 0.8

# ------------------------------------------------------------------ building mass (BFS from frontage)
owner = [[None] * H for _ in range(W)]
from collections import deque
q = deque()
for li, l in enumerate(lots):
    for s in range(int(round(l.s0)), int(round(l.s1))):
        if l.kind == "h":
            i, j = s, (l.line if l.n.y < 0 else l.line - 1)
        else:
            i, j = (l.line if l.n.x < 0 else l.line - 1), s
        if 0 <= i < W and 0 <= j < H and not walk[i][j] and owner[i][j] is None:
            owner[i][j] = li
            q.append((i, j))
while q:
    i, j = q.popleft()
    for dx, dy in DIRS:
        a, b = i + dx, j + dy
        if 0 <= a < W and 0 <= b < H and not walk[a][b] and owner[a][b] is None:
            owner[a][b] = owner[i][j]
            q.append((a, b))

def mass_top_behind(l):
    """Height of the building mass right behind a lot's frontage (None if it has no cells)."""
    tops = []
    for s in range(int(round(l.s0)), int(round(l.s1))):
        if l.kind == "h":
            i, j = s, (l.line if l.n.y < 0 else l.line - 1)
        else:
            i, j = (l.line if l.n.x < 0 else l.line - 1), s
        if 0 <= i < W and 0 <= j < H and owner[i][j] is not None:
            tops.append(lot_height(lots[owner[i][j]]))
    return max(tops) if tops else None


mass = Acc()
roof = Acc()


def rooftop(x0, y0, x1, y1, h):
    """Parapet, roof finish and clutter: water tanks, AC units, antennas, dishes, stair huts."""
    t = 0.22
    roof.abox(x0, y0, h, x1, y0 + t, h + 0.6, "Hormigon")
    roof.abox(x0, y1 - t, h, x1, y1, h + 0.6, "Hormigon")
    roof.abox(x0, y0 + t, h, x0 + t, y1 - t, h + 0.6, "Hormigon")
    roof.abox(x1 - t, y0 + t, h, x1, y1 - t, h + 0.6, "Hormigon")
    roof.abox(x0, y0, h + 0.6, x1, y1, h + 0.66, "Cornisa")
    area = (x1 - x0) * (y1 - y0)
    if x1 - x0 < 2.2 or y1 - y0 < 2.2:
        return
    for _ in range(min(7, int(area // 9))):
        x = RNG.uniform(x0 + 1.1, x1 - 1.1)
        y = RNG.uniform(y0 + 1.1, y1 - 1.1)
        r = RNG.random()
        if r < 0.3:
            roof.abox(x - 0.6, y - 0.45, h, x + 0.6, y + 0.45, h + 0.8, "Maquina")
            roof.cyl(Vector((x, y, h + 0.8)), 0.3, 0.03, "Marco", seg=14)
            for k in range(5):
                roof.abox(x - 0.62, y - 0.4 + k * 0.18, h + 0.15, x - 0.6, y - 0.32 + k * 0.18, h + 0.65, "Marco")
        elif r < 0.48:
            for (dx, dy) in ((-0.55, -0.55), (0.55, -0.55), (-0.55, 0.55), (0.55, 0.55)):
                roof.cyl(Vector((x + dx, y + dy, h)), 0.05, 1.2, "Oxido", seg=6)
            roof.abox(x - 0.75, y - 0.75, h + 1.2, x + 0.75, y + 0.75, h + 1.3, "Oxido")
            roof.cyl(Vector((x, y, h + 1.3)), 0.85, 1.8, "Madera", seg=18)
            roof.cyl(Vector((x, y, h + 3.1)), 0.45, 0.5, "Oxido", seg=18)
            for k in range(3):
                roof.cyl(Vector((x, y, h + 1.6 + k * 0.6)), 0.87, 0.05, "Oxido", seg=18, cap=False)
        elif r < 0.62:
            mast = RNG.uniform(2.5, 4.5)
            roof.cyl(Vector((x, y, h)), 0.035, mast, "Acero", seg=6)
            # Cross bars and beacon follow the mast (they used a fixed h + 3.0 / h + 4.5 and floated
            # above short masts); for masts of 3 m or more the bars stay exactly where they were.
            hh = h + min(3.0, mast)
            roof.abox(x - 0.5, y - 0.02, hh - 0.6, x + 0.5, y + 0.02, hh - 0.56, "Acero")
            roof.abox(x - 0.35, y - 0.02, hh - 0.2, x + 0.35, y + 0.02, hh - 0.16, "Acero")
            roof.sphere(Vector((x, y, h + mast + 0.06)), 0.08, "Baliza", seg=8, rings=5)
        elif r < 0.75:
            roof.cyl(Vector((x, y, h)), 0.06, 0.8, "Acero", seg=6)
            # the dish sits on its mast (it floated 7.5 cm above it: ESTANDARES_MAPAS §4.1)
            roof.sphere(Vector((x, y, h + 0.95)), 0.5, "Acero", seg=14, rings=6, sz=0.35)
        elif r < 0.88:
            roof.abox(x - 1.0, y - 1.0, h, x + 1.0, y + 1.0, h + 2.4, "Hormigon")
            roof.abox(x - 1.08, y - 1.08, h + 2.4, x + 1.08, y + 1.08, h + 2.5, "Cornisa")
            roof.abox(x - 0.4, y - 1.02, h, x + 0.4, y - 1.0, h + 2.0, "Marco")
            roof.abox(x - 0.15, y - 1.08, h + 2.05, x + 0.15, y - 1.0, h + 2.2, "Bombilla")
        else:
            roof.abox(x - 0.8, y - 0.5, h, x + 0.8, y + 0.5, h + 0.4, "Hormigon")
            roof.abox(x - 0.7, y - 0.4, h + 0.4, x + 0.7, y + 0.4, h + 0.45, "Luz_Tenue")
def mass_key(i, j):
    li = owner[i][j]
    if li is None:
        return None
    return (round(lot_height(lots[li]), 2), lots[li].mass)
for i0, j0, i1, j1, (h, mm) in greedy(W, H, mass_key):
    mass.abox(i0, j0, WALL_H, i1, j1, h, mm)
    rooftop(i0, j0, i1, j1, h)
# Lobby ceilings + towers over the refuges.
for zn, (fl, mm) in TOWER.items():
    r = G["zones"][zn][0]
    top = WALL_H + fl * FLOOR_H + 0.8
    mass.abox(r[0] - 0.4, r[1] - 0.4, WALL_H, r[2] + 0.4, r[3] + 0.4, top, mm)
build(mass, "Edificios_Masa", COLL["Fachadas"])
build(roof, "Azoteas", COLL["Fachadas"])

# ------------------------------------------------------------------ facade helpers
fac = Acc()      # windows, frames, balconies, storefronts
signs = Acc()    # sign boxes, LED panels, marquees, neon
life = Acc()     # people, clothes, plants

def P(l, s, z, d):
    return l.c + l.t * s + l.n * d + Z * z

def fbox(acc, l, s, z, d, w, h, dep, mn):
    acc.obox(P(l, s, z + h / 2, d + dep / 2), l.t, l.n, Z, w / 2, dep / 2, h / 2, mn)

def fquad(acc, l, s, z, d, w, h, mn):
    acc.poly([P(l, s + w / 2, z, d), P(l, s - w / 2, z, d), P(l, s - w / 2, z + h, d), P(l, s + w / 2, z + h, d)], mn)

def ftext(l, body, s, zc, d, size, mn, maxw=None, fontpath=FONT_MAIN, coll="Anuncios"):
    return text(body, P(l, s, zc, d), l.n, size, mn, COLL[coll], maxw=maxw, fontpath=fontpath)

def person(acc, base, facing, scale=1.0):
    side = facing.cross(Z)
    acc.obox(base + Z * 0.45 * scale, side, facing, Z, 0.17 * scale, 0.1 * scale, 0.45 * scale, "Silueta")
    acc.obox(base + Z * 1.2 * scale, side, facing, Z, 0.22 * scale, 0.12 * scale, 0.32 * scale, "Silueta")
    acc.obox(base + Z * 1.68 * scale, side, facing, Z, 0.11 * scale, 0.11 * scale, 0.13 * scale, "Silueta")

def seal(l, s, zc, d, size):
    """Operator seal of NÁCAR ÓPTIMA: hexagon ring + eye. Same mark on ads and eviction notices."""
    c = P(l, s, zc, d)
    pts = []
    for k in range(6):
        u = math.pi / 6 + k * math.pi / 3
        pts.append((math.cos(u), math.sin(u)))
    for k in range(6):
        (x0, y0), (x1, y1) = pts[k], pts[(k + 1) % 6]
        o0 = c + l.t * (-x0 * size) + Z * (y0 * size)
        o1 = c + l.t * (-x1 * size) + Z * (y1 * size)
        i0 = c + l.t * (-x0 * size * 0.78) + Z * (y0 * size * 0.78)
        i1 = c + l.t * (-x1 * size * 0.78) + Z * (y1 * size * 0.78)
        signs.poly([o0, o1, i1, i0], "Neon_Blanco")
    e = size * 0.42
    signs.poly([c + l.t * e, c - Z * e * 0.5, c - l.t * e, c + Z * e * 0.5], "Neon_Blanco")
    text("NÁCAR ÓPTIMA", c - Z * (size * 1.35), l.n, size * 0.42, "Neon_Blanco", COLL["Anuncios"], name="Sello_Optima")

def led_panel(l, s, z0, w, h, mn, d=0.0):
    fbox(signs, l, s, z0 - 0.15, d, w + 0.3, h + 0.3, 0.16, "Marco")
    fquad(signs, l, s, z0, d + 0.165, w, h, mn)
    return d + 0.17

def star(acc, c, right, up, R, r, mn):
    pts = []
    for k in range(8):
        u = k * math.pi / 4
        rad = R if k % 2 == 0 else r
        pts.append(c + right * (math.cos(u) * rad) + up * (math.sin(u) * rad))
    for k in range(8):
        acc.poly([c, pts[k], pts[(k + 1) % 8]], mn)

# ------------------------------------------------------------------ upper floors
WINDOW_STATES = ("calida", "calida", "oscura", "persiana", "cortina", "cortina", "balcon", "tv", "calida", "ac")
interior = Acc()    # shop rooms seen through the glass
glass_acc = Acc()   # transparent glass, its own object (one transparency per Roblox part)
people = Acc()      # people inside shops / on balconies


def person2(acc, base, facing, shirt, seated=False, scale=1.0):
    """Low-poly person (~150 tris): legs, torso, arms, head."""
    f = facing.normalized()
    side = f.cross(Z)
    k = scale
    if seated:
        for sd in (-1, 1):
            acc.obox(base + side * (0.1 * sd * k) + f * (0.22 * k) + Z * (0.5 * k), side, f, Z, 0.07 * k, 0.24 * k, 0.07 * k, "Ropa_Oscura")
            acc.obox(base + side * (0.1 * sd * k) + f * (0.44 * k) + Z * (0.24 * k), side, f, Z, 0.06 * k, 0.06 * k, 0.24 * k, "Ropa_Oscura")
        hip = 0.5 * k
    else:
        for sd in (-1, 1):
            acc.obox(base + side * (0.1 * sd * k) + Z * (0.43 * k), side, f, Z, 0.065 * k, 0.07 * k, 0.43 * k, "Ropa_Oscura")
        hip = 0.86 * k
    acc.cyl(base + Z * hip, 0.19 * k, 0.6 * k, shirt, seg=8)
    for sd in (-1, 1):
        acc.obox(base + side * (0.25 * sd * k) + Z * (hip + 0.3 * k), side, f, Z, 0.05 * k, 0.05 * k, 0.29 * k, shirt)
    acc.sphere(base + Z * (hip + 0.78 * k), 0.12 * k, "Piel", seg=8, rings=5, sz=1.15)


# Cornice profile (u out of the wall, v from the top of the lot): frieze, bead and cove, a recessed band
# for the dentils and the corona's drip edge. Was two stacked boxes (v5 geometry pass).
CORNICE_PROFILE = [(-0.05, -0.8), (0.2, -0.8), (0.2, -0.64), (0.26, -0.58), (0.26, -0.53), (0.2, -0.5), (0.2, -0.3),
                   (0.36, -0.3), (0.42, -0.25), (0.42, -0.18), (-0.05, -0.18)]


def cornice(l, top):
    L = l.L
    fac.mesh(MG.prism(CORNICE_PROFILE, tuple(P(l, -L / 2, top, 0)), tuple(P(l, L / 2, top, 0))), "Cornisa")
    fbox(fac, l, 0, top - 0.18, 0, L, 0.18, 0.3, "Hormigon")
    n = max(1, int(L / 0.34))
    for k in range(n):
        fbox(fac, l, -L / 2 + (k + 0.5) * L / n, top - 0.46, 0, 0.14, 0.16, 0.32, "Cornisa")


# ------------------------------------------------------------------ cloned props (v5)
# A balcony or an AC unit is drawn ONCE, at the origin, in the lot frame of L0 (x along the facade, y out of it,
# z up), into CLONE_ACC[kind]; every appearance is only a placement (point on the facade, yaw). export_roblox.py
# writes the copies to PD_Clones.glb and Data.Clones, and PlazaDesvelo.Build() clones them (Roblox shares the mesh).
CLONE_ACC, CLONES = {}, {}


def place_clone(kind, builder, l, s, z):
    if kind not in CLONE_ACC:
        CLONE_ACC[kind] = Acc()
        builder(CLONE_ACC[kind])
        CLONES[kind] = []
    p = P(l, s, z, 0)
    CLONES[kind].append((tuple(p), math.atan2(l.t.y, l.t.x)))


def balcony_frame(acc):
    l = L0
    # slab with a drip-edge front (profile), its soffit and a tubular handrail
    acc.mesh(MG.prism([(-0.02, -0.12), (0.95, -0.12), (0.95, -0.03), (0.92, 0.0), (-0.02, 0.0)],
                      (-0.95, 0, 0.0), (0.95, 0, 0.0), (0, 0, 1)), "Cornisa")
    fbox(acc, l, 0, -0.2, 0.05, 1.8, 0.08, 0.86, "Hormigon")
    acc.cyl(P(l, -0.93, 1.0, 0.88), 0.03, 1.86, "Barandilla", seg=10, axis=l.t)
    fbox(acc, l, 0, 0.18, 0.86, 1.86, 0.04, 0.04, "Barandilla")
    for b in range(11):
        acc.cyl(P(l, -0.86 + b * 0.172, 0.0, 0.88), 0.018, 0.98, "Barandilla", seg=6, cap=False)
    for e in (-0.9, 0.9):
        fbox(acc, l, e, 0.98, 0.08, 0.06, 0.06, 0.8, "Barandilla")
        acc.cyl(P(l, e, 0.0, 0.88), 0.03, 1.03, "Barandilla", seg=8)
        acc.mesh(MG.lathe([(0, 0), (0.05, 0), (0.05, 0.02), (0.035, 0.04), (0, 0.04)], 8, tuple(P(l, e, 0.0, 0.88))), "Barandilla")


def ac_frame(acc, brackets):
    l = L0
    acc.mesh(MG.prism(MG.chamfer_profile(0.42, 0.5, 0.04), (-0.4, 0.21, 0.25), (0.4, 0.21, 0.25), (0, 0, 1)), "Maquina")
    for k in range(6):
        fbox(acc, l, 0.1, 0.06 + k * 0.065, 0.42, 0.45, 0.02, 0.02, "Marco")
    acc.mesh(MG.lathe([(0, 0), (0.15, 0), (0.15, 0.015), (0.13, 0.02), (0.04, 0.02), (0.04, 0.035), (0, 0.035)], 14,
                      tuple(P(l, -0.24, 0.25, 0.42)), (0, 1, 0)), "Marco")
    for k in range(3):
        a = k * math.tau / 3
        fbox(acc, l, -0.24 + 0.08 * math.cos(a), 0.25 + 0.08 * math.sin(a), 0.42, 0.04, 0.03, 0.012, "Acero")
    fbox(acc, l, 0.3, 0.12, 0.42, 0.08, 0.08, 0.02, "Marco")     # service cover
    if brackets:   # wall brackets under the unit, with a rust run
        for e in (-0.3, 0.3):
            fbox(acc, l, e, -0.08, 0, 0.04, 0.08, 0.4, "Oxido")


def window(l, s, z0, w, h, st, base):
    D = 0.22
    fbox(fac, l, s, z0 - 0.12, 0, w + 0.36, 0.12, D, "Marco")
    fbox(fac, l, s, z0 + h, 0, w + 0.36, 0.14, D, "Marco")
    fbox(fac, l, s - w / 2 - 0.09, z0, 0, 0.18, h, D, "Marco")
    fbox(fac, l, s + w / 2 + 0.09, z0, 0, 0.18, h, D, "Marco")
    # stone lintel with keystone, and the sill
    fbox(fac, l, s, z0 + h + 0.14, 0, w + 0.62, 0.17, 0.12, "Cornisa")
    fbox(fac, l, s, z0 + h + 0.06, 0, 0.26, 0.32, 0.17, "Hormigon")
    fbox(fac, l, s, z0 - 0.21, 0, w + 0.52, 0.09, 0.3, "Cornisa")
    glass = {"calida": "Luz_Calida", "oscura": "Vidrio_Oscuro", "tv": "Luz_TV", "persiana": "Luz_Tenue",
             "cortina": "Luz_Calida", "balcon": "Luz_Tenue", "ac": "Luz_Calida"}[st]
    fquad(fac, l, s, z0, 0.03, w, h, glass)
    # mullion + transom
    fbox(fac, l, s, z0, 0.03, 0.05, h, 0.04, "Marco")
    fbox(fac, l, s, z0 + h * 0.72, 0.03, w, 0.05, 0.04, "Marco")


def ac_unit(l, s, z):
    # v5: a cloned prop (two kinds: with and without wall brackets); same RNG draw as before
    if RNG.random() < 0.5:
        place_clone("AireSoporte", lambda acc: ac_frame(acc, True), l, s, z)
    else:
        place_clone("Aire", lambda acc: ac_frame(acc, False), l, s, z)


def balcony(l, s, base):
    place_clone("Balcon", balcony_frame, l, s, base)   # v5: cloned prop; clothes, plants and people stay here
    if RNG.random() < 0.6:
        for cl in range(RNG.randint(2, 4)):
            cs = s - 0.7 + cl * 0.42 + RNG.uniform(-0.05, 0.05)
            ch = RNG.uniform(0.35, 0.7)
            fquad(life, l, cs, base + 1.01 - ch, 0.93, 0.32, ch, "Ropa_%d" % RNG.randint(0, 4))
            fquad(life, l, cs, base + 1.01 - ch * 0.6, 0.83, 0.32, ch * 0.6, "Ropa_%d" % RNG.randint(0, 4))
    if RNG.random() < 0.6:
        pp = P(l, s + RNG.choice((-0.6, 0.6)), base + 0.0, 0.5)
        life.cyl(pp, 0.16, 0.32, "Maceta", seg=10)
        for _ in range(4):
            life.sphere(pp + Vector((RNG.uniform(-0.12, 0.12), RNG.uniform(-0.12, 0.12), RNG.uniform(0.4, 0.6))),
                        RNG.uniform(0.14, 0.22), RNG.choice(("Hoja", "Hoja_B")), seg=7, rings=4)
    if RNG.random() < 0.35:
        person2(people, P(l, s + RNG.uniform(-0.4, 0.4), base, 0.45), l.n, "Ropa_%d" % RNG.randint(0, 4))


def fire_escape(l, s, floors):
    for k in range(floors):
        base = WALL_H + k * FLOOR_H
        fbox(fac, l, s, base - 0.05, 0, 2.6, 0.05, 1.0, "Acero")
        for g in range(9):
            fbox(fac, l, s - 1.2 + g * 0.3, base - 0.06, 0.05, 0.03, 0.03, 0.9, "Barandilla")
        fbox(fac, l, s, base + 0.95, 0.96, 2.6, 0.04, 0.04, "Barandilla")
        fbox(fac, l, s, base + 0.5, 0.96, 2.6, 0.03, 0.04, "Barandilla")
        for e in (-1.28, 0, 1.28):
            fbox(fac, l, s + e, base, 0.96, 0.04, 0.95, 0.04, "Barandilla")
        if k + 1 < floors:
            sd = 1 if k % 2 == 0 else -1
            a = P(l, s - sd * 1.1, base, 0.55)
            b = P(l, s + sd * 0.9, base + FLOOR_H, 0.55)
            mid = (a + b) / 2
            dirv = (b - a).normalized()
            side = l.n if dirv.cross(l.n).z > 0 else -l.n   # keeps the box right-handed
            up = dirv.cross(side).normalized()
            fac.obox(mid, dirv, side, up, (b - a).length / 2, 0.32, 0.03, "Acero")
            for sd2 in (-1, 1):
                fac.obox(mid + l.n * (0.34 * sd2) + Z * 0.45, dirv, side, up, (b - a).length / 2, 0.02, 0.02, "Barandilla")
                # posts at both ends: the handrails hung 0.45 m over the flight with nothing holding them
                for end in (a, b):
                    fac.obox(end + l.n * (0.34 * sd2) + Z * 0.23, l.t, l.n, Z, 0.015, 0.015, 0.25, "Barandilla")


def upper_floors(l):
    L = l.L
    if l.zone in TOWER:
        return
    top = lot_height(l)
    cornice(l, top)
    behind = mass_top_behind(l)
    for k in range(1, l.floors):
        # A short lot can lose its mass cells to a neighbour (first come in the BFS); its string
        # courses then hung in the air above the neighbour's roof. Only draw them against a wall.
        if behind is not None and WALL_H + k * FLOOR_H + 0.06 > behind:
            continue
        fbox(fac, l, 0, WALL_H + k * FLOOR_H - 0.1, 0, L, 0.16, 0.12, "Cornisa")
    fbox(fac, l, 0, WALL_H - 0.02, 0, L, 0.25, 0.2, "Cornisa")
    if L < 2.4:
        return
    ncol = max(1, int((L - 1.6) // 2.6))
    if L < 3.2:
        ncol = 1
    span = L - (2.0 if ncol > 1 else 0.0)
    # pilasters between the bays and at the ends
    if ncol > 1:
        for c in range(ncol + 1):
            s = -span / 2 + span * c / ncol
            fbox(fac, l, s, WALL_H + 0.2, 0, 0.32, top - 0.8 - WALL_H - 0.2, 0.08, "Hormigon")
    # downpipe at one end
    if RNG.random() < 0.6:
        fac.cyl(P(l, RNG.choice((-1, 1)) * (L / 2 - 0.25), 3.0, 0.14), 0.06, top - 3.6, "Oxido", seg=8)
    skip = set()
    if l.role == "landmark":
        skip = set(range(1, 6))
    elif l.role in ("anuncio", "desalojo"):
        skip = {1, 2}
    elif l.floors >= 3 and L >= 5 and RNG.random() < 0.22:
        skip = {l.floors - 1}
        led_panel(l, 0, WALL_H + (l.floors - 1) * FLOOR_H + 0.4, min(L - 1.4, 7), FLOOR_H - 0.8,
                  RNG.choice(("LED_Anuncio", "LED_Cobalto", "Cartel_A", "Cartel_B")), 0.0)
    escape_col = None
    if l.floors >= 3 and ncol >= 2 and not skip and RNG.random() < 0.3:
        escape_col = RNG.randrange(ncol)
    for k in range(l.floors):
        if k in skip:
            continue
        base = WALL_H + k * FLOOR_H
        for c in range(ncol):
            s = (-span / 2 + span * (c + 0.5) / ncol) if ncol > 1 else 0.0
            st = RNG.choice(WINDOW_STATES)
            if c == escape_col and st == "balcon":
                st = "calida"
            if st == "balcon":
                w, z0, h = 1.1, base + 0.05, 2.35
            else:
                w, z0, h = 1.3, base + 0.85, 1.75
            window(l, s, z0, w, h, st, base)
            if st == "persiana":
                cover = RNG.uniform(0.35, 0.65)
                fquad(fac, l, s, z0 + h * (1 - cover), 0.08, w, h * cover, "Persiana")
                for b in range(int(h * cover / 0.1)):
                    fbox(fac, l, s, z0 + h - 0.1 * (b + 1), 0.08, w, 0.02, 0.02, "Marco")
                fbox(fac, l, s, z0 + h - 0.12, 0.06, w + 0.1, 0.12, 0.14, "Persiana")
            elif st == "cortina":
                cm = RNG.choice(("Cortina_Roja", "Cortina_Ambar", "Cortina_Verde"))
                gap = RNG.uniform(0.1, 0.4)
                cw = (w - gap) / 2
                for sd in (-1, 1):
                    # folds: three slanted strips per curtain
                    for fo in range(3):
                        fs = s + sd * (gap / 2 + cw * (fo + 0.5) / 3)
                        fquad(fac, l, fs, z0, 0.06 + 0.02 * (fo % 2), cw / 3 + 0.01, h, cm)
                fbox(fac, l, s, z0 + h - 0.06, 0.05, w + 0.2, 0.03, 0.03, "Laton")
                if RNG.random() < 0.35:
                    fbox(fac, l, s, z0 - 0.35, 0, w + 0.1, 0.22, 0.24, "Maceta")
                    for q_ in range(4):
                        fac.sphere(P(l, s - w / 2 + 0.2 + q_ * (w - 0.4) / 3, z0 - 0.08, 0.14), 0.13,
                                   RNG.choice(("Hoja", "Hoja_B", "Cortina_Roja")), seg=7, rings=4)
                if RNG.random() < 0.3:
                    RNG.randint(0, 4)   # (a figure here would sit inside the building: none, same RNG)
            elif st == "ac":
                ac_unit(l, s + RNG.uniform(-0.2, 0.2), z0 - 0.85)
            elif st == "balcon":
                balcony(l, s, base)
    if escape_col is not None:
        s = (-span / 2 + span * (escape_col + 0.5) / ncol)
        fire_escape(l, s, l.floors)


# ------------------------------------------------------------------ ground floor (visual skin over the 4 m walls)
SHOPS = {
    "Calle Prisma": [("KARAOKE", "karaoke"), ("FIDEOS NOCTURNOS", "comida"), ("ELECTRÓNICA", "tech"),
                     ("RAMEN NÁCAR-9", "comida"), ("PRISMA", "karaoke"), ("REPARACIÓN TOUCHPHONE", "tech"),
                     ("BAR DESVELO", "comida"), ("ARCADE", "arcade"), ("LIBROS · CÓMICS", "libros"),
                     ("TALLARINES", "comida")],
    "Pasaje del Cine": [("CINE DESVELO", "cine"), ("CAFÉ LUMEN", "comida"), ("TAQUILLA", "cine"),
                        ("VINILOS", "vinilos"), ("PALOMITAS", "comida"), ("ESTRENOS", "cine"), ("ARCADE", "arcade"),
                        ("BAR DESVELO", "comida")],
    "Cruce del tranvía": [("CLÍNICA BARRIAL", "clinica"), ("FIDEOS DEL CENTRO", "comida"), ("ARCADIA", "arcade"),
                          ("CÓCTELES", "comida"), ("CAFÉ", "comida"), ("VINILOS", "vinilos")],
    "Paseos de acceso": [("ÓPTICA", "optica"), ("LAVANDERÍA", "cerrada"), ("FARMACIA", "clinica"),
                         ("DPTOS EN RENTA", "cerrada"), ("CAFÉ", "comida")],
    "Vestíbulos en recodo": [("CONSULTORIO", "cerrada"), ("FIDEOS 24 H", "comida"), ("LIBROS", "libros"),
                             ("TINTORERÍA", "cerrada")],
}
WALL_MAT = {"Calle Prisma": "Muro_Azulejo", "Pasaje del Cine": "Muro_Cine", "Cruce del tranvía": "Muro_Crema",
            "Paseos de acceso": "Muro", "Vestíbulos en recodo": "Muro"}
# Cladding per zone: (tile width, tile height, materials) - Prisma glazed tiles, Pasaje teal tiles,
# plaza stone blocks, plain plaster elsewhere.
CLAD = {"Calle Prisma": (0.25, 0.25, ("Muro_Azulejo", "Muro_Azulejo_B", "Muro_Crema")),
        "Pasaje del Cine": (0.3, 0.15, ("Muro_Cine", "Muro_Cine_B")),
        "Cruce del tranvía": (0.6, 0.3, ("Muro_Crema", "Muro_Crema_B"))}
shop_i = {k: 0 for k in SHOPS}
eviction_posters = 0


def door_sign_mat(l):
    if l.zone == "Calle Prisma":
        return "Neon_Ambar"
    if l.zone == "Pasaje del Cine":
        return RNG.choice(("Neon_Cian", "Neon_Violeta"))
    return RNG.choice(("Neon_Ambar", "Neon_Cian", "Neon_Magenta", "Neon_Blanco"))


def avail_depth(l):
    best = 99
    for frac in (0.1, 0.5, 0.9):
        s = l.s0 + (l.s1 - l.s0) * frac
        di, dj = int(-l.n.x), int(-l.n.y)
        if l.kind == "h":
            i, j = int(s), (l.line if l.n.y < 0 else l.line - 1)
        else:
            i, j = (l.line if l.n.x < 0 else l.line - 1), int(s)
        k = 0
        while 0 <= i < W and 0 <= j < H and not walk[i][j] and k < 12:
            k += 1
            i += di
            j += dj
        hit_walk = 0 <= i < W and 0 <= j < H and walk[i][j]
        best = min(best, (k / 2.0 - 0.2) if hit_walk else k - 0.5)
    return best


def skin(l, holes, zone_name):
    """Wall skin at d=0.01 around rectangular openings (s0, s1, z0, z1), plus cladding tiles."""
    L = l.L
    rects = []
    cur = -L / 2
    for (a, b, z0, z1) in sorted(holes):
        if a > cur:
            rects.append((cur, a, 0, WALL_H))
        if z0 > 0:
            rects.append((a, b, 0, z0))
        rects.append((a, b, z1, WALL_H))
        cur = b
    if cur < L / 2:
        rects.append((cur, L / 2, 0, WALL_H))
    clad = CLAD.get(zone_name)
    base_mat = "Junta" if clad else WALL_MAT.get(zone_name, "Muro")
    for (a, b, z0, z1) in rects:
        if b - a < 0.01 or z1 - z0 < 0.01:
            continue
        fquad(fac, l, (a + b) / 2, z0, 0.01, b - a, z1 - z0, base_mat)
        if not clad:
            continue
        tw, th, mats = clad
        g = 0.01
        row = 0
        z = z0
        while z < min(z1, 3.0) - 1e-6:   # tiles up to the lintel band
            zz = min(z + th, z1, 3.0)
            off = (tw / 2) if row % 2 else 0
            s = a - off
            col = 0
            while s < b - 1e-6:
                s0, s1 = max(s, a), min(s + tw, b)
                if s1 - s0 > 0.03:
                    if zone_name == "Calle Prisma" and z < 1.3:
                        mn = mats[(row + col) % 2]           # checker dado
                    elif zone_name == "Calle Prisma":
                        mn = mats[2] if row % 4 == 0 else mats[0]
                    else:
                        mn = RNG.choice(mats)
                    fquad(fac, l, (s0 + s1) / 2, z + g, 0.025, s1 - s0 - 2 * g, zz - z - 2 * g, mn)
                s += tw
                col += 1
            z = zz
            row += 1
    # plinth
    for (a, b, z0, z1) in rects:
        if z0 == 0 and b - a > 0.05:
            fbox(fac, l, (a + b) / 2, 0, 0, b - a, 0.22, 0.05, "Marco")


def room(l, s0, s1, D, h, wm, fm):
    A = lambda s, z, d: P(l, s, z, d)
    a = interior
    c0, c1 = A(s0, 0, -D), A(s1, 0, 0)
    ROOMS.append((round(min(c0.x, c1.x), 3), round(min(c0.y, c1.y), 3), round(max(c0.x, c1.x), 3), round(max(c0.y, c1.y), 3)))
    a.poly([A(s1, 0, -D), A(s0, 0, -D), A(s0, h, -D), A(s1, h, -D)], wm)
    a.poly([A(s0, 0, -D), A(s0, 0, 0), A(s0, h, 0), A(s0, h, -D)], wm)
    a.poly([A(s1, 0, 0), A(s1, 0, -D), A(s1, h, -D), A(s1, h, 0)], wm)
    a.poly([A(s0, 0.005, -D), A(s1, 0.005, -D), A(s1, 0.005, 0), A(s0, 0.005, 0)], fm)
    a.poly([A(s0, h, 0), A(s1, h, 0), A(s1, h, -D), A(s0, h, -D)], "Interior_Techo")
    # ceiling light strips (face down)
    for k in range(max(1, int((s1 - s0) / 2.2))):
        sc = s0 + (k + 0.5) * (s1 - s0) / max(1, int((s1 - s0) / 2.2))
        a.poly([A(sc - 0.5, h - 0.02, -D * 0.3), A(sc + 0.5, h - 0.02, -D * 0.3), A(sc + 0.5, h - 0.02, -D * 0.7),
                A(sc - 0.5, h - 0.02, -D * 0.7)], "Lampara_Techo")


def room_plan(l, s0, s1, D):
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
    # Rooms are 5 cm wider than the shop on each side, so two neighbours on one facade drew their back
    # walls in the same plane in two colours (z-fighting through the shop windows). The back wall sits
    # a few millimetres deeper, alternating between neighbours; things fixed on it stay in front.
    eps = 0.004 if lots.index(l) % 2 else 0.008
    for (s0, s1, D) in segs:
        c0, c1 = A(s0, 0, -D), A(s1, 0, 0)
        ROOMS.append((round(min(c0.x, c1.x), 3), round(min(c0.y, c1.y), 3), round(max(c0.x, c1.x), 3), round(max(c0.y, c1.y), 3)))
        Dw = D + eps   # walls, floor and ceiling; the lamps (and the light data) keep the planned depth
        a.poly([A(s1, 0, -Dw), A(s0, 0, -Dw), A(s0, h, -Dw), A(s1, h, -Dw)], wm)
        a.poly([A(s0, 0.005, -Dw), A(s1, 0.005, -Dw), A(s1, 0.005, 0), A(s0, 0.005, 0)], fm)
        a.poly([A(s0, h, 0), A(s1, h, 0), A(s1, h, -Dw), A(s0, h, -Dw)], "Interior_Techo")
        if D >= 1.0:
            for k in range(max(1, int((s1 - s0) / 2.2))):
                sc = s0 + (k + 0.5) * (s1 - s0) / max(1, int((s1 - s0) / 2.2))
                a.poly([A(sc - 0.5, h - 0.02, -D * 0.3), A(sc + 0.5, h - 0.02, -D * 0.3), A(sc + 0.5, h - 0.02, -D * 0.7),
                        A(sc - 0.5, h - 0.02, -D * 0.7)], "Lampara_Techo")
    # outer side walls
    s0, _, d0 = segs[0]
    _, s1, d1 = segs[-1]
    d0, d1 = d0 + eps, d1 + eps
    a.poly([A(s0, 0, -d0), A(s0, 0, 0), A(s0, h, 0), A(s0, h, -d0)], wm)
    a.poly([A(s1, 0, 0), A(s1, 0, -d1), A(s1, h, -d1), A(s1, h, 0)], wm)
    # steps between segments, facing the deeper side
    for (g0, g1) in zip(segs, segs[1:]):
        k = g0[1]
        da, db = g0[2] + eps, g1[2] + eps
        if da > db:      # deeper on the left: face -t
            a.poly([A(k, 0, -db), A(k, 0, -da), A(k, h, -da), A(k, h, -db)], wm)
        elif db > da:    # deeper on the right: face +t
            a.poly([A(k, 0, -db), A(k, 0, -da), A(k, h, -da), A(k, h, -db)][::-1], wm)


def shop_contents(l, kind, s0, s1, D, h, name):
    a = interior
    w = s1 - s0
    sm = (s0 + s1) / 2
    shirt = lambda: "Ropa_%d" % RNG.randint(0, 4)
    back = -D
    fits = lambda reach: reach <= D - 0.15     # depth from the back wall that stays behind the glass
    if kind == "comida":
        cw = w * 0.7
        if fits(1.25):
            fbox(a, l, sm, 0, back + 0.55, cw, 1.0, 0.6, "Madera")
            fbox(a, l, sm, 1.0, back + 0.5, cw + 0.1, 0.06, 0.72, "Laton")
        # back shelf with bottles and a lit menu
        fbox(a, l, sm, 1.3, back, cw, 0.04, 0.3, "Madera")
        fbox(a, l, sm, 1.7, back, cw, 0.04, 0.3, "Madera")
        for b in range(int(cw / 0.16)):
            for sh in (1.34, 1.74):
                if RNG.random() < 0.8:
                    a.cyl(P(l, sm - cw / 2 + 0.1 + b * 0.16, sh, back + 0.15), 0.035, RNG.uniform(0.18, 0.3),
                          RNG.choice(("Vidrio_Oscuro", "Cortina_Verde", "Laton", "Cortina_Ambar")), seg=6)
        fquad(a, l, sm, 2.0, back + 0.01, min(cw, 2.4), 0.7, "Cartel_Papel")
        # cook / bartender and customers on stools
        person2(people, P(l, sm + RNG.uniform(-cw / 3, cw / 3), 0, back + 0.35), l.n, "Ropa_0")
        for k in range(max(1, int(cw / 0.8))):
            ss = sm - cw / 2 + 0.4 + k * 0.8
            if fits(1.55):
                a.cyl(P(l, ss, 0, back + 1.35), 0.03, 0.6, "Acero", seg=6)
                a.cyl(P(l, ss, 0.6, back + 1.35), 0.18, 0.06, "Terciopelo", seg=10)
            if RNG.random() < 0.5:
                look = shirt()
                if fits(1.55):
                    person2(people, P(l, ss, 0.1, back + 1.25), -l.n, look, seated=True)
        # hanging lanterns
        for k in range(max(1, int(w / 1.2))):
            p = P(l, s0 + 0.6 + k * 1.2, h - 0.55, -min(0.8, D * 0.4))
            a.cyl(p + Z * 0.2, 0.006, 0.35, "Cable", seg=4, cap=False)
            a.sphere(p, 0.17, "Farol_Rojo", seg=10, rings=6, sz=1.25)
    elif kind in ("tech",):
        for sh in (0.5, 1.0, 1.5, 2.0):
            fbox(a, l, sm, sh, back, w - 0.2, 0.04, 0.4, "Marco")
            for b in range(int((w - 0.3) / 0.36)):
                if RNG.random() < 0.75:
                    ps = s0 + 0.3 + b * 0.36
                    fbox(a, l, ps, sh + 0.04, back + 0.12, 0.26, 0.18, 0.04, "Marco")
                    fquad(a, l, ps, sh + 0.06, back + 0.165, 0.22, 0.14,
                          RNG.choice(("Luz_TV", "Cartel_A", "Cartel_B", "Luz_Fria", "Pantalla_Arcade")))
        # glass display counter with phones
        cw = min(w * 0.6, 3.0)
        counter = fits(1.75)
        if counter:
            fbox(a, l, sm, 0, back + 1.2, cw, 0.9, 0.55, "Marco")
            fbox(glass_acc, l, sm, 0.9, back + 1.2, cw, 0.25, 0.55, "Vidrio")
        for b in range(int(cw / 0.3)):
            mn = RNG.choice(("Luz_TV", "Cartel_A", "Pantalla_Arcade"))
            if counter:
                fbox(a, l, sm - cw / 2 + 0.15 + b * 0.3, 0.9, back + 1.4, 0.08, 0.15, 0.03, mn)
        person2(people, P(l, sm + 0.5, 0, back + 0.75), l.n, shirt())
        if RNG.random() < 0.6:
            look = shirt()
            if fits(2.1):
                person2(people, P(l, sm - 0.6, 0, back + 1.85), -l.n, look)
    elif kind == "arcade":
        n = max(1, int((w - 0.4) / 0.85))
        for k in range(n):
            ps = s0 + 0.45 + k * 0.85
            fbox(a, l, ps, 0, back + 0.05, 0.7, 1.85, 0.7, "Maquina")
            fbox(a, l, ps, 1.85, back + 0.05, 0.7, 0.25, 0.75, RNG.choice(("Neon_Magenta", "Neon_Cian", "Neon_Violeta")))
            fquad(a, l, ps, 1.1, back + 0.76, 0.55, 0.55, "Pantalla_Arcade")
            fbox(a, l, ps, 0.9, back + 0.75, 0.6, 0.08, 0.25, "Marco")
            if RNG.random() < 0.5:
                look = shirt()
                if fits(1.6):
                    person2(people, P(l, ps, 0, back + 1.35), -l.n, look)
    elif kind == "karaoke":
        fquad(a, l, sm, 0.9, back + 0.01, min(w - 0.6, 2.6), 1.5, "LED_Anuncio")
        sofa = min(1.6, D - 0.35)
        for sd in (-1, 1):
            fbox(a, l, sm + sd * (w / 2 - 0.5), 0, back + 0.1, 0.8, 0.45, sofa, "Terciopelo")
            fbox(a, l, sm + sd * (w / 2 - 0.5), 0.45, back + 0.1, 0.8, 0.5, 0.2, "Terciopelo")
        a.sphere(P(l, sm, h - 0.45, -D * 0.5), 0.2, "Acero", seg=12, rings=8)
        for k in range(3):
            at = back + 1.3 + RNG.uniform(-0.2, 0.2)
            look = shirt()
            if fits(1.75):
                person2(people, P(l, sm - 0.8 + k * 0.8, 0, at), -l.n, look)
        fbox(a, l, sm, h - 0.1, -D + 0.05, w - 0.1, 0.05, 0.05, "Neon_Magenta")
    elif kind == "libros":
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
        table = fits(2.0)
        if table:
            fbox(a, l, sm, 0, back + 1.3, min(w * 0.5, 2.0), 0.85, 0.7, "Madera")
        for k in range(6):
            bh = 0.06 * RNG.randint(1, 4)
            mn = RNG.choice(("Ropa_1", "Ropa_2", "Ropa_3", "Cartel_C"))
            if table:
                fbox(a, l, sm - 0.6 + k * 0.24, 0.85, back + 1.35, 0.18, bh, 0.26, mn)
        person2(people, P(l, sm + 0.8, 0, back + 0.8), -l.n, shirt())
    elif kind == "vinilos":
        # album covers on the back wall, crates of records, a turntable counter
        for row in range(3):
            for k in range(int((w - 0.4) / 0.42)):
                fquad(a, l, s0 + 0.4 + k * 0.42, 1.0 + row * 0.45, back + 0.01, 0.34, 0.34,
                      RNG.choice(("Cartel_A", "Cartel_B", "Cartel_C", "Ropa_2", "Ropa_3")))
        for c in range(max(1, int((w - 1.0) / 0.9))):
            cs = s0 + 0.7 + c * 0.9
            if fits(1.85):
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
            chairs = fits(2.1)
            if chairs:
                fbox(a, l, cs, 0.42, back + 1.6, 0.48, 0.06, 0.48, "Acero")
                fbox(a, l, cs, 0.48, back + 1.82, 0.48, 0.45, 0.05, "Acero")
                for e in (-0.2, 0.2):
                    fbox(a, l, cs + e, 0, back + 1.6, 0.04, 0.42, 0.04, "Acero")
            if RNG.random() < 0.4:
                look = shirt()
                if chairs:
                    person2(people, P(l, cs, 0.08, back + 1.7), -l.n, look, seated=True)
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
        if fits(2.0):
            fbox(a, l, sm, 0, back + 1.4, min(w * 0.4, 1.4), 0.78, 0.6, "Madera")
        if fits(1.25):
            person2(people, P(l, sm - 0.4, 0, back + 1.0), l.n, "Ropa_0")
        look = shirt()
        if fits(2.3):
            person2(people, P(l, sm + 0.2, 0.1, back + 1.9), -l.n, look, seated=True)
    elif kind == "cine":
        n = max(1, int((w - 0.4) / 1.2))
        for k in range(n):
            ps = s0 + 0.6 + k * 1.2
            # 3 mm off the wall: the frame's back face sat in a wall's plane (z-fighting through the window)
            fbox(a, l, ps, 0.7, back + 0.003, 1.0, 1.6, 0.08, "Laton")
            fquad(a, l, ps, 0.78, back + 0.088, 0.86, 1.44, RNG.choice(("Cartel_A", "Cartel_B", "Cartel_C")))
        # velvet rope stanchions
        for k in range(4):
            p = P(l, s0 + 0.5 + k * (w - 1.0) / 3, 0, -D * 0.45)
            a.cyl(p, 0.035, 0.95, "Laton", seg=8)
            a.sphere(p + Z * 0.98, 0.05, "Laton", seg=6, rings=4)
        fbox(a, l, sm, 0.75, -D * 0.45, w - 1.0, 0.04, 0.04, "Terciopelo")
        person2(people, P(l, sm + 0.3, 0, -D * 0.25), -l.n, shirt())


def ground_floor(l):
    global eviction_posters, interior, people, glass_acc
    if l.zone in TOWER:
        sk = "Muro_Hotel" if l.zone == "Hotel Insomnio" else "Muro_Cine"
        fquad(fac, l, 0, 0, 0.01, l.L, WALL_H, sk)
        fbox(fac, l, 0, 0, 0, l.L, 0.25, 0.04, "Marco")
        fbox(fac, l, 0, 1.0, 0, l.L, 0.06, 0.04, "Laton")
        fbox(fac, l, 0, 3.75, 0, l.L, 0.25, 0.1, "Laton")
        # panelled wainscot
        for k in range(int(l.L / 0.9)):
            fbox(fac, l, -l.L / 2 + 0.45 + k * 0.9, 0.3, 0.01, 0.7, 0.6, 0.03, "Madera")
        sc = "Neon_Ambar" if l.zone == "Hotel Insomnio" else "Neon_Cian"
        for k in range(int(l.L // 3.5)):
            s = -l.L / 2 + 1.75 + k * 3.5
            fbox(fac, l, s, 2.1, 0, 0.18, 0.5, 0.14, "Laton")
            fac.cyl(P(l, s, 2.35, 0.14), 0.09, 0.3, sc, seg=10)
        return
    if l.L < 2.6:
        skin(l, [], l.zone)
        return
    L = l.L
    names = SHOPS[l.zone]
    name, kind = names[shop_i[l.zone] % len(names)]
    shop_i[l.zone] += 1
    inner = L - 0.6
    door_w = 1.3
    door_s = RNG.choice((-1, 1)) * (inner / 2 - door_w / 2 - 0.2)
    D = min(3.2, avail_depth(l))
    rest_l = -inner / 2 if door_s > 0 else door_s + door_w / 2 + 0.15
    rest_r = door_s - door_w / 2 - 0.15 if door_s > 0 else inner / 2
    ww = rest_r - rest_l
    ws = (rest_l + rest_r) / 2
    deep = kind != "cerrada" and D >= 1.0
    if kind == "cerrada" or not deep:
        hole = (-inner / 2, inner / 2, 0, 2.7)
        skin(l, [hole], l.zone)
        if kind == "cerrada":
            fquad(fac, l, 0, 0.0, 0.0, inner, 2.7, "Luz_Tenue")
            h = RNG.uniform(1.4, 2.4)
            fquad(fac, l, 0, 2.7 - h, 0.06, inner, h, "Persiana")
            for b in range(int(h / 0.1)):
                fbox(fac, l, 0, 2.7 - 0.1 * (b + 1), 0.06, inner, 0.02, 0.02, "Marco")
            fbox(fac, l, 0, 2.7 - h - 0.06, 0.05, inner + 0.05, 0.08, 0.06, "Acero")
            fbox(fac, l, 0, 2.7, 0, inner + 0.2, 0.3, 0.3, "Persiana")
            if RNG.random() < 0.5:   # graffiti tag strip
                fquad(fac, l, RNG.uniform(-inner / 4, inner / 4), 0.6, 0.085, min(1.6, inner * 0.5), 0.5,
                      RNG.choice(("Cartel_A", "Cartel_B")))
        else:
            fquad(fac, l, 0, 0.0, 0.0, inner, 2.7, {"comida": "Luz_Calida", "tech": "Luz_Fria"}.get(kind, "Vidrio_Oscuro"))
    else:
        holes = [(door_s - door_w / 2, door_s + door_w / 2, 0, 2.55)]
        if ww > 0.6:
            holes.append((rest_l, rest_r, 0.5, 2.6))
        skin(l, holes, l.zone)
        hroom = 2.95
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
            RNG.setstate(after)
        # door: frame, glass leaf, handle, step
        fbox(fac, l, door_s - door_w / 2 - 0.06, 0, 0, 0.12, 2.62, 0.14, "Marco")
        fbox(fac, l, door_s + door_w / 2 + 0.06, 0, 0, 0.12, 2.62, 0.14, "Marco")
        fbox(fac, l, door_s, 2.55, 0, door_w + 0.24, 0.12, 0.14, "Marco")
        fbox(fac, l, door_s, 0, -0.02, door_w, 0.1, 0.04, "Marco")
        fbox(fac, l, door_s, 2.0, -0.02, door_w, 0.06, 0.04, "Marco")
        fquad(glass_acc, l, door_s, 0.1, 0.0, door_w - 0.06, 2.4, "Vidrio")
        fac.cyl(P(l, door_s + RNG.choice((-1, 1)) * (door_w / 2 - 0.15), 0.85, 0.06), 0.02, 0.5, "Acero", seg=6)
        if ww > 0.6:
            fbox(fac, l, ws, 0.38, 0, ww + 0.1, 0.12, 0.12, "Marco")   # sill (was 28 cm deep at knee height)
            fbox(fac, l, ws, 2.6, 0, ww + 0.1, 0.1, 0.12, "Marco")
            nmull = int(ww // 1.6)
            for m in range(nmull):
                fbox(fac, l, rest_l + ww * (m + 1) / (nmull + 1), 0.5, 0, 0.06, 2.1, 0.08, "Marco")
            fquad(glass_acc, l, ws, 0.5, 0.0, ww, 2.1, "Vidrio")
            if kind == "comida":
                # menu on a stand inside the window and vinyl lettering
                fquad(fac, l, rest_l + 0.45, 1.0, -0.03, 0.55, 0.8, "Cartel_Papel")
            if kind == "karaoke":
                for dz in (0.0, 2.62):
                    fbox(signs, l, door_s, dz, 0.04, door_w + 0.5, 0.06, 0.05, "Neon_Magenta")
                for ds in (-1, 1):
                    fbox(signs, l, door_s + ds * (door_w / 2 + 0.22), 0, 0.04, 0.06, 2.68, 0.05, "Neon_Magenta")
    # awning (toldo) over food shops, above head height: scalloped edge
    if kind == "comida" and l.zone != "Pasaje del Cine":
        aw = min(inner, 6)
        tm = "Toldo_Rojo" if RNG.random() < 0.6 else "Toldo_Magenta"
        a0 = P(l, -aw / 2, 2.95, 0.0)
        a1 = P(l, aw / 2, 2.95, 0.0)
        b0 = P(l, -aw / 2, 2.55, 1.0)
        b1 = P(l, aw / 2, 2.55, 1.0)
        fac.poly([b0, b1, a1, a0], tm)
        fac.poly([a0, a1, b1, b0], tm)
        n = int(aw / 0.3)
        for k in range(n):
            s = -aw / 2 + (k + 0.5) * aw / n
            pa = P(l, s - aw / n / 2, 2.55, 1.0)
            pb = P(l, s + aw / n / 2, 2.55, 1.0)
            pc = P(l, s, 2.35, 1.0)
            fac.poly([pa, pb, pc], tm)
            fac.poly([pc, pb, pa], tm)
        for sd in (-1, 1):
            fac.cyl(P(l, sd * aw / 2, 2.55, 1.0), 0.015, 0.42, "Acero", seg=4, axis=(Z * 0.4 - l.n).normalized())
    # lintel sign at door height with neon outline and brackets
    sw = min(inner - 0.2, 7.0)
    fbox(signs, l, 0, 3.0, 0.0, sw, 0.7, 0.18, "Letrero_Base")
    nm = door_sign_mat(l)
    for dz in (2.98, 3.68):
        fbox(signs, l, 0, dz, 0.17, sw + 0.04, 0.03, 0.03, nm)
    for sd in (-1, 1):
        fbox(signs, l, sd * (sw / 2 + 0.005), 2.98, 0.17, 0.03, 0.73, 0.03, nm)
    ftext(l, name, 0, 3.35, 0.2, 0.42, nm, maxw=sw - 0.3)
    # gooseneck lamps over the sign
    for sd in (-1, 1):
        if sw > 2.5:
            p = P(l, sd * sw / 3, 3.85, 0.0)
            fac.cyl(p, 0.025, 0.45, "Marco", seg=6, axis=l.n)
            fac.sphere(P(l, sd * sw / 3, 3.8, 0.45), 0.1, "Marco", seg=8, rings=4, sz=0.6)
            fac.sphere(P(l, sd * sw / 3, 3.74, 0.45), 0.05, "Bombilla", seg=6, rings=4)
    # small projecting sign above the door
    if RNG.random() < 0.45 and L >= 4:
        ps = door_s
        p0 = P(l, ps, 3.85, 0.0)
        fbox(signs, l, ps, 3.9, 0.0, 0.05, 0.05, 0.85, "Acero")
        fbox(signs, l, ps, 3.25, 0.25, 0.06, 0.6, 0.55, "Letrero_Base")
        for hd in (0.3, 0.75):   # hangers: the board hung 5 cm under its arm with nothing holding it
            fbox(signs, l, ps, 3.84, hd, 0.02, 0.07, 0.02, "Acero")
        word = name.split(" ")[0]
        for sd in (1, -1):
            text(word, P(l, ps + sd * 0.04, 3.55, 0.525), l.t * sd, 0.14, nm, COLL["Anuncios"], maxw=0.48,
                 name="Banderin_" + word)
    # Prisma: tall magenta blade signs
    if l.zone == "Calle Prisma" and L >= 4.5 and RNG.random() < 0.65:
        first = name.split(" ")[0]
        word = first if len(first) <= 8 else {"karaoke": "KARAOKE", "comida": "FIDEOS", "tech": "MÓVILES",
                                                "libros": "LIBROS", "arcade": "ARCADE"}.get(kind, "PRISMA")
        hh = 0.62 * len(word) + 0.6
        bs = RNG.choice((-1, 1)) * (L / 2 - 0.7)
        z0 = 4.7
        fbox(signs, l, bs, z0, 0.0, 0.22, hh, 1.0, "Letrero_Base")
        for dz in (z0 - 0.06, z0 + hh):
            fbox(signs, l, bs, dz, 0.0, 0.26, 0.06, 1.04, "Neon_Magenta")
        fbox(signs, l, bs, z0, 1.0, 0.26, hh, 0.05, "Neon_Magenta")
        # bulb chaser along the front edge
        for k in range(int(hh / 0.25)):
            signs.sphere(P(l, bs, z0 + 0.12 + k * 0.25, 1.08), 0.04, "Bombilla", seg=6, rings=4)
        for k in range(3):
            fbox(signs, l, bs, z0 + 0.3 + k * (hh - 0.6) / 2, 0.0, 0.08, 0.06, 0.25, "Acero")
        vert = "\n".join(word)
        for sd in (1, -1):
            loc = P(l, bs + sd * 0.12, z0 + hh / 2, 0.52)
            text(vert, loc, l.t * sd, 0.5, "Neon_Magenta", COLL["Anuncios"], name="Bandera_" + word)
    # Pasaje: marquees from Z 4.5 with the sign above them
    if l.zone == "Pasaje del Cine" and L >= 4.5:
        mw = L - 1.0
        col = RNG.choice(("Neon_Cian", "Neon_Violeta"))
        fbox(signs, l, 0, 4.5, 0.0, mw, 0.75, 1.6, "Letrero_Base")
        fquad(signs, l, 0, 4.5, 1.61, mw, 0.75, "Cartel_Papel")
        fbox(signs, l, 0, 4.47, 1.55, mw + 0.06, 0.06, 0.1, col)
        fbox(signs, l, 0, 5.22, 1.55, mw + 0.06, 0.06, 0.1, col)
        # chaser bulbs on the underside rim and soffit lamps
        for k in range(int(mw / 0.3)):
            signs.sphere(P(l, -mw / 2 + 0.15 + k * 0.3, 4.45, 1.5), 0.045, "Bombilla", seg=6, rings=4)
        p = [P(l, -mw / 2 + 0.1, 4.49, 0.1), P(l, mw / 2 - 0.1, 4.49, 0.1), P(l, mw / 2 - 0.1, 4.49, 1.4),
             P(l, -mw / 2 + 0.1, 4.49, 1.4)]
        signs.poly(p[::-1], "Luz_Tenue")   # faces down, seen from the street
        for k in range(int(mw / 0.8)):
            signs.cyl(P(l, -mw / 2 + 0.4 + k * 0.8, 4.47, 0.75), 0.1, 0.02, "Bombilla", seg=10)
        # tie rods to the wall
        for sd in (-1, 1):
            a_ = P(l, sd * mw / 3, 5.25, 1.5)
            b_ = P(l, sd * mw / 3, 7.0, 0.0)
            signs.cyl(a_, 0.025, (b_ - a_).length, "Acero", seg=6, axis=(b_ - a_).normalized())
        title = RNG.choice(("HOY 21:00 · BARRIO SIN SUEÑO", "EL GATO DEL NOVENO", "LA ÓRBITA DE ELISA",
                            "ESTRENO · DESVELO", "CICLO CINE INSÓLITO"))
        ftext(l, title, 0, 4.87, 1.64, 0.36, "Tinta", maxw=mw - 0.3)
        rw = min(mw, 6)
        fbox(signs, l, 0, 5.4, 0.0, rw, 1.1, 0.3, "Letrero_Base")
        ftext(l, name, 0, 5.95, 0.32, 0.75, col, maxw=rw - 0.3)
    # Eviction notices pasted near doors (paper)
    if RNG.random() < 0.18 and kind != "cerrada":
        ps = -door_s * 0.2
        fquad(fac, l, ps, 1.3, 0.05, 0.45, 0.6, "Cartel_Papel")
        ftext(l, "AVISO DE\nDESALOJO", ps, 1.75, 0.07, 0.07, "Tinta_Roja")
        eviction_posters += 1


for l in lots:
    upper_floors(l)
    ground_floor(l)

# Overhead cables strung between facing facades in Calle Prisma (red paper lanterns) and
# Pasaje del Cine (warm bulbs), high above the players.
overhead = Acc()


def catenary(a, b, sag, seg=12):
    pts = []
    for k in range(seg + 1):
        u = k / seg
        pts.append(a.lerp(b, u) - Z * (sag * 4 * u * (1 - u)))
    for k in range(seg):
        d = pts[k + 1] - pts[k]
        overhead.cyl(pts[k], 0.012, d.length, "Cable", seg=4, cap=False, axis=d.normalized())
    return pts


def wall_at(i, j):
    return not is_walk(i, j)


for zn, lamp in (("Calle Prisma", "lantern"), ("Pasaje del Cine", "bulb")):
    for (x0, y0, x1, y1) in G["zones"][zn]:
        w_, h_ = x1 - x0, y1 - y0
        if w_ <= 8 and h_ > w_:
            spans = [(Vector((x0, y + 0.5, 0)), Vector((x1, y + 0.5, 0)))
                     for y in range(int(y0) + 1, int(y1) - 1, 3)
                     if wall_at(int(x0) - 1, y) and wall_at(int(x1), y)]
        elif h_ <= 8:
            spans = [(Vector((x + 0.5, y0, 0)), Vector((x + 0.5, y1, 0)))
                     for x in range(int(x0) + 1, int(x1) - 1, 3)
                     if wall_at(x, int(y0) - 1) and wall_at(x, int(y1))]
        else:
            spans = []
        for (a, b) in spans:
            z = RNG.uniform(6.2, 7.6)
            pts = catenary(a + Z * z, b + Z * (z + RNG.uniform(-0.4, 0.4)), RNG.uniform(0.5, 0.9))
            L = (b - a).length
            step = 0.9 if lamp == "lantern" else 0.45
            for k in range(1, int(L / step)):
                u = k * step / L
                q = a.lerp(b, u) + Z * z - Z * (0.7 * 4 * u * (1 - u))
                if lamp == "lantern":
                    overhead.cyl(q - Z * 0.18, 0.006, 0.18, "Cable", seg=4, cap=False)
                    overhead.sphere(q - Z * 0.42, 0.17, RNG.choice(("Farol_Rojo", "Farol_Rojo", "Neon_Ambar")),
                                    seg=10, rings=6, sz=1.3)
                    overhead.cyl(q - Z * 0.22, 0.09, 0.03, "Marco", seg=8)
                else:
                    overhead.sphere(q - Z * 0.08, 0.05, "Bombilla", seg=6, rings=4)
build(overhead, "Cables_Farolillos", COLL["Props"])

# ------------------------------------------------------------------ special facades
# Landmark: coral four-point star on cobalt LED, high on the plaza's north facade.
l = landmark
z0 = WALL_H + FLOOR_H + 0.4
lh = 5 * FLOOR_H - 0.8
lw = min(l.L - 1.0, 8.0)
d = led_panel(l, 0, z0, lw, lh, "LED_Cobalto")
star(signs, P(l, 0, z0 + lh / 2, d + 0.01), -l.t, Z, min(lw, lh) * 0.44, min(lw, lh) * 0.1, "Neon_Coral")
# LED dot grid suggestion
for k in range(1, int(lw / 0.5)):
    fquad(signs, l, -lw / 2 + k * 0.5, z0, d + 0.005, 0.02, lh, "Marco")
# Operator ad (west side of the plaza) and the eviction notice (east side): same seal.
for l, mn, title, sub in ((ad, "LED_Anuncio", "VIVE DESPIERTO", "NÁCAR-9 NUNCA DUERME"),
                          (evict, "LED_Desalojo", "AVISO DE DESALOJO", "UNIDAD 38 · PLAZO 30 DÍAS")):
    z0 = WALL_H + FLOOR_H + 0.3
    ph = 2 * FLOOR_H - 0.6
    pw = min(l.L - 1.2, 7.0)
    d = led_panel(l, 0, z0, pw, ph, mn)
    ftext(l, title, 0, z0 + ph - 0.9, d + 0.02, 0.8, "Neon_Blanco", maxw=pw - 0.6)
    ftext(l, sub, 0, z0 + ph - 1.75, d + 0.02, 0.35, "Neon_Blanco", maxw=pw - 0.6)
    seal(l, 0, z0 + 1.6, d + 0.02, 0.55)

# Spawn towers: big signs facing the access routes.
hr = G["zones"]["Hotel Insomnio"][0]
cr_ = G["zones"]["Cine Lumen"][0]
htop = WALL_H + TOWER["Hotel Insomnio"][0] * FLOOR_H + 0.8
ctop = WALL_H + TOWER["Cine Lumen"][0] * FLOOR_H + 0.8
east = Vector((1, 0, 0))
west = Vector((-1, 0, 0))
# Hotel: amber letters on a board standing on the tower's east roof edge, plus the crescent moon.
x = hr[2] - 0.2
zb = htop + 0.9
signs.abox(x, 28.5, zb, x + 0.25, 35.5, zb + 4.2, "Letrero_Base")
for yy in (29.0, 32.0, 35.0):
    signs.abox(x + 0.04, yy - 0.08, htop, x + 0.2, yy + 0.08, zb, "Acero")           # legs
    signs.abox(x - 1.0, yy - 0.06, htop, x - 0.86, yy + 0.06, zb + 2.0, "Acero")     # back strut
    signs.abox(x - 1.0, yy - 0.05, zb + 1.9, x, yy + 0.05, zb + 2.0, "Acero")        # tie
text("HOTEL", Vector((x + 0.27, 32, zb + 3.3)), east, 1.1, "Neon_Ambar", COLL["Anuncios"])
text("INSOMNIO", Vector((x + 0.27, 32, zb + 1.7)), east, 1.25, "Neon_Ambar", COLL["Anuncios"], maxw=6.6)
for k in range(14):
    u0 = math.radians(60 + k * 17)
    u1 = math.radians(60 + (k + 1) * 17)
    mc = Vector((x + 0.27, 34.6, zb + 0.6))   # 2 cm off the board's face (x + 0.25): on it, not floating
    def mp(u, r):
        return mc + Vector((0, math.cos(u) * r, math.sin(u) * r))
    signs.poly([mp(u0, 0.5), mp(u1, 0.5), mp(u1, 0.65), mp(u0, 0.65)][::-1], "Neon_Ambar")
# Cinema: cyan marquee board standing on the tower's west roof edge.
x = cr_[0] + 0.2
zb = ctop + 0.9
signs.abox(x - 0.25, 28.0, zb, x, 36.0, zb + 3.6, "Letrero_Base")
for yy in (28.5, 32.0, 35.5):
    signs.abox(x - 0.2, yy - 0.08, ctop, x - 0.04, yy + 0.08, zb, "Acero")
    signs.abox(x + 0.86, yy - 0.06, ctop, x + 1.0, yy + 0.06, zb + 1.8, "Acero")
    signs.abox(x, yy - 0.05, zb + 1.7, x + 1.0, yy + 0.05, zb + 1.8, "Acero")
text("CINE", Vector((x - 0.27, 32, zb + 2.8)), west, 1.0, "Neon_Cian", COLL["Anuncios"], maxw=7.4)  # board spans y 28-36
text("LUMEN", Vector((x - 0.27, 32, zb + 1.2)), west, 1.5, "Neon_Cian", COLL["Anuncios"])
signs.abox(x - 0.4, 28.0, zb - 0.1, x - 0.25, 36.0, zb, "Neon_Cian")
star(signs, Vector((x - 0.27, 32, zb + 4.4)), Vector((0, -1, 0)), Z, 0.9, 0.18, "Neon_Cian")  # on the board (face x - 0.25)

# ------------------------------------------------------------------ refuge interiors
props = Acc()
# Hotel Insomnio lobby (west): reception desk against the west wall, amber sign, rug, sofas.
props.abox(3.5, 29.4, 0, 4.7, 34.6, 1.1, "Madera")
props.abox(3.4, 29.3, 1.1, 4.85, 34.7, 1.18, "Laton")
props.abox(3.0, 28.6, 0, 3.15, 35.4, 3.6, "Madera")  # key cabinet back
for r_ in range(4):
    for c_ in range(10):
        props.abox(3.15, 29.0 + c_ * 0.62, 1.6 + r_ * 0.45, 3.3, 29.5 + c_ * 0.62, 1.95 + r_ * 0.45, "Marco")
text("HOTEL INSOMNIO", Vector((3.22, 32, 3.72)), east, 0.5, "Neon_Ambar", COLL["Anuncios"], name="Recepcion_Rotulo")
props.abox(5.2, 28.0, 0, 11.6, 36.0, 0.03, "Terciopelo")  # rug
# sofas against the east wall (they stood in the two exits to the elbow lobbies)
for y0 in (29.0, 33.0):
    # back 2.5 cm off the wall frame (x 13.0) and inside the wood panels (x 12.96-12.99): no shared plane
    props.abox(12.15, y0, 0, 12.975, y0 + 2.0, 0.45, "Terciopelo")
    props.abox(12.8, y0, 0.45, 12.975, y0 + 2.0, 0.95, "Terciopelo")
    COLLIDE.append((12.15, y0, 13.0, y0 + 2.0, 0.95))
COLLIDE.append((3.0, 28.6, 3.3, 35.4, 3.6))  # key cabinet
props.abox(7.85, 31.85, 3.3, 8.15, 32.15, 4.0, "Laton")  # chandelier
props.abox(7.4, 31.4, 2.95, 8.6, 32.6, 3.3, "Luz_Calida")
# Cine Lumen lobby (east): candy counter against the east wall, cyan sign, posters, red sofas.
props.abox(91.3, 29.4, 0, 92.5, 34.6, 1.1, "Marmol")
props.abox(91.15, 29.3, 1.1, 92.6, 34.7, 1.16, "Laton")
props.abox(92.75, 29.0, 0, 92.98, 35.0, 3.0, "Maquina")  # shuttered stand behind
for k in range(14):
    props.abox(92.6, 29.1 + k * 0.42, 1.25, 92.75, 29.3 + k * 0.42, 2.8, "Persiana")
# flat lettering 1 cm off the lobby's east wall (x 93): at 92.85 it hung 15 cm in front of it
text("CINE LUMEN", Vector((92.99, 32, 3.55)), west, 0.5, "Neon_Cian", COLL["Anuncios"], name="Vestibulo_Rotulo")
# red sofas: two beside the counter, two against the west wall (two used to stand in the exits)
for y in (27.2, 36.8):
    y0_, y1_ = (y - 0.45 if y < 30 else y - 0.4), y + 0.4
    props.abox(89.8, y0_, 0, 91.2, y1_, 0.75, "Terciopelo")
    COLLIDE.append((89.8, y0_, 91.2, y1_, 0.75))
for y0 in (28.6, 33.4):
    props.abox(83.0, y0, 0, 83.85, y0 + 2.0, 0.45, "Terciopelo")
    props.abox(83.0, y0, 0.45, 83.2, y0 + 2.0, 0.95, "Terciopelo")
    COLLIDE.append((83.0, y0, 83.85, y0 + 2.0, 0.95))
COLLIDE.append((92.6, 29.0, 93.0, 35.0, 3.0))  # shuttered stand behind the counter
# posters on the stretches of wall that exist (the old ones hung in the exits)
for y, s_ in ((26.05, 1), (37.95, -1)):
    for xx in (90.3, 91.9):
        props.abox(xx - 0.6, y if s_ > 0 else y - 0.12, 1.0, xx + 0.6, (y + 0.12) if s_ > 0 else y, 2.7, "Laton")
        props.abox(xx - 0.52, y + 0.12 * s_ if s_ > 0 else y - 0.13, 1.08, xx + 0.52,
                   y + 0.13 if s_ > 0 else y - 0.12, 2.62, RNG.choice(("Cartel_A", "Cartel_B", "Cartel_C")))
props.abox(87.7, 31.7, 3.3, 88.3, 32.3, 3.6, "Neon_Cian")
props.abox(87.97, 31.97, 3.6, 88.03, 32.03, 4.0, "Laton")  # its rod (it floated under the ceiling)
# Hotel extras: brass luggage cart, potted palms, armchairs, framed painting, desk bell.
for (px, py) in ((12.2, 26.8), (12.2, 37.2), (3.8, 27.2), (3.8, 36.8)):
    COLLIDE.append((px - 0.3, py - 0.3, px + 0.3, py + 0.3, 1.7))
    props.cyl(Vector((px, py, 0)), 0.28, 0.5, "Maceta", seg=12)
    props.cyl(Vector((px, py, 0.5)), 0.05, 1.2, "Tronco", seg=6)
    for k in range(8):
        a = k * math.pi / 4
        d = Vector((math.cos(a), math.sin(a), 0))
        base = Vector((px, py, 1.7))
        tipp = base + d * 0.75 - Z * 0.35
        side = d.cross(Z) * 0.12
        props.poly([base, tipp + side, tipp, tipp - side], "Hoja")
        props.poly([tipp - side, tipp, tipp + side, base], "Hoja")
cart = Vector((5.0, 27.4, 0))
COLLIDE.append((4.45, 27.05, 5.55, 27.75, 1.7))
props.abox(cart.x - 0.5, cart.y - 0.3, 0.15, cart.x + 0.5, cart.y + 0.3, 0.2, "Laton")
for dx in (-0.45, 0.45):
    props.cyl(cart + Vector((dx, 0, 0.2)), 0.025, 1.5, "Laton", seg=8)
props.cyl(cart + Vector((-0.45, 0, 1.7)), 0.025, 0.9, "Laton", seg=8, axis=Vector((1, 0, 0)))
for k in range(3):
    props.abox(cart.x - 0.35 + k * 0.25, cart.y - 0.2, 0.2, cart.x - 0.15 + k * 0.25, cart.y + 0.2,
               0.55 + k * 0.1, RNG.choice(("Terciopelo", "Madera", "Oxido")))
COLLIDE.append((4.55, 36.5, 6.85, 37.3, 1.0))
for k, (px, py) in enumerate(((5.0, 36.9), (6.4, 36.9))):
    props.abox(px - 0.45, py - 0.4, 0.0, px + 0.45, py + 0.4, 0.45, "Terciopelo")
    props.abox(px - 0.45, py + 0.25, 0.45, px + 0.45, py + 0.4, 1.0, "Terciopelo")
props.abox(3.0, 26.4, 1.6, 3.06, 28.2, 2.8, "Laton")
props.abox(3.06, 26.5, 1.7, 3.08, 28.1, 2.7, "Cartel_C")
props.cyl(Vector((4.2, 33.6, 1.18)), 0.07, 0.05, "Laton", seg=10)
props.sphere(Vector((4.2, 33.6, 1.24)), 0.06, "Laton", seg=8, rings=4, sz=0.7)
props.abox(4.0, 30.6, 1.18, 4.3, 31.1, 1.45, "Marco")
props.abox(4.02, 30.65, 1.2, 4.04, 31.05, 1.43, "Luz_TV")
person2(people, Vector((3.75, 29.0, 0)), Vector((1, 0, 0)), "Terciopelo")
COLLIDE.append((3.45, 28.7, 4.05, 29.3, 1.8))
# Cinema extras: popcorn machine, glass candy displays, stanchions with velvet rope.
props.abox(92.2, 34.9, 0, 92.9, 35.6, 0.9, "Neon_Rojo")
COLLIDE.append((92.2, 34.9, 92.9, 35.6, 1.85))
COLLIDE.append((90.6, 29.25, 90.8, 34.75, 1.0))   # stanchions and rope
props.abox(92.25, 34.95, 0.9, 92.85, 35.55, 1.7, "Vidrio_Oscuro")
props.abox(92.255, 34.955, 0.9, 92.845, 35.545, 1.2, "Cortina_Ambar")   # 5 mm inside the glass (was coplanar)
props.abox(92.2, 34.9, 1.7, 92.9, 35.6, 1.85, "Neon_Rojo")
for k in range(6):
    # lit candy displays on the counter's front (x 91.3); they sat 15 cm inside the marble, unseen
    props.abox(91.27, 29.6 + k * 0.82, 0.3, 91.295, 30.3 + k * 0.82, 0.95,
               RNG.choice(("Cartel_A", "Cartel_B", "Cartel_C", "Luz_Calida")))
person2(people, Vector((91.85, 28.85, 0)), Vector((-1, 0, 0)), "Ropa_1")
COLLIDE.append((91.55, 28.55, 92.15, 29.15, 1.8))
for k in range(5):
    p = Vector((90.7, 29.3 + k * 1.35, 0))
    props.cyl(p, 0.18, 0.04, "Laton", seg=12)
    props.cyl(p, 0.035, 0.95, "Laton", seg=8)
    props.sphere(p + Z * 0.98, 0.05, "Laton", seg=6, rings=4)
    if k < 4:
        a = p + Z * 0.8
        b = p + Vector((0, 1.35, 0.8))
        mid = (a + b) / 2 - Z * 0.15
        props.cyl(a, 0.025, (mid - a).length, "Terciopelo", seg=6, cap=False, axis=(mid - a).normalized())
        props.cyl(mid, 0.025, (b - mid).length, "Terciopelo", seg=6, cap=False, axis=(b - mid).normalized())
build(props, "Refugios_Mobiliario", COLL["Props"])

# Cover dressing: kiosks / billboards (2.4 m) and planters / benches (1 m), skinned 2 cm over the collision.
dress = Acc()
for r in G["high_2p4m"]:
    x0, y0, x1, y1 = r[0] - 0.02, r[1] - 0.02, r[2] + 0.02, r[3] + 0.02
    dress.abox(x0, y0, 0, x1, y1, 0.3, "Marco")
    dress.abox(x0 + 0.01, y0 + 0.01, 0.3, x1 - 0.01, y1 - 0.01, 2.0, "Letrero_Base")
    # lit posters inset on the four sides (kiosk / billboard)
    for (px0, py0, px1, py1, nx, ny) in ((x0, y0, x1, y0, 0, -1), (x1, y0, x1, y1, 1, 0),
                                         (x1, y1, x0, y1, 0, 1), (x0, y1, x0, y0, -1, 0)):
        e = 0.012
        a0 = Vector((px0 + nx * e, py0 + ny * e, 0.45))
        a1 = Vector((px1 + nx * e, py1 + ny * e, 0.45))
        dv = (a1 - a0)
        a0 += dv * 0.08
        a1 -= dv * 0.08
        dress.poly([a0, a1, a1 + Z * 1.4, a0 + Z * 1.4], RNG.choice(("Cartel_A", "Cartel_B", "Cartel_C")))
    dress.abox(x0 - 0.08, y0 - 0.08, 2.0, x1 + 0.08, y1 + 0.08, 2.08, "Neon_Magenta" if r[1] > 40 else "Neon_Cian")
    dress.abox(x0 - 0.1, y0 - 0.1, 2.08, x1 + 0.1, y1 + 0.1, 2.42, "Letrero_Base")
    dress.abox(x0 - 0.35, y0 - 0.35, 2.42, x1 + 0.35, y1 + 0.35, 2.5, "Acero")
    for (px, py) in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
        dress.cyl(Vector((px, py, 0.3)), 0.04, 2.1, "Acero", seg=8)
    # chaser bulbs under the canopy edge
    for k in range(int((x1 - x0) / 0.3)):
        for yy in (y0 - 0.33, y1 + 0.33):
            dress.sphere(Vector((x0 + 0.15 + k * 0.3, yy, 2.4)), 0.035, "Bombilla", seg=6, rings=4)
    # antenna + little rooftop sign
    dress.cyl(Vector(((x0 + x1) / 2, (y0 + y1) / 2, 2.5)), 0.02, 0.6, "Acero", seg=6)
for r in G["low_1m"]:
    x0, y0, x1, y1 = r[0] - 0.02, r[1] - 0.02, r[2] + 0.02, r[3] + 0.02
    dress.abox(x0, y0, 0, x1, y1, 0.75, "Muro_Crema")
    dress.abox(x0 - 0.04, y0 - 0.04, 0.75, x1 + 0.04, y1 + 0.04, 0.82, "Marco")
    dress.abox(x0 + 0.1, y0 + 0.1, 0.78, x1 - 0.1, y1 - 0.1, 0.8, "Tronco")
    # shrubs, kept below 1.25 m so the cover still reads as low
    nx_, ny_ = max(1, int((x1 - x0) / 0.5)), max(1, int((y1 - y0) / 0.5))
    for a_ in range(nx_):
        for b_ in range(ny_):
            px = x0 + (a_ + 0.5) * (x1 - x0) / nx_
            py = y0 + (b_ + 0.5) * (y1 - y0) / ny_
            dress.sphere(Vector((px, py, 0.95)), RNG.uniform(0.22, 0.3), RNG.choice(("Hoja", "Hoja_B")), seg=8, rings=5,
                         sz=0.8)
    # bench seat on the long side; on an upright planter, on its outer side (west half: x0,
    # east half: x1), so the two halves stay mirror images (ESTANDARES_MAPAS: B = A reflected)
    if (x1 - x0) > (y1 - y0):
        bench = (x0 + 0.2, y0 - 0.38, x1 - 0.2, y0 - 0.04)
    elif (x0 + x1) / 2 < W / 2:
        bench = (x0 - 0.38, y0 + 0.2, x0 - 0.04, y1 - 0.2)
    else:
        bench = (x1 + 0.04, y0 + 0.2, x1 + 0.38, y1 - 0.2)
    bx0, by0, bx1, by1 = bench
    dress.abox(bx0, by0, 0.42, bx1, by1, 0.48, "Madera")
    # two legs (it used to float)
    if (x1 - x0) > (y1 - y0):
        for lx in (bx0 + 0.1, bx1 - 0.16):
            dress.abox(lx, by0 + 0.04, 0, lx + 0.06, by1 - 0.04, 0.42, "Marco")
    else:
        for ly in (by0 + 0.1, by1 - 0.16):
            dress.abox(bx0 + 0.04, ly, 0, bx1 - 0.04, ly + 0.06, 0.42, "Marco")
    COLLIDE.append((bx0, by0, bx1, by1, 0.48))
build(dress, "Coberturas_Vestido", COLL["Props"])

build(fac, "Fachadas_Detalle", COLL["Fachadas"])
# v5: one copy of each cloned prop (collection "Clones", hidden: it sits at the origin) and, for the renders and the
# .blend, linked copies at every placement ("Clones_Vista", not exported).
for _name in ("Clones", "Clones_Vista"):
    _c = bpy.data.collections.new(_name)
    scene.collection.children.link(_c)
    COLL[_name] = _c
COLL["Clones"].hide_render = True   # (not hidden in the viewport: the export needs it evaluated)
for _kind, _acc in CLONE_ACC.items():
    _tpl = build(_acc, "PR_" + _kind, COLL["Clones"], {"clon": _kind}, split=False)
    for _i, (_p, _yaw) in enumerate(CLONES[_kind]):
        _copy = bpy.data.objects.new("%s_%02d" % (_kind, _i + 1), _tpl.data)
        _copy.location = _p
        _copy.rotation_euler = (0, 0, _yaw)
        COLL["Clones_Vista"].objects.link(_copy)
build(interior, "Locales_Interior", COLL["Fachadas"])
build(glass_acc, "Vidrios", COLL["Fachadas"], {"roblox_transparencia": 0.8})
build(people, "Vida_Personas", COLL["Vida"])
build(signs, "Rotulos_y_Pantallas", COLL["Anuncios"])
build(life, "Vida_Balcones", COLL["Vida"])

# ------------------------------------------------------------------ background city and ground
bg = Acc()


def tower(acc, x0, y0, x1, y1, h, z0=-0.3):
    acc.abox(x0, y0, z0, x1, y1, h, "Fondo_Base")
    tops = [(x0, y0, x1, y1, z0, h)]
    if h > 30 and RNG.random() < 0.55:
        ix, iy = (x1 - x0) * 0.18, (y1 - y0) * 0.18
        h2 = h + RNG.uniform(4, 10)
        acc.abox(x0 + ix, y0 + iy, h, x1 - ix, y1 - iy, h2, "Fondo_Base")
        tops.append((x0 + ix, y0 + iy, x1 - ix, y1 - iy, h, h2))
    lit = RNG.uniform(0.06, 0.22)
    cool = RNG.random() < 0.3
    for (a0, b0, a1, b1, zb, zt) in tops:
        for (pa, pb, nrm) in (((a0, b0), (a1, b0), (0, -1)), ((a1, b0), (a1, b1), (1, 0)),
                              ((a1, b1), (a0, b1), (0, 1)), ((a0, b1), (a0, b0), (-1, 0))):
            A = Vector((pa[0], pa[1], 0))
            B = Vector((pb[0], pb[1], 0))
            n = Vector((nrm[0], nrm[1], 0))
            L = (B - A).length
            t = (B - A) / L
            cols = max(1, int(L / 2.2))
            for r in range(int((zt - zb - 2.5) / 3.2)):
                z = max(zb, 0) + 1.5 + r * 3.2
                for c in range(cols):
                    if RNG.random() < lit:
                        q = A + t * ((c + 0.5) * L / cols) + n * 0.03
                        mn = "Ventana_Fondo_Fria" if (cool or RNG.random() < 0.15) else "Ventana_Fondo_On"
                        acc.poly([q - t * 0.6 + Z * z, q + t * 0.6 + Z * z, q + t * 0.6 + Z * (z + 1.7),
                                  q - t * 0.6 + Z * (z + 1.7)], mn)
    x0_, y0_, x1_, y1_, _, ht = tops[-1]
    if RNG.random() < 0.5:
        acc.cyl(Vector(((x0_ + x1_) / 2, (y0_ + y1_) / 2, ht)), 0.15, RNG.uniform(4, 12), "Acero", seg=6)
    if ht > 60:
        # aircraft beacon on top of the antenna mast of the tallest towers
        acc.sphere(Vector(((x0_ + x1_) / 2, (y0_ + y1_) / 2, ht + 0.4)), 0.25, "Baliza", seg=8, rings=5)


bg.abox(-150, -150, -0.6, W + 150, H + 150, -0.31, "Tejado")
for k in range(110):
    while True:
        x = RNG.uniform(-90, W + 90)
        y = RNG.uniform(-90, H + 90)
        if not (-6 < x < W + 6 and -6 < y < H + 6) and not (y < 0 and -40 < x < W + 40):
            break
    dist = max(-x, x - W, -y, y - H, 0)
    w = RNG.uniform(8, 18)
    d = RNG.uniform(8, 18)
    h = RNG.uniform(25, 45) + dist * RNG.uniform(0.4, 1.0)
    tower(bg, x - w / 2, y - d / 2, x + w / 2, y + d / 2, h)
build(bg, "Ciudad_Fondo", COLL["Fondo"])
# Ring of mid-rise blocks right against the plate edge (closes the views over the roofs).
ring = Acc()
for side in range(4):
    length = W if side % 2 == 0 else H
    pos = 0.0
    while pos < length:
        w = RNG.uniform(6, 12)
        h = RNG.uniform(16, 28) if side else RNG.uniform(7, 12)
        if side == 0:
            tower(ring, pos, -10, min(pos + w, W), -0.5, h)
        elif side == 1:
            tower(ring, W + 0.5, pos, W + 10, min(pos + w, H), h)
        elif side == 2:
            tower(ring, pos, H + 0.5, min(pos + w, W), H + 10, h)
        else:
            tower(ring, -10, pos, -0.5, min(pos + w, H), h)
        pos += w
build(ring, "Ciudad_Anillo", COLL["Fondo"])

# ------------------------------------------------------------------ lighting, world, render
world = scene.world or bpy.data.worlds.new("Noche")
scene.world = world
world.use_nodes = True
bgn = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
bgn.inputs["Color"].default_value = (*lin("#0b1026"), 1)
bgn.inputs["Strength"].default_value = 1.6

def light(name, kind, loc, energy, color, size=1.0, rot=(0, 0, 0)):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = energy
    ld.color = lin(color)
    if kind == "AREA":
        ld.size = size
    elif kind in ("POINT", "SPOT"):
        ld.shadow_soft_size = size
    ob = bpy.data.objects.new(name, ld)
    ob.location = loc
    ob.rotation_euler = rot
    COLL["Iluminacion"].objects.link(ob)
    return ob

light("Luna", "SUN", (0, 0, 50), 2.2, "#8fa6ff", rot=(math.radians(50), 0, math.radians(30)))
for k in range(4):
    u = math.pi / 4 + k * math.pi / 2
    light("Arco_%d" % k, "POINT", (cx + math.cos(u) * 6, cy + math.sin(u) * 6, 0.6), 120, "#ffad1f", 0.5)
light("Plaza_Cenital", "AREA", (cx, cy, 14), 1500, "#ffd9b0", 16)
for x in range(24, 74, 8):
    light("Prisma_%d" % x, "POINT", (x, 52, 5.5), 350, "#ff3fd0", 1.5)
    light("Pasaje_%d" % x, "POINT", (x, 11, 5.5), 350, RNG.choice(("#3ff0ff", "#9a4bff")), 1.5)
# Lobby lights sit beside the chandeliers (a light inside a box casts no light in EEVEE).
for (lx, col) in ((8, "#ffc890"), (88, "#cfefff")):
    for ly in (29.0, 35.0):
        light("Vestibulo_%d_%d" % (lx, ly), "AREA", (lx, ly, 3.85), 1800, col, 4)
for (x, y) in ((20, 43), (20, 21), (76, 43), (76, 21), (24, 32), (72, 32)):
    light("Paseo_%d_%d" % (x, y), "POINT", (x, y, 3.6), 260, "#ffc890", 1.0)

for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
    try:
        scene.render.engine = eng
        break
    except TypeError:
        pass
try:
    scene.eevee.use_raytracing = True
except Exception:
    pass
scene.render.resolution_x, scene.render.resolution_y = 1600, 900
try:
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Punchy"
except TypeError:
    pass

def camera(name, loc, target, lens=24):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.clip_end = 1000
    ob = bpy.data.objects.new(name, cd)
    ob.location = loc
    direction = Vector(target) - Vector(loc)
    ob.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    COLL["Camaras"].objects.link(ob)
    return ob

cams = [
    camera("Cam_Aerea", (48, -22, 92), (48, 31, 0), 32),
    camera("Cam_Cruce", (41.5, 23.0, 1.7), (53, 37, 5), 22),
    camera("Cam_Prisma", (24.5, 52.6, 1.7), (44, 53.5, 3.5), 22),
    camera("Cam_Local", (31, 50.2, 1.6), (31, 56, 1.6), 28),
    camera("Cam_Pasaje", (72, 11, 1.7), (52, 11, 3.5), 22),
    camera("Cam_Hotel", (11.5, 32, 1.7), (3, 32, 2.2), 20),
    camera("Cam_SalidaO", (9.5, 40, 1.7), (20, 43, 1.7), 22),
]
scene.camera = cams[0]

json.dump([list(b) for b in COLLIDE], open(os.path.join(ROOT, "qa_collision_extra.json"), "w"))
json.dump(ROOMS, open(os.path.join(ROOT, "qa_rooms.json"), "w"))
print("lots", len(lots), "runs", len(runs), "eviction posters", eviction_posters)
print("objects", len(bpy.data.objects))


# ------------------------------------------------------------------ v5: nothing floats (ESTANDARES_MAPAS §4.1)
# Every mesh is split into connected islands; those that do not reach the ground (z 0) through a chain of contacts
# go to roblox/_revision/flotantes.json. The clones are checked inside their copy and at every placement.
import blend_floatcheck as BF
_skip = {"Fondo", "Colisiones", "Juego", "Plantilla", "Camaras", "Iluminacion", "Clones", "Export_Roblox"}
_obs = [o for c in bpy.data.collections if c.name not in _skip for o in c.objects]
BF.islands(_obs, seed=lambda lo, hi, ob: lo[2] <= 0.05).run(os.path.join(ROOT, "roblox", "_revision", "flotantes.json"))
for _kind in CLONE_ACC:
    BF.islands([bpy.data.objects["PR_" + _kind]], seed=lambda lo, hi, ob: lo[1] <= 0.05).run(title="clon " + _kind)
