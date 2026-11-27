"""Sectionnement M001 (fond de coque) et D001 (cadre porte) en 4 quadrants
pour plateau 220x220. Coupe X=0 / Y=0, + trous de reperage (pions d'alignement)
sur la ligne de coupe. Export STEP + STL par section, verif encombrement.
Usage: python section.py <dir_PIECES_STEP> <out_dir> <bed_mm>
"""
import sys, os, glob, csv
import cadquery as cq
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
ADD = getattr(BRepBndLib, "Add_s", None) or BRepBndLib.Add

stepdir, outdir, bed = sys.argv[1], sys.argv[2], float(sys.argv[3])
os.makedirs(outdir, exist_ok=True)

def load(pat):
    f = glob.glob(os.path.join(stepdir, pat + ".step"))[0]
    return cq.importers.importStep(f), os.path.basename(f)[:-5]

def bbox(wp):
    b = Bnd_Box(); ADD(wp.val().wrapped, b, True); return b.Get()

def dims(wp):
    g = bbox(wp); return (g[3]-g[0], g[4]-g[1], g[5]-g[2])

BIG = 1000
def quadrant_box(sx, sy):
    # half-space for sign sx,sy in {-1,+1}
    return (cq.Workplane("XY").box(BIG, BIG, BIG)
            .translate((sx*BIG/2, sy*BIG/2, 0)))

def dowel(axis, pos, r, length):
    # cylinder centered on cut line; axis 'X' or 'Y'; pos=(a,b,c) center
    wp = cq.Workplane("XY").circle(r).extrude(length).translate((0, 0, -length/2))
    if axis == "X":
        wp = wp.rotate((0, 0, 0), (0, 1, 0), 90)
    elif axis == "Y":
        wp = wp.rotate((0, 0, 0), (1, 0, 0), 90)
    return wp.translate(pos)

report = []

def process(wp, name, regs):
    # drill registration dowel holes on the cut lines (through material)
    solid = wp
    try:
        for (axis, pos, r, L) in regs:
            solid = solid.cut(dowel(axis, pos, r, L))
    except Exception as e:
        print("  reg holes skipped:", repr(e)); solid = wp
    quads = {"X+Y+": (1, 1), "X-Y+": (-1, 1), "X-Y-": (-1, -1), "X+Y-": (1, -1)}
    for qn, (sx, sy) in quads.items():
        sec = solid.intersect(quadrant_box(sx, sy))
        if sec.val().wrapped.IsNull():
            print(f"  {qn}: empty"); continue
        dx, dy, dz = dims(sec)
        fit = "OK" if (max(dx, dy) <= bed and dz <= bed) else "HORS PLATEAU"
        base = f"{name.split('_')[0]}_{qn}"
        cq.exporters.export(sec.val(), f"{outdir}/{base}.step")
        cq.exporters.export(sec.val(), f"{outdir}/{base}.stl", tolerance=0.12, angularTolerance=0.25)
        report.append([base, round(dx,1), round(dy,1), round(dz,1), fit])
        print(f"  {qn:5s}  {dx:6.1f} x {dy:6.1f} x {dz:6.1f} mm   {fit}")

# ---- M001 : fond de coque (parois 3mm) : pions Ø2 dans le fond (z~1.5) ----
base_wp, base_name = load("M001_*")
print(base_name)
regs_base = []
for y in (-100, 0, 100):
    regs_base.append(("X", (0, y, 1.5), 1.0, 30))      # cut X=0
for x in (-150, -70, 70, 150):
    regs_base.append(("Y", (x, 0, 1.5), 1.0, 30))      # cut Y=0
process(base_wp, base_name, regs_base)

# ---- D001 : cadre porte (montants ~23mm) : pions Ø3 dans les montants ----
door_wp, door_name = load("D001_*")
print(door_name)
regs_door = []
for y in (-128, 128):               # cut X=0 -> montants haut/bas
    regs_door.append(("X", (0, y, 146), 1.5, 40))
for x in (-178, 178):               # cut Y=0 -> montants gauche/droite
    regs_door.append(("Y", (x, 0, 146), 1.5, 40))
process(door_wp, door_name, regs_door)

with open(f"{outdir}/_SECTIONS_RAPPORT.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f, delimiter=";")
    w.writerow(["Section", "dX_mm", "dY_mm", "dZ_mm", f"Plateau_{int(bed)}"])
    w.writerows(report)
print(f"\n{len(report)} sections exportees -> {outdir}")
print("Plateau =", bed, "mm ; toutes 'OK' tiennent a plat.")
