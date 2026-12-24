# Cartes électroniques — projets KiCad

Décision du 28/11/2026 : schémas et routage sous **KiCad** (installé : **10.0.8**, `D:/2-Tools/kicad/bin/kicad-cli.exe`), directement sur les cartes définitives (sans kit d'évaluation, décision du 29/10/2026). La première carte est la carte CPU.

## Contenu

| Chemin | Rôle |
|---|---|
| `lib/gen_ra8d1_lib.py` | Génère le symbole et l'empreinte du RA8D1 à partir du tableau des broches de la datasheet (R01DS0416 rév. 1.40) |
| `lib/ECU_CPU.kicad_sym` | Symbole `RA8D1_BGA224` : unité 1 = alimentations et système, unités 2 à 13 = groupes de ports P0 à PB. Noms de broches génériques (port + fonction système) |
| `lib/ECU_CPU.pretty/` | Empreinte `BGA-224_13x13mm_P0.8mm` (224 pastilles, A1 absente = repère) |
| `cpu/ecu_cpu.kicad_pro` | Projet de la carte CPU, avec les tables de bibliothèques locales |
| `cpu/gen_schema_cpu.py` (+ `cpu/sheet_alim.py`) | Génère la racine `ecu_cpu.kicad_sch` et les feuilles `alim.kicad_sch` et `mcu.kicad_sch` (ne pas éditer ces fichiers à la main tant qu'ils sont générés) |
| `cpu/ecu_cpu_schema.pdf` | Export PDF du schéma, régénéré à chaque feuille |

Régénérer la bibliothèque (le texte de la datasheet n'est pas versionné) :
```
cd hw/kicad/lib
python gen_ra8d1_lib.py ../../calc/ra8d1_ds_r140.txt
```
Vérifications faites :
- le symbole a été recoupé avec `hw/BROCHAGE_RA8D1.md` : les 134 affectations correspondent au port et à la bille ;
- KiCad 10.0.8 charge le symbole (13 unités) et l'empreinte (224 pastilles) sans erreur (`kicad-cli sym export svg`, `kicad-cli fp upgrade`).

**À vérifier avant routage** sur le dessin du boîtier PLBG0224GA-A : diamètre de bille et taille des pastilles (0,38 mm NSMD retenue), corps de 13 × 13 mm.

## Carte CPU : découpage du schéma

Carte 6 couches, 200 × 140 mm, au dos du capot-panneau (`hw/COFFRET_SPEC.md` §4.1). Références : `doc/HARDWARE.md` §3, brochage `hw/BROCHAGE_RA8D1.md`, pilotes `port/ra8d1/fsp_ra8d1/LISEZ_MOI.md`.

| Feuille | Contenu |
|---|---|
| 1. Alimentation | Entrée 24 V du faisceau de charnière (protection, filtre), buck 24 V → 5 V (LMR36510), 5 V → 3,3 V (TPS62A02), 3,3 V analogique (TPS7A2033), surveillance par l'ADC, détection de coupure (IRQ1), points de test et résistances de 0 Ω par bloc |
| 2. MCU | RA8D1 : alimentations et découplage (VCC, VCC2, VCL, VCC_DCDC/VLO, AVCC0, VREF), quartz 20 MHz et 32,768 kHz, VBATT (CR2032), réinitialisation, MD, TPS3431, LED d'état |
| 3. Mémoires | SDRAM IS42S16160J (16 bits, 80 MHz), Flash octale MX25LM51245G, FRAM MB85RS2MTA |
| 4. Écran | Connecteur de l'écran Newhaven NHD-7.0-800480AF (RGB565, rétroéclairage PWM), tactile FT5426 sur I²C |
| 5. Communications | Ethernet KSZ8091RNB + RJ45, 2 × RS-485 isolées ADM2587E, CAN FD TCAN1044A (bus interne + extension), USB-C de service |
| 6. Façade et service | Connecteur carte-à-carte vers la carte de façade (codeur, touches, LED), connecteur Cortex Debug 10 broches (SWD + SWO), console série, élément sécurisé (option), capteur de température |
| 7. Connecteurs | Faisceau de charnière 16 points, extension CAN FD 4 points |

Aides à la mise en route (pas de carte de référence) : points de test sur chaque rail, résistances de 0 Ω entre les blocs, SWD + SWO, console série, LED d'état.

## Feuille 2 (MCU) : faite le 28/11/2026

Générée par `cpu/gen_schema_cpu.py` (`python gen_schema_cpu.py` dans `hw/kicad/cpu`). Contenu :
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

## Feuille 1 (Alimentation) : faite le 28/11/2026

Valeurs tirées des datasheets TI (copies locales dans `hw/calc/ti/`, non versionnées) :
- **entrée** +24V_IN : fusible réarmable 0,75 A (1812), TVS bidirectionnelle SMBJ33CA, diode SS26 anti-inversion, réservoir 100 µF / 50 V ;
- **U2 LMR36510** 24 V → 5 V, 1 A (SNVSBD7B fig. 8-1, tabl. 8-3) : CIN 2 × 2,2 µF / 100 V + 220 nF, CBOOT 100 nF, CVCC 1 µF, L 22 µH, COUT 2 × 22 µF, RFBT 100 kΩ / RFBB 24,9 kΩ (5,02 V) ;
- **U3 TPS62A02** 5 V → 3,3 V, 2 A (SLUSEG9E §8.2) : CIN 4,7 µF, L 1 µH (XAL4020), COUT 2 × 22 µF, 100 kΩ / 22,1 kΩ (3,31 V) ; démarre sur PG_5V ;
- **U4 TPS7A2033** → +3.3VA (1 µF en entrée et en sortie) ;
- **U5 TPS3808G01** : PWR_FAIL# quand +24V_P < 17,9 V (432 kΩ / 10 kΩ, seuil 0,405 V) ;
- **ADC** : 24 V / 11, 5 V / 2, 3,3 V / 2, filtrés à 100 nF ; capteur **MCP9700A** sur ADC_TEMP ;
- **U7 TPS3431** (SNVSB66A) : CWD ouvert, SET1 = 1 → 1,6 s (1,36 s mini), reset de 200 ms ; WDO sur RESET# ; **SET1 piloté par P408** avec rappel vers 0 V : désarmé au démarrage et en débogage ;
- **mise en route** : 0 Ω entre 5V_U2 et +5V (1206) et entre 3V3_U3 et +3V3 (2512), points de test sur chaque rail.

Corrections faites au passage :
- firmware : `hal_watchdog_kick()` produit maintenant une impulsion complète sur WDI. Une simple bascule ne donnait qu'un front descendant toutes les 2 s, ce qui aurait déclenché le TPS3431 en boucle ;
- brochage : P408 = SET1 du TPS3431 (134 broches).

À vérifier : Isat de l'inductance 22 µH (Bourns SRN6045TA-220M, ≥ 1,5 A) ; tenue en tension du réservoir et de la TVS selon la tension maximale du faisceau.

ERC : **0 erreur**.

## Feuille 3 (Mémoires) : faite le 28/11/2026

Générée par `cpu/sheet_mem.py`. Brochages vérifiés sur les datasheets (copies locales dans `hw/calc/datasheets/`, non versionnées) :
- **U8 SDRAM IS42S16160J-7TLI** (TSOP-II 54) : symbole KiCad `MT48LC16M16A2TG` recoupé broche par broche (54/54) avec le tableau ISSI. Bus dédié, sans les commutateurs 74CBTLV3245 du kit. 33 Ω en série sur A0-A12 et BA0-BA1 (4 réseaux 4 × 0402), au plus près du RA8D1 ; découplage 7 × 100 nF + 10 µF. Ports identiques à ceux du kit EK-RA8D1 (page 16) ;
- **U9 Flash MX25LM51245GMI00** en **SOP-16 300 mil** au lieu du BGA-24 (soudures visibles, pas de radiographie) ; symbole d'après Macronix PM2357 §3. 33 Ω en série sur SCLK et SIO0-7, rappels de 10 kΩ sur CS#, RESET# et DQS (comme le kit, page 14) ; 2 × 100 nF + 1 µF ;
- **U10 FRAM MB85RS2MTA** (SOIC-8) : CS#, WP# et HOLD# rappelés à +3V3, 100 nF.

Tous les signaux mémoire du RA8D1 sont reliés. ERC : **0 erreur** ; il reste 66 étiquettes isolées, qui appartiennent aux feuilles à venir.

À vérifier au routage : longueurs appariées sur le bus SDRAM (horloge 120 MHz) et sur l'OSPI (100 MHz DTR), à simuler si possible.

## Feuille 4 (Écran) : faite le 28/11/2026

Générée par `cpu/sheet_lcd.py`, d'après la fiche Newhaven NHD-7.0-800480AF-ASXP-CTP et le manuel du RA8D1 :
- **J2** TFT, FFC 40 broches au pas de 0,5 mm : Hirose **FH12-40S-0.5SH(55)**, contact côté carte, **au dos de la carte** (voir « Connecteurs de l'écran au dos ») :
  - RGB565 selon le tableau 56.5 du manuel (RGB little endian) : LCD_DATA15-11 → R7-R3, LCD_DATA10-5 → G7-G2, LCD_DATA4-0 → B7-B3 ; bits de poids faible à 0 V ;
  - mode SYNC-DE : VSYNC = TCON0, HSYNC = TCON1, DE = TCON2 (configuration FSP) ;
  - 33 Ω en série sur DCLK ; DISP rappelé à 0 V (veille pendant le reset) ; BIST_EN à 0 V ;
- **rétroéclairage** : U11 **AL8860** (buck à courant constant) alimenté par +24V_P, RS 0,56 Ω → 179 mA (180 mA typ. / 225 mA max selon Newhaven), 68 µH, SS16. Gradation par Q1 2N7002 à drain ouvert sur CTRL. **La chaîne de LED est flottante : LED-K ne doit pas être reliée à 0 V**, à vérifier à l'ohmmètre sur l'écran reçu ;
- **J3** tactile FT5426, FFC 6 broches au pas de 1,0 mm : TE **84953-6**, contacts dessus, **au dos de la carte** ; rappels I²C de 4,7 kΩ (les seuls du bus), INT# et RST# rappelés à +3V3.

Modifications FSP et firmware : MLI du rétroéclairage (GPT1) à 500 Hz au lieu de 20 kHz, niveau haut à l'arrêt, logique inversée (`LISEZ_MOI.md`). RASC régénéré, compilation sans avertissement.

À valider : Isat de l'inductance 68 µH ; front d'échantillonnage DCLK (Newhaven : front descendant ; FSP : `sync_edge` descendant), au premier affichage.

ERC : **0 erreur** ; 40 étiquettes isolées pour les feuilles à venir.

## Feuille 5 (Communications) : faite le 28/11/2026

Générée par `cpu/sheet_com.py` :
- **U12 KSZ8091RNBIA** (Microchip DS00002275C) : symbole créé d'après le tableau 2-3, VQFN-32 avec pastille de 3,1 mm.
  - RMII par CONFIG0 = 1 ; cristal 25 MHz (CL 16 pF, ±50 ppm) : le PHY fournit le 50 MHz sur REF_CLK vers REF50CK0 ;
  - adresse MDIO 1 (rappels internes ; FSP passé de 0 à 1) ; REXT 6,49 kΩ, MDIO 1 kΩ ; RST# rappelé à 0, relâché par le firmware 20 ms après le démarrage (tSR ≥ 10 ms) ;
  - 33 Ω série sur les 9 signaux RMII (comme le kit) ; VDDA par ferrite, 22 µF + 100 nF ; VDD_1.2 2,2 µF + 100 nF ;
- **J5 Würth 7499010211A** : points milieux CTD et CRD **séparés**, 100 nF chacun (émetteurs en mode tension, §11) ; masse châssis par 1 nF / 2 kV (0 Ω en option) ;
- **U13, U14 ADM2587E** (ADI rév. H) : alimentés en 3,3 V, semi-duplex (DE = RE#, rappel à 0 = réception), ferrites VISOOUT → VISOIN et GND2 → masse isolée, découplage du tableau 10, terminaison 120 Ω et polarisation 680 Ω par ponts à souder, TVS SMAJ12CA. Masses isolées GND_ISO1 et GND_ISO2 vers les connecteurs ;
- **U15 TCAN1044AVDRQ1** (TI SLLSFJ3D) : VCC 5 V, VIO 3,3 V, STB à 0 V, terminaison scindée 2 × 60,4 Ω + 4,7 nF par pont fermé d'origine, NUP2105L. CAN_TERM_EN (P314) réservé sur un point de test ;
- **J6 USB-C** (GCT USB4105) : CC 5,1 kΩ, 33 Ω série, USBLC6-2SC6, VBUS 15 kΩ / 50 kΩ + 1 µF vers P407 (tolérante 5 V).

ERC : **0 erreur** ; 17 étiquettes isolées pour les feuilles Façade et service, et Connecteurs.

## Feuille 6 (Façade et service) : faite le 28/11/2026

Générée par `cpu/sheet_svc.py` :
- **J7** vers la carte de façade, 2 × 10 au pas de 1,27 mm : 4 touches, codeur (A, B, poussoir), 4 voyants. Rappels de 10 kΩ et filtres 1 kΩ / 10 nF sur les 7 entrées, au plus près de J7. Voyants : MOSFET sur la carte de façade, niveau 1 = allumé (ports AVCC0 limités à 2 mA, voir `cpu/REVUE_SCHEMA_CPU.md`) ;
- **J8** console série SCI1, 3 points (0 V, RXD, TXD), 100 Ω en série ;
- **BOARD_ID** (P200) : rappel 10 kΩ vers 0 V pour la révision A, emplacement vers +3V3 non monté ;
- **U16 ATECC608B** (élément sécurisé I²C) : option non montée.

Modification de la feuille 5 : **STB du TCAN1044AV relié à HEARTBEAT_CUT (P208)**, avec un rappel de 10 kΩ vers +3V3. Pendant un reset (sortie en haute impédance), ou si le firmware met P208 à 1, l'émetteur passe en veille (pilote coupé, TI tableau 8-4) : la trame de vie s'arrête et les modules passent en repli. Le FSP met P208 à 0 au démarrage : mode normal.

Couple carte-à-carte (14/12/2026) : J7 = Harwin **M50-3101045**, J1 de la façade = Harwin **M50-3601042**, 6,18 mm entre cartes (entretoises de 6 mm + rondelle de 0,5 mm). À valider : courant de sortie des GPIO du RA8D1 pour les voyants (≤ 4 mA en commande normale, à vérifier au chapitre des caractéristiques électriques).

ERC : **0 erreur** ; il ne reste que +24V_IN et TAMPER, qui arrivent par le faisceau (feuille 7).

## Feuille 7 (Connecteurs) : faite le 28/11/2026

Générée par `cpu/sheet_conn.py` :
- **J9 faisceau de charnière**, Molex Micro-Fit 3.0 2 × 8 (43045-1612, 5 A par contact, verrouillage ; numérotation 1-8 / 9-16) :

  | Broche | Signal | Broche | Signal |
  |---|---|---|---|
  | 1, 2 | +24V_IN | 9 | 0 V (retour du contact d'ouverture) |
  | 3, 4 | 0 V | 10, 11, 12 | RS-485 n°1 : A, B, masse isolée 1 |
  | 5, 6 | CAN_H, CAN_L | 13 | libre (écart entre les deux domaines isolés) |
  | 7 | RESET_EXT# (sortie, 1 kΩ série) | 14, 15, 16 | RS-485 n°2 : A, B, masse isolée 2 |
  | 8 | contact d'ouverture du capot | | |

- **TAMPER** (P403 = RTCIC1, détection d'intrusion du RTC) : rappel de 1 MΩ vers **VBATT** (étiquette rendue globale) pour détecter une ouverture même sur pile, 10 kΩ série, 100 nF et TVS ;
- le bornier d'extension CAN FD est sur les cartes du fond (COFFRET_SPEC §6) ; Ethernet passe par un câble séparé (J5).

## Bilan du schéma de la carte CPU

- 7 feuilles, **285 composants (tous avec une empreinte), 329 nets** ;
- **ERC KiCad 10 : 0 erreur, 0 avertissement**, aucune étiquette isolée ;
- nomenclature exportée par KiCad : `cpu/ecu_cpu_bom.csv` (regroupée par valeur, empreinte et statut monté / non monté, avec MPN) ; PDF : `cpu/ecu_cpu_schema.pdf` ;
- **références fabricant de tous les R et C (24/12/2026)** : table `MPN_PASSIFS` de `cpu/gen_schema_cpu.py` (valeur + empreinte → MPN), appliquée à chaque résistance et condensateur, non montés compris ; le générateur s'arrête si une paire n'y figure pas. Yageo RC (1 %, cavaliers 5 %), Vishay CRCW pour les cavaliers de mise en route (R4 1206 3,5 A, R7 2512 7 A), Murata GRM (X7R, C0G pour les quartz, X5R pour 4,7 µF 16 V 0603 et 10 µF), KEMET C1808X102KGRACTU (1 nF 2 kV), Panasonic EEE-FK1H101P (100 µF 50 V) et ERJ-6BQFR56V (0,56 Ω, 0,33 W). Deux valeurs changées faute de pièce courante : **C4 220 nF 100 V 0603 → 100 nF 100 V** (GRM188R72A104KA35D, découplage HF de l'entrée de U2, à côté de C2 et C3 de 2,2 µF) et **R76 50 k → 49,9 k** (rappel de USB_VBUS, série E96). LED D4, bouton SW1 et barrette J8 complétés (Würth 150060GS75000, C&K PTS645SM43SMTR92 LFS, Würth 61300311121).

Corrections faites pendant la saisie (firmware, FSP, brochage) : P200 en entrée seule, WDI du TPS3431 en impulsion et SET1 piloté (P408), LED d'état (P404), MLI du rétroéclairage à 500 Hz, adresse MDIO 1, reset du PHY relâché au démarrage.

## Circuit imprimé de la carte CPU : premier jet du 28/11/2026

Généré par `cpu/gen_pcb_cpu.py`, à lancer avec le Python de KiCad (`D:/2-Tools/kicad/bin/python.exe gen_pcb_cpu.py`) après l'export de la netlist (`kicad-cli sch export netlist --format kicadxml -o ecu_cpu.xml ecu_cpu.kicad_sch`) :
- contour de 200 × 140 mm, 4 trous M3 à la masse, **6 couches** : F.Cu signaux, In1 plan de masse, In2 et In3 signaux, In4 plan +3V3, B.Cu masse et signaux ;
- **règles** (`ecu_cpu.kicad_pro`) : piste et isolement de 0,1 mm, via de 0,4 mm percée à 0,2 mm, garde trou 0,15 mm. Classe Power : piste 0,4 mm, isolement 0,15 mm (imposé par l'éclatement du BGA) ;
- 285 empreintes et 329 nets repris de la netlist, **liés au schéma** (identifiants de feuille et de symbole) : « Mettre à jour le PCB depuis le schéma » fonctionne ;
- **placement par zones** : RA8D1 au centre, SDRAM à droite, Flash et FRAM dessous, Ethernet et RJ45 en haut à droite, USB-C à droite, RS-485, CAN et faisceau en bas à droite, alimentation en bas à gauche, connecteurs de l'écran en haut au dos de la carte (depuis le 15/12/2026), façade à gauche. Chaque composant passif est rapproché du circuit auquel il est le plus lié ;
- **éclatement du BGA** : 180 « dog-bones » (piste de 0,12 mm vers une via décalée de 0,4 × 0,4 mm vers l'extérieur) pour toutes les billes connectées.

**Routage : fait (premier jet automatique, 29/11/2026).**
1. Freerouting 2.6.0 (Java 25 ; Java 21 est trop ancien) : `java -jar freerouting-2.6.0.jar -de ecu_cpu.dsn -do ecu_cpu.ses -mp 20`, importé par « Fichier > Importer > Session Specctra ». Résultat : 757 liaisons sur 758, 984 vias, 14,6 m de pistes, aucune violation.
2. Corrections : vias de puissance ramenés à 0,4/0,2 mm (anneau 0,1 mm) ; plans In1 (GND), In4 (+3V3) et B.Cu (GND) à 0,1 mm d'isolement et de largeur mini pour passer entre les vias du BGA.
3. Fin à la main (routeur par grille) : SDRAM_A0 ; deux îlots +3V3 sous le BGA (bille H13 reliée au plan, FRAM_CS# retirée de In4 et rerouté sur les couches de signaux).
4. Règle propre à la carte (`ecu_cpu.kicad_dru`) : isolement de 0,1 mm dans l'empreinte du RA8D1 (0,15 mm pour la classe Power ailleurs), sinon aucun canal entre les vias au pas de 0,8 mm.

**Égalisation des longueurs (29/11/2026)**, script [cpu/tune_lengths.py](cpu/tune_lengths.py) (`report` pour mesurer, `tune` pour insérer les serpentins ; longueur = trajet broche à broche du RA8D1 à la mémoire, résistance série comprise, dérivations exclues ; bras à 0,5 mm, 0,35 mm sur quelques lignes coincées ; `tune_excl.json` : zone interdite près de C55 où un serpentin isolait le plan +3V3) :

| Groupe | Avant | Après | Cible |
|---|---|---|---|
| OSPI SIO0-7 + DQS | 35,8 à 64,0 mm (écart 28,2) | 63,6 à 64,0 mm (écart **0,4**) | ±1,27 mm autour de DQS (guide RA8 R01AN7087) : **tenue** |
| SDRAM octet 0 (DQ0-7, DQM0) | écart 25,6 mm | écart **6,0 mm** (23/12/2026) | 10 mm : **tenue** ; 69,7 à 75,6 mm, toutes plus longues que SDCLK |
| SDRAM octet 1 (DQ8-15, DQM1) | écart 32,5 mm | écart **5,3 mm** (15/12/2026) | 10 mm : **tenue** (DQM1 de 53,3 à 67,9 mm, détour sur F.Cu) |
| SDRAM adresses, commandes, SDCLK | écart 40,1 mm | écart 31,4 mm | 25,4 mm : A5, A7, A9, A11 (58,7 à 60,0) trop courts face à A1 (90,1) |

**Reprise du 15/12/2026** : mode `couche` de `tune_lengths.py`. Quand il n'y a plus de place à côté du tracé, un morceau droit passe sur F.Cu ou B.Cu par deux vias, avec des serpentins plus amples. Seule DQM1 a trouvé la place des deux vias, entre le RA8D1 et la SDRAM. Les autres lignes courtes (DQ2, DQ5, A5, A7, A9, A11, WE) courent sous des bus empilés sur In2, In3 et In4 : aucun via n'y tient. A1 (90,1 mm) ne peut pas être raccourcie : sa bille est en haut à gauche du RA8D1 et sa broche en bas de la SDRAM.

**Bilan de temps à 120 MHz** (RA8D1 tableau 2.37, condition 2 ; IS42S16160J-7) :
- écriture : tAD2 0,8 à 6,8 ns. Maintien = 0,8 − tAH 0,8 = **0 ns**, plus (vol du signal − vol de SDCLK). Établissement = 8,33 − 6,8 − tAS 1,5 = **0,03 ns**, moins la même différence. Une ligne plus courte que SDCLK (70,2 mm) perd en maintien ; une ligne plus longue de plus d'environ 5 mm perd en établissement ;
- lecture : 8,33 − tAC 5,4 − tRDS2 2,9 = **0,03 ns** pour l'aller-retour SDCLK + DQ, qui coûte à lui seul environ 0,9 ns (environ 130 mm à 7 ps/mm) ;
- aucun routage ne ferme ce bilan à 120 MHz avec les valeurs garanties. Le kit EK-RA8D1 tourne pourtant à 120 MHz : les valeurs réelles ont de la marge, mais rien n'est garanti. **Décision du 23/12/2026 : SDRAM à 80 MHz** (BCLK = PLL1P ÷ 6, CAS 2, `port/ra8d1/fsp_ra8d1/LISEZ_MOI.md`) : environ 3,3 ns de marge en lecture et 4,2 ns en établissement. Le maintien reste à 0 ns plus la différence de vol, à toute fréquence : SDCLK devrait être plus courte que les lignes. Débit de pointe 160 Mo/s, pour 46 Mo/s lus par l'écran.

**SDCLK raccourcie (23/12/2026)** : de 70,2 à **64,0 mm**, reroutée par `routeur_zone.py` (In1 interdite, In4 permise avec un coût plus élevé). Elle sort à gauche du RA8D1 sur F.Cu, passe sur B.Cu au-dessus du boîtier, puis sur F.Cu à y = 57 jusqu'à la SDRAM. Elle ne traverse plus le plan de masse In1. Plus court n'est pas possible : environ 53 mm au mieux en contournant le BGA, et la bande directe (y = 62 à 66) est prise par le bus d'adresses et les réseaux de résistances.
- plus longues que SDCLK, donc maintien tenu : A0 à A4, A6, A8, A10, A12, BA0, BA1, RAS, CAS, SDCS, CKE, WE (64,7), DQ10 et l'octet 1 (66,0 à 71,4) ;
- encore plus courtes : A5, A7, A9, A11 (58,7 à 60,0 mm, au plus 5,3 mm soit environ 0,04 ns). Écart faible devant les marges réelles, mais hors valeurs garanties ;
- remplir les plans en Python **avec `ecu_cpu.kicad_dru` à côté de la carte, sous le même nom** : sinon 6 liaisons GND et +3V3 sous le BGA se coupent.

**Octet 0 de la SDRAM refait (23/12/2026)** : les 9 lignes (DQ0-7, DQM0) étaient serrées sur In2 au pas de 0,22 mm, et DQ0, DQ1, DQ3, DQ4 couraient en serpentins dans le plan +3V3 (In4). Il n'y avait pas la place d'un via ni d'un serpentin. Tout le tronçon entre les vias de sortie du RA8D1 et les vias près de la SDRAM a été retiré, puis routé de nouveau par `routeur_zone.py` (In1 et In4 interdites, B.Cu au coût le plus bas), et allongé par `tune_lengths.py tune` (S_ARM = 0,35 mm pour DQ1). Résultat : 571 mm sur B.Cu, 61 mm sur In2 et In3, 31 vias. Le plan +3V3 n'est plus coupé par ces lignes. Le cuivre de masse de B.Cu est découpé sous la SDRAM : la masse de référence reste In1. Au centre du RA8D1, un groupe de vias GND ne tenait que par ce cuivre de B.Cu : une piste GND de 1 mm sur F.Cu, entre deux billes GND, le relie maintenant ;

**Flash OSPI : bilan de temps (24/12/2026)**, à 100 MHz en double débit avec DQS (RA8D1 tableau 2.45 ; MX25LM51245G, DTR ≤ 100 MHz) :
- écriture (RA8D1 → Flash) : les données changent entre tHO = 1,1 ns et tOV = T/4 + 0,9 = 3,4 ns après chaque front ; la Flash les lit au front suivant, 5 ns plus tard, et demande tDVCH = tCHDX = 1 ns. Marges : établissement 0,6 ns − s, maintien 0,1 ns + s, où s est l'avance de l'horloge sur les données. Des données un peu plus longues que l'horloge aident donc : l'optimum est vers s = 0,25 ns ;
- lecture (Flash → RA8D1) : capture par DQS, l'horloge ne compte pas. tDQSQ 0,8 ns face à un établissement de −0,9 ns : marge 0,1 ns ; tQH = 5 − 0,5 − 1,0 = 3,5 ns face à un maintien de 3,2 ns : marge 0,3 ns. Seul l'appariement données / DQS compte : 0,4 mm, tenu ;
- le guide Renesas (R01AN7087) demande DQS de la longueur de l'horloge, moins de 50,8 mm en tout, et une horloge écartée de 3 largeurs. Avec DQS = horloge, s = 0 et le maintien en écriture tombe à 0,1 ns : la règle n'est pas meilleure ici. Les 63,6 mm des données restent sous la longueur critique pour des fronts d'environ 1 ns (environ 70 mm), avec 33 Ω en série ;
- **horloge reroutée** : elle courait sur 26 mm dans le plan de masse In1, qu'elle coupait sous la zone RA8D1-Flash. Elle passe maintenant sur F.Cu, au-dessus d'In1 (40,5 mm et 2 vias, 43,9 mm de broche à broche). s = 19,7 mm, soit environ 0,14 ns : marges en écriture de 0,46 ns (établissement) et 0,24 ns (maintien). Elle ne longe FRAM_CS# que sur 2,9 mm (écart mini 0,17 mm). Un isolement de 3 largeurs sur tout le trajet ne passe pas : il faut sortir entre les billes du RA8D1 et entre les résistances 0402 près de la Flash.

Restes au 24/12/2026 : groupe adresses et commandes à 31,4 mm d'écart (A1 90,1 mm face à A11 58,7 mm), couvert à 80 MHz par la marge d'établissement (environ 0,24 ns sur 4,2 ns) ; A5, A7, A9, A11 encore un peu plus courtes que SDCLK (0,04 ns au plus). Les rallonger demanderait de refaire le bus d'adresses.

DRC (`kicad-cli pcb drc --schematic-parity`) : **0 erreur, 0 liaison manquante, 0 écart avec le schéma** (parité corrigée par `../fix_parity.py` le 11/12/2026). J7 déplacé vers la façade le 11/12/2026 : les 11 signaux de la façade ont été reroutés par Freerouting, le reste de la carte étant verrouillé, longueurs égalisées comprises. Pour remplir de nouveau les plans en Python, il faut `ecu_cpu.kicad_dru` à côté de la carte ; sans lui, le plan +3V3 se coupe sous le BGA. Le 15/12/2026, les avertissements sont passés de 223 à 1 : repères de sérigraphie replacés par `../silk_refs.py`, bouts de piste et vias inutiles supprimés. Le dernier (bout de piste +3V3 de 0,97 mm à x 55,8, y 5,3 sur F.Cu) a été supprimé le 24/12/2026 : **DRC à 0**.

**Connecteurs de l'écran au dos (15/12/2026)**, script [cpu/ecran_dos.py](cpu/ecran_dos.py). Les deux nappes du Newhaven sortent par le bas de l'écran et se replient derrière lui. Avec J2 et J3 sur la face avant, côté opposé à l'écran, elles n'atteignaient pas leurs connecteurs. Après le pliage, les contacts de la nappe image regardent la carte et ceux de la nappe tactile lui tournent le dos : d'où deux modèles différents.

| | Position (mm) | Modèle | Mou de la nappe (CAO) |
|---|---|---|---|
| J2, image | B.Cu, x 146,85, y 52,7 | Hirose FH12-40S-0.5SH(55), contact dessous | 3,0 mm |
| J3, tactile | B.Cu, x 94,75, y 58,4 | TE 84953-6, contacts dessus | 2,7 mm |

- **Rétroéclairage regroupé près de J2** : U11, L4, D5, Q1, R36, R37, C66 à C69, TP13. BL_SW passe de 87 à 5 mm, BL_A de 83 à 7 mm.
- R35 et les passifs du tactile (C70, R39 à R42) déplacés aussi.
- **Routage** : routeur par grille [routeur_zone.py](routeur_zone.py) et `routeur_zone.cpp` (`g++ -O2 -std=c++17`), réglages dans `cpu/ecran_dos.json`. L'éclatement du BGA est conservé. Données LCD : 62 à 84 mm. Longueurs SDRAM et OSPI inchangées, sauf SDCLK (70,48 → 70,24 mm).
- **À vérifier sur pièces** : brochage et côté contact des deux nappes sur l'écran reçu, profondeur d'insertion et hauteur des deux connecteurs.

À reprendre à la main dans tous les cas : paires RMII, paires différentielles Ethernet (100 Ω) et USB (90 Ω), condensateurs de découplage du RA8D1 sous le BGA, côté B. La prise RJ45 et le faisceau J9 débordent du bord : position à figer avec la mécanique du coffret V7.

**Fichiers de fabrication (24/12/2026)**, script [cpu/fab_cpu.py](cpu/fab_cpu.py) (`python fab_cpu.py` dans `hw/kicad/cpu`), sortie dans [cpu/fab/](cpu/fab/) :

- `gerbers/` et `ecu_cpu_gerbers.zip` : Gerber X2 des 6 couches cuivre, vernis, crème et sérigraphie des deux faces, contour ; perçages Excellon en mm (PTH et NPTH séparés) avec leur plan PDF ; netlist IPC-D-356 pour le test électrique ; fichier de travail `.gbrjob` ;
- `ecu_cpu_pos.csv` : positions (mm, deux faces, non montés exclus) ;
- `ecu_cpu_bom_assemblage.csv` : 88 lignes, 257 composants à poser, sans les non montés, les points de test ni les ponts à souder. Le script vérifie que positions et nomenclature citent les mêmes repères et que chaque composant monté a un MPN ;
- `montage_dessus.pdf`, `montage_dessous.pdf` : plans de montage (couches Fab, non montés barrés ; dessous en miroir).

Ajouts sur la carte avant l'export : **trois mires FID1 à FID3** (Fiducial 1 mm, vernis 2 mm) sur F.Cu à (4 ; 11), (196,5 ; 130,5) et (190,5 ; 3,5), disposées en triangle non symétrique pour la pose du BGA ; empreintes « carte seule », hors nomenclature. Le script ne remplit pas les zones : remplir et passer le DRC avant de le lancer.

À préciser au fabricant : 6 couches, 1,6 mm, FR-4, finition ENIG (BGA au pas de 0,8 mm), piste et isolement de 0,1 mm, vias de 0,4 mm percés à 0,2 mm (918 trous), vernis entre les billes du BGA. L'empilement n'est pas défini dans la carte : choisir celui du fabricant et vérifier les impédances (Ethernet 100 Ω, USB 90 Ω différentiels) avant de commander.

## Suite

1. Relecture du schéma (revue de conception) : points « à vérifier » de chaque feuille ci-dessus ;
2. Placement et routage sous KiCad (carte 6 couches 200 × 140 mm) : BGA d'abord, puis SDRAM, OSPI, RMII ;
3. Schémas des cartes TBTS, puissance et façade. L'entrée `BOARD_ID` (P200) attend sa résistance de codage, prévue sur la feuille Façade et service.


## Autres cartes : schémas du 28/11/2026

Générés par `gen_schema_board.py <carte>` (pilote commun, réutilise les fonctions du générateur de la CPU). Bloc co-processeur commun : `copro_ra4e2.py` (RA4E2 R7FA4E2B93CFM en LQFP-64, symbole généré du tableau 1.15 de R01DS0438 par `hw/calc/ra4e2_pins.py` ; quartz 20 MHz, SWD, TPS3431, TCAN1044AV, LED).

| Carte | Dossier | Composants | Nets | ERC |
|---|---|---|---|---|
| Façade | `facade/` | 24 | 22 | 0 erreur |
| Puissance 230 V | `puissance/` | 172 | 154 | 0 erreur |
| Entrées TBTS | `tbts/` | 461 | 399 | 0 erreur |

Chaque dossier contient le schéma, son PDF et sa nomenclature (`*_bom.csv`).

- **Façade** : J1 vers J7 de la CPU ; 4 touches ; codeur PEC11R à poussoir ; 4 voyants commandés par 2N7002 (niveau 1 = allumé, rappel 100k : éteint au reset).
- **Puissance** : secteur L/N/PE, fusible T 2 A, varistance S10K275, X2, self de mode commun, **IRM-60-24** ; liaison J2 (24 V protégé 2 A + CAN) vers la TBTS ; co-processeur n°2 ; **12 relais G2RL-1-E** commandés par 2 × TPL7407L (rappel à 0 sur chaque entrée), **forçage câblé Auto / 0 / 1** (inverseur ON-OFF-ON entre la bobine et le pilote, ou la masse), relecture de l'état réel de chaque bobine (100k / 12k) vers le co-processeur, borniers 5,08 mm, RC d'antiparasitage en option.
- **TBTS** : alimentation 24 V → 5,65 V (LMR36510) → AVDD/+5V (TPS7A2050) et +3V3 (TLV75533), 4 sorties +24 V capteurs à 100 mA ; co-processeur n°1 ; **2 frontaux UI-8** conformes à `hw/UI8_SPEC.md` (ADS124S08, TMUX1208, 4 × TMUX1511, TCA6424A, R_REF 5,11 kΩ en Kelvin, protections par voie) ; **16 entrées TOR** par 8 × ISO1212 (R_THR 1 kΩ type 3, R_SENSE 562 Ω, C_IN 10 nF, SUB non connectées) ; **4 sorties 0-10 V** (DAC80504 → OPA2197 gain 2 sous 24 V, 47 Ω + CTP + TVS, relecture par l'ADC du co-processeur) ; borniers 3,5 mm (UI, 24 V capteurs, DI, AO, 2 × RS-485, extension CAN, contact de capot) et J2 vers le faisceau de la CPU.

Symboles créés d'après les datasheets : ADS124S08 (TI SBAS660C), TCA6424A (SCPS193D), TMUX1511 (SCDS390B), TPIC6B595 (non utilisé finalement), RA4E2.

### Circuit imprimé de la carte TBTS (10/12/2026)

Généré par `tbts/gen_pcb_tbts.py` (Python de KiCad, après l'export de `tbts.xml`) :
- 185 × 215 mm, 4 trous M3, **4 couches** : F.Cu signaux, In1 plan GND, In2 plan +3V3, B.Cu signaux et masse ;
- **règles** (`tbts.kicad_pro`) : piste 0,2 mm, isolement 0,15 mm, via 0,6/0,3 mm ; classe Power (+24V*, +5V, +5V6, +3V3, GND) : piste 0,4 mm, isolement 0,2 mm ; mini acceptés : piste 0,1 mm (sorties de broches de Freerouting), perçage 0,2 mm (vias thermiques de U29) ;
- **placement** : 6 embases à 2 étages au bord bas, RA4E2 en haut au centre, alimentation à gauche, frontaux UI-8 au milieu, ISO1212 près de leurs borniers ;
- **routage** : Freerouting 2.6.0 en deux passes, puis via du pad thermique de U16 déplacé (court-circuit avec SHG7_B sur In1). Les 3 dernières liaisons (SPU2_B U16.7 → U18.1, SPU7_B U16.22 → U20.10, MUXB_A1 U1.43 → U15.16), bloquées par les broches voisines au pas fin, sont reprises le 13/12/2026 par un reroutage local : pistes arrachées autour de U16 et du côté droit de U1 (avec les nets voisins SHG1_B, SHG6_B, MUXB_A2), reste de la carte verrouillé, Freerouting, puis MUXB_A2 dans une fenêtre réduite. Ensuite, via de masse remise dans le pad thermique de U16, et liaison +3V3 R14 → C23 par `../route_finish.py`. **Routage complet** : 1395 vias, 25,0 m de pistes.
- Parité schéma/PCB : `../fix_parity.py tbts.kicad_pcb tbts.xml` (bibliothèque des empreintes, champs, chemins des symboles multi-unités, trous de fixation « carte seule ») : **0 écart**.

DRC : **0 erreur, 0 liaison manquante, 0 écart avec le schéma**. Aucun avertissement. Sérigraphie du 13/12/2026 : `marquage_tbts.py` (nom de chaque borne, tiré de son net), puis `../silk_refs.py tbts.kicad_pcb --keep "X.*"`.

Nettoyage des pistes en l'air laissées par les reroutages : 43 pistes et 2 vias au départ. Pour chaque objet signalé, je l'ai retiré, puis j'ai vérifié par la connectivité de KiCad qu'aucune liaison n'était coupée ; si une liaison était coupée, l'objet était remis. Une piste qui passe par une jonction en T puis continue dans le vide est raccourcie jusqu'à cette jonction. Deux pièges :
- le point indiqué par le DRC est souvent la jonction, pas le bout libre ;
- plusieurs pistes peuvent partir d'un même point : il faut identifier la piste par sa couche et sa longueur.

**Borniers à 2 étages (13/12/2026)** : les 13 borniers simples sur deux rangées, qui ne pouvaient pas se brancher, sont remplacés par **6 embases Phoenix MCDN 1,5/ 8-G1-3,5 P26THR (réf. 1953774)**, 2 × 8 bornes au pas de 3,5 mm, avec des fiches à ressort FMC 1,5/ 8-ST-3,5. Empreinte `ECU_CPU:PhoenixContact_MCDN_1,5_8-G1-3.5_2x08_P3.50mm_Horizontal`, d'après le plan de perçage de la série (trous de 1,3 mm) ; à contrôler sur une pièce réelle avant fabrication. Bornes 1 à 8 : étage du bas ; 9 à 16 : étage du haut (numérotation du projet).

| Embase | Étage du bas (B) | Étage du haut (H) |
|---|---|---|
| X1 | UI1 à UI4 (IN+, COM) | 4 × 24 V capteurs, 4 × 0 V |
| X2 | UI5 à UI8 | AO1 à AO4, chacune avec son 0 V |
| X3 | UI9 à UI12 | capot, 0 V, 2 libres, RS-485 n°1 (A, B, 0 V, blindage) |
| X4 | UI13 à UI16 | RS-485 n°2 (A, B, 0 V, blindage), 4 libres |
| X5 | DI1 à DI8 | CAN (24 V, 0 V, H, L, blindage), 1 libre, 2 × 24 V DI |
| X6 | DI9 à DI16 | 8 libres |

Fiches comprises, l'ensemble dépasse le bord de la carte d'environ 16 mm, pour une hauteur de 16 mm. Zone des borniers (y > 189,5) reroutée par Freerouting, le reste de la carte étant verrouillé : **1403 vias, 25,2 m de pistes**.

### Circuit imprimé de la carte de puissance (10/12/2026)

Généré par `puissance/gen_pcb_puissance.py` (Python de KiCad, après l'export de `puissance.xml`) :
- 145 × 215 mm, **2 couches** (cuivre de 70 µm prévu), trou PE H1 relié à la terre, 2 trous M3 non métallisés ;
- **règles** (`puissance.kicad_pro`) : Default 0,25/0,2 mm, Power 0,6/0,2 mm, **HV** (secteur, contacts, RC, repos des relais) : piste 2 mm (1,5 mm au secteur), isolement fonctionnel de 1,5 mm entre nets 230 V. Piste mini 0,15 mm : rétrécissements de Freerouting au LQFP ;
- **isolement 230 V / TBTS** : règle de 6 mm (`puissance.kicad_dru`). Pendant le routage automatique, des zones interdites (retirées ensuite) couvrent la partie 230 V. Le plan de masse ne couvre que la partie TBTS.

**Implantation, différente de COFFRET_SPEC §4.3** (spec à mettre à jour) :
- 12 embases MSTBA 2 points font 146 mm, plus que la carte. Une seconde rangée de relais câblée vers le seul bord bas croiserait en outre les bobines de la première, sans pouvoir tenir 6 mm d'isolement ;
- **K1-K6 en bas, borniers J11-J16 au bord bas** ; **K7-K12 tournés de 180°, borniers J17-J22 au bord haut**. Les bobines sont face à face dans une bande TBTS au milieu : commutateurs de forçage, diodes, relecture des bobines, pilotes TPL7407L (U6 à gauche, U7 à droite) et **co-processeur U1 entre les deux** (déplacé le 13/12/2026) ;
- à droite : IRM-60 tourné de 90° (entrée 230 V en bas), filtre secteur (F1, L1, C1, RV1) et J1 en bas ; alimentation basse tension, CAN et liaison J2 en haut ;
- **J17-J22 sont verticales** (Phoenix MSTBVA 2,5/2-G-5,08, réf. 1755736) depuis le 14/12/2026, script `puissance/borniers_haut.py` : les fils sortent vers la porte, car il n'y a que 20 mm jusqu'à la paroi du haut. Mêmes perçages et mêmes pistes, embases décalées de 1,2 mm vers le bord pour dégager les condensateurs RC ;
- dans le coffret : amener des fils 230 V en haut de la carte (23 mm de jeu à droite dans la zone 230 V).

**Routage** : les pistes 230 V sont tracées par le script, puis verrouillées. Pour COM, la piste sort entre les deux pattes du contact NO. NO passe en B.Cu, et le RC se place entre le relais et le bornier. La partie TBTS est routée par Freerouting 2.6.0, puis les dernières masses et +3V3 de U1 par `../route_island.py` (relie une pastille isolée au cuivre principal de son net) et à la main. **Routage complet** : 119 vias, 5,0 m de pistes. DRC : **0 erreur, 0 liaison manquante, 0 écart avec le schéma**, aucun avertissement. Sérigraphie : `marquage_puissance.py` (danger 230 V, limite 230 V / TBTS, borniers Q1-Q12 et secteur, fusible, positions des commutateurs, version), puis repères placés par `../silk_refs.py` ; les relancer dans cet ordre après tout déplacement de composant.

**Commutateurs de forçage** : E-Switch **200MSP3T1B1M2QE** (ON-OFF-ON, 3 A sous 28 V DC, contacts argent ; plan ST212002), à la place du NKK série G limité à 0,4 VA. Empreinte `ECU_CPU:SW_E-Switch_200MSP3_SPDT_M2_P2.54mm` (mêmes positions de broches, trous de 1,09 mm). Hauteur du levier : 23,6 mm au-dessus de la carte.

**Sens des commutateurs** : le contact fermé est à l'opposé du levier. Levier vers la broche 1 = marche forcée « 1 » (2-3), centre = 0, levier vers la broche 3 = « AUTO » (2-1). SW1-SW6 : 1 en haut ; SW7-SW12, tournés de 180° : 1 en bas.

**Co-processeur rapproché des pilotes (13/12/2026)** : U1 était en haut à droite, à environ 100 mm de U6/U7, et 8 liaisons restaient impossibles à router. En plus du déplacement, les broches RLY et FB sont réattribuées dans l'ordre des pilotes pour éviter les croisements (`sheet_copro_pw.py`, à reprendre dans le firmware du co-processeur) :

| Voie | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| RLY (broche de U1) | 22 | 21 | 16 | 15 | 14 | 13 | 12 | 45 | 44 | 43 | 42 | 41 |
| FB (broche de U1) | 62 | 63 | 64 | 49 | 50 | 51 | 61 | 60 | 55 | 54 | 53 | 52 |

**Freins thermiques** : 1 rayon minimum au lieu de 2 (`puissance.kicad_pro`), suffisant pour des résistances de rappel, des condensateurs et des broches de signal ; liaison pleine au plan pour les masses de D1 (TVS) et de U3 (CAN).

### Circuit imprimé de la carte de façade (11/12/2026)

Généré par `facade/gen_pcb_facade.py`. Toutes les cotes viennent de la CAO du coffret (`hw/cao/build_v7.py`). Repère vu de face : X = x_CAO + 125, Y = 95 − y_CAO.
- **2 couches en L** : bande basse de 255 × 55 mm (touches, codeur) et colonne droite de 80 × 125 mm (voyants). Plan de masse sur les deux faces ;
- touches TL3342 aux centres des capuchons, codeur EC11E (axe sur la découpe du panneau), LED sous les guides de lumière ; tout est sur la face avant, côté panneau ;
- **J1 (2 × 10, 1,27 mm) sur la face arrière**, à la place du connecteur carte-à-carte de la CAO (x −40, y −37,5), dans la bande qui recouvre le bas de la CPU ;
- 4 trous M2,5 vers les bossages du panneau, 2 trous M3 pour les entretoises CPU / façade.

Routage Freerouting, complet : 30 vias, 1,9 m de pistes. DRC : **0 violation, 0 liaison manquante, 0 écart avec le schéma**.

**Liaison avec la CPU (11/12/2026)** : sur la CPU, J7 est passé sur la face B (côté panneau) en (90 ; 132,5), tourné de 270°. Chaque broche tombe en face de la même broche de J1 (écart ≤ 0,15 mm). Repère de la CPU vu de sa face F (arrière, composants) : x_CAO = 50 − X, y_CAO = 95 − Y. Entretoises CPU / façade : le trou H3 existant de la CPU (4 ; 136) et un nouveau trou H5 (150 ; 132,5) ; trous M3 de la façade en face ; CAO (`build_v7.py`) mise à jour.

**CAO du coffret (13/12/2026)** : `../cao/extraire_cartes.py` exporte les positions des quatre cartes vers `../cao/cartes.json`, relu par `build_v7.py`. À relancer après tout déplacement de composant ou de trou.

**Prise USB-C au bord de la CPU (13/12/2026)**, script [cpu/usb_bord.py](cpu/usb_bord.py) : J6 avancée de 3,325 mm (x = 196,325), son trait « PCB Edge » est sur le contour, la fiche s'enfonce à fond. D11 (USBLC6) est passée d'une dérivation de 8 mm à une place **en ligne** entre J6 et les résistances série R73 / R74 ; R71 et R72 (CC1, CC2) sont à côté. DP et DM restent sur F.Cu, sauf un pont de 1 mm sur B.Cu pour réunir A7 et B7 ; avant, ils coupaient In1 et In2. Seuls les nets de la prise et quelques bouts de masse changent. DRC avec parité : 0 erreur, 0 liaison manquante ; 223 avertissements (sérigraphie et bouts de pistes, 227 avant).

### À vérifier sur ces cartes

- **RA4E2** : valeur du condensateur VCL (4,7 µF provisoire, à prendre dans le manuel matériel RA4E2) ; affectation des broches à valider dans le FSP Configurator, comme pour la CPU.
- **DAC80504** et **OPA2197** : symboles KiCad repris tels quels ; brochage et réglages (GAIN, RSTSEL, REFDIV, LDAC) à recouper avec les fiches TI.
- **ISO1212** : position de C_IN (entre IN et FGND) à recouper avec la figure 8-2 de la fiche.
- **Puissance** : self de mode commun et isolement 230 V / TBTS (≥ 6 mm, fente) à dimensionner au routage ; commutateurs de forçage E-Switch 200MSP3T1B1M2QE : disponibilité à vérifier avant commande ; relais G2RL-1-E (inverseur) au lieu du G2RL-1A-E de la commande S1.
- **TBTS** : MOSFET des shunts 4-20 mA (60 V, ≤ 60 mΩ) à choisir ; R_SH 1 W à valider par essai (tenue au 24 V AC) ; deux groupes RS-485 au lieu d'un dans COFFRET_SPEC §6.
