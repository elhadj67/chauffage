# UI-8 — Spécification de schéma (8 entrées universelles)

Ce document est prêt à saisir dans KiCad. Les valeurs sont justifiées par `hw/calc/ui8_calc.py` (lancer `python -I hw/calc/ui8_calc.py`). Le pilote correspondant (`src/drivers/ui8_frontend.c`) est écrit et testé sur un modèle de ce circuit (`test/test_ui8.c`). Les références marquées « à confirmer » sont à valider sur datasheet avant commande.

## 1. Fonctions

| Mode (type de voie) | Gamme | Méthode | Précision visée après étalonnage |
|---|---|---|---|
| Pt1000 2 fils | −50 … +150 °C | Source de courant de 250 µA, mesure ratiométrique sur R_REF, gain 2 | ±0,05 K (hors câble) |
| Pt100 2 fils | −50 … +150 °C | Source de courant de 500 µA, gain 16 | ±0,15 K (le câble domine : à compenser) |
| CTN 10 kΩ, contact sec, résistance | 300 Ω … 400 kΩ | Tirage 10 kΩ vers la référence de 2,5 V, retour par R_REF, 2 conversions en rapport | ±0,1 K de 0 à 60 °C (selon la CTN) |
| 0-10 V | 0 … 10 V, impédance d'entrée 13,3 kΩ | Diviseur 10 k / 3,32 k, référence interne | ±10 mV |
| 4-20 mA (2 fils, alimenté par le module) | 0 … 25 mA | Shunt de 100 Ω commuté par MOSFET, ouverture sur surintensité | ±0,02 mA |

**Non couvert** : le Pt100 en 3 ou 4 fils. Il faudrait 3 entrées du convertisseur par voie, contre 12 entrées pour 8 voies ici. Prévoir une variante **UI-4P** (4 voies Pt100 3/4 fils) si un site en a besoin. En génie climatique, la Pt1000 2 fils est la norme.

**Tenue** : chaque borne supporte en permanence un **24 V AC ±15 % ou ±30 V DC branché par erreur**, sans dommage, et revient en service seule. Le shunt 4-20 mA s'ouvre et retente toutes les 10 s.

## 2. Architecture

```
            +24V_AUX (4 bornes, CTP 100 mA chacune) -> alimentation des capteurs 4-20 mA
                                   ADS124S08 (AVDD 5 V, DVDD/IOVDD 3,3 V)
   IN+k ─CTP─┬─TVS─┐                                       ┌──────────────┐
   (k=0..7)  │     AGND_T     R_FORCE 2k2 1 W   TMUX1208   │              │
             ├──────────────────/\/\/──────────[Sk 8:1]────┤ AIN11 (IDAC1)│
             │                                             │              │
             ├──R_SENSE 10k──┬──1k──┬──────────────────────┤ AINk         │
             │               │      ═ 10 nF C0G            │              │
             │               └─[S_DIV]─3k32─ AGND          │              │
             ├──R_PU 10k────[S_PU]────────── REFOUT 2,5 V ─┤ REFOUT       │
             └──R_SH 100R──[Q_SH]─── AGND                  │              │
   IN-k ─────────────── bus COM ──┬────────────────────────┤ AIN8, REFP0  │
   (8 bornes reliées)             R_REF 5k11 0,05 % 5 ppm  │              │
                                  └──(Kelvin)──────────────┤ REFN0        │
                                  AGND ────────────────────┤ AINCOM, AVSS │
                                                           └──────────────┘
   Commutateurs S_PU, S_DIV, Q_SH : 3 bits par voie sur expandeur TCA6424A (I²C)
   Multiplexeur TMUX1208 : A0..A2 + EN depuis le microcontrôleur du module
```

**Principe** : tous les retours (IN−) arrivent sur un bus commun COM, relié en permanence à R_REF. Aucun commutateur ne se trouve en série dans le chemin de mesure d'une sonde résistive : sa résistance à l'état passant fausserait la mesure (environ 2 Ω, soit 0,5 K sur une Pt1000). Une seule source est active à la fois : la source de courant d'une voie, ou le tirage d'une voie.

## 3. Composants par voie (×8)

| Repère | Valeur | Spécification | Rôle |
|---|---|---|---|
| F1k | CTP 50 mA de maintien, 60 V | Ex. Bourns MF-R005 (à confirmer) ou équivalent CMS | Secours contre la surintensité (shunt) |
| D1k | SMBJ33CA | TVS bidirectionnelle 33 V | Surtensions (EN 61000-4-5) ; ne conduit pas à 24 V AC |
| R_FORCE k | 2,2 kΩ 1 W | MELF 0207 ou 2512, tenue impulsionnelle | Limite le courant sous 24 V AC (0,35 W, 17,7 mA crête) ; chute de compliance de 0,55 V |
| D2k | BAT54S | Double Schottky vers AVDD et AGND | Écrêtage de la broche du multiplexeur |
| R_SENSE k | 10 kΩ 0,1 % 25 ppm 0,25 W | 1206 | Mesure et haut du diviseur ; erreur de fuite de 11 mK |
| R_F k / C_F k | 1 kΩ / 10 nF C0G | 0603 | Filtre anti-repliement (τ = 10 µs) |
| D3k | BAT54S | Vers AVDD et AGND | Écrêtage de l'entrée AINk |
| R_DIV k | 3,32 kΩ 0,1 % 25 ppm | 0805 | Bas du diviseur 0-10 V |
| S_DIV k | Interrupteur analogique SPST 5 V | Quad SPST faible fuite (ex. TI TMUX1511 ou ADI ADG1611, à confirmer) | Diviseur en service |
| R_PU k | 10 kΩ 0,1 % 0,25 W | 1206 | Tirage CTN / contact (76 mW sous 24 V AC) |
| S_PU k | Interrupteur analogique SPST 5 V | Idem | Tirage en service |
| R_SH k | 100 Ω 0,1 % 25 ppm, 1 W | 2512, tenue ≥ 1 J (100 ms sous 24 V AC : 0,76 J) **à valider par essai** | Shunt 4-20 mA |
| Q_SH k | MOSFET N logique | Vds ≥ 60 V, Rds(on) ≤ 60 mΩ à Vgs 3,3 V (erreur 0,06 %, étalonnée) | Commutation du shunt, côté bas |

## 4. Composants communs

| Repère | Valeur | Spécification |
|---|---|---|
| U1 | ADS124S08IPBSR | 24 bits, 12 entrées, TQFP-32 |
| R_REF | 5,11 kΩ 0,05 % ≤ 5 ppm/K | Couche mince haute stabilité (ex. Vishay PTN, à confirmer). Câblage Kelvin vers REFP0/REFN0 |
| U2 | TMUX1208 | Multiplexeur 8:1, 5 V, faible fuite |
| U3–U6 | 4 × quad SPST | S_PU et S_DIV (16 interrupteurs) |
| U7 | TCA6424A | Expandeur I²C 24 bits (3 bits × 8 voies) |
| D_AV | SMAJ5.0A | Maintien du rail AVDD contre l'injection par les diodes d'écrêtage (8 voies × 25 mA en pire cas) |
| C_REFOUT | 1 µF | Découplage de REFOUT, qui alimente les tirages |
| R_DIAG | 150 k / 10 k | Diviseur du 24 V capteurs vers AIN10 (diagnostic) ; REFOUT bouclé sur AIN9 |

**Affectation des broches de l'ADS124S08** :

| Broche | Raccordement |
|---|---|
| AIN0…AIN7 | Mesure des voies 1 à 8 (après R_SENSE et filtre) |
| AIN8 | Bus COM (haut de R_REF) |
| AIN9 | REFOUT (diagnostic de la référence) |
| AIN10 | 24 V capteurs / 16 (diagnostic) |
| AIN11 | Sortie de la source de courant IDAC1 vers le multiplexeur |
| AINCOM | AGND |
| REFP0 / REFN0 | Haut / bas de R_REF (Kelvin) |
| START | À la masse (démarrage par commande) |
| CLK | À DGND (horloge interne) |
| RESET, DRDY, CS | Vers le microcontrôleur |

**Réglages du convertisseur par mode** (vérifiés par `test/test_ui8.c` sur le modèle, à confirmer sur la puce) :

| Mode | INPMUX | PGA | REF | IDACMAG / IDACMUX | Conversions |
|---|---|---|---|---|---|
| Pt1000 voie k | AINk − AIN8 | Gain 2 (0x09) | REFP0/REFN0 (0x32) | 250 µA / IDAC1 → AIN11 (0x04 / 0xFB) | 1 |
| Pt100 voie k | AINk − AIN8 | Gain 16 (0x0C) | REFP0/REFN0 | 500 µA / AIN11 | 1 |
| CTN / contact | AINk − AIN8, puis AIN8 − AINCOM | Contourné (0x00) | Interne 2,5 V (0x3A) | Coupé | 2 (rapport) |
| 0-10 V | AINk − AINCOM | Contourné | Interne | Coupé | 1 |
| 4-20 mA | AINk − AINCOM | Contourné | Interne | Coupé | 1 |

Toutes les conversions se font en conversion unique, avec le filtre faible latence à 20 échantillons/s (DATARATE 0x34), qui rejette le 50/60 Hz. Une scrutation complète dure de 0,5 à 1 s.

## 5. Alimentations et microcontrôleur

| Rail | Réalisation | Charge |
|---|---|---|
| 24 V bus | Connecteur de bus rail DIN, CTP 500 mA, TVS SMBJ33A | — |
| 24 V capteurs | Depuis le 24 V bus, 4 bornes avec CTP de 100 mA chacune | 8 boucles 4-20 mA de 25 mA au maximum |
| 5,6 V | Buck LMR36006 (réglable) | — |
| AVDD 5,0 V | LDO faible bruit (Vin ≤ 6 V, ex. famille TPS7A20, à confirmer) + SMAJ5.0A | ADS124S08 (~1 mA), multiplexeurs, interrupteurs |
| 3,3 V | LDO TLV755P | Microcontrôleur, DVDD/IOVDD, expandeur, CAN FD |

**Microcontrôleur** : il faut CAN FD, SPI, I²C, 128 Ko de Flash, et de préférence une mémoire non volatile pour l'étalonnage et les replis. Le **RA4E2** (Renesas) est retenu (décision du 31/10/2026) : un seul écosystème avec la CPU (FSP, émulateur E2 Lite). Le transceiver CAN FD est un TCAN1044A. À prévoir aussi :
- roue codeuse d'adresse (1 à 16) ;
- LED d'état ;
- connecteur de programmation et de débogage (Tag-Connect ou 2×5 au pas de 1,27 mm).

**Isolement** : le 0 V terrain est le 0 V du bus, commun à tous les modules. Il n'y a pas d'isolement galvanique sur l'UI-8. C'est la pratique courante en GTC, avec des capteurs passifs et des transmetteurs alimentés par le module. Un capteur alimenté en externe doit avoir son 0 V relié à une borne 0 V du module.

## 6. Connectique (borniers débrochables, pas de 5,08 mm)

| Bornier | Bornes |
|---|---|
| X1 (voies 1-4) | IN+1, IN−1, IN+2, IN−2, IN+3, IN−3, IN+4, IN−4 |
| X2 (voies 5-8) | IN+5, IN−5, … IN−8 |
| X3 | +24V capteurs ×4, 0V ×3, blindage (vers PE par 10 nF / 1 MΩ) |
| Bus | Connecteur de rail DIN : 24 V, 0 V, CAN_H, CAN_L |

**Câblage** :
- **Sonde résistive** (Pt1000, Pt100, CTN) ou **contact** : entre IN+ et IN−.
- **0-10 V** : signal sur IN+, 0 V du transmetteur sur une borne 0 V (pas sur IN−).
- **4-20 mA 2 fils** : +24 V capteurs → transmetteur → IN+. IN− n'est pas utilisée.

## 7. Règles de routage

1. **Masse analogique en étoile** au pied de l'ADS124S08 (AVSS). Le retour des TVS et des diodes d'écrêtage va directement au 0 V terrain, sans passer par AGND de mesure.
2. **R_REF câblée en Kelvin** : deux pistes de mesure séparées vers REFP0 et REFN0, et une piste de puissance distincte pour le bus COM.
3. **Bus COM** : piste large et courte. Les 8 retours IN− y arrivent en étoile.
4. **Haute impédance** (AINk après le filtre, REFP0) : anneau de garde relié à AGND, pas de piste numérique dessous, vernis.
5. **Buck** à plus de 20 mm du frontal, sur sa propre zone de masse. Plan de masse continu sous l'ADS124S08. Horloge SPI ≤ 2 MHz avec résistances série de 33 Ω.
6. **Distances** : 39 V crête seulement, pas de contrainte d'isolement renforcé sur ce module. Garder ≥ 0,5 mm entre les bornes terrain et la logique 3,3 V.
7. **Points de test** : AINk, COM, REFOUT, AVDD, 3,3 V, 24 V capteurs, SPI, CAN.

## 8. Étalonnage (banc de production)

1. **Pt1000** : chaque voie reçoit successivement 1000,00 Ω et 1500,00 Ω (étalons 0,01 %). L'étalonnage de gain et d'offset absorbe R_REF et le gain de l'ADC.
2. **0-10 V** : sources de précision à 0,5 V et 9,5 V.
3. **4-20 mA** : sources de précision à 4 mA et 20 mA (absorbe R_SH et Rds(on)).
4. **Stockage** : coefficients en mémoire non volatile du module, avec CRC, relus au démarrage (`ui8_cal_t`).
5. **Contrôle** : CTN de référence à 25 °C, contact ouvert et fermé, 24 V sur chaque voie (tenue) puis retour en service.

## 9. Points à confirmer avant commande

- Codes des registres de l'ADS124S08 (datasheet SBAS660), compliance de la source de courant à 5 V, courant d'entrée.
- Références des interrupteurs analogiques, du LDO 5 V, du MOSFET et de la CTP.
- Tenue impulsionnelle du shunt de 100 Ω (essai de branchement erroné, `doc/PLAN_ESSAIS.md` B3).
- Microcontrôleur du module (CAN FD, Flash, prix).
