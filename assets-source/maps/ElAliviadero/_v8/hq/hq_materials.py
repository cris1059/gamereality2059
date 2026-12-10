# El Aliviadero HQ: seamless PBR texture library, baked for Roblox SurfaceAppearance.
#   blender -b --factory-startup --python hq_materials.py -- <out_dir> [material ...]
# Every map is 1024 x 1024 (the Roblox maximum) and tiles seamlessly: noise is sampled on a 4D torus
# built from the UV square, and every regular pattern has an integer count per tile.
# Writes <out_dir>/AL_<Material>_{Color,Normal,Roughness,Metalness}.png (OpenGL normal, +Y up, like
# Roblox and Blender) and <out_dir>/_muestrario.png (contact sheet). tiles.json lists metres per tile.
import bpy, sys, os, math, json
import numpy as np

RES = 1024
TAU = math.tau
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0] if argv else os.path.join(os.path.dirname(__file__), "textures"))
ONLY = set(argv[1:])
os.makedirs(OUT, exist_ok=True)


def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(v / 12.92 if v < .04045 else ((v + .055) / 1.055) ** 2.4 for v in c) + (1.0,)


class B:
    """Small node-graph DSL. Distances are metres; one tile measures T metres."""

    def __init__(s, nt, T):
        s.nt, s.T = nt, T
        tc = s.n("ShaderNodeTexCoord")
        sep = s.n("ShaderNodeSeparateXYZ")
        s.l(tc.outputs["UV"], sep.inputs[0])
        s.u, s.v = sep.outputs[0], sep.outputs[1]
        s.x, s.y = s.mul(s.u, T), s.mul(s.v, T)          # metres inside the tile
        au, av = s.mul(s.u, TAU), s.mul(s.v, TAU)
        s.cu, s.su = s.m("COSINE", au), s.m("SINE", au)
        s.cv, s.sv = s.m("COSINE", av), s.m("SINE", av)

    def n(s, t):
        return s.nt.nodes.new(t)

    def l(s, a, b):
        s.nt.links.new(a, b)

    def put(s, inp, x):
        if isinstance(x, (int, float)):
            inp.default_value = x
        elif isinstance(x, tuple):
            inp.default_value = x
        else:
            s.l(x, inp)

    def m(s, op, a, b=0.0, c=0.0, clamp=False):
        n = s.n("ShaderNodeMath")
        n.operation = op
        n.use_clamp = clamp
        s.put(n.inputs[0], a)
        s.put(n.inputs[1], b)
        s.put(n.inputs[2], c)
        return n.outputs[0]

    def add(s, a, b): return s.m("ADD", a, b)
    def sub(s, a, b): return s.m("SUBTRACT", a, b)
    def mul(s, a, b): return s.m("MULTIPLY", a, b)
    def mad(s, a, b, c): return s.m("MULTIPLY_ADD", a, b, c)      # a*b+c
    def mx(s, a, b): return s.m("MAXIMUM", a, b)
    def mn(s, a, b): return s.m("MINIMUM", a, b)
    def clamp01(s, a): return s.m("ADD", a, 0.0, clamp=True)
    def inv(s, a): return s.sub(1.0, a)

    def smooth(s, x, a, b):
        """0 below a, 1 above b (smoothstep)."""
        n = s.n("ShaderNodeMapRange")
        n.interpolation_type = "SMOOTHSTEP"
        s.put(n.inputs[0], x)
        n.inputs[1].default_value, n.inputs[2].default_value = a, b
        n.inputs[3].default_value, n.inputs[4].default_value = 0.0, 1.0
        return n.outputs[0]

    def linedist(s, coord, period, offset=0.0):
        """Distance (m) from coord to the nearest line of a family with this period."""
        f = s.m("FRACT", s.add(s.mul(s.add(coord, offset), 1.0 / period), .5))
        return s.mul(s.m("ABSOLUTE", s.sub(f, .5)), period)

    def groove(s, coord, period, half, soft, offset=0.0):
        d = s.linedist(coord, period, offset)
        return s.inv(s.smooth(d, half, half + soft))

    def torus(s, ku=1.0, kv=1.0, seed=0):
        ru, rv = s.T / TAU * ku, s.T / TAU * kv
        c = s.n("ShaderNodeCombineXYZ")
        s.put(c.inputs[0], s.add(s.mul(s.cu, ru), seed * 7.31))
        s.put(c.inputs[1], s.add(s.mul(s.su, ru), seed * 3.17))
        s.put(c.inputs[2], s.add(s.mul(s.cv, rv), seed * 5.53))
        return c.outputs[0], s.add(s.mul(s.sv, rv), seed * 1.91)

    def noise(s, scale, detail=4.0, rough=.5, ku=1.0, kv=1.0, seed=0, distortion=0.0):
        """Fac, mean ~0.5. scale = features per metre."""
        vec, w = s.torus(ku, kv, seed)
        n = s.n("ShaderNodeTexNoise")
        n.noise_dimensions = "4D"
        s.l(vec, n.inputs["Vector"])
        s.l(w, n.inputs["W"])
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Fac"]

    def vor(s, scale, feature="F1", seed=0, rand=1.0, out="Distance"):
        vec, w = s.torus(1, 1, seed)
        n = s.n("ShaderNodeTexVoronoi")
        n.voronoi_dimensions = "4D"
        n.feature = feature
        s.l(vec, n.inputs["Vector"])
        s.l(w, n.inputs["W"])
        n.inputs["Scale"].default_value = scale
        n.inputs["Randomness"].default_value = rand
        return n.outputs[out]

    def white(s, w):
        n = s.n("ShaderNodeTexWhiteNoise")
        n.noise_dimensions = "1D"
        s.put(n.inputs["W"], w)
        return n.outputs["Value"]

    def _mix(s, blend, fac, a, b):
        n = s.n("ShaderNodeMix")
        n.data_type = "RGBA"
        n.blend_type = blend
        n.clamp_factor = True
        for sock in n.inputs:
            if sock.identifier == "Factor_Float":
                s.put(sock, fac)
            elif sock.identifier == "A_Color":
                s.put(sock, a)
            elif sock.identifier == "B_Color":
                s.put(sock, b)
        return next(o for o in n.outputs if o.identifier == "Result_Color")

    def mixc(s, fac, a, b): return s._mix("MIX", fac, a, b)
    def mulc(s, col, k): return s._mix("MULTIPLY", 1.0, col, k)


def nc(b, x):
    return b.sub(x, .5)


# ---------------------------------------------------------------- material recipes
# Each returns (color RGBA, roughness, metalness, height in metres).

def concrete_board(b):                  # hormigón: board-formed retaining walls
    big, mid, fine = b.noise(.45, 3, seed=1), b.noise(2.6, 6, .55, seed=2), b.noise(28, 2, seed=3)
    board = b.groove(b.y, .25, .0025, .004)
    seam = b.mx(b.groove(b.x, 2.0, .004, .004), b.groove(b.y, 2.0, .004, .004))
    hx, hy = b.sub(b.m("FRACT", b.x), .5), b.sub(b.m("FRACT", b.add(b.y, .5)), .5)
    r = b.m("SQRT", b.add(b.mul(hx, hx), b.mul(hy, hy)))
    hole = b.inv(b.smooth(r, .013, .02))
    board_id = b.m("FLOOR", b.mul(b.y, 4.0))
    board_tone = nc(b, b.white(board_id))
    streak = b.smooth(b.noise(1.4, 5, .6, ku=1, kv=.09, seed=4), .55, .72)
    pores = b.inv(b.smooth(b.vor(70, seed=5), .0, .16))
    bright = b.add(1.0, b.add(b.mul(nc(b, big), .95), b.add(b.mul(nc(b, mid), .6), b.add(b.mul(nc(b, fine), .22), b.mul(board_tone, .07)))))
    dark = b.inv(b.add(b.mul(streak, .2), b.add(b.mul(hole, .45), b.add(b.mul(seam, .18), b.mul(pores, .12)))))
    col = b.mulc(b.mulc(lin("777B87"), bright), dark)
    col = b.mixc(b.mul(streak, .6), col, lin("57524F"))
    rough = b.add(.87, b.add(b.mul(nc(b, mid), .12), b.mul(streak, -.08)))
    h = b.add(b.mul(board, -.0025), b.add(b.mul(seam, -.008), b.add(b.mul(hole, -.012),
          b.add(b.mul(nc(b, mid), .003), b.add(b.mul(nc(b, fine), .0008), b.mul(pores, -.0012))))))
    return col, rough, 0.0, h


def concrete_block(b):                  # basamento: precast plinths and enclosure
    row = b.m("FLOOR", b.y)
    xs = b.add(b.x, b.mul(b.m("FLOORED_MODULO", row, 2.0), 1.0))
    seam = b.mx(b.groove(xs, 2.0, .005, .004), b.groove(b.y, 1.0, .005, .004))
    block = b.add(b.m("FLOORED_MODULO", b.m("FLOOR", b.mul(xs, .5)), 2.0), b.mul(row, 2.0))
    tone = nc(b, b.white(block))
    big, mid, fine = b.noise(.6, 3, seed=11), b.noise(3.2, 6, .6, seed=12), b.noise(34, 2, seed=13)
    grime = b.smooth(b.noise(.9, 6, .65, seed=14), .52, .7)
    pits = b.inv(b.smooth(b.vor(45, seed=15), .0, .18))
    bright = b.add(1.0, b.add(b.mul(nc(b, big), .5), b.add(b.mul(nc(b, mid), .35), b.add(b.mul(nc(b, fine), .25), b.mul(tone, .1)))))
    col = b.mulc(lin("505966"), bright)
    col = b.mixc(b.mul(grime, .55), col, lin("353A40"))
    col = b.mulc(col, b.inv(b.add(b.mul(seam, .3), b.mul(pits, .15))))
    rough = b.add(.9, b.add(b.mul(nc(b, mid), .1), b.mul(grime, -.06)))
    h = b.add(b.mul(seam, -.01), b.add(b.mul(nc(b, mid), .004), b.add(b.mul(nc(b, fine), .001), b.mul(pits, -.0018))))
    return col, rough, 0.0, h


def stone_cap(b):                       # mineral: light cast-stone copings and marks
    agg = b.vor(22, seed=21, out="Color")
    aggd = b.vor(22, seed=21)
    mid, fine = b.noise(2.2, 5, seed=22), b.noise(40, 2, seed=23)
    chip = b.smooth(b.noise(5, 8, .7, seed=24), .68, .72)
    bright = b.add(1.0, b.add(b.mul(nc(b, b.m("ADD", agg, 0.0)), .16), b.add(b.mul(nc(b, mid), .25), b.mul(nc(b, fine), .15))))
    col = b.mulc(lin("AAA49F"), bright)
    col = b.mixc(b.mul(chip, .6), col, lin("8A857F"))
    rough = b.add(.8, b.add(b.mul(nc(b, mid), .08), b.mul(chip, .06)))
    h = b.add(b.mul(b.smooth(aggd, .25, .0), .0006), b.add(b.mul(chip, -.002), b.mul(nc(b, mid), .0015)))
    return col, rough, 0.0, h


def dried_silt(b):                      # limo: cracked bed of the dry channel
    d1 = b.vor(.9, "DISTANCE_TO_EDGE", seed=31, rand=.9)
    d2 = b.vor(3.4, "DISTANCE_TO_EDGE", seed=32, rand=1.0)
    plate = nc(b, b.m("ADD", b.vor(.9, seed=31, rand=.9, out="Color"), 0.0))
    crack1 = b.inv(b.smooth(d1, .012, .035))
    crack2 = b.mul(b.inv(b.smooth(d2, .01, .03)), .55)
    curl = b.inv(b.smooth(d1, .02, .2))
    crack = b.mx(crack1, crack2)
    damp = b.smooth(b.noise(.35, 4, seed=33), .5, .68)
    mid, fine = b.noise(4, 6, seed=34), b.noise(36, 2, seed=35)
    bright = b.add(1.0, b.add(b.mul(plate, .18), b.add(b.mul(curl, .1), b.add(b.mul(nc(b, mid), .25), b.mul(nc(b, fine), .18)))))
    col = b.mulc(lin("686370"), bright)
    col = b.mixc(b.mul(damp, .5), col, lin("4B4752"))
    col = b.mulc(col, b.inv(b.mul(crack, .6)))
    rough = b.add(.94, b.add(b.mul(damp, -.22), b.mul(nc(b, fine), .05)))
    h = b.add(b.mul(crack1, -.02), b.add(b.mul(crack2, -.008), b.add(b.mul(curl, .005), b.mul(nc(b, mid), .003))))
    return col, rough, 0.0, h


def slab_floor(b):                      # vial: service-yard concrete slabs
    joint = b.mx(b.groove(b.x, 4.0, .006, .003), b.groove(b.y, 4.0, .006, .003))
    cut = b.mul(b.mx(b.groove(b.x, 4.0, .0018, .002, 2.0), b.groove(b.y, 4.0, .0018, .002, 2.0)), .7)
    near = b.inv(b.smooth(b.mn(b.linedist(b.x, 4.0), b.linedist(b.y, 4.0)), .0, .25))
    agg = b.vor(26, seed=41, out="Color")
    big, mid, fine = b.noise(.4, 3, seed=42), b.noise(2.8, 6, .6, seed=43), b.noise(40, 2, seed=44)
    oil = b.smooth(b.noise(.55, 5, .62, seed=45), .6, .72)
    scuff = b.smooth(b.noise(1.2, 3, .5, ku=.15, kv=1.0, seed=46), .6, .75)
    bright = b.add(1.0, b.add(b.mul(nc(b, big), .45), b.add(b.mul(nc(b, mid), .3), b.add(b.mul(nc(b, fine), .2), b.mul(nc(b, b.m("ADD", agg, 0.0)), .12)))))
    col = b.mulc(lin("4B5360"), bright)
    col = b.mixc(b.mul(oil, .7), col, lin("26282C"))
    col = b.mixc(b.mul(scuff, .25), col, lin("3A3D42"))
    col = b.mulc(col, b.inv(b.add(b.mul(joint, .55), b.add(b.mul(cut, .3), b.mul(near, .08)))))
    rough = b.add(.83, b.add(b.mul(oil, -.3), b.add(b.mul(nc(b, mid), .1), b.mul(joint, .08))))
    h = b.add(b.mul(joint, -.01), b.add(b.mul(cut, -.004), b.add(b.mul(nc(b, mid), .003), b.mul(nc(b, fine), .0008))))
    return col, rough, 0.0, h


def painted_steel(b, paint, metal_paint, rough_paint, chip_lo=.665):   # acero / petróleo base
    chip = b.smooth(b.noise(3.2, 9, .68, seed=51), chip_lo, chip_lo + .03)
    chip_edge = b.sub(b.smooth(b.noise(3.2, 9, .68, seed=51), chip_lo - .025, chip_lo), chip)
    scr_u = b.inv(b.smooth(b.m("ABSOLUTE", nc(b, b.noise(16, 2, .4, ku=.3, kv=1.0, seed=52))), .0012, .004))
    scr_v = b.inv(b.smooth(b.m("ABSOLUTE", nc(b, b.noise(16, 2, .4, ku=1.0, kv=.3, seed=53))), .0012, .004))
    scratch = b.mul(b.mul(b.mx(scr_u, scr_v), b.smooth(b.noise(2.2, 3, seed=54), .58, .68)), .7)
    grime = b.smooth(b.noise(.8, 6, .6, seed=55), .5, .72)
    mid = b.noise(4, 5, seed=56)
    col = b.mulc(lin(paint), b.add(1.0, b.mul(nc(b, mid), .2)))
    col = b.mixc(b.mul(grime, .32), col, lin("2A2E33"))
    col = b.mixc(b.mx(chip, b.mul(scratch, .8)), col, lin("8C9094"))
    metal = b.add(metal_paint, b.mul(b.mx(chip, scratch), 1.0 - metal_paint))
    rough = b.add(rough_paint, b.add(b.mul(grime, .12), b.add(b.mul(b.mx(chip, scratch), -.18), b.mul(nc(b, mid), .06))))
    h = b.add(b.mul(chip, -.0007), b.add(b.mul(chip_edge, .0003), b.mul(scratch, -.0003)))
    return col, rough, metal, h


def steel(b):                           # acero: dark structural steel
    return painted_steel(b, "34414C", .55, .55)


def teal_panels(b):                     # petróleo: painted cladding with bolted seams
    col, rough, metal, h = painted_steel(b, "476A71", .35, .6, .675)
    seam = b.mx(b.groove(b.x, 1.0, .003, .002), b.groove(b.y, 2.0, .003, .002))
    dx = b.sub(b.m("ABSOLUTE", b.sub(b.m("FRACT", b.add(b.x, .5)), .5)), .035)
    dy = b.mul(b.sub(b.m("FRACT", b.add(b.mul(b.y, 4.0), .5)), .5), .25)
    r = b.m("SQRT", b.add(b.mul(dx, dx), b.mul(dy, dy)))
    bolt = b.m("SQRT", b.clamp01(b.sub(1.0, b.mul(b.mul(r, r), 1 / .008 ** 2))))
    col = b.mulc(col, b.inv(b.mul(seam, .45)))
    col = b.mixc(b.mul(b.smooth(bolt, .0, .2), .5), col, lin("5C6E70"))
    h = b.add(h, b.add(b.mul(seam, -.004), b.mul(bolt, .003)))
    return col, rough, metal, h


def galvanised(b):                      # galva: spangled galvanised steel
    cell = nc(b, b.m("ADD", b.vor(16, seed=61, out="Color"), 0.0))
    whit = b.smooth(b.noise(1.6, 7, .65, seed=62), .63, .72)
    mid, fine = b.noise(5, 4, seed=63), b.noise(60, 2, seed=64)
    col = b.mulc(lin("849499"), b.add(1.0, b.add(b.mul(cell, .16), b.mul(nc(b, mid), .14))))
    col = b.mixc(b.mul(whit, .7), col, lin("B4BBB8"))
    metal = b.sub(.88, b.mul(whit, .6))
    rough = b.add(.48, b.add(b.mul(cell, .12), b.add(b.mul(whit, .32), b.mul(nc(b, fine), .06))))
    h = b.add(b.mul(cell, .0002), b.mul(whit, .0004))
    return col, rough, metal, h


def corrugated(b):                      # chapa: corrugated sheet, ribs along U
    rib = b.m("SINE", b.mul(b.u, TAU * 26))
    streak = b.smooth(b.noise(1.5, 5, .6, ku=1.0, kv=.08, seed=71), .5, .72)
    rust = b.smooth(b.noise(2.5, 8, .68, seed=72), .66, .72)
    mid = b.noise(3, 5, seed=73)
    col = b.mulc(lin("626E75"), b.add(1.0, b.add(b.mul(nc(b, mid), .2), b.mul(rib, .05))))
    col = b.mixc(b.mul(streak, .5), col, lin("3F4548"))
    col = b.mixc(b.mul(rust, .85), col, lin("7A4A3A"))
    metal = b.sub(.5, b.mul(rust, .35))
    rough = b.add(.66, b.add(b.mul(streak, .14), b.add(b.mul(rust, .2), b.mul(nc(b, mid), .06))))
    h = b.add(b.mul(rib, .011), b.mul(rust, .0004))
    return col, rough, metal, h


def rust(b):                            # óxido: weathered rusty steel
    n1 = b.noise(2.0, 10, .7, seed=81)
    n2 = b.noise(1.2, 8, .65, seed=82)
    pit = b.inv(b.smooth(b.vor(55, seed=83), .0, .2))
    deep = b.smooth(n1, .52, .62)
    paint = b.smooth(n2, .62, .66)
    fine = b.noise(30, 3, seed=84)
    col = b.mulc(lin("915D50"), b.add(1.0, b.add(b.mul(nc(b, fine), .35), b.mul(nc(b, n1), .4))))
    col = b.mixc(b.mul(deep, .75), col, lin("5B3328"))
    col = b.mixc(paint, col, lin("4E585C"))
    col = b.mulc(col, b.inv(b.mul(pit, .25)))
    metal = b.add(.12, b.mul(paint, .33))
    rough = b.add(.84, b.add(b.mul(deep, .08), b.add(b.mul(paint, -.25), b.mul(nc(b, fine), .06))))
    h = b.add(b.mul(paint, .0006), b.add(b.mul(pit, -.0012), b.add(b.mul(nc(b, n1), .0015), b.mul(nc(b, fine), .0006))))
    return col, rough, metal, h


def worn_paint(b, paint, under, rough_paint, thresh=.67, seed=90):   # ocre / marfil
    chip = b.smooth(b.noise(3.5, 9, .68, seed=seed), thresh, thresh + .025)
    brush = b.noise(6, 2, .4, ku=.05, kv=1.0, seed=seed + 1)
    grime = b.smooth(b.noise(.9, 5, .6, seed=seed + 2), .55, .72)
    mid = b.noise(4, 5, seed=seed + 3)
    col = b.mulc(lin(paint), b.add(1.0, b.add(b.mul(nc(b, brush), .06), b.mul(nc(b, mid), .14))))
    col = b.mixc(b.mul(grime, .4), col, lin("4A4642"))
    col = b.mixc(chip, col, lin(under))
    rough = b.add(rough_paint, b.add(b.mul(chip, .15), b.add(b.mul(grime, .1), b.mul(nc(b, mid), .05))))
    h = b.add(b.mul(chip, -.0008), b.mul(nc(b, brush), .0002))
    return col, rough, 0.0, h


def ochre(b): return worn_paint(b, "B88F66", "5E6266", .72, .665, 90)
def ivory(b): return worn_paint(b, "ECE1C5", "8B8B86", .47, .70, 95)


def glass(b):                           # vidrio: dusty dark glazing
    dust = b.smooth(b.noise(1.1, 6, .62, seed=101), .45, .75)
    drip = b.smooth(b.noise(2.0, 4, .55, ku=1.0, kv=.07, seed=102), .58, .72)
    col = b.mixc(b.mul(dust, .35), lin("263743"), lin("53606A"))
    col = b.mixc(b.mul(drip, .25), col, lin("3B4550"))
    rough = b.add(.12, b.add(b.mul(dust, .38), b.mul(drip, .12)))
    return col, rough, .3, b.mul(dust, .0001)


def deck_plate(b):                      # plataforma: diamond tread plate, 10 cm pitch
    gx, gy = b.mul(b.x, 10.0), b.mul(b.y, 10.0)
    fu, fv = b.sub(b.m("FRACT", gx), .5), b.sub(b.m("FRACT", gy), .5)
    par = b.m("FLOORED_MODULO", b.add(b.m("FLOOR", gx), b.m("FLOOR", gy)), 2.0)
    sg = b.sub(b.mul(par, 2.0), 1.0)
    a = b.mul(b.add(fu, b.mul(sg, fv)), .7071)
    c = b.mul(b.sub(fu, b.mul(sg, fv)), .7071)
    d = b.m("SQRT", b.add(b.mul(b.mul(a, a), 1 / .3 ** 2), b.mul(b.mul(c, c), 1 / .11 ** 2)))
    lug = b.inv(b.smooth(d, .7, 1.0))
    wear = b.smooth(b.noise(.7, 5, .6, seed=111), .45, .7)
    grime = b.smooth(b.noise(1.3, 6, .6, seed=112), .5, .7)
    mid = b.noise(5, 4, seed=113)
    col = b.mulc(lin("737782"), b.add(1.0, b.mul(nc(b, mid), .16)))
    col = b.mixc(b.mul(b.mul(b.inv(lug), grime), .3), col, lin("3B3E44"))
    col = b.mixc(b.mul(b.mul(lug, wear), .4), col, lin("A3A7AE"))
    metal = b.add(.72, b.mul(b.mul(lug, wear), .25))
    rough = b.add(.66, b.add(b.mul(b.mul(lug, wear), -.25), b.add(b.mul(grime, .12), b.mul(nc(b, mid), .05))))
    h = b.add(b.mul(lug, .0018), b.mul(nc(b, mid), .0003))
    return col, rough, metal, h


def valve_plate(b):                     # punto: one non-repeating plate for the capture point; UV = the disc
    c = b.T / 2
    dx, dy = b.sub(b.x, c), b.sub(b.y, c)
    r = b.m("SQRT", b.add(b.mul(dx, dx), b.mul(dy, dy)))
    th = b.m("ARCTAN2", dy, dx)
    lerp = lambda f, p, q: b.add(p, b.mul(f, b.sub(q, p)))

    def band(lo, hi, soft=.008):
        return b.mul(b.smooth(r, lo - soft, lo + soft), b.inv(b.smooth(r, hi - soft, hi + soft)))

    def dome(d, rad):
        return b.m("SQRT", b.clamp01(b.sub(1.0, b.mul(b.mul(d, d), 1 / rad ** 2))))

    rim = b.smooth(r, 7.95, 7.97)                       # dark band under the light ring
    plate = band(5.20, 7.85)                            # 24 bolted sector plates
    inner = b.inv(b.smooth(r, 5.03, 5.05))              # turned rotor face
    gap = band(5.05, 5.20)
    hazard = band(8.10, 8.55)
    a24 = b.mul(th, 24 / TAU)
    fa = b.m("FRACT", a24)
    arc24 = b.mul(r, TAU / 24)
    seam = b.mul(b.inv(b.smooth(b.mul(b.m("ABSOLUTE", b.sub(b.m("FRACT", b.add(a24, .5)), .5)), arc24), .009, .017)), plate)
    # bolts: two per plate edge at two radii, and 48 round the rim
    dta = b.mul(b.sub(b.m("ABSOLUTE", b.sub(fa, .5)), .40), arc24)
    drb = b.mn(b.m("ABSOLUTE", b.sub(r, 5.50)), b.m("ABSOLUTE", b.sub(r, 7.56)))
    rb = b.m("SQRT", b.add(b.mul(dta, dta), b.mul(drb, drb)))
    f48 = b.m("FRACT", b.mul(th, 48 / TAU))
    d48 = b.mul(b.sub(f48, .5), b.mul(r, TAU / 48))
    r48 = b.m("SQRT", b.add(b.mul(d48, d48), b.mul(b.sub(r, 9.02), b.sub(r, 9.02))))
    bolt = b.mx(b.mul(dome(rb, .06), plate), b.mul(dome(r48, .055), rim))
    boltm = b.smooth(bolt, .0, .15)
    near = b.mx(b.mul(b.inv(b.smooth(rb, .05, .2)), plate), b.mul(b.inv(b.smooth(r48, .05, .18)), rim))
    # hazard chevrons, painted index ticks and four cardinal bars
    stripe = b.smooth(b.m("ABSOLUTE", b.sub(b.m("FRACT", b.add(b.mul(th, 64 / TAU), b.mul(r, 1.4))), .5)), .24, .26)
    tick = b.mul(b.inv(b.smooth(b.mul(b.m("ABSOLUTE", b.sub(fa, .5)), arc24), .045, .06)), band(6.85, 7.40))
    f4 = b.mul(b.m("ABSOLUTE", b.sub(b.m("FRACT", b.add(b.mul(th, 4 / TAU), .5)), .5)), b.mul(r, TAU / 4))
    card = b.mul(b.inv(b.smooth(f4, .13, .15)), band(6.20, 7.40))
    marks = b.mx(tick, card)
    lathe = b.m("SINE", b.mul(r, TAU / .07))
    big, mid, fine = b.noise(.35, 4, seed=121), b.noise(2.2, 6, .6, seed=122), b.noise(30, 2, seed=123)
    wear = b.mul(b.smooth(b.noise(1.3, 12, .72, seed=124, distortion=.4), .58, .63), b.inv(inner))
    grime = b.smooth(b.noise(1.0, 10, .7, seed=125), .55, .66)
    chip = b.smooth(b.noise(4, 9, .7, seed=127), .63, .67)
    rust = b.mul(near, b.smooth(b.noise(3, 8, .7, seed=126), .42, .58))
    oil = b.mul(b.smooth(b.noise(1.4, 5, .6, seed=128), .55, .7), inner)

    col = b.mulc(lin("4F5964"), b.add(1.0, b.add(b.mul(nc(b, big), .5), b.add(b.mul(nc(b, mid), .3), b.mul(nc(b, fine), .18)))))
    col = b.mixc(rim, col, b.mulc(lin("353C44"), b.add(1.0, b.mul(nc(b, mid), .3))))
    col = b.mixc(inner, col, b.mulc(lin("737B84"), b.add(1.0, b.add(b.mul(lathe, .05), b.mul(nc(b, mid), .2)))))
    col = b.mixc(gap, col, lin("1A1D21"))
    col = b.mixc(b.mul(hazard, b.inv(chip)), col, b.mixc(stripe, lin("C9962E"), lin("1D2024")))
    col = b.mixc(b.mul(marks, b.inv(chip)), col, lin("D9D1B8"))
    col = b.mixc(b.mul(wear, .5), col, lin("8E959C"))
    col = b.mixc(b.mul(grime, .45), col, lin("2B2F34"))
    col = b.mixc(b.mul(oil, .5), col, lin("2E3238"))
    col = b.mixc(b.mul(rust, .75), col, lin("6E3E2C"))
    col = b.mixc(boltm, col, lin("7C838A"))
    col = b.mulc(col, b.inv(b.mul(seam, .6)))

    paint = b.mx(b.mul(hazard, b.inv(chip)), b.mul(marks, b.inv(chip)))
    metal = lerp(rim, .5, .62)
    metal = lerp(inner, metal, .9)
    metal = lerp(paint, metal, .05)
    metal = lerp(wear, metal, .95)
    metal = lerp(rust, metal, .12)
    metal = lerp(boltm, metal, .85)
    rough = b.add(.55, b.mul(nc(b, mid), .08))
    rough = lerp(inner, rough, b.add(.32, b.mul(lathe, .04)))
    rough = lerp(paint, rough, .62)
    rough = lerp(b.mul(wear, .8), rough, .34)
    rough = b.add(rough, b.mul(grime, .12))
    rough = lerp(rust, rough, .86)
    rough = lerp(oil, rough, .18)
    h = b.add(b.mul(seam, -.008), b.add(b.mul(gap, -.01), b.add(b.mul(bolt, .009),
          b.add(b.mul(b.mul(lathe, inner), .0004), b.add(b.mul(paint, .0003), b.mul(nc(b, fine), .0006))))))
    return col, rough, metal, h


# name in arena_layout -> (file stem, metres per tile, recipe)
LIBRARY = {
    "hormigón": ("Hormigon", 4.0, concrete_board),
    "basamento": ("Basamento", 4.0, concrete_block),
    "mineral": ("Mineral", 2.0, stone_cap),
    "limo": ("Limo", 6.0, dried_silt),
    "vial": ("Vial", 4.0, slab_floor),
    "acero": ("Acero", 2.0, steel),
    "galva": ("Galva", 1.0, galvanised),
    "chapa": ("Chapa", 2.0, corrugated),
    "óxido": ("Oxido", 2.0, rust),
    "ocre": ("Ocre", 2.0, ochre),
    "vidrio": ("Vidrio", 2.0, glass),
    "marfil": ("Marfil", 1.0, ivory),
    "plataforma": ("Plataforma", 2.0, deck_plate),
    "petróleo": ("Petroleo", 2.0, teal_panels),
    "punto": ("Valvula", 18.36, valve_plate),   # not a tile: the disc of the capture point (UV centred)
}

# ---------------------------------------------------------------- bake
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
try:
    sc.render.engine = "CYCLES"
except TypeError as e:
    raise SystemExit("Cycles missing: %s" % e)
sc.cycles.device = "CPU"
sc.cycles.use_denoising = False
sc.render.bake.margin = 0
bpy.ops.mesh.primitive_plane_add(size=1.0)
plane = bpy.context.active_object


def float_image(name):
    img = bpy.data.images.new(name, RES, RES, alpha=True, float_buffer=True)
    return img


def bake(mat, socket, img, samples):
    nt = mat.node_tree
    for n in [n for n in nt.nodes if n.type in ("EMISSION", "OUTPUT_MATERIAL", "TEX_IMAGE")]:
        nt.nodes.remove(n)
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(socket, em.inputs["Color"])
    em.inputs["Strength"].default_value = 1.0
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = img
    nt.nodes.active = tn
    sc.cycles.samples = samples
    bpy.ops.object.bake(type="EMIT", use_clear=True, margin=0)
    a = np.empty(RES * RES * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(RES, RES, 4)          # row 0 = v 0 (bottom)


def save_png(path, rgb):
    """rgb: (RES, RES, 3) in 0..1, stored as is (no colour transform)."""
    img = bpy.data.images.new("tmp_save", RES, RES, alpha=False)
    try:
        img.colorspace_settings.name = "Non-Color"
    except TypeError:
        img.colorspace_settings.is_data = True
    px = np.ones((RES, RES, 4), dtype=np.float32)
    px[..., :3] = np.clip(rgb, 0, 1)
    img.pixels.foreach_set(px.ravel())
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


tiles, sheet_rows, stats = {}, [], {}
for key, (stem, T, recipe) in LIBRARY.items():
    if ONLY and stem not in ONLY:
        continue
    mat = bpy.data.materials.new("bake_" + stem)
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    b = B(nt, T)
    col, rough, metal, h = recipe(b)
    pack = nt.nodes.new("ShaderNodeCombineColor")
    b.put(pack.inputs[0], rough)
    b.put(pack.inputs[1], metal)
    b.put(pack.inputs[2], h)
    plane.data.materials.clear()
    plane.data.materials.append(mat)
    img_c, img_p = float_image("c_" + stem), float_image("p_" + stem)
    a_col = bake(mat, col, img_c, 12)
    # re-create the pack link: bake() removed only emission/output/image nodes, pack survives
    a_pack = bake(mat, pack.outputs[0], img_p, 12)
    colour = to_srgb(a_col[..., :3])
    rgh = np.clip(a_pack[..., 0], .02, 1)
    met = np.clip(a_pack[..., 1], 0, 1)
    hei = a_pack[..., 2]
    nrm = normal_from_height(hei, T)
    base = os.path.join(OUT, "AL_" + stem)
    save_png(base + "_Color.png", colour)
    save_png(base + "_Roughness.png", np.repeat(rgh[..., None], 3, -1))
    save_png(base + "_Metalness.png", np.repeat(met[..., None], 3, -1))
    save_png(base + "_Normal.png", nrm)
    tiles[key] = {"stem": stem, "tile_m": T}
    # seam check: wrap-around difference vs. interior difference
    seam = float(np.abs(colour[0] - colour[-1]).mean() + np.abs(colour[:, 0] - colour[:, -1]).mean()) / 2
    inner = float(np.abs(colour[1:] - colour[:-1]).mean())
    stats[stem] = dict(rough=round(float(rgh.mean()), 3), metal=round(float(met.mean()), 3),
                       h_mm=(round(float(hei.min()) * 1000, 2), round(float(hei.max()) * 1000, 2)),
                       seam=round(seam, 4), inner=round(inner, 4))
    print("BAKED", stem, stats[stem], flush=True)
    small = colour[::4, ::4]
    nsmall = nrm[::4, ::4]
    rsmall = np.repeat(rgh[::4, ::4, None], 3, -1)
    sheet_rows.append(np.concatenate([small, nsmall, rsmall], axis=1))
    bpy.data.images.remove(img_c)
    bpy.data.images.remove(img_p)

if sheet_rows:
    # contact sheet: one row per material (colour | normal | roughness), 256 px tiles, top row first
    rows = sheet_rows[::-1]
    sheet = np.concatenate(rows, axis=0)
    hgt, wid = sheet.shape[:2]
    img = bpy.data.images.new("sheet", wid, hgt, alpha=False)
    img.colorspace_settings.name = "Non-Color"
    px = np.ones((hgt, wid, 4), dtype=np.float32)
    px[..., :3] = sheet
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw = os.path.join(OUT, "_muestrario.png")
    img.file_format = "PNG"
    img.save()
old = {}
tj = os.path.join(OUT, "tiles.json")
if os.path.exists(tj):
    old = json.load(open(tj, encoding="utf-8"))
old.update(tiles)
json.dump(old, open(tj, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump(stats, open(os.path.join(OUT, "_stats_%s.json" % ("_".join(sorted(ONLY)) or "all")), "w"), indent=1)
print("TEXTURES_OK", len(tiles), "materials ->", OUT)
