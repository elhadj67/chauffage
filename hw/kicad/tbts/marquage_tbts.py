"""
marquage_tbts.py - Marquages d'installation de la carte TBTS sur la sérigraphie : nom de chaque borne de X1 à X6, liaisons,
nom et version. Le texte de chaque borne vient de son net : il suit donc le schéma.

Usage :  python marquage_tbts.py tbts.kicad_pcb   puis   python ../silk_refs.py tbts.kicad_pcb --keep "X.*"
"""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from marquage import ouvrir                                  # noqa: E402

m = ouvrir(sys.argv[1])
b, text, line, pads, net = m.b, m.text, m.line, m.pads, m.net


def nom(n):
    """Texte de la borne d'après son net ; vide si la borne est libre."""
    if n.startswith("unconnected-"):
        return ""
    n = n.split("/")[-1]
    for motif, s in ((r"(UI\d+)_P", r"\1"), (r"COM_[AB]", "COM"), (r"(DI\d+)_T", r"\1"), (r"(AO\d)", r"\1"),
                     (r"\+24V_(AUX\d|DI|EXT)", "24V"), (r"GND(_ISO\d)?", "0V"), (r"RS485_\d_([AB])", r"\1"),
                     (r"CAN_([HL])", r"CAN\1"), (r"SHIELD", "BLIND"), (r"TAMPER_EXT", "IN")):
        if re.fullmatch(motif, n):
            return re.sub(motif, s, n)
    raise SystemExit("net de borne inconnu : " + n)


# embases à 2 étages : bornes 1 à 8 en bas (ligne B, contre l'embase), 9 à 16 en haut (ligne H, derrière)
YB, YH, YT = 200.22, 198.75, 197.1
TITRES = {"X1": [("24 V CAPTEURS", 9, 16)], "X2": [("SORTIES 0-10 V", 9, 16)], "X3": [("CAPOT", 9, 10), ("RS-485 N°1", 13, 16)],
          "X4": [("RS-485 N°2", 9, 12)], "X5": [("EXT. CAN", 9, 13), ("24V DI", 15, 16)]}
for k in range(1, 7):
    ref = "X%d" % k
    p = pads(ref)
    for n, (x, y) in p.items():
        s = nom(net(ref, n))
        if s:
            h = 0.8 if len(s) > 3 or k == 6 else 1.0           # X6 : D36 est juste derrière
            text(s, x, (YB if int(n) <= 8 else YH) + (1.0 - h) / 2, h)
    for titre, n1, n2 in TITRES.get(ref, []):
        text(titre, (p[str(n1)][0] + p[str(n2)][0]) / 2, YT, 1.2, bold=True)
    if k < 6:
        text("B", p["8"][0] + 3.05, YB, 1.0, bold=True); text("H", p["8"][0] + 3.05, YH, 1.0, bold=True)
text("BORNIERS :  H = ÉTAGE HAUT   B = ÉTAGE BAS", 94, 181, 1.2)
text("TBTS SEULEMENT : NE JAMAIS RACCORDER LE 230 V", 94, 178, 1.5, bold=True)

# repères X1-X6 au centre de l'embase
for k in range(1, 7):
    p = pads("X%d" % k)
    m.repere("X%d" % k, (p["1"][0] + p["8"][0]) / 2, p["1"][1] + 5.6, 1.2)

# liaisons et service
text("PUISSANCE", 11.9, 20.2, 1.0)
assert net("J1", "1") == "+24V" and net("J1", "3") == "GND"
text("24V", 4.6, pads("J1")["1"][1]); text("0V", 4.6, pads("J1")["3"][1])
text("FAISCEAU CPU", 166.3, 20.2, 1.2)
text("SWD", 118, 55, 1.0)

# nom et version
text("ECU CHAUFFERIE", 84, 7, 1.8, bold=True)
text("CARTE ENTRÉES / SORTIES TBTS", 84, 10.2, 1.3)
text("Rév. A  -  12/2026", 84, 12.8, 1.2)
text("N° :", 77, 16, 1.2); line(79.3, 16.8, 92, 16.8)
m.enregistrer()
