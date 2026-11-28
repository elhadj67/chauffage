# Brochage préliminaire — RA8D1 R7FA8D1AHECBD (BGA-224 sans MIPI)

Généré par `hw/calc/ra8d1_pinmux.py` à partir du tableau des broches de la datasheet R01DS0416, rév. 1.40. **Préliminaire** : à confirmer dans le FSP Configurator (groupes d'E/S, niveaux, compatibilité des fonctions alternatives, routage).

- Ports disponibles : **175**
- Ports attribués : **134**
- Ports encore libres : **41** (réserve : 2ᵉ CAN FD, radio, M-Bus, carte SD…)

## Attribution par fonction

| Fonction | Signal | Port | Bille |
|---|---|---|---|
| SDRAM | A1 (SDRAM A0) | P300 | D5 |
| SDRAM | A10 (A9) | P309 | C6 |
| SDRAM | A11 (A10) | P310 | D6 |
| SDRAM | A12 (A11) | P311 | B6 |
| SDRAM | A13 (A12) | P312 | D7 |
| SDRAM | A14 (BA0) | P905 | A6 |
| SDRAM | A15 (BA1) | P906 | C7 |
| SDRAM | A2 (A1) | P301 | A2 |
| SDRAM | A3 (A2) | P302 | B3 |
| SDRAM | A4 (A3) | P303 | C4 |
| SDRAM | A5 (A4) | P304 | A3 |
| SDRAM | A6 (A5) | P305 | B4 |
| SDRAM | A7 (A6) | P306 | A4 |
| SDRAM | A8 (A7) | P307 | B5 |
| SDRAM | A9 (A8) | P308 | A5 |
| SDRAM | CAS | P909 | A7 |
| SDRAM | CKE | P113 | C3 |
| SDRAM | DQ0 | P601 | K4 |
| SDRAM | DQ1 | P602 | L4 |
| SDRAM | DQ10 | P611 | D1 |
| SDRAM | DQ11 | P612 | F3 |
| SDRAM | DQ12 | P613 | E2 |
| SDRAM | DQ13 | P614 | F4 |
| SDRAM | DQ14 | P615 | E3 |
| SDRAM | DQ15 | PA08 | G3 |
| SDRAM | DQ2 | P603 | M4 |
| SDRAM | DQ3 | P604 | N4 |
| SDRAM | DQ4 | P605 | K5 |
| SDRAM | DQ5 | P606 | M5 |
| SDRAM | DQ6 | P607 | J4 |
| SDRAM | DQ7 | PA00 | H4 |
| SDRAM | DQ8 | P609 | B1 |
| SDRAM | DQ9 | P610 | E4 |
| SDRAM | DQM0 | PA10 | F2 |
| SDRAM | DQM1 | P112 | B2 |
| SDRAM | RAS | P908 | C8 |
| SDRAM | SDCLK | PA09 | E1 |
| SDRAM | SDCS | P115 | D3 |
| SDRAM | WE | P114 | C2 |
| GLCDC (RGB565) | LCD_CLK (groupe _B) | P806 | N11 |
| GLCDC (RGB565) | LCD_DATA0 (groupe _B) | P914 | F6 |
| GLCDC (RGB565) | LCD_DATA1 (groupe _B) | P915 | C5 |
| GLCDC (RGB565) | LCD_DATA10 (groupe _B) | P711 | F10 |
| GLCDC (RGB565) | LCD_DATA11 (groupe _B) | P712 | E12 |
| GLCDC (RGB565) | LCD_DATA12 (groupe _B) | P713 | G11 |
| GLCDC (RGB565) | LCD_DATA13 (groupe _B) | P714 | G10 |
| GLCDC (RGB565) | LCD_DATA14 (groupe _B) | P715 | F11 |
| GLCDC (RGB565) | LCD_DATA15 (groupe _B) | PB07 | J12 |
| GLCDC (RGB565) | LCD_DATA2 (groupe _B) | P910 | E7 |
| GLCDC (RGB565) | LCD_DATA3 (groupe _B) | P911 | E6 |
| GLCDC (RGB565) | LCD_DATA4 (groupe _B) | P912 | F7 |
| GLCDC (RGB565) | LCD_DATA5 (groupe _B) | P913 | E8 |
| GLCDC (RGB565) | LCD_DATA6 (groupe _B) | P904 | D9 |
| GLCDC (RGB565) | LCD_DATA7 (groupe _B) | P903 | C9 |
| GLCDC (RGB565) | LCD_DATA8 (groupe _B) | P902 | D10 |
| GLCDC (RGB565) | LCD_DATA9 (groupe _B) | P207 | C13 |
| GLCDC (RGB565) | LCD_TCON0 (groupe _B) | P805 | M11 |
| GLCDC (RGB565) | LCD_TCON1 (groupe _B) | P807 | N12 |
| GLCDC (RGB565) | LCD_TCON2 (groupe _B) | P513 | P13 |
| Système / USB | EXTAL | P212 | H15 |
| Système / USB | MD (mode de démarrage) | P201 | E9 |
| Système / USB | TCK/SWCLK | P211 | E10 |
| Système / USB | TDO/SWO (trace) | P209 | F9 |
| Système / USB | TMS/SWDIO | P210 | D8 |
| Système / USB | USB_DM | P815 | B14 |
| Système / USB | USB_DP | P814 | A14 |
| Système / USB | XTAL | P213 | H14 |
| OSPI (Flash octale MX25LM51245G) | OM_CS0 | P107 | K1 |
| OSPI (Flash octale MX25LM51245G) | OM_DQS | P801 | N2 |
| OSPI (Flash octale MX25LM51245G) | OM_RESET | P106 | K2 |
| OSPI (Flash octale MX25LM51245G) | OM_SCLK | P808 | R1 |
| OSPI (Flash octale MX25LM51245G) | OM_SIO0 | P100 | N1 |
| OSPI (Flash octale MX25LM51245G) | OM_SIO1 | P803 | N3 |
| OSPI (Flash octale MX25LM51245G) | OM_SIO2 | P103 | L2 |
| OSPI (Flash octale MX25LM51245G) | OM_SIO3 | P101 | M2 |
| OSPI (Flash octale MX25LM51245G) | OM_SIO4 | P102 | M1 |
| OSPI (Flash octale MX25LM51245G) | OM_SIO5 | P800 | M3 |
| OSPI (Flash octale MX25LM51245G) | OM_SIO6 | P802 | P1 |
| OSPI (Flash octale MX25LM51245G) | OM_SIO7 | P804 | P2 |
| Ethernet RMII (PHY KSZ8091RNB) | REF50CK0 | P701 | L12 |
| Ethernet RMII (PHY KSZ8091RNB) | RMII0_CRS_DV | P705 | K10 |
| Ethernet RMII (PHY KSZ8091RNB) | RMII0_RXD0 | P702 | L13 |
| Ethernet RMII (PHY KSZ8091RNB) | RMII0_RXD1 | P703 | L11 |
| Ethernet RMII (PHY KSZ8091RNB) | RMII0_RX_ER | P704 | K12 |
| Ethernet RMII (PHY KSZ8091RNB) | RMII0_TXD0 | P700 | M14 |
| Ethernet RMII (PHY KSZ8091RNB) | RMII0_TXD1 | P406 | M13 |
| Ethernet RMII (PHY KSZ8091RNB) | RMII0_TXD_EN | P405 | N15 |
| Ethernet gestion (MDC/MDIO) | ET0_MDC | P401 | P15 |
| Ethernet gestion (MDC/MDIO) | ET0_MDIO | P402 | M12 |
| USB : détection de VBUS | USB_VBUS | P407 | D12 |
| CAN FD 0 (bus des E/S, interne + extension) | CRX0 | P202 | A11 |
| CAN FD 0 (bus des E/S, interne + extension) | CTX0 | P203 | B11 |
| SCI : RS-485 n°1 (GTB, Modbus) | DE2 | PA05 | H5 |
| SCI : RS-485 n°1 (GTB, Modbus) | RXD2 | PA02 | K6 |
| SCI : RS-485 n°1 (GTB, Modbus) | TXD2 | PA03 | G4 |
| SCI : RS-485 n°2 (terrain) | DE4 | P709 | E15 |
| SCI : RS-485 n°2 (terrain) | RXD4 | P206 | D11 |
| SCI : RS-485 n°2 (terrain) | TXD4 | P205 | B12 |
| SCI : console de service | RXD1 | P706 | K13 |
| SCI : console de service | TXD1 | P707 | K11 |
| SPI (FRAM MB85RS2MTA) | MISO | P410 | D14 |
| SPI (FRAM MB85RS2MTA) | MOSI | P411 | D13 |
| SPI (FRAM MB85RS2MTA) | RSPCK | P412 | C15 |
| SPI (FRAM MB85RS2MTA) | SSL | P413 | A15 |
| I²C (tactile, élément sécurisé, température) | SCL1 | P512 | N13 |
| I²C (tactile, élément sécurisé, température) | SDA1 | P511 | K9 |
| GPT : codeur rotatif (comptage de phase) | GTIOC0A | P415 | C14 |
| GPT : codeur rotatif (comptage de phase) | GTIOC0B | P414 | D15 |
| GPT : rétroéclairage (MLI) | GTIOC1A | P105 | L3 |
| RTC : contact d'ouverture (détection d'intrusion) | RTCIC1 | P403 | N14 |
| IRQ : interruption tactile | IRQ0 | P400 | R15 |
| IRQ : coupure d'alimentation (sauvegarde FRAM) | IRQ1 | P104 | L1 |
| ADC : 24 V, 5 V, 3,3 V, température carte | AN (24 V) | P000 | R13 |
| ADC : 24 V, 5 V, 3,3 V, température carte | AN (3,3 V) | P002 | R12 |
| ADC : 24 V, 5 V, 3,3 V, température carte | AN (5 V) | P001 | P12 |
| ADC : 24 V, 5 V, 3,3 V, température carte | AN (température) | P003 | P11 |
| GPIO | Chien de garde TPS3431 : WDI | P204 | A12 |
| GPIO | Chien de garde TPS3431 : activation (SET1) | P408 | B15 |
| GPIO | Coupure de la trame de vie | P208 | F8 |
| GPIO | Identifiant de carte (entrée) | P200 | B8 |
| GPIO | LED d'état (carte CPU) | P404 | L10 |
| GPIO | PHY Ethernet : réinitialisation | P313 | B10 |
| GPIO | Poussoir du codeur | P008 | R10 |
| GPIO | Tactile : réinitialisation | P315 | C11 |
| GPIO | Terminaison CAN commutable | P314 | A10 |
| GPIO | Touche 1 | P004 | P10 |
| GPIO | Touche 2 | P005 | N10 |
| GPIO | Touche 3 | P006 | R11 |
| GPIO | Touche 4 | P007 | M10 |
| GPIO | Voyant Alarme | P010 | M8 |
| GPIO | Voyant Bus | P011 | M9 |
| GPIO | Voyant Défaut | P014 | P7 |
| GPIO | Voyant Marche | P009 | L9 |
| GPIO | Écran : validation (DISP) | P015 | R7 |

## Ports libres

P409, P500, P501, P502, P503, P504, P505, P506, P507, P508, P509, P510, P514, P515, P600, P708, P710, P809, P810, P811, P812, P813, P900, P901, P907, PA01, PA04, PA06, PA07, PA11, PA12, PA13, PA14, PA15, PB00, PB01, PB02, PB03, PB04, PB05, PB06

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

