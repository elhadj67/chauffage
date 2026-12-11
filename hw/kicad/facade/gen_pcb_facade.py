"""
gen_pcb_facade.py - Crée la carte de façade (facade.kicad_pcb) à partir du schéma : carte 2 couches en L, cotes de
la CAO du coffret (hw/cao/build_v7.py : facade, BTN, ENC, LEDS, FAC_BOSS, connecteur carte-à-carte, entretoises CPU).

Repère : vue de face (côté panneau = F.Cu), X = x_CAO + 125, Y = 95 - y_CAO.
  - bande basse 255 x 55 mm (touches, codeur) + colonne droite 80 x 125 mm (voyants) ;
  - touches, codeur et LED sur la face avant (vers le panneau) ; connecteur J1 vers la CPU sur la face arrière,
    dans la bande qui recouvre le bas de la carte CPU (Y 125-140) ;
  - 4 trous M2,5 vers les bossages du panneau, 2 trous M3 pour les entretoises CPU / façade (en face de H5 et H3
    de la carte CPU ; J1 en face de J7, broche à broche).

À lancer avec le Python de KiCad, après l'export de la netlist :
    kicad-cli sch export netlist --format kicadxml -o facade.xml facade.kicad_sch
    D:/2-Tools/kicad/bin/python.exe gen_pcb_facade.py
"""
import math
import os
import xml.etree.ElementTree as ET

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
FPDIR = "D:/2-Tools/kicad/share/kicad/footprints"
MM = pcbnew.FromMM


def P(x, y):
    return pcbnew.VECTOR2I(MM(x), MM(y))


def cad(x, y):
    """coordonnées de la CAO (mm, y vers le haut) -> carte (vue de face, Y vers le bas)"""
    return (x + 125.0, 95.0 - y)


OUTLINE = [(0, 125), (175, 125), (175, 0), (255, 0), (255, 180), (0, 180)]

root = ET.parse(os.path.join(HERE, "facade.xml")).getroot()
comps = {}
for c in root.find("components"):
    comps[c.get("ref")] = {"value": c.findtext("value"), "fp": c.findtext("footprint"),
                           "path": c.find("sheetpath").get("tstamps") + c.findtext("tstamps").split()[0]}
pin_net = {}
for n in root.find("nets"):
    for nd in n.findall("node"):
        pin_net[(nd.get("ref"), nd.get("pin"))] = n.get("name")

board = pcbnew.BOARD()
board.SetCopperLayerCount(2)
ds = board.GetDesignSettings()
ds.m_TrackMinWidth = MM(0.15)
ds.m_CopperEdgeClearance = MM(0.5)
for (x1, y1), (x2, y2) in zip(OUTLINE, OUTLINE[1:] + OUTLINE[:1]):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(pcbnew.Edge_Cuts)
    s.SetStart(P(x1, y1)); s.SetEnd(P(x2, y2)); s.SetWidth(MM(0.1)); board.Add(s)

nets = {}


def net(name):
    if name not in nets:
        ni = pcbnew.NETINFO_ITEM(board, name); board.Add(ni); nets[name] = ni
    return nets[name]


def load_fp(fpid):
    lib, name = fpid.split(":")
    fp = pcbnew.FootprintLoad(os.path.join(FPDIR, lib + ".pretty"), name)
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    return fp


# trous : bossages du panneau (M2,5) et entretoises CPU / façade (M3)
HOLES = [(cad(*p), "MountingHole:MountingHole_2.7mm_M2.5") for p in ((-120, -80), (125, -80), (125, 90), (55, 90))] + \
        [(cad(*p), "MountingHole:MountingHole_3.2mm_M3") for p in ((-100, -37.5), (46, -41))]   # en face de H5 et H3 de la CPU
for k, ((x, y), fpid) in enumerate(HOLES):
    mh = load_fp(fpid); mh.SetReference("H%d" % (k + 1)); mh.SetValue(fpid.split("_")[-1]); mh.SetPosition(P(x, y))
    board.Add(mh)

fps = {}
for ref, c in comps.items():
    fp = load_fp(c["fp"])
    fp.SetReference(ref); fp.SetValue(c["value"]); fp.SetPath(pcbnew.KIID_PATH(c["path"]))
    for pad in fp.Pads():
        n = pin_net.get((ref, pad.GetNumber()))
        if n:
            pad.SetNet(net(n))
    board.Add(fp); fps[ref] = fp


def put(ref, x, y, rot=0.0, back=False):
    fp = fps[ref]
    fp.SetPosition(P(x, y))
    if back:
        fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    fp.SetOrientationDegrees(rot)


# touches (centre du capuchon = centre de l'empreinte), codeur (axe à (7,5 ; 2,5) de la broche A), voyants
for i, (x, y) in enumerate(((-105, -62), (-65, -62), (-25, -62), (15, -62)), 1):
    put("SW%d" % i, *cad(x, y))
ex, ey = cad(110, -50)
put("SW5", ex - 7.5, ey - 2.5)
LED_XY = [cad(75, y) for y in (80, 60, 40, 20)]            # Marche, Alarme, Bus, Défaut
for i, (x, y) in enumerate(LED_XY, 1):
    put("D%d" % i, x, y, 0)                                 # cathode (1) à gauche
    put("Q%d" % i, x + 9, y + 1, 90)
    put("R%d" % (2 * i - 1), x, y - 4, 0)                   # résistance série au-dessus
    put("R%d" % (2 * i), x + 14, y + 1, 90)                 # rappel de grille
# connecteur vers la CPU (face arrière), rangées horizontales ; découplage à côté
jx, jy = cad(-40, -37.5)
put("J1", jx, jy, 90, back=True)
for pad in fps["J1"].Pads():                                # masses du connecteur reliées en plein au plan
    if pad.GetNetname() == "GND":
        pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
put("C1", jx + 12, jy, 90)
put("C2", jx + 9, jy, 90)


def zone(layer):
    z = pcbnew.ZONE(board); z.SetLayer(layer); z.SetNet(net("GND"))
    ol = z.Outline(); ol.NewOutline()
    for x, y in OUTLINE:
        ol.Append(MM(x), MM(y))
    z.SetLocalClearance(MM(0.3)); z.SetMinThickness(MM(0.25))
    board.Add(z)


zone(pcbnew.F_Cu)
zone(pcbnew.B_Cu)
# bandes interdites aux pistes le long des bords rentrants du L (Freerouting n'y respecte pas l'écart au contour)
for (x1, y1, x2, y2) in ((0, 125, 175.7, 125.7), (175, 0, 175.7, 125.7)):
    k = pcbnew.ZONE(board); k.SetIsRuleArea(True); k.SetZoneName("BORD_L")
    k.SetDoNotAllowTracks(True); k.SetDoNotAllowVias(True); k.SetDoNotAllowZoneFills(False)
    k.SetDoNotAllowPads(False); k.SetDoNotAllowFootprints(False); k.SetLayerSet(pcbnew.LSET.AllCuMask())
    ol = k.Outline(); ol.NewOutline()
    for x, y in ((x1, y1), (x2, y1), (x2, y2), (x1, y2)):
        ol.Append(MM(x), MM(y))
    board.Add(k)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
out = os.path.join(HERE, "facade.kicad_pcb")
board.Save(out)
print("carte : %d empreintes, %d nets -> %s" % (len(fps), len(nets), out))
