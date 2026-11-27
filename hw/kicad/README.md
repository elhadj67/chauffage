# Cartes électroniques — projets KiCad

Décision du 28/11/2026 : schémas et routage sous **KiCad** (installé : **10.0.8**, `D:/2-Tools/kicad/bin/kicad-cli.exe`), directement sur les cartes définitives (sans kit d'évaluation, décision du 29/10/2026). La première carte est la carte CPU.

## Contenu

| Chemin | Rôle |
|---|---|
| `lib/gen_ra8d1_lib.py` | Génère le symbole et l'empreinte du RA8D1 à partir du tableau des broches de la datasheet (R01DS0416 rév. 1.40) |
| `lib/ECU_CPU.kicad_sym` | Symbole `RA8D1_BGA224` : unité 1 = alimentations et système, unités 2 à 13 = groupes de ports P0 à PB. Noms de broches génériques (port + fonction système) |
| `lib/ECU_CPU.pretty/` | Empreinte `BGA-224_13x13mm_P0.8mm` (224 pastilles, A1 absente = repère) |
| `cpu/ecu_cpu.kicad_pro` | Projet de la carte CPU, avec les tables de bibliothèques locales |

Régénérer la bibliothèque (le texte de la datasheet n'est pas versionné) :
```
cd hw/kicad/lib
python gen_ra8d1_lib.py ../../calc/ra8d1_ds_r140.txt
```
Vérifications faites :
- le symbole a été recoupé avec `hw/BROCHAGE_RA8D1.md` : les 132 affectations correspondent au port et à la bille ;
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

## Suite

1. Ouvrir `cpu/ecu_cpu.kicad_pro`, contrôler le symbole et l'empreinte du RA8D1.
2. Saisir les feuilles dans l'ordre ci-dessus ; ERC avec `kicad-cli sch erc`.
