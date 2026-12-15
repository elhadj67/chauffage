"""
gen_pcb_cpu.py - Crée la carte CPU (ecu_cpu.kicad_pcb) à partir du schéma : contour 200 x 140 mm, 6 couches,
règles de conception, empreintes et nets de la netlist, placement par zones fonctionnelles, éclatement du BGA
(« dog-bones » vers des vias), plans de masse et d'alimentation.

À lancer avec le Python de KiCad :
    D:/2-Tools/kicad/bin/python.exe gen_pcb_cpu.py
La netlist ecu_cpu.xml est exportée au préalable par :
    kicad-cli sch export netlist --format kicadxml -o ecu_cpu.xml ecu_cpu.kicad_sch

Ce placement est un premier jet automatique : il regroupe chaque fonction autour de son circuit, avec les condensateurs
au plus près, mais il doit être repris à la main (orientation, découplage sous le BGA, longueurs SDRAM/RMII).
"""
import math
import os
import xml.etree.ElementTree as ET

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
FPDIR = "D:/2-Tools/kicad/share/kicad/footprints"
PROJLIB = os.path.normpath(os.path.join(HERE, "..", "lib", "ECU_CPU.pretty"))
W, H = 200.0, 140.0
MM = pcbnew.FromMM


def P(x, y):
    return pcbnew.VECTOR2I(MM(x), MM(y))


# ---------------------------------------------------------------- netlist
root = ET.parse(os.path.join(HERE, "ecu_cpu.xml")).getroot()
comps = {}
for c in root.find("components"):
    sp = c.find("sheetpath").get("tstamps")
    comps[c.get("ref")] = {"value": c.findtext("value"), "fp": c.findtext("footprint"),
                           "sheet": c.find("sheetpath").get("names").strip("/"),
                           "path": sp + c.findtext("tstamps"),
                           "fields": {f.get("name"): (f.text or "") for f in c.find("fields")},
                           "dnp": any(p.get("name") == "dnp" for p in c.findall("property"))}
pin_net, net_pins = {}, {}
for n in root.find("nets"):
    name = n.get("name")
    for nd in n.findall("node"):
        pin_net[(nd.get("ref"), nd.get("pin"))] = name
        net_pins.setdefault(name, []).append(nd.get("ref"))

# ---------------------------------------------------------------- carte, couches, règles
board = pcbnew.BOARD()
board.SetCopperLayerCount(6)
ds = board.GetDesignSettings()
ds.m_TrackMinWidth = MM(0.1)
ds.m_ViasMinSize = MM(0.4)
ds.m_MinThroughDrill = MM(0.2)
ds.m_HoleClearance = MM(0.15)
ds.m_CopperEdgeClearance = MM(0.3)
try:
    nc = ds.m_NetSettings.GetDefaultNetclass()
    nc.SetClearance(MM(0.1)); nc.SetTrackWidth(MM(0.12)); nc.SetViaDiameter(MM(0.4)); nc.SetViaDrill(MM(0.2))
except Exception as e:          # API variable selon la version
    print("classe de nets par défaut non réglée :", e)

# contour et trous de fixation M3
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


# H1-H4 aux coins ; H5 : entretoise CPU / façade (avec H3, sous la bande basse recouverte par la façade)
for k, (x, y) in enumerate(((4, 4), (W - 4, 4), (4, H - 4), (W - 4, H - 4), (150, 132.5))):
    mh = load_fp("MountingHole:MountingHole_3.2mm_M3_Pad_Via")
    mh.SetReference("H%d" % (k + 1)); mh.SetValue("M3"); mh.SetPosition(P(x, y))
    for pad in mh.Pads():
        pad.SetNet(net("GND"))
    board.Add(mh)

# ---------------------------------------------------------------- empreintes
fps = {}
for ref, c in comps.items():
    fp = load_fp(c["fp"])
    fp.SetReference(ref)
    fp.SetValue(c["value"])
    fp.SetPath(pcbnew.KIID_PATH(c["path"]))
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
# grille d'occupation à 0,25 mm (côté composants)
RES = 0.25
NX, NY = int(W / RES), int(H / RES)
occ = bytearray(NX * NY)


def bbox(fp, margin):
    b = fp.GetCourtyard(pcbnew.F_CrtYd).BBox() if fp.GetCourtyard(pcbnew.F_CrtYd).OutlineCount() else fp.GetBoundingBox(False)
    return (pcbnew.ToMM(b.GetLeft()) - margin, pcbnew.ToMM(b.GetTop()) - margin,
            pcbnew.ToMM(b.GetRight()) + margin, pcbnew.ToMM(b.GetBottom()) + margin)


def cells(b):
    x1, y1, x2, y2 = b
    return (max(0, int(x1 / RES)), max(0, int(y1 / RES)), min(NX - 1, int(math.ceil(x2 / RES))), min(NY - 1, int(math.ceil(y2 / RES))))


def free(b):
    x1, y1, x2, y2 = b
    if x1 < 1 or y1 < 1 or x2 > W - 1 or y2 > H - 1:
        return False
    i1, j1, i2, j2 = cells(b)
    for j in range(j1, j2 + 1):
        row = occ[j * NX + i1: j * NX + i2 + 1]
        if any(row):
            return False
    return True


def mark(b, val=1):
    i1, j1, i2, j2 = cells(b)
    for j in range(j1, j2 + 1):
        for i in range(i1, i2 + 1):
            occ[j * NX + i] = val


def put(ref, x, y, rot=0.0, margin=0.3, search=True):
    fp = fps[ref]
    fp.SetOrientationDegrees(rot)
    fp.SetPosition(P(x, y))
    if not search:
        mark(bbox(fp, margin))
        return True
    for r in range(0, 400):
        step = 0.5 * r
        pts = [(0, 0)] if r == 0 else [(step * math.cos(a), step * math.sin(a))
                                        for a in [2 * math.pi * k / max(8, int(8 * r)) for k in range(max(8, int(8 * r)))]]
        for dx, dy in pts:
            fp.SetPosition(P(x + dx, y + dy))
            b = bbox(fp, margin)
            if free(b):
                mark(b)
                return True
    print("placement impossible :", ref)
    return False


# ancres : circuits et connecteurs (positions en mm, origine en haut à gauche)
ANCHORS = {
    "U1": (100, 72, 0), "U8": (138, 72, 90), "U9": (100, 108, 0), "U10": (78, 108, 0),
    "U12": (165, 35, 0), "J5": (188, 20, 90), "J6": (196.3, 70, 90),
    "U13": (150, 112, 0), "U14": (175, 112, 0), "U15": (130, 125, 0), "J9": (165, 133, 0),
    "U11": (150, 47, 0),                       # J2 et J3 : face B, plus bas
    "U2": (25, 112, 0), "U3": (50, 112, 0), "U4": (40, 95, 0), "U5": (60, 125, 0), "U7": (75, 92, 0), "U6": (60, 95, 0),
    "J8": (8, 35, 90), "J1": (75, 55, 0), "U16": (30, 60, 0),
    "BT1": (25, 80, 0), "Y1": (88, 60, 0), "Y2": (88, 85, 0), "F1": (8, 125, 90), "C1": (12, 105, 0),
}
# réserve autour du BGA (éclatement) et des trous de fixation
mark((100 - 9.5, 72 - 9.5, 100 + 9.5, 72 + 9.5))
for (hx, hy) in ((4, 4), (W - 4, 4), (4, H - 4), (W - 4, H - 4), (150, 132.5)):
    mark((hx - 4, hy - 4, hx + 4, hy + 4))
for ref, (x, y, r) in ANCHORS.items():
    put(ref, x, y, r, margin=0.5, search=(ref != "U1"))
# J7 (vers la façade) sur la face B, côté panneau, en face de J1 de la façade (CAO x -40, y -37,5) ;
# repère de la carte vu de la face F (arrière) : x_CAO = 50 - X, y_CAO = 95 - Y. Tourné de 270° : broche n sur broche n.
fps["J7"].SetPosition(P(90, 132.5))
fps["J7"].Flip(fps["J7"].GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
fps["J7"].SetOrientationDegrees(270)
# J2 et J3 au dos, là où arrivent les nappes de l'écran (voir ecran_dos.py, qui place aussi le rétroéclairage)
for ref, x, y in (("J2", 146.85, 52.7), ("J3", 94.75, 58.4)):
    fps[ref].SetPosition(P(x, y))
    fps[ref].Flip(fps[ref].GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
for ref, nums in (("J7", None), ("U2", ("9",))):           # masses de J7 et pad thermique du LMR36510 : plein au plan
    for pad in fps[ref].Pads():
        if pad.GetNetname() == "GND" and (nums is None or pad.GetNumber() in nums):
            pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)


def owner(ref):
    """Circuit le plus lié à ce composant (hors masses et rails)."""
    c = comps[ref]
    pl = c["fields"].get("Placement", "")
    for a in ANCHORS:
        if (" " + a + " ") in (" " + pl.replace(",", " ") + " ") or pl.endswith(" " + a):
            return a
    score = {}
    for (r, pin), n in pin_net.items():
        if r != ref or n in ("GND", "+3V3", "+5V", "+3.3VA", "+24V_P", "GND_ISO1", "GND_ISO2"):
            continue
        for o in net_pins.get(n, []):
            if o != ref and o in ANCHORS:
                score[o] = score.get(o, 0) + 1
    if score:
        return max(score, key=score.get)
    sheet_main = {"MCU": "U1", "Alimentation": "U2", "Mémoires": "U8", "Écran": "J2", "Communications": "U12",
                  "Façade et service": "J7", "Connecteurs": "J9"}
    return sheet_main.get(c["sheet"], "U1")


rest = [r for r in comps if r not in ANCHORS]
rest.sort(key=lambda r: -(pcbnew.ToMM(fps[r].GetBoundingBox(False).GetWidth()) * pcbnew.ToMM(fps[r].GetBoundingBox(False).GetHeight())))
for ref in rest:
    o = owner(ref)
    ox, oy = pcbnew.ToMM(fps[o].GetPosition().x), pcbnew.ToMM(fps[o].GetPosition().y)
    put(ref, ox, oy, 0, margin=0.25)

# ---------------------------------------------------------------- éclatement du BGA (dog-bones)
u1 = fps["U1"]
cx, cy = pcbnew.ToMM(u1.GetPosition().x), pcbnew.ToMM(u1.GetPosition().y)
nvia = 0
for pad in u1.Pads():
    if pad.GetNetCode() <= 0 or pad.GetNetname().startswith("unconnected"):
        continue
    px, py = pcbnew.ToMM(pad.GetPosition().x), pcbnew.ToMM(pad.GetPosition().y)
    sx = 1 if px >= cx else -1
    sy = 1 if py >= cy else -1
    vx, vy = px + 0.4 * sx, py + 0.4 * sy
    t = pcbnew.PCB_TRACK(board); t.SetStart(pad.GetPosition()); t.SetEnd(P(vx, vy)); t.SetWidth(MM(0.12))
    t.SetLayer(pcbnew.F_Cu); t.SetNet(pad.GetNet()); board.Add(t)
    v = pcbnew.PCB_VIA(board); v.SetPosition(P(vx, vy)); v.SetWidth(MM(0.4)); v.SetDrill(MM(0.2))
    v.SetNet(pad.GetNet()); board.Add(v)
    nvia += 1

# ---------------------------------------------------------------- plans
def zone(layer, netname, prio=0):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer); z.SetNet(net(netname)); z.SetAssignedPriority(prio)
    ol = z.Outline(); ol.NewOutline()
    for x, y in ((0.5, 0.5), (W - 0.5, 0.5), (W - 0.5, H - 0.5), (0.5, H - 0.5)):
        ol.Append(MM(x), MM(y))
    z.SetLocalClearance(MM(0.1)); z.SetMinThickness(MM(0.1))   # 0,1 mm : le plan pénètre entre les vias du BGA (pas 0,8 mm)
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    board.Add(z)


zone(pcbnew.In1_Cu, "GND")
zone(pcbnew.In4_Cu, "+3V3")
zone(pcbnew.B_Cu, "GND")
pcbnew.ZONE_FILLER(board).Fill(board.Zones())

out = os.path.join(HERE, "ecu_cpu.kicad_pcb")
board.Save(out)
print("carte : %d empreintes, %d nets, %d vias d'eclatement -> %s" % (len(fps), len(nets), nvia, out))
