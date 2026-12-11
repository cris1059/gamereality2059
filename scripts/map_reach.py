# Uso: python scripts/map_reach.py <carpeta work del mapa> [subida máx. en m, 3.9; 4.1 con el doble salto pulsado en la cima]
# Lista las cimas por encima de 4.5 m que se alcanzan encadenando saltos (ESTANDARES_MAPAS §4.5).
"""Which collidable tops a double jumper can reach (over-approximation: walls between are ignored, so it lists
candidates). Up 3.9 m within 6.2 m across; walk/drop anywhere within 6.2 m that is not higher."""
import sys, math
sys.path.insert(0, sys.argv[1])
import arena_layout as A
UP, ACROSS, HIGH = float(sys.argv[2]) if len(sys.argv) > 2 else 3.9, 6.2, 4.5
surf = []
for p in A.PARTS:
    if not p['collide'] or p['kind'] == 'mesh':
        continue
    (cx, cy, cz), (dx, dy, dz), B = p['p'], p['d'], p['basis']
    if p['kind'] == 'cyl':
        r = dx / 2
        poly = [(cx + r * math.cos(k * math.tau / 12), cy + r * math.sin(k * math.tau / 12)) for k in range(12)]
        z0 = z1 = cz + dz / 2
    else:
        # the box face whose normal points most up
        best = max(range(3), key=lambda j: abs(B[j][2]))
        if abs(B[best][2]) < .7:
            continue
        sg = 1 if B[best][2] > 0 else -1
        o = [j for j in range(3) if j != best]
        pts = []
        for a in (-.5, .5):
            for b in (-.5, .5):
                v = [0, 0, 0]; v[best] = sg * .5; v[o[0]] = a; v[o[1]] = b
                pts.append(tuple((cx, cy, cz)[k] + sum(v[j] * (dx, dy, dz)[j] * B[j][k] for j in range(3)) for k in range(3)))
        pts = [pts[0], pts[1], pts[3], pts[2]]
        poly = [(q[0], q[1]) for q in pts]
        z0, z1 = min(q[2] for q in pts), max(q[2] for q in pts)
    surf.append(dict(name=p['asset'], poly=poly, z0=z0, z1=z1, tag=p['tag']))

caps = []
for b in getattr(A, "BLOCKERS", []):
    (cx, cy, cz), (dx, dy, dz), B = b['p'], b['d'], b['basis']
    caps.append((cx - dx / 2, cx + dx / 2, cy - dy / 2, cy + dy / 2, cz - dz / 2))   # axis-aligned enough here
def capped(s):
    xs = [x for x, _ in s['poly']]; ys = [y for _, y in s['poly']]
    return any(c[0] <= min(xs) + .01 and max(xs) <= c[1] + .01 and c[2] <= min(ys) + .01 and max(ys) <= c[3] + .01
               and c[4] <= s['z1'] + .05 for c in caps)
surf = [s for s in surf if not capped(s)]
def seg_d(p, a, b):
    ax, ay = b[0] - a[0], b[1] - a[1]
    t = max(0, min(1, ((p[0] - a[0]) * ax + (p[1] - a[1]) * ay) / (ax * ax + ay * ay or 1)))
    return math.hypot(p[0] - a[0] - t * ax, p[1] - a[1] - t * ay)
def inside(p, poly):
    c = False
    for i in range(len(poly)):
        a, b = poly[i], poly[i - 1]
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]:
            c = not c
    return c
def dist(P, Q):
    if any(inside(p, Q) for p in P) or any(inside(q, P) for q in Q):
        return 0
    return min(min(seg_d(p, Q[i], Q[i - 1]) for p in P for i in range(len(Q))),
               min(seg_d(q, P[i], P[i - 1]) for q in Q for i in range(len(P))))
bb = [(min(x for x, _ in s['poly']), max(x for x, _ in s['poly']), min(y for _, y in s['poly']), max(y for _, y in s['poly'])) for s in surf]
reach = [s['tag'] == 'suelo' and abs(s['z1']) < .05 for s in surf]
frontier = [i for i, r in enumerate(reach) if r]
while frontier:
    nxt = []
    for i in frontier:
        for j, s in enumerate(surf):
            if reach[j] or s['z0'] > surf[i]['z1'] + UP:
                continue
            a, b = bb[i], bb[j]
            if a[0] - ACROSS > b[1] or b[0] - ACROSS > a[1] or a[2] - ACROSS > b[3] or b[2] - ACROSS > a[3]:
                continue
            if dist(surf[i]['poly'], s['poly']) <= ACROSS:
                reach[j] = True; nxt.append(j)
    frontier = nxt
out = {}
for s, r, b in zip(surf, reach, bb):
    if r and s['z1'] >= HIGH:
        k = s['name']
        out.setdefault(k, []).append("(%.0f..%.0f, %.0f..%.0f) z %.1f" % (b[0], b[1], b[2], b[3], s['z1']))
for k, v in sorted(out.items(), key=lambda kv: -max(float(x.split('z ')[1]) for x in kv[1])):
    print(k, len(v), v[:3])
print("surfaces", len(surf), "reached", sum(reach), "max z reached", max(s['z1'] for s, r in zip(surf, reach) if r),
      "max z", max(s['z1'] for s in surf))
