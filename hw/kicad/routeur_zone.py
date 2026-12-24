"""
routeur_zone.py - Termine les liaisons manquantes d'une fenêtre de carte (Python de KiCad), avec routeur_zone.cpp.

Le cuivre existant ne bouge pas. Chaque net en plusieurs morceaux est relié ; un morceau de GND ou +3V3 sans via
reçoit un via vers son plan. In4 est interdite ; In1 n'est permise que dans la petite fenêtre « in1 ».
Usage :  python routeur_zone.py entree.kicad_pcb sortie.kicad_pcb routeur_zone.exe config.json
config : {"zone": [x0, y0, x1, y1], "in1": [...], "bga": [...], "pas": 0.05, "tours": 60,
          "largeur": {"net": mm}, "ignorer": [...], "liens": [["+3V3", [x, y], [x, y]]],
          "couches": "F In1 In2 In3 In4 B" : permis (0 non, 1 oui, 2 fenêtre in1) et coût, par couche,
          "isolement": {"net": mm} : isolement propre à un net (horloge écartée des autres signaux)}
"""
import json
import subprocess
import sys

import pcbnew

SRC, DST, EXE, CFG = sys.argv[1:5]
C = json.load(open(CFG, encoding="utf-8"))
T, MM = pcbnew.ToMM, pcbnew.FromMM
b = pcbnew.LoadBoard(SRC)
LAY = [b.GetLayerID(n) for n in ("F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "B.Cu")]
X0, Y0, X1, Y1 = C["zone"]
ST = C["pas"]
PLANS = ("GND", "+3V3")


def dans(x, y, m=0.0):
    return X0 - m < x < X1 + m and Y0 - m < y < Y1 + m


def poly(p, l):
    s = pcbnew.SHAPE_POLY_SET()
    p.TransformShapeToPolygon(s, l, 0, MM(0.005), pcbnew.ERROR_OUTSIDE)
    o = s.Outline(0)
    return [(T(o.CPoint(i).x), T(o.CPoint(i).y)) for i in range(o.PointCount())]


items, per = [], {}
for t in b.GetTracks():
    via = t.GetClass() == "PCB_VIA"
    a, e = t.GetStart(), t.GetEnd()
    p = [(T(a.x), T(a.y)), (T(e.x), T(e.y))]
    r = T(t.GetWidth(pcbnew.F_Cu) if via else t.GetWidth()) / 2
    mask = 63 if via else 1 << LAY.index(t.GetLayer())
    n = t.GetNetCode()
    per.setdefault(n, []).append(dict(k="v" if via else "t", mask=mask, p=p, r=r, o=t))
    if not (max(p[0][0], p[1][0]) < X0 - 1 or min(p[0][0], p[1][0]) > X1 + 1 or max(p[0][1], p[1][1]) < Y0 - 1 or min(p[0][1], p[1][1]) > Y1 + 1):
        items.append((mask, n, T(t.GetOwnClearance(pcbnew.F_Cu)), 1, r, 0, int(via), p))
for f in b.GetFootprints():
    for q in f.Pads():
        c = q.GetPosition()
        n, hole = q.GetNetCode(), q.HasHole()
        mask = sum(1 << i for i, l in enumerate(LAY) if q.IsOnLayer(l))
        pts = poly(q, LAY[0] if mask & 1 else LAY[5]) if mask else []
        if hole and not q.GetNetname() and not pts:
            mask, pts = 63, [(T(c.x), T(c.y))] * 2
        if not mask:
            continue
        per.setdefault(n, []).append(dict(k="p", mask=63 if hole else mask, pts=pts, o=q))
        if dans(T(c.x), T(c.y), 4):
            if hole:
                r = T(max(q.GetDrillSize().x, q.GetDrillSize().y)) / 2 + 0.05
                items.append((63, n, 0.15, 1, r, 0, 0, [(T(c.x), T(c.y))] * 2))
            items.append((63 if hole else mask, n, T(q.GetOwnClearance(LAY[0])), 0, 0, int(not hole), 0, pts))


def inp(x, y, P):
    r = False
    for (ax, ay), (bx, by) in zip(P, P[1:] + P[:1]):
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
            r = not r
    return r


def ds(x, y, p):
    (ax, ay), (bx, by) = p
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy
    t = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / L)) if L else 0
    return ((x - ax - t * dx) ** 2 + (y - ay - t * dy) ** 2) ** 0.5


def touche(u, v):
    if not u["mask"] & v["mask"]:
        return False
    if u["k"] == "p" and v["k"] == "p":
        return False
    if u["k"] == "p":
        u, v = v, u
    if v["k"] == "p":
        return any(inp(*q, v["pts"]) for q in u["p"])
    return min([ds(*q, v["p"]) for q in u["p"]] + [ds(*q, u["p"]) for q in v["p"]]) < max(u["r"], v["r"]) * 0.8


def morceaux(L):
    g = list(range(len(L)))

    def rac(i):
        while g[i] != i:
            g[i] = g[g[i]]; i = g[i]
        return i
    def boite(u):
        P = u.get("pts") or u["p"]
        e = u.get("r", 0) + 0.01
        return min(x for x, _ in P) - e, max(x for x, _ in P) + e, min(y for _, y in P) - e, max(y for _, y in P) + e
    B = [boite(u) for u in L]
    for i in range(len(L)):
        for j in range(i):
            A, D = B[i], B[j]
            if A[0] < D[1] and D[0] < A[1] and A[2] < D[3] and D[2] < A[3] and rac(i) != rac(j) and touche(L[i], L[j]):
                g[rac(i)] = rac(j)
    r = {}
    for i, u in enumerate(L):
        r.setdefault(rac(i), []).append(u)
    return list(r.values())


def graines(M):
    s = set()
    for u in M:
        if u["k"] == "p":
            xs, ys = [x for x, _ in u["pts"]], [y for _, y in u["pts"]]
            m = min(max(xs) - min(xs), max(ys) - min(ys)) / 2 - 0.06
            i0, i1 = round((min(xs) + m - X0) / ST), round((max(xs) - m - X0) / ST)
            j0, j1 = round((min(ys) + m - Y0) / ST), round((max(ys) - m - Y0) / ST)
            P = [(X0 + i * ST, Y0 + j * ST) for i in range(i0, i1 + 1) for j in range(j0, j1 + 1)]
            P = [q for q in P if inp(*q, u["pts"])] or [(sum(xs) / len(xs), sum(ys) / len(ys))]
        else:
            (ax, ay), (bx, by) = u["p"]
            k = max(1, int(max(abs(bx - ax), abs(by - ay)) / ST))
            P = [(ax + (bx - ax) * i / k, ay + (by - ay) * i / k) for i in range(k + 1)]
        for x, y in P:
            if dans(x, y):
                s |= {(l, round(x, 4), round(y, 4)) for l in range(6) if u["mask"] >> l & 1}
    return s


nets = []
for n, L in per.items():
    if n <= 0:
        continue
    nom, cl = b.FindNet(n).GetNetname(), b.FindNet(n).GetNetClassSlow()
    if nom in C.get("ignorer", []) or len(L) < 2 and nom not in PLANS:
        continue
    M = morceaux(L)
    w = C["largeur"].get(nom, 0.2 if nom in PLANS else T(cl.GetTrackWidth()))
    c = C.get("isolement", {}).get(nom, T(cl.GetClearance()))
    if nom in PLANS:
        for m in M:
            if not any(u["k"] == "v" or u["mask"] == 63 for u in m) and any(u["k"] == "p" for u in m) and graines(m):
                nets.append((nom, n, w, c, 1, [graines(m)]))
        for nl, *pts in C.get("liens", []):            # morceaux à relier entre eux (îlot du plan)
            if nl == nom:
                g = []
                for x, y in pts:
                    m = min(M, key=lambda m: min(0 if u["k"] == "p" and inp(x, y, u["pts"]) else ds(x, y, u["p"]) if u["k"] != "p" else 99 for u in m))
                    g.append(graines(m))
                nets.append((nom, n, w, c, 0, g))
    elif len(M) > 1:
        g = [graines(m) for m in M]
        if sum(map(bool, g)) != len(g):
            print("hors fenêtre :", nom)
        g = [x for x in g if x]
        if len(g) > 1:
            nets.append((nom, n, w, c, 0, g))
nets.sort(key=lambda q: (q[4], -q[2]))
print(len(nets), "liaisons :", ", ".join("%s(%d)" % (q[0].split("/")[-1], len(q[5])) for q in nets))
d = DST.replace(".kicad_pcb", "")
with open(d + ".rz", "w") as f:
    W = C["in1"]
    f.write("%g %g %d %d %g 0.2 1.2\n" % (X0, Y0, round((X1 - X0) / ST) + 1, round((Y1 - Y0) / ST) + 1, ST))
    f.write(C.get("couches", "1 1.0 2 1.6 1 1.0 1 1.0 0 1 1 1.3") + "\n%g %g %g %g %g %g %g %g\n" % (*W, *C["bga"]))
    f.write("%d\n" % len(items))
    for mask, n, c, cap, r, smd, via, p in items:
        f.write("%d %d %g %d %g %d %d %d %s\n" % (mask, n, c, cap, r, smd, via, len(p), " ".join("%.4f %.4f" % q for q in p)))
    f.write("%d\n" % len(nets))
    for nom, n, w, c, pl, g in nets:
        f.write("%s %d %g %g %d %d\n" % (nom.replace(" ", "_"), n, w, c, pl, len(g)))
        for t in g:
            f.write("%d %s\n" % (len(t), " ".join("%d %.4f %.4f" % q for q in sorted(t))))
sys.stdout.flush()
if subprocess.run([EXE, d + ".rz", d + ".rzo", str(C["tours"])]).returncode:
    sys.exit("échec du routeur")
for l in open(d + ".rzo"):
    q = l.split()
    if q[0] == "T":
        t = pcbnew.PCB_TRACK(b)
        t.SetWidth(MM(float(q[2]))); t.SetLayer(LAY[int(q[3])])
        t.SetStart(pcbnew.VECTOR2I(MM(float(q[4])), MM(float(q[5])))); t.SetEnd(pcbnew.VECTOR2I(MM(float(q[6])), MM(float(q[7]))))
    else:
        t = pcbnew.PCB_VIA(b)
        t.SetWidth(MM(0.4)); t.SetDrill(MM(0.2)); t.SetPosition(pcbnew.VECTOR2I(MM(float(q[2])), MM(float(q[3]))))
    t.SetNetCode(int(q[1])); b.Add(t)
for z in [z for z in b.Zones() if z.GetIsRuleArea() and z.GetZoneName() == "PLAN_SANS_PISTE"]:
    b.Remove(z)
for t in b.GetTracks():
    t.SetLocked(False)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(DST)
