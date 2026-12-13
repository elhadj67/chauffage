"""
route_island.py - Relie une pastille isolée au reste de son net : A* sur grille jusqu'au cuivre principal (pistes, vias,
pastilles ou plan rempli du même net), avec vias. Complète route_finish.py, qui relie deux pastilles données.

Usage :  python route_island.py carte.kicad_pcb [--width 0.25] [--layers F.Cu,B.Cu] REF.PIN [REF.PIN ...]
Les zones sont remplies après chaque liaison (garder le fichier .kicad_dru à côté de la carte).
"""
import argparse
import heapq
import math

import numpy as np
import pcbnew

ap = argparse.ArgumentParser()
ap.add_argument("pcb"); ap.add_argument("pads", nargs="+")
ap.add_argument("--width", type=float, default=0.25); ap.add_argument("--layers", default="F.Cu,B.Cu")
ap.add_argument("--via", default="0.6,0.3"); ap.add_argument("--clearance", type=float, default=0.2)
ap.add_argument("--margin", type=float, default=8.0); ap.add_argument("--step", type=float, default=0.05)
ap.add_argument("--list", action="store_true", help="liste les groupes du net sans rien modifier")
A = ap.parse_args()
MM, TO = pcbnew.FromMM, pcbnew.ToMM
VD, VDR = map(float, A.via.split(","))
STEP, TW = A.step, A.width
b = pcbnew.LoadBoard(A.pcb)
LAYERS = [b.GetLayerID(n) for n in A.layers.split(",")]


def raster(poly, x0, y0, nx, ny, grid, only=None):
    for i in range(poly.OutlineCount()) if only is None else only:
        ch = [poly.Outline(i)] + [poly.Hole(i, h) for h in range(poly.HoleCount(i))]
        rows = {}
        for o in ch:
            pts = np.array([(TO(o.CPoint(k).x), TO(o.CPoint(k).y)) for k in range(o.PointCount())])
            q = np.roll(pts, -1, axis=0)
            for (xa, ya), (xb, yb) in zip(pts, q):
                if ya == yb:
                    continue
                lo, hi = min(ya, yb), max(ya, yb)
                for cy in range(max(0, math.ceil((lo - y0) / STEP)), min(ny - 1, math.ceil((hi - y0) / STEP) - 1) + 1):
                    rows.setdefault(cy, []).append(xa + (y0 + STEP * cy - ya) * (xb - xa) / (yb - ya))
        for cy, xs in rows.items():
            xs.sort()
            for xa, xb in zip(xs[::2], xs[1::2]):
                c0, c1 = max(0, math.ceil((xa - x0) / STEP)), min(nx - 1, math.floor((xb - x0) / STEP))
                if c0 <= c1:
                    grid[cy, c0:c1 + 1] = True


def shape(it, L, infl):
    ps = pcbnew.SHAPE_POLY_SET()
    it.TransformShapeToPolygon(ps, L, MM(infl), MM(0.005), pcbnew.ERROR_OUTSIDE if infl > 0 else pcbnew.ERROR_INSIDE)
    return ps


def cluster(items, start):
    """objets reliés à start par contact de cuivre (les zones sont vues comme un objet par îlot)"""
    seen, todo = {start}, [start]
    while todo:
        i = todo.pop()
        for j in range(len(items)):
            if j in seen:
                continue
            for L in LAYERS:
                a, c = items[i][1].get(L), items[j][1].get(L)
                if a is not None and c is not None and a.BBox().Intersects(c.BBox()):
                    t = pcbnew.SHAPE_POLY_SET(a); t.BooleanIntersection(c)
                    if t.OutlineCount():
                        seen.add(j); todo.append(j); break
    return seen


def connect(ref, num):
    p0 = [p for p in b.FindFootprintByReference(ref).Pads() if p.GetNumber() == num][0]
    net = p0.GetNetname()
    items = []
    for it in [p for p in b.GetPads()] + list(b.GetTracks()):
        if it.GetNetname() == net:
            items.append((it, {L: shape(it, L, -0.005) for L in LAYERS if it.IsOnLayer(L)}))
    for z in b.Zones():
        if not z.GetIsRuleArea() and z.GetNetname() == net:
            for L in LAYERS:
                if z.IsOnLayer(L):
                    f = z.GetFilledPolysList(L)
                    for i in range(f.OutlineCount()):
                        s = pcbnew.SHAPE_POLY_SET(); s.AddOutline(f.Outline(i))
                        for h in range(f.HoleCount(i)):
                            s.AddHole(f.Hole(i, h))
                        items.append((None, {L: s}))
    i0 = [i for i, (it, _) in enumerate(items) if it is not None and it.m_Uuid == p0.m_Uuid][0]
    mine, left, groups = cluster(items, i0), set(range(len(items))), []
    left -= mine
    while left:
        g = cluster(items, next(iter(left))) & left
        groups.append(g); left -= g
    if not groups:
        print("  %s.%s %s : déjà relié" % (ref, num, net)); return True
    main = max(groups, key=len)
    if A.list:
        for g in [mine] + groups:
            print("   groupe de %d objets :" % len(g), [
                (i.GetParentFootprint().GetReference() + "." + i.GetNumber() if i.Type() == pcbnew.PCB_PAD_T else
                 i.GetClass()[4:] + " (%.1f, %.1f)" % (TO(i.GetPosition().x), TO(i.GetPosition().y))) if i is not None else
                "plan %s %.1f mm2" % (b.GetLayerName(list(d)[0]), list(d.values())[0].Area() / 1e12)
                for i, d in (items[j] for j in sorted(g))][:12])
        return True
    if len(mine) > len(main):
        print("  %s.%s %s : déjà sur le groupe principal" % (ref, num, net)); return True
    cx, cy = TO(p0.GetPosition().x), TO(p0.GetPosition().y)
    x0 = max(0.0, math.floor((cx - A.margin) / STEP) * STEP); y0 = max(0.0, math.floor((cy - A.margin) / STEP) * STEP)
    nx = ny = int(2 * A.margin / STEP) + 1
    nl = len(LAYERS)
    blocked = np.zeros((nl, ny, nx), bool); vblock = np.zeros((ny, nx), bool)
    bb = pcbnew.BOX2I(pcbnew.VECTOR2I_MM(x0 - 7, y0 - 7), pcbnew.VECTOR2I_MM(nx * STEP + 14, ny * STEP + 14))
    for it in list(b.GetPads()) + list(b.GetTracks()):
        if not it.GetBoundingBox().Intersects(bb):
            continue
        same = it.GetNetname() == net
        hv = not same and it.GetNetClassName().startswith("HV")
        for li, L in enumerate(LAYERS):
            if it.IsOnLayer(L):
                if not same:
                    cl = 6.0 if hv else max(A.clearance, TO(it.GetOwnClearance(L)))
                    raster(shape(it, L, cl + TW / 2 + 0.01), x0, y0, nx, ny, blocked[li])
                    raster(shape(it, L, cl + VD / 2 + 0.01), x0, y0, nx, ny, vblock)
        if it.Type() == pcbnew.PCB_VIA_T or (it.Type() == pcbnew.PCB_PAD_T and it.HasHole()):      # trou à trou
            raster(shape(it, LAYERS[0], VDR / 2 + 0.1), x0, y0, nx, ny, vblock)
        elif same and it.Type() == pcbnew.PCB_PAD_T:                                               # pas de via dans une pastille
            raster(shape(it, it.GetPrincipalLayer(), VD / 2), x0, y0, nx, ny, vblock)
    src, tgt = np.zeros((nl, ny, nx), bool), np.zeros((nl, ny, nx), bool)
    for g, idx in ((src, mine), (tgt, main)):
        for i in idx:
            for L, s in items[i][1].items():
                s = pcbnew.SHAPE_POLY_SET(s)
                if items[i][0] is None:                     # plan : viser l'intérieur du cuivre
                    s.Deflate(MM(0.3), pcbnew.CORNER_STRATEGY_ALLOW_ACUTE_CORNERS, MM(0.005))
                raster(s, x0, y0, nx, ny, g[LAYERS.index(L)])
    free = ~blocked
    src &= free; tgt &= free
    dist, prev, pq = {}, {}, []
    for k in zip(*np.nonzero(src)):
        k = tuple(int(v) for v in k); dist[k] = 0.0; prev[k] = None; pq.append((0.0, k))
    heapq.heapify(pq)
    end = None
    while pq:
        d, k = heapq.heappop(pq)
        if d > dist[k]:
            continue
        li, y, x = k
        if tgt[k]:
            end = k; break
        nb = [((li, y + dy, x + dx), math.hypot(dx, dy)) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy]
        if not vblock[y, x]:
            nb += [((l2, y, x), 1.0 / STEP) for l2 in range(nl) if l2 != li]
        for q, c in nb:
            if 0 <= q[1] < ny and 0 <= q[2] < nx and free[q] and d + c < dist.get(q, 1e18):
                dist[q] = d + c; prev[q] = k; heapq.heappush(pq, (d + c, q))
    if end is None:
        print("  %s.%s %s : ECHEC (%d positions)" % (ref, num, net, len(dist))); return False
    path = [end]
    while prev[path[-1]] is not None:
        path.append(prev[path[-1]])
    path.reverse()
    pos = lambda k: pcbnew.VECTOR2I_MM(x0 + STEP * k[2], y0 + STEP * k[1])

    def track(a, c):
        if a[1:] != c[1:]:
            t = pcbnew.PCB_TRACK(b); t.SetStart(pos(a)); t.SetEnd(pos(c)); t.SetWidth(MM(TW)); t.SetLayer(LAYERS[a[0]])
            t.SetNet(p0.GetNet()); b.Add(t)
    s, ld, nv = path[0], None, 0
    for a, c in zip(path, path[1:]):
        if a[0] != c[0]:
            track(s, a); s, ld = c, None; nv += 1
            v = pcbnew.PCB_VIA(b); v.SetPosition(pos(a)); v.SetWidth(MM(VD)); v.SetDrill(MM(VDR)); v.SetNet(p0.GetNet()); b.Add(v)
            continue
        d = (c[1] - a[1], c[2] - a[2])
        if ld is not None and d != ld:
            track(s, a); s = a
        ld = d
    track(s, path[-1])
    print("  %s.%s %s : %.1f mm, %d via" % (ref, num, net, dist[end] * STEP, nv))
    return True


n = 0
for rp in A.pads:
    n += connect(*rp.split("."))
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
print("%d sur %d" % (n, len(A.pads)))
if not A.list:
    b.Save(A.pcb)
