# Carte TBTS, feuille 7 « Borniers » (hw/COFFRET_SPEC.md §6, zone TBTS au pas de 3,5 mm, débrochables) et faisceau vers la CPU.
#   UI 1 à 16 : IN+ / IN- (IN- sur le bus COM du frontal) ; 24 V capteurs : 4 x +24 V, 4 x 0 V ; DI 1 à 16 + 2 communs +24V_DI ;
#   AO 1 à 4 + 4 x 0 V ; RS-485 n°1 et n°2 : A, B, 0 V isolé, blindage ; extension CAN FD : 24 V, 0 V, CAN_H, CAN_L, blindage ;
#   contact d'ouverture du capot (2 bornes, vers la CPU).
#   J2 : faisceau de charnière vers J9 de la carte CPU (même brochage, cpu/sheet_conn.py).
# Écart avec COFFRET_SPEC §6 : deux groupes RS-485 (la CPU en a deux) au lieu d'un.

HARNESS = {1: "+24V", 2: "+24V", 3: "GND", 4: "GND", 5: "CAN_H", 6: "CAN_L", 7: "RESET_EXT#", 8: "TAMPER_EXT",
           9: "GND", 10: "RS485_1_A", 11: "RS485_1_B", 12: "GND_ISO1", 13: None, 14: "RS485_2_A", 15: "RS485_2_B", 16: "GND_ISO2"}
TB = "ECU_CPU:PhoenixContact_MCDN_1,5_8-G1-3.5_2x08_P3.50mm_Horizontal"
# 6 embases à 2 étages (bornes 1 à 8 : étage du bas, 9 à 16 : étage du haut), une fiche de 8 bornes par étage
BORNES = {
    "X1": ("UI1-4 / 24V CAPTEURS", ["UI1_P", "COM_A", "UI2_P", "COM_A", "UI3_P", "COM_A", "UI4_P", "COM_A"],
           ["+24V_AUX1", "+24V_AUX2", "+24V_AUX3", "+24V_AUX4", "GND", "GND", "GND", "GND"]),
    "X2": ("UI5-8 / AO1-4", ["UI5_P", "COM_A", "UI6_P", "COM_A", "UI7_P", "COM_A", "UI8_P", "COM_A"],
           ["AO1", "GND", "AO2", "GND", "AO3", "GND", "AO4", "GND"]),
    "X3": ("UI9-12 / CAPOT, RS-485 n1", ["UI9_P", "COM_B", "UI10_P", "COM_B", "UI11_P", "COM_B", "UI12_P", "COM_B"],
           ["TAMPER_EXT", "GND", None, None, "RS485_1_A", "RS485_1_B", "GND_ISO1", "SHIELD"]),
    "X4": ("UI13-16 / RS-485 n2", ["UI13_P", "COM_B", "UI14_P", "COM_B", "UI15_P", "COM_B", "UI16_P", "COM_B"],
           ["RS485_2_A", "RS485_2_B", "GND_ISO2", "SHIELD", None, None, None, None]),
    "X5": ("DI1-8 / EXT. CAN, 24V DI", ["DI%d_T" % k for k in range(1, 9)],
           ["+24V_EXT", "GND", "CAN_H", "CAN_L", "SHIELD", None, "+24V_DI", "+24V_DI"]),
    "X6": ("DI9-16 / RESERVE", ["DI%d_T" % k for k in range(9, 17)], [None] * 8),
}


def build_bornes_tb():
    text("Borniers TBTS à 2 étages (pas de 3,5 mm, débrochables, fiches à ressort) et faisceau de charnière J2 vers la CPU.", 15, 15, 1.5)
    for k, (ref, (titre, bas, haut)) in enumerate(BORNES.items()):
        nets = bas + haut
        x, y = 50 + 80 * (k % 3), 60 + 70 * (k // 3)
        j = place("Connector_Generic:Conn_02x08_Top_Bottom", x, y, titre, ref=ref, fp=TB,
                  fields={"MPN": "Phoenix MCDN 1,5/ 8-G1-3,5 P26THR (1953774) + 2 fiches FMC 1,5/ 8-ST-3,5"})
        hook(j, x, {str(i + 1): v for i, v in enumerate(nets)}, globs=tuple({v for v in nets if v and v != "GND"}))
    f = place("Device:Polyfuse", 230, 200, "500mA", fp="Fuse:Fuse_1812_4532Metric", fields={"MPN": "CTP 0,5 A (alimentation des modules d'extension)"})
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
    return "6 borniers a 2 etages, faisceau J2"
