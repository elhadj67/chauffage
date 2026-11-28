# Feuille 7 « Connecteurs » de la carte CPU. Incluse par gen_schema_cpu.py (exec dans son espace de noms,
# après sheet_com.py dont elle réutilise hook, pull, capn).
#
# J9 : faisceau de charnière vers le fond du coffret (hw/COFFRET_SPEC.md §4.1 : 24 V, 0 V, CAN FD (2), 2 x RS-485 isolées
# (2 x 3), chien de garde / réinitialisation, contact d'ouverture). Le bornier d'extension CAN FD est sur les cartes du
# fond (COFFRET_SPEC §6) ; Ethernet passe par un câble séparé (J5).
#
# Molex Micro-Fit 3.0 2 x 8 (43045-1612, droit) : 5 A par contact, verrouillage ; numérotation Molex 1-8 / 9-16.
HARNESS = {1: "+24V_IN", 2: "+24V_IN", 3: "GND", 4: "GND", 5: "CAN_H", 6: "CAN_L", 7: "RESET_EXT#", 8: "TAMPER_EXT",
           9: "GND", 10: "RS485_1_A", 11: "RS485_1_B", 12: "GND_ISO1", 13: None, 14: "RS485_2_A", 15: "RS485_2_B",
           16: "GND_ISO2"}
GLOB_H = ("+24V_IN", "CAN_H", "CAN_L", "RS485_1_A", "RS485_1_B", "GND_ISO1", "RS485_2_A", "RS485_2_B", "GND_ISO2")


def build_conn():
    text("Connecteurs : faisceau de charnière vers les cartes du fond du coffret (TBTS et puissance).", 20, 20, 2)
    text("J9 Micro-Fit 3.0 2 x 8 : 1-2 = +24 V (IRM-60-24 de la carte de puissance), 3-4-9 = 0 V, 5-6 = CAN FD interne (vers "
         "co-processeurs et extension), 7 = RESET_EXT# (sortie), 8 = contact d'ouverture du capot (vers 0 V broche 9), "
         "10-12 et 14-16 = RS-485 isolées n°1 et n°2 avec leur masse isolée, 13 = libre (écart entre les deux domaines isolés).",
         20, 40, 1.5)
    j = place("Connector_Generic:Conn_02x08_Top_Bottom", 110, 90, "HARNAIS", ref="J9",
              fp="Connector_Molex:Molex_Micro-Fit_3.0_43045-1612_2x08_P3.00mm_Vertical",
              fields={"MPN": "Molex 43045-1612 (embase) / 43025-1600 (fiche) + contacts 43030"})
    hook(j, 110, {str(k): v for k, v in HARNESS.items()}, globs=GLOB_H)

    # RESET_EXT# : image de RESET# vers les cartes du fond (lecture seule), 1k série
    text("RESET_EXT# : image de RESET# (drain ouvert TPS3431 / bouton / sonde) pour les co-processeurs, 1k série + TVS : "
         "les cartes du fond ne peuvent pas forcer le reset de la CPU au-delà de la tenue du 1k.", 20, 130, 1.5)
    series(40, 150, "RESET#", "RESET_EXT#", value="1k")
    tv = place("Device:D_TVS", 55, 155, "PESD5V0", fp="Diode_SMD:D_SOD-323", rot=90, fields={"MPN": "PESD5V0S1BB (bidirectionnelle 5 V)"})
    label("RESET_EXT#", tv["1"][0], tv["1"][1], "up"); gnd(tv["2"])

    # contact d'ouverture du capot : RTCIC1 (P403), domaine VBATT
    text("TAMPER (P403 = RTCIC1, détection d'intrusion du RTC, alimentée par VBATT) : rappel 1M vers VBATT pour détecter une ouverture "
         "même sur pile, 10k série + 100 nF (filtre) et TVS. Contact fermé (vers 0 V) = capot fermé.", 20, 175, 1.5)
    r = place("Device:R", 40, 195, "1M", fp=FP_R0402, fields={"Note": "rappel vers VBATT (consommation sur pile : 3 uA capot ferme)"})
    label("VBATT", r["1"][0], r["1"][1], "up", glob=True)
    label("TAMPER", r["2"][0], r["2"][1], "down", glob=True)
    series(55, 195, "TAMPER", "TAMPER_EXT", value="10k")
    c = place("Device:C", 70, 205, "100n", fp=FP_C0402)
    label("TAMPER", c["1"][0], c["1"][1], "up", glob=True); gnd(c["2"])
    tv = place("Device:D_TVS", 85, 205, "PESD5V0", fp="Diode_SMD:D_SOD-323", rot=90, fields={"MPN": "PESD5V0S1BB"})
    label("TAMPER_EXT", tv["1"][0], tv["1"][1], "up"); gnd(tv["2"])

    # alimentation 24 V : découplage au connecteur
    text("Découplage du 24 V au connecteur (la protection d'entrée est sur la feuille Alimentation).", 150, 140, 1.5)
    c = place("Device:C", 160, 150, "100n 50V", fp="Capacitor_SMD:C_0603_1608Metric")
    label("+24V_IN", c["1"][0], c["1"][1], "up", glob=True); gnd(c["2"])
    return "J9"
