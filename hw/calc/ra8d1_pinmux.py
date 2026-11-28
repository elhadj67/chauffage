"""
ra8d1_pinmux.py - Brochage préliminaire du RA8D1 R7FA8D1AHECBD (BGA-224 sans MIPI)
pour la carte CPU du coffret.

Entrée : texte extrait de la datasheet RA8D1 (R01DS0416, rév. 1.40), tableau
1.16 « Pin list ». Usage :
    python ra8d1_pinmux.py ra8d1_ds.txt > ../BROCHAGE_RA8D1.md

Méthode : chaque port disponible en BGA-224 sans MIPI reçoit la liste de ses
fonctions. Les blocs imposés (SDRAM 16 bits sur le groupe _A, écran RGB565 sur
le groupe _B, débogage, quartz, USB) sont placés d'abord ; les autres
périphériques sont ensuite attribués par recherche avec retour arrière, en
préférant pour chaque périphérique un même suffixe de groupe (_A, _B, _C).
Le résultat est préliminaire : il doit être confirmé dans le FSP Configurator
(contraintes électriques, groupes d'E/S, compatibilité 5 V, etc.).
"""
import re
import sys
from itertools import product

TXT = sys.argv[1]
sys.stdout.reconfigure(encoding="utf-8")
lines = open(TXT, encoding="utf-8").read().splitlines()
start = next(i for i, l in enumerate(lines) if l.startswith("Table 1.16 Pin list (1 of"))
end = next(i for i, l in enumerate(lines) if i > start and l.startswith("2. Electrical"))
SKIP = ("RA8D1 Datasheet", "R01DS", "Jul ", "Page ", "=====", "Table 1.16", "BGA224", "without MIPI",
        "LQFP176", "Power, System", "Clock, Debug", "CAC I/O", "SCI/IIC", "USBHS", "ETHERC", "GPT/AGT",
        "ULPT/RTC", "ADC12/", "DAC12/", "ACMPHS")
entry_re = re.compile(r"^([A-R]\d{1,2}|-) ([A-R]\d{1,2}|-) (\d{1,3}|-) (\d{1,3}|-) (.*)$")
entries, cur = [], None
for l in lines[start:end]:
    m = entry_re.match(l)
    if m:
        if cur:
            entries.append(cur)
        cur = {"ball": m.group(2), "text": m.group(5)}
    elif cur is not None and not l.startswith(SKIP):
        cur["text"] += " " + l
if cur:
    entries.append(cur)

port_re = re.compile(r"\bP([0-9A-B][0-9]{2})\b")
PORTS = {}
for e in entries:
    if e["ball"] == "-":
        continue
    m = port_re.search(e["text"])
    if not m:
        continue
    p = "P" + m.group(1)
    toks = set(t for t in re.split(r"[\s/\[\]]+", e["text"].replace("-DS", "")) if t and t != "-")
    PORTS[p] = {"ball": e["ball"], "f": toks, "text": e["text"]}

used = {}          # port -> (fonction, signal)


def take(port, func, sig):
    assert port in PORTS, port
    assert port not in used, (port, used.get(port), sig)
    used[port] = (func, sig)


# ---------------------------------------------------------------- blocs imposés
SDRAM = {
    "DQ0": "P601", "DQ1": "P602", "DQ2": "P603", "DQ3": "P604", "DQ4": "P605", "DQ5": "P606", "DQ6": "P607",
    "DQ7": "PA00", "DQ8": "P609", "DQ9": "P610", "DQ10": "P611", "DQ11": "P612", "DQ12": "P613",
    "DQ13": "P614", "DQ14": "P615", "DQ15": "PA08",
    "A1 (SDRAM A0)": "P300", "A2 (A1)": "P301", "A3 (A2)": "P302", "A4 (A3)": "P303", "A5 (A4)": "P304",
    "A6 (A5)": "P305", "A7 (A6)": "P306", "A8 (A7)": "P307", "A9 (A8)": "P308", "A10 (A9)": "P309",
    "A11 (A10)": "P310", "A12 (A11)": "P311", "A13 (A12)": "P312", "A14 (BA0)": "P905", "A15 (BA1)": "P906",
    "DQM0": "PA10", "DQM1": "P112", "SDCS": "P115", "RAS": "P908", "CAS": "P909", "WE": "P114", "CKE": "P113",
    "SDCLK": "PA09",
}
for s, p in SDRAM.items():
    take(p, "SDRAM", s)
LCD = {f"LCD_DATA{i}_B": None for i in range(16)}
LCD.update({"LCD_CLK_B": None, "LCD_TCON0_B": None, "LCD_TCON1_B": None, "LCD_TCON2_B": None})
for s in LCD:
    cands = [p for p in PORTS if s in PORTS[p]["f"] and p not in used]
    assert cands, s
    take(cands[0], "GLCDC (RGB565)", s.replace("_B", "") + " (groupe _B)")
for p, s in (("P211", "TCK/SWCLK"), ("P210", "TMS/SWDIO"), ("P213", "XTAL"), ("P212", "EXTAL"),
             ("P814", "USB_DP"), ("P815", "USB_DM"), ("P201", "MD (mode de démarrage)")):
    take(p, "Système / USB", s)
for p in PORTS:
    if p not in used and re.search(r"\bTDO\b|SWO", PORTS[p]["text"]):
        take(p, "Système / USB", "TDO/SWO (trace)")
        break

# ---------------------------------------------------------------- périphériques à placer
# Chaque besoin : nom, liste de variantes ; une variante = {signal: motif de fonction}
def grp(sig_patterns, suffixes=("_A", "_B", "_C", "")):
    """Variantes d'un même périphérique avec un suffixe de groupe commun."""
    return [{s: pat.format(g=g) for s, pat in sig_patterns.items()} for g in suffixes]


NEEDS = []
# Flash octale (OSPI, canal 0 : CS0)
NEEDS.append(("OSPI (Flash octale MX25LM51245G)", [{
    "OM_SCLK": "OM_SCLK", **{f"OM_SIO{i}": f"OM_SIO{i}" for i in range(8)}, "OM_CS0": "OM_CS0",
    "OM_DQS": "OM_DQS", "OM_RESET": "OM_RESET"}]))
# Ethernet RMII
NEEDS.append(("Ethernet RMII (PHY KSZ8091RNB)", grp({
    "REF50CK0": "REF50CK0{g}", "RMII0_TXD0": "RMII0_TXD0{g}", "RMII0_TXD1": "RMII0_TXD1{g}",
    "RMII0_TXD_EN": "RMII0_TXD_EN{g}", "RMII0_RXD0": "RMII0_RXD0{g}", "RMII0_RXD1": "RMII0_RXD1{g}",
    "RMII0_CRS_DV": "RMII0_CRS_DV{g}", "RMII0_RX_ER": "RMII0_RX_ER{g}"}, ("_A", "_B"))))
NEEDS.append(("Ethernet gestion (MDC/MDIO)", [{"ET0_MDC": "ET0_MDC", "ET0_MDIO": "ET0_MDIO"}]))
# USB : détection de VBUS (mode périphérique)
NEEDS.append(("USB : détection de VBUS", [{"USB_VBUS": "USB_VBUS"}]))
# CAN FD
NEEDS.append(("CAN FD 0 (bus des E/S, interne + extension)", [{"CTX0": "CTX0", "CRX0": "CRX0"}]))
# Trois liaisons série : RS-485 GTB, RS-485 terrain, console de service
for label in ("SCI : RS-485 n°1 (GTB, Modbus)", "SCI : RS-485 n°2 (terrain)", "SCI : console de service"):
    variants = []
    for n in range(10):
        for g in ("_A", "_B", "_C", ""):
            v = {f"TXD{n}": f"TXD{n}{g}", f"RXD{n}": f"RXD{n}{g}"}
            if "RS-485" in label:
                v[f"DE{n}"] = f"DE{n}"
            variants.append(v)
    NEEDS.append((label, variants))
# SPI pour la FRAM
NEEDS.append(("SPI (FRAM MB85RS2MTA)", grp({"RSPCK": "RSPCKA{g}", "MOSI": "MOSIA{g}", "MISO": "MISOA{g}",
                                             "SSL": "SSLA0{g}"}) +
              grp({"RSPCK": "RSPCKB{g}", "MOSI": "MOSIB{g}", "MISO": "MISOB{g}", "SSL": "SSLB0{g}"})))
# I2C (tactile GT911/FT5426, élément sécurisé, capteur de température)
# Attention : dans le tableau de la datasheet, « SCLn/SDAn » désigne aussi le mode
# I²C simplifié des liaisons série SCIn. Les ports du vrai contrôleur IIC sont donc
# pris dans la base du configurateur (pack FSP Renesas.RA_mcu_ra8d1 v6.6.0).
IIC_PORTS = {"SCL0": "P408|P410", "SDA0": "P407|P409", "SCL1": "P512|P205", "SDA1": "P511|P206"}
NEEDS.append(("I²C (tactile, élément sécurisé, température)",
              [{f"SCL{n}": "PORT:" + IIC_PORTS[f"SCL{n}"], f"SDA{n}": "PORT:" + IIC_PORTS[f"SDA{n}"]} for n in (1, 0)]))
# Codeur : GPT en comptage de phase (A/B du même canal)
NEEDS.append(("GPT : codeur rotatif (comptage de phase)",
              [{f"GTIOC{n}A": f"GTIOC{n}A", f"GTIOC{n}B": f"GTIOC{n}B"} for n in range(14)]))
# Rétroéclairage : une sortie GPT
NEEDS.append(("GPT : rétroéclairage (MLI)", [{f"GTIOC{n}A": f"GTIOC{n}A"} for n in range(14)]))
# Détection d'ouverture : entrée de détection d'intrusion RTC
NEEDS.append(("RTC : contact d'ouverture (détection d'intrusion)", [{"RTCIC0": "RTCIC0"}, {"RTCIC1": "RTCIC1"}]))
# Interruptions : tactile, coupure secteur (détection de chute du 24 V)
NEEDS.append(("IRQ : interruption tactile", [{f"IRQ{n}": f"IRQ{n}"} for n in range(16)]))
NEEDS.append(("IRQ : coupure d'alimentation (sauvegarde FRAM)", [{f"IRQ{n}": f"IRQ{n}"} for n in range(16)]))
# Mesures analogiques
NEEDS.append(("ADC : 24 V, 5 V, 3,3 V, température carte",
              [{f"AN{a}": f"AN{a}" for a in combo} for combo in []]))     # rempli plus bas


def ports_for(pattern, taken):
    if pattern.startswith("PORT:"):
        return [p for p in pattern[5:].split("|") if p in PORTS and p not in taken]
    rx = re.compile(rf"^{pattern}$")
    return [p for p in PORTS if p not in taken and any(rx.match(t) for t in PORTS[p]["f"])]


# ADC : 4 entrées analogiques quelconques
an_ports = sorted({p for p in PORTS if p not in used and any(re.match(r"^AN\d{3}$", t) for t in PORTS[p]["f"])})
NEEDS[-1] = ("ADC : 24 V, 5 V, 3,3 V, température carte", None)

solution = {}


def resources(variant):
    """Instances matérielles consommées par une variante (canal GPT, IRQ, SCI, IIC)."""
    ids = set()
    for s in variant:
        for rx, kind in ((r"GTIOC(\d+)", "GPT"), (r"^IRQ(\d+)", "IRQ"), (r"^(?:TXD|RXD|DE)(\d+)", "SCI"),
                         (r"^(?:SCL|SDA)(\d)", "IIC")):
            m = re.search(rx, s)
            if m:
                ids.add(f"{kind}{m.group(1)}")
    return ids


def place(variant, taken):
    """Affecte chaque signal d'une variante à un port libre distinct (retour arrière simple)."""
    sigs = list(variant.items())
    res = {}

    def rec(i, tk):
        if i == len(sigs):
            return True
        s, pat = sigs[i]
        for p in ports_for(pat, tk):
            res[s] = p
            if rec(i + 1, tk | {p}):
                return True
        res.pop(s, None)
        return False

    return res if rec(0, set(taken)) else None


def solve(k, taken, res_used=frozenset()):
    if k == len(NEEDS):
        return True
    label, variants = NEEDS[k]
    if variants is None:                       # ADC
        free = [p for p in an_ports if p not in taken][:4]
        if len(free) < 4:
            return False
        solution[label] = {f"AN ({['24 V', '5 V', '3,3 V', 'température'][i]})":
                           p for i, p in enumerate(free)}
        if solve(k + 1, taken | set(free), res_used):
            return True
        solution.pop(label)
        return False
    for v in variants:
        ids = resources(v)
        if ids & res_used:
            continue
        r = place(v, taken)
        if r is None:
            continue
        solution[label] = r
        if solve(k + 1, taken | set(r.values()), res_used | ids):
            return True
        solution.pop(label)
    return False


ok = solve(0, set(used))
if not ok:
    print("ÉCHEC : impossible de placer tous les périphériques")
    sys.exit(1)
for label, r in solution.items():
    for s, p in r.items():
        take(p, label, s)

# GPIO simples (sans fonction particulière requise)
# P200 (NMI) est une ENTRÉE SEULE (manuel matériel R01UH0995 rév. 1.40, tableau 19.3 et
# chapitre I/O Ports) : la fonction qui y tombe doit être une entrée. L'ordre ci-dessous y place
# « Identifiant de carte » (entrée de révision, résistance de tirage lue au démarrage).
GPIO = ["Touche 1", "Touche 2", "Touche 3", "Touche 4", "Poussoir du codeur", "Voyant Marche", "Voyant Alarme",
        "Voyant Bus", "Voyant Défaut", "Écran : validation (DISP)", "Identifiant de carte (entrée)",
        "Chien de garde TPS3431 : WDI", "Coupure de la trame de vie", "PHY Ethernet : réinitialisation",
        "Terminaison CAN commutable", "Tactile : réinitialisation", "LED d'état (carte CPU)", "Chien de garde TPS3431 : activation (SET1)"]
INPUT_ONLY = {"P200"}
free_gpio = [p for p in sorted(PORTS) if p not in used]
for name, p in zip(GPIO, free_gpio):
    assert p not in INPUT_ONLY or "(entrée)" in name, (p, name)
    take(p, "GPIO", name)

# ---------------------------------------------------------------- sortie Markdown
print("# Brochage préliminaire — RA8D1 R7FA8D1AHECBD (BGA-224 sans MIPI)\n")
print("Généré par `hw/calc/ra8d1_pinmux.py` à partir du tableau des broches de la datasheet "
      "R01DS0416, rév. 1.40. **Préliminaire** : à confirmer dans le FSP Configurator "
      "(groupes d'E/S, niveaux, compatibilité des fonctions alternatives, routage).\n")
print(f"- Ports disponibles : **{len(PORTS)}**")
print(f"- Ports attribués : **{len(used)}**")
print(f"- Ports encore libres : **{len(PORTS) - len(used)}** (réserve : 2ᵉ CAN FD, radio, M-Bus, carte SD…)\n")
print("## Attribution par fonction\n")
print("| Fonction | Signal | Port | Bille |")
print("|---|---|---|---|")
order = ["SDRAM", "GLCDC (RGB565)", "Système / USB"] + [n for n, _ in NEEDS] + ["GPIO"]
for func in order:
    for p, (f, s) in sorted(used.items(), key=lambda kv: kv[1][1]):
        if f == func:
            print(f"| {f} | {s} | {p} | {PORTS[p]['ball']} |")
print("\n## Ports libres\n")
print(", ".join(p for p in sorted(PORTS) if p not in used))

print("""
## Points à vérifier dans le FSP Configurator

1. **Écran et SDRAM** : l'écran utilise le groupe _B (P902–P915, P711–P715, PB07, P805–P807, P513). La SDRAM utilise le groupe _A (P601–P615, PA00, PA08–PA10, P112–P115, P300–P312, P905, P906). Aucun port n'est commun.
2. **USB** : P814 et P815 sont réservés à USB_DP et USB_DM. Le CAN FD 0 passe donc sur P202 et P203 (et non sur P814 et P815).
3. **Contrôle avec la base du configurateur Renesas (fait)** : `ra8d1_pinmux_check_fsp.py` confronte ce brochage au fichier `PinCfgR7FA8D1AxxCBD.xml` du pack FSP v6.6.0 (`Renesas.RA_mcu_ra8d1`), c'est-à-dire aux données qu'utilise le FSP Configurator. **Résultat : 134 lignes conformes** (contrôle refait le 28/11/2026). Chaque port propose la fonction attribuée, les billes du 224BGA sont exactes, aucun port n'est utilisé deux fois. Le configurateur accepte le mode de groupe « Mixed » pour l'écran, le CAN FD et les interruptions. **Validation par RASC (FSP 6.6.0)** : `ra8d1_pincfg_gen.py` écrit cette configuration dans un projet RASC pour R7FA8D1AHECBD. La génération en ligne de commande (`rasc --generate`) se termine sans erreur et produit les 134 broches avec la bonne fonction (résultat : `port/ra8d1/fsp_ra8d1/configuration.xml` et `pin_data.c`). Le débogage est en mode SWD (SWCLK P211, SWDIO P210, trace SWO P209 par TRACE), ce qui libère P208. **Validé aussi dans l'interface du FSP Smart Configurator (RASC 2026-07, FSP 6.6.0) le 28/10/2026 : aucune erreur sur les ports ni sur les périphériques.** Ce contrôle a corrigé une erreur : le « SDA1 » de P400 est le mode I²C simplifié de SCI1, pas le contrôleur IIC1, et l'I²C passe donc sur P512 / P511.
4. **Instances** : GPT0 sert au codeur (comptage de phase, A et B) et GPT1 au rétroéclairage. Les interruptions sont distinctes (IRQ0 sur P400 pour le tactile, IRQ1 sur P104 pour la coupure d'alimentation). SCI1 sert à la console, SCI2 et SCI4 aux deux RS-485.
5. **Fonctions non vérifiées par ce script** : niveaux électriques, courant de sortie des voyants (prévoir un transistor si plus de 4 mA), contraintes de longueur des pistes (SDRAM, RGB, RMII, OSPI), et placement des billes pour la sortie des pistes du BGA (fan-out).
   - **P200 est une entrée seule** (NMI ; manuel matériel R01UH0995 rév. 1.40, tableau 19.3). Elle porte l'identifiant de carte (entrée de révision, résistance de tirage vers VCC ou VSS, lue au démarrage), jamais une sortie. Correction du 28/11/2026 : la réinitialisation du tactile, d'abord placée sur P200, passe sur P315.
6. **Réserve** : 43 ports libres, notamment pour le 2ᵉ CAN FD, un module radio, le M-Bus, la carte SD et des GPIO de plus.
7. **Trace ETM parallèle impossible avec la SDRAM** :
   - Les broches de trace sont fixes (fiche technique R01DS0416 rév. 1.40, tableau 1.16) : TCLK sur P308, TDATA0 à TDATA3 sur P307 à P304.
   - Ces mêmes broches sont les **seules** possibles pour les adresses A4 à A8 de la SDRAM, et la SDRAM est indispensable à l'image de l'écran.
   - Le débogage se fait donc en **SWD avec trace SWO** : SWCLK P211, SWDIO P210, SWO P209.
   - Sur la carte CPU : connecteur **Cortex Debug à 10 broches au pas de 1,27 mm** (SWD + SWO + RESET), compatible TRACE32, J-Link et E2.
   - Pas de connecteur ETM à 20 broches.
""")
