# Feuille 6 « Façade et service » de la carte CPU. Incluse par gen_schema_cpu.py (exec dans son espace de noms,
# après sheet_com.py dont elle réutilise hook, pull, capn).
#
#   - J7 : connecteur carte-à-carte vers la carte de façade (hw/COFFRET_SPEC.md §4.1 : 2 x 10 contacts, 6,5 mm entre cartes) :
#     4 touches, codeur rotatif (A, B, poussoir), 4 voyants. Les voyants sont commandés par des MOSFET sur la carte de
#     façade (niveau 1 = allumé) : P009-P011 et P014 sont des ports du domaine AVCC0, limités à 2 mA (R01UH0995
#     tableau 60.6) et alimentés par la référence analogique +3.3VA : ils ne doivent pas fournir le courant des LED.
#   - J8 : console série 3,3 V (SCI1) pour la mise en route, au format de l'adaptateur CP2102 de la commande S1.
#   - BOARD_ID (P200, entrée seule) : codage de la révision par une résistance de tirage.
#   - U16 : élément sécurisé I2C, option non montée (ATECC608B ; dossier : OPTIGA Trust M ou SE050).

FACADE = {1: "+3V3", 2: "+3V3", 3: "GND", 4: "GND", 5: "KEY1", 6: "KEY2", 7: "KEY3", 8: "KEY4",
          9: "ENC_A", 10: "ENC_B", 11: "ENC_SW", 12: "GND", 13: "LED_RUN", 14: "LED_ALARM", 15: "LED_BUS",
          16: "LED_FAULT", 17: "GND", 18: "GND", 19: None, 20: "GND"}
INPUTS = ("KEY1", "KEY2", "KEY3", "KEY4", "ENC_SW", "ENC_A", "ENC_B")


def build_svc():
    text("Façade et service : liaison vers la carte de façade, console série, codage de révision, élément sécurisé (option).",
         20, 20, 2)

    # --- carte de façade
    text("J7 : carte de façade, 2 x 10 au pas de 1,27 mm (Harwin M50-3101045 + M50-3601042 sur la façade ; 6,5 mm entre cartes). "
         "Touches et poussoir actifs à 0 ; codeur en quadrature sur GPT0 ; voyants : grilles des MOSFET de la façade (1 = allumé, aucun courant pris au RA8D1 : ports AVCC0 limités à 2 mA).",
         20, 40, 1.5)
    j = place("Connector_Generic:Conn_02x10_Odd_Even", 100, 90, "FACADE", ref="J7",
              fp="Connector_PinSocket_1.27mm:PinSocket_2x10_P1.27mm_Vertical_SMD",
              fields={"MPN": "Harwin M50-3101045 (femelle 2 x 10, 1,27 mm, CMS, 4,6 mm), accouplee a J1 de la facade (M50-3601042) : 6,18 mm entre cartes"})
    # côté connecteur, les entrées sont les nets « _F » (avant filtre) ; les voyants vont directement au RA8D1
    hook(j, 100, {str(k): (v + "_F" if v in INPUTS else v) for k, v in FACADE.items()},
         globs=("LED_RUN", "LED_ALARM", "LED_BUS", "LED_FAULT"))
    text("Rappels 10k vers +3V3 et filtrage 1k / 10 nF (~10 us) sur chaque entrée, au plus près de J7 : anti-rebond complété par logiciel "
         "et filtre numérique du GPT pour le codeur.", 150, 55, 1.27)
    for k, net in enumerate(INPUTS):
        x = 160 + 15 * k
        pull(x, 75, net + "_F", "+3V3", "10k")
        r = place("Device:R", x, 95, "1k", fp=FP_R0402)
        label(net + "_F", r["1"][0], r["1"][1], "up")
        label(net, r["2"][0], r["2"][1], "down", glob=True)
        c = place("Device:C", x + 6, 105, "10n", fp=FP_C0402)
        label(net, c["1"][0], c["1"][1], "up", glob=True)
        gnd(c["2"])

    # --- console série
    yb = 160
    text("J8 : console série SCI1 (115 200 bit/s, 3,3 V) : 1 = 0 V, 2 = entrée RXD de la carte, 3 = sortie TXD. "
         "100 ohm série contre les erreurs de branchement.", 20, yb - 15, 1.5)
    c8 = place("Connector_Generic:Conn_01x03", 60, yb + 10, "CONSOLE", ref="J8", fp="Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical",
               fields={"MPN": "Wurth 61300311121"})
    hook(c8, 70, {"1": "GND", "2": "CONSOLE_R_RX", "3": "CONSOLE_R_TX"})
    series(90, yb + 5, "CONSOLE_RX", "CONSOLE_R_RX", value="100")
    series(100, yb + 5, "CONSOLE_TX", "CONSOLE_R_TX", value="100")
    pull(110, yb + 5, "CONSOLE_RX", "+3V3", "100k", glob=True)

    # --- codage de révision
    text("BOARD_ID (P200, entrée seule) : révision A = rappel 10k vers 0 V monté ; révision suivante = rappel vers +3V3 à la place.",
         20, yb + 35, 1.5)
    pull(30, yb + 50, "BOARD_ID", "GND", "10k", glob=True)
    r = place("Device:R", 45, yb + 50, "10k", fp=FP_R0402, dnp=True, fields={"Note": "non monte en revision A"})
    rail(r["1"], "+3V3")
    label("BOARD_ID", r["2"][0], r["2"][1], "down", glob=True)

    # --- élément sécurisé
    text("U16 ATECC608B (option, non monté) : identité d'usine et certificats X.509 sur I2C (adresse 0x60) ; rappels I2C sur la feuille Écran.",
         20, yb + 80, 1.5)
    u = place("Security:ATECC608B-SSHDA", 80, yb + 105, "ATECC608B-SSHDA", ref="U16", fp="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
              dnp=True, fields={"MPN": "ATECC608B-SSHDA-B (option ; dossier : OPTIGA Trust M ou SE050)"})
    hook(u, 80, {"1": None, "2": None, "3": None, "7": None, "4": "GND", "8": "+3V3", "5": "I2C_SDA", "6": "I2C_SCL"},
         globs=("I2C_SDA", "I2C_SCL"))
    capn(110, yb + 115, "100n", "+3V3", near="VCC de U16")
    return "J7, J8, U16"
