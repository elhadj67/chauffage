"""
marquage_tbts.py - Marquages d'installation de la carte TBTS sur la sérigraphie : nom de chaque borne de X1 à X13, liaisons,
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
    """Texte de la borne d'après son net."""
    n = n.split("/")[-1]
    for motif, s in ((r"(UI\d+)_P", r"\1"), (r"COM_[AB]", "COM"), (r"(DI\d+)_T", r"\1"), (r"(AO\d)", r"\1"),
                     (r"\+24V_(AUX\d|DI|EXT)", "24V"), (r"GND(_ISO\d)?", "0V"), (r"RS485_\d_([AB])", r"\1"),
                     (r"CAN_([HL])", r"CAN\1"), (r"SHIELD", "BLIND"), (r"TAMPER_EXT", "IN")):
        if re.fullmatch(motif, n):
            return re.sub(motif, s, n)
    raise SystemExit("net de borne inconnu : " + n)


# rangée avant (X1-X4, X6, X7) : textes entre les deux rangées ; rangée arrière : textes derrière le bornier
for ref in ("X1", "X2", "X3", "X4", "X6", "X7"):
    for n, (x, y) in pads(ref).items():
        text(nom(net(ref, n)), x, 201.95, 0.8)
TITRES = {"X5": "24 V CAPTEURS", "X9": "SORTIES 0-10 V", "X13": "CAPOT", "X10": "RS-485 N°1", "X11": "RS-485 N°2",
          "X12": "EXT. CAN", "X8": "DI"}
for ref, titre in TITRES.items():
    p = pads(ref)
    for n, (x, y) in p.items():
        s = nom(net(ref, n))
        # X9 : F11 est juste derrière le bornier ; la borne 1 garde la place du triangle de repérage
        text(s, x, 190.5 if ref == "X9" and n != "1" else 189.6, 0.8 if len(s) > 3 else 1.0)
    cx = sum(x for x, _ in p.values()) / len(p)
    dx, y, h = {"X9": (5.4, 188.5, 1.2), "X12": (-2.4, 187.9, 1.2), "X8": (5.2, 189.6, 1.2)}.get(ref, (0, 187.9, 1.2))
    text(titre, cx + dx, y, h, bold=True)
text("TBTS SEULEMENT : NE JAMAIS RACCORDER LE 230 V", 94, 178, 1.5, bold=True)

# repères X1-X13 au centre du bornier : à côté, ils se confondraient avec le bornier voisin
for k in range(1, 14):
    p = pads("X%d" % k)
    m.repere("X%d" % k, sum(x for x, _ in p.values()) / len(p), p["1"][1] + 6.4, 1.2)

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
