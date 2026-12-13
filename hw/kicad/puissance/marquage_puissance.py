"""
marquage_puissance.py - Marquages d'installation de la carte de puissance sur la sérigraphie (dessins de la carte, pas
des empreintes) : danger 230 V, limite 230 V / TBTS, borniers, positions des commutateurs, fusible, nom et version.
Remplace ses propres marquages à chaque lancement : tous les dessins de carte en F.Silkscreen viennent de ce script.

Usage :  python marquage_puissance.py puissance.kicad_pcb   puis   python ../silk_refs.py puissance.kicad_pcb

Commutateurs SW1-SW12 (NKK série G, fiche « Poles & circuits » et vue « Straight PC ») : levier vers la broche 1 ->
contact 2-3 fermé -> bobine à 0 V -> marche forcée « 1 » ; levier vers la broche 3 -> contact 2-1 -> « AUTO ».
Les deux rangées sont tournées de 180° l'une par rapport à l'autre, d'où un sens opposé : les repères suivent la broche 1.
"""
import sys

import pcbnew

MM, TO = pcbnew.FromMM, pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1])
for d in [d for d in b.GetDrawings() if d.GetLayer() == pcbnew.F_SilkS]:
    b.Delete(d)


def V(x, y):
    return pcbnew.VECTOR2I(MM(x), MM(y))


def text(s, x, y, h=1.0, ang=0, bold=False):
    t = pcbnew.PCB_TEXT(b)
    t.SetText(s); t.SetLayer(pcbnew.F_SilkS); t.SetPosition(V(x, y))
    t.SetTextSize(pcbnew.VECTOR2I(MM(h), MM(h))); t.SetTextThickness(MM(h * (0.2 if bold else 0.15)))
    t.SetTextAngle(pcbnew.EDA_ANGLE(ang, pcbnew.DEGREES_T))
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER); t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
    b.Add(t)


def line(x1, y1, x2, y2, w=0.2):
    s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(V(x1, y1)); s.SetEnd(V(x2, y2)); s.SetWidth(MM(w)); s.SetLayer(pcbnew.F_SilkS)
    b.Add(s)


def dashes(x1, y1, x2, y2, on=2.0, off=1.0):
    n = max(abs(x2 - x1), abs(y2 - y1)); ux, uy = (x2 - x1) / n, (y2 - y1) / n
    p = 0.0
    while p < n:
        q = min(p + on, n)
        line(x1 + ux * p, y1 + uy * p, x1 + ux * q, y1 + uy * q, 0.25)
        p = q + off


def danger(x, y, a):
    """Triangle de danger électrique (côté a, centré en x, pointe en y) avec l'éclair."""
    h = a * 0.866
    for p in ((x, y, x + a / 2, y + h), (x + a / 2, y + h, x - a / 2, y + h), (x - a / 2, y + h, x, y)):
        line(*p, w=0.4)
    e = [(0.06, 0.28), (-0.09, 0.60), (0.06, 0.56), (-0.03, 0.86)]
    for (u, v), (s, t) in zip(e, e[1:]):
        line(x + u * a, y + v * h, x + s * a, y + t * h, w=0.35)
    for u, v in ((-0.10, 0.74), (0.06, 0.75)):           # pointe de l'éclair
        line(x - 0.03 * a, y + 0.86 * h, x + u * a, y + v * h, w=0.3)


pads = lambda ref: {p.GetNumber(): (TO(p.GetPosition().x), TO(p.GetPosition().y))
                    for p in b.FindFootprintByReference(ref).Pads() if p.GetNumber()}
net = lambda ref, n: next(p.GetNetname() for p in b.FindFootprintByReference(ref).Pads() if p.GetNumber() == n)

# borniers des relais : J11-J16 au bord bas, J17-J22 au bord haut
for k in range(1, 13):
    p = pads("J%d" % (10 + k))
    assert net("J%d" % (10 + k), "1").endswith("Q%d_C" % k) and net("J%d" % (10 + k), "2").endswith("Q%d_NO" % k)
    low = p["1"][1] > 100
    y, yq = (200.9, 198.0) if low else (14.2, 17.0)
    text("COM", p["1"][0], y); text("NO", p["2"][0], y)
    text("Q%d" % k, (p["1"][0] + p["2"][0]) / 2, yq, 2.0, bold=True)

# commutateurs : repères selon la broche 1
for k in range(1, 13):
    r = "SW%d" % k
    assert net(r, "3") == "GND" and net(r, "1").endswith("DRV%d" % k) and net(r, "2").endswith("COIL%d" % k)
    p = pads(r); cx = (p["1"][0] + p["4"][0]) / 2
    s = 1 if p["1"][1] < p["3"][1] else -1              # +1 : broche 1 en haut
    text("1", cx, p["1"][1] - s * 2.35, 1.2, bold=True)
    text("AUTO", cx, p["3"][1] + s * 2.3, 1.0)
    text("0", cx - s * 3.45, p["2"][1], 1.0)

# secteur
p = pads("J1")
assert net("J1", "1").endswith("AC_L") and net("J1", "2").endswith("AC_N") and net("J1", "3").endswith("PE")
for n, s in (("1", "L"), ("2", "N"), ("3", "PE")):
    text(s, p[n][0], 200.6, 1.5, bold=True)
text("SECTEUR 230 V~ 50 Hz", p["2"][0], 197.6, 1.2)
text("F1 : T 2 A 250 V", 105.0, 187.2, 1.2, 90)
text("PE", pads("H1")["1"][0], 201.6, 2.0, bold=True)

# danger et limite 230 V / TBTS
danger(133, 150, 12)
text("DANGER", 133, 164, 2.5, bold=True); text("230 V~", 133, 168, 2.5, bold=True)
text("COUPER LE SECTEUR", 133, 172.2, 1.2); text("AVANT D'OUVRIR", 133, 174.4, 1.2)
text("SORTIES : 6 A 250 V~ MAX", 89.4, 30, 1.2, 90)
text("SORTIES : 6 A 250 V~ MAX", 87.8, 180, 1.2, 90)
dashes(92, 0.8, 92, 53.4)
dashes(89, 129, 89, 147.5); dashes(85.5, 148, 89, 148); dashes(1, 67, 3.4, 67); dashes(1, 148, 3.4, 148)
text("230 V~", 90.6, 9, 1.2, 90, bold=True); text("TBTS", 93.5, 9, 1.2, 90, bold=True)
text("230 V~", 90.4, 138, 1.0, 90, bold=True); text("TBTS", 87.6, 138, 1.0, 90, bold=True)

# liaison TBTS, SWD
for r, n, want in (("J2", "1", "+24V_LINK"), ("J2", "2", "CAN_H"), ("J2", "3", "GND"), ("J2", "4", "CAN_L")):
    assert net(r, n).endswith(want)
p = pads("J2")
text("24V", 119.2, p["1"][1]); text("0V", 119.2, p["3"][1])
text("CANH", 134.4, p["2"][1]); text("CANL", 134.4, p["4"][1])
text("LIAISON TBTS", 126.5, 3.6, 1.2)
text("SWD", 83.0, 111.2, 1.0)

# nom et version
text("ECU CHAUFFERIE", 106, 18, 1.8, bold=True)
text("CARTE DE PUISSANCE", 106, 21.2, 1.3)
text("Rév. A  -  12/2026", 106, 23.8, 1.2)
text("N° :", 99.2, 27, 1.2); line(101.5, 27.8, 114, 27.8)
b.Save(sys.argv[1])
print("marquages posés")
