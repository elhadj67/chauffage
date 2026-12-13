"""
silk_refs.py - Place les repères (R1, C1...) sur la sérigraphie sans toucher les pastilles, les autres dessins, le bord
de la carte ni les autres repères. Chaque repère reste à côté de son composant, à 0 ou 90°. Ne modifie rien d'autre.

Usage :  python silk_refs.py carte.kicad_pcb [--sizes 1.0,0.8] [--max 4.0] [--keep "X.*"]
Les repères sans place libre sont listés et gardent leur position. Lancer ensuite le DRC.
"""
import argparse
import math
import random
import re

import pcbnew

ap = argparse.ArgumentParser()
ap.add_argument("pcb")
ap.add_argument("--sizes", default="1.0,0.8", help="hauteurs de texte essayées, de la préférée à la plus petite (mm)")
ap.add_argument("--max", type=float, default=4.0, help="distance maxi entre le repère et son composant (mm)")
ap.add_argument("--gap", type=float, default=0.15, help="jeu autour des textes (mm)")
ap.add_argument("--keep", default="", help="expression régulière des repères à laisser en place")
A = ap.parse_args()
SIZES = [float(s) for s in A.sizes.split(",")]
MM, TO = pcbnew.FromMM, pcbnew.ToMM
b = pcbnew.LoadBoard(A.pcb)
fps = sorted(b.GetFootprints(), key=lambda f: f.GetReference())
CELL = 5.0


def box(bb, m=0.0):
    return (TO(bb.GetLeft()) - m, TO(bb.GetTop()) - m, TO(bb.GetRight()) + m, TO(bb.GetBottom()) + m)


def hit(a, c):
    return a[0] < c[2] and c[0] < a[2] and a[1] < c[3] and c[1] < a[3]


def area(a, c):
    return max(0.0, min(a[2], c[2]) - max(a[0], c[0])) * max(0.0, min(a[3], c[3]) - max(a[1], c[1]))


def dist(a, c):
    return math.hypot(max(0.0, a[0] - c[2], c[0] - a[2]), max(0.0, a[1] - c[3], c[1] - a[3]))


class Index:
    """Rectangles rangés par cases, pour ne tester que les voisins."""
    def __init__(self):
        self.c = {}

    def keys(self, r):
        return [(i, j) for i in range(int(r[0] // CELL), int(r[2] // CELL) + 1)
                for j in range(int(r[1] // CELL), int(r[3] // CELL) + 1)]

    def add(self, r, tag):
        for k in self.keys(r):
            self.c.setdefault(k, {})[tag] = r

    def remove(self, r, tag):
        for k in self.keys(r):
            self.c[k].pop(tag, None)

    def near(self, r):
        out = {}
        for k in self.keys(r):
            out.update(self.c.get(k, {}))
        return out


SIDES = {False: (pcbnew.F_SilkS, pcbnew.F_Mask, pcbnew.F_CrtYd), True: (pcbnew.B_SilkS, pcbnew.B_Mask, pcbnew.B_CrtYd)}
edge = box(b.GetBoardEdgesBoundingBox())
hard = {s: Index() for s in SIDES}      # interdit : pastilles, dessins de sérigraphie
body = {s: Index() for s in SIDES}      # à éviter : corps des composants
vias = Index()
texts = {s: Index() for s in SIDES}
own = {}
n = 0


def graphic(side, it, n):
    if it.GetClass() == "PCB_SHAPE" and it.GetShape() == pcbnew.SHAPE_T_SEGMENT:
        # trait oblique découpé, pour ne pas interdire tout son rectangle
        p, q, w = it.GetStart(), it.GetEnd(), TO(it.GetWidth()) / 2 + A.gap
        dx, dy = TO(q.x - p.x), TO(q.y - p.y)
        k = 1 if min(abs(dx), abs(dy)) < 0.05 else int(math.hypot(dx, dy) / 0.3) + 1
        for i in range(k):
            xs = sorted((TO(p.x) + dx * i / k, TO(p.x) + dx * (i + 1) / k))
            ys = sorted((TO(p.y) + dy * i / k, TO(p.y) + dy * (i + 1) / k))
            hard[side].add((xs[0] - w, ys[0] - w, xs[1] + w, ys[1] + w), ("g", n, i))
    else:
        hard[side].add(box(it.GetBoundingBox(), A.gap), ("g", n))


for f in fps:
    for side, (silk, mask, crt) in SIDES.items():
        for p in f.Pads():
            n += 1
            if p.IsOnLayer(mask) or p.GetDrillSize().x:
                m = max(0, p.GetSolderMaskExpansion(mask)) if p.IsOnLayer(mask) else 0
                hard[side].add(box(p.GetBoundingBox(), A.gap + TO(m)), ("p", n))
        for g in list(f.GraphicalItems()) + [x for x in f.GetFields() if not x.IsReference() and x.IsVisible()]:
            if g.GetLayer() == silk:
                n += 1
                graphic(side, g, n)
        if f.IsFlipped() == side:
            c = f.GetCourtyard(crt)
            r = box(c.BBox()) if c.OutlineCount() else box(f.GetBoundingBox(False))
            own[f.GetReference()] = r
            body[side].add(r, f.GetReference())
        elif f.GetCourtyard(crt).OutlineCount():
            body[side].add(box(f.GetCourtyard(crt).BBox()), f.GetReference())
fixed = {f.GetReference() for f in fps if A.keep and re.fullmatch(A.keep, f.GetReference())}
for f in fps:
    if f.GetReference() in fixed and f.Reference().IsVisible():
        n += 1
        graphic(f.Reference().GetLayer() == pcbnew.B_SilkS, f.Reference(), n)
for d in b.GetDrawings():
    for side, (silk, _, _) in SIDES.items():
        if d.GetLayer() == silk:
            n += 1
            graphic(side, d, n)
for t in b.GetTracks():
    if t.GetClass() == "PCB_VIA":
        n += 1
        vias.add(box(t.GetBoundingBox()), n)

todo = [f for f in fps if f.Reference().IsVisible() and f.Reference().GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS)
        and f.GetReference() not in fixed]
cands = {}
for f in todo:
    ref, side, t = f.GetReference(), f.IsFlipped(), f.Reference()
    o = own[ref]
    cx, cy = (o[0] + o[2]) / 2, (o[1] + o[3]) / 2
    keep = (t.GetTextSize(), t.GetTextThickness(), t.GetTextAngle())
    L = []
    for si, h in enumerate(SIZES):
        t.SetTextSize(pcbnew.VECTOR2I(MM(h), MM(h))); t.SetTextThickness(MM(0.15 * h))
        t.SetTextAngle(pcbnew.EDA_ANGLE(0, pcbnew.DEGREES_T))
        bb = t.GetEffectiveTextShape().BBox(); w0, h0 = TO(bb.GetWidth()), TO(bb.GetHeight())
        for ang, (w, hh) in ((0, (w0, h0)), (90, (h0, w0))):
            spots = []
            for i in range(int(A.max / 0.25) + 1):
                e = 0.02 + i * 0.25
                for sx in (-1, 1):
                    x = o[0] - e - w / 2 if sx < 0 else o[2] + e + w / 2
                    span = (o[3] - o[1]) / 2 + min(e, 1.5)
                    spots += [(x, cy + k * 0.25) for k in range(-int(span / 0.25), int(span / 0.25) + 1)]
                for sy in (-1, 1):
                    y = o[1] - e - hh / 2 if sy < 0 else o[3] + e + hh / 2
                    span = (o[2] - o[0]) / 2 + min(e, 1.5)
                    spots += [(cx + k * 0.25, y) for k in range(-int(span / 0.25), int(span / 0.25) + 1)]
            if (o[2] - o[0]) * (o[3] - o[1]) > 12:          # gros composant : aussi dans son contour
                spots += [(o[0] + i * 0.5, o[1] + j * 0.5) for i in range(int((o[2] - o[0]) / 0.5) + 1)
                          for j in range(int((o[3] - o[1]) / 0.5) + 1)]
            for x, y in spots:
                r = (x - w / 2, y - hh / 2, x + w / 2, y + hh / 2)
                if r[0] < edge[0] + 0.5 or r[1] < edge[1] + 0.5 or r[2] > edge[2] - 0.5 or r[3] > edge[3] - 0.5:
                    continue
                if any(hit(r, q) for q in hard[side].near(r).values()):
                    continue
                d0 = dist(r, o)
                cost = d0 * 2 + 0.15 * min(abs(x - cx), abs(y - cy)) + (0.6 if ang else 0) + si * 1.0
                big = (r[0] - 1, r[1] - 1, r[2] + 1, r[3] + 1)
                for k, q in body[side].near(big).items():
                    if k == ref:
                        cost += 4.0 * (area(r, q) > 0.05)    # caché une fois le composant soudé
                    else:
                        cost += 15.0 * area(r, q) / (w * hh)
                        if dist(r, q) < d0 - 0.01:          # plus près d'un autre composant : ambigu
                            cost += 3.0
                cost += 3.0 * sum(area(r, q) for q in vias.near(r).values()) / (w * hh)
                L.append((cost, x, y, ang, h, r))
    t.SetTextSize(keep[0]); t.SetTextThickness(keep[1]); t.SetTextAngle(keep[2])
    L.sort(key=lambda c: c[0])
    cands[ref] = L[:600]

# placement glouton, puis échanges : le repère le plus contraint d'abord, éviction des voisins si c'est rentable
random.seed(1)
pos = {}
side_of = {f.GetReference(): f.IsFlipped() for f in todo}
FAIL = 60.0


def best(ref, evict):
    T = texts[side_of[ref]]
    top = None
    for c in cands[ref]:
        if top and c[0] >= top[0]:
            break
        r = tuple(v + s * A.gap / 2 for v, s in zip(c[5], (-1, -1, 1, 1)))
        hits = [k for k, q in T.near(r).items() if k != ref and hit(r, q)]
        if hits and not evict:
            continue
        tot = c[0] + sum(8.0 + random.random() * 6 for _ in hits)
        if top is None or tot < top[0]:
            top = (tot, c, r, hits)
    return top


def put(ref, c, r):
    pos[ref] = (c, r); texts[side_of[ref]].add(r, ref)


def take(ref):
    texts[side_of[ref]].remove(pos.pop(ref)[1], ref)


def total():
    return sum(pos[r][0][0] if r in pos else FAIL for r in cands)


queue = sorted(cands, key=lambda r: len(cands[r]))
best_state, best_tot = None, 1e9
for it in range(40):
    steps = 0
    while queue and steps < 4000:
        steps += 1
        ref = queue.pop(0)
        if ref in pos:
            take(ref)
        s = best(ref, True)
        if s is None:
            continue
        for k in s[3]:
            take(k); queue.append(k)
        put(ref, s[1], s[2])
    for ref in list(cands):                      # sans éviction : meilleure place libre
        if ref in pos:
            take(ref)
        s = best(ref, False)
        if s:
            put(ref, s[1], s[2])
    if total() < best_tot:
        best_tot, best_state = total(), dict(pos)
    queue = [r for r in cands if r not in pos] + random.sample(sorted(cands), max(1, len(cands) // 8))

for f in todo:
    ref, t = f.GetReference(), f.Reference()
    if ref not in best_state:
        continue
    _, x, y, ang, h, r = best_state[ref][0]
    t.SetTextSize(pcbnew.VECTOR2I(MM(h), MM(h))); t.SetTextThickness(MM(0.15 * h))
    t.SetTextAngle(pcbnew.EDA_ANGLE(ang, pcbnew.DEGREES_T)); t.SetKeepUpright(True)
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER); t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
    t.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    c = t.GetEffectiveTextShape().BBox().GetCenter()      # les lettres ne sont pas centrées sur l'ancre
    t.SetPosition(pcbnew.VECTOR2I(2 * MM(x) - c.x, 2 * MM(y) - c.y))
b.Save(A.pcb)
print("%d repères placés sur %d, dont %d en %.1f mm" % (
    len(best_state), len(todo), sum(v[0][4] == SIZES[-1] for v in best_state.values()), SIZES[-1]))
print("sans place libre :", " ".join(sorted(set(cands) - set(best_state))) or "aucun")
print("douteux (coût > 6) :", " ".join("%s=%.0f" % (r, v[0][0]) for r, v in sorted(best_state.items()) if v[0][0] > 6) or "aucun")
