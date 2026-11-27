import json, sys, re
d = json.load(open(sys.argv[1], encoding="utf-8"))
pairs = d["pairs"]

def code(n): return n.split("_")[0]
def fam(c):
    for pat, f in [(r"^M00", "shell"), (r"^M10", "lug"), (r"^I00", "cloison"),
                   (r"^E00", "pcb/elec"), (r"^R\d", "relais"), (r"^FRC", "forcage"),
                   (r"^TL07", "bornier79"), (r"^TL0", "bornier_legacy"), (r"^TH", "bornier230"),
                   (r"^PG", "presse-etoupe"), (r"^EC", "ecrou"), (r"^F(TBT|HV|C)", "entretoise"),
                   (r"^J00", "joint"), (r"^D001", "cadre_porte"), (r"^D002", "vitre"),
                   (r"^D003", "nervure_joint"), (r"^RV", "bride_vitre"), (r"^IV", "insert"),
                   (r"^SV", "vis"), (r"^HD|^HI", "charniere"), (r"^BC", "bague"),
                   (r"^VD", "fermeture"), (r"^BR", "bride_ecran"), (r"^B0", "poussoir"),
                   (r"^EN", "encodeur"), (r"^L0", "voyant"), (r"^P00", "panneau"),
                   (r"^COM", "connecteur"), (r"^U00", "coproc"), (r"^PL", "plaquette")]:
        if re.match(pat, c): return f
    return "?"

# regles de contact ATTENDU (mecaniquement normal au stade proto)
def expected(a, b):
    fa, fb = fam(code(a)), fam(code(b))
    s = {fa, fb}
    E = [
        {"joint", "nervure_joint"}, {"joint", "cadre_porte"}, {"joint", "vitre"},
        {"nervure_joint", "cadre_porte"}, {"vitre", "cadre_porte"}, {"vitre", "bride_vitre"},
        {"joint", "bride_vitre"}, {"charniere"}, {"insert", "cadre_porte"}, {"insert", "bride_vitre"},
        {"vis", "insert"}, {"vis", "cadre_porte"}, {"vis", "bride_vitre"}, {"insert", "shell"},
        {"presse-etoupe", "shell"}, {"ecrou", "shell"}, {"lug", "shell"}, {"plaquette", "shell"},
        {"bague", "charniere"}, {"fermeture", "cadre_porte"}, {"entretoise", "shell"},
        {"bride_ecran", "panneau"}, {"poussoir", "panneau"},
    ]
    if s in E: return True
    if fa == fb: return True  # meme famille (ex: dalle dans module ecran, legacy terminals)
    return False

benign, review = [], []
for p in pairs:
    (benign if expected(p["a"], p["b"]) else review).append(p)

print(f"TOTAL {len(pairs)} interferences  |  attendues {len(benign)}  |  A EXAMINER {len(review)}\n")
print("================ A EXAMINER (potentiels vrais conflits) ================")
for p in sorted(review, key=lambda x: -x["inter_mm3"]):
    print(f"  {p['inter_mm3']:>9.1f} mm3  {p['pct_of_smaller']:>5}%smaller | "
          f"{p['a']} [{fam(code(p['a']))}]  <>  {p['b']} [{fam(code(p['b']))}]")

print("\n================ ATTENDUES (contact joint/charniere/visserie/meme-piece) ================")
agg = {}
for p in benign:
    k = tuple(sorted((fam(code(p['a'])), fam(code(p['b'])))))
    agg[k] = agg.get(k, [0, 0.0]); agg[k][0]+=1; agg[k][1]+=p["inter_mm3"]
for k, (n, v) in sorted(agg.items(), key=lambda x: -x[1][1]):
    print(f"  {n:3d} paires  {v:>10.1f} mm3 cumul  |  {k[0]} <> {k[1]}")
