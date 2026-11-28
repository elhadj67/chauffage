# Carte TBTS, feuille 6 « Sorties 0-10 V » : DAC80504 (4 voies 16 bits, référence interne 2,5 V, gain 2 -> 0-5 V) puis
# OPA2197 alimentés en +24 V, gain non inverseur 2 -> 0-10 V, 10 mA. Protection contre un 24 V AC branché par erreur :
# 47 ohm + fusible réarmable 50 mA en série, TVS SMAJ15CA. Relecture de chaque borne par le co-processeur
# (33k / 10k -> AO_FBk sur AN000..AN007 : 10 V -> 2,33 V).
# Le symbole KiCad DAC80504 est repris tel quel ; brochage à recouper avec la fiche TI SLASEL9 avant routage.


def build_ao():
    text("4 sorties 0-10 V : DAC80504 (0-5 V) -> OPA2197 gain 2 (alimentation +24V) -> protection -> bornes AO1 à AO4, relues par l'ADC "
         "du co-processeur.", 15, 15, 1.5)
    d = place("Analog_DAC:DAC80504", 60, 70, "DAC80504ZRTER", ref=next_ref("U"),
              fp="Package_DFN_QFN:Texas_RTE0016D_WQFN-16-1EP_3x3mm_P0.5mm_EP0.8x0.8mm_ThermalVias", fields={"MPN": "DAC80504ZRTER"})
    hook(d, 60, {"1": "DAC_REF", "2": "DAC_OUT1", "3": "DAC_OUT2", "4": "DAC_OUT3", "5": "DAC_OUT4", "6": "GND", "7": "+5V",
                 "8": "+5V", "9": "GND", "10": "GND", "11": "GND", "12": "DAC_CS#", "13": "SPI_SCK", "14": "SPI_MOSI", "15": None,
                 "16": "+3V3", "17": "GND"}, globs=("DAC_CS#", "SPI_SCK", "SPI_MOSI"))
    text("GAIN = 1 (VDD) : gain de sortie 2 ; RSTSEL = 0 : remise à zéro des sorties ; REFDIV = 0 ; LDAC = 0 (mise à jour immédiate) "
         "(à confirmer sur la fiche TI).", 15, 110, 1.27)
    cap(25, 125, "100n", "+5V", near="VDD du DAC"); cap(35, 125, "100n", "+3V3", near="VIO du DAC")
    capn(45, 125, "150n", "DAC_REF", near="REF du DAC")
    for k in range(4):
        x, y = 140 + 120 * (k % 2), 60 + 120 * (k // 2)
        if k % 2 == 0:
            ref_u = next_ref("U")                 # un OPA2197 (2 amplis) pour 2 voies
        unit = 1 + (k % 2)
        a = place("Amplifier_Operational:OPA2197xD", x, y, "OPA2197ID", ref=ref_u, unit=unit, fp="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
                  fields={"MPN": "OPA2197IDR (36 V)"})
        inn, out = ("2", "1") if unit == 1 else ("6", "7")
        inp = "3" if unit == 1 else "5"
        label("DAC_OUT%d" % (k + 1), a[inp][0], a[inp][1], "left")
        label("AO%d_FBN" % (k + 1), a[inn][0], a[inn][1], "left")
        label("AO%d_INT" % (k + 1), a[out][0], a[out][1], "right")
        if k % 2 == 1:
            p = place("Amplifier_Operational:OPA2197xD", x + 50, y, "OPA2197ID", ref=ref_u, unit=3, fp="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm")
            label("+24V", p["8"][0], p["8"][1], "up", glob=True); gnd(p["4"])
            c = place("Device:C", x + 65, y, "100n 50V", fp="Capacitor_SMD:C_0603_1608Metric")
            label("+24V", c["1"][0], c["1"][1], "up", glob=True); gnd(c["2"])
        def rr(xx, yy, val, n1, n2, fp=FP_R0402, note=None, g1=False, g2=False):
            r = place("Device:R", xx, yy, val, fp=fp, fields={"Note": note} if note else None)
            label(n1, r["1"][0], r["1"][1], "up", glob=g1); label(n2, r["2"][0], r["2"][1], "down", glob=g2)
        rr(x + 20, y + 25, "10k 0.1%", "AO%d_OUTP" % (k + 1), "AO%d_FBN" % (k + 1), note="contre-reaction prise apres la resistance serie")
        r = place("Device:R", x + 20, y + 45, "10k 0.1%", fp=FP_R0402); label("AO%d_FBN" % (k + 1), r["1"][0], r["1"][1], "up"); gnd(r["2"])
        rr(x + 35, y + 25, "47", "AO%d_INT" % (k + 1), "AO%d_OUTP" % (k + 1), fp="Resistor_SMD:R_0805_2012Metric")
        f = place("Device:Polyfuse", x + 50, y + 25, "50mA", fp="Fuse:Fuse_1206_3216Metric", fields={"MPN": "CTP 50 mA 60 V"})
        label("AO%d_OUTP" % (k + 1), f["1"][0], f["1"][1], "up"); label("AO%d" % (k + 1), f["2"][0], f["2"][1], "down", glob=True)
        tv = place("Device:D_TVS", x + 65, y + 35, "SMAJ15CA", fp="Diode_SMD:D_SMA", rot=90, fields={"MPN": "SMAJ15CA"})
        label("AO%d" % (k + 1), tv["1"][0], tv["1"][1], "up", glob=True); gnd(tv["2"])
        rr(x + 80, y + 25, "33k", "AO%d" % (k + 1), "AO_FB%d" % (k + 1), g1=True, g2=True)
        r = place("Device:R", x + 80, y + 45, "10k", fp=FP_R0402); label("AO_FB%d" % (k + 1), r["1"][0], r["1"][1], "up", glob=True); gnd(r["2"])
        c = place("Device:C", x + 90, y + 45, "100n", fp=FP_C0402); label("AO_FB%d" % (k + 1), c["1"][0], c["1"][1], "up", glob=True); gnd(c["2"])
    return "DAC80504, 2 x OPA2197"
