# Bloc co-processeur RA4E2 (R7FA4E2B93CFM, LQFP-64), commun aux cartes de puissance et TBTS.
# Inclus par les feuilles de ces cartes (exec dans l'espace de noms de gen_schema_cpu).
#
#   - alimentation 3,3 V : 100 nF par broche VCC (datasheet R01DS0438, Pin functions), VCL vers VSS
#     (valeur à confirmer dans le manuel matériel RA4E2 : 4,7 uF retenus provisoirement) ;
#   - quartz 20 MHz (précision exigée par le CAN FD), mêmes valeurs que sur la carte CPU ;
#   - RES rappelé à VCC, MD à VCC (démarrage normal), connecteur Cortex Debug 10 broches (SWD sur P300/P108) ;
#   - chien de garde TPS3431 (WDO sur RES ; SET1 piloté : désarmé au démarrage) ;
#   - émetteur CAN FD TCAN1044AV (VCC 5 V, VIO 3,3 V), sur P109 = CTX0 et P110 = CRX0 ;
#   - LED d'état.

COPRO_FIXED = {"25": "COP_RES#", "26": "COP_MD", "32": "COP_SWCLK", "33": "COP_SWDIO", "34": "CAN0_TX_COP",
               "35": "CAN0_RX_COP", "10": "COP_EXTAL", "9": "COP_XTAL", "6": "COP_XCIN", "7": None}


def copro(assign, x0=40, y0=40):
    """assign : {numéro de broche LQFP-64 : net} pour les broches propres à la carte ; les autres ports sont non connectés."""
    U = "ECU_CPU:R7FA4E2B93CFM"
    p1 = place(U, x0, y0 + 40, "R7FA4E2B93CFM", ref="U1", unit=1, fp="Package_QFP:LQFP-64_10x10mm_P0.5mm",
               fields={"MPN": "R7FA4E2B93CFM"})
    lib = libsym(U)
    names = {num: nm for nm, num in re.findall(r'\(name "([^"]*)".*?\(number "([^"]+)"', lib, re.S)}
    for num, (x, y) in p1.items():
        nm = names[num]
        if nm in ("VCC", "VCC_USB", "VREFH/AVCC0", "VREFH0"):
            wire(x, y, x - 5.08, y); place("power:+3V3", x - 5.08, y, "+3V3", rot=90)
        elif nm.startswith(("VSS", "VREFL")):
            wire(x, y, x - 5.08, y); place("power:GND", x - 5.08, y, "GND", rot=270)
        elif nm == "VCL":
            label("COP_VCL", x, y, "left")
        elif num in COPRO_FIXED:
            n = COPRO_FIXED[num]
            if n is None:
                noconnect(x, y)
            else:
                label(n, x, y, "left")
        else:
            noconnect(x, y)
    p2 = place(U, x0 + 90, y0 + 40, "R7FA4E2B93CFM", ref="U1", unit=2, fp="Package_QFP:LQFP-64_10x10mm_P0.5mm")
    for num, (x, y) in p2.items():
        side = "left" if x < x0 + 90 else "right"
        if num in COPRO_FIXED:
            n = COPRO_FIXED[num]
            noconnect(x, y) if n is None else label(n, x, y, side)
        elif num in assign:
            n = assign[num]
            noconnect(x, y) if n is None else label(n, x, y, side, glob=True)
        else:
            noconnect(x, y)                       # port libre : sortie basse par logiciel
    # découplage et VCL
    yb = y0 + 95
    text("Découplage : 100 nF par broche VCC / VCC_USB / AVCC0 / VREFH0 + 10 uF. VCL : 4,7 uF provisoire, À CONFIRMER dans le manuel "
         "matériel RA4E2.", x0 - 25, yb - 10, 1.27)
    for k, b in enumerate(("11", "39", "20", "56", "59")):
        cap(x0 - 25 + 10 * k, yb, "100n", "+3V3", near="broche %s de U1" % b)
    cap(x0 + 25, yb, "10u", "+3V3", fp="Capacitor_SMD:C_0805_2012Metric", near="U1")
    c = place("Device:C", x0 + 35, yb, "4.7u", fp="Capacitor_SMD:C_0603_1608Metric",
              fields={"Note": "VCL : valeur a confirmer (manuel materiel RA4E2)"})
    label("COP_VCL", c["1"][0], c["1"][1], "up"); gnd(c["2"])
    # quartz
    y = place("Device:Crystal_GND24", x0 + 55, yb, "20 MHz", ref=next_ref("Y"), fp="Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm",
              fields={"MPN": "ABM8-20.000MHZ-10-B1U-T"})
    label("COP_EXTAL", y["1"][0], y["1"][1], "left"); label("COP_XTAL", y["3"][0], y["3"][1], "right")
    gnd(y["2"]); gnd(y["4"])
    capn(x0 + 45, yb + 12, "15p", "COP_EXTAL"); capn(x0 + 65, yb + 12, "15p", "COP_XTAL")
    r = place("Device:R", x0 + 80, yb, "10k", fp=FP_R0402, fields={"Note": "XCIN vers VSS (sous-horloge inutilisee)"})
    label("COP_XCIN", r["1"][0], r["1"][1], "up"); gnd(r["2"])
    # reset, MD, SWD
    pull(x0 + 95, yb, "COP_RES#", "+3V3", "10k")
    pull(x0 + 105, yb, "COP_MD", "+3V3", "10k")
    j = place("Connector_Generic:Conn_02x05_Odd_Even", x0 + 130, yb + 5, "SWD", ref=next_ref("J"),
              fp="Connector_PinHeader_1.27mm:PinHeader_2x05_P1.27mm_Vertical_SMD", fields={"MPN": "Cortex Debug 10 broches"})
    hook(j, x0 + 130, {"1": "+3V3", "2": "COP_SWDIO", "3": "GND", "4": "COP_SWCLK", "5": "GND", "6": None, "7": None,
                       "8": None, "9": "GND", "10": "COP_RES#"})
    # chien de garde
    yw = yb + 35
    text("TPS3431 : 1,6 s (CWD ouvert, SET1 = 1), WDO sur RES ; SET1 piloté (rappel à 0 : désarmé au démarrage). Si le co-processeur "
         "s'arrête, ses sorties repassent en haute impédance et les rappels mettent la carte en repli.", x0 - 25, yw - 10, 1.27)
    w = place("ECU_CPU:TPS3431xDRB", x0 + 10, yw + 10, "TPS3431SDRBR", ref=next_ref("U"),
              fp="Package_SON:VSON-8-1EP_3x3mm_P0.65mm_EP1.65x2.4mm", fields={"MPN": "TPS3431SDRBR"})
    hook(w, x0 + 10, {"1": "+3V3", "2": None, "3": None, "5": "COP_WDT_SET1", "6": "COP_WDI", "7": "COP_RES#", "8": None,
                      "4": "GND", "9": "GND"}, globs=("COP_WDT_SET1", "COP_WDI"))
    pull(x0 + 40, yw, "COP_WDT_SET1", "GND", "10k", glob=True)
    capn(x0 + 50, yw + 5, "100n", "+3V3", near="VDD du TPS3431")
    # CAN FD
    text("TCAN1044AV : bus CAN FD interne (pas de terminaison : la carte est au milieu du bus). STB à 0 V.", x0 + 70, yw - 10, 1.27)
    t = place("Interface_CAN_LIN:MCP2562-E-SN", x0 + 110, yw + 10, "TCAN1044AVDRQ1", ref=next_ref("U"),
              fp="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", fields={"MPN": "TCAN1044AVDRQ1"})
    hook(t, x0 + 110, {"1": "CAN0_TX_COP", "2": "GND", "3": "+5V", "4": "CAN0_RX_COP", "5": "+3V3", "6": "CAN_L",
                       "7": "CAN_H", "8": "GND"}, globs=("CAN_L", "CAN_H"))
    capn(x0 + 140, yw + 5, "100n", "+5V", near="VCC du TCAN1044AV")
    capn(x0 + 150, yw + 5, "100n", "+3V3", near="VIO du TCAN1044AV")
    tv = place("Power_Protection:NUP2105L", x0 + 165, yw + 10, "NUP2105L", fp="Package_TO_SOT_SMD:SOT-23", fields={"MPN": "NUP2105LT1G"})
    label("CAN_H", tv["1"][0], tv["1"][1], "up", glob=True); label("CAN_L", tv["2"][0], tv["2"][1], "up", glob=True); gnd(tv["3"])
    # LED d'état
    r = place("Device:R", x0 + 180, yb, "1k", fp=FP_R0402)
    label("COP_LED", r["1"][0], r["1"][1], "up", glob=True)
    label("COP_LED_A", r["2"][0], r["2"][1], "down")
    d = place("Device:LED", x0 + 180, yb + 15, "vert", fp="LED_SMD:LED_0603_1608Metric")
    label("COP_LED_A", d["2"][0], d["2"][1], "up"); gnd(d["1"])


def local_supply(x0, y0, flag24=True):
    """24 V -> 5 V (LMR36510, valeurs TI SNVSBD7B tableau 8-3) -> 3,3 V (TPS7A2033), comme la carte CPU."""
    text("Alimentation locale : +24V -> LMR36510 -> +5V (CAN) -> TPS7A2033 -> +3V3 (co-processeur). Valeurs de la carte CPU.", x0, y0 - 10, 1.27)
    u = place("Regulator_Switching:LMR36510ADDA", x0 + 40, y0 + 15, "LMR36510ADDAR", ref=next_ref("U"),
              fp="Package_SO:Texas_HTSOP-8-1EP_3.9x4.9mm_P1.27mm_EP2.95x4.9mm_Mask2.4x3.1mm_ThermalVias", fields={"MPN": "LMR36510ADDAR"})
    hook(u, x0 + 40, {"2": "+24V", "3": "+24V", "1": "GND", "9": "GND", "6": "LV_VCC", "7": "LV_BOOT", "8": "LV_SW",
                      "5": "LV_FB", "4": None}, globs=("+24V",))
    for k in range(2):
        c = place("Device:C", x0 + 5 + 10 * k, y0 + 30, "2.2u 100V", fp="Capacitor_SMD:C_1210_3225Metric")
        label("+24V", c["1"][0], c["1"][1], "up", glob=True); gnd(c["2"])
    capn(x0 + 25, y0 + 30, "1u", "LV_VCC", fp="Capacitor_SMD:C_0603_1608Metric")
    c = place("Device:C", x0 + 70, y0 + 5, "100n", fp=FP_C0402)
    label("LV_BOOT", c["1"][0], c["1"][1], "up"); label("LV_SW", c["2"][0], c["2"][1], "down")
    lp = place("Device:L", x0 + 85, y0 + 15, "22u", fp="Inductor_SMD:L_Bourns_SRN6045TA", fields={"MPN": "Bourns SRN6045TA-220M"})
    label("LV_SW", lp["1"][0], lp["1"][1], "up"); place("power:+5V", lp["2"][0], lp["2"][1], "+5V", rot=180)
    for k in range(2):
        cap(x0 + 100 + 10 * k, y0 + 15, "22u", "+5V", fp="Capacitor_SMD:C_1206_3216Metric")
    r = place("Device:R", x0 + 125, y0 + 10, "100k", fp=FP_R0402); rail(r["1"], "+5V"); label("LV_FB", r["2"][0], r["2"][1], "right")
    r = place("Device:R", x0 + 125, y0 + 25, "24.9k", fp=FP_R0402); label("LV_FB", r["1"][0], r["1"][1], "right"); gnd(r["2"])
    l = place("Regulator_Linear:TPS7A20xxxDBV", x0 + 150, y0 + 15, "TPS7A2033PDBVR", ref=next_ref("U"), fp="Package_TO_SOT_SMD:SOT-23-5",
              fields={"MPN": "TPS7A2033PDBVR"})
    hook(l, x0 + 150, {"1": "+5V", "3": "+5V", "2": "GND", "4": None, "5": "+3V3"})
    cap(x0 + 165, y0 + 25, "1u", "+5V", fp="Capacitor_SMD:C_0603_1608Metric")
    cap(x0 + 175, y0 + 25, "1u", "+3V3", fp="Capacitor_SMD:C_0603_1608Metric")
    if flag24:                                   # +24V reçu par connecteur (sinon piloté par l'IRM-60-24)
        place("power:PWR_FLAG", x0 + 185, y0 + 5, "PWR_FLAG"); label("+24V", x0 + 185, y0 + 5, "right", glob=True)
    place("power:+5V", x0 + 195, y0 + 5, "+5V"); wire(x0 + 195, y0 + 5, x0 + 202.62, y0 + 5)
    place("power:PWR_FLAG", x0 + 202.62, y0 + 5, "PWR_FLAG")
    if flag24:                                   # masse reçue par connecteur (sinon pilotée par l'IRM-60-24)
        place("power:GND", x0 + 225, y0 + 15, "GND"); wire(x0 + 225, y0 + 15, x0 + 232.62, y0 + 15)
        place("power:PWR_FLAG", x0 + 232.62, y0 + 15, "PWR_FLAG")
