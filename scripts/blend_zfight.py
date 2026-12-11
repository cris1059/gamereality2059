"""Desempate de caras coplanares (z-fighting) en las mallas de un mapa, dentro de Blender (ESTANDARES_MAPAS §4.3).

Dos caras de materiales distintos en el mismo plano y solapadas parpadean en Roblox (tapa de una caja a ras de su
marco, una placa a ras de la nieve, una tira de neón a ras de una viga). `find()` las encuentra entre caras alineadas
con los ejes; `resolve()` separa 4 mm hacia fuera, a lo largo de esa normal, la pieza más pequeña del par (su isla
entera: la pieza sigue cerrada y solo asoma 4 mm). Las islas se calculan por material juntando todos los objetos de
ese material, porque el troceado por teselas puede partir una pieza entre dos objetos.

    import blend_zfight as ZF
    n = ZF.resolve(objects, group=lambda ob: "")      # group: dos objetos solo se comparan si su grupo coincide
"""
from collections import defaultdict

import numpy as np


def _arrays(ob):
    me = ob.data
    nv = len(me.vertices)
    co = np.empty(nv * 3)
    me.vertices.foreach_get("co", co)
    mw = np.array(ob.matrix_world)
    co = co.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3]
    npoly = len(me.polygons)
    ls = np.empty(npoly, dtype=np.int64)
    lt = np.empty(npoly, dtype=np.int64)
    mi = np.empty(npoly, dtype=np.int64)
    nr = np.empty(npoly * 3)
    me.polygons.foreach_get("loop_start", ls)
    me.polygons.foreach_get("loop_total", lt)
    me.polygons.foreach_get("material_index", mi)
    me.polygons.foreach_get("normal", nr)
    nr = nr.reshape(-1, 3) @ mw[:3, :3].T
    nr /= np.maximum(np.linalg.norm(nr, axis=1, keepdims=True), 1e-12)
    lv = np.empty(len(me.loops), dtype=np.int64)
    me.loops.foreach_get("vertex_index", lv)
    mats = [s.material.name if s.material else "" for s in ob.material_slots] or [""]
    return co, ls, lt, mi, nr, lv, mats


def find(objects, group=lambda ob: "", min_area=.01):
    """Pares de caras coplanares solapadas de materiales distintos: [(cara A, cara B, eje, normal +/-)], cara = (obj, poly)."""
    planes = defaultdict(list)
    data = {}
    for oi, ob in enumerate(objects):
        if ob.type != "MESH" or not len(ob.data.polygons):
            continue
        co, ls, lt, mi, nr, lv, mats = data[oi] = _arrays(ob)
        for pi in range(len(ls)):
            n = nr[pi]
            ax = int(np.argmax(np.abs(n)))
            if abs(n[ax]) < .999:
                continue
            vs = co[lv[ls[pi]:ls[pi] + lt[pi]]]
            o = [k for k in range(3) if k != ax]
            lo, hi = vs[:, o].min(0), vs[:, o].max(0)
            if (hi[0] - lo[0]) * (hi[1] - lo[1]) < .004:
                continue
            key = (ax, n[ax] > 0, round(float(vs[0, ax]), 3), group(ob))
            planes[key].append((lo, hi, mats[min(mi[pi], len(mats) - 1)], oi, pi))
    pairs = []
    for key, fs in planes.items():
        if len(fs) < 2:
            continue
        grid = defaultdict(list)
        for i, (lo, hi, *_r) in enumerate(fs):
            for gx in range(int(lo[0] // 2), int(hi[0] // 2) + 1):
                for gy in range(int(lo[1] // 2), int(hi[1] // 2) + 1):
                    grid[(gx, gy)].append(i)
        seen = set()
        for cell in grid.values():
            for a in range(len(cell)):
                for b in range(a + 1, len(cell)):
                    i, j = cell[a], cell[b]
                    if (i, j) in seen:
                        continue
                    seen.add((i, j))
                    A, B = fs[i], fs[j]
                    if A[2] == B[2]:
                        continue
                    w = min(A[1][0], B[1][0]) - max(A[0][0], B[0][0])
                    h = min(A[1][1], B[1][1]) - max(A[0][1], B[0][1])
                    if w > .02 and h > .02 and w * h > min_area:
                        pairs.append(((A[3], A[4]), (B[3], B[4]), key[0], 1 if key[1] else -1))
    return pairs, data


def _islands(objects, data, group):
    """Isla de cada vértice, por (material, grupo), soldando posiciones entre objetos. -> {(obj, vert): id}, {id: [(obj, vert)]}"""
    owner = {}
    for oi, (co, ls, lt, mi, nr, lv, mats) in data.items():
        for pi in range(len(ls)):
            m = mats[min(mi[pi], len(mats) - 1)]
            for v in lv[ls[pi]:ls[pi] + lt[pi]]:
                owner[(oi, int(v))] = (m, group(objects[oi]))
    keys = list(owner)
    index = {k: n for n, k in enumerate(keys)}
    parent = list(range(len(keys)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def join(a, b):
        ra, rb = root(a), root(b)
        if ra != rb:
            parent[rb] = ra
    weld = {}
    for (oi, v), m in owner.items():
        p = data[oi][0][v]
        k = (m, int(round(p[0] * 1e4)), int(round(p[1] * 1e4)), int(round(p[2] * 1e4)))
        if k in weld:
            join(weld[k], index[(oi, v)])
        else:
            weld[k] = index[(oi, v)]
    for oi, (co, ls, lt, mi, nr, lv, mats) in data.items():
        for pi in range(len(ls)):
            vs = lv[ls[pi]:ls[pi] + lt[pi]]
            a = index[(oi, int(vs[0]))]
            for v in vs[1:]:
                join(a, index[(oi, int(v))])
    isl = {k: root(index[k]) for k in keys}
    members = defaultdict(list)
    for k, r in isl.items():
        members[r].append(k)
    return isl, members


def resolve(objects, group=lambda ob: "", offset=.004, passes=4, verbose=True):
    """Separa las piezas que pelean por el mismo plano. Devuelve cuántos pares quedan (debe ser 0)."""
    # matrix_world de los objetos recién creados con ob.location no está al día hasta actualizar la escena: sin esto
    # se comparan coordenadas locales (pares falsos entre piezas lejanas y pares reales sin ver).
    __import__("bpy").context.view_layer.update()
    objects = [ob for ob in objects if ob.type == "MESH"]
    moved_total = 0
    for _ in range(passes):
        pairs, data = find(objects, group)
        if not pairs:
            break
        isl, members = _islands(objects, data, group)
        size = {}
        for r, ks in members.items():
            pts = np.array([data[oi][0][v] for oi, v in ks])
            size[r] = float(np.prod(np.maximum(pts.max(0) - pts.min(0), .01)))
        moved = set()
        for (fa, fb, ax, sgn) in pairs:
            ia = isl[(fa[0], int(data[fa[0]][5][data[fa[0]][1][fa[1]]]))]
            ib = isl[(fb[0], int(data[fb[0]][5][data[fb[0]][1][fb[1]]]))]
            if ia in moved or ib in moved:
                continue
            r = ia if size[ia] <= size[ib] else ib
            moved.add(r)
            d = np.zeros(3)
            d[ax] = sgn * offset
            for oi, v in members[r]:
                ob = objects[oi]
                inv = np.array(ob.matrix_world.inverted())[:3, :3]
                ob.data.vertices[v].co += __import__("mathutils").Vector(inv @ d)
        for ob in objects:
            ob.data.update()
        moved_total += len(moved)
    left = len(find(objects, group)[0])
    if verbose:
        print("ZFIGHT piezas separadas %d, pares que quedan %d" % (moved_total, left))
    return left
