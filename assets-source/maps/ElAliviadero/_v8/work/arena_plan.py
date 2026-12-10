import math
from pathlib import Path
from html import escape
import arena_layout as A

W,H=1810,1110
X,Y,S=59,165,6.42
FW,FH=192*S,120*S
out=[]
put=out.append
def xy(p):return (X+(p[0]+96)*S,Y+(60-p[1])*S)
def aspoints(ps):return " ".join("%.2f,%.2f"%tuple(p) for p in ps)
def rect(x,y,w,h,f,st="none",sw=0):
    put(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{f}" stroke="{st}" stroke-width="{sw}"/>')
def circ(x,y,r,f,st="none",sw=0):
    put(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="{f}" stroke="{st}" stroke-width="{sw}"/>')
def path(ps,color,width=1,dash=None):
    opt=f' stroke-dasharray="{dash}"' if dash else ''
    put(f'<polyline points="{aspoints(ps)}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"{opt}/>')
def polygon(ps,fill,st="none",sw=0):
    put(f'<polygon points="{aspoints(ps)}" fill="{fill}" stroke="{st}" stroke-width="{sw}"/>')
def text(x,y,t,size=18,c="#DDE2DD",w=400,anchor="start",tracking=0,font="Segoe UI"):
    put(f'<text x="{x}" y="{y}" font-family="{font},sans-serif" font-size="{size}" fill="{c}" font-weight="{w}" text-anchor="{anchor}" letter-spacing="{tracking}">{escape(t)}</text>')
def zone(x0,y0,x1,y1,col):
    xx,yy=xy((x0,y1));rect(xx,yy,(x1-x0)*S,(y1-y0)*S,col)
def hull(points):
    pts=sorted(set((round(x,5),round(y,5)) for x,y in points))
    def build(seq):
        side=[]
        for p in seq:
            while len(side)>=2:
                a,b=side[-2:];val=(b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0])
                if val>1e-6:break
                side.pop()
            side.append(p)
        return side
    return build(pts)[:-1]+build(reversed(pts))[:-1]
def footprint(p):
    if p['kind']=='box':local=[(x,y,z) for x in (-.5,.5) for y in (-.5,.5) for z in (-.5,.5)]
    else:local=[(.5*math.cos(i*math.tau/18),.5*math.sin(i*math.tau/18),z) for i in range(18) for z in (-.5,.5)]
    return hull([tuple(p['p'][k]+sum(val[j]*p['d'][j]*p['basis'][j][k] for j in range(3)) for k in range(2)) for val in local])

put(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}">')
rect(0,0,W,H,"#121B24")
text(56,74,"EL ALIVIADERO",55,"#F1EDDF",600,tracking=1.4,font="Bahnschrift")
text(60,111,"Cota Muerta   /   Control de un punto   /   5 contra 5",23,"#B2BDBF")
text(1750,68,"PLANTA DE JUEGO",23,"#E5E4D8",600,"end",1.9,"Bahnschrift")
text(1750,105,"192 × 120 m",24,"#AABBBE",500,"end")
path([(59,133),(1750,133)],"#4D5A64")
zone(-96,-60,96,60,"#35404C");zone(-76,-52,76,-19,"#3F3C53");zone(-76,-52,-52,-19,"#504A5A");zone(52,-52,76,-19,"#504A5A")
zone(-96,-60,96,-52,"#414855");zone(-94,-12.5,-76,12.5,"#305758");zone(76,-12.5,94,12.5,"#654D42")
for xx in range(-90,96,10):
    a=xy((xx,-60));b=xy((xx,60));path([a,b],"#4C5260",.48,"2 4")
for yy in range(-50,60,10):
    path([xy((-96,yy)),xy((96,yy))],"#505461",.48,"2 4")
floor_alias={"Tablero de mantenimiento":"#365D61","Subida exterior":"#456267","Rampa del patio":"#456267","Salida al punto":"#655A68"}
for p in A.PARTS:
    for prefix,col in floor_alias.items():
        if p['asset'].startswith(prefix) and p['tag']=="suelo":
            polygon([xy(pt) for pt in footprint(p)],col,"#839190",.8)
drawn_materials={"hormigón":"#879398","basamento":"#65747D","mineral":"#ACA799","acero":"#526673","chapa":"#7E8D92",
                "petróleo":"#6C9392","óxido":"#A58472","galva":"#869598"}
for p in sorted(A.PARTS,key=lambda q:q['p'][2]):
    if p['tag']=="suelo" or p["group"]==A.POINT or p['detail']:continue
    if not p['collide'] and (p['group']!=A.PLANT or not p['asset'].startswith('Repetidor')):continue
    sh=footprint(p)
    if len(sh)>=3:polygon([xy(pt) for pt in sh],drawn_materials.get(p['mat'],"#909B9D"),"#283640",.65)
cx,cy=xy((0,0));circ(cx,cy,9*S,"#37434D","#EBDBC3",3.8);circ(cx,cy,7.3*S,"none","#938D82",1.1)
for j in range(16):
    a=j*math.tau/16
    path([(cx+math.cos(a)*S*3.5,cy+math.sin(a)*S*3.5),(cx+math.cos(a)*S*7,cy+math.sin(a)*S*7)],"#65747A",1)
for name,co,dash in (("Canal","#BBA4DE","6 6"),("Galería","#83DDD0","12 5"),("Patio","#F1D1A0",None)):
    for pts in A.PATHS[name].values():
        pp=[xy(p) for p in pts]
        path(pp,"#27333B",5.2);path(pp,co,3.20,dash)
for sp in A.SPAWNS:
    px,py=xy(sp["pos"]);circ(px,py,4.4,"#72E5DA" if sp['team']=="A" else "#FFB275","#23323B",1)
for sign,letter,color in ((-1,"A","#80DFD6"),(1,"B","#FFC185")):
    px,py=xy((sign*86,7.8));rect(px-40,py-12,80,22,"#1D2B34");text(px,py+4.7,"SPAWN "+letter,14,color,600,"middle",.4,"Bahnschrift")
rect(cx-31,cy-11,62,22,"#26343F");text(cx,cy+5,"PUNTO",15,"#FFF1CC",600,"middle",.55,"Bahnschrift")
rect(X,Y,FW,FH,"none","#9C9F9E",1)
for x in (-90,-60,-30,0,30,60,90):
    px,_=xy((x,0));text(px,Y-9,str(x),11.5,"#AAB8BC",400,"middle",0,"Consolas")

sx=1330
text(sx,191,"RUTAS AL PUNTO",19,"#9AD8D0",600,tracking=1.8,font="Bahnschrift")
routecopy=[("Patio","0 m","#F1D1A0","Entrada directa entre las casetas.","Los mamparos ocultan los spawns."),
           ("Galería","+6 m","#83DDD0","Paso elevado con dos rampas","que desembocan junto al punto."),
           ("Canal","−4 m","#BBA4DE","Flanco bajo por el drenaje seco.","Dos subidas devuelven al patio.")]
for i,(key,level,col,t1,t2) in enumerate(routecopy):
    y=245+i*142
    path([(sx,y-9),(sx+33,y-9)],col,3.8,None if i==0 else ("12 5" if i==1 else "6 6"))
    text(sx+49,y,key,28,"#EEECE1",600,font="Bahnschrift")
    text(1748,y,level,22,col,500,"end",0,"Bahnschrift")
    for j,t in enumerate((t1,t2)):text(sx,y+29+j*24,t,18,"#BDC6C6")
    length=A.route_length(A.PATHS[key]["A"]);tm=length*A.STUD/A.SPEED
    measure=(f"{length:.1f} m   /   ≈ {tm:.1f} s").replace(".",",")
    text(sx,y+86,measure,17,col,500,font="Consolas")
    path([(sx,y+106),(1750,y+106)],"#43505B")
text(sx,680,"CAPTURA CENTRAL",18,"#9AD8D0",600,tracking=1.7,font="Bahnschrift")
for j,t in enumerate(("Un anillo de 18 m de diámetro.","Desde neutral, la captura tarda 6 s.","Con ambos dentro, se pausa el avance.")):
    text(sx,717+j*28,t,19,"#DDE0D9")
text(sx,835,"ESCALA DE LA PRUEBA",16,"#9AD8D0",600,tracking=1.7,font="Bahnschrift")
for j,t in enumerate(("Recorridos desde la aparición central","hasta el borde del anillo, a 22 studs/s.")):
    text(sx,868+j*26,t,17.5,"#BBC6C6")

py=989
text(X,py+1,"ESCALA",15,"#B7C2C2",600,tracking=1.30,font="Bahnschrift")
bx=X+88
for j in range(4):rect(bx+j*5*S,py-9,5*S,7,"#D7D4C0" if j%2==0 else "#697680")
for m in (0,10,20):text(bx+m*S,py+19,str(m)+(" m" if m==20 else ""),13,"#BFC6C3",400,"middle",0,"Consolas")
text(X+FW-20,py+1,"NORTE  +Y",15,"#DCE1D7",600,"end",1.2,"Bahnschrift")
nx=X+FW-5;polygon([(nx,py-15),(nx-5,py),(nx,py-3),(nx+5,py)],"#DCE1D7")
path([(59,1038),(1750,1038)],"#43505B")
text(59,1071,"Una unidad de Blender equivale a un metro.",17,"#AEBABA")
text(1750,1071,"Cinco apariciones por equipo",17,"#AEBABA",400,"end")
put('</svg>')
(Path(__file__).resolve().parent/"arena_planta.svg").write_text("".join(out),encoding="utf-8")
