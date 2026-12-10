"""Renders de revisión y reporte de mallas para cualquier modelo del juego.

    blender -b --factory-startup --python scripts/review_renders.py -- <modelo> [opciones]

<modelo>: .blend, .glb, .gltf o .fbx. Nunca se guarda ni se modifica el archivo.

Opciones:
    --out DIR          carpeta de salida (por defecto <carpeta del modelo>/_revision/<nombre>)
    --vistas N         vistas alrededor del modelo (por defecto 8), más una cenital
    --altura GRADOS    elevación de la órbita (por defecto 25)
    --res PX           lado de cada vista en píxeles (por defecto 640)
    --motor M          eevee (materiales) o workbench (geometría, más rápido). Por defecto eevee
    --objeto PREFIJO   solo encuadra y muestra las mallas cuyo nombre empieza así ("*texto": que lo contenga)
    --sin-render       solo el reporte de mallas
    --limite N         triángulos por malla antes de avisar. Por defecto, el tri_cap del
                       *_manifest.json junto al modelo, o el TRI_CAP de su exportador (.py en
                       esa carpeta o la de arriba); si no hay, 9000 (ESTANDARES_MAPAS §1).

Salida: vista_XX.png, cenital.png, hoja.png (todas las vistas juntas) y reporte.txt
(triángulos por malla, tamaño en metros y en studs, bordes abiertos y mallas sin material).
Más de 20000 triángulos en una malla es un error: Roblox no la importa.
Bordes abiertos no siempre es un fallo (planos, calcomanías, piezas apoyadas): mira los renders.
La órbita encuadra a partir de los vértices del modelo; idea tomada del "turntable" de blender-skills.
"""

import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

STUD = 0.28  # 1 stud = 0,28 m
ROBLOX_TRIS = 20000  # máximo de triángulos por MeshPart que acepta Roblox
DEFAULT_LIMIT = 9000  # estándar de FROST//ZERO v3 (ESTANDARES_MAPAS §1)


def manifest_cap(model):
    # El Aliviadero y Plaza Desvelo exportan con su propio tope (tri_cap en *_manifest.json)
    import glob
    import json

    for path in glob.glob(os.path.join(os.path.dirname(os.path.abspath(model)), "*manifest*.json")):
        try:
            with open(path, encoding="utf-8") as f:
                cap = json.load(f).get("tri_cap")
        except (OSError, ValueError, AttributeError):
            continue
        if isinstance(cap, int):
            return cap, os.path.basename(path)
    # sin manifest: el TRI_CAP del exportador, en la carpeta del modelo o en la de arriba
    import re

    here = os.path.dirname(os.path.abspath(model))
    for folder in (here, os.path.dirname(here)):
        for path in sorted(glob.glob(os.path.join(folder, "*.py"))):
            try:
                with open(path, encoding="utf-8", errors="ignore") as f:
                    m = re.search(r"^TRI_CAP\s*=\s*(\d+)", f.read(), re.M)
            except OSError:
                continue
            if m:
                return int(m.group(1)), os.path.basename(path)
    return None, None


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opts = {"vistas": 8, "altura": 25.0, "res": 640, "motor": "eevee", "objeto": "",
            "out": "", "render": True, "limite": 0, "modelo": ""}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--sin-render":
            opts["render"] = False
        elif a.startswith("--") and i + 1 < len(argv):
            key = a[2:]
            val = argv[i + 1]
            i += 1
            if key in ("vistas", "res", "limite"):
                opts[key] = int(val)
            elif key == "altura":
                opts[key] = float(val)
            elif key in ("motor", "objeto", "out"):
                opts[key] = val
            else:
                sys.exit(f"opción desconocida: {a}")
        else:
            opts["modelo"] = a
        i += 1
    if not opts["modelo"] or not os.path.isfile(opts["modelo"]):
        sys.exit("falta el modelo o no existe: " + str(opts["modelo"]))
    return opts


def load_model(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".blend":
        bpy.ops.wm.open_mainfile(filepath=path, load_ui=False)
        return
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=path)
    elif ext == ".fbx":
        if hasattr(bpy.ops.wm, "fbx_import"):
            try:
                bpy.ops.wm.fbx_import(filepath=path)
                return
            except Exception:
                pass
        bpy.ops.import_scene.fbx(filepath=path)
    else:
        sys.exit("formato no soportado: " + ext)


def target_meshes(prefix):
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH" and o.visible_get()]
    if prefix:
        # "*texto" busca el texto en cualquier parte del nombre (p. ej. "*PR_Pila" para un prop clonado)
        chosen = [o for o in meshes if (prefix[1:] in o.name if prefix.startswith("*") else o.name.startswith(prefix))]
        for o in meshes:
            if o not in chosen:
                o.hide_render = True
        meshes = chosen
    if not meshes:
        sys.exit("no hay mallas visibles que revisar")
    return meshes


def report(meshes, limit, out_dir):
    dg = bpy.context.evaluated_depsgraph_get()
    lines, total, over = [], 0, 0
    lo = Vector((math.inf,) * 3)
    hi = Vector((-math.inf,) * 3)
    for obj in sorted(meshes, key=lambda o: o.name.lower()):
        ev = obj.evaluated_get(dg)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        tris = len(me.loop_triangles)
        bm = bmesh.new()
        bm.from_mesh(me)
        # los GLB llegan con vértices partidos en cada arista dura: se unen antes de contar
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        open_edges = sum(1 for e in bm.edges if e.is_boundary)
        bm.free()
        ev.to_mesh_clear()
        for c in obj.bound_box:
            w = obj.matrix_world @ Vector(c)
            lo = Vector(map(min, lo, w))
            hi = Vector(map(max, hi, w))
        mats = [s.material for s in obj.material_slots if s.material]
        # las anclas son invisibles y en "XX__Material__n" el material lo pone el juego por nombre
        by_name = "__" in obj.name or "_Ancla_" in obj.name
        total += tris
        flags = []
        if tris > ROBLOX_TRIS:
            flags.append(f"SUPERA EL LÍMITE DE ROBLOX ({ROBLOX_TRIS})")
            over += 1
        elif tris > limit:
            flags.append(f"SUPERA {limit}")
            over += 1
        if open_edges:
            flags.append(f"{open_edges} bordes abiertos")
        if not mats and not by_name:
            flags.append("sin material")
        lines.append(f"{obj.name:<40} {tris:>7} tris  {' | '.join(flags)}")
    size = hi - lo
    head = [
        f"Mallas: {len(meshes)}   triángulos: {total}   mallas sobre el límite: {over}",
        "Tamaño (unidades de Blender): {:.2f} x {:.2f} x {:.2f}".format(*size),
        "  si son metros = {:.1f} x {:.1f} x {:.1f} studs".format(*(v / STUD for v in size)),
        "  si son studs  = {:.2f} x {:.2f} x {:.2f} m".format(*(v * STUD for v in size)),
        "Bordes abiertos: caras faltantes o planos sueltos; revisa si se ve a través (§4.3).",
        "",
    ]
    text = "\n".join(head + lines)
    print(text)
    with open(os.path.join(out_dir, "reporte.txt"), "w", encoding="utf-8") as f:
        f.write(text + "\n")
    return lo, hi


def setup_scene(engine, res):
    sc = bpy.context.scene
    wanted = ("BLENDER_WORKBENCH",) if engine == "workbench" else ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT")
    for eng in wanted:
        try:
            sc.render.engine = eng
            break
        except TypeError:
            continue
    if engine == "workbench":
        sh = sc.display.shading
        sh.light = "STUDIO"
        sh.color_type = "MATERIAL"
        sh.show_cavity = True
        sh.show_backface_culling = True  # las caras faltantes se ven como huecos
    else:
        try:
            sc.eevee.taa_render_samples = 24
        except Exception:
            pass
    sc.render.resolution_x = sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = False
    sc.render.image_settings.file_format = "PNG"
    try:
        sc.view_settings.view_transform = "AgX"
    except Exception:
        pass
    w = bpy.data.worlds.new("Revision")
    sc.world = w
    if w.node_tree is None:
        w.use_nodes = True
    bg = next((n for n in w.node_tree.nodes if n.type == "BACKGROUND"), None) if w.node_tree else None
    if bg:
        bg.inputs["Color"].default_value = (0.18, 0.19, 0.21, 1)
        bg.inputs["Strength"].default_value = 1.0
    for name, energy, rot in (("Clave", 3.5, (50, 0, -40)), ("Relleno", 1.2, (60, 0, 140)),
                              ("Contra", 2.0, (110, 0, 90))):
        light = bpy.data.lights.new("Rev_" + name, "SUN")
        light.energy = energy
        obj = bpy.data.objects.new("Rev_" + name, light)
        obj.rotation_euler = tuple(math.radians(v) for v in rot)
        sc.collection.objects.link(obj)


def world_points(meshes, center, cap=200000):
    import numpy as np

    dg = bpy.context.evaluated_depsgraph_get()
    parts = []
    for obj in meshes:
        ev = obj.evaluated_get(dg)
        me = ev.to_mesh()
        co = np.empty(len(me.vertices) * 3, dtype=np.float64)
        me.vertices.foreach_get("co", co)
        ev.to_mesh_clear()
        co = co.reshape(-1, 3)
        m = np.array(obj.matrix_world)
        parts.append(co @ m[:3, :3].T + m[:3, 3])
    pts = np.concatenate(parts) - np.array(center)
    if len(pts) > cap:
        pts = pts[:: len(pts) // cap + 1]
    return pts


def render_views(lo, hi, meshes, opts, out_dir):
    import numpy as np

    sc = bpy.context.scene
    center = (lo + hi) / 2
    radius = max((hi - lo).length / 2, 0.01)
    pts = world_points(meshes, center)
    cam_data = bpy.data.cameras.new("Rev_Cam")
    cam_data.lens = 50
    cam = bpy.data.objects.new("Rev_Cam", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam_data.sensor_fit = "HORIZONTAL"  # render cuadrado: el mismo ángulo en los dos ejes
    tan_full = math.tan(cam_data.angle_x / 2)
    tan_half = tan_full * 0.9  # 10 % de margen

    def fit(d, quat):
        # distancia mínima con la que todos los vértices caben, y desplazamiento de lente que los centra
        right = pts @ np.array(quat @ Vector((1, 0, 0)))
        up = pts @ np.array(quat @ Vector((0, 1, 0)))
        depth = pts @ np.array(d)  # hacia la cámara

        def span(dist):
            z = np.maximum(dist - depth, 1e-6)
            tx, ty = right / z, up / z
            return tx.min(), tx.max(), ty.min(), ty.max()

        a, b = float(depth.max()) + 1e-4, float(depth.max()) + radius * 20 + 1e-3
        for _ in range(40):
            mid = (a + b) / 2
            x0, x1, y0, y1 = span(mid)
            if max(x1 - x0, y1 - y0) / 2 <= tan_half:
                b = mid
            else:
                a = mid
        x0, x1, y0, y1 = span(b)
        return b, (x0 + x1) / 2 / (2 * tan_full), (y0 + y1) / 2 / (2 * tan_full)

    shots = []
    elev = math.radians(opts["altura"])
    n = max(opts["vistas"], 1)
    for k in range(n):
        az = 2 * math.pi * k / n - math.pi / 2  # vista_00 mira desde -Y (frente en Blender)
        d = Vector((math.cos(elev) * math.cos(az), math.cos(elev) * math.sin(az), math.sin(elev)))
        shots.append((f"vista_{k:02d}", d))
    shots.append(("cenital", Vector((0, -0.001, 1))))

    files = []
    for name, d in shots:
        quat = (-d).to_track_quat("-Z", "Y")
        dist, cam_data.shift_x, cam_data.shift_y = fit(d, quat)
        cam.location = center + d * dist
        cam.rotation_euler = quat.to_euler()
        cam_data.clip_start = max(dist - radius * 1.5, dist * 0.01)
        cam_data.clip_end = dist + radius * 1.5
        path = os.path.join(out_dir, name + ".png")
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        files.append(path)
        print("render", path, "dist=%.2f" % dist)
    contact_sheet(files, out_dir, opts["res"])


def contact_sheet(files, out_dir, res):
    import numpy as np

    cols = min(len(files), 3 if len(files) <= 9 else 4)
    rows = math.ceil(len(files) / cols)
    sheet = np.full((rows * res, cols * res, 4), 0.1, dtype=np.float32)
    sheet[..., 3] = 1
    for i, path in enumerate(files):
        img = bpy.data.images.load(path)
        if img.size[0] != res or img.size[1] != res:
            bpy.data.images.remove(img)
            continue
        px = np.empty(res * res * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        bpy.data.images.remove(img)
        r, c = divmod(i, cols)
        y0 = (rows - 1 - r) * res  # los píxeles de Blender empiezan abajo
        sheet[y0:y0 + res, c * res:(c + 1) * res] = px.reshape(res, res, 4)
    out = bpy.data.images.new("Rev_Hoja", cols * res, rows * res, alpha=True)
    out.pixels.foreach_set(sheet.ravel())
    out.filepath_raw = os.path.join(out_dir, "hoja.png")
    out.file_format = "PNG"
    out.save()
    print("hoja", out.filepath_raw)


def main():
    opts = parse_args()
    model = os.path.abspath(opts["modelo"])
    stem = os.path.splitext(os.path.basename(model))[0]
    out_dir = os.path.abspath(opts["out"] or os.path.join(os.path.dirname(model), "_revision", stem))
    os.makedirs(out_dir, exist_ok=True)
    load_model(model)
    meshes = target_meshes(opts["objeto"])
    limit, source = opts["limite"], "--limite"
    if not limit:
        limit, source = manifest_cap(model)
        if not limit:
            limit, source = DEFAULT_LIMIT, "estándar FROST//ZERO v3"
    print(f"Límite por malla: {limit} ({source})")
    lo, hi = report(meshes, limit, out_dir)
    if opts["render"]:
        setup_scene(opts["motor"], opts["res"])
        render_views(lo, hi, meshes, opts, out_dir)
    print("REVISION_OK", out_dir)


main()
