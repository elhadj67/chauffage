# ECU Chaufferie — Dossier matériel

Ce dossier couvre :
- le choix du microcontrôleur ;
- l'architecture matérielle modulaire ;
- la carte CPU et les modules d'E/S ;
- l'alimentation et les protections ;
- l'architecture de cybersécurité ;
- la préparation de la climatisation multi-locaux ;
- les normes applicables ;
- la nomenclature estimée et le plan de réalisation.

> **Produit de base : coffret intégré, CPU Renesas RA8D1 R7FA8D1AHECBD (BGA-224) avec écran 7" 800 × 480.** Le RA8D1 a le même cœur, la même mémoire et les mêmes fonctions de sécurité que le RA8M1, avec en plus un contrôleur graphique et un accélérateur 2D. L'étude comparative du §1 a été menée sur le RA8M1 et reste valable ; le RA8D1 l'a remplacé pour l'écran (`hw/COFFRET_SPEC.md` §4.1).
>
> **Décision du 29/10/2026 : pas de kit d'évaluation.** Le développement passe directement aux cartes définitives (CPU, façade, TBTS, puissance) ; la maquette (`doc/MAQUETTE.md`) est abandonnée. Commande : `doc/COMMANDE_S1.md`. Essais : `doc/PLAN_ESSAIS.md`.
>
> **Configuration FSP et brochage figés** : `port/ra8d1/fsp_ra8d1/LISEZ_MOI.md` (horloges, pilotes, compilation vérifiée) et `hw/BROCHAGE_RA8D1.md`.
>
> **Coffret intégré.** La CPU, 16 entrées universelles, 16 TOR, 12 relais, 4 sorties 0-10 V, l'alimentation 230 V et l'IHM sont dans un seul coffret mural (`hw/COFFRET_SPEC.md`). Les modules sur rail DIN décrits au §4 servent désormais de **modules d'extension** sur le bus CAN FD (adresses 7 à 16) ; leurs frontaux sont repris tels quels sur les cartes du coffret.

C'est une **spécification de conception**. Les schémas électriques et le routage sont à saisir à partir de ce dossier (KiCad ou Altium). Les valeurs marquées « à confirmer » doivent être validées sur les datasheets et le manuel matériel avant saisie.

---

## 1. Choix du microcontrôleur

### 1.1 Besoins à couvrir

| Poste | RAM | Flash | Commentaire |
|---|---|---|---|
| Régulation chaufferie actuelle (capacités MAX) | 116 Ko | ~120 Ko | Mesuré sur le firmware actuel |
| Climatisation multi-locaux : 32 zones (identification, PI, programmes) | ~150 Ko | ~120 Ko | Historique d'identification compacté à environ 4 Ko par zone |
| Partition sécurisée TF-M (crypto, stockage protégé, attestation) | ~80 Ko | ~200 Ko | Isolée par TrustZone |
| Pile TCP/IP + TLS 1.3 (2 à 3 sessions) | ~120 Ko | ~250 Ko | Modbus TCP/TLS, MQTT/TLS, HTTPS |
| BACnet/IP + BACnet/SC (WebSocket sécurisé) | ~60 Ko | ~200 Ko | Raccordement GTB standard |
| RTOS, piles des tâches, journaux, tampons | ~80 Ko | ~60 Ko | |
| Chargeur sécurisé (MCUboot) | — | ~64 Ko | Images signées et chiffrées |
| **Total projeté** | **~690 Ko** | **~1 Mo** | Les images A/B sont stockées en Flash externe |

Le micro doit donc offrir **au moins 1 Mo de RAM et 2 Mo de Flash**. Il lui faut aussi :
- une **TrustZone** et un **démarrage sécurisé à racine de confiance immuable** ;
- de la **crypto matérielle** (AES, ECC, SHA, TRNG) ;
- une **certification PSA / SESIP**, précieuse pour le Cyber Resilience Act (CRA) ;
- **Ethernet**, **CAN FD** pour le bus interne des modules, et au moins 4 UART ;
- une **disponibilité longue**.

### 1.2 Comparatif

| Critère | **Renesas RA8M1** (retenu à l'étude, remplacé par le RA8D1) | ST STM32H573 | NXP MCX N947 | Renesas RA8M2 |
|---|---|---|---|---|
| Cœur | Cortex-M85 480 MHz, Helium (DSP/ML) | Cortex-M33 250 MHz | 2× Cortex-M33 150 MHz + NPU | Cortex-M85 1 GHz + M33 250 MHz |
| RAM / Flash | **1 Mo** / 2 Mo | 640 Ko / 2 Mo | 512 Ko / 2 Mo | 2 Mo / 4-8 Mo + MRAM |
| Sécurité | TrustZone, RSIP-E51A, ROM de boot immuable, détection d'intrusion, protection canaux auxiliaires | TrustZone, AES/PKA, OTFDEC, ST-iROT | TrustZone, EdgeLock Secure Enclave | TrustZone, RSIP |
| Certification | **PSA L3 RoT + SESIP3** (2025) | **PSA L3** (STiRoT) | Non confirmée | Non confirmée (produit annoncé en 10/2025) |
| Réseau | Ethernet 10/100, 2 CAN FD, 6 UART, USB | Ethernet, 2 FDCAN, USB | Ethernet, CAN FD | Gigabit Ethernet + switch TSN |
| Longévité | **Active, annoncée jusqu'en 2041** | Active, longévité non trouvée | — | Récent, disponibilité à vérifier |
| Prix indicatif | ~10-14 € (à demander) | ~7 € par 100 | ~8-10 € | n.c. |

**Choix initial : Renesas RA8M1 R7FA8M1AHECFC** (LQFP 176, 2 Mo de Flash, 1 Mo de RAM, −40/+125 °C de jonction).

> **Mise à jour : le produit utilise le RA8D1 R7FA8D1AHECBD (BGA-224).** L'écran 7" impose le contrôleur graphique GLCDC et une SDRAM externe ; en LQFP-176, les broches d'écran sont partagées avec celles de la SDRAM, d'où le choix du BGA (`hw/COFFRET_SPEC.md` §4.1). Le BGA impose un contrôle des soudures par radiographie chez l'assembleur (`doc/PLAN_ESSAIS.md`, A1b). Les arguments ci-dessous (RAM, cœur, sécurité, longévité) s'appliquent au RA8D1, sauf celui du boîtier ; son niveau de certification PSA/SESIP reste à vérifier.
- **Marge de RAM** : 1 Mo, soit environ 30 % de marge au-dessus de la projection, là où le STM32H573 serait déjà saturé (640 Ko).
- **Puissance** : le Cortex-M85 à 480 MHz avec Helium laisse de la place pour la commande prédictive (MPC) ou l'apprentissage en climatisation.
- **Sécurité** : certification PSA Level 3 + SESIP3 acquise, boot immuable, crypto résistante aux attaques par canaux auxiliaires.
- **Disponibilité** : longévité annoncée jusqu'en 2041.
- **Boîtier** : le LQFP 176 se soude et s'inspecte sans radiographie (contrairement au BGA) et laisse assez de broches pour la carte CPU. *Argument abandonné avec le passage au RA8D1 en BGA-224.*

**Alternatives** :
- *STM32H573IIT6* si l'on préfère l'écosystème ST. Il faut alors limiter la climatisation à environ 16 zones, ou ajouter une HyperRAM externe (non utilisable pour des secrets).
- *RA8M2* pour une deuxième génération (Gigabit/TSN, 2 Mo de RAM), une fois sa disponibilité et ses certifications confirmées.

## 2. Architecture matérielle

> Le produit actuel est le **coffret intégré** (`hw/COFFRET_SPEC.md`) : CPU RA8D1 au dos du capot-panneau, carte d'entrées TBTS et carte de puissance dans le coffret. Les modules sur rail DIN ci-dessous servent de modules d'extension. Le synoptique reste valable pour la CPU, avec le RA8D1 à la place du RA8M1, plus l'écran 7" et la SDRAM.

Le matériel est découpé en une **CPU** et des **modules d'E/S sur rail DIN** reliés par un **bus interne CAN FD**. Le nombre de modules suit la liste des points générée par le firmware (`make io SITE=...`) : la même CPU sert une petite sous-station comme une grande chaufferie multi-énergies.

```
                 GTB / supervision (Ethernet : BACnet/SC, Modbus TCP-TLS, HTTPS, MQTT-TLS)
                                   |
  +--------------------------------+-------------------------------------------+
  |  CARTE CPU  (boîtier rail DIN, 9 modules)                                  |
  |  RA8D1 ── OSPI NOR 64 Mo (images A/B chiffrées)  ── FRAM 2 Mbit (config)  |
  |     ├── PHY Ethernet 10/100 ── RJ45                                        |
  |     ├── RS485 isolé n°1 (GTB Modbus RTU / BACnet MS/TP)                    |
  |     ├── RS485 isolé n°2 (terrain : unités d'ambiance, pompes CIM, VRV)     |
  |     ├── UART + alim : emplacement module radio/cellulaire (option)         |
  |     ├── UART : interface M-Bus maître (option, compteurs)                  |
  |     ├── élément sécurisé (option), RTC + pile, chien de garde externe      |
  |     ├── USB-C maintenance, LED d'état, contact d'ouverture du boîtier      |
  |     └── CAN FD (5 Mbit/s) ─────────────┐                                   |
  +----------------------------------------|-----------------------------------+
                                           |  bus de rail DIN : 24 V + CAN FD
        +-----------+-----------+----------+---+------------+------------+
        | UI-8      | DI-16     | DO-8R        | AO-8       | FCU-4 / TR-8 (clim)
        | 8 entrées | 16 entrées| 8 relais     | 8 sorties  | ventilo-convecteurs,
        | univers.  | TOR/comptg| 6 A + forçage| 0-10 V     | triacs 24 VAC
        +-----------+-----------+--------------+------------+-----------------
```

**Configurations types** :

| Site | AI | DI | DO | AO | Modules |
|---|---|---|---|---|---|
| Transvaal | 14 | 15 | 12 | 3 | 2× UI-8, 1× DI-16, 2× DO-8R, 1× AO-8 |
| Démo groupe scolaire | 38 | 35 | 33 | 7 | 5× UI-8, 3× DI-16, 5× DO-8R, 1× AO-8 |

Le bus accepte jusqu'à 16 modules, soit 128 entrées universelles, 256 entrées TOR, 128 relais et 128 sorties 0-10 V, au-delà des capacités `MAX_*` du firmware.

**Comportement des modules si la CPU se tait.** Chaque module surveille la trame de vie de la CPU. Au bout de 2 s sans trame, il place ses sorties dans l'**état de repli** configuré pour chacune : maintien, repos ou forcé. Exemple : pompes de chauffage forcées en marche, autorisation des brûleurs au repos. La chaîne de sécurité câblée reste indépendante de l'électronique.

## 3. Carte CPU

### 3.1 Synoptique et composants

| Fonction | Composant proposé | Remarques |
|---|---|---|
| Microcontrôleur | **R7FA8D1AHECBD** (RA8D1, BGA-224, 13 × 13 mm, pas de 0,8 mm) | Quartz principal 20 MHz (PLL1 → 480 MHz), quartz RTC 32,768 kHz. Radiographie des soudures chez l'assembleur |
| Mémoire vive externe | ISSI **IS42S16160J** (SDRAM 32 Mo, 16 bits) | Tampons d'image de l'écran, à 80 MHz (bilan de temps, voir `hw/kicad/README.md`) |
| Écran | Newhaven **NHD-7.0-800480AF-ASXP-CTP** (7", 800 × 480, tactile capacitif FT5426) | GLCDC RGB565 + accélérateur D/AVE 2D, IHM LVGL |
| Flash externe | Macronix **MX25LM51245GMI00** (512 Mbit, octal, SOP-16 300 mil : soudures contrôlables à l'œil, décision du 28/11/2026) | Images A/B chiffrées (DOTF : déchiffrement à la volée en exécution sur place), journaux |
| Mémoire non volatile | Fujitsu **MB85RS2MTA** (FRAM 2 Mbit, SPI) | Configuration `g_inst`/`g_par`, modèles identifiés, compteurs, journal d'alarmes. Pas d'usure, écriture immédiate en cas de coupure |
| Ethernet | Microchip **KSZ8091RNBIA** (RMII, pilote natif du FSP, −40 à +85 °C) + RJ45 Würth **7499010211A** à magnétiques intégrés | Cristal 25 MHz (le PHY fournit le 50 MHz RMII) ; points milieux séparés, 100 nF chacun (émetteurs en mode tension) ; adresse MDIO 1 ; 2 LED |
| RS485 ×2 | ADI **ADM2587E** (isolé, alimentation isolée intégrée) | Alimentés en 3,3 V. Terminaison 120 Ω et polarisation 680 Ω par ponts à souder ; TVS SMAJ12CA côté bus ; ferrites sur VISO et GND2 (ADI) |
| CAN FD | TI **TCAN1044AV** (VIO 3,3 V) | Vers le bus interne et l'extension ; terminaison 2 × 60,4 Ω + 4,7 nF par pont à souder (fermé d'origine) ; NUP2105L |
| Élément sécurisé (option) | Infineon **OPTIGA Trust M** ou NXP **SE050** (I²C) | Identité d'usine et certificats X.509 (BACnet/SC, TLS mutuel), injectés chez le fabricant |
| RTC | RTC interne du RA8D1 + **CR2032** (porte-pile à verrou) ou supercondensateur 0,47 F | Horodatage des alarmes et des journaux de sécurité |
| Chien de garde externe | TI **TPS3431** | Indépendant du micro : reset et arrêt de la trame de vie, d'où le repli des modules |
| Maintenance | USB-C (device, full-speed) + USBLC6-2SC6, 33 Ω série | Mise à jour signée locale, console de service authentifiée |
| Interface homme-machine | Écran 7" tactile, codeur, touches F1 à F4, 4 LED en façade (marche, alarme, bus, défaut), USB-C de service | Carte de façade ; interface web HTTPS par Ethernet en plus |
| Radio (option) | Emplacement module UART : LTE-M (Quectel BG95) ou Wi-Fi/BLE | Module pré-certifié RED ; voir §8 pour la directive RED déléguée (EN 18031) |
| M-Bus (option) | Convertisseur de niveau M-Bus maître du commerce, sur UART | Lecture des compteurs d'énergie (débit des circuits, §3.6 du dossier d'architecture) |
| Détection d'ouverture | Microrupteur de capot vers une broche de détection d'intrusion du RA8D1 | Journalisation, effacement de clés possible |
| Débogage | Connecteur Cortex Debug 10 broches au pas de 1,27 mm (SWD sur P210/P211, SWO sur P209) | Émulateur Renesas E2 Lite (J-Link ou TRACE32 possibles). Trace ETM impossible : broches partagées avec la SDRAM. Verrouillé ou à débogage authentifié en production |

### 3.2 Affectation des périphériques du RA8D1

L'affectation est figée et validée dans l'outil de configuration Renesas (RASC, FSP 6.6.0) :
- brochage complet (134 broches) : `hw/BROCHAGE_RA8D1.md` ;
- horloges et pilotes (instances, débits, priorités) : `port/ra8d1/fsp_ra8d1/LISEZ_MOI.md`.

| Périphérique | Usage |
|---|---|
| ETHERC + EDMAC (RMII) | PHY KSZ8091RNB |
| OSPI_B (octal) | Flash MX25LM51245G |
| Bus externe (SDRAM 16 bits) | IS42S16160J, tampons d'image |
| GLCDC + DRW (D/AVE 2D) | Écran 7" 800 × 480 RGB565 |
| SPI1 | FRAM MB85RS2MTA |
| SCI1 | Console de service |
| SCI2 (UART + DE matériel) | RS485 n°1 : GTB (Modbus RTU) |
| SCI4 (UART + DE) | RS485 n°2 : terrain |
| CANFD0 (`r_canfdlite`) | Bus des modules d'E/S. Le RA8D1 n'a que le CAN FD « lite » |
| IIC1 | Tactile, élément sécurisé, capteur de température de la carte |
| USBFS | USB-C de service (CDC-ACM) |
| GPT0 / GPT1 | Codeur de façade / PWM du rétroéclairage |
| IRQ0 / IRQ1 | Tactile / détection de coupure secteur (sauvegarde en FRAM) |
| RTC + VBATT | Horloge |
| ADC unité 1 | Surveillance des alimentations de la carte (24 V, 5 V, 3,3 V), température |

### 3.3 Alimentation de la carte CPU

| Étage | Composant | Rôle |
|---|---|---|
| Entrée | Bornier **24 V AC/DC**, pont redresseur, SMBJ33A, fusible réarmable, filtre de mode commun | Alimentation courante en GTC. Le 230 V reste hors carte, sur une alimentation rail DIN du commerce (ex. Mean Well HDR-30-24) |
| 24 V → 5 V | Buck synchrone TI **LMR36510** (65 V, 1 A, HSOIC-8) | 3,3 V, +3.3VA, CAN. Le LMR36015 n'existe qu'en VQFN-HR 2 × 3 mm, sans empreinte KiCad (décision du 28/11/2026) |
| 5 V → 3,3 V | Buck TI **TPS62A02** (2 A, SOT-563, même brochage que le TPS62A01) | Logique, microcontrôleur, RS-485 isolées : jusqu'à 0,8 A, d'où 2 A au lieu de 1 A |
| 3,3 V analogique | LDO faible bruit TI **TPS7A2033** | AVCC0 / VREFH du RA8D1, capteur de température |
| Coupure 24 V | Superviseur TI **TPS3808G01**, seuil 17,9 V | PWR_FAIL# sur IRQ1 : sauvegarde FRAM pendant ~6 ms (réservoir 100 µF) |
| Mise en route | Résistances de 0 Ω entre chaque régulateur et la carte | Contrôle de chaque rail avant d'alimenter le RA8D1 |
| Distribution | 24 V vers le bus de rail DIN (fusible réarmable 2 A) | Alimente les modules |
| Surveillance | Supervision de tension + mesure ADC + interruption de coupure secteur | Permet de sauver en FRAM avant extinction |

Le cœur du RA8D1 est alimenté par un régulateur interne (condensateurs de découplage du cœur à dimensionner selon le manuel matériel). Le micro fonctionne en 3,3 V unique, plus VBATT pour la RTC.

## 4. Modules d'E/S (bus CAN FD)

Chaque module comprend :
- un **petit microcontrôleur avec CAN FD** (ex. Renesas RA4E2 ou ST STM32G0B1, à choisir à la conception) ;
- une **adresse par roue codeuse** ;
- un **boîtier rail DIN de 22,5 ou 45 mm** avec connecteur de bus intégré (ex. Phoenix Contact ME-IO + T-BUS) ;
- des **borniers débrochables** ;
- des **LED** d'état par voie.

Le firmware des modules est mis à jour par la CPU avec des images **signées** (§6).

### 4.0 Protocole du bus et couche d'accès au matériel (réalisés)

Le logiciel correspondant est écrit et testé sur PC :

| Partie | Fichier | Rôle |
|---|---|---|
| Protocole | `src/hal/iobus/iobus_proto.*` | Identifiants, formats de trame, scellement CMAC, dérivation des clés |
| Crypto | `src/hal/iobus/aes_cmac.*` | AES-128 et AES-CMAC logiciels, validés sur les vecteurs FIPS-197 et RFC 4493. Remplacés par le RSIP sur la cible, même API |
| Maître (CPU) | `src/hal/iobus/iobus.*` | Plan des modules, répartition des voies, sessions, cycle, caches, diagnostic |
| HAL CPU | `src/hal/iobus/io_hal_iobus.c` | Implémente `io_hal.h` sur le bus : l'applicatif ne change pas |
| Repli | `src/hal/iobus/iobus_fallback.c` | État de chaque sortie si la CPU se tait (chauffage de secours) |
| Firmware module | `src/iomod/iomod.*` | Cœur portable des modules, le même code dans le module et dans la simulation |
| Portage RA8D1 | `port/ra8d1/iobus_port_ra8d1.c` | Pilote `r_canfdlite` du FSP, table de filtres, tâche 10 ms. Compile sans avertissement dans le projet RASC ; pas encore exécuté sur carte |

**Trames** (identifiant 11 bits = fonction × 128 + adresse) :

| Fonction | Sens | Contenu |
|---|---|---|
| IDENT_REQ | maître → module(s) | Demande d'identification (diffusion au démarrage du maître, adressée ensuite) |
| IDENT | module → maître | Type, version, nonce du module, n° de série (MAC clé de l'appareil) |
| CONFIG | maître → module | Nonce du maître, délai de repli, mode de chaque voie (type de sonde), repli de chaque sortie (MAC clé de session) |
| CONFIG_ACK | module → maître | Accusé de réception |
| OUTPUT | maître → module | Sorties ; sert aussi de trame de vie (chaque cycle de 100 ms) |
| INPUT | module → maître | Mesures (flottants + état), contacts et compteurs 16 bits, état réel des relais et des forçages |

**Sécurité** :
- chaque trame porte un compteur de fraîcheur et un **CMAC AES-128 tronqué à 32 bits** ;
- la clé de l'appareil est dérivée de la clé du site et de l'adresse, et injectée à l'appairage ;
- la clé de session est dérivée des deux nonces : chaque redémarrage ouvre une nouvelle session, donc une trame d'une session précédente est rejetée ;
- dans une session, le compteur doit croître strictement (anti-rejeu).

**Plan automatique** : le nombre minimal de modules est déduit de la configuration du site, dans l'ordre UI-8, DI-16, DO-8R, AO-8, aux adresses 1, 2, 3… Un plan peut aussi être imposé (`iobus_set_plan()`), par exemple pour garder des modules de réserve. Le plan de câblage borne par borne s'obtient avec `make cablage SITE=…`.

**Module absent** :
- ses entrées analogiques sont vues comme des sondes coupées et ses contacts comme ouverts : une sécurité NF déclenche, ce qui est le repli sûr ;
- l'alarme urgente « Module E/S absent » est levée ;
- la reprise est automatique (identification adressée chaque seconde).

**CPU muette** : au bout de 2 s, les modules appliquent les replis téléchargés. Ils les mémorisent et les appliquent même à une remise sous tension sans CPU.

**Charge du bus** : 2,4 % (6 modules) à 5,4 % (14 modules) au cycle de 100 ms, à 500 kbit/s / 2 Mbit/s.

### 4.1 UI-8 : 8 entrées universelles
- Schéma détaillé : `hw/UI8_SPEC.md` (calculs : `hw/calc/ui8_calc.py`, nomenclature : `hw/BOM_UI8.csv`) ; pilote `src/drivers/`.
- Types par voie : Pt1000, Pt100 (2 fils), CTN 10 kΩ, 0-10 V, 4-20 mA, contact sec, résistance 0-2 kΩ. Couvre l'analyse Excel et la BOX WIT.
- **CAN** : TI **ADS124S08** (24 bits, 12 entrées, 2 sources de courant programmables, mesure ratiométrique).
- **Sondes résistives** : courant d'excitation de 250 µA et résistance de référence de 5,11 kΩ à 0,05 %, 5 ppm/K, avec retours en bus commun (aucun commutateur en série dans la mesure).
  - Un Pt1000 à 150 °C (1 573 Ω) donne 0,39 V, avec un auto-échauffement de 62 µW, négligeable.
  - Résolution : environ 0,001 K. Erreur dominée par la référence (±0,15 K à 100 °C), ramenée sous 0,1 K par un étalonnage en un point en production.
  - Câble : 2 fils de 10 m en 0,75 mm² ajoutent 0,12 K sur un Pt1000, mais 1,2 K sur un Pt100. Le Pt100 3 fils n'est pas proposé sur l'UI-8 (faute d'entrées sur l'ADC) : la compensation de câble est paramétrable (`r_lead`), et une variante UI-4P est possible.
- **4-20 mA** : shunt de 100 Ω commuté par voie (2 V à 20 mA), alimentation 24 V des capteurs 2 fils protégée par voie (fusible réarmable de 50 mA).
- **0-10 V** : pont diviseur 10 k / 3,32 k, impédance d'entrée 13,3 kΩ (suffisant pour des sorties de transmetteurs actives).
- **Protection** : chaque voie tient un 24 V AC ou DC branché par erreur (CTP série, TVS, diodes d'écrêtage), et ±8 kV de décharge électrostatique au contact.

### 4.2 DI-16 : 16 entrées tout-ou-rien et comptage
- Composant : TI **ISO1212** (entrées 24 V isolées conformes IEC 61131-2, limitation de courant, 2 voies par composant).
- Contacts secs alimentés par le 24 V du module ; polarité NO ou NF déclarée dans la configuration.
- Comptage d'impulsions jusqu'à 100 Hz (impulsions S0 des compteurs, durée ≥ 30 ms), avec horodatage dans le module.

### 4.3 DO-8R : 8 sorties relais
- Relais 6 A / 250 V AC à isolation renforcée (ex. Finder 34.51 ou Omron G5Q), commandés par un TI **TPL7407L**.
- **Commutateur de forçage 0/Auto/1 par sortie**, comme sur la BOX WIT. La position est **lue par le module** : l'ECU signale « forçage manuel actif » et ne croit pas commander une sortie forcée.
- Distances d'isolement (lignes de fuite) d'au moins 8 mm entre bobine et contacts (isolation renforcée, 230 V). Varistances en option sur les borniers.
- Pompes : Magna3 directement. Au-delà de 2 A inductifs, passer par un contacteur.

### 4.4 AO-8 : 8 sorties 0-10 V
- CNA ADI **AD5676** (16 bits, 8 voies), puis un ampli opérationnel de gain 2 alimenté en 15 V (dérivé du 24 V).
- Débit jusqu'à 10 mA (vannes, ventilateurs EC). Protection contre court-circuit et 24 V permanent (résistance série + TVS). Retour de mesure de chaque sortie sur l'ADC du module, pour diagnostic.
- Option 4-20 mA par voie avec ADI **XTR111**.

### 4.5 Modules pour la climatisation (évolution)
- **FCU-4** : 4 ventilo-convecteurs par module. Pour chacun :
  - vitesse 3 vitesses par relais, ou ventilateur EC en 0-10 V ;
  - 2 sorties triac 24 V AC (vannes chaud/froid, 2 ou 4 tubes) ;
  - sonde CTN de reprise ;
  - contact de fenêtre.
- **TR-8** : 8 triacs 24 V AC à passage par zéro (ex. MOC3063 + BT134), pour les têtes thermiques des zones de plancher et des plafonds rafraîchissants.
- **Unités d'ambiance** : sonde, réglage de consigne, présence, et **sonde de point de rosée** pour les plafonds froids. Elles se raccordent sur RS485 Modbus (port terrain), ce qui évite un module par local.
- **Climatisation VRV/VRF** : par passerelle Modbus ou BACnet du constructeur, sur RS485 ou Ethernet, sans E/S dédiées.

## 5. Contraintes générales

| Sujet | Exigence |
|---|---|
| Températures | Fonctionnement 0 à +55 °C en armoire, stockage −25 à +70 °C, composants de classe industrielle (−40/+85 °C) |
| Compatibilité électromagnétique | Immunité EN IEC 61000-6-2 (industriel) : ESD ±8 kV air / ±4 kV contact, transitoires ±2 kV, surtension ±1 kV sur l'alimentation et les lignes longues ; émission EN IEC 61000-6-3 |
| Sécurité électrique | EN 60730-1 (régulateurs automatiques) ; isolation renforcée 230 V / TBTS sur les relais ; vernis de tropicalisation en option (chaufferies humides) |
| Boîtiers | Rail DIN, IP20 en armoire ; borniers débrochables repérés ; marquage des voies conforme à la liste des points générée |
| Fiabilité | Pas de condensateur électrolytique sur les chemins critiques (préférer céramique ou polymère) ; FRAM à la place de l'EEPROM ; MTBF à calculer (IEC 61709) |

## 6. Architecture de cybersécurité

| Couche | Mesure | Matériel ou logiciel |
|---|---|---|
| Racine de confiance | Premier chargeur immuable en ROM, clés en OTP, compteurs anti-retour arrière | RA8D1 (RSIP-E51A ; certification PSA à vérifier) |
| Démarrage sécurisé | MCUboot : vérification de signature ECDSA P-256 de chaque image, schéma A/B avec retour automatique | Images en Flash OSPI, **chiffrées** (DOTF) |
| Isolement | TrustZone : partition sécurisée TF-M (crypto, clés, stockage protégé, attestation) / partition applicative | RA8D1 |
| Identité | Clé privée unique par appareil, jamais exportable, certificat d'usine | RSIP-E51A ou élément sécurisé |
| Communications | TLS 1.3 (HTTPS, MQTT, Modbus/TLS), **BACnet/SC**, authentification mutuelle ; Modbus RTU limité au port RS485 local | Crypto matérielle |
| Bus interne | Trames CAN FD des modules authentifiées (CMAC, clé de session au démarrage), mises à jour des modules signées | Modules |
| Accès | Comptes à rôles (exploitant, maintenance, intégrateur), mots de passe uniques par appareil, pas de compte par défaut | Firmware |
| Débogage | Verrouillé en production, ou réouvert par authentification à certificat | RA8D1 |
| Intrusion physique | Contact d'ouverture du boîtier, journalisation, effacement des clés en option | RA8D1 |
| Traçabilité | Journal de sécurité horodaté en FRAM, export syslog/TLS | Firmware |
| Cycle de vie | Nomenclature logicielle (SBOM), gestion des vulnérabilités, mises à jour de sécurité sur toute la durée de support | Processus IEC 62443-4-1 |

**Cible normative** :
- **IEC 62443-4-2 SL2** pour le composant ;
- **CRA** : obligations principales au 11/12/2027, signalement des vulnérabilités exploitées dès le 11/09/2026 ;
- **EN 18031-1** si un module radio est intégré (directive RED déléguée, en vigueur).

Le RA8D1 et l'élément sécurisé couvrent la partie matérielle. Le reste relève du processus de développement : modélisation des menaces, revues, tests d'intrusion, SBOM.

Côté firmware, l'actuel `ecu_step_1s()` tourne dans la partition non sécurisée. Seuls les services crypto et clés passent par l'API PSA de TF-M.

## 7. Préparation de la climatisation multi-locaux

**Matériel** : les modules FCU-4 et TR-8, les unités d'ambiance RS485 et les passerelles VRV décrits au §4.5. Aucune refonte de la CPU n'est nécessaire.

**Logiciel**, dans la continuité de l'architecture actuelle :
- **Groupe de froid** : nouveau type de générateur (groupe froid, PAC réversible), avec consigne d'eau glacée, cascade et anti-court-cycle déjà existants.
- **Objet « zone »** : comme un circuit, mais avec PI sur l'ambiance, mode chaud/froid (bascule automatique ou par saison), zone neutre, présence, fenêtre.
- **Protection contre la condensation** : limite de la température d'eau froide d'après le point de rosée.
- **Délestage et optimisation** : la puissance du Cortex-M85 (Helium) permet une commande prédictive des zones, à partir des modèles 1R1C déjà identifiés par l'ECU.
- **Mémoire** : 32 zones tiennent dans la projection du §1.1, avec environ 30 % de RAM libre.

## 8. Nomenclature estimée

Estimations par lot de 100, à confirmer par devis. Le détail est dans `hw/BOM_cpu.csv` et `hw/BOM_modules.csv`.

| Ensemble | Composants | Avec circuit imprimé, boîtier, assemblage |
|---|---|---|
| Carte CPU (sans options) | ~67 € (+ circuit imprimé et boîtier : ~85 €) | ~140 € |
| Options CPU : élément sécurisé, LTE-M, M-Bus | +3 € / +18 € / +40 € (convertisseur du commerce) | |
| UI-8 | ~35 € | ~70 € |
| DI-16 | ~27 € | ~55 € |
| DO-8R | ~40 € | ~75 € |
| AO-8 | ~32 € | ~60 € |
| **Transvaal** (CPU + 2 UI-8, 1 DI-16, 2 DO-8R, 1 AO-8) | | **~550 €** |
| **Démo** (CPU + 5 UI-8, 3 DI-16, 5 DO-8R, 1 AO-8) | | **~1 100 €** |

Les prix des modules incluent la partie commune (microcontrôleur, CAN FD, alimentation, boîtier : environ 14,5 €).

Pour comparaison, une BOX WIT de base couvre 8 AI, 9 DI, 8 DO et 4 AO, sans le dimensionnement cybersécurité.

## 9. Plan de réalisation

Réalisé :
- firmware complet, testé sur PC : tests unitaires et simulation de 14 jours, en E/S directes et à travers le bus ;
- configuration FSP du RA8D1 (brochage, horloges, SDRAM, pilotes) validée dans RASC ; firmware compilé pour la cible sans erreur ni avertissement ;
- coffret V7 : CAO, visionneuse 3D, kit d'impression du prototype.

À venir (décision du 29/10/2026 : directement les cartes définitives, sans kit d'évaluation) :
1. **Commandes de la semaine 1** (`doc/COMMANDE_S1.md`) : l'écran 7" en premier (délai pouvant atteindre 18 semaines), câble de console, matériel d'impression du coffret, coffret d'essai 230 V générique.
2. **Schémas puis routage** des cartes sous **KiCad** (décision du 28/11/2026 ; version 10.0.8 installée), dans l'ordre CPU (avec la façade), entrées TBTS, puissance. Les cartes sont conçues pour la mise en route : points de test, résistances de 0 Ω entre les blocs, SWD + SWO, console série, LED d'état, montage par étapes de la carte TBTS.
3. **Débogage** : émulateur Renesas E2 Lite commandé (décision du 28/11/2026 ; TRACE32 n'est installé que pour le HC12/S12).
4. **Prototypes** selon `doc/PLAN_ESSAIS.md` : premier démarrage du firmware sur la carte CPU, essais fonctionnels sur le simulateur de chaufferie (le modèle `sim/` se pilote comme un banc HIL), pré-essais CEM. Un deuxième jet de carte est possible.
5. **Sécurité** : modèle de menaces, réglages TF-M et MCUboot, injection des clés en production, audit, test d'intrusion.
6. **Présérie** sur la chaufferie Transvaal, en parallèle de l'existant si possible, puis certification CE (CEM, sécurité électrique, radio si présente) et dossier CRA.

## 10. Points à confirmer

- Références exactes, disponibilité et prix : RA8D1 R7FA8D1AHECBD (fréquence maximale de 400 ou 480 MHz selon la référence, niveau de certification PSA/SESIP), IS42S16160J, MX25LM51245G, ADS124S08, ISO1212, AD5676.
- Synchronisations de l'écran Newhaven NHD-7.0-800480AF et pilote tactile FT5426 pour LVGL.
- Commandes OPI de la Flash Macronix (réglées dans le FSP, à vérifier sur la fiche).
- Co-processeur de la carte TBTS : RA4E2 décidé le 31/10/2026 (`hw/COFFRET_SPEC.md`) ; à confirmer pour les modules d'extension.
- Convertisseur M-Bus maître (produit du commerce ou conception dédiée selon EN 13757-2).
- Plan de certification CE et laboratoire d'essais CEM.
