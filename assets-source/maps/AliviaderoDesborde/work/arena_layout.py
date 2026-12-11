"""El Aliviadero · DESBORDE (demo v2, 2026-12-11). El Aliviadero's layout (192 x 120 m, same routes) with more
structures, height changes everyone reaches by stairs or ramps, double-jump shortcuts (only the CORREDOR class has
the double jump, ArenaRulesConfig) and deadly pits spread over the whole map (HAZARDS -> Match/HazardZones).
The additions are marked "DESBORDE" below."""
import math
import os
import sys
from collections import defaultdict
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "scripts"))
import mapgeo as G  # perfiles (lathe, prism, molding) y comprobación de flotantes, comunes a los mapas

LENGTH, WIDTH, RADIUS = 192, 120, 9
STUD = 1 / .28
SPEED = 22
GROUPS = [
    "01 · Obra civil", "02 · Patio de válvulas", "03 · Galería norte",
    "04 · Canal de purga", "05 · Spawn A — Oeste", "06 · Spawn B — Este",
    "07 · Control central", "08 · Compuertas y servicios",
]
CIV,COURT,HIGH,LOW,WEST,EAST,POINT,PLANT=GROUPS
KEYS=("ObraCivil","Patio","GaleriaNorte","CanalDePurga","SpawnA","SpawnB","PuntoCentral","Compuertas")
CODES=("OC","PA","GN","CP","SA","SB","PC","CS")
# DESBORDE: deadly pits (x0, x1, y0, y1, floor top, bed), mirrored x -> -x. Kill volumes start 2 m under the rim.
# v2.1: every pit sits on a route, so it is an obstacle: go round it, take the narrow crossing, or double jump it.
PITS=[("Pozo de la galería",44,49,28,42,0,-14),     # under a 5 m gap in the gallery deck (a double jump crosses it)
      ("Pozo de bombeo",43,48,7.5,12.5,0,-14),        # in the yard lane: 2.5 m passes beside it, or a double jump
      ("Cámara de compuerta",26,31,42.6,50.5,0,-14),  # cuts the north strip: under the deck, or a double jump
      ("Sumidero del canal",40,45,-37,-25,-4,-16),     # across the low route: a 3 m pass by the mud island
      ("Sumidero del canal",0,9,-36,-26,-4,-16),       # the canal's middle, between the two exit ramps
      # the valve's moat: four 4 m trenches round the point; the corners are the safe ways in, the 0.6 m beams
      # where two trenches meet are the straight (risky) ones; a double jump crosses anywhere
      ("Foso de la válvula",12.6,16.6,0,8,0,-14),("Foso de la válvula",12.6,16.6,-8,0,0,-14),   # E/W end at 8: the ramp foot
      ("Foso de la válvula",0,10,12.6,16.6,0,-14),("Foso de la válvula",0,10,-16.6,-12.6,0,-14)]
DECK_GAPS=[(44,49)]          # gallery deck cut over the gallery pit (y 30..40.4; the back catwalk stays)
LOADING_GAPS=[(29,33)]       # gaps in the gallery front rail over the container stacks
def _in_gap(x0,x1,gaps):
    return any(min(abs(x0),abs(x1))<b and max(abs(x0),abs(x1))>a and x0*x1>=0 for a,b in gaps)
def _in_pit(x,y,m=0.):
    return any(x0-m<=abs(x)<=x1+m and y0-m<=y<=y1+m for _,x0,x1,y0,y1,_,_ in PITS)
HAZARDS=[]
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


# Bed and retaining walls. The lower channel is an actual cut in the floor.
floor_box(CIV,"Solera principal",-96,96,-19,60,0,-6.5,"vial")
floor_box(LOW,"Lecho seco",-76,76,-52,-19,-4,-6.5,"limo")
floor_box(CIV,"Dique sur",-96,96,-60,-52,0,-6.5,"basamento")
for s in (-1,1):
    a,b=sorted((s*76,s*96));floor_box(CIV,"Patio terminal "+str(s),a,b,-52,-19,0,-6.5,"vial")
    deck(LOW,"Bajada exterior "+str(s),(s*76,-35.5,0),(s*52,-35.5,-4),33,.74,"hormigón")
    deck(LOW,"Salida al punto "+str(s),(s*14,-38,-4),(s*14,-19,0),7,.62,"hormigón")
    for dx in (-3.38,3.38):
        x=s*14+dx
        rail(LOW,"Pretil de salida "+str(s),(x,-37.5,-3.90),(x,-19.5,-.10))
    deck(HIGH,"Subida exterior "+str(s),(s*82,36,0),(s*56,36,6),12,.66,"plataforma")
    for yy in (30.16,41.84):
        rail(HIGH,"Baranda de acceso "+str(s),(s*81.2,yy,.18),(s*56,yy,6))
    deck(HIGH,"Rampa del patio "+str(s),(s*19,10.4,-.19),(s*19,30,6),7.2,.68,"plataforma")  # DESBORDE: low end 0.6 m into the floor (flush seam)
    for dx in (-3.45,3.45):
        rail(HIGH,"Baranda interior "+str(s),(s*19+dx,11.4,.13),(s*19+dx,30,6))
    for x in (31,42,54):
        for yy in (31.4,40.6):
            colonly(box(HIGH,"Pilas de galería "+str(s),(s*x,yy,2.59),(1.15,1.25,5.2),"basamento"))
            prop("Pila",build_pila,s*x,yy,0)
    for x in (23,52,65):     # DESBORDE: the one at 37 gave way to the service ledge
        for yy,z in ((-19.25,-2.0),(-51.8,-2.0)):
            box(LOW,"Ménsulas del canal "+str(s),(s*x,yy,z),(.78,.52,3.95),"hormigón")
    for x in (8,26,44):
        box(LOW,"Marcas de avenida "+str(s),(s*x,-19.035,-1.40),(7.3,.07,.20),"mineral",collide=False)  # on the wall (y -19)
for side_y in (-52.15,-19.10):
    ranges=[(-72,-58),(-52,-39),(-34,-19.1),(-9.7,9.7),(19.1,34),(39,52),(58,72)]
    if side_y<-50:ranges=[(-75,75)]
    for j,(a,b) in enumerate(ranges):
        # Leave central access ramps and the two drop-in ledges clear.
        rail(LOW,"Pretil del canal "+str(side_y),(a,side_y,0),(b,side_y,0),solid=j%3==0)
for y in (-49,-46.9):
    # v5: tramos simétricos (x -> -x), con colisión y apoyados en pedestales sobre el lecho (antes flotaban 0.96 m)
    for j,(x0,x1) in enumerate(((-54,-28),(-26,-2),(2,26),(28,54))):
        # v9.1: cada tramo nace y muere dentro de un macizo de anclaje (antes acababa cortado en el aire)
        pipe(LOW,"Colector sur",(x0+.4,y,-2.6),(x1-.4,y,-2.6),.44,"óxido",True)
        for f in (.2,.8):
            box(LOW,"Pedestales del colector",(x0+(x1-x0)*f,y,-3.5),(.6,1.0,1.0),"hormigón")
        for k in range(4):
            x=x0+(x1-x0)*(k+.5)/4
            pipe(LOW,"Abrazaderas del colector",(x-.08,y,-2.6),(x+.08,y,-2.6),.53,"galva",detail=True)
for x0,x1 in ((-54,-28),(-26,-2),(2,26),(28,54)):
    for xe,dr in ((x0,1),(x1,-1)):     # macizos de anclaje: del lecho (-4) a 30 cm sobre los tubos, abrazan los dos
        box(LOW,"Macizos de anclaje del colector",(xe+dr*.6,-47.95,-2.95),(1.2,3.7,2.1),"hormigón")
        box(LOW,"Macizos de anclaje del colector",(xe+dr*.6,-47.95,-1.87),(1.32,3.82,.06),"galva",collide=False)
for x in (-40,-27,0,27,40):
    yy=-43.8 if x==0 else -26 if abs(x)==27 else -42
    box(LOW,"Islas de lodos",(x,yy,-3.06),(5.8,3.6,1.88),"basamento")
    box(LOW,"Islas de lodos",(x,yy,-2.07),(6,3.7,.18),"mineral",collide=False)
for yy in (-27.1,-42.0):
    for x in range(-49,50,7):
        if min(abs(x-14),abs(x+14))>4 and not _in_pit(x,yy,1.5):
            box(LOW,"Guías de drenaje",(x,yy,-3.98),(3.6,.14,.035),"acero",collide=False)


floor_box(HIGH,"Tablero de mantenimiento",-56,56,30,42,6,5.38,"plataforma")
# DESBORDE: the front rail stops at the deck gap (44..49) and at the loading gap over the containers (29..33)
for x0,x1 in ((23,29),(33,44),(49,56)):
    for s in (-1,1):
        rail(HIGH,"Baranda delantera",(s*x0,30.10,6),(s*x1,30.10,6))
rail(HIGH,"Baranda delantera",(-15,30.10,6),(15,30.10,6))
rail(HIGH,"Baranda trasera",(-56,41.9,6),(56,41.9,6))
meshpart(HIGH,"Viga de canto",G.prism(G.i_profile(.34,.65,.05,.03),(-56,41.75,5.23),(56,41.75,5.23)),"acero")
for a,b in ((-56,-49),(-44,44),(49,56)):     # DESBORDE: the front beam stops at the deck gaps
    meshpart(HIGH,"Viga de canto",G.prism(G.i_profile(.34,.65,.05,.03),(a,30.25,5.23),(b,30.25,5.23)),"acero")
for j in range(-7,8):
    x=j*7.5
    for yy in (30.25,41.75):
        if yy<40 and _in_gap(x-3.75,x+3.75,DECK_GAPS):continue    # DESBORDE: nothing over the deck gap
        spar(HIGH,"Celosía longitudinal",(x-3.75,yy,4.4),(x+3.75,yy,5.38),.15,.17,"galva")
    if _in_gap(x-.14,x+.14,DECK_GAPS):
        box(HIGH,"Travesaños",(x,41.2,5.23),(.28,1.4,.48),"acero",collide=False)   # only under the catwalk
    else:
        box(HIGH,"Travesaños",(x,36,5.23),(.28,11.8,.48),"acero",collide=False)
# Cabinets stand on the front edge as cover over the yard; louvres face the walkway (route at y 35.5).
for x in (-38,38):
    box(HIGH,"Armarios de mantenimiento",(x,31.9,7.55),(8.2,3.2,3.10),"petróleo")
    box(HIGH,"Armarios de mantenimiento",(x,31.95,9.12),(8.5,3.4,.20),"galva",collide=False)
    for offset in (-2.8,-1.4,0,1.4,2.8):
        box(HIGH,"Persianas de armarios",(x+offset,33.54,7.60),(.98,.07,1.84),"vidrio",collide=False)
for x in (-4.6,4.6):
    box(HIGH,"Pantalla de sobreflujo",(x,31.55,7.28),(6.7,1.15,2.56),"basamento")
    for i in range(5):
        box(HIGH,"Pantalla de sobreflujo",(x+(i-2)*1.2,30.95,7.47),(.84,.09,1.35),"chapa",collide=False)
for x in range(-50,51,5):
    box(HIGH,"Guía luminosa superior",(x,40.8,6.023),(2.6,.10,.035),"violeta" if x%15==0 else "ocre",collide=False)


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


for s in (-1,1):
    side="A" if s<0 else "B";gg=WEST if s<0 else EAST; team="cian" if s<0 else "magenta"
    skin="petróleo" if s<0 else "óxido"; ex=s*86
    # Split the spawn side walls at x=86, with tall interior baffles offset from each exit.
    box(gg,"Muro de fondo "+side,(s*94.4,0,3.25),(1.05,25.6,6.5),"hormigón")
    # The bulkhead reaches the exit wings (y = ±12.75): no slit at its ends.
    box(gg,"Mamparo frontal "+side,(s*76.1,0,3.06),(1.6,25.5,6.12),"basamento")
    for sy in (-1,1):
        for xx,ww in ((92.2,3.7),(78.8,5.3)):
            box(gg,"Alas de salida "+side,(s*xx,sy*12.3,2.46),(ww,.9,4.92),"hormigón")
        box(gg,"Cabecera de salida "+side,(s*86,sy*12.3,4.70),(10.4,1,.44),"chapa",collide=False)
        box(gg,"Baliza de puerta "+side,(s*86,sy*12.3,4.46),(6.3,1.03,.075),team,collide=False)
    box(gg,"Marquesina trasera "+side,(s*91.65,0,6.46),(5.3,25.7,.52),"chapa",collide=False)
    # Ribs leave a clear 6 m panel for the team letter; the light strip runs in front of them, unbroken.
    for yy in (-11.0,-7.0,-3.0,3.0,7.0,11.0):
        box(gg,"Costillas del mamparo "+side,(s*75.16,yy,3.11),(.40,.34,5.93),"galva",collide=False)
    box(gg,"Franja de equipo "+side,(s*74.90,0,4.28),(.12,22.4,.28),team,collide=False)
    txt(gg,"Mamparo "+side,side,(s*75.292,0,2.62),(-s,0,0),2.6,team,heading=True)
    for j,(xx,yy) in enumerate(((85.2,0),(87.2,-3.5),(87.2,3.5),(82.9,-5.2),(82.9,5.2)),1):
        SPAWNS.append(dict(team=side,index=j,pos=(s*xx,yy,.06),forward=(-s,0,0)))
        box(gg,"Placas de despliegue "+side,(s*xx,yy,.014),(2.18,1.72,.028),"plataforma",collide=False)
        box(gg,"Placas de despliegue "+side,(s*xx,yy-.76,.038),(1.31,.075,.046),team,collide=False)
    shed(COURT,"Sala de derivación "+side,s*47.4,0,13.6,10.0,5.45,skin)
    shed(COURT,"Cabina de aforo "+side,s*59.6,23.1,10.0,6.7,4.25,"hormigón")
    shed(COURT,"Caseta de servicio "+side,s*40.4,-14.5,10.2,6.9,4.4,"chapa")
    shed(COURT,"Taller norte "+side,s*35.2,21.1,8.4,6.2,4.6,"basamento")
    # Subtle warm work lights: a wall pack on each yard building (two on the pump hall, one at its back)
    # and a downlight under every service post. Low output on purpose: they model the yard, not the fight.
    for cx,cy,w,d,h,offs in ((47.4,0,13.6,10.0,5.45,(-4.6,4.6)),(59.6,23.1,10.0,6.7,4.25,(0,)),
                             (40.4,-14.5,10.2,6.9,4.4,(0,)),(35.2,21.1,8.4,6.2,4.6,(0,))):
        for o in offs:
            wallpack(COURT,"Apliques de patio "+side,s*cx+o,cy-d/2,min(h-.65,3.8),(0,-1,0))
    wallpack(COURT,"Apliques de patio "+side,s*47.4,5.0,3.75,(0,1,0))
    for cx,cy,w,d,h in ((47.4,0,13.6,10.0,5.45),(59.6,23.1,10.0,6.7,4.25),(40.4,-14.5,10.2,6.9,4.4),(35.2,21.1,8.4,6.2,4.6)):
        led_trim(COURT,"LED de patio "+side,s*cx,cy,w,d,h)
    for x in (24,31.5,39,47,55.5,64.5):     # flush LED studs between the service-lane dashes
        if not _in_pit(x,8.0,.3):     # DESBORDE: not over the pump well
            cyl(COURT,"LED de patio "+side,(s*x,8.0,.006),.09,.012,"led",collide=False)
    pump(COURT,"Bomba interior "+side,s*26.5,1,0,angle=.12*s,flip=-s)
    pump(COURT,"Bomba de trasvase "+side,s*65.0,-6.0,0,angle=math.pi/2)
    for xx,yy,ww,dd,hh,aa in ((32,12.4,4.25,1.2,1.48,.16),(32,-6.1,4.65,1.22,1.24,-.20),
                               (63,-12,4.2,1.2,1.55,.18),(23.9,-12.9,3.5,1.4,1.7,-.17)):
        a=s*aa
        box(COURT,"Separadores de mantenimiento "+side,(s*xx,yy,hh/2),(ww,dd,hh),"hormigón",a)
        box(COURT,"Separadores de mantenimiento "+side,(s*xx,yy,hh+.018),(ww*.72,dd*.61,.036),"ocre",a,collide=False)
    for x in (20,28,35,43,51,60,69):
        box(COURT,"Línea de servicio "+side,(s*x,8.0,.025),(2.25,.11,.042),"mineral",collide=False)
    for xx,yy in ((67,18),(30,-16.5),(25.3,24)):
        LIGHTS.append(dict(group=COURT,name="Luz de poste "+side,pos=(s*xx,yy,3.98),dir=(0,0,-1),power=42,angle=130,range=7.5,color="FFE2C0"))
        colonly(pipe(COURT,"Postes de servicio "+side,(s*xx,yy,0),(s*xx,yy,4.2),.15,"galva",True))
        prop("Poste",build_poste,s*xx,yy,0)
        box(COURT,"Postes de servicio "+side,(s*xx,yy,4.09),(.95,.31,.08),team,collide=False)


# The playable edge is closed; the monumental shutters and service buildings mark the north.
for s in (-1,1):
    box(CIV,"Cerramiento lateral",(s*95.6,0,6),(.8,120,12),"basamento")
    crest=6.8 if s<0 else 12
    box(CIV,"Cerramiento de cabecera",(0,s*59.55,crest/2),(192,.90,crest),"basamento")
    # v5: albardilla achaflanada sobre los muros del cerramiento (fuera del alcance: a 6.8 y 12 m)
    meshpart(CIV,"Albardillas",G.prism([(-.5,0),(.5,0),(.5,.1),(.42,.2),(-.42,.2),(-.5,.1)],(s*95.6,-60,12),(s*95.6,60,12)),"mineral")
    meshpart(CIV,"Albardillas",G.prism([(-.55,0),(.55,0),(.55,.1),(.47,.2),(-.47,.2),(-.55,.1)],(-96,s*59.55,crest),(96,s*59.55,crest)),"mineral")
for k,x in enumerate((-30,0,30),1):
    name="Compuerta 0"+str(k)
    box(PLANT,name,(x,55.3,7.15),(20.3,3.8,14.3),"acero")
    for s in (-1,1):
        box(PLANT,name,(x+s*12.0,55.0,8),(3.25,7.6,16),"hormigón")
        box(PLANT,name,(x+s*10.4,52.20,6.9),(.48,.67,13.8),"galva",collide=False)
        box(PLANT,name,(x+s*12.0,51.14,7.75),(3.03,.12,.53),"mineral",collide=False)  # on the pier face (y 51.2)
    for n in range(9):
        box(PLANT,name,(x,53.12,1.05+n*1.45),(19.6,.58,.54),"chapa",collide=False)
    box(PLANT,name,(x,54,15.35),(27.5,7.5,1.6),"mineral")
    box(PLANT,name,(x,54.5,16.75),(11.3,4.85,1.24),"chapa")
    box(PLANT,name,(x,50.18,15.16),(10.4,.09,.91),"vidrio",collide=False)
    txt(PLANT,name,"0"+str(k),(x,50.128,15.14),(0,-1,0),.71,"marfil",heading=True)
    box(PLANT,name,(x-5.8,50.14,15.2),(1.22,.09,.20),"ámbar",collide=False)
for s in (-1,1):
    shed(PLANT,"Sala de filtros "+str(s),s*62,51.2,23,9.3,7.65,"basamento")
    shed(PLANT,"Taller de ribera "+str(s),s*81,52.8,12.8,8.0,11.1,"óxido" if s>0 else "petróleo")
    for x in (79.3,85.1):
        colonly(cyl(PLANT,"Silo de compensación "+str(s),(s*x,-52.3,3.65),2.36,7.3,"chapa"))
        prop("Silo",build_silo,s*x,-52.3,0)
    for x in (49,38,27,12):
        box(PLANT,"Contrafuertes de ribera",(s*x,-55.8,2.4),(2.4,4.2,4.8),"hormigón")
    for k in range(4):
        xx=s*(76+k*4.4)
        box(CIV,"Marcas de nivel",(xx,59.07,6.3),(3.2,.06,.35),"mineral",collide=False)  # on the wall (y 59.1)
for x in (-72,-46,-17,17,46,72):
    box(PLANT,"Pantalla de ribera",(x,-57.55,3.2),(18.5,1.3,6.4),"basamento")
    for k in range(7):
        box(PLANT,"Lamas de ribera",(x+(k-3)*2.52,-56.78,4.2),(1.78,.19,2.6),"chapa",collide=False,detail=True)


for s,gr,letter,accent in ((-1,WEST,"A","cian"),(1,EAST,"B","magenta")):
    txt(gr,"Insignia en solera "+letter,letter,(s*86,0,.032),(0,0,1),4.3,accent,heading=True)
    for yy in (-7.5,7.5):
        for j in range(5):
            box(gr,"Franja de embarque "+letter,(s*(80+j*2.3),yy,.025),(1.25,.22,.045),accent,collide=False)
    # Pipe bridges and relay equipment remain behind the three playable corridors.
    name="Línea de impulsión "+letter
    # v9.1: las dos líneas nacen de un macizo en el suelo (empezaban a 1 m de altura, colgando) y mueren en una
    # cámara de válvulas sobre un pilar como los de x 52 y 69 (acababan al aire junto a la compuerta 03, con los
    # últimos tramos solapados y las diagonales tocándose).
    box(PLANT,name,(s*84,46.9,.3),(2.1,3.5,.6),"hormigón")
    for yoff in (0,1.9):
        pts=[(s*84,46+yoff,.6),(s*84,46+yoff,8.1),(s*79.5,46+yoff,11.7),(s*47.4,46+yoff,11.7),
             (s*44.9,46+yoff,9.50)]
        for a,b in zip(pts,pts[1:]):pipe(PLANT,name,a,b,.75,"óxido",True)
        pipe(PLANT,name,(s*84,46+yoff,.6),(s*84,46+yoff,.74),.88,"galva",detail=True)     # brida del pie
        for x in (49,54,59,64,69,74,79):
            pipe(PLANT,name,(s*(x-.12),46+yoff,11.7),(s*(x+.12),46+yoff,11.7),.85,"galva",detail=True)
    box(PLANT,"Cámara de válvulas "+letter,(s*44.6,46.95,9.5),(2.0,3.6,2.2),"hormigón")
    box(PLANT,"Cámara de válvulas "+letter,(s*44.6,46.95,10.63),(2.12,3.72,.06),"galva",collide=False)
    box(PLANT,name,(s*44.6,46.9,4.2),(1.25,3.5,8.4),"hormigón")
    for x in (52,69):
        box(PLANT,name,(s*x,46.9,5.3),(1.25,3.5,10.6),"hormigón")
    n=unit((.32*s,-.65,.69));u=unit(cross((0,0,1),n));v=cross(n,u)
    base=(s*80.5,52.0,11.23);r=4.8
    pivot=add(base,(0,0,4.2));tip=add(pivot,scale(n,.79*r))
    name="Repetidor de ribera "+letter
    for dx in (-1.7,1.7):spar(PLANT,name,add(base,(dx,0,0)),pivot,.47,.54,"chapa")
    def shell(t,a):
        return add(add(add(pivot,scale(u,r*t*math.cos(a))),scale(v,r*t*math.sin(a))),scale(n,.30*r*t*t))
    for k in range(18):
        a=math.tau*k/18;b=math.tau*(k+1)/18
        for rr in (.50,.76,1):
            if k not in (3,4) or rr<.60:
                spar(PLANT,name,shell(rr,a),shell(rr,b),.09,.10,"galva",detail=rr==.76)
        if k%2==0:
            spar(PLANT,name,shell(0,a),shell(.5,a),.085,.09,"chapa")
            spar(PLANT,name,shell(.5,a),shell(1,a),.085,.09,"chapa")
        if k in (0,6,12):spar(PLANT,name,shell(.86,a),tip,.08,.09,"galva")
    cyl(PLANT,name,tip,.21,.36,"ámbar",collide=False)
    txt(COURT,"Identificación del taller "+letter,"BOMBAS "+letter,(s*47.4,-5.006,4.05),(0,-1,0),.72)
    for start,end,spacing in (((s*19,11,0),(s*19,30,6),2.88),((s*14,-38,-4),(s*14,-19,0),2.75)):
        delta=sub(end,start)
        for j in range(1,15):
            where=add(start,scale(delta,j/15))
            for side in (-1,1):
                x=where[0]+side*spacing
                line((x-.28,where[1],where[2]),(x+.28,where[1],where[2]),HIGH if start[1]>0 else LOW,
                     "Bandas de acceso "+letter,"ocre" if j%4 else "marfil",.13,.048)
txt(LOW,"Regla de aforo","DRENAJE  −04",(0,-19.006,-2.10),(0,-1,0),.78)


# Three sampled routes on each side. Times are measurements from these centerlines.
ground=[(85.2,0,0),(85.2,14,0),(78,15.7,0),(67.5,13.2,0),(59,10,0),(50.5,15,0),     # DESBORDE: round the pump well
        (41,15,0),(36,11,0),(32,8.7,0),(23,6,0),(18.5,9.2,0),(11.5,9.2,0),(8,6,0),(6,3,0)]   # and in by a moat corner
upper=[(85.2,0,0),(85.2,14,0),(85,24,0),(82,36,0),(56,36,6),(50.5,41.2,6),(42.5,41.2,6),(38,35.5,6),(19,35,6),
       (19,30,6),(19,11,0),(18,9.3,0),(11.5,9.2,0),(7.08,5.55,0)]
lower=[(85.2,0,0),(85.2,-14,0),(80,-20,0),(76,-33,0),(52,-33,-4),(47.5,-38.6,-4),(36.5,-38.6,-4),(30,-34,-4),(18.8,-39.9,-4),(14,-39.9,-4),
       (14,-38,-4),(14,-19,0),(12,-12,0),(6.36,-6.36,0)]
# DESBORDE: on foot the gallery goes round its gap by the back catwalk (a double jump crosses it)
for label,pts in (("Patio",ground),("Galería",upper),("Canal",lower)):
    PATHS[label]={side:[(s*x,y,z) for x,y,z in pts] for s,side in ((-1,"A"),(1,"B"))}
def route_length(pts):return sum(length(sub(b,a)) for a,b in zip(pts,pts[1:]))
def samples(pts,every=.65):
    yield pts[0]
    for a,b in zip(pts,pts[1:]):
        delta=sub(b,a);n=max(1,math.ceil(length(delta)/every))
        for j in range(1,n+1): yield add(a,scale(delta,j/n))


# ═════════════════════════════ DESBORDE (demo v2): additions ═════════════════════════════
# Measured in Play (JumpPower 50, sprint 24): one jump 2.04 m up / 3.56 m across; the double jump (CORREDOR only)
# 3.90 m up / 6.2-7.1 m across. So: <= 1.5 m everyone hops; 2.4-3.4 m only a double jump (everyone else has stairs
# or a ramp nearby); gaps <= 2.5 m everyone, 4.5-5.5 m double jump only, wider ones have a bridge or a way round.
JUMP, DOUBLE_JUMP, JUMP_ACROSS, DOUBLE_ACROSS = 2.04, 3.90, 3.56, 6.2

def _shed_roofs_collide():
    """Yard sheds: roof sheet, rooftop units and door canopy collide (a double jump reaches them now)."""
    for p in PARTS:
        if p['kind']!='mesh' and p['p'][2]>=2.85 and any(p['asset'].startswith(n) for n in
                ("Sala de derivación","Cabina de aforo","Caseta de servicio","Taller norte")):
            p['collide']=True
_shed_roofs_collide()

def container(g,name,x,y,along_y,skin):
    """Shipping container 6.1 x 2.44 x 2.6 m; walkable roof."""
    L,W,H=6.1,2.44,2.6
    dims=(W,L,H) if along_y else (L,W,H)
    box(g,name,(x,y,H/2),dims,skin)
    for k in range(9):
        t=-L/2+.45+k*(L-.9)/8
        for sg in (-1,1):
            if along_y:box(g,name,(x+sg*(W/2+.02),y+t,H/2),(.04,.14,H-.3),"galva",collide=False,detail=True)
            else:box(g,name,(x+t,y+sg*(W/2+.02),H/2),(.14,.04,H-.3),"galva",collide=False,detail=True)
    box(g,name,(x,y,H+.03),(dims[0]-.1,dims[1]-.1,.06),"chapa")

for s in (-1,1):
    side="A" if s<0 else "B"; skin="petróleo" if s<0 else "óxido"
    # 1 · Pump platform (+3.0 m) against the south face of the pump hall: stairs for everyone (south),
    #     the hall's roof (5.45) one double jump up from it, the service hut's roof (4.4) one jump across.
    P0,P1,PY0,PY1,PZ=47,59,-11.5,-6.0,3.0
    box(COURT,"Plataforma de bombas "+side,(s*(P0+P1)/2,(PY0+PY1)/2,PZ-.2),(P1-P0,PY1-PY0,.4),"plataforma",tag="suelo")
    for x in (P0+.4,P1-.4):
        for y in (PY0+.4,PY1-.4):
            box(COURT,"Plataforma de bombas "+side,(s*x,y,(PZ-.4)/2),(.5,.5,PZ-.4),"acero")
    deck(COURT,"Escalera de la plataforma "+side,(s*53,PY0,PZ),(s*53,PY0-7.6,-.26),3,.5,"plataforma")
    for dx in (-1.34,1.34):
        rail(COURT,"Baranda de la escalera "+side,(s*(53+dx),PY0-7.2,.08),(s*(53+dx),PY0,PZ))
    rail(COURT,"Baranda de la plataforma "+side,(s*(P1-.08),PY0,PZ),(s*(P1-.08),PY1,PZ))
    for a,b in ((P0,51.5),(54.5,P1)):
        rail(COURT,"Baranda de la plataforma "+side,(s*a,PY0+.08,PZ),(s*b,PY0+.08,PZ))
    line((s*P0,PY0+.25,PZ),(s*P0,PY1,PZ),COURT,"Borde de la plataforma "+side,"ocre",.18,.02)
    # 2 · Container stacks under the gallery's loading gap: a step (1.2) and the container (2.66) for everyone;
    #     from the container to the gallery deck (+6) is 3.34 m: a double jump.
    container(COURT,"Contenedores de carga "+side,s*31,27.5,False,skin)
    box(COURT,"Escalón de carga "+side,(s*35.2,27.5,.6),(1.6,1.6,1.2),"hormigón")
    box(COURT,"Escalón de carga "+side,(s*35.2,27.5,1.218),(1.2,1.2,.036),"ocre",collide=False)
    container(COURT,"Contenedores de carga "+side,s*60,-16,False,"óxido" if s<0 else "petróleo")
    # 3 · Low retaining walls (2.4 m: cover; a double jump stands on them)
    box(COURT,"Muro de válvulas "+side,(s*18,-8,1.2),(6,.8,2.4),"hormigón",s*.35)
    box(COURT,"Muro de válvulas "+side,(s*18,-8,2.418),(5.6,.5,.036),"ocre",s*.35,collide=False)
    # 4 · Service ledges in the canal, against its north wall at the parapet gaps: 2.4 m over the bed (double jump),
    #     1.6 m under the yard (one jump). Everyone else leaves the canal by the ramps.
    for a,b in ((34,39),(52.5,58)):
        box(LOW,"Banqueta de servicio "+side,(s*(a+b)/2,-21,-2.8),(b-a,4,2.4),"hormigón",tag="suelo")
        line((s*a,-22.85,-1.6),(s*b,-22.85,-1.6),LOW,"Borde de la banqueta "+side,"ocre",.2,.02)

for s in (-1,1):
    side="A" if s<0 else "B"
    # 6 · Compressor hut east of the gauging cabin: low roof (2.9) with a 1.4 m step, so everyone climbs it
    #     (step, then roof); a double jump goes straight up. (Kept off the training range: armory -> dummies.)
    n0=len(PARTS)
    shed(COURT,"Caseta de compresores "+side,s*69,22,7,5,2.9,"chapa")
    for q in PARTS[n0:]:
        if q['kind']!='mesh' and q['p'][2]>=2.85:q['collide']=True
    box(COURT,"Escalón de la caseta "+side,(s*73.3,22,.7),(1.6,1.6,1.4),"hormigón")
    box(COURT,"Escalón de la caseta "+side,(s*73.3,22,1.418),(1.2,1.2,.036),"ocre",collide=False)
    wallpack(COURT,"Apliques de patio "+side,s*69,19.5,2.25,(0,-1,0))
    # 7 · One more container on the south yard, and a surge tank north of the pump well
    container(COURT,"Contenedores de carga "+side,s*26,-16,False,"petróleo" if s<0 else "óxido")
    colonly(cyl(COURT,"Depósito de compensación "+side,(s*46,23,3.65),2.36,7.3,"chapa"))
    prop("Silo",build_silo,s*46,23,0)

# 5 · The deck gap: rims, and the back catwalk's rail over it
for s in (-1,1):
    for a,b in DECK_GAPS:
        for x in (a,b):
            line((s*(x-.15 if x==a else x+.15),30.2,6),(s*(x-.15 if x==a else x+.15),40.4,6),HIGH,"Borde del hueco","ocre",.2,.02)
        rail(HIGH,"Baranda del paso trasero",(s*a,40.48,6),(s*b,40.48,6))


# ───────────── pits: cut the floors, line them, water at the bottom, kill volume
def _subtract(p,r):
    """Pieces of the axis-aligned floor box p left after cutting the plan rectangle r."""
    cx,cy,cz=p['p'];dx,dy,dz=p['d']
    bx0,bx1,by0,by1=cx-dx/2,cx+dx/2,cy-dy/2,cy+dy/2
    rx0,rx1,ry0,ry1=max(r[0],bx0),min(r[1],bx1),max(r[2],by0),min(r[3],by1)
    if rx0>=rx1 or ry0>=ry1:return [p]
    out=[]
    for x0,x1,y0,y1 in ((bx0,bx1,by0,ry0),(bx0,bx1,ry1,by1),(bx0,rx0,ry0,ry1),(rx1,bx1,ry0,ry1)):
        if x1-x0>1e-6 and y1-y0>1e-6:
            q=dict(p);q['p']=((x0+x1)/2,(y0+y1)/2,cz);q['d']=(x1-x0,y1-y0,dz);out.append(q)
    return out
def cut_floor(r,top):
    global PARTS
    new=[]
    for p in PARTS:
        if p['tag']=='suelo' and p['kind']=='box' and p['basis']==ID and abs(p['p'][2]+p['d'][2]/2-top)<1e-6:
            new+=_subtract(p,r)
        else:new.append(p)
    PARTS[:]=new
for s in (-1,1):
    for a,b in DECK_GAPS:
        cut_floor(sorted((s*a,s*b))+[30,40.4],6)
    for name,x0,x1,y0,y1,top,bed in PITS:
        xa,xb=sorted((s*x0,s*x1));cx,cy=(xa+xb)/2,(y0+y1)/2;w,d=xb-xa,y1-y0
        g=LOW if top<0 else HIGH if "galería" in name else PLANT if "compuerta" in name else POINT if "válvula" in name else COURT
        cut_floor((xa,xb,y0,y1),top)
        t=.3;h=top-bed
        for (px,py,sx,sy) in ((cx,y0+t/2,w,t),(cx,y1-t/2,w,t),(xa+t/2,cy,t,d-2*t),(xb-t/2,cy,t,d-2*t)):
            box(g,name,(px,py,(top+bed)/2),(sx,sy,h),"hormigón")
        floor_box(g,name,xa+t,xb-t,y0+t,y1-t,bed,bed-1,"basamento")
        box(g,name,(cx,cy,bed+1.06),(w-2*t,d-2*t,.08),"vidrio",collide=False)
        for k in range(int((w-1)//2.6)):
            box(g,name,(xa+1.1+k*2.6,cy+(k%2-.5)*d*.3,bed+1.11),(1.4,.08,.02),"led",collide=False)
        for (ax,ay,bx,by) in ((xa,y0-.15,xb,y0-.15),(xa,y1+.15,xb,y1+.15),(xa-.15,y0,xa-.15,y1),(xb+.15,y0,xb+.15,y1)):
            if top>=0 and name.startswith("Pozo de la galería") and ay>41:continue   # the north rim is under the catwalk
            line((ax,ay,top),(bx,by,top),g,"Borde de "+name.lower(),"ocre",.2,.02)
        for k in range(max(1,int(w//4))):
            x=xa+(k+.5)*w/max(1,int(w//4))
            box(g,"Balizas de "+name.lower(),(x,y0+t+.03,top-.45),(1.2,.06,.1),"ámbar",collide=False)
        HAZARDS.append(dict(name=name,center=(cx,cy,(top-2+bed-1)/2),size=(w-2*t,d-2*t,top-2-bed+1)))


# ───────────── v2.1 · nobody climbs out (ESTANDARES_MAPAS §4.5): chaining double jumps (railings 7.1 -> cabinets 9.1
# -> valve chamber 10.6 -> gates 14-16) reached the perimeter walls. Every collidable top above the gallery deck
# (6.3 m), railings aside, gets an invisible cap up to the lid: it stops bodies, not shots (CanQuery off, Build).
# Highest place to stand: the gallery deck and its railings (6-7.1 m). work/../hq/make_collision_luau -> Data.Blockers.
CAP_ABOVE, CAP_TOP = 6.3, 18.0
BLOCKERS = []
for p in PARTS:
    (cx, cy, cz), d, B = p['p'], p['d'], p['basis']
    if not p['collide'] or p['kind'] == 'mesh' or p['asset'].startswith("Baranda"):
        continue
    up = [j for j in range(3) if abs(B[j][2]) > .999]      # the box's vertical axis, whichever it is
    if not up:
        continue
    a, b = [j for j in range(3) if j != up[0]]
    top = cz + d[up[0]] / 2
    if top <= CAP_ABOVE:
        continue
    BLOCKERS.append(dict(name=p['asset'], p=(cx, cy, (top + CAP_TOP) / 2), d=(d[a] + .1, d[b] + .1, CAP_TOP - top),
                         basis=(B[a], B[b], (0, 0, 1))))
