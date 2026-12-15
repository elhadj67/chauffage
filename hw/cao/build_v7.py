"""
build_v7.py - Coffret ECU Chaufferie, révision V7 (avant-projet, non industrialisé).

V7 = V4 (géométrie contrôlée, choix électroniques) + apports du V6 externe : vitre
retenue par réglettes vissées sur inserts M3, joint de vitre, plaquettes de jonction
pour le prototype imprimé, co-processeurs, prise USB-C de service, bornier TBTS 79
bornes ; conflits du V6 corrigés (connecteurs dans la CPU, charnières sur le joint).

Reprend l'assemblage V3 (bureau d'études) avec les corrections du kit V2 et de
la revue :
  1. joint sur le chant des parois : gorge 4 x 4 mm, cordon 4 x 5 mm, nervure
     de compression sous la porte (compression nominale 30 %) ;
  2. parois et fond de 3 mm, nervures, bossages d'inserts M3 intégrés ;
  3. écran retenu derrière une fenêtre 158 x 90 mm par deux brides vissées ;
  4. deux cartes au dos du panneau, sans nappe à travers la charnière :
     carte CPU 6 couches 200 x 140 mm (RA8D1 R7FA8D1AHECBD en BGA-224) et
     carte de façade 2 couches en L (touches, codeur, voyants), reliées par
     un connecteur carte-à-carte, 6,5 mm entre cartes ;
  5. presse-étoupes : perçages 20,5 / 25,5 mm, contre-écrous à l'intérieur ;
  6. empilement panneau > écran > brides > entretoises > carte CPU sans
     interférence ;
  7. cartes réelles (13/12/2026) : trous de fixation, borniers, relais, alimentation,
     commutateurs et connecteurs placés d'après les circuits KiCad (cartes.json, écrit par
     extraire_cartes.py). TBTS : 6 embases MCDN à 2 étages en bas. 230 V : J11 à J16 et
     J1 en bas, J17 à J22 EN HAUT de la carte, verticales (fils vers la porte). Fiches et broches soudées comprises ;
  8. chemins relatifs, contrôle automatique des interférences porte fermée et
     des débattements de la porte et du panneau.

Repère (mm) : X largeur (-190..190), Y hauteur (-140..140), Z profondeur depuis
le dos (0) vers la face (160).

Usage : python build_v7.py   (CadQuery 2.x) -> dossier V7/ à côté du script.
"""
import csv
import json
import math
import os

import cadquery as cq

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "V7")
STEP_DIR = os.path.join(OUT, "PIECES_STEP")
os.makedirs(STEP_DIR, exist_ok=True)
CARTES = json.load(open(os.path.join(HERE, "cartes.json"), encoding="utf-8"))

# ---------------------------------------------------------------- cotes
W, H = 380.0, 280.0          # hors tout (face)
T = 3.0                      # paroi et fond
Z_BASE = 136.0               # chant du boîtier (face d'appui du joint)
Z_DOOR0, Z_DOOR1 = 137.0, 160.0
XI, YI = W / 2 - T, H / 2 - T   # demi-dimensions intérieures (187, 137)

PC_ABS_DENSITY = 1.18e-3     # g/mm3

COL = {
    "shell": (0.80, 0.82, 0.80), "panel": (0.72, 0.75, 0.74), "black": (0.12, 0.13, 0.15),
    "pcb": (0.10, 0.42, 0.27), "metal": (0.60, 0.62, 0.64), "clear": (0.70, 0.82, 0.88),
    "seal": (0.05, 0.05, 0.06), "lv": (0.24, 0.60, 0.36), "hv": (0.30, 0.45, 0.70),
    "relay": (0.12, 0.31, 0.60), "barrier": (0.90, 0.84, 0.61), "led": (0.9, 0.9, 0.9), "pe": (0.45, 0.72, 0.15),
}

parts = []   # dicts : code, name, solid, group, mat, family, notes


def add(code, name, wp, group, mat, family, notes=""):
    solid = wp.val() if isinstance(wp, cq.Workplane) else wp
    parts.append(dict(code=code, name=name, solid=solid, group=group, mat=mat,
                      family=family, notes=notes))


def box(w, h, d, x=0.0, y=0.0, z=0.0):
    return cq.Workplane("XY").box(w, h, d).translate((x, y, z))


def rbox(w, h, d, r, x=0.0, y=0.0, z=0.0):
    """Pavé à arêtes verticales (parallèles à Z) arrondies."""
    return cq.Workplane("XY").box(w, h, d).edges("|Z").fillet(r).translate((x, y, z))


def ring(wo, ho, wi, hi, d, ro, ri, z):
    return rbox(wo, ho, d, ro, z=z).cut(rbox(wi, hi, d + 2, ri, z=z))


def cyl_z(r, z0, z1, x, y):
    return cq.Workplane("XY").circle(r).extrude(z1 - z0).translate((x, y, z0))


def cyl_y(r, y0, y1, x, z):
    return cq.Workplane().add(cq.Solid.makeCylinder(r, y1 - y0, cq.Vector(x, y0, z), cq.Vector(0, 1, 0)))


# ================================================================ BOÎTIER
base = rbox(W, H, Z_BASE, 12, z=Z_BASE / 2).cut(
    rbox(W - 2 * T, H - 2 * T, Z_BASE, 9, z=Z_BASE / 2 + T))

# Rebord intérieur portant la gorge du joint (Z 130..136, 5 mm vers l'intérieur)
base = base.union(ring(W - 2, H - 2, 364, 264, 6, 11, 4, 133))
# Gorge 4 x 4 mm centrée 4 mm sous le bord extérieur (x 184..188)
base = base.cut(ring(376, 276, 368, 268, 4, 10, 6, 134 + 0.01))

# Nervures : 2 par paroi latérale (Z 3..100), 2 sur le fond (hauteur 4 mm)
for sx in (-1, 1):
    for y in (-60, 60):
        h = 47 if (sx, y) == (1, -60) else 97       # arrêtée à Z 50 : passage des fils de terre (colonne voisine)
        base = base.union(box(6, 2, h, sx * (XI - 3), y, 3 + h / 2))
for y in (-40, 40):
    base = base.union(box(XI + 12.5 - 1, 2, 4, (-XI + 1 + 12.5) / 2, y, T + 2))     # x -186..12.5
    base = base.union(box(XI - 21.5 - 1, 2, 4, (21.5 + XI - 1) / 2, y, T + 2))     # x 21.5..186

# Cartes du fond : bossages d'inserts M3 (Ø 8, hauteur 6 mm) sous les trous réels des circuits
PCB_Y0, PCB_Y1 = -98.0, 117.0
PCB_TBT = (-178.0, 7.0)
PCB_HV = (27.0, 172.0)


def fond(x0, X, Y):
    """Repère KiCad d'une carte du fond (Y vers le bas) -> repère du coffret."""
    return x0 + X, PCB_Y1 - Y


BOSS = [fond(x0, *t) for nom, x0 in (("tbts", PCB_TBT[0]), ("puissance", PCB_HV[0]))
        for t in CARTES[nom]["trous"].values()]
for (x, y) in BOSS:
    base = base.union(cyl_z(4, T, T + 6, x, y).cut(cyl_z(1.9, T, T + 7, x, y)))
# Appuis sans vis (Ø 4, isolants) : coins gauches de la carte de puissance, qui n'a que 3 trous, et milieu de
# la carte TBTS. Points choisis sur le cuivre du dos : aucune pastille à moins de 4,5 mm, aucune piste
# 230 V de la carte de puissance à moins de 5 mm de l'axe.
for (x, y) in (fond(PCB_HV[0], 4, 4), fond(PCB_HV[0], 5, 212), fond(PCB_TBT[0], 82, 81)):
    base = base.union(cyl_z(2, T, T + 6, x, y))

# Glissières de la cloison (fond + parois haute et basse), cloison x 15.5..18.5
for xr in (13.5, 18.5):
    base = base.union(box(2, 2 * YI, 6, xr + 1, 0, T + 3))

# Presse-étoupes : perçages sur la face inférieure, 2 rangées
GL_M20 = [(x, z) for z in (40, 90) for x in (-162, -124, -86, -48)]
GL_M25 = [(45, 40), (95, 40), (145, 40), (70, 90), (120, 90)]
for (x, z) in GL_M20:
    base = base.cut(cyl_y(10.25, -H / 2 - 2, -YI + 2, x, z))
for (x, z) in GL_M25:
    base = base.cut(cyl_y(12.75, -H / 2 - 2, -YI + 2, x, z))

# Colonnes de la barrette de terre, contre la paroi droite : 2 trous borgnes pour inserts M3 (aucune vis ne
# traverse la coque, classe II)
PE_COL, PE_ZC = (-77.0, 82.0), 50.0
for yc in PE_COL:
    base = base.union(box(10, 20, PE_ZC - T, XI - 5, yc, (T + PE_ZC) / 2))
    for dy in (-6, 6):
        base = base.cut(cyl_z(2.0, PE_ZC - 8, PE_ZC + 1, XI - 5, yc + dy))

# Charnières de porte (côté gauche, extérieur) et pattes de fermeture (droite)
DOOR_AX = (-194.0, 137.0)        # axe X, Z (parallèle à Y)
for yc in (-90, 90):
    for dy in (-17, 17):
        lug = box(8, 10, 9, -194, yc + dy, 131.5).cut(cyl_y(1.6, yc + dy - 6, yc + dy + 6, *DOOR_AX))
        base = base.union(lug)
for yc in (-90, 90):
    base = base.union(box(8, 16, 10, 194, yc, 131).cut(cyl_z(1.7, 125, 137, 194, yc)))

# Charnières du panneau intérieur (paroi gauche, intérieur)
PANEL_AX = (-180.0, 121.5)
for yc in (-80, 80):
    for dy in (-17, 17):
        blk = box(4.5, 10, 9, -184.75, yc + dy, 121.5).cut(cyl_y(1.6, yc + dy - 6, yc + dy + 6, *PANEL_AX))
        base = base.union(blk)

# Pattes de fixation murale (entraxe 338 x 306)
for (x, y) in ((-169, -153), (169, -153), (-169, 153), (169, 153)):
    base = base.union(rbox(25, 34, 6, 5, x, y, 3).cut(cyl_z(3.7, -1, 8, x, y)))

add("M001", "COQUE_FOND_PC_ABS", base, "base", "shell", "Enveloppe",
    "PC/ABS UL94 V-0 ; parois et fond 3 mm ; gorge joint 4x4 ; dépouilles à ajouter (1° mini)")

# Joint : cordon continu 4 x 5 mm (silicone ou EPDM cellulaire) dans la gorge
add("J001", "JOINT_CORDON_4x5", ring(376, 276, 368, 268, 5, 10, 6, 134.52), "base", "seal",
    "Etancheite", "Cordon continu, angles R>=6 ; dépasse de 1 mm, compressé 1,5 mm par la nervure (30 %)")

# Cloison isolante, glissée entre les glissières
add("I001", "CLOISON_ISOLANTE", box(3, 2 * YI - 1, 70, 17, 0, T + 35), "base", "barrier",
    "Isolation", "PC V-0 GWFI 850 °C ; x 15,5..18,5 ; Z 3..73 ; distances 230 V/TBTS à justifier")

# ---------------------------------------------------------------- cartes du fond
ZP = T + 6                                     # dessous des cartes
add("E001", "PCB_TBT_185x215", box(185, 215, 1.6, sum(PCB_TBT) / 2, (PCB_Y0 + PCB_Y1) / 2, ZP + 0.8),
    "base", "pcb", "Electronique", "Carte d'entrées ; bord bas Y=-98 (39 mm de câblage)")
add("E002", "PCB_230V_145x215", box(145, 215, 1.6, sum(PCB_HV) / 2, (PCB_Y0 + PCB_Y1) / 2, ZP + 0.8),
    "base", "pcb", "Electronique", "Carte de puissance")
ZC = ZP + 1.6                                  # dessus des cartes

# Hauteurs (mm) par empreinte. Modèles 3D KiCad : MSTBA 8,6, MSTBVA 12, IRM-60 29,6, condensateurs 10,5 ;
# plans des fabricants : MCDN 15,2, commutateurs, G2RL ; estimées : Micro-Fit, self, fusible, RJ45.
HAUTEUR = [("Converter_ACDC", 30, "ALIM_IRM60", "black", "MEAN WELL IRM-60-24"),
           ("Relay_SPDT", 15.7, "RELAIS_G2RL", "relay", "Omron G2RL-1-E"),
           ("PhoenixContact_MSTBA", 8.6, "EMBASE_MSTBA_5.08", "hv", "Phoenix MSTBA 2,5"),
           ("PhoenixContact_MSTBVA", 12, "EMBASE_MSTBVA_5.08", "hv", "Phoenix MSTBVA 2,5, verticale"),
           ("PhoenixContact_MCDN", 15.2, "EMBASE_MCDN_2x8_3.5", "lv", "Phoenix MCDN 1,5/ 8-G1-3,5 P26THR, 2 étages"),
           ("Molex_Micro-Fit", 10, "EMBASE_MICROFIT", "black", "Molex Micro-Fit 3.0 verticale (hauteur estimée)"),
           ("Choke_Schaffner", 18, "SELF_MODE_COMMUN", "black", "Schaffner RN102 (hauteur estimée)"),
           ("Fuseholder_Clip", 11, "FUSIBLE_5x20", "metal", "Porte-fusible 5 x 20 (hauteur estimée)"),
           ("RV_Disc", 12, "VARISTANCE", "relay", ""),
           ("C_Rect_L13", 10, "CONDENSATEUR_RC", "relay", ""),
           ("CP_Elec", 10.5, "CONDENSATEUR_CHIMIQUE", "metal", ""),
           ("LQFP-64", 1.6, "COPROCESSEUR_RA4E2", "black", "Co-processeur CAN FD de la carte"),
           ("BGA-224", 1.4, "RA8D1_BGA224", "black", "R7FA8D1AHECBD, BGA 13 x 13 pas 0,8"),
           ("TSOP-II-54", 1.2, "SDRAM_TSOP54", "black", "IS42S16160J 256 Mbit x16"),
           ("SOIC-", 2.8, "ISOLATEUR_SOIC", "black", "ADM2587E / isolateur"),
           ("BatteryHolder", 4.5, "PILE_CR2032", "metal", "Keystone 3034"),
           ("RJ45_", 13.5, "RJ45_ETHERNET", "metal", "Würth 7499010211A (hauteur estimée)"),
           ("USB_C_", 3.3, "USB_C_SERVICE_CPU", "metal", "GCT USB4105"),
           ("PinHeader_1x03", 8.5, "BARRETTE_1x03", "black", ""),
           ("SW_SPST_PTS645", 4.3, "BOUTON_RESET", "black", "")]


def composants(carte, prefixe, zone_vers_xy, z, sens, groupe):
    """Un pavé par composant listé dans HAUTEUR ; broches soudées (traversants) dépassant du dos."""
    for ref, c in CARTES[carte]["composants"].items():
        regle = next((r for r in HAUTEUR if c["emp"].startswith(r[0])), None)
        if regle is None or c["face"] != "F":
            continue
        _, h, nom, mat, note = regle
        x0, x1, y0, y1 = c["zone"]
        if c["emp"].startswith("USB_C_"):
            x1 = c["pos"][0] + 3.675 + 0.5       # bouche réelle (trait PCB Edge), pas la zone de garde
        (xa, ya), (xb, yb) = zone_vers_xy(x0 + 0.5, y0 + 0.5), zone_vers_xy(x1 - 0.5, y1 - 0.5)
        corps = box(abs(xb - xa), abs(yb - ya), h, (xa + xb) / 2, (ya + yb) / 2, z + sens * h / 2)
        add(f"{prefixe}{ref}", nom, corps, groupe, mat, "Electronique", note)


def broches(carte, vers_xy, z_dos, sens, longueur):
    """Broches soudées des composants traversants, en un seul solide composé."""
    pts = [vers_xy(*q) for c in CARTES[carte]["composants"].values() for q in c["pth"]]
    return cq.Compound.makeCompound([
        cq.Solid.makeCylinder(0.8, longueur, cq.Vector(x, y, z_dos), cq.Vector(0, 0, sens)) for x, y in pts])


def xy_tbt(X, Y):
    return fond(PCB_TBT[0], X, Y)


def xy_hv(X, Y):
    return fond(PCB_HV[0], X, Y)


composants("tbts", "T.", xy_tbt, ZC, 1, "base")
composants("puissance", "H.", xy_hv, ZC, 1, "base")
BROCHE = 2.5                                   # dépassement au dos, broches recoupées (MSTBA livrées à 2,4 mm)
add("T.BR", "BROCHES_SOUDEES_TBTS", broches("tbts", xy_tbt, ZP, -1, BROCHE), "base", "metal", "Electronique",
    "Dos de la carte, 2,5 mm (à recouper si plus long)")
add("H.BR", "BROCHES_SOUDEES_230V", broches("puissance", xy_hv, ZP, -1, BROCHE), "base", "metal", "Electronique",
    "Dos de la carte, 2,5 mm (à recouper si plus long)")

# Fiches branchées. MSTB 2,5 : 18,3 x 15 mm, dépasse d'environ 10 mm de l'embase (à vérifier sur pièce).
# FMC 1,5 : 29,6 mm depuis le dos de l'embase MCDN, 16 mm de haut.
FICHE_HV, FICHE_TB = 10.0, 16.3
bouts = {"hv_haut": -999.0, "hv_bas": 999.0, "tb": 999.0}
for ref, c in CARTES["puissance"]["composants"].items():
    if not c["emp"].startswith("PhoenixContact_MSTBA"):
        continue
    x0, x1, y0, y1 = c["zone"]
    n_pol = 3 if "1x03" in c["emp"] else 2
    xm, yf = xy_hv((x0 + x1) / 2, y1 - 0.5)
    add(f"H.F{ref}", f"FICHE_MSTB_{n_pol}P", box(5.08 * n_pol, FICHE_HV, 15, xm, yf - FICHE_HV / 2, ZC + 7.5),
        "base", "hv", "Electronique", "Phoenix MSTB 2,5/..-ST-5,08, partie hors de l'embase")
    bouts["hv_bas"] = yf - FICHE_HV
for ref, c in CARTES["puissance"]["composants"].items():
    if c["emp"].startswith("PhoenixContact_MSTBVA"):       # J17 à J22 : même fiche, enfoncée vers le fond
        x0, x1, y0, y1 = c["zone"]
        xm, ym = xy_hv((x0 + x1) / 2, (y0 + y1) / 2)
        add(f"H.F{ref}", "FICHE_MSTB_2P", box(10.16, 15, FICHE_HV, xm, ym, ZC + 12 + FICHE_HV / 2), "base", "hv",
            "Electronique", "Phoenix MSTB 2,5/2-ST-5,08, partie hors de l'embase ; fils vers la porte")
        bouts["hv_haut"] = ym + 7.5
for ref, c in CARTES["tbts"]["composants"].items():
    if c["emp"].startswith("PhoenixContact_MCDN"):
        x0, x1, y0, y1 = c["zone"]
        xm, yf = xy_tbt((x0 + x1) / 2, y1 - 0.5)
        add(f"T.F{ref}", "FICHES_FMC_2x8", box(28.6, FICHE_TB, 16, xm, yf - FICHE_TB / 2, ZC + 8), "base", "lv",
            "Electronique", "2 fiches Phoenix FMC 1,5/ 8-ST-3,5, partie hors de l'embase")
        bouts["tb"] = yf - FICHE_TB
for carte, pre, conv in (("tbts", "T.", xy_tbt), ("puissance", "H.", xy_hv)):
    for ref, c in CARTES[carte]["composants"].items():
        if c["emp"].startswith("Molex_Micro-Fit"):
            x0, x1, y0, y1 = c["zone"]
            xm, ym = conv((x0 + x1) / 2, (y0 + y1) / 2)
            add(f"{pre}F{ref}", "FICHE_MICROFIT", box(x1 - x0 - 1, 8, 13, xm, ym, ZC + 16.5), "base", "black",
                "Electronique", "Fiche et départ des fils (hauteur estimée)")

# Commutateurs de forçage E-Switch 200MSP3 : corps 8,13 x 5,08 x 8,64, canon Ø6 jusqu'à 14,2 mm, levier jusqu'à 23,6 mm
LEVIER = 23.6
for ref, c in CARTES["puissance"]["composants"].items():
    if c["emp"].startswith("SW_E-Switch"):
        x0, x1, y0, y1 = c["zone"]
        x, y = xy_hv((x0 + x1) / 2, (y0 + y1) / 2)
        corps = box(5.08, 8.13, 8.64, x, y, ZC + 4.32).union(cyl_z(3, ZC + 8, ZC + 14.2, x, y)).union(
            cyl_z(1.5, ZC + 14, ZC + LEVIER, x, y))
        add(f"H.{ref}", "COMMUTATEUR_FORCAGE", corps, "base", "black", "Electronique",
            "E-Switch 200MSP3T1B1M2QE, Auto/0/1, levier compris (au repos au centre)")

# ---------------------------------------------------------------- câblage 230 V et liaison TBTS
# Relais 7 à 12 : des fiches verticales, les fils montent dans une goulotte isolante en L : collecteur le long de la
# paroi haute, puis descente contre la cloison, et sortie vers les presse-étoupes de devant. Le coin haut droit de
# la carte de puissance est en TBTS (J2) : aucun fil 230 V de ce côté.
FIL = 4.0                                      # diamètre sur isolant, 2,5 mm² souple (3,4 en 1,5 mm²)
GZ0, GZ1, GE = 40.0, 70.0, 1.2                 # goulotte : Z bas, Z haut, paroi
GX = (18.5, 30.0)                              # descente, contre la cloison
GY = (120.0, 131.5)                            # collecteur
GBAS, GDROITE = -104.0, 112.0                  # extrémités
CHEMIN = {}                                    # longueur de chaque fil


def pave(x0, x1, y0, y1, z0, z1):
    return box(x1 - x0, y1 - y0, z1 - z0, (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)


def fil(pts, d=FIL):
    """Fil en ligne brisée : cylindres et sphères aux coins (les rayons de cintrage ne sont pas modélisés)."""
    s = []
    for p, q in zip(pts, pts[1:]):
        v = cq.Vector(*q) - cq.Vector(*p)
        s.append(cq.Solid.makeCylinder(d / 2, v.Length, cq.Vector(*p), v))
    s += [cq.Solid.makeSphere(d / 2, cq.Vector(*p), cq.Vector(0, 0, 1), -90, 90, 360) for p in pts[1:-1]]
    return s, sum((cq.Vector(*q) - cq.Vector(*p)).Length for p, q in zip(pts, pts[1:]))


def grille(n):
    """Positions de n fils dans le passage d'un presse-étoupe."""
    return [((i % 3 - 1) * 4.6, (i // 3 - 0.5) * 4.6) for i in range(n)]        # rang 3 (i = 6 à 8) : terres


goulotte = pave(GX[0], GX[1], GBAS, GY[1], GZ0, GZ1).union(pave(GX[0], GDROITE, GY[0], GY[1], GZ0, GZ1))
goulotte = goulotte.cut(pave(GX[0] + GE, GX[1] - GE, GBAS - 1, GY[1] - GE, GZ0 + GE, GZ1 + 1)).cut(
    pave(GX[0] + GE, GDROITE - GE, GY[0] + GE, GY[1] - GE, GZ0 + GE, GZ1 + 1))
goulotte = goulotte.union(pave(GDROITE - 8, GDROITE, 122, 130, T, GZ0 + GE))          # pied posé sur le fond
fils_hauts = []
for k in range(7, 13):
    c = CARTES["puissance"]["composants"][f"J{10 + k}"]
    for X, Y in sorted(c["pth"]):
        fils_hauts.append((k, *xy_hv(X, Y)))
fils_hauts.sort(key=lambda f: f[1])
for k, x, y in fils_hauts:                     # encoches d'entrée du collecteur
    goulotte = goulotte.cut(pave(x - 2.3, x + 2.3, GY[0] - 1, GY[0] + GE + 1, GZ0 + GE, GZ1 + 1))
VISG = [(y, 55.0) for y in (95, 0, -95)]       # vis M4 en polyamide, goulotte sur cloison
TROUS_CLOISON = None
for y, z in VISG:
    t = cq.Workplane().add(cq.Solid.makeCylinder(2.1, 12, cq.Vector(12, y, z), cq.Vector(1, 0, 0)))
    goulotte = goulotte.cut(t)
    TROUS_CLOISON = t if TROUS_CLOISON is None else TROUS_CLOISON.union(t)
cloison = next(p for p in parts if p["code"] == "I001")
cloison["solid"] = cq.Workplane().add(cloison["solid"]).cut(TROUS_CLOISON).val()
add("G001", "GOULOTTE_230V_RELAIS_7_A_12", goulotte, "base", "barrier", "Isolation",
    "PC V-0 GWFI 850 °C, paroi 1,2 mm, section utile 9 x 27 mm ; 12 fils ; à déposer avant la carte de puissance")
couv = pave(GX[0], GX[1], GBAS, GY[1], GZ1, GZ1 + GE).union(pave(GX[0], GDROITE, GY[0], GY[1], GZ1, GZ1 + GE))
add("G002", "COUVERCLE_GOULOTTE", couv, "base", "barrier", "Isolation", "PC V-0, clipsé ou collé par points")
for i, (y, z) in enumerate(VISG, 1):
    vis = cq.Solid.makeCylinder(2.0, 8, cq.Vector(11.9, y, z), cq.Vector(1, 0, 0))
    ecrou = cq.Solid.makeCylinder(4.0, 3.2, cq.Vector(12.3, y, z), cq.Vector(1, 0, 0))
    add(f"G01{i}", "VIS_ECROU_M4_POLYAMIDE", cq.Workplane().add(vis).union(cq.Workplane().add(ecrou)), "base", "led",
        "Fixation", "Polyamide, jamais de vis métallique à travers la cloison ; tête plate côté goulotte")

ZF = ZC + 12 + FICHE_HV                        # haut des fiches verticales
paquets, n_pe = {}, {70: 0, 120: 0}
for i, (k, x, y) in enumerate(fils_hauts):
    rang, ext = i % 6, i // 6                  # les 6 fils de gauche à l'intérieur du coude, les autres à l'extérieur
    z = GZ0 + GE + 2.4 + rang * 4.4
    xc, yc = (GX[0] + GE + 6.7, GY[0] + GE + 2.4) if ext == 0 else (GX[0] + GE + 2.4, GY[0] + GE + 6.7)
    xg = 70 if k <= 9 else 120
    dx, dz = grille(6)[n_pe[xg]]
    n_pe[xg] += 1
    s, lg = fil([(x, y, ZF), (x, y, z), (x, yc, z), (xc, yc, z), (xc, GBAS - 6, z), (xg + dx, -YI + 6, 90 + dz),
                 (xg + dx, -YI + 0.1, 90 + dz)])
    paquets.setdefault(k, []).extend(s)
    CHEMIN.setdefault(k, []).append(lg)
for k in range(1, 7):                          # relais 1 à 6 et secteur : droit vers les presse-étoupes du fond
    xg, base_i = (45, (k - 1) * 2) if k <= 3 else (95, (k - 4) * 2)
    for j, (X, Y) in enumerate(sorted(CARTES["puissance"]["composants"][f"J{10 + k}"]["pth"])):
        x, _ = xy_hv(X, Y)
        dx, dz = grille(6)[base_i + j]
        s, lg = fil([(x, bouts["hv_bas"], ZC + 7.5), (x, bouts["hv_bas"] - 5, ZC + 7.5), (xg + dx, -YI + 6, 40 + dz),
                     (xg + dx, -YI + 0.1, 40 + dz)])
        paquets.setdefault(k, []).extend(s)
        CHEMIN.setdefault(k, []).append(lg)
for j, (X, Y) in enumerate(sorted(CARTES["puissance"]["composants"]["J1"]["pth"])[:2]):   # L et N ; la terre va à la barrette
    x, _ = xy_hv(X, Y)
    dx, dz = grille(3)[j]
    s, lg = fil([(x, bouts["hv_bas"], ZC + 7.5), (x, bouts["hv_bas"] - 5, ZC + 7.5), (145 + dx, -YI + 6, 40 + dz),
                 (145 + dx, -YI + 0.1, 40 + dz)])
    paquets.setdefault(0, []).extend(s)
    CHEMIN.setdefault(0, []).append(lg)
for k, s in paquets.items():
    nom = "FILS_SECTEUR_L_N" if k == 0 else f"FILS_RELAIS_Q{k}"
    add(f"W{k:02d}", nom, cq.Compound.makeCompound(s), "base", "hv", "Cablage",
        f"Ø {FIL:.0f} mm sur isolant ; {max(CHEMIN[k]):.0f} mm de la fiche à la paroi, sans le mou")
for i, (x, y) in enumerate(((70, -116), (128, -116)), 1):
    add(f"EC0{i}", "EMBASE_COLLIER_19x19", box(19, 19, 5, x, y, T + 2.5), "base", "black", "Fixation",
        "Embase adhésive et collier ; retient les fils 230 V du bas si une fiche se débranche")

# Barrette de terre : continuité des câbles traversants (12 relais, secteur, cosse H1 de la carte). Posée au-dessus du
# bord droit de la carte de puissance, vis vers la porte, sur deux supports isolants vissés aux colonnes de la coque.
PE_X, PE_Y, PE_Z = 158.0, (-68.0, 73.0), PE_ZC + 6      # Legrand 0 048 35 : 141 x 30 x 16 mm
barrette = pave(PE_X - 15, PE_X + 15, PE_Y[0], PE_Y[1], PE_Z, PE_Z + 16)
add("PE01", "BARRETTE_DE_TERRE_16_DEPARTS", barrette, "base", "pe", "Terre",
    "Legrand 0 048 35 : 16 x 1,5 à 16 mm² + 1 x 6 à 25 mm², isolée IP2X, 141 x 30 x 16 mm")
plat = pave(PE_X - 6, PE_X + 6, PE_COL[0] - 7, PE_COL[1] + 7, PE_ZC + 4, PE_ZC + 6)
for yc in PE_COL:
    plat = plat.cut(cyl_z(2.1, PE_ZC, PE_ZC + 8, PE_X, yc))
add("PE02", "PLAT_SUPPORT_12x2", plat, "base", "metal", "Terre", "Laiton ou acier zingué, 173 mm, 2 trous de 4,2 ; au potentiel de la terre")
for i, yc in enumerate(PE_COL, 3):
    sup = pave(PE_X - 8, XI - 0.3, yc - 8.5, yc + 8.5, PE_ZC, PE_ZC + 4).cut(cyl_z(2.1, PE_ZC - 1, PE_ZC + 5, PE_X, yc))
    for dy in (-6, 6):
        sup = sup.cut(cyl_z(1.7, PE_ZC - 1, PE_ZC + 5, XI - 5, yc + dy))
    add(f"PE0{i}", "SUPPORT_ISOLANT_BARRETTE_PE", sup, "base", "barrier", "Terre",
        "PC V-0, 4 mm, 2 vis M3 dans les inserts de la coque ; vis M4 à tête fraisée par-dessous pour le plat")
departs = [(xg, zg, 6 + i) for xg, zg in ((45, 40), (95, 40), (70, 90), (120, 90)) for i in range(3)]
y_dep = [PE_Y[0] + 14 + i * 7.6 for i in range(16)]      # l'arrivée de 25 mm² est en bas, les départs au-dessus
terres = []
for n, (xg, zg, i) in enumerate(departs):
    dx, dz = grille(9)[i]
    xl, zl, y = 176 + 4.2 * (n % 3), 59 + 4.2 * (n // 3), y_dep[n + 1]
    terres.append((n // 3 + 1, "RELAIS", [(xg + dx, -YI + 0.1, zg + dz), (xg + dx, -YI + 9, zg + dz), (xl, -YI + 15, zl),
                                         (xl, y, zl), (xl, y, PE_Z + 8), (PE_X + 15.1, y, PE_Z + 8)]))
dx, dz = grille(9)[7]
terres.append((5, "SECTEUR", [(145 + dx, -YI + 0.1, 40 + dz), (145 + dx, -YI + 9, 40 + dz), (176, -YI + 15, 75.8),
                              (176, PE_Y[0] + 6, 75.8), (176, PE_Y[0] + 6, PE_Z + 8), (PE_X + 15.1, PE_Y[0] + 6, PE_Z + 8)]))
xh, yh = xy_hv(*CARTES["puissance"]["trous"]["H1"])
terres.append((6, "CARTE_H1", [(xh, yh, ZC + 2.2), (xh, yh - 4, ZC + 8), (176, yh - 4, 60), (176, y_dep[0], 60), (176, y_dep[0], PE_Z + 8),
                               (PE_X + 15.1, y_dep[0], PE_Z + 8)]))
LPE, fpe = {}, {}
for g, nom, pts in terres:
    s, lg = fil(pts)
    fpe.setdefault((g, nom), []).extend(s)
    LPE[(g, nom)] = max(lg, LPE.get((g, nom), 0))
for (g, nom), s in fpe.items():
    add(f"W3{g}", f"TERRES_{nom}_{g}" if nom == "RELAIS" else f"TERRE_{nom}", cq.Compound.makeCompound(s), "base", "pe",
        "Cablage", f"Vert-jaune, {3 if nom == 'RELAIS' else 1} fil(s) ; {LPE[(g, nom)]:.0f} mm sans le mou")

# Liaison TBTS entre les deux cartes (24 V, CAN FD) : seul câble qui franchit la cloison, par-dessus
ZL, YL = 82.0, 107.0
zj, zt = CARTES["puissance"]["composants"]["J2"]["zone"], CARTES["tbts"]["composants"]["J1"]["zone"]
xa, ya = xy_hv((zj[0] + zj[1]) / 2, (zj[2] + zj[3]) / 2)
xb, yb = xy_tbt((zt[0] + zt[1]) / 2, (zt[2] + zt[3]) / 2)
s, LIAISON = fil([(xa, ya, ZC + 23), (xa, ya, ZL), (xa, YL, ZL), (xb, YL, ZL), (xb, yb, ZL), (xb, yb, ZC + 23)], 6.0)
add("W20", "CABLE_LIAISON_TBTS_J2_J1", cq.Compound.makeCompound(s), "base", "lv", "Cablage",
    "4 x 0,5 mm² sous gaine, 300/500 V, Ø 6 mm ; 24 V et CAN FD ; passe au-dessus de la cloison")
cavalier = pave(13.3, 18.3, YL - 7, YL + 7, 73, ZL + 5).union(pave(12.1, 15.5, YL - 7, YL + 7, 62, 73.5)).cut(
    cq.Workplane().add(cq.Solid.makeCylinder(3.1, 12, cq.Vector(10, YL, ZL), cq.Vector(1, 0, 0))))
add("G003", "CAVALIER_CLOISON_PASSE_CABLE", cavalier, "base", "barrier", "Fixation",
    "PC V-0, collé sur la cloison côté TBTS ; maintient la liaison à distance de la goulotte")

# ---------------------------------------------------------------- plaquettes de jonction (prototype imprimé)
# À cheval sur les lignes de coupe X=0 / Y=0 des quadrants imprimés (section.py), 2 trous M3 ;
# les trous correspondants sont à percer dans les morceaux imprimés. Sans objet en injection.
SPLICE = [  # (code, x, y, z, w, h, d, axe des trous)
    ("PLD1", 0, 70, T + 1.5, 18, 34, 3, "z"), ("PLD2", 0, -116, T + 1.5, 18, 34, 3, "z"),        # fond, coupe X=0 (PLD2 écartée du bossage TBTS)
    ("PLD3", -120, 0, T + 1.5, 34, 18, 3, "z"), ("PLD4", 130, 0, T + 1.5, 34, 18, 3, "z"),       # fond, coupe Y=0
    ("PLG1", -XI + 1.5, 0, 60, 3, 34, 18, "x"), ("PLG2", XI - 1.5, 0, 30, 3, 34, 18, "x"),     # côtés, coupe Y=0
    ("PLG3", -5, YI - 1.5, 60, 34, 3, 18, "y"), ("PLG4", -5, -YI + 1.5, 60, 34, 3, 18, "y"),     # haut / bas, coupe X=0
]
for code, x, y, z, w, h, d, ax in SPLICE:
    plate = box(w, h, d, x, y, z)
    for s in (-1, 1):
        if ax == "z":
            hx, hy = (x, y + s * 9) if h > w else (x + s * 9, y)
            plate = plate.cut(cyl_z(1.7, z - 3, z + 3, hx, hy))
        elif ax == "x":
            plate = plate.cut(cq.Workplane().add(cq.Solid.makeCylinder(1.7, 6, cq.Vector(x - 3, y + s * 9, z), cq.Vector(1, 0, 0))))
        else:
            plate = plate.cut(cq.Workplane().add(cq.Solid.makeCylinder(1.7, 6, cq.Vector(x + s * 9, y - 3, z), cq.Vector(0, 1, 0))))
    add(code, "PLAQUETTE_JONCTION_IMPRESSION", plate, "base", "shell", "Fixation",
        "Prototype imprimé uniquement : relie deux quadrants, 2 x M3")

# ---------------------------------------------------------------- presse-étoupes
for i, (x, z) in enumerate(GL_M20, 1):
    add(f"PG20{i}", "PRESSE_ETOUPE_M20", cyl_y(12, -H / 2 - 19, -H / 2, x, z).union(cyl_y(10, -H / 2, -YI, x, z)),
        "base", "black", "Presse-etoupe", "Corps Ø24, filetage M20x1,5")
    add(f"EC20{i}", "ECROU_M20", cyl_y(13.9, -YI, -YI + 5, x, z).cut(cyl_y(10, -YI - 1, -YI + 6, x, z)),
        "base", "black", "Presse-etoupe", "Intérieur, clé de 24 (Ø 27,7 sur angles)")
SECTEUR_M25 = (145, 40)
for i, (x, z) in enumerate(GL_M25, 1):
    # Relais : OBO V-TEC TB25 (divisible, joint à 3 trous), cote E1 = 39 et L max = 41 ; secteur : M25 courant, un câble
    r_, l_, nom, note = ((15, 21, "PRESSE_ETOUPE_M25", "Corps Ø30, filetage M25x1,5 ; câble secteur seul") if (x, z) == SECTEUR_M25 else
                         (19.5, 41, "PRESSE_ETOUPE_M25_3_CABLES", "OBO V-TEC TB25 3x9 (2024928), ou 3x7 (2024927) selon le câble"))
    add(f"PG25{i}", nom, cyl_y(r_, -H / 2 - l_, -H / 2, x, z).union(cyl_y(12.5, -H / 2, -YI, x, z)),
        "base", "black", "Presse-etoupe", note)
    add(f"EC25{i}", "ECROU_M25", cyl_y(17.3, -YI, -YI + 5, x, z).cut(cyl_y(12.5, -YI - 1, -YI + 6, x, z)),
        "base", "black", "Presse-etoupe", "Intérieur, Ø 34,6 sur angles")

# ================================================================ PANNEAU INTÉRIEUR (pivote)
ZPAN0, ZPAN1 = 120.0, 123.0
DISP = (-45.0, 35.0)                           # centre de l'écran
BTN = [(-105, -62), (-65, -62), (-25, -62), (15, -62)]
ENC = (110.0, -50.0)
LEDS = [(75, 80), (75, 60), (75, 40), (75, 20)]

panel = rbox(356, 252, 3, 6, 0, 0, (ZPAN0 + ZPAN1) / 2)
panel = panel.cut(box(158, 90, 10, DISP[0], DISP[1], 121.5))
for (x, y) in BTN:
    panel = panel.cut(box(15, 15, 10, x, y, 121.5))
panel = panel.cut(cyl_z(5, 110, 130, *ENC))
USBC = (150.0, -100.0)
panel = panel.cut(box(10, 4.5, 10, USBC[0], USBC[1], 121.5))   # découpe USB-C
for (x, y) in LEDS:
    panel = panel.cut(cyl_z(2.75, 110, 130, x, y))
# Deux cartes au dos du panneau :
#  - carte CPU 6 couches 200 x 140 (x -150..50, y -45..95), face avant Z=104,1 ;
#  - carte de façade 2 couches en L (touches, codeur, voyants), face arrière
#    Z=110,6, reliée à la CPU par un connecteur carte-à-carte (6,5 mm entre cartes)
#    dans leur zone de recouvrement (y -45..-30).
# Couple Harwin M50-3101045 / M50-3601042 : 6,18 mm entre cartes au plus court (profils d'accouplement Harwin).
# Entretoise de 6 mm + rondelle M3 de 0,5 mm : 6,5 mm, les corps ne forcent pas.
ZB = 104.1                                     # face avant de la carte CPU
ZF0, ZF1 = 110.6, 112.2                        # carte de façade (dos, face)
CPU_X, CPU_Y = (-150.0, 50.0), (-45.0, 95.0)


def xy_cpu(X, Y):
    """Repère KiCad de la CPU (face F vers le fond du coffret) -> repère du coffret."""
    return CPU_X[1] - X, CPU_Y[1] - Y


CPU_BOSS = [xy_cpu(*CARTES["cpu"]["trous"][h]) for h in ("H2", "H1")]   # haut de la CPU : entretoises vers le panneau
for (x, y) in CPU_BOSS:
    panel = panel.union(cyl_z(3.5, ZB, ZPAN0, x, y).cut(cyl_z(1.9, ZB - 1, ZPAN0 - 2, x, y)))
FAC_BOSS = [(-120, -80), (125, -80), (125, 90), (55, 90)]
for (x, y) in FAC_BOSS:                        # carte de façade : entretoises vers le panneau
    panel = panel.union(cyl_z(3.5, ZF1, ZPAN0, x, y).cut(cyl_z(1.4, ZF1 - 1, ZPAN0 - 1.5, x, y)))
BR_BOSS = [(DISP[0] - 82.5 - 6, DISP[1]), (DISP[0] + 82.5 + 6, DISP[1])]
for (x, y) in BR_BOSS:
    panel = panel.union(cyl_z(3.5, 114.75, ZPAN0, x, y).cut(cyl_z(1.4, 113, ZPAN0 - 1.5, x, y)))
# Charnon du panneau sur l'axe (x=-180, z=121.5), entre les blocs du boîtier
for yc in (-80, 80):
    kn = cyl_y(4, yc - 11.5, yc + 11.5, *PANEL_AX).union(box(4, 23, 3, -179, yc, 121.5))
    panel = panel.union(kn.cut(cyl_y(1.6, yc - 13, yc + 13, *PANEL_AX)))
add("P001", "PANNEAU_INTERIEUR_PC_ABS", panel, "panel", "panel", "Enveloppe",
    "PC/ABS V-0 3 mm ; fenêtre 158x90 ; charnière gauche ; bossages intégrés")
# Plaquettes de jonction du panneau (prototype imprimé) : dos du panneau (Z 117..120), à cheval sur
# les coupes X=0 / Y=0, hors écran, touches, brides, bossages et voyants ; trous à percer dans le panneau
# (vis M3 tête fraisée côté face + écrou), collage conseillé en plus.
for code, x, y, w, h in (("PLP1", 0, -100, 18, 34), ("PLP2", 0, 106, 18, 34),
                         ("PLP3", -155, 0, 34, 18), ("PLP4", 150, 0, 34, 18)):
    plate = box(w, h, 3, x, y, ZPAN0 - 1.5)
    for s in (-1, 1):
        hx, hy = (x, y + s * 9) if h > w else (x + s * 9, y)
        plate = plate.cut(cyl_z(1.7, ZPAN0 - 4, ZPAN0 + 1, hx, hy))
    add(code, "PLAQUETTE_JONCTION_PANNEAU", plate, "panel", "panel", "Fixation",
        "Prototype imprimé uniquement : relie deux quadrants du panneau, 2 x M3")
for yc in (-80, 80):
    add(f"AX{'B' if yc < 0 else 'H'}", "AXE_CHARNIERE_PANNEAU_D3", cyl_y(1.5, yc - 22.5, yc + 22.5, *PANEL_AX),
        "pin", "metal", "Articulation", "Axe inox Ø3 (passe dans le charnon et les blocs)")

add("E004", "MODULE_ECRAN_7P_165x104x5.25", box(165, 104, 5.25, DISP[0], DISP[1], 114.75 + 5.25 / 2),
    "panel", "black", "Electronique", "Newhaven NHD-7.0-800480AF-ASXP-CTP (encombrement)")
add("E005", "ZONE_ACTIVE_154x86", box(154, 86, 0.1, DISP[0], DISP[1], 120.05), "panel", "clear",
    "Electronique", "Dans la fenêtre 158x90 du panneau")
for (x, y), side in zip(BR_BOSS, ("G", "D")):
    xc = x - 0 if side == "G" else x
    add(f"BR{side}", "BRIDE_ECRAN", box(14, 80, 3, xc + (5 if side == "G" else -5), y, 114.75 - 1.5),
        "panel", "metal", "Fixation", "Inox 1,5 mm ou PC ; vis M2,5 dans bossage")

# Carte CPU 6 couches 200 x 140 x 1,6 (composants principaux sur la face arrière)
cw, ch = CPU_X[1] - CPU_X[0], CPU_Y[1] - CPU_Y[0]
add("E006", "PCB_CPU_6C_200x140", box(cw, ch, 1.6, sum(CPU_X) / 2, sum(CPU_Y) / 2, ZB - 0.8), "panel", "pcb",
    "Electronique", "RA8D1 BGA-224 + SDRAM + Flash octale + FRAM + Ethernet + RS-485 + CAN FD ; connecteur d'écran")
composants("cpu", "C.", xy_cpu, ZB - 1.6, -1, "panel")
add("C.BR", "BROCHES_SOUDEES_CPU", broches("cpu", xy_cpu, ZB, 1, 2.0), "panel", "metal", "Electronique",
    "Face avant de la CPU, 2 mm")
# Connecteurs et nappes de l'écran, entre la CPU (face B) et l'écran. Cotes du plan Newhaven NHD-7.0-800480AF : les
# nappes sortent par le bas de l'écran et se replient derrière. La partie qui porte des composants reste à plat.
def nappe(x, larg, z0, rayon, plat, y_fin, z_fin, prise, total, haut=0.3):
    """Bande pliée : demi-tour sous l'écran, partie rigide à plat, descente vers le connecteur. Renvoie (solide, mou)."""
    yb = DISP[1] - 52                                # bord bas de l'écran
    z1, y1, y2 = z0 - 2 * rayon, yb + plat - math.pi * rayon, y_fin - prise
    ext, inn = rayon + haut / 2, rayon - haut / 2
    pli = cq.Workplane("YZ", origin=(x - larg / 2, 0, 0)).center(yb, z0 - rayon).circle(ext).circle(inn).extrude(larg).cut(
        box(larg + 2, 20, 40, x, yb + 10, z0 - rayon))
    a = math.atan2(z1 - z_fin, y2 - y1)
    dy, dz = haut / 2 * math.sin(a), haut / 2 * math.cos(a)
    pente = cq.Workplane("YZ", origin=(x - larg / 2, 0, 0)).polyline(
        [(y1 + dy, z1 + dz), (y2 + dy, z_fin + dz), (y2 - dy, z_fin - dz), (y1 - dy, z1 - dz)]).close().extrude(larg)
    s = pli.union(box(larg, y1 - yb, haut, x, (yb + y1) / 2, z1)).union(pente)
    return s, total - (plat + math.hypot(y2 - y1, z1 - z_fin) + prise)


MOU = {}
for ref, nom, h, larg, z0, ray, plat, prise, total in (
        ("J2", "IMAGE_40", 2.0, 20.5, 118.0, 2.45, 30.46, 4.4, 71.0),
        ("J3", "TACTILE_6", 2.5, 7.0, 118.5, 2.95, 28.34, 5.0, 66.49)):
    c = CARTES["cpu"]["composants"][ref]
    assert c["face"] == "B"
    (xa, ya), (xb, yb) = xy_cpu(c["zone"][0] + 0.9, c["zone"][2] + 1.7), xy_cpu(c["zone"][1] - 0.9, c["zone"][3] - 0.5)
    add(f"C.{ref}", f"CONNECTEUR_NAPPE_{nom}", box(abs(xa - xb), abs(ya - yb), h, (xa + xb) / 2, (ya + yb) / 2, ZB + h / 2),
        "panel", "black", "Electronique", "Hirose FH12, contacts dessous" if ref == "J2" else "TE 84953-6, contacts dessus (hauteur estimée)")
    xn, yn = xy_cpu(*c["pos"])
    s, MOU[ref] = nappe(xn, larg, z0, ray, plat, yn, ZB + h / 2, prise, total)
    s = s.cut(box(abs(xa - xb), abs(ya - yb), h, (xa + xb) / 2, (ya + yb) / 2, ZB + h / 2))
    if ref == "J2":                                  # partie large, à plat : 74,93 mm ; composants côté écran, 1,8 mm en tout
        s = s.union(box(74.93, plat - math.pi * ray, 1.8, DISP[0] - 82.5 + 20.39 + 74.93 / 2,
                        DISP[1] - 52 + (plat - math.pi * ray) / 2, z0 - 2 * ray + 0.75))
    add(f"N.{ref}", f"NAPPE_ECRAN_{nom}", s, "panel", "relay", "Electronique",
        f"Nappe solidaire de l'écran, {total:.1f} mm ; mou {MOU[ref]:.1f} mm")

# Fiches des connecteurs latéraux (côté charnière) : partie hors de l'embase, jusqu'au départ du câble
zr = CARTES["cpu"]["composants"]["J5"]["zone"]
xr, yr = xy_cpu(zr[1] - 0.5, (zr[2] + zr[3]) / 2)
add("C.FJ5", "FICHE_RJ45", box(25, 12, 8, xr - 12.5, yr, ZB - 1.6 - 6.5), "panel", "clear", "Electronique",
    "Fiche RJ45 avec manchon (25 mm estimés) ; câble avec boucle de charnière")
xu, yu = CARTES["cpu"]["composants"]["J6"]["pos"]
xu, yu = xy_cpu(xu + 3.675, yu)                 # bouche de la prise (trait PCB Edge de l'empreinte)
add("C.FJ6", "FICHE_USB_C", box(22, 12.35, 6.5, xu - 11, yu, ZB - 1.6 - 1.65), "panel", "black", "Electronique",
    "Surmoulage maximal 12,35 x 6,5 mm ; câble court vers l'embase COM2")
zh = CARTES["cpu"]["composants"]["J9"]["zone"]
xh, yh = xy_cpu((zh[0] + zh[1]) / 2, (zh[2] + zh[3]) / 2)
add("C.FJ9", "FICHE_MICROFIT_FAISCEAU", box(zh[1] - zh[0] - 1, 8, 13, xh, yh, ZB - 1.6 - 16.5), "panel", "black",
    "Electronique", "Faisceau de charnière : 24 V, CAN FD, 2 x RS-485 isolées, chien de garde, ouverture")
add("COM2", "USB_C_SERVICE_EMBASE_PANNEAU", box(14, 8, 12, USBC[0], USBC[1], ZPAN0 - 6).union(
    box(18, 10, 1.5, USBC[0], USBC[1], ZPAN1 + 0.75)).cut(box(9, 3.5, 30, USBC[0], USBC[1], ZPAN1)),
    "panel", "black", "Electronique",
    "Embase USB-C étanche à visser (capuchon), câble court vers la CPU ; RS-485 et CAN d'extension sur le bornier TBTS")

# Carte de façade 2 couches en L : bande basse (touches, codeur) + colonne droite (voyants)
facade = box(255, 55, 1.6, 2.5, -57.5, (ZF0 + ZF1) / 2).union(box(80, 125, 1.6, 90, 32.5, (ZF0 + ZF1) / 2))
add("E011", "PCB_FACADE_2C_L", facade, "panel", "pcb", "Electronique",
    "Touches, codeur, voyants ; recouvre la CPU sur y -45..-30 (connecteur carte-à-carte)")
add("E012", "CONNECTEUR_CARTE_A_CARTE", box(14, 6, ZF0 - ZB, -40, -37.5, (ZB + ZF0) / 2), "panel", "black",
    "Electronique", "J7 (CPU) / J1 (façade), 2 x 10 contacts 1,27 mm ; Harwin M50-3101045 / M50-3601042")
for i, (x, y) in enumerate([xy_cpu(*CARTES["cpu"]["trous"][h]) for h in ("H5", "H3")], 1):
    add(f"E013{i}", "ENTRETOISE_CPU_FACADE_6.5mm", cyl_z(3, ZB, ZF0, x, y), "panel", "metal", "Fixation",
        "Tient le bas de la CPU sous la carte de façade")
for i, (x, y) in enumerate(BTN, 1):
    add(f"B{i:02d}", "TOUCHE_CAPUCHON_13x13", box(13, 13, 15, x, y, 120.5), "panel", "black", "Interface",
        "Tact switch sur la carte de façade + capuchon (dépasse de 5 mm)")
add("EN01", "CODEUR_CORPS", box(12, 12, 7, ENC[0], ENC[1], ZF1 + 3.5), "panel", "black", "Interface",
    "Codeur à poussoir sur la carte de façade, canon M9 traversant le panneau")
add("EN02", "CODEUR_CANON_M9", cyl_z(4.5, ZF1 + 7, 124, *ENC), "panel", "metal", "Interface", "")
add("EN03", "BOUTON_CODEUR_D26_H20", cyl_z(13, 124, 144, *ENC), "panel", "black", "Interface",
    "Jeu à la vitre fermée : 9 mm")
for i, (x, y) in enumerate(LEDS, 1):
    add(f"L{i:02d}", "GUIDE_LUMIERE_D5", cyl_z(2.5, ZF1, 124, x, y), "panel", "led", "Interface",
        ["Marche vert", "Alarme rouge", "Bus jaune", "Défaut rouge clignotant"][i - 1])

# ================================================================ PORTE (pivote)
door = rbox(W, H, Z_DOOR1 - Z_DOOR0, 12, z=(Z_DOOR0 + Z_DOOR1) / 2)
door = door.cut(rbox(W - 2 * T, H - 2 * T, 17, 9, z=140 + 17 / 2))          # creux Z 140..157
door = door.cut(rbox(364, 264, 4.02, 4, z=Z_DOOR0 + 2))                      # ouverture du rebord
door = door.cut(rbox(340, 240, 6, 6, z=158.5))                               # fenêtre de la face
# Nervure de compression : 1,5 x 1,5 mm sur l'axe du joint (x = ±186)
door = door.union(ring(373.5, 273.5, 370.5, 270.5, 1.5, 9.5, 8, 136.25))
for yc in (-90, 90):                                                         # charnons de porte
    door = door.union(box(8, 22, 9, -194, yc, 141.5).cut(cyl_y(1.6, yc - 12, yc + 12, *DOOR_AX)))
for yc in (-90, 90):                                                         # pattes de fermeture
    door = door.union(box(8, 16, 4, 194, yc, 139).cut(cyl_z(1.7, 136, 142, 194, yc)))
# Bossages de vissage des réglettes de vitre (face intérieure de la façade, hors de la vitre).
# Ø10 noyés de 0,5 mm dans la paroi (y = ±132,5 / x = ±182,5 ; un contact tangent rend le solide
# invalide), 3,5 mm de la vitre ; aucun bossage sur les coupes X=0 / Y=0 du prototype imprimé.
# Logement d'insert M3 court : perçage Ø4,0 (à valider avec ESSAIS_INSERTS_M3), profondeur 5 mm
# (4 mm de bossage + 1 mm dans la façade, peau restante 2 mm).
GLASS_PTS = [(-130, 132.5), (-40, 132.5), (40, 132.5), (130, 132.5),
             (-130, -132.5), (-40, -132.5), (40, -132.5), (130, -132.5),
             (-182.5, -60), (-182.5, 60), (182.5, -60), (182.5, 60)]
for (x, y) in GLASS_PTS:
    door = door.union(cyl_z(5, 153, 157, x, y)).cut(cyl_z(2, 153 - 0.1, 158, x, y))
add("D001", "PORTE_CADRE_PC_ABS", door, "door", "black", "Enveloppe",
    "Cadre 3 mm ; fenêtre 340x240 ; nervure de compression ; charnons, pattes et 12 bossages Ø10 pour inserts M3")
add("D002", "VITRE_PC_348x248x3", box(348, 248, 3, 0, 0, 154.5), "door", "clear", "Enveloppe",
    "PC compact anti-UV ; plaquée contre la façade par 4 réglettes vissées, sur joint plat")
add("J002", "JOINT_PLAT_VITRE_EPDM", ring(348, 248, 338, 238, 1, 5, 4, 156.5), "door", "seal", "Etancheite",
    "Bande EPDM cellulaire 5 mm x 1 mm (avant compression) entre façade et vitre")
# Réglettes en plat d'aluminium 16 x 3 (achetées, coupées, percées : pas d'impression, pas de jonction) ;
# recouvrement de la vitre 4 mm, trous à 1,85 mm du bord
RAILS = [("RV01", "HAUT", box(352, 16, 3, 0, 128, 151.5)), ("RV02", "BAS", box(352, 16, 3, 0, -128, 151.5)),
         ("RV03", "GAUCHE", box(16, 220, 3, -178, 0, 151.5)), ("RV04", "DROITE", box(16, 220, 3, 178, 0, 151.5))]
for code, nm, rail in RAILS:
    for (x, y) in GLASS_PTS:
        rail = rail.cut(cyl_z(1.65, 149, 154, x, y))
    add(code, f"REGLETTE_VITRE_{nm}", rail, "door", "metal", "Fixation",
        "Plat aluminium 16 x 3 mm coupé et percé (non imprimé) ; plaque la vitre ; trous M3 Ø3,3")
for i, (x, y) in enumerate(GLASS_PTS, 1):
    add(f"IV{i:02d}", "INSERT_LAITON_M3", cyl_z(2, 153, 157 - 0.01, x, y).cut(cyl_z(1.25, 152, 158, x, y)),
        "door", "metal", "Quincaillerie",
        "Insert à chaud M3 court (L <= 4 mm, Ø ext. 4,5 à 5) ; perçage Ø4,0 à valider par l'éprouvette")
    add(f"SV{i:02d}", "VIS_M3_TETE_CYL", cyl_z(1.25, 150, 156.9, x, y).union(cyl_z(2.7, 148.4, 150, x, y)),
        "door", "metal", "Quincaillerie", "Vis inox M3 x 8 (modèle simplifié)")
for yc in (-90, 90):
    add(f"AXP{'B' if yc < 0 else 'H'}", "AXE_CHARNIERE_PORTE_D3", cyl_y(1.5, yc - 22.5, yc + 22.5, *DOOR_AX),
        "pin", "metal", "Articulation", "Axe inox Ø3")
for yc in (-90, 90):
    add(f"VQ{'B' if yc < 0 else 'H'}", "VIS_QUART_DE_TOUR", cyl_z(3.5, 141, 146, 194, yc).union(cyl_z(1.5, 124, 141, 194, yc)),
        "door", "black", "Fermeture", "Vis imperdable M3 / quart de tour")

# ================================================================ CONTRÔLES
def vol(s):
    try:
        return s.Volume()
    except Exception:
        return 0.0


def bb_overlap(a, b, m=0.0):
    A, B = a.BoundingBox(), b.BoundingBox()
    return (A.xmin < B.xmax - m and B.xmin < A.xmax - m and A.ymin < B.ymax - m and B.ymin < A.ymax - m
            and A.zmin < B.zmax - m and B.zmin < A.zmax - m)


def inter(a, b):
    if not bb_overlap(a, b):
        return 0.0
    try:
        return vol(a.intersect(b))
    except Exception:
        return float("nan")


EXPECTED = {("J001", "D001"): "compression du joint par la nervure"}
for i in range(1, len(GLASS_PTS) + 1):
    EXPECTED[(f"IV{i:02d}", f"SV{i:02d}")] = "filetage vis / insert (modèle simplifié)"
report = []
clashes = []
n = len(parts)
for i in range(n):
    for j in range(i + 1, n):
        a, b = parts[i], parts[j]
        if a["family"] == b["family"] == "Cablage" and "W20" not in (a["code"], b["code"]):
            continue                           # fils 230 V entre eux : souples, se rangent au montage
        v = inter(a["solid"], b["solid"])
        if v > 0.5 or v != v:
            key = (a["code"], b["code"])
            if key in EXPECTED or key[::-1] in EXPECTED:
                report.append(f"ATTENDU   {a['code']} x {b['code']} : {v:8.1f} mm3 ({EXPECTED.get(key) or EXPECTED.get(key[::-1])})")
            else:
                clashes.append(f"COLLISION {a['code']} x {b['code']} : {v:8.1f} mm3")

# Débattements : porte (autour de l'axe X=-194, Z=137) et panneau (X=-180, Z=121.5)
static = [p for p in parts if p["group"] in ("base",)]


def sweep(group, axis, angles, against):
    found = []
    ax, az = axis
    movers = [p for p in parts if p["group"] == group]
    for ang in angles:
        for p in movers:
            s = p["solid"].rotate(cq.Vector(ax, 0, az), cq.Vector(ax, 1, az), -ang)
            for q in against:
                v = inter(s, q["solid"])
                if v > 0.5:
                    found.append(f"{group} à {ang:>3}° : {p['code']} touche {q['code']} ({v:.0f} mm3)")
    return found


door_sweep = sweep("door", DOOR_AX, range(15, 121, 15), static)
moving_panel_against = static
panel_sweep = sweep("panel", PANEL_AX, range(15, 91, 15), moving_panel_against)
panel_max = 90
for ang in range(91, 121):
    if sweep("panel", PANEL_AX, [ang], [p for p in static if p["code"] in ("M001", "J001")]):
        break
    panel_max = ang

# Jeux clés (porte fermée)
gaps = {
    "Bouton codeur -> vitre (mm)": 154.5 - 1.5 - 144.0,
    "Bouton codeur -> tête de vis de vitre (mm)": 148.4 - 144.0,
    "CPU (RJ45, 13,5 mm) -> alimentation 230 V (mm)": (ZB - 1.6 - 13.5) - (ZC + 30),
    "CPU (fiche du faisceau) -> composants TBTS (mm)": (ZB - 1.6 - 23) - (ZC + 23),
    "Levier des commutateurs -> dos de la façade (mm)": ZF0 - (ZC + LEVIER),
    "Broches soudées -> fond (mm)": 6 - BROCHE,
    "Fiches TBTS -> paroi basse (mm)": bouts["tb"] + YI,
    "Fiches TBTS -> contre-écrous (mm)": bouts["tb"] + YI - 5,
    "Fiches 230 V du bas -> paroi basse (mm)": bouts["hv_bas"] + YI,
    "Fiches 230 V du bas -> contre-écrous (mm)": bouts["hv_bas"] + YI - 5,
    "Fiches 230 V du haut -> paroi haute (mm)": YI - bouts["hv_haut"],
    "Fiches 230 V du haut -> plaquettes du panneau (mm)": (ZPAN0 - 3) - (ZC + 12 + FICHE_HV),
    "Fiche RJ45 -> paroi gauche (mm)": (xr - 25) + XI,
    "Fiche USB-C -> paroi gauche (mm)": (xu - 22) + XI,
    "Bas des cartes -> paroi basse (mm)": PCB_Y0 - (-YI),
    "Carte TBTS -> cloison (mm)": 15.5 - PCB_TBT[1],
    "Carte 230 V -> cloison (mm)": PCB_HV[0] - 18.5,
    "Compression du joint (%)": 1.5 / 5 * 100,
}

# Distance 230 V / TBTS : fils et fiches 230 V contre toutes les pièces TBTS (porte et panneau fermés)
D_MINI = 8.0                                   # objectif dans l'air ; la règle des circuits est de 6 mm
solide = {p["code"]: p["solid"] for p in parts}
c230 = {c: s for c, s in solide.items() if c[0] == "W" and c != "W20" or c.startswith("H.FJ") and c != "H.FJ2"}
tbts = {c: s for c, s in solide.items() if c.startswith(("T.", "C.")) or c in ("E001", "E006", "E011", "E004", "E012", "W20", "H.FJ2", "COM2")}
for ref, c in CARTES["puissance"]["composants"].items():       # composants TBTS de la carte de puissance
    if not c["hv"]:
        x0, x1, y0, y1 = c["zone"]
        (xp, yp), (xq, yq) = xy_hv(x0, y0), xy_hv(x1, y1)
        h = next((r[1] for r in HAUTEUR if c["emp"].startswith(r[0])), LEVIER if c["emp"].startswith("SW_E") else 2.0)
        tbts[f"H.{ref}"] = box(xq - xp, yp - yq, h, (xp + xq) / 2, (yp + yq) / 2, ZC + h / 2).val()
dist = []
for a, sa in c230.items():
    d, b_ = min((sa.distance(sb), b) for b, sb in tbts.items())
    # segment qui traverse la cloison ? pièces de part et d'autre de x = 15,5..18,5
    ba, bb = sa.BoundingBox(), tbts[b_].BoundingBox()
    dist.append((d, a, b_, "cloison entre les deux" if ba.xmin >= 18.4 and bb.xmax <= 15.6 else "dans l'air"))
dist.sort()
dist_pe = [(min((solide[a].distance(sb), b) for b, sb in autres.items()), a, nom)
           for a in ("PE01", "PE02") for nom, autres in (
               ("TBTS", tbts),
               ("bornes et fiches 230 V", {c: s for c, s in solide.items() if c.startswith("H.") and c not in tbts}))]

# ================================================================ EXPORTS
assy = cq.Assembly(name="COFFRET_380x280x160_V7")
for p in parts:
    assy.add(p["solid"], name=f"{p['code']}_{p['name']}", color=cq.Color(*COL[p["mat"]]))
    cq.exporters.export(cq.Workplane().add(p["solid"]), os.path.join(STEP_DIR, f"{p['code']}_{p['name']}.step"))
assy.export(os.path.join(OUT, "ASSEMBLAGE_V7.step"))

with open(os.path.join(OUT, "NOMENCLATURE_V7.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f, delimiter=";")
    w.writerow(["Repere", "Designation", "Famille", "Groupe", "X_mm", "Y_mm", "Z_mm", "Volume_cm3", "Notes"])
    for p in parts:
        bb = p["solid"].BoundingBox()
        w.writerow([p["code"], p["name"], p["family"], p["group"], round(bb.xlen, 1), round(bb.ylen, 1),
                    round(bb.zlen, 1), round(vol(p["solid"]) / 1000, 1), p["notes"]])

# Vues filaires (SVG) pour le dossier
# Chaque vue : le modèle est tourné pour présenter la face voulue vers +Z,
# puis projeté selon +Z (orientation de lecture habituelle, haut en haut).
O = cq.Vector(0, 0, 0)
closed = cq.Compound.makeCompound([p["solid"] for p in parts])
views = {
    "FACE": closed,
    "DESSOUS": closed.rotate(O, cq.Vector(1, 0, 0), -90),       # face inférieure vers l'observateur
    "PROFIL": closed.rotate(O, cq.Vector(0, 1, 0), -90),        # côté droit (+X) vers l'observateur
}
for nm, shp in views.items():
    cq.exporters.export(cq.Workplane().add(shp), os.path.join(OUT, f"VUE_{nm}.svg"),
                        opt={"projectionDir": (0, 0, 1), "showHidden": False, "width": 900, "height": 700,
                             "marginLeft": 40, "marginTop": 40, "strokeWidth": 0.4, "showAxes": False})
inside = cq.Compound.makeCompound([p["solid"] for p in parts if p["group"] == "base"])
cq.exporters.export(cq.Workplane().add(inside), os.path.join(OUT, "VUE_FACE_SANS_PORTE_NI_PANNEAU.svg"),
                    opt={"projectionDir": (0, 0, 1), "showHidden": False, "width": 900, "height": 700,
                         "marginLeft": 40, "marginTop": 40, "strokeWidth": 0.4, "showAxes": False})

mass_base = vol(parts[0]["solid"]) * PC_ABS_DENSITY
mass_door = vol([p for p in parts if p["code"] == "D001"][0]["solid"]) * PC_ABS_DENSITY
mass_panel = vol([p for p in parts if p["code"] == "P001"][0]["solid"]) * PC_ABS_DENSITY

lines = ["CONTRÔLE AUTOMATIQUE — COFFRET V7", "=" * 40, f"Pièces : {len(parts)}", "",
         "Interférences porte fermée :"]
lines += ["  aucune collision" if not clashes else ""] + [f"  {c}" for c in clashes] + [f"  {r}" for r in report]
lines += ["", "Débattement de la porte (15° à 120°) :"]
lines += ["  libre" if not door_sweep else ""] + [f"  {c}" for c in door_sweep]
lines += ["", f"Débattement du panneau intérieur, porte ouverte (15° à 90°) ; contact au-delà de {panel_max}° -> butée à 90° :"]
lines += ["  libre" if not panel_sweep else ""] + [f"  {c}" for c in panel_sweep]
lines += ["", "Jeux principaux :"] + [f"  {k:<48} {v:6.1f}" for k, v in gaps.items()]
lines += ["", "Nappes de l'écran, mou une fois branchées (mm) :"]
lines += [f"  {ref} {v:6.1f}" for ref, v in MOU.items()]
lines += ["", f"Distance entre le 230 V (fils, fiches) et la TBTS, objectif {D_MINI:.0f} mm :",
          "  " + ("tenu partout" if dist[0][0] >= D_MINI else "NON TENU")]
lines += [f"  {a:<8} -> {b_:<8} {d:6.1f} mm   {c}" for d, a, b_, c in dist]
lines += ["", "Barrette de terre (PE01) et son plat (PE02) :"]
lines += [f"  {a} -> {nom:<24} {d:6.1f} mm   ({b})" for (d, b), a, nom in dist_pe]
lines += [f"  fils utilisés : {len(terres) - 1} départs sur 16, plus l'arrivée (terre du secteur)"]
lines += ["", "Longueur des fils, de la fiche à la paroi du bas (mm, sans le mou) :"]
lines += [f"  {'secteur' if k == 0 else 'Q%d' % k:<8} {max(v):6.0f}" for k, v in sorted(CHEMIN.items())]
lines += [f"  terre {nom.lower()} {g if nom == 'RELAIS' else ''} {v:6.0f}" for (g, nom), v in LPE.items()]
lines += [f"  liaison  {LIAISON:6.0f}   (TBTS, J2 puissance -> J1 entrées)"]
lines += ["", "Masses estimées (PC/ABS 1,18 g/cm3) :",
          f"  coque {mass_base:.0f} g, porte {mass_door:.0f} g, panneau {mass_panel:.0f} g"]
txt = "\n".join(l for l in lines if l is not None)
open(os.path.join(OUT, "CONTROLE_V7.txt"), "w", encoding="utf-8").write(txt + "\n")
print(txt)
