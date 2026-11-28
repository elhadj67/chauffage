# Feuille 4 « Écran » de la carte CPU. Incluse par gen_schema_cpu.py (exec dans son espace de noms).
#
# Sources :
#   - Newhaven NHD-7.0-800480AF-ASXP-CTP (fiche technique) : connecteur TFT 40 broches au pas de 0,5 mm,
#     brochage §« Pin Description » ; tactile FT5426 sur connecteur 6 broches au pas de 1,0 mm ;
#     rétroéclairage piloté en courant : 180 mA typ. (225 mA max), 9,3 V typ. ;
#   - RA8D1 User's Manual R01UH0995 rév. 1.40, tableau 56.5 (RGB565, RGB little endian) :
#     LCD_DATA15..11 = R7..R3, LCD_DATA10..5 = G7..G2, LCD_DATA4..0 = B7..B3 ;
#   - configuration FSP (ra_gen/common_data.c) : TCON0 = VSYNC, TCON1 = HSYNC, TCON2 = DE ;
#   - AL8860 (Diodes Inc., fiche technique) : buck à courant constant 4,5-40 V, IOUT = 0,1 V / RS,
#     CTRL commandé par drain ouvert, gradation MLI < 500 Hz conseillée.

# broche du connecteur TFT -> net
TFT = {1: "BL_K", 2: "BL_A", 3: "GND", 4: "+3V3", 29: "GND", 30: "LCD_R_CLK", 31: "LCD_DISP",
       32: "LCD_TCON1", 33: "LCD_TCON0", 34: "LCD_TCON2", 35: "GND", 36: "GND",
       37: None, 38: None, 39: None, 40: None}
for k in range(8):                     # R0..R7 = broches 5..12, G0..G7 = 13..20, B0..B7 = 21..28
    TFT[5 + k] = "LCD_DATA%d" % (8 + k) if k >= 3 else "GND"       # R3..R7 -> DATA11..15
    TFT[13 + k] = "LCD_DATA%d" % (3 + k) if k >= 2 else "GND"      # G2..G7 -> DATA5..10
    TFT[21 + k] = "LCD_DATA%d" % (k - 3) if k >= 3 else "GND"      # B3..B7 -> DATA0..4
GLOBAL_LCD = {"LCD_DISP", "LCD_TCON0", "LCD_TCON1", "LCD_TCON2"} | {"LCD_DATA%d" % i for i in range(16)}


def build_lcd():
    text("Écran 7\" Newhaven NHD-7.0-800480AF-ASXP-CTP : 800 x 480, RGB565 (16 bits), mode SYNC-DE, rétroéclairage 180 mA, "
         "tactile capacitif FT5426.", 20, 20, 2)

    # --- connecteur TFT
    text("J2 : TFT, FFC 40 broches 0,5 mm. Bits de poids faible R0-R2, G0-G1, B0-B2 à 0 V. BIST_EN à 0 V (fonctionnement normal). "
         "XR, YD, XL, YU non connectées (pas de tactile résistif).", 20, 40, 1.5)
    j = place("Connector_Generic_MountingPin:Conn_01x40_MountingPin", 120, 110, "FFC 40", ref="J2",
              fp="Connector_FFC-FPC:Hirose_FH12-40S-0.5SH_1x40-1MP_P0.50mm_Horizontal",
              fields={"MPN": "Hirose FH12-40S-0.5SH(55) ; Newhaven conseille Molex 54104-4031 (contact dessus) : cote contact a valider avec le pliage du FPC"})
    for n, net in TFT.items():
        x, y = j[str(n)]
        if net is None:
            noconnect(x, y)
        elif net in ("GND", "+3V3"):
            wire(x, y, x - 5.08, y)
            place("power:" + net, x - 5.08, y, net, rot=270 if net == "GND" else 90)
        else:
            label(net, x, y, "left", glob=net in GLOBAL_LCD)
    mp = j["MP"]
    gnd(mp)
    r = place("Device:R", 60, 60, "33", fp=FP_R0402, fields={"Note": "serie DCLK, au plus pres du RA8D1"})
    label("LCD_CLK", r["1"][0], r["1"][1], "up", glob=True)
    label("LCD_R_CLK", r["2"][0], r["2"][1], "down")
    r = place("Device:R", 72, 60, "10k", fp=FP_R0402, fields={"Note": "DISP au repos = 0 : ecran en veille pendant le reset"})
    label("LCD_DISP", r["1"][0], r["1"][1], "up", glob=True)
    gnd(r["2"])
    cap(20, 75, "10u", "+3V3", fp="Capacitor_SMD:C_0805_2012Metric", near="J2 broche 4")
    cap(30, 75, "100n", "+3V3", near="J2 broche 4")

    # --- rétroéclairage
    y = 210
    text("U11 AL8860 : buck à courant constant depuis +24V_P (1,7 W : trop pour le 5 V). RS = 0,56 ohm -> 0,1 V / 0,56 = 179 mA "
         "(Newhaven : 180 mA typ., 225 mA max). La chaîne de LED est flottante : LED-K (J2-1) ne doit PAS être reliée à 0 V.",
         20, y - 15, 1.5)
    text("Gradation : MLI 500 Hz (GPT1, P105) par Q1 à drain ouvert sur CTRL. LCD_BL_PWM = 1 -> rétroéclairage ÉTEINT ; "
         "rappel 100k vers +3V3 : éteint pendant le reset ; GPT1 arrêté -> niveau haut (FSP).", 20, y - 9, 1.5)
    u = place("Driver_LED:AL8860WT", 80, y + 15, "AL8860WT-7", ref="U11", fp="Package_TO_SOT_SMD:TSOT-23-5",
              fields={"MPN": "AL8860WT-7"})
    for num, net, side, gl in (("5", "+24V_P", "left", True), ("2", "GND", "left", False), ("3", "BL_CTRL", "left", False),
                               ("4", "BL_A", "right", False), ("1", "BL_SW", "right", False)):
        x, yy = u[num]
        if net == "GND":
            gnd((x, yy))
        else:
            label(net, x, yy, side, glob=gl)
    rs = place("Device:R", 120, y, "0.56", fp="Resistor_SMD:R_0805_2012Metric",
               fields={"MPN": "0,56 ohm 1 % 0805 (0,25 W)", "Note": "RS entre VIN et SET"})
    label("+24V_P", rs["1"][0], rs["1"][1], "up", glob=True)
    label("BL_A", rs["2"][0], rs["2"][1], "down")
    lp = place("Device:L", 140, y + 15, "68u", fp="Inductor_SMD:L_Bourns_SRN6045TA",
               fields={"MPN": "Bourns SRN6045TA-680M (Isat >= 0,4 A a verifier)"})
    label("BL_K", lp["1"][0], lp["1"][1], "up")
    label("BL_SW", lp["2"][0], lp["2"][1], "down")
    d = place("Device:D_Schottky", 160, y + 15, "SS16", fp="Diode_SMD:D_SMA", fields={"MPN": "SS16 (1 A, 60 V)"}, rot=90)
    label("+24V_P", d["1"][0], d["1"][1], "up", glob=True)      # cathode vers VIN
    label("BL_SW", d["2"][0], d["2"][1], "down")                # anode sur SW
    c = place("Device:C", 30, y + 25, "10u 50V", fp="Capacitor_SMD:C_1210_3225Metric",
              fields={"MPN": "X7R 50 V", "Placement": "au plus pres de VIN de U11"})
    label("+24V_P", c["1"][0], c["1"][1], "up", glob=True)
    gnd(c["2"])
    c = place("Device:C", 42, y + 25, "100n 50V", fp="Capacitor_SMD:C_0603_1608Metric")
    label("+24V_P", c["1"][0], c["1"][1], "up", glob=True)
    gnd(c["2"])
    q = place("Transistor_FET:2N7002", 200, y + 15, "2N7002", ref="Q1", fp="Package_TO_SOT_SMD:SOT-23",
              fields={"MPN": "2N7002"})
    label("BL_CTRL", q["3"][0], q["3"][1], "up")
    gnd(q["2"])
    label("LCD_BL_PWM", q["1"][0], q["1"][1], "left", glob=True)
    r = place("Device:R", 185, y, "100k", fp=FP_R0402, fields={"Note": "grille au repos haute : retroeclairage eteint"})
    rail(r["1"], "+3V3")
    label("LCD_BL_PWM", r["2"][0], r["2"][1], "down", glob=True)
    tp = place("Connector:TestPoint", 230, y + 5, "BL_A", ref=next_ref("TP"), fp="TestPoint:TestPoint_Pad_D1.0mm")
    label("BL_A", tp["1"][0], tp["1"][1], "down")

    # --- tactile
    y = 275
    text("J3 : tactile FT5426, FFC 6 broches 1,0 mm. Rappels I2C de 4,7k (exigés par Newhaven), uniques sur le bus I2C "
         "(tactile, élément sécurisé, capteur). TOUCH_RST# rappelé à +3V3.", 20, y - 15, 1.5)
    t = place("Connector_Generic_MountingPin:Conn_01x06_MountingPin", 120, y + 15, "FFC 6", ref="J3",
              fp="Connector_FFC-FPC:Molex_200528-0060_1x06-1MP_P1.00mm_Horizontal",
              fields={"MPN": "Molex 200528-0060 ; Newhaven conseille Molex 52271-0679 : cote contact a valider"})
    for n, net in {1: "+3V3", 2: "GND", 3: "I2C_SCL", 4: "I2C_SDA", 5: "TOUCH_INT#", 6: "TOUCH_RST#"}.items():
        x, yy = t[str(n)]
        if net in ("GND", "+3V3"):
            wire(x, yy, x - 5.08, yy)
            place("power:" + net, x - 5.08, yy, net, rot=270 if net == "GND" else 90)
        else:
            label(net, x, yy, "left", glob=True)
    gnd(t["MP"])
    for k, (net, v) in enumerate((("I2C_SCL", "4.7k"), ("I2C_SDA", "4.7k"), ("TOUCH_INT#", "10k"), ("TOUCH_RST#", "10k"))):
        r = place("Device:R", 160 + 12 * k, y + 5, v, fp=FP_R0402)
        rail(r["1"], "+3V3")
        label(net, r["2"][0], r["2"][1], "down", glob=True)
    cap(20, y + 25, "100n", "+3V3", near="J3 broche 1")
    return "J2, J3, U11"
