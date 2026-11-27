"""
visionneuse_v7.py - Met à jour la visionneuse éclatée (doc/VISIONNEUSE_COFFRET_V7_ECLATEE.html) avec
les pièces actuelles du V7 : remplace le tableau `parts` (maillage de chaque STEP de V7/PIECES_STEP)
en gardant la page, Plotly intégré et la logique d'éclaté.
Usage : python visionneuse_v7.py <visionneuse.html>
"""
import glob
import json
import os
import re
import sys

import cadquery as cq

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
page = sys.argv[1]
s = open(page, encoding="utf-8").read()

parts = []
for f in sorted(glob.glob(os.path.join(HERE, "V7", "PIECES_STEP", "*.step"))):
    shape = cq.importers.importStep(f).val()
    verts, tris = shape.tessellate(0.3, 0.5)
    bb = shape.BoundingBox()
    parts.append({
        "name": os.path.basename(f)[:-5],
        "cat": "",
        "bbox": [round(bb.xlen, 1), round(bb.ylen, 1), round(bb.zlen, 1)],
        "center": [round(bb.center.x, 1), round(bb.center.y, 1), round(bb.center.z, 1)],
        "v": [[round(v.x, 2), round(v.y, 2), round(v.z, 2)] for v in verts],
        "f": [list(t) for t in tris],
    })

start = s.index("const parts=") + len("const parts=")
_, end = json.JSONDecoder().raw_decode(s[start:])
s = s[:start] + json.dumps(parts, ensure_ascii=False, separators=(",", ":")) + s[start + end:]

# Plaquettes du panneau (PLP) avec le panneau ; celles de la coque (PLD, PLG) avec la coque
old_c = "if(/^(M001|J001|PL|AXB|AXH|I001)/.test(n))"
old_p = "if(/^(P00|E00[4-8]|E01|B0|L0|EN0|COM|BRD|BRG)/.test(n))"
if old_c in s:
    s = s.replace(old_c, "if(/^(M001|J001|PLD|PLG|AXB|AXH|I001)/.test(n))")
    s = s.replace(old_p, "if(/^(P00|PLP|E00[4-8]|E01|B0|L0|EN0|COM|BRD|BRG)/.test(n))")
s = re.sub(r"<small>[^<]*</small>",
           f"<small>{len(parts)} pièces · assemblage fermé / éclaté · écartement réglable · sous-ensembles · "
           "pièces et dimensions d’origine · hors ligne</small>", s, count=1)
open(page, "w", encoding="utf-8", newline="").write(s)
print(f"{len(parts)} pièces, {sum(len(p['f']) for p in parts)} triangles -> {page} ({os.path.getsize(page) / 1e6:.1f} Mo)")
