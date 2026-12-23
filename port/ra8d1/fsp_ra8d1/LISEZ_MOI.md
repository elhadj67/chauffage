# Configuration FSP de la carte CPU — RA8D1 R7FA8D1AHECBD (BGA-224)

Projet RASC / e2 studio, FSP 6.6.0. Ce dossier contient :
- `configuration.xml` : configuration validée par RASC (génération sans erreur), à placer dans un projet RASC créé pour R7FA8D1AHECBD (Flat, FreeRTOS, GCC) ;
- `ra_gen/` : fichiers générés par RASC à partir de cette configuration, pour référence ;
- `apply_fsp_settings.py` puis `apply_fsp_settings_2.py` : scripts qui appliquent horloges, SDRAM et pilotes à un `configuration.xml` dont le brochage a déjà été posé par `hw/calc/ra8d1_pincfg_gen.py`.

## Brochage
Voir `hw/BROCHAGE_RA8D1.md` : 134 broches, débogage en SWD (P210, P211) avec trace SWO (P209). Validé dans l'interface de RASC.

## Horloges (quartz 20 MHz)

| Horloge | Source | Fréquence | Usage |
|---|---|---|---|
| CPUCLK | PLL1P (960 / 2) ÷ 1 | 480 MHz | Cœur Cortex-M85 |
| ICLK / PCLKA / PCLKB / PCLKD | PLL1P ÷ 2 / 4 / 8 / 4 | 240 / 120 / 60 / 120 MHz | Bus, Ethernet, périphériques, ADC |
| BCLK (SDRAM) | PLL1P ÷ 6 | **80 MHz** | SDRAM IS42S16160J (-7 : 143 MHz max). 80 MHz depuis le 23/12/2026 : à 120 MHz, le bilan de temps ne ferme pas avec les valeurs garanties (voir `hw/kicad/README.md`) |
| UCK | PLL1Q (192) ÷ 4 | 48 MHz | USB FS |
| OCTASPICLK | PLL2P (200) ÷ 2 | 100 MHz | Flash octale MX25LM51245G (le mode initial SPI impose ≤ 100 MHz) |
| LCDCLK | PLL2R (200) ÷ 2 | 100 MHz | GLCDC ; pixel ÷ 3 = 33,3 MHz → 800 × 480 à 60 Hz |
| CANFDCLK | PLL2Q (160) ÷ 4 | 40 MHz | CAN FD 500 kbit/s / 2 Mbit/s |
| SCICLK / SPICLK | PLL2Q (160) ÷ 2 | 80 MHz | Liaisons série, SPI |

PLL2 = 20 MHz ÷ 2 × 80 = 800 MHz.

## BSP
- **SDRAM activée** : 16 bits, décalage d'adresse de 9 bits. Délais recalculés le 23/12/2026 pour 80 MHz (cycle de 12,5 ns) d'après l'IS42S16160J-7 :

  | Réglage | Exigé | Cycles | Durée |
  |---|---|---|---|
  | CAS | cycle ≥ 7,5 ns en CAS 2 | 2 | — |
  | tRAS | ≥ 37 ns | 4 | 50 ns |
  | tRCD | ≥ 15 ns | 2 | 25 ns |
  | tRP | ≥ 15 ns | 2 | 25 ns |
  | tWR | ≥ 14 ns | 2 | 25 ns |
  | tREFW (rafraîchissement) | ≥ tRC 60 ns | 6 | 75 ns |
  | Intervalle de rafraîchissement | 8192 lignes en 64 ms | 624 | 7,8 µs |

  Essai à 120 MHz sur le prototype : BCLK ÷ 4, CAS 3, tRAS 6, tRCD 3, tRP 3, tREFW 8, intervalle 937 (anciennes valeurs, `configuration.xml` d'avant le 23/12/2026).
- Pile principale de 4 Ko ; tas de 32 Ko (pour mbedTLS et PSA plus tard).

## Pilotes (contexte HAL)

| Instance | Pilote | Réglages |
|---|---|---|
| `g_uart_console` | r_sci_b_uart, SCI1 | 115 200 bit/s, 8N1, priorité 12 |
| `g_uart_gtb` | r_sci_b_uart, SCI2 | 19 200 bit/s, 8E1, **DE RS-485 matériel** (PA05), priorité 10 — Modbus GTB |
| `g_uart_terrain` | r_sci_b_uart, SCI4 | 19 200 bit/s, 8E1, DE RS-485 (P709), priorité 10 |
| `g_spi_fram` | r_spi_b, SPI1 | 20 MHz, mode 0 — FRAM MB85RS2MTA |
| `g_i2c_ihm` | r_iic_master, IIC1 | 400 kHz — tactile, élément sécurisé, température |
| `g_canfd0` | **r_canfdlite**, canal 0 | 500 kbit/s / 2 Mbit/s, rappel `canfd0_callback` (comme `port/ra8m1/iobus_port_ra8m1.c`) |
| `g_irq_tactile` | r_icu, IRQ0 (P400) | Front descendant, priorité 12 |
| `g_irq_coupure` | r_icu, IRQ1 (P104) | Front descendant, filtre, **priorité 2** (sauvegarde FRAM sur coupure) |
| `g_adc1` | r_adc, unité 1 | AN100 à AN103 : 24 V, 5 V, 3,3 V, température (masque de canaux à régler dans RASC ou à l'exécution) |
| `g_timer_codeur` | r_gpt, GPT0 | Broches GTIOC0A/B ; comptage de phase à configurer (sources de comptage) |
| `g_timer_retroeclairage` | r_gpt, GPT1 | PWM **500 Hz**, 50 %, sortie GTIOC1A (P105), niveau haut à l'arrêt. **Logique inversée** : P105 = 1 éteint le rétroéclairage (Q1 à drain ouvert sur CTRL du AL8860, qui conseille < 500 Hz) ; luminosité = 1 − rapport cyclique |
| `g_rtc` | r_rtc | Horodatage |
| `g_wdt` | r_wdt | Chien de garde interne (le TPS3431 externe reste en plus) |
| `g_display` | r_glcdc | 800 × 480 RGB565, 2 tampons d'image en `.sdram_noinit`, sortie RGB565 16 bits, diviseur 3 |
| `d2_handle0` | r_drw + TES D/AVE 2D | Accélérateur 2D pour LVGL |
| `g_ospi_flash` | r_ospi_b, CS0 (P107) | MX25LM51245G : mode initial SPI 1S-1S-1S, puis OPI DTR 8D-8D-8D ; commandes Macronix 0xEE11 (lecture, 20 cycles d'attente), 0x12ED, 0x06F9, 0x05FA, 0x21DE, 0xDC23, 0x609F, à vérifier sur la fiche |
| `g_ether0` / `g_ether_phy0` / `g_ether_phy_lsi0` | r_ether + r_ether_phy | RMII, PHY Microchip KSZ8091RNB avec pilote natif du FSP (type « KSZ8091RNB »), adresse MDIO 1 (valeur par défaut des rappels internes PHYAD[2:0] = 001, DS00002275C) ; MAC provisoire 02:00:00:EC:00:01 |
| `g_pcdc0` / `g_basic0` | r_usb_pcdc + r_usb_basic | USB Full Speed périphérique, CDC-ACM (console de service) ; descripteurs : `port/ra8d1/usb_descriptor_ra8d1.c` |
| Heap 4 FreeRTOS | module.freertos.heap.4 | Tas FreeRTOS de 64 Ko : allocation dynamique exigée par la pile USB |

Points imposés par RASC lors de la validation :
- le RA8D1 n'a pas le CAN FD « complet » : RASC refuse `r_canfd` et exige **`r_canfdlite`** (même API `R_CANFD_*`). La FIFO de réception 0 est réglée sur 64 octets (trames du bus jusqu'à 64 octets), et la table de filtres `p_canfd0_afl` est fournie par `port/ra8d1/iobus_port_ra8d1.c` ;
- la sortie PWM du GPT exige l'option globale « Pin Output Support » ;
- le type de PHY doit être le même dans `r_ether_phy` et dans le module PHY-LSI ;
- la pile USB exige l'allocation dynamique de FreeRTOS.

## Compilation (vérifiée)

Le firmware complet de l'ECU (src/, cfg/, port/ra8d1) se compile dans le projet RASC avec l'Arm GNU Toolchain (xPack GCC 15.2.1) : **0 erreur, 0 avertissement** avec les options strictes du FSP (`-Wall -Wextra -Wconversion -Wshadow`…). Taille : 83 Ko de code, 260 Ko de RAM interne ; les tampons d'image sont en SDRAM.

Pour compiler le projet RASC (`D:\2-Tools\FSP\R7FA8D1AHECBD`) :
1. Ajouter à la fin de son `CMakeLists.txt` :
   ```cmake
   set(ECU_ROOT "D:/5-SW/ECU_Chauffage")
   include(${ECU_ROOT}/port/ra8d1/ecu.cmake)
   ```
2. Remplacer le contenu de `src/new_thread0_entry.c` par celui de `port/ra8d1/new_thread0_entry_projet.c`.
3. Avec CMake 3.29 (les « presets » de Renesas demandent une version plus récente), configurer puis compiler :
   ```
   set ARM_GCC_TOOLCHAIN_PATH=D:/2-Tools/xpack-arm-none-eabi-gcc-15.2.1-1.1/bin
   cmake -G Ninja -B build/Debug -DCMAKE_TOOLCHAIN_FILE=cmake/gcc.cmake -DCMAKE_BUILD_TYPE=Debug -DRASC_EXE_PATH=D:/Renesas/RA/sc_v2026-07_fsp_v6.6.0/eclipse/rasc.exe
   cmake --build build/Debug
   ```

## À faire

- **Synchronisations de l'écran** : les valeurs actuelles sont celles d'un panneau 800 × 480 courant (H : 1056 au total, synchro 20, palier arrière 26 ; V : 525 au total, synchro 10, palier arrière 13). Elles sont à confirmer sur la fiche Newhaven NHD-7.0-800480AF.
- **Aléa cryptographique** : ajouter le module PSA Crypto (TRNG du RSIP) et remplacer l'aléa provisoire de `iobus_port_random()`.
- **Pile TCP/IP** (FreeRTOS+TCP ou lwIP) au-dessus de `g_ether0`, puis Modbus TCP et BACnet/SC.
- **Adresse MAC** et **identifiants USB** (VID/PID) définitifs.
- **Fin de trame Modbus** : passer de la scrutation à 1 ms à un temporisateur GPT monocoup.
