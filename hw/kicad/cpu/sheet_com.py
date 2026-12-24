# Feuille 5 « Communications » de la carte CPU. Incluse par gen_schema_cpu.py (exec dans son espace de noms).
#
# Sources :
#   - KSZ8091RNB : Microchip DS00002275C (tableaux 2-3 et « Strap-In Options - KSZ8091RNB », §7 tableau 7-10,
#     §10 tableau 10-1 cristal 25 MHz / 16 pF, §11 points milieux SÉPARÉS avec 100 nF chacun, sans alimentation) ;
#   - Würth 7499010211A (WE-RJ45LAN, « Schematic ») ;
#   - ADM2587E : Analog Devices rév. H, tableau 10 et §« PCB layout » (ferrites sur VISOOUT -> VISOIN et sur GND2) ;
#   - TCAN1044AV : TI SLLSFJ3D, tableau 5-1 (même brochage que le symbole KiCad MCP2562) ;
#   - USB : schéma EK-RA8D1 page 3 (33 ohm série, VBUS 15k / 50k + 1 uF sur P407, tolérant 5 V : R01UH0995 note 1).

POWER = ("GND", "+3V3", "+5V", "+3.3VA")


def hook(p, cx, mapping, globs=()):
    """Relie les broches d'un symbole : power (talon + symbole), étiquette (côté auto), None = non connectée."""
    for num, net in mapping.items():
        x, y = p[num]
        left = x < cx
        if net is None:
            noconnect(x, y)
        elif net in POWER:
            xe = x - 5.08 if left else x + 5.08
            wire(x, y, xe, y)
            if net == "GND":
                place("power:GND", xe, y, "GND", rot=270 if left else 90)
            else:
                place("power:" + net, xe, y, net, rot=90 if left else 270)
        else:
            label(net, x, y, "left" if left else "right", glob=net in globs)


def series(x, y, top, bot, value="33", glob_top=True, glob_bot=False, note=""):
    r = place("Device:R", x, y, value, fp=FP_R0402, fields={"Note": note} if note else None)
    label(top, r["1"][0], r["1"][1], "up", glob=glob_top)
    label(bot, r["2"][0], r["2"][1], "down", glob=glob_bot)
    return r


def pull(x, y, net, to="+3V3", value="10k", glob=False):
    r = place("Device:R", x, y, value, fp=FP_R0402)
    if to == "GND":
        label(net, r["1"][0], r["1"][1], "up", glob=glob)
        gnd(r["2"])
    else:
        rail(r["1"], to)
        label(net, r["2"][0], r["2"][1], "down", glob=glob)


def capn(x, y, value, net, net2="GND", fp=FP_C0402, near=""):
    """Condensateur entre deux nets quelconques (étiquettes locales si non alimentation)."""
    c = place("Device:C", x, y, value, fp=fp, fields={"Placement": "au plus pres de " + near} if near else None)
    for pin, n in (("1", net), ("2", net2)):
        if n in POWER:
            rail(c[pin], n)
        else:
            label(n, c[pin][0], c[pin][1], "up" if pin == "1" else "down")
    return c


def flag(x, y, net, glob=False):
    place("power:PWR_FLAG", x, y, "PWR_FLAG")
    label(net, x, y, "right", glob=glob)


def build_com():
    text("Communications : Ethernet 10/100 (KSZ8091RNB, RMII), 2 x RS-485 isolées (ADM2587E), CAN FD (TCAN1044AV), USB-C de service.",
         20, 20, 2)

    # ---------------------------------------------------------------- Ethernet
    y0 = 45
    text("U12 KSZ8091RNB : RMII (CONFIG[2:0] = 001 : rappel sur CONFIG0), cristal 25 MHz -> REF_CLK 50 MHz vers REF50CK0, "
         "adresse MDIO 1 (rappels internes). 33 ohm série : TX près du RA8D1, RX et REF_CLK près du PHY (kit page 12).",
         20, y0, 1.5)
    u = place("ECU_CPU:KSZ8091RNB", 110, y0 + 65, "KSZ8091RNBIA", ref="U12",
              fp="Package_DFN_QFN:QFN-32-1EP_5x5mm_P0.5mm_EP3.1x3.1mm", fields={"MPN": "KSZ8091RNBIA-TR (-40 a +85 C)"})
    hook(u, 110, {"3": "3V3_ETHA", "17": "+3V3", "2": "VDD12_ETH", "9": "ETH_XI", "8": "ETH_XO", "10": "ETH_REXT",
                  "32": "ETH_RST#", "12": "ET0_MDC", "11": "ET0_MDIO", "23": "ETH_R_TXEN", "24": "ETH_R_TXD0",
                  "25": "ETH_R_TXD1", "16": "ETH_R_RXD0", "15": "ETH_R_RXD1", "18": "ETH_R_CRS_DV", "20": "ETH_R_RXER",
                  "19": "ETH_R_REFCLK", "7": "ETH_TXP", "6": "ETH_TXM", "5": "ETH_RXP", "4": "ETH_RXM",
                  "30": "ETH_LED0", "31": "ETH_LED1", "21": None, "13": None, "14": None, "22": None,
                  "28": "ETH_CONFIG0", "29": None, "26": None, "27": None, "1": "GND", "33": "GND"},
         globs=("ETH_RST#", "ET0_MDC", "ET0_MDIO"))
    # séries RMII
    x = 180
    for top, bot in (("RMII0_TXD_EN", "ETH_R_TXEN"), ("RMII0_TXD0", "ETH_R_TXD0"), ("RMII0_TXD1", "ETH_R_TXD1")):
        series(x, y0 + 20, top, bot, note="33 ohm, pres du RA8D1"); x += 8
    for top, bot in (("RMII0_RXD0", "ETH_R_RXD0"), ("RMII0_RXD1", "ETH_R_RXD1"), ("RMII0_CRS_DV", "ETH_R_CRS_DV"),
                     ("RMII0_RX_ER", "ETH_R_RXER"), ("REF50CK0", "ETH_R_REFCLK")):
        series(x, y0 + 20, top, bot, note="33 ohm, pres du PHY"); x += 8
    # rappels et réglages
    pull(180, y0 + 45, "ETH_CONFIG0", "+3V3", "10k")
    pull(190, y0 + 45, "ET0_MDIO", "+3V3", "1k", glob=True)
    pull(200, y0 + 45, "ETH_RST#", "GND", "10k", glob=True)
    r = place("Device:R", 210, y0 + 45, "6.49k", fp=FP_R0402, fields={"Note": "REXT 1 %"})
    label("ETH_REXT", r["1"][0], r["1"][1], "up"); gnd(r["2"])
    # alimentation du PHY
    fb = place("Device:FerriteBead_Small", 30, y0 + 105, "220R@100MHz", fp="Inductor_SMD:L_0603_1608Metric",
               fields={"MPN": "Murata BLM18PG221SN1 (1,4 A)"})
    rail(fb["1"], "+3V3"); label("3V3_ETHA", fb["2"][0], fb["2"][1], "down")
    capn(45, y0 + 115, "22u", "3V3_ETHA", fp="Capacitor_SMD:C_0805_2012Metric", near="VDDA_3.3 (3)")
    capn(55, y0 + 115, "100n", "3V3_ETHA", near="VDDA_3.3 (3)")
    capn(65, y0 + 115, "22u", "+3V3", fp="Capacitor_SMD:C_0805_2012Metric", near="VDDIO (17)")
    capn(75, y0 + 115, "100n", "+3V3", near="VDDIO (17)")
    capn(85, y0 + 115, "2.2u", "VDD12_ETH", fp="Capacitor_SMD:C_0603_1608Metric", near="VDD_1.2 (2)")
    capn(95, y0 + 115, "100n", "VDD12_ETH", near="VDD_1.2 (2)")
    flag(105, y0 + 105, "3V3_ETHA")
    # cristal
    yc = place("Device:Crystal_GND24", 140, y0 + 110, "25 MHz", ref=next_ref("Y"), fp="Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm",
               fields={"MPN": "25 MHz +-50 ppm, CL 16 pF, ESR <= 40 ohm (ex. ABM8-25.000MHZ-B2-T a verifier)"})
    label("ETH_XI", yc["1"][0], yc["1"][1], "left"); label("ETH_XO", yc["3"][0], yc["3"][1], "right")
    gnd(yc["2"]); gnd(yc["4"])
    capn(125, y0 + 122, "27p", "ETH_XI"); capn(155, y0 + 122, "27p", "ETH_XO")
    # prise RJ45
    text("J5 Würth 7499010211A : points milieux CTD et CRD SÉPARÉS, 100 nF chacun vers 0 V, sans alimentation (mode tension). "
         "LED actives à 0 (LED0 = liaison/activité, LED1 = 100 Mbit/s).", 230, y0 + 70, 1.5)
    j = place("ECU_CPU:WE_7499010211A", 290, y0 + 100, "7499010211A", ref="J5",
              fp="Connector_RJ:RJ45_Wuerth_7499010211A_Horizontal", fields={"MPN": "Wurth 7499010211A"})
    hook(j, 290, {"1": "ETH_TXP", "2": "ETH_TXM", "3": "ETH_RXP", "6": "ETH_RXM", "4": "ETH_CTD", "5": "ETH_CRD",
                  "7": None, "9": "ETH_LEDG_A", "10": "ETH_LED0", "12": "ETH_LEDY_A", "11": "ETH_LED1",
                  "8": "CHASSIS", "SH": "CHASSIS"}, globs=("CHASSIS",))
    capn(250, y0 + 125, "100n", "ETH_CTD", near="J5 broche 4")
    capn(260, y0 + 125, "100n", "ETH_CRD", near="J5 broche 5")
    for k, (a, v) in enumerate((("ETH_LEDG_A", "330"), ("ETH_LEDY_A", "330"))):
        r = place("Device:R", 330 + 10 * k, y0 + 90, v, fp=FP_R0402)
        rail(r["1"], "+3V3"); label(a, r["2"][0], r["2"][1], "down")
    c = place("Device:C", 350, y0 + 120, "1n 2kV", fp="Capacitor_SMD:C_1808_4520Metric",
              fields={"Note": "masse chassis vers 0 V"})
    label("CHASSIS", c["1"][0], c["1"][1], "up", glob=True); gnd(c["2"])
    r = place("Device:R", 362, y0 + 120, "0", fp="Resistor_SMD:R_0603_1608Metric", dnp=True,
              fields={"Note": "option : chassis relie directement a 0 V (essais CEM)"})
    label("CHASSIS", r["1"][0], r["1"][1], "up", glob=True); gnd(r["2"])

    # ---------------------------------------------------------------- RS-485 isolées
    for n, yb in ((1, 210), (2, 300)):
        text("U%d ADM2587E : RS-485 isolée n°%d (%s), alimentée en 3,3 V. Semi-duplex : DE et RE# reliés (DE au repos à 0 = réception). "
             "VISOOUT -> ferrite -> VISOIN ; GND2 (11, 14) -> ferrite -> masse isolée (16, 20) : ADI rév. H, figure 35."
             % (12 + n, n, "GTB, Modbus" if n == 1 else "terrain"), 20, yb - 15, 1.5)
        u = place("Interface_UART:ADM2587E", 90, yb + 25, "ADM2587EBRWZ", ref="U%d" % (12 + n),
                  fp="Package_SO:SOIC-20W_7.5x12.8mm_P1.27mm", fields={"MPN": "ADM2587EBRWZ"})
        iso, gdc, viso_o, viso_i = "GND_ISO%d" % n, "GND2DC_%d" % n, "VISOOUT_%d" % n, "VISO_%d" % n
        a, b = "RS485_%d_A" % n, "RS485_%d_B" % n
        hook(u, 90, {"1": "GND", "3": "GND", "9": "GND", "10": "GND", "2": "+3V3", "8": "+3V3",
                     "4": "RS485_%d_RX" % n, "5": "RS485_%d_DE" % n, "6": "RS485_%d_DE" % n, "7": "RS485_%d_TX" % n,
                     "11": gdc, "14": gdc, "12": viso_o, "19": viso_i, "16": iso, "20": iso,
                     "13": a, "18": a, "15": b, "17": b},
             globs=("RS485_%d_RX" % n, "RS485_%d_DE" % n, "RS485_%d_TX" % n, a, b, iso))
        pull(20, yb + 45, "RS485_%d_DE" % n, "GND", "10k", glob=True)
        pull(30, yb + 45, "RS485_%d_RX" % n, "+3V3", "10k", glob=True)
        capn(40, yb + 55, "100n", "+3V3", near="VCC broche 2")
        capn(50, yb + 55, "10n", "+3V3", near="VCC broche 2")
        capn(60, yb + 55, "100n", "+3V3", near="VCC broche 8")
        capn(70, yb + 55, "10u", "+3V3", fp="Capacitor_SMD:C_0805_2012Metric", near="VCC broche 8")
        for k, (n1, n2) in enumerate(((viso_o, viso_i), (gdc, iso))):
            f = place("Device:FerriteBead_Small", 150 + 15 * k, yb + 5, "1.8k@100MHz", fp="Inductor_SMD:L_0402_1005Metric",
                      fields={"MPN": "Murata BLM15HD182SN1 (environ 2 kohm entre 100 MHz et 1 GHz)"})
            label(n1, f["1"][0], f["1"][1], "up", glob=(n1 == iso)); label(n2, f["2"][0], f["2"][1], "down", glob=(n2 == iso))
        for k, (v, fp_, n1, n2) in enumerate((("10u", "Capacitor_SMD:C_0805_2012Metric", viso_o, gdc), ("100n", FP_C0402, viso_o, gdc),
                                              ("100n", FP_C0402, viso_i, iso), ("10n", FP_C0402, viso_i, iso))):
            c = place("Device:C", 190 + 10 * k, yb + 15, v, fp=fp_)
            label(n1, c["1"][0], c["1"][1], "up"); label(n2, c["2"][0], c["2"][1], "down", glob=(n2 == iso))
        # terminaison, polarisation, TVS
        for k, (v, n1, n2, note) in enumerate((("120", a, "TERM_%d" % n, "terminaison 120 ohm (pont JP)"),
                                               ("680", "BIAS_A_%d" % n, a, "polarisation A vers VISO (pont JP)"),
                                               ("680", b, "BIAS_B_%d" % n, "polarisation B vers masse isolee (pont JP)"))):
            r = place("Device:R", 240 + 12 * k, yb + 15, v, fp="Resistor_SMD:R_0603_1608Metric", fields={"Note": note})
            label(n1, r["1"][0], r["1"][1], "up", glob=n1 in (a, b)); label(n2, r["2"][0], r["2"][1], "down", glob=n2 in (a, b))
        for k, (n1, n2, note) in enumerate((("TERM_%d" % n, b, "ferme = terminaison en service"),
                                            (viso_i, "BIAS_A_%d" % n, "ferme = polarisation en service"),
                                            ("BIAS_B_%d" % n, iso, "ferme = polarisation en service"))):
            jp = place("Jumper:SolderJumper_2_Open", 290 + 30 * k, yb + 35, "JP", ref=next_ref("JP"),
                       fp="Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm", fields={"Note": note})
            label(n1, jp["1"][0], jp["1"][1], "left", glob=n1 == iso); label(n2, jp["2"][0], jp["2"][1], "right", glob=n2 in (b, iso))
        for k, net in enumerate((a, b)):
            tv = place("Device:D_TVS", 345 + 15 * k, yb + 10, "SMAJ12CA", fp="Diode_SMD:D_SMA", rot=90,
                       fields={"MPN": "SMAJ12CA (bidirectionnelle, -7 / +12 V du RS-485)"})
            label(net, tv["1"][0], tv["1"][1], "up", glob=True); label(iso, tv["2"][0], tv["2"][1], "down", glob=True)
        for k, net in enumerate((viso_i, iso, gdc)):
            flag(380, yb + 5 + 8 * k, net, glob=(net == iso))

    # ---------------------------------------------------------------- CAN FD
    yb = 392
    text("U15 TCAN1044AV : CAN FD 5 Mbit/s, VCC 5 V, VIO 3,3 V. STB = HEARTBEAT_CUT (P208), rappel 10k vers +3V3 : émetteur en veille (pilote coupé) pendant un reset ou si le firmware coupe la trame de vie -> repli des modules. Terminaison 2 x 60,4 ohm + 4,7 nF par pont JP "
         "(la CPU est en bout de bus) ; CAN_TERM_EN (P314) réservé. Protection NUP2105L.", 20, yb - 15, 1.5)
    u = place("Interface_CAN_LIN:MCP2562-E-SN", 90, yb + 15, "TCAN1044AVDRQ1", ref="U15", fp="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
              fields={"MPN": "TCAN1044AVDRQ1 (brochage identique au MCP2562)"})
    hook(u, 90, {"1": "CAN0_TX", "2": "GND", "3": "+5V", "4": "CAN0_RX", "5": "+3V3", "6": "CAN_L", "7": "CAN_H",
                 "8": "HEARTBEAT_CUT"}, globs=("CAN0_TX", "CAN0_RX", "CAN_L", "CAN_H", "HEARTBEAT_CUT"))
    pull(50, yb + 25, "HEARTBEAT_CUT", "+3V3", "10k", glob=True)
    capn(20, yb + 30, "100n", "+5V", near="VCC de U15")
    capn(30, yb + 30, "4.7u", "+5V", fp="Capacitor_SMD:C_0603_1608Metric", near="VCC de U15")
    capn(40, yb + 30, "100n", "+3V3", near="VIO de U15")
    for k, (n1, n2) in enumerate((("CAN_HT", "CAN_MID"), ("CAN_MID", "CAN_L"))):
        r = place("Device:R", 150 + 12 * k, yb + 10, "60.4", fp="Resistor_SMD:R_0805_2012Metric")
        label(n1, r["1"][0], r["1"][1], "up", glob=False); label(n2, r["2"][0], r["2"][1], "down", glob=(n2 == "CAN_L"))
    jp = place("Jumper:SolderJumper_2_Bridged", 180, yb + 10, "TERM", ref=next_ref("JP"),
               fp="Jumper:SolderJumper-2_P1.3mm_Bridged_RoundedPad1.0x1.5mm", fields={"Note": "ferme d'origine : terminaison CAN en service"})
    label("CAN_H", jp["1"][0], jp["1"][1], "left", glob=True); label("CAN_HT", jp["2"][0], jp["2"][1], "right")
    capn(200, yb + 15, "4.7n", "CAN_MID", near="milieu de la terminaison")
    tv = place("Power_Protection:NUP2105L", 230, yb + 15, "NUP2105L", fp="Package_TO_SOT_SMD:SOT-23", fields={"MPN": "NUP2105LT1G"})
    label("CAN_H", tv["1"][0], tv["1"][1], "up", glob=True); label("CAN_L", tv["2"][0], tv["2"][1], "up", glob=True); gnd(tv["3"])
    tp = place("Connector:TestPoint", 260, yb + 10, "CAN_TERM_EN", ref=next_ref("TP"), fp="TestPoint:TestPoint_Pad_D1.0mm",
               fields={"Note": "P314 reserve (terminaison commutable non montee)"})
    label("CAN_TERM_EN", tp["1"][0], tp["1"][1], "down", glob=True)

    # ---------------------------------------------------------------- USB-C
    yb = 440
    text("J6 USB-C de service (USB 2.0 FS, périphérique) : CC1/CC2 5,1k vers 0 V, 33 ohm série et USBLC6-2SC6, VBUS 15k / 50k + 1 uF vers "
         "P407 (tolérante 5 V). La carte n'est pas alimentée par l'USB.", 20, yb - 15, 1.5)
    j = place("Connector:USB_C_Receptacle_USB2.0_16P", 90, yb + 25, "USB-C", ref="J6",
              fp="Connector_USB:USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal", fields={"MPN": "GCT USB4105-GF-A"})
    m = {"A4": "USB_C_VBUS", "A9": "USB_C_VBUS", "B4": "USB_C_VBUS", "B9": "USB_C_VBUS", "A5": "USB_CC1", "B5": "USB_CC2",
         "A6": "USB_C_DP", "B6": "USB_C_DP", "A7": "USB_C_DM", "B7": "USB_C_DM", "A8": None, "B8": None,
         "A1": "GND", "A12": "GND", "B1": "GND", "B12": "GND", "SH": "GND"}
    done = set()
    for num, net in m.items():
        x, y = j[num]
        if (x, y) in done and net not in (None,):
            continue
        done.add((x, y))
        if net is None:
            noconnect(x, y)
        elif net == "GND":
            gnd((x, y))
        else:
            label(net, x, y, "right")
    for k, cc in enumerate(("USB_CC1", "USB_CC2")):
        pull(130 + 10 * k, yb + 15, cc, "GND", "5.1k")
    series(160, yb + 15, "USB_DP", "USB_C_DP", note="33 ohm, kit page 3")
    series(170, yb + 15, "USB_DM", "USB_C_DM", note="33 ohm, kit page 3")
    e = place("Power_Protection:USBLC6-2SC6", 200, yb + 20, "USBLC6-2SC6", fp="Package_TO_SOT_SMD:SOT-23-6",
              fields={"MPN": "USBLC6-2SC6"})
    hook(e, 200, {"1": "USB_C_DP", "6": "USB_C_DP", "3": "USB_C_DM", "4": "USB_C_DM", "5": "USB_C_VBUS", "2": "GND"})
    r = place("Device:R", 240, yb + 10, "15k", fp=FP_R0402)
    label("USB_C_VBUS", r["1"][0], r["1"][1], "up"); label("USB_VBUS", r["2"][0], r["2"][1], "down", glob=True)
    pull(252, yb + 25, "USB_VBUS", "GND", "49.9k", glob=True)
    c = place("Device:C", 264, yb + 30, "1u", fp="Capacitor_SMD:C_0603_1608Metric")
    label("USB_VBUS", c["1"][0], c["1"][1], "up", glob=True)
    gnd(c["2"])
    return "U12 a U15, J5, J6"
