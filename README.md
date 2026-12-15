# ECU Chaufferie — régulation configurable de chauffage et d'ECS

Firmware C d'un régulateur de chaufferie. L'installation est **décrite par une configuration** et peut comporter :
- N bâtiments (circuits à radiateurs, plancher, ventilo-convecteurs ou aérothermes, avec vanne 0-10 V, vanne 3 points ou en direct) ;
- N générateurs de tout type (gaz à condensation ou standard, fioul, biomasse, PAC, électrique, sous-station), commandés en consigne, en puissance, en tout-ou-rien ou à 2 allures ;
- N ballons (primaire avec préparateur, ou ballon ECS à échangeur) ;
- N pompes, sécurités et compteurs.

Les voies d'E/S sont allouées automatiquement et la liste des points est générée.

## Fonctions
- **Cascade de production** par groupe :
  - priorités (rang d'appel), permutation des générateurs de même rang ;
  - étagement sur la température du collecteur, temps mini de marche et d'arrêt ;
  - relève sur défaut ou consignation ;
  - bivalence PAC, protection de retour froid.
- **Loi d'eau par circuit** :
  - programme horaire, PI de vanne avec auto-réglage au relais ;
  - influence d'ambiance, tout-ou-rien sur l'ambiance pour les circuits directs.
- **Identification automatique du modèle thermique** de chaque bâtiment, à débit constant ou variable :
  - courbe de chauffe calculée ;
  - relance prédictive.
- **ECS** :
  - charge avec pré-charge sur la sonde basse, priorité ECS ;
  - anti-légionellose, bouclage, appoint électrique.
- **Sécurités ciblées** (tout, un groupe, ou une liste de générateurs), pressions, alarmes par objet.
- **Comptage** multi-énergies, DJU, Modbus RTU par blocs d'objets.

## Arborescence
```
src/ecu_types.h        capacités MAX_* et types communs
src/hal/io_hal.h       interface matérielle (voies numérotées)
src/hal/iobus/         HAL sur bus CAN FD : maître, protocole authentifié (AES-CMAC),
                       répartition des voies, replis
src/iomod/             cœur du firmware des modules d'E/S (UI-8, DI-16, DO-8R, AO-8)
src/drivers/           ADS124S08 et frontal UI-8 (mesures, défauts, étalonnage)
port/ra8d1/            portage CPU sur RA8D1 (FSP 6.6.0, FreeRTOS) : configuration RASC validée,
                       compilation vérifiée (voir fsp_ra8d1/LISEZ_MOI.md)
port/ra8m1/            ancien portage sur RA8M1 (historique, remplacé par port/ra8d1)
port/module_ek/        émulateur de module UI-8 sur EK-RA8M1 (historique : plus de kit d'évaluation)
src/app/installation.* description de l'installation, API inst_add_*, validation
src/app/               ecu, generator (cascade), circuit, dhw, safety, pump_pair,
                       sensors, control, ident, metering, alarms, params, io
src/com/modbus.c       esclave Modbus RTU
cfg/                   configurations de site : site_transvaal.c, site_demo.c
sim/                   HAL PC, modèle thermique générique, sites simulables
test/                  tests unitaires
doc/ARCHITECTURE.md    modèle, stratégies, mémoire, Modbus, validation
doc/HARDWARE.md        microcontrôleur, carte CPU, modules d'E/S, cybersécurité, nomenclature
doc/COMMANDE_S1.md     commande de la semaine 1 (outils, coffret d'essai, prototypes des cartes)
doc/MAQUETTE.md        maquette sur cartes d'évaluation (abandonnée le 29/10/2026, historique)
doc/PLAN_ESSAIS.md     mise sous tension, précision, pré-CEM, production
hw/                    COFFRET_SPEC.md (produit : coffret intégré), UI8_SPEC.md (frontal),
                       BROCHAGE_RA8D1.md, nomenclatures (CSV), calc/, cao/ (coffret V4 à V7),
                       kicad/ (projets KiCad des cartes, bibliothèque RA8D1)
```

## Compiler et lancer (PC)
```
mingw32-make                      # ou make sous Linux
mingw32-make test                 # tests unitaires (E/S directes, bus, frontal UI-8)
mingw32-make run SITE=transvaal   # simulation 14 jours (ou SITE=demo)
mingw32-make runbus SITE=demo     # idem à travers le bus CAN FD et les modules simulés
mingw32-make io SITE=demo         # liste des points d'E/S du site
mingw32-make cablage SITE=demo    # plan des modules et plan de câblage borne par borne
mingw32-make runbox SITE=demo     # produit « coffret » : E/S intégrées + modules d'extension
mingw32-make cablagebox SITE=demo # plan de câblage du coffret et de l'extension
build/ecu_sim.exe demo build/demo.csv 21 var sans 19.8
    # site, CSV, jours, débit variable/constant, débit mesuré ou non, robinets
```

Pour décrire un nouveau site, voir `doc/ARCHITECTURE.md` §2. Le matériel (microcontrôleur Renesas RA8D1, carte CPU, modules d'E/S, cybersécurité, nomenclature) est spécifié dans `doc/HARDWARE.md` et `hw/`.

## État du projet (décembre 2026)

- **Firmware** : complet et testé sur PC (`make test` : 266 + 149 + 43 vérifications, 0 échec). Compilé pour le RA8D1 sans erreur ni avertissement, **pas encore exécuté sur carte**.
- **Matériel** : microcontrôleur RA8D1 R7FA8D1AHECBD (BGA-224) retenu, brochage et configuration FSP figés.
  - **Cartes** : schémas et circuits imprimés faits pour les quatre cartes (CPU 6 couches, façade, TBTS, puissance), DRC et ERC sans erreur. Détail : `hw/kicad/README.md`.
  - **Coffret V7** : CAO avec les cartes réelles, le câblage 230 V et les nappes de l'écran. Contrôles d'interférence et de distance 230 V / TBTS passés. Kit d'impression prêt.
  - **Reste avant fabrication** : longueurs SDRAM et OSPI de la CPU, références des composants passifs, fichiers de fabrication (Gerber, perçage, implantation).
- **Décision du 29/10/2026** : pas de kit d'évaluation, directement les cartes définitives (CPU, façade, TBTS, puissance).
- **Prochaines étapes** : commander l'écran 7" (long délai), finir les cartes et sortir les fichiers de fabrication, vérifier la sonde TRACE32 sur le RA8D1, prototypes selon `doc/PLAN_ESSAIS.md`. Détail : `doc/HARDWARE.md` §9 et `doc/COMMANDE_S1.md`.
