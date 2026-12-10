from pathlib import Path
import itertools
import math
import xml.etree.ElementTree as ET
import arena_layout as A

HERE=Path(__file__).resolve().parent
DEST=HERE.parent/"outputs"/"El_Aliviadero_5v5.rbxlx"
root=ET.Element("roblox",{"xmlns:xmime":"http://www.w3.org/2005/05/xmlmime",
    "xmlns:xsi":"http://www.w3.org/2001/XMLSchema-instance","version":"4"})
for s in ("null","nil"):ET.SubElement(root,"External").text=s
ids=itertools.count(1)
def item(parent,kind,name):
    o=ET.SubElement(parent,"Item",{"class":kind,"referent":"RBX%06d"%next(ids)})
    ET.SubElement(o,"Properties")
    prop(o,"string","Name",name)
    return o
def prop(o,typ,n,v=None):
    p=ET.SubElement(o.find("Properties"),typ,{"name":n})
    if v is not None:p.text=str(v)
    return p
def bprop(o,n,v):return prop(o,"bool",n,"true" if v else "false")
def outvec(v):return (v[0],v[2],-v[1])
def posvec(v):return A.scale(outvec(v),A.STUD)
def vec(o,n,v):
    el=prop(o,"Vector3",n)
    for k,x in zip("XYZ",v):ET.SubElement(el,k).text="%.8g"%x
    return el
def frame(o,n,p,right,up,back):
    q=prop(o,"CoordinateFrame",n)
    for k,x in zip("XYZ",p):ET.SubElement(q,k).text="%.9g"%x
    for i in range(3):
        for j,d in enumerate((right,up,back)):
            ET.SubElement(q,"R%d%d"%(i,j)).text="%.9g"%d[i]
def rgbhex(h):return (255<<24)+int(h,16)
def colour(o,n,h):
    el=prop(o,"Color3",n)
    for i,c in enumerate("RGB"):ET.SubElement(el,c).text=str(int(h[i*2:i*2+2],16)/255)
def udim(o,n,sx,ox,sy,oy):
    el=prop(o,"UDim2",n)
    for k,v in zip(("XS","XO","YS","YO"),(sx,ox,sy,oy)):ET.SubElement(el,k).text=str(v)
def part_properties(o,pos,dims,basis,mat,kind="box",coll=True,alpha=0):
    u,v,w=[outvec(b) for b in basis]
    if kind=="cyl":
        ax=(w,u,v);size=(dims[2],dims[0],dims[1])
    else:
        ax=(u,w,A.scale(v,-1));size=(dims[0],dims[2],dims[1])
    frame(o,"CFrame",posvec(pos),*ax);vec(o,"size",A.scale(size,A.STUD))
    bprop(o,"Anchored",True);bprop(o,"CanCollide",coll);bprop(o,"CanQuery",coll);bprop(o,"CanTouch",False)
    bprop(o,"CastShadow",alpha==0 and mat not in ("cian","ámbar","magenta","blanco","violeta","lámpara","led"))
    prop(o,"float","Transparency",alpha)
    prop(o,"Color3uint8","Color3uint8",rgbhex(A.MATS[mat][0]))
    prop(o,"token","Material",A.MATS[mat][4])
    prop(o,"token","TopSurface",0);prop(o,"token","BottomSurface",0)
    if o.get("class")=="Part":prop(o,"token","shape",2 if kind=="cyl" else 1)


ws=item(root,"Workspace","Workspace")
prop(ws,"float","FallenPartsDestroyHeight",-180)
teams=item(root,"Teams","Teams")
for name,clr in (("A - Cian",23),("B - Ambar",106)):
    team=item(teams,"Team",name);prop(team,"int","TeamColor",clr);bprop(team,"AutoAssignable",True)
starter=item(root,"StarterPlayer","StarterPlayer");prop(starter,"float","CharacterWalkSpeed",A.SPEED)
lighting=item(root,"Lighting","Lighting")
prop(lighting,"float","ClockTime",17.85);prop(lighting,"float","Brightness",2.05)
prop(lighting,"float","EnvironmentDiffuseScale",.42)
colour(lighting,"Ambient","626479");colour(lighting,"OutdoorAmbient","84849A")
bprop(lighting,"GlobalShadows",True)
map_model=item(ws,"Model","ElAliviadero")
keys=("ObraCivil","Patio","GaleriaNorte","CanalDePurga","SpawnA","SpawnB","PuntoCentral","Compuertas")
groups={g:item(map_model,"Model",n) for g,n in zip(A.GROUPS,keys)}
assets={}; counts={}
for p in A.PARTS:
    if p['detail']:continue
    k=(p['group'],p['asset'])
    if k not in assets:assets[k]=item(groups[p['group']],"Model",p['asset'])
    counts[k]=counts.get(k,0)+1
    o=item(assets[k],"Part",f"{counts[k]:03d} {p['mat']}")
    part_properties(o,p['p'],p['d'],p['basis'],p['mat'],p['kind'],p['collide'],1 if p['tag']=='solo_colision' else 0)
for sp in A.SPAWNS:
    left=sp['team']=="A";col=23 if left else 106
    o=item(groups[A.WEST if left else A.EAST],"SpawnLocation",f"Spawn_{sp['team']}_{sp['index']:02}")
    part_properties(o,(sp['pos'][0],sp['pos'][1],.012),(2.18,1.72,.10),A.yaw(-math.pi/2 if left else math.pi/2),
                    "cian" if left else "magenta",coll=True,alpha=1)
    bprop(o,"Neutral",False);bprop(o,"Enabled",True);bprop(o,"AllowTeamChangeOnTouch",False)
    prop(o,"int","Duration",1);prop(o,"int","TeamColor",col)
zone=item(groups[A.POINT],"Part","Volumen")
part_properties(zone,(0,0,2),(2*A.RADIUS,2*A.RADIUS,4),A.ID,"blanco",coll=False,alpha=1)


# World signage is physically attached and needs no external image IDs.
for label in A.LABELS:
    n=outvec(label["normal"]);back=A.scale(n,-1)
    if abs(n[1])>.90:right,up=(1,0,0),(0,0,1)
    else:right=A.unit(A.cross((0,1,0),back));up=A.cross(back,right)
    h=label['size']*1.45;w=max(h,label['size']*.88*len(label['text']))
    o=item(groups[label['group']],"Part","Rótulo "+label['text'])
    frame(o,"CFrame",posvec(label['pos']),right,up,back);vec(o,"size",A.scale((w,h,.01),A.STUD))
    for key,val in (("Anchored",True),("CanCollide",False),("CanQuery",False),("CanTouch",False),("CastShadow",False)):bprop(o,key,val)
    prop(o,"float","Transparency",1)
    ui=item(o,"SurfaceGui","Serigrafía");prop(ui,"token","Face",5);bprop(ui,"AlwaysOnTop",False)
    prop(ui,"token","SizingMode",1);prop(ui,"float","PixelsPerStud",32)
    label_obj=item(ui,"TextLabel","Rótulo");udim(label_obj,"Size",1,0,1,0);bprop(label_obj,"TextScaled",True)
    prop(label_obj,"float","BackgroundTransparency",1)
    face=ET.SubElement(label_obj.find("Properties"),"Font",{"name":"FontFace"})
    ET.SubElement(ET.SubElement(face,"Family"),"url").text="rbxasset://fonts/families/RobotoCondensed.json"
    ET.SubElement(face,"Weight").text="700";ET.SubElement(face,"Style").text="Normal"
    prop(label_obj,"string","Text",label['text']);colour(label_obj,"TextColor3",A.MATS[label['color']][0])


# Work lights: an invisible holder whose front face points along the beam, with a soft SpotLight.
for n,L in enumerate(A.LIGHTS,1):
    o=item(groups[L['group']],"Part","Luz %02d %s"%(n,L['name']))
    look=A.unit(outvec(L['dir']));back=A.scale(look,-1)
    ref=(0,0,1) if abs(look[1])>.95 else (0,1,0)
    right=A.unit(A.cross(ref,back));up=A.cross(back,right)
    frame(o,"CFrame",posvec(L['pos']),right,up,back);vec(o,"size",(.4,.4,.4))
    for key,val in (("Anchored",True),("CanCollide",False),("CanQuery",False),("CanTouch",False),("CastShadow",False)):bprop(o,key,val)
    prop(o,"float","Transparency",1)
    sl=item(o,"SpotLight","Luz");prop(sl,"token","Face",5);prop(sl,"float","Angle",L['angle'])
    prop(sl,"float","Brightness",round(L['power']/120,2));prop(sl,"float","Range",round(L['range']*A.STUD,1))
    colour(sl,"Color",L['color']);bprop(sl,"Shadows",False);bprop(sl,"Enabled",True)


camera=item(ws,"Camera","Camera")
loc=posvec((0,-146,143));look=posvec((0,0,2));back=A.unit(A.sub(loc,look))
right=A.unit(A.cross((0,1,0),back));up=A.cross(back,right)
frame(camera,"CFrame",loc,right,up,back);frame(camera,"Focus",look,(1,0,0),(0,1,0),(0,0,1))
prop(ws,"Ref","CurrentCamera",camera.get("referent"))
svc=item(root,"ServerScriptService","ServerScriptService")
server=item(svc,"Script","ControlDelAliviadero")
prop(server,"ProtectedString","Source",(HERE/"arena_server.lua").read_text(encoding='utf-8'))
module=item(server,"ModuleScript","Dominio")
prop(module,"ProtectedString","Source",(HERE/"capture_rules.lua").read_text(encoding='utf-8'))
seconds=item(server,"NumberValue","SegundosDeCaptura");prop(seconds,"double","Value",6)


DEST.parent.mkdir(exist_ok=True)
ET.ElementTree(root).write(DEST,encoding="utf-8",xml_declaration=True)
parsed=ET.parse(DEST).getroot()
def get(o,n):return o.find("Properties/*[@name='"+n+"']").text
spawns=parsed.findall(".//Item[@class='SpawnLocation']");ts=parsed.findall(".//Item[@class='Team']")
assert len(ts)==2 and len(spawns)==10
assert {get(t,"TeamColor"):sum(get(s,"TeamColor")==get(t,"TeamColor") for s in spawns) for t in ts}=={"23":5,"106":5}
assert all(get(s,"Neutral")=="false" and get(s,"Anchored")=="true" for s in spawns)
assert all(get(t,"AutoAssignable")=="true" for t in ts)
assert len(parsed.findall(".//Item[@class='Script']"))==1
assert len(parsed.findall(".//Item[@class='ModuleScript']"))==1
assert len([o for o in parsed.findall(".//Item") if get(o,"Name")=="Volumen"])==1
assert counts[(A.POINT,"Corona neutra")]==48
assert len(parsed.findall(".//Item[@class='SpotLight']"))==len(A.LIGHTS)
print("PLACE_OK",len(parsed.findall(".//Item[@class='Part']")),"parts, 5 + 5 spawns, 1 circular objective")
