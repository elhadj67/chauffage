# Carte TBTS, feuilles 3 et 4 « Entrées universelles » : 2 x le frontal UI-8 de hw/UI8_SPEC.md (schéma §2, composants §3 et §4,
# affectation de l'ADS124S08 §4). Une seule masse GND, tracée en étoile au pied de l'ADS124S08 (UI8_SPEC §7).
#
# Par voie k : IN+k -> CTP 50 mA -> INF_k (TVS SMBJ33CA vers 0 V)
#   INF_k -> R_FORCE 2k2 1 W -> FRC_k -> entrée k du TMUX1208 (source de courant IDAC1) ; BAT54S vers AVDD / 0 V
#   INF_k -> R_SENSE 10k 0,1 % -> SNS_k -> 1k -> AIN_k (10 nF C0G, BAT54S) ; SNS_k -> S_DIV -> 3k32 -> 0 V
#   INF_k -> R_PU 10k 0,1 % -> PU_k -> S_PU -> REFOUT ; INF_k -> R_SH 100 1 W -> SH_k -> MOSFET Q_SH -> 0 V
#   IN-k -> bus COM -> R_REF 5k11 0,05 % 5 ppm -> 0 V (Kelvin : REFP0 au haut, REFN0 au bas)
# Commande : S_PU, S_DIV, Q_SH par le TCA6424A (3 bits par voie) ; TMUX1208 (A0..A2, EN) par le co-processeur.

def _ui(f, ch0):
    """f = 'A' ou 'B' ; voies ch0+1 à ch0+8."""
    text("Frontal %s : entrées universelles %d à %d (hw/UI8_SPEC.md). ADS124S08 AVDD 5 V, DVDD/IOVDD 3,3 V ; TMUX1208 ; 4 x TMUX1511 ; "
         "TCA6424A (adresse %s)." % (f, ch0 + 1, ch0 + 8, "0x22" if f == "A" else "0x23"), 15, 15, 1.5)
    adc_cs, drdy = ("ADC1_CS#", "ADC1_DRDY#") if f == "A" else ("ADC2_CS#", "ADC2_DRDY#")
    com, rlo, idac = "COM_" + f, "RREF_LO_" + f, "IDAC_" + f
    # --- ADS124S08
    a = place("ECU_CPU:ADS124S08IPBS", 320, 70, "ADS124S08IPBSR", ref=next_ref("U"), fp="Package_QFP:TQFP-32_5x5mm_P0.5mm",
              fields={"MPN": "ADS124S08IPBSR"})
    m = {"26": "+5V", "16": "+3V3", "15": "+3V3", "1": "GND", "22": com, "21": "REFOUT_" + f, "20": "AUX24_DIAG_" + f, "19": idac,
         "9": adc_cs, "11": "SPI_SCK", "10": "SPI_MOSI", "12": "SPI_MISO", "13": drdy, "8": "GND", "18": "ADC_RST#", "17": "GND",
         "30": com, "29": rlo, "23": "REFOUT_" + f, "24": "GND", "25": None, "27": "GND", "28": "GND", "14": "GND"}
    for k, pin in enumerate(("7", "6", "5", "4", "3", "2", "32", "31")):
        m[pin] = "AIN%d_%s" % (k, f)
    hook(a, 320, m, globs=(adc_cs, drdy, "SPI_SCK", "SPI_MOSI", "SPI_MISO", "ADC_RST#", com))
    cap(280, 120, "330n", "+5V", near="AVDD de l'ADS124S08"); cap(290, 120, "100n", "+3V3", near="DVDD"); cap(300, 120, "100n", "+3V3", near="IOVDD")
    capn(310, 120, "1u", "REFOUT_" + f, near="REFOUT -> REFCOM")
    # R_REF (Kelvin) et diagnostic
    r = place("Device:R", 360, 120, "5.11k 0.05%", fp="Resistor_SMD:R_0805_2012Metric",
              fields={"MPN": "couche mince 5,11 kohm 0,05 % 5 ppm/K (ex. Vishay PTN0805)", "Note": "cablage Kelvin : REFP0 au haut, REFN0 au bas"})
    label(com, r["1"][0], r["1"][1], "up", glob=True); label(rlo, r["2"][0], r["2"][1], "down")
    g0 = place("Device:R", 375, 135, "0", fp=FP_R0402, fields={"Note": "point de masse etoile (pied de R_REF)"})
    label(rlo, g0["1"][0], g0["1"][1], "up"); gnd(g0["2"])
    if f == "A":
        r = place("Device:R", 390, 110, "150k", fp=FP_R0402); label("+24V", r["1"][0], r["1"][1], "up", glob=True)
        label("AUX24_DIAG_" + f, r["2"][0], r["2"][1], "down")
        r = place("Device:R", 390, 125, "10k", fp=FP_R0402); label("AUX24_DIAG_" + f, r["1"][0], r["1"][1], "up"); gnd(r["2"])
    else:
        r = place("Device:R", 390, 120, "10k", fp=FP_R0402, fields={"Note": "AIN10 du frontal B : inutilise, a 0 V"})
        label("AUX24_DIAG_" + f, r["1"][0], r["1"][1], "up"); gnd(r["2"])
    # --- TMUX1208 (source de courant vers la voie)
    mx = place("Analog_Switch:TMUX1208PW", 320, 175, "TMUX1208PWR", ref=next_ref("U"), fp="Package_SO:TSSOP-16_4.4x5mm_P0.65mm",
               fields={"MPN": "TMUX1208PWR"})
    mm = {"13": "+5V", "3": "GND", "14": "GND", "8": idac, "1": "MUX%s_A0" % f, "16": "MUX%s_A1" % f, "15": "MUX%s_A2" % f,
          "2": "MUX%s_EN" % f}
    for k, pin in enumerate(("4", "5", "6", "7", "12", "11", "10", "9")):
        mm[pin] = "FRC%d_%s" % (k, f)
    hook(mx, 320, mm, globs=tuple("MUX%s_%s" % (f, s) for s in ("A0", "A1", "A2", "EN")))
    cap(350, 190, "100n", "+5V", near="VDD du TMUX1208")
    # --- TCA6424A (3 bits par voie : S_PU, S_DIV, Q_SH)
    ex = place("ECU_CPU:TCA6424ARGJ", 420, 175, "TCA6424ARGJR", ref=next_ref("U"), fp="Package_DFN_QFN:QFN-32-1EP_5x5mm_P0.5mm_EP3.45x3.45mm",
               fields={"MPN": "TCA6424ARGJR"})
    me = {"31": "+3V3", "27": "+5V", "29": "I2C_SCL", "30": "I2C_SDA", "32": None, "28": "EXP_RST#", "26": "GND" if f == "A" else "+5V",
          "25": "GND", "33": "GND"}
    bits = []
    for k in range(8):
        bits += ["SPU%d_%s" % (k, f), "SDIV%d_%s" % (k, f), "SHG%d_%s" % (k, f)]
    for b, pin in enumerate([str(1 + i) for i in range(24)]):
        me[pin] = bits[b]
    hook(ex, 420, me, globs=("I2C_SCL", "I2C_SDA", "EXP_RST#"))
    cap(450, 200, "100n", "+3V3", near="VCCI"); cap(460, 200, "100n", "+5V", near="VCCP")
    # --- 4 x TMUX1511 : S_PU (D -> PU_k, S -> REFOUT) et S_DIV (D -> SNS_k, S -> DIV_k)
    for d in range(4):
        sw = place("ECU_CPU:TMUX1511PW", 250 + 55 * d, 245, "TMUX1511PWR", ref=next_ref("U"), fp="Package_SO:TSSOP-14_4.4x5mm_P0.65mm",
                   fields={"MPN": "TMUX1511PWR"})
        k0, k1 = 2 * d, 2 * d + 1
        hook(sw, 250 + 55 * d, {"14": "+5V", "7": "GND",
                                "1": "SPU%d_%s" % (k0, f), "2": "REFOUT_" + f, "3": "PU%d_%s" % (k0, f),
                                "4": "SDIV%d_%s" % (k0, f), "5": "DIV%d_%s" % (k0, f), "6": "SNS%d_%s" % (k0, f),
                                "10": "SPU%d_%s" % (k1, f), "9": "REFOUT_" + f, "8": "PU%d_%s" % (k1, f),
                                "13": "SDIV%d_%s" % (k1, f), "12": "DIV%d_%s" % (k1, f), "11": "SNS%d_%s" % (k1, f)})
        cap(250 + 55 * d, 275, "100n", "+5V", near="VDD du TMUX1511")
    # --- voies
    for k in range(8):
        ch = ch0 + k + 1
        x, y = 20 + (k % 4) * 58, 60 + (k // 4) * 150
        text("Voie UI%d" % ch, x, y - 8, 1.5)
        net = lambda s: "%s%d_%s" % (s, k, f)
        fu = place("Device:Polyfuse", x + 5, y + 5, "50mA", fp="Fuse:Fuse_1206_3216Metric", fields={"MPN": "CTP 50 mA 60 V (ex. Bourns MF-NSMF005)"})
        label("UI%d_P" % ch, fu["1"][0], fu["1"][1], "up", glob=True); label(net("INF"), fu["2"][0], fu["2"][1], "down")
        tv = place("Device:D_TVS", x + 15, y + 15, "SMBJ33CA", fp="Diode_SMD:D_SMB", rot=90)
        label(net("INF"), tv["1"][0], tv["1"][1], "up"); gnd(tv["2"])
        def rr(xx, yy, val, n1, n2, fp=FP_R0402, mpn=None):
            r = place("Device:R", xx, yy, val, fp=fp, fields={"MPN": mpn} if mpn else None)
            label(n1, r["1"][0], r["1"][1], "up"); label(n2, r["2"][0], r["2"][1], "down")
        rr(x + 25, y + 15, "2.2k 1W", net("INF"), net("FRC"), "Resistor_SMD:R_2512_6332Metric", "2,2 kohm 1 W tenue impulsionnelle")
        rr(x + 35, y + 15, "10k 0.1%", net("INF"), net("SNS"), "Resistor_SMD:R_1206_3216Metric", "10 kohm 0,1 % 25 ppm")
        rr(x + 45, y + 15, "10k 0.1%", net("INF"), net("PU"), "Resistor_SMD:R_1206_3216Metric", "10 kohm 0,1 % 0,25 W")
        rr(x + 55, y + 15, "100 1W", net("INF"), net("SH"), "Resistor_SMD:R_2512_6332Metric", "100 ohm 0,1 % 1 W (tenue >= 1 J a valider)")
        rr(x + 35, y + 45, "1k", net("SNS"), "AIN%d_%s" % (k, f), "Resistor_SMD:R_0603_1608Metric")
        capn(x + 45, y + 55, "10n C0G", "AIN%d_%s" % (k, f), fp="Capacitor_SMD:C_0603_1608Metric")
        rr(x + 25, y + 45, "3.32k 0.1%", net("DIV"), "GND_DIV%d_%s" % (k, f), "Resistor_SMD:R_0805_2012Metric", "3,32 kohm 0,1 % 25 ppm")
        g1 = place("Device:R", x + 25, y + 70, "0", fp=FP_R0402); label("GND_DIV%d_%s" % (k, f), g1["1"][0], g1["1"][1], "up"); gnd(g1["2"])
        for j, n in enumerate((net("FRC"), "AIN%d_%s" % (k, f))):
            # repères fixes D41 à D72 (après les TVS et diodes D1-D40) : la numérotation des autres diodes ne bouge pas
            dd = place("Diode:BAT54S", x + 10 + 20 * j, y + 95, "BAT54S", ref="D%d" % (41 + (16 if f == "B" else 0) + 2 * k + j),
                       fp="Package_TO_SOT_SMD:SOT-23", fields={"MPN": "BAT54S"})
            gnd(dd["1"]); rail(dd["2"], "+5V"); label(n, dd["3"][0], dd["3"][1], "right")
        q = place("Transistor_FET:2N7002", x + 50, y + 95, "MOSFET 60V", fp="Package_TO_SOT_SMD:SOT-23",
                  fields={"MPN": "MOSFET N 60 V, Rds(on) <= 60 mohm a Vgs 4,5 V (a choisir)"})
        label(net("SH"), q["3"][0], q["3"][1], "up"); gnd(q["2"]); label(net("SHG"), q["1"][0], q["1"][1], "left")
        pull(x + 40, y + 115, net("SHG"), "GND", "100k")
    return "ADS124S08, TMUX1208, TCA6424A, 4 x TMUX1511, 8 voies"


def build_ui_a():
    return _ui("A", 0)


def build_ui_b():
    return _ui("B", 8)
