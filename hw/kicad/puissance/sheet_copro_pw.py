# Carte de puissance, feuille 2 « Co-processeur » : RA4E2 (co-processeur n°2), alimentation locale, CAN FD.
# Affectation des broches LQFP-64 (ports d'E/S générales, R01DS0438 tableau 1.15) :
# RLY1-7 sortent à gauche vers U6, RLY8-12 à droite vers U7, FB en haut (toutes sur des broches analogiques) : ordre choisi
# pour que les liaisons ne se croisent pas sur le circuit imprimé.
# RLY1..RLY12 = commandes des relais (sorties) ; FB1..FB12 = état réel des bobines (entrées).
#   COP_WDI P400, COP_WDT_SET1 P401, COP_LED P402 ; CAN FD sur P109/P110 ; SWD sur P300/P108.
exec(open(os.path.join(HERE, "..", "copro_ra4e2.py"), encoding="utf-8").read())   # HERE = hw/kicad/cpu

RLY_PINS = ("22", "21", "16", "15", "14", "13", "12", "45", "44", "43", "42", "41")
FB_PINS = ("62", "63", "64", "49", "50", "51", "61", "60", "55", "54", "53", "52")


def build_copro_pw():
    text("Co-processeur n°2 (RA4E2) : commande les 12 relais, lit l'état réel de chaque bobine (forçage détecté), applique les replis "
         "si la CPU se tait ; s'il s'arrête lui-même, ses sorties passent en haute impédance et les rappels font retomber les relais.",
         15, 15, 1.5)
    assign = {p: "RLY%d" % (k + 1) for k, p in enumerate(RLY_PINS)}
    assign.update({p: "FB%d" % (k + 1) for k, p in enumerate(FB_PINS)})
    assign.update({"1": "COP_WDI", "2": "COP_WDT_SET1", "3": "COP_LED"})
    copro(assign, 60, 30)
    local_supply(20, 230, flag24=False)
    return "RA4E2, TPS3431, TCAN1044AV, alimentation locale"
