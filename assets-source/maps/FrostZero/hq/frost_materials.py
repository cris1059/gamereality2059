"""FROST//ZERO · librería de texturas PBR sin costuras para SurfaceAppearance (1024 px, el máximo de Roblox).

blender -b --factory-startup --python frost_materials.py -- [<carpeta>] [Material ...]

Reutiliza el motor procedural de El Aliviadero (../../ElAliviadero/hq/hq_materials.py: clase B, ruido sobre un toro 4D
para que la tesela repita sin costura, y sus recetas de acero, chapa estriada y pintura gastada) y hornea seis
materiales de FROST. Escribe <carpeta>/FZ_<Material>_{Color,Normal,Roughness,Metalness}.png (normal OpenGL, +Y),
texturas.json (metros por tesela y modo) y _muestrario.png.

Modo "overlay": el Color lleva alfa. Donde el alfa es 0 se ve el Color de la pieza (SurfaceAppearance.AlphaMode =
Overlay), así una sola textura sirve para el panel gris y el ocre, y para los cuatro colores de contenedor. Las
costuras, tornillos, óxido y suciedad van en el alfa; el relieve, la rugosidad y el metal valen para todos los tintes.
"""
import json
import math
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
AL = os.path.join(HERE, "..", "..", "ElAliviadero", "hq", "hq_materials.py")

# Motor y recetas de El Aliviadero: todo lo anterior a su tabla LIBRARY (allí empieza su horneado).
_src = open(AL, encoding="utf-8").read()
_cut = _src.index("# name in arena_layout")
_ns = {"__name__": "al_materials", "__file__": AL}
sys.argv = [sys.argv[0]]          # su cabecera lee argv: que no vea los nuestros
exec(compile(_src[:_cut], AL, "exec"), _ns)
B, lin, nc, TAU = _ns["B"], _ns["lin"], _ns["nc"], _ns["TAU"]
painted_steel, worn_paint, deck_plate, corrugated = _ns["painted_steel"], _ns["worn_paint"], _ns["deck_plate"], _ns["corrugated"]

ARGV = sys.orig_argv[sys.orig_argv.index("--") + 1:] if "--" in sys.orig_argv else []
OUT = os.path.abspath(ARGV[0] if ARGV and not ARGV[0][0].isupper() else os.path.join(HERE, "textures"))
ONLY = {a for a in ARGV if a[0].isupper()}
RES = 1024
os.makedirs(OUT, exist_ok=True)


# ═════════════════════════ recetas ═════════════════════════
# Cada una devuelve (color, rugosidad, metal, altura en m) y, las de modo overlay, también el alfa.
# En las paredes u = horizontal y v = vertical (uv_box de frost_hq.py); b.x, b.y son metros dentro de la tesela.

def panel_cladding(b):
    """Panel sándwich aislante: juntas verticales cada 1,2 m, nervado fino, tornillos y chorretones de suciedad."""
    seam_v = b.groove(b.x, 1.2, .004, .003)
    seam_h = b.groove(b.y, 2.4, .004, .003)
    seam = b.mx(seam_v, seam_h)
    rib = b.m("SINE", b.mul(b.y, TAU / .2))                       # nervado horizontal, 20 cm
    # tornillos a 3 cm de cada junta vertical, cada 30 cm
    dx = b.sub(b.linedist(b.x, 1.2), .03)
    dy = b.linedist(b.y, .3, .15)
    r = b.m("SQRT", b.add(b.mul(dx, dx), b.mul(dy, dy)))
    screw = b.inv(b.smooth(r, .004, .007))
    streak = b.smooth(b.noise(1.3, 5, .6, ku=1.0, kv=.08, seed=201), .55, .72)
    grime = b.smooth(b.noise(.7, 6, .62, seed=202), .55, .74)
    frost = b.smooth(b.noise(2.2, 6, .6, seed=203), .64, .74)   # escarcha en manchas
    mid = b.noise(4, 4, seed=204)
    col = lin("31363C")
    col = b.mixc(b.mul(frost, .9), col, lin("E6EEF4"))
    col = b.mixc(screw, col, lin("8C9298"))
    alpha = b.clamp01(b.mx(b.mx(b.mul(seam, .85), b.mul(screw, .95)),
                           b.mx(b.add(b.mul(streak, .14), b.mul(grime, .10)), b.mul(frost, .55))))   # v4.1: suciedad suave (en Studio manchaba)
    rough = b.add(.42, b.add(b.mul(grime, .16), b.add(b.mul(frost, .25), b.mul(nc(b, mid), .05))))
    metal = b.add(.05, b.mul(screw, .7))                          # pintura: dieléctrica; solo el tornillo es metal
    h = b.add(b.mul(seam, -.006), b.add(b.mul(rib, .0012), b.add(b.mul(screw, .0015), b.mul(frost, .0004))))
    return col, rough, metal, h, alpha


def corrugated_tint(b):
    """Chapa ondulada de contenedor: ondas verticales, abolladuras, óxido en chorretones y arañazos."""
    rib = b.m("SINE", b.mul(b.x, TAU / .25))
    dent = b.smooth(b.noise(.9, 3, .5, seed=211), .62, .8)
    rust = b.smooth(b.noise(2.4, 8, .68, seed=212), .58, .66)
    streak = b.smooth(b.noise(1.6, 5, .6, ku=1.0, kv=.07, seed=213), .5, .66)
    scr = b.inv(b.smooth(b.m("ABSOLUTE", nc(b, b.noise(14, 2, .4, ku=1.0, kv=.25, seed=214))), .0015, .004))
    scratch = b.mul(scr, b.smooth(b.noise(2.0, 3, seed=215), .6, .7))
    frost = b.smooth(b.noise(2.0, 6, .6, seed=216), .66, .75)
    col = lin("6E3B2A")
    col = b.mixc(b.smooth(streak, .3, 1.0), col, lin("3A3633"))
    col = b.mixc(scratch, col, lin("9A9EA2"))
    col = b.mixc(frost, col, lin("E6EEF4"))
    alpha = b.clamp01(b.mx(b.mx(b.mul(rust, .95), b.mul(streak, .42)), b.mx(b.mul(scratch, .8), b.mul(frost, .6))))
    rough = b.add(.5, b.add(b.mul(rust, .35), b.add(b.mul(streak, .1), b.mul(frost, .2))))
    metal = b.sub(.55, b.mul(b.mx(rust, frost), .45))
    h = b.add(b.mul(rib, .012), b.add(b.mul(dent, -.004), b.add(b.mul(rust, .0005), b.mul(scratch, -.0002))))
    return col, rough, metal, h, alpha


def dark_steel(b):
    """Acero estructural pintado de gris antracita, con desconchones y arañazos."""
    return painted_steel(b, "2C333B", .5, .52)


def tank_steel(b):
    """Chapa pintada de blanco de un tanque: cordones de soldadura y chorretones bajo cada cordón."""
    col, rough, metal, h = painted_steel(b, "D3DAE0", .05, .36, .68)
    col = b.mixc(.5, col, lin("D3DAE0"))                           # v4.1: media suciedad sobre el blanco
    row = b.m("FLOOR", b.mul(b.y, .5))
    xs = b.add(b.x, b.mul(b.m("FLOORED_MODULO", row, 2.0), 1.0))
    weld = b.mx(b.groove(b.y, 2.0, .007, .005, 1.0), b.mul(b.groove(xs, 2.0, .007, .005, .5), b.smooth(b.linedist(b.y, 2.0, 1.0), .05, .08)))
    bead = b.m("SINE", b.mul(b.add(b.x, b.y), TAU / .012))
    below = b.smooth(b.sub(b.m("FRACT", b.mul(b.sub(b.y, 1.0), .5)), 0.0), .0, .45)          # chorretón que baja desde cada cordón
    streak = b.mul(b.smooth(b.noise(2.2, 5, .6, ku=1.0, kv=.06, seed=221), .56, .7), b.inv(below))
    col = b.mixc(b.mul(weld, .5), col, lin("9AA1A6"))
    col = b.mixc(b.mul(streak, .3), col, lin("8A7A68"))
    rough = b.add(rough, b.add(b.mul(weld, .15), b.mul(streak, .1)))
    h = b.add(h, b.mul(weld, b.add(.004, b.mul(bead, .0006))))
    return col, rough, metal, h


def hazard_paint(b):
    """Pintura naranja de peligro, gastada hasta el acero en los cantos."""
    return worn_paint(b, "E2862A", "4A4F55", .5, .6, 231)


# nombre -> (metros por tesela, receta, overlay)
LIBRARY = {
    "Panel": (2.4, panel_cladding, True),
    "Corrugado": (2.0, corrugated_tint, True),
    "Acero": (2.0, dark_steel, False),
    "Placa": (2.0, deck_plate, False),
    "Tanque": (2.0, tank_steel, False),
    "Peligro": (1.0, hazard_paint, False),
}


# ═════════════════════════ horneado ═════════════════════════
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
try:
    sc.render.engine = "CYCLES"
except TypeError as e:
    raise SystemExit("Falta Cycles: %s" % e)
sc.cycles.device = "CPU"
sc.cycles.use_denoising = False
sc.render.bake.margin = 0
bpy.ops.mesh.primitive_plane_add(size=1.0)
plane = bpy.context.active_object


def bake(mat, socket, samples=12):
    nt = mat.node_tree
    for n in [n for n in nt.nodes if n.type in ("EMISSION", "OUTPUT_MATERIAL", "TEX_IMAGE")]:
        nt.nodes.remove(n)
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(socket, em.inputs["Color"])
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    img = bpy.data.images.new("bake", RES, RES, alpha=True, float_buffer=True)
    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = img
    nt.nodes.active = tn
    sc.cycles.samples = samples
    bpy.ops.object.bake(type="EMIT", use_clear=True, margin=0)
    a = np.empty(RES * RES * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    return a.reshape(RES, RES, 4)


def save_png(path, px):
    """px: (RES, RES, 3 o 4) en 0..1, se guarda tal cual (sin transformación de color)."""
    chans = px.shape[-1]
    img = bpy.data.images.new("tmp", RES, RES, alpha=chans == 4)
    img.colorspace_settings.name = "Non-Color"
    full = np.ones((RES, RES, 4), dtype=np.float32)
    full[..., :chans] = np.clip(px, 0, 1)
    img.pixels.foreach_set(full.ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def to_srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= .0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - .055)


def normal_from_height(h, T):
    px = T / RES
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) / (2 * px)
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) / (2 * px)
    n = np.stack([-dx, -dy, np.ones_like(h)], axis=-1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return n * .5 + .5


info, rows = {}, []
for stem, (T, recipe, overlay) in LIBRARY.items():
    if ONLY and stem not in ONLY:
        continue
    mat = bpy.data.materials.new("bake_" + stem)
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    b = B(nt, T)
    res = recipe(b)
    col, rough, metal, h = res[:4]
    alpha = res[4] if overlay else 1.0
    pack = nt.nodes.new("ShaderNodeCombineColor")
    b.put(pack.inputs[0], rough)
    b.put(pack.inputs[1], metal)
    b.put(pack.inputs[2], h)
    plane.data.materials.clear()
    plane.data.materials.append(mat)
    a_col = bake(mat, col)
    a_pack = bake(mat, pack.outputs[0])
    if overlay:
        apack = nt.nodes.new("ShaderNodeCombineColor")
        b.put(apack.inputs[0], alpha)
        a_alpha = bake(mat, apack.outputs[0])[..., 0]
    colour = to_srgb(a_col[..., :3])
    rgh = np.clip(a_pack[..., 0], .02, 1)
    met = np.clip(a_pack[..., 1], 0, 1)
    nrm = normal_from_height(a_pack[..., 2], T)
    base = os.path.join(OUT, "FZ_" + stem)
    save_png(base + "_Color.png", np.concatenate([colour, np.clip(a_alpha, 0, 1)[..., None]], -1) if overlay else colour)
    save_png(base + "_Roughness.png", np.repeat(rgh[..., None], 3, -1))
    save_png(base + "_Metalness.png", np.repeat(met[..., None], 3, -1))
    save_png(base + "_Normal.png", nrm)
    seam = float(np.abs(colour[0] - colour[-1]).mean() + np.abs(colour[:, 0] - colour[:, -1]).mean()) / 2
    inner = float(np.abs(colour[1:] - colour[:-1]).mean())
    info[stem] = dict(tile_m=T, overlay=overlay, rough=round(float(rgh.mean()), 3), metal=round(float(met.mean()), 3),
                      alpha=round(float(a_alpha.mean()), 3) if overlay else 1.0, seam=round(seam, 4), inner=round(inner, 4))
    print("HORNEADO", stem, info[stem], flush=True)
    # muestrario: color (sobre gris medio si es overlay) · normal · rugosidad
    shown = colour
    if overlay:
        a = np.clip(a_alpha, 0, 1)[..., None]
        shown = colour * a + .55 * (1 - a)
    rows.append(np.concatenate([shown[::4, ::4], nrm[::4, ::4], np.repeat(rgh[::4, ::4, None], 3, -1)], axis=1))

if rows:
    sheet = np.concatenate(rows[::-1], axis=0)
    hgt, wid = sheet.shape[:2]
    img = bpy.data.images.new("muestrario", wid, hgt, alpha=False)
    img.colorspace_settings.name = "Non-Color"
    px = np.ones((hgt, wid, 4), dtype=np.float32)
    px[..., :3] = sheet
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw = os.path.join(OUT, "_muestrario.png")
    img.file_format = "PNG"
    img.save()
tj = os.path.join(OUT, "texturas.json")
old = json.load(open(tj, encoding="utf-8")) if os.path.exists(tj) else {}
old.update(info)
json.dump(old, open(tj, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("TEXTURAS_OK", len(info), "->", OUT)
