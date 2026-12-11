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
     un connecteur carte-à-carte de 5 mm ;
  5. presse-étoupes : perçages 20,5 / 25,5 mm, contre-écrous à l'intérieur ;
  6. empilement panneau > écran > brides > entretoises > carte CPU sans
     interférence ;
  7. borniers aux longueurs réelles (230 V : 27 x 5,08 mm ; TBTS : 2 étages
     de 40 x 3,5 mm) ;
  8. chemins relatifs, contrôle automatique des interférences porte fermée et
     des débattements de la porte et du panneau.

Repère (mm) : X largeur (-190..190), Y hauteur (-140..140), Z profondeur depuis
le dos (0) vers la face (160).

Usage : python build_v7.py   (CadQuery 2.x) -> dossier V7/ à côté du script.
"""
import csv
import math
import os

import cadquery as cq

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "V7")
STEP_DIR = os.path.join(OUT, "PIECES_STEP")
os.makedirs(STEP_DIR, exist_ok=True)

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
    "relay": (0.12, 0.31, 0.60), "barrier": (0.90, 0.84, 0.61), "led": (0.9, 0.9, 0.9),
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
        base = base.union(box(6, 2, 97, sx * (XI - 3), y, 3 + 97 / 2))
for y in (-40, 40):
    base = base.union(box(XI + 12.5 - 1, 2, 4, (-XI + 1 + 12.5) / 2, y, T + 2))     # x -186..12.5
    base = base.union(box(XI - 21.5 - 1, 2, 4, (21.5 + XI - 1) / 2, y, T + 2))     # x 21.5..186

# Bossages d'inserts M3 (Ø 8, hauteur 6 mm) sous les deux cartes du fond
PCB_Y0, PCB_Y1 = -98.0, 117.0
PCB_TBT = (-178.0, 7.0)
PCB_HV = (27.0, 172.0)
BOSS = []
for (x0, x1) in (PCB_TBT, PCB_HV):
    for x in (x0 + 6, x1 - 6):
        for y in (PCB_Y0 + 6, PCB_Y1 - 6):
            BOSS.append((x, y))
    BOSS.append(((x0 + x1) / 2, (PCB_Y0 + PCB_Y1) / 2))
for (x, y) in BOSS:
    base = base.union(cyl_z(4, T, T + 6, x, y).cut(cyl_z(1.9, T, T + 7, x, y)))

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
add("E003", "ALIM_IRM60_87x52x30", box(87, 52, 30, 110, 82, ZC + 15), "base", "black", "Electronique",
    "MEAN WELL IRM-60-24")
k = 0
for row_y in (-40, -5):
    for i in range(6):
        k += 1
        add(f"R{k:02d}", "RELAIS_G2RL_29x12.7x15.7", box(12.7, 29, 15.7, 40 + i * 21, row_y, ZC + 7.85),
            "base", "relay", "Electronique", "Omron G2RL-1A-E (encombrement)")
for i in range(12):
    add(f"S{i+1:02d}", "COMMUTATEUR_FORCAGE", box(6, 10, 7, 36 + i * 10.6, 30, ZC + 3.5), "base", "black",
        "Electronique", "Auto/0/1")
add("TH01", "BORNIER_230V_27x5.08", box(137.2, 13, 25, 99.5, -86, ZC + 12.5), "base", "hv", "Electronique",
    "27 pôles 5,08 mm, fiche comprise")
add("TL079A", "BORNIER_TBTS_79P_ETAGE1", box(140, 10, 19, -90, -88, ZC + 9.5), "base", "lv", "Electronique",
    "1er étage, fiche comprise")
add("TL079B", "BORNIER_TBTS_79P_ETAGE2", box(140, 10, 27, -90, -78, ZC + 13.5), "base", "lv", "Electronique",
    "2e étage, fiche comprise")

add("U001", "COPROCESSEUR_TBTS_CANFD", box(12, 12, 2, -122, 64, ZC + 1), "base", "black", "Electronique",
    "RA4E2 : modules logiques @1 UI-8, @2 UI-8, @3 DI-16, @6 AO-4")
add("U002", "COPROCESSEUR_PUISSANCE_CANFD", box(12, 12, 2, 163, -60, ZC + 1), "base", "black", "Electronique",
    "RA4E2 : @4 DO-8R, @5 DO-4R ; hors de l'alimentation")

# ---------------------------------------------------------------- plaquettes de jonction (prototype imprimé)
# À cheval sur les lignes de coupe X=0 / Y=0 des quadrants imprimés (section.py), 2 trous M3 ;
# les trous correspondants sont à percer dans les morceaux imprimés. Sans objet en injection.
SPLICE = [  # (code, x, y, z, w, h, d, axe des trous)
    ("PLD1", 0, 70, T + 1.5, 18, 34, 3, "z"), ("PLD2", 0, -70, T + 1.5, 18, 34, 3, "z"),         # fond, coupe X=0
    ("PLD3", -120, 0, T + 1.5, 34, 18, 3, "z"), ("PLD4", 130, 0, T + 1.5, 34, 18, 3, "z"),       # fond, coupe Y=0
    ("PLG1", -XI + 1.5, 0, 60, 3, 34, 18, "x"), ("PLG2", XI - 1.5, 0, 60, 3, 34, 18, "x"),     # côtés, coupe Y=0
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
for i, (x, z) in enumerate(GL_M25, 1):
    add(f"PG25{i}", "PRESSE_ETOUPE_M25", cyl_y(15, -H / 2 - 21, -H / 2, x, z).union(cyl_y(12.5, -H / 2, -YI, x, z)),
        "base", "black", "Presse-etoupe", "Corps Ø30, filetage M25x1,5")
    add(f"EC25{i}", "ECROU_M25", cyl_y(17.3, -YI, -YI + 5, x, z).cut(cyl_y(12.5, -YI - 1, -YI + 6, x, z)),
        "base", "black", "Presse-etoupe", "Intérieur, clé de 30 (Ø 34,6 sur angles)")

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
#  - carte CPU 6 couches 200 x 140 (x -150..50, y -45..95), face avant Z=105,6 ;
#  - carte de façade 2 couches en L (touches, codeur, voyants), face arrière
#    Z=110,6, reliée à la CPU par un connecteur carte-à-carte de 5 mm de haut
#    dans leur zone de recouvrement (y -45..-30).
ZB = 105.6                                     # face avant de la carte CPU
ZF0, ZF1 = 110.6, 112.2                        # carte de façade (dos, face)
CPU_X, CPU_Y = (-150.0, 50.0), (-45.0, 95.0)
CPU_BOSS = [(-144, 89), (44, 89)]              # haut de la CPU : entretoises vers le panneau
for (x, y) in CPU_BOSS:
    panel = panel.union(cyl_z(4, ZB, ZPAN0, x, y).cut(cyl_z(1.9, ZB - 1, ZPAN0 - 2, x, y)))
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
add("E007", "RA8D1_R7FA8D1AHECBD_BGA224", box(13, 13, 1.4, -40, 30, ZB - 1.6 - 0.7), "panel", "black",
    "Electronique", "BGA 13x13 pas 0,8 ; sans MIPI ; écran sur broches LCD groupe _B, SDRAM groupe _A")
add("E008", "SDRAM_TSOP54", box(22, 11, 1.2, -90, 30, ZB - 1.6 - 0.6), "panel", "black", "Electronique",
    "IS42S16160J 256 Mbit x16")
add("COM1", "RJ45_ETHERNET", box(16, 13, 13, 20, 60, ZB - 1.6 - 6.5), "panel", "metal", "Electronique",
    "Face arrière ; câble Ethernet avec boucle de charnière")
add("COM2", "USB_C_SERVICE_EMBASE_PANNEAU", box(14, 8, 12, USBC[0], USBC[1], ZPAN0 - 6).union(
    box(18, 10, 1.5, USBC[0], USBC[1], ZPAN1 + 0.75)).cut(box(9, 3.5, 30, USBC[0], USBC[1], ZPAN1)),
    "panel", "black", "Electronique",
    "Embase USB-C étanche à visser (capuchon), câble court vers la CPU ; RS-485 et CAN d'extension sur le bornier TBTS")
add("E010", "CONNECTEUR_FAISCEAU_16P", box(25, 8, 9, -110, 75, ZB - 1.6 - 4.5), "panel", "black", "Electronique",
    "Faisceau de charnière : 24 V, CAN FD, 2 x RS-485 isolées, chien de garde, ouverture")

# Carte de façade 2 couches en L : bande basse (touches, codeur) + colonne droite (voyants)
facade = box(255, 55, 1.6, 2.5, -57.5, (ZF0 + ZF1) / 2).union(box(80, 125, 1.6, 90, 32.5, (ZF0 + ZF1) / 2))
add("E011", "PCB_FACADE_2C_L", facade, "panel", "pcb", "Electronique",
    "Touches, codeur, voyants ; recouvre la CPU sur y -45..-30 (connecteur carte-à-carte)")
add("E012", "CONNECTEUR_CARTE_A_CARTE_5mm", box(30, 6, ZF0 - ZB, -40, -37.5, (ZB + ZF0) / 2), "panel", "black",
    "Electronique", "2 x 10 contacts, hauteur 5 mm (ex. Samtec, Hirose ; référence à choisir)")
for i, (x, y) in enumerate(((-100, -37.5), (46, -41)), 1):      # trous H5 et H3 de la CPU (circuits du 11/12/2026)
    add(f"E013{i}", "ENTRETOISE_CPU_FACADE_5mm", cyl_z(3, ZB, ZF0, x, y), "panel", "metal", "Fixation",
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
    "Carte CPU (arrière) -> alimentation 230 V (mm)": (ZB - 1.6 - 13) - (ZC + 30),
    "Bas des cartes -> paroi basse (mm)": PCB_Y0 - (-YI),
    "Carte TBTS -> cloison (mm)": 15.5 - PCB_TBT[1],
    "Carte 230 V -> cloison (mm)": PCB_HV[0] - 18.5,
    "Compression du joint (%)": 1.5 / 5 * 100,
}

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
lines += ["", "Masses estimées (PC/ABS 1,18 g/cm3) :",
          f"  coque {mass_base:.0f} g, porte {mass_door:.0f} g, panneau {mass_panel:.0f} g"]
txt = "\n".join(l for l in lines if l is not None)
open(os.path.join(OUT, "CONTROLE_V7.txt"), "w", encoding="utf-8").write(txt + "\n")
print(txt)
