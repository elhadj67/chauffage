"""
apply_fsp_settings_2.py - Second lot de pilotes FSP 6.6.0 pour la carte CPU RA8D1,
à appliquer après apply_fsp_settings.py :

  - Flash octale MX25LM51245G (r_ospi_b, CS0 sur P107) : jeu de commandes
    Macronix en OPI DTR (8D-8D-8D) - le second octet est l'inverse du premier ;
  - Ethernet RMII (r_ether + r_ether_phy + PHY-LSI) : PHY Microchip KSZ8091RNB
    (version industrielle KSZ8091RNBIA), pilote natif du FSP, adresse MDIO 0 ;
  - USB Full Speed périphérique, classe CDC (r_usb_basic + r_usb_pcdc) : console
    de service (descripteurs : port/ra8d1/usb_descriptor_ra8d1.c).

Usage : python apply_fsp_settings_2.py configuration.xml
"""
import shutil
import sys

path = sys.argv[1]
s = open(path, encoding="utf-8").read()
assert "uart_on_sci_b_uart" in s, "appliquer d'abord apply_fsp_settings.py"
assert "ospi_on_ospi_b" not in s, "réglages déjà appliqués"
shutil.copyfile(path, path + ".avant_reglages_2.bak")
P = "board.icu.common.irq.priority"
O = "module.driver.ospi_b"


def mod(mid, props):
    lines = [f'    <module id="{mid}">']
    lines += [f'      <property id="{k}" value="{v}"/>' for k, v in props.items()]
    return "\n".join(lines + ["    </module>"])


MODULES = [
    ("module.driver.ospi_on_ospi_b.0", {
        f"{O}.name": "g_ospi_flash", f"{O}.channel": f"{O}.channel.0",
        # MX25LM51245G en OPI DTR (à vérifier sur la fiche Macronix)
        f"{O}.high_speed_read_command": "0xEE11", f"{O}.mem_read_dummy_cycles": "20",
        f"{O}.high_speed_page_program_command": "0x12ED",
        f"{O}.high_speed_write_enable_command": "0x06F9",
        f"{O}.high_speed_status_command": "0x05FA", f"{O}.status_read_dummy_cycles": "4",
        f"{O}.high_speed_sector_erase_command": "0x21DE",
        f"{O}.high_speed_block_erase_command": "0xDC23",
        f"{O}.high_speed_chip_erase_command": "0x609F"}),
    ("module.driver.ether_on_ether.0", {
        "module.driver.ether.name": "g_ether0", "module.driver.ether.channel": "0",
        "module.driver.ether.mac_address": "02:00:00:EC:00:01",       # provisoire : MAC unique par carte en production
        "module.driver.ether.num_tx_descriptors": "4", "module.driver.ether.num_rx_descriptors": "4"}),
    ("module.driver.ether_phy_on_ether_phy.0", {
        "module.driver.ether_phy.name": "g_ether_phy0", "module.driver.ether_phy.channel": "0",
        "module.driver.ether_phy.phy_lsi_address": "0",
        "module.driver.ether_phy.phy_lsi_type": "module.driver.ether_phy.phy_lsi_type.ksz8091rnb",   # = PHY-LSI
        "module.driver.ether_phy.mii_type": "module.driver.ether_phy.mii_type.rmii"}),
    ("module.driver.ether_phy_lsi_on_ether_phy.0", {
        "module.driver.ether_phy_lsi.name": "g_ether_phy_lsi0", "module.driver.ether_phy_lsi.phy_lsi_address": "0",
        "module.driver.ether_phy_lsi.phy_lsi_type": "module.driver.ether_phy_lsi.phy_lsi_type.ksz8091rnb"}),
    ("module.driver.pcdc_on_usb.0", {"module.driver.pcdc.name": "g_pcdc0"}),
    ("module.driver.basic_on_usb.0", {
        "module.driver.basic.name": "g_basic0",
        "module.driver.usb_basic.usb_mode": "module.driver.usb_basic.usb_mode.peri",
        "module.driver.usb_basic.usb_speed": "module.driver.usb_basic.usb_speed.fs",
        "module.driver.usb_basic.usb_modulenumber": "module.driver.usb_basic.usb_modulenumber.0",
        "module.driver.usb_basic.ipl": P + "12", "module.driver.usb_basic.ipl_r": P + "12"}),
]
STACKS = """      <stack module="module.driver.ospi_on_ospi_b.0"/>
      <stack module="module.driver.ether_on_ether.0">
        <stack module="module.driver.ether_phy_on_ether_phy.0" requires="module.driver.ether.requires.ether_phy">
          <stack module="module.driver.ether_phy_lsi_on_ether_phy.0" requires="module.driver.ether_phy.requires.phy_lsi0"/>
        </stack>
      </stack>
      <stack module="module.driver.pcdc_on_usb.0">
        <stack module="module.driver.basic_on_usb.0" requires="module.driver.basic_on_usb.requires.basic"/>
      </stack>
"""
COMPONENTS = [("r_ospi_b", "Octa Serial Peripheral Interface"), ("r_ether", "Ethernet"),
              ("r_ether_phy", "Ethernet PHY"), ("r_usb_basic", "USB Basic"), ("r_usb_pcdc", "USB Peripheral CDC")]

# Le mode initial (SPI 1S-1S-1S) de l'OSPI impose OCTACLK <= 100 MHz :
# PLL2P 200 MHz / 2 = 100 MHz (100 Mo/s en 8D-8D-8D, suffisant pour les images du firmware).
old = '<node id="board.clock.octaspiclk.div" option="board.clock.octaspiclk.div.1"/>'
assert old in s, "horloge OSPI : réglage attendu introuvable"
s = s.replace(old, '<node id="board.clock.octaspiclk.div" option="board.clock.octaspiclk.div.2"/>', 1)

# La pile USB exige l'allocation dynamique de FreeRTOS (tas « Heap 4 », 64 Ko).
old = ('<property id="config.awsfreertos.thread.configsupport_dynamic_allocation" '
       'value="config.awsfreertos.thread.configsupport_dynamic_allocation.disabled"/>')
assert old in s, "FreeRTOS : réglage d'allocation attendu introuvable"
s = s.replace(old, old.replace(".disabled", ".enabled") +
              '\n      <property id="config.awsfreertos.thread.configtotal_heap_size" value="0x10000"/>', 1)
MODULES.append(("module.freertos.heap.4.0", {}))
STACKS += '      <stack module="module.freertos.heap.4.0"/>\n'

# Pilote du PHY KSZ8091RNB (réglage commun du module r_ether_phy)
old = '    </config>\n  </raModuleConfiguration>'
assert old in s, "fin des réglages communs introuvable"
s = s.replace(old, '    </config>\n    <config id="config.driver.ether_phy">\n'
              '      <property id="config.driver.ether_phy.target_ksz8091rnb" '
              'value="config.driver.ether_phy.target_ksz8091rnb.enabled"/>\n'
              '    </config>\n  </raModuleConfiguration>', 1)

anchor_mod = '    <module id="module.driver.tes.dave2d.0"/>\n'
if anchor_mod not in s:
    anchor_mod = '    <module id="module.driver.tes.dave2d.0">\n    </module>\n'
assert anchor_mod in s, "ancre des modules introuvable"
s = s.replace(anchor_mod, anchor_mod + "\n".join(mod(m, p) for m, p in MODULES) + "\n", 1)
anchor_stack = '        <stack module="module.driver.tes.dave2d.0" requires="module.driver.drw.requires.dave2d_driver"/>\n      </stack>\n'
assert anchor_stack in s, "ancre des stacks introuvable"
s = s.replace(anchor_stack, anchor_stack + STACKS, 1)
comp = "".join(
    f'    <component apiversion="" class="HAL Drivers" condition="" group="all" subgroup="{sg}" variant="" vendor="Renesas" version="6.6.0">\n'
    f'      <description>{d}</description>\n      <originalPack>Renesas.RA.6.6.0.pack</originalPack>\n    </component>\n'
    for sg, d in COMPONENTS)
comp += ('    <component apiversion="" class="Heaps" condition="" group="FreeRTOS" subgroup="heap_4" variant="" vendor="AWS" version="11.1.0+fsp.6.6.0">\n'
         '      <description>FreeRTOS Heap 4</description>\n'
         '      <originalPack>Amazon.FreeRTOS-Kernel.11.1.0+fsp.6.6.0.pack</originalPack>\n    </component>\n')
s = s.replace("  </raComponentSelection>", comp + "  </raComponentSelection>", 1)
open(path, "w", encoding="utf-8", newline="\n").write(s)
print(f"{len(MODULES)} modules, {len(COMPONENTS)} composants")
