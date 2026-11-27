"""
HISTORIQUE - NE PLUS RELANCER : build_v7.py est désormais modifié directement (corrections du
28/10/2026 : bossages de vitre, réglettes aluminium, jonctions du panneau). Relancer ce script
écraserait ces corrections.

make_v7.py - Fabrique hw/cao/build_v7.py à partir de build_v4.py en y intégrant les
apports du V6 (dossier externe) sans ses conflits :
  - vitre retenue de l'intérieur (4 réglettes vissées sur 10 bossages + inserts M3,
    joint plat de vitre) au lieu du collage ;
  - 8 plaquettes de jonction pour le prototype imprimé, à cheval sur les lignes de
    coupe X=0 / Y=0 (hors cartes, bossages et cloison) ;
  - co-processeurs U001 / U002 placés hors de l'alimentation ;
  - prise USB-C de service sur le panneau (COM2) ; RJ45 (COM1) au dos de la CPU ;
    RS-485 et CAN d'extension (ex-COM3 / COM4) sur le bornier TBTS fixe ;
  - bornier TBTS 79 bornes deux étages (TL079A/B) ; suppression des TL01..TL05 du V6 ;
  - contre-écrous nommés ECROU_M20 / ECROU_M25 (scripts de contrôle).
Usage : python make_v7.py   (écrit ../build_v7.py)
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "..", "build_v4.py"), encoding="utf-8").read()


def rep(a, b, n=1):
    global src
    assert src.count(a) == n, (a[:70], src.count(a))
    src = src.replace(a, b)


rep('build_v4.py - Coffret ECU Chaufferie, révision V4 (avant-projet, non industrialisé).',
    'build_v7.py - Coffret ECU Chaufferie, révision V7 (avant-projet, non industrialisé).\n\n'
    'V7 = V4 (géométrie contrôlée, choix électroniques) + apports du V6 externe : vitre\n'
    'retenue par réglettes vissées sur inserts M3, joint de vitre, plaquettes de jonction\n'
    'pour le prototype imprimé, co-processeurs, prise USB-C de service, bornier TBTS 79\n'
    'bornes ; conflits du V6 corrigés (connecteurs dans la CPU, charnières sur le joint).')
rep('Usage : python build_v4.py   (CadQuery 2.x) -> dossier V4/ à côté du script.',
    'Usage : python build_v7.py   (CadQuery 2.x) -> dossier V7/ à côté du script.')
rep('OUT = os.path.join(HERE, "V4")', 'OUT = os.path.join(HERE, "V7")')

# Bornier TBTS : nom du V6 (79 bornes, deux étages)
rep('add("TL01", "BORNIER_TBT_40x3.5_ETAGE1"', 'add("TL079A", "BORNIER_TBTS_79P_ETAGE1"')
rep('add("TL02", "BORNIER_TBT_40x3.5_ETAGE2"', 'add("TL079B", "BORNIER_TBTS_79P_ETAGE2"')
# Contre-écrous : nom attendu par gland_check.py
rep('"CONTRE_ECROU_M20"', '"ECROU_M20"')
rep('"CONTRE_ECROU_M25"', '"ECROU_M25"')

# Co-processeurs, après le bornier TBTS
rep('# ---------------------------------------------------------------- presse-étoupes',
    '''add("U001", "COPROCESSEUR_TBTS_CANFD", box(12, 12, 2, -122, 64, ZC + 1), "base", "black", "Electronique",
    "RA4E2 ou STM32G0B1 : modules logiques @1 UI-8, @2 UI-8, @3 DI-16")
add("U002", "COPROCESSEUR_PUISSANCE_CANFD", box(12, 12, 2, 163, -60, ZC + 1), "base", "black", "Electronique",
    "RA4E2 ou STM32G0B1 : @4 DO-8R, @5 DO-4R, @6 AO-4 ; hors de l'alimentation (conflit V6)")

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

# ---------------------------------------------------------------- presse-étoupes''')

# USB-C de service : prise à visser sur le panneau, reliée à la CPU par un câble court
rep('panel = panel.cut(cyl_z(5, 110, 130, *ENC))',
    'panel = panel.cut(cyl_z(5, 110, 130, *ENC))\nUSBC = (150.0, -100.0)\npanel = panel.cut(box(10, 4.5, 10, USBC[0], USBC[1], 121.5))   # découpe USB-C')
rep('add("E010", "CONNECTEUR_FAISCEAU_16P"',
    '''add("COM2", "USB_C_SERVICE_EMBASE_PANNEAU", box(14, 8, 12, USBC[0], USBC[1], ZPAN0 - 6).union(
    box(18, 10, 1.5, USBC[0], USBC[1], ZPAN1 + 0.75)).cut(box(9, 3.5, 30, USBC[0], USBC[1], ZPAN1)),
    "panel", "black", "Electronique",
    "Embase USB-C étanche à visser (capuchon), câble court vers la CPU ; RS-485 et CAN d'extension sur le bornier TBTS")
add("E010", "CONNECTEUR_FAISCEAU_16P"''')
rep('add("E009", "RJ45_ETHERNET"', 'add("COM1", "RJ45_ETHERNET"')

# Porte : vitre retenue de l'intérieur par 4 réglettes vissées, joint de vitre
rep('''add("D001", "PORTE_CADRE_PC_ABS", door, "door", "black", "Enveloppe",
    "Cadre 3 mm ; fenêtre 340x240 ; nervure de compression ; charnons et pattes intégrés")
add("D002", "VITRE_PC_348x248x3", box(348, 248, 3, 0, 0, 155.5), "door", "clear", "Enveloppe",
    "PC compact anti-UV ; collée (joint silicone ou adhésif VHB) sur la face intérieure, recouvrement 4 mm")''',
'''# Bossages de vissage des réglettes de vitre (face intérieure de la façade, hors de la vitre),
# logement d'insert M3 Ø4 x 4 mm
GLASS_PTS = [(-120, 130), (0, 130), (120, 130), (-120, -130), (0, -130), (120, -130),
             (-180, -60), (-180, 60), (180, -60), (180, 60)]
for (x, y) in GLASS_PTS:
    door = door.union(cyl_z(3.5, 153, 157, x, y)).cut(cyl_z(2, 153 - 0.1, 157 - 0.01, x, y))
add("D001", "PORTE_CADRE_PC_ABS", door, "door", "black", "Enveloppe",
    "Cadre 3 mm ; fenêtre 340x240 ; nervure de compression ; charnons, pattes et 10 bossages M3 intégrés")
add("D002", "VITRE_PC_348x248x3", box(348, 248, 3, 0, 0, 154.5), "door", "clear", "Enveloppe",
    "PC compact anti-UV ; plaquée contre la façade par 4 réglettes vissées, sur joint plat")
add("J002", "JOINT_PLAT_VITRE_EPDM", ring(348, 248, 338, 238, 1, 5, 4, 156.5), "door", "seal", "Etancheite",
    "Bande EPDM cellulaire 5 mm x 1 mm (avant compression) entre façade et vitre")
RAILS = [("RV01", "HAUT", box(352, 16, 3, 0, 126, 151.5)), ("RV02", "BAS", box(352, 16, 3, 0, -126, 151.5)),
         ("RV03", "GAUCHE", box(16, 220, 3, -176, 0, 151.5)), ("RV04", "DROITE", box(16, 220, 3, 176, 0, 151.5))]
for code, nm, rail in RAILS:
    for (x, y) in GLASS_PTS:
        rail = rail.cut(cyl_z(1.65, 149, 154, x, y))
    add(code, f"REGLETTE_VITRE_{nm}", rail, "door", "black", "Fixation", "Plaque la vitre ; trous M3 Ø3,3")
for i, (x, y) in enumerate(GLASS_PTS, 1):
    add(f"IV{i:02d}", "INSERT_LAITON_M3", cyl_z(2, 153, 157 - 0.01, x, y).cut(cyl_z(1.25, 152, 158, x, y)),
        "door", "metal", "Quincaillerie", "Insert à chaud M3 (Ø4 x 4) - référence fournisseur à choisir")
    add(f"SV{i:02d}", "VIS_M3_TETE_CYL", cyl_z(1.25, 150, 156.9, x, y).union(cyl_z(2.7, 148.4, 150, x, y)),
        "door", "metal", "Quincaillerie", "Vis inox M3 x 8 (modèle simplifié)")''')

# Contrôles : contacts voulus supplémentaires, jeux mis à jour
rep('EXPECTED = {("J001", "D001"): "compression du joint par la nervure"}',
    'EXPECTED = {("J001", "D001"): "compression du joint par la nervure"}\n'
    'for i in range(1, 11):\n'
    '    EXPECTED[(f"IV{i:02d}", f"SV{i:02d}")] = "filetage vis / insert (modèle simplifié)"')
rep('"Bouton codeur -> vitre (mm)": 155.5 - 1.5 - 144.0,',
    '"Bouton codeur -> vitre (mm)": 154.5 - 1.5 - 144.0,\n    "Bouton codeur -> tête de vis de vitre (mm)": 148.4 - 144.0,')
src = src.replace("COFFRET_380x280x160_V4", "COFFRET_380x280x160_V7")
src = src.replace("ASSEMBLAGE_V4.step", "ASSEMBLAGE_V7.step").replace("NOMENCLATURE_V4.csv", "NOMENCLATURE_V7.csv")
src = src.replace("CONTRÔLE AUTOMATIQUE — COFFRET V4", "CONTRÔLE AUTOMATIQUE — COFFRET V7")
src = src.replace("CONTROLE_V4.txt", "CONTROLE_V7.txt")
open(os.path.join(HERE, "..", "build_v7.py"), "w", encoding="utf-8", newline="\n").write(src)
print("build_v7.py écrit")
