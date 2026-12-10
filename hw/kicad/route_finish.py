"""
route_finish.py - Finit à la main les dernières liaisons qu'un routeur automatique a laissées (A* sur grille, KiCad Python + numpy).

Pour chaque liaison « net : pastille A -> pastille B », cherche un chemin sur les couches de signaux, avec changements
de couche par vias, en respectant l'isolement de chaque objet traversé (classe de nets) ; les couches de plan sont
interdites aux signaux (sauf leur propre plan). Les pistes posées suivent la grille (marches à 45/90°).

Usage :  python route_finish.py carte.kicad_pcb config.json
config.json : {"layers": ["F.Cu","In1.Cu","In2.Cu","B.Cu"], "planes": {"In1.Cu": "GND", "In2.Cu": "+3V3"},
               "track": 0.15, "via": [0.6, 0.3], "clearance": 0.15, "step": 0.05,
               "links": [["NET", "U1", "9", "C20", "1"], ...]}
"""
import heapq
import json
import math
import sys

import numpy as np
import pcbnew

PCB, CFG = sys.argv[1], json.load(open(sys.argv[2], encoding="utf-8"))
b = pcbnew.LoadBoard(PCB)
MM, TO = pcbnew.FromMM, pcbnew.ToMM
STEP = CFG.get("step", 0.05)
LAYERS = [b.GetLayerID(n) for n in CFG["layers"]]
PLANES = {b.GetLayerID(k): v for k, v in CFG.get("planes", {}).items()}
TW = CFG["track"]
VD, VDR = CFG["via"]
CL = CFG["clearance"]


def raster(poly, x0, y0, nx, ny, grid):
    for i in range(poly.OutlineCount()):
        o = poly.Outline(i)
        pts = np.array([(TO(o.CPoint(k).x), TO(o.CPoint(k).y)) for k in range(o.PointCount())])
        if len(pts) < 3:
            continue
        cx0 = max(0, int(math.floor((pts[:, 0].min() - x0) / STEP)))
        cx1 = min(nx - 1, int(math.ceil((pts[:, 0].max() - x0) / STEP)))
        cy0 = max(0, int(math.floor((pts[:, 1].min() - y0) / STEP)))
        cy1 = min(ny - 1, int(math.ceil((pts[:, 1].max() - y0) / STEP)))
        if cx0 > cx1 or cy0 > cy1:
            continue
        xs = x0 + STEP * np.arange(cx0, cx1 + 1)
        p1, p2 = pts, np.roll(pts, -1, axis=0)
        for cy in range(cy0, cy1 + 1):
            y = y0 + STEP * cy
            m = (p1[:, 1] > y) != (p2[:, 1] > y)
            if not m.any():
                continue
            xc = p1[m, 0] + (y - p1[m, 1]) * (p2[m, 0] - p1[m, 0]) / (p2[m, 1] - p1[m, 1])
            grid[cy, cx0:cx1 + 1] |= (np.sum(xs[:, None] < xc[None, :], axis=1) % 2) == 1


def pad(ref, num):
    return [p for p in b.FindFootprintByReference(ref).Pads() if p.GetNumber() == num][0]


def route(net, pa, pb):
    ax, ay, bx, by = TO(pa.GetPosition().x), TO(pa.GetPosition().y), TO(pb.GetPosition().x), TO(pb.GetPosition().y)
    m = CFG.get("margin", 6.0)
    x0 = max(0.0, math.floor((min(ax, bx) - m) / STEP) * STEP)
    y0 = max(0.0, math.floor((min(ay, by) - m) / STEP) * STEP)
    x1, y1 = max(ax, bx) + m, max(ay, by) + m
    nx, ny, nl = int((x1 - x0) / STEP) + 1, int((y1 - y0) / STEP) + 1, len(LAYERS)
    blocked = np.zeros((nl, ny, nx), bool)
    bb = pcbnew.BOX2I(pcbnew.VECTOR2I_MM(x0, y0), pcbnew.VECTOR2I_MM(x1 - x0, y1 - y0))
    items = [p for f in b.GetFootprints() for p in f.Pads()] + list(b.GetTracks())
    for it in items:
        if it.GetNetname() == net or not it.GetBoundingBox().Intersects(bb):
            continue
        for li, L in enumerate(LAYERS):
            if not it.IsOnLayer(L):
                continue
            cl = max(CL, TO(it.GetOwnClearance(L))) + TW / 2 + 0.01
            ps = pcbnew.SHAPE_POLY_SET()
            it.TransformShapeToPolygon(ps, L, MM(cl), MM(0.005), pcbnew.ERROR_OUTSIDE)
            raster(ps, x0, y0, nx, ny, blocked[li])
    # bord de carte
    e = int(math.ceil((0.3 + TW / 2) / STEP))
    if x0 <= 0.01:
        blocked[:, :, :e] = True
    if y0 <= 0.01:
        blocked[:, :e, :] = True
    free = ~blocked
    # trous : un via doit rester à distance des trous voisins (on le traite par le cuivre, vias de mêmes dimensions)
    r = int(math.ceil((VD / 2 - TW / 2) / STEP))
    allfree = free.all(axis=0)
    via_ok = allfree.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if dx * dx + dy * dy <= r * r:
                via_ok &= np.roll(np.roll(allfree, dy, 0), dx, 1)
    via_ok[:r + 1, :] = via_ok[-r - 1:, :] = False; via_ok[:, :r + 1] = via_ok[:, -r - 1:] = False
    # couches de plan : permises aux autres nets seulement si plane_cost est donné (pénalité), sinon interdites
    PC = CFG.get("plane_cost")
    lcost = [1.0] * nl
    for li, L in enumerate(LAYERS):
        if L in PLANES and PLANES[L] != net:
            if PC is None:
                free[li] = False
            else:
                lcost[li] = PC
    tgt = np.zeros((nl, ny, nx), bool)
    src = np.zeros((nl, ny, nx), bool)
    for p, g in ((pa, src), (pb, tgt)):
        key = (p.GetParentFootprint().GetReference(), p.GetNumber())
        if key in STUBS:                     # broche au pas fin : on part du bout de sa sortie droite
            sx, sy = STUBS[key]
            g[LAYERS.index(pcbnew.F_Cu), int(round((sy - y0) / STEP)), int(round((sx - x0) / STEP))] = True
            continue
        for li, L in enumerate(LAYERS):
            if p.IsOnLayer(L):
                ps = pcbnew.SHAPE_POLY_SET()
                p.TransformShapeToPolygon(ps, L, MM(-0.02), MM(0.005), pcbnew.ERROR_INSIDE)
                raster(ps, x0, y0, nx, ny, g[li])
    free |= src | tgt
    kb = (pb.GetParentFootprint().GetReference(), pb.GetNumber())
    if kb in STUBS:
        bx, by = STUBS[kb]
    tcx, tcy = (bx - x0) / STEP, (by - y0) / STEP
    moves = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0), (1, 1, 1.4142), (1, -1, 1.4142), (-1, 1, 1.4142), (-1, -1, 1.4142)]
    VIA_COST = 1.5 / STEP
    dist, prev, pq = {}, {}, []
    for li, cy, cx in zip(*np.nonzero(src)):
        k = (int(li), int(cy), int(cx)); dist[k] = 0.0; prev[k] = None
        heapq.heappush(pq, (math.hypot(cx - tcx, cy - tcy), 0.0, k))
    end = None
    while pq:
        _, d, k = heapq.heappop(pq)
        if d > dist.get(k, 1e18):
            continue
        li, cy, cx = k
        if tgt[li, cy, cx]:
            end = k; break
        for dx, dy, c in moves:
            ux, uy = cx + dx, cy + dy
            if not (0 <= ux < nx and 0 <= uy < ny) or not free[li, uy, ux]:
                continue
            if dx and dy and not (free[li, cy, ux] and free[li, uy, cx]):
                continue
            nk, nd = (li, uy, ux), d + c * lcost[li]
            if nd < dist.get(nk, 1e18):
                dist[nk] = nd; prev[nk] = k; heapq.heappush(pq, (nd + math.hypot(ux - tcx, uy - tcy), nd, nk))
        if via_ok[cy, cx]:
            for l2 in range(nl):
                if l2 != li and free[l2, cy, cx]:
                    nk, nd = (l2, cy, cx), d + VIA_COST
                    if nd < dist.get(nk, 1e18):
                        dist[nk] = nd; prev[nk] = k; heapq.heappush(pq, (nd + math.hypot(cx - tcx, cy - tcy), nd, nk))
    if end is None:
        seen = np.array([k for k in dist])
        print("  %s : ECHEC (%d positions explorées, x %.1f-%.1f y %.1f-%.1f, couches %s)" % (
            net, len(seen), x0 + STEP * seen[:, 2].min(), x0 + STEP * seen[:, 2].max(),
            y0 + STEP * seen[:, 1].min(), y0 + STEP * seen[:, 1].max(), sorted(set(seen[:, 0].tolist()))))
        return False
    path, k = [], end
    while k is not None:
        path.append(k); k = prev[k]
    path.reverse()
    ni = b.FindNet(net)
    pos = lambda k: pcbnew.VECTOR2I_MM(x0 + STEP * k[2], y0 + STEP * k[1])
    nobj, start, lastdir = 0, path[0], None

    def track(a, c):
        t = pcbnew.PCB_TRACK(b); t.SetStart(pos(a)); t.SetEnd(pos(c)); t.SetWidth(MM(TW)); t.SetLayer(LAYERS[a[0]]); t.SetNet(ni); b.Add(t)
    for i in range(1, len(path)):
        a, c = path[i - 1], path[i]
        if a[0] != c[0]:
            if start != a:
                track(start, a); nobj += 1
            v = pcbnew.PCB_VIA(b); v.SetPosition(pos(a)); v.SetWidth(MM(VD)); v.SetDrill(MM(VDR))
            v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNet(ni); b.Add(v); nobj += 1
            start, lastdir = c, None
            continue
        d = (c[1] - a[1], c[2] - a[2])
        if lastdir is not None and d != lastdir:
            track(start, a); nobj += 1; start = a
        lastdir = d
    if start != path[-1]:
        track(start, path[-1]); nobj += 1
    print("  %s : %d objets, %.1f mm" % (net, nobj, dist[end] * STEP))
    return True


# nets à arracher d'abord (leur piste barre la sortie d'une broche) ; ils sont rerouteés par les liaisons de la liste
RIP = set(CFG.get("rip", []))
if RIP:
    gone = [t for t in list(b.GetTracks()) if t.GetNetname() in RIP]
    for t in gone:
        b.Remove(t)
    print("arrachés : %d pistes et vias de %s" % (len(gone), ", ".join(sorted(RIP))))
# sorties droites des broches au pas fin (pastille de moins de 0,35 mm de large) : 0,5 mm au-delà de la pastille,
# vers l'extérieur du boîtier ; posées toutes avant le routage pour que chaque broche garde son couloir
STUBS = {}
for net, ra, na, rb, nb in CFG["links"]:
    for ref, num in ((ra, na), (rb, nb)):
        p = pad(ref, num)
        sz = p.GetSize(pcbnew.F_Cu)
        if (ref, num) in STUBS or min(TO(sz.x), TO(sz.y)) >= 0.35 or not p.IsOnLayer(pcbnew.F_Cu):
            continue
        fp = p.GetParentFootprint()
        px, py = TO(p.GetPosition().x), TO(p.GetPosition().y)
        dx, dy = px - TO(fp.GetPosition().x), py - TO(fp.GetPosition().y)
        half = max(TO(sz.x), TO(sz.y)) / 2 + 0.5
        ex, ey = (px + math.copysign(half, dx), py) if abs(dx) > abs(dy) else (px, py + math.copysign(half, dy))
        ex, ey = round(ex / STEP) * STEP, round(ey / STEP) * STEP
        t = pcbnew.PCB_TRACK(b); t.SetStart(p.GetPosition()); t.SetEnd(pcbnew.VECTOR2I_MM(ex, ey)); t.SetWidth(MM(TW))
        t.SetLayer(pcbnew.F_Cu); t.SetNet(p.GetNet()); b.Add(t)
        STUBS[(ref, num)] = (ex, ey)
print("sorties de broches posées :", len(STUBS))
ok = 0
for net, ra, na, rb, nb in CFG["links"]:
    ok += route(net, pad(ra, na), pad(rb, nb))
print("%d liaisons sur %d" % (ok, len(CFG["links"])))
b.Save(PCB)
