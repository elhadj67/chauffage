"""
gen_ra8d1_lib.py - Bibliothèque KiCad 9 du RA8D1 R7FA8D1AHECBD (BGA-224 sans MIPI).

Entrée : texte extrait de la datasheet RA8D1 (R01DS0416, rév. 1.40), tableau 1.16
« Pin list » (hw/calc/ra8d1_ds_r140.txt, non versionné).

Sorties (dans le dossier de ce script) :
  - ECU_CPU.kicad_sym : symbole RA8D1_BGA224, une unité « alimentation » puis une
    unité par groupe de ports (P0xx ... PBxx). Noms de broches génériques (port,
    plus la fonction système éventuelle) : l'affectation du projet est portée par
    les étiquettes de nets du schéma (hw/BROCHAGE_RA8D1.md).
  - ECU_CPU.pretty/BGA-224_13x13mm_P0.8mm.kicad_mod : empreinte, grille 15 × 15
    au pas de 0,8 mm (lignes A..R sans I, O, Q).

Usage :
    python gen_ra8d1_lib.py ../../calc/ra8d1_ds_r140.txt

Points à vérifier sur le dessin du boîtier (PLBG0224GA-A) avant routage :
diamètre de bille, taille des pastilles (0,38 mm NSMD retenue ici), corps de 13 × 13 mm.
"""
import os
import re
import sys
from collections import OrderedDict

HERE = os.path.dirname(os.path.abspath(__file__))
ROWS = "ABCDEFGHJKLMNPR"          # 15 lignes, sans I, O, Q
PITCH = 0.8
BODY = 13.0
PAD = 0.38

# ---------------------------------------------------------------- lecture
def read_balls(txt):
    lines = open(txt, encoding="utf-8").read().splitlines()
    start = next(i for i, l in enumerate(lines) if l.startswith("Table 1.16 Pin list (1 of"))
    end = next(i for i, l in enumerate(lines) if i > start and l.startswith("2. Electrical"))
    skip = ("RA8D1 Datasheet", "R01DS", "Jul ", "Page ", "=====", "Table 1.16", "BGA224",
            "without MIPI", "LQFP176", "Power, System", "Clock, Debug", "CAC I/O", "SCI/IIC",
            "USBHS", "ETHERC", "GPT/AGT", "ULPT/RTC", "ADC12/", "DAC12/", "ACMPHS")
    entry = re.compile(r"^([A-R]\d{1,2}|-) ([A-R]\d{1,2}|-) (\d{1,3}|-) (\d{1,3}|-) (.*)$")
    out, cur = [], None
    for l in lines[start:end]:
        m = entry.match(l)
        if m:
            if cur:
                out.append(cur)
            cur = {"ball": m.group(2), "text": m.group(5)}
        elif cur is not None and not l.startswith(skip):
            cur["text"] += " " + l
    if cur:
        out.append(cur)
    return [e for e in out if e["ball"] != "-"]


PORT_RE = re.compile(r"\bP([0-9AB])([0-9]{2})\b")


def classify(e):
    """Retourne (groupe, nom de broche, type électrique)."""
    toks = e["text"].split()
    m = PORT_RE.search(e["text"])
    if m:
        port = "P" + m.group(1) + m.group(2)
        sysf = toks[0] if toks and toks[0] != "-" and not PORT_RE.fullmatch(toks[0]) else ""
        sysf = sysf.strip("/")
        name = port + ("/" + sysf if sysf else "")
        return "P" + m.group(1), name, "bidirectional"
    name = toks[0] if toks[0] != "-" else next(t for t in toks if t != "-")
    if name.startswith(("VSS", "AVSS")):
        typ = "power_in"
    elif name in ("VCL", "VLO", "USBHS_RREF"):
        typ = "passive"
    elif name == "RES":
        typ = "input"
    elif name == "XCIN":
        typ = "input"
    elif name == "XCOUT":
        typ = "output"
    elif name.startswith("USBHS_D"):
        typ = "bidirectional"
    else:
        typ = "power_in"
    return "PWR", name, typ


def ball_key(b):
    return ROWS.index(b[0]), int(b[1:])


def port_key(name):
    m = PORT_RE.match(name)
    return int(m.group(1), 16), int(m.group(2))

# ---------------------------------------------------------------- symbole
def fmt(v):
    s = ("%.3f" % v).rstrip("0").rstrip(".")
    return "0" if s == "-0" else s


def pin(typ, x, y, ang, name, num, hidden=False):
    return ('      (pin %s line (at %s %s %d) (length 2.54)%s\n'
            '        (name "%s" (effects (font (size 1.27 1.27))))\n'
            '        (number "%s" (effects (font (size 1.27 1.27)))))\n'
            % (typ, fmt(x), fmt(y), ang, " hide" if hidden else "", name, num))


def unit_block(sym, unit, left, right, width=25.4):
    """left/right : listes de (nom, bille, type), du haut vers le bas."""
    n = max(len(left), len(right), 1)
    h = (n + 1) * 2.54
    top = round(h / 2 / 2.54) * 2.54
    s = '    (symbol "%s_%d_1"\n' % (sym, unit)
    s += ('      (rectangle (start %s %s) (end %s %s) (stroke (width 0.254) (type default))'
          ' (fill (type background)))\n' % (fmt(-width / 2), fmt(top), fmt(width / 2), fmt(top - h)))
    for i, (nm, b, t) in enumerate(left):
        s += pin(t, -width / 2 - 2.54, top - 2.54 * (i + 1), 0, nm, b)
    for i, (nm, b, t) in enumerate(right):
        s += pin(t, width / 2 + 2.54, top - 2.54 * (i + 1), 180, nm, b)
    s += "    )\n"
    return s


def prop(name, value, y, hidden=False):
    return ('    (property "%s" "%s" (at 0 %s 0) (effects (font (size 1.27 1.27))%s))\n'
            % (name, value, fmt(y), " (hide yes)" if hidden else ""))


def write_symbol(balls, path):
    groups = OrderedDict()
    for e in balls:
        g, nm, t = classify(e)
        groups.setdefault(g, []).append((nm, e["ball"], t))
    sym = "RA8D1_BGA224"
    out = ['(kicad_symbol_lib (version 20241209) (generator "ecu_gen_ra8d1") (generator_version "9.0")\n',
           '  (symbol "%s" (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)\n' % sym,
           prop("Footprint", "ECU_CPU:BGA-224_13x13mm_P0.8mm", -2.54, True),
           prop("Datasheet", "https://www.renesas.com/ra8d1", -5.08, True),
           prop("Description", "Renesas RA8D1, Cortex-M85 480 MHz, 2 Mo Flash, 1 Mo SRAM, BGA-224 13x13 mm sans MIPI", -7.62, True),
           prop("MPN", "R7FA8D1AHECBD", -10.16, True)]
    # unité 1 : alimentations et système (positifs à gauche, masses à droite)
    pw = sorted(groups.pop("PWR"), key=lambda p: (p[0], ball_key(p[1])))
    neg = [p for p in pw if p[0].startswith(("VSS", "AVSS")) or p[0].startswith("VREFL")]
    pos = [p for p in pw if p not in neg]
    units = [(pos, neg)]
    # une unité par groupe de ports, triée par numéro de port
    for g in sorted(groups, key=lambda g: int(g[1], 16)):
        ps = sorted(groups[g], key=lambda p: port_key(p[0]))
        half = (len(ps) + 1) // 2
        units.append((ps[:half], ps[half:]))
    # références et valeur au-dessus du corps de l'unité la plus haute
    n = max(max(len(l), len(r)) for l, r in units)
    ytop = round((n + 1) * 2.54 / 2 / 2.54) * 2.54
    out[2:2] = [prop("Reference", "U", ytop + 5.08), prop("Value", "R7FA8D1AHECBD", ytop + 2.54)]
    for i, (l, r) in enumerate(units, start=1):
        out.append(unit_block(sym, i, l, r))
    out.append("  )\n")
    out.append(tps3431())
    out.append(mx25lm())
    out.append(ksz8091rnb())
    out.append(we_rj45())
    out.append(tpic6b595())
    out.append(ra4e2())
    out.append(ads124s08())
    out.append(tca6424a())
    out.append(tmux1511())
    out.append(")\n")
    open(path, "w", encoding="utf-8", newline="\n").write("".join(out))
    return len(units), sum(len(l) + len(r) for l, r in units)


def tps3431():
    """TPS3431 (TI SNVSB66A, tableau 5-1), boîtier DRB VSON-8 3 x 3 mm avec pastille thermique."""
    name = "TPS3431xDRB"
    left = [("VDD", "1", "power_in"), ("CWD", "2", "passive"), ("EN", "3", "input"),
            ("SET1", "5", "input"), ("WDI", "6", "input")]
    right = [("~{WDO}", "7", "open_collector"), ("ENOUT", "8", "open_collector"),
             ("GND", "4", "power_in"), ("PAD", "9", "passive")]
    s = '  (symbol "%s" (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)\n' % name
    s += prop("Reference", "U", 10.16)
    s += prop("Value", "TPS3431SDRB", 7.62)
    s += prop("Footprint", "Package_SON:VSON-8-1EP_3x3mm_P0.65mm_EP1.65x2.4mm", -10.16, True)
    s += prop("Datasheet", "https://www.ti.com/lit/ds/symlink/tps3431.pdf", -12.7, True)
    s += prop("Description", "Chien de garde programmable TI, 1,8 a 6,5 V, WDO a drain ouvert", -15.24, True)
    s += prop("MPN", "TPS3431SDRBR", -17.78, True)
    s += unit_block(name, 1, left, right, width=15.24)
    return s + "  )\n"


def ksz8091rnb():
    """KSZ8091RNB (Microchip DS00002275C, tableau 2-3), VQFN-32 5 x 5 mm, pastille thermique 3,1 x 3,1 mm."""
    name = "KSZ8091RNB"
    left = [("VDDA_3.3", "3", "power_in"), ("VDDIO", "17", "power_in"), ("VDD_1.2", "2", "power_out"),
            ("XI", "9", "input"), ("XO", "8", "output"), ("REXT", "10", "passive"), ("~{RST}", "32", "input"),
            ("MDC", "12", "input"), ("MDIO", "11", "bidirectional"), ("TXEN", "23", "input"), ("TXD0", "24", "input"),
            ("TXD1", "25", "input"), ("RXD0/DUPLEX", "16", "bidirectional"), ("RXD1/PHYAD2", "15", "bidirectional"),
            ("CRS_DV/CONFIG2", "18", "bidirectional"), ("RXER/ISO", "20", "bidirectional"),
            ("REF_CLK/B-CAST_OFF", "19", "bidirectional")]
    right = [("TXP", "7", "bidirectional"), ("TXM", "6", "bidirectional"), ("RXP", "5", "bidirectional"),
             ("RXM", "4", "bidirectional"), ("LED0/NWAYEN", "30", "bidirectional"), ("LED1/SPEED", "31", "bidirectional"),
             ("~{INTRP}/NAND_TREE", "21", "bidirectional"), ("PHYAD0", "13", "bidirectional"),
             ("PHYAD1", "14", "bidirectional"), ("PME_EN", "22", "bidirectional"), ("CONFIG0", "28", "bidirectional"),
             ("CONFIG1", "29", "bidirectional"), ("NC", "26", "no_connect"), ("NC", "27", "no_connect"),
             ("GND", "1", "power_in"), ("PAD", "33", "power_in")]
    s = '  (symbol "%s" (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)\n' % name
    s += prop("Reference", "U", 27.94)
    s += prop("Value", "KSZ8091RNB", 25.4)
    s += prop("Footprint", "Package_DFN_QFN:QFN-32-1EP_5x5mm_P0.5mm_EP3.1x3.1mm", -27.94, True)
    s += prop("Datasheet", "https://ww1.microchip.com/downloads/aemDocuments/documents/UNG/ProductDocuments/DataSheets/KSZ8091MNX-RNB-Data-Sheet-DS00002275.pdf", -30.48, True)
    s += prop("Description", "PHY Ethernet 10/100 RMII, Microchip, VQFN-32 5x5", -33.02, True)
    s += prop("MPN", "KSZ8091RNBIA-TR", -35.56, True)
    s += unit_block(name, 1, left, right, width=30.48)
    return s + "  )\n"


def we_rj45():
    """Würth WE-RJ45LAN 7499010211A (fiche rév. 003.000, « Schematic ») : transformateurs 1:1, points milieux
    CTD (4) et CRD (5) séparés, terminaison Bob Smith interne sur la broche 8, LED verte 9(+)/10, jaune 12(+)/11."""
    name = "WE_7499010211A"
    left = [("TD+", "1", "passive"), ("TD-", "2", "passive"), ("CTD", "4", "passive"), ("RD+", "3", "passive"),
            ("RD-", "6", "passive"), ("CRD", "5", "passive"), ("NC", "7", "no_connect")]
    right = [("LED_G+", "9", "passive"), ("LED_G-", "10", "passive"), ("LED_Y+", "12", "passive"),
             ("LED_Y-", "11", "passive"), ("GND_CH", "8", "passive"), ("SHIELD", "SH", "passive")]
    s = '  (symbol "%s" (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)\n' % name
    s += prop("Reference", "J", 12.7)
    s += prop("Value", "7499010211A", 10.16)
    s += prop("Footprint", "Connector_RJ:RJ45_Wuerth_7499010211A_Horizontal", -12.7, True)
    s += prop("Datasheet", "https://www.we-online.com/catalog/datasheet/7499010211A.pdf", -15.24, True)
    s += prop("Description", "RJ45 10/100Base-TX avec transformateurs et LED, Wurth WE-RJ45LAN", -17.78, True)
    s += prop("MPN", "7499010211A", -20.32, True)
    s += unit_block(name, 1, left, right, width=17.78)
    return s + "  )\n"


def tpic6b595():
    """TPIC6B595 (TI, figure 4-1, SOIC-20 DW). Le tableau 4-1 donne SRCK en 15 par erreur : 13 d'après la figure."""
    name = "TPIC6B595DW"
    left = [("VCC", "2", "power_in"), ("SER_IN", "3", "input"), ("SRCK", "13", "input"), ("RCK", "12", "input"),
            ("~{SRCLR}", "8", "input"), ("~{G}", "9", "input"), ("SER_OUT", "18", "output"),
            ("NC", "1", "no_connect"), ("NC", "20", "no_connect")]
    right = [("DRAIN%d" % k, n, "open_collector") for k, n in enumerate(("4", "5", "6", "7", "14", "15", "16", "17"))] + \
            [("GND", "10", "power_in"), ("GND", "11", "power_in"), ("GND", "19", "power_in")]
    s = '  (symbol "%s" (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)\n' % name
    s += prop("Reference", "U", 17.78)
    s += prop("Value", "TPIC6B595DW", 15.24)
    s += prop("Footprint", "Package_SO:SOIC-20W_7.5x12.8mm_P1.27mm", -17.78, True)
    s += prop("Datasheet", "https://www.ti.com/lit/ds/symlink/tpic6b595.pdf", -20.32, True)
    s += prop("Description", "Registre a decalage 8 bits a sorties drain ouvert 150 mA, 50 V", -22.86, True)
    s += prop("MPN", "TPIC6B595DWR", -25.4, True)
    s += unit_block(name, 1, left, right, width=17.78)
    return s + "  )\n"


def ra4e2():
    """RA4E2 R7FA4E2B93CFM (LQFP-64), d'après le tableau 1.15 de la datasheet R01DS0438 (hw/calc/ra4e2_pins.py)."""
    sys.path.insert(0, os.path.join(HERE, "..", "..", "calc"))
    from ra4e2_pins import pins
    pl = pins(os.path.join(HERE, "..", "..", "calc", "datasheets", "ra4e2_ds.txt"))
    assert len(pl) == 64, len(pl)
    name = "R7FA4E2B93CFM"
    pwr, ports = [], []
    for n, p in sorted(pl.items()):
        nm = p["name"]
        if re.fullmatch(r"P\d{3}", nm):
            extra = p["sys"] if p["sys"] and p["sys"] not in (nm, "—") else ""
            ports.append((nm + ("/" + extra if extra else ""), str(n), "bidirectional"))
        else:
            t = "power_in" if nm.startswith(("VCC", "VSS", "VREF", "AVCC")) else ("input" if nm in ("RES", "XCIN") else "passive")
            pwr.append((nm, str(n), t))
    ports.sort(key=lambda q: q[0])
    half = (len(ports) + 1) // 2
    nmax = max(len(pwr), half)
    ytop = round((nmax + 1) * 2.54 / 2 / 2.54) * 2.54
    s = '  (symbol "%s" (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)\n' % name
    s += prop("Reference", "U", ytop + 5.08)
    s += prop("Value", name, ytop + 2.54)
    s += prop("Footprint", "Package_QFP:LQFP-64_10x10mm_P0.5mm", -ytop - 5.08, True)
    s += prop("Datasheet", "https://www.renesas.com/en/document/dst/ra4e2-group-datasheet", -ytop - 7.62, True)
    s += prop("Description", "Renesas RA4E2, Cortex-M33 100 MHz, 128 Ko Flash, CAN FD, LQFP-64", -ytop - 10.16, True)
    s += prop("MPN", name, -ytop - 12.7, True)
    s += unit_block(name, 1, pwr, [], width=20.32)
    s += unit_block(name, 2, ports[:half], ports[half:], width=25.4)
    return s + "  )\n"


def simple(name, value, fp, ds, desc, mpn, left, right, width=20.32):
    n = max(len(left), len(right))
    ytop = round((n + 1) * 2.54 / 2 / 2.54) * 2.54
    s = '  (symbol "%s" (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)\n' % name
    s += prop("Reference", "U", ytop + 5.08)
    s += prop("Value", value, ytop + 2.54)
    s += prop("Footprint", fp, -ytop - 5.08, True)
    s += prop("Datasheet", ds, -ytop - 7.62, True)
    s += prop("Description", desc, -ytop - 10.16, True)
    s += prop("MPN", mpn, -ytop - 12.7, True)
    s += unit_block(name, 1, left, right, width=width)
    return s + "  )\n"


def ads124s08():
    """ADS124S08 (TI SBAS660C, « Pin Functions », boîtier PBS TQFP-32 5 x 5 mm)."""
    left = [("AVDD", "26", "power_in"), ("DVDD", "16", "power_in"), ("IOVDD", "15", "power_in"),
            ("AIN0", "7", "input"), ("AIN1", "6", "input"), ("AIN2", "5", "input"), ("AIN3", "4", "input"),
            ("AIN4", "3", "input"), ("AIN5", "2", "input"), ("REFP1/AIN6", "32", "input"), ("REFN1/AIN7", "31", "input"),
            ("GPIO0/AIN8", "22", "passive"), ("GPIO1/AIN9", "21", "passive"), ("GPIO2/AIN10", "20", "passive"),
            ("GPIO3/AIN11", "19", "passive"), ("AINCOM", "1", "input")]
    right = [("~{CS}", "9", "input"), ("SCLK", "11", "input"), ("DIN", "10", "input"), ("DOUT/~{DRDY}", "12", "tri_state"),
             ("~{DRDY}", "13", "output"), ("START/SYNC", "8", "input"), ("~{RESET}", "18", "input"), ("CLK", "17", "input"),
             ("REFP0", "30", "input"), ("REFN0", "29", "input"), ("REFOUT", "23", "power_out"), ("REFCOM", "24", "passive"),
             ("NC", "25", "no_connect"), ("AVSS", "27", "power_in"), ("AVSS-SW", "28", "power_in"), ("DGND", "14", "power_in")]
    return simple("ADS124S08IPBS", "ADS124S08IPBSR", "Package_QFP:TQFP-32_5x5mm_P0.5mm",
                  "https://www.ti.com/lit/ds/symlink/ads124s08.pdf", "ADC 24 bits 12 entrees, PGA, IDAC, reference 2,5 V",
                  "ADS124S08IPBSR", left, right, width=25.4)


def tca6424a():
    """TCA6424A (TI SCPS193D tableau 5-1, boîtier RGJ VQFN-32 avec pastille thermique)."""
    left = [("VCCI", "31", "power_in"), ("VCCP", "27", "power_in"), ("SCL", "29", "input"), ("SDA", "30", "bidirectional"),
            ("~{INT}", "32", "open_collector"), ("~{RESET}", "28", "input"), ("ADDR", "26", "input"), ("GND", "25", "power_in"),
            ("PAD", "33", "passive")] + [("P0%d" % k, str(1 + k), "bidirectional") for k in range(8)]
    right = [("P1%d" % k, str(9 + k), "bidirectional") for k in range(8)] + [("P2%d" % k, str(17 + k), "bidirectional") for k in range(8)]
    return simple("TCA6424ARGJ", "TCA6424ARGJR", "Package_DFN_QFN:QFN-32-1EP_5x5mm_P0.5mm_EP3.45x3.45mm",
                  "https://www.ti.com/lit/ds/symlink/tca6424a.pdf", "Expandeur d'E/S I2C 24 bits, 1,65 a 5,5 V",
                  "TCA6424ARGJR", left, right, width=20.32)


def tmux1511():
    """TMUX1511 (TI SCDS390B, figure 4-1, boîtier PW TSSOP-14) : 4 interrupteurs SPST, SEL = 1 -> fermé."""
    left = [("VDD", "14", "power_in"), ("SEL1", "1", "input"), ("SEL2", "4", "input"), ("SEL3", "10", "input"),
            ("SEL4", "13", "input"), ("GND", "7", "power_in")]
    right = [("S1", "2", "passive"), ("D1", "3", "passive"), ("S2", "5", "passive"), ("D2", "6", "passive"),
             ("S3", "9", "passive"), ("D3", "8", "passive"), ("S4", "12", "passive"), ("D4", "11", "passive")]
    return simple("TMUX1511PW", "TMUX1511PWR", "Package_SO:TSSOP-14_4.4x5mm_P0.65mm",
                  "https://www.ti.com/lit/ds/symlink/tmux1511.pdf", "4 interrupteurs analogiques SPST 5 V, faible fuite",
                  "TMUX1511PWR", left, right, width=15.24)


def mx25lm():
    """MX25LM51245G (Macronix PM2357 rév. 1.1, §3 : 16-PIN SOP 300 mil). Pas de broche ECS# en SOP."""
    name = "MX25LM51245GMI"
    left = [("VCC", "2", "power_in"), ("VCC", "11", "power_in"), ("~{CS}", "7", "input"), ("SCLK", "16", "input"),
            ("~{RESET}", "3", "input"), ("DQS", "13", "output"), ("GND", "6", "power_in"), ("GND", "10", "power_in")]
    right = [("SI/SIO0", "15", "bidirectional"), ("SO/SIO1", "8", "bidirectional"), ("SIO2", "9", "bidirectional"),
             ("SIO3", "1", "bidirectional"), ("SIO4", "14", "bidirectional"), ("SIO5", "5", "bidirectional"),
             ("SIO6", "12", "bidirectional"), ("SIO7", "4", "bidirectional")]
    s = '  (symbol "%s" (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)\n' % name
    s += prop("Reference", "U", 15.24)
    s += prop("Value", "MX25LM51245GMI00", 12.7)
    s += prop("Footprint", "Package_SO:SOIC-16W_7.5x10.3mm_P1.27mm", -15.24, True)
    s += prop("Datasheet", "https://www.macronix.com/Lists/Datasheet/Attachments/8729/MX25LM51245G,%203V,%20512Mb,%20v1.1.pdf", -17.78, True)
    s += prop("Description", "Flash NOR octale 512 Mbit 3 V, OPI DTR 200 MHz, SOP-16 300 mil", -20.32, True)
    s += prop("MPN", "MX25LM51245GMI00", -22.86, True)
    s += unit_block(name, 1, left, right, width=17.78)
    return s + "  )\n"

# ---------------------------------------------------------------- empreinte
def write_footprint(balls, path):
    used = {e["ball"] for e in balls}
    n = len(ROWS)
    off = (n - 1) / 2
    name = "BGA-224_13x13mm_P0.8mm"
    o = ['(footprint "%s" (version 20241229) (generator "ecu_gen_ra8d1") (generator_version "9.0")\n' % name,
         '  (layer "F.Cu")\n',
         '  (descr "BGA-224, 13x13 mm, pas 0,8 mm, Renesas PLBG0224GA-A (RA8D1 R7FA8D1AHECBD). '
         'Pastilles NSMD %s mm, a verifier sur le dessin du boitier")\n' % fmt(PAD),
         '  (tags "BGA 224 0.8mm RA8D1")\n',
         '  (property "Reference" "REF**" (at 0 -8.2 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))\n',
         '  (property "Value" "%s" (at 0 8.2 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))\n' % name,
         '  (attr smd)\n']
    h = BODY / 2
    # contour de fabrication avec chanfrein en A1
    o.append('  (fp_poly (pts (xy %s %s) (xy %s %s) (xy %s %s) (xy %s %s) (xy %s %s)) '
             '(stroke (width 0.1) (type solid)) (fill no) (layer "F.Fab"))\n'
             % (fmt(-h + 1), fmt(-h), fmt(h), fmt(-h), fmt(h), fmt(h), fmt(-h), fmt(h), fmt(-h), fmt(-h + 1)))
    s = h + 0.11
    for (x1, y1, x2, y2) in ((-s + 1.5, -s, s, -s), (s, -s, s, s), (s, s, -s, s), (-s, s, -s, -s + 1.5)):
        o.append('  (fp_line (start %s %s) (end %s %s) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))\n'
                 % (fmt(x1), fmt(y1), fmt(x2), fmt(y2)))
    o.append('  (fp_circle (center %s %s) (end %s %s) (stroke (width 0.2) (type solid)) (fill yes) (layer "F.SilkS"))\n'
             % (fmt(-s - 0.6), fmt(-s - 0.6), fmt(-s - 0.4), fmt(-s - 0.6)))
    c = h + 0.5
    o.append('  (fp_rect (start %s %s) (end %s %s) (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd"))\n'
             % (fmt(-c), fmt(-c), fmt(c), fmt(c)))
    o.append('  (fp_text user "${REFERENCE}" (at 0 0 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))\n')
    for r, row in enumerate(ROWS):
        for col in range(1, n + 1):
            b = "%s%d" % (row, col)
            if b not in used:
                continue
            o.append('  (pad "%s" smd circle (at %s %s) (size %s %s) (layers "F.Cu" "F.Paste" "F.Mask"))\n'
                     % (b, fmt((col - 1 - off) * PITCH), fmt((r - off) * PITCH), fmt(PAD), fmt(PAD)))
    o.append(")\n")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w", encoding="utf-8", newline="\n").write("".join(o))
    missing = ["%s%d" % (row, c) for row in ROWS for c in range(1, n + 1) if "%s%d" % (row, c) not in used]
    return missing


if __name__ == "__main__":
    balls = read_balls(sys.argv[1])
    assert len(balls) == 224 and len({e["ball"] for e in balls}) == 224, len(balls)
    nu, npins = write_symbol(balls, os.path.join(HERE, "ECU_CPU.kicad_sym"))
    miss = write_footprint(balls, os.path.join(HERE, "ECU_CPU.pretty", "BGA-224_13x13mm_P0.8mm.kicad_mod"))
    print("symbole : %d unites, %d broches ; empreinte : 224 pastilles, bille absente : %s" % (nu, npins, ", ".join(miss)))
