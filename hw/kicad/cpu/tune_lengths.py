"""
tune_lengths.py - Mesure et égalisation des longueurs SDRAM et OSPI de la carte CPU (KiCad Python + numpy).

Longueur d'un signal = trajet broche à broche (plus court chemin dans le cuivre du net), du RA8D1 (U1)
à la mémoire, en traversant la résistance série de 33 ohm quand il y en a une. Les dérivations (rappels)
ne comptent pas. La hauteur des vias n'est pas comptée (même nombre de vias à 1 ou 2 près sur un groupe).

Égalisation : serpentins insérés sur des segments droits des couches de signaux (F.Cu, In2, In3, B.Cu ;
jamais dans les plans In1/In4), écart entre bras 0,5 mm (3 fois la largeur de piste), coins à 45°,
isolement vérifié sur grille de 0,05 mm contre tout le cuivre des autres nets.

Mode « couche » : quand il n'y a plus de place à côté du tracé, un morceau droit du net passe sur F.Cu ou
B.Cu par deux vias (0,4/0,2 mm), avec des serpentins plus amples (jusqu'à 3 mm) ; les zones sont remplies à nouveau.

Usage :  python tune_lengths.py carte.kicad_pcb report|tune|couche [zones_interdites.json]
"""
import collections
import heapq
import math
import re
import sys

import numpy as np
import pcbnew

PCB, MODE = sys.argv[1], sys.argv[2]
EXCL = []                                  # [(couche, x, y, rayon)] : zones interdites aux serpentins
if len(sys.argv) > 3:
    import json
    EXCL = json.load(open(sys.argv[3], encoding="utf-8"))
b = pcbnew.LoadBoard(PCB)
MM, TO = pcbnew.FromMM, pcbnew.ToMM
STEP = 0.025
SIG_LAYERS = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu, pcbnew.B_Cu]
import os
S_ARM = float(os.environ.get("S_ARM", "0.5"))           # pas entre bras du serpentin (centre à centre)
CH = 0.1               # chanfrein des coins
LEAD = 0.25            # longueur droite gardée à chaque bout de segment
AMPS = (2.0, 1.6, 1.3, 1.0, 0.8, 0.6, 0.45, 0.35)

# ---------------------------------------------------------------- groupes
DQ = ["SDRAM_DQ%d" % i for i in range(16)]
GROUPS = [
    ("SDRAM octet 0", DQ[:8] + ["SDRAM_DQM0"], 10.0, []),
    ("SDRAM octet 1", DQ[8:] + ["SDRAM_DQM1"], 10.0, []),
    ("SDRAM adresses et commandes", ["SDRAM_A%d" % i for i in range(13)] + ["SDRAM_BA0", "SDRAM_BA1", "SDRAM_RAS", "SDRAM_CAS",
                                     "SDRAM_WE", "SDRAM_SDCS", "SDRAM_CKE", "SDRAM_SDCLK"], 25.4, []),
    ("OSPI données et DQS", ["OSPI_SIO%d" % i for i in range(8)] + ["OSPI_DQS"], 1.0, []),
]
NO_TUNE = {"SDRAM_SDCLK", "OSPI_SCLK"}           # pas de serpentin sur les horloges (guide RA8 pour l'OSPI)


def fp_by_value(pat):
    return [f for f in b.GetFootprints() if re.search(pat, f.GetValue())][0]


U1 = b.FindFootprintByReference("U1")
MEMS = [fp_by_value("IS42S16"), fp_by_value("MX25")]


def pads_of(net):
    return [p for f in b.GetFootprints() for p in f.Pads() if p.GetNetname() == net]


def chain(net):
    """[(net, pad_depart, pad_arrivee), ...] du RA8D1 à la mémoire."""
    src = [p for p in pads_of(net) if p.GetParentFootprint().GetReference() == "U1"][0]
    for p in pads_of(net):
        f = p.GetParentFootprint()
        if f in MEMS:
            return [(net, src, p)]
    for p in pads_of(net):                                    # résistance série 33 ohm
        f = p.GetParentFootprint()
        if f.GetReference().startswith("R") and f.GetValue().startswith("33"):
            n = len(f.Pads())
            k = int(p.GetNumber())
            other = [q for q in f.Pads() if int(q.GetNumber()) == n + 1 - k][0]
            dst = [q for q in pads_of(other.GetNetname()) if q.GetParentFootprint() in MEMS][0]
            return [(net, src, p), (other.GetNetname(), other, dst)]
    raise RuntimeError("chaîne introuvable pour " + net)


def path_len(net, pa, pb, want_tracks=False):
    """Plus court chemin (longueur de piste) entre deux pastilles dans le cuivre du net."""
    items = [t for t in b.GetTracks() if t.GetNetname() == net]
    vias = [t for t in items if t.GetClass() == "PCB_VIA"]
    trks = [t for t in items if t.GetClass() != "PCB_VIA"]
    pads = pads_of(net)

    def node(pt, layer):
        for p in pads:
            if p.IsOnLayer(layer) and p.HitTest(pt):
                return ("pad", p.GetParentFootprint().GetReference(), p.GetNumber())
        for v in vias:
            if v.HitTest(pt):
                return ("via", v.GetPosition().x, v.GetPosition().y)
        return ("pt", round(pt.x / 1000), round(pt.y / 1000), layer)

    g = collections.defaultdict(list)
    for t in trks:
        a, c = node(t.GetStart(), t.GetLayer()), node(t.GetEnd(), t.GetLayer())
        g[a].append((c, TO(t.GetLength()), t)); g[c].append((a, TO(t.GetLength()), t))
    s = ("pad", pa.GetParentFootprint().GetReference(), pa.GetNumber())
    e = ("pad", pb.GetParentFootprint().GetReference(), pb.GetNumber())
    dist, pq, prev = {s: 0.0}, [(0.0, s)], {}
    while pq:
        d, u = heapq.heappop(pq)
        if u == e:
            if not want_tracks:
                return d
            on, k = set(), e
            while k in prev:
                k, t = prev[k]; on.add(t.m_Uuid.AsString())
            return d, on
        if d > dist[u]:
            continue
        for v, w, t in g[u]:
            if d + w < dist.get(v, 1e18):
                dist[v] = d + w; prev[v] = (u, t); heapq.heappush(pq, (d + w, v))
    return (float("nan"), set()) if want_tracks else float("nan")


def sig_len(net):
    return sum(path_len(n, a, c) for n, a, c in chain(net))


# ---------------------------------------------------------------- grille d'obstacles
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


class Grid:
    def __init__(self, net, box, tw):
        self.x0, self.y0 = box[0], box[1]
        self.nx, self.ny = int((box[2] - box[0]) / STEP) + 2, int((box[3] - box[1]) / STEP) + 2
        self.occ = {L: np.zeros((self.ny, self.nx), bool) for L in SIG_LAYERS}
        bb = pcbnew.BOX2I(pcbnew.VECTOR2I_MM(box[0], box[1]), pcbnew.VECTOR2I_MM(box[2] - box[0], box[3] - box[1]))
        items = [p for f in b.GetFootprints() for p in f.Pads()] + list(b.GetTracks())
        crt = U1.GetCourtyard(pcbnew.F_CrtYd).BBox()
        for it in items:
            if not it.GetBoundingBox().Intersects(bb):
                continue
            if it.GetNetname() == net:          # son propre cuivre n'est pas un obstacle
                continue
            for L in SIG_LAYERS:
                if not it.IsOnLayer(L):
                    continue
                cl = max(0.1, TO(it.GetOwnClearance(L)))
                ps = pcbnew.SHAPE_POLY_SET()
                it.TransformShapeToPolygon(ps, L, MM(cl + tw / 2 + 0.03), MM(0.005), pcbnew.ERROR_OUTSIDE)   # 0,03 : marge de la grille
                raster(ps, self.x0, self.y0, self.nx, self.ny, self.occ[L])
        # zones interdites (îlots de plan apparus lors d'un essai précédent)
        for lname, ex, ey, er in EXCL:
            L = b.GetLayerID(lname)
            if L in self.occ:
                yy, xx = np.mgrid[0:self.ny, 0:self.nx]
                self.occ[L] |= (self.x0 + STEP * xx - ex) ** 2 + (self.y0 + STEP * yy - ey) ** 2 < er * er
        # pas de serpentin sous le BGA
        for L in SIG_LAYERS:
            ps = pcbnew.SHAPE_POLY_SET(); ps.NewOutline()
            for x, y in ((crt.GetX(), crt.GetY()), (crt.GetRight(), crt.GetY()), (crt.GetRight(), crt.GetBottom()), (crt.GetX(), crt.GetBottom())):
                ps.Append(x, y)
            raster(ps, self.x0, self.y0, self.nx, self.ny, self.occ[L])

    def free(self, L, pts):
        occ = self.occ[L]
        for x, y in pts:                    # les 4 noeuds de grille autour du point doivent être libres
            fx, fy = (x - self.x0) / STEP, (y - self.y0) / STEP
            cx, cy = int(math.floor(fx)), int(math.floor(fy))
            if not (0 <= cx < self.nx - 1 and 0 <= cy < self.ny - 1) or occ[cy:cy + 2, cx:cx + 2].any():
                return False
        return True


def sample(poly, step=0.025):
    out = []
    for (x1, y1), (x2, y2) in zip(poly, poly[1:]):
        n = max(1, int(math.hypot(x2 - x1, y2 - y1) / step))
        out += [(x1 + (x2 - x1) * k / n, y1 + (y2 - y1) * k / n) for k in range(n + 1)]
    return out


def bump_poly(P, u, nrm, a, A):
    """Bosse : montée en a+S, plateau jusqu'à a+2S, descente (coins chanfreinés). Points hors de l'axe seulement."""
    def at(t, h):
        return (P[0] + u[0] * t + nrm[0] * h, P[1] + u[1] * t + nrm[1] * h)
    r, f = a + S_ARM, a + 2 * S_ARM
    return [at(r - CH, 0), at(r, CH), at(r, A - CH), at(r + CH, A), at(f - CH, A), at(f, A - CH), at(f, CH), at(f + CH, 0)]


def bump_gain(A):
    return 2 * A - 4 * (2 - math.sqrt(2)) * CH


def tune_net(net, need, tw, pa, pb):
    """Ajoute environ `need` mm au net par des bosses sur les segments droits de son trajet pa -> pb. Retourne la longueur ajoutée."""
    on = path_len(net, pa, pb, True)[1]
    segs = [t for t in b.GetTracks() if t.GetNetname() == net and t.GetClass() == "PCB_TRACK" and t.GetLayer() in SIG_LAYERS
            and t.m_Uuid.AsString() in on
            and TO(t.GetLength()) >= 2 * LEAD + 2 * S_ARM + S_ARM]
    if not segs:
        return 0.0
    xs = [TO(v) for t in segs for v in (t.GetStart().x, t.GetEnd().x)]
    ys = [TO(v) for t in segs for v in (t.GetStart().y, t.GetEnd().y)]
    grid = Grid(net, (min(xs) - 3, min(ys) - 3, max(xs) + 3, max(ys) + 3), tw)
    segs.sort(key=lambda t: -t.GetLength())
    added = 0.0
    for t in segs:
        if need - added < 0.25:
            break
        P = (TO(t.GetStart().x), TO(t.GetStart().y)); Q = (TO(t.GetEnd().x), TO(t.GetEnd().y))
        Ls = math.hypot(Q[0] - P[0], Q[1] - P[1])
        u = ((Q[0] - P[0]) / Ls, (Q[1] - P[1]) / Ls)
        L = t.GetLayer()
        best = None
        for side0 in (1, -1):
            plan, gain, a = [], 0.0, LEAD
            while a + 3 * S_ARM <= Ls - LEAD:
                rem = need - added - gain
                if rem < 0.25:
                    break
                placed = False
                for A in AMPS:
                    Aeff = min(A, (rem + 4 * (2 - math.sqrt(2)) * CH) / 2)
                    if Aeff < 2 * CH + 0.12:
                        break
                    for side in (side0, -side0):
                        nrm = (-u[1] * side, u[0] * side)
                        if grid.free(L, sample(bump_poly(P, u, nrm, a, Aeff))):
                            plan.append((a, Aeff, nrm)); gain += bump_gain(Aeff); placed = True
                            break
                    if placed:
                        break
                a += 2 * S_ARM if placed else 0.25
            if plan and (best is None or gain > best[2]):
                best = (None, plan, gain)
        if not best:
            continue
        nrm, plan, gain = best
        pts = [P]
        for a, A, nrm in plan:
            pts += bump_poly(P, u, nrm, a, A)
        pts.append(Q)
        ni, w = t.GetNet(), t.GetWidth()
        b.Remove(t)
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            n = pcbnew.PCB_TRACK(b); n.SetStart(pcbnew.VECTOR2I_MM(x1, y1)); n.SetEnd(pcbnew.VECTOR2I_MM(x2, y2))
            n.SetWidth(w); n.SetLayer(L); n.SetNet(ni); b.Add(n)
        # les nouvelles bosses deviennent obstacles pour les segments suivants du même net
        for a, A, nrm in plan:
            ps = pcbnew.SHAPE_POLY_SET()
            for (x1, y1), (x2, y2) in zip(bump_poly(P, u, nrm, a, A)[:-1], bump_poly(P, u, nrm, a, A)[1:]):
                seg = pcbnew.PCB_TRACK(b); seg.SetStart(pcbnew.VECTOR2I_MM(x1, y1)); seg.SetEnd(pcbnew.VECTOR2I_MM(x2, y2)); seg.SetWidth(w); seg.SetLayer(L)
                seg.TransformShapeToPolygon(ps, L, MM(0.1 + tw / 2 + 0.01), MM(0.005), pcbnew.ERROR_OUTSIDE)
            raster(ps, grid.x0, grid.y0, grid.nx, grid.ny, grid.occ[L])
        added += gain
    return added


VIA_D, VIA_P = 0.4, 0.2
AMPS2 = (3.0, 2.5, 2.0, 1.6, 1.3, 1.0, 0.8, 0.6, 0.45)
ALT = [pcbnew.F_Cu, pcbnew.B_Cu]


def via_ok(grid, x, y):
    r = VIA_D / 2 - 0.06 + 0.02                # la grille est gonflée de tw/2 = 0,06 mm
    pts = [(x, y)] + [(x + r * math.cos(k * math.pi / 8), y + r * math.sin(k * math.pi / 8)) for k in range(16)]
    return all(grid.free(L, pts) for L in SIG_LAYERS)


def tune_couche(net, need, tw, pa, pb):
    """Fait passer un morceau droit du trajet sur F.Cu ou B.Cu, avec serpentins. Retourne la longueur ajoutée."""
    on = path_len(net, pa, pb, True)[1]
    segs = [t for t in b.GetTracks() if t.GetNetname() == net and t.GetClass() == "PCB_TRACK"
            and t.m_Uuid.AsString() in on and t.GetLayer() not in ALT and TO(t.GetLength()) >= 3.0]
    if not segs:
        return 0.0
    xs = [TO(v) for t in segs for v in (t.GetStart().x, t.GetEnd().x)]
    ys = [TO(v) for t in segs for v in (t.GetStart().y, t.GetEnd().y)]
    grid = Grid(net, (min(xs) - 5, min(ys) - 5, max(xs) + 5, max(ys) + 5), tw)
    best = None
    for t in segs:
        P = (TO(t.GetStart().x), TO(t.GetStart().y)); Q = (TO(t.GetEnd().x), TO(t.GetEnd().y))
        Ls = math.hypot(Q[0] - P[0], Q[1] - P[1])
        u = ((Q[0] - P[0]) / Ls, (Q[1] - P[1]) / Ls)
        at = lambda d: (P[0] + u[0] * d, P[1] + u[1] * d)
        s = 0.6
        while s < Ls - 2.0:
            V1 = at(s)
            if not via_ok(grid, *V1):
                s += 0.2; continue
            for L in ALT:
                plan, gain, a, last_ok = [], 0.0, s + 0.5, None
                while a + 3 * S_ARM <= Ls - 0.6:
                    if not grid.free(L, sample([V1, at(a + 2 * S_ARM + CH)])):
                        break                                       # la ligne de base est bloquée
                    rem = need - gain
                    placed = False
                    if rem >= 0.25:
                        for A in AMPS2:
                            Aeff = min(A, (rem + 4 * (2 - math.sqrt(2)) * CH) / 2)
                            if Aeff < 2 * CH + 0.12:
                                break
                            for side in (1, -1):
                                nrm = (-u[1] * side, u[0] * side)
                                if grid.free(L, sample(bump_poly(P, u, nrm, a, Aeff))):
                                    plan.append((a, Aeff, nrm)); gain += bump_gain(Aeff); placed = True
                                    break
                            if placed:
                                break
                    e = a + 2 * S_ARM + 0.5 if placed else a + 0.5
                    if e <= Ls - 0.6 and via_ok(grid, *at(e)) and grid.free(L, sample([V1, at(e)])):
                        last_ok = (e, list(plan), gain)
                    if gain >= need - 0.25 and last_ok and last_ok[2] >= need - 0.25:
                        break
                    a += 2 * S_ARM if placed else 0.25
                if last_ok and last_ok[2] > 0 and (best is None or last_ok[2] > best[0] + 0.5
                                                   or (last_ok[2] > best[0] - 0.5 and last_ok[0] - s < best[5])):
                    best = (last_ok[2], t, L, s, last_ok, last_ok[0] - s)
            s += 0.2
    if not best:
        return 0.0
    gain, t, L, s, (e, plan, _), _ = best
    P = (TO(t.GetStart().x), TO(t.GetStart().y)); Q = (TO(t.GetEnd().x), TO(t.GetEnd().y))
    Ls = math.hypot(Q[0] - P[0], Q[1] - P[1])
    u = ((Q[0] - P[0]) / Ls, (Q[1] - P[1]) / Ls)
    at = lambda d: (P[0] + u[0] * d, P[1] + u[1] * d)
    V1, V2 = at(s), at(e)
    ni, w, L0 = t.GetNet(), t.GetWidth(), t.GetLayer()
    b.Remove(t)

    def trk(p1, p2, lay):
        n = pcbnew.PCB_TRACK(b); n.SetStart(pcbnew.VECTOR2I_MM(*p1)); n.SetEnd(pcbnew.VECTOR2I_MM(*p2))
        n.SetWidth(w); n.SetLayer(lay); n.SetNet(ni); b.Add(n)
    trk(P, V1, L0); trk(V2, Q, L0)
    pts = [V1]
    for a, A, nrm in plan:
        pts += bump_poly(P, u, nrm, a, A)
    pts.append(V2)
    for p1, p2 in zip(pts, pts[1:]):
        trk(p1, p2, L)
    for V in (V1, V2):
        v = pcbnew.PCB_VIA(b); v.SetPosition(pcbnew.VECTOR2I_MM(*V)); v.SetWidth(pcbnew.FromMM(VIA_D))
        v.SetDrill(pcbnew.FromMM(VIA_P)); v.SetNet(ni); b.Add(v)
    print("     %s : %.1f mm sur %s, %d bosses, vias (%.2f, %.2f) et (%.2f, %.2f)" % (net, gain, b.GetLayerName(L), len(plan), *V1, *V2))
    return gain


def report(title=""):
    res = {}
    print(title)
    for name, nets, win, _ in GROUPS:
        ls = {n: sig_len(n) for n in nets}
        res[name] = ls
        lo, hi = min(ls.values()), max(ls.values())
        print("  %-30s min %6.2f  max %6.2f  écart %5.2f mm (fenêtre %.2f)  %s" % (name, lo, hi, hi - lo, win, "OK" if hi - lo <= win else "HORS"))
        print("     " + "  ".join("%s=%.1f" % (n.replace("SDRAM_", "").replace("OSPI_", ""), v) for n, v in ls.items()))
    for n in ("SDRAM_SDCLK", "OSPI_SCLK"):
        print("  %s : %.2f mm" % (n, sig_len(n)))
    return res


res = report("Avant :")
if MODE == "couche":
    only = os.environ.get("TUNE_ONLY")
    for name, nets, win, _ in GROUPS:
        if win < 2:
            continue
        ls = res[name]
        top = max(ls.values())
        target = top - 0.35 * win
        for n in sorted(nets, key=lambda n: ls[n]):
            if (only and n not in only.split(",")) or n in NO_TUNE or ls[n] >= top - win + 0.1 * win:
                continue
            got = 0.0
            for k in range(3):                          # jusqu'à trois détours par net
                for cn, pa, pb in chain(n):
                    if target - ls[n] - got < 0.25:
                        break
                    got += tune_couche(cn, target - ls[n] - got, 0.12, pa, pb)
            print("  %-14s besoin %5.2f mm, ajouté %5.2f mm" % (n, target - ls[n], got))
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    report("Après :")
    b.Save(PCB)
if MODE == "tune":
    for name, nets, win, _ in sorted(GROUPS, key=lambda g: g[2]):     # fenêtre la plus serrée d'abord (OSPI)
        ls = res[name]
        top = max(ls.values())
        nets = sorted(nets, key=lambda n: ls[n])                        # le plus court se sert en premier
        target = top - 0.35 * win if win > 2 else top - 0.4 * win
        only = os.environ.get("TUNE_ONLY")
        for n in nets:
            if only and n not in only.split(","):
                continue
            if n in NO_TUNE or ls[n] >= top - win + 0.1 * win:
                continue
            need = target - ls[n]
            got = 0.0
            for cn, pa, pb in chain(n):
                tw = 0.12
                got += tune_net(cn, need - got, tw, pa, pb)
                if need - got < 0.25:
                    break
            print("  %-14s besoin %5.2f mm, ajouté %5.2f mm" % (n, need, got))
    report("Après :")
    b.Save(PCB)
