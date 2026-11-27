# Maquette matérielle — achats, banc et portage

> **Abandonnée le 29/10/2026.** Il n'y a plus d'achat de kit d'évaluation : le développement passe directement aux cartes définitives (CPU, façade, TBTS, puissance). Ce document est conservé pour l'historique.
> - Commande à jour : `doc/COMMANDE_S1.md`.
> - Essais : `doc/PLAN_ESSAIS.md`.
> - Les lots logiciels (A, A2, C, C2, D) et les risques du §5 restent valables, mais ils seront traités sur les prototypes.

Objectif : faire tourner **le firmware réel** (`src/`) sur le microcontrôleur cible et sur un vrai frontal de mesure, **avant** de dessiner les cartes définitives. La maquette doit valider trois choses :
- les choix risqués : chaîne de mesure Pt1000/CTN, bus CAN FD sécurisé, PSA Crypto ;
- les noms d'API du FSP ;
- la charge CPU.

## 1. Liste d'achat

Les prix sont indicatifs, en € HT (Farnell, Mouser, DigiKey, octobre 2026). Ils sont à revérifier avant commande.

| # | Article | Référence | Qté | Prix unit. | Rôle |
|---|---|---|---|---|---|
| 1 | Kit d'évaluation RA8D1 | Renesas **EK-RA8D1** (avec carte d'extension graphique et écran ; référence et contenu à confirmer) | 1 | ~90 | CPU de l'ECU + mise au point de l'IHM LVGL (GLCDC, D/AVE 2D, SDRAM) |
| 1b | Kit d'évaluation RA8M1 | Renesas **EK-RA8M1** (RTK7EKA8M1S00001BE) | 1 | ~60 | Émulateur de module UI-8 / co-processeur. Transceiver CAN FD intégré, débogueur J-Link intégré |
| 2 | Montage de référence de l'ADC (remplace l'ADS124S08EVM) | TI **ADS124S08IPBSR** de rechange sur adaptateur TQFP-32 (pas de 0,8 mm) vers DIP, résistance 1 kΩ 0,1 %, R_REF 5,11 kΩ 0,05 %, découplages ; alimentation 3,3 V et 5 V depuis le kit | 1 | ~15 | Validation du pilote et des registres (étape B1) sur un montage minimal, indépendant de la carte UI-2 |
| 3 | Carte d'adaptation « UI-2 » | Faite maison, 2 voies selon `hw/UI8_SPEC.md` (TMUX1208, 2 SPST, TCA6424A, R_REF, protections) | 1 | ~40 en composants + circuit imprimé prototype | Valide le frontal définitif, protections comprises |
| 4 | Analyseur CAN FD USB | PEAK **PCAN-USB FD** — **déjà disponible** | 1 | — | Espionnage du bus, injection de trames falsifiées ou rejouées |
| 5 | Câble et bouchons CAN | Paire torsadée 120 Ω, 2 terminaisons de 120 Ω, 10 m | 1 | ~20 | Bus réaliste |
| 6 | Sondes | Pt1000 classe A (applique + plongeur), CTN 10 kΩ, transmetteur de pression 4-20 mA 2 fils | 2 de chaque | ~15–60 | Capteurs réels |
| 7 | Décade de résistances | Décade de précision 0,01 % (0,1 Ω à 1 MΩ), ou à défaut un jeu d'étalons 100 Ω, 1 kΩ, 1,5 kΩ, 10 kΩ à 0,01 % | 1 | ~150–400 | Précision, étalonnage |
| 8 | Alimentation de laboratoire | 0–30 V 3 A, avec limitation de courant | 1 | ~100 | 24 V bus, essais de branchement erroné |
| 9 | Transformateur 230/24 V AC | 24 V AC 1 A, avec fusible | 1 | ~25 | Essai de branchement erroné en 24 V AC (PLAN_ESSAIS B3) |
| 10 | Multimètre | 6½ digits (ou un 5½ digits à défaut) | 1 | ~600 | Mesure de référence |
| 11 | Convertisseur USB-RS485 | Isolé (ex. FTDI USB-RS485 ou équivalent) | 1 | ~30 | Modbus RTU vers PC (outil Modbus) |
| 12 | Option | ST **NUCLEO-G0B1RE** | 1 | ~15 | Évaluer l'alternative STM32G0B1 pour le microcontrôleur des modules |

**Budget** : les prix à jour sont dans `doc/COMMANDE_S1.md` et `hw/COMMANDE_S1.csv`, qui priment sur ce tableau. Par exemple, l'EK-RA8D1 est relevé à environ 290 €. Le PCAN-USB FD est déjà disponible, et l'ADS124S08EVM est remplacée par un montage de référence d'environ 15 €.

**Outils logiciels** (gratuits) :
- e2 studio avec le FSP Renesas, dans une version qui gère le RA8M1 et TF-M ;
- PCAN-View ;
- un client Modbus (ex. QModMaster) ;
- Python 3 pour `hw/calc/ui8_calc.py`.

## 2. Montage du banc

```
 PC ── USB (J-Link) ── EK-RA8D1 « CPU + IHM » ── RS485 ── PC (client Modbus)
                           │ CAN FD (connecteur de la carte)
                           ├──────────── PCAN-USB FD ── PC (PCAN-View)
                           │
 PC ── USB (J-Link) ── EK-RA8M1 « module UI-8 »
                           │ SPI + DRDY + I²C (connecteurs Pmod/Arduino)
                           ├── montage de référence ADS124S08 (lot B, étape 1)
                           └── carte UI-2        (lot B, étape 2) ── sondes / décade
 Alimentation 24 V ─── carte UI-2 (24 V capteurs)
```

Les deux kits sont alimentés par l'USB pendant la mise au point. Le bus CAN est terminé à 120 Ω aux deux extrémités.

## 3. Lots de travail

| Lot | Contenu | Fichiers | Critère d'acceptation |
|---|---|---|---|
| **A — CPU** | Projet FSP selon `port/ra8m1/README_FSP.md`. Compilation de `src/app`, `src/com`, `src/hal/iobus`, `cfg/` et `port/ra8m1`. Correction des noms d'API | `port/ra8m1/*.c` | Démarrage sans erreur, `ecu_step_1s` toutes les 1 s ± 1 ms, chien de garde rafraîchi, console Modbus lisible (IR 120–173), charge CPU < 5 % |
| **A2 — Crypto** | Mise en service de TF-M et PSA (`aes_cmac_psa.c`, `-DIOB_CRYPTO_PSA`) | `port/ra8m1/aes_cmac_psa.c` | Vecteurs RFC 4493 identiques à `aes_cmac.c` (ajouter le test sur la cible) |
| **B1 — ADC** | Émulateur de module (n°2) + montage de référence ADS124S08 (n°2) : `ads_init`, relecture de tous les registres, conversion sur la résistance de 1 kΩ du montage. Une panne pointe vers le pilote ou le câblage SPI : le montage ne porte que l'ADC | `src/drivers/ads124s08.c`, `port/module_ek/main_module.c` | Registres relus = écrits ; le code mesuré correspond au rapport R/Rref à ± 0,01 % |
| **B2 — Frontal** | Carte UI-2 : modes Pt1000, CTN, 0-10 V, 4-20 mA ; étalonnage en 2 points | `src/drivers/ui8_frontend.c` | Précision selon `hw/UI8_SPEC.md` §1 (PLAN_ESSAIS C), détection du circuit ouvert et du court-circuit |
| **B3 — Protections** | Branchement erroné 24 V AC / 30 V DC sur chaque borne de l'UI-2 | — | Aucun dommage ; retour en service sans intervention ; mesure de l'énergie dans R_SH |
| **C — Bus** | CPU n°1 + module n°2 reliés par CAN FD. Identification, CONFIG, cycle de 10 ms. Débranchement du module (repli), redémarrage de la CPU | `src/hal/iobus/*`, `src/iomod/iomod.c` | Mêmes comportements que `test/test_iobus.c` : session établie < 1 s, repli < 500 ms, alarme ALC_MODULE_ES |
| **C2 — Attaques** | Avec la PCAN : rejeu de trame, MAC falsifié, usurpation d'adresse, inondation du bus | — | Trames rejetées et comptées ; pas de sortie forcée ; régulation maintenue |
| **D — Système** | Le simulateur `sim/` tourne sur PC, et son modèle de chaufferie alimente les entrées du module par l'analyseur CAN (boucle matérielle) | `sim/` | Régulation stable, identification 1R1C convergente, même résultat que la simulation tout-PC |

## 4. Planning indicatif (1 personne)

| Semaine | Lots |
|---|---|
| S1 | Commandes ; A (projet FSP, compilation, temps, Modbus) |
| S2 | A2 (PSA) ; C (bus) ; câblage du montage de référence de l'ADC ; fabrication de la carte UI-2 |
| S3 | B1 (montage de référence) ; B2, B3 (carte UI-2) |
| S4 | C2 (attaques) ; D (boucle matérielle) ; bilan, puis gel des schémas CPU et UI-8 |

À l'issue du planning, saisir les schémas définitifs dans KiCad (`hw/UI8_SPEC.md`, `doc/HARDWARE.md`) et dérouler `doc/PLAN_ESSAIS.md` sur les prototypes.

## 5. Risques suivis pendant la maquette

| Risque | Vérification | Plan B |
|---|---|---|
| Noms et usage des API FSP différents de ceux écrits | Lot A | Adapter `port/ra8m1/*.c` ; le cœur `src/` ne change pas |
| Compliance ou fuite de la source de courant de l'ADS124S08 hors des valeurs calculées | B1/B2, à comparer à `ui8_calc.py` | Réduire R_FORCE (1,5 kΩ) ou le courant |
| Tenue de R_SH sous 24 V AC | B3 | Shunt de 2 W, ou CTP de 25 mA en série |
| Charge du bus et latence à 16 modules | C, avec trames de charge par la PCAN | Cycle de 20 ms pour les modules lents |
| Temps de démarrage de TF-M | A2 | Clés en mémoire sécurisée, initialisation en tâche de fond |
