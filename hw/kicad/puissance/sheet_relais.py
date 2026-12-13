# Carte de puissance, feuille 3 « Relais » : 12 relais 230 V avec forçage câblé et relecture de l'état réel.
#
# Commande : 2 x TPL7407L (entrées compatibles 3,3 V ; COM sur +24 V pour l'écrêtage). Le TPIC6B595 du dossier est écarté :
# en 5 V il demande VIH >= 0,85 x VCC, que le RA4E2 en 3,3 V ne fournit pas. Rappel de 100k vers 0 V sur chaque entrée :
# relais retombés pendant un reset ou si le co-processeur s'arrête.
#
# Par voie k :
#   +24V -> bobine (A1, A2) -> COILk -> commutateur de forçage SWk (commun) :
#       position Auto : vers la sortie k du TPL7407L ; position 0 (centre) : bobine ouverte ; position 1 : vers 0 V.
#       Le contact ferme est a l'oppose du levier (plan E-Switch ST212002) : levier vers la broche 3 = Auto (2-1),
#       levier vers la broche 1 = marche forcee (2-3).
#   Diode de roue libre sur la bobine. Relecture : COILk -> 100k / 12k -> FBk (2,57 V bobine au repos, ~0 V bobine excitée),
#   quelle que soit la position du commutateur : le co-processeur compare commande et état réel (hal_do_override).
#   Contacts : commun (11) et travail (14) vers le bornier Qk (2 bornes) ; repos (12) libre. RC d'antiparasitage non monté.
# Relais : Omron G2RL-1-E DC24 (inverseur, isolation renforcée bobine/contact). ZONE 230 V sur les contacts et les borniers.


def build_relais():
    text("12 relais : TPL7407L -> commutateur Auto / 0 / 1 -> bobine G2RL ; relecture de chaque bobine vers le co-processeur. "
         "Contacts et borniers Q1 à Q12 en ZONE 230 V (isolation renforcée vers la TBTS au routage).", 15, 15, 1.5)
    # pilotes
    for u, (ins, base) in enumerate(((range(1, 8), 1), (range(8, 13), 8))):
        d = place("Transistor_Array:TPL7407LAD", 50 + 120 * u, 50, "TPL7407LAD", ref=next_ref("U"), fp="Package_SO:SOIC-16_3.9x9.9mm_P1.27mm",
                  fields={"MPN": "TPL7407LADR"})
        m = {"8": "GND", "9": "+24V"}
        for i in range(1, 8):
            k = base + i - 1
            if k <= 12:
                m[str(i)] = "RLY%d" % k
                m[str(17 - i)] = "DRV%d" % k
            else:
                m[str(i)] = "GND"                 # entrée inutilisée à 0 V
                m[str(17 - i)] = None
        hook(d, 50 + 120 * u, m, globs=("+24V",) + tuple("RLY%d" % k for k in range(1, 13)))
        c = place("Device:C", 20 + 120 * u, 60, "100n 50V", fp="Capacitor_SMD:C_0603_1608Metric")
        label("+24V", c["1"][0], c["1"][1], "up", glob=True); gnd(c["2"])
    for k in range(1, 13):
        pull(10 + 18 * k, 85, "RLY%d" % k, "GND", "100k", glob=True)
    # voies
    for k in range(1, 13):
        col, row = (k - 1) % 6, (k - 1) // 6
        x, y = 25 + 95 * col, 130 + 130 * row
        text("Voie Q%d" % k, x - 10, y - 18, 1.5)
        r = place("Relay:G2RL-1-E", x + 10, y + 10, "G2RL-1-E DC24", ref="K%d" % k, fp="Relay_THT:Relay_SPDT_Omron_G2RL-1-E",
                  fields={"MPN": "Omron G2RL-1-E DC24"})
        label("+24V", r["A1"][0], r["A1"][1], "left", glob=True)
        label("COIL%d" % k, r["A2"][0], r["A2"][1], "left")
        label("Q%d_C" % k, r["11"][0], r["11"][1], "right")
        label("Q%d_NO" % k, r["14"][0], r["14"][1], "right")
        noconnect(*r["12"])
        dd = place("Device:D", x - 15, y + 10, "1N4148W", fp="Diode_SMD:D_SOD-123", rot=90, fields={"MPN": "1N4148W (roue libre)"})
        label("+24V", dd["1"][0], dd["1"][1], "up", glob=True)       # cathode
        label("COIL%d" % k, dd["2"][0], dd["2"][1], "down")          # anode
        sw = place("Switch:SW_SPDT", x + 10, y + 45, "AUTO/0/1", ref="SW%d" % k, fp="ECU_CPU:SW_E-Switch_200MSP3_SPDT_M2_P2.54mm",
                   fields={"MPN": "E-Switch 200MSP3T1B1M2QE (inverseur a levier ON-OFF-ON, 3 A 28 V DC, contacts argent) : vers broche 3 = Auto, centre = 0, vers broche 1 = 1"})
        label("COIL%d" % k, sw["2"][0], sw["2"][1], "left")
        label("DRV%d" % k, sw["1"][0], sw["1"][1], "right")
        gnd(sw["3"])
        r1 = place("Device:R", x + 45, y + 35, "100k", fp="Resistor_SMD:R_0603_1608Metric")
        label("COIL%d" % k, r1["1"][0], r1["1"][1], "up"); label("FB%d" % k, r1["2"][0], r1["2"][1], "down", glob=True)
        r2 = place("Device:R", x + 45, y + 55, "12k", fp="Resistor_SMD:R_0603_1608Metric")
        label("FB%d" % k, r2["1"][0], r2["1"][1], "up", glob=True); gnd(r2["2"])
        c = place("Device:C", x + 57, y + 55, "1n", fp=FP_C0402)
        label("FB%d" % k, c["1"][0], c["1"][1], "up", glob=True); gnd(c["2"])
        t = place("Connector_Generic:Conn_01x02", x + 70, y + 10, "Q%d" % k, ref="J%d" % (10 + k),
                  fp="Connector_Phoenix_MSTB:PhoenixContact_" + ("MSTBA_2,5_2-G-5,08_1x02_P5.08mm_Horizontal" if k <= 6 else
                                                                 "MSTBVA_2,5_2-G-5,08_1x02_P5.08mm_Vertical"),
                  fields={"MPN": "Phoenix MSTBA 2,5/2-G-5,08 (1757242) + fiche MSTB 2,5/2-ST-5,08 (1757019)" if k <= 6 else
                          "Phoenix MSTBVA 2,5/2-G-5,08 (1755736), verticale + fiche MSTB 2,5/2-ST-5,08 (1757019)"})
        hook(t, x + 70, {"1": "Q%d_C" % k, "2": "Q%d_NO" % k})
        rc = place("Device:R", x + 45, y + 5, "100", fp="Resistor_THT:R_Axial_DIN0414_L11.9mm_D4.5mm_P15.24mm_Horizontal", dnp=True,
                   fields={"Note": "RC d'antiparasitage (option, charges inductives)"})
        label("Q%d_C" % k, rc["1"][0], rc["1"][1], "up"); label("Q%d_RC" % k, rc["2"][0], rc["2"][1], "down")
        cc = place("Device:C", x + 57, y + 15, "100n X2", fp="Capacitor_THT:C_Rect_L13.0mm_W4.0mm_P10.00mm_FKS3_FKP3_MKS4", dnp=True)
        label("Q%d_RC" % k, cc["1"][0], cc["1"][1], "up"); label("Q%d_NO" % k, cc["2"][0], cc["2"][1], "down")
    return "12 relais, 2 TPL7407L"
