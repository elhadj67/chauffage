"""
ra8d1_pinmux_check_fsp.py - Contrôle du brochage (hw/BROCHAGE_RA8D1.md) avec la base
de broches du configurateur Renesas (pack FSP Renesas.RA_mcu_ra8d1, fichier
.mcu/.pinmapping/PinCfgR7FA8D1AxxCBD.xml, boîtier 224BGA).

Usage : python ra8d1_pinmux_check_fsp.py PinCfgR7FA8D1AxxCBD.xml ../BROCHAGE_RA8D1.md

Pour chaque ligne du brochage, vérifie :
  - que la bille indiquée est bien celle du port dans le boîtier 224BGA ;
  - que le port propose la fonction voulue dans le configurateur (alt
    « port.périphérique.signal ») ;
  - qu'aucun port n'est affecté deux fois ;
  - le mode de groupe (« Pin Group Selection ») des périphériques concernés.
"""
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
xml = open(sys.argv[1], encoding="utf-8").read()
md = open(sys.argv[2], encoding="utf-8").read()

# Billes du boîtier 224BGA (pinLayout)
pkg = xml[xml.find('<package id="renesas.224bga"'):]
pkg = pkg[:pkg.find("</pinLayout>")]
ball_of = {ref.upper(): name for name, ref in re.findall(r'<pin name="([A-R]\d{1,2})" ref="(p[0-9a-b]{3})"/>', pkg)}

# Fonctions de chaque port : alt id="pXXX.periph.signal"
funcs = {}
for port, per, sig in re.findall(r'<alt id="(p[0-9a-b]{3})\.([a-z0-9_]+)\.([a-z0-9_]+)"', xml):
    funcs.setdefault(port.upper(), set()).add((per, sig))

# Brochage à contrôler
rows = re.findall(r"^\| ([^|]+?) \| ([^|]+?) \| (P[0-9A-B]{3}) \| ([A-R]\d{1,2}) \|$", md, re.M)


def expected(func, sig):
    """Critère d'acceptation (périphérique, signal) pour une ligne du brochage."""
    s = sig.lower()
    if func == "SDRAM":
        name = s.split(" ")[0]                         # « a1 (sdram a0) » -> a1
        return lambda p, g: p in ("sdram", "bus") and g in (name, name.replace("dq", "dq"))
    if func.startswith("GLCDC"):
        name = s.split(" ")[0]
        return lambda p, g: p == "glcd" and g == name
    if func.startswith("Système"):
        key = {"extal": "extal", "xtal": "xtal", "md (mode de démarrage)": "md", "tck/swclk": "tck",
               "tms/swdio": "tms", "tdo/swo (trace)": "tdo", "usb_dp": "usb_dp", "usb_dm": "usb_dm"}[s]
        return lambda p, g: key in g
    if func.startswith("OSPI"):
        return lambda p, g: p == "ospi" and g.replace("_", "") == s.replace("_", "")
    if func.startswith("Ethernet RMII") or func.startswith("Ethernet gestion"):
        k = s.replace("rmii0_", "").replace("et0_", "")
        return lambda p, g: p in ("ether_rmii", "ether_mii") and (g == s or g.endswith(k))
    if func.startswith("USB"):
        return lambda p, g: p == "usbfs" and "vbus" in g
    if func.startswith("CAN"):
        return lambda p, g: p == "canfd0" and g == s
    if func.startswith("SCI"):
        n = re.search(r"\d+", s).group()
        kind = re.match(r"[a-z]+", s).group()
        return lambda p, g: p == f"sci{n}" and (g.startswith(kind) or (kind == "de" and "de" in g))
    if func.startswith("SPI"):
        kind = {"miso": "miso", "mosi": "mosi", "rspck": "rspck", "ssl": "ssl"}[s]
        return lambda p, g: p.startswith("spi") and g.startswith(kind)
    if func.startswith("I²C"):
        n = re.search(r"\d", s).group()
        return lambda p, g: p == f"iic{n}" and g.startswith(s[:3])
    if func.startswith("GPT"):
        n = re.search(r"gtioc(\d+)", s).group(1)
        return lambda p, g: p == f"gpt{n}" and g == s
    if func.startswith("RTC"):
        return lambda p, g: p == "rtc" and g == s
    if func.startswith("IRQ"):
        n = re.search(r"irq(\d+)", s).group(1)
        return lambda p, g: (p == f"irq{n}" or p == "irq") and re.fullmatch(rf"irq{n}(_ds)?", g) is not None
    if func.startswith("ADC"):
        return lambda p, g: p.startswith("adc") and g.startswith("an")
    if func == "GPIO":
        return None                                     # vérifié à part : le port doit offrir une sortie/entrée
    raise ValueError(func)


errors, seen = [], {}
for func, sig, port, ball in rows:
    if port in seen:
        errors.append(f"{port} affecté deux fois : {seen[port]} et {sig}")
    seen[port] = sig
    if ball_of.get(port) != ball:
        errors.append(f"{port} ({sig}) : bille {ball} dans le brochage, {ball_of.get(port)} dans le FSP")
    f = funcs.get(port, set())
    crit = expected(func, sig)
    if crit is None:
        if not any(p == "output" or g in ("output", "input") or p == "input" for p, g in f) \
                and f"{port.lower()}.output.low" not in xml:
            errors.append(f"{port} ({sig}) : pas de mode GPIO dans le FSP")
        continue
    if not any(crit(p, g) for p, g in f):
        errors.append(f"{port} ({func} / {sig}) : fonction absente ; le FSP propose {sorted(f)}")

# Mode de groupe des périphériques à composant
modes = {}
for comp in ("glcd", "bus", "ospi", "canfd0", "system", "irq1", "irq2"):
    i = xml.find(f'<component id="{comp}"')
    if i < 0:
        continue
    blk = xml[i:xml.find("</component>", i)]
    modes[comp] = re.findall(rf'<alt (?:default="true" )?id="{comp}\.pairing\.([a-z]+)" name="([^"]+)"', blk)

print(f"Lignes contrôlées : {len(rows)}")
print(f"Billes du boîtier 224BGA connues du FSP : {len(ball_of)}")
print("Modes de groupe proposés :", {k: [n for _, n in v] for k, v in modes.items()})
if errors:
    print(f"\n{len(errors)} ÉCART(S) :")
    for e in errors:
        print("  -", e)
else:
    print("\nAucun écart : chaque port propose la fonction attribuée, billes conformes, aucun doublon.")
