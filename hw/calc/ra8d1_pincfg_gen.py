"""
ra8d1_pincfg_gen.py - Génère la section <raPinConfiguration> d'un projet Renesas RA
(RASC / e2 studio, FSP 6.6.0) à partir de hw/BROCHAGE_RA8D1.md.

Usage :
  python ra8d1_pincfg_gen.py PinCfgR7FA8D1AxxCBD.xml ../BROCHAGE_RA8D1.md configuration.xml
  -> remplace le contenu <pincfg ...> ... </pincfg> de configuration.xml
     (une copie de sauvegarde configuration.xml.bak est écrite à côté).

Le format reproduit celui qu'écrit le configurateur :
  côté port       : pXXX.gpio_mode.<mode>      (configurationId pXXX.gpio_mode)
                    pXXX.<périph>.<signal>     (configurationId pXXX)
  côté périphérique : <périph>.mode.<mode>     (configurationId <périph>.mode)
                    <périph>.<signal>.pXXX     (configurationId <périph>.<signal>)
"""
import re
import shutil
import sys

pinmap = open(sys.argv[1], encoding="utf-8").read()
md = open(sys.argv[2], encoding="utf-8").read()
conf_path = sys.argv[3]

funcs = {}
for port, per, sig in re.findall(r'<alt id="(p[0-9a-b]{3})\.([a-z0-9_]+)\.([a-z0-9_]+)"', pinmap):
    funcs.setdefault(port, set()).add((per, sig))

rows = re.findall(r"^\| ([^|]+?) \| ([^|]+?) \| (P[0-9A-B]{3}) \| ([A-R]\d{1,2}) \|$", md, re.M)

# Mode de fonctionnement retenu pour chaque périphérique (groupes mélangés autorisés)
MODES = {
    "sdram": "sdram.mode.custom.free", "glcd": "glcd.mode.custom.free", "ospi": "ospi.mode.custom.free",
    "ether_rmii": "ether_rmii.mode.rmii.free", "canfd0": "canfd0.mode.enabled.free",
    "sci1": "sci1.mode.asynchronousuart.free", "sci2": "sci2.mode.custom.free", "sci4": "sci4.mode.custom.free",
    "spi1": "spi1.mode.custom.free", "iic1": "iic1.mode.enabled.a", "usbfs": "usbfs.mode.custom.free",
    "gpt0": "gpt0.mode.gtiocaandgtiocb.free", "gpt1": "gpt1.mode.gtiocaorgtiocb.free",
    "irq0": "irq0.mode.custom.free", "irq1": "irq1.mode.custom.free", "rtc": "rtc.mode.custom.free",
    "adc1": "adc1.mode.custom.free", "cgc": "cgc.mode.custom.free", "system": "system.mode.custom.free",
    "jtag_fslash_swd": "jtag_fslash_swd.mode.swd.free", "trace": "trace.mode.custom.free",
}
PREF = ["sdram", "glcd", "ospi", "ether_rmii", "canfd0", "usbfs", "iic1", "spi1", "sci1", "sci2", "sci4",
        "gpt0", "gpt1", "irq0", "irq1", "rtc", "adc1", "cgc", "system", "jtag_fslash_swd", "trace"]
INPUTS = ("Touche", "Poussoir", "Identifiant")


def fsp_alt(func, sig, port):
    """Fonction FSP (périph, signal) correspondant à une ligne du brochage."""
    s = sig.lower().split(" ")[0]
    cands = funcs[port.lower()]
    want = {
        "SDRAM": lambda p, g: p == "sdram" and g == s,
        "GLCDC": lambda p, g: p == "glcd" and g == s,
        # Mode SWD : SWCLK / SWDIO ; TDO est verrouillé à « aucun », la trace SWO passe par TRACE
        "Système": lambda p, g: (p, g) == {"xtal": ("cgc", "xtal"), "extal": ("cgc", "extal"), "md": ("system", "md"),
                                            "tck/swclk": ("jtag_fslash_swd", "swclk"),
                                            "tms/swdio": ("jtag_fslash_swd", "swdio"),
                                            "tdo/swo": ("trace", "traceswo"), "usb_dp": ("usbfs", "usb_dp"),
                                            "usb_dm": ("usbfs", "usb_dm")}[s],
        "OSPI": lambda p, g: p == "ospi" and g == s,
        "Ethernet": lambda p, g: p == "ether_rmii" and (g == s or g == s.replace("et0_", "et0_")),
        "USB": lambda p, g: p == "usbfs" and g == "usb_vbus",
        "CAN": lambda p, g: p == "canfd0" and g == s,
        "SCI": lambda p, g: p.startswith("sci") and g == s,
        "SPI": lambda p, g: p == "spi1" and g.startswith(s),
        "I²C": lambda p, g: p == "iic1" and g == s,
        "GPT": lambda p, g: p.startswith("gpt") and g == s,
        "RTC": lambda p, g: p == "rtc" and g == s,
        "IRQ": lambda p, g: p == s and g in (s, s + "_dash_ds"),
        "ADC": lambda p, g: p == "adc1" and g.startswith("an"),
    }
    key = next(k for k in want if func.startswith(k))
    hits = [(p, g) for p, g in cands if want[key](p, g)]
    hits.sort(key=lambda pg: PREF.index(pg[0]) if pg[0] in PREF else 99)
    if not hits:
        raise SystemExit(f"Aucune fonction FSP pour {port} ({func} / {sig})")
    return hits[0]


port_lines, per_lines, used_pers = [], [], set()
for func, sig, port, _ball in rows:
    pl = port.lower()
    if func == "GPIO":
        if sig.startswith(INPUTS):
            port_lines.append((f"{pl}.gpio_mode.gpio_mode_in", f"{pl}.gpio_mode"))
            port_lines.append((f"{pl}.input", pl))
        else:
            port_lines.append((f"{pl}.gpio_mode.gpio_mode_out.low", f"{pl}.gpio_mode"))
            port_lines.append((f"{pl}.output.low", pl))
        continue
    per, g = fsp_alt(func, sig, port)
    used_pers.add(per)
    mode = "gpio_mode_irq" if per.startswith("irq") else "gpio_mode_peripheral"
    port_lines.append((f"{pl}.gpio_mode.{mode}", f"{pl}.gpio_mode"))
    port_lines.append((f"{pl}.{per}.{g}", pl))
    if per.startswith("irq"):                       # active l'interruption externe sur la broche
        port_lines.append((f"{pl}.gpio_irq.gpio_irq_enabled", f"{pl}.gpio_irq"))
    per_lines.append((f"{per}.{g}.{pl}", f"{per}.{g}"))

mode_lines = [(MODES[p], f"{p}.mode") for p in sorted(used_pers) if p in MODES]
missing = sorted(p for p in used_pers if p not in MODES)
if missing:
    raise SystemExit(f"Mode non défini pour : {missing}")

body = "".join(f'      <configSetting altId="{a}" configurationId="{c}"/>\n'
               for a, c in port_lines + mode_lines + per_lines)

conf = open(conf_path, encoding="utf-8").read()
m = re.search(r'(<pincfg active="true" name="[^"]+" symbol="g_bsp_pin_cfg">\n)(.*?)(    </pincfg>)', conf, re.S)
if not m:
    raise SystemExit("Section <pincfg> introuvable dans configuration.xml")
shutil.copyfile(conf_path, conf_path + ".bak")
conf = conf[:m.start(2)] + body + conf[m.end(2):]
open(conf_path, "w", encoding="utf-8", newline="\n").write(conf)
print(f"{len(rows)} lignes -> {len(port_lines)} réglages de ports, {len(mode_lines)} modes, "
      f"{len(per_lines)} liaisons de périphériques ; périphériques : {sorted(used_pers)}")
