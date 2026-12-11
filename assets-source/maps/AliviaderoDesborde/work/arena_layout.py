"""El Aliviadero · DESBORDE (demo 2026-12-10). Shared metric scene description for Blender and Roblox.
Helpers and props are El Aliviadero's (ElAliviadero/work/arena_layout.py); the map below is new: compact,
dense, built around the double jump (ArenaRulesConfig) and with a deadly spillway (HAZARDS)."""
import math
import os
import sys
from collections import defaultdict
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "scripts"))
import mapgeo as G  # perfiles (lathe, prism, molding) y comprobación de flotantes, comunes a los mapas

LENGTH, WIDTH, RADIUS = 128, 84, 9
STUD = 1 / .28
SPEED = 22
GROUPS = ["01 · Obra civil", "02 · Patio", "03 · Galería de compuertas", "04 · Rebosadero", "05 · Spawns",
          "07 · Control central"]
KEYS = ("ObraCivil", "Patio", "Galeria", "Rebosadero", "Spawns", "PuntoCentral")
CODES = ("OC", "PA", "GA", "RB", "SP", "PC")
CIV,COURT,HIGH,LOW,SPW,POINT=GROUPS
WEST=EAST=SPW
# sRGB, metallic, roughness, emission, Roblox material.
MATS={
    "hormigón":("777B87",.03,.87,0,816),"basamento":("505966",.08,.90,0,816),
    "mineral":("AAA49F",.03,.80,0,816),"limo":("686370",.03,.94,0,816),
    "vial":("4B5360",.08,.83,0,816),"acero":("34414C",.62,.57,0,1088),
    "galva":("849499",.67,.50,0,1088),"chapa":("626E75",.44,.69,0,1088),
    "óxido":("915D50",.44,.76,0,1088),"ocre":("B88F66",.25,.75,0,272),
    "vidrio":("263743",.43,.31,0,272),"marfil":("ECE1C5",.11,.49,0,272),
    "cian":("56DED8",.13,.36,2.0,288),"ámbar":("FFAC62",.16,.39,2.0,288),
    # team B = MatchConfig.Teams.B (MAGENTA TEAM), as in FROST//ZERO
    "magenta":("FF3CAA",.13,.36,2.0,288),
    "blanco":("FFF1C9",.1,.38,2.8,288),"violeta":("B39AC8",.10,.45,1.4,288),
    "plataforma":("737782",.35,.73,0,1056),"petróleo":("476A71",.4,.66,0,1088),
    "punto":("4F5964",.55,.55,0,1088),
    "lámpara":("E3C49B",.1,.4,1.1,288),
    "led":("A9C6D2",.1,.35,1.0,288),
}
PARTS=[]; SPAWNS=[]; LABELS=[]; PATHS={}; ANCHORS={}; LIGHTS=[]
# v5 (props clonados): las piezas de un prop se dibujan una vez, en el origen, en PROP_PARTS (no van al .rbxlx);
# cada aparición es una colocación en PROPS. hq_build.py las exporta en AL_Props.glb y Build() las clona.
PROP_GROUP="12 · Props"; PROP_PARTS=[]; PROPS={}; _SINK=[PARTS]
ID=((1.,0.,0.),(0.,1.,0.),(0.,0.,1.))
def add(a,b):return tuple(x+y for x,y in zip(a,b))
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def scale(a,s):return tuple(x*s for x in a)
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def length(v):return math.sqrt(dot(v,v))
def unit(v):return scale(v,1/length(v))
def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def yaw(a):return ((math.cos(a),math.sin(a),0),(-math.sin(a),math.cos(a),0),(0,0,1))
def part(group,asset,pos,dims,mat,*,kind="box",basis=ID,collide=True,detail=False,tag=""):
    assert all(d>0 for d in dims)
    p=dict(group=group,asset=asset,p=tuple(pos),d=tuple(dims),basis=basis,mat=mat,kind=kind,
           collide=collide,detail=detail,tag=tag)
    _SINK[0].append(p);return p
def meshpart(group,asset,vm,mat):
    """Pieza solo visual con malla propia (perfiles de mapgeo): verts/faces en metros. No va al .rbxlx."""
    verts,faces=vm
    p=dict(group=group,asset=asset,p=(0.,0.,0.),d=(1.,1.,1.),basis=ID,mat=mat,kind="mesh",collide=False,
           detail=True,tag="",verts=verts,faces=faces)
    _SINK[0].append(p);return p
def colonly(p):
    """La pieza sigue siendo colisión (en el .rbxlx y en los datos) pero ya no se dibuja: la dibuja un perfil o un prop."""
    p["tag"]="solo_colision";return p
def prop(kind,builder,x,y,z,yaw=0.):
    if kind not in PROPS:
        PROPS[kind]=dict(place=[])
        _SINK[0]=PROP_PARTS
        try:builder(kind)
        finally:_SINK[0]=PARTS
    PROPS[kind]["place"].append(dict(x=x,y=y,z=z,yaw=yaw))
def box(group,asset,pos,dims,mat,angle=0,**kw):
    return part(group,asset,pos,dims,mat,basis=yaw(angle),**kw)
def cyl(group,asset,pos,r,h,mat,**kw):
    return part(group,asset,pos,(2*r,2*r,h),mat,kind="cyl",**kw)
def spar(group,asset,a,b,w,d,mat,collide=False,detail=False):
    axis=unit(sub(b,a)); across=unit(cross((0,0,1) if abs(axis[2])<.95 else (0,1,0),axis))
    normal=cross(axis,across)
    return part(group,asset,scale(add(a,b),.5),(length(sub(b,a)),w,d),mat,basis=(axis,across,normal),collide=collide,detail=detail)
def pipe(group,asset,a,b,rad,mat,collide=False,detail=False):
    z=unit(sub(b,a));u=unit(cross((0,0,1) if abs(z[2])<.86 else (0,1,0),z));v=cross(z,u)
    return cyl(group,asset,scale(add(a,b),.5),rad,length(sub(b,a)),mat,basis=(u,v,z),collide=collide,detail=detail)
def deck(group,name,a,b,width,thick,mat):
    u=unit(sub(b,a));v=unit((-u[1],u[0],0));n=cross(u,v)
    return part(group,name,sub(scale(add(a,b),.5),scale(n,thick/2)),(length(sub(b,a)),width,thick),mat,
                basis=(u,v,n),tag="suelo")
def line(a,b,g,name,m,w=.11,z=.035):
    spar(g,name,(a[0],a[1],a[2]+z),(b[0],b[1],b[2]+z),w,.035,m)
def rail(g,name,a,b,*,solid=False,light=None):
    d=sub(b,a);total=length(d);n=max(1,math.ceil(total/3.8))
    if solid:
        spar(g,name,add(a,(0,0,.52)),add(b,(0,0,.52)),.42,1.04,"hormigón",True)
    else:
        for i in range(n+1):
            p=add(a,scale(d,i/n));box(g,name,add(p,(0,0,.55)),(.13,.13,1.1),"galva",collide=False)
        spar(g,name,add(a,(0,0,.52)),add(b,(0,0,.52)),.075,.09,"acero")
        spar(g,name,add(a,(0,0,1.04)),add(b,(0,0,1.04)),.15,.16,"galva")
        # Collision: one invisible slab from the deck to the top rail, so nobody slides or shoots
        # under it (ESTANDARES_MAPAS: railings collide). No mesh: the HQ rails are the look.
        spar(g,name,add(a,(0,0,.56)),add(b,(0,0,.56)),.15,1.12,"galva",True)["tag"]="solo_colision"
    if light:
        line(add(a,(0,0,1.04)),add(b,(0,0,1.04)),g,name,light,.085,.06)
def txt(g,asset,text,pos,normal,size,color="marfil",heading=False):
    LABELS.append(dict(group=g,asset=asset,text=text,pos=pos,normal=normal,size=size,color=color,heading=heading))


# ───────────── props clonados (v5): se dibujan en el origen, con el suelo en z = 0
def build_pila(kind):
    """Pila de la galería: zócalo, fuste achaflanado con zuncho, capitel escalonado, cabezal y placas de apoyo.
    La colisión sigue siendo la caja de 1.15 x 1.25 m (colonly); lo que sobresale a la altura de juego es < 6 cm."""
    g=PROP_GROUP
    def col(w,h,c,z0,z1,mat,cx=0):  # w a lo largo de y, h a lo largo de x (ver mapgeo.prism con eje vertical)
        meshpart(g,kind,G.prism(G.chamfer_profile(w,h,c),(cx,0,z0),(cx,0,z1)),mat)
    col(1.37,1.27,.06,0,.35,"basamento")
    col(1.25,1.15,.07,.35,4.5,"basamento")
    col(1.29,1.19,.07,.35,.47,"galva")
    col(1.29,1.19,.07,2.6,2.68,"galva")
    col(1.45,1.55,.07,4.5,4.62,"basamento")
    col(1.75,1.85,.09,4.62,4.76,"mineral")
    col(2.0,2.5,.06,4.76,5.28,"mineral")
    for x in (-.72,.72):
        col(.62,.52,.03,5.28,5.38,"acero",x)
    for x in (-.605,.605):
        for y in (-.38,.38):
            meshpart(g,kind,G.lathe([(0,0),(.028,0),(.028,.035),(.018,.05),(0,.05)],8,(x,y,.35)),"galva")
def build_poste(kind):
    """Poste de servicio: placa base con pernos, fuste cónico con collarín, caja de registro y cabezal achaflanado.
    La franja de equipo (neón) se queda en el sector, debajo del cabezal."""
    g=PROP_GROUP
    meshpart(g,kind,G.lathe([(0,0),(.24,0),(.24,.04),(.2,.06),(0,.06)],16),"galva")
    for k in range(4):
        a=math.pi/4+k*math.pi/2
        meshpart(g,kind,G.lathe([(0,0),(.024,0),(.024,.07),(.016,.085),(0,.085)],8,(.18*math.cos(a),.18*math.sin(a),.05)),"acero")
    meshpart(g,kind,G.lathe([(.15,.05),(.15,.55),(.135,.62),(.125,4.0),(.115,4.13),(0,4.13)],16),"galva")
    meshpart(g,kind,G.lathe([(.125,0),(.165,.02),(.165,.1),(.125,.12)],16,(0,0,2.55)),"acero")
    meshpart(g,kind,G.prism(G.chamfer_profile(.14,.28,.02),(0,-.105,1.1),(0,-.195,1.1),(0,0,1)),"acero")
    meshpart(g,kind,G.prism(G.chamfer_profile(.35,.21,.04),(-.65,0,4.22),(.65,0,4.22)),"acero")
    for x in (-.66,.66):
        meshpart(g,kind,G.prism(G.chamfer_profile(.3,.16,.03),(x-.01*(1 if x>0 else -1),0,4.22),(x+.02*(1 if x>0 else -1),0,4.22)),"galva")
def build_silo(kind):
    """Silo de compensación: losa, virola de chapa con costuras y anillos de refuerzo, techo cónico con boca de hombre
    y respiradero, escalera rasante y registro lateral (todo a menos de 6 cm de la colisión, un cilindro de r 2.36)."""
    g=PROP_GROUP; R=2.36
    meshpart(g,kind,G.lathe([(0,0),(2.44,0),(2.44,.07),(2.4,.1),(0,.1)],32),"hormigón")
    meshpart(g,kind,G.lathe([(R,.05),(R,7.3),(2.22,7.48),(1.7,7.78),(.62,7.98),(0,8.0)],32),"chapa")
    for z in (.48,1.9,3.4,4.9,6.35):
        meshpart(g,kind,G.lathe([(R-.01,0),(R+.055,.02),(R+.055,.13),(R-.01,.15)],32,(0,0,z)),"galva")
    for k in range(10):
        a=(k+.5)*math.tau/10
        if abs(math.atan2(math.sin(a+math.pi/2),math.cos(a+math.pi/2)))<.35:continue  # hueco de la escalera
        c,sn=math.cos(a),math.sin(a);r=R+.008
        meshpart(g,kind,G.prism([(-.03,-.008),(.03,-.008),(.03,.012),(-.03,.012)],(r*c,r*sn,.1),(r*c,r*sn,7.3),(c,sn,0)),"galva")
    for side in (-.22,.22):     # escalera en la cara sur (-y)
        meshpart(g,kind,G.prism([(-.02,-.02),(.02,-.02),(.02,.03),(-.02,.03)],(side,-R-.025,.3),(side,-R-.025,7.45),(0,-1,0)),"galva")
    for k in range(24):
        z=.55+k*.29
        meshpart(g,kind,G.prism([(-.012,-.012),(.012,-.012),(.012,.012),(-.012,.012)],(-.22,-R-.035,z),(.22,-R-.035,z),(0,0,1)),"acero")
    meshpart(g,kind,G.lathe([(0,0),(.34,0),(.34,.28),(.3,.32),(0,.32)],20,(0,0,7.9)),"galva")
    meshpart(g,kind,G.lathe([(.08,0),(.08,.5),(.2,.52),(.2,.58),(0,.66)],12,(1.15,0,7.6)),"acero")
    meshpart(g,kind,G.lathe([(0,0),(.36,0),(.36,.04),(.3,.07),(0,.07)],20,(0,-R+.03,1.05),(0,-1,0)),"acero")
    for k in range(10):
        a=k*math.tau/10
        meshpart(g,kind,G.lathe([(0,0),(.022,0),(.022,.03),(0,.04)],6,(.31*math.cos(a),-R-.035,1.05+.31*math.sin(a)),(0,-1,0)),"galva")


def floor_box(group,name,x0,x1,y0,y1,z,base,mat):
    return box(group,name,((x0+x1)/2,(y0+y1)/2,(z+base)/2),(x1-x0,y1-y0,z-base),mat,tag="suelo")


def segmented_ring(group,name,r,n,z,mat,w,h,fraction=1,tag=""):
    for j in range(n):
        a=(j+.5)*math.tau/n
        box(group,name,(r*math.cos(a),r*math.sin(a),z),(2*r*math.tan(math.pi/n)*fraction,w,h),
            mat,a+math.pi/2,collide=False,tag=tag)




def pump(g,name,x,y,z,angle=0,small=1,flip=1):
    """flip=-1 mirrors the pump along its own axis: with angle -θ it is the x -> -x twin of the one at θ."""
    c,s=math.cos(angle),math.sin(angle)
    def p(a,b,h):a*=flip;return (x+small*(a*c-b*s),y+small*(a*s+b*c),z+small*h)
    def b(label,a,d,h,ds,mat,coll=True,detail=False):
        box(g,name,p(a,d,h),scale(ds,small),mat,angle,collide=coll,detail=detail)
    b("pedestal",0,0,.24,(5.5,3.25,.48),"hormigón")
    colonly(pipe(g,name,p(-1.8,0,1.36),p(1.38,0,1.36),.91*small,"petróleo",True))
    colonly(pipe(g,name,p(1.2,0,1.36),p(2.07,0,1.36),1.01*small,"óxido",True))
    # v5: carcasa torneada (cabeza redondeada, motor con aletas y cubo), dentro de la colisión salvo < 5 cm
    o=p(-1.8,0,1.36);ax=unit(sub(p(2.07,0,1.36),o));k=small
    meshpart(g,name,G.lathe([(0,0),(.55*k,0),(.78*k,.09*k),(.88*k,.22*k),(.91*k,.4*k),(.91*k,3.0*k),(0,3.05*k)],32,o,ax),"petróleo")
    meshpart(g,name,G.lathe([(0,3.0*k),(1.01*k,3.0*k),(1.01*k,3.87*k),(.5*k,3.87*k),(.45*k,3.91*k),(0,3.91*k)],32,o,ax),"óxido")
    for j in range(5):
        d=(3.12+j*.14)*k
        meshpart(g,name,G.lathe([(1.0*k,d),(1.04*k,d+.01),(1.04*k,d+.05),(1.0*k,d+.06)],32,o,ax),"óxido")
    for a in (-1.65,-1.29,-.90,-.50,-.10,.30,.70,1.15):
        pipe(g,name,p(a,0,1.36),p(a+.09,0,1.36),.97*small,"galva",detail=True)
    b("tablero",-.25,.95,1.64,(1.24,.34,1.06),"acero",False)
    b("lámpara",-.25,1.14,1.75,(.74,.06,.12),"ámbar",False)


# The center sits on the zero plane. The glowing segments are flush decorations.
# Disc and plate share one purpose-made texture (hq/textures/AL_Valvula_*), mapped over the 18.36 m disc.
cyl(POINT,"Disco de regulación",(0,0,.012),9.18,.024,"punto",collide=False)
cyl(POINT,"Placa central",(0,0,.03),7.85,.04,"punto",collide=False)
segmented_ring(POINT,"Corona neutra",8.78,48,.065,"blanco",.36,.085,.91,"anillo")
segmented_ring(POINT,"Borde oscuro",7.99,48,.073,"galva",.13,.055,.98)
segmented_ring(POINT,"Círculo del rotor",4.95,36,.084,"acero",.22,.065)
cyl(POINT,"Eje de válvula",(0,0,.080),1.0,.11,"galva",collide=False)
for j in range(24):
    a=j*math.tau/24
    box(POINT,"Ranuras radiales",(3.1*math.cos(a),3.1*math.sin(a),.077),(3.3,.19,.055),"acero",a+.19,collide=False)
for j in range(8):
    a=j*math.tau/8
    box(POINT,"Marcas exteriores",(10.05*math.cos(a),10.05*math.sin(a),.018),(.98,.24,.032),"marfil",a,collide=False)
for yy in (-11.8,11.8):
    box(COURT,"Protector de válvula",(0,yy,.58),(6.7,1.18,1.16),"hormigón")
    for xx in (-2,0,2):
        box(COURT,"Protector de válvula",(xx,yy,1.18),(1.3,.6,.10),"ocre",collide=False)


def wallpack(g,name,x,y,z,n):
    """Small bulkhead lamp on a wall at (x, y) facing the horizontal unit normal n, plus its light."""
    a=math.atan2(n[1],n[0]);c=(x+n[0]*.12,y+n[1]*.12,z)
    box(g,name,c,(.24,.46,.30),"acero",a,collide=False)
    box(g,name,(c[0]+n[0]*.02,c[1]+n[1]*.02,z-.165),(.17,.36,.03),"lámpara",a,collide=False)
    LIGHTS.append(dict(group=g,name=name,pos=(x+n[0]*.2,y+n[1]*.2,z-.2),dir=unit((n[0]*.45,n[1]*.45,-1)),
                       power=55,angle=120,range=8.5,color="FFD3A0"))


def led_trim(g,name,x,y,w,d,h):
    """Thin cool LED lines on a yard building (front faces -y): plinth band, front corners, under the canopy."""
    z=.80
    for yy,ww in ((y-d/2-.015,w+.06),(y+d/2+.015,w+.06)):
        box(g,name,(x,yy,z),(ww,.03,.035),"led",collide=False)
    for xx in (x-w/2-.015,x+w/2+.015):
        box(g,name,(xx,y,z),(.03,d,.035),"led",collide=False)
    for xx in (x-w/2+.12,x+w/2-.12):
        box(g,name,(xx,y-d/2-.015,(.9+h-.45)/2),(.035,.03,h-1.35),"led",collide=False)
    edge=y-d/2-.93
    box(g,name,(x,edge+.07,2.82),(w*.82,.04,.02),"led",collide=False)
    LIGHTS.append(dict(group=g,name=name,pos=(x,edge+.45,2.78),dir=(0,0,-1),power=30,angle=150,range=4.5,color="D6ECF5"))


def shed(g,name,x,y,w,d,h,skin,side=1):
    box(g,name,(x,y,h/2),(w,d,h),skin)
    colonly(box(g,name,(x,y,.36),(w+.32,d+.32,.72),"basamento"))
    # v5: zócalo con vierteaguas y cornisa con talón y goterón, a inglete; cubierta de chapa dentro de la cornisa
    meshpart(g,name,G.molding(G.rect_loop(x,y,w,d),[(-.15,0),(.16,0),(.16,.6),(.1,.72),(-.15,.72)],0),"basamento")
    meshpart(g,name,G.molding(G.rect_loop(x,y,w,d),[(-.2,0),(0,0),(.08,.04),(.14,.1),(.22,.13),(.22,.3),(-.2,.3)],h-.05),"galva")
    box(g,name,(x,y,h+.09),(w,d,.18),"chapa",collide=False)
    front=y-side*(d/2+.045)
    box(g,name,(x,front,2.28),(w*.77,.08,.92),"vidrio",collide=False)
    for j in range(6):
        box(g,name,(x+w*(j-2.5)*.128,front-side*.05,2.28),(.10,.12,1.07),"galva",collide=False,detail=True)
    box(g,name,(x,front-side*.42,2.9),(w*.86,.93,.13),"chapa",collide=False)
    for sg in (-1,1):
        box(g,name,(x+sg*w*.32,y,h+.42),(w*.17,d*.49,.55),"acero",collide=False)
        cyl(g,name,(x+sg*w*.32,y,h+.77),min(d*.16,w*.065),.22,"galva",collide=False)
    for k in range(3):
        box(g,name,(x+(k-1)*w*.31,y+d/2+.01,1.40),(.47,.15,2.80),"galva",collide=False,detail=True)




# ═════════════════════════════ EL ALIVIADERO · DESBORDE (demo) ═════════════════════════════
# 128 x 84 m (El Aliviadero: 192 x 120): spawns 57 m from the point (~8 s sprinting), the yard full of cover.
# Heights follow ArenaRulesConfig (JumpPower 50), measured in Play: one jump 2.04 m, the double jump 3.90 m.
#   <= 1.5 m   cover you hop over with one jump (separators, screens, valve protectors, parapets)
#   2.6-3.0 m  roofs and platforms you reach with the double jump (low sheds, containers, cabinets, the gate deck)
#   >= 4.6 m   out of reach from the ground (workshop, spawn walls 6.5, perimeter 9-10, gate house 10)
# South: the spillway (el rebosadero), a 14 m deep cut with water at the bottom. Falling in kills (HAZARDS ->
# Data.Hazards -> Match/HazardZones). It is crossed by two bridges per side and a line of dissipation blocks.
JUMP, DOUBLE_JUMP = 2.04, 3.90   # measured in Play (2026-12-10)
HX, HY = LENGTH / 2, WIDTH / 2          # 64, 42
WX, WY = HX - .8, HY - .8               # inner faces of the perimeter walls: x ±63.2, y ±41.2
CH0, CH1 = -37.0, -26.0                 # spillway channel (y)
BED = -14.0                             # its bed; water at -12.9
KILL_TOP = -2.0                         # a root below this, over the channel, is dead
HAZARDS = [dict(name="Rebosadero", center=(0, (CH0 + CH1) / 2, (KILL_TOP + BED - 1) / 2),
                size=(2 * HX, CH1 - CH0, KILL_TOP - BED + 1))]


def shed_dj(g, name, x, y, w, d, h, skin, side=1):
    """A yard building. Its roof, rooftop units and door canopy collide: with the double jump they are reachable."""
    n0 = len(PARTS)
    shed(g, name, x, y, w, d, h, skin, side)
    for p in PARTS[n0:]:
        if p['kind'] != 'mesh' and p['p'][2] >= 2.85:
            p['collide'] = True
    for o in ((-w / 2 + .9, 0), (w / 2 - .9, 0)) if w > 8 else ((0, 0),):
        wallpack(g, "Apliques de patio", x + o[0], y - side * d / 2, min(h - .65, 2.3), (0, -side, 0))
    led_trim(g, "LED de patio", x, y, w, d, h)


def container(g, name, x, y, along_y, skin):
    """Shipping container (6.1 x 2.44 x 2.6 m): top reachable with the double jump."""
    L, W, H = 6.1, 2.44, 2.6
    dims = (W, L, H) if along_y else (L, W, H)
    box(g, name, (x, y, H / 2), dims, skin)
    for k in range(9):          # corrugation ribs on the long faces (flush, visual)
        t = -L / 2 + .45 + k * (L - .9) / 8
        for sg in (-1, 1):
            if along_y:
                box(g, name, (x + sg * (W / 2 + .02), y + t, H / 2), (.04, .14, H - .3), "galva", collide=False, detail=True)
            else:
                box(g, name, (x + t, y + sg * (W / 2 + .02), H / 2), (.14, .04, H - .3), "galva", collide=False, detail=True)
    box(g, name, (x, y, H + .03), (dims[0] - .1, dims[1] - .1, .06), "chapa")    # roof sheet (collides: walkable)


def separator(g, name, x, y, w, d, h, angle):
    box(g, name, (x, y, h / 2), (w, d, h), "hormigón", angle)
    box(g, name, (x, y, h + .018), (w * .72, d * .61, .036), "ocre", angle, collide=False)


# ───────────── ground, perimeter and the spillway
floor_box(CIV, "Solera principal", -HX, HX, CH1, HY, 0, -15, "vial")
floor_box(LOW, "Coronación del dique", -HX, HX, -HY, CH0, 0, -15, "hormigón")
floor_box(LOW, "Lecho del rebosadero", -HX, HX, CH0, CH1, BED, BED - 1.5, "basamento")
# concrete facings over the two cut faces (the slabs' sides are asphalt): 30 cm, top flush with the floor
box(LOW, "Paramento del rebosadero", (0, CH1 - .15, (0 + BED) / 2), (2 * WX, .3, -BED), "hormigón")
box(LOW, "Paramento del rebosadero", (0, CH0 + .15, (0 + BED) / 2), (2 * WX, .3, -BED), "hormigón")
for s in (-1, 1):
    box(CIV, "Cerramiento lateral", (s * (HX - .4), 0, -3), (.8, 2 * HY, 24), "basamento")
box(CIV, "Cerramiento norte", (0, HY - .4, 4.5), (2 * HX, .8, 11), "basamento")
box(CIV, "Cerramiento sur", (0, -HY + .4, -4), (2 * HX, .8, 22), "basamento")
cap = [(-.5, 0), (.5, 0), (.5, .1), (.42, .2), (-.42, .2), (-.5, .1)]
for s in (-1, 1):
    meshpart(CIV, "Albardillas", G.prism(cap, (s * (HX - .4), -HY, 9), (s * (HX - .4), HY, 9)), "mineral")
meshpart(CIV, "Albardillas", G.prism(cap, (-HX, HY - .4, 10), (HX, HY - .4, 10)), "mineral")
meshpart(CIV, "Albardillas", G.prism(cap, (-HX, -HY + .4, 7), (HX, -HY + .4, 7)), "mineral")
# the water: a dark sheet over the bed, with the flow drawn in pale streaks and foam under every outfall
box(LOW, "Agua del rebosadero", (0, (CH0 + CH1) / 2, BED + 1.06), (2 * WX, CH1 - CH0 - .6, .08), "vidrio", collide=False)
for j in range(-7, 8):
    for yy, off in ((-34.5, 0), (-31.5, 2.5), (-28.5, 1.2)):
        x = j * 8.6 + off
        if abs(x) < 61:
            box(LOW, "Corriente", (x, yy, BED + 1.11), (3.4, .1, .02), "led", collide=False)
OUTFALLS = (-40, -22, -6, 6, 22, 40)
for x in OUTFALLS:     # outfalls on the yard's cut face: deep inside the kill volume, so nothing stands on them
    box(LOW, "Bocas de desagüe", (x, CH1 - .55, -4.2), (2.8, .5, 1.5), "acero")
    box(LOW, "Bocas de desagüe", (x, CH1 - .82, -4.2), (2.2, .06, .9), "petróleo", collide=False)
    box(LOW, "Lámina de desborde", (x, CH1 - .84, (-4.95 + BED + 1.1) / 2), (2.1, .04, -4.95 - BED - 1.1), "vidrio", collide=False)
    box(LOW, "Espuma", (x, CH1 - 1.6, BED + 1.12), (2.8, 1.6, .02), "blanco", collide=False)
# hazard edges: yellow lines on both rims, amber lamps on the cut faces under them
for y, face in ((CH1 + .15, CH1 - .32), (CH0 - .15, CH0 + .32)):
    line((-WX, y, 0), (WX, y, 0), LOW, "Borde de peligro", "ocre", .2, .02)
CROSSINGS = (48, 30, 14)     # bridge, dissipation blocks, bridge (x, mirrored)
for x in range(-60, 61, 6):
    if all(abs(abs(x) - c) > 3.6 for c in CROSSINGS):
        for y, n in ((CH1 - .3, -1), (CH0 + .3, 1)):
            box(LOW, "Balizas del rebosadero", (x, y + n * .03, -.45), (1.6, .06, .1), "ámbar", collide=False)

# yard rim: low solid parapets between the crossings (cover you vault with one jump)
for a, b in ((-44, -36), (-26, -19), (-7, 7), (19, 26), (36, 44)):
    rail(LOW, "Pretil del rebosadero", (a, CH1 + .21, 0), (b, CH1 + .21, 0), solid=True)
# dam crest cover: short concrete screens on the channel side; the walk is between them and the south wall
for x in (-56, -40, -22, -6, 6, 22, 40, 56):
    box(LOW, "Pantallas del dique", (x, CH0 - .3, .65), (3.0, .5, 1.3), "basamento")
    box(LOW, "Pantallas del dique", (x, CH0 - .3, 1.318), (2.2, .3, .036), "ocre", collide=False)

for s in (-1, 1):
    # service bridge at the spawn's south door and the gate bridge to the point: rails both sides
    for x, w, name in ((48, 4.0, "Pasarela de servicio"), (14, 5.0, "Puente de compuerta")):
        cx = s * x
        # the deck spans between the two facings (their tops are the rims): no coplanar overlap
        box(LOW, name, (cx, (CH0 + CH1) / 2, -.3), (w, CH1 - CH0 - .6, .6), "plataforma", tag="suelo")
        for dx in (-w / 2 + .5, w / 2 - .5):
            box(LOW, name, (cx + dx, (CH0 + CH1) / 2, -.95), (.4, CH1 - CH0 - .6, .7), "acero")     # girders under the deck
        for dx in (-w / 2 + .16, w / 2 - .16):
            rail(LOW, "Baranda de " + name.lower(), (cx + dx, CH0, 0), (cx + dx, CH1, 0))
        # pier in the middle of the channel, from the bed to the girders
        box(LOW, name, (cx, (CH0 + CH1) / 2, (BED - 1.3) / 2), (w - .6, 1.6, -BED - 1.3), "hormigón")
    # dissipation blocks: three 1.5 m posts with 1.4-1.85 m gaps (one jump each), flush with the rims
    for y in (-34.85, -31.5, -28.15):
        box(LOW, "Bloques de disipación", (s * 30, y, BED / 2), (1.5, 1.5, -BED), "hormigón", tag="suelo")
        box(LOW, "Bloques de disipación", (s * 30, y, -.3), (1.54, 1.54, .2), "ocre", collide=False)

# ───────────── the gate deck (north, +3 m): one double jump from the yard, ramps at the spawns and to the point
DECK = 3.0
floor_box(HIGH, "Plataforma de compuertas", -45, 45, 28, HY, DECK, -.5, "plataforma")
line((-45, 28.15, DECK), (45, 28.15, DECK), HIGH, "Borde de la plataforma", "ocre", .22, .02)
for x in (-40, -31, -22, -3, 3, 22, 31, 40):
    box(HIGH, "Rejillas de la plataforma", (x, 27.97, 1.5), (2.2, .06, 1.1), "chapa", collide=False)
box(HIGH, "Casa de compuertas", (0, (34 + WY) / 2, DECK + 3.5), (14, WY - 34, 7), "acero")
box(HIGH, "Casa de compuertas", (0, (33.8 + WY) / 2, DECK + 7.2), (14.6, WY - 33.8, .4), "mineral")
box(HIGH, "Casa de compuertas", (0, 33.96, DECK + 1.3), (3.2, .08, 2.6), "chapa", collide=False)
box(HIGH, "Casa de compuertas", (0, 33.96, DECK + 5.2), (11.5, .08, .9), "vidrio", collide=False)
txt(HIGH, "Casa de compuertas", "DESBORDE", (0, 33.912, DECK + 5.2), (0, -1, 0), .7, "marfil", heading=True)
for s in (-1, 1):
    box(HIGH, "Compuertas de cabecera", (s * 24, WY - .25, DECK + 3.3), (14, .5, 6.6), "acero")
    for n in range(7):
        box(HIGH, "Compuertas de cabecera", (s * 24, WY - .6, DECK + .6 + n * .95), (13.6, .2, .3), "chapa", collide=False)
    # cabinets on the front edge (top 5.8 m: a double jump from the deck), screens, a silo at the back
    box(HIGH, "Armarios de maniobra", (s * 30, 30.4, DECK + 1.3), (6, 2.4, 2.6), "petróleo")
    box(HIGH, "Armarios de maniobra", (s * 30, 30.4, DECK + 2.7), (6.3, 2.6, .2), "galva")
    for o in (-2, -1, 0, 1, 2):
        box(HIGH, "Persianas de armarios", (s * 30 + o * 1.1, 31.63, DECK + 1.35), (.9, .06, 1.7), "vidrio", collide=False)
    box(HIGH, "Pantallas de la plataforma", (s * 18, 31, DECK + .6), (4, .8, 1.2), "basamento")
    box(HIGH, "Pantallas de la plataforma", (s * 18, 31, DECK + 1.218), (3, .5, .036), "ocre", collide=False)
    colonly(cyl(HIGH, "Silo de compensación", (s * 36, 37, DECK + 3.65), 2.36, 7.3, "chapa"))
    prop("Silo", build_silo, s * 36, 37, DECK)
    # ramp from the spawn side (x 57 -> 45) and ramp down to the point (y 28 -> 19); both low ends run
    # 0.6 m on into the floor so the seam is flush
    deck(HIGH, "Subida a la plataforma", (s * 57.6, 36.5, -.15), (s * 45, 36.5, DECK), 6, .66, "plataforma")
    for yy in (33.66, 39.34):
        rail(HIGH, "Baranda de la subida", (s * 56.8, yy, .05), (s * 45, yy, DECK))
    deck(HIGH, "Rampa al punto", (s * 10, 28, DECK), (s * 10, 18.4, -.2), 5, .62, "plataforma")
    for dx in (-2.34, 2.34):
        rail(HIGH, "Baranda de la rampa", (s * 10 + dx, 19.2, .07), (s * 10 + dx, 28, DECK))

# ───────────── the yard: dense cover, three heights
for s in (-1, 1):
    side = "A" if s < 0 else "B"; skin = "petróleo" if s < 0 else "óxido"
    shed_dj(COURT, "Sala de derivación " + side, s * 25, 1.5, 9, 7, 2.9, skin)
    shed_dj(COURT, "Caseta de servicio " + side, s * 38, -15, 7, 5, 2.9, "chapa")
    shed_dj(COURT, "Taller norte " + side, s * 31, 17, 8, 6, 4.6, "basamento")
    txt(COURT, "Identificación de la sala " + side, "BOMBAS " + side, (s * 25, -2.006, 1.2), (0, -1, 0), .55)
    container(COURT, "Contenedores " + side, s * 42, 6, True, skin)
    container(COURT, "Contenedores " + side, s * 24, -18, False, "óxido" if s < 0 else "petróleo")
    pump(COURT, "Bomba interior " + side, s * 18, 17, 0, angle=.12 * s, flip=-s)
    pump(COURT, "Bomba de trasvase " + side, s * 40, -4, 0, angle=math.pi / 2)
    for xx, yy, ww, dd, hh, aa in ((22, -8, 4.2, 1.2, 1.3, -.2), (34, -7, 3.6, 1.2, 1.45, .15),
                                    (46, -18, 4.2, 1.2, 1.3, .18), (40, 22, 3.5, 1.3, 1.5, -.17)):
        separator(COURT, "Separadores " + side, s * xx, yy, ww, dd, hh, s * aa)
    for xx, yy in ((22, -22), (44, 16), (6, 22)):
        LIGHTS.append(dict(group=COURT, name="Luz de poste " + side, pos=(s * xx, yy, 3.98), dir=(0, 0, -1), power=42,
                           angle=130, range=7.5, color="FFE2C0"))
        colonly(pipe(COURT, "Postes de servicio " + side, (s * xx, yy, 0), (s * xx, yy, 4.2), .15, "galva", True))
        prop("Poste", build_poste, s * xx, yy, 0)
        box(COURT, "Postes de servicio " + side, (s * xx, yy, 4.09), (.95, .31, .08), "cian" if s < 0 else "magenta", collide=False)
    for x in (20, 28, 35, 43):
        box(COURT, "Línea de servicio " + side, (s * x, 9.5, .025), (2.25, .11, .042), "mineral", collide=False)

# ───────────── spawn halls (x ±50 .. ±63.2): walls 6.5 m, two doors (north and south)
for s in (-1, 1):
    side = "A" if s < 0 else "B"; team = "cian" if s < 0 else "magenta"; g = SPW
    box(g, "Mamparo frontal " + side, (s * 50.8, 0, 3.25), (1.6, 23.3, 6.5), "basamento")
    for sy in (-1, 1):
        for xx, ww in ((52.95, 2.7), (61.85, 2.7)):
            box(g, "Alas de salida " + side, (s * xx, sy * 11.2, 3.25), (ww, .9, 6.5), "hormigón")
        box(g, "Cabecera de salida " + side, (s * 57.4, sy * 11.2, 6.2), (6.2, .9, .6), "chapa")
        box(g, "Baliza de puerta " + side, (s * 57.4, sy * 11.2, 5.862), (4.4, .93, .075), team, collide=False)
    box(g, "Marquesina trasera " + side, (s * 61.85, 0, 6.6), (2.7, 23.3, .2), "chapa")
    for yy in (-10.0, -6.5, -3.0, 3.0, 6.5, 10.0):
        box(g, "Costillas del mamparo " + side, (s * 49.8, yy, 3.1), (.4, .34, 6.2), "galva", collide=False)
    box(g, "Franja de equipo " + side, (s * 49.54, 0, 4.6), (.12, 20.4, .28), team, collide=False)
    txt(g, "Mamparo " + side, side, (s * 49.992, 0, 2.62), (-s, 0, 0), 2.6, team, heading=True)
    for j, (xx, yy) in enumerate(((57.4, 0), (59.4, -3.5), (59.4, 3.5), (55.1, -5.2), (55.1, 5.2)), 1):
        SPAWNS.append(dict(team=side, index=j, pos=(s * xx, yy, .06), forward=(-s, 0, 0)))
        box(g, "Placas de despliegue " + side, (s * xx, yy, .014), (2.18, 1.72, .028), "plataforma", collide=False)
        box(g, "Placas de despliegue " + side, (s * xx, yy - .76, .038), (1.31, .075, .046), team, collide=False)
    txt(g, "Insignia en solera " + side, side, (s * 57.4, 0, .032), (0, 0, 1), 4.3, team, heading=True)
    for yy in (-7.5, 7.5):
        for j in range(5):
            box(g, "Franja de embarque " + side, (s * (52.6 + j * 2.2), yy, .025), (1.25, .22, .045), team, collide=False)
    for yy in (-6, 6):     # on the bulkhead's inner face, over the deploy plates
        wallpack(g, "Apliques de spawn " + side, s * 51.6, yy, 4.6, (s, 0, 0))
txt(LOW, "Aviso del dique", "PELIGRO  ·  CAÍDA", (-30, -WY + .008, 3.0), (0, 1, 0), .7, "ámbar")
txt(LOW, "Aviso del dique", "PELIGRO  ·  CAÍDA", (30, -WY + .008, 3.0), (0, 1, 0), .7, "ámbar")


# Three walked routes on each side (the sampler checks floor and head room); the double-jump shortcuts
# (deck front, roofs, containers, blocks) are extra.
ground = [(57.4, 0, 0), (57.4, 13, 0), (48, 13, 0), (40, 11, 0), (30, 11, 0), (20, 11, 0), (12, 8, 0), (8.54, 2.84, 0)]
upper = [(57.4, 0, 0), (57.4, 13, 0), (58, 30, 0), (58, 36.5, 0), (57, 36.5, 0), (45, 36.5, DECK), (42, 33, DECK),
         (20, 32.5, DECK), (10, 32.5, DECK), (10, 28, DECK), (10, 19, 0), (8, 10, 0), (5, 7.5, 0)]
lower = [(57.4, 0, 0), (57.4, -13, 0), (48, -20, 0), (48, -24, 0), (48, -39.6, 0), (14, -39.6, 0), (14, -24, 0),
         (12, -12, 0), (6.36, -6.36, 0)]
for label, pts in (("Patio", ground), ("Plataforma", upper), ("Rebosadero", lower)):
    PATHS[label] = {side: [(s * x, y, z) for x, y, z in pts] for s, side in ((-1, "A"), (1, "B"))}



def route_length(pts):return sum(length(sub(b,a)) for a,b in zip(pts,pts[1:]))
def samples(pts,every=.65):
    yield pts[0]
    for a,b in zip(pts,pts[1:]):
        delta=sub(b,a);n=max(1,math.ceil(length(delta)/every))
        for j in range(1,n+1): yield add(a,scale(delta,j/n))
