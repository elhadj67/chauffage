# Carte de façade (2 couches, en L, au dos du capot-panneau) : 4 touches, codeur rotatif à poussoir, 4 voyants.
# Reliée à la carte CPU par J1 (embase 2 x 10 au pas de 1,27 mm), même brochage que J7 de la carte CPU
# (cpu/sheet_svc.py). Les rappels et filtres des entrées sont sur la carte CPU.
# Voyants : MOSFET 2N7002 à la masse, commandés par le RA8D1 (1 = allumé). Les ports P009-P011/P014 du RA8D1 sont
# limités à 2 mA (domaine AVCC0, R01UH0995 tableau 60.6) : ils ne fournissent que la charge de grille.

CONN = {1: "+3V3", 2: "+3V3", 3: "GND", 4: "GND", 5: "KEY1_F", 6: "KEY2_F", 7: "KEY3_F", 8: "KEY4_F",
        9: "ENC_A_F", 10: "ENC_B_F", 11: "ENC_SW_F", 12: "GND", 13: "LED_RUN", 14: "LED_ALARM", 15: "LED_BUS",
        16: "LED_FAULT", 17: "GND", 18: "GND", 19: None, 20: "GND"}
LEDS = (("LED_RUN", "Marche", "vert", "150"), ("LED_ALARM", "Alarme", "rouge", "270"),
        ("LED_BUS", "Bus", "jaune", "270"), ("LED_FAULT", "Défaut", "rouge", "270"))


def build_facade():
    text("Carte de façade : touches Menu, Retour, Acquit, Info ; codeur rotatif à poussoir ; voyants Marche, Alarme, Bus, Défaut "
         "(guides de lumière). Liaison J1 vers J7 de la carte CPU.", 15, 15, 1.5)
    j = place("Connector_Generic:Conn_02x10_Odd_Even", 40, 60, "CPU", ref="J1",
              fp="Connector_PinHeader_1.27mm:PinHeader_2x10_P1.27mm_Vertical_SMD",
              fields={"MPN": "Harwin M50-3601042 (male 2 x 10, 1,27 mm, CMS, broches 3 mm), accouplee a J7 de la CPU (M50-3101045) : 6,18 mm entre cartes"})
    hook(j, 40, {str(k): v for k, v in CONN.items()})
    for k, n in enumerate(("+3V3", "GND")):             # alimentée par la carte CPU via J1
        place("power:" + n, 15 + 20 * k, 100, n); wire(15 + 20 * k, 100, 22.62 + 20 * k, 100)
        place("power:PWR_FLAG", 22.62 + 20 * k, 100, "PWR_FLAG")
    cap(15, 85, "10u", "+3V3", fp="Capacitor_SMD:C_0805_2012Metric", near="J1")
    cap(25, 85, "100n", "+3V3", near="J1")

    # touches
    text("Touches : contact vers 0 V (rappel et filtre sur la carte CPU). Hauteur des poussoirs à adapter aux capuchons du panneau.",
         90, 30, 1.27)
    for k, (net, nom) in enumerate((("KEY1_F", "MENU"), ("KEY2_F", "RETOUR"), ("KEY3_F", "ACQUIT"), ("KEY4_F", "INFO"))):
        sw = place("Switch:SW_Push", 100 + 22 * k, 45, nom, ref="SW%d" % (k + 1), fp="Button_Switch_SMD:SW_SPST_TL3342",
                   fields={"MPN": "E-Switch TL3342 (ou equivalent, course et hauteur selon le panneau)"})
        label(net, sw["1"][0], sw["1"][1], "left")
        gnd(sw["2"])

    # codeur
    e = place("Device:RotaryEncoder_Switch", 110, 80, "PEC11R", ref="SW5",
              fp="Rotary_Encoder:RotaryEncoder_Alps_EC11E-Switch_Vertical_H20mm",
              fields={"MPN": "Bourns PEC11R-4215F-S0024 (ou Alps EC11E), 24 crans, poussoir"})
    for num, net in (("A", "ENC_A_F"), ("B", "ENC_B_F"), ("C", "GND"), ("S1", "ENC_SW_F"), ("S2", "GND")):
        x, y = e[num]
        if net == "GND":
            gnd((x, y))
        else:
            label(net, x, y, "left" if x < 110 else "right")

    # voyants
    text("Voyants : 3,3 V -> R -> LED -> 2N7002 -> 0 V ; environ 5 mA (R à ajuster à la luminosité derrière les guides de lumière). "
         "Rappel 100k sur la grille : éteint pendant le reset.", 15, 115, 1.27)
    for k, (net, nom, coul, rv) in enumerate(LEDS):
        x = 25 + 30 * k
        r = place("Device:R", x, 130, rv, fp="Resistor_SMD:R_0603_1608Metric")
        rail(r["1"], "+3V3")
        label("LEDA_%d" % (k + 1), r["2"][0], r["2"][1], "down")
        d = place("Device:LED", x, 145, coul, fp="LED_SMD:LED_0603_1608Metric", fields={"MPN": "LED %s 0603 (%s)" % (coul, nom)})
        label("LEDA_%d" % (k + 1), d["2"][0], d["2"][1], "up")       # anode (broche 2)
        label("LEDK_%d" % (k + 1), d["1"][0], d["1"][1], "down")     # cathode
        q = place("Transistor_FET:2N7002", x + 10, 160, "2N7002", fp="Package_TO_SOT_SMD:SOT-23")
        label("LEDK_%d" % (k + 1), q["3"][0], q["3"][1], "up")
        gnd(q["2"])
        label(net, q["1"][0], q["1"][1], "left")
        rp = place("Device:R", x - 8, 172, "100k", fp="Resistor_SMD:R_0402_1005Metric")
        label(net, rp["1"][0], rp["1"][1], "up")
        gnd(rp["2"])
    return "J1, SW1 a SW5, 4 voyants"
