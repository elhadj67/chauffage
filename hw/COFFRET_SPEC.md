# Coffret intégré — Spécification

Ce document remplace l'architecture « CPU + modules sur rail DIN » comme **produit de base** : l'ECU devient un **coffret autonome**, fixé au mur de la chaufferie ou en façade d'armoire. La CPU, toutes les E/S de base, l'alimentation 230 V et l'interface locale sont dans ce coffret, et le câblage se fait directement sur ses borniers. Les modules d'E/S (UI-8, DI-16, DO-8R, AO-8) ne servent plus qu'à **l'extension**, pour les gros sites (N bâtiments), par le bus CAN FD qui sort du coffret.

**Choix retenus** :
- microcontrôleur **Renesas RA8D1**, avec un écran couleur tactile **7" 800 × 480** (§4.1) ;
- coffret de **380 × 280 × 160 mm**, modélisé en CAO avec contrôle des collisions (`hw/cao/build_v4.py`, archive `doc/COFFRET_V4_AVANT_PROJET.zip`) ;
- une maquette 3D interactive cotée : `hw/coffret_3d.html` (à ouvrir dans un navigateur).

Les valeurs marquées « à confirmer » sont à valider sur datasheet ou par devis.

## 1. Capacité

| E/S intégrées | Nombre | Détail |
|---|---|---|
| Entrées universelles | **16** | Pt1000, Pt100 2 fils, CTN 10 kΩ, contact, 0-10 V, 4-20 mA (frontal de `hw/UI8_SPEC.md`, ×2) |
| Entrées TOR / comptage | **16** | Contacts secs alimentés en 24 V par le coffret ; comptage jusqu'à 100 Hz (impulsions S0) |
| Sorties relais | **12** | Contact NO 6 A 250 V AC, bornes séparées ; commutateur de forçage Auto/0/1 par relais |
| Sorties 0-10 V | **4** | 10 mA, protégées contre le court-circuit et contre un 24 V AC branché par erreur |
| Alimentation des capteurs | 24 V DC | 4 bornes protégées (4-20 mA 2 fils, transmetteurs) |
| Communication | | Ethernet RJ45, RS-485 Modbus RTU isolée, USB-C de service, CAN FD d'extension |

- **Transvaal** (14 AI, 15 DI, 12 DO, 3 AO) tient **entièrement dans le coffret**, sans module d'extension.
- **Site démo** (38 AI, 35 DI, 33 DO, 7 AO) : coffret + 9 modules d'extension (3 UI-8, 2 DI-16, 3 DO-8R, 1 AO-8), soit 15 adresses de bus sur 16.

## 2. Architecture interne

```
          ◄──────────────────────────── 380 mm ────────────────────────────►
     ┌──────────────────────────────────────────┬─────────────────────────────┐  ▲
     │  ZONE TBTS (202 mm)                      │  ZONE 230 V (168 mm)        │  │
     │  CARTE D'ENTRÉES 185 × 215 mm            ║  CARTE DE PUISSANCE         │  │
     │  co-processeur n°1 (RA4E2) :             ║  145 × 215 mm               │  │
     │   @1 UI-8 · @2 UI-8 · @3 DI-16 · @6 AO-4 ║  co-processeur n°2 (RA4E2) :│  │
     │  2 × ADS124S08 + frontaux · 16 DI        ║   @4 DO-8R · @5 DO-4R       │ 280 mm
     │  4 × 0-10 V (CNA + ampli 24 V)           ║                             │  │
     │                                          ║  AC/DC 60 W · 12 relais ·   │  │
     │                                          ║  12 forçages                │  │
     │  borniers TBTS 3,5 mm (2 étages, 79 p.)  ║  borniers 230 V 5,08 mm     │  │
     │                                          ║  barrette PE (à droite)     │  │
     └──○──○──○──○──○──○──○──○──────────────────┴────◎────◎────◎────◎────◎────┘  ▼
         8 × M20 (dont bus d'extension)  cloison ║      5 × M25

   Devant les cartes, CAPOT INTERMÉDIAIRE à charnière (gauche) :
   au dos : carte CPU RA8D1 (6 couches) + carte de façade (2 couches, touches,
   codeur, voyants) reliées par un connecteur carte-à-carte ;
   en face : écran 7" 800 × 480, codeur, 4 touches, 4 LED.
   Faisceau de charnière 16 points vers le fond (24 V, CAN FD, 2 × RS-485,
   chien de garde, ouverture) + câble Ethernet.
   Porte transparente à charnière (gauche) devant le capot.
```

**Séparation gauche/droite** : la cloison isolante est verticale, sur toute la profondeur des cartes. Chaque zone a ses propres presse-étoupes, ce qui évite de croiser des câbles 230 V et TBTS dans le coffret.

**Principe** : chaque carte d'E/S a un **co-processeur** qui exécute le même cœur de module (`src/iomod`) que les modules sur rail DIN, et se présente sur le bus CAN FD interne sous des **adresses fixes de 1 à 6**. Ce choix a trois avantages :
1. **Un seul firmware** côté CPU : le plan « coffret + extension » est calculé par `iobus_plan_box()` puis `iobus_plan_extend()`. Il est testé sur PC.
2. **Le chauffage de secours reste indépendant de la CPU** : si la CPU se bloque, chaque co-processeur applique seul les replis de ses sorties. Le n°2 gère les relais (pompes, chaudière à 60 °C), le n°1 les sorties 0-10 V (vannes à 30 %).
3. **Le même bus sert à l'extension** : il sort du coffret par un connecteur, et les modules d'extension prennent les adresses 7 à 16.

Les deux co-processeurs gardent l'authentification des trames (AES-CMAC). Le coût est négligeable, et le modèle de sécurité reste le même que pour l'extension.

**Co-processeur** : **Renesas RA4E2** (décidé le 31/10/2026), avec transceiver TCAN1044A. Il utilise les mêmes outils que la CPU : FSP, émulateur de débogage E2 Lite, compilation.
- **Le n°1** pilote les 2 ADS124S08 (SPI, 2 CS), les 2 expandeurs, les 16 DI et **les 4 sorties 0-10 V** (CNA et amplificateurs, décidé le 31/10/2026). Il porte 4 instances `iomod_t` : @1, @2, @3 et @6.
- **Le n°2** pilote les relais (via le registre à décalage TPIC6B595 à sortie MOSFET) et lit les 12 commutateurs de forçage. Il porte 2 instances : @4 et @5.

Le firmware type est `port/module_ek/main_module.c`, avec une instance `iomod_t` par adresse logique.

## 3. Coffret et dimensions

| Critère | Spécification |
|---|---|
| Type | Coffret mural en polycarbonate gris clair (RAL 7035), porte transparente à charnière à gauche, fermeture par vis quart de tour ou clé. Montage possible en façade d'armoire avec un cadre |
| **Dimensions hors tout** | **380 (L) × 280 (H) × 160 (P) mm**, porte comprise, hors presse-étoupes (sous le coffret : +19 mm pour les M20, +21 mm pour le M25 du secteur, jusqu'à +41 mm pour les 4 M25 à trois câbles) et pattes de fixation |
| Fixation murale | 4 pattes extérieures (haut et bas), **entraxe 338 × 306 mm**, trous Ø 7,4 ; hauteur totale avec les pattes ≈ 340 mm |
| Indice de protection | **IP65 visé** (joint continu comprimé à 30 %, CAO V4) ; IP54 minimum exigé en chaufferie |
| Classe d'isolation | **Classe II** (double isolation) : pas de borne de terre de protection nécessaire. Une barrette de PE est prévue pour la continuité des câbles de terre traversants |
| Entrées de câbles | Sous le coffret : **8 × M20 côté TBTS** (dont 1 pour le bus d'extension), **5 × M25 côté 230 V** ; défonçables |
| Température | Fonctionnement de 0 à +50 °C ; stockage de −20 à +70 °C ; 95 % HR sans condensation |
| Dissipation | ~10 W en régime établi (pire cas 27 W) : échauffement interne ≈ 4 à 5 K (surface ≈ 0,42 m²) ; pas de ventilation |
| Exemples | Fibox CAB PC, Spelsberg TK PS, Hensel Mi (à confirmer) |

**Implantation en façade (cotes intérieures, parois de 3 mm)** :

| Zone | Largeur | Contenu |
|---|---|---|
| TBTS (gauche) | 202 mm | Carte d'entrées 185 × 215 mm ; borniers TBTS en bas de carte |
| Cloison | 3 mm | PC V-0, glissée dans des glissières moulées, de la paroi du fond jusqu'à 73 mm de profondeur |
| 230 V (droite) | 168 mm | Carte de puissance 145 × 215 mm ; borniers 230 V : relais 1 à 6 et secteur en bas de carte, relais 7 à 12 **en haut** ; barrette PE au-dessus du bord droit de la carte |
| Bas des cartes → paroi du bas | 39 mm | Fiches branchées, il reste 23 mm côté TBTS (18 mm devant les contre-écrous) et 29 mm côté 230 V (24 mm) |
| Haut de la carte de puissance → paroi du haut | 20 mm | Relais 7 à 12 : embases verticales, fiches et fils sortent vers la porte (84 mm libres jusqu'au panneau) |

**Empilement en profondeur (cote mesurée depuis la face arrière ; valeurs de la CAO V7)** :

| De → à (mm) | Élément |
|---|---|
| 0 → 3 | Fond du coffret |
| 3 → 9 | Bossages d'inserts M3 (moulés) |
| 9 → 10,6 | Cartes d'entrées et de puissance |
| 10,6 → 40,6 | Composants : AC/DC (30 mm, le plus haut), leviers des commutateurs (23,6 mm), relais (15,7 mm), borniers débrochables (≈ 16 mm) |
| 40,6 → 89 | Câblage, faisceau de charnière (48 mm de jeu jusqu'aux composants arrière de la CPU) |
| 89 → 102,5 | Composants arrière de la carte CPU (RJ45 13 mm, BGA, SDRAM, connecteur de faisceau) |
| 102,5 → 104,1 | Carte CPU 6 couches |
| 104,1 → 110,6 | Connecteur carte-à-carte (6,18 mm) ; entretoises de 6 mm + rondelle M3 de 0,5 mm |
| 110,6 → 112,2 | Carte de façade 2 couches |
| 111,75 → 114,75 | Brides de l'écran (hors de la zone de la carte de façade) |
| 114,75 → 120 | Écran 7″ (module de 5,25 mm) |
| 120 → 123 | Panneau intérieur PC/ABS |
| 123 → 144 | Bouton du codeur (20 mm), capuchons des touches (+5 mm) |
| 132 → 137 | Joint (cordon 4 × 5 mm dans une gorge de 4 × 4 mm, chant du coffret à 136) |
| 137 → 160 | Porte : cadre de 3 mm, vitre PC de 3 mm à 154–157 (10 mm de jeu devant le codeur) |

## 4. Cartes

### 4.1 Carte CPU et carte de façade (au dos du capot) — RA8D1 en BGA-224

Le contenu de `doc/HARDWARE.md` §3 est repris : Flash octale, FRAM, Ethernet, RS-485 isolée, RTC sauvegardée, chien de garde TPS3431, élément sécurisé en option. Le **RA8M1 est remplacé par le RA8D1**, de la même famille Renesas, avec :
- le même cœur Cortex-M85 à 480 MHz, avec Helium ;
- 2 Mo de Flash et 1 Mo de SRAM ;
- les mêmes fonctions de sécurité : TrustZone, RSIP-E51A, TRNG, démarrage sécurisé (le niveau de certification PSA/SESIP du RA8D1 est à vérifier) ;
- **en plus** : un contrôleur graphique **GLCDC** (sortie RGB parallèle jusqu'à 1280 × 800), un accélérateur 2D **D/AVE 2D**, une interface **MIPI DSI** (selon la référence), une interface SDRAM et une entrée caméra.

**Pourquoi le BGA-224 et non le LQFP-176.** En LQFP-176, les broches de données de l'écran (LCD_DATA0 à 17, groupe « _A ») sont **les mêmes que celles de la SDRAM** (P609–P615, P112–P115, P300–P312) : l'écran RGB et la SDRAM ne peuvent pas fonctionner ensemble. Le groupe « _B » (P902–P915, P711–P715, PB07, P805–P807, P513) n'existe qu'en BGA-224. Ce point est vérifié sur le tableau des broches de la datasheet R01DS0416, rév. 1.40. Le BGA impose un contrôle des soudures par **radiographie** chez l'assembleur (à inclure dans le devis).

Le firmware ne change pas, à part le projet FSP : le portage est `port/ra8d1/` (configuration RASC validée, compilation vérifiée).

| Fonction | Choix | Remarque |
|---|---|---|
| Microcontrôleur | **R7FA8D1AHECBD** : BGA-224 de 13 × 13 mm au pas de 0,8 mm, sans MIPI, 2 Mo de Flash, 1 Mo de SRAM, 175 E/S | Écran RGB565 sur le groupe _B, SDRAM 16 bits sur le groupe _A. Brochage préliminaire sans conflit (134 ports attribués, 41 libres) : `hw/BROCHAGE_RA8D1.md`, à figer avec le FSP Configurator |
| Cartes | **Carte CPU 6 couches, 200 × 140 mm** (RA8D1, SDRAM, Flash octale, FRAM, Ethernet, 2 × RS-485 isolées, CAN FD, chien de garde, connecteur d'écran) + **carte de façade 2 couches en L** (touches, codeur, 4 voyants par guides de lumière). Liaison par **connecteur carte-à-carte de 5 mm** (2 × 10 contacts) et 2 entretoises | Moins cher qu'une carte unique en 6 couches de 300 × 190 mm ; aucune nappe ne traverse la charnière |
| Faisceau de charnière | Connecteur à 16 points au dos de la CPU : 24 V, 0 V, CAN FD (2), 2 × RS-485 isolées (2 × 3), chien de garde / réinitialisation, contact d'ouverture ; câble Ethernet séparé | Boucle de câble à la charnière, serre-câbles des deux côtés |
| Mémoire graphique | **SDRAM 256 Mbit (32 Mo), 16 bits**, ex. ISSI IS42S16160J (à confirmer) | 800 × 480 en RGB565 = 750 Ko par image : double tampon + images d'interface hors de la SRAM interne |
| Écran | **TFT IPS 7" 800 × 480**, interface RGB 18/24 bits, luminosité ≥ 500 cd/m², angle de vue 85°/85°, plage de −20 à +70 °C ; module d'environ 165 × 100 × 6 mm (zone active 154 × 86 mm) | Choisir un fournisseur industriel avec longévité ≥ 7 ans (à confirmer) |
| Tactile | Capacitif projeté, contrôleur I²C **FT5426** (écran Newhaven NHD-7.0-800480AF-ASXP-CTP), vitre collée optiquement | Utilisable avec des gants fins ; le codeur reste la commande principale |
| Commandes | Codeur rotatif à poussoir + 4 touches (Menu, Retour, Acquit, Info) | Utilisable avec des gants épais, porte ouverte |
| Logiciel d'IHM | **LVGL** (port Renesas FSP avec D/AVE 2D) ou emWin | Synoptique de la chaufferie, courbes des 24 h, alarmes, réglages, mise en service |
| Voyants | 4 LED : Marche (vert), Alarme (rouge), Bus (jaune), Défaut général (rouge clignotant) | Visibles porte fermée |
| Service | USB-C (console, mise à jour signée, export des journaux) | Protection contre les décharges électrostatiques ; désactivable par paramètre (cybersécurité) |
| Extension | Connecteur CAN FD 4 points débrochable (24 V, 0 V, CAN_H, CAN_L) + blindage ; terminaison 120 Ω commutable | Alimente les modules d'extension proches (≤ 0,5 A, CTP), sinon alimentation séparée |

### 4.2 Carte d'entrées (TBTS, 185 × 215 mm, 4 couches)

| Bloc | Réalisation |
|---|---|
| 16 entrées universelles | 2 × le frontal UI-8 de `hw/UI8_SPEC.md` (chacun : ADS124S08, TMUX1208, interrupteurs, TCA6424A, R_REF, protections) ; mêmes calculs (`hw/calc/ui8_calc.py`) et même pilote (`src/drivers/`) |
| 24 V capteurs | 4 bornes, CTP de 100 mA chacune |
| 16 entrées TOR | 8 × TI **ISO1212** (double entrée isolée, limitation de courant, 24 V) ; source 24 V interne pour les contacts secs ; TVS par entrée ; entrées 1 à 4 utilisables en comptage rapide |
| 4 sorties 0-10 V | CNA 12 bits (ex. TI DAC8560 ou un canal d'un AD5676), amplificateur alimenté en 24 V, 10 mA ; résistance série + TVS (tenue au 24 V AC) ; relecture par l'ADC. Placées ici, sur la carte TBTS (décision du 31/10/2026) : aucun signal TBTS ne traverse la cloison, et les bornes sont à côté des UI et des DI |
| Co-processeur n°1 | RA4E2, TCAN1044A, connecteur Cortex Debug 10 broches (SWD) ; applique aussi les replis des sorties 0-10 V si la CPU se tait |
| Alimentation | Depuis le 24 V interne : buck 5,6 V, LDO 5 V analogique, LDO 3,3 V (comme l'UI-8) |

### 4.3 Carte de puissance (230 V, 145 × 215 mm, 2 couches, cuivre de 70 µm)

| Bloc | Réalisation |
|---|---|
| Entrée réseau | Bornes L, N (borne 3 = PE, reliée à H1 ; la terre du câble secteur va à la barrette) ; fusible temporisé T 2 A ; varistance 275 V ; filtre CEM (X2 + self de mode commun) |
| AC/DC | Module encapsulé **230 V AC → 24 V DC 60 W** pour circuit imprimé (ex. MEAN WELL IRM-60-24, 87 × 52 × 29,5 mm, à confirmer) ; classe II, EN 62368-1 |
| 12 relais | 2 rangées de 6. Relais 6 A 250 V AC à **isolation renforcée bobine/contact** (≥ 4 kV, ex. Omron G2RL ou Finder 40.31, à confirmer) ; contact NO, 2 bornes par relais ; varistance ou circuit RC sur les sorties de pompes ; commande par 2 × TPL7407L (le TPIC6B595 demande VIH ≥ 0,85 × VCC en 5 V, incompatible avec le RA4E2 en 3,3 V ; décision du 28/11/2026) |
| Forçage | 12 commutateurs à 3 positions (Auto / 0 / 1) sur la carte, accessibles capot ouvert ; position lue par le co-processeur et remontée à la CPU (`hal_do_override`) ; forçage câblé, prioritaire sur le logiciel |
| Co-processeur n°2 | RA4E2, TCAN1044A, connecteur Cortex Debug 10 broches (SWD). Applique les replis des relais si la CPU se tait ; les relais retombent si le co-processeur lui-même s'arrête (rappels vers 0 V sur les entrées des TPL7407L et chien de garde TPS3431 sur le reset du co-processeur) |

**Pourquoi la logique de commande est sur la carte de puissance et non sur la carte d'entrées** : les relais, le forçage et le repli doivent rester sur la même carte que leur co-processeur. Une nappe en panne ne doit pas laisser de relais commandé sans contrôle.

## 5. Bilan d'alimentation (24 V interne)

| Consommateur | Typique | Pire cas |
|---|---|---|
| Carte CPU RA8D1 + SDRAM | 1,5 W | 2 W |
| Écran 7" (rétroéclairage à 50 % / 100 %) | 2,5 W | 4 W |
| Carte d'entrées (sans boucles) | 1 W | 1,5 W |
| 16 boucles 4-20 mA | 0,5 W (4 boucles à 12 mA) | 9,6 W (16 × 25 mA) |
| 16 entrées TOR | 0,5 W | 1,2 W |
| 12 relais | 2 W (5 collés) | 4,8 W |
| 4 sorties 0-10 V | 0,5 W | 1 W |
| Sortie vers l'extension | 0 | 12 W (0,5 A) |
| **Total** | **~9 W** | **~36 W** → module de 60 W (marge de 40 %) |

Le rétroéclairage s'abaisse à 10 % après 5 min sans action.

## 6. Borniers (débrochables, à ressort)

**Zone TBTS (pas de 3,5 mm, 0,2–1,5 mm², 2 étages : 6 embases Phoenix MCDN 1,5/ 8-G1-3,5, fiches FMC 1,5/ 8-ST-3,5 ; répartition dans `hw/kicad/README.md`)** :

| Groupe | Bornes |
|---|---|
| UI 1 à 16 | IN+ / IN− × 16 = 32 |
| 24 V capteurs | 4 × +24 V, 4 × 0 V |
| DI 1 à 16 | 16 entrées + 2 communs 24 V |
| AO 1 à 4 | 4 sorties + 4 × 0 V |
| RS-485 | A, B, 0 V isolé, blindage |
| Extension CAN FD | 24 V, 0 V, CAN_H, CAN_L, blindage |
| **Total** | **≈ 79 bornes** (≈ 140 mm par étage) |

**Zone 230 V (pas de 5,08 mm, 0,5–2,5 mm²)** :

| Groupe | Bornes |
|---|---|
| Alimentation | L, N (+ borne PE de J1, laissée libre : la terre du câble secteur va directement à la barrette) |
| Relais 1 à 12 | 2 bornes par relais = 24 : 1 à 6 en bas de carte (Phoenix MSTBA 2,5/2-G-5,08), 7 à 12 en haut (MSTBVA 2,5/2-G-5,08, verticales) ; fiches MSTB 2,5/2-ST-5,08 |
| PE de continuité | Barrette isolée IP2X **Legrand 0 048 35** : 1 arrivée (6 à 25 mm²) + 16 départs (1,5 à 16 mm²), le long de la paroi droite |
| **Total** | **27 bornes + barrette** |

**Chemin des câbles 230 V et liaison TBTS (14/12/2026, modélisé dans `cao/build_v7.py`)** :

| Câbles | Chemin | Presse-étoupe M25 (x, profondeur) |
|---|---|---|
| Relais 1 à 3 | Droit vers le bas | Fond gauche (45, 40) |
| Relais 4 à 6 | Droit vers le bas | Fond milieu (95, 40) |
| Secteur | Droit vers le bas | Fond droite (145, 40) |
| Relais 7 à 9 | Goulotte : le long de la paroi haute, puis contre la cloison | Devant gauche (70, 90) |
| Relais 10 à 12 | Même goulotte | Devant droite (120, 90) |
| Terres (14 fils) | Paroi du bas, puis le long de la paroi droite (x 176 à 184) jusqu'à la barrette | Celui de chaque câble |
| Liaison J2 (puissance) → J1 (entrées), 24 V et CAN FD | Au-dessus de la cloison (profondeur 82 mm), tenue par un cavalier | — |

- **Goulotte G001 / G002** : PC V-0, en L avec couvercle, section utile 9 × 27 mm pour 12 fils (1,5 mm², 2,5 mm² possible). Fixée à la cloison par 3 vis M4 **en polyamide** ; la déposer avant la carte de puissance.
- **Aucun fil 230 V en haut à droite de la carte de puissance** : cette zone (J2, alimentation basse tension) est en TBTS.
- **Liaison TBTS sous gaine** (4 × 0,5 mm², 300/500 V) : c'est le seul câble qui franchit la cloison et il passe à 11 mm des fils 230 V.
- Gaines extérieures dénudées seulement après le presse-étoupe ; un collier à chaque entrée de goulotte et sur les embases du bas, pour qu'un fil débranché ne puisse pas bouger.
- **Distance 230 V / TBTS, objectif 8 mm : tenu partout.** Le minimum est de 9,3 mm, entre le fil de Q7 et le levier de SW1, à travers la paroi de la goulotte. Détail dans `cao/V7/CONTROLE_V7.txt`. Ces distances supposent les fils en place ; la conformité à l'EN 60730-1 reste à valider par un laboratoire.
- **Barrette de terre (PE01)** : 13 départs utilisés sur 16 (12 câbles de relais et la cosse H1 de la carte), plus l'arrivée pour la terre du secteur. Les 6 bornes prévues avant ne suffisaient pas. Elle est posée sur un plat de 12 × 2 mm et deux supports isolants vissés dans des colonnes de la coque (inserts M3 borgnes : aucune vis ne traverse la paroi, classe II). Déposer la barrette avant la carte de puissance.
- **Terre du secteur directement sur la barrette**, et non par la piste de la carte : la continuité des 12 départs ne dépend pas du circuit imprimé. Laisser ce fil plus long que L et N, pour qu'il se tende en dernier.
- **Trois câbles par M25 (4 presse-étoupes de relais)** : OBO V-TEC TB25, IP67, divisible, joint à 3 trous. Les trous se réduisent de 1 à 2 mm au serrage (donnée OBO) ; les plages ci-dessous en sont déduites :

| Câble 3G1,5 | Diamètre courant | Presse-étoupe |
|---|---|---|
| ÖLFLEX CLASSIC 110 | environ 6,7 mm | OBO 2024927 (3 × 7 mm) |
| H05VV-F | 8 à 8,3 mm | **OBO 2024928 (3 × 9 mm)**, retenu par défaut |
| H07RN-F, ÖLFLEX 110 noir 0,6/1 kV | 9,6 à 10,1 mm | Trop gros pour trois par M25 : passer à un câble plus fin |

- Un trou sans câble doit être bouché par un pion du diamètre du trou. Dépassement sous le coffret : 41 mm au plus.

Le **plan de câblage** borne par borne s'obtient avec `make cablagebox SITE=…` : les modules @1 à @6 sont les borniers du coffret, les adresses suivantes sont les modules d'extension. Repérage sérigraphié : UI1…UI16, DI1…DI16, Q1…Q12, AO1…AO4.

## 7. Sécurité électrique et normes

| Exigence | Réalisation |
|---|---|
| EN 60730-1 / EN 60730-2-9 (régulateurs, régulateurs thermosensibles) | Action de type 1 (pas de fonction de sécurité, la sécurité de la chaudière reste câblée) ; classe logicielle A |
| Isolation renforcée 230 V / TBTS | Distance dans l'air ≥ 6 mm, ligne de fuite ≥ 8 mm (fente de fraisage sous les relais et l'AC/DC), cloison isolante verticale entre les deux zones ; **valeurs à confirmer selon EN 60730-1 (catégorie de surtension III, degré de pollution 2)** |
| Relais | Isolation renforcée bobine/contact ; contacts de relais différents tolérés sur des phases différentes : distances entre relais adjacents ≥ 3 mm (isolation principale) |
| Essais | Diélectrique 3 000 V AC entre le 230 V et la TBTS (PLAN_ESSAIS E7) ; échauffement ; résistance au feu (fil incandescent 750 °C sur les pièces qui supportent le 230 V) |
| CEM | EN 61000-6-2 (immunité, industriel) et EN 61000-6-3 (émissions, résidentiel), comme le reste du dossier |
| Directives | Basse tension 2014/35/UE, CEM 2014/30/UE, RoHS ; règlement sur la cyber-résilience (CRA) pour le produit connecté |

## 8. Coût estimé (lot de 100, à confirmer par devis)

Détail : `hw/BOM_coffret.csv`.

| Ensemble | Coût |
|---|---|
| Carte CPU RA8D1 (BGA) + carte de façade + écran 7" tactile + SDRAM | ~145 € |
| Carte d'entrées (16 UI + 16 DI) | ~90 € |
| Carte de puissance (AC/DC 60 W, 12 relais) ; les 4 AO sont désormais sur la carte d'entrées | ~75 € |
| Coffret, presse-étoupes, cloison, borniers | ~60 € |
| Assemblage, test, étalonnage | ~40 € |
| **Coffret complet** | **~410 €** |

Pour comparaison : la solution sur rail DIN pour Transvaal revenait à environ 550 €, sans alimentation 230 V, ni coffret, ni écran. Pour le site démo, il faut ajouter environ 590 € de modules d'extension (3 UI-8, 2 DI-16, 3 DO-8R, 1 AO-8 sur rail DIN, dans une armoire ou un second coffret).

## 9. Impact sur le firmware (réalisé)

- Deux nouveaux types de modules : **DO-4R** et **AO-4** (`iobus_proto.h`). La répartition des voies se fait désormais par **nature** (AI, DI, DO, AO) et non plus par type exact (`iob_type_kind()`). Le maître, le cœur de module et le simulateur sont adaptés.
- `iobus_plan_box()` : E/S du coffret aux adresses 1 à 6. `iobus_set_base()` + `iobus_plan_extend()` : le plan automatique ajoute les modules d'extension nécessaires à partir de l'adresse 7.
- Simulation : `make runbox SITE=…` et `make cablagebox SITE=…`.
- Tests :
  - `test/test_iobus.c` : 149 vérifications, dont le plan du coffret, l'échange sur un DO-4R, un AO-4 et l'extension, puis l'échange, le repli et l'absence de module rejoués sur le coffret. Les tests d'attaque ne tournent que sur le plan rail DIN : le protocole est identique ;
  - Transvaal : 9 vérifications sur 9 avec le coffret seul ;
  - Démo : 13 vérifications sur 13 avec le coffret et l'extension.
- `port/ra8d1/ecu_start_ra8d1.c` déclare les E/S du coffret au démarrage (`iobus_plan_box()`, `iobus_set_base()`).
- **À faire** :
  - le firmware des co-processeurs RA4E2, avec 4 instances `iomod_t` sur le n°1 et 2 sur le n°2 ;
  - l'IHM LVGL sur le RA8D1 : une tâche FreeRTOS de priorité 1 qui lit l'état de l'ECU et la table des alarmes, et dont les réglages passent par les mêmes contrôles que Modbus.

## 10. Points à confirmer

- RA8D1 **R7FA8D1AHECBD** : disponibilité, prix, brochage final (FSP Configurator), niveau de certification de sécurité ; contrôle des soudures BGA par radiographie chez l'assembleur.
- Couple carte-à-carte CPU / façade : **Harwin M50-3101045 (CPU, J7) et M50-3601042 (façade, J1)**, décidé le 14/12/2026 ; stock à confirmer. Référence du faisceau de charnière.
- Câble 3G1,5 des relais à figer (H05VV-F supposé), puis essai d'étanchéité du joint OBO 3 × 9 mm ; goulotte 230 V et supports de la barrette PE (pièces à faire) ; pas des bornes et encliquetage du Legrand 0 048 35 sur plat à vérifier sur pièce.
- Fournisseur de l'écran 7" (luminosité, tactile, longévité).
- Coffret : sur mesure aux cotes V4 (380 × 280 × 160 mm), ou coffret du commerce proche (Fibox CAB PC 304018 T, 400 × 300 × 180 mm) pour les prototypes.
- Distances d'isolement selon EN 60730-1 ; choix des relais (isolation renforcée, courant d'appel des pompes).
- Module AC/DC (encombrement, rendement, CEM).
- ~~Choix du co-processeur~~ : **RA4E2**, décidé le 31/10/2026. Les 4 AO passent sur la carte d'entrées, et la puce Ethernet est la Microchip KSZ8091RNBIA.
