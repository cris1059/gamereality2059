from pathlib import Path
import sys, json, math
from collections import defaultdict
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

work=Path(__file__).resolve().parent
sys.path.insert(0,str(work))
import arena_layout as A
import mapgeo as G
out=work.parent/"outputs"
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene;sc.name="El Aliviadero · Desborde (demo)"
sc.unit_settings.system="METRIC";sc.unit_settings.length_unit="METERS"
def newcol(n):
    c=bpy.data.collections.new(n);sc.collection.children.link(c);return c
cols={n:newcol(n) for n in A.GROUPS}
cols[A.PROP_GROUP]=newcol(A.PROP_GROUP)   # v5: una copia de cada prop clonado, en el origen
cols[A.PROP_GROUP].hide_render=True
marks=newcol("09 · Volumen de captura y diez apariciones")
views=newcol("10 · Cámaras y luz")
def linear(s):
    vals=[int(s[j:j+2],16)/255 for j in (0,2,4)]
    return tuple(v/12.92 if v<.04045 else ((v+.055)/1.055)**2.4 for v in vals)
materials={}
for name,(color,metal,rough,em,_) in A.MATS.items():
    m=bpy.data.materials.new(name.capitalize());m.diffuse_color=(*linear(color),1);m.use_nodes=True
    tree=m.node_tree;nodes=tree.nodes;link=tree.links.new;shader=nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value=m.diffuse_color
    shader.inputs["Metallic"].default_value=metal;shader.inputs["Roughness"].default_value=rough
    if em:
        shader.inputs["Emission Color"].default_value=m.diffuse_color;shader.inputs["Emission Strength"].default_value=em
    elif name not in ("vidrio","marfil"):
        geom=nodes.new("ShaderNodeNewGeometry");geom.location=(-660,-70)
        noise=nodes.new("ShaderNodeTexNoise");noise.location=(-445,-60);noise.inputs["Scale"].default_value=1.9
        noise.inputs["Detail"].default_value=4.3;link(geom.outputs['Position'],noise.inputs['Vector'])
        cr=nodes.new("ShaderNodeValToRGB");cr.location=(-210,105)
        cr.color_ramp.elements[0].color=(*(v*.64 for v in m.diffuse_color[:3]),1)
        cr.color_ramp.elements[1].color=(*(min(1,v*1.20) for v in m.diffuse_color[:3]),1)
        link(noise.outputs['Fac'],cr.inputs['Fac']);link(cr.outputs['Color'],shader.inputs['Base Color'])
        bump=nodes.new("ShaderNodeBump");bump.location=(-140,-145);bump.inputs['Distance'].default_value=.035
        bump.inputs['Strength'].default_value=.20;link(noise.outputs['Fac'],bump.inputs['Height']);link(bump.outputs['Normal'],shader.inputs["Normal"])
    materials[name]=m


cube_verts=[(x,y,z) for z in (-.5,.5) for x,y in ((-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5))]
cube_faces=[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
def mesh_data(p):
    if p['kind']=='mesh':
        return p['verts'],p['faces']
    if p['kind']=='cyl':
        n=96 if p['d'][0]>14 else 32 if p['d'][0]>1 else 16
        verts=[(.5*math.cos(i*math.tau/n),.5*math.sin(i*math.tau/n),z) for z in (-.5,.5) for i in range(n)]
        faces=[tuple(reversed(range(n))),tuple(range(n,2*n))]
        faces.extend((j,(j+1)%n,(j+1)%n+n,j+n) for j in range(n))
    else:verts,faces=cube_verts,cube_faces
    vs=[tuple(p['p'][k]+sum(v[j]*p['d'][j]*p['basis'][j][k] for j in range(3)) for k in range(3)) for v in verts]
    return vs,faces


by=defaultdict(list); collision_v=[];collision_f=[]
for p in A.PARTS+A.PROP_PARTS:
    if p['tag']=='solo_colision':
        # Invisible collision (railing slabs): only in the route check, no mesh.
        vs,fs=mesh_data(p);offset=len(collision_v);collision_v.extend(vs)
        collision_f.extend(tuple(offset+k for k in f) for f in fs)
        continue
    # v5: las piezas de perfil (mapgeo) van en su propio objeto: ya llevan sus chaflanes, no se biselan
    by[p['group'],p['asset'],p['kind']=='mesh'].append(p)
for (group,name,profiled),parts in by.items():
    verts=[];faces=[];slots=[];matnames=[]
    for p in parts:
        vs,fs=mesh_data(p);offset=len(verts);verts.extend(vs)
        faces.extend(tuple(offset+k for k in f) for f in fs)
        if p['mat'] not in matnames:matnames.append(p['mat'])
        slots.extend([matnames.index(p['mat'])]*len(fs))
        if p['collide']:
            offset=len(collision_v);collision_v.extend(vs)
            collision_f.extend(tuple(offset+k for k in f) for f in fs)
    mid=tuple((min(v[k] for v in verts)+max(v[k] for v in verts))/2 for k in range(3))
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata([A.sub(v,mid) for v in verts],[],faces)
    for m in matnames:mesh.materials.append(materials[m])
    mesh.polygons.foreach_set('material_index',slots);mesh.update()
    ob=bpy.data.objects.new(name+(" · perfil" if profiled and group!=A.PROP_GROUP else ""),mesh)
    cols[group].objects.link(ob);ob.location=mid
    if profiled:
        # liso en las curvas (tornos), vivo en las aristas de más de 32° (chaflanes, alas, molduras)
        mesh.polygons.foreach_set('use_smooth',[True]*len(mesh.polygons))
        mesh.set_sharp_from_angle(angle=math.radians(32));mesh.update()
    elif not any(p['tag'] in ('suelo','anillo') for p in parts) and len(parts)<110:
        bevel=ob.modifiers.new('Cantos de fabricación','BEVEL');bevel.width=.036;bevel.segments=2
        bevel.limit_method='ANGLE';bevel.angle_limit=.7;bevel.harden_normals=True
        norm=ob.modifiers.new('Normales de superficie','WEIGHTED_NORMAL');norm.keep_sharp=True
    ob["Sector"]=group
    if group==A.PROP_GROUP:ob["PropKind"]=name
# Signage typeface: Bahnschrift (DIN 1451, the German road and plant signage standard), emboldened
# with a curve offset so it reads as painted lettering; falls back to Blender's font elsewhere.
import os
_ttf=os.path.join(os.environ.get("WINDIR","C:/Windows"),"Fonts","bahnschrift.ttf")
SIGN_FONT=bpy.data.fonts.load(_ttf) if os.path.isfile(_ttf) else None
for item in A.LABELS:
    font=bpy.data.curves.new("Stencil "+item["text"],'FONT');font.body=item['text'];font.size=item['size']
    font.align_x='CENTER';font.align_y='CENTER';font.extrude=.0015
    if SIGN_FONT:font.font=SIGN_FONT
    font.offset=item['size']*.012  # more than ~.015 closes counters (A loses its bar);font.space_character=1.06
    obj=bpy.data.objects.new(item["asset"]+" · rótulo",font);cols[item['group']].objects.link(obj)
    obj.location=item["pos"]
    if item["normal"]!=(0,0,1):obj.rotation_euler=Vector(item['normal']).to_track_quat('Z','Y').to_euler()
    font.materials.append(materials[item['color']])


def marker(name,pos,kind):
    ob=bpy.data.objects.new(name,None);marks.objects.link(ob);ob.location=pos;ob.empty_display_type=kind;return ob
for sp in A.SPAWNS:
    o=marker(f"Spawn {sp['team']} · {sp['index']:02}",sp['pos'],'SINGLE_ARROW')
    o.rotation_euler=Vector(sp['forward']).to_track_quat('Z','Y').to_euler();o.empty_display_size=1.7
    o["Equipo"]=sp['team'];o["Plaza"]=sp['index']
p=dict(kind='cyl',d=(18,18,4),p=(0,0,2),basis=A.ID)
vs,fs=mesh_data(p);me=bpy.data.meshes.new("Volumen de control • R9");me.from_pydata(vs,[],fs);me.update()
volume=bpy.data.objects.new("Punto único • radio 9 m / altura 4 m",me);marks.objects.link(volume)
volume.display_type='WIRE';volume.hide_render=True;volume.hide_set(True)
volume['Radio (m)']=9;volume['Cota del suelo (m)']=0


yard=newcol("11 · Luces de patio")
for L in A.LIGHTS:
    d=bpy.data.lights.new(L['name'],'SPOT');d.energy=L['power'];d.color=linear(L['color'])
    d.spot_size=math.radians(L['angle']);d.spot_blend=.85;d.shadow_soft_size=.12
    o=bpy.data.objects.new(L['name'],d);yard.objects.link(o);o.location=L['pos']
    o.rotation_euler=Vector(L['dir']).to_track_quat('-Z','Y').to_euler()
    o["Alcance (m)"]=L['range']


def cam(n,pos,look,lens=37,ortho=None):
    d=bpy.data.cameras.new(n);o=bpy.data.objects.new(n,d);views.objects.link(o)
    o.location=pos;o.rotation_euler=(Vector(look)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    d.lens=lens;d.clip_end=4000;d.display_size=3
    if ortho:d.type='ORTHO';d.ortho_scale=ortho
    return o
main=cam("01 · Planta oblicua",(0,-169,156),(0,1.8,2.3),42,210)
top=cam("02 · Planta ortográfica",(0,0,240),(0,0,0),38,211);top.rotation_euler=(0,0,0)
cam("03 · Desde el patio",(-29,-9,2),(.9,2,1.7),23)
cam("04 · Desde el canal",(36,-35.3,-2.25),(0,-23.5,.3),24)
sc.camera=main
world=bpy.data.worlds.new("Polvo de la cuenca");world.use_nodes=True
world.node_tree.nodes['Background'].inputs[0].default_value=(*linear('A2A1C7'),1)
world.node_tree.nodes['Background'].inputs[1].default_value=.46;sc.world=world
for n,rot,energy,color in (("Ocaso",(58,-43,-39),3,(1,.76,.63)),("Relleno frío",(38,33,138),1.2,(.66,.78,1))):
    d=bpy.data.lights.new(n,'SUN');d.energy=energy;d.color=color;d.angle=math.radians(11)
    o=bpy.data.objects.new(n,d);views.objects.link(o);o.location=(0,0,35);o.rotation_euler=[math.radians(v) for v in rot]
for name,power,col,p in (("A · Baliza",880,(.19,.82,1),(-86,0,5.5)),("B · Baliza",880,(1,.46,.16),(86,0,5.5)),
                         ("Control · Luz cenital",1500,(1,.89,.70),(0,0,9))):
    d=bpy.data.lights.new(name,'AREA');d.energy=power;d.color=col;d.shape='DISK';d.size=12
    o=bpy.data.objects.new(name,d);views.objects.link(o);o.location=p
sc.render.engine='CYCLES';sc.cycles.samples=32;sc.cycles.use_denoising=True
sc.render.resolution_x=1600;sc.render.resolution_y=1000;sc.render.resolution_percentage=100
sc.view_settings.view_transform='AgX'
for a in bpy.context.screen.areas:
    if a.type=='VIEW_3D':
        v=a.spaces.active;v.shading.color_type='MATERIAL';v.shading.light='STUDIO'
        v.shading.show_shadows=True;v.shading.show_cavity=True;v.shading.cavity_type='WORLD'
        v.shading.cavity_valley_factor=1.2;v.clip_end=4000;v.clip_start=.03
        v.overlay.show_floor=False;v.overlay.show_axis_x=False;v.overlay.show_axis_y=False;v.overlay.show_extras=False
        v.region_3d.view_rotation=main.rotation_euler.to_quaternion();v.region_3d.view_location=(0,0,1);v.region_3d.view_distance=184
        v.region_3d.view_perspective='ORTHO'


# A character-sized sweep checks the geometry shared with the Studio place, including every ramp seam.
bvh=BVHTree.FromPolygons(collision_v,collision_f,all_triangles=False)
errors=[];checked=0
for route,teams in A.PATHS.items():
    for team,pts in teams.items():
        ordered=list(A.samples(pts))
        for j,p in enumerate(ordered):
            direction=Vector(ordered[min(j+1,len(ordered)-1)])-Vector(ordered[max(0,j-1)])
            side=Vector((-direction.y,direction.x,0)).normalized()
            for offset in (0,-.44,.44):
                current=Vector(p)+offset*side
                floor,n,_,_=bvh.ray_cast(current+Vector((0,0,.50)),Vector((0,0,-1)),1.05)
                if floor is None or n.z<.83 or abs(floor.z-current.z)>.24:
                    errors.append((route,team,"suelo",tuple(round(v,2) for v in current)))
                    continue
                start=floor+Vector((0,0,.10))
                if bvh.ray_cast(start,Vector((0,0,1)),1.82)[0] is not None:
                    errors.append((route,team,"paso",tuple(round(v,2) for v in current)))
                checked+=1
for sp in A.SPAWNS:
    root=Vector(sp['pos'])+Vector((0,0,1.60))
    for start in (Vector((0,0,1.67)),Vector((sp['pos'][0]*-.99,0,1.67))):
        delta=root-start
        if bvh.ray_cast(start,delta.normalized(),delta.length-.5)[0] is None:
            errors.append(("vista",sp['team'],sp['index']))
assert not errors, (len(errors),errors[:18])


# v5 · Nada flota (ESTANDARES_MAPAS §4.1): cada pieza visible es una caja; las que no llegan al suelo por una
# cadena de contactos salen en hq/roblox/_revision/flotantes.json. Los props se comprueban por dentro (su copia en el
# origen) y cada colocación cuenta como una pieza con su caja girada.
def part_box(p):
    vs,_=mesh_data(p)
    return [min(v[k] for v in vs) for k in range(3)],[max(v[k] for v in vs) for k in range(3)]
def label_box(item):
    n=item['normal'];w=len(item['text'])*item['size']*.62/2;h=item['size']/2;t=.02
    x,y,z=item['pos']
    if abs(n[2])>.5:return [x-w,y-h,z-t],[x+w,y+h,z+t]
    if abs(n[0])>.5:return [x-t,y-w,z-h],[x+t,y+w,z+h]
    return [x-w,y-t,z-h],[x+w,y+t,z+h]
check=G.FloatCheck(.04)
for p in A.PARTS:
    if p['tag']=='solo_colision':continue
    lo,hi=part_box(p);check.add(lo,hi,p['asset'],p['tag']=='suelo')
for item in A.LABELS:
    lo,hi=label_box(item);check.add(lo,hi,"rótulo "+item['text'])
floating=[]
for kind,info in A.PROPS.items():
    mine=[p for p in A.PROP_PARTS if p['asset']==kind]
    inner=G.FloatCheck(.04);boxes=[part_box(p) for p in mine]
    for lo,hi in boxes:inner.add(lo,hi,kind,lo[2]<=.01)
    floating+=[dict(f,prop=kind) for f in inner.run(title="prop "+kind)]
    lo=[min(b[0][k] for b in boxes) for k in range(3)];hi=[max(b[1][k] for b in boxes) for k in range(3)]
    for pl in info['place']:check.add_rotated(lo,hi,pl['x'],pl['y'],pl['z'],pl['yaw'],"prop "+kind)
floating+=check.run(str(work.parent/"hq"/"roblox"/"_revision"/"flotantes.json"))
# v9.1 · Extremos de tubo al aire: un contacto lateral basta para no "flotar", así que un tubo que roza una pared
# pasaba aunque acabase cortado en el aire (líneas de impulsión a 1 m del suelo, colector cortado en los pasos).
# Cada extremo de un tubo largo debe entrar en otra pieza (otro tubo, un macizo, un muro o el suelo).
def _dot(a,b):return sum(x*y for x,y in zip(a,b))
def _inside(q,p,tol=.03):
    if p['kind']=='mesh':
        vs=p['verts'];return all(min(v[k] for v in vs)-tol<=q[k]<=max(v[k] for v in vs)+tol for k in range(3))
    r=[q[k]-p['p'][k] for k in range(3)]
    return all(abs(_dot(r,p['basis'][i]))<=p['d'][i]/2+tol for i in range(3))
open_ends=[]
for i,p in enumerate(A.PARTS):
    if p['kind']!='cyl' or p['tag']=='solo_colision' or p['d'][2]<1.0 or p['d'][2]<1.5*p['d'][0]:continue
    ax=p['basis'][2]
    for sg in (-1,1):
        q=[p['p'][k]+sg*ax[k]*(p['d'][2]/2+.06) for k in range(3)]
        if not any(_inside(q,o) for j,o in enumerate(A.PARTS) if j!=i):
            open_ends.append((p['asset'],tuple(round(p['p'][k]+sg*ax[k]*p['d'][2]/2,2) for k in range(3))))
print("EXTREMOS DE TUBO AL AIRE",len(open_ends))
assert not open_ends,open_ends[:12]
if floating:
    import json as _json
    (work.parent/"hq"/"roblox"/"_revision").mkdir(parents=True,exist_ok=True)
    (work.parent/"hq"/"roblox"/"_revision"/"flotantes.json").write_text(_json.dumps(floating,ensure_ascii=False,indent=1),encoding="utf-8")
sc["Dimensiones (m)"]="%d × %d"%(A.LENGTH,A.WIDTH)
sc["Objetivo"]="Un punto central Ø 18 m; diez apariciones"
sc["Rutas verificadas"]="Tres por lateral; galería +6 m, patio 0 m, canal −4 m"
guide=bpy.data.texts.new("El Aliviadero · orientación")
guide.write("EL ALIVIADERO\nCota Muerta · Control 5v5\n\n"
"Norte +Y. Una unidad equivale a un metro. El anillo central mide 18 m de diámetro.\n"
"Los dos mamparos dividen cada salida hacia el norte o hacia el sur. La galería y el canal tienen dos conexiones interiores con el punto.\n"
"La colección 09 reúne las diez apariciones y el volumen de control. El volumen está oculto en la vista inicial y en el render.\n"
"En la versión de Roblox, ambos equipos dentro del punto ponen la captura en disputa.\n")
bpy.context.view_layer.update()
bpy.context.preferences.filepaths.save_version=0
out.mkdir(exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=str(out/"Aliviadero_Desborde.blend"),compress=True)
print("ARENA_GEOMETRY_OK",checked,"samples;",len(A.SPAWNS),"spawns;",len(bpy.data.meshes),"meshes")
