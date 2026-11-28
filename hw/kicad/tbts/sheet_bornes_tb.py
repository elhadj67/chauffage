# Carte TBTS, feuille 7 « Borniers » (hw/COFFRET_SPEC.md §6, zone TBTS au pas de 3,5 mm, débrochables) et faisceau vers la CPU.
#   UI 1 à 16 : IN+ / IN- (IN- sur le bus COM du frontal) ; 24 V capteurs : 4 x +24 V, 4 x 0 V ; DI 1 à 16 + 2 communs +24V_DI ;
#   AO 1 à 4 + 4 x 0 V ; RS-485 n°1 et n°2 : A, B, 0 V isolé, blindage ; extension CAN FD : 24 V, 0 V, CAN_H, CAN_L, blindage ;
#   contact d'ouverture du capot (2 bornes, vers la CPU).
#   J2 : faisceau de charnière vers J9 de la carte CPU (même brochage, cpu/sheet_conn.py).
# Écart avec COFFRET_SPEC §6 : deux groupes RS-485 (la CPU en a deux) au lieu d'un.

HARNESS = {1: "+24V", 2: "+24V", 3: "GND", 4: "GND", 5: "CAN_H", 6: "CAN_L", 7: "RESET_EXT#", 8: "TAMPER_EXT",
           9: "GND", 10: "RS485_1_A", 11: "RS485_1_B", 12: "GND_ISO1", 13: None, 14: "RS485_2_A", 15: "RS485_2_B", 16: "GND_ISO2"}
TB = "Connector_Phoenix_MC:PhoenixContact_MC_1,5_%d-G-3.5_1x%02d_P3.50mm_Horizontal"


def block(ref, x, y, nets, title):
    n = len(nets)
    j = place("Connector_Generic:Conn_01x%02d" % n, x, y, title, ref=ref, fp=TB % (n, n),
              fields={"MPN": "Phoenix MC 1,5/%d-G-3,5 + fiche FK-MC 0,5/%d-ST-2,5" % (n, n)})
    hook(j, x + 5, {str(k + 1): v for k, v in enumerate(nets)}, globs=tuple(v for v in nets if v and v not in ("GND",)))


def build_bornes_tb():
    text("Borniers TBTS (pas de 3,5 mm, débrochables) et faisceau de charnière J2 vers la CPU.", 15, 15, 1.5)
    k = 0
    for g in range(4):                                 # UI : 4 blocs de 8 bornes (4 voies)
        nets = []
        for c in range(4):
            ch = 4 * g + c + 1
            nets += ["UI%d_P" % ch, "COM_A" if ch <= 8 else "COM_B"]
        block("X%d" % (g + 1), 40 + 45 * g, 60, nets, "UI%d-%d" % (4 * g + 1, 4 * g + 4))
    block("X5", 40, 140, ["+24V_AUX1", "+24V_AUX2", "+24V_AUX3", "+24V_AUX4", "GND", "GND", "GND", "GND"], "24V CAPTEURS")
    for g in range(2):
        block("X%d" % (6 + g), 85 + 45 * g, 140, ["DI%d_T" % (8 * g + i + 1) for i in range(8)], "DI%d-%d" % (8 * g + 1, 8 * g + 8))
    block("X8", 175, 140, ["+24V_DI", "+24V_DI"], "COMMUNS DI")
    block("X9", 40, 220, ["AO1", "GND", "AO2", "GND", "AO3", "GND", "AO4", "GND"], "AO1-4")
    block("X10", 85, 220, ["RS485_1_A", "RS485_1_B", "GND_ISO1", "SHIELD"], "RS-485 n1")
    block("X11", 130, 220, ["RS485_2_A", "RS485_2_B", "GND_ISO2", "SHIELD"], "RS-485 n2")
    block("X12", 175, 220, ["+24V_EXT", "GND", "CAN_H", "CAN_L", "SHIELD"], "EXTENSION CAN")
    block("X13", 220, 220, ["TAMPER_EXT", "GND"], "CONTACT CAPOT")
    f = place("Device:Polyfuse", 230, 150, "500mA", fp="Fuse:Fuse_1812_4532Metric", fields={"MPN": "CTP 0,5 A (alimentation des modules d'extension)"})
    label("+24V", f["1"][0], f["1"][1], "up", glob=True); label("+24V_EXT", f["2"][0], f["2"][1], "down", glob=True)
    text("Blindages : vers la masse par 10 nF / 1 Mohm (option : directement à la barrette PE du coffret).", 15, 260, 1.27)
    c = place("Device:C", 250, 275, "10n 2kV", fp="Capacitor_SMD:C_1808_4520Metric"); label("SHIELD", c["1"][0], c["1"][1], "up", glob=True); gnd(c["2"])
    r = place("Device:R", 262, 275, "1M", fp="Resistor_SMD:R_1206_3216Metric"); label("SHIELD", r["1"][0], r["1"][1], "up", glob=True); gnd(r["2"])
    # faisceau vers la CPU
    j = place("Connector_Generic:Conn_02x08_Top_Bottom", 300, 100, "HARNAIS CPU", ref="J2",
              fp="Connector_Molex:Molex_Micro-Fit_3.0_43045-1612_2x08_P3.00mm_Vertical",
              fields={"MPN": "Molex 43045-1612, cable vers J9 de la carte CPU"})
    hook(j, 300, {str(k): v for k, v in HARNESS.items()},
         globs=("+24V", "CAN_H", "CAN_L", "RESET_EXT#", "TAMPER_EXT", "RS485_1_A", "RS485_1_B", "GND_ISO1", "RS485_2_A", "RS485_2_B", "GND_ISO2"))
    for n, (x, y) in (("RESET_EXT#", (340, 150)),):
        tp = place("Connector:TestPoint", x, y, n, ref=next_ref("TP"), fp="TestPoint:TestPoint_Pad_D1.0mm",
                   fields={"Note": "RESET de la CPU (lecture seule, reserve pour les co-processeurs)"})
        label(n, tp["1"][0], tp["1"][1], "down", glob=True)
    return "13 borniers, faisceau J2"
