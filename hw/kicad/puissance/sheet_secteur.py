# Carte de puissance, feuille 1 « Secteur et 24 V » (hw/COFFRET_SPEC.md §4.3).
# Entrée L, N, PE ; fusible temporisé T 2 A ; varistance 275 V ; filtre CEM (X2 + self de mode commun) ;
# module MEAN WELL IRM-60-24 (classe II, EN 62368-1) ; distribution du 24 V et liaison vers la carte TBTS.
# Distances d'isolement 230 V / TBTS : à respecter au routage (fente ou espacement ≥ 6 mm entre primaire et secondaire,
# isolation renforcée), voir COFFRET_SPEC §7.


def build_secteur():
    text("Secteur 230 V et 24 V : J1 (L, N, PE) -> F1 T2A -> varistance + X2 -> self de mode commun -> IRM-60-24 -> +24V. "
         "ZONE 230 V : isolation renforcée vers la TBTS (≥ 6 mm, fente) au routage.", 15, 15, 1.5)
    j = place("Connector_Generic:Conn_01x03", 25, 50, "SECTEUR", ref="J1",
              fp="Connector_Phoenix_MSTB:PhoenixContact_MSTBA_2,5_3-G-5,08_1x03_P5.08mm_Horizontal",
              fields={"MPN": "Phoenix MSTBA 2,5/3-G-5,08 + fiche MSTB 2,5/3-ST-5,08"})
    hook(j, 30, {"1": "AC_L", "2": "AC_N", "3": "PE"})
    f = place("Device:Fuse", 50, 45, "T2A", ref="F1", fp="Fuse:Fuseholder_Clip-5x20mm_Bel_FC-203-22_Lateral_P17.80x5.00mm_D1.17mm_Horizontal",
              fields={"MPN": "fusible 5 x 20 T 2 A 250 V + clips Bel FC-203-22"}, rot=90)
    label("AC_L", f["1"][0], f["1"][1], "left"); label("AC_LF", f["2"][0], f["2"][1], "right")
    rv = place("Device:Varistor", 75, 55, "S10K275", fp="Varistor:RV_Disc_D12mm_W4.2mm_P7.5mm", fields={"MPN": "EPCOS S10K275"})
    label("AC_LF", rv["1"][0], rv["1"][1], "up"); label("AC_N", rv["2"][0], rv["2"][1], "down")
    cx = place("Device:C", 90, 55, "100n X2", fp="Capacitor_THT:C_Rect_L13.0mm_W4.0mm_P10.00mm_FKS3_FKP3_MKS4",
               fields={"MPN": "condensateur X2 100 nF 275 V AC"})
    label("AC_LF", cx["1"][0], cx["1"][1], "up"); label("AC_N", cx["2"][0], cx["2"][1], "down")
    l = place("Device:L_Coupled", 115, 55, "CMC", ref="L1", fp="Inductor_THT:Choke_Schaffner_RN102-04-14.0x14.0mm",
              fields={"MPN": "Schaffner RN102-0.6-02 (self de mode commun, a dimensionner pour l'IRM-60)"})
    hook(l, 115, {"1": "AC_LF", "3": "AC_N", "2": "AC_LO", "4": "AC_NO"})
    ps = place("Converter_ACDC:IRM-60-24", 150, 55, "IRM-60-24", ref="PS1", fp="Converter_ACDC:Converter_ACDC_MeanWell_IRM-60-xx_THT",
               fields={"MPN": "MEAN WELL IRM-60-24 (60 W, classe II)"})
    hook(ps, 150, {"1": "AC_LO", "2": "AC_NO", "3": "+24V", "4": "GND"}, globs=("+24V",))
    for k, n in enumerate(("AC_LO", "AC_NO")):          # source : le secteur
        place("power:PWR_FLAG", 135 + 10 * k, 80, "PWR_FLAG"); label(n, 135 + 10 * k, 80, "right")
    pe = place("Mechanical:MountingHole_Pad", 25, 85, "PE", ref="H1", fp="MountingHole:MountingHole_3.2mm_M3_Pad",
               fields={"Note": "cosse a visser M3 vers la barrette PE du coffret"})
    label("PE", pe["1"][0], pe["1"][1], "up")
    text("PE : uniquement vers la barrette de continuité du coffret (module classe II, pas de PE sur la carte).", 15, 75, 1.27)
    # 24 V
    c = place("Device:C_Polarized", 185, 60, "220u 50V", fp="Capacitor_SMD:CP_Elec_10x10.5", fields={"MPN": "electrolytique 220 uF 50 V 105 C"})
    label("+24V", c["1"][0], c["1"][1], "up", glob=True); gnd(c["2"])
    c = place("Device:C", 195, 60, "100n 50V", fp="Capacitor_SMD:C_0603_1608Metric")
    label("+24V", c["1"][0], c["1"][1], "up", glob=True); gnd(c["2"])
    text("Liaison J2 vers la carte TBTS (et de là vers la CPU par le faisceau) : 24 V protégé par fusible réarmable 2 A, CAN FD interne.",
         15, 100, 1.27)
    ptc = place("Device:Polyfuse", 40, 120, "2A", ref="F2", fp="Fuse:Fuse_1812_4532Metric", fields={"MPN": "Littelfuse 1812L200/24DR"})
    label("+24V", ptc["1"][0], ptc["1"][1], "up", glob=True); label("+24V_LINK", ptc["2"][0], ptc["2"][1], "down")
    j2 = place("Connector_Generic:Conn_02x02_Top_Bottom", 80, 120, "LIAISON", ref="J2",
               fp="Connector_Molex:Molex_Micro-Fit_3.0_43045-0412_2x02_P3.00mm_Vertical", fields={"MPN": "Molex 43045-0412"})
    hook(j2, 80, {"1": "+24V_LINK", "2": "CAN_H", "3": "GND", "4": "CAN_L"}, globs=("CAN_H", "CAN_L"))
    return "J1, F1, PS1, J2"
