# El Aliviadero HQ: Blender scene + Roblox export.
#   blender -b --factory-startup --python hq_build.py
# Reads  ../outputs/El_Aliviadero_5v5.blend (from reconstruir_aliviadero.py) and textures/ (hq_materials.py).
# Writes Aliviadero_Desborde_HQ.blend      metres, textured with the same maps Roblox will use
#        roblox/AD_<Sector>.glb      visual MeshParts in studs (1 m = 1/0.28 studs, like the .rbxlx)
#        roblox/AD_manifest.json     objects, materials, texture files, lights, report
# Every exported object has one material ("AD__<Stem>__<code><n>") and <= TRI_CAP triangles.
# UVs are world-anchored (metres / tile size), so pieces tile continuously across the map.
# Collision stays with the anchored parts of the .rbxlx: these meshes are visual (CanCollide off).
import bpy, json, math, os
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "outputs", "Aliviadero_Desborde.blend")
TEX = os.path.join(HERE, "..", "..", "ElAliviadero", "hq", "textures")  # mismas texturas que El Aliviadero
OUT_BLEND = os.path.join(HERE, "Aliviadero_Desborde_HQ.blend")
OUT_RBX = os.path.join(HERE, "roblox")
S = 1 / .28                  # studs per metre (arena_layout.STUD)
TRI_CAP = 19500
TILE = 48.0                  # metres, spatial split before the triangle cap
SECTORS = None  # set below from arena_layout (A.GROUPS / A.KEYS / A.CODES)
NEON = {"cian": ("Neon_Cian", "56DED8"), "ámbar": ("Neon_Ambar", "FFAC62"), "magenta": ("Neon_Magenta", "FF3CAA"),
        "blanco": ("Neon_Blanco", "FFF1C9"), "violeta": ("Neon_Violeta", "B39AC8"),
        "lámpara": ("Neon_Lampara", "E3C49B"), "led": ("Neon_LED", "A9C6D2")}
ROBLOX_MAT = {"hormigón": "Concrete", "basamento": "Concrete", "mineral": "Concrete", "limo": "Concrete",
              "vial": "Concrete", "acero": "Metal", "galva": "Metal", "chapa": "Metal", "óxido": "Metal",
              "ocre": "SmoothPlastic", "vidrio": "Glass", "marfil": "SmoothPlastic", "plataforma": "DiamondPlate",
              "petróleo": "Metal", "punto": "Metal"}
CENTRED = {"punto"}          # one picture over the whole disc: UV = xy / size + 0.5, no tiling
TILES = json.load(open(os.path.join(TEX, "tiles.json"), encoding="utf-8"))
import sys, re
sys.path.insert(0, os.path.join(HERE, "..", "work"))
import arena_layout as A
SECTORS = [(g, c, k) for g, c, k in zip(A.GROUPS, A.CODES, A.KEYS)] + [(A.PROP_GROUP, "PR", "Props")]

bpy.ops.wm.open_mainfile(filepath=SRC)
scene = bpy.context.scene
dg = bpy.context.evaluated_depsgraph_get()
BASE_HEX = {}
for m in bpy.data.materials:
    b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if m.node_tree else None
    if b:
        BASE_HEX[m.name.lower()] = m


def key_of(mat):
    k = mat.name.lower() if mat else "hormigón"
    if k not in TILES and k not in NEON:
        raise KeyError("material without HQ map: " + k)
    return k


def stem_of(k):
    return NEON[k][0] if k in NEON else TILES[k]["stem"]


# ---------------------------------------------------------------- gather polygons per sector/material
buckets = {}     # (sector index, material key, prop kind or "") -> list of (positions, corner normals, face normal)
for si, (cname, code, _) in enumerate(SECTORS):
    for ob in bpy.data.collections[cname].all_objects:
        if ob.type not in ("MESH", "FONT"):
            continue
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        if not me or not len(me.polygons):
            ev.to_mesh_clear()
            continue
        mw = ev.matrix_world
        R = np.array(mw.to_3x3())
        NR = np.array(mw.to_3x3().inverted_safe().transposed())
        T = np.array(mw.translation)
        co = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3) @ R.T + T
        lv = np.empty(len(me.loops), dtype=np.int64)
        me.loops.foreach_get("vertex_index", lv)
        cn = np.empty(len(me.loops) * 3)
        me.corner_normals.foreach_get("vector", cn)
        cn = cn.reshape(-1, 3) @ NR.T
        cn /= np.maximum(np.linalg.norm(cn, axis=1, keepdims=True), 1e-9)
        npoly = len(me.polygons)
        ls = np.empty(npoly, dtype=np.int64); me.polygons.foreach_get("loop_start", ls)
        lt = np.empty(npoly, dtype=np.int64); me.polygons.foreach_get("loop_total", lt)
        mi = np.empty(npoly, dtype=np.int64); me.polygons.foreach_get("material_index", mi)
        fn = np.empty(npoly * 3); me.polygons.foreach_get("normal", fn)
        fn = fn.reshape(-1, 3) @ NR.T
        fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-9)
        keys = [key_of(m) for m in me.materials] or ["hormigón"]
        kind = ob.get("PropKind", "")
        for k in range(npoly):
            idx = slice(ls[k], ls[k] + lt[k])
            mk = keys[mi[k]] if mi[k] < len(keys) else keys[0]
            buckets.setdefault((si, mk, kind), []).append((co[lv[idx]], cn[idx], fn[k]))
        ev.to_mesh_clear()


def split(polys, tile=True):
    out = []

    def tris(g):
        return sum(len(p[0]) - 2 for p in g)

    def rec(g, depth):
        if tris(g) <= TRI_CAP or depth > 14:
            out.append(g)
            return
        c = np.array([p[0].mean(axis=0) for p in g])
        ax = int(np.argmax(c.max(axis=0) - c.min(axis=0)))
        med = np.median(c[:, ax])
        a = [p for p, q in zip(g, c) if q[ax] <= med]
        b = [p for p, q in zip(g, c) if q[ax] > med]
        if not a or not b:
            a, b = g[:len(g) // 2], g[len(g) // 2:]
        rec(a, depth + 1)
        rec(b, depth + 1)

    tiles = {}
    for p in polys:
        c = p[0].mean(axis=0)
        tiles.setdefault((int(c[0] // TILE), int(c[1] // TILE)) if tile else (0, 0), []).append(p)
    for k in sorted(tiles):
        rec(tiles[k], 0)
    return out


def uv_frame(n):
    """Tangent / bitangent for world-anchored projection: plan view for floors, upright for walls."""
    if abs(n[2]) > .7:
        return np.array((1.0, 0, 0)), np.array((0, 1.0 if n[2] > 0 else -1.0, 0))
    t = np.array((-n[1], n[0], 0.0))
    t /= np.linalg.norm(t)
    return t, np.cross(n, t)


# ---------------------------------------------------------------- materials (same maps as Roblox)
def load(path, data):
    img = bpy.data.images.load(path, check_existing=True)
    if data:
        img.colorspace_settings.name = "Non-Color"
    return img


def hq_material(k):
    name = "AL_" + stem_of(k)
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = True          # glTF doubleSided = false: closed meshes, half the fill cost
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    if k in NEON:
        h = NEON[k][1]
        c = tuple((int(h[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4)) + (1,)
        bsdf.inputs["Base Color"].default_value = c
        bsdf.inputs["Emission Color"].default_value = c
        bsdf.inputs["Emission Strength"].default_value = 1.5 if k in ("lámpara", "led") else 6.0
        m["roblox_material"] = "Neon"
        return m
    stem = TILES[k]["stem"]
    p = lambda s: os.path.join(TEX, "AL_%s_%s.png" % (stem, s))
    x = -700
    for suffix, sock, data in (("Color", "Base Color", False), ("Roughness", "Roughness", True),
                               ("Metalness", "Metallic", True)):
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = load(p(suffix), data)
        n.location = (x, 300 - 280 * ["Color", "Roughness", "Metalness"].index(suffix))
        nt.links.new(n.outputs["Color"], bsdf.inputs[sock])
    n = nt.nodes.new("ShaderNodeTexImage")
    n.image = load(p("Normal"), True)
    n.location = (x, -560)
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.location = (-300, -560)
    nt.links.new(n.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    if k == "vidrio":
        bsdf.inputs["Alpha"].default_value = .55
        try:
            m.surface_render_method = "BLENDED"
        except (AttributeError, TypeError):
            pass
    m["roblox_material"] = ROBLOX_MAT[k]
    m["tile_m"] = TILES[k]["tile_m"]
    return m


# ---------------------------------------------------------------- build the HQ objects
for cname, _, _ in SECTORS:          # the low-detail source objects are replaced
    for ob in list(bpy.data.collections[cname].all_objects):
        bpy.data.objects.remove(ob, do_unlink=True)
for c in list(bpy.data.curves):
    if c.users == 0:
        bpy.data.curves.remove(c)
for me in list(bpy.data.meshes):
    if me.users == 0:
        bpy.data.meshes.remove(me)
for m in list(bpy.data.materials):
    if m.users == 0:
        bpy.data.materials.remove(m)

made = []        # (object, sector index, key, tris)
counter = {}
for (si, k, kind), polys in sorted(buckets.items(), key=lambda kv: (kv[0][0], kv[0][2], stem_of(kv[0][1]))):
    tile_m = 1.0 if k in NEON else TILES[k]["tile_m"]
    code = SECTORS[si][1]
    for group in split(polys, tile=not kind):    # un prop no se trocea por teselas: es una sola pieza
        allp = np.concatenate([p[0] for p in group])
        q = np.round(allp * 10000).astype(np.int64)
        uniq, inv = np.unique(q, axis=0, return_inverse=True)
        inv = inv.reshape(-1)
        verts = uniq / 10000.0
        centre = (verts.min(axis=0) + verts.max(axis=0)) / 2
        faces, uvs, nrms = [], [], []
        pos = 0
        for pc, pn, fn in group:
            f = [int(i) for i in inv[pos:pos + len(pc)]]
            pos += len(pc)
            if len(set(f)) != len(f):
                continue                       # collapsed by the weld: drop
            faces.append(f)
            if k in CENTRED:
                uvs.append(pc[:, :2] / tile_m + .5)
            else:
                t, b = uv_frame(fn)
                uvs.append(np.stack([pc @ t, pc @ b], axis=1) / tile_m)
            nrms.append(pn)
        # Faces on the same vertices: two boxes touching face to face (opposite normals: an inner wall
        # nobody sees, drop both) or an exact double (same normal: keep one). Either way no z-fighting.
        seen = {}
        for i, f in enumerate(faces):
            seen.setdefault(frozenset(f), []).append(i)
        drop = set()
        for idx in seen.values():
            if len(idx) > 1:
                ref = nrms[idx[0]].mean(axis=0)
                opposite = [i for i in idx[1:] if float(nrms[i].mean(axis=0) @ ref) < 0]
                drop |= set(idx) if opposite else set(idx[1:])
        if drop:
            keep = [i for i in range(len(faces)) if i not in drop]
            faces, uvs, nrms = [faces[i] for i in keep], [uvs[i] for i in keep], [nrms[i] for i in keep]
        if not faces:
            continue
        uv = np.concatenate(uvs)
        if k not in CENTRED:
            uv -= np.floor(uv.min(axis=0))     # keep the numbers small; tiling is unchanged
        counter[code] = counter.get(code, 0) + 1
        name = "AD__%s__%s%03d" % (stem_of(k), code, counter[code])
        if kind:
            name = "AD__%s__PR_%s_%d" % (stem_of(k), kind, counter[code])
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(v) for v in verts - centre], [], faces)
        layer = me.uv_layers.new(name="UVMap")
        layer.data.foreach_set("uv", uv.astype(np.float32).ravel())
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.normals_split_custom_set([tuple(v) for v in np.concatenate(nrms)])
        me.materials.append(hq_material(k))
        me.update()
        ob = bpy.data.objects.new(name, me)
        ob.location = tuple(centre)
        ob["material"] = k
        ob["sector"] = SECTORS[si][2]
        bpy.data.collections[SECTORS[si][0]].objects.link(ob)
        made.append((ob, si, k, sum(len(f) - 2 for f in faces)))

sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "..", "scripts"))
import blend_zfight as ZF
bpy.context.view_layer.update()   # the new objects' matrix_world (they were placed with ob.location)
_zg = lambda ob: (re.search(r"__PR_([A-Za-z]+)", ob.name) or [None, ""])[1]
if ZF.resolve([m[0] for m in made], _zg, passes=8):
    for fa, fb, ax, sgn in ZF.find([m[0] for m in made], _zg)[0][:16]:
        oa, ob_ = [m[0] for m in made if m[0].type == "MESH"][fa[0]], [m[0] for m in made if m[0].type == "MESH"][fb[0]]
        print("ZFIGHT_PAR", oa.name, ob_.name, ax, sgn, tuple(round(v, 2) for v in oa.matrix_world @ oa.data.polygons[fa[1]].center))
    raise SystemExit("quedan caras coplanares")
scene["Versión"] = "HQ: PBR 1024 px, mallas de un material, UV en metros"
txt = bpy.data.texts.get("El Aliviadero · orientación") or bpy.data.texts.new("El Aliviadero · orientación")
txt.write("\nVERSIÓN HQ\nCada objeto AD__<Material>__<sector><n> tiene un solo material y como máximo %d triángulos.\n"
          "Las texturas (1024 px, sin costuras) están en hq/textures; las UV son metros / tamaño de la tesela.\n"
          "En Roblox estas mallas son solo visuales: la colisión la dan las piezas ancladas del .rbxlx.\n" % TRI_CAP)
for a in getattr(bpy.context.screen, "areas", []) if bpy.context.screen else []:
    if a.type == "VIEW_3D":
        a.spaces.active.shading.type = "MATERIAL"
bpy.ops.file.make_paths_relative() if bpy.data.filepath else None
bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND, compress=True, relative_remap=True)

# ---------------------------------------------------------------- export to Roblox (studs)
os.makedirs(OUT_RBX, exist_ok=True)
tmp = bpy.data.collections.new("_export_tmp")
scene.collection.children.link(tmp)
SM = Matrix.Scale(S, 4)
report, objects = {}, []
for si, (cname, code, key) in enumerate(SECTORS):
    mine = [m for m in made if m[1] == si]
    if not mine:
        continue
    temps = []
    for ob, _, k, tris in mine:
        nm = ob.name
        ob.name = nm + "~"
        ob.data.name = nm + "~"
        me = ob.data.copy()
        me.name = nm
        me.transform(SM)
        t = bpy.data.objects.new(nm, me)
        t.location = tuple(v * S for v in ob.location)
        tmp.objects.link(t)
        temps.append((t, ob, nm))
        objects.append(dict(name=nm, file="AD_" + key, material=k, stem=stem_of(k), tris=tris,
                            roblox_material=("Neon" if k in NEON else ROBLOX_MAT[k]),
                            position_studs=[round(t.location.x, 3), round(t.location.z, 3), round(-t.location.y, 3)]))
    for nm, p in (("0", (0, 0, 0)), ("X", (30, 0, 0)), ("N", (0, 30, 0))):
        me = bpy.data.meshes.new("AD_Ancla_" + nm)
        h = .15
        me.from_pydata([(x, y, z) for x in (-h, h) for y in (-h, h) for z in (-h, h)], [],
                       [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
        a = bpy.data.objects.new("AD_Ancla_%s_%s" % (nm, key), me)
        a.location = p
        tmp.objects.link(a)
        temps.append((a, None, None))
    bpy.ops.object.select_all(action="DESELECT")
    for t, _, _ in temps:
        t.select_set(True)
    bpy.context.view_layer.objects.active = temps[0][0]
    path = os.path.join(OUT_RBX, "AD_%s.glb" % key)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_materials="EXPORT", export_image_format="AUTO",
                              export_apply=False, export_yup=True, export_normals=True, export_texcoords=True)
    report["AD_" + key] = dict(meshes=len(mine), tris=sum(m[3] for m in mine), max_tris=max(m[3] for m in mine),
                               mb=round(os.path.getsize(path) / 1e6, 2))
    for t, ob, nm in temps:
        me = t.data
        bpy.data.objects.remove(t, do_unlink=True)
        bpy.data.meshes.remove(me)
        if ob:
            ob.name = nm
            ob.data.name = nm
bpy.data.collections.remove(tmp)

lights = []
for ob in bpy.data.objects:
    if ob.type == "LIGHT" and ob.data.type != "SUN":
        p = ob.matrix_world.translation
        lights.append(dict(name=ob.name, kind=ob.data.type, position_studs=[round(p.x * S, 2), round(p.z * S, 2), round(-p.y * S, 2)],
                           color=[round(c, 3) for c in ob.data.color], energy_w=ob.data.energy))
        if ob.data.type == "SPOT":
            d = ob.matrix_world.to_3x3() @ Vector((0, 0, -1))
            lights[-1].update(direction=[round(d.x, 3), round(d.z, 3), round(-d.y, 3)],
                              angle_deg=round(math.degrees(ob.data.spot_size), 1),
                              range_studs=round(ob.get("Alcance (m)", 8) * S, 1))
textures = {}
for k, v in TILES.items():
    textures[v["stem"]] = dict(material=k, tile_m=v["tile_m"], tile_studs=round(v["tile_m"] * S, 3),
                               roblox_material=ROBLOX_MAT[k],
                               maps={m: "textures/AL_%s_%s.png" % (v["stem"], m) for m in ("Color", "Normal", "Roughness", "Metalness")})
manifest = dict(map="El Aliviadero · Desborde", studs_per_metre=S, tri_cap=TRI_CAP,
                frame="X = este, Y = arriba, Z = sur; origen = centro del patio (cota 0)",
                notes=["Mallas solo visuales: CanCollide/CanQuery/CanTouch en false; la colisión es la del .rbxlx.",
                       "Un material por MeshPart: SurfaceAppearance con los mapas de 'textures' (1024 px).",
                       "Neon_*: Enum.Material.Neon con el color de neon_colors; sin texturas.",
                       "Anclas AD_Ancla_0/X/N: (0,0,0), (30,0,0) y (0,0,-30) en studs de Roblox (norte = -Z), para alinear cada GLB."],
                neon_colors={v[0]: v[1] for v in NEON.values()}, textures=textures, files=report,
                lights=lights, objects=objects)
json.dump(manifest, open(os.path.join(OUT_RBX, "AD_manifest.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
# v5: colocaciones de los props clonados (metros del plano; yaw sobre +z), que make_collision_luau.py pasa a Data.Props
import sys
sys.path.insert(0, os.path.join(HERE, "..", "work"))
import arena_layout as A
json.dump({k: v["place"] for k, v in A.PROPS.items()}, open(os.path.join(OUT_RBX, "AD_props.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)

# ---------------------------------------------------------------- Studio kit: setup script + place copy
import shutil


def avg_srgb(path):
    img = bpy.data.images.load(path, check_existing=True)
    a = np.empty(len(img.pixels), dtype=np.float32)
    img.pixels.foreach_get(a)
    c = a.reshape(-1, 4)[:, :3]
    lin = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4).mean(axis=0)
    srgb = np.where(lin <= .0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - .055)
    return [int(round(v * 255)) for v in np.clip(srgb, 0, 1)]


rows = []
for k, v in sorted(TILES.items(), key=lambda kv: kv[1]["stem"]):
    r, g, b = avg_srgb(os.path.join(TEX, "AL_%s_Color.png" % v["stem"]))
    rows.append('\t%s = { material = Enum.Material.%s, color = Color3.fromRGB(%d, %d, %d) },' % (v["stem"], ROBLOX_MAT[k], r, g, b))
for k, (stem, h) in sorted(NEON.items(), key=lambda kv: kv[1][0]):
    rows.append('\t%s = { material = Enum.Material.Neon, color = Color3.fromHex("%s"), neon = true },' % (stem, h))
ids = "\n".join('\t-- %s = { Color = "", Normal = "", Roughness = "", Metalness = "" },' % v["stem"]
                for v in sorted(TILES.values(), key=lambda v: v["stem"]))
LUA = open(os.path.join(HERE, "MontarAliviadero.template.luau"), encoding="utf-8").read()
LUA = LUA.replace("%IDS%", ids).replace("%MATS%", "\n".join(rows)).replace(
    "%SECTORS%", ", ".join('"%s"' % key for _, _, key in SECTORS if key != "Props"))  # los props los clona Build()
open(os.path.join(OUT_RBX, "MontarAliviadero.luau"), "w", encoding="utf-8", newline="\n").write(LUA)
shutil.copyfile(os.path.join(HERE, "..", "outputs", "Aliviadero_Desborde.rbxlx"), os.path.join(OUT_RBX, "Aliviadero_Desborde.rbxlx"))

tot = sum(r["tris"] for r in report.values())
print("HQ_REPORT", json.dumps(report, ensure_ascii=False))
print("HQ_OK", len(made), "meshes,", tot, "tris, max", max(m[3] for m in made), "->", OUT_BLEND)
