# Carte TBTS, feuille 5 « Entrées TOR » : 16 entrées 24 V par 8 x ISO1212 (TI SLLSEY7G).
# Par voie : borne DIk -> TVS SMBJ33CA -> R_THR 1 kohm (type 3 : seuil haut 11 V max) -> SENSE ; R_SENSE 562 ohm entre SENSE et IN
# (limitation à 2,25 mA) ; C_IN 10 nF au plus près ; FGND au 0 V terrain (= 0 V de la carte : l'isolement n'est pas exploité,
# le ISO1212 est retenu pour sa limitation de courant précise). SUB1 / SUB2 non connectées (îlot de cuivre flottant de 2 x 2 mm).
# Contacts secs alimentés par +24V_DI (2 bornes communes). Entrées 1 à 4 : comptage S0 (IRQ du co-processeur).


def build_di():
    text("16 entrées TOR 24 V (IEC 61131-2 type 3) : 8 x ISO1212. Contacts secs entre +24V_DI et DIk. Entrées 1 à 4 utilisables en "
         "comptage (impulsions S0).", 15, 15, 1.5)
    for u in range(8):
        x, y = 30 + (u % 4) * 95, 60 + (u // 4) * 120
        iso = place("Isolator:ISO1212", x + 45, y + 20, "ISO1212DBQ", ref=next_ref("U"), fp="Package_SO:SSOP-16_3.9x4.9mm_P0.635mm",
                    fields={"MPN": "ISO1212DBQR"})
        a, b = 2 * u + 1, 2 * u + 2
        hook(iso, x + 45, {"2": "+3V3", "1": "GND", "8": "GND", "3": "+3V3", "4": "DI%d" % a, "5": "DI%d" % b, "6": None, "7": None,
                           "16": "DI%d_S" % a, "15": "DI%d_IN" % a, "14": "GND", "13": None,
                           "11": "DI%d_S" % b, "10": "DI%d_IN" % b, "9": "GND", "12": None},
             globs=("DI%d" % a, "DI%d" % b))
        cap(x + 75, y + 45, "100n", "+3V3", near="VCC1 du ISO1212")
        for j, n in enumerate((a, b)):
            xx = x + 5 + 18 * j
            tv = place("Device:D_TVS", xx, y + 60, "SMBJ33CA", fp="Diode_SMD:D_SMB", rot=90)
            label("DI%d_T" % n, tv["1"][0], tv["1"][1], "up", glob=True); gnd(tv["2"])
            r = place("Device:R", xx, y + 80, "1k", fp="Resistor_SMD:R_1206_3216Metric", fields={"Note": "R_THR (type 3)"})
            label("DI%d_T" % n, r["1"][0], r["1"][1], "up", glob=True); label("DI%d_S" % n, r["2"][0], r["2"][1], "down")
            r = place("Device:R", xx + 8, y + 80, "562", fp="Resistor_SMD:R_0603_1608Metric", fields={"Note": "R_SENSE 1 %"})
            label("DI%d_S" % n, r["1"][0], r["1"][1], "up"); label("DI%d_IN" % n, r["2"][0], r["2"][1], "down")
            c = place("Device:C", xx + 8, y + 100, "10n 100V", fp="Capacitor_SMD:C_0603_1608Metric", fields={"Note": "C_IN au plus pres"})
            label("DI%d_IN" % n, c["1"][0], c["1"][1], "up"); gnd(c["2"])
    return "8 x ISO1212"
