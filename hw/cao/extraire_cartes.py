"""
extraire_cartes.py - Exporte vers cartes.json les positions des composants des quatre circuits KiCad.

build_v7.py relit ce fichier : la CAO suit les circuits au lieu de cotes recopiées à la main.
À relancer après toute modification de placement, avec le Python de KiCad 10 :

    D:/2-Tools/kicad/bin/python.exe extraire_cartes.py

Repère de chaque carte (mm) : origine au coin haut gauche du contour, X à droite, Y vers le bas,
carte vue de sa face F. Encombrement = zone de garde (courtyard) de l'empreinte.
"""
import json
import os

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
CARTES = {"tbts": "tbts/tbts.kicad_pcb", "puissance": "puissance/puissance.kicad_pcb",
          "cpu": "cpu/ecu_cpu.kicad_pcb", "facade": "facade/facade.kicad_pcb"}
MM = 1e6

out = {}
for nom, rel in CARTES.items():
    b = pcbnew.LoadBoard(os.path.join(HERE, "..", "kicad", rel))
    e = b.GetBoardEdgesBoundingBox()
    trait = 0.05                                 # demi-largeur du trait de contour
    x0, y0 = e.GetX() / MM + trait, e.GetY() / MM + trait
    trous, comps = {}, {}
    for p in sorted(b.GetFootprints(), key=lambda p: p.GetReference()):
        ref, emp = p.GetReference(), str(p.GetFPID().GetLibItemName())
        x, y = p.GetPosition().x / MM - x0, p.GetPosition().y / MM - y0
        if emp.startswith("MountingHole"):
            trous[ref] = [round(x, 2), round(y, 2)]
            continue
        dos = p.IsFlipped()
        c = p.GetCourtyard(pcbnew.B_CrtYd if dos else pcbnew.F_CrtYd)
        if not c.OutlineCount():
            continue
        bb = c.BBox()
        pth = [[round(q.GetPosition().x / MM - x0, 2), round(q.GetPosition().y / MM - y0, 2)]
               for q in p.Pads() if q.GetAttribute() == pcbnew.PAD_ATTRIB_PTH]
        # composant touchant un net 230 V (classe HV de la carte de puissance)
        hv = any("HV" in q.GetNet().GetNetClassName() for q in p.Pads() if q.GetNetname())
        comps[ref] = dict(emp=emp, face="B" if dos else "F", pos=[round(x, 2), round(y, 2)],
                          rot=p.GetOrientationDegrees(),
                          zone=[round(v, 2) for v in (bb.GetX() / MM - x0, bb.GetRight() / MM - x0,
                                                      bb.GetY() / MM - y0, bb.GetBottom() / MM - y0)],
                          hv=hv, pth=pth)
    out[nom] = dict(taille=[round(e.GetWidth() / MM - 2 * trait, 2), round(e.GetHeight() / MM - 2 * trait, 2)],
                    trous=trous, composants=comps)
    print(f"{nom} : {out[nom]['taille']}, {len(trous)} trous, {len(comps)} composants")

with open(os.path.join(HERE, "cartes.json"), "w", encoding="utf-8", newline="\n") as f:
    # une ligne par composant, pour des différences lisibles dans git
    f.write("{\n")
    for i, (nom, c) in enumerate(out.items()):
        f.write(f' "{nom}": {{"taille": {json.dumps(c["taille"])}, "trous": {json.dumps(c["trous"])}, "composants": {{\n')
        f.write(",\n".join(f'  "{r}": {json.dumps(v, ensure_ascii=False)}' for r, v in c["composants"].items()))
        f.write("\n }}" + (",\n" if i < len(out) - 1 else "\n"))
    f.write("}\n")
