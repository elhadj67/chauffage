"""
kit_impression_v7.py - Kit d'impression du prototype V7 pour Flashforge Adventurer 5M Pro
(plateau 220 x 220 x 220 mm), à partir des sorties de build_v7.py et section_v7.py.

Contenu :
  STL/01..04          sections de coque, porte, panneau + petites pièces imprimables
  ESSAIS_INSERTS_M3/  éprouvettes du kit précédent + calibres reproduisant le bossage de porte V7
  STEP_ORIGINAUX/     STEP du V7 (pièces, assemblage, sections)
  DOCUMENTATION/      notice, inventaire STL, nomenclature d'achat, contrôles
Usage : python kit_impression_v7.py <dossier ESSAIS_INSERTS_M3 du kit précédent> <zip de sortie>
"""
import csv
import glob
import json
import os
import shutil
import struct
import sys
import tempfile
import zipfile
from collections import Counter

import cadquery as cq

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
V7 = os.path.join(HERE, "V7")
OLD_TESTS, OUT_ZIP = sys.argv[1], sys.argv[2]
BED, MARGIN = 220.0, 10.0          # plateau ; marge conseillée pour bordure (brim)
PETG = 1.27                        # g/cm3
FILL = 0.6                         # fraction de matière estimée (périmètres + remplissage) : grossier

tmp = tempfile.mkdtemp()
ROOT = os.path.join(tmp, "KIT_FLASHFORGE_5M_PRO_V7")
os.makedirs(ROOT)


def d(*p):
    path = os.path.join(ROOT, *p)
    os.makedirs(path, exist_ok=True)
    return path


# ---------------------------------------------------------------- STL principaux
GROUPS = [
    ("01_COQUE_4_SECTIONS", [os.path.join(V7, "sections_220", f"M001_{q}.stl") for q in ("X+Y+", "X-Y+", "X-Y-", "X+Y-")]),
    ("02_PORTE_4_SECTIONS", [os.path.join(V7, "sections_220", f"D001_{q}.stl") for q in ("X+Y+", "X-Y+", "X-Y-", "X+Y-")]),
    ("03_PANNEAU_4_SECTIONS", [os.path.join(V7, "sections_220", f"P001_{q}.stl") for q in ("X+Y+", "X-Y+", "X-Y-", "X+Y-")]),
]
for g, files in GROUPS:
    for f in files:
        shutil.copy(f, d("STL", g))

SMALL = ["PLD1", "PLD2", "PLD3", "PLD4", "PLG1", "PLG2", "PLG3", "PLG4", "PLP1", "PLP2", "PLP3", "PLP4",
         "BRD", "BRG", "EN03"]
for code in SMALL:
    f = glob.glob(os.path.join(V7, "PIECES_STEP", code + "_*.step"))[0]
    shape = cq.importers.importStep(f).val()
    # posée à plat, origine au coin du plateau
    bb = shape.BoundingBox()
    shape = shape.translate(cq.Vector(-bb.xmin, -bb.ymin, -bb.zmin))
    cq.exporters.export(shape, os.path.join(d("STL", "04_PETITES_PIECES"), os.path.basename(f)[:-5] + ".stl"),
                        tolerance=0.05, angularTolerance=0.2)

# ---------------------------------------------------------------- essais d'inserts
tests = d("ESSAIS_INSERTS_M3", "STL")
for f in glob.glob(os.path.join(OLD_TESTS, "STL", "*.stl")):
    shutil.copy(f, tests)
shutil.copy(os.path.join(OLD_TESTS, "NOTICE_TEST.md"), d("ESSAIS_INSERTS_M3"))
# Calibres « bossage de porte V7 » : plaque 3 mm (façade) + bossage Ø10 x 4, perçage Ø dia sur 5 mm
for dia in (3.9, 4.0, 4.1, 4.2):
    c = (cq.Workplane("XY").box(24, 24, 3, centered=(True, True, False))
         .union(cq.Workplane("XY").circle(5).extrude(4).translate((0, 0, 3)))
         .cut(cq.Workplane("XY").circle(dia / 2).extrude(5).translate((0, 0, 2))))
    # repère du diamètre : nombre d'encoches sur un bord (3,9 -> 1 ... 4,2 -> 4)
    for k in range(int(round((dia - 3.8) * 10))):
        c = c.cut(cq.Workplane("XY").box(1.2, 2, 3.2, centered=(True, False, False)).translate((-9 + 3 * k, -12, 0)))
    name = f"CALIBRE_BOSSAGE_PORTE_V7_D{dia:.1f}".replace(".", "_")
    cq.exporters.export(c.val(), os.path.join(tests, name + ".stl"), tolerance=0.05, angularTolerance=0.2)

# ---------------------------------------------------------------- STEP d'origine
shutil.copytree(os.path.join(V7, "PIECES_STEP"), os.path.join(d("STEP_ORIGINAUX"), "PIECES_STEP"))
shutil.copy(os.path.join(V7, "ASSEMBLAGE_V7.step"), d("STEP_ORIGINAUX"))
for f in glob.glob(os.path.join(V7, "sections_220", "*.step")):
    shutil.copy(f, d("STEP_ORIGINAUX", "sections_220"))


# ---------------------------------------------------------------- contrôle des STL
def stl_info(path):
    b = open(path, "rb").read()
    n = struct.unpack("<I", b[80:84])[0]
    if 84 + 50 * n == len(b):
        tris = [struct.unpack("<9f", b[84 + 50 * i + 12: 84 + 50 * i + 48]) for i in range(n)]
    else:                                         # STL ASCII
        pts = [tuple(map(float, l.split()[1:4])) for l in b.decode().splitlines() if l.strip().startswith("vertex")]
        tris = [pts[i] + pts[i + 1] + pts[i + 2] for i in range(0, len(pts), 3)]
    xs, ys, zs = [t[k] for t in tris for k in (0, 3, 6)], [t[k] for t in tris for k in (1, 4, 7)], [t[k] for t in tris for k in (2, 5, 8)]
    q = lambda *p: tuple(round(c, 3) for c in p)
    edges = Counter()
    vol = 0.0
    for t in tris:
        a, b_, c = q(*t[0:3]), q(*t[3:6]), q(*t[6:9])
        for e in ((a, b_), (b_, c), (c, a)):
            edges[tuple(sorted(e))] += 1
        vol += (t[0] * (t[4] * t[8] - t[5] * t[7]) - t[1] * (t[3] * t[8] - t[5] * t[6])
                + t[2] * (t[3] * t[7] - t[4] * t[6])) / 6.0
    dims = (max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))
    return len(tris), dims, sum(1 for v in edges.values() if v != 2), abs(vol)


rows, checks = [], []
for f in sorted(glob.glob(os.path.join(ROOT, "**", "*.stl"), recursive=True)):
    n, dims, open_e, vol = stl_info(f)
    s = sorted(dims, reverse=True)
    if s[0] <= BED - MARGIN and s[1] <= BED - MARGIN and s[2] <= BED:
        fit = "OK"
    elif s[0] <= BED and s[1] <= BED and s[2] <= BED:
        fit = "OK sans marge de bordure"
    else:
        fit = "HORS PLATEAU"
    rel = os.path.relpath(f, ROOT).replace("\\", "/")
    g = round(vol / 1000 * PETG * FILL, 1)
    rows.append([rel, *(round(x, 1) for x in dims), n, "fermé" if open_e == 0 else f"{open_e} arêtes ouvertes",
                 fit, round(vol / 1000, 1), g])
    checks.append({"fichier": rel, "dims_mm": [round(x, 2) for x in dims], "triangles": n,
                   "aretes_ouvertes": open_e, "plateau": fit, "volume_cm3": round(vol / 1000, 2), "petg_g": g})

doc = d("DOCUMENTATION")
with open(os.path.join(doc, "INVENTAIRE_STL.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f, delimiter=";")
    w.writerow(["fichier", "dX_mm", "dY_mm", "dZ_mm", "triangles", "maillage", "plateau_220",
                "volume_plein_cm3", f"PETG_estime_g (x{FILL})"])
    w.writerows(rows)
json.dump({"plateau_mm": BED, "marge_bordure_mm": MARGIN, "stl": checks},
          open(os.path.join(doc, "CONTROLES_DIMENSIONS.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for src in ("NOTICE_IMPRESSION_ET_MONTAGE.md", "NOMENCLATURE_ACHATS_ET_STATUT.csv"):
    shutil.copy(os.path.join(HERE, "kit_impression_v7", src), doc)
shutil.copy(os.path.join(V7, "controle", "sections.txt"), os.path.join(doc, "CONTROLE_SECTIONS_V7.txt"))
shutil.copy(os.path.join(V7, "CONTROLE_V7.txt"), os.path.join(doc, "CONTROLE_ASSEMBLAGE_V7.txt"))

# ---------------------------------------------------------------- synthèse et archive
main = [r for r in rows if r[0].startswith("STL/")]
tests_ = [r for r in rows if r[0].startswith("ESSAIS")]
bad = [r for r in rows if r[6] == "HORS PLATEAU" or r[5] != "fermé"]
tot = sum(r[8] for r in main)
with open(os.path.join(ROOT, "LISEZ_MOI.txt"), "w", encoding="utf-8") as f:
    f.write(f"Ouvrir DOCUMENTATION/NOTICE_IMPRESSION_ET_MONTAGE.md.\n"
            f"{len(main)} STL à imprimer, {len(tests_)} STL d'essai d'inserts M3. Estimation PETG : {tot:.0f} g (hors supports).\n"
            "Prototype de maquettage : aucune garantie IP65, aucune mise sous tension 230 V.\n")
os.makedirs(os.path.dirname(os.path.abspath(OUT_ZIP)), exist_ok=True)
with zipfile.ZipFile(OUT_ZIP, "w", zipfile.ZIP_DEFLATED) as z:
    for f in glob.glob(os.path.join(ROOT, "**", "*"), recursive=True):
        if os.path.isfile(f):
            z.write(f, os.path.relpath(f, tmp))
for r in rows:
    print(f"{r[0]:75s} {r[1]:6.1f} x {r[2]:6.1f} x {r[3]:6.1f}  {r[5]:8s} {r[6]:26s} {r[8]:6.1f} g")
print(f"\n{len(main)} STL à imprimer ({tot:.0f} g PETG estimés), {len(tests_)} STL d'essai ; anomalies : {len(bad)}")
print("->", OUT_ZIP)
shutil.rmtree(tmp)
