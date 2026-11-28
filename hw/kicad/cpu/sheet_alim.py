# Feuille 1 « Alimentation » de la carte CPU. Ce fichier est inclus par gen_schema_cpu.py
# (exec dans son espace de noms) : il utilise ses fonctions place, label, cap, rail, wire…
#
# Sources :
#   - LMR36510 : TI SNVSBD7B, tableau 5-1 (broches), figure 8-1 et tableau 8-3 (5 V : RFBT 100k,
#     RFBB 24,9k, L 22 uH, COUT 2 x 22 uF, CIN 2,2 uF + CHF 220 nF, CBOOT 100 nF, CVCC 1 uF) ;
#   - TPS62A02 : TI SLUSEG9E, tableau 5-1, §8.2 (R1 = R2 x (VOUT/0,6 V - 1), 1 uH + 22 uF, CIN 4,7 uF) ;
#   - TPS7A20 : TI SBVS338, broches SOT-23-5 (IN 1, GND 2, EN 3, NC 4, OUT 5), 1 uF mini en sortie ;
#   - TPS3808G01 : TI SBVS050, seuil SENSE 0,405 V, RESET à drain ouvert, CT ouvert = 20 ms ;
#   - TPS3431 : TI SNVSB66A, tableaux 5-1 et 8-1 (CWD ouvert + SET1 = 1 : 1,6 s ; tRST 200 ms).


def divider(x, y, src, node, rtop, rbot, cfilt="100n", glob=True, src_glob=False):
    """Pont diviseur vertical src -> node -> GND, condensateur de filtrage sur node (fils dessinés)."""
    rt = place("Device:R", x, y, rtop, fp=FP_R0402)
    if src in ("+3V3", "+5V", "+3.3VA"):
        rail(rt["1"], src)
    else:
        label(src, rt["1"][0], rt["1"][1], "up", glob=src_glob)
    rb = place("Device:R", x, y + 12.7, rbot, fp=FP_R0402)
    gnd(rb["2"])
    wire(rt["2"][0], rt["2"][1], rb["1"][0], rb["1"][1])
    if cfilt:
        c = place("Device:C", x + 10.16, y + 12.7, cfilt, fp=FP_C0402)
        gnd(c["2"])
        wire(rb["1"][0], rb["1"][1], c["1"][0], c["1"][1])
        label(node, c["1"][0], c["1"][1], "up", glob=glob)
    else:
        label(node, rb["1"][0], rb["1"][1], "right", glob=glob)


def pin_net(p, num, net, side="right", glob=False):
    x, y = p[num]
    if net is None:
        noconnect(x, y)
    elif net in ("GND", "+3V3", "+5V", "+3.3VA"):
        rail((x, y), net)
    else:
        label(net, x, y, side, glob=glob)


def build_power():
    text("Alimentation de la carte CPU. Entrée : 24 V DC du faisceau de charnière "
         "(MEAN WELL IRM-60-24 sur la carte de puissance).", 20, 20, 2)

    # --- entrée : fusible réarmable, TVS, diode anti-inversion, réservoir
    y = 60
    text("Entrée 24 V : fusible réarmable, TVS bidirectionnelle 33 V (le LMR36510 tient 65 V), diode anti-inversion, "
         "réservoir pour la sauvegarde FRAM.", 20, y - 15, 1.5)
    f = place("Device:Polyfuse", 35, y, "0.75A", ref="F1", fp="Fuse:Fuse_1812_4532Metric",
              fields={"MPN": "Littelfuse 1812L075/33DR (0,75 A, 33 V)"})
    label("+24V_IN", f["1"][0], f["1"][1], "up", glob=True)
    label("24V_F", f["2"][0], f["2"][1], "down")
    tv = place("Device:D_TVS", 50, y + 8, "SMBJ33CA", fp="Diode_SMD:D_SMB", fields={"MPN": "SMBJ33CA (bidirectionnelle)"}, rot=90)
    label("24V_F", tv["1"][0], tv["1"][1], "up")
    gnd(tv["2"])
    d = place("Device:D_Schottky", 75, y, "SS26", fp="Diode_SMD:D_SMB", fields={"MPN": "SS26 (2 A, 60 V)"}, rot=180)
    label("+24V_P", d["1"][0], d["1"][1], "right", glob=True)   # cathode
    label("24V_F", d["2"][0], d["2"][1], "left")                 # anode
    c = place("Device:C_Polarized", 100, y, "100u 50V", fp="Capacitor_SMD:CP_Elec_8x10.5",
              fields={"MPN": "electrolytique 100 uF 50 V, 105 C, faible ESR"})
    label("+24V_P", c["1"][0], c["1"][1], "up", glob=True)
    gnd(c["2"])
    text("Réservoir : de 17,9 V (seuil PWR_FAIL#) à 7 V sous 2 W, environ 6 ms pour sauver la FRAM.", 115, y, 1.27)
    place("power:PWR_FLAG", 150, y + 15, "PWR_FLAG")
    label("+24V_P", 150, y + 15, "right", glob=True)

    # --- LMR36510 : 24 V -> 5 V, 1 A
    y = 120
    text("U2 LMR36510 : 24 V -> 5 V, 1 A, 400 kHz (TI SNVSBD7B fig. 8-1, tabl. 8-3). EN relié à VIN (autorisé, tabl. 5-1). R 0 ohm entre 5V_U2 et +5V pour la mise en route.",
         20, y - 15, 1.5)
    u = place("Regulator_Switching:LMR36510ADDA", 80, y + 10, "LMR36510ADDAR", ref="U2",
              fp="Package_SO:Texas_HTSOP-8-1EP_3.9x4.9mm_P1.27mm_EP2.95x4.9mm_Mask2.4x3.1mm_ThermalVias",
              fields={"MPN": "LMR36510ADDAR"})
    for num, net, side, gl in (("2", "+24V_P", "left", True), ("3", "+24V_P", "left", True), ("1", "GND", "", False),
                               ("9", "GND", "", False), ("6", "VCC_U2", "left", False), ("7", "BOOT_U2", "right", False),
                               ("8", "SW_5V", "right", False), ("5", "FB_5V", "right", False), ("4", "PG_5V", "left", False)):
        pin_net(u, num, net, side or "right", glob=gl)
    for k, (v, fp, mpn) in enumerate((("2.2u 100V", "Capacitor_SMD:C_1210_3225Metric", "GRM32ER72A225KA35 (X7R 100 V)"),
                                      ("2.2u 100V", "Capacitor_SMD:C_1210_3225Metric", "GRM32ER72A225KA35 (X7R 100 V)"),
                                      ("220n 100V", "Capacitor_SMD:C_0603_1608Metric", "X7R 100 V"))):
        cc = place("Device:C", 20 + 10 * k, y + 35, v, fp=fp,
                   fields={"MPN": mpn, "Placement": "au plus pres de VIN/PGND de U2"})
        label("+24V_P", cc["1"][0], cc["1"][1], "up", glob=True)
        gnd(cc["2"])
    cc = place("Device:C", 55, y + 35, "1u", fp="Capacitor_SMD:C_0603_1608Metric", fields={"Note": "CVCC, 16 V"})
    label("VCC_U2", cc["1"][0], cc["1"][1], "up")
    gnd(cc["2"])
    cb = place("Device:C", 115, y, "100n", fp=FP_C0402, fields={"Note": "CBOOT entre BOOT et SW"})
    label("BOOT_U2", cb["1"][0], cb["1"][1], "up")
    label("SW_5V", cb["2"][0], cb["2"][1], "down")
    lp = place("Device:L", 130, y + 10, "22u", ref="L2", fp="Inductor_SMD:L_Bourns_SRN6045TA",
               fields={"MPN": "Bourns SRN6045TA-220M (Isat >= 1,5 A a verifier)"})
    label("SW_5V", lp["1"][0], lp["1"][1], "up")
    label("5V_U2", lp["2"][0], lp["2"][1], "down")
    for k in range(2):
        cap(145 + 10 * k, y + 10, "22u", "5V_U2", fp="Capacitor_SMD:C_1206_3216Metric", mpn="GRM31CR71A226KE15 (X7R 10 V)")
    rt = place("Device:R", 175, y + 5, "100k", fp=FP_R0402, fields={"Note": "RFBT 1 %"})
    label("5V_U2", rt["1"][0], rt["1"][1], "up")
    label("FB_5V", rt["2"][0], rt["2"][1], "right")
    rb = place("Device:R", 175, y + 20, "24.9k", fp=FP_R0402, fields={"Note": "RFBB 1 % ; VOUT = 1 V x (1 + 100k/24,9k) = 5,02 V"})
    label("FB_5V", rb["1"][0], rb["1"][1], "right")
    gnd(rb["2"])
    cf = place("Device:C", 190, y + 5, "DNP", fp=FP_C0402, dnp=True, fields={"Note": "CFF non monte (RFBT = 100k)"})
    label("5V_U2", cf["1"][0], cf["1"][1], "up")
    label("FB_5V", cf["2"][0], cf["2"][1], "down")
    rp = place("Device:R", 205, y + 5, "100k", fp=FP_R0402, fields={"Note": "rappel de PG_5V"})
    label("5V_U2", rp["1"][0], rp["1"][1], "up")
    r0 = place("Device:R", 240, y + 20, "0", fp="Resistor_SMD:R_1206_3216Metric",
               fields={"Note": "mise en route : a monter apres controle de 5V_U2 (2 A)"})
    label("5V_U2", r0["1"][0], r0["1"][1], "up")
    place("power:+5V", r0["2"][0], r0["2"][1], "+5V", rot=180)
    label("PG_5V", rp["2"][0], rp["2"][1], "down")
    place("power:+5V", 220, y + 5, "+5V")
    wire(220, y + 5, 227.62, y + 5)
    place("power:PWR_FLAG", 227.62, y + 5, "PWR_FLAG")

    # --- TPS62A02 : 5 V -> 3,3 V, 2 A
    y = 195
    text("U3 TPS62A02 : 5 V -> 3,3 V, 2 A (TI SLUSEG9E §8.2). Démarre quand PG_5V est haut. PG non utilisé. R 0 ohm entre 3V3_U3 et +3V3 pour la mise en route.", 20, y - 15, 1.5)
    u = place("Regulator_Switching:TPS62A01DRL", 80, y + 5, "TPS62A02DRLR", ref="U3", fp="Package_TO_SOT_SMD:SOT-563",
              fields={"MPN": "TPS62A02DRLR (2 A, meme brochage que TPS62A01)"})
    for num, net, side in (("3", "+5V", "left"), ("1", "GND", "left"), ("4", "PG_5V", "left"),
                           ("2", "SW_3V3", "right"), ("5", "FB_3V3", "right"), ("6", None, "right")):
        pin_net(u, num, net, side)
    cap(20, y + 15, "4.7u", "+5V", fp="Capacitor_SMD:C_0805_2012Metric", mpn="GRM21BR71A475KA73L", near="VIN de U3")
    cap(30, y + 15, "100n", "+5V", near="VIN de U3")
    lp = place("Device:L", 120, y + 5, "1u", ref="L3", fp="Inductor_SMD:L_Coilcraft_XAL4020-XXX",
               fields={"MPN": "Coilcraft XAL4020-102MEB (1 uH)"})
    label("SW_3V3", lp["1"][0], lp["1"][1], "up")
    label("3V3_U3", lp["2"][0], lp["2"][1], "down")
    for k in range(2):
        cap(135 + 10 * k, y + 5, "22u", "3V3_U3", fp="Capacitor_SMD:C_0805_2012Metric", mpn="GRM21BZ71A226KE15L")
    rt = place("Device:R", 165, y, "100k", fp=FP_R0402, fields={"Note": "R1 1 %"})
    label("3V3_U3", rt["1"][0], rt["1"][1], "up")
    label("FB_3V3", rt["2"][0], rt["2"][1], "right")
    rb = place("Device:R", 165, y + 15, "22.1k", fp=FP_R0402, fields={"Note": "R2 1 % ; VOUT = 0,6 V x (1 + 100k/22,1k) = 3,31 V"})
    label("FB_3V3", rb["1"][0], rb["1"][1], "right")
    gnd(rb["2"])
    cf = place("Device:C", 180, y, "DNP", fp=FP_C0402, dnp=True, fields={"Note": "CFF optionnel (120 pF)"})
    label("3V3_U3", cf["1"][0], cf["1"][1], "up")
    r0 = place("Device:R", 200, y + 10, "0", fp="Resistor_SMD:R_2512_6332Metric",
               fields={"Note": "mise en route : a monter apres controle de 3V3_U3 (3 A)"})
    label("3V3_U3", r0["1"][0], r0["1"][1], "up")
    place("power:+3V3", r0["2"][0], r0["2"][1], "+3V3", rot=180)
    label("FB_3V3", cf["2"][0], cf["2"][1], "down")

    # --- TPS7A20 : +3.3VA
    y = 255
    text("U4 TPS7A2033 : +3.3VA (AVCC0, VREFH, VREFH0 du RA8D1 et capteur de température).", 20, y - 15, 1.5)
    u = place("Regulator_Linear:TPS7A20xxxDBV", 70, y + 5, "TPS7A2033PDBVR", ref="U4", fp="Package_TO_SOT_SMD:SOT-23-5",
              fields={"MPN": "TPS7A2033PDBVR"})
    for num, net, side in (("1", "+5V", "left"), ("3", "+5V", "left"), ("2", "GND", "left"),
                           ("4", None, "right"), ("5", "+3.3VA", "right")):
        pin_net(u, num, net, side)
    cap(20, y + 15, "1u", "+5V", fp="Capacitor_SMD:C_0603_1608Metric", near="IN de U4")
    cap(105, y + 15, "1u", "+3.3VA", fp="Capacitor_SMD:C_0603_1608Metric", near="OUT de U4")
    cap(115, y + 15, "100n", "+3.3VA")

    # --- surveillance : coupure 24 V, mesures ADC, température
    y = 305
    text("U5 TPS3808G01 : PWR_FAIL# (IRQ1) bas quand +24V_P < 17,9 V = 0,405 V x (432k + 10k) / 10k ; "
         "retour après 20 ms (CT ouvert).", 20, y - 15, 1.5)
    u = place("Power_Supervisor:TPS3808DBV", 70, y + 10, "TPS3808G01DBVR", ref="U5", fp="Package_TO_SOT_SMD:SOT-23-6",
              fields={"MPN": "TPS3808G01DBVR"})
    for num, net, side, gl in (("6", "+3V3", "left", False), ("2", "GND", "left", False), ("3", None, "left", False),
                               ("4", None, "left", False), ("5", "SENSE_24V", "left", False),
                               ("1", "PWR_FAIL#", "right", True)):
        pin_net(u, num, net, side, glob=gl)
    cap(20, y + 30, "100n", "+3V3", near="VDD de U5")
    divider(35, y + 25, "+24V_P", "SENSE_24V", "432k", "10k", cfilt="1n", glob=False, src_glob=True)
    r = place("Device:R", 100, y, "10k", fp=FP_R0402, fields={"Note": "rappel de PWR_FAIL#"})
    rail(r["1"], "+3V3")
    label("PWR_FAIL#", r["2"][0], r["2"][1], "down", glob=True)
    text("Mesures ADC (unité 1, VREFH = +3.3VA) : 24 V / 11 (30 V -> 2,73 V), 5 V / 2, 3,3 V / 2 ; MCP9700A : 500 mV à 0 °C, 10 mV/°C.",
         125, y - 22, 1.5)
    divider(135, y, "+24V_P", "ADC_24V", "100k", "10k", src_glob=True)
    divider(165, y, "+5V", "ADC_5V", "10k", "10k")
    divider(195, y, "+3V3", "ADC_3V3", "10k", "10k")
    t = place("Sensor_Temperature:MCP9700Ax-ETT", 240, y + 10, "MCP9700AT-E/TT", ref="U6", fp="Package_TO_SOT_SMD:SOT-23",
              fields={"MPN": "MCP9700AT-E/TT"})
    pin_net(t, "1", "+3.3VA")
    pin_net(t, "3", "GND")
    pin_net(t, "2", "ADC_TEMP", "right", glob=True)
    cap(255, y + 25, "100n", "+3.3VA", near="VDD de U6")

    # --- TPS3431 : chien de garde externe
    y = 365
    text("U7 TPS3431 : CWD ouvert + SET1 = 1 -> tWD 1,6 s (1,36 s mini), reset de 200 ms (SNVSB66A tabl. 8-1). SET1 piloté par P408, "
         "rappel 10k vers 0 V : désarmé au démarrage et après un reset. WDO (drain ouvert) sur RESET#.", 20, y - 15, 1.5)
    u = place("ECU_CPU:TPS3431xDRB", 80, y + 10, "TPS3431SDRBR", ref="U7",
              fp="Package_SON:VSON-8-1EP_3x3mm_P0.65mm_EP1.65x2.4mm", fields={"MPN": "TPS3431SDRBR"})
    for num, net, side, gl in (("1", "+3V3", "left", False), ("2", None, "left", False), ("3", None, "left", False),
                               ("5", "WDT_SET1", "left", True), ("6", "WDT_WDI", "left", True),
                               ("7", "RESET#", "right", True), ("8", None, "right", False),
                               ("4", "GND", "right", False), ("9", "GND", "right", False)):
        pin_net(u, num, net, side, glob=gl)
    cap(20, y + 30, "100n", "+3V3", near="VDD de U7")
    r = place("Device:R", 35, y + 30, "10k", fp=FP_R0402, fields={"Note": "SET1 au repos = 0 : desarme"})
    label("WDT_SET1", r["1"][0], r["1"][1], "up", glob=True)
    gnd(r["2"])

    # --- points de test
    y = 400
    for i, net in enumerate(("+24V_P", "5V_U2", "+5V", "3V3_U3", "PG_5V")):
        tp = place("Connector:TestPoint", 150 + 15 * i, y, net, ref=next_ref("TP"), fp="TestPoint:TestPoint_Pad_D1.0mm")
        if net == "+5V":
            rail(tp["1"], net)
        else:
            label(net, tp["1"][0], tp["1"][1], "down", glob=(net == "+24V_P"))
    return "U2 a U7"
