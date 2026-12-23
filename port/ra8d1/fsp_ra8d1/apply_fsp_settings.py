"""
apply_fsp_settings.py - Réglages FSP 6.6.0 de la carte CPU (RA8D1 R7FA8D1AHECBD) :
horloges, SDRAM, pilotes (stacks) de l'ECU. Modifie un configuration.xml de RASC /
e2 studio dont le brochage a déjà été appliqué (ra8d1_pincfg_gen.py).

Usage : python apply_fsp_settings.py configuration.xml
        (copie de sauvegarde configuration.xml.avant_reglages.bak)

Horloges (quartz 20 MHz, comme l'EK-RA8D1) :
  PLL1 = 20 / 2 x 96 = 960 MHz ; PLL1P / 2 = 480 MHz -> CPUCLK / 1 = 480 MHz,
  ICLK 240, PCLKA 120, PCLKB 60, PCLKD 120, BCLK 80 (SDRAM, PLL1P / 6 : bilan de temps, voir LISEZ_MOI.md), FCLK 60 MHz.
  PLL1Q / 5 = 192 MHz -> UCK / 4 = 48 MHz (USB FS).
  PLL2 = 20 / 2 x 80 = 800 MHz :
    PLL2P / 4 = 200 MHz -> OCTASPICLK / 1 = 200 MHz (Flash octale)
    PLL2Q / 5 = 160 MHz -> CANFDCLK / 4 = 40 MHz, SCICLK / 2 = 80 MHz, SPICLK / 2 = 80 MHz
    PLL2R / 4 = 200 MHz -> LCDCLK / 2 = 100 MHz -> pixel GLCDC / 3 = 33,3 MHz (800 x 480, 60 Hz)
"""
import re
import shutil
import sys

path = sys.argv[1]
s = open(path, encoding="utf-8").read()
shutil.copyfile(path, path + ".avant_reglages.bak")

# ---------------------------------------------------------------- horloges
CLOCKS = {
    "cpuclk.div": "1", "bclk.div": "6", "pll1q.div": "5", "uck.source": "pll1q", "uck.div": "4",
    "pll2.source": "xtal", "pll2.div": "2", "pll2.mul": "80_00",
    "pll2p.div": "4", "pll2q.div": "5", "pll2r.div": "4",
    "octaspiclk.source": "pll2p", "octaspiclk.div": "1",
    "lcdclk.source": "pll2r", "lcdclk.div": "2",
    "canfdclk.source": "pll2q", "canfdclk.div": "4",
    "sciclk.source": "pll2q", "sciclk.div": "2",
    "spiclk.source": "pll2q", "spiclk.div": "2",
}
for node, val in CLOCKS.items():
    pat = rf'(<node id="board\.clock\.{re.escape(node)}" option=")board\.clock\.{re.escape(node)}\.[a-z0-9_]+(")'
    s, n = re.subn(pat, rf"\g<1>board.clock.{node}.{val}\g<2>", s)
    assert n == 1, node

# ---------------------------------------------------------------- BSP
BSP = {
    "config.bsp.fsp.sdram.enabled": "config.bsp.fsp.sdram.enabled.enabled",   # IS42S16160J-7, 16 bits, à 80 MHz
    **{f"config.bsp.fsp.sdram.{k}": f"config.bsp.fsp.sdram.{k}.{v}"
       for k, v in {"tcl": 2, "tras": 4, "trcd": 2, "trp": 2, "twr": 2, "trefw": 6}.items()},
    "config.bsp.fsp.sdram.trfc": "624",                                        # 7,8 µs à 80 MHz
    "config.bsp.common.main": "0x1000",
    "config.bsp.common.heap": "0x8000",                                        # mbedTLS / PSA plus tard
}
for pid, val in BSP.items():
    s, n = re.subn(rf'(<property id="{re.escape(pid)}" value=")[^"]*(")', rf"\g<1>{val}\g<2>", s)
    assert n == 1, pid

# ---------------------------------------------------------------- pilotes
P = "board.icu.common.irq.priority"


def mod(mid, props):
    lines = [f'    <module id="{mid}">']
    for k, v in props.items():
        lines.append(f'      <property id="{k}" value="{v}"/>')
    lines.append("    </module>")
    return "\n".join(lines)


U = "module.driver.uart"
MODULES = [
    ("module.driver.uart_on_sci_b_uart.0", {f"{U}.name": "g_uart_console", f"{U}.channel": "1", f"{U}.baud": "115200",
     f"{U}.callback": "uart_console_callback", f"{U}.rxi_ipl": P + "12", f"{U}.txi_ipl": P + "12",
     f"{U}.tei_ipl": P + "12", f"{U}.eri_ipl": P + "12"}),
    ("module.driver.uart_on_sci_b_uart.1", {f"{U}.name": "g_uart_gtb", f"{U}.channel": "2", f"{U}.baud": "19200",
     f"{U}.parity": f"{U}.parity.parity_even", f"{U}.rs485.de_enable": f"{U}.rs485.de_enable.enabled",
     f"{U}.callback": "uart_gtb_callback", f"{U}.rxi_ipl": P + "10", f"{U}.txi_ipl": P + "10",
     f"{U}.tei_ipl": P + "10", f"{U}.eri_ipl": P + "10"}),
    ("module.driver.uart_on_sci_b_uart.2", {f"{U}.name": "g_uart_terrain", f"{U}.channel": "4", f"{U}.baud": "19200",
     f"{U}.parity": f"{U}.parity.parity_even", f"{U}.rs485.de_enable": f"{U}.rs485.de_enable.enabled",
     f"{U}.callback": "uart_terrain_callback", f"{U}.rxi_ipl": P + "10", f"{U}.txi_ipl": P + "10",
     f"{U}.tei_ipl": P + "10", f"{U}.eri_ipl": P + "10"}),
    ("module.driver.spi_on_spi_b.0", {"module.driver.spi_b.name": "g_spi_fram", "module.driver.spi_b.channel": "1",
     "module.driver.spi_b.bitrate": "20000000", "module.driver.spi_b.p_callback": "spi_fram_callback",
     "module.driver.spi_b.rxi_ipl": P + "12", "module.driver.spi_b.txi_ipl": P + "12",
     "module.driver.spi_b.tei_ipl": P + "12", "module.driver.spi_b.eri_ipl": P + "12"}),
    ("module.driver.i2c_on_iic_master.0", {"module.driver.i2c_master.name": "g_i2c_ihm",
     "module.driver.i2c_master.channel": "1", "module.driver.i2c_master.rate": "module.driver.i2c_master.rate.rate_fast",
     "module.driver.i2c_master.p_callback": "i2c_ihm_callback", "module.driver.i2c_master.ipl": P + "12"}),
    # Le RA8D1 a un CAN FD « Lite » : pilote r_canfdlite (interface.mcu.canfdlite.driver)
    ("module.driver.canfd_on_canfdlite.0", {"module.driver.canfdlite.name": "g_canfd0",
     "module.driver.canfdlite.channel": "0", "module.driver.canfdlite.p_callback": "canfd0_callback",
     "module.driver.canfdlite.ipl": P + "12",
     # trames du bus d'E/S jusqu'à 64 octets : FIFO de réception 0 en 64 octets
     "module.driver.canfdlite.rxfifo.0.payload": "enum.driver.canfd.fifo.payload.64",
     "module.driver.canfdlite.afl_array": "p_canfd0_afl"}),          # table définie dans iobus_port_ra8d1.c
    ("module.driver.external_irq_on_icu.0", {"module.driver.external_irq.name": "g_irq_tactile",
     "module.driver.external_irq.channel": "0",
     "module.driver.external_irq.trigger": "module.driver.external_irq.trigger.trig_falling",
     "module.driver.external_irq.p_callback": "irq_tactile_callback", "module.driver.external_irq.ipl": P + "12"}),
    ("module.driver.external_irq_on_icu.1", {"module.driver.external_irq.name": "g_irq_coupure",
     "module.driver.external_irq.channel": "1",
     "module.driver.external_irq.trigger": "module.driver.external_irq.trigger.trig_falling",
     "module.driver.external_irq.filter_enable": "module.driver.external_irq.filter_enable.true",
     "module.driver.external_irq.p_callback": "irq_coupure_callback", "module.driver.external_irq.ipl": P + "2"}),
    ("module.driver.adc_on_adc.0", {"module.driver.adc.name": "g_adc1", "module.driver.adc.unit": "1",
     "module.driver.adc.p_callback": "adc1_callback", "module.driver.adc.scan_end_ipl": P + "12"}),
    ("module.driver.timer_on_gpt.0", {"module.driver.timer.name": "g_timer_codeur", "module.driver.timer.channel": "0"}),
    ("module.driver.timer_on_gpt.1", {"module.driver.timer.name": "g_timer_retroeclairage",
     "module.driver.timer.channel": "1", "module.driver.timer.mode": "module.driver.timer.mode.mode_pwm",
     "module.driver.timer.period": "20", "module.driver.timer.unit": "module.driver.timer.unit.unit_frequency_khz",
     "module.driver.timer.duty_cycle": "50",
     "module.driver.timer.gtioca_output_enabled": "module.driver.timer.gtioca_output_enabled.true"}),
    ("module.driver.rtc_on_rtc.0", {"module.driver.rtc.name": "g_rtc"}),
    ("module.driver.watchdog_on_wdt.0", {"module.driver.watchdog.name": "g_wdt"}),
    ("module.driver.display_on_glcdc.0", {"module.driver.display.name": "g_display",
     "module.driver.display.callback": "display_callback",
     "module.driver.display.input0.hsize": "800", "module.driver.display.input0.vsize": "480",
     "module.driver.display.input0.buffer_number": "2", "module.driver.display.input0.section": ".sdram_noinit",
     "module.driver.display.input0.format": "module.driver.display.input0.format.in_format_16bits_rgb565",
     # Synchronisations 800 x 480 (type AT070TN), à confirmer sur la fiche Newhaven NHD-7.0-800480AF
     "module.driver.display.output.htiming.total_cyc": "1056", "module.driver.display.output.htiming.display_cyc": "800",
     "module.driver.display.output.htiming.back_porch": "26", "module.driver.display.output.htiming.sync_width": "20",
     "module.driver.display.output.vtiming.total_cyc": "525", "module.driver.display.output.vtiming.display_cyc": "480",
     "module.driver.display.output.vtiming.back_porch": "13", "module.driver.display.output.vtiming.sync_width": "10",
     "module.driver.display.output.format": "module.driver.display.output.format.out_format_16bits_rgb565",
     "module.driver.display.clock_div_ratio": "module.driver.display.clock_div_ratio.panel_clk_divisor_3"}),
    ("module.driver.drw.0", {"module.driver.drw.handle_name": "d2_handle0"}),
    ("module.driver.tes.dave2d.0", {}),
]
STACKS = """      <stack module="module.driver.uart_on_sci_b_uart.0"/>
      <stack module="module.driver.uart_on_sci_b_uart.1"/>
      <stack module="module.driver.uart_on_sci_b_uart.2"/>
      <stack module="module.driver.spi_on_spi_b.0"/>
      <stack module="module.driver.i2c_on_iic_master.0"/>
      <stack module="module.driver.canfd_on_canfdlite.0"/>
      <stack module="module.driver.external_irq_on_icu.0"/>
      <stack module="module.driver.external_irq_on_icu.1"/>
      <stack module="module.driver.adc_on_adc.0"/>
      <stack module="module.driver.timer_on_gpt.0"/>
      <stack module="module.driver.timer_on_gpt.1"/>
      <stack module="module.driver.rtc_on_rtc.0"/>
      <stack module="module.driver.watchdog_on_wdt.0"/>
      <stack module="module.driver.display_on_glcdc.0"/>
      <stack module="module.driver.drw.0">
        <stack module="module.driver.tes.dave2d.0" requires="module.driver.drw.requires.dave2d_driver"/>
      </stack>
"""
COMPONENTS = [("HAL Drivers", "all", "r_sci_b_uart", "UART on SCI_B", "Renesas", "6.6.0", "Renesas.RA.6.6.0.pack"),
              ("HAL Drivers", "all", "r_spi_b", "SPI on SPI_B", "Renesas", "6.6.0", "Renesas.RA.6.6.0.pack"),
              ("HAL Drivers", "all", "r_iic_master", "I2C Master on IIC", "Renesas", "6.6.0", "Renesas.RA.6.6.0.pack"),
              ("HAL Drivers", "all", "r_canfdlite", "CAN FD Lite", "Renesas", "6.6.0", "Renesas.RA.6.6.0.pack"),
              ("HAL Drivers", "all", "r_icu", "External IRQ", "Renesas", "6.6.0", "Renesas.RA.6.6.0.pack"),
              ("HAL Drivers", "all", "r_adc", "ADC", "Renesas", "6.6.0", "Renesas.RA.6.6.0.pack"),
              ("HAL Drivers", "all", "r_gpt", "General PWM Timer", "Renesas", "6.6.0", "Renesas.RA.6.6.0.pack"),
              ("HAL Drivers", "all", "r_rtc", "Realtime Clock", "Renesas", "6.6.0", "Renesas.RA.6.6.0.pack"),
              ("HAL Drivers", "all", "r_wdt", "Watchdog Timer", "Renesas", "6.6.0", "Renesas.RA.6.6.0.pack"),
              ("HAL Drivers", "all", "r_glcdc", "Graphics LCD Controller", "Renesas", "6.6.0", "Renesas.RA.6.6.0.pack"),
              ("HAL Drivers", "all", "r_drw", "D/AVE 2D Port Interface", "Renesas", "6.6.0", "Renesas.RA.6.6.0.pack"),
              ("TES", "all", "dave2d", "TES D/AVE 2D", "Renesas", "3.8.0+fsp.6.6.0", "TES.Dave2D.3.8.0+fsp.6.6.0.pack")]

block = "\n".join(mod(m, p) for m, p in MODULES) + "\n"
assert "uart_on_sci_b_uart" not in s, "réglages déjà appliqués"
s = s.replace('    <module id="module.middleware.rm_freertos_port.0"/>\n',
              '    <module id="module.middleware.rm_freertos_port.0"/>\n' + block, 1)
s = s.replace('      <stack module="module.middleware.rm_freertos_port.0"/>\n',
              '      <stack module="module.middleware.rm_freertos_port.0"/>\n' + STACKS, 1)
# Option globale du pilote GPT : sortie sur broche (PWM du rétroéclairage)
s = s.replace("  </raModuleConfiguration>",
              '    <config id="config.driver.gpt">\n'
              '      <property id="config.driver.gpt.output_support_enable" value="config.driver.gpt.output_support_enable.enabled"/>\n'
              '    </config>\n  </raModuleConfiguration>', 1)
comp = "".join(
    f'    <component apiversion="" class="{c}" condition="" group="{g}" subgroup="{sg}" variant="" vendor="{v}" version="{ver}">\n'
    f'      <description>{d}</description>\n      <originalPack>{pk}</originalPack>\n    </component>\n'
    for c, g, sg, d, v, ver, pk in COMPONENTS)
s = s.replace("  </raComponentSelection>", comp + "  </raComponentSelection>", 1)
open(path, "w", encoding="utf-8", newline="\n").write(s)
print(f"{len(CLOCKS)} horloges, {len(BSP)} réglages BSP, {len(MODULES)} modules, {len(COMPONENTS)} composants")
