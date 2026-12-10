# Plaza Desvelo -> Roblox.
# Run inside Blender after build_plaza.py:
#   exec(open(r"...\export_roblox.py", encoding="utf-8").read())
# Writes
#   Modelos/Plaza Desvelo/roblox/PD_*.glb      visual meshes (import with Studio's 3D Importer)
#   gamereality2059/src/server/Maps/PlazaDesveloData.luau   collisions, spawns, capture, lights, materials
# Scale: 3 studs per metre. Roblox frame: X = east, Y = up, Z = south; origin = centre of the
# map's floor (Blender (48, 32, 0)). Every exported object has ONE material (named in the object:
# "PD__<material>__<n>") and at most TRI_CAP triangles; the Studio builder paints them by name.

import bpy, bmesh, json, math, os
import numpy as np
from mathutils import Vector, Matrix

ROOT = os.path.dirname(os.path.abspath(__file__))   # assets-source/maps/PlazaDesvelo
OUT = os.path.join(ROOT, "roblox")
DATA_OUT = os.path.normpath(os.path.join(ROOT, "..", "..", "..", "src", "server", "Maps", "PlazaDesveloData.luau"))
os.makedirs(OUT, exist_ok=True)
G = json.load(open(os.path.join(ROOT, "Bocetos", "04_Geometria_metrica.json"), encoding="utf-8"))
S = 3.0                      # studs per metre
O = Vector((48.0, 32.0, 0.0))  # map origin in Blender metres
TRI_CAP = 19500
TILE = 32.0                  # metres

FILES = {  # export file: collections
    "PD_Suelo": ("Suelo", "Juego", "Colisiones"),
    "PD_Fachadas": ("Fachadas",),
    "PD_Anuncios": ("Anuncios",),
    "PD_Props": ("Props", "Vida"),
    "PD_Fondo": ("Fondo",),
}
# Collision-only geometry is left out by object name (SKIP_OBJ_PREFIX), never by material: "Muro" is
# also the ground-floor wall skin of the promenades and elbow lobbies (skipping it left them see-through).
SKIP_MATS = {"Colision_Gris", "Volumen_Captura", "Plantilla"}
SKIP_OBJ_PREFIX = ("Muros_Perimetrales", "Cobertura_Baja", "Cobertura_Alta", "Captura_Volumen")

scene = bpy.context.scene
dg = bpy.context.evaluated_depsgraph_get()

# ---------------------------------------------------------------- clear previous export
old = bpy.data.collections.get("Export_Roblox")
if old:
    for o in list(old.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.collections.remove(old)
EXP = bpy.data.collections.new("Export_Roblox")
scene.collection.children.link(EXP)

M_TO = Matrix.Scale(S, 4) @ Matrix.Translation(-O)


def gather(colls, objects=None, to=None):
    """All polygons of the visible geometry in these collections (or these objects), in studs: per material
    lists of (verts Nx3, faces as list of index arrays). `to` replaces the map frame (the clones: origin)."""
    per = {}
    obs = objects if objects is not None else [ob for cname in colls if bpy.data.collections.get(cname)
                                               for ob in bpy.data.collections[cname].all_objects]
    if True:
        for ob in obs:
            if ob.type not in ("MESH", "FONT") or ob.name.startswith(SKIP_OBJ_PREFIX):
                continue
            ev = ob.evaluated_get(dg)
            me = ev.to_mesh()
            if not me or not len(me.polygons):
                ev.to_mesh_clear()
                continue
            mw = (to or M_TO) @ ev.matrix_world
            nv = len(me.vertices)
            co = np.empty(nv * 3, dtype=np.float64)
            me.vertices.foreach_get("co", co)
            co = co.reshape(-1, 3)
            R = np.array(mw.to_3x3())
            T = np.array(mw.translation)
            co = co @ R.T + T
            npoly = len(me.polygons)
            ls = np.empty(npoly, dtype=np.int64)
            lt = np.empty(npoly, dtype=np.int64)
            mi = np.empty(npoly, dtype=np.int64)
            me.polygons.foreach_get("loop_start", ls)
            me.polygons.foreach_get("loop_total", lt)
            me.polygons.foreach_get("material_index", mi)
            lv = np.empty(len(me.loops), dtype=np.int64)
            me.loops.foreach_get("vertex_index", lv)
            mats = [m.name if m else "Muro" for m in me.materials] or ["Muro"]
            for k in range(npoly):
                mn = mats[mi[k]] if mi[k] < len(mats) else mats[0]
                if mn in SKIP_MATS:
                    continue
                idx = lv[ls[k]:ls[k] + lt[k]]
                per.setdefault(mn, []).append(co[idx])
            ev.to_mesh_clear()
    return per


def split_groups(polys, tile):
    """Groups polygons by tile of their centroid; splits further until under TRI_CAP."""
    out = []

    def tris(group):
        return sum(len(p) - 2 for p in group)

    def rec(group, depth):
        if tris(group) <= TRI_CAP or depth > 12:
            out.append(group)
            return
        cents = np.array([p.mean(axis=0) for p in group])
        ext = cents.max(axis=0) - cents.min(axis=0)
        ax = int(np.argmax(ext))
        med = np.median(cents[:, ax])
        a = [p for p, c in zip(group, cents) if c[ax] <= med]
        b = [p for p, c in zip(group, cents) if c[ax] > med]
        if not a or not b:
            half = len(group) // 2
            a, b = group[:half], group[half:]
        rec(a, depth + 1)
        rec(b, depth + 1)

    tiles = {}
    t = tile * S
    for p in polys:
        c = p.mean(axis=0)
        tiles.setdefault((int(c[0] // t), int(c[1] // t)), []).append(p)
    for key in sorted(tiles):
        rec(tiles[key], 0)
    return out


def make_object(name, group):
    allv = np.concatenate(group)
    q = np.round(allv * 1000).astype(np.int64)
    uniq, inv = np.unique(q, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    verts = uniq.astype(np.float64) / 1000.0
    center = (verts.min(axis=0) + verts.max(axis=0)) / 2
    verts = verts - center
    faces = []
    pos = 0
    for p in group:
        f = inv[pos:pos + len(p)]
        pos += len(p)
        # drop repeated vertices (degenerate after welding)
        ff = []
        for v in f:
            if not ff or ff[-1] != v:
                ff.append(int(v))
        if len(ff) > 1 and ff[0] == ff[-1]:
            ff.pop()
        if len(set(ff)) >= 3 and len(set(ff)) == len(ff):
            faces.append(ff)
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.validate(clean_customdata=False)
    me.update()
    ob = bpy.data.objects.new(name, me)
    ob.location = Vector(center)
    EXP.objects.link(ob)
    return ob, sum(len(f) - 2 for f in faces)


def anchors(prefix):
    obs = []
    for nm, p in (("0", (0, 0, 0)), ("X", (30, 0, 0)), ("N", (0, 30, 0))):
        me = bpy.data.meshes.new("PD_Ancla_" + nm)
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=0.3)
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new("PD_Ancla_%s_%s" % (nm, prefix), me)
        ob.location = p
        EXP.objects.link(ob)
        obs.append(ob)
    return obs


report = {}
usage = {}
scene_mats = set()
for fname, colls in FILES.items():
    per = gather(colls)
    scene_mats |= set(per)
    objs = []
    count = 0
    tri_total = 0
    for mn in sorted(per):
        for group in split_groups(per[mn], 150.0 if fname == "PD_Fondo" else 48.0):
            count += 1
            ob, t = make_object("PD__%s__%s%03d" % (mn, fname[3:5], count), group)
            objs.append(ob)
            tri_total += t
            usage[mn] = usage.get(mn, 0) + t
    objs += anchors(fname)
    bpy.ops.object.select_all(action="DESELECT")
    for ob in objs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    path = os.path.join(OUT, fname + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_materials="NONE",
                              export_apply=True, export_yup=True, export_normals=True)
    report[fname] = (len(objs) - 3, tri_total, round(os.path.getsize(path) / 1e6, 1))

# ---------------------------------------------------------------- v5: cloned props (PD_Clones.glb)
# One copy of each (build_plaza.py: collection "Clones", objects PR_<Kind>, drawn at the origin in the facade's
# frame) in studs around the origin; meshes PD__<Material>__PR_<Kind>_<n>. Data.Clones holds every placement.
clone_lines = []
clone_coll = bpy.data.collections.get("Clones")
if clone_coll:
    objs, n, tri_total = [], 0, 0
    for tpl in sorted(clone_coll.objects, key=lambda o: o.name):
        kind = tpl["clon"]
        per = gather((), [tpl], Matrix.Scale(S, 4))
        scene_mats |= set(per)
        for mn in sorted(per):
            n += 1
            ob, t = make_object("PD__%s__PR_%s_%d" % (mn, kind, n), per[mn])
            objs.append(ob)
            tri_total += t
            usage[mn] = usage.get(mn, 0) + t
        places = []
        for copy in sorted(bpy.data.collections["Clones_Vista"].objects, key=lambda o: o.name):
            if copy.data == tpl.data:
                lx, ly, lz = copy.location
                x, y, z = (lx - O.x) * S, lz * S, -(ly - O.y) * S     # = R() below
                places.append("CFrame.new(%.2f, %.2f, %.2f) * CFrame.Angles(0, %.4f, 0)" % (x, y, z, copy.rotation_euler.z))
        clone_lines.append("\t%s = { %s }," % (kind, ", ".join(places)))
    objs += anchors("PD_Clones")
    bpy.ops.object.select_all(action="DESELECT")
    for ob in objs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    path = os.path.join(OUT, "PD_Clones.glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_materials="NONE",
                              export_apply=True, export_yup=True, export_normals=True)
    report["PD_Clones"] = (len(objs) - 3, tri_total, round(os.path.getsize(path) / 1e6, 1))

# ---------------------------------------------------------------- data for the game (Luau)
def R(x, y, z):
    """Blender metres -> Roblox studs, relative to the map origin."""
    return ((x - O.x) * S, z * S, -(y - O.y) * S)


def fmt(v):
    return "%.2f" % v


W, H = G["footprint_m"]
PRIO = ["Cruce del tranvía", "Hotel Insomnio", "Cine Lumen", "Calle Prisma", "Pasaje del Cine",
        "Paseos de acceso", "Vestíbulos en recodo"]
walk = [[False] * H for _ in range(W)]
for zn in PRIO:
    for r in G["zones"][zn]:
        for i in range(r[0], r[2]):
            for j in range(r[1], r[3]):
                walk[i][j] = True


def greedy(gw, gh, key):
    used = [[False] * gh for _ in range(gw)]
    out = []
    for i in range(gw):
        for j in range(gh):
            k = key(i, j)
            if used[i][j] or k is None:
                continue
            j1 = j
            while j1 + 1 < gh and not used[i][j1 + 1] and key(i, j1 + 1) == k:
                j1 += 1
            i1 = i
            while i1 + 1 < gw and all(not used[i1 + 1][jj] and key(i1 + 1, jj) == k for jj in range(j, j1 + 1)):
                i1 += 1
            for a in range(i, i1 + 1):
                for b in range(j, j1 + 1):
                    used[a][b] = True
            out.append((i, j, i1 + 1, j1 + 1, k))
    return out


SUB = 5
FW, FH = W * SUB, H * SUB
fwalk = [[walk[a // SUB][b // SUB] for b in range(FH)] for a in range(FW)]
RAD = 2


def wall_key(a, b):
    if fwalk[a][b]:
        return None
    for da in range(-RAD, RAD + 1):
        for db in range(-RAD, RAD + 1):
            x, y = a + da, b + db
            if 0 <= x < FW and 0 <= y < FH and fwalk[x][y]:
                return 1
    return None


def box(x0, y0, z0, x1, y1, z1):
    c = R((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    return "{%s, %s, %s, %s, %s, %s}" % (fmt(c[0]), fmt(c[1]), fmt(c[2]), fmt((x1 - x0) * S), fmt((z1 - z0) * S),
                                         fmt((y1 - y0) * S))


walls = [box(i0 / SUB, j0 / SUB, 0, i1 / SUB, j1 / SUB, G["wall_height"]) for i0, j0, i1, j1, _ in greedy(FW, FH, wall_key)]
floors = [box(i0, j0, -0.3, i1, j1, 0) for i0, j0, i1, j1, _ in greedy(W, H, lambda i, j: 1 if walk[i][j] else None)]
low = [box(r[0], r[1], 0, r[2], r[3], 1.0) for r in G["low_1m"]]
high = [box(r[0], r[1], 0, r[2], r[3], 2.4) for r in G["high_2p4m"]]
props = [box(3.5, 29.4, 0, 4.7, 34.6, 1.1), box(91.3, 29.4, 0, 92.5, 34.6, 1.1)]  # reception / candy counters
# furniture and benches that build_plaza.py marked as solid (sofas, palms, cart, stanchions, ...)
_extra = os.path.join(ROOT, "qa_collision_extra.json")
if os.path.exists(_extra):
    for (x0, y0, x1, y1, hh) in json.load(open(_extra)):
        props.append(box(x0, y0, 0, x1, y1, hh))

OFFS = [(0, 0), (-1.6, 2.4), (1.6, 2.4), (-1.6, -2.4), (1.6, -2.4)]
spawns = {}
for team, key, face in (("A", "O", (1, 0)), ("B", "E", (-1, 0))):
    sx, sy = G["spawns"][key]
    pts = []
    for ox, oy in OFFS:
        p = R(sx + ox, sy + oy, 0)
        pts.append("{%s, %s, %s}" % (fmt(p[0]), fmt(p[1]), fmt(p[2])))
    spawns[team] = (pts, (face[0], 0, -face[1]))

# Lights: Blender point / area lights + one warm light inside every lit shop (ceiling panels).
lights = []
for ob in bpy.data.collections["Iluminacion"].objects:
    if ob.type != "LIGHT" or ob.data.type == "SUN":
        continue
    loc = ob.location.copy()
    loc.z = min(loc.z, 6.0)          # lights high over the plaza would not reach the floor
    p = R(*loc)
    c = [min(1, ch) ** (1 / 2.2) for ch in ob.data.color]
    c = [0.55 * ch + 0.45 for ch in c]   # mostly white: tinted, not saturated
    e = ob.data.energy
    rng = max(12, min(34, math.sqrt(e) * 1.4))
    lights.append("{%s, %s, %s, %d, %d, %d, %s, %s}" % (fmt(p[0]), fmt(p[1]), fmt(p[2]), int(c[0] * 255), int(c[1] * 255),
                                                       int(c[2] * 255), fmt(min(1.6, 0.5 + e / 1500.0)), fmt(rng)))
seen = set()
for ob in bpy.data.collections["Fachadas"].all_objects:
    if not ob.name.startswith("Locales_Interior") or ob.type != "MESH":
        continue
    me = ob.data
    names = [m.name for m in me.materials]
    if "Lampara_Techo" not in names:
        continue
    li = names.index("Lampara_Techo")
    for poly in me.polygons:
        if poly.material_index != li:
            continue
        c = ob.matrix_world @ poly.center
        key = (round(c.x / 4), round(c.y / 4))
        if key in seen:
            continue
        seen.add(key)
        p = R(c.x, c.y, c.z - 0.4)
        lights.append("{%s, %s, %s, 255, 226, 196, 0.6, 14}" % (fmt(p[0]), fmt(p[1]), fmt(p[2])))

# Materials: colour + Roblox material per Blender material.
def mat_info(m):
    b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if m.use_nodes else None
    if not b:
        return None
    base = list(b.inputs["Base Color"].default_value)[:3]
    emit = list(b.inputs["Emission Color"].default_value)[:3]
    strength = b.inputs["Emission Strength"].default_value
    rough = b.inputs["Roughness"].default_value
    metal = b.inputs["Metallic"].default_value
    alpha = b.inputs["Alpha"].default_value
    emissive = strength > 0 and max(emit) > 0
    name = m.name
    # Roblox Neon glows with the brightness of its colour, so a glowing surface is tamed by
    # darkening and desaturating its colour: (desaturation, value) per family.
    if name.startswith("Neon_") or name in ("Arco_Ambar", "Baliza"):
        tone = (0.2, 0.8)            # real neon tubes and lettering
    elif name in ("Bombilla", "Farol_Rojo"):
        tone = (0.35, 0.55)          # bulbs and paper lanterns
    elif name.startswith(("LED_", "Cartel_")) or name in ("Pantalla_Arcade", "Luz_TV"):
        tone = (0.4, 0.42)           # screens, posters, marquee fronts
    elif name in ("Luz_Calida", "Luz_Fria", "Lampara_Techo") or name.startswith("Ventana_Fondo"):
        tone = (0.5, 0.4)            # lit windows and ceiling panels
    else:
        tone = (0.4, 0.5)
    if emissive and strength >= 1.0:
        col, rmat = emit, "Neon"
    elif emissive:
        k = min(1.0, strength)
        col = [base[i] * (1 - k) + emit[i] * k for i in range(3)]
        rmat = "SmoothPlastic"
    else:
        col = base
        rmat = "Metal" if metal > 0.6 else ("Glass" if alpha < 0.5 else ("SmoothPlastic" if rough < 0.5 else "Concrete" if rough > 0.84 else "SmoothPlastic"))
    srgb_f = [max(0.0, min(1.0, c)) ** (1 / 2.2) for c in col]
    grey = sum(srgb_f) / 3
    if name.startswith("Equipo_"):
        srgb_f = [(ch * 0.6 + grey * 0.4) * 0.7 for ch in srgb_f]
        rmat = "SmoothPlastic"
    elif rmat == "Neon":
        desat, value = tone
        srgb_f = [(ch * (1 - desat) + grey * desat) for ch in srgb_f]
        peak = max(srgb_f) or 1
        srgb_f = [ch / peak * value for ch in srgb_f]
    else:
        srgb_f = [ch * 0.85 + grey * 0.15 for ch in srgb_f]   # slightly calmer surfaces
    srgb = [int(round(255 * ch)) for ch in srgb_f]
    transp = round(1 - alpha, 2) if alpha < 1 else 0
    if rmat == "Glass":
        transp = 0.75
    refl = 0.25 if rough < 0.1 else (0.1 if rough < 0.25 else 0)
    return srgb, rmat, transp, refl


mat_lines = []
for mn in sorted(usage):
    m = bpy.data.materials.get(mn)
    info = mat_info(m) if m else None
    if not info:
        continue
    (r, g, b), rmat, tr, rf = info
    mat_lines.append('\t["%s"] = { color = Color3.fromRGB(%d, %d, %d), material = Enum.Material.%s, transparency = %s, reflectance = %s },'
                     % (mn, r, g, b, rmat, tr, rf))

cap = R(*G["capture"]["center"], 0)
lines = []
lines.append("--!strict")
lines.append("")
lines.append("-- GENERATED by Modelos/Plaza Desvelo/export_roblox.py (do not edit by hand: re-run the export).")
lines.append("-- Plaza Desvelo, NÁCAR-9 · 5 vs 5 zone control. Studs, relative to the centre of the map's floor;")
lines.append("-- X = east, Y = up, Z = south. Boxes are {cx, cy, cz, sizeX, sizeY, sizeZ}.")
lines.append("")
lines.append("local Data = {}")
lines.append("")
lines.append("Data.StudsPerMetre = %s" % S)
lines.append("Data.Footprint = Vector3.new(%s, 60, %s)" % (fmt(W * S), fmt(H * S)))
lines.append("Data.WallHeight = %s" % fmt(G["wall_height"] * S))
for nm, arr in (("Walls", walls), ("Floors", floors), ("LowCover", low), ("HighCover", high), ("Props", props)):
    lines.append("Data.%s = {" % nm)
    for a in arr:
        lines.append("\t" + a + ",")
    lines.append("}")
lines.append("-- Cloned props (v5): PD_Clones.glb holds one copy of each; Build() clones it to these frames (Visual.Clones).")
lines.append("Data.Clones = {")
lines += clone_lines
lines.append("}")
lines.append("Data.Spawns = {")
for team in ("A", "B"):
    pts, face = spawns[team]
    lines.append("\t%s = { facing = Vector3.new(%d, 0, %d), points = { %s } }," % (team, face[0], face[2], ", ".join(pts)))
lines.append("}")
lines.append("Data.Capture = { center = Vector3.new(%s, %s, %s), radius = %s, height = 18 }" % (fmt(cap[0]), fmt(cap[1]), fmt(cap[2]), fmt(G["capture"]["radius"] * S)))
lines.append("-- {x, y, z, r, g, b, brightness, range}")
lines.append("Data.Lights = {")
for a in lights:
    lines.append("\t" + a + ",")
lines.append("}")
lines.append("Data.Materials = {")
lines += mat_lines
lines.append("}")
lines.append("")
lines.append("return Data")
open(DATA_OUT, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")

missing = sorted(m for m in scene_mats if m not in usage)
print("export", report)
print("materiales sin exportar:", missing or "ninguno")
print("walls", len(walls), "floors", len(floors), "lights", len(lights), "materials", len(mat_lines))
