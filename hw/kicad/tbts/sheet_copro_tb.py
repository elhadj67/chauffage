# Carte TBTS, feuille 2 « Co-processeur » : RA4E2 (co-processeur n°1).
# Affectation par nom de port (tableau 1.15 de R01DS0438, lu par hw/calc/ra4e2_pins.py) :
#   SPI (RSPI A, groupe _A) : RSPCKA P302, MOSIA P207, MISOA P206 -> 2 x ADS124S08 et DAC80504
#   CS : ADC1 P301 (SSLA0), ADC2 P303, DAC P304 ; DRDY : ADC1 P400 (IRQ0), ADC2 P401 (IRQ5) ; RESET des ADC P402
#   I2C (IIC0 groupe _B) : SCL P408, SDA P407 -> 2 x TCA6424A ; RESET des expandeurs P409
#   Multiplexeurs TMUX1208 : frontal A sur P100..P103 (A0, A1, A2, EN), frontal B sur P104..P107
#   Entrées TOR : DI1..DI4 sur P004, P005, P006, P008 (IRQ : comptage S0) ; DI5..DI16 sur P013 P014 P015 P500 P111 P112
#                 P113 P410 P411 P205 P208 P200 (P200 : entrée seule, convient)
#   Relecture des sorties 0-10 V : AN000..AN002, AN007 (P000, P001, P002, P003)
#   Chien de garde : WDI P403, SET1 P109? non (CAN) -> premier port libre ; LED d'état : port libre suivant.
exec(open(os.path.join(HERE, "..", "copro_ra4e2.py"), encoding="utf-8").read())
import sys
sys.path.insert(0, os.path.join(HERE, "..", "..", "calc"))
from ra4e2_pins import pins as _ra4e2_pins

TB_PORTS = {"P302": "SPI_SCK", "P207": "SPI_MOSI", "P206": "SPI_MISO", "P301": "ADC1_CS#", "P303": "ADC2_CS#", "P304": "DAC_CS#",
            "P400": "ADC1_DRDY#", "P401": "ADC2_DRDY#", "P402": "ADC_RST#", "P408": "I2C_SCL", "P407": "I2C_SDA", "P409": "EXP_RST#",
            "P100": "MUXA_A0", "P101": "MUXA_A1", "P102": "MUXA_A2", "P103": "MUXA_EN", "P104": "MUXB_A0", "P105": "MUXB_A1",
            "P106": "MUXB_A2", "P107": "MUXB_EN", "P004": "DI1", "P005": "DI2", "P006": "DI3", "P008": "DI4",
            "P013": "DI5", "P014": "DI6", "P015": "DI7", "P500": "DI8", "P111": "DI9", "P112": "DI10", "P113": "DI11",
            "P410": "DI12", "P411": "DI13", "P205": "DI14", "P208": "DI15", "P200": "DI16",
            "P000": "AO_FB1", "P001": "AO_FB2", "P002": "AO_FB3", "P003": "AO_FB4", "P403": "COP_WDI"}


def build_copro_tb():
    text("Co-processeur n°1 (RA4E2) : 16 entrées universelles (2 x ADS124S08), 16 entrées TOR (dont 4 en comptage), 4 sorties 0-10 V "
         "(DAC80504) avec relecture ; replis des sorties 0-10 V si la CPU se tait.", 15, 15, 1.5)
    pl = _ra4e2_pins(os.path.join(HERE, "..", "..", "calc", "datasheets", "ra4e2_ds.txt"))
    byport = {p["name"]: str(n) for n, p in pl.items()}
    assign = {byport[port]: net for port, net in TB_PORTS.items()}
    used = set(assign) | set(COPRO_FIXED)
    free = [str(n) for n, p in sorted(pl.items()) if re.fullmatch(r"P\d{3}", p["name"]) and str(n) not in used]
    print("ports libres :", [pl[int(n)]["name"] for n in free])
    assign[free[0]] = "COP_WDT_SET1"
    assign[free[1]] = "COP_LED"
    copro(assign, 60, 30)
    pull(250, 60, "I2C_SCL", "+3V3", "4.7k", glob=True)
    pull(262, 60, "I2C_SDA", "+3V3", "4.7k", glob=True)
    pull(274, 60, "ADC_RST#", "+3V3", "10k", glob=True)
    pull(286, 60, "EXP_RST#", "GND", "10k", glob=True)          # expandeurs en reset (interrupteurs ouverts) tant que le RA4E2 n'a pas démarré
    for k, cs in enumerate(("ADC1_CS#", "ADC2_CS#", "DAC_CS#")):
        pull(298 + 12 * k, 60, cs, "+3V3", "10k", glob=True)
    text("WDT SET1 sur %s, LED d'état sur %s (premiers ports libres)." % (pl[int(free[0])]["name"], pl[int(free[1])]["name"]), 250, 45, 1.27)
    return "RA4E2, TPS3431, TCAN1044AV"
