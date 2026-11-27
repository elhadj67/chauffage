"""Verif. presse-etoupes: coaxialite corps/ecrou/percage, chemin a travers la coque,
entraxes voisins et acces au serrage. Mesure sur la geometrie reelle (STEP unitaires).
Usage: python -I gland_check.py <dir_PIECES_STEP>
"""
import sys, os, glob, math
import cadquery as cq
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.GProp import GProp_GProps
from OCP.BRepGProp import BRepGProp
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common

def static(cls, n):
    for nm in (n+"_s", n):
        f = getattr(cls, nm, None)
        if f: return f
    raise AttributeError(n)
ADD = static(BRepBndLib, "Add"); VOL = static(BRepGProp, "VolumeProperties")

def load(p): return cq.importers.importStep(p).val().wrapped
def bb(s):
    b = Bnd_Box(); ADD(s, b, True); return b.Get()
def vol(s):
    g = GProp_GProps(); VOL(s, g); return g.Mass()
def common_vol(a, b):
    op = BRepAlgoAPI_Common(a, b)
    return vol(op.Shape()) if op.IsDone() else float("nan")

d = sys.argv[1]
def find(pat):
    return sorted(glob.glob(os.path.join(d, pat)))

shell = load(find("M001_*.step")[0])
bodies = [(os.path.basename(f).split("_PRESSE")[0], load(f)) for f in find("PG*PRESSE_ETOUPE*.step")]
nuts   = [(os.path.basename(f).split("_ECROU")[0], load(f)) for f in find("EC*ECROU*.step")]
print(f"shell + {len(bodies)} corps + {len(nuts)} ecrous\n")

def axis_of(s):
    xmin, ymin, zmin, xmax, ymax, zmax = bb(s)
    return ((xmin+xmax)/2, (zmin+zmax)/2, ymin, ymax, (xmax-xmin)/2, (zmax-zmin)/2)

print("=== Chemin corps -> coque (volume commun, mm3) : doit etre > 0 (percage traverse) ===")
no_pierce = []
for name, s in bodies:
    cv = common_vol(s, shell)
    ax, az, ymin, ymax, rx, rz = axis_of(s)
    flag = "" if cv > 0.5 else "  <-- NE TRAVERSE PAS LA COQUE"
    if cv <= 0.5: no_pierce.append(name)
    print(f"  {name:14s} x={ax:7.1f} z={az:6.1f}  Y[{ymin:6.1f},{ymax:6.1f}]  inter_coque={cv:8.1f}{flag}")

print("\n=== Coaxialite corps/ecrou (meme axe x,z ?) ===")
nd = {n: axis_of(s) for n, s in nuts}
maxoff = 0.0
for name, s in bodies:
    bx, bz, *_ = axis_of(s)
    nm = name.replace("PG", "EC")
    if nm in nd:
        nx, nz, *_ = nd[nm]
        off = math.hypot(bx-nx, bz-nz); maxoff = max(maxoff, off)
        if off > 0.05:
            print(f"  {name}/{nm}: DESAXE {off:.3f} mm")
print(f"  ecart max corps/ecrou = {maxoff:.4f} mm")

print("\n=== Entraxes voisins (bord-a-bord des ecrous) et acces serrage ===")
A = [(n, axis_of(s)) for n, s in nuts]
clash = []
tight = []
for i in range(len(A)):
    best = None
    ni, (xi, zi, *_i, rxi, rzi) = A[i]
    ri = max(rxi, rzi)
    for j in range(len(A)):
        if i == j: continue
        nj, (xj, zj, *_j, rxj, rzj) = A[j]
        rj = max(rxj, rzj)
        cc = math.hypot(xi-xj, zi-zj)
        gap = cc - ri - rj
        if best is None or gap < best[0]:
            best = (gap, nj, cc)
    gap, nj, cc = best
    status = "COLLISION" if gap < 0 else ("serre(<8mm)" if gap < 8 else "ok")
    if gap < 0: clash.append((ni, nj, gap))
    elif gap < 8: tight.append((ni, nj, gap))
    print(f"  {ni:14s} r={ri:4.1f}  voisin {nj:14s} entraxe={cc:6.1f}  jeu_bords={gap:6.1f}  {status}")

print("\n=== SYNTHESE ===")
print(f"  corps ne traversant pas la coque : {no_pierce or 'aucun'}")
print(f"  desaxage corps/ecrou max         : {maxoff:.4f} mm (0 = parfaitement coaxial)")
print(f"  collisions ecrous                : {[(a,b,round(g,1)) for a,b,g in clash] or 'aucune'}")
print(f"  entraxes serres (<8mm bord-bord) : {len(tight)} paires")
