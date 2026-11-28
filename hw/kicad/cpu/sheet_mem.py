# Feuille 3 « Mémoires » de la carte CPU. Incluse par gen_schema_cpu.py (exec dans son
# espace de noms, après sheet_alim.py dont elle réutilise pin_net).
#
# Sources :
#   - SDRAM ISSI IS42S16160J (rév. C3, 07/2019), « 54 pin TSOP - Type II for x16 » ; le symbole KiCad
#     Memory_RAM:MT48LC16M16A2TG a été recoupé broche par broche (54/54) avec ce tableau ;
#   - Flash Macronix MX25LM51245G (PM2357 rév. 1.1), §3 « 16-PIN SOP (300mil) » ;
#   - FRAM Fujitsu MB85RS2MTA, symbole KiCad Memory_NVRAM:MB85RS2MTAPNF ;
#   - schéma EK-RA8D1 (D018942_04_V0310) pages 14 et 16 : 33 ohm en série sur les adresses SDRAM et
#     sur les données OSPI, rappels de 10 kohm sur CS#, RESET# et DQS de la Flash, découplage
#     SDRAM 7 x 100 nF + 10 uF.

SDRAM_DIRECT = {2: "DQ0", 4: "DQ1", 5: "DQ2", 7: "DQ3", 8: "DQ4", 10: "DQ5", 11: "DQ6", 13: "DQ7",
                42: "DQ8", 44: "DQ9", 45: "DQ10", 47: "DQ11", 48: "DQ12", 50: "DQ13", 51: "DQ14", 53: "DQ15",
                15: "DQM0", 39: "DQM1", 16: "WE", 17: "CAS", 18: "RAS", 19: "SDCS", 37: "CKE", 38: "SDCLK"}
SDRAM_SERIES = {23: "A0", 24: "A1", 25: "A2", 26: "A3", 29: "A4", 30: "A5", 31: "A6", 32: "A7", 33: "A8",
                34: "A9", 22: "A10", 35: "A11", 36: "A12", 20: "BA0", 21: "BA1"}
SDRAM_VDD = (1, 14, 27, 3, 9, 43, 49)
SDRAM_VSS = (28, 41, 54, 6, 12, 46, 52)


def rpack(x, y, pairs, value="33", note=""):
    """Réseau de 4 résistances : pairs = [(net côté MCU, net côté mémoire), ...] (None = libre)."""
    p = place("Device:R_Pack04", x, y, value, fp="Resistor_SMD:R_Array_Convex_4x0402",
              fields={"Note": note} if note else None)
    for k, pr in enumerate(pairs):
        top, bot = str(8 - k), str(1 + k)       # 8-1, 7-2, 6-3, 5-4
        if pr is None:
            noconnect(*p[top])
            noconnect(*p[bot])
            continue
        label(pr[0], p[top][0], p[top][1], "up", glob=True)
        label(pr[1], p[bot][0], p[bot][1], "down")


def build_mem():
    text("Mémoires de la carte CPU : SDRAM 32 Mo (tampons d'image), Flash octale 64 Mo (images A/B du firmware), FRAM 256 Ko "
         "(configuration, compteurs, journaux).", 20, 20, 2)

    # --- SDRAM
    text("U8 IS42S16160J-7TLI : SDRAM 16 M x 16, 143 MHz, utilisée à 120 MHz (BCLK). Bus dédié : pas de commutateur de bus "
         "comme sur le kit. 33 ohm en série sur A0-A12 et BA0-BA1, au plus près du RA8D1 (kit page 16).", 20, 40, 1.5)
    u = place("Memory_RAM:MT48LC16M16A2TG", 150, 120, "IS42S16160J-7TLI", ref="U8",
              fp="Package_SO:TSOP-II-54_22.2x10.16mm_P0.8mm",
              fields={"MPN": "IS42S16160J-7TLI (brochage JEDEC identique au MT48LC16M16A2TG)"})
    done = set()                                 # broches d'alimentation empilées : un seul symbole par point
    for n, (x, y) in u.items():
        n = int(n)
        side = "left" if x < 150 else "right"
        if n in SDRAM_DIRECT:
            label("SDRAM_" + SDRAM_DIRECT[n], x, y, side, glob=True)
        elif n in SDRAM_SERIES:
            label("SDRAM_R_" + SDRAM_SERIES[n], x, y, side)
        elif n in SDRAM_VDD or n in SDRAM_VSS:
            if (x, y) not in done:               # broches en haut (VDD, VDDQ) et en bas (VSS, VSSQ) du boîtier
                done.add((x, y))
                place("power:+3V3" if n in SDRAM_VDD else "power:GND", x, y, "+3V3" if n in SDRAM_VDD else "GND")
        else:
            noconnect(x, y)                      # broche 40 : NC
    names = list(SDRAM_SERIES.values())
    for k in range(4):
        grp = names[4 * k:4 * k + 4]
        pairs = [("SDRAM_" + s, "SDRAM_R_" + s) for s in grp] + [None] * (4 - len(grp))
        rpack(40 + 20 * k, 75, pairs, note="33 ohm, au plus pres du RA8D1")
    text("Découplage SDRAM : 1 x 100 nF par broche VDD / VDDQ, au plus près, + 10 uF.", 20, 205, 1.5)
    for k, pin in enumerate(SDRAM_VDD):
        cap(20 + 10 * k, 220, "100n", "+3V3", near="broche %d de U8" % pin)
    cap(20 + 10 * len(SDRAM_VDD), 220, "10u", "+3V3", fp="Capacitor_SMD:C_0805_2012Metric", near="U8")

    # --- Flash octale
    text("U9 MX25LM51245GMI00 : Flash NOR octale 512 Mbit en SOP-16 300 mil (soudures visibles, sans radiographie). "
         "OPI DTR à 100 MHz (OCTASPICLK). 33 ohm en série sur SCLK et SIO0-7 ; rappels 10k sur CS#, RESET# et DQS (kit page 14).",
         20, 255, 1.5)
    f = place("ECU_CPU:MX25LM51245GMI", 150, 300, "MX25LM51245GMI00", ref="U9", fp="Package_SO:SOIC-16W_7.5x10.3mm_P1.27mm",
              fields={"MPN": "MX25LM51245GMI00"})
    for num, net, side, gl in (("2", "+3V3", "left", False), ("11", "+3V3", "left", False), ("6", "GND", "left", False),
                               ("10", "GND", "left", False), ("7", "OSPI_CS0", "left", True), ("16", "OSPI_R_SCLK", "left", False),
                               ("3", "OSPI_RESET", "left", True), ("13", "OSPI_DQS", "left", True)):
        x, yy = f[num]
        if net in ("+3V3", "GND"):
            wire(x, yy, x - 5.08, yy)
            place("power:" + net, x - 5.08, yy, net, rot=90 if net == "+3V3" else 270)
        else:
            label(net, x, yy, side, glob=gl)
    for k in range(8):
        num = {0: "15", 1: "8", 2: "9", 3: "1", 4: "14", 5: "5", 6: "12", 7: "4"}[k]
        label("OSPI_R_SIO%d" % k, f[num][0], f[num][1], "right")
    rpack(40, 285, [("OSPI_SIO%d" % k, "OSPI_R_SIO%d" % k) for k in range(4)], note="33 ohm, au plus pres du RA8D1")
    rpack(60, 285, [("OSPI_SIO%d" % k, "OSPI_R_SIO%d" % k) for k in range(4, 8)], note="33 ohm, au plus pres du RA8D1")
    r = place("Device:R", 85, 285, "33", fp=FP_R0402, fields={"Note": "serie SCLK, au plus pres du RA8D1"})
    label("OSPI_SCLK", r["1"][0], r["1"][1], "up", glob=True)
    label("OSPI_R_SCLK", r["2"][0], r["2"][1], "down")
    for k, net in enumerate(("OSPI_CS0", "OSPI_RESET", "OSPI_DQS")):
        r = place("Device:R", 220 + 12 * k, 285, "10k", fp=FP_R0402)
        rail(r["1"], "+3V3")
        label(net, r["2"][0], r["2"][1], "down", glob=True)
    cap(20, 330, "100n", "+3V3", near="VCC broche 2 de U9")
    cap(30, 330, "100n", "+3V3", near="VCC broche 11 de U9")
    cap(40, 330, "1u", "+3V3", fp="Capacitor_SMD:C_0603_1608Metric", near="U9")

    # --- FRAM
    text("U10 MB85RS2MTA : FRAM SPI 2 Mbit, 3,3 V. CS# rappelé à VCC (désélectionnée pendant le reset) ; WP# et HOLD# au repos haut.",
         20, 360, 1.5)
    m = place("Memory_NVRAM:MB85RS2MTAPNF", 150, 390, "MB85RS2MTAPNF", ref="U10", fp="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
              fields={"MPN": "MB85RS2MTAPNF-G-BDERE1"})
    for num, net, side, gl in (("1", "FRAM_CS#", "left", True), ("2", "FRAM_MISO", "right", True), ("5", "FRAM_MOSI", "left", True),
                               ("6", "FRAM_SCK", "left", True), ("3", "FRAM_WP#", "left", False), ("7", "FRAM_HOLD#", "left", False),
                               ("8", "+3V3", "", False), ("4", "GND", "", False)):
        pin_net(m, num, net, "left" if m[num][0] < 150 else "right", glob=gl)
    for k, (net, gl) in enumerate((("FRAM_CS#", True), ("FRAM_WP#", False), ("FRAM_HOLD#", False))):
        r = place("Device:R", 200 + 12 * k, 380, "10k", fp=FP_R0402)
        rail(r["1"], "+3V3")
        label(net, r["2"][0], r["2"][1], "down", glob=gl)
    cap(20, 395, "100n", "+3V3", near="VDD de U10")
    return "U8 a U10"
