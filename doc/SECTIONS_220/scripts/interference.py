"""Controle d'interferences volumetriques sur les pieces STEP unitaires (coords globales).
Usage: python -I interference.py <dir_PIECES_STEP> <out_json>
"""
import sys, os, glob, json, time

import cadquery as cq
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.GProp import GProp_GProps
from OCP.BRepGProp import BRepGProp
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common

def static(cls, name):
    for n in (name + "_s", name):
        f = getattr(cls, n, None)
        if f: return f
    raise AttributeError(name)

ADD_BND = static(BRepBndLib, "Add")
VOL = static(BRepGProp, "VolumeProperties")

def load(path):
    shp = cq.importers.importStep(path).val()
    return shp.wrapped

def bbox(shape):
    b = Bnd_Box(); ADD_BND(shape, b, True)
    xmin, ymin, zmin, xmax, ymax, zmax = b.Get()
    return (xmin, ymin, zmin, xmax, ymax, zmax)

def volume(shape):
    g = GProp_GProps(); VOL(shape, g); return g.Mass()

def aabb_overlap(a, b, tol=-1e-6):
    # negative tol => require real penetration, not just touching faces
    return (a[0] < b[3]+tol and b[0] < a[3]+tol and
            a[1] < b[4]+tol and b[1] < a[4]+tol and
            a[2] < b[5]+tol and b[2] < a[5]+tol)

def main():
    stepdir, outjson = sys.argv[1], sys.argv[2]
    files = sorted(glob.glob(os.path.join(stepdir, "*.step")))
    t0 = time.time()
    parts = []
    for i, f in enumerate(files):
        name = os.path.splitext(os.path.basename(f))[0]
        try:
            s = load(f); parts.append((name, s, bbox(s), volume(s)))
        except Exception as e:
            print("LOAD FAIL", name, repr(e), flush=True)
    print(f"loaded {len(parts)} parts in {time.time()-t0:.1f}s", flush=True)

    # candidate pairs via AABB penetration
    cand = []
    for i in range(len(parts)):
        for j in range(i+1, len(parts)):
            if aabb_overlap(parts[i][2], parts[j][2]):
                cand.append((i, j))
    print(f"{len(cand)} candidate AABB-overlapping pairs", flush=True)

    results = []
    t1 = time.time()
    for k, (i, j) in enumerate(cand):
        ni, si, _, vi = parts[i]
        nj, sj, _, vj = parts[j]
        try:
            op = BRepAlgoAPI_Common(si, sj)
            if not op.IsDone():
                continue
            inter = op.Shape()
            v = volume(inter)
        except Exception as e:
            print("BOOL FAIL", ni, nj, repr(e), flush=True)
            continue
        if v > 0.5:  # mm^3, ignore numerical noise / face contact
            vmin = min(vi, vj)
            results.append({
                "a": ni, "b": nj,
                "inter_mm3": round(v, 2),
                "vol_a_mm3": round(vi, 1), "vol_b_mm3": round(vj, 1),
                "pct_of_smaller": round(100.0*v/vmin, 1) if vmin > 0 else None,
            })
        if (k+1) % 100 == 0:
            print(f"  {k+1}/{len(cand)} pairs, {time.time()-t1:.0f}s, {len(results)} hits", flush=True)

    results.sort(key=lambda r: r["inter_mm3"], reverse=True)
    out = {"n_parts": len(parts), "n_candidates": len(cand),
           "n_interferences": len(results),
           "elapsed_s": round(time.time()-t0, 1), "pairs": results}
    with open(outjson, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print(f"DONE {len(results)} interferences > 0.5 mm3 ; total {time.time()-t0:.1f}s", flush=True)
    for r in results[:25]:
        print(f"  {r['inter_mm3']:>12.1f} mm3  {r['pct_of_smaller']:>6}% | {r['a']}  <>  {r['b']}", flush=True)

if __name__ == "__main__":
    main()
