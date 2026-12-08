"""FROST//ZERO · láminas de planos (SVG -> PNG con el RasterizePlan.exe de El Aliviadero).
python -I frost_planos.py [1..6]   ->   01_planta_general, 02_alturas_y_conexiones, 03_secciones, 04-06 maqueta (render del HQ)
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

# ═════════════════════════ v2 · estructura nueva (simetría central, glaciar, terrazas, grieta) ═════════════════════════
LEVEL_FILL = {"glaciar": "#2E6F86", "terraza": "#2A5367", "suelo": "#2B3947", "grieta": "#121F33", "puente": "#7FB8D6"}
LEVEL_EDGE = {"glaciar": "#8FE3F7", "terraza": "#6BC0DA", "grieta": "#4E7FB0"}
CONT = ["#B5513A", "#3F6F93", "#C08A2E", "#D9DEE2"]
SPAWN_FILL = {"A": "#0E3842", "B": "#43271A"}


def draw_plan(pl, mode="general"):
    s, S = pl.s, pl.S
    s.rect(*pl.p((-96, 60)), 192 * S, 120 * S, "#141B23", "#55636F", 2)
    pl.hatch(-96, -60, 96, 60, 3.0, "#1B2430", 1)
    for role in ("suelo", "grieta", "terraza", "glaciar"):
        for e in L.EL:
            if e["kind"] == "floor" and e["role"] == role:
                f = LEVEL_FILL[role]
                if role == "suelo" and e["zone"].startswith("spawn_"):
                    f = SPAWN_FILL[e["zone"][-1]]
                s.poly(pl.pts(footprint(e)), f)
    for e in L.EL:
        if e["kind"] == "floor" and e["role"] in LEVEL_EDGE:
            s.poly(pl.pts(footprint(e)), "none", LEVEL_EDGE[e["role"]], 1.6 if e["role"] != "grieta" else 1.2, .9)
    segs = []
    for x in range(-90, 91, 10):
        segs.append((pl.p((x, -60)), pl.p((x, 60))))
    for y in range(-60, 61, 10):
        segs.append((pl.p((-96, y)), pl.p((96, y))))
    s.segs(segs, "#FFFFFF", .5, .05)
    for e in L.EL:
        if e["kind"] == "floor" and e["role"] == "puente":
            s.poly(pl.pts(footprint(e)), LEVEL_FILL["puente"], "#EAF8FF", 1)
    for e in L.EL:
        if e["role"] == "edificio":
            s.poly(pl.pts(footprint(e)), "#18212B", "#46535F", 1.2)
            if e["kind"] == "box":
                x0, y0, x1, y1 = e["geo"]
                pl.hatch(x0, y0, x1, y1, 2.2, "#26313D", .8)
    for e in L.EL:
        if e["kind"] == "stairs":
            pl.stairs(e)
        if e["kind"] == "ramp":
            pl.stairs(e, fill="#35576E", tread="#9FD8FF")
    for e in L.EL:
        if e["role"] == "techo":
            s.poly(pl.pts(footprint(e)), "none", "#93A3B1", .9, .55, "5 4")
    for e in L.EL:
        r = e["role"]
        if e["kind"] == "torus":
            continue
        fp = pl.pts(footprint(e))
        if r in ("muro", "cortavientos"):
            s.poly(fp, "#9AA8B5", "#C9D3DB", .5)
        elif r == "contenedor":
            s.poly(fp, CONT[e.get("tint", 0)], "#F2E6D8", .8)
        elif r == "tanque":
            cx, cy, rr = e["geo"]
            c = pl.p((cx, cy))
            s.circle(c[0], c[1], rr * S, "#6F95A6", "#D6EEF7", 1.2)
            s.circle(c[0], c[1], rr * S * .55, "none", "#D6EEF7", .7, .6)
        elif r in ("hielo", "serac"):
            if e["kind"] == "cyl":
                cx, cy, rr = e["geo"]
                c = pl.p((cx, cy))
                s.circle(c[0], c[1], rr * S, "#BFEFFF" if r == "serac" else "#8ED3EE", "#FFFFFF", 1.2 if r == "serac" else .7)
            else:
                s.poly(fp, "#8ED3EE", "#FFFFFF", .7)
        elif r == "radomo":
            cx, cy, rr = e["geo"]
            c = pl.p((cx, cy))
            s.circle(c[0], c[1], rr * S, "#C9D5DE", "#FFFFFF", 1.4)
            s.circle(c[0], c[1], rr * S * .6, "none", "#8C9BA8", 1)
        elif r == "vehiculo":
            s.poly(fp, "#C08A2E", "#F2E6D8", .8)
        elif r == "tuberia":
            s.poly(fp, "#6B7C8A", "#B8C6D0", .6, .55, "4 3")
        elif r == "estructura":
            s.poly(fp, "#D6DEE4", "none")
        elif r == "cob_alta":
            s.poly(fp, "#A9BCCB", "#EEF4F8", .8)
        elif r == "cob_baja":
            s.poly(fp, "#4F6E80", "#A6D6EA", .9)
    c = pl.p((0, 0))
    for e in L.EL:
        if e["role"] in ("estrado", "nucleo"):
            rr = e["geo"][2]
            f = {"estrado": "#2B4459", "nucleo": "#C9D5DE"}[e["role"]]
            s.circle(c[0], c[1], rr * S, f, "#86E4FF" if e["role"] == "estrado" else "#FFFFFF", 1)
    for e in L.EL:
        if e["role"] in ("cob_baja", "estructura") and e["zone"] == "centro" and e["kind"] in ("obox", "box"):
            s.poly(pl.pts(footprint(e)), "#4F6E80" if e["role"] == "cob_baja" else "#D6DEE4", "#A6D6EA", .9)
    s.circle(c[0], c[1], L.CAPTURE["radius"] * S, "none", "#EAF8FF", 2.4)
    s.poly(pl.pts([(-5, -5), (5, -5), (5, 5), (-5, 5)]), "none", "#D6DEE4", .8, .6, "3 3")
    return pl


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
    s.text(59, 1092, "Huella y escala de El Aliviadero (192 × 120 m, techo 64 studs) · estructura nueva v2 · 1 stud = 0,28 m",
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


def scale_bar(s, x, y, S):
    for i in range(4):
        s.rect(x + i * 5 * S, y, 5 * S, 7, "#E9E1C8" if i % 2 == 0 else "#58636D")
    for v in (0, 10, 20):
        s.text(x + v * S, y + 26, str(v), 12, MUTED, anchor="middle", font=M_FONT)
    s.text(x + 20 * S + 14, y + 26, "m", 12, MUTED, font=M_FONT)


def labels_on(pl):
    s = pl.s
    for (q, t, sub) in L.ZONE_LABELS:
        p = pl.p(q)
        col = TEAM["A"] if "ALFA" in t else TEAM["B"] if "BRAVO" in t else "#E6EEF3"
        tw = len(t) * 7.6 + 12
        s.rect(p[0] - tw / 2, p[1] - 13, tw, 18 if not sub else 33, "#0C1218", op=.62)
        s.text(p[0], p[1] + 1, t, 12.5, col, 700, "middle", T_FONT, 1.2)
        if sub:
            s.text(p[0], p[1] + 16, sub, 11.5, "#A6D6EA", 700, "middle", T_FONT, 1)
    c = pl.p((0, 0))
    s.rect(c[0] - 60, c[1] + 64, 120, 22, "#0C1218", op=.85)
    s.text(c[0], c[1] + 80, "TALADRO ZERO", 13, "#EAF8FF", 700, "middle", T_FONT, 1.5)
    for q, t in (((-54, -24), "RADOMO"), ((54, 24), "RADOMO"), ((0, -50), "ANTENA"), ((0, 50), "ANTENA"),
                 ((-39, 16.5), "LAB."), ((39, -16.5), "LAB."), ((-83.5, 49.5), "REFINERÍA CRIO-1"),
                 ((83.5, -49.5), "REFINERÍA CRIO-1")):
        p = pl.p(q)
        s.text(p[0], p[1] + 4, t, 10.5, "#DDE6EC", 700, "middle", T_FONT, 1, .9)


# ═════════════════════════ 01 · PLANTA GENERAL ═════════════════════════
def sheet_general():
    s = Sheet()
    s.rect(0, 0, W, H, BG)
    frame_text(s, "FROST//ZERO", "Estación polar ZERO-7  /  Control de un punto  /  5 contra 5  /  al aire libre",
               "PLANTA GENERAL", "192 × 120 m  ·  685,7 × 428,6 studs")
    pl = Plan(s, 59, 190, 6.42)
    draw_plan(pl)
    axis_ticks(pl)
    for key, r in L.ROUTES.items():
        s.line(pl.pts([(-x, -y) for x, y in r["pts"]]), r["color"], 2.4, .35, r["dash"])
    for key, r in L.ALT_ROUTES.items():
        s.line(pl.pts(r["pts"]), r["color"], 2, .85, r["dash"])
    for key, r in L.ROUTES.items():
        pts = r["pts"]
        s.line(pl.pts(pts), "#0C1218", 6, .55)
        s.line(pl.pts(pts), r["color"], 3, 1, r["dash"])
        pl.arrowhead(pts[-2], pts[-1], r["color"], 1.5)
    spawns(pl)
    labels_on(pl)
    pn = pl.p((96, -60))
    s.text(pn[0], pn[1] + 40, "NORTE +Y  ▲", 13, INK, 700, "end", T_FONT, 2)
    s.text(59, 1027, "ESCALA", 13, INK, 700, font=T_FONT, track=2)
    scale_bar(s, 140, 1012, 6.42)
    lx, ly = 372, 1013
    items = [(LEVEL_FILL["glaciar"], LEVEL_EDGE["glaciar"], "Glaciar +3,5 m"), (LEVEL_FILL["terraza"], LEVEL_EDGE["terraza"], "Terraza +1,75 m"),
             (LEVEL_FILL["grieta"], LEVEL_EDGE["grieta"], "Grieta −3 m"), ("#4F6E80", "#A6D6EA", "Cobertura 1 m"),
             ("#A9BCCB", "#EEF4F8", "Cobertura 2,4 m"), ("#BFEFFF", "#FFFFFF", "Hielo / serac"), ("#18212B", "#46535F", "Fuera de juego")]
    for i, (f, st, t) in enumerate(items):
        x = lx + i * 136
        s.rect(x, ly, 16, 12, f, st, 1)
        s.text(x + 22, ly + 11, t, 12.5, "#C9D5DE")
    X, y = 1330, 205
    s.text(X, y, "RUTAS AL PUNTO (equipo A)", 19, ACC, 700, font=T_FONT, track=2)
    y += 42
    for key in ("industrial", "central", "grieta"):
        r = L.ROUTES[key]
        Lm = L.route_length(r["pts"])
        s.line([(X, y - 7), (X + 40, y - 7)], r["color"], 3.5, 1, r["dash"])
        s.text(X + 54, y, r["title"], 23, INK, 700, font=T_FONT)
        s.text(1750, y + 24, r["level"], 15, r["color"], 700, "end", T_FONT)
        for i, t in enumerate(r["text"]):
            s.text(X, y + 50 + i * 22, t, 15.5, "#C9D5DE")
        s.text(X, y + 100, f"{Lm:.1f} m".replace(".", ",") + f"   /   ≈ {Lm / L.SPEED:.1f} s".replace(".", ","),
               16, r["color"], font=M_FONT)
        y += 128
        s.rect(X, y - 18, 420, 1, "#2A3642")
        y += 14
    s.line([(X, y - 6), (X + 40, y - 6)], L.ALT_ROUTES["puentes"]["color"], 2.5, 1, "9 6")
    s.text(X + 54, y, "Cruce por los puentes de hielo", 15, "#C9D5DE")
    y += 26
    s.line([(X, y - 6), (X + 40, y - 6)], L.ALT_ROUTES["muelle"]["color"], 2.5, 1, "2 6")
    s.text(X + 54, y, "Muelle sur: orilla compartida con B", 15, "#C9D5DE")
    y += 44
    s.text(X, y, "ESTRUCTURA", 19, ACC, 700, font=T_FONT, track=2)
    for i, t in enumerate(["Simetría central (giro de 180°): spawns en", "esquinas opuestas. Cada lado del mapa junta",
                           "el glaciar de un equipo con la grieta del otro:", "las terrazas vigilan la salida de la grieta rival.",
                           "Centro abierto: taladro y torre de celosía,", "sin columnas ni haces de luz."]):
        s.text(X, y + 30 + i * 22, t, 15, "#C9D5DE")
    s.save("01_planta_general")


# ═════════════════════════ 02 · ALTURAS Y CONEXIONES ═════════════════════════
def sheet_heights():
    s = Sheet()
    s.rect(0, 0, W, H, BG)
    frame_text(s, "FROST//ZERO", "Cambios de altura por terreno: glaciar, terrazas y grieta (sin pasarelas)",
               "ALTURAS Y CONEXIONES", "−3 · 0 · +0,5 · +1,75 · +3,5 m")
    pl = Plan(s, 59, 190, 6.42)
    draw_plan(pl, "alturas")
    axis_ticks(pl)
    spawns(pl)
    for n, q, t, h in L.VERTICAL:
        for qq in ((q, (-q[0], -q[1])) if q != (0, 0) else (q,)):
            p = pl.p(qq)
            s.circle(p[0], p[1], 11, "#F2C14E", "#0C1218", 2)
            s.text(p[0], p[1] + 5, str(n), 13, "#0C1218", 700, "middle", T_FONT)
    X, y = 1330, 205
    s.text(X, y, "NIVELES", 19, ACC, 700, font=T_FONT, track=2)
    for f, st, t, d in ((LEVEL_FILL["glaciar"], LEVEL_EDGE["glaciar"], "+3,5 m", "Plataforma glaciar y refinería"),
                        (LEVEL_FILL["terraza"], LEVEL_EDGE["terraza"], "+1,75 m", "Terrazas de deshielo"),
                        ("#2B4459", "#86E4FF", "+0,5 m", "Plataforma de perforación"),
                        (LEVEL_FILL["suelo"], "#55636F", "0 m", "Hielo compactado, patios, plazas"),
                        (LEVEL_FILL["grieta"], LEVEL_EDGE["grieta"], "−3 m", "Grieta Tundra, abierta al cielo")):
        y += 34
        s.rect(X, y - 13, 22, 16, f, st, 1.2)
        s.text(X + 34, y, t, 17, INK, 700, font=T_FONT)
        s.text(X + 110, y, d, 15, "#C9D5DE")
    y += 50
    s.text(X, y, "CONEXIONES", 19, ACC, 700, font=T_FONT, track=2)
    for n, q, t, h in L.VERTICAL:
        y += 27
        s.circle(X + 10, y - 5, 10, "#F2C14E")
        s.text(X + 10, y, str(n), 12, "#0C1218", 700, "middle", T_FONT)
        s.text(X + 30, y, t, 14.5, "#C9D5DE")
        s.text(1750, y, h, 13.5, MUTED, anchor="end", font=M_FONT)
    y += 46
    for i, t in enumerate(["Escalones de 1,75 m: rampa o escalera.", "La grieta (3 m) se sale por 3 sitios y se",
                           "entra por cualquier borde. Puentes a 0 m", "con 2,5 m libres por debajo."]):
        s.text(X, y + i * 22, t, 15, "#C9D5DE")
    s.save("02_alturas_y_conexiones")


# ═════════════════════════ 03 · SECCIONES ═════════════════════════
SEC_COL = {"edificio": "#2A3541", "muro": "#9AA8B5", "deco": "#7D8A96", "cob_baja": "#6E93A8", "cob_alta": "#B9CAD7",
           "contenedor": "#B5513A", "tanque": "#6F95A6", "techo": "#9AA8B5", "estrado": "#3B607E", "nucleo": "#C9D5DE",
           "escalera": "#C9D5DE", "rampa": "#9FD8FF", "hielo": "#8ED3EE", "serac": "#BFEFFF", "radomo": "#C9D5DE",
           "glaciar": "#2E6F86", "terraza": "#2A5367", "suelo": "#3A4756", "grieta": "#203550", "puente": "#7FB8D6",
           "estructura": "#D6DEE4", "tuberia": "#6B7C8A", "cortavientos": "#9AA8B5", "vehiculo": "#C08A2E"}


def cut_interval(e, axis, c):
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


def section(s, X, Y, S, axis, c, lo, hi, title, zlo=-4.5, zhi=19):
    def P(u, z):
        return (X + (u - lo) * S, Y + (zhi - z) * S)
    width = (hi - lo) * S
    s.rect(X, Y, width, (zhi - zlo) * S, "#121B24", "#2A3642", 1)
    s.segs([(P(lo, z), P(hi, z)) for z in range(-4, int(zhi) + 1, 2)], "#FFFFFF", .5, .05)
    for z, t in ((-3, "−3"), (0, "0"), (1.75, "+1,75"), (3.5, "+3,5"), (L.LID, "techo 17,9")):
        p = P(hi, z)
        s.text(X + width + 8, p[1] + 4, t, 12, MUTED, font=M_FONT)
        s.line([P(lo, z), P(hi, z)], "#FF5B6E" if z == L.LID else "#FFFFFF", .7, .3, "4 4")
    order = []
    for e in L.EL:
        if e["kind"] == "torus" or e["role"].startswith("neon") or e["role"] in ("holo", "limite", "valla"):
            continue
        iv = cut_interval(e, axis, c)
        if iv:
            order.append((0, e, iv))
        elif e["role"] in ("edificio", "cob_alta", "contenedor", "tanque", "radomo", "serac", "muro", "nucleo", "estructura") and e["z1"] > 0:
            fp = footprint(e)
            other = [q[1] if axis == "y" else q[0] for q in fp]
            d = min(other) - c if axis == "y" else c - max(other)
            if 0 < d < 24:
                us = [q[0] if axis == "y" else q[1] for q in fp]
                order.append((d, e, (min(us), max(us))))
    order.sort(key=lambda t: (-t[0], t[1]["kind"] != "floor"))
    for d, e, (a, b) in order:
        a, b = max(a, lo), min(b, hi)
        if b <= a:
            continue
        col = SEC_COL.get(e["role"], "#7D8A96")
        if e["role"] == "contenedor":
            col = CONT[e.get("tint", 0)]
        if d > 0:
            s.poly([P(a, max(e["z0"], 0)), P(b, max(e["z0"], 0)), P(b, min(e["z1"], zhi)), P(a, min(e["z1"], zhi))],
                   "#263140", "#3A4755", .8, .7)
            continue
        if e["kind"] in ("ramp", "stairs"):
            x0, y0, x1, y1, dr = e["geo"]
            along = (axis == "y" and dr in "EW") or (axis == "x" and dr in "NS")
            z0, z1 = e["z0"], e["z1"]
            if along:
                lo_u, hi_u = (x0, x1) if axis == "y" else (y0, y1)
                up_hi = dr in ("E", "N")
                za, zb = (z0, z1) if up_hi else (z1, z0)
                s.poly([P(lo_u, za), P(hi_u, zb), P(hi_u, z0 - .3), P(lo_u, z0 - .3)], col, "#0C1218", .5)
            else:
                t = ({"N": (c - y0) / (y1 - y0), "S": (y1 - c) / (y1 - y0)} if axis == "y" else
                     {"E": (c - x0) / (x1 - x0), "W": (x1 - c) / (x1 - x0)}).get(dr, .5)
                zz = z0 + t * (z1 - z0)
                s.poly([P(a, z0 - .3), P(b, z0 - .3), P(b, zz), P(a, zz)], col)
            continue
        if e["role"] == "radomo":
            n = 16
            cx, r = (a + b) / 2, (b - a) / 2
            pts = [P(a, 0), P(a, 4)] + [P(cx - r * math.cos(i * math.pi / n), 4 + r * .9 * math.sin(i * math.pi / n))
                                        for i in range(n + 1)] + [P(b, 0)]
            s.poly(pts, col, "#0C1218", .5)
            continue
        z1 = min(e["z1"], zhi)
        s.poly([P(a, e["z0"]), P(b, e["z0"]), P(b, z1), P(a, z1)], col, "#0C1218", .5)
    s.text(X, Y - 14, title, 17, INK, 700, font=T_FONT, track=1.5)
    return P


def player(s, P, u, z, col="#F2C14E"):
    base, top = P(u, z), P(u, z + 1.6)
    h = base[1] - top[1]
    s.circle(base[0], top[1] + h * .12, h * .12, col)
    s.rect(base[0] - h * .11, top[1] + h * .25, h * .22, h * .75, col)


def sheet_sections():
    s = Sheet()
    s.rect(0, 0, W, H, BG)
    frame_text(s, "FROST//ZERO", "Secciones sin exageración vertical (misma escala en horizontal y vertical)",
               "SECCIONES", "cortes A · B · C")
    S = 6.2

    def labels(P, items):
        for u, z, t in items:
            p = P(u, z)
            s.rect(p[0] - len(t) * 3.6 - 4, p[1] - 13, len(t) * 7.2 + 8, 18, "#0C1218", op=.7)
            s.text(p[0], p[1], t, 12, "#E8F0F4", 700, "middle", T_FONT, .3)
    P = section(s, 59, 205, S, "y", 24, -96, 96,
                "A–A'  ·  y = +24: glaciar A, terrazas, plaza norte y grieta de B (mirando al norte)")
    player(s, P, -70, 3.5, TEAM["A"]); player(s, P, -21, 1.75, TEAM["A"]); player(s, P, 10, -3, TEAM["B"])
    labels(P, ((-86, 13.3, "tanque criogénico"), (-60, 7.5, "glaciar +3,5"), (-24, 12.4, "serac"),
               (-9, 4.2, "terraza +1,75"), (10, -0.6, "grieta B"), (58, 5.2, "patio de perforación B")))
    P = section(s, 59, 520, S, "x", -30, -60, 60,
                "B–B'  ·  x = −30: muelle sur, puente de hielo, HAB-3, oleoducto y terraza (norte a la derecha)")
    player(s, P, -42.5, -3, "#9FD8FF"); player(s, P, -11, 0, TEAM["A"]); player(s, P, 30, 1.75, TEAM["A"])
    labels(P, ((-55, 6.2, "tanque"), (-42.5, 1.6, "puente / grieta −3"), (-12, 8.0, "HAB-3"), (3.6, 8.2, "oleoducto elevado"),
               (17, 11.3, "laboratorio"), (35, 9.2, "cortavientos")))
    P = section(s, 59, 810, S, "x", 0, -60, 60,
                "C–C'  ·  x = 0: antena sur, muelle, plataforma de perforación y antena norte")
    player(s, P, -7, 0.5, "#EAF8FF"); player(s, P, 7, 0.5, "#EAF8FF"); player(s, P, -28, 0, TEAM["A"])
    labels(P, ((-50, 9.8, "antena"), (0, 17.0, "torre de celosía 15,5 m"), (0, 6.6, "taladro"), (50, 9.8, "antena")))
    X, y = 1290, 560
    s.text(X, y, "LECTURA", 19, ACC, 700, font=T_FONT, track=2)
    for i, t in enumerate(["Techo de juego 17,9 m (64 studs), como", "El Aliviadero. Todo al aire libre:",
                           "solo los hangares y el HAB-3 tienen techo.", "",
                           "La grieta tiene 3 m: desde dentro no se ve", "el patio; desde el borde se dispara abajo.", "",
                           "El glaciar domina su patio y la plaza, pero", "el laboratorio, los cortavientos y los",
                           "seracs cortan las visuales de 150 m.", "", "Figuras: jugador de 1,6 m a escala."]):
        s.text(X, y + 32 + i * 23, t, 15, "#C9D5DE")
    s.save("03_secciones")


def sheet_render(num, key, title, sub, right2):
    import base64
    import json
    img = HERE / f"render_{key}.png"
    labs = json.loads((HERE / "render_rotulos.json").read_text(encoding="utf-8")).get(key, [])
    s = Sheet()
    s.rect(0, 0, W, H, BG)
    frame_text(s, "FROST//ZERO", sub, title, right2)
    X, Y, w, h = 59, 168, 1691, 870
    s.image(X, Y, w, h, base64.b64encode(img.read_bytes()).decode())
    k = w / 2560
    placed = []
    for lab in sorted(labs, key=lambda l: -l["y"]):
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
    which = sys.argv[1:] or ["1", "2", "3"]
    if "1" in which: sheet_general()
    if "2" in which: sheet_heights()
    if "3" in which: sheet_sections()
    if "4" in which:
        sheet_render("04", "aerea", "MAQUETA 3D · VISTA AÉREA", "Escena HQ de Blender vista desde el suroeste, sobre el hangar Alfa",
                     "al aire libre · polo norte")
    if "5" in which:
        sheet_render("05", "centro", "MAQUETA 3D · PLATAFORMA DE PERFORACIÓN",
                     "El punto de captura desde la terraza A: taladro y torre de celosía", "sin columna de luz")
    if "6" in which:
        sheet_render("06", "grieta", "MAQUETA 3D · GRIETA TUNDRA", "El flanco a −3 m visto desde el puente de hielo", "ruta C")
