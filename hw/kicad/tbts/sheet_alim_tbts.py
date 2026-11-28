# Carte TBTS, feuille 1 « Alimentation » (hw/COFFRET_SPEC.md §4.2, hw/UI8_SPEC.md §5).
#   +24V reçu de la carte de puissance (J2 de la carte de puissance -> J1 ici) et transmis à la CPU par le faisceau (J2) ;
#   +5V6 : LMR36510 (VOUT = 1 V x (1 + 100k / 21,5k) = 5,65 V) ; AVDD 5,0 V : TPS7A2050 (frontaux, DAC) ;
#   +3V3 : TLV75533 (co-processeur, logique) ; +5V (CAN) : dérivé du +5V6 par TPS7A2050 également -> un seul rail AVDD/+5V :
#   pour simplifier, le CAN est alimenté par +5V = AVDD (5,0 V, 300 mA : CAN ~70 mA + frontaux ~10 mA + DAC).
#   +24V capteurs : 4 bornes, fusible réarmable de 100 mA chacune.


def build_alim_tbts():
    text("Alimentation de la carte TBTS : +24V de la carte de puissance -> 5,65 V (LMR36510) -> AVDD/+5V 5,0 V (TPS7A2050) et "
         "+3V3 (TLV75533). +24V capteurs : 4 sorties protégées à 100 mA.", 15, 15, 1.5)
    # entrée
    j = place("Connector_Generic:Conn_02x02_Top_Bottom", 25, 45, "PUISSANCE", ref="J1",
              fp="Connector_Molex:Molex_Micro-Fit_3.0_43045-0412_2x02_P3.00mm_Vertical", fields={"MPN": "Molex 43045-0412 (depuis J2 de la carte de puissance)"})
    hook(j, 25, {"1": "+24V", "2": "CAN_H", "3": "GND", "4": "CAN_L"}, globs=("+24V", "CAN_H", "CAN_L"))
    tv = place("Device:D_TVS", 45, 55, "SMBJ33CA", fp="Diode_SMD:D_SMB", rot=90)
    label("+24V", tv["1"][0], tv["1"][1], "up", glob=True); gnd(tv["2"])
    c = place("Device:C_Polarized", 55, 55, "47u 50V", fp="Capacitor_SMD:CP_Elec_8x10.5")
    label("+24V", c["1"][0], c["1"][1], "up", glob=True); gnd(c["2"])
    place("power:PWR_FLAG", 65, 45, "PWR_FLAG"); label("+24V", 65, 45, "right", glob=True)
    place("power:GND", 75, 45, "GND"); wire(75, 45, 82.62, 45); place("power:PWR_FLAG", 82.62, 45, "PWR_FLAG")
    # buck 5,65 V
    u = place("Regulator_Switching:LMR36510ADDA", 60, 90, "LMR36510ADDAR", ref=next_ref("U"),
              fp="Package_SO:Texas_HTSOP-8-1EP_3.9x4.9mm_P1.27mm_EP2.95x4.9mm_Mask2.4x3.1mm_ThermalVias", fields={"MPN": "LMR36510ADDAR"})
    hook(u, 60, {"2": "+24V", "3": "+24V", "1": "GND", "9": "GND", "6": "B_VCC", "7": "B_BOOT", "8": "B_SW", "5": "B_FB", "4": None},
         globs=("+24V",))
    for k in range(2):
        c = place("Device:C", 20 + 10 * k, 105, "2.2u 100V", fp="Capacitor_SMD:C_1210_3225Metric")
        label("+24V", c["1"][0], c["1"][1], "up", glob=True); gnd(c["2"])
    capn(40, 105, "1u", "B_VCC", fp="Capacitor_SMD:C_0603_1608Metric")
    c = place("Device:C", 90, 80, "100n", fp=FP_C0402); label("B_BOOT", c["1"][0], c["1"][1], "up"); label("B_SW", c["2"][0], c["2"][1], "down")
    lp = place("Device:L", 105, 90, "22u", fp="Inductor_SMD:L_Bourns_SRN6045TA", fields={"MPN": "Bourns SRN6045TA-220M"})
    label("B_SW", lp["1"][0], lp["1"][1], "up"); label("+5V6", lp["2"][0], lp["2"][1], "down", glob=True)
    for k in range(2):
        c = place("Device:C", 120 + 10 * k, 90, "22u", fp="Capacitor_SMD:C_1206_3216Metric")
        label("+5V6", c["1"][0], c["1"][1], "up", glob=True); gnd(c["2"])
    r = place("Device:R", 145, 85, "100k", fp=FP_R0402); label("+5V6", r["1"][0], r["1"][1], "up", glob=True); label("B_FB", r["2"][0], r["2"][1], "right")
    r = place("Device:R", 145, 100, "21.5k", fp=FP_R0402, fields={"Note": "VOUT = 1 V x (1 + 100k/21,5k) = 5,65 V"})
    label("B_FB", r["1"][0], r["1"][1], "right"); gnd(r["2"])
    place("power:PWR_FLAG", 160, 80, "PWR_FLAG"); label("+5V6", 160, 80, "right", glob=True)
    # LDO 5,0 V et 3,3 V
    l = place("Regulator_Linear:TPS7A20xxxDBV", 60, 140, "TPS7A2050PDBVR", ref=next_ref("U"), fp="Package_TO_SOT_SMD:SOT-23-5",
              fields={"MPN": "TPS7A2050PDBVR (5,0 V, faible bruit)"})
    hook(l, 60, {"1": "+5V6", "3": "+5V6", "2": "GND", "4": None, "5": "+5V"}, globs=("+5V6",))
    c = place("Device:C", 30, 150, "1u", fp="Capacitor_SMD:C_0603_1608Metric"); label("+5V6", c["1"][0], c["1"][1], "up", glob=True); gnd(c["2"])
    cap(90, 150, "4.7u", "+5V", fp="Capacitor_SMD:C_0805_2012Metric")
    tv = place("Device:D_TVS", 100, 150, "SMAJ5.0A", fp="Diode_SMD:D_SMA", rot=90, fields={"MPN": "SMAJ5.0A (maintien d'AVDD contre l'injection des ecretages)"})
    rail(tv["1"], "+5V"); gnd(tv["2"])
    l = place("Regulator_Linear:TLV75533PDBV", 140, 140, "TLV75533PDBVR", ref=next_ref("U"), fp="Package_TO_SOT_SMD:SOT-23-5",
              fields={"MPN": "TLV75533PDBVR"})
    hook(l, 140, {"1": "+5V6", "3": "+5V6", "2": "GND", "4": None, "5": "+3V3"}, globs=("+5V6",))
    c = place("Device:C", 115, 150, "1u", fp="Capacitor_SMD:C_0603_1608Metric"); label("+5V6", c["1"][0], c["1"][1], "up", glob=True); gnd(c["2"])
    cap(170, 150, "1u", "+3V3", fp="Capacitor_SMD:C_0603_1608Metric")
    # +24 V capteurs
    text("+24V capteurs : 4 sorties (bornier), fusible réarmable de 100 mA chacune ; diagnostic par l'ADC du frontal 1 (AIN10).",
         15, 180, 1.27)
    for k in range(1, 5):
        f = place("Device:Polyfuse", 20 + 25 * k, 200, "100mA", fp="Fuse:Fuse_1206_3216Metric", fields={"MPN": "Bourns MF-NSMF010 (60 V)"})
        label("+24V", f["1"][0], f["1"][1], "up", glob=True); label("+24V_AUX%d" % k, f["2"][0], f["2"][1], "down", glob=True)
    f = place("Device:Polyfuse", 145, 200, "200mA", fp="Fuse:Fuse_1206_3216Metric", fields={"MPN": "commun des entrees TOR (contacts secs)"})
    label("+24V", f["1"][0], f["1"][1], "up", glob=True); label("+24V_DI", f["2"][0], f["2"][1], "down", glob=True)
    return "LMR36510, TPS7A2050, TLV75533"
