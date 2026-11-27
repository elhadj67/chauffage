# Commande de la semaine 1 : outils, échantillons et prototypes des cartes

Le détail ligne par ligne, avec quantités, prix et origine des prix, est dans `hw/COMMANDE_S1.csv` (s'ouvre dans Excel, séparateur « ; »).

Prix relevés en octobre 2026 sur les sites des distributeurs, ou estimés quand aucun prix n'était affiché. **Toutes les lignes sont à revérifier au moment de commander** (prix, stock, TVA, frais de port, devise).

## Budget

| Lot | Contenu | Montant HT |
|---|---|---|
| A | Outils : **émulateur Renesas E2 Lite**, adaptateur de console USB-série (CP2102), câble CAN. Le PCAN-USB FD est déjà disponible. | ~110 € |
| B | Composants clés et coffret d'essai sous tension : coffret IP65 générique avec plaque, écran 7″, AC/DC, relais, borniers, presse-étoupes | ~255 € |
| C | *(supprimé : carte d'adaptation UI-2 et montage de référence)* | — |
| D | Capteurs et moyens d'essai : sondes, résistances 0,1 %, transmetteur 4-20 mA, transformateur 24 V AC, RS-485 | ~145 € |
| E | Prototype imprimé du coffret V7 : PETG, inserts, visserie, pions, axes, réglettes aluminium, vitre, joints, embase USB-C, colle | ~150 € |
| F | **Prototypes des cartes définitives** : CPU, façade, entrées TBTS, puissance. Circuits imprimés, assemblage, composants, radiographie du BGA. **Ordre de grandeur, à chiffrer après les schémas.** | ~1 210 € |
| **Total** | | **~1 870 € HT** |

Le lot F est la principale marge restante : un devis chez un fabricant qui assemble et radiographie les BGA en interne (JLCPCB, PCBWay), avec 2 cartes CPU assemblées au lieu de 3, pourrait le ramener vers 700 à 800 €, soit un total d'environ **1 400 € HT**. Devis à demander après le routage.

Ne sont pas comptés :
- le multimètre 6½ digits et l'alimentation de laboratoire, supposés disponibles au labo ;
- un fer à inserts, environ 20 € si tu n'en as pas.

## Par où commencer

1. **Commander l'écran 7″** sans attendre : DigiKey annonce 18 semaines de délai fabricant quand il n'y a pas de stock.
2. **Concevoir les cartes** (schémas puis routage), dans l'ordre CPU, TBTS, puissance. Le lot F se commande à la fin du routage, sur devis de l'assembleur.
3. **Lot A avant l'arrivée des cartes** : l'E2 Lite et le câble de console sont indispensables à la première mise sous tension. Sans kit, c'est la seule sonde capable de programmer la carte CPU.
3. **Lot E dès que possible**, pour commencer à imprimer :
   - d'abord le PETG et les inserts courts, pour imprimer les calibres de bossage et choisir le diamètre de perçage ;
   - ensuite la vitre, les réglettes et les joints.
4. **Coffret d'essai 230 V** : coffret IP65 générique en polycarbonate, avec plaque de montage (le Fibox n'est plus imposé).

## Changements par rapport au dossier

- **Réduction des coûts (28/11/2026)**, sans perte pour les essais : environ −200 € sur les lots A, B et D.
  - Coffret d'essai : coffret IP65 générique en polycarbonate avec plaque (55 €) au lieu du Fibox CAB PC 304018 T et de sa plaque EKIV 43 (95 €). Il doit rester isolant et adapté au 230 V.
  - Une seule alimentation IRM-60-24 au lieu de deux ; relais Finder de comparaison supprimés (l'Omron G2RL-1A-E est retenu).
  - Résistances à 0,1 % (2 € pièce), relevées au multimètre 6½ digits du labo, au lieu d'étalons à 0,01 % (15 € pièce) : le multimètre sert de référence pour l'étalonnage.
  - Transmetteur de pression générique 0-10 bar (25 € au lieu de 60 €).
  - Convertisseur USB-RS-485 non isolé côté PC (8 € au lieu de 30 €) et adaptateur de console CP2102 (6 € au lieu de 20 €).
  - Conservés : E2 Lite, relais Omron, écran Newhaven (n'en changer que si on change aussi l'écran de série), matériel d'impression.

- **Décision du 29/10/2026 : aucun kit d'évaluation, directement les cartes définitives.**
  - Sont supprimés : l'EK-RA8D1, l'EK-RA8M1, l'ADS124S08EVM, la carte UI-2 et le montage de référence de l'ADC. La maquette décrite dans `doc/MAQUETTE.md` est abandonnée.
  - Les essais se font directement sur les prototypes, selon `doc/PLAN_ESSAIS.md`.
  - Conséquences acceptées :
    - le firmware ne tourne pour la première fois qu'à l'arrivée de la carte CPU ;
    - une panne au démarrage peut venir du BGA, de l'alimentation, de l'horloge ou de la configuration, sans carte de référence pour comparer ;
    - un deuxième jet de carte est possible.
  - Pour limiter ces risques, les cartes sont conçues pour faciliter leur mise en route :
    - points de test sur chaque alimentation ;
    - résistances de 0 Ω entre les blocs ;
    - connecteur SWD et trace, console série, LED d'état ;
    - options de montage par étapes sur la carte TBTS (ADC seul, puis frontal, puis protections).
- **Débogage (décision du 28/11/2026)** : sans kit, il n'y a plus de débogueur intégré. **L'émulateur Renesas E2 Lite est commandé** (~80 €) : il gère le RA8D1 et le co-processeur RA4E2, avec e2 studio et RFP. Raison : sur ce poste, TRACE32 (R.2025.02) n'est installé que pour la famille HC12/S12 (`t32m12.exe` seul, pas de `t32marm.exe`), et la licence du câble Lauterbach disponible vise probablement le S12. TRACE32 ne reste une option que si les trois points suivants sont confirmés :
  - la licence couvre le **Cortex-M**, et la version de TRACE32 gère le **Cortex-M85 / RA8D1**. La programmation de la Flash interne du RA8 dépend de la version ;
  - le co-processeur choisi (RA4E2 Cortex-M33, ou STM32G0B1 Cortex-M0+) est lui aussi géré ;
  - le câble ou l'adaptateur vers le connecteur Cortex Debug de la carte est disponible.
  
  Sur la carte, prévoir le connecteur standard **Cortex Debug à 10 broches au pas de 1,27 mm** (SWD + SWO), utilisable par l'E2 Lite (avec son adaptateur 10 broches), une sonde J-Link ou TRACE32. La trace ETM parallèle n'est pas possible : ses broches sont aussi les adresses de la SDRAM (voir `hw/BROCHAGE_RA8D1.md`, point 7).
- **PCAN-USB FD déjà disponible (−330 €)** : la ligne est conservée dans le CSV avec une quantité de 0.

- **Coffret : prototype imprimé du coffret sur mesure V7 (380 × 280 × 160 mm)**, au lieu d'une maquette dans un coffret du commerce. Il est imprimé avec le kit `doc/imprimante_3d/KIT_IMPRESSION_FLASHFORGE_ADVENTURER_5M_PRO_V7.zip`, et son matériel fait l'objet du **lot E**.
  - La face avant pivotante Fibox FP A 43 et ses charnières sont **retirées** de la commande : le panneau du V7 joue ce rôle.
  - Un coffret IP65 du commerce (générique depuis le 28/11/2026, au lieu du Fibox CAB PC 304018 T) et sa plaque de montage servent de **coffret d'essai sous tension**. **Un boîtier imprimé ne doit jamais être alimenté en 230 V.** Les essais d'échauffement de l'alimentation et de commutation des relais se font dans ce coffret.
- **Écran** : la référence trouvée, Newhaven NHD-7.0-800480AF-ASXP-CTP, utilise un contrôleur tactile **FT5426** (et non GT911). Elle donne 850 cd/m² et mesure 165 × 104 × 5,25 mm. Le pilote tactile LVGL est à adapter.
- **RA8D1 retenu : R7FA8D1AHECBD** (BGA-224, sans MIPI, 2 Mo de Flash). Le LQFP-176 est abandonné : ses broches d'écran sont partagées avec celles de la SDRAM (voir `hw/COFFRET_SPEC.md` §4.1). La fréquence maximale annoncée pour les références de cette famille (400 ou 480 MHz) est à lever dans la datasheet. Le microcontrôleur n'est pas à commander maintenant : il le sera avec les prototypes, et l'assembleur devra contrôler les soudures du BGA par radiographie.
- **Relais** : l'Omron G2RL-1A-E est annoncé pour sa série avec plus de 8 mm d'isolement et 10 kV de tenue aux chocs entre bobine et contacts. C'est le candidat principal. Le Finder 40.31 sert de comparaison.

## À confirmer avant de commander

- Codes article exacts des borniers Phoenix Contact (fiches et embases).
- Coffret d'essai générique : dimensions intérieures suffisantes pour la carte de puissance et l'alimentation, plaque de montage fournie ou non.
- Référence des inserts M3 courts : longueur ≤ 4 mm et Ø extérieur 4,5 à 5 mm. Le perçage définitif sera choisi avec les calibres du kit d'impression.
- Embase USB-C étanche : choisir un modèle dont la découpe passe dans la zone prévue sur le panneau, autour de (150, −100), et la reporter dans la CAO.
- Tension de bobine des relais : 24 V DC, ce qui suppose un rail 24 V sur la carte de puissance.
