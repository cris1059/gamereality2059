"""Geometría de mapas de REALITY 2059, sin Blender (Python puro). La usan El Aliviadero y Plaza Desvelo.

Es la versión común de lo que FROST//ZERO v5 tiene dentro de frost_hq.py (ideas de blender-modeler):
  - lathe:   sólido de revolución a partir de un perfil [(radio, altura)], sobre cualquier eje
  - prism:   extrusión de un perfil 2D (CCW, puede ser cóncavo) entre dos puntos
  - molding: moldura a inglete alrededor de un contorno de planta (cornisas, zócalos)
  - perfiles: i_profile, chamfer_profile, corrugated
  - FloatCheck: lista las piezas que no tocan nada que llegue al suelo (ver ESTANDARES_MAPAS §4.1)

Todas las funciones de malla devuelven (verts, faces) en metros: verts = [(x, y, z)], faces = [(i, j, k, ...)] con las
normales hacia fuera (orden antihorario visto desde fuera). Las tapas de los prismas son un n-gono (Blender lo
triangula al exportar, también si es cóncavo).
"""
import json
import math
import os


# ───────────────────────── vectores
def _add(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def _sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def _mul(a, s): return (a[0] * s, a[1] * s, a[2] * s)
def _dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def _cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(a):
    n = math.sqrt(_dot(a, a))
    return _mul(a, 1 / n) if n > 1e-12 else (0.0, 0.0, 0.0)


class Mesh:
    """Acumula vértices y caras; `face` invierte el orden si la normal de Newell no apunta hacia `normal`."""

    def __init__(self):
        self.verts, self.faces = [], []

    def face(self, pts, normal=None):
        if normal is not None:
            n = (0.0, 0.0, 0.0)
            for i in range(len(pts)):
                a, b = pts[i], pts[(i + 1) % len(pts)]
                n = _add(n, ((a[1] - b[1]) * (a[2] + b[2]), (a[2] - b[2]) * (a[0] + b[0]), (a[0] - b[0]) * (a[1] + b[1])))
            if _dot(n, normal) < 0:
                pts = pts[::-1]
        base = len(self.verts)
        self.verts.extend(tuple(p) for p in pts)
        self.faces.append(tuple(range(base, base + len(pts))))

    def extend(self, other):
        v, f = other if isinstance(other, tuple) else (other.verts, other.faces)
        base = len(self.verts)
        self.verts.extend(v)
        self.faces.extend(tuple(base + i for i in fc) for fc in f)
        return self

    def out(self):
        return weld(self.verts, self.faces)


def weld(verts, faces, eps=1e-6):
    """Une los vértices repetidos (así Blender biselará y suavizará la pieza entera) y quita caras degeneradas."""
    index, vout, fout = {}, [], []
    remap = []
    for v in verts:
        k = (round(v[0] / eps), round(v[1] / eps), round(v[2] / eps))
        if k not in index:
            index[k] = len(vout)
            vout.append(v)
        remap.append(index[k])
    for f in faces:
        g = []
        for i in f:
            j = remap[i]
            if not g or g[-1] != j:
                g.append(j)
        if len(g) > 1 and g[0] == g[-1]:
            g.pop()
        if len(g) >= 3 and len(set(g)) == len(g):
            fout.append(tuple(g))
    return vout, fout


def _axis_frame(axis):
    """Dos vectores perpendiculares a `axis` (u, v) con u x v = axis."""
    z = _unit(axis)
    ref = (0.0, 0.0, 1.0) if abs(z[2]) < .9 else (1.0, 0.0, 0.0)
    u = _unit(_cross(ref, z))
    v = _cross(z, u)
    return u, v, z


# ───────────────────────── sólidos
def lathe(prof, seg=28, origin=(0, 0, 0), axis=(0, 0, 1)):
    """Sólido de revolución: `prof` = [(radio, distancia a lo largo del eje), ...] en orden. Un radio 0 cierra con un
    vértice (fondo o tapa); un tramo hacia dentro es la cara de una brida."""
    u, v, z = _axis_frame(axis)
    m = Mesh()
    ang = [i * math.tau / seg for i in range(seg)]
    rings = [[_add(origin, _add(_add(_mul(u, r * math.cos(a)), _mul(v, r * math.sin(a))), _mul(z, h))) for a in ang]
             for r, h in prof]
    for k in range(len(prof) - 1):
        (ra, ha), (rb, hb) = prof[k], prof[k + 1]
        nr, nz = hb - ha, -(rb - ra)
        if abs(nr) + abs(nz) < 1e-9:
            continue
        for i in range(seg):
            j = (i + 1) % seg
            am = (i + .5) * math.tau / seg
            n = _add(_add(_mul(u, nr * math.cos(am)), _mul(v, nr * math.sin(am))), _mul(z, nz))
            A, B, C, D = rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]
            if ra < 1e-6:
                m.face([A, C, D], n)
            elif rb < 1e-6:
                m.face([A, B, D], n)
            else:
                m.face([A, B, C, D], n)
    return m.out()


def prism(prof, p0, p1, up=(0, 0, 1), caps=True):
    """Extrusión de un perfil 2D (CCW) de p0 a p1. El perfil vive en el plano (A, B): B lo más parecido a `up` y
    A = B x t (una barra hacia +x con up = z tiene A hacia -y)."""
    t = _unit(_sub(p1, p0))
    if abs(_dot(_unit(up), t)) > .99:
        up = (1.0, 0.0, 0.0) if abs(t[0]) < .9 else (0.0, 1.0, 0.0)
    B = _unit(_sub(up, _mul(t, _dot(up, t))))
    A = _cross(B, t)
    P = [_add(_mul(A, a), _mul(B, b)) for a, b in prof]
    m = Mesh()
    n = len(P)
    for i in range(n):
        j = (i + 1) % n
        du, dv = prof[j][0] - prof[i][0], prof[j][1] - prof[i][1]
        m.face([_add(p0, P[i]), _add(p0, P[j]), _add(p1, P[j]), _add(p1, P[i])], _sub(_mul(A, dv), _mul(B, du)))
    if caps:
        m.face([_add(p1, q) for q in P], t)
        m.face([_add(p0, q) for q in P], _mul(t, -1))
    return m.out()


def molding(loop, prof, z):
    """Moldura alrededor de un contorno de planta `loop` [(x, y)] (CCW visto desde arriba): el perfil cerrado
    (u hacia fuera, v hacia arriba) se lleva por cada vértice a inglete, así las esquinas no se solapan."""
    pts = [(x, y, 0.0) for x, y in loop]
    n = len(pts)
    nrm = []
    for i in range(n):
        d = _unit(_sub(pts[(i + 1) % n], pts[i]))
        nrm.append((d[1], -d[0], 0.0))
    rings = []
    for i in range(n):
        a, b = nrm[i - 1], nrm[i]
        mm = _unit(_add(a, b))
        k = 1 / max(_dot(mm, b), .2)
        rings.append([_add(pts[i], (mm[0] * u * k, mm[1] * u * k, z + v)) for u, v in prof])
    m = Mesh()
    np_ = len(prof)
    for i in range(n):
        i2 = (i + 1) % n
        for q in range(np_):
            q2 = (q + 1) % np_
            du, dv = prof[q2][0] - prof[q][0], prof[q2][1] - prof[q][1]
            m.face([rings[i][q], rings[i][q2], rings[i2][q2], rings[i2][q]], _add(_mul(nrm[i], dv), (0.0, 0.0, -du)))
    return m.out()


def rect_loop(cx, cy, w, d):
    """Contorno CCW de un rectángulo w (x) por d (y) centrado en (cx, cy)."""
    return [(cx - w / 2, cy - d / 2), (cx + w / 2, cy - d / 2), (cx + w / 2, cy + d / 2), (cx - w / 2, cy + d / 2)]


# ───────────────────────── perfiles (CCW)
def i_profile(w, h, tf, tw):
    """Perfil en I: alas de ancho w, canto h, espesor de ala tf y de alma tw."""
    a, b, c, d = w / 2, h / 2, tw / 2, h / 2 - tf
    return [(-a, -b), (a, -b), (a, -d), (c, -d), (c, d), (a, d), (a, b), (-a, b), (-a, d), (-c, d), (-c, -d), (-a, -d)]


def chamfer_profile(w, h, c):
    """Rectángulo w x h con las esquinas achaflanadas c, centrado."""
    a, b = w / 2, h / 2
    return [(-a + c, -b), (a - c, -b), (a, -b + c), (a, b - c), (a - c, b), (-a + c, b), (-a, b - c), (-a, -b + c)]


def corrugated(L, depth, pitch, back=.02):
    """Chapa grecada (trapecios) de largo L, en u de -L/2 a L/2; v de -back (dentro) a depth (fuera)."""
    n = max(1, int(round(L / pitch)))
    p = L / n
    pts = [(-L / 2, -back), (L / 2, -back)]
    top = []
    for i in range(n):
        u = -L / 2 + i * p
        top += [(u, 0), (u + p * .15, depth), (u + p * .5, depth), (u + p * .65, 0)]
    top.append((L / 2, 0))
    return pts + top[::-1]


def bounds(verts):
    xs, ys, zs = zip(*verts)
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def tris(faces):
    return sum(len(f) - 2 for f in faces)


# ───────────────────────── piezas flotantes
class FloatCheck:
    """Cada pieza es una caja envolvente (lo, hi) en metros. Las que se tocan (tolerancia `tol`) se unen; las que no
    llegan por una cadena de contactos a una pieza semilla (suelo, terreno) salen como flotantes. Compara cajas, así
    que puede dar por buena una barra diagonal que no toca; nunca acusa algo que sí toca."""

    def __init__(self, tol=.04):
        self.tol, self.items = tol, []

    def add(self, lo, hi, label, seed=False):
        self.items.append((tuple(lo), tuple(hi), label, seed))

    def add_rotated(self, lo, hi, x, y, z, yaw, label, seed=False):
        """Caja local (lo, hi) girada `yaw` sobre +z y colocada en (x, y, z)."""
        c, s = math.cos(yaw), math.sin(yaw)
        xs = [x + c * u - s * v for u in (lo[0], hi[0]) for v in (lo[1], hi[1])]
        ys = [y + s * u + c * v for u in (lo[0], hi[0]) for v in (lo[1], hi[1])]
        self.add((min(xs), min(ys), z + lo[2]), (max(xs), max(ys), z + hi[2]), label, seed)

    def run(self, path=None, title=""):
        gs = self.items
        n = len(gs)
        parent = list(range(n))
        tol = self.tol

        def find(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        def touch(a, b):
            return all(a[0][k] <= b[1][k] + tol and b[0][k] <= a[1][k] + tol for k in range(3))
        CELL = 4.0
        grid, big = {}, []
        for i, g in enumerate(gs):
            if g[1][0] - g[0][0] > 40 or g[1][1] - g[0][1] > 40:
                big.append(i)
                continue
            for cx in range(int(math.floor((g[0][0] - tol) / CELL)), int(math.floor((g[1][0] + tol) / CELL)) + 1):
                for cy in range(int(math.floor((g[0][1] - tol) / CELL)), int(math.floor((g[1][1] + tol) / CELL)) + 1):
                    grid.setdefault((cx, cy), []).append(i)
        for cell in grid.values():
            for a in range(len(cell)):
                for b in range(a + 1, len(cell)):
                    i, j = cell[a], cell[b]
                    if find(i) != find(j) and touch(gs[i], gs[j]):
                        parent[find(i)] = find(j)
        for i in big:
            for j in range(n):
                if find(i) != find(j) and touch(gs[i], gs[j]):
                    parent[find(i)] = find(j)
        grounded = {find(i) for i, g in enumerate(gs) if g[3]}
        comps = {}
        for i, g in enumerate(gs):
            r = find(i)
            if r not in grounded:
                comps.setdefault(r, []).append(g)
        out = []
        for members in comps.values():
            lo = [min(g[0][k] for g in members) for k in range(3)]
            hi = [max(g[1][k] for g in members) for k in range(3)]
            out.append(dict(parts=len(members), labels=sorted({g[2] for g in members})[:6],
                            centre=[round((a + b) / 2, 2) for a, b in zip(lo, hi)],
                            size=[round(b - a, 2) for a, b in zip(lo, hi)]))
        out.sort(key=lambda d: d["centre"])
        if path:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(dict(tolerance=tol, pieces=n, floating=out), f, ensure_ascii=False, indent=1)
        print("FLOTANTES%s %d (de %d piezas)%s" % (" " + title if title else "", len(out), n, " -> " + path if path else ""))
        return out
