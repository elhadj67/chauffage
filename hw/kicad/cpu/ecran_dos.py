"""
ecran_dos.py - Déplace les connecteurs d'écran J2 et J3 au dos de la carte CPU, là où arrivent les nappes (14/12/2026).

Les nappes du Newhaven NHD-7.0-800480AF sortent par le bas de l'écran et se replient derrière lui : nappe image
(71 mm) centrée à X = 146,85, nappe tactile (66,5 mm) à X = 94,75. Sur la face B, côté écran, les contacts de la
nappe image regardent la carte (J2 : contacts dessous, Hirose FH12), ceux de la nappe tactile lui tournent le dos
(J3 : contacts dessus, TE 84953-6). Le circuit de rétroéclairage, éparpillé, est regroupé près de J2.

Étape 1 (déplacer, ôter les pistes au-delà de Y = COUPE) :  python ecran_dos.py prep carte.kicad_pcb a.kicad_pcb
Étape 2 (refaire les liaisons)                           :  python ../routeur_zone.py a.kicad_pcb b.kicad_pcb routeur_zone.exe ecran_dos.json
Étape 3 (ôter les bouts inutiles, remplir les plans)     :  python ecran_dos.py fin  b.kicad_pcb carte.kicad_pcb
"""
import math
import sys

import pcbnew

MODE, SRC, DST = sys.argv[1:4]
T, MM = pcbnew.ToMM, pcbnew.FromMM
V = lambda x, y: pcbnew.VECTOR2I(MM(x), MM(y))
b = pcbnew.LoadBoard(SRC)



def ends(t):
    return [t.GetPosition()] if t.GetClass() == "PCB_VIA" else [t.GetStart(), t.GetEnd()]


if MODE == "fin":                                  # ôte les bouts de piste et les vias qui ne mènent plus à rien
    nets, pads = {}, {}
    for f in b.GetFootprints():
        for p in f.Pads():
            pads.setdefault(p.GetNetCode(), []).append((p, (p.GetPosition().x, p.GetPosition().y)))
    for t in b.GetTracks():
        e = ends(t)
        nets.setdefault(t.GetNetCode(), []).append((t, t.GetClass() == "PCB_VIA", t.GetLayer(), [(int(q.x), int(q.y)) for q in e], t.GetWidth(pcbnew.F_Cu) if len(e) == 1 else t.GetWidth()))

    def dseg(q, P):
        (ax, ay), (bx, by) = P[0], P[-1]
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy
        k = max(0, min(1, ((q[0] - ax) * dx + (q[1] - ay) * dy) / L2)) if L2 else 0
        return math.hypot(q[0] - ax - k * dx, q[1] - ay - k * dy)

    def pastille(q, code, couche):
        return any((couche is None or p.IsOnLayer(couche)) and p.HitTest(pcbnew.VECTOR2I(*q)) for p, c in pads.get(code, [])
                   if abs(c[0] - q[0]) < MM(6) and abs(c[1] - q[1]) < MM(6))

    n_ote, ote = 0, []
    for code, L in nets.items():
        plan = b.FindNet(code).GetNetname() in ("GND", "+3V3")
        bouge = True
        while bouge:
            bouge = False
            for k, (t, via, couche, P, w) in enumerate(L):
                autres = L[:k] + L[k + 1:]
                if via:
                    c = {u[2] for u in autres if not u[1] and dseg(P[0], u[3]) < u[4] / 2 + w / 4}
                    if pastille(P[0], code, None) or len(c) >= 2 or (c and plan):
                        continue
                else:
                    libres = [q for q in P if not pastille(q, code, couche) and not any(
                        (u[1] or u[2] == couche) and dseg(q, u[3]) < u[4] / 2 for u in autres)]
                    if not libres:
                        continue
                    if len(libres) == 1:           # une autre piste s'appuie au milieu : on raccourcit jusqu'à elle
                        lib = libres[0]
                        tenu = next(v for v in P if v != lib)
                        ap = [q for u in autres if u[1] or u[2] == couche for q in u[3]
                              if dseg(q, P) < w / 2 and math.hypot(q[0] - tenu[0], q[1] - tenu[1]) > w]
                        if ap:
                            q = min(ap, key=lambda q: math.hypot(q[0] - lib[0], q[1] - lib[1]))
                            dx, dy = lib[0] - tenu[0], lib[1] - tenu[1]       # sur l'axe de la piste, pour ne pas la tourner
                            k2 = ((q[0] - tenu[0]) * dx + (q[1] - tenu[1]) * dy) / (dx * dx + dy * dy)
                            q = (round(tenu[0] + k2 * dx), round(tenu[1] + k2 * dy))
                            if math.hypot(q[0] - lib[0], q[1] - lib[1]) > 60000:
                                (t.SetStart if P[0] == lib else t.SetEnd)(pcbnew.VECTOR2I(*q))
                                L[k] = (t, via, couche, [q if v == lib else v for v in P], w); bouge = True
                                break
                            continue
                ote.append(t); del L[k]; n_ote += 1; bouge = True
                break
    for t in ote:
        b.Remove(t)
    print("bouts inutiles ôtés :", n_ote)
    for t in b.GetTracks():                        # via +3V3 de 0,6 mm trop près de J3
        if t.GetClass() == "PCB_VIA" and t.GetNetname() == "+3V3" and abs(T(t.GetPosition().x) - 95.95) < 0.05 and abs(T(t.GetPosition().y) - 58.03) < 0.05:
            t.SetWidth(MM(0.4)); t.SetDrill(MM(0.2)); print("via +3V3 près de J3 : 0,4 / 0,2 mm")
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(DST)
    sys.exit()

FPDIR = "D:/2-Tools/kicad/share/kicad/footprints/Connector_FFC-FPC.pretty"
F = {f.GetReference(): f for f in b.GetFootprints()}
RIP = {n for n in map(str, b.GetNetInfo().NetsByName()) if n.startswith(("LCD_", "TOUCH_", "I2C_")) or "/BL_" in n or "/LCD_" in n}
MOVED = ["J2", "J3", "U11", "D5", "L4", "R37", "Q1", "C68", "C69", "TP13", "C66", "C67", "R36", "R35", "R39", "R40", "R41", "R42", "C70"]


# ---------------------------------------------------------------- 1. pistes à ôter
COUPE = 50.0
kill = []
# zones des pastilles de J3 sur la face B
SOUS_J3 = [pcbnew.BOX2I(V(x0, y0), pcbnew.VECTOR2I(MM(x1 - x0), MM(y1 - y0)))
           for x0, y0, x1, y1 in ((91.7, 55.4, 97.8, 57.8), (87.7, 57.4, 90.8, 61.4), (98.7, 57.4, 101.8, 61.4))]
# coupe en escalier : des pistes voisines à moins de 0,3 mm s'arrêtent à 0,4 mm l'une de l'autre, pour pouvoir s'écarter
COUPES, coupees = {}, {}
for t in b.GetTracks():
    if t.GetNetname() in RIP and t.GetClass() != "PCB_VIA":
        p, q = sorted(ends(t), key=lambda e: e.y)
        if T(p.y) < COUPE < T(q.y):
            coupees.setdefault(t.GetLayer(), []).append((T(p.x) + (COUPE - T(p.y)) / T(q.y - p.y) * T(q.x - p.x), t.GetNetname()))
for l, v in coupees.items():
    v.sort()
    k = 0
    for i in range(len(v) - 1, -1, -1):
        k = k + 1 if i + 1 < len(v) and v[i + 1][0] - v[i][0] < 0.3 else 0
        COUPES[l, v[i][1]] = COUPE + 0.4 * k
for t in b.GetTracks():
    n, via = t.GetNetname(), t.GetClass() == "PCB_VIA"
    if n in RIP:                                   # garde la sortie du RA8D1, coupée à Y = COUPE (zone dense)
        yc = COUPE if via else COUPES.get((t.GetLayer(), n), COUPE)
        if n.startswith("/") or all(T(q.y) <= yc for q in ends(t)):
            kill.append(t)
        elif not via and any(T(q.y) < yc for q in ends(t)):
            p, q = sorted(ends(t), key=lambda e: e.y)
            k = (MM(yc) - p.y) / (q.y - p.y)
            t.SetStart(q); t.SetEnd(pcbnew.VECTOR2I(int(p.x + k * (q.x - p.x)), MM(yc)))
        elif t.IsOnLayer(pcbnew.B_Cu) and not via and any(t.HitTest(z, False, 0) for z in SOUS_J3):
            kill.append(t)
    elif n == "+24V_P" and all(T(q.y) < 63 for q in ends(t)):
        kill.append(t)
    elif n == "SDRAM_SDCLK" and (t.GetLayer() == pcbnew.B_Cu and not via or via and abs(T(ends(t)[0].x) - 95.7) < 0.05):
        kill.append(t)

# cuivre gênant sous les pastilles de J3 : vias et leurs segments voisins
for net, x, y in (("GND", 94.33, 56.09), ("+3V3", 100.13, 58.10), ("/MCU/XTAL_OUT", 89.52, 59.15)):
    c = V(x, y)
    for t in b.GetTracks():
        if t.GetNetname() == net and any(math.hypot(q.x - c.x, q.y - c.y) < MM(0.03) for q in ends(t)):
            kill.append(t)
# alimentation et masse des composants déplacés : le premier segment seulement, l'étape « fin » ôte la suite si elle est morte
kill = list({t.m_Uuid.AsString(): t for t in kill}.values())
dead = {t.m_Uuid.AsString() for t in kill}
fixes = [p for f in b.GetFootprints() if f.GetReference() not in MOVED for p in f.Pads() if p.GetNetname() in ("GND", "+3V3")]
for r in MOVED:
    for p in F[r].Pads():
        if p.GetNetname() in ("GND", "+3V3"):
            for t in b.GetTracks():
                if (t.GetNetname() == p.GetNetname() and t.GetClass() != "PCB_VIA" and t.IsOnLayer(F[r].GetLayer()) and t.m_Uuid.AsString() not in dead
                        and any(p.HitTest(q) for q in ends(t)) and not any(o.GetNetname() == p.GetNetname() and o.HitTest(q) for o in fixes for q in ends(t))):
                    dead.add(t.m_Uuid.AsString()); kill.append(t)
for t in kill:
    b.Remove(t)
print("pistes et vias retirés :", len(kill))

# ---------------------------------------------------------------- 2. placement
old = F["J3"]                                      # J3 : contacts dessus
new = pcbnew.FootprintLoad(FPDIR, "TE_84953-6_1x06-1MP_P1.0mm_Horizontal")
new.SetFPID(pcbnew.LIB_ID("Connector_FFC-FPC", "TE_84953-6_1x06-1MP_P1.0mm_Horizontal"))
new.SetReference("J3"); new.SetValue(old.GetValue()); new.SetPath(old.GetPath())
nets = {p.GetNumber(): p.GetNet() for p in old.Pads()}
for p in new.Pads():
    p.SetNet(nets[p.GetNumber()])
b.Add(new); b.Remove(old); F["J3"] = new
for r, x, y in (("J2", 146.85, 52.7), ("J3", 94.75, 58.4)):
    F[r].SetOrientationDegrees(0); F[r].SetPosition(V(x, y))
    F[r].Flip(F[r].GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    ps = {p.GetNumber(): p.GetPosition() for p in F[r].Pads() if p.GetNumber() != "MP"}
    last = ps[str(len(ps))]
    assert ps["1"].x > last.x and ps["1"].y < MM(y), r + " : broche 1 ou ouverture du mauvais côté"
for r, x, y, a in (("U11", 150.0, 47.0, 0), ("R37", 153.6, 47.0, 270), ("C69", 150.8, 44.3, 180), ("C68", 150.6, 41.65, 180),
                   ("D5", 146.0, 43.2, 270), ("L4", 144.5, 50.5, 90), ("Q1", 150.0, 51.0, 180), ("TP13", 153.8, 50.3, 0),
                   ("C66", 154.0, 53.6, 0), ("C67", 157.0, 53.6, 0), ("R36", 139.3, 52.0, 0)):
    F[r].SetOrientationDegrees(a); F[r].SetPosition(V(x, y))


def libre(f):
    """Aucune empreinte, piste ou via d'un autre net sous les pastilles, côté F."""
    bb = f.GetCourtyard(pcbnew.F_CrtYd).BBox()
    for g in b.GetFootprints():
        if g is not f and g.GetReference() != f.GetReference():
            if not g.IsFlipped() and g.GetCourtyard(pcbnew.F_CrtYd).BBox().Intersects(bb):
                return False
            if any(p.HasHole() and p.GetBoundingBox().Intersects(bb) for p in g.Pads()):
                return False
    for p in f.Pads():
        q = p.GetBoundingBox(); q.Inflate(MM(0.13))
        for t in b.GetTracks():
            if t.IsOnLayer(pcbnew.F_Cu) and t.GetNetCode() != p.GetNetCode() and t.HitTest(q, False, 0):
                return False
    return True


for r, x, y in (("R35", 109.5, 47.5), ("C70", 97.5, 52.5), ("R39", 93.5, 51.0), ("R40", 96.0, 51.0), ("R41", 90.0, 52.0), ("R42", 87.5, 52.5)):
    best = None
    for k in range(0, 60):
        for a in range(0, 360, 15):
            for rot in (0, 90):
                F[r].SetOrientationDegrees(rot)
                F[r].SetPosition(V(x + 0.2 * k * math.cos(math.radians(a)), y + 0.2 * k * math.sin(math.radians(a))))
                if libre(F[r]):
                    best = True; break
            if best: break
        if best: break
    print(r, "->", round(T(F[r].GetPosition().x), 2), round(T(F[r].GetPosition().y), 2), F[r].GetOrientationDegrees(), bool(best))

# ---------------------------------------------------------------- 3. export pour Freerouting : le reste est verrouillé, rien dans les plans
for t in b.GetTracks():
    t.SetLocked(True)
FEN = (90, 38, 113, 56)                            # fenêtre laissée dans In1 pour finir les pistes coupées
for ln, rects in (("In1.Cu", ((0, 0, 200, FEN[1]), (0, FEN[3], 200, 140), (0, FEN[1], FEN[0], FEN[3]), (FEN[2], FEN[1], 200, FEN[3]))),
                  ("In4.Cu", ((0, 0, 200, 140),))):
    for x0, y0, x1, y1 in rects:
        z = pcbnew.ZONE(b); z.SetIsRuleArea(True); z.SetZoneName("PLAN_SANS_PISTE")
        z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(False); z.SetDoNotAllowZoneFills(False)
        z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
        ls = pcbnew.LSET(); ls.AddLayer(b.GetLayerID(ln)); z.SetLayerSet(ls)
        ol = z.Outline(); ol.NewOutline()
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            ol.Append(MM(x), MM(y))
        b.Add(z)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(DST)
print("DSN", pcbnew.ExportSpecctraDSN(b, DST.replace(".kicad_pcb", ".dsn")))
