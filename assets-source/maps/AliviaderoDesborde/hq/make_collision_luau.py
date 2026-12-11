# El Aliviadero: collision layer as Luau data, for building it inside an existing place.
#   python make_collision_luau.py
# Open Cloud does not take .rbxmx as a Model, so the layer is rebuilt in Studio from this data.
# Reads roblox/AD_Colision.rbxmx and writes roblox/AD_ColisionData.luau, a ModuleScript-style table:
#   parts  = { {group, name, shape, material, x, y, z, sx, sy, sz, [r00 .. r22]} , ... }  (studs, map origin)
#   lights = { {name, x, y, z, r00 .. r22, angle, brightness, range, "RRGGBB"} , ... }
# Kept: every colliding part (invisible in game), the capture ring segments (visible neon), the capture
# volume, the ten spawn markers and the work-light holders. Pure decoration is left to the HQ meshes.
import math
import json
import os
import re
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "roblox", "AD_Colision.rbxmx")
DST = os.path.join(HERE, "roblox", "AD_ColisionData.luau")
MATERIAL = {816: "Concrete", 1088: "Metal", 272: "SmoothPlastic", 288: "Neon", 1056: "DiamondPlate", 256: "Plastic"}


def prop(item, name):
    return item.find("Properties/*[@name='%s']" % name)


def num(v):
    s = ("%.3f" % v).rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def frame(item):
    cf = prop(item, "CFrame")
    p = [float(cf.find(k).text) for k in "XYZ"]
    r = [float(cf.find("R%d%d" % (i, j)).text) for i in range(3) for j in range(3)]
    return p, r


def path_names(item, parents):
    names = []
    node = parents.get(item)
    while node is not None and node.get("class") == "Model":
        names.append(prop(node, "Name").text)
        node = parents.get(node)
    return names


root = ET.parse(SRC).getroot()
parents = {c: p for p in root.iter() for c in p}
parts, lights = [], []
for item in root.iter("Item"):
    if item.get("class") != "Part":
        continue
    name = prop(item, "Name").text
    owners = path_names(item, parents)
    collide = prop(item, "CanCollide").text == "true"
    light = item.find("Item[@class='SpotLight']")
    p, r = frame(item)
    if light is not None:
        c = prop(light, "Color")
        hexcol = "".join("%02X" % round(float(c.find(k).text) * 255) for k in "RGB")
        lights.append("{%s}" % ", ".join(['"%s"' % name] + [num(v) for v in p + r] + [
            num(float(prop(light, "Angle").text)), num(float(prop(light, "Brightness").text)),
            num(float(prop(light, "Range").text)), '"%s"' % hexcol]))
        continue
    if collide:
        group = "Colision"
    elif "Corona neutra" in owners:
        group = "Corona"
    elif name == "Volumen":
        group = "Volumen"
    elif name.startswith("Spawn_"):
        group = "Spawns"
    else:
        continue
    size = prop(item, "size")
    s = [float(size.find(k).text) for k in "XYZ"]
    shape = prop(item, "shape")
    cyl = shape is not None and shape.text == "2"
    mat = MATERIAL.get(int(prop(item, "Material").text), "Concrete")
    row = ['"%s"' % group, '"%s"' % name.replace('"', ""), '"%s"' % ("C" if cyl else "B"), '"%s"' % mat] + \
          [num(v) for v in p + s]
    if any(abs(a - b) > 1e-6 for a, b in zip(r, (1, 0, 0, 0, 1, 0, 0, 0, 1))):
        row += [num(v) for v in r]
    parts.append("{%s}" % ", ".join(row))

with open(DST, "w", encoding="utf-8", newline="\n") as f:
    f.write("-- GENERADO por hq/make_collision_luau.py desde AD_Colision.rbxmx. Studs, origen = centro del patio.\n")
    f.write("return {\n\tparts = {\n")
    for row in parts:
        f.write("\t\t%s,\n" % row)
    f.write("\t},\n\tlights = {\n")
    for row in lights:
        f.write("\t\t%s,\n" % row)
    f.write("\t},\n}\n")
groups = {}
for row in parts:
    g = row.split(",")[0].strip('{"')
    groups[g] = groups.get(g, 0) + 1
print("LUAU_OK", groups, "lights", len(lights), round(os.path.getsize(DST) / 1024, 1), "KB")


# ---- The game's map data: src/server/Maps/AliviaderoDesbordeData.luau (read by Maps/AliviaderoDesborde.Build) ----
import sys
sys.path.insert(0, os.path.join(HERE, "..", "work"))
import arena_layout as A
GAME = os.path.normpath(os.path.join(HERE, "..", "..", "..", "..", "src", "server", "Maps", "AliviaderoDesbordeData.luau"))
MONTAR = os.path.join(HERE, "roblox", "MontarAliviadero.luau")
FOOTPRINT = (round(A.LENGTH * A.STUD, 3), 64, round(A.WIDTH * A.STUD, 3))  # 64 studs (17.9 m) over the highest wall (10 m)
LID = 64  # height of the invisible lid over the whole map


def cframe(p, r):
    if any(abs(a - b) > 1e-6 for a, b in zip(r, (1, 0, 0, 0, 1, 0, 0, 0, 1))):
        return "CFrame.new(%s)" % ", ".join(num(v) for v in p + r)
    return "CFrame.new(%s)" % ", ".join(num(v) for v in p)


solids, ring, spawns, capture, glows = [], [], {"A": [], "B": []}, None, []
for item in root.iter("Item"):
    if item.get("class") != "Part":
        continue
    name = prop(item, "Name").text
    owners = path_names(item, parents)
    p, r = frame(item)
    light = item.find("Item[@class='SpotLight']")
    if light is not None:
        c = prop(light, "Color")
        glows.append("\t{ cframe = %s, angle = %s, brightness = %s, range = %s, color = Color3.fromRGB(%s) },"
                     % (cframe(p, r), num(float(prop(light, "Angle").text)), num(float(prop(light, "Brightness").text)),
                        num(float(prop(light, "Range").text)),
                        ", ".join(str(round(float(c.find(k).text) * 255)) for k in "RGB")))
        continue
    s = [float(prop(item, "size").find(k).text) for k in "XYZ"]
    size = "Vector3.new(%s)" % ", ".join(num(v) for v in s)
    if prop(item, "CanCollide").text == "true":
        shape = prop(item, "shape")
        cyl = shape is not None and shape.text == "2"
        mat = MATERIAL.get(int(prop(item, "Material").text), "Concrete")
        solids.append("\t{ cframe = %s, size = %s, material = Enum.Material.%s%s },"
                      % (cframe(p, r), size, mat, ", cylinder = true" if cyl else ""))
    elif "Corona neutra" in owners:
        ring.append("\t{ cframe = %s, size = %s }," % (cframe(p, r), size))
    elif name == "Volumen":
        capture = (p, s)
    elif name.startswith("Spawn_"):
        team = name.split("_")[1]
        look = (-r[2], -r[5], -r[8])  # LookVector = -Z column
        spawns[team].append((p, look))
print("SOLIDOS", len(solids))
# demo v2.1: 476 sólidos (El Aliviadero 234 + estructuras, 18 pozos y suelos recortados); las tapas van en Data.Blockers
assert len(solids) == 476 and len(ring) == 48 and capture and len(spawns["A"]) == len(spawns["B"]) == 5, \
    (len(solids), len(ring), capture, {k: len(v) for k, v in spawns.items()})
mats = re.search(r"local MATS = \{\n(.*?)\n\}\n", open(MONTAR, encoding="utf-8").read(), re.S).group(1)

out = ["--!strict", "",
       "-- GENERATED by assets-source/maps/AliviaderoDesborde/hq/make_collision_luau.py (do not edit by hand: re-run it).",
       "-- El Aliviadero · DESBORDE (demo v2): 5 vs 5 zone control, %d x %d m, double-jump shortcuts, deadly pits." % (A.LENGTH, A.WIDTH),
       "-- Studs, relative to the centre of the",
       "-- main yard's floor (y = 0; the dry canal at -14.3, the pits' beds at -50 / -57); X = east, Y = up, Z = south.",
       "-- Collision is exactly the validated blockout of the Blender scene; the look is the HQ meshes (AD_*).",
       "", "local Data = {}", "",
       "Data.StudsPerMetre = 1 / 0.28 -- 1 stud = 0.28 m",
       "Data.Footprint = Vector3.new(%s)" % ", ".join(num(v) for v in FOOTPRINT),
       "Data.LidHeight = %s" % LID,
       "-- Invisible collision (players and shots).",
       "Data.Solids = {"] + solids + ["}",
       "-- The capture ring's 48 neon segments (visible).",
       "Data.Ring = {"] + ring + ["}",
       "Data.Capture = { center = Vector3.new(%s, 0, %s), radius = %s, height = %s }"
       % (num(capture[0][0]), num(capture[0][2]), num(capture[1][0] / 2), num(capture[1][1])),
       "Data.Spawns = {"]
HZ = ["-- Kill volumes (Match/HazardZones): a living root inside one dies (falls into the spillway).", "Data.Hazards = {"]
for h in A.HAZARDS:
    c = (h["center"][0] * A.STUD, h["center"][2] * A.STUD, -h["center"][1] * A.STUD)
    HZ.append("\t{ name = \"%s\", cframe = CFrame.new(%s), size = Vector3.new(%s) }," % (h["name"], ", ".join(num(v) for v in c), ", ".join(num(v * A.STUD) for v in (h["size"][0], h["size"][2], h["size"][1]))))
HZ.append("}")
HZ += ["-- Caps over the perimeter walls up to the lid (v2.2): nobody stands on the edge or climbs out. They stop",
       "-- bodies, not shots (Combat/ShotPassThrough).", "Data.Blockers = {"]
for b in A.BLOCKERS:
    (x, y, z), (dx, dy, dz), B = b["p"], b["d"], b["basis"]
    yaw = math.atan2(B[0][1], B[0][0])
    HZ.append("\t{ cframe = CFrame.new(%s) * CFrame.Angles(0, %s, 0), size = Vector3.new(%s) }," % (
        ", ".join(num(v * A.STUD) for v in (x, z, -y)), num(yaw), ", ".join(num(v * A.STUD) for v in (dx, dz, dy))))
HZ.append("}")
for team in "AB":
    pts = ", ".join("{%s, 0, %s}" % (num(p[0]), num(p[2])) for p, _ in spawns[team])
    look = spawns[team][0][1]
    out.append("\t%s = { facing = Vector3.new(%s, 0, %s), points = { %s } }," % (team, num(look[0]), num(look[2]), pts))
out += ["}"] + HZ + ["-- Cloned props (v5): one copy of each in AD_Props.glb (meshes AD__<Stem>__PR_<Kind>_<n>, drawn at the",
        "-- origin); Build() clones it to every placement. Their collision is in Data.Solids.",
        "Data.Props = {"]
S = 1 / .28
for kind, places in json.load(open(os.path.join(HERE, "roblox", "AD_props.json"), encoding="utf-8")).items():
    rows = []
    for pl in places:
        pos = ", ".join(num(v) for v in (pl["x"] * S, pl["z"] * S, -pl["y"] * S))
        yaw = pl.get("yaw", 0)
        rows.append("CFrame.new(%s)%s" % (pos, " * CFrame.Angles(0, %s, 0)" % num(yaw) if abs(yaw) > 1e-9 else ""))
    out.append("\t%s = { %s }," % (kind, ", ".join(rows)))
out += ["}", "-- Work lights of both yards: SpotLights on the Front face (the beam goes along the frame's LookVector).", "Data.Lights = {"] + glows + ["}",
        "-- Fallback look of every HQ material (mesh name AD__<Stem>__<code><n>); neon ones have no textures.",
        "Data.Materials = {", mats, "}", "", "return Data", ""]
with open(GAME, "w", encoding="utf-8", newline="\n") as f:
    f.write("\n".join(out))
print("GAME_DATA_OK", GAME, len(solids), "solids", len(ring), "ring", len(glows), "lights",
      round(os.path.getsize(GAME) / 1024, 1), "KB")
