"""
vue3d_v7.py - Vue 3D interactive autonome (HTML) du coffret V7.

Relit V7/ASSEMBLAGE_V7.step (noms et couleurs des pièces) et V7/NOMENCLATURE_V7.csv
(désignation, famille, groupe, notes), maille chaque pièce et écrit V7/VUE_3D_V7.html.
Le fichier embarque three.js (vendor/three-r128, licence MIT) : il s'ouvre hors ligne
dans un navigateur, sans logiciel de CAO.

Usage : python vue3d_v7.py   (CadQuery 2.x)
"""
import base64
import csv
import json
import os
import struct

import cadquery as cq

HERE = os.path.dirname(os.path.abspath(__file__))
V7 = os.path.join(HERE, "V7")
VENDOR = os.path.join(HERE, "vendor", "three-r128")
OUT = os.path.join(V7, "VUE_3D_V7.html")

TOL, ANG_TOL = 0.1, 0.25        # tolérance de maillage (mm, rad)
DOOR_AX = (-194.0, 137.0)       # axes de rotation (X, Z), parallèles à Y : voir build_v7.py
PANEL_AX = (-180.0, 121.5)


def b64(fmt, values):
    return base64.b64encode(struct.pack(f"<{len(values)}{fmt}", *values)).decode("ascii")


with open(os.path.join(V7, "NOMENCLATURE_V7.csv"), encoding="utf-8-sig", newline="") as f:
    bom = {r["Repere"]: r for r in csv.DictReader(f, delimiter=";")}

assy = cq.Assembly.importStep(os.path.join(V7, "ASSEMBLAGE_V7.step"))
parts = []
n_tri = 0
for child in assy.children:
    code = child.name.split("_", 1)[0]
    row = bom[code]
    shape = child.obj.val() if isinstance(child.obj, cq.Workplane) else child.obj
    shape = shape.moved(child.loc)
    verts, tris = shape.tessellate(TOL, ANG_TOL)
    pos = [c for v in verts for c in (v.x, v.y, v.z)]
    idx = [i for t in tris for i in t]
    n_tri += len(tris)
    r, g, b, _ = child.color.toTuple() if child.color else (0.7, 0.7, 0.7, 1.0)
    parts.append(dict(
        code=code, name=row["Designation"], family=row["Famille"], group=row["Groupe"],
        dims=f'{row["X_mm"]} × {row["Y_mm"]} × {row["Z_mm"]}', notes=row["Notes"],
        color=[round(r, 3), round(g, 3), round(b, 3)],
        pos=b64("f", pos), idx=b64("I" if len(verts) > 65535 else "H", idx), wide=len(verts) > 65535))

data = dict(parts=parts, doorAx=DOOR_AX, panelAx=PANEL_AX)
three = open(os.path.join(VENDOR, "three.min.js"), encoding="utf-8").read()
orbit = open(os.path.join(VENDOR, "OrbitControls.js"), encoding="utf-8").read()
tpl = open(os.path.join(HERE, "vue3d_template.html"), encoding="utf-8").read()
html = (tpl.replace("/*THREE*/", three).replace("/*ORBIT*/", orbit)
        .replace("/*DATA*/", json.dumps(data, ensure_ascii=False, separators=(",", ":"))))
with open(OUT, "w", encoding="utf-8") as f:
    f.write(html)
print(f"{len(parts)} pièces, {n_tri} triangles -> {OUT} ({os.path.getsize(OUT) / 1e6:.1f} Mo)")
