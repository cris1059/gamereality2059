"""Comprobación de piezas flotantes sobre una escena de Blender ya construida (ESTANDARES_MAPAS §4.1).

Para mapas cuyo generador no apunta cada pieza (Plaza Desvelo): parte cada malla en islas conectadas (vértices
soldados a 0,1 mm), toma la caja envolvente de cada isla y pasa mapgeo.FloatCheck. Se usa dentro de Blender:

    import blend_floatcheck as BF
    check = BF.islands(objects, seed=lambda lo, hi, ob: lo[2] <= .05)
    check.run(path)
"""
import bpy
import numpy as np

import mapgeo as G


def _islands(co, faces_flat, starts, totals):
    """Componentes conexas de los vértices (ya soldados) unidos por las caras. Devuelve la etiqueta de cada vértice."""
    n = len(co)
    parent = np.arange(n)

    def find(i):
        root = i
        while parent[root] != root:
            root = parent[root]
        while parent[i] != root:
            parent[i], i = root, parent[i]
        return root
    for s, t in zip(starts, totals):
        a = find(faces_flat[s])
        for k in range(s + 1, s + t):
            b = find(faces_flat[k])
            if a != b:
                parent[b] = a
    return np.array([find(i) for i in range(n)])


def islands(objects, seed, tol=.04, check=None):
    """Añade a `check` (o a uno nuevo) una pieza por isla de cada objeto. `seed(lo, hi, ob)` dice si toca el suelo."""
    check = check or G.FloatCheck(tol)
    dg = bpy.context.evaluated_depsgraph_get()
    for ob in objects:
        if ob.type not in ("MESH", "FONT"):
            continue
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        if not me or not len(me.polygons):
            ev.to_mesh_clear()
            continue
        nv = len(me.vertices)
        co = np.empty(nv * 3)
        me.vertices.foreach_get("co", co)
        mw = np.array(ev.matrix_world)
        co = co.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3]
        lv = np.empty(len(me.loops), dtype=np.int64)
        me.loops.foreach_get("vertex_index", lv)
        npoly = len(me.polygons)
        ls = np.empty(npoly, dtype=np.int64)
        lt = np.empty(npoly, dtype=np.int64)
        me.polygons.foreach_get("loop_start", ls)
        me.polygons.foreach_get("loop_total", lt)
        ev.to_mesh_clear()
        q = np.round(co * 10000).astype(np.int64)
        uniq, inv = np.unique(q, axis=0, return_inverse=True)
        inv = inv.reshape(-1)
        weld = uniq / 10000.0
        lab = _islands(weld, inv[lv].tolist(), ls.tolist(), lt.tolist())
        used = np.unique(inv[lv])                  # solo vértices de alguna cara
        order = used[np.argsort(lab[used], kind="stable")]
        cuts = np.flatnonzero(np.diff(lab[order])) + 1
        for grp in np.split(order, cuts):
            pts = weld[grp]
            lo, hi = pts.min(axis=0).tolist(), pts.max(axis=0).tolist()
            check.add(lo, hi, ob.name, bool(seed(lo, hi, ob)))
    return check
