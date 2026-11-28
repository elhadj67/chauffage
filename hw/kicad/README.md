# Cartes électroniques — projets KiCad

Décision du 28/11/2026 : schémas et routage sous **KiCad** (installé : **10.0.8**, `D:/2-Tools/kicad/bin/kicad-cli.exe`), directement sur les cartes définitives (sans kit d'évaluation, décision du 29/10/2026). La première carte est la carte CPU.

## Contenu

| Chemin | Rôle |
|---|---|
| `lib/gen_ra8d1_lib.py` | Génère le symbole et l'empreinte du RA8D1 à partir du tableau des broches de la datasheet (R01DS0416 rév. 1.40) |
| `lib/ECU_CPU.kicad_sym` | Symbole `RA8D1_BGA224` : unité 1 = alimentations et système, unités 2 à 13 = groupes de ports P0 à PB. Noms de broches génériques (port + fonction système) |
| `lib/ECU_CPU.pretty/` | Empreinte `BGA-224_13x13mm_P0.8mm` (224 pastilles, A1 absente = repère) |
| `cpu/ecu_cpu.kicad_pro` | Projet de la carte CPU, avec les tables de bibliothèques locales |
| `cpu/gen_sheet_mcu.py` | Génère la racine `ecu_cpu.kicad_sch` et la feuille `mcu.kicad_sch` (ne pas éditer ces deux fichiers à la main tant que la feuille est générée) |

Régénérer la bibliothèque (le texte de la datasheet n'est pas versionné) :
```
cd hw/kicad/lib
python gen_ra8d1_lib.py ../../calc/ra8d1_ds_r140.txt
```
Vérifications faites :
- le symbole a été recoupé avec `hw/BROCHAGE_RA8D1.md` : les 133 affectations correspondent au port et à la bille ;
- KiCad 10.0.8 charge le symbole (13 unités) et l'empreinte (224 pastilles) sans erreur (`kicad-cli sym export svg`, `kicad-cli fp upgrade`).

**À vérifier avant routage** sur le dessin du boîtier PLBG0224GA-A : diamètre de bille et taille des pastilles (0,38 mm NSMD retenue), corps de 13 × 13 mm.

## Carte CPU : découpage du schéma

Carte 6 couches, 200 × 140 mm, au dos du capot-panneau (`hw/COFFRET_SPEC.md` §4.1). Références : `doc/HARDWARE.md` §3, brochage `hw/BROCHAGE_RA8D1.md`, pilotes `port/ra8d1/fsp_ra8d1/LISEZ_MOI.md`.

| Feuille | Contenu |
|---|---|
| 1. Alimentation | Entrée 24 V du faisceau de charnière (protection, filtre), buck 24 V → 5 V (LMR36015), 5 V → 3,3 V (TPS62A01), 3,3 V analogique (TPS7A20), surveillance par l'ADC, détection de coupure (IRQ1), points de test et résistances de 0 Ω par bloc |
| 2. MCU | RA8D1 : alimentations et découplage (VCC, VCC2, VCL, VCC_DCDC/VLO, AVCC0, VREF), quartz 20 MHz et 32,768 kHz, VBATT (CR2032), réinitialisation, MD, TPS3431, LED d'état |
| 3. Mémoires | SDRAM IS42S16160J (16 bits, 120 MHz), Flash octale MX25LM51245G, FRAM MB85RS2MTA |
| 4. Écran | Connecteur de l'écran Newhaven NHD-7.0-800480AF (RGB565, rétroéclairage PWM), tactile FT5426 sur I²C |
| 5. Communications | Ethernet KSZ8091RNB + RJ45, 2 × RS-485 isolées ADM2587E, CAN FD TCAN1044A (bus interne + extension), USB-C de service |
| 6. Façade et service | Connecteur carte-à-carte vers la carte de façade (codeur, touches, LED), connecteur Cortex Debug 10 broches (SWD + SWO), console série, élément sécurisé (option), capteur de température |
| 7. Connecteurs | Faisceau de charnière 16 points, extension CAN FD 4 points |

Aides à la mise en route (pas de carte de référence) : points de test sur chaque rail, résistances de 0 Ω entre les blocs, SWD + SWO, console série, LED d'état.

## Feuille 2 (MCU) : faite le 28/11/2026

Générée par `cpu/gen_sheet_mcu.py` (`python gen_sheet_mcu.py` dans `hw/kicad/cpu`). Contenu :
- RA8D1 complet (13 unités) ; chaque port de `hw/BROCHAGE_RA8D1.md` porte une étiquette globale (SDRAM_*, LCD_*, OSPI_*, RMII0_*, RS485_*, KEY*, LED_*…), reprise par les autres feuilles ; 42 ports libres en non-connecté (à mettre en sortie basse dans le FSP) ;
- alimentation en **mode DCDC** (R01AN7087 §1.2) : 100 nF par bille VCC/VCC2/VCC_USB/VCC_USBHS + 10 µF ; VCC_DCDC 100 nF + 22 µF ; VLO → 2,2 µH (TDK SPM5020T-2R2M-LR, DCR ≤ 100 mΩ) → VCL, 47 µF ; 220 nF par bille VCL ;
- analogique sur +3.3VA : AVCC0 2,2 µF + 100 nF, VREFH et VREFH0 100 nF ;
- USB HS inutilisé : DP/DM/RREF ouverts, VCC_USBHS/AVCC_USBHS sur VCC (R01UH0995 tableau 19.3) ;
- quartz 20 MHz (ABM8, 15 pF) et 32,768 kHz (27 pF), valeurs du kit EK-RA8D1 ;
- VBATT : CR2032 (Keystone 3034) par diode Schottky BAT54WS (pile non rechargeable, R01UH0995 §11.1.3) ;
- RES : 10 kΩ vers VCC, sans condensateur, bouton de reset ; MD : 10 kΩ vers VCC, pont à souder vers 0 V (démarrage SCI/USB), option 0 Ω non montée MD → SWCLK pour l'E2 Lite ;
- J1 Cortex Debug 10 broches 1,27 mm (SWD + SWO + RESET#), LED d'état sur P404, 7 points de test.

ERC (`kicad-cli sch erc`) : **0 erreur** ; 126 avertissements « étiquette isolée », normaux tant que les autres feuilles ne sont pas saisies.

Inductance DCDC : empreinte `ECU_CPU:L_TDK_SPM5020` (pastilles 1,4 × 2,8 mm, entraxe 4,4 mm, espace 3,0 mm). Les bornes viennent du modèle STEP TDK (1,2 × 2,5 mm, corps 5,4 × 5,1 × 2,0 mm), et l'alignement est contrôlé au rendu 3D. Le modèle 3D est à placer dans `lib/ECU_CPU.3dshapes/SPM5020-LR.step` : c'est un fichier TDK, non versionné, à télécharger sur product.tdk.com.

Pastilles de l'inductance **confirmées** par le « Recommended Land Pattern » de la fiche TDK SPM5020-LR (1,4 / 3,0 / 1,4 mm × 2,8 mm).

À vérifier : capacité de charge du quartz 32,768 kHz retenu (27 pF repris du kit).

## Suite

Feuille 1 (Alimentation : 24 V → 5 V → 3,3 V, +3.3VA, TPS3431), puis 3 (Mémoires) et les suivantes.
