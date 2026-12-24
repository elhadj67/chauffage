"""
gen_schema_cpu.py - Génère le schéma de la carte CPU (KiCad 9/10) : racine et feuilles.

  ecu_cpu.kicad_sch : racine, avec les feuilles hiérarchiques
  alim.kicad_sch    : alimentation (sheet_alim.py) : 24 V -> 5 V -> 3,3 V, +3.3VA, PWR_FAIL#, ADC, TPS3431
  mcu.kicad_sch     : RA8D1 (13 unités), découplage, quartz, VBATT, reset, MD,
                      connecteur SWD, LED d'état, points de test

Sources des valeurs :
  - RA8 MCU Quick Design Guide R01AN7087 rév. 1.02, §1 (mode DCDC), §2 (SWD), §3 (MD), §6 (reset) ;
  - RA8D1 User's Manual: Hardware R01UH0995 rév. 1.40, tableau 19.3 (broches inutilisées),
    §11.1.3 (VBATT : diode à faible seuil devant une pile non rechargeable) ;
  - schéma du kit EK-RA8D1 (D018942_04_V0310, page 9) : quartz 20 MHz / 15 pF, 32,768 kHz / 27 pF.
Brochage : hw/BROCHAGE_RA8D1.md. Les nets des ports deviennent des étiquettes globales,
reprises par les autres feuilles (mémoires, écran, communications…).

Usage : python gen_schema_cpu.py           (depuis hw/kicad/cpu)
"""
import os
import re
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
KISYM = os.environ.get("KICAD_SYMBOL_DIR", "D:/2-Tools/kicad/share/kicad/symbols")
PROJECT = "ecu_cpu"
NS = uuid.UUID("6f1e2b9c-0d55-4c1e-9a77-ec0c0ffee001")   # uuid stables d'une génération à l'autre


SALT = ""          # préfixe des uuid propre à la feuille en cours


def uid(key):
    return str(uuid.uuid5(NS, SALT + key))


ROOT_UUID = str(uuid.uuid5(NS, "root"))
# feuilles : (nom, fichier, uuid du symbole de feuille, uuid du fichier, préfixe, format)
SHEETS = [("Alimentation", "alim.kicad_sch", str(uuid.uuid5(NS, "sheet-alim")), str(uuid.uuid5(NS, "file-alim")), "alim:", "A2"),
          ("MCU", "mcu.kicad_sch", str(uuid.uuid5(NS, "sheet-mcu")), str(uuid.uuid5(NS, "file-mcu")), "", "A1"),
          ("Mémoires", "memoires.kicad_sch", str(uuid.uuid5(NS, "sheet-mem")), str(uuid.uuid5(NS, "file-mem")), "mem:", "A2"),
          ("Écran", "ecran.kicad_sch", str(uuid.uuid5(NS, "sheet-lcd")), str(uuid.uuid5(NS, "file-lcd")), "lcd:", "A2"),
          ("Communications", "communications.kicad_sch", str(uuid.uuid5(NS, "sheet-com")), str(uuid.uuid5(NS, "file-com")), "com:", "A1"),
          ("Façade et service", "facade_service.kicad_sch", str(uuid.uuid5(NS, "sheet-svc")), str(uuid.uuid5(NS, "file-svc")), "svc:", "A3"),
          ("Connecteurs", "connecteurs.kicad_sch", str(uuid.uuid5(NS, "sheet-conn")), str(uuid.uuid5(NS, "file-conn")), "conn:", "A3")]
PATH = ""

# ---------------------------------------------------------------- lecture des bibliothèques
def blocks(text, head):
    """Blocs de premier niveau « (symbol "nom" … ) » d'un fichier .kicad_sym."""
    out, i = {}, 0
    pat = re.compile(r'\(symbol "([^"]+)"')
    depth, start, name, instr = 0, None, None, False
    while i < len(text):
        c = text[i]
        if instr:
            if c == "\\":
                i += 2
                continue
            if c == '"':
                instr = False
        elif c == '"':
            instr = True
        elif c == "(":
            depth += 1
            if depth == 2:
                m = pat.match(text, i)
                if m:
                    start, name = i, m.group(1)
        elif c == ")":
            if depth == 2 and start is not None:
                out[name] = text[start:i + 1]
                start = None
            depth -= 1
        i += 1
    return out


LIBS = {}


def libsym(lib_id):
    lib, name = lib_id.split(":")
    if lib not in LIBS:
        path = (os.path.join(HERE, "..", "lib", "ECU_CPU.kicad_sym") if lib == "ECU_CPU"
                else os.path.join(KISYM, lib + ".kicad_sym"))
        LIBS[lib] = blocks(open(path, encoding="utf-8").read(), "symbol")
    body = LIBS[lib][name]
    m = re.search(r'\(extends "([^"]+)"\)', body)
    if m:
        # symbole dérivé : corps graphique et broches du parent, propriétés de l'enfant
        parent = libsym(lib + ":" + m.group(1))
        pname = m.group(1)
        props = re.findall(r'\(property "[^"]*" "[^"]*"', body)
        child_props = {}
        for pm in re.finditer(r'\(property "([^"]*)"', body):
            depth, j = 0, pm.start()
            while True:
                if body[j] == "(":
                    depth += 1
                elif body[j] == ")":
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            child_props[pm.group(1)] = body[pm.start():j + 1]
        out, i = [], 0
        for pm in re.finditer(r'\(property "([^"]*)"', parent):
            if pm.start() < i:
                continue
            depth, j = 0, pm.start()
            while True:
                if parent[j] == "(":
                    depth += 1
                elif parent[j] == ")":
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            out.append(parent[i:pm.start()])
            out.append(child_props.pop(pm.group(1), parent[pm.start():j + 1]))
            i = j + 1
        out.append(parent[i:])
        merged = "".join(out)
        merged = merged.replace('(symbol "%s"' % pname, '(symbol "%s"' % name, 1)
        merged = merged.replace('(symbol "%s_' % pname, '(symbol "%s_' % name)
        if child_props:   # propriétés propres à l'enfant
            k = merged.index("(property")
            merged = merged[:k] + "\n".join(child_props.values()) + "\n" + merged[k:]
        del props
        body = merged
    return body


def pins_of(lib_id):
    """{(unité, numéro): (x, y)} en coordonnées du symbole (y vers le haut)."""
    body = libsym(lib_id)
    name = lib_id.split(":")[1]
    res = {}
    for m in re.finditer(r'\(symbol "%s_(\d+)_(\d+)"' % re.escape(name), body):
        unit = int(m.group(1))
        # fin du sous-bloc
        depth, j = 0, m.start()
        while True:
            if body[j] == "(":
                depth += 1
            elif body[j] == ")":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        sub = body[m.start():j]
        for p in re.finditer(r'\(pin \w+ \w+\s*\(at ([-\d.]+) ([-\d.]+) ([-\d.]+)\).*?\(number "([^"]+)"', sub, re.S):
            res[(unit, p.group(4))] = (float(p.group(1)), float(p.group(2)))
    return res


def embedded(lib_id):
    body = libsym(lib_id)
    name = lib_id.split(":")[1]
    return body.replace('(symbol "%s"' % name, '(symbol "%s"' % lib_id, 1)

# ---------------------------------------------------------------- construction de la feuille
ITEMS, USED_LIBS, REFS = [], [], {}


def g(v):
    return ("%.2f" % v).rstrip("0").rstrip(".")


def snap(v):
    return round(v / 1.27) * 1.27


USED_REFS = set()


def next_ref(prefix):
    """Prochain repère libre (les repères donnés explicitement sont réservés au fil des feuilles)."""
    while True:
        REFS[prefix] = REFS.get(prefix, 0) + 1
        ref = "%s%d" % (prefix, REFS[prefix])
        if ref not in USED_REFS:
            USED_REFS.add(ref)
            return ref

# Références fabricant des passifs (valeur, empreinte) -> MPN ; appliquées à tous les R et C,
# y compris les non montés, pour que la nomenclature d'assemblage soit complète.
_RY = "Yageo RC0402FR-07%sL"
MPN_PASSIFS = {
    ("0", "R_0402_1005Metric"): "Yageo RC0402JR-070RL",
    ("0", "R_0603_1608Metric"): "Yageo RC0603JR-070RL",
    ("0", "R_1206_3216Metric"): "Vishay CRCW12060000Z0EA (cavalier 3,5 A)",
    ("0", "R_2512_6332Metric"): "Vishay CRCW25120000Z0EG (cavalier 7 A)",
    ("33", "R_0402_1005Metric"): _RY % "33R", ("100", "R_0402_1005Metric"): _RY % "100R",
    ("330", "R_0402_1005Metric"): _RY % "330R", ("1k", "R_0402_1005Metric"): _RY % "1K",
    ("4.7k", "R_0402_1005Metric"): _RY % "4K7", ("5.1k", "R_0402_1005Metric"): _RY % "5K1",
    ("6.49k", "R_0402_1005Metric"): _RY % "6K49", ("10k", "R_0402_1005Metric"): _RY % "10K",
    ("15k", "R_0402_1005Metric"): _RY % "15K", ("22.1k", "R_0402_1005Metric"): _RY % "22K1",
    ("24.9k", "R_0402_1005Metric"): _RY % "24K9", ("49.9k", "R_0402_1005Metric"): _RY % "49K9",
    ("100k", "R_0402_1005Metric"): _RY % "100K", ("432k", "R_0402_1005Metric"): _RY % "432K",
    ("1M", "R_0402_1005Metric"): _RY % "1M",
    ("120", "R_0603_1608Metric"): "Yageo RC0603FR-07120RL",
    ("680", "R_0603_1608Metric"): "Yageo RC0603FR-07680RL",
    ("60.4", "R_0805_2012Metric"): "Yageo RC0805FR-0760R4L",
    ("0.56", "R_0805_2012Metric"): "Panasonic ERJ-6BQFR56V (1 %, 0,33 W)",
    ("33", "R_Array_Convex_4x0402"): "Yageo YC124-JR-0733RL",
    ("15p", "C_0402_1005Metric"): "Murata GRM1555C1H150JA01D",
    ("27p", "C_0402_1005Metric"): "Murata GRM1555C1H270JA01D",
    ("DNP", "C_0402_1005Metric"): "Murata GRM1555C1H121JA01D (120 pF si monte)",
    ("1n", "C_0402_1005Metric"): "Murata GRM155R71H102KA01D",
    ("4.7n", "C_0402_1005Metric"): "Murata GRM155R71H472KA01D",
    ("10n", "C_0402_1005Metric"): "Murata GRM155R71H103KA88D",
    ("100n", "C_0402_1005Metric"): "Murata GRM155R71C104KA88D",
    ("220n", "C_0402_1005Metric"): "Murata GRM155R71A224KE01D",
    ("1u", "C_0603_1608Metric"): "Murata GRM188R71C105KA12D",
    ("2.2u", "C_0603_1608Metric"): "Murata GRM188R71A225KE15D",
    ("4.7u", "C_0603_1608Metric"): "Murata GRM188R61C475KAAJD",
    ("10u", "C_0603_1608Metric"): "Murata GRM188R61A106KE69D",
    ("100n 50V", "C_0603_1608Metric"): "Murata GRM188R71H104KA93D",
    ("100n 100V", "C_0603_1608Metric"): "Murata GRM188R72A104KA35D",
    ("4.7u", "C_0805_2012Metric"): "Murata GRM21BR71A475KA73L",
    ("10u", "C_0805_2012Metric"): "Murata GRM21BR61C106KE15L",
    ("22u", "C_0805_2012Metric"): "Murata GRM21BZ71A226KE15L",
    ("22u", "C_1206_3216Metric"): "Murata GRM31CR71A226KE15L",
    ("47u", "C_1210_3225Metric"): "Murata GRM32ER70J476KE20L",
    ("2.2u 100V", "C_1210_3225Metric"): "Murata GRM32ER72A225KA35L",
    ("10u 50V", "C_1210_3225Metric"): "Murata GRM32ER71H106KA12L",
    ("1n 2kV", "C_1808_4520Metric"): "KEMET C1808X102KGRACTU",
    ("100u 50V", "CP_Elec_8x10.5"): "Panasonic EEE-FK1H101P",
}


def place(lib_id, x, y, value, ref=None, unit=1, fp="", fields=None, key=None, dnp=False, rot=0):
    """Place un symbole ; renvoie {numéro: (X, Y)} des broches en coordonnées feuille."""
    if lib_id not in USED_LIBS:
        USED_LIBS.append(lib_id)
    power = lib_id.startswith("power:")
    if ref is None:
        nm = lib_id.split(":")[1]
        prefix = "#PWR" if power else ("FB" if nm.startswith("Ferrite") else "RV" if nm == "Varistor" else
                                       "D" if (nm == "D" or nm.startswith(("D_", "LED")) or lib_id.startswith(("Power_Protection:", "Diode:"))) else
                                       "F" if nm in ("Polyfuse", "Fuse") else
                                       "TP" if nm == "TestPoint" else "Q" if lib_id.startswith("Transistor_FET:") else
                                       {"C": "C", "R": "R", "L": "L"}.get(nm[:1], "X"))
        if power and "PWR_FLAG" in lib_id:
            prefix = "#FLG"
        ref = next_ref(prefix)
    elif not lib_id.startswith("power:"):
        USED_REFS.add(ref)
    x, y = snap(x), snap(y)
    k = key or "%s-%s-%d" % (ref, lib_id, unit)
    def _rot(px, py):                       # rotation trigonométrique (repère symbole, y vers le haut)
        return {0: (px, py), 90: (-py, px), 180: (-px, -py), 270: (py, -px)}[rot % 360]
    pins = {num: (x + _rot(px, py)[0], y - _rot(px, py)[1])
            for (u, num), (px, py) in pins_of(lib_id).items() if u in (0, unit)}
    big = lib_id.startswith("ECU_CPU:")
    if big:                                    # textes au-dessus du corps du RA8D1
        top = min(py for _, py in pins.values()) - y
        rdy, vdy = top - 6.35, top - 3.81
    elif power:
        down = lib_id.endswith(":GND")
        rdy, vdy = 0, (5.08 if down else -3.81)
        if rot == 180:
            rdy, vdy = 0, 5.08                 # symbole tourné vers le bas : texte dessous
        elif rot:
            rdy, vdy = 0, 0
    else:
        rdy, vdy = -3.81, 3.81
    if lib_id in ("Device:R", "Device:C", "Device:C_Polarized", "Device:R_Pack04"):
        mpn = MPN_PASSIFS.get((value, fp.split(":")[-1]))
        if mpn is None:
            raise SystemExit("MPN manquant pour %s %s %s" % (lib_id, value, fp))
        fields = dict(fields or {}, MPN=mpn)
    props = [("Reference", ref, rdy, power),
             ("Value", value, vdy, False),
             ("Footprint", fp, 0, True), ("Datasheet", "", 0, True)]
    for kk, vv in (fields or {}).items():
        props.append((kk, vv, 0, True))
    s = ['  (symbol (lib_id "%s") (at %s %s %d) (unit %d) (exclude_from_sim no) (in_bom %s) (on_board %s) (dnp %s) (uuid "%s")\n'
         % (lib_id, g(x), g(y), rot, unit, "no" if power else "yes", "no" if power else "yes", "yes" if dnp else "no", uid(k))]
    for n, v, dy, hide in props:
        fang = 90 if (power and rot == 90) else 0           # texte lisible malgré la rotation
        s.append('    (property "%s" "%s" (at %s %s %d) (effects (font (size 1.27 1.27))%s))\n'
                 % (n, v, g(x + (2.54 if not power and not big and n in ("Reference", "Value") else
                              ((5.08 if lib_id.endswith(":GND") else -5.08) if power and rot == 90 else 0))), g(y + dy), fang,
                    " (hide yes)" if hide else (" (justify left)" if not power and not big and n in ("Reference", "Value") else "")))
    for num in pins:
        s.append('    (pin "%s" (uuid "%s"))\n' % (num, uid(k + "-pin-" + num)))
    s.append('    (instances (project "%s" (path "%s" (reference "%s") (unit %d))))\n  )\n' % (PROJECT, PATH, ref, unit))
    ITEMS.append("".join(s))
    return pins


def label(name, x, y, side="left", glob=False):
    """Étiquette de net. side = côté vers lequel le texte s'étend depuis le point."""
    ang = {"left": 180, "right": 0, "up": 90, "down": 270}[side]
    just = {"left": "right", "right": "left", "up": "left", "down": "right"}[side]
    x, y = snap(x), snap(y)
    k = "lbl-%s-%s-%s" % (name, g(x), g(y))
    if glob:
        ITEMS.append('  (global_label "%s" (shape bidirectional) (at %s %s %d) (fields_autoplaced yes)\n'
                     '    (effects (font (size 1.27 1.27)) (justify %s)) (uuid "%s")\n'
                     '    (property "Intersheetrefs" "${INTERSHEET_REFS}" (at %s %s 0) (effects (font (size 1.27 1.27)) (hide yes))))\n'
                     % (name, g(x), g(y), ang, just, uid(k), g(x), g(y)))
    else:
        ITEMS.append('  (label "%s" (at %s %s %d) (effects (font (size 1.27 1.27)) (justify %s bottom)) (uuid "%s"))\n'
                     % (name, g(x), g(y), ang, just, uid(k)))


def wire(x1, y1, x2, y2):
    x1, y1, x2, y2 = snap(x1), snap(y1), snap(x2), snap(y2)
    ITEMS.append('  (wire (pts (xy %s %s) (xy %s %s)) (stroke (width 0) (type default)) (uuid "%s"))\n'
                 % (g(x1), g(y1), g(x2), g(y2), uid("w-%s-%s-%s-%s" % (g(x1), g(y1), g(x2), g(y2)))))


def noconnect(x, y):
    x, y = snap(x), snap(y)
    ITEMS.append('  (no_connect (at %s %s) (uuid "%s"))\n' % (g(x), g(y), uid("nc-%s-%s" % (g(x), g(y)))))


def text(t, x, y, size=1.27):
    ITEMS.append('  (text "%s" (exclude_from_sim no) (at %s %s 0) (effects (font (size %s %s)) (justify left bottom)) (uuid "%s"))\n'
                 % (t.replace('"', "'"), g(snap(x)), g(snap(y)), g(size), g(size), uid("txt-" + t[:40] + g(x) + g(y))))


def gnd(pt):
    place("power:GND", pt[0], pt[1], "GND")


def rail(pt, net):
    """Relie un point à un rail : symbole d'alimentation pour +3V3 / +3.3VA / GND, sinon étiquette locale."""
    if net == "GND":
        gnd(pt)
    elif net in ("+3V3", "+3.3VA", "+5V"):
        place("power:" + net, pt[0], pt[1], net)
    else:
        label(net, pt[0], pt[1], "up", glob=net in GLOBAL_RAILS)


GLOBAL_RAILS = {"VBATT"}       # rails non « power » partagés entre feuilles
FP_C0402 = "Capacitor_SMD:C_0402_1005Metric"
FP_R0402 = "Resistor_SMD:R_0402_1005Metric"


def cap(x, y, value, net, fp=FP_C0402, mpn="", near="", net2="GND"):
    f = {}
    if mpn:
        f["MPN"] = mpn
    if near:
        f["Placement"] = "au plus près de " + near
    p = place("Device:C", x, y, value, fp=fp, fields=f)
    rail(p["1"], net)
    rail(p["2"], net2)
    return p


def res(x, y, value, top, bottom, fp=FP_R0402, dnp=False, fields=None):
    p = place("Device:R", x, y, value, fp=fp, dnp=dnp, fields=fields)
    for num, net in (("1", top), ("2", bottom)):
        if net:
            rail(p[num], net)
    return p

# ---------------------------------------------------------------- nets des ports (BROCHAGE)
GPIO_NETS = {
    "Touche 1": "KEY1", "Touche 2": "KEY2", "Touche 3": "KEY3", "Touche 4": "KEY4",
    "Poussoir du codeur": "ENC_SW", "Voyant Marche": "LED_RUN", "Voyant Alarme": "LED_ALARM",
    "Voyant Bus": "LED_BUS", "Voyant Défaut": "LED_FAULT", "Écran : validation (DISP)": "LCD_DISP",
    "Identifiant de carte (entrée)": "BOARD_ID", "Chien de garde TPS3431 : WDI": "WDT_WDI",
    "Coupure de la trame de vie": "HEARTBEAT_CUT", "PHY Ethernet : réinitialisation": "ETH_RST#",
    "Terminaison CAN commutable": "CAN_TERM_EN", "Tactile : réinitialisation": "TOUCH_RST#",
    "LED d'état (carte CPU)": "LED_STATUS", "Chien de garde TPS3431 : activation (SET1)": "WDT_SET1",
}
SIG_NETS = {
    "CRX0": "CAN0_RX", "CTX0": "CAN0_TX", "TXD1": "CONSOLE_TX", "RXD1": "CONSOLE_RX",
    "TXD2": "RS485_1_TX", "RXD2": "RS485_1_RX", "DE2": "RS485_1_DE",
    "TXD4": "RS485_2_TX", "RXD4": "RS485_2_RX", "DE4": "RS485_2_DE",
    "MISO": "FRAM_MISO", "MOSI": "FRAM_MOSI", "RSPCK": "FRAM_SCK", "SSL": "FRAM_CS#",
    "SCL1": "I2C_SCL", "SDA1": "I2C_SDA", "GTIOC0A": "ENC_A", "GTIOC0B": "ENC_B",
    "GTIOC1A": "LCD_BL_PWM", "RTCIC1": "TAMPER", "IRQ0": "TOUCH_INT#", "IRQ1": "PWR_FAIL#",
    "AN (24 V)": "ADC_24V", "AN (5 V)": "ADC_5V", "AN (3,3 V)": "ADC_3V3", "AN (température)": "ADC_TEMP",
    "USB_VBUS": "USB_VBUS", "USB_DP": "USB_DP", "USB_DM": "USB_DM",
    "TCK/SWCLK": "SWCLK", "TMS/SWDIO": "SWDIO", "TDO/SWO (trace)": "SWO", "MD (mode de démarrage)": "MD",
    "EXTAL": "XTAL_IN", "XTAL": "XTAL_OUT",
}
LOCAL_NETS = {"XTAL_IN", "XTAL_OUT", "MD", "LED_STATUS"}   # nets propres à cette feuille


def port_nets():
    md = open(os.path.join(ROOT, "hw", "BROCHAGE_RA8D1.md"), encoding="utf-8").read()
    rows = re.findall(r"^\| ([^|]+?) \| ([^|]+?) \| (P[0-9A-B]{3}) \| ([A-R]\d{1,2}) \|$", md, re.M)
    nets = {}
    for func, sig, port, ball in rows:
        if func == "SDRAM":
            m = re.search(r"\((?:SDRAM )?([^)]+)\)", sig)
            n = "SDRAM_" + (m.group(1) if m else sig).replace(" ", "")
        elif func.startswith("GLCDC"):
            n = re.sub(r"\s*\(.*\)", "", sig)
        elif func.startswith("OSPI"):
            n = sig.replace("OM_", "OSPI_")
        elif func.startswith("Ethernet"):
            n = sig
        elif func == "GPIO":
            n = GPIO_NETS[sig]
        else:
            n = SIG_NETS[sig]
        nets[ball] = n
    assert len(set(nets.values())) == len(nets), "nom de net en double"
    return nets

# ---------------------------------------------------------------- contenu de la feuille
def build():
    nets = port_nets()
    U = "ECU_CPU:RA8D1_BGA224"
    allpins = pins_of(U)
    units = sorted({u for u, _ in allpins if u > 0})
    lib = libsym(U)
    names = {num: nm for nm, num in re.findall(r'\(name "([^"]*)".*?\(number "([^"]+)"', lib, re.S)}

    # --- unité 1 : alimentations (en haut à gauche)
    ux, uy = 80, 110
    p = place(U, ux, uy, "R7FA8D1AHECBD", ref="U1", unit=1, fp="ECU_CPU:BGA-224_13x13mm_P0.8mm",
              fields={"MPN": "R7FA8D1AHECBD"})
    PWR = {"VCC": "+3V3", "VCC2": "+3V3", "VCC_DCDC": "+3V3", "VCC_USB": "+3V3", "VCC_USBHS": "+3V3",
           "AVCC_USBHS": "+3V3", "AVCC0": "+3.3VA", "VREFH": "+3.3VA", "VREFH0": "+3.3VA",
           "VCL": "VCL", "VLO": "VLO", "VBATT": "VBATT", "RES": "RESET#", "XCIN": "XCIN", "XCOUT": "XCOUT"}
    for num, (x, y) in p.items():
        nm = names[num]
        if nm.startswith(("VSS", "AVSS", "VREFL")):
            wire(x, y, x + 5.08, y)                # talon puis masse tournée vers la droite
            place("power:GND", x + 5.08, y, "GND", rot=90)
        elif nm in ("USBHS_DP", "USBHS_DM", "USBHS_RREF"):
            noconnect(x, y)                        # USBHS inutilisé : tableau 19.3
        elif PWR[nm] in ("+3V3", "+3.3VA"):
            wire(x, y, x - 5.08, y)
            place("power:" + PWR[nm], x - 5.08, y, PWR[nm], rot=90)
        else:
            label(PWR[nm], x, y, "left", glob=PWR[nm] in ("RESET#", "VBATT"))
    # drapeaux d'alimentation : les régulateurs sont sur la feuille Alimentation (à venir)
    for i, net in enumerate(("+3V3", "GND")):        # +3.3VA : piloté par le TPS7A20 (feuille Alimentation)
        fx, fy = 20 + 25 * i, 50
        place("power:" + net, fx, fy, net)
        wire(fx, fy, fx + 7.62, fy)
        place("power:PWR_FLAG", fx + 7.62, fy, "PWR_FLAG")
    text("U1 unité 1 : alimentations. Mode DCDC (R01AN7087 §1.2). USBHS inutilisé : DP/DM/RREF ouverts, "
         "VCC_USBHS et AVCC_USBHS sur VCC (R01UH0995 tableau 19.3).", 20, 20, 1.8)

    # --- unités 2 à 13 : ports, en grille à droite
    col_x = [250, 370, 490, 610, 730]
    row_y = [70, 190, 310]
    k = 0
    free = []
    for u in units[1:]:
        x0, y0 = col_x[k % len(col_x)], row_y[k // len(col_x)]
        k += 1
        p = place(U, x0, y0, "R7FA8D1AHECBD", ref="U1", unit=u, fp="ECU_CPU:BGA-224_13x13mm_P0.8mm")
        for num, (x, y) in p.items():
            side = "left" if x < x0 else "right"
            if num in nets:
                n = nets[num]
                label(n, x, y, side, glob=n not in LOCAL_NETS)
            else:
                noconnect(x, y)
                free.append(names[num].split("/")[0])
    text("Ports libres (%d) : non connectés ; à configurer en sortie au niveau bas dans le FSP "
         "(R01UH0995 tableau 19.3)." % len(free), 250, 420, 1.8)

    # --- découplage (sous l'unité 1)
    y1 = 230
    text("Découplage : 1 condensateur par bille, au plus près (R01AN7087 tableau 1, kit EK-RA8D1 page 9).", 20, y1 - 12, 1.5)
    vcc = ["F12", "G12", "G9", "H9", "J9", "J6"]
    x = 20
    for b in vcc:
        cap(x, y1, "100n", "+3V3", near="VCC " + b); x += 10
    cap(x, y1, "10u", "+3V3", fp="Capacitor_SMD:C_0603_1608Metric", near="anneau VCC"); x += 10
    for b in ("J3", "P3"):
        cap(x, y1, "100n", "+3V3", near="VCC2 " + b); x += 10
    cap(x, y1, "100n", "+3V3", near="VCC_USB A13"); x += 10
    cap(x, y1, "100n", "+3V3", near="VCC_USBHS F13"); x += 10

    # DCDC : VCC_DCDC 100n + 22u ; VLO -> 2,2 uH -> VCL ; 47u vers VSS_DCDC
    y2 = y1 + 30
    text("Régulateur DCDC interne (R01AN7087 §1.2, tableau 3) : pistes courtes et larges, VSS_DCDC (J1) relié au plan de masse en un seul point.", 20, y2 - 12, 1.5)
    cap(20, y2, "100n", "+3V3", near="VCC_DCDC G1/G2")
    cap(30, y2, "22u", "+3V3", fp="Capacitor_SMD:C_1206_3216Metric", mpn="GRM31CR70J226KE19", near="VCC_DCDC G1/G2")
    lp = place("Device:L", 50, y2, "2.2u", fp="ECU_CPU:L_TDK_SPM5020",
               fields={"MPN": "TDK SPM5020T-2R2M-LR (2,2 uH, 4,6 A, DCR 37 mOhm)"})
    label("VLO", lp["1"][0], lp["1"][1], "up")
    label("VCL", lp["2"][0], lp["2"][1], "down")
    cap(65, y2, "47u", "VCL", fp="Capacitor_SMD:C_1210_3225Metric", mpn="GRM32ER70J476KE20", near="sortie de l'inductance")
    x = 80
    for b in ("A8", "F1", "G6", "H6", "K15", "R6"):
        cap(x, y2, "220n", "VCL", near="VCL " + b); x += 10
    place("power:PWR_FLAG", 150, y2 + 2, "PWR_FLAG")
    label("VCL", 150, y2 + 2, "right")

    # analogique
    y3 = y2 + 30
    text("Analogique : AVCC0, VREFH, VREFH0 sur +3.3VA (LDO TPS7A20, feuille Alimentation).", 20, y3 - 12, 1.5)
    cap(20, y3, "2.2u", "+3.3VA", fp="Capacitor_SMD:C_0603_1608Metric", near="AVCC0 N8")
    cap(30, y3, "100n", "+3.3VA", near="AVCC0 N8")
    cap(40, y3, "100n", "+3.3VA", near="VREFH R8")
    cap(50, y3, "100n", "+3.3VA", near="VREFH0 R9")

    # VBATT : CR2032 par diode Schottky (pile non rechargeable, R01UH0995 §11.1.3)
    y4 = y3 + 30
    text("Sauvegarde RTC : pile CR2032 par diode Schottky à faible seuil (R01UH0995 §11.1.3).", 20, y4 - 12, 1.5)
    cap(20, y4, "100n", "VBATT", near="VBATT K14")
    d = place("Device:D_Schottky", 40, y4 - 5, "BAT54WS", fp="Diode_SMD:D_SOD-323", fields={"MPN": "BAT54WS"})
    label("VBATT", d["1"][0], d["1"][1], "left", glob=True)      # cathode
    label("VBAT_CELL", d["2"][0], d["2"][1], "right")
    bt = place("Device:Battery_Cell", 60, y4, "CR2032", ref="BT1", fp="Battery:BatteryHolder_Keystone_3034_1x20mm",
               fields={"MPN": "Keystone 3034 + CR2032"})
    label("VBAT_CELL", bt["1"][0], bt["1"][1], "up")
    gnd(bt["2"])
    place("power:PWR_FLAG", 80, y4 + 2, "PWR_FLAG")
    label("VBATT", 80, y4 + 2, "right", glob=True)

    # quartz
    y5 = y4 + 30
    text("Quartz au plus près des billes, sans autre signal entre le quartz et le MCU (R01AN7087 §5.8). Valeurs du kit EK-RA8D1.", 20, y5 - 12, 1.5)
    y1p = place("Device:Crystal_GND24", 40, y5, "20 MHz", ref="Y1", fp="Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm",
                fields={"MPN": "ABM8-20.000MHZ-10-B1U-T"})
    label("XTAL_IN", y1p["1"][0], y1p["1"][1], "left")
    label("XTAL_OUT", y1p["3"][0], y1p["3"][1], "right")
    gnd(y1p["2"]); gnd(y1p["4"])
    c = cap(25, y5 + 12, "15p", "XTAL_IN")
    c = cap(55, y5 + 12, "15p", "XTAL_OUT")
    y2p = place("Device:Crystal", 100, y5, "32.768 kHz", ref="Y2", fp="Crystal:Crystal_SMD_2012-2Pin_2.0x1.2mm",
                fields={"MPN": "ABS06-32.768KHZ-1-T (CL a verifier avec 27 pF)"})
    label("XCIN", y2p["1"][0], y2p["1"][1], "left")
    label("XCOUT", y2p["2"][0], y2p["2"][1], "right")
    cap(85, y5 + 12, "27p", "XCIN")
    cap(115, y5 + 12, "27p", "XCOUT")

    # reset, MD, SWD, LED
    y6 = y5 + 40
    text("RES : rappel vers VCC, sans condensateur (R01AN7087 §6.1) ; sorties à drain ouvert seulement (TPS3431, bouton, sonde).", 20, y6 - 12, 1.5)
    r = res(20, y6, "10k", "+3V3", None)
    label("RESET#", r["2"][0], r["2"][1], "down", glob=True)
    sw = place("Switch:SW_Push", 40, y6, "RESET", ref="SW1", fp="Button_Switch_SMD:SW_SPST_PTS645Sx43SMTR92",
               fields={"MPN": "C&K PTS645SM43SMTR92 LFS"})
    label("RESET#", sw["1"][0], sw["1"][1], "left", glob=True)
    gnd(sw["2"])
    # MD : 1 = démarrage normal ; cavalier vers 0 V = démarrage SCI/USB ; option E2 (MD sur SWCLK)
    r = res(70, y6, "10k", "+3V3", None)
    label("MD", r["2"][0], r["2"][1], "down")
    jp = place("Jumper:SolderJumper_2_Open", 85, y6 + 8, "BOOT", ref="JP1",
               fp="Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm",
               fields={"Note": "ferme = demarrage SCI/USB (MD = 0)"})
    label("MD", jp["1"][0], jp["1"][1], "left")
    gnd(jp["2"])
    r = place("Device:R", 105, y6, "0", fp=FP_R0402, dnp=True,
              fields={"Note": "option E2 Lite : MD sur SWCLK (R01AN7087 §3), non monte"})
    label("MD", r["1"][0], r["1"][1], "up")
    label("SWCLK", r["2"][0], r["2"][1], "down", glob=True)

    j = place("Connector_Generic:Conn_02x05_Odd_Even", 150, y6 + 5, "SWD", ref="J1",
              fp="Connector_PinHeader_1.27mm:PinHeader_2x05_P1.27mm_Vertical_SMD",
              fields={"MPN": "Samtec FTSH-105-01-L-DV-K (Cortex Debug 10 broches)"})
    swd = {"1": "+3V3", "2": "SWDIO", "3": "GND", "4": "SWCLK", "5": "GND", "6": "SWO",
           "7": None, "8": None, "9": "GND", "10": "RESET#"}
    for num, net in swd.items():
        x, y = j[num]
        side = "left" if int(num) % 2 else "right"
        if net is None:
            noconnect(x, y)                         # 7 : détrompeur ; 8 : TDI (P208 utilisé en GPIO)
        elif net in ("+3V3", "GND"):
            rail((x, y), net)
        else:
            label(net, x, y, side, glob=True)
    text("J1 : Cortex Debug 10 broches 1,27 mm, SWD + SWO (E2 Lite, J-Link). Broche 8 (TDI) libre : P208 sert de GPIO.", 120, y6 - 6, 1.5)

    r = res(200, y6, "1k", None, None)
    label("LED_STATUS", r["1"][0], r["1"][1], "up")
    led = place("Device:LED", 200, y6 + 15, "vert", fp="LED_SMD:LED_0603_1608Metric",
                fields={"MPN": "Wurth 150060GS75000"})
    label("LED_STATUS_A", led["2"][0], led["2"][1], "up")     # anode (broche 2)
    label("LED_STATUS_A", r["2"][0], r["2"][1], "down")
    gnd(led["1"])

    # points de test
    y7 = y6 + 40
    text("Points de test de mise en route (pas de carte de référence).", 20, y7 - 12, 1.5)
    for i, net in enumerate(("+3V3", "+3.3VA", "VCL", "VBATT", "RESET#", "SWO", "GND")):
        tp = place("Connector:TestPoint", 20 + 15 * i, y7, net, ref=next_ref("TP"), fp="TestPoint:TestPoint_Pad_D1.0mm")
        pt = tp["1"]
        if net in ("GND", "+3V3", "+3.3VA"):
            rail(pt, net)
        else:
            label(net, pt[0], pt[1], "down", glob=net in ("RESET#", "SWO", "VBATT"))
    return len(free)


def write_sheet(path, title, paper, items, libs, file_uuid):
    out = ['(kicad_sch (version 20250114) (generator "eeschema") (generator_version "9.0")\n',
           '  (uuid "%s")\n  (paper "%s")\n' % (file_uuid, paper),
           '  (title_block (title "%s") (company "ECU Chaufferie") (rev "A") (comment 1 "Genere par hw/kicad/cpu/gen_schema_cpu.py, ne pas modifier a la main"))\n' % title,
           '  (lib_symbols\n']
    for l in libs:
        out.append("    " + embedded(l).replace("\n", "\n    ") + "\n")
    out.append("  )\n")
    out += items
    out.append(")\n")
    open(path, "w", encoding="utf-8", newline="\n").write("".join(out))


def write_root():
    s = ['(kicad_sch (version 20250114) (generator "eeschema") (generator_version "9.0")\n',
         '  (uuid "%s")\n  (paper "A4")\n' % ROOT_UUID,
         '  (title_block (title "Carte CPU RA8D1") (company "ECU Chaufferie") (rev "A"))\n',
         '  (lib_symbols)\n']
    for k, (name, fname, suid, fuid, salt, paper) in enumerate(SHEETS):
        x = 30.48 + 63.5 * (k % 4)                       # 4 cadres par rangée (A4)
        y = 30.48 + 45.72 * (k // 4)
        s += ['  (sheet (at %s %s) (size 50.8 25.4) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no)\n' % (g(x), g(y)),
              '    (stroke (width 0.1524) (type solid)) (fill (color 0 0 0 0)) (uuid "%s")\n' % suid,
              '    (property "Sheetname" "%s" (at %s %s 0) (effects (font (size 1.27 1.27)) (justify left bottom)))\n'
              % (name, g(x), g(y - 0.71)),
              '    (property "Sheetfile" "%s" (at %s %s 0) (effects (font (size 1.27 1.27)) (justify left top)))\n'
              % (fname, g(x), g(y + 25.99)),
              '    (instances (project "%s" (path "/%s" (page "%d"))))\n  )\n' % (PROJECT, ROOT_UUID, k + 2)]
    s += ['  (text "Schema de la carte CPU en 7 feuilles '
          '(voir hw/kicad/README.md)" (exclude_from_sim no) (at 30.48 132 0) (effects (font (size 1.27 1.27)) '
          '(justify left bottom)) (uuid "%s"))\n' % str(uuid.uuid5(NS, "root-txt")),
          '  (sheet_instances (path "/" (page "1")))\n)\n']
    open(os.path.join(HERE, "ecu_cpu.kicad_sch"), "w", encoding="utf-8", newline="\n").write("".join(s))


if __name__ == "__main__":
    exec(open(os.path.join(HERE, "sheet_alim.py"), encoding="utf-8").read())   # feuille 1
    exec(open(os.path.join(HERE, "sheet_mem.py"), encoding="utf-8").read())    # feuille 3
    exec(open(os.path.join(HERE, "sheet_lcd.py"), encoding="utf-8").read())    # feuille 4
    exec(open(os.path.join(HERE, "sheet_com.py"), encoding="utf-8").read())    # feuille 5
    exec(open(os.path.join(HERE, "sheet_svc.py"), encoding="utf-8").read())    # feuille 6
    exec(open(os.path.join(HERE, "sheet_conn.py"), encoding="utf-8").read())   # feuille 7
    builders = {"Alimentation": build_power, "MCU": build, "Mémoires": build_mem, "Écran": build_lcd,
                "Communications": build_com, "Façade et service": build_svc, "Connecteurs": build_conn}
    for name, fname, suid, fuid, salt, paper in SHEETS:
        SALT, PATH = salt, "/%s/%s" % (ROOT_UUID, suid)
        ITEMS.clear()
        USED_LIBS.clear()
        r = builders[name]()
        write_sheet(os.path.join(HERE, fname), name, paper, ITEMS, USED_LIBS, fuid)
        print("feuille %s : %d objets, %d bibliotheques (%s)" % (name, len(ITEMS), len(USED_LIBS), r))
    write_root()
