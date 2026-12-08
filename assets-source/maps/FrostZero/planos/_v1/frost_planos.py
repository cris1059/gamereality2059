"""FROST//ZERO · láminas de planos (SVG -> PNG con el RasterizePlan.exe de El Aliviadero).
python -I frost_planos.py   ->   01_planta_general.png, 02_alturas_y_conexiones.png, 03_secciones.png, 04_punto_de_captura.png
"""
import math
import subprocess
import sys
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import frost_layout as L  # noqa: E402

RASTER = HERE.parent.parent / "ElAliviadero" / "work" / "RasterizePlan.exe"
W, H = 1810, 1110
BG = "#0C1218"
INK = "#E4ECF1"
MUTED = "#8C9BA8"
ACC = "#6FE3FF"
TEAM = {"A": "#4FD3FF", "B": "#FF8A4C"}
T_FONT, B_FONT, M_FONT = "Bahnschrift", "Segoe UI", "Consolas"


class Sheet:
    def __init__(self, w=W, h=H):
        self.w, self.h, self.out = w, h, []

    def put(self, s):
        self.out.append(s)

    def rect(self, x, y, w, h, f="none", st="none", sw=0, op=1):
        self.put(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" fill="{f}" stroke="{st}" '
                 f'stroke-width="{sw}" opacity="{op}"/>')

    def circle(self, x, y, r, f="none", st="none", sw=0, op=1):
        self.put(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="{f}" stroke="{st}" stroke-width="{sw}" '
                 f'opacity="{op}"/>')

    def poly(self, pts, f="none", st="none", sw=0, op=1, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.put(f'<polygon points="{" ".join("%.2f,%.2f" % p for p in pts)}" fill="{f}" stroke="{st}" '
                 f'stroke-width="{sw}" opacity="{op}"{d}/>')

    def line(self, pts, st, sw=1, op=1, dash=None, cap="round"):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.put(f'<polyline points="{" ".join("%.2f,%.2f" % p for p in pts)}" fill="none" stroke="{st}" '
                 f'stroke-width="{sw}" opacity="{op}" stroke-linecap="{cap}" stroke-linejoin="round"{d}/>')

    def segs(self, segs, st, sw=1, op=1):
        if segs:
            d = " ".join("M %.2f %.2f L %.2f %.2f" % (a[0], a[1], b[0], b[1]) for a, b in segs)
            self.put(f'<path d="{d}" fill="none" stroke="{st}" stroke-width="{sw}" opacity="{op}"/>')

    def text(self, x, y, t, size=16, c=INK, w=400, anchor="start", font=B_FONT, track=0, op=1):
        self.put(f'<text x="{x:.2f}" y="{y:.2f}" font-family="{font}" font-size="{size}" fill="{c}" '
                 f'font-weight="{w}" text-anchor="{anchor}" letter-spacing="{track}" opacity="{op}">{escape(t)}</text>')

    def image(self, x, y, w, h, b64):
        self.put(f'<image x="{x}" y="{y}" width="{w}" height="{h}" href="data:image/png;base64,{b64}"/>')

    def save(self, name, scale=1.4):
        svg = HERE / (name + ".svg")
        svg.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}">'
                       + "".join(self.out) + "</svg>", encoding="utf-8")
        png = HERE / (name + ".png")
        r = subprocess.run([str(RASTER), str(svg), str(png), str(scale)], capture_output=True, text=True)
        if r.returncode:
            raise SystemExit(r.stdout + r.stderr)
        svg.unlink()
        print(name, r.stdout.strip())


# ───────────────────────── geometría ─────────────────────────
def footprint(e, n=36):
    k, g = e["kind"], e["geo"]
    if k in ("box", "floor", "ramp", "stairs"):
        x0, y0, x1, y1 = g[:4]
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    if k == "cyl":
        cx, cy, r = g
        return [(cx + r * math.cos(i * math.tau / n), cy + r * math.sin(i * math.tau / n)) for i in range(n)]
    if k == "obox":
        cx, cy, w, d, a = g
        u, v = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
        return [(cx + sx * w / 2 * u[0] + sy * d / 2 * v[0], cy + sx * w / 2 * u[1] + sy * d / 2 * v[1])
                for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return []


def inside(e, x, y, z):
    if not e["collide"] or e["kind"] in ("torus",):
        return False
    if not (e["z0"] - 1e-6 <= z <= e["z1"] + 1e-6):
        if e["kind"] not in ("ramp", "stairs"):
            return False
    k, g = e["kind"], e["geo"]
    if k in ("box", "floor"):
        return g[0] <= x <= g[2] and g[1] <= y <= g[3]
    if k == "cyl":
        return (x - g[0]) ** 2 + (y - g[1]) ** 2 <= g[2] ** 2
    if k == "obox":
        cx, cy, w, d, a = g
        dx, dy = x - cx, y - cy
        return abs(dx * math.cos(a) + dy * math.sin(a)) <= w / 2 and abs(-dx * math.sin(a) + dy * math.cos(a)) <= d / 2
    if k in ("ramp", "stairs"):
        x0, y0, x1, y1, dr = g
        if not (x0 <= x <= x1 and y0 <= y <= y1):
            return False
        t = {"N": (y - y0) / (y1 - y0), "S": (y1 - y) / (y1 - y0), "E": (x - x0) / (x1 - x0),
             "W": (x1 - x) / (x1 - x0)}[dr]
        return e["z0"] - .5 <= z <= e["z0"] + t * (e["z1"] - e["z0"])
    return False


class Plan:
    """Proyección de planta: metros -> píxeles."""

    def __init__(self, sheet, X, Y, S, x0=-96, y1=60):
        self.s, self.X, self.Y, self.S, self.x0, self.y1 = sheet, X, Y, S, x0, y1

    def p(self, q):
        return (self.X + (q[0] - self.x0) * self.S, self.Y + (self.y1 - q[1]) * self.S)

    def pts(self, qs):
        return [self.p(q) for q in qs]

    def hatch(self, x0, y0, x1, y1, step=2.6, col="#24303C", sw=1):
        segs = []
        w, h = x1 - x0, y1 - y0
        c = -h
        while c < w:
            a = (x0 + max(c, 0), y0 + max(-c, 0))
            t = min(w - max(c, 0), h - max(-c, 0))
            b = (a[0] + t, a[1] + t)
            segs.append((self.p(a), self.p(b)))
            c += step
        self.s.segs(segs, col, sw)

    def stairs(self, e, fill="#3A4654", tread="#9FB0BE", arrow=INK):
        x0, y0, x1, y1, dr = e["geo"]
        self.s.poly(self.pts(footprint(e)), fill, "#7D8E9C", .8)
        segs = []
        if dr in "NS":
            n = int((y1 - y0) / .8)
            for i in range(1, n):
                y = y0 + i * (y1 - y0) / n
                segs.append((self.p((x0, y)), self.p((x1, y))))
        else:
            n = int((x1 - x0) / .8)
            for i in range(1, n):
                x = x0 + i * (x1 - x0) / n
                segs.append((self.p((x, y0)), self.p((x, y1))))
        self.s.segs(segs, tread, .7, .7)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        v = {"N": (0, 1), "S": (0, -1), "E": (1, 0), "W": (-1, 0)}[dr]
        half = (abs(v[0]) * (x1 - x0) + abs(v[1]) * (y1 - y0)) / 2 - .6
        a, b = (cx - v[0] * half, cy - v[1] * half), (cx + v[0] * half, cy + v[1] * half)
        self.s.line([self.p(a), self.p(b)], arrow, 1.6)
        self.arrowhead(a, b, arrow, 1.1)

    def arrowhead(self, a, b, col, size=1.6, op=1):
        dx, dy = b[0] - a[0], b[1] - a[1]
        d = math.hypot(dx, dy) or 1
        ux, uy = dx / d, dy / d
        p1 = (b[0] - ux * size * 1.7 + uy * size, b[1] - uy * size * 1.7 - ux * size)
        p2 = (b[0] - ux * size * 1.7 - uy * size, b[1] - uy * size * 1.7 + ux * size)
        self.s.poly(self.pts([b, p1, p2]), col, op=op)


ZONE_FILL = {"spawn_A": "#0E3842", "spawn_B": "#43271A", "contencion": "#212D3A", "central": "#263747",
             "norte": "#2D3139", "carga": "#2D3139", "alto": "#1F8C88"}
CONT = ["#B5513A", "#3F6F93", "#C08A2E"]


def zone_fill(z):
    if z in ZONE_FILL:
        return ZONE_FILL[z]
    return ZONE_FILL.get(z.split("_")[0], "#2A3340")


def draw_plan(pl, mode="general"):
    s = pl.s
    S = pl.S
    # base fuera de juego
    s.rect(*pl.p((-96, 60)), 192 * S, 120 * S, "#141B23", "#55636F", 2)
    pl.hatch(-96, -60, 96, 60, 3.0, "#1B2430", 1)
    lv = {-4: "#4B3D86", 0: "#2E3A47", 6: "#1F8C88"}
    # suelos de superficie
    for e in L.EL:
        if e["kind"] == "floor" and e["role"] == "suelo":
            f = zone_fill(e["zone"]) if mode == "general" else lv[0]
            s.poly(pl.pts(footprint(e)), f)
    # cuadrícula de 10 m
    segs = []
    for x in range(-90, 91, 10):
        segs.append((pl.p((x, -60)), pl.p((x, 60))))
    for y in range(-60, 61, 10):
        segs.append((pl.p((-96, y)), pl.p((96, y))))
    s.segs(segs, "#FFFFFF", .5, .05)
    # edificios fuera de juego
    for e in L.EL:
        if e["role"] == "edificio" and e["kind"] != "cyl":
            fp = pl.pts(footprint(e))
            s.poly(fp, "#18212B", "#46535F", 1.2)
            x0, y0, x1, y1 = e["geo"]
            pl.hatch(x0, y0, x1, y1, 2.2, "#26313D", .8)
    # túneles (bajo la banda sur)
    for e in L.EL:
        if e["role"] == "tunel":
            s.poly(pl.pts(footprint(e)), "#3A2F63" if mode == "general" else lv[-4], op=.92)
    for e in L.EL:
        if e["kind"] == "ramp":
            s.poly(pl.pts(footprint(e)), "#3A2F63" if mode == "general" else "#5D4FA0", op=.95)
    # contorno de túneles: celdas límite
    cells = L.tunnel_cells()
    segs = []
    for (x, y) in cells:
        for dx, dy, a, b in ((1, 0, (x + 1, y), (x + 1, y + 1)), (-1, 0, (x, y), (x, y + 1)),
                             (0, 1, (x, y + 1), (x + 1, y + 1)), (0, -1, (x, y), (x + 1, y))):
            if (x + dx, y + dy) not in cells:
                segs.append((pl.p(a), pl.p(b)))
    s.segs(segs, "#9C88F2", 1.3, .9)
    # nivel +6
    for e in L.EL:
        if e["role"] == "alto":
            s.poly(pl.pts(footprint(e)), ZONE_FILL["alto"], "#5BE6DC", 1, .78)
    # escaleras y rampas
    for e in L.EL:
        if e["kind"] == "stairs":
            pl.stairs(e)
        if e["kind"] == "ramp":
            pl.stairs(e, fill="#4A3F7C", tread="#8C7BD6")
    # techos (contorno discontinuo)
    for e in L.EL:
        if e["role"] == "techo":
            s.poly(pl.pts(footprint(e)), "none", "#93A3B1", .9, .55, "5 4")
    # torres cilíndricas fuera de juego
    for e in L.EL:
        if e["role"] == "edificio" and e["kind"] == "cyl":
            cx, cy, r = e["geo"]
            c = pl.p((cx, cy))
            s.circle(c[0], c[1], r * S, "#1C2530", "#5E6C79", 1.5)
            s.circle(c[0], c[1], r * S * .62, "none", "#3B4855", 1)
    # muros, coberturas, contenedores, tanques
    for e in L.EL:
        r = e["role"]
        if e["kind"] == "torus":
            continue
        fp = pl.pts(footprint(e))
        if r == "muro" or (r == "deco" and e["collide"]):
            s.poly(fp, "#9AA8B5", "#C9D3DB", .5)
        elif r == "contenedor":
            s.poly(fp, CONT[e.get("tint", 0)], "#F2E6D8", 1.4 if e["z1"] > 3 else .6)
            if e["z1"] > 3:
                a, b, c_, d = fp
                s.segs([(a, c_), (b, d)], "#F2E6D8", .6, .55)
        elif r == "tanque":
            cx, cy, rr = e["geo"]
            c = pl.p((cx, cy))
            s.circle(c[0], c[1], rr * S, "#6F95A6", "#D6EEF7", 1.2)
            s.circle(c[0], c[1], rr * S * .55, "none", "#D6EEF7", .7, .6)
        elif r == "cob_alta":
            s.poly(fp, "#A9BCCB", "#EEF4F8", .8)
        elif r == "cob_baja":
            s.poly(fp, "#4F6E80", "#A6D6EA", .9)
    # punto de captura
    c = pl.p((0, 0))
    for e in L.EL:
        if e["role"] in ("estrado", "anillo", "nucleo"):
            rr = e["geo"][2]
            f = {"estrado": "#2B4459", "anillo": "#3B607E", "nucleo": "#9FF3FF"}[e["role"]]
            s.circle(c[0], c[1], rr * S, f, "#86E4FF", 1 if e["role"] != "nucleo" else 2)
    for e in L.EL:  # consolas del estrado encima
        if e["role"] == "cob_baja" and e["kind"] == "obox":
            s.poly(pl.pts(footprint(e)), "#4F6E80", "#A6D6EA", .9)
    s.circle(c[0], c[1], L.CAPTURE["radius"] * S, "none", "#EAF8FF", 2.4)
    corona(pl, .22)
    return pl


def corona(pl, op=.30):
    segs = [e for e in L.EL if e["role"] == "corona"]
    for e in segs:
        pl.s.poly(pl.pts(footprint(e)), "#8FDDF0", op=op)
    c = pl.p((0, 0))
    for r in (L.CROWN["r0"], L.CROWN["r1"]):
        pl.s.circle(c[0], c[1], r * pl.S, "none", "#BFEFFF", 1.2, .8)


def spawns(pl):
    for side, pts in L.SPAWNS.items():
        for q in pts:
            p = pl.p(q)
            pl.s.circle(p[0], p[1], 4.2, TEAM[side], "#0C1218", 1.2)


def frame_text(s, title, sub, right1, right2):
    s.text(59, 96, title, 58, INK, 700, font=T_FONT, track=1)
    s.text(59, 136, sub, 24, MUTED, font=B_FONT)
    s.text(1750, 84, right1, 22, INK, 700, "end", T_FONT, 3)
    s.text(1750, 122, right2, 26, MUTED, anchor="end")
    s.rect(59, 150, 1691, 1, "#2A3642")
    s.rect(59, 1062, 1691, 1, "#2A3642")
    s.text(59, 1092, "Huella, cotas y escala idénticas a El Aliviadero · 1 unidad de Blender = 1 m · 1 stud = 0,28 m",
           15, MUTED)
    s.text(1750, 1092, "Estación polar ZERO-7 · Corporación GLACIUS", 15, MUTED, anchor="end")


def axis_ticks(pl):
    s = pl.s
    for x in range(-90, 91, 30):
        p = pl.p((x, 60))
        s.text(p[0], p[1] - 10, str(x), 12, MUTED, anchor="middle", font=M_FONT)
    for y in range(-60, 61, 30):
        p = pl.p((-96, y))
        s.text(p[0] - 8, p[1] + 4, str(y), 12, MUTED, anchor="end", font=M_FONT)


def scale_bar(s, x, y, S, label_y=None):
    for i in range(4):
        s.rect(x + i * 5 * S, y, 5 * S, 7, "#E9E1C8" if i % 2 == 0 else "#58636D")
    for v in (0, 10, 20):
        s.text(x + v * S, y + 26, str(v), 12, MUTED, anchor="middle", font=M_FONT)
    s.text(x + 20 * S + 14, y + 26, "m", 12, MUTED, font=M_FONT)


# ═════════════════════════ 01 · PLANTA GENERAL ═════════════════════════
def sheet_general():
    s = Sheet()
    s.rect(0, 0, W, H, BG)
    frame_text(s, "FROST//ZERO", "Estación polar ZERO-7  /  Control de un punto  /  5 contra 5",
               "PLANTA GENERAL", "192 × 120 m  ·  685,7 × 428,6 studs")
    pl = Plan(s, 59, 190, 6.42)
    draw_plan(pl, "general")
    axis_ticks(pl)
    # rutas: B tenue (reflejo), A fuerte
    for key, r in L.ROUTES.items():
        mir = [(-x, y) for x, y in r["pts"]]
        s.line(pl.pts(mir), r["color"], 2.4, .35, r["dash"])
    for key, r in L.ALT_ROUTES.items():
        s.line(pl.pts(r["pts"]), r["color"], 2, .85, r["dash"])
    for key, r in L.ROUTES.items():
        pts = r["pts"]
        s.line(pl.pts(pts), "#0C1218", 6, .55)
        s.line(pl.pts(pts), r["color"], 3, 1, r["dash"])
        pl.arrowhead(pts[-2], pts[-1], r["color"], 1.5)
    spawns(pl)
    # rótulos
    for (q, t, sub) in L.ZONE_LABELS:
        p = pl.p(q)
        col = TEAM["A"] if "ALFA" in t else TEAM["B"] if "BRAVO" in t else "#C9D5DE"
        if sub:
            s.text(p[0], p[1] - 8, t.split()[0], 13, col, 700, "middle", T_FONT, 1.5)
            s.text(p[0], p[1] + 9, t.split()[1], 13, col, 700, "middle", T_FONT, 1.5)
        else:
            s.text(p[0], p[1], t, 13, col, 700, "middle", T_FONT, 1.5, .95)
    c = pl.p((0, 0))
    s.rect(c[0] - 46, c[1] + 70, 92, 22, "#0C1218", op=.85)
    s.text(c[0], c[1] + 86, "NÚCLEO ZERO", 13, "#EAF8FF", 700, "middle", T_FONT, 1.5)
    for q, t in (((-29, 21), "TORRE"), ((29, 21), "TORRE"), ((0, 50.5), "ANTENA ZERO-7"),
                 ((-56, 0), "TORRE FRÍA"), ((56, 0), "TORRE FRÍA"), ((-43, -38), "BOMBAS"),
                 ((43, -38), "BOMBAS"), ((0, -52.5), "BÓVEDA"), ((-26, -19), "GRIETA"), ((26, -19), "GRIETA")):
        p = pl.p(q)
        s.text(p[0], p[1] + 4, t, 10.5, "#DDE6EC", 700, "middle", T_FONT, 1, .9)
    pnorth = pl.p((96, -60))
    s.text(pnorth[0], pnorth[1] + 40, "NORTE +Y  ▲", 13, INK, 700, "end", T_FONT, 2)
    s.text(59, 1001 + 26, "ESCALA", 13, INK, 700, font=T_FONT, track=2)
    scale_bar(s, 140, 1012, 6.42)
    # leyenda de símbolos (bajo el plano)
    lx, ly = 372, 1013
    items = [("#4F6E80", "#A6D6EA", "Cobertura baja 1 m"), ("#A9BCCB", "#EEF4F8", "Cobertura alta 2,4 m"),
             ("#B5513A", "#F2E6D8", "Contenedor 2,6 / 5,2 m"), ("#1F8C88", "#5BE6DC", "Nivel alto +6 m"),
             ("#3A2F63", "#9C88F2", "Túnel −4 m"), ("#18212B", "#46535F", "Fuera de juego")]
    for i, (f, st, t) in enumerate(items):
        x = lx + i * 150
        s.rect(x, ly, 16, 12, f, st, 1)
        s.text(x + 22, ly + 11, t, 12.5, "#C9D5DE")
    # panel derecho
    X = 1330
    y = 205
    s.text(X, y, "RUTAS AL PUNTO", 19, ACC, 700, font=T_FONT, track=2)
    y += 42
    for key in ("industrial", "central", "subterranea"):
        r = L.ROUTES[key]
        Lm = L.route_length(r["pts"])
        s.line([(X, y - 7), (X + 40, y - 7)], r["color"], 3.5, 1, r["dash"])
        s.text(X + 54, y, r["title"], 23, INK, 700, font=T_FONT)
        s.text(1750, y, r["level"], 18, r["color"], 700, "end", T_FONT)
        for i, t in enumerate(r["text"]):
            s.text(X, y + 30 + i * 24, t, 16, "#C9D5DE")
        s.text(X, y + 86, f"{Lm:.1f} m".replace(".", ",") + f"   /   ≈ {Lm / L.SPEED:.1f} s".replace(".", ","),
               16, r["color"], font=M_FONT)
        y += 116
        s.rect(X, y - 18, 420, 1, "#2A3642")
        y += 16
    s.line([(X, y - 6), (X + 40, y - 6)], "#3FD6CF", 2.5, 1, "9 6")
    s.text(X + 54, y, "Variante pasarela +6 m → sala de control", 15, "#C9D5DE")
    y += 26
    s.line([(X, y - 6), (X + 40, y - 6)], "#B49CFF", 2.5, 1, "2 6")
    s.text(X + 54, y, "Flanco por la bóveda al pozo enemigo", 15, "#C9D5DE")
    Lb = L.route_length([(-85.2, 0), (-88, -14), (-88, -33), (-50, -33)] + L.ALT_ROUTES["boveda"]["pts"])
    y += 22
    s.text(X + 54, y, f"{Lb:.1f} m  /  ≈ {Lb / L.SPEED:.1f} s".replace(".", ","), 14, "#B49CFF", font=M_FONT)
    y += 46
    s.text(X, y, "NÚCLEO ZERO", 19, ACC, 700, font=T_FONT, track=2)
    for i, t in enumerate(["Plataforma de energía experimental.", "Anillo de captura de 18 m de diámetro.",
                           "Estrado a +1 m y anillo del núcleo a +2 m.", "Columna de energía hasta el techo y",
                           "corona de contención aérea: ninguna torre", "ve más de un tercio del punto.",
                           "5 entradas: N, O, E y dos pozos al sur."]):
        s.text(X, y + 32 + i * 24, t, 16, "#C9D5DE")
    y += 214
    s.text(X, y, "HEREDADO DE EL ALIVIADERO", 15, MUTED, 700, font=T_FONT, track=2)
    for i, t in enumerate(["192 × 120 m · techo 64 studs (17,9 m)", "cotas −4 / 0 / +6 m · captura r 9 m, h 4 m",
                           "spawns a x = ±85,2 m · 22 studs/s"]):
        s.text(X, y + 26 + i * 21, t, 14, MUTED, font=M_FONT)
    s.save("01_planta_general")


# ═════════════════════════ 02 · ALTURAS Y CONEXIONES ═════════════════════════
def sheet_heights():
    s = Sheet()
    s.rect(0, 0, W, H, BG)
    frame_text(s, "FROST//ZERO", "Verticalidad: cuatro cotas jugables y diez conexiones",
               "ALTURAS Y CONEXIONES", "−4 m · 0 m · +1/+2 m · +6 m")
    pl = Plan(s, 59, 190, 6.42)
    draw_plan(pl, "alturas")
    axis_ticks(pl)
    # cortes
    for (a, b, t) in (((-96, 0), (96, 0), "B"), ((-29, 60), (-29, -60), "A"), ((-13.5, 60), (-13.5, -60), "C")):
        s.line([pl.p(a), pl.p(b)], "#FF5B6E", 1.6, .9, "10 6")
        for q in (a, b):
            p = pl.p(q)
            off = (0, -30) if q[1] == 60 else (0, 22) if q[1] == -60 else (-34, 5) if q[0] < 0 else (16, 5)
            s.text(p[0] + off[0], p[1] + off[1], t + ("" if q is a else "'"), 15, "#FF5B6E", 700, "middle", T_FONT)
    for n, q, t, z in L.VERTICAL:
        for qq in ([q] if q[0] == 0 else [q, (-q[0], q[1])]):
            p = pl.p(qq)
            s.circle(p[0], p[1], 11, "#F2C14E", "#0C1218", 2)
            s.text(p[0], p[1] + 5, str(n), 13, "#0C1218", 700, "middle", T_FONT)
    spawns(pl)
    s.text(59, 1027, "ESCALA", 13, INK, 700, font=T_FONT, track=2)
    scale_bar(s, 140, 1012, 6.42)
    s.text(420, 1025, "Rojo discontinuo: líneas de corte de la lámina 03 (secciones A, B y C).", 13, "#C9D5DE")
    X, y = 1330, 205
    s.text(X, y, "COTAS", 19, ACC, 700, font=T_FONT, track=2)
    y += 30
    for f, t, d in (("#1F8C88", "+6 m", "Pasarelas, puente grúa, salas de control"),
                    ("#3B607E", "+1 / +2 m", "Estrado y anillo del Núcleo Zero"),
                    ("#2E3A47", "0 m", "Patios, explanadas, hangares"),
                    ("#4B3D86", "−4 m", "Túneles, sala de bombas, bóveda")):
        s.rect(X, y, 26, 18, f, "#C9D5DE", .6)
        s.text(X + 38, y + 15, t, 17, INK, 700, font=T_FONT)
        s.text(X + 132, y + 15, d, 14.5, "#C9D5DE")
        y += 30
    y += 26
    s.text(X, y, "CONEXIONES VERTICALES", 19, ACC, 700, font=T_FONT, track=2)
    y += 16
    for n, q, t, z in L.VERTICAL:
        y += 40
        s.circle(X + 12, y - 6, 11, "#F2C14E")
        s.text(X + 12, y - 1, str(n), 13, "#0C1218", 700, "middle", T_FONT)
        s.text(X + 34, y - 8, t, 15, INK)
        s.text(X + 34, y + 10, z + ("" if q[0] == 0 else "  · en ambos lados"), 13, MUTED, font=M_FONT)
    y += 50
    for i, t in enumerate(["Los dos niveles altos (+6 m) se ven y se", "contrarrestan entre sí, desde el puente",
                           "y desde el suelo. La grieta (6) castiga", "al que pasa por el túnel sin mirar arriba."]):
        s.text(X, y + i * 22, t, 15, "#C9D5DE")
    s.save("02_alturas_y_conexiones")


# ═════════════════════════ 03 · SECCIONES ═════════════════════════
SEC_COL = {"edificio": "#2A3541", "muro": "#9AA8B5", "deco": "#7D8A96", "cob_baja": "#6E93A8", "cob_alta": "#B9CAD7",
           "contenedor": "#B5513A", "tanque": "#6F95A6", "alto": "#2BB5B0", "techo": "#7D8A96", "suelo": "#3A4756",
           "tunel": "#5D4FA0", "estrado": "#3B607E", "anillo": "#4E8FB5", "nucleo": "#9FF3FF",
           "escalera": "#C9D5DE", "rampa": "#8C7BD6", "holo": "#6FE3FF", "corona": "#8FDDF0"}


def cut_interval(e, axis, c):
    """Intervalo [a, b] de la huella cortada por la recta (axis='y' -> y = c, recorre x; 'x' -> x = c, recorre y)."""
    fp = footprint(e, 48)
    if not fp:
        return None
    vals = []
    n = len(fp)
    for i in range(n):
        p, q = fp[i], fp[(i + 1) % n]
        if axis == "y":
            if (p[1] - c) * (q[1] - c) <= 0 and p[1] != q[1]:
                vals.append(p[0] + (c - p[1]) / (q[1] - p[1]) * (q[0] - p[0]))
            elif p[1] == c == q[1]:
                vals += [p[0], q[0]]
        else:
            if (p[0] - c) * (q[0] - c) <= 0 and p[0] != q[0]:
                vals.append(p[1] + (c - p[0]) / (q[0] - p[0]) * (q[1] - p[1]))
            elif p[0] == c == q[0]:
                vals += [p[1], q[1]]
    if len(vals) < 2:
        return None
    a, b = min(vals), max(vals)
    return (a, b) if b - a > 1e-6 else None


def section(s, X, Y, S, axis, c, lo, hi, title, reverse=False, zlo=-5.5, zhi=19):
    """Dibuja la sección. axis='y': recta y=c, eje horizontal = x. axis='x': recta x=c, eje horizontal = y."""
    def P(u, z):
        uu = (hi - u) if reverse else (u - lo)
        return (X + uu * S, Y + (zhi - z) * S)
    width = (hi - lo) * S
    s.rect(X, Y, width, (zhi - zlo) * S, "#121B24", "#2A3642", 1)
    # terreno cortado (hielo y roca bajo la cota 0)
    s.rect(*P(lo, 0), width, (0 - zlo) * S, "#2A2C3A")
    segs = []
    u = lo
    while u < hi:
        segs.append((P(u, -.2), P(min(u + 1.2, hi), zlo + .2)))
        u += 2.4
    s.segs(segs, "#363A4B", 1)
    # huecos de túnel: losa de 0,5 m salvo grieta, pozo y rampa, abiertos al cielo
    for e in L.EL:
        if e["role"] == "tunel" or (e["kind"] in ("ramp", "stairs") and e["zone"].startswith("tunel")):
            iv = cut_interval(e, axis, c)
            if iv:
                a, b = max(iv[0], lo), min(iv[1], hi)
                open_top = "grieta" in e["name"].lower() or e["kind"] in ("ramp", "stairs")
                top = 0 if open_top else -.5
                s.poly([P(a, -4), P(b, -4), P(b, top), P(a, top)], "#121B24")
    segs = []
    for z in range(-4, int(zhi) + 1, 2):
        segs.append((P(lo, z), P(hi, z)))
    s.segs(segs, "#FFFFFF", .5, .05)
    for z, t in ((-4, "−4"), (0, "0"), (6, "+6"), (17.92, "techo 17,9")):
        p = P(hi if not reverse else lo, z)
        s.text(X + width + 8, p[1] + 4, t, 12, MUTED, font=M_FONT)
        s.line([P(lo, z), P(hi, z)], "#FF5B6E" if z == 17.92 else "#FFFFFF", .7, .3, "4 4")
    order = []
    for e in L.EL:
        if e["kind"] == "torus" or e["role"] in ("neon_cian", "neon_rojo", "neon_naranja", "holo", "tunel"):
            continue
        fp = footprint(e)
        if not fp:
            continue
        iv = cut_interval(e, axis, c)
        if iv:
            order.append((0, e, iv))
        elif e["role"] in ("edificio", "cob_alta", "contenedor", "tanque", "nucleo", "alto", "muro") and e["z0"] >= 0:
            other = [q[1] if axis == "y" else q[0] for q in fp]
            d = min(other) - c if axis == "y" else c - max(other)
            if 0 < d < 26:
                us = [q[0] if axis == "y" else q[1] for q in fp]
                order.append((d, e, (min(us), max(us))))
    order.sort(key=lambda t: -t[0])
    for d, e, (a, b) in order:
        a, b = max(a, lo), min(b, hi)
        if b <= a:
            continue
        col = SEC_COL.get(e["role"], "#7D8A96")
        if e["role"] == "contenedor":
            col = CONT[e.get("tint", 0)]
        if d > 0:
            s.poly([P(a, e["z0"]), P(b, e["z0"]), P(b, min(e["z1"], zhi)), P(a, min(e["z1"], zhi))],
                   "#263140", "#3A4755", .8, .7)
            continue
        if e["kind"] in ("ramp", "stairs"):
            x0, y0, x1, y1, dr = e["geo"]
            along = (axis == "y" and dr in "EW") or (axis == "x" and dr in "NS")
            z0, z1 = e["z0"], e["z1"]
            if along:
                lo_u, hi_u = (x0, x1) if axis == "y" else (y0, y1)
                up_at_hi = dr in ("E", "N")
                za, zb = (z0, z1) if up_at_hi else (z1, z0)
                if e["kind"] == "stairs":
                    n = int((hi_u - lo_u) / .8)
                    pts = [P(lo_u, min(z0, z1) - .3)]
                    for i in range(n):
                        u0 = lo_u + i * (hi_u - lo_u) / n
                        u1 = lo_u + (i + 1) * (hi_u - lo_u) / n
                        zz = za + (zb - za) * (i + (1 if up_at_hi else 0)) / n
                        pts += [P(u0, zz), P(u1, zz)]
                    pts += [P(hi_u, min(z0, z1) - .3)]
                    s.poly(pts, col, "#0C1218", .5)
                else:
                    s.poly([P(lo_u, za), P(hi_u, zb), P(hi_u, min(za, zb) - .5), P(lo_u, min(za, zb) - .5)], col)
            else:
                t = ({"N": (c - y0) / (y1 - y0), "S": (y1 - c) / (y1 - y0)} if axis == "y" else
                     {"E": (c - x0) / (x1 - x0), "W": (x1 - c) / (x1 - x0)}).get(dr, .5)
                zz = z0 + t * (z1 - z0)
                s.poly([P(a, z0 - .4), P(b, z0 - .4), P(b, zz), P(a, zz)], col)
            continue
        z1 = min(e["z1"], zhi)
        s.poly([P(a, e["z0"]), P(b, e["z0"]), P(b, z1), P(a, z1)], col,
               "#0C1218" if e["role"] not in ("edificio",) else "#4A5764", .5)
    for e in L.EL:
        if e["role"] == "tunel":
            iv = cut_interval(e, axis, c)
            if iv:
                a, b = max(iv[0], lo), min(iv[1], hi)
                s.poly([P(a, -4.35), P(b, -4.35), P(b, -4), P(a, -4)], "#7A66D6")
    s.text(X, Y - 14, title, 17, INK, 700, font=T_FONT, track=1.5)
    return P


def player(s, P, u, z, col="#F2C14E"):
    base = P(u, z)
    top = P(u, z + 1.6)
    h = base[1] - top[1]
    s.circle(base[0], top[1] + h * .12, h * .12, col)
    s.rect(base[0] - h * .11, top[1] + h * .25, h * .22, h * .75, col)


def sheet_sections():
    s = Sheet()
    s.rect(0, 0, W, H, BG)
    frame_text(s, "FROST//ZERO", "Secciones sin exageración vertical (misma escala en horizontal y vertical)",
               "SECCIONES", "cortes A · B · C")
    S = 8.8

    def labels(P, items):
        for u, z, t in items:
            p = P(u, z)
            s.rect(p[0] - len(t) * 3.6 - 4, p[1] - 13, len(t) * 7.2 + 8, 18, "#0C1218", op=.7)
            s.text(p[0], p[1], t, 12, "#E8F0F4", 700, "middle", T_FONT, .3)
    P = section(s, 59, 218, 8.4, "y", 0, -96, 96, "B–B'  ·  y = 0: de spawn A (oeste) a spawn B (este), mirando al norte")
    for u in (-87.2, 87.2):
        player(s, P, u, 0, TEAM["A"] if u < 0 else TEAM["B"])
    player(s, P, -6, 1, "#EAF8FF")
    player(s, P, -2.8, 2, "#EAF8FF")
    labels(P, ((-87.5, 8.4, "hangar A"), (-74.6, 5.2, "mampara"), (-56, 17.3, "torre fría"),
               (0, 18.6, "columna de energía"), (-37, 3.6, "generador"), (-8, 3.6, "estrado +1"), (-14, 7.3, "corona"),
               (-29, 11.2, "torre de control (al fondo)"), (87.5, 8.4, "hangar B")))
    P = section(s, 59, 500, S, "x", -29, -60, 60,
                "A–A'  ·  x = −29: túnel, grieta, torre de control y puente grúa (norte a la derecha)")
    player(s, P, 21, 6, "#3FD6CF")
    player(s, P, -31, -4, "#B49CFF")
    player(s, P, 42, 6, "#3FD6CF")
    labels(P, ((-31, -1.4, "colector −4 m"), (-19, -1.4, "grieta"), (-41, 15.6, "ala de investigación"),
               (21, 11.4, "sala de control +6"), (40, 8.2, "puente grúa +6"), (55.5, 9.6, "pasarela +6"),
               (8, 3.4, "generador")))
    P = section(s, 59, 782, S, "x", -13.5, -60, 60,
                "C–C'  ·  x = −13,5: colector sur, pozo de acceso y explanada norte")
    player(s, P, -31, -4, "#B49CFF")
    player(s, P, -16, 0, "#EAF8FF")
    labels(P, ((-51, -1.4, "colector sur"), (-31, -1.4, "colector norte"), (-23, 1.6, "pozo"),
               (-41, 15.6, "ala de investigación"), (36, 2.0, "barrera"), (50, 10.8, "puente y pasarela (al fondo)")))
    X, y = 1215, 520
    s.text(X, y, "LECTURA", 19, ACC, 700, font=T_FONT, track=2)
    for i, t in enumerate([
            "Techo de juego 17,9 m (64 studs), como El Aliviadero.",
            "Túnel: suelo a −4 m y losa a −0,5 m: 3,5 m libres.",
            "Solo tres bocas cerca del punto: dos pozos y la grieta",
            "(esta solo de bajada). La rampa sale del hangar.",
            "",
            "Puente grúa y pasarela a +6 m con barandas de 1,1 m:",
            "cubren agachado, pero se ven desde el patio y la otra torre.",
            "",
            "Estrado +1 m y anillo +2 m: poca ventaja de altura",
            "para quien sube al núcleo, a cambio de quedar expuesto.",
            "",
            "B–B': la mampara y la torre fría cortan la línea",
            "entre la puerta del hangar y el punto. Sin visión",
            "de spawn a spawn.",
            "",
            "Figuras: jugador de 1,6 m a escala."]):
        s.text(X, y + 34 + i * 24, t, 15, "#C9D5DE")
    s.save("03_secciones")


# ═════════════════════════ 04 · PUNTO DE CAPTURA ═════════════════════════
SOLIDS = [e for e in L.EL if e["collide"] and e["kind"] in ("box", "cyl", "obox", "floor")
          and e["role"] not in ("suelo", "tunel", "techo") and e["z1"] > 0 and abs(e["geo"][0]) < 45]


def visible(eye, tgt):
    d = math.dist(eye, tgt)
    n = int(d / .2)
    for i in range(3, n - 2):
        t = i / n
        p = tuple(eye[k] + (tgt[k] - eye[k]) * t for k in range(3))
        for e in SOLIDS:
            if inside(e, *p):
                return False
    return True


def sheet_point():
    s = Sheet()
    s.rect(0, 0, W, H, BG)
    frame_text(s, "FROST//ZERO", "Núcleo Zero: plataforma de energía experimental", "PUNTO DE CAPTURA",
               "zona de 76 × 58 m alrededor del punto")
    S = 13.6
    pl = Plan(s, 59, 190, S, x0=-38, y1=30)
    s.rect(59, 190, 76 * S, 58 * S, "#141B23")
    # recorte manual: sólo dibujamos lo que cae en la ventana
    keep = lambda e: all(-40 < q[0] < 40 and -30 < q[1] < 32 for q in footprint(e)) if footprint(e) else False
    saved = L.EL[:]
    win = (-38, -28, 38, 30)
    clipped = []
    for e in saved:
        fp = footprint(e)
        if not fp:
            continue
        xs, ys = [q[0] for q in fp], [q[1] for q in fp]
        if max(xs) < win[0] or min(xs) > win[2] or max(ys) < win[1] or min(ys) > win[3]:
            continue
        if e["kind"] in ("box", "floor", "ramp", "stairs"):
            x0, y0, x1, y1 = e["geo"][:4]
            e = dict(e, geo=(max(x0, win[0]), max(y0, win[1]), min(x1, win[2]), min(y1, win[3]), *e["geo"][4:]))
        clipped.append(e)
    L.EL[:] = clipped
    try:
        draw_plan_window(pl)
    finally:
        L.EL[:] = saved
    # visibilidad desde las dos salas de control
    win_a = [(-32.0, 17.0, 7.6), (-28.5, 17.0, 7.6), (-25.2, 17.2, 7.6), (-25.2, 21.0, 7.6)]
    eyes = {"A": win_a, "B": [(-x, y, z) for x, y, z in win_a]}
    cell = .75
    stats = {"A": 0, "B": 0, "AB": 0, "": 0}
    n = 0
    y = -9 + cell / 2
    while y < 9:
        x = -9 + cell / 2
        while x < 9:
            r = math.hypot(x, y)
            if r < 9 and r > 1.9:
                z = 1.0 if r > 4 else 2.0
                tgt = (x, y, z + 1.2)
                va = any(visible(e, tgt) for e in eyes["A"])
                vb = any(visible(e, tgt) for e in eyes["B"])
                k = ("A" if va else "") + ("B" if vb else "")
                stats[k] += 1
                n += 1
                col = {"A": TEAM["A"], "B": TEAM["B"], "AB": "#FFFFFF", "": None}[k]
                if col:
                    p = pl.p((x - cell / 2, y + cell / 2))
                    s.rect(p[0], p[1], cell * S, cell * S, col, op=.38)
            x += cell
        y += cell
    # re-dibujar consolas, columna y anillo encima de la malla
    c = pl.p((0, 0))
    s.circle(c[0], c[1], 1.8 * S, "#9FF3FF", "#86E4FF", 2)
    s.circle(c[0], c[1], 9 * S, "none", "#EAF8FF", 2.6)
    for e in L.EL:
        if e["role"] == "cob_baja" and e["kind"] == "obox" and math.hypot(e["geo"][0], e["geo"][1]) < 8:
            s.poly(pl.pts(footprint(e)), "#4F6E80", "#A6D6EA", 1)
    corona(pl, .16)
    for side, es in eyes.items():
        for eye in es:
            p = pl.p(eye[:2])
            s.circle(p[0], p[1], 5.5, TEAM[side], "#0C1218", 1.5)
    # flechas de entrada
    arrows = [((-34, 3), (-11.5, 1.5), "O"), ((34, 3), (11.5, 1.5), "E"), ((0, 29), (0, 11.5), "N"),
              ((-13.5, -27), (-9, -9.5), "S-O"), ((13.5, -27), (9, -9.5), "S-E")]
    for a, b, t in arrows:
        s.line([pl.p(a), pl.p(b)], "#F2C14E", 3, .95)
        pl.arrowhead(a, b, "#F2C14E", .9)
    # rótulos de alturas
    for q, t in (((0, -5.3), "+2 m"), ((0, -7.6), "+1 m"), ((-10.5, -10.5), "4,6"), ((10.5, 10.5), "4,6"),
                 ((-10.5, 10.5), "4,6"), ((10.5, -10.5), "4,6"), ((-11, 16.6), "CORONA 4,6–6 m (aérea)"), ((-29, 22.5), "SALA +6 m"), ((29, 22.5), "SALA +6 m"),
                 ((-13.5, -23), "POZO −4→0"), ((13.5, -23), "POZO −4→0"), ((-26, -19.5), "GRIETA"),
                 ((26, -19.5), "GRIETA"), ((0, 30.6 - 1.5), "")):
        p = pl.p(q)
        if t:
            s.text(p[0], p[1] + 4, t, 12.5, "#0C1218" if "4,6" == t else "#EAF2F6", 700, "middle", T_FONT, .5)
    s.rect(59, 190, 76 * S, 58 * S, "none", "#55636F", 2)
    s.text(59, 1027, "ESCALA", 13, INK, 700, font=T_FONT, track=2)
    scale_bar(s, 140, 1012, S)
    X, y = 1150, 215
    s.text(X, y, "DISEÑO DEL PUNTO", 19, ACC, 700, font=T_FONT, track=2)
    for i, t in enumerate([
        "Columna de energía: r 1,8 m, del suelo al techo (17,9 m).",
        "Visible desde todo el mapa y bloquea la visión a través.",
        "Anillo del núcleo a +2 m (r 4) y estrado a +1 m (r 9),",
        "con escalones de 0,5 m en todo el perímetro.",
        "4 consolas bajas (1 m) sobre el estrado, una por cara.",
        "4 intercambiadores (4,6 m) en las diagonales sostienen",
        "la corona de contención: un aro de acero a 4,6–6 m.",
        "2 paneles de blindaje (2,6 m) en la cara norte del estrado.",
        "Escudos bajos en la entrada norte y en las salidas O/E."]):
        s.text(X, y + 32 + i * 24, t, 15.5, "#C9D5DE")
    y += 278
    s.text(X, y, "¿QUIÉN VE EL PUNTO DESDE LAS SALAS +6 m?", 17, ACC, 700, font=T_FONT, track=1.5)
    y += 12
    for col, k, t in ((TEAM["A"], "A", "solo desde la sala A"), (TEAM["B"], "B", "solo desde la sala B"),
                      ("#FFFFFF", "AB", "desde las dos"), ("#141B23", "", "desde ninguna (refugio)")):
        y += 30
        s.rect(X, y - 13, 22, 16, col, "#C9D5DE", .6, .38 if k else 1)
        s.text(X + 34, y, t, 15.5, INK)
        s.text(1750, y, f"{100 * stats[k] / n:.0f} %", 16, INK, 700, "end", M_FONT)
    y += 40
    for i, t in enumerate([
        "Rayos desde 4 posiciones de tirador por sala (ojos a +7,6 m,",
        "puntos de color) hasta el pecho de un jugador en el estrado.",
        f"Cada sala ve un {100 * (stats['A'] + stats['AB']) / n:.0f} % del punto: la corona le tapa",
        f"la mitad lejana. Un {100 * stats[''] / n:.0f} % no se ve desde ninguna."]):
        s.text(X, y + i * 22, t, 14.5, "#C9D5DE")
    y += 108
    s.text(X, y, "CINCO ENTRADAS", 17, ACC, 700, font=T_FONT, track=1.5)
    for i, t in enumerate(["O / E · ruta central, desde el laboratorio y el generador",
                           "N · pórtico del reactor, final de la ruta industrial",
                           "S-O / S-E · pozos de acceso desde los túneles (−4 m)",
                           "+ fuego desde las dos salas de control (+6 m)"]):
        s.text(X, y + 30 + i * 23, t, 14.5, "#C9D5DE")
    s.save("04_punto_de_captura")
    return stats, n


def draw_plan_window(pl):
    s = pl.s
    S = pl.S
    for e in L.EL:
        if e["kind"] == "floor" and e["role"] == "suelo":
            s.poly(pl.pts(footprint(e)), zone_fill(e["zone"]))
    for e in L.EL:
        if e["role"] == "edificio" and e["kind"] != "cyl":
            s.poly(pl.pts(footprint(e)), "#18212B", "#46535F", 1.2)
            x0, y0, x1, y1 = e["geo"]
            pl.hatch(x0, y0, x1, y1, 1.6, "#26313D", .8)
    for e in L.EL:
        if e["role"] == "tunel":
            s.poly(pl.pts(footprint(e)), "#3A2F63", op=.92)
    for e in L.EL:
        if e["role"] == "alto":
            s.poly(pl.pts(footprint(e)), ZONE_FILL["alto"], "#5BE6DC", 1, .78)
    for e in L.EL:
        if e["kind"] == "stairs":
            pl.stairs(e)
    for e in L.EL:
        r = e["role"]
        if e["kind"] == "torus":
            continue
        fp = pl.pts(footprint(e))
        if r == "muro" or (r == "deco" and e["collide"]):
            s.poly(fp, "#9AA8B5", "#C9D3DB", .5)
        elif r == "contenedor":
            s.poly(fp, CONT[e.get("tint", 0)], "#F2E6D8", 1)
        elif r == "cob_alta":
            s.poly(fp, "#A9BCCB", "#EEF4F8", .8)
        elif r == "cob_baja":
            s.poly(fp, "#4F6E80", "#A6D6EA", .9)
        elif r == "techo":
            s.poly(fp, "none", "#93A3B1", .9, .55, "5 4")
    c = pl.p((0, 0))
    for e in L.EL:
        if e["role"] in ("estrado", "anillo"):
            rr = e["geo"][2]
            s.circle(c[0], c[1], rr * S, {"estrado": "#2B4459", "anillo": "#3B607E"}[e["role"]], "#86E4FF", 1)
    for e in L.EL:
        if e["role"] == "cob_alta" and abs(e["geo"][0]) < 13 and abs(e["geo"][1]) < 13:
            s.poly(pl.pts(footprint(e)), "#A9BCCB", "#EEF4F8", 1)


def sheet_render(num, key, title, sub, right2):
    import base64
    import json
    img = HERE / f"render_{key}.png"
    labels = json.loads((HERE / "render_rotulos.json").read_text(encoding="utf-8"))[key]
    s = Sheet()
    s.rect(0, 0, W, H, BG)
    frame_text(s, "FROST//ZERO", sub, title, right2)
    X, Y, w, h = 59, 168, 1691, 870
    s.image(X, Y, w, h, base64.b64encode(img.read_bytes()).decode())
    k = w / 2560
    placed = []
    skip = {"aerea": {"RAMPA AL TÚNEL", "GRIETA", "ANTENA ZERO-7"}}.get(key, set())
    for lab in sorted(labels, key=lambda l: -l["y"]):
        if lab["text"] in skip:
            continue
        x, y = X + lab["x"] * k, Y + lab["y"] * k
        tw = len(lab["text"]) * 7.4 + 16
        ty = y - 26
        moved = True
        while moved:
            moved = False
            for (px, py, pw) in placed:
                if abs(px - x) < (tw + pw) / 2 + 6 and abs(py - ty) < 25:
                    ty = py - 26
                    moved = True
        placed.append((x, ty, tw))
        col = TEAM.get(lab["kind"], "#EAF8FF" if lab["kind"] == "P" else "#DDE6EC")
        s.line([(x, y), (x, ty + 6)], col, 1.2, .9)
        s.circle(x, y, 3.2, col, "#0C1218", 1)
        s.rect(x - tw / 2, ty - 15, tw, 22, "#0C1218", col, .8, .82)
        s.text(x, ty + 1, lab["text"], 12.5, col, 700, "middle", T_FONT, .6)
    s.rect(X, Y, w, h, "none", "#2A3642", 1)
    s.save(f"{num}_maqueta_{key}")


if __name__ == "__main__":
    which = sys.argv[1:] or ["1", "2", "3", "4", "5", "6", "7"]
    if "5" in which:
        sheet_render("05", "aerea", "MAQUETA 3D · VISTA AÉREA",
                     "Bloqueo volumétrico a escala real, visto desde el noreste", "blockout de revisión")
    if "6" in which:
        sheet_render("06", "tuneles", "MAQUETA 3D · CORTE",
                     "Bloque sur retirado: red de túneles a −4 m bajo la instalación", "ruta C subterránea")
    if "7" in which:
        sheet_render("07", "nucleo", "MAQUETA 3D · NÚCLEO ZERO",
                     "El punto visto desde el lado este, cámara a 8,5 m sobre la explanada", "corona a 4,6–6 m")
    if "1" in which: sheet_general()
    if "2" in which: sheet_heights()
    if "3" in which: sheet_sections()
    if "4" in which:
        st, n = sheet_point()
        print({k: round(100 * v / n) for k, v in st.items()})
