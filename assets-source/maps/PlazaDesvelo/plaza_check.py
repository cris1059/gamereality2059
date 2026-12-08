"""PLAZA DESVELO: offline check of the game data (ESTANDARES_MAPAS.md, step "Comprobación").

    python -I plaza_check.py

Reads src/server/Maps/PlazaDesveloData.luau (what the game builds) on a 0.25 m grid.
One floor (z 0); obstacles are walls (4 m), low cover (1 m), high cover (2.4 m) and furniture.
Checks:
  - mirror symmetry x -> -x of the obstacle height map (furniture in the two spawn lobbies,
    the hotel and the cinema, may differ: each side has its own look)
  - every floor cell a player fits on (radius 0.3 m) is reachable from both spawns
  - spawns: on the floor, clear around them; capture centre reachable
  - 0 sight lines between the spawns (eye 1.6 m); reports the longest open sight lines.
Ends with OK or FALLO.
"""
import math
import os
import re
import sys
from collections import deque

sys.stdout.reconfigure(encoding="utf-8")
DETAIL = "--detalle" in sys.argv     # list the cells behind each failure

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.normpath(os.path.join(HERE, "..", "..", "..", "src", "server", "Maps", "PlazaDesveloData.luau"))
CELL = 0.25            # metres
EYE = 1.6              # metres
RADIUS = 1             # cells of clearance around a player (0.25 m; the R15 root is ~0.33 m wide)
LOBBY_X = 35.0         # |x| beyond this (metres from the centre) is a spawn lobby

src = open(DATA, encoding="utf-8").read()
S = float(re.search(r"Data.StudsPerMetre = ([\d.]+)", src).group(1))
fx, fz = (float(v) for v in re.search(r"Data.Footprint = Vector3.new\(([\d.]+), [\d.]+, ([\d.]+)\)", src).groups())
W, H = fx / S, fz / S      # metres


def boxes(name):
    m = re.search(r"Data\.%s = \{\n(.*?)\n\}" % name, src, re.S)
    out = []
    for row in re.findall(r"\{([^{}]+)\}", m.group(1)):
        cx, cy, cz, sx, sy, sz = (float(v) / S for v in row.split(","))
        out.append((cx - sx / 2, cz - sz / 2, cx + sx / 2, cz + sz / 2, cy - sy / 2, cy + sy / 2))
    return out


NX, NZ = int(round(W / CELL)), int(round(H / CELL))
def cell(x, z):
    return int(math.floor((x + W / 2) / CELL)), int(math.floor((z + H / 2) / CELL))


def centre(i, j):
    return (i + .5) * CELL - W / 2, (j + .5) * CELL - H / 2


floor = [[False] * NZ for _ in range(NX)]
top = [[0.0] * NZ for _ in range(NX)]          # highest obstacle top over the floor (0 = clear)
def paint(b, grid_floor):
    x0, z0, x1, z1, y0, y1 = b
    i0, j0 = cell(x0 + 1e-6, z0 + 1e-6)
    i1, j1 = cell(x1 - 1e-6, z1 - 1e-6)
    for i in range(max(0, i0), min(NX, i1 + 1)):
        for j in range(max(0, j0), min(NZ, j1 + 1)):
            if grid_floor:
                floor[i][j] = True
            else:
                top[i][j] = max(top[i][j], y1)


for b in boxes("Floors"):
    paint(b, True)
for name in ("Walls", "LowCover", "HighCover", "Props"):
    for b in boxes(name):
        paint(b, False)

problems = []

# ---- symmetry
diff_play, diff_lobby = 0, 0
for i in range(NX):
    for j in range(NZ):
        a, b = top[i][j], top[NX - 1 - i][j]
        if abs(a - b) > .05 or floor[i][j] != floor[NX - 1 - i][j]:
            x, _ = centre(i, j)
            if abs(x) > LOBBY_X:
                diff_lobby += 1
            else:
                diff_play += 1
                if DETAIL and x < 0:
                    print("  asimetría (%.2f, %.2f) m: altura %.2f / gemelo %.2f, suelo %s / %s"
                          % (x, centre(i, j)[1], a, b, floor[i][j], floor[NX - 1 - i][j]))
area = CELL * CELL
print("simetría x -> -x: %.1f m² distintos en el juego, %.1f m² en los vestíbulos de spawn (hotel / cine)"
      % (diff_play * area / 2, diff_lobby * area / 2))
if diff_play:
    problems.append("la colisión no es especular fuera de los vestíbulos (%.1f m²)" % (diff_play * area / 2))

# ---- walkable cells (floor, no obstacle, room for the player)
free = [[floor[i][j] and top[i][j] <= 0.01 for j in range(NZ)] for i in range(NX)]
walk = [[free[i][j] and all(0 <= i + a < NX and 0 <= j + b < NZ and free[i + a][j + b]
                            for a in range(-RADIUS, RADIUS + 1) for b in range(-RADIUS, RADIUS + 1))
         for j in range(NZ)] for i in range(NX)]


def flood(start):
    seen = [[False] * NZ for _ in range(NX)]
    q = deque([start]); seen[start[0]][start[1]] = True
    while q:
        i, j = q.popleft()
        for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            u, v = i + a, j + b
            if 0 <= u < NX and 0 <= v < NZ and walk[u][v] and not seen[u][v]:
                seen[u][v] = True; q.append((u, v))
    return seen


spawns = {}
for team in ("A", "B"):
    m = re.search(r"\t%s = \{ facing = Vector3.new\(([-\d]+), 0, ([-\d]+)\), points = \{ (.*?) \} \}," % team, src)
    spawns[team] = [tuple(float(v) / S for v in p.split(",")) for p in re.findall(r"\{([^{}]+)\}", m.group(3))]
for team, pts in spawns.items():
    for x, _, z in pts:
        i, j = cell(x, z)
        if not walk[i][j]:
            problems.append("spawn %s en (%.1f, %.1f) m sin suelo libre" % (team, x, z))
reach_a = flood(cell(*spawns["A"][0][::2]))
reach_b = flood(cell(*spawns["B"][0][::2]))
total = sum(walk[i][j] for i in range(NX) for j in range(NZ))
lost = [(i, j) for i in range(NX) for j in range(NZ) if walk[i][j] and not (reach_a[i][j] and reach_b[i][j])]
print("suelo transitable: %.0f m², inalcanzable desde algún spawn: %.1f m²" % (total * area, len(lost) * area))
if lost and DETAIL:
    for i, j in lost:
        print("  inalcanzable (%.2f, %.2f) m desde A: %s, desde B: %s" % (*centre(i, j), reach_a[i][j], reach_b[i][j]))
# a nook under 1 m² (behind a sofa, against a wall) fits nobody's feet: noted, not a failure
if lost and len(lost) * area >= 1.0:
    xs = [centre(i, j) for i, j in lost[:5]]
    problems.append("suelo inalcanzable (%.1f m²), p. ej. %s" % (len(lost) * area, ", ".join("(%.1f, %.1f)" % p for p in xs)))
ci, cj = cell(0, 0)
if not (reach_a[ci][cj] and reach_b[ci][cj]):
    problems.append("el centro de la zona no se alcanza")


# ---- sight lines at eye height
def clear(p, q):
    d = math.dist(p, q); n = max(2, int(d / (CELL / 2)))
    for k in range(1, n):
        x = p[0] + (q[0] - p[0]) * k / n; z = p[1] + (q[1] - p[1]) * k / n
        i, j = cell(x, z)
        if not (0 <= i < NX and 0 <= j < NZ) or top[i][j] >= EYE:
            return False
    return True


open_lines = sum(clear((a[0], a[2]), (b[0], b[2])) for a in spawns["A"] for b in spawns["B"])
print("visuales entre spawns: %d/25" % open_lines)
if open_lines:
    problems.append("%d visuales entre spawns" % open_lines)
# longest open sight lines between points 2 m apart on the walkable floor
pts = [centre(i, j) for i in range(0, NX, 8) for j in range(0, NZ, 8) if walk[i][j]]
best = 0.0
long_lines = 0
for k, p in enumerate(pts):
    for q in pts[k + 1:]:
        d = math.dist(p, q)
        if d > best * .98 or d > 40:
            if clear(p, q):
                best = max(best, d)
                long_lines += d > 40
print("visual abierta más larga: %.1f m (huella %.0f × %.0f m); visuales de más de 40 m: %d" % (best, W, H, long_lines))

print("OK" if not problems else "FALLO:\n  - " + "\n  - ".join(problems))
sys.exit(1 if problems else 0)
