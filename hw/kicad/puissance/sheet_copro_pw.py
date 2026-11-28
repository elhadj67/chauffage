# Carte de puissance, feuille 2 « Co-processeur » : RA4E2 (co-processeur n°2), alimentation locale, CAN FD.
# Affectation des broches LQFP-64 (ports d'E/S générales, R01DS0438 tableau 1.15) :
#   RLY1..RLY12 (commandes des relais, sorties)  : P100 P101 P102 P103 P104 P105 P106 P107 P111 P112 P113 P304
#   FB1..FB12 (état réel des bobines, entrées)   : P000 P001 P002 P003 P004 P005 P006 P008 P013 P014 P015 P500
#   COP_WDI P400, COP_WDT_SET1 P401, COP_LED P402 ; CAN FD sur P109/P110 ; SWD sur P300/P108.
exec(open(os.path.join(HERE, "..", "copro_ra4e2.py"), encoding="utf-8").read())   # HERE = hw/kicad/cpu

RLY_PINS = ("48", "47", "46", "45", "44", "43", "42", "41", "36", "37", "38", "28")
FB_PINS = ("64", "63", "62", "55", "61", "60", "51", "50", "54", "53", "52", "49")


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
