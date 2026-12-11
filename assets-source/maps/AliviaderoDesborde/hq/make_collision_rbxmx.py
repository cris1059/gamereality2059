# El Aliviadero: collision model for an existing game.
#   python make_collision_rbxmx.py
# Takes Workspace.AliviaderoDesborde out of roblox/Aliviadero_Desborde.rbxlx and writes roblox/AD_Colision.rbxmx:
# - SpawnLocations become plain anchored marker parts (Spawn_A_01 ...) so they never take over the
#   host game's spawning; no Teams, no capture Script (the host game has its own match system).
# - Everything else (collision parts, capture ring, capture volume, signage, work lights) is kept.
import copy
import os
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "roblox", "Aliviadero_Desborde.rbxlx")
DST = os.path.join(HERE, "roblox", "AD_Colision.rbxmx")
SPAWN_ONLY = {"Neutral", "Enabled", "AllowTeamChangeOnTouch", "Duration", "TeamColor"}

tree = ET.parse(SRC)
ws = tree.getroot().find("Item[@class='Workspace']")
model = next(i for i in ws.findall("Item") if i.find("Properties/string[@name='Name']").text == "AliviaderoDesborde")
model = copy.deepcopy(model)
spawns = 0
for item in model.iter("Item"):
    if item.get("class") == "SpawnLocation":
        item.set("class", "Part")
        props = item.find("Properties")
        for p in list(props):
            if p.get("name") in SPAWN_ONLY:
                props.remove(p)
        props.find("bool[@name='CanCollide']").text = "false"
        props.find("bool[@name='CanQuery']").text = "false"
        spawns += 1
root = ET.Element("roblox", {"xmlns:xmime": "http://www.w3.org/2005/05/xmlmime",
                             "xmlns:xsi": "http://www.w3.org/2001/XMLSchema-instance", "version": "4"})
for s in ("null", "nil"):
    ET.SubElement(root, "External").text = s
root.append(model)
ET.ElementTree(root).write(DST, encoding="utf-8", xml_declaration=True)
check = ET.parse(DST).getroot()
classes = {}
for i in check.iter("Item"):
    classes[i.get("class")] = classes.get(i.get("class"), 0) + 1
assert "SpawnLocation" not in classes and "Script" not in classes and "Team" not in classes
print("RBXMX_OK", spawns, "spawn markers;", classes, round(os.path.getsize(DST) / 1e6, 2), "MB")
