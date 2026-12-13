"""
usb_bord.py - Avance la prise USB-C J6 au bord de la carte CPU et refait la liaison USB (13/12/2026).

Le trait « PCB Edge » de l'empreinte de J6 est mis sur le contour de la carte. D11 (ESD) passe entre J6 et les
résistances série R73 / R74, R71 et R72 (CC1, CC2) à côté. Usage, Python de KiCad, une seule fois :
    python usb_bord.py ecu_cpu.kicad_pcb
"""
import sys

import pcbnew

b = pcbnew.LoadBoard(sys.argv[1])
MM = pcbnew.FromMM
V = lambda x, y: pcbnew.VECTOR2I(MM(x), MM(y))
F = {r: b.FindFootprintByReference(r) for r in ("J6", "D11", "R71", "R72", "R73", "R74", "R75")}
P = "/Communications/"
USB = {P + n for n in ("USB_C_DP", "USB_C_DM", "USB_C_VBUS", "USB_CC1", "USB_CC2")}

# 1. ancien tracé : nets de la prise, et bouts de masse accrochés à J6, D11, R71, R72
pads = [q for r in ("J6", "D11", "R71", "R72") for q in F[r].Pads() if q.GetNetname() == "GND"]
gnd = [t for t in b.GetTracks() if t.GetNetname() == "GND"]
old, front = set(), []
for i, t in enumerate(gnd):
    if any(q.IsOnLayer(t.GetLayer()) and q.HitTest(p) for q in pads for p in (t.GetStart(), t.GetEnd())):
        old.add(i); front.append(t)
while front:                                       # suit la chaîne jusqu'aux vias
    t = front.pop()
    if t.GetClass() == "PCB_VIA":
        continue
    for i, u in enumerate(gnd):
        if i not in old and {(p.x, p.y) for p in (t.GetStart(), t.GetEnd())} & {(p.x, p.y) for p in (u.GetStart(), u.GetEnd())}:
            old.add(i); front.append(u)
for t in [gnd[i] for i in old] + [t for t in b.GetTracks() if t.GetNetname() in USB]:
    if t.GetNetname() == "GND":
        print("masse retirée", [round(pcbnew.ToMM(v), 2) for v in (*t.GetStart(), *t.GetEnd())])
    b.Delete(t)

# 2. placement
bord = max(g.GetBoundingBox().GetCenter().x for g in F["J6"].GraphicalItems()
           if g.GetLayer() == pcbnew.Dwgs_User and not hasattr(g, "GetText"))
dx = MM(200.0) - bord
F["J6"].Move(pcbnew.VECTOR2I(dx, 0))
D = pcbnew.ToMM(dx)
print("J6 avancée de %.3f mm, x = %.3f" % (D, pcbnew.ToMM(F["J6"].GetPosition().x)))
for r, x, y, a in (("D11", 189.1, 70.0, 180), ("R71", 189.6, 72.6, 180), ("R72", 189.6, 67.4, 180)):
    F[r].SetOrientationDegrees(a); F[r].SetPosition(V(x, y))


def pad(r, n):
    q = next(q for q in F[r].Pads() if q.GetNumber() == n)
    return pcbnew.ToMM(q.GetPosition().x), pcbnew.ToMM(q.GetPosition().y)


def net(n):
    return b.FindNet(n)


def trk(n, pts, w=0.12, l="F.Cu"):
    for p, q in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b); t.SetStart(V(*p)); t.SetEnd(V(*q)); t.SetWidth(MM(w))
        t.SetLayer(b.GetLayerID(l)); t.SetNet(net(n)); b.Add(t)


def via(n, x, y):
    v = pcbnew.PCB_VIA(b); v.SetPosition(V(x, y)); v.SetWidth(MM(0.4)); v.SetDrill(MM(0.2)); v.SetNet(net(n)); b.Add(v)


# 3. tracé
xj = pad("J6", "A6")[0]
dp, dm, vb = P + "USB_C_DP", P + "USB_C_DM", P + "USB_C_VBUS"
trk(dm, [(xj, 69.75), (191.2, 69.75), (190.5, 69.05), pad("D11", "3")])
trk(dp, [(xj, 70.25), (191.2, 70.25), (190.5, 70.95), pad("D11", "1")])
trk(dp, [(xj, 69.25), (xj + 0.9, 69.25), (xj + 0.9, 70.25), (xj, 70.25)])            # A6-B6, sous la prise
trk(dm, [(xj, 70.75), (191.7, 70.75)]); via(dm, 191.7, 70.75); via(dm, 191.5, 69.75)   # A7-B7
trk(dm, [(191.7, 70.75), (191.5, 70.55), (191.5, 69.75)], l="B.Cu")
trk(dm, [pad("D11", "3"), pad("D11", "4")]); trk(dp, [pad("D11", "1"), pad("D11", "6")])  # sous D11, en ligne
x4, y4 = pad("D11", "4"); x2, y2 = pad("R74", "2")
trk(dm, [(x4, y4), (x4 - (y4 - y2), y2), (x2, y2)])
x6, y6 = pad("D11", "6"); x3, y3 = pad("R73", "2")
trk(dp, [(x6, y6), (x6, y3 - (x6 - x3)), (x3, y3)])
x1, y1 = pad("R71", "1")
trk(P + "USB_CC1", [(xj, 71.25), (x1 + (y1 - 71.25), 71.25), (x1, y1)])
x1, y1 = pad("R72", "1")
trk(P + "USB_CC2", [(xj, 68.25), (x1 + (68.25 - y1), 68.25), (x1, y1)])
for y in (67.6, 72.4):
    trk(vb, [(xj, y), (191.5, y)], 0.25); via(vb, 191.5, y)
trk(vb, [(191.5, 67.6), (190.9, 68.2), (190.9, 71.8), (191.5, 72.4)], 0.25, "In3.Cu")
trk(vb, [pad("D11", "5"), (188.7, 70.0), (189.1, 70.4)], 0.2); via(vb, 189.1, 70.4)
trk(vb, [(189.1, 70.4), (190.9, 70.4)], 0.25, "In3.Cu")
x1, y1 = pad("R75", "1")
trk(vb, [(191.5, 67.6), (191.5, 66.3), (189.8, 64.6), (189.8, y1 + x1 - 189.8), (x1, y1)], 0.2)
x2, y2 = pad("D11", "2")
trk("GND", [(x2, y2), (189.5, y2), (189.1, 69.6)], 0.2); via("GND", 189.1, 69.6)
for r in ("R71", "R72"):
    x2, y2 = pad(r, "2")
    trk("GND", [(x2, y2), (x2 - 0.8, y2)], 0.2); via("GND", x2 - 0.8, y2)
trk("GND", [(xj, 66.8), (xj, 66.0)], 0.3)
trk("GND", [(xj, 73.2), (xj, 74.0)], 0.3)
for r, x, y in (("J6", 195.5, 64.0), ("D11", 185.6, 70.0), ("R71", 189.6, 73.67), ("R72", 189.6, 66.33), ("R73", 186.0, 73.76)):
    t = F[r].Reference(); t.SetPosition(V(x, y)); t.SetTextAngleDegrees(0)
b.BuildConnectivity()
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(sys.argv[1], b)
