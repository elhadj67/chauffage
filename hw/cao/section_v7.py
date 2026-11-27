"""
section_v7.py - Découpe des grandes pièces du V7 pour une imprimante à plateau de 220 mm.

Reprend doc/SECTIONS_220/scripts/section.py (coque M001 et porte D001, coupes X=0 / Y=0, trous
de pions sur les coupes) et ajoute le panneau intérieur P001, coupé sur les mêmes lignes et
relié par les plaquettes PLP1..PLP4 (sans pions : paroi de 3 mm trop mince).
Les réglettes de vitre RV01..RV04 ne sont pas découpées : plats d'aluminium achetés.
Usage : python section_v7.py <dossier PIECES_STEP> <dossier de sortie> <plateau_mm>
"""
import csv
import glob
import os
import sys

import cadquery as cq

stepdir, outdir, bed = sys.argv[1], sys.argv[2], float(sys.argv[3])
os.makedirs(outdir, exist_ok=True)
BIG = 1000
report = []


def load(pat):
    f = glob.glob(os.path.join(stepdir, pat + ".step"))[0]
    return cq.importers.importStep(f), os.path.basename(f)[:-5]


def dowel(axis, pos, r, length):
    wp = cq.Workplane("XY").circle(r).extrude(length).translate((0, 0, -length / 2))
    if axis == "X":
        wp = wp.rotate((0, 0, 0), (0, 1, 0), 90)
    elif axis == "Y":
        wp = wp.rotate((0, 0, 0), (1, 0, 0), 90)
    return wp.translate(pos)


def process(wp, name, regs):
    solid = wp
    for (axis, pos, r, length) in regs:
        solid = solid.cut(dowel(axis, pos, r, length))
    print(name)
    for qn, (sx, sy) in {"X+Y+": (1, 1), "X-Y+": (-1, 1), "X-Y-": (-1, -1), "X+Y-": (1, -1)}.items():
        sec = solid.intersect(cq.Workplane("XY").box(BIG, BIG, BIG).translate((sx * BIG / 2, sy * BIG / 2, 0)))
        bb = sec.val().BoundingBox()
        dx, dy, dz = bb.xlen, bb.ylen, bb.zlen
        fit = "OK" if max(dx, dy) <= bed and dz <= bed else "HORS PLATEAU"
        base = f"{name.split('_')[0]}_{qn}"
        cq.exporters.export(sec.val(), os.path.join(outdir, base + ".step"))
        cq.exporters.export(sec.val(), os.path.join(outdir, base + ".stl"), tolerance=0.12, angularTolerance=0.25)
        report.append([base, round(dx, 1), round(dy, 1), round(dz, 1), fit])
        print(f"  {qn:5s}  {dx:6.1f} x {dy:6.1f} x {dz:6.1f} mm   {fit}")


wp, name = load("M001_*")
process(wp, name, [("X", (0, y, 1.5), 1.0, 30) for y in (-100, 0, 100)]
        + [("Y", (x, 0, 1.5), 1.0, 30) for x in (-150, -70, 70, 150)])
wp, name = load("D001_*")
process(wp, name, [("X", (0, y, 146), 1.5, 40) for y in (-128, 128)]
        + [("Y", (x, 0, 146), 1.5, 40) for x in (-178, 178)])
wp, name = load("P001_*")
process(wp, name, [])

with open(os.path.join(outdir, "_SECTIONS_RAPPORT.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f, delimiter=";")
    w.writerow(["Section", "dX_mm", "dY_mm", "dZ_mm", f"Plateau_{int(bed)}"])
    w.writerows(report)
print(f"\n{len(report)} sections exportées -> {outdir}")
print("Plateau =", bed, "mm ; toutes 'OK' tiennent à plat.")
