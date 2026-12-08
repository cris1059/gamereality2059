"""FROST//ZERO · maqueta 3D de revisión (solo imágenes; NO guarda ningún .blend).
blender -b --factory-startup --python frost_maqueta.py
Escribe render_aerea.png, render_tuneles.png, render_nucleo.png y render_rotulos.json en esta carpeta.
"""
import json
import math
import sys
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import frost_layout as L  # noqa: E402

RES = (2560, 1317)
SAMPLES = 48


def srgb(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((v + .055) / 1.055) ** 2.4 if v > .04045 else v / 12.92 for v in c) + (1,)


MATS = {
    "suelo": ("#5E6873", .15, .8, None, 0), "suelo_A": ("#2C4B55", .2, .8, None, 0),
    "suelo_B": ("#57412F", .2, .8, None, 0), "muro": ("#8C949D", .05, .8, None, 0),
    "edificio": ("#46505C", .55, .55, None, 0), "techo": ("#55606B", .5, .6, None, 0),
    "contenedor0": ("#A6442F", .45, .5, None, 0), "contenedor1": ("#2E5E86", .45, .5, None, 0),
    "contenedor2": ("#B8842A", .45, .5, None, 0), "tanque": ("#AFC2CC", .8, .3, None, 0),
    "cob_alta": ("#6D7884", .6, .5, None, 0), "cob_baja": ("#5C6873", .5, .6, None, 0),
    "alto": ("#36434D", .75, .45, None, 0), "escalera": ("#5F6974", .7, .5, None, 0),
    "rampa": ("#545B66", .3, .7, None, 0), "tunel": ("#56497F", .1, .8, None, 0),
    "roca": ("#2A2B36", .0, .95, None, 0), "estrado": ("#3D4955", .75, .35, None, 0),
    "anillo": ("#55667A", .8, .3, None, 0), "nucleo": ("#7FE9FF", .0, .2, "#7FE9FF", 7),
    "corona": ("#5D6873", .85, .35, None, 0), "deco": ("#4D5864", .6, .5, None, 0),
    "nieve": ("#E9F1F7", .0, .55, None, 0), "hielo": ("#BFDDEA", .0, .12, None, 0),
    "neon_cian": ("#4FD8FF", 0, .3, "#4FD8FF", 14), "neon_naranja": ("#FF8A3D", 0, .3, "#FF8A3D", 14),
    "neon_rojo": ("#FF3B4E", 0, .3, "#FF3B4E", 14), "holo": ("#59D9FF", 0, .2, "#59D9FF", 5),
    "marca": ("#EAF8FF", 0, .3, "#BFF3FF", 6), "equipoA": ("#4FD3FF", 0, .3, "#4FD3FF", 8),
    "equipoB": ("#FF8A4C", 0, .3, "#FF8A4C", 8),
}


def make_mat(name):
    col, met, rough, emi, strength = MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = srgb(col)
    b.inputs["Metallic"].default_value = met
    b.inputs["Roughness"].default_value = rough
    if emi:
        b.inputs["Emission Color"].default_value = srgb(emi)
        b.inputs["Emission Strength"].default_value = strength
    return m


class Acc:
    def __init__(self):
        self.v, self.f = [], []

    def quad_solid(self, corners_bottom, corners_top):
        """Prisma de 4 lados: listas de 4 vértices (abajo y arriba, mismo orden antihorario)."""
        i = len(self.v)
        self.v += corners_bottom + corners_top
        self.f += [(i + 3, i + 2, i + 1, i), (i + 4, i + 5, i + 6, i + 7)]
        for k in range(4):
            a, b = k, (k + 1) % 4
            self.f.append((i + a, i + b, i + 4 + b, i + 4 + a))

    def box(self, x0, y0, x1, y1, z0, z1):
        if x1 - x0 < 1e-4 or y1 - y0 < 1e-4 or z1 - z0 < 1e-4:
            return
        bot = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)]
        top = [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        self.quad_solid(bot, top)

    def obox(self, cx, cy, w, d, a, z0, z1):
        u, v = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
        pts = [(cx + sx * w / 2 * u[0] + sy * d / 2 * v[0], cy + sx * w / 2 * u[1] + sy * d / 2 * v[1])
               for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        self.quad_solid([(x, y, z0) for x, y in pts], [(x, y, z1) for x, y in pts])

    def cyl(self, cx, cy, r, z0, z1, n=40):
        i = len(self.v)
        for k in range(n):
            a = k * math.tau / n
            self.v.append((cx + r * math.cos(a), cy + r * math.sin(a), z0))
        for k in range(n):
            a = k * math.tau / n
            self.v.append((cx + r * math.cos(a), cy + r * math.sin(a), z1))
        self.f.append(tuple(range(i + n - 1, i - 1, -1)))
        self.f.append(tuple(range(i + n, i + 2 * n)))
        for k in range(n):
            a, b = k, (k + 1) % n
            self.f.append((i + a, i + b, i + n + b, i + n + a))

    def torus(self, cx, cy, z, R, r, n=64, m=10):
        i = len(self.v)
        for k in range(n):
            a = k * math.tau / n
            for j in range(m):
                b = j * math.tau / m
                rr = R + r * math.cos(b)
                self.v.append((cx + rr * math.cos(a), cy + rr * math.sin(a), z + r * math.sin(b)))
        for k in range(n):
            for j in range(m):
                a0, a1 = k, (k + 1) % n
                b0, b1 = j, (j + 1) % m
                self.f.append((i + a0 * m + b0, i + a1 * m + b0, i + a1 * m + b1, i + a0 * m + b1))

    def ramp(self, x0, y0, x1, y1, d, zlo, zhi):
        base = zlo - .4

        def zt(x, y):
            t = {"N": (y - y0) / (y1 - y0), "S": (y1 - y) / (y1 - y0), "E": (x - x0) / (x1 - x0),
                 "W": (x1 - x) / (x1 - x0)}[d]
            return zlo + t * (zhi - zlo)
        c = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        self.quad_solid([(x, y, base) for x, y in c], [(x, y, zt(x, y)) for x, y in c])

    def stairs(self, x0, y0, x1, y1, d, zlo, zhi):
        n = max(2, round((zhi - zlo) / .3))
        for k in range(n):
            t0, t1 = k / n, (k + 1) / n
            z = zlo + (k + 1) * (zhi - zlo) / n
            if d == "N":
                self.box(x0, y0 + t0 * (y1 - y0), x1, y0 + t1 * (y1 - y0), zlo - .4, z)
            elif d == "S":
                self.box(x0, y1 - t1 * (y1 - y0), x1, y1 - t0 * (y1 - y0), zlo - .4, z)
            elif d == "E":
                self.box(x0 + t0 * (x1 - x0), y0, x0 + t1 * (x1 - x0), y1, zlo - .4, z)
            else:
                self.box(x1 - t1 * (x1 - x0), y0, x1 - t0 * (x1 - x0), y1, zlo - .4, z)


CUT_AERIAL = ("Muro perimetral norte", "Muro perimetral B")
CUT_CUTAWAY = ("Muro perimetral sur", "Muro perimetral A")


def build(cutaway=False):
    for o in list(bpy.data.objects):
        if o.type == "MESH" or o.name.startswith("luz"):
            bpy.data.objects.remove(o, do_unlink=True)
    for me in list(bpy.data.meshes):
        bpy.data.meshes.remove(me)
    accs = {}

    def A(name):
        if name not in accs:
            accs[name] = Acc()
        return accs[name]

    def hidden(e):
        if not cutaway:
            return False
        g = e["geo"]
        if e["role"] in ("edificio", "neon_naranja", "neon_cian", "holo") and e["kind"] != "cyl" and len(g) >= 4 \
                and g[3] <= -13.9 and e["z1"] > 0:
            return True
        if e["role"] == "techo" and "hangar" in e["name"].lower():
            return True
        return False

    for e in L.EL:
        if hidden(e):
            continue
        k, g, r, z0, z1 = e["kind"], e["geo"], e["role"], e["z0"], e["z1"]
        # muros perimetrales del lado de la cámara: cortados a 1,2 m (convención de maqueta)
        if e["name"] in (CUT_CUTAWAY if cutaway else CUT_AERIAL):
            z1 = 1.2
        mat = r
        if r == "contenedor":
            mat = "contenedor%d" % e.get("tint", 0)
        if r == "suelo" and e["zone"] in ("spawn_A", "spawn_B"):
            mat = "suelo_" + e["zone"][-1]
        if mat not in MATS:
            mat = "deco"
        if k in ("box", "floor"):
            A(mat).box(g[0], g[1], g[2], g[3], z0, z1)
        elif k == "obox":
            A(mat).obox(*g, z0, z1)
        elif k == "cyl":
            A(mat).cyl(g[0], g[1], g[2], z0, z1, 64 if g[2] > 3 else 32)
        elif k == "torus":
            A(mat).torus(g[0], g[1], z0, g[2], g[3])
        elif k == "ramp":
            A(mat).ramp(*g, z0, z1)
        elif k == "stairs":
            A("escalera").stairs(*g, z0, z1)
        # nieve en cubiertas y sobre contenedores (no cubre todo: solo superficies altas)
        if r in ("edificio", "techo", "contenedor", "tanque", "muro") and z1 >= 2.5:
            if k == "box":
                ins = .12 if r != "muro" else 0
                if g[2] - g[0] > 2 * ins and g[3] - g[1] > 2 * ins:
                    A("nieve").box(g[0] + ins, g[1] + ins, g[2] - ins, g[3] - ins, z1, z1 + (.35 if r != "muro" else .12))
            elif k == "cyl":
                A("nieve").cyl(g[0], g[1], g[2] - .15, z1, z1 + .3, 48)
    # roca bajo la cota 0, con los túneles vaciados
    cells = L.tunnel_cells()
    floors = [e["geo"] for e in L.EL if e["role"] == "suelo"]

    def under_floor(x, y):
        return any(f[0] <= x + .5 <= f[2] and f[1] <= y + .5 <= f[3] for f in floors)
    for y in range(-60, 60):
        run = None
        for x in range(-96, 97):
            key = None if (x, y) in cells or x == 96 else (0 if not under_floor(x, y) else -.4)
            if run and (key != run[1]):
                A("roca").box(run[0], y, x, y + 1, -6, run[1])
                run = None
            if key is not None and run is None:
                run = [x, key]
    A("roca").box(-96, -60, 96, 60, -7, -6)
    # marcas: borde de captura y franjas de equipo
    A("marca").torus(0, 0, 1.02, L.CAPTURE["radius"] - .15, .09, 96, 6)
    A("neon_cian").torus(0, 0, L.CROWN["z0"] - .05, (L.CROWN["r0"] + L.CROWN["r1"]) / 2, .14, 96, 6)
    for x in (-80.3, ):
        A("equipoA").box(-94, -.15, -81, .15, 0, .03)
        A("equipoB").box(81, -.15, 94, .15, 0, .03)
    # ventisqueros junto a los muros perimetrales (lado norte y laterales fuera de los hangares)
    for x0 in range(-94, 94, 6):
        A("nieve").ramp(x0, 56.6, x0 + 5.6, 59, "N", 0, .9 + .4 * math.sin(x0))
    for y0 in list(range(18, 56, 6)) + list(range(-58, -24, 6)):
        if cutaway and y0 < -14:
            continue
        A("nieve").ramp(-95, y0, -93, y0 + 5.6, "W", 0, .8)
        A("nieve").ramp(93, y0, 95, y0 + 5.6, "E", 0, .8)
    # hielo acumulado en la base de la columna y en los tanques
    A("hielo").cyl(0, 0, 4.2, 2, 2.06, 64)
    objs = []
    for name, acc in accs.items():
        me = bpy.data.meshes.new(name)
        me.from_pydata(acc.v, [], acc.f)
        me.validate()
        me.update()
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        mat = bpy.data.materials.get(name) or make_mat(name)
        ob.data.materials.append(mat)
        objs.append(ob)
    # luces puntuales de ambiente (neón)
    for (x, y, z, col, p) in [(0, 0, 9, "#7FE9FF", 60000), (-87, 0, 5, "#4FD3FF", 9000), (87, 0, 5, "#FF8A4C", 9000),
                              (-29, 21, 8.5, "#4FD8FF", 5000), (29, 21, 8.5, "#4FD8FF", 5000),
                              (-61, 47, 9, "#FF8A3D", 7000), (61, 47, 9, "#FF8A3D", 7000),
                              (-43, -36, -1.2, "#FF3B4E", 3500), (43, -36, -1.2, "#FF3B4E", 3500),
                              (0, -50, -1.2, "#FF3B4E", 3500), (-70, -33, -1.2, "#FF3B4E", 4000),
                              (70, -33, -1.2, "#FF3B4E", 4000), (0, -33, -1.2, "#4FD8FF", 4000),
                              (-39, -16, 4, "#FF3B4E", 3000), (39, -16, 4, "#FF3B4E", 3000)]:
        ld = bpy.data.lights.new("luz", "POINT")
        ld.energy = p
        ld.color = srgb(col)[:3]
        ld.shadow_soft_size = .5
        ld.use_shadow = False
        lo = bpy.data.objects.new("luz", ld)
        lo.location = (x, y, z)
        bpy.context.scene.collection.objects.link(lo)
    return objs


def setup_world():
    sc = bpy.context.scene
    for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            sc.render.engine = eng
            break
        except TypeError:
            continue
    try:
        sc.eevee.taa_render_samples = SAMPLES
    except Exception:
        pass
    for attr, val in (("use_raytracing", True), ("use_shadows", True), ("use_gtao", True)):
        try:
            setattr(sc.eevee, attr, val)
        except Exception:
            pass
    sc.render.resolution_x, sc.render.resolution_y = RES
    sc.render.resolution_percentage = 100
    try:
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    w = bpy.data.worlds.new("Polar")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = srgb("#1B2838")
    bg.inputs["Strength"].default_value = 2.2
    sun = bpy.data.lights.new("Sol polar", "SUN")
    sun.energy = 3.2
    sun.color = srgb("#FFE6CC")[:3]
    sun.angle = math.radians(2)
    so = bpy.data.objects.new("Sol polar", sun)
    so.rotation_euler = (math.radians(50), 0, math.radians(-140))
    sc.collection.objects.link(so)
    fill = bpy.data.lights.new("Cielo", "SUN")
    fill.energy = .9
    fill.color = srgb("#9CC8FF")[:3]
    fo = bpy.data.objects.new("Cielo", fill)
    fo.rotation_euler = (math.radians(35), 0, math.radians(60))
    sc.collection.objects.link(fo)
    add_glare(sc)


def add_glare(sc):
    """Halo de los neones en el compositor (API de Blender 5; si falla, se renderiza sin halo)."""
    try:
        ng = bpy.data.node_groups.new("FrostComp", "CompositorNodeTree")
        ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        rl = ng.nodes.new("CompositorNodeRLayers")
        gl = ng.nodes.new("CompositorNodeGlare")
        out = ng.nodes.new("NodeGroupOutput")
        for name, val in (("Type", "Fog Glow"), ("Quality", "High")):
            if name in gl.inputs:
                gl.inputs[name].default_value = val
        for name, val in (("Threshold", 1.2), ("Strength", .55), ("Size", .6)):
            if name in gl.inputs:
                gl.inputs[name].default_value = val
        ng.links.new(rl.outputs["Image"], gl.inputs["Image"])
        ng.links.new(gl.outputs["Image"], out.inputs[0])
        sc.compositing_node_group = ng
        print("GLARE OK")
    except Exception as ex:  # noqa: BLE001
        print("GLARE NO:", ex)


def camera(loc, target, lens):
    cd = bpy.data.cameras.new("cam")
    cd.lens = lens
    cd.clip_end = 2000
    co = bpy.data.objects.new("cam", cd)
    bpy.context.scene.collection.objects.link(co)
    co.location = loc
    d = Vector(target) - Vector(loc)
    co.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = co
    return co


LABELS = [
    ((-87.5, 0, 7.5), "HANGAR ALFA · spawn A", "A"), ((87.5, 0, 7.5), "HANGAR BRAVO · spawn B", "B"),
    ((0, 0, 18.5), "NÚCLEO ZERO", "P"), ((-29, 21, 10.6), "TORRE DE CONTROL A", ""),
    ((29, 21, 10.6), "TORRE DE CONTROL B", ""), ((-50, 45, 3), "PATIO DE CARGA · ruta A", ""),
    ((50, 45, 3), "PATIO DE CARGA · ruta A", ""), ((0, 52, 41), "ANTENA ZERO-7", ""),
    ((-56, 0, 16.5), "TORRE FRÍA", ""), ((56, 0, 16.5), "TORRE FRÍA", ""), ((-39, -16, 5.5), "LAB. B-2", ""),
    ((39, -16, 5.5), "LAB. B-2", ""), ((-26, -19, -1), "GRIETA", ""), ((26, -19, -1), "GRIETA", ""),
    ((-29, 40, 6.5), "PUENTE GRÚA +6", ""), ((29, 40, 6.5), "PUENTE GRÚA +6", ""),
    ((-50, 55.5, 7), "PASARELA +6", ""), ((-70, -33, -2), "GALERÍA DE CABLES −4", ""),
    ((70, -33, -2), "GALERÍA DE CABLES −4", ""),
    ((-43, -36, -2), "SALA DE BOMBAS", ""), ((43, -36, -2), "SALA DE BOMBAS", ""),
    ((0, -50, -2), "BÓVEDA", ""), ((0, -33, -2), "DISTRIBUIDOR", ""), ((-13.5, -23, 0), "POZO", ""),
    ((13.5, -23, 0), "POZO", ""), ((0, 30, 4), "TRANSFORMADOR T-0", ""), ((0, -12.5, 5.5), "CORONA DE CONTENCIÓN", ""),
    ((-88, -18, 4.2), "RAMPA AL TÚNEL", ""), ((-10.5, 10.5, 4.8), "INTERCAMBIADOR", ""),
]


def project(cam, which):
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    out = []
    for p, t, k in LABELS:
        if which == "nucleo" and not (abs(p[0]) < 40 and -25 < p[1] < 32):
            continue
        if which == "tuneles" and p[2] > 12 and t != "NÚCLEO ZERO":
            continue
        v = Vector(p)
        co = world_to_camera_view(sc, cam, v)
        if not (0.02 < co.x < .98 and 0.04 < co.y < .97 and co.z > 0):
            continue
        o = cam.location
        d = v - o
        hit, loc, *_ = sc.ray_cast(dg, o, d.normalized(), distance=d.length - 1.2)
        if hit:
            continue
        out.append(dict(text=t, kind=k, x=co.x * RES[0], y=(1 - co.y) * RES[1]))
    return out


def render(name, loc, target, lens, cutaway=False):
    for o in list(bpy.data.objects):
        if o.type == "CAMERA":
            bpy.data.objects.remove(o, do_unlink=True)
    cam = camera(loc, target, lens)
    bpy.context.view_layer.update()
    labels = project(cam, name)
    bpy.context.scene.render.filepath = str(HERE / f"render_{name}.png")
    bpy.ops.render.render(write_still=True)
    return labels


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    setup_world()
    data = {}
    build(cutaway=False)
    data["aerea"] = render("aerea", (104, 150, 175), (0, -4, -2), 32)
    data["nucleo"] = render("nucleo", (27, -8, 8.5), (0, 1.5, 4.2), 22)
    build(cutaway=True)
    data["tuneles"] = render("tuneles", (-18, -150, 118), (0, -17, -4), 28, cutaway=True)
    (HERE / "render_rotulos.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print("MAQUETA OK", {k: len(v) for k, v in data.items()})


main()
