"""
gen_pcb_tbts.py - Crée la carte d'entrées TBTS (tbts.kicad_pcb) à partir du schéma : contour 185 x 215 mm
(hw/COFFRET_SPEC.md §4.2), 4 couches, règles, empreintes et nets de la netlist, placement par zones fonctionnelles,
plans de masse et de 3,3 V.

Empilage : F.Cu signaux, In1.Cu plan GND, In2.Cu plan +3V3, B.Cu signaux + remplissage GND.

Implantation (origine en haut à gauche, borniers en bas, fiches vers le bas) :
  rangée 1 (bord)     : X1 X2 (UI 1-8) | X3 X4 (UI 9-16) | X6 X7 (DI 1-16)
  rangée 2 (derrière) : X5 (24 V capteurs) X9 (AO) X13 (capot) X10 X11 (RS-485) X12 (CAN) X8 (communs DI)
  au-dessus : frontal UI A à gauche, frontal UI B au milieu, isolateurs DI à droite, sorties 0-10 V en haut à gauche,
  co-processeur RA4E2 au centre en haut, alimentation en haut à gauche, faisceau J2 vers la CPU en haut à droite.
À valider avec la mécanique : deux rangées de borniers 1 étage côte à côte ne s'enfichent pas (la fiche de la rangée 2
passe au-dessus de l'embase de la rangée 1) ; prévoir des embases 2 étages (Phoenix MCD / MCDN 1,5 au pas de 3,5 mm)
dont l'empreinte remplacera les deux rangées.

À lancer avec le Python de KiCad, après l'export de la netlist :
    kicad-cli sch export netlist --format kicadxml -o tbts.xml tbts.kicad_sch
    D:/2-Tools/kicad/bin/python.exe gen_pcb_tbts.py
"""
import math
import os
import xml.etree.ElementTree as ET

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
FPDIR = "D:/2-Tools/kicad/share/kicad/footprints"
PROJLIB = os.path.normpath(os.path.join(HERE, "..", "lib", "ECU_CPU.pretty"))
W, H = 185.0, 215.0
MM = pcbnew.FromMM


def P(x, y):
    return pcbnew.VECTOR2I(MM(x), MM(y))


# ---------------------------------------------------------------- netlist
root = ET.parse(os.path.join(HERE, "tbts.xml")).getroot()
comps = {}
for c in root.find("components"):
    comps[c.get("ref")] = {"value": c.findtext("value"), "fp": c.findtext("footprint"),
                           "sheet": c.find("sheetpath").get("names").strip("/"),
                           "path": c.find("sheetpath").get("tstamps") + c.findtext("tstamps"),
                           "dnp": any(p.get("name") == "dnp" for p in c.findall("property"))}
pin_net, net_pins = {}, {}
for n in root.find("nets"):
    for nd in n.findall("node"):
        pin_net[(nd.get("ref"), nd.get("pin"))] = n.get("name")
        net_pins.setdefault(n.get("name"), []).append(nd.get("ref"))

# ---------------------------------------------------------------- carte, couches, règles
board = pcbnew.BOARD()
board.SetCopperLayerCount(4)
ds = board.GetDesignSettings()
ds.m_TrackMinWidth = MM(0.1)          # rétrécissements de Freerouting à l'entrée des pastilles au pas fin
ds.m_ViasMinSize = MM(0.6)
ds.m_MinThroughDrill = MM(0.2)        # vias thermiques des empreintes QFN (U29)
ds.m_HoleClearance = MM(0.2)
ds.m_CopperEdgeClearance = MM(0.3)

for (x1, y1, x2, y2) in ((0, 0, W, 0), (W, 0, W, H), (W, H, 0, H), (0, H, 0, 0)):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(pcbnew.Edge_Cuts)
    s.SetStart(P(x1, y1)); s.SetEnd(P(x2, y2)); s.SetWidth(MM(0.1)); board.Add(s)

nets = {}


def net(name):
    if name not in nets:
        ni = pcbnew.NETINFO_ITEM(board, name)
        board.Add(ni)
        nets[name] = ni
    return nets[name]


def load_fp(fpid):
    lib, name = fpid.split(":")
    path = PROJLIB if lib == "ECU_CPU" else os.path.join(FPDIR, lib + ".pretty")
    fp = pcbnew.FootprintLoad(path, name)
    if fp is None:
        raise RuntimeError("empreinte introuvable : " + fpid)
    return fp


HOLES = ((4, 4), (W - 4, 4), (4, 184), (W - 4, 184))
for k, (x, y) in enumerate(HOLES):
    mh = load_fp("MountingHole:MountingHole_3.2mm_M3_Pad_Via")
    mh.SetReference("H%d" % (k + 1)); mh.SetValue("M3"); mh.SetPosition(P(x, y))
    for pad in mh.Pads():
        pad.SetNet(net("GND"))
    board.Add(mh)

fps = {}
for ref, c in comps.items():
    fp = load_fp(c["fp"])
    fp.SetReference(ref); fp.SetValue(c["value"]); fp.SetPath(pcbnew.KIID_PATH(c["path"]))
    for pad in fp.Pads():
        n = pin_net.get((ref, pad.GetNumber()))
        if n:
            pad.SetNet(net(n))
    if c["dnp"]:
        try:
            fp.SetDNP(True)
        except Exception:
            pass
    board.Add(fp)
    fps[ref] = fp

# ---------------------------------------------------------------- placement
RES = 0.25
NX, NY = int(W / RES), int(H / RES)
occ = bytearray(NX * NY)


def bbox(fp, margin):
    cy = fp.GetCourtyard(pcbnew.F_CrtYd)
    b = cy.BBox() if cy.OutlineCount() else fp.GetBoundingBox(False)
    return (pcbnew.ToMM(b.GetLeft()) - margin, pcbnew.ToMM(b.GetTop()) - margin,
            pcbnew.ToMM(b.GetRight()) + margin, pcbnew.ToMM(b.GetBottom()) + margin)


def cells(b):
    x1, y1, x2, y2 = b
    return (max(0, int(x1 / RES)), max(0, int(y1 / RES)), min(NX - 1, int(math.ceil(x2 / RES))), min(NY - 1, int(math.ceil(y2 / RES))))


def free(b):
    x1, y1, x2, y2 = b
    if x1 < 0.5 or y1 < 0.5 or x2 > W - 0.5 or y2 > H - 0.5:
        return False
    i1, j1, i2, j2 = cells(b)
    for j in range(j1, j2 + 1):
        if any(occ[j * NX + i1: j * NX + i2 + 1]):
            return False
    return True


def mark(b):
    i1, j1, i2, j2 = cells(b)
    for j in range(j1, j2 + 1):
        occ[j * NX + i1: j * NX + i2 + 1] = b"\x01" * (i2 - i1 + 1)


def put(ref, x, y, rot=0.0, margin=0.3, search=True):
    fp = fps[ref]
    fp.SetOrientationDegrees(rot)
    fp.SetPosition(P(x, y))
    if not search:
        mark(bbox(fp, margin))
        return True
    for r in range(0, 500):
        step = 0.5 * r
        nk = max(8, int(8 * r))
        pts = [(0, 0)] if r == 0 else [(step * math.cos(2 * math.pi * k / nk), step * math.sin(2 * math.pi * k / nk)) for k in range(nk)]
        for dx, dy in pts:
            fp.SetPosition(P(x + dx, y + dy))
            b = bbox(fp, margin)
            if free(b):
                mark(b)
                return True
    print("placement impossible :", ref)
    return False


# borniers : broche 1 à (x, y), corps et fiche vers le bas
R1, R2 = 205.5, 193.0
STEP8 = 30.6
TB = {"X1": (3.4, R1), "X2": (3.4 + STEP8, R1), "X3": (3.4 + 2 * STEP8, R1), "X4": (3.4 + 3 * STEP8, R1),
      "X6": (3.4 + 4 * STEP8, R1), "X7": (3.4 + 5 * STEP8, R1),
      "X5": (3.4, R2), "X9": (34.0, R2), "X13": (64.6, R2), "X10": (77.4, R2), "X11": (95.0, R2), "X12": (112.0, R2),
      "X8": (132.5, R2)}
ANCHORS = {
    # alimentation (haut gauche) et faisceau vers la CPU (haut droite)
    "J1": (10, 10, 0), "U2": (30, 14, 0), "L1": (42, 14, 0), "U3": (55, 10, 0), "U4": (55, 22, 0),
    "J2": (155, 8, 0), "U6": (150, 26, 0), "D3": (160, 30, 0), "F26": (175, 30, 90),
    # co-processeur
    "U1": (100, 38, 0), "Y1": (88, 30, 0), "U5": (118, 26, 0), "J3": (118, 50, 0),
    # sorties 0-10 V (au-dessus du frontal UI A, vers X9)
    "U29": (35, 62, 0), "U30": (20, 75, 0), "U31": (50, 75, 0),
    # frontal UI A (UI 1-8)
    "U7": (30, 120, 0), "U8": (30, 106, 0), "U9": (12, 100, 0),
    "U10": (8, 150, 0), "U11": (23, 150, 0), "U12": (38, 150, 0), "U13": (53, 150, 0),
    # frontal UI B (UI 9-16)
    "U14": (92, 120, 0), "U15": (92, 106, 0), "U16": (74, 100, 0),
    "U17": (70, 150, 0), "U18": (85, 150, 0), "U19": (100, 150, 0), "U20": (115, 150, 0),
    # entrées TOR : 8 x ISO1212 en 2 colonnes
    "U21": (140, 95, 0), "U22": (165, 95, 0), "U23": (140, 115, 0), "U24": (165, 115, 0),
    "U25": (140, 135, 0), "U26": (165, 135, 0), "U27": (140, 155, 0), "U28": (165, 155, 0),
}
for (hx, hy) in HOLES:
    mark((hx - 4, hy - 4, hx + 4, hy + 4))
for ref, (x, y) in TB.items():
    put(ref, x, y, 0, margin=0.2, search=False)
for ref, (x, y, r) in ANCHORS.items():
    put(ref, x, y, r, margin=0.6)

ALL_ANCH = set(ANCHORS) | set(TB)
RAILS = ("GND", "+3V3", "+5V", "+5V6", "+24V", "+24V_DI", "COM_A", "COM_B", "SHIELD")
SHEET_MAIN = {"Alimentation": "U2", "Co-processeur": "U1", "Entrées universelles 1-8": "U7", "Entrées universelles 9-16": "U14",
              "Entrées TOR": "U21", "Sorties 0-10 V": "U29", "Borniers": "J2"}


def owner(ref):
    score = {}
    for (r, pin), n in pin_net.items():
        if r != ref or n in RAILS:
            continue
        for o in net_pins.get(n, []):
            if o != ref and o in ALL_ANCH:
                score[o] = score.get(o, 0) + (1 if o in TB else 2)      # les circuits l'emportent sur les borniers
    if score:
        return max(score, key=score.get)
    return SHEET_MAIN.get(comps[ref]["sheet"], "U1")


rest = [r for r in comps if r not in ALL_ANCH]
rest.sort(key=lambda r: -(pcbnew.ToMM(fps[r].GetBoundingBox(False).GetWidth()) * pcbnew.ToMM(fps[r].GetBoundingBox(False).GetHeight())))
for ref in rest:
    o = owner(ref)
    ox, oy = pcbnew.ToMM(fps[o].GetPosition().x), pcbnew.ToMM(fps[o].GetPosition().y)
    if o in TB:                       # protection d'entrée : juste au-dessus de la borne concernée
        pins = [p for p in fps[o].Pads() if p.GetNetname() and any(pin_net.get((ref, q.GetNumber())) == p.GetNetname() for q in fps[ref].Pads())]
        if pins:
            ox = pcbnew.ToMM(pins[0].GetPosition().x)
        oy = 186.0 if o in ("X1", "X2", "X3", "X4", "X6", "X7") else 180.0
    put(ref, ox, oy, 0, margin=0.25)


# ---------------------------------------------------------------- plans
def zone(layer, netname):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer); z.SetNet(net(netname))
    ol = z.Outline(); ol.NewOutline()
    for x, y in ((0.5, 0.5), (W - 0.5, 0.5), (W - 0.5, H - 0.5), (0.5, H - 0.5)):
        ol.Append(MM(x), MM(y))
    z.SetLocalClearance(MM(0.2)); z.SetMinThickness(MM(0.2))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    board.Add(z)


zone(pcbnew.In1_Cu, "GND")
zone(pcbnew.In2_Cu, "+3V3")
zone(pcbnew.B_Cu, "GND")
pcbnew.ZONE_FILLER(board).Fill(board.Zones())

out = os.path.join(HERE, "tbts.kicad_pcb")
board.Save(out)
print("carte : %d empreintes, %d nets -> %s" % (len(fps), len(nets), out))
