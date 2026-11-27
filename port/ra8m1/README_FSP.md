# Portage RA8M1 — configuration FSP

Ces fichiers servent à la **maquette sur EK-RA8M1**, puis à la carte CPU définitive. Ils ne sont **pas compilés dans ce dépôt**. Il faut les compiler dans un projet e2 studio généré par le FSP (Flexible Software Package) de Renesas.

Les noms d'API cités sont ceux des pilotes FSP `r_canfd`, `r_sci_uart`, `r_gpt`, `r_rtc`, `r_wdt`, `r_spi`, `r_iic_master` et de l'API PSA Crypto. Ils sont à vérifier avec la version de FSP installée.

## Projet CPU (EK-RA8M1 n°1, puis carte CPU)

| Bloc FSP | Instance | Réglages |
|---|---|---|
| FreeRTOS | — | Tas de 64 Ko, tick 1 ms |
| CAN FD (`r_canfd`) | `g_canfd0` | 500 kbit/s nominal, 2 Mbit/s données, BRS, tampon d'émission 0, FIFO de réception avec interruption → `canfd0_callback`. L'EK-RA8M1 a un transceiver CAN FD intégré |
| UART (`r_sci_uart`) | `g_uart0` | 19 200 bit/s 8E1, rappel `uart0_callback`, DE/RE sur une broche GPIO |
| GPT (`r_gpt`) | `g_timer_t35` | Monocoup de 2 ms (t3,5 à 19 200 bit/s), rappel `timer_t35_callback` |
| RTC (`r_rtc`) | `g_rtc0` | Quartz 32,768 kHz |
| WDT (`r_wdt`) | `g_wdt0` | ~4 s, réinitialisation |
| TF-M + MbedTLS / PSA | — | Fournit `psa_generate_random`, `psa_mac_compute` (CMAC) ; compiler avec `-DIOB_CRYPTO_PSA` |
| Ethernet (phase 2) | — | FreeRTOS+TCP, puis Modbus TCP/TLS, BACnet/SC |
| MCUboot (phase 2) | — | Images signées A/B dans la Flash octale (DOTF) |

**Sources** à ajouter au projet :
- `src/app/*.c`, `src/com/modbus.c`, `cfg/*.c` ;
- `src/hal/iobus/*.c` sauf `aes_cmac.c` ;
- `port/ra8m1/*.c`.

## Projet émulateur de module (EK-RA8M1 n°2)

| Bloc FSP | Instance | Réglages |
|---|---|---|
| CAN FD | `g_canfd0` | Identiques à la CPU |
| SPI (`r_spi`) | `g_spi0` | Mode 1, 2 MHz, CS géré par GPIO, rappel `spi0_callback` |
| I²C (`r_iic_master`) | `g_i2c0` | 400 kHz, expandeur TCA6424A (adresse 0x22) |
| GPIO | — | DRDY de l'ADS124S08 (entrée), CS, A0..A2/EN du TMUX1208 |

**Sources** à ajouter au projet :
- `src/iomod/iomod.c` ;
- `src/hal/iobus/iobus_proto.c` ;
- `src/drivers/*.c` ;
- `port/module_ek/main_module.c` ;
- `port/ra8m1/aes_cmac_psa.c`.

**Appairage de la maquette** :
1. Sur PC, calculer la clé d'appareil de l'adresse 1 avec `iob_derive_device_key()`, à partir de la clé de démonstration de `io_hal_iobus.c`.
2. Recopier cette clé dans `s_dev_key`.

Ce réglage manuel est réservé à la maquette. En production, la clé est injectée par le banc de test (voir `doc/PLAN_ESSAIS.md`, P3).
