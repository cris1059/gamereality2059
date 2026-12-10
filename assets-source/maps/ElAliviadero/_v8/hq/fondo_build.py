# El Aliviadero · fondo (backdrop) around the arena.
#   blender -b --factory-startup --python fondo_build.py
# Writes AL_Fondo.blend            metres, for viewing and tweaking
#        roblox/AL_Fondo.glb       visual MeshParts in studs (1 m = 1/0.28 studs), anchors AL_Ancla_*_Fondo
# Same frame as hq_build.py: origin = centre of the arena floor, +X east, +Y north, Z up.
# Everything here is scenery past the walls: no collision, no shadows (ElAliviadero.luau paints it).
#   north  an arch dam (92 m) with gates, stepped spillway, intake towers, powerhouse and the reservoir
#   east   process plant: tanks, chimneys, tower crane, sheds, pipe racks
#   west   treatment works: clarifiers, water tower, warehouses, portal crane
#   south  channelled river, a viaduct and a power line on lattice pylons
#   around a service road with lamp posts just past the walls, container stacks and a ring of hills
# Objects are named AL__<Material>__FO<n> (one material each, <= TRI_CAP triangles) and split into
# wedge tiles round the arena (sector()) so no MeshPart passes Roblox's 2048-stud size limit.
import bpy, math, os
from collections import defaultdict
from mathutils import Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_BLEND = os.path.join(HERE, "AL_Fondo.blend")
OUT_GLB = os.path.join(HERE, "roblox", "AL_Fondo.glb")
S = 1 / .28                  # studs per metre
HX, HY = 96.0, 60.0          # arena half extents (192 x 120 m)
# The hills end here (MatchConfig.SlotSpacing must leave room for 2 x this). Kept within what Roblox
# still draws at the lowest graphics quality: at 850 m the outer ridge (2300-3000 studs away) vanished
# and came back as the automatic quality level changed (2026-12-07).
EXTENT = 600.0
# Export tiles are 8 wedges round the arena (45 degrees each, from its walls out to EXTENT: < 2048 studs a
# side). At low graphics quality Roblox stops drawing a mesh by how far its bounding box is from the camera;
# square tiles far out (the dam, the outer hills) vanished below quality level 4, wedges start at the walls.
SECTORS_N = 8

def sector(x, y):
    return math.floor((math.atan2(y, x) + math.pi / SECTORS_N) / (2 * math.pi / SECTORS_N)) % SECTORS_N
TRI_CAP = 19500

# sRGB colours for the Blender preview; Roblox uses ElAliviadero.luau's table (same stems).
COLOURS = {
    "Hormigon": "777B87", "Basamento": "505966", "Mineral": "AAA49F", "Limo": "686370", "Vial": "4B5360",
    "Acero": "34414C", "Galva": "849499", "Chapa": "626E75", "Oxido": "915D50", "Ocre": "B88F66",
    "Vidrio": "263743", "Petroleo": "476A71",
    "Roca": "4A4C50", "Pasto": "3E4634", "Agua": "26343E",
    "Neon_Ambar": "FFAC62", "Neon_Cian": "56DED8", "Neon_Rojo": "FF3B30",
}
NEON = {"Neon_Ambar", "Neon_Cian", "Neon_Rojo"}
SMOOTH = {"Roca", "Pasto", "Limo"}   # terrain stems get smooth normals


# ---------------------------------------------------------------- small vector helpers
def add(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def mul(a, s): return (a[0] * s, a[1] * s, a[2] * s)
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def length(a): return math.sqrt(a[0] ** 2 + a[1] ** 2 + a[2] ** 2)
def unit(a): return mul(a, 1 / length(a))
def smooth(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- noise (deterministic)
def hash2(i, j, seed):
    n = (i * 374761393 + j * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0

def vnoise(x, y, seed):
    i, j = math.floor(x), math.floor(y)
    fx, fy = x - i, y - j
    u, v = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b = hash2(i, j, seed), hash2(i + 1, j, seed)
    c, d = hash2(i, j + 1, seed), hash2(i + 1, j + 1, seed)
    return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v

def fbm(x, y, seed, octaves=5):
    total, amp, freq, norm = 0.0, 1.0, 1.0, 0.0
    for k in range(octaves):
        total += amp * vnoise(x * freq, y * freq, seed + k * 17)
        norm += amp
        amp *= .5
        freq *= 2.03
    return total / norm


# ---------------------------------------------------------------- the dam (needed by the terrain)
DC = (0.0, -300.0)           # centre of the arch (downstream, towards the arena)
DR = 600.0                   # upstream face radius: the crown sits at y = 300 (~240 m past the north wall,
DA = math.radians(28)        # close enough to read through the storm's fog); abutments at x = +-282, y = 230
CREST, WATER, BASE = 92.0, 84.0, -15.0
THICK_TOP, THICK_BASE = 9.0, 34.0

def arc(a, r, z):
    return (DC[0] + r * math.sin(a), DC[1] + r * math.cos(a), z)

def face_r(z):
    """Radius of the downstream face at height z (it leans back towards the top)."""
    t = (z - BASE) / (CREST - BASE)
    return DR - THICK_BASE + (THICK_BASE - THICK_TOP) * t


# ---------------------------------------------------------------- terrain height
def rect_d(x, y):
    return math.hypot(max(abs(x) - HX, 0.0), max(abs(y) - HY, 0.0))

def ground(x, y):
    d, r = rect_d(x, y), math.hypot(x, y)
    n = fbm(x / 260 + 11.3, y / 260 - 4.1, 3)
    n2 = fbm(x / 85 - 2.7, y / 85 + 8.9, 9, 4)
    flat = (n2 - .5) * 1.6 * smooth(40, 140, d)
    hills = 30 + 170 * n + 30 * n2 + 120 * smooth(380, 600, r)
    wide = abs(x) > abs(y) * 1.3                             # wide flats east and west for the plants
    start, ramp = (260, 220) if wide else (170, 260)
    z = flat + (hills - flat) * smooth(start, start + ramp, d)
    if y > HY:                                               # north valley: dam, reservoir behind it
        m = (1 - smooth(190, 320, abs(x))) * (1 - smooth(480, 590, y))
        if math.hypot(x - DC[0], y - DC[1]) > DR + 4:
            floor = 52 + 12 * n2                             # reservoir bed (under WATER)
        else:
            floor = flat + 6 * smooth(150, 420, y)
        z = z * (1 - m) + floor * m
        for s in (-1, 1):                                    # abutments: rock shoulders at the arch ends
            ax, ay, _ = arc(s * DA, DR - 15, 0)
            z = max(z, 128 * math.exp(-((x - ax) ** 2 + (y - ay) ** 2) / (2 * 75 ** 2)) + 20 * n2)
    elif y < -HY:                                            # south valley: the river
        m = (1 - smooth(110, 230, abs(x))) * (1 - smooth(480, 590, -y))
        floor = -7.0 if abs(x) < 33 else -.8 + (n2 - .5) * 1.2
        z = z * (1 - m) + floor * m
    return z


# ---------------------------------------------------------------- geometry collector
POLYS = defaultdict(list)    # stem -> [polygon (list of 3D points, CCW seen from outside)]

def poly(stem, pts):
    POLYS[stem].append([tuple(p) for p in pts])

CUBE_FACES = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]

def obox(stem, c, size, ux=(1, 0, 0), uy=(0, 1, 0), uz=(0, 0, 1)):
    """Box centred at c with half-axes along a right-handed basis."""
    hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
    v = []
    for k in (0, 1):
        for j in (0, 1):
            for i in (0, 1):
                v.append(add(add(add(c, mul(ux, hx * (2 * i - 1))), mul(uy, hy * (2 * j - 1))), mul(uz, hz * (2 * k - 1))))
    for f in CUBE_FACES:
        poly(stem, [v[i] for i in f])

def box(stem, c, size, yaw=0.0):
    cs, sn = math.cos(yaw), math.sin(yaw)
    obox(stem, c, size, (cs, sn, 0), (-sn, cs, 0), (0, 0, 1))

def boxz(stem, x, y, z0, z1, sx, sy, yaw=0.0):
    box(stem, (x, y, (z0 + z1) / 2), (sx, sy, z1 - z0), yaw)

def beam(stem, a, b, w, h=None):
    """Square (or w x h) bar from a to b, in pieces of at most 40 m (export tiles stay small)."""
    n = math.ceil(length(sub(b, a)) / 40)
    if n > 1:
        for k in range(n):
            beam(stem, add(a, mul(sub(b, a), k / n)), add(a, mul(sub(b, a), (k + 1) / n)), w, h)
        return
    ux = unit(sub(b, a))
    tmp = (0, 0, 1) if abs(ux[2]) < .95 else (1, 0, 0)
    uy = unit(cross(tmp, ux))
    uz = cross(ux, uy)
    obox(stem, mul(add(a, b), .5), (length(sub(b, a)), w, h or w), ux, uy, uz)

def frustum(stem, base, r0, r1, h, n=16, top=True, bottom=False):
    x, y, z = base
    ring0 = [(x + r0 * math.cos(2 * math.pi * k / n), y + r0 * math.sin(2 * math.pi * k / n), z) for k in range(n)]
    ring1 = [(x + r1 * math.cos(2 * math.pi * k / n), y + r1 * math.sin(2 * math.pi * k / n), z + h) for k in range(n)]
    for k in range(n):
        k1 = (k + 1) % n
        poly(stem, [ring0[k], ring0[k1], ring1[k1], ring1[k]])
    if top and r1 > 1e-3:
        poly(stem, ring1)
    if bottom:
        poly(stem, list(reversed(ring0)))

def cyl(stem, base, r, h, n=16, top=True):
    frustum(stem, base, r, r, h, n, top)

def ring_wall(stem, cx, cy, z0, h, r_out, r_in, n=32):
    """Open-topped round wall (clarifier, tank rim)."""
    outer = [(cx + r_out * math.cos(2 * math.pi * k / n), cy + r_out * math.sin(2 * math.pi * k / n)) for k in range(n)]
    inner = [(cx + r_in * math.cos(2 * math.pi * k / n), cy + r_in * math.sin(2 * math.pi * k / n)) for k in range(n)]
    for k in range(n):
        k1 = (k + 1) % n
        (ax, ay), (bx, by) = outer[k], outer[k1]
        (cx_, cy_), (dx, dy) = inner[k], inner[k1]
        poly(stem, [(ax, ay, z0), (bx, by, z0), (bx, by, z0 + h), (ax, ay, z0 + h)])
        poly(stem, [(dx, dy, z0), (cx_, cy_, z0), (cx_, cy_, z0 + h), (dx, dy, z0 + h)])
        poly(stem, [(ax, ay, z0 + h), (bx, by, z0 + h), (dx, dy, z0 + h), (cx_, cy_, z0 + h)])

def disc(stem, cx, cy, z, r, n=32):
    poly(stem, [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n), z) for k in range(n)])

def red_light(x, y, z, s=1.1):
    box("Neon_Rojo", (x, y, z + s / 2), (s, s, s))


# ---------------------------------------------------------------- terrain
def axis_lines(half):
    out = [half]
    x = half
    while x < EXTENT - 1e-6:
        o = x - half
        x = min(EXTENT, x + (8 if o < 60 else 14 if o < 200 else 22 if o < 460 else 32))
        out.append(x)
    inner = [-half + (2 * half) * k / math.ceil(2 * half / 16) for k in range(1, math.ceil(2 * half / 16))]
    return sorted([-p for p in out] + inner + out)

def terrain():
    xs, ys = axis_lines(HX), axis_lines(HY)
    h = {(i, j): ground(x, y) for i, x in enumerate(xs) for j, y in enumerate(ys)}
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            x0, x1, y0, y1 = xs[i], xs[i + 1], ys[j], ys[j + 1]
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            if abs(cx) < HX and abs(cy) < HY:
                continue                                      # the arena itself
            if math.hypot(cx, cy) > EXTENT:
                continue                                      # round, not square: no far corners
            p = [(x0, y0, h[i, j]), (x1, y0, h[i + 1, j]), (x1, y1, h[i + 1, j + 1]), (x0, y1, h[i, j + 1])]
            nz = unit(cross(sub(p[1], p[0]), sub(p[3], p[0])))[2]
            zc = sum(q[2] for q in p) / 4
            d = rect_d(cx, cy)
            # One continuous surface per material: a rock/grass checkerboard by slope made each mesh a
            # patchwork of loose quads, and Roblox's mesh LOD (low graphics quality) tore it into holes
            # and dropped whole hills as the quality level changed (2026-12-07).
            if d < 45 or (cy < -HY and abs(cx) < 120 and zc < 2):
                stem = "Limo"
            else:
                stem = "Roca"
            # split along the shorter diagonal-free way: two triangles keep hills from folding
            poly(stem, [p[0], p[1], p[2]])
            poly(stem, [p[0], p[2], p[3]])


# ---------------------------------------------------------------- north: the dam
def dam():
    n = 44
    angles = [-DA + 2 * DA * k / n for k in range(n + 1)]
    prof = [(DR, BASE), (DR, CREST), (DR - THICK_TOP, CREST), (DR - THICK_BASE, BASE)]
    for k in range(n):
        a0, a1 = angles[k], angles[k + 1]
        for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
            # upstream face, crest, downstream face (outward winding: from a1 to a0 looking downstream)
            poly("Hormigon", [arc(a1, r0, z0), arc(a0, r0, z0), arc(a0, r1, z1), arc(a1, r1, z1)])
        if k % 4 == 0:                                       # block joints on the downstream face
            jb, jt = arc(a0, face_r(BASE) - .25, BASE), arc(a0, face_r(CREST) - .25, CREST)
            beam("Basamento", jb, jt, .7, .5)
        # parapets on the crest
        for r in (DR - .3, DR - THICK_TOP + .3):
            beam("Mineral", arc(a0, r, CREST + .6), arc(a1, r, CREST + .6), .5, 1.2)
        if k % 4 == 2 and abs(a0) > math.radians(5):         # lamp posts on the downstream parapet
            b = arc(a0, DR - THICK_TOP + .4, CREST)
            boxz("Galva", b[0], b[1], CREST, CREST + 7, .35, .35)
            box("Neon_Ambar", add(b, (0, 0, 7.1)), (1.3, .5, .35), -a0)
    # spillway: piers and the hoist house over the gates, a stepped chute down the face
    sp = math.radians(4.2)
    for k in range(6):
        a = -sp + 2 * sp * k / 5
        c = arc(a, DR - THICK_TOP / 2, 0)
        box("Hormigon", (c[0], c[1], CREST + 7), (2.6, 13, 14), -a)
    hc = arc(0, DR - THICK_TOP / 2, 0)
    box("Chapa", (hc[0], hc[1], CREST + 16.5), (2 * DR * math.sin(sp) + 6, 7, 5))
    for k in range(9):
        box("Neon_Ambar", (hc[0] - 36 + 9 * k, hc[1] - 3.55, CREST + 17), (2.4, .12, .8))
    red_light(hc[0] - 43, hc[1], CREST + 19)
    red_light(hc[0] + 43, hc[1], CREST + 19)
    width = 2 * (DR - THICK_BASE) * math.sin(sp)
    steps = 18
    for k in range(steps):
        z = CREST - 2 - k * (CREST - 4) / steps
        r = face_r(z) - .9
        c = arc(0, r, z)
        box("Mineral", c, (width, 2.4, (CREST - 4) / steps + .6))
    for s in (-1, 1):                                        # chute training walls
        beam("Hormigon", arc(s * sp, face_r(CREST - 2) - 1.5, CREST + 1), arc(s * sp, face_r(4) - 1.5, 6), 2.2, 4)
    # intake towers in the reservoir, joined to the crest by footbridges
    for s in (-1, 1):
        a = s * math.radians(13)
        t = arc(a, DR + 24, 0)
        cyl("Hormigon", (t[0], t[1], 40), 7, CREST + 16 - 40, 20)
        frustum("Chapa", (t[0], t[1], CREST + 16), 7.6, 1.5, 4, 20)
        red_light(t[0], t[1], CREST + 20)
        beam("Galva", arc(a, DR, CREST + 1), arc(a, DR + 17, CREST + 1), 2.4, 1)
    # powerhouse at the toe, penstocks down the face, switchyard
    ph = arc(0, DR - THICK_BASE - 16, 0)
    gz = ground(ph[0], ph[1]) - 1
    box("Hormigon", (ph[0], ph[1], gz + 13), (92, 24, 26))
    box("Chapa", (ph[0], ph[1], gz + 26.6), (94, 26, 1.2))
    for row in (8, 18):
        for k in range(11):
            box("Neon_Ambar", (ph[0] - 40 + 8 * k, ph[1] - 12.1, gz + row), (4.2, .2, 1.6))
    for k in (-1, 0, 1):
        a = math.radians(1.6) * k
        top = arc(a, face_r(62) - 1.6, 62)
        low = arc(a, DR - THICK_BASE - 4, gz + 20)
        beam("Oxido", top, low, 3.6)
    for k in range(6):
        x = ph[0] - 50 + 20 * k
        y = ph[1] - 38
        z = ground(x, y)
        boxz("Galva", x, y, z, z + 7, 5, 4)
        boxz("Acero", x, y + 6, z, z + 14, .6, .6)
        beam("Acero", (x - 8, y + 6, z + 13), (x + 8, y + 6, z + 13), .5)
    red_light(ph[0] + 46, ph[1] + 12, gz + 27.2)
    # the reservoir: a fan of water upstream of the arch
    radii = [DR + 1 + 30 * k for k in range(10)]           # ends at y ~ 570, inside EXTENT
    fans = [math.radians(-42 + 2 * k) for k in range(43)]
    for i in range(len(radii) - 1):
        for j in range(len(fans) - 1):
            r0, r1, a0, a1 = radii[i], radii[i + 1], fans[j], fans[j + 1]
            poly("Agua", [arc(a1, r0, WATER), arc(a0, r0, WATER), arc(a0, r1, WATER), arc(a1, r1, WATER)][::-1])


# ---------------------------------------------------------------- east: process plant
def tank(x, y, r, h, stem="Oxido", light=False):
    z = ground(x, y) - .5
    cyl(stem, (x, y, z), r, h, 20, top=False)
    frustum("Galva", (x, y, z + h), r + .3, r * .25, r * .28, 20)
    ring_wall("Acero", x, y, z + h - .6, .6, r + .9, r + .3, 20)
    if light:
        red_light(x, y, z + h + r * .28)

def chimney(x, y, r, h):
    z = ground(x, y) - .5
    frustum("Hormigon", (x, y, z), r * 1.25, r, h, 16)
    cyl("Oxido", (x, y, z + h - 6), r + .15, 4, 16, top=False)
    red_light(x, y, z + h)
    red_light(x + r + .2, y, z + h * .55, .8)

def shed(x, y, sx, sy, h, yaw=0.0, teeth=4, windows=True):
    z = ground(x, y) - .5
    box("Chapa", (x, y, z + h / 2), (sx, sy, h), yaw)
    cs, sn = math.cos(yaw), math.sin(yaw)
    tw = sx / teeth
    for k in range(teeth):                                   # sawtooth roof
        lx = -sx / 2 + tw * (k + .5)
        c = (x + cs * lx, y + sn * lx, z + h + 2)
        obox("Hormigon" if k % 2 else "Chapa", c, (tw, sy, 4), (cs, sn, 0), (-sn, cs, 0), (0, 0, 1))
        if windows:
            g = (x + cs * (lx + tw / 2 - .2), y + sn * (lx + tw / 2 - .2), z + h + 2)
            obox("Vidrio", g, (.3, sy - 1, 3.2), (cs, sn, 0), (-sn, cs, 0), (0, 0, 1))
    if windows:
        for k in range(int(sx // 9)):                        # lit window band facing the arena
            lx = -sx / 2 + 4.5 + 9 * k
            c = (x + cs * lx - sn * (sy / 2 + .1), y + sn * lx + cs * (sy / 2 + .1), z + h * .62)
            box("Neon_Ambar", c, (5.5, .2, 1.4), yaw)

def tower_crane(x, y, h, jib_yaw, jib=55, counter=18, stem="Ocre"):
    z = ground(x, y) - .5
    m = 2.4
    for sx in (-1, 1):                                       # mast: four chords + bracing
        for sy in (-1, 1):
            boxz(stem, x + sx * m / 2, y + sy * m / 2, z, z + h, .35, .35)
    for k in range(int(h // 6)):
        zz = z + 3 + 6 * k
        beam(stem, (x - m / 2, y - m / 2, zz), (x + m / 2, y - m / 2, zz + 6), .2)
        beam(stem, (x - m / 2, y + m / 2, zz + 6), (x + m / 2, y + m / 2, zz), .2)
    cs, sn = math.cos(jib_yaw), math.sin(jib_yaw)
    tip = (x + cs * jib, y + sn * jib, z + h + 1)
    tail = (x - cs * counter, y - sn * counter, z + h + 1)
    beam(stem, tail, tip, 1.6, 1.8)
    beam(stem, (x, y, z + h + 9), tip, .3)
    beam(stem, (x, y, z + h + 9), tail, .3)
    boxz(stem, x, y, z + h, z + h + 9, 1, 1)
    box("Hormigon", (tail[0], tail[1], z + h - .6), (4, 3, 3), jib_yaw)
    box("Vidrio", (x + cs * 2.4, y + sn * 2.4, z + h - 1.6), (2.6, 2.4, 2.6), jib_yaw)
    beam("Acero", (tip[0] - cs * 12, tip[1] - sn * 12, z + h), (tip[0] - cs * 12, tip[1] - sn * 12, z + h - 28), .12)
    red_light(*tip[:2], tip[2] + .9, .9)
    red_light(x, y, z + h + 9)

def pipe_rack(a, b, z, step=15):
    d = sub(b, a)
    n = max(1, int(length(d) // step))
    across = unit((-d[1], d[0], 0))
    for k in range(n + 1):
        p = add(a, mul(d, k / n))
        g = ground(p[0], p[1]) - .5
        for s in (-1, 1):
            q = add(p, mul(across, s * 2.2))
            boxz("Acero", q[0], q[1], g, z + 1.2, .45, .45)
        beam("Acero", add((p[0], p[1], z), mul(across, -2.6)), add((p[0], p[1], z), mul(across, 2.6)), .45)
    for off, rad, stem in ((-1.4, .7, "Galva"), (0, .9, "Oxido"), (1.4, .55, "Petroleo")):
        o = mul(across, off)
        beam(stem, add((a[0], a[1], z + .4 + rad), o), add((b[0], b[1], z + .4 + rad), o), 2 * rad)

def east():
    for x, y, r, h, stem, light in ((180, 92, 14, 20, "Oxido", False), (214, 100, 11, 17, "Galva", False),
                                    (248, 86, 14, 23, "Oxido", True), (188, 44, 9, 15, "Galva", False),
                                    (300, 124, 17, 26, "Galva", True), (312, 46, 12, 18, "Oxido", False),
                                    (345, 90, 10, 14, "Galva", False)):
        tank(x, y, r, h, stem, light)
    chimney(268, -8, 3.2, 78)
    chimney(290, 8, 2.6, 62)
    tower_crane(208, -26, 54, math.radians(168))
    shed(182, -76, 62, 32, 14, 0, 5)
    shed(266, -96, 48, 40, 18, math.radians(8), 4)
    shed(330, -30, 36, 54, 12, math.radians(90), 3, windows=False)
    pipe_rack((112, -132, 0), (360, -132, 0), 6)
    pipe_rack((132, -126, 0), (132, 150, 0), 7)


# ---------------------------------------------------------------- west: treatment works
def clarifier(x, y, r):
    z = ground(x, y) - .3
    ring_wall("Hormigon", x, y, z, 3.8, r, r - .8, 36)
    disc("Agua", x, y, z + 2.9, r - .8, 36)
    cyl("Hormigon", (x, y, z), 2.2, 5, 12)
    beam("Galva", (x - r, y, z + 4.6), (x + 1, y, z + 4.6), 2.4, .6)
    boxz("Galva", x - r + 1.5, y, z + 3.8, z + 7, 2.6, 3)

def water_tower(x, y):
    z = ground(x, y) - .5
    for sx in (-1, 1):
        for sy in (-1, 1):
            beam("Acero", (x + sx * 7, y + sy * 7, z), (x + sx * 4.5, y + sy * 4.5, z + 32), .8)
    for zz in (10, 21):
        f = 7 - 2.5 * zz / 32
        for a, b in (((-f, -f), (f, -f)), ((f, -f), (f, f)), ((f, f), (-f, f)), ((-f, f), (-f, -f))):
            beam("Acero", (x + a[0], y + a[1], z + zz), (x + b[0], y + b[1], z + zz), .4)
    frustum("Galva", (x, y, z + 30), 3, 9.5, 4, 20, top=False, bottom=True)
    cyl("Galva", (x, y, z + 34), 9.5, 10, 20, top=False)
    frustum("Chapa", (x, y, z + 44), 9.8, 1, 3.5, 20)
    red_light(x, y, z + 47.5)

def portal_crane(x, y, span, h, yaw):
    z = ground(x, y) - .5
    cs, sn = math.cos(yaw), math.sin(yaw)
    for s in (-1, 1):
        fx, fy = x + cs * s * span / 2, y + sn * s * span / 2
        for t in (-1, 1):
            beam("Ocre", (fx - sn * t * 5, fy + cs * t * 5, z), (fx, fy, z + h), 1.1)
    beam("Ocre", (x - cs * (span / 2 + 8), y - sn * (span / 2 + 8), z + h + 1), (x + cs * (span / 2 + 8), y + sn * (span / 2 + 8), z + h + 1), 2.2, 2.6)
    box("Ocre", (x + cs * 6, y + sn * 6, z + h - .8), (4, 5, 2.4), yaw)
    red_light(x + cs * (span / 2 + 8), y + sn * (span / 2 + 8), z + h + 2.3, .8)

def west():
    clarifier(-205, 62, 22)
    clarifier(-268, 62, 22)
    clarifier(-236, 4, 18)
    water_tower(-168, 122)
    shed(-232, -92, 70, 36, 16, 0, 6)
    shed(-312, -62, 40, 30, 22, math.radians(-10), 3)
    portal_crane(-318, 18, 46, 20, math.radians(90))
    chimney(-336, 116, 3, 70)
    pipe_rack((-128, -128, 0), (-128, 140, 0), 6)
    pipe_rack((-128, 100, 0), (-300, 100, 0), 6)


# ---------------------------------------------------------------- south: river, viaduct, power line
def south():
    for k in range(int((EXTENT - HY - 4) // 40)):            # channelled river
        y0, y1 = -HY - 4 - 40 * k, -HY - 4 - 40 * (k + 1)
        poly("Agua", [(-31, y1, -4.2), (31, y1, -4.2), (31, y0, -4.2), (-31, y0, -4.2)])
        for s in (-1, 1):
            boxz("Hormigon", s * 32, (y0 + y1) / 2, -8, .6, 1.6, 40)
    vy, top = -330.0, 24.0                                   # viaduct
    x = -EXTENT + 20
    while x < EXTENT - 20:
        x1 = min(x + 40, EXTENT - 20)
        box("Hormigon", ((x + x1) / 2, vy, top - 1.3), (x1 - x, 16, 2.6))
        for s in (-1, 1):
            box("Mineral", ((x + x1) / 2, vy + s * 7.7, top + .5), (x1 - x, .5, 1))
        x = x1
    for k in range(-int((EXTENT - 30) // 60), int((EXTENT - 30) // 60) + 1):
        px = 60 * k
        g = ground(px, vy)
        if g < top - 4:
            boxz("Hormigon", px, vy, min(g, -6) - 2, top - 2.6, 5, 9)
        if k % 2 == 0:
            for s in (-1, 1):
                b = (px + 20, vy + s * 7.7, top + 1)
                boxz("Galva", b[0], b[1], top, top + 9, .35, .35)
                box("Neon_Ambar", (b[0], b[1] - s * 1.2, top + 9.1), (.5, 1.6, .35))
    # pumping station by the river
    boxz("Hormigon", -72, -170, ground(-72, -170) - .5, 9, 30, 18)
    for k in range(3):
        box("Neon_Ambar", (-82 + 10 * k, -160.9, 6), (4, .2, 1.2))
    power_line()

def pylon(x, y, yaw, h=44.0):
    z = ground(x, y) - .5
    cs, sn = math.cos(yaw), math.sin(yaw)
    def at(lx, ly, lz): return (x + cs * lx - sn * ly, y + sn * lx + cs * ly, z + lz)
    b, t = 5.0, 1.3
    for sx in (-1, 1):
        for sy in (-1, 1):
            beam("Galva", at(sx * b, sy * b, 0), at(sx * t, sy * t, h), .45)
    for zz in range(0, int(h) - 6, 7):                       # bracing on two faces
        f0, f1 = b - (b - t) * zz / h, b - (b - t) * (zz + 7) / h
        for sy in (-1, 1):
            beam("Galva", at(-f0, sy * f0, zz), at(f1, sy * f1, zz + 7), .18)
            beam("Galva", at(sy * f0, -f0, zz), at(sy * f1, f1, zz + 7), .18)
    arms = ((h - 12, 11), (h - 4, 8))
    for zz, w in arms:
        beam("Galva", at(0, -w, zz), at(0, w, zz), .5, .9)
    beam("Galva", at(0, -t, h), at(0, t, h), .4)
    red_light(*at(0, 0, h)[:2], z + h + .4, .8)
    return [at(0, s * (w - .6), zz - 2.5) for zz, w in arms for s in (-1, 1)]

def power_line():
    path = [(165, 215), (360, 300), (452, 140), (462, -30), (430, -200), (290, -262), (140, -272), (-10, -276),
            (-160, -272), (-310, -262), (-448, -200), (-478, -30), (-470, 150), (-380, 300), (-165, 215)]
    tips = []
    for k, (x, y) in enumerate(path):
        a = path[max(k - 1, 0)]
        b = path[min(k + 1, len(path) - 1)]
        yaw = math.atan2(b[1] - a[1], b[0] - a[0])
        tips.append(pylon(x, y, yaw))
    for p, q in zip(tips, tips[1:]):
        for a, b in zip(p, q):
            span = length(sub(b, a))
            n = 8
            pts = []
            for k in range(n + 1):
                t = k / n
                m = add(a, mul(sub(b, a), t))
                pts.append((m[0], m[1], m[2] - span * .045 * 4 * t * (1 - t)))
            for u, v in zip(pts, pts[1:]):
                beam("Acero", u, v, .32)


# ---------------------------------------------------------------- right past the walls
def surroundings():
    road, w = 22.0, 9.0                                       # service road ring
    for s in (-1, 1):
        box("Vial", (0, s * (HY + road), .08), (2 * (HX + road) + w, w, .3))
        box("Vial", (s * (HX + road), 0, .08), (w, 2 * (HY + road) - w, .3))
    poles = []
    for k in range(9):
        poles.append((-HX - 10 + (2 * HX + 20) * k / 8, HY + road + 5.5))
        poles.append((-HX - 10 + (2 * HX + 20) * k / 8, -HY - road - 5.5))
    for k in range(1, 5):
        poles.append((HX + road + 5.5, -HY - 10 + (2 * HY + 20) * k / 5))
        poles.append((-HX - road - 5.5, -HY - 10 + (2 * HY + 20) * k / 5))
    for x, y in poles:
        boxz("Galva", x, y, 0, 15, .45, .45)
        dx = -1 if x > HX else 1 if x < -HX else 0
        dy = -1 if y > HY else 1 if y < -HY else 0
        head = (x + dx * 2.6, y + dy * 2.6, 15)
        beam("Galva", (x, y, 14.8), head, .3)
        box("Neon_Ambar", add(head, (0, 0, -.25)), (1.6, 1.6, .3))
    colours = ["Oxido", "Petroleo", "Ocre", "Chapa", "Oxido", "Galva"]
    k = 0
    for bx, by, rows, cols, levels, yaw in ((142, -38, 2, 3, 3, 0), (-140, 28, 3, 2, 2, math.radians(90)),
                                           (128, 78, 2, 2, 2, math.radians(90)), (-150, -40, 2, 3, 3, 0),
                                           (60, -102, 1, 4, 2, 0), (-70, 102, 1, 4, 3, 0)):
        cs, sn = math.cos(yaw), math.sin(yaw)
        for r in range(rows):
            for c in range(cols):
                for l in range(levels - (r + c) % 2):
                    lx, ly = (c - (cols - 1) / 2) * 12.6, (r - (rows - 1) / 2) * 2.7
                    box(colours[k % len(colours)], (bx + cs * lx - sn * ly, by + sn * lx + cs * ly, ground(bx, by) + 1.3 + 2.6 * l),
                        (12.2, 2.44, 2.6), yaw)
                    k += 1


# ---------------------------------------------------------------- build
terrain()
dam()
east()
west()
south()
surroundings()

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
coll = bpy.data.collections.new("AL_Fondo")
scene.collection.children.link(coll)

def material(stem):
    m = bpy.data.materials.get(stem)
    if m:
        return m
    m = bpy.data.materials.new(stem)
    m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    hexv = COLOURS[stem]
    srgb = [int(hexv[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in srgb]
    bsdf.inputs["Base Color"].default_value = (*lin, 1)
    if stem in NEON:
        for name in ("Emission Color", "Emission"):
            if name in bsdf.inputs:
                bsdf.inputs[name].default_value = (*lin, 1)
                break
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = 3.0
    m.diffuse_color = (*lin, 1)
    return m

counter = 0
report = {}
made = []
for stem in sorted(POLYS):
    tiles = defaultdict(list)
    for p in POLYS[stem]:
        cx = sum(q[0] for q in p) / len(p)
        cy = sum(q[1] for q in p) / len(p)
        tiles[sector(cx, cy)].append(p)
    for key in sorted(tiles):
        chunk, tris = [], 0
        chunks = []
        for p in tiles[key]:
            t = len(p) - 2
            if tris + t > TRI_CAP and chunk:
                chunks.append(chunk)
                chunk, tris = [], 0
            chunk.append(p)
            tris += t
        if chunk:
            chunks.append(chunk)
        for polys in chunks:
            counter += 1
            name = "AL__%s__FO%03d" % (stem, counter)
            index, verts, faces = {}, [], []
            for p in polys:
                f = []
                for q in p:
                    k = (round(q[0], 3), round(q[1], 3), round(q[2], 3)) if stem in SMOOTH else None
                    if k is not None and k in index:
                        f.append(index[k])
                        continue
                    verts.append(q)
                    if k is not None:
                        index[k] = len(verts) - 1
                    f.append(len(verts) - 1)
                faces.append(f)
            # Pull the bounding box towards the arena (see SECTORS_N): a 0.5 m triangle 30 m under the
            # floor stretches it inwards as far as the 2048-stud limit allows, so its centre is nearer.
            blo = [min(v[i] for v in verts) for i in range(2)]
            bhi = [max(v[i] for v in verts) for i in range(2)]
            reach = 2040 / S - 1
            anchor = []
            for i in range(2):
                if blo[i] > 0:
                    anchor.append(max(bhi[i] - reach, -bhi[i]))
                elif bhi[i] < 0:
                    anchor.append(min(blo[i] + reach, -blo[i]))
                else:
                    anchor.append((blo[i] + bhi[i]) / 2)
            if anchor[0] < blo[0] or anchor[0] > bhi[0] or anchor[1] < blo[1] or anchor[1] > bhi[1]:
                ax, ay = anchor
                base = len(verts)
                verts += [(ax, ay, -30.0), (ax + .5, ay, -30.0), (ax, ay + .5, -30.0)]
                faces.append([base, base + 2, base + 1])
            lo = [min(v[i] for v in verts) for i in range(3)]
            hi = [max(v[i] for v in verts) for i in range(3)]
            centre = [(lo[i] + hi[i]) / 2 for i in range(3)]
            me = bpy.data.meshes.new(name)
            me.from_pydata([(v[0] - centre[0], v[1] - centre[1], v[2] - centre[2]) for v in verts], [], faces)
            me.validate()
            me.update()
            for pg in me.polygons:
                pg.use_smooth = stem in SMOOTH
            me.materials.append(material(stem))
            ob = bpy.data.objects.new(name, me)
            ob.location = centre
            coll.objects.link(ob)
            tri = sum(len(f) - 2 for f in faces)
            made.append(ob)
            size_studs = max(hi[i] - lo[i] for i in range(3)) * S
            assert size_studs < 2048, "%s is %.0f studs across" % (name, size_studs)
            r = report.setdefault(stem, dict(meshes=0, tris=0))
            r["meshes"] += 1
            r["tris"] += tri

bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND, compress=True)

# ---------------------------------------------------------------- export (studs), same as hq_build
SM = Matrix.Scale(S, 4)
for ob in made:
    ob.data.transform(SM)
    ob.location = [c * S for c in ob.location]
anchors = []
for nm, p in (("0", (0, 0, 0)), ("X", (30, 0, 0)), ("N", (0, 30, 0))):
    me = bpy.data.meshes.new("AL_Ancla_" + nm)
    h = .15
    me.from_pydata([(x, y, z) for x in (-h, h) for y in (-h, h) for z in (-h, h)], [],
                   [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    a = bpy.data.objects.new("AL_Ancla_%s_Fondo" % nm, me)
    a.location = p
    coll.objects.link(a)
    anchors.append(a)
bpy.ops.object.select_all(action="DESELECT")
for ob in made + anchors:
    ob.select_set(True)
bpy.context.view_layer.objects.active = made[0]
os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
bpy.ops.export_scene.gltf(filepath=OUT_GLB, export_format="GLB", use_selection=True, export_materials="EXPORT",
                          export_apply=False, export_yup=True, export_normals=True, export_texcoords=False)
total = sum(r["tris"] for r in report.values())
print("FONDO meshes=%d tris=%d glb=%.2f MB" % (len(made), total, os.path.getsize(OUT_GLB) / 1e6))
for stem, r in sorted(report.items()):
    print("  %-11s meshes=%3d tris=%6d" % (stem, r["meshes"], r["tris"]))
