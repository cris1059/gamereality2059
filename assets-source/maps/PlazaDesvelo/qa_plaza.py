# Plaza Desvelo — quality checks on the built Blender scene (no changes are made).
# Run in Blender after build_plaza.py:
#   exec(open(r"...\qa_plaza.py", encoding="utf-8").read())
# Prints a report and writes it to qa_report.json next to this file.

import bpy, bmesh, json, math, os
from mathutils import Vector

ROOT = r"C:\Users\Willis\Documents\Juego C\Modelos\Plaza Desvelo"
G = json.load(open(os.path.join(ROOT, "Bocetos", "04_Geometria_metrica.json"), encoding="utf-8"))
W, H = G["footprint_m"]
PRIO = ["Cruce del tranvía", "Hotel Insomnio", "Cine Lumen", "Calle Prisma", "Pasaje del Cine",
        "Paseos de acceso", "Vestíbulos en recodo"]
walk = [[False] * H for _ in range(W)]
for zn in PRIO:
    for r in G["zones"][zn]:
        for i in range(r[0], r[2]):
            for j in range(r[1], r[3]):
                walk[i][j] = True


def is_walk_pt(x, y):
    i, j = int(math.floor(x)), int(math.floor(y))
    return 0 <= i < W and 0 <= j < H and walk[i][j]


def depth_inside_walk(x, y, probe=(0.02, 0.16, 0.3)):
    """How far (one of the probe distances) the point is inside the walkable area in every direction."""
    best = 0.0
    for d in probe:
        ok = True
        for a in range(8):
            u = a * math.pi / 4
            if not is_walk_pt(x + math.cos(u) * d, y + math.sin(u) * d):
                ok = False
                break
        if ok:
            best = d
        else:
            break
    return best


# collision footprints (covers + counters + extras the build declares in COLLISION_EXTRA if any)
solid = [tuple(r) + (1.0,) for r in G["low_1m"]] + [tuple(r) + (2.4,) for r in G["high_2p4m"]]
solid += [(3.5, 29.4, 4.7, 34.6, 1.1), (91.3, 29.4, 92.5, 34.6, 1.1)]
extra_path = os.path.join(ROOT, "qa_collision_extra.json")
if os.path.exists(extra_path):
    solid += [tuple(b) for b in json.load(open(extra_path))]


def in_solid(x, y, z, m=0.06):
    for (x0, y0, x1, y1, h) in solid:
        if x0 - m <= x <= x1 + m and y0 - m <= y <= y1 + m and z <= h + 0.6:
            return True
    return False


dg = bpy.context.evaluated_depsgraph_get()
COLLS = ("Suelo", "Fachadas", "Anuncios", "Props", "Vida", "Fondo", "Juego")
intrusions = {}
interior_out = {}
inverted = {}
tri_total = 0

for cname in COLLS:
    coll = bpy.data.collections.get(cname)
    if not coll:
        continue
    for ob in coll.all_objects:
        if ob.type not in ("MESH", "FONT") or ob.name.startswith(("Captura_Volumen",)):
            continue
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        mw = ev.matrix_world
        mats = [m.name if m else "?" for m in me.materials]
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.transform(mw)
        bm.faces.ensure_lookup_table()
        # 1) visuals in the walkable space at body height, without collision
        for f in bm.faces:
            zs = [v.co.z for v in f.verts]
            zmin, zmax = min(zs), max(zs)
            if zmax < 0.06 or zmin > 2.3:
                continue
            c = f.calc_center_median()
            d = depth_inside_walk(c.x, c.y)
            if d >= 0.16 and not in_solid(c.x, c.y, zmin):
                mn = mats[f.material_index] if f.material_index < len(mats) else "?"
                key = (ob.name.split("_")[0] + ":" + mn)
                lst = intrusions.setdefault(key, [])
                if len(lst) < 6:
                    lst.append((round(c.x, 2), round(c.y, 2), round(zmin, 2), d))
                else:
                    lst.append(None)
        # 2) shop interiors must stay inside the blocks (behind the facade line)
        if ob.name.startswith(("Locales_Interior", "Vida_Personas")):
            for v in bm.verts:
                if depth_inside_walk(v.co.x, v.co.y, (0.03,)) >= 0.03 and v.co.z < 3.2:
                    key = ob.name
                    lst = interior_out.setdefault(key, [])
                    if len(lst) < 8:
                        lst.append((round(v.co.x, 2), round(v.co.y, 2), round(v.co.z, 2)))
        # 3) closed parts turned inside out (invisible in Roblox, which culls back faces)
        islands = []
        seen = set()
        for f in bm.faces:
            if f.index in seen:
                continue
            stack = [f]
            comp = []
            seen.add(f.index)
            while stack:
                g = stack.pop()
                comp.append(g)
                for e in g.edges:
                    for h in e.link_faces:
                        if h.index not in seen:
                            seen.add(h.index)
                            stack.append(h)
            islands.append(comp)
        for comp in islands:
            edges = {}
            for f in comp:
                for e in f.edges:
                    edges[e.index] = edges.get(e.index, 0) + 1
            closed = all(len(bm.edges[i].link_faces) == 2 for i in edges) if False else None
            vol = 0.0
            cen = Vector()
            nv = 0
            for f in comp:
                for v in f.verts:
                    cen += v.co
                    nv += 1
            cen /= max(nv, 1)
            for f in comp:
                vs = [v.co - cen for v in f.verts]
                for k in range(1, len(vs) - 1):
                    vol += vs[0].dot(vs[k].cross(vs[k + 1])) / 6.0
            # only components that are closed boxes / cylinders (every edge shared by 2 faces)
            bm.edges.ensure_lookup_table()
            is_closed = all(len(e.link_faces) == 2 for f in comp for e in f.edges)
            if is_closed and vol < -1e-7:
                mn = mats[comp[0].material_index] if comp[0].material_index < len(mats) else "?"
                key = ob.name.split("_")[0] + ":" + mn
                c = comp[0].calc_center_median()
                lst = inverted.setdefault(key, [])
                if len(lst) < 4:
                    lst.append((round(c.x, 2), round(c.y, 2), round(c.z, 2)))
                else:
                    lst.append(None)
        tri_total += sum(len(f.verts) - 2 for f in bm.faces)
        bm.free()
        ev.to_mesh_clear()


def summary(d):
    return {k: {"n": len(v), "ej": [p for p in v if p][:4]} for k, v in sorted(d.items(), key=lambda kv: -len(kv[1]))}


# 4) big signs on the refuge towers must not be buried in the neighbouring blocks
scene = bpy.context.scene
buried = []
# (sign bottoms: tower top + 0.9 m; what is in front must stay below them)
for name, x, bottom in (("Hotel", 13.4 + 0.35, 4 + 5 * 3.2 + 0.8 + 0.9), ("Cine", 82.6 - 0.35, 4 + 4 * 3.2 + 0.8 + 0.9)):
    for y in (29.0, 32.0, 35.0):
        hit = scene.ray_cast(dg, Vector((x, y, 80)), Vector((0, 0, -1)))
        top = round(hit[1].z, 2) if hit[0] else 0
        buried.append((name, y, top, round(bottom, 2), "OK" if top < bottom else "TAPADO"))

# 5) shop interiors overlapping each other (corner lots)
rooms = json.load(open(os.path.join(ROOT, "qa_rooms.json"))) if os.path.exists(os.path.join(ROOT, "qa_rooms.json")) else []
overlaps = []
for i in range(len(rooms)):
    for j in range(i + 1, len(rooms)):
        a0, b0 = rooms[i], rooms[j]
        ox = min(a0[2], b0[2]) - max(a0[0], b0[0])
        oy = min(a0[3], b0[3]) - max(a0[1], b0[1])
        if ox > 0.01 and oy > 0.01:
            overlaps.append((a0, b0, round(ox, 2), round(oy, 2)))

report = {
    "interiores_solapados": overlaps,
    "intrusiones_sin_colision": summary(intrusions),
    "interiores_fuera_del_bloque": {k: v for k, v in interior_out.items()},
    "piezas_invertidas": summary(inverted),
    "rotulos_torres_altura_delante": buried,
    "triangulos": tri_total,
}
json.dump(report, open(os.path.join(ROOT, "qa_report.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps(report, ensure_ascii=False)[:6000])
