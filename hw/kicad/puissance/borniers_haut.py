"""
borniers_haut.py - Remplace J17 à J22 (bord haut) par des embases verticales MSTBVA (14/12/2026), puissance.kicad_pcb.

Mêmes perçages que les MSTBA horizontales ; embases décalées de 1,2 mm vers le bord pour dégager les condensateurs RC.
Les pistes ne changent pas : elles finissent toujours dans les pastilles (3,6 mm de long).
Usage, Python de KiCad, une seule fois : python borniers_haut.py puissance.kicad_pcb <dossier des empreintes KiCad>
"""
import os
import sys

import pcbnew

NOM = "PhoenixContact_MSTBVA_2,5_2-G-5,08_1x02_P5.08mm_Vertical"
b = pcbnew.LoadBoard(sys.argv[1])
lot = []
for k in range(17, 23):
    o = b.FindFootprintByReference("J%d" % k)
    assert "MSTBA" in str(o.GetFPID().GetLibItemName()), "déjà remplacé"
    n = pcbnew.FootprintLoad(os.path.join(sys.argv[2], "Connector_Phoenix_MSTB.pretty"), NOM)
    n.SetFPID(pcbnew.LIB_ID("Connector_Phoenix_MSTB", NOM))
    n.SetPath(o.GetPath()); n.SetSheetname(o.GetSheetname()); n.SetSheetfile(o.GetSheetfile())
    n.SetReference(o.GetReference()); n.SetValue(o.GetValue())
    lot.append((o, n, o.GetPosition(), o.GetOrientationDegrees(), {p.GetNumber(): (p.GetNet(), p.GetPosition()) for p in o.Pads()}))
for o, n, pos, a, nets in lot:
    b.Delete(o)
    b.Add(n); n.SetPosition(pos); n.SetOrientationDegrees(a)
    for p in n.Pads():
        assert p.GetPosition() == nets[p.GetNumber()][1]
        p.SetNet(nets[p.GetNumber()][0])
    n.Move(pcbnew.VECTOR2I(0, pcbnew.FromMM(-1.2)))
pcbnew.SaveBoard(sys.argv[1], b)
print("embases remplacées :", len(lot))
