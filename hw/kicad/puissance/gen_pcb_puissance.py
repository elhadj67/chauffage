"""
gen_pcb_puissance.py - Crée la carte de puissance 230 V (puissance.kicad_pcb) à partir du schéma : contour
145 x 215 mm (hw/COFFRET_SPEC.md §4.3), 2 couches en cuivre de 70 µm, empreintes et nets de la netlist, placement,
pistes 230 V tracées par le script (verrouillées), zones interdites pour le routage automatique de la partie TBTS.

Implantation (origine en haut à gauche) :
  - 12 relais en 2 rangées de 6, bobines face à face au centre. Rangée du bas K1-K6 avec borniers J11-J16 au bord bas,
    rangée du haut K7-K12 tournée de 180° avec borniers J17-J22 au bord haut ;
  - bande TBTS au milieu, entre les deux rangées de bobines : commutateurs de forçage, diodes, pilotes TPL7407L (U6 à
    gauche, U7 à droite) et, entre les deux, le co-processeur U1 (broches RLY / FB dans l'ordre des pilotes, sans
    croisement : sheet_copro_pw.py) avec son connecteur SWD J3 ;
  - colonne de droite : AC/DC IRM-60 (entrée 230 V en bas), filtre secteur et bornier J1 en bas à droite, trou PE ;
    alimentation basse tension, CAN et liaison J2 en haut à droite (TBTS).
Raisons : 12 embases MSTBA 2 points font 12 x 12,16 = 146 mm, plus que la carte, et une seconde rangée de relais
câblée vers le seul bord bas croiserait les bobines de la première sans pouvoir tenir les 6 mm d'isolement.

Isolement : classe de nets HV (secteur, contacts, RC) ; règle de 6 mm HV / TBTS dans puissance.kicad_dru.

À lancer avec le Python de KiCad, après l'export de la netlist :
    kicad-cli sch export netlist --format kicadxml -o puissance.xml puissance.kicad_sch
    D:/2-Tools/kicad/bin/python.exe gen_pcb_puissance.py
"""
import math
import os
import xml.etree.ElementTree as ET

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
FPDIR = "D:/2-Tools/kicad/share/kicad/footprints"
PROJLIB = os.path.normpath(os.path.join(HERE, "..", "lib", "ECU_CPU.pretty"))
W, H = 145.0, 215.0
MM = pcbnew.FromMM


def P(x, y):
    return pcbnew.VECTOR2I(MM(x), MM(y))


# ---------------------------------------------------------------- netlist
root = ET.parse(os.path.join(HERE, "puissance.xml")).getroot()
comps = {}
for c in root.find("components"):
    comps[c.get("ref")] = {"value": c.findtext("value"), "fp": c.findtext("footprint"),
                           "sheet": c.find("sheetpath").get("names").strip("/"),
                           "path": c.find("sheetpath").get("tstamps") + c.findtext("tstamps").split()[0],
                           "dnp": any(p.get("name") == "dnp" for p in c.findall("property"))}
pin_net, net_pins = {}, {}
for n in root.find("nets"):
    for nd in n.findall("node"):
        pin_net[(nd.get("ref"), nd.get("pin"))] = n.get("name")
        net_pins.setdefault(n.get("name"), []).append(nd.get("ref"))

# ---------------------------------------------------------------- carte, couches, règles
board = pcbnew.BOARD()
board.SetCopperLayerCount(2)
ds = board.GetDesignSettings()
ds.m_TrackMinWidth = MM(0.15)         # rétrécissements de Freerouting au pas de 0,5 mm du LQFP
ds.m_ViasMinSize = MM(0.6)
ds.m_MinThroughDrill = MM(0.2)        # vias thermiques du LMR36510
ds.m_HoleClearance = MM(0.25)
ds.m_CopperEdgeClearance = MM(0.5)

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
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    return fp


# trous de fixation isolés (non métallisés, hors de tout potentiel) ; le trou PE H1 vient du schéma
HOLES = ((4, 107), (W - 4, 4))
for k, (x, y) in enumerate(HOLES):
    mh = load_fp("MountingHole:MountingHole_3.2mm_M3")
    mh.SetReference("H%d" % (k + 2)); mh.SetValue("M3"); mh.SetPosition(P(x, y))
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
        fp.SetDNP(True)
    board.Add(fp)
    fps[ref] = fp

# ---------------------------------------------------------------- grille d'occupation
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


# ---------------------------------------------------------------- zones 230 V (interdites à la TBTS)
# cuivre 230 V à l'intérieur ; marge de 6 mm jusqu'au bord de chaque zone côté TBTS
HV_KEEPOUT = [(0, 0, 92, 67),            # rangée du haut : borniers, RC, contacts
              (0, 148, 89, H),           # rangée du bas
              (89, 128, W, H)]           # secteur : J1, filtre, entrée de l'IRM-60
for (hx, hy) in HOLES:
    mark((hx - 4, hy - 4, hx + 4, hy + 4))

# ---------------------------------------------------------------- relais, borniers, RC (placés et câblés ici)
COLS = [6.5 + 13.6 * k for k in range(6)]
YA = 140.0                               # bobines de la rangée du bas ; rangée du haut en symétrie centrale


def tf(row, ax, x, y):
    """coordonnées de la rangée du bas -> rangée demandée (le haut est la symétrie de centre (ax + 3,75, H/2))"""
    return (x, y) if row == 0 else (2 * ax + 7.5 - x, H - y)


hv_tracks = []                           # (net, couche, [points]) tracés après le placement


def relay_column(row, k):
    ax = COLS[k]
    i = k + 1 + 6 * row
    K, J, R, C = "K%d" % i, "J%d" % (10 + i), "R%d" % (19 + 3 * i), "C%d" % (25 + 2 * i)
    rot = 0 if row == 0 else 180
    T = lambda x, y: tf(row, ax, x, y)
    put(K, *T(ax, YA), rot, margin=0.2, search=False)
    put(J, *T(ax + 2.0, 204.5), rot, margin=0.0, search=False)
    put(R, *T(ax - 2.4, 170.0), rot + 270, margin=0.0, search=False)
    put(C, *T(ax - 2.4, 188.5), rot + 270, margin=0.0, search=False)
    qc, qno, qrc = "/Relais/Q%d_C" % i, "/Relais/Q%d_NO" % i, "/Relais/Q%d_RC" % i
    hv_tracks.append((qc, pcbnew.F_Cu, [T(ax, 160), T(ax + 7.5, 160)]))                       # 11 : deux pattes
    hv_tracks.append((qc, pcbnew.F_Cu, [T(ax + 3.75, 160), T(ax + 3.75, 172), T(ax + 2.0, 173.75), T(ax + 2.0, 204.5)]))
    hv_tracks.append((qc, pcbnew.F_Cu, [T(ax - 2.4, 170), T(ax + 3.75, 170)]))                # R -> COM
    hv_tracks.append((qno, pcbnew.B_Cu, [T(ax + 7.5, 165), T(ax + 7.5, 195), T(ax + 7.08, 197), T(ax + 7.08, 204.5)]))
    hv_tracks.append((qno, pcbnew.B_Cu, [T(ax - 2.4, 198.5), T(ax + 7.08, 198.5)]))
    hv_tracks.append((qno, pcbnew.B_Cu, [T(ax, 165), T(ax + 7.5, 165)]))                      # 14 : deux pattes
    hv_tracks.append(("unconnected-(K%d-Pad12)" % i, pcbnew.B_Cu, [T(ax, 155), T(ax + 7.5, 155)]))   # 12 (repos, libre)           # C -> NO
    hv_tracks.append((qrc, pcbnew.F_Cu, [T(ax - 2.4, 185.24), T(ax - 2.4, 188.5)]))           # R -> C


for row in (0, 1):
    for k in range(6):
        relay_column(row, k)

# secteur : J1 en bas à droite, filtre, IRM-60 tourné de 90° (entrée 230 V en bas à gauche, sortie 24 V en haut)
put("PS1", 97.0, 136.0, 90, margin=0.0, search=False)
put("J1", 110.0, 204.5, 0, margin=0.0, search=False)
put("H1", 139.0, 207.0, 0, margin=0.0, search=False)
put("F1", 97.0, 196.0, 90, margin=0.0, search=False)
put("L1", 110.0, 165.0, 90, margin=0.0, search=False)
put("C1", 110.0, 172.0, 0, margin=0.0, search=False)
put("RV1", 110.0, 182.0, 0, margin=0.0, search=False)
S = "/Secteur et 24 V/"
hv_tracks += [
    (S + "AC_L", pcbnew.F_Cu, [(110, 204.5), (110, 200), (106, 196), (97, 196)]),
    (S + "AC_LF", pcbnew.F_Cu, [(97, 178.2), (110, 178.2)]),
    (S + "AC_LF", pcbnew.F_Cu, [(110, 165), (110, 182)]),
    (S + "AC_N", pcbnew.F_Cu, [(115.08, 204.5), (115.08, 200), (120, 195), (120, 165)]),
    (S + "AC_N", pcbnew.F_Cu, [(117.5, 182), (120, 182)]),
    (S + "AC_LO", pcbnew.F_Cu, [(110, 155), (110, 150), (97, 137), (97, 136)]),
    (S + "AC_NO", pcbnew.F_Cu, [(120, 155), (120, 152), (103.75, 135.75), (103.75, 136)]),
    (S + "PE", pcbnew.F_Cu, [(120.16, 204.5), (139, 207)]),
]

for (x1, y1, x2, y2) in HV_KEEPOUT:
    mark((x1, y1, x2, y2))

# ---------------------------------------------------------------- bande TBTS : forçage, diodes, pilotes
for row in (0, 1):
    for k in range(6):
        i = k + 1 + 6 * row
        ax = COLS[k]
        T = lambda x, y: tf(row, ax, x, y)
        put("SW%d" % i, *T(ax + 2.5, 124.5), 0 if row == 0 else 180, margin=0.3)
        put("D%d" % (2 + i), *T(ax + 3.75, 134.0), 0 if row == 0 else 180, margin=0.3)
        for j, ref in enumerate(("R%d" % (17 + 3 * i), "R%d" % (18 + 3 * i), "C%d" % (24 + 2 * i))):   # relecture de bobine
            put(ref, *T(ax + 9.5, 121.0 + 3.5 * j), 90 if row == 0 else 270, margin=0.2)

ANCHORS = {
    # co-processeur au centre de la bande TBTS, entre les deux pilotes dont les entrées sont tournées vers lui
    "U1": (47, 107, 0), "U6": (17, 107, 180), "U7": (67, 107, 0),
    "C4": (39.2, 108.2, 180), "C5": (55.2, 107.5, 90), "C6": (44.75, 115.2, 270), "C7": (48.0, 98.6, 90), "C8": (45.0, 98.6, 90),
    "C10": (38.0, 102.6, 180), "Y1": (36.2, 106.0, 0), "C12": (36.0, 103.4, 0), "C11": (33.0, 107.5, 0), "R1": (34.0, 103.4, 0),
    "C9": (51.5, 115.6, 0), "R3": (48.0, 115.4, 90), "U2": (31.0, 99.0, 0), "C13": (27.5, 98.0, 90), "R4": (35.0, 98.0, 0),
    "R2": (35.0, 100.0, 0), "R5": (40.0, 99.0, 0), "D2": (40.0, 97.0, 0), "J3": (83, 106, 0),
    "C24": (13.5, 115.0, 0), "C25": (71.0, 115.0, 0),
    # alimentation basse tension, CAN et liaison J2 en haut à droite
    "U3": (134, 30, 0), "C14": (129, 30.5, 90), "C15": (139, 32, 90), "J2": (125, 8, 0), "D1": (140, 18, 0), "F2": (112, 8, 0),
    "U4": (120, 47, 0), "L2": (108, 48, 0), "C2": (136, 44, 0), "U5": (99, 48, 0), "C22": (95.5, 48, 90), "C23": (102.5, 48, 90),
}
ANCHORS.update({"R%d" % (7 + k): (23.4, 111.445 - 1.27 * (k - 1), 0) for k in range(1, 8)})      # rappels des entrées de U6
ANCHORS.update({"R%d" % (14 + k): (60.6, 102.555 + 1.27 * (k - 1), 180) for k in range(1, 6)})   # et de U7
POWER_LV = {"C16", "C17", "C18", "C19", "C20", "C21", "R6", "R7"}       # autour du LMR36510
for ref, (x, y, r) in ANCHORS.items():
    put(ref, x, y, r, margin=0.5 if ref[0] in "UJLYFD" else 0.1)

PLACED = set(ANCHORS) | {r for r in comps if r[0] in "KJ" or r in ("PS1", "F1", "L1", "C1", "RV1", "H1")} | \
    {"SW%d" % i for i in range(1, 13)} | {"D%d" % i for i in range(3, 15)} | \
    {"R%d" % (17 + 3 * i + j) for i in range(1, 13) for j in range(3)} | {"C%d" % (24 + 2 * i + j) for i in range(1, 13) for j in range(2)}
RAILS = ("GND", "+3V3", "+5V", "+24V")


def owner(ref):
    score = {}
    for (r, pin), n in pin_net.items():
        if r != ref or n in RAILS:
            continue
        for o in net_pins.get(n, []):
            if o != ref and o in PLACED and not (o == "U1" and comps[ref]["sheet"] == "Relais"):
                score[o] = score.get(o, 0) + (1 if o[0] in "KJ" else 2)
    if score:
        return max(score, key=score.get)
    if ref in POWER_LV:
        return "U4"
    return {"Co-processeur": "U1", "Relais": "U6", "Secteur et 24 V": "C2"}.get(comps[ref]["sheet"], "U1")


rest = [r for r in comps if r not in PLACED]
rest.sort(key=lambda r: -(pcbnew.ToMM(fps[r].GetBoundingBox(False).GetWidth()) * pcbnew.ToMM(fps[r].GetBoundingBox(False).GetHeight())))
for ref in rest:
    o = owner(ref)
    ox, oy = pcbnew.ToMM(fps[o].GetPosition().x), pcbnew.ToMM(fps[o].GetPosition().y)
    if o[0] == "K":                       # près de la bobine, côté bande TBTS
        oy = 130.0 if oy > H / 2 else 85.0
    put(ref, ox, oy, 0, margin=0.25)

# ---------------------------------------------------------------- pistes 230 V (verrouillées)
for name, layer, pts in hv_tracks:
    w = MM(1.5) if name.startswith(S) else MM(2.0)
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(P(x1, y1)); t.SetEnd(P(x2, y2)); t.SetWidth(w); t.SetLayer(layer)
        t.SetNet(net(name)); t.SetLocked(True)
        board.Add(t)


# ---------------------------------------------------------------- zones
def poly_zone(layer, netname, pts, keepout=False):
    z = pcbnew.ZONE(board)
    if keepout:
        z.SetIsRuleArea(True)
        z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowZoneFills(True)
        z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
        z.SetLayerSet(pcbnew.LSET.AllCuMask())
        z.SetZoneName("HV_KEEPOUT")
    else:
        z.SetLayer(layer); z.SetNet(net(netname))
        z.SetLocalClearance(MM(0.3)); z.SetMinThickness(MM(0.3))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    ol = z.Outline(); ol.NewOutline()
    for x, y in pts:
        ol.Append(MM(x), MM(y))
    board.Add(z)


for (x1, y1, x2, y2) in HV_KEEPOUT:
    poly_zone(None, None, [(x1, y1), (x2, y1), (x2, y2), (x1, y2)], keepout=True)

# plan de masse sur la seule partie TBTS (contour = carte moins les zones 230 V)
SELV = [(0.5, 67.5), (92.5, 67.5), (92.5, 0.5), (W - 0.5, 0.5), (W - 0.5, 127.5), (88.5, 127.5), (88.5, 147.5), (0.5, 147.5)]
poly_zone(pcbnew.B_Cu, "GND", SELV)
poly_zone(pcbnew.F_Cu, "GND", SELV)

# masse de la TVS et du transceiver CAN en liaison pleine (courants de choc) ; ailleurs un seul rayon suffit
# (min_resolved_spokes = 1 dans puissance.kicad_pro)
for ref, pins in (("D1", "3"), ("U3", "28")):
    for pad in fps[ref].Pads():
        if pad.GetNumber() in pins:
            pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)

out = os.path.join(HERE, "puissance.kicad_pcb")
board.Save(out)
print("carte : %d empreintes, %d nets -> %s" % (len(fps), len(nets), out))
