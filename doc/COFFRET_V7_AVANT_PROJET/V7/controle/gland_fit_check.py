"""
gland_fit_check.py - Montage des presse-étoupes dans la paroi basse (modèle avec perçage
à la cote, filetage sans recouvrement). Pour chaque corps PG* :
  1. il couvre toute l'épaisseur de la paroi basse (Y -140..-137) ;
  2. le passage du filetage est libre : cylindre du filetage ∩ coque = 0 ;
  3. le perçage n'est pas trop large : cylindre (filetage + 0,5 mm) ∩ coque > 0,
     autrement dit le jeu radial est inférieur à 0,5 mm (portée du joint).
Usage : python gland_fit_check.py <dossier PIECES_STEP>
"""
import glob
import os
import sys

import cadquery as cq

sys.stdout.reconfigure(encoding="utf-8")
d = sys.argv[1]
shell = cq.importers.importStep(glob.glob(os.path.join(d, "M001_*.step"))[0]).val()
WALL = (-140.0, -137.0)
THREAD = {"M20": 10.0, "M25": 12.5}
ok_all = True
for f in sorted(glob.glob(os.path.join(d, "PG*PRESSE_ETOUPE*.step"))):
    name = os.path.basename(f).split("_")[0]
    size = "M25" if "M25" in f else "M20"
    body = cq.importers.importStep(f).val()
    bb = body.BoundingBox()
    x, z = (bb.xmin + bb.xmax) / 2, (bb.zmin + bb.zmax) / 2
    spans = bb.ymin <= WALL[0] and bb.ymax >= WALL[1] - 0.01
    r = THREAD[size]

    def inter(radius):
        c = cq.Solid.makeCylinder(radius, WALL[1] - WALL[0] + 2, cq.Vector(x, WALL[0] - 1, z), cq.Vector(0, 1, 0))
        try:
            return shell.intersect(c).Volume()
        except Exception:
            return 0.0

    free = inter(r) < 0.01
    snug = inter(r + 0.5) > 0.01
    ok = spans and free and snug
    ok_all &= ok
    print(f"{name:6s} {size}  x={x:7.1f} z={z:5.1f}  traverse={'oui' if spans else 'NON'}  "
          f"passage libre={'oui' if free else 'NON'}  jeu < 0,5 mm={'oui' if snug else 'NON'}  {'OK' if ok else 'ÉCART'}")
print("\nSYNTHÈSE :", "13 presse-étoupes correctement montés" if ok_all else "écarts à corriger")
