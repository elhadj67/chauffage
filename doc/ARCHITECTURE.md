# ECU Chaufferie — Dossier d'architecture (version configurable)

Ce firmware de régulation de chaufferie n'est figé sur aucune installation. Une **configuration de site** décrit les équipements :
- N bâtiments (circuits) ;
- N générateurs de tout type ;
- N ballons ;
- N pompes, sécurités et compteurs.

L'ECU s'adapte à cette description, alloue ses voies d'E/S et génère la liste des points.

Deux sites sont fournis :

| Site | Description | Objets | E/S |
|---|---|---|---|
| `transvaal` | Chaufferie gaz du 20-28 rue du Transvaal (schéma EXE du 28/02/2024) | 1 chaudière, 2 circuits, 1 ballon primaire | 14 AI, 15 DI, 12 DO, 3 AO |
| `demo` | Groupe scolaire multi-énergies | 2 groupes de production, 6 générateurs de 5 types, 5 circuits de 4 types d'émetteurs, 2 ballons de 2 types, 4 sécurités, 6 compteurs | 38 AI, 35 DI, 33 DO, 7 AO |

Sources du projet :
- schéma EXE Transvaal ;
- analyse Excel PRJ_REG_CHF ;
- notices Baelz µClimatron 6164B, Baelz 6200 et NPM 6490/6590 ;
- fiche WIT BOX Chaufferie REDY.

---

## 1. Modèle de l'installation

```
               sonde extérieure           sécurités (N)    pressions (N)    compteurs (N)
                      |
   groupe de production g  (collecteur : sonde départ + retour, consigne maxi)
     ├── générateur 1..N   type : gaz condensation | gaz standard | fioul | biomasse |
     │                            PAC | électrique | sous-station
     │                     commande : consigne 0-10 V | puissance 0-10 V | TOR | 2 allures
     │                     rang d'appel, temps mini, départ maxi, retour mini, pompe propre
     ├── circuit 1..N      émetteurs : radiateurs | plancher | ventilo | aérothermes
     │                     vanne : 0-10 V | 3 points | aucune (circuit direct)
     │                     pompe simple/double, programme horaire, ambiance (filaire/radio),
     │                     débit (débitmètre / pompe communicante)
     └── ECS 1..N          ballon primaire + préparateur | ballon ECS à échangeur
                           pompe de charge, bouclage, appoint électrique
```

Capacités (dans `src/ecu_types.h`, mémoire statique sans allocation dynamique) :

| Élément | Maximum |
|---|---|
| Groupes de production | 4 |
| Générateurs | 8 |
| Circuits | 12 |
| Productions d'ECS | 4 |
| Pompes | 32 |
| Sécurités | 16 |
| Capteurs de pression | 4 |
| Compteurs | 8 |
| Programmes horaires | 8 |
| Voies d'E/S | 64 AI, 64 DI, 64 DO, 32 AO |

Ces valeurs se modifient à la recompilation. Un dépassement est détecté par la validation de la configuration.

## 2. Décrire un site

Un site est une fonction C (`cfg/site_*.c`) qui appelle l'API de `src/app/installation.h`. Chaque `inst_add_*()` crée l'objet **et ses voies d'E/S**, et applique des réglages par défaut adaptés au type d'équipement. Exemple tiré du site Transvaal :

```c
inst_init(in, "Transvaal 20-28 (Paris 20e)");
inst_set_outdoor(in);
uint8_t g = inst_add_group(in, "Chaufferie");
inst_add_gen(in, "Varmax 320", GEN_GAZ_COND, GEN_CMD_CONSIGNE, g, 312.0f, false);
inst_add_circuit(in, "Bat A", g, EMIT_RADIATEUR, ACT_0_10V, sched_a, false, false);
inst_add_dhw(in, "ECS Corprimo", DHW_PRIMAIRE, g, true /*bouclage*/, false);
inst_add_safety(in, "Manque d'eau", true /*NF*/, SAF_TOUT, 0, 0, true /*urgent*/);
inst_add_meter(in, "Gaz", MTR_GAZ, 0.01f /*m3/imp*/, 11.2f /*kWh/m3*/, 0.0f);
inst_set_alarm_output(in);
```

Les champs peuvent être ajustés après création, par exemple `in->gen[pac].t_ext_min = -5.0f;`.

**Pour ajouter un site** :
1. Copier un fichier `cfg/site_*.c` et décrire les équipements.
2. Déclarer la fonction dans `cfg/sites.h`.
3. Pour la simulation, ajouter une entrée dans `sim/sim_sites.c` : déperditions des bâtiments, ballons, scénario de défauts.

**Liste des points** : `ecu_sim <site> --io` (ou `make io SITE=demo`) imprime le détail des objets et chaque voie AI, DI, DO et AO, avec son nom, son type de sonde et sa polarité NO/NF. C'est la base du câblage et de la GTB.

**Validation** : au démarrage, `ecu_init()` appelle `inst_check()`, qui vérifie notamment :
- les références (groupe, pompe, programme horaire) ;
- les sorties de commande cohérentes avec le type de commande ;
- que chaque groupe a au moins un générateur ;
- qu'aucun circuit ne dépasse la consigne maxi de son groupe ;
- la cohérence des réglages ;
- qu'aucune capacité n'est dépassée.

Si la configuration est incohérente, l'ECU reste **en repli sûr** : sorties au repos, défaut général actif, cause disponible par `ecu_config_error()`. Toute écriture Modbus qui rendrait la configuration incohérente est refusée.

Sur la cible, la configuration (`g_inst`, `g_par`) est relue en NVM au démarrage. Elle est écrite par l'outil de mise en service ou compilée avec le firmware.

## 3. Stratégies de régulation

### 3.1 Circuits de chauffage (`circuit.c`)
- **Consigne de départ** : `courbe(T ext) + k_shift × (T amb consigne − 20)`.
  - La courbe a 5 points, comme sur le Baelz 6164B.
  - Valeurs par défaut selon le type d'émetteur (−7 °C de base, 20 °C d'ambiance) :

    | Émetteurs | Régime nominal | n | Sécurité |
    |---|---|---|---|
    | Radiateurs | 75/60 | 1,3 | 90 °C |
    | Plancher chauffant | 40/33 | 1,1 | 50 °C |
    | Ventilo-convecteurs | 60/50 | 1,0 | 80 °C |
    | Aérothermes | 80/60 | 1,0 | 95 °C |

- **Modes** : confort, réduit ou hors gel selon le programme hebdomadaire (3 plages par jour), avec forçage possible en Modbus. La coupure été se fait sur la moyenne 12 h de T ext ; le hors gel est maintenu sous 3 °C.
- **Vanne de mélange** : PI sur le départ, avec anti-emballement.
  - Le gain est adapté à l'écart collecteur − retour.
  - Commande en 0-10 V, ou en **3 points** : position estimée par intégration du temps de course, recalage en butée.
  - La limite d'ouverture est imposée par le groupe (priorité ECS, protection de retour froid).
- **Circuit direct** (sans vanne) : la consigne est demandée directement au groupe. Si l'ambiance est connue, la pompe est pilotée en **tout-ou-rien sur l'ambiance** (±0,3 K). En simulation, le gymnase à aérothermes passe de 22,9 °C à 19,6 °C.
- **Modes dégradés** :
  - sonde de départ HS : vanne à 30 % fixe ;
  - sonde T ext HS : 0 °C ;
  - surchauffe : vanne fermée, ou pompe arrêtée sur un circuit direct ;
  - écart de régulation > 10 K pendant 30 min : alarme.
- **Ambiance de référence**, au choix :
  - sonde filaire (`room_sensor = true` à la création) ;
  - valeur transmise par une passerelle radio ou la GTB (`ecu_set_room_temp()`, Modbus).
  - Elle sert à l'influence d'ambiance en confort, à la relance prédictive et à l'identification (§3.6).

### 3.2 Production : groupes et cascade (`generator.c`)
- **Consigne collecteur** : besoin maximal des circuits (+ marge du groupe pour les circuits à vanne) et des ballons du groupe, bornée par `t_max`.
- **Ordre d'appel** : rang croissant. Par défaut :

  | Rang | Générateurs |
  |---|---|
  | 0 | Biomasse, PAC, sous-station (base) |
  | 1 | Gaz |
  | 2 | Fioul (secours) |
  | 3 | Électrique (appoint) |

  Les générateurs de même rang sont **permutés** par tranches de `rotation_h` heures de marche.
- **Étagement** :
  - un générateur démarre dès qu'il y a un besoin ;
  - le suivant est enclenché si le collecteur reste sous consigne − bande (3 K) pendant `stage_up_s` (5 min) et que le PI du collecteur est saturé ;
  - le dernier appelé est déclenché si le collecteur reste au-dessus de consigne + bande pendant `stage_down_s` (10 min) ;
  - temps mini de marche et d'arrêt par générateur (biomasse : 2 h / 1 h).
- **Disponibilité** : un générateur est **retiré immédiatement** et relevé par le suivant s'il est :
  - en défaut ;
  - consigné pour maintenance (Modbus) ;
  - inhibé par une sécurité ;
  - privé de débit (pompe propre HS) ;
  - en surchauffe ;
  - **hors domaine** : PAC sous sa T ext mini (bivalence) ou consigne au-delà de son départ maxi.
- **Commande selon le type** :
  - consigne 0-10 V : le générateur module seul ;
  - puissance 0-10 V : PI du collecteur, borné au minimum de modulation ;
  - TOR : thermostat sur le collecteur ;
  - 2 allures : allure 2 si le collecteur reste sous consigne − 1 K pendant 2 min.
- **Protection de retour froid** (fioul, gaz standard, biomasse) :
  - assurée en premier lieu par la boucle propre du générateur : pompe de recyclage + vanne anti-condensation ;
  - si le retour mesuré reste sous le mini malgré tout, l'ECU limite progressivement les vannes des circuits du groupe (10 %/K, jusqu'à 20 %).
  - *Constaté en simulation* : une limitation systématique sans boucle propre affame tout le chauffage du groupe.
- **Alarmes du groupe** :
  - « production indisponible » (urgente) : besoin sans aucun générateur disponible ;
  - « production insuffisante » : cascade saturée et collecteur 10 K sous consigne pendant 30 min ;
  - le défaut d'un générateur seul est classé maintenance, puisque la cascade le relève.

### 3.3 Eau chaude sanitaire (`dhw.c`)

| | Ballon primaire + préparateur | Ballon ECS à échangeur |
|---|---|---|
| Stockage | Eau primaire à 65 °C | ECS elle-même à 60 °C |
| Démarrage de la charge | Haut < consigne − 5 K **ou** bas < consigne − 20 K | Haut < consigne − 5 K **ou** bas < consigne − 10 K |
| Arrêt | Bas ≥ consigne − 5 K | Bas ≥ consigne − 5 K |
| Choc légionelle | Ballon à 75 °C + demande au préparateur ; validé sur le retour de bouclage | Ballon à 70 °C, charge forcée jusqu'en bas ; validé sur la sonde basse |

- **Pré-charge sur la sonde basse** : le ballon est rechargé avant d'être épuisé, ce qui laisse au collecteur le temps de monter en température. Dans l'analyse Excel, « T bas ballon » active les pompes de charge. En simulation, sans pré-charge, l'ECS tombait à 44 °C en soirée ; avec, elle ne descend jamais sous 55 °C et le bouclage reste ≥ 51 °C.
- La pompe de charge n'est autorisée que si le collecteur est plus chaud que le bas du ballon de 5 K, pour ne pas déstocker.
- **Priorité ECS** : les vannes du groupe sont limitées à 50 % tant que le collecteur n'a pas atteint la consigne de charge.
- **Appoint électrique** (`resistance = true`) : utilisé seulement si le groupe n'a plus aucun générateur disponible.
- **Choc légionelle** hebdomadaire, réussi s'il tient 30 min au-dessus de 60 °C, sinon alarme au bout de 3 h.
- **Surveillance sanitaire** (arrêté du 30/11/2005) : bouclage < 50 °C pendant 30 min, départ > 65 °C pendant 5 min.

### 3.4 Pompes (`pump_pair.c`)
N pompes simples ou doubles :
- permutation sur défaut ;
- permutation toutes les 168 h de marche ;
- post-fonctionnement de 5 min ;
- dégommage de 30 s par tête après 24 h d'arrêt ;
- alarme urgente si toutes les têtes sont HS.

Une pompe propre de générateur HS rend ce générateur indisponible.

### 3.5 Sécurités et comptage (`safety.c`, `metering.c`)
- **Entrées de sécurité** (NF recommandé), chacune avec son action :

  | Action | Effet |
  |---|---|
  | `SAF_ALARME` | Report seul |
  | `SAF_TOUT` | Coupure de toute la production |
  | `SAF_GROUPE` | Coupure d'un groupe |
  | `SAF_GENERATEURS` | Coupure des générateurs d'un masque (une détection gaz ne coupe que les chaudières gaz : la biomasse et le fioul continuent) |

  Les coupures sont immédiates. **Elles doublent la chaîne câblée de chaque générateur sans la remplacer.**
- **Pressions** : alarmes basse et haute après 10 s.
- **Compteurs** (gaz, fioul, eau, électricité, chaleur) : totaux, consommation journalière, énergie en kWh, alarme de consommation excessive (fuite d'appoint).
- **DJU** en base 18.

### 3.6 Identification automatique du modèle thermique (`ident.c`)
Ce mécanisme s'applique à chaque circuit, sans changement par rapport à la version précédente sauf l'ajout du stockage dans l'émetteur.
- **Prérequis** : une ambiance de référence par bâtiment, éventuellement posée seulement pendant la mise en service.
- **Modèle émetteurs** : P = K·(Tm − Ti)^n.
- **Modèle bâtiment 1R1C** : P = UA·(Ti − Te) + C·dTi/dt − G.
  - Avec débit mesuré, on ajoute le terme **+ C_em·dTm/dt** : la dalle d'un plancher stocke de la chaleur, si bien que la puissance livrée par l'eau n'est pas celle émise dans la pièce.
  - Sans ce terme, le modèle du plancher simulé était refusé (R² = 0,78). Avec, il est valide (UA à +9 %).
- **Hydraulique apprise** : la courbe est calculée pour le débit nominal (robinets ouverts).
- **Deux modes**, choisis automatiquement : débit mesuré (modèle en kW) ou sans débit (unités relatives).
- **Usages** :
  - courbe calculée, appliquée progressivement (au plus 3 K par nuit) ;
  - relance prédictive ;
  - influence d'ambiance.
- **Limite** : un circuit direct en tout-ou-rien ne fournit pas assez d'heures à débit continu. Il n'est pas identifié, sans conséquence puisque son ambiance est tenue par le tout-ou-rien.
- **Auto-réglage des vannes par essai au relais** (Åström-Hägglund, PI de Tyreus-Luyben) :
  - l'essai est suspendu si les conditions se dégradent : débit, sonde, ou vanne limitée par la priorité ECS ou le retour froid ;
  - il est **relancé automatiquement** 30 min plus tard (2 fois maximum) ;
  - la cause d'échec est disponible en Modbus : conditions, délai, irrégulier, amplitude.

## 4. Matériel et mémoire

Le matériel est spécifié dans **[HARDWARE.md](HARDWARE.md)**. En résumé :

| Bloc | Choix |
|---|---|
| MCU | **Renesas RA8D1 R7FA8D1AHECBD** (BGA-224 ; Cortex-M85 480 MHz, 1 Mo de RAM, 2 Mo de Flash, TrustZone, contrôleur graphique pour l'écran 7"), dimensionné pour la cybersécurité et la climatisation multi-locaux. Il remplace le RA8M1 de l'étude initiale |
| Architecture | Coffret intégré (CPU, 16 AI, 16 DI, 12 relais, 4 AO, IHM : `hw/COFFRET_SPEC.md`) ; extension par modules d'E/S sur rail DIN reliés par un bus CAN FD : UI-8 (entrées universelles, ADS124S08), DI-16, DO-8R (relais avec forçage lu), AO-8 (0-10 V), et pour la climatisation FCU-4 et TR-8 |
| Communication | Ethernet (BACnet/SC, Modbus TCP-TLS, HTTPS, MQTT-TLS), 2× RS485 isolés, M-Bus et radio en option |
| NVM | FRAM 2 Mbit (configuration, modèles identifiés, compteurs, journal) + Flash octale 64 Mo (images A/B chiffrées) |

**Mémoire statique mesurée aux capacités maximales : 116 Ko.** Le détail :
- configuration : 11,9 Ko ;
- 12 circuits × 8,5 Ko : 101 Ko. L'historique d'identification (336 h) en représente 8,4 Ko par circuit ;
- le reste (générateurs, groupes, ballons, pompes, comptage, sécurités) : environ 3 Ko.

Avec la cybersécurité (TF-M, TLS, BACnet/SC) et 32 zones de climatisation, la projection atteint environ 690 Ko : d'où le choix d'un micro à 1 Mo de RAM (détail au §1 de HARDWARE.md). Sur un micro plus petit, réduire `MAX_CIRCUITS` à la taille du site ou `IDENT_NB_SAMPLES` à 168.

**Portage** : l'applicatif ne dépend que de `src/hal/io_hal.h`, avec des voies numérotées. Sur la cible, la HAL répartit les voies sur les modules du bus CAN FD.
1. Implémenter les 8 fonctions. `hal_ai_read(ch)` renvoie des ohms, des mA ou des V selon le type déclaré de la voie.
2. Appeler `ecu_step_1s()` chaque seconde.
3. Appeler `modbus_rtu_process()` sur chaque trame reçue.

## 5. Architecture logicielle

```
cfg/site_*.c ──> installation (g_inst) ──> inst_check()
                                             |
            +---------------- ecu.c (tâche 1 s) ----------------------------+
            | sondes -> sécurités -> T ext -> ECS[i] -> circuits[i]         |
            |        -> groupes[g] (cascade des générateurs) -> comptage    |
            |        -> alarmes -> défaut général                           |
            +---------------------------------------------------------------+
    sensors.c   safety.c   dhw.c   circuit.c ── ident.c   generator.c   metering.c
                                 \     |                     |
                                  pump_pair.c (N pompes)  control.c (PI, courbe, horaires)
    io.c (polarité, voies absentes)          alarms.c (catégorie x objet, journal)
    hal/io_hal.h (voies numérotées) <── hal_sim.c (E/S directes, PC)
                                    <── hal/iobus : maître CAN FD + modules d'E/S (cible, et PC avec modules simulés)
    com/modbus.c (blocs par objet)
```

Écrit en C99, sans allocation dynamique ni récursion. Les objets sont des tableaux dimensionnés par `MAX_*` et parcourus selon les compteurs de la configuration.

## 6. Table Modbus RTU

La table est organisée en blocs : l'adresse d'un registre vaut **base du bloc + n° d'objet × taille du bloc + décalage**. Les températures sont en 0,1 °C ; `0x8000` signale une valeur invalide.

**Input registers (FC04)**

| Adresse | Contenu |
|---|---|
| 0..63 | Voies AI : sondes en 0,1 °C ; 4-20 mA et 0-10 V en 0,01 unité |
| 100–110 | Nombre de groupes, générateurs, circuits, ECS, compteurs ; T ext ; T ext moyenne ; été ; DJU cumulés ; DJU de la veille ; défaut général |
| 120–143 / 150–173 | Mots d'alarmes mémorisées / actives (bit n = identifiant n), dont modules d'E/S absents et forçages manuels |
| 200 + 10·g | Groupe : consigne, T collecteur, demande %, nombre en marche, P engagée kW, P disponible kW, limite de vanne, bits indisponible/insuffisante |
| 300 + 20·i | Générateur : bits (marche, brûleur, allure 2, disponible, défaut, surchauffe, inhibé, retour froid, consigné), type, commande, rang, P nominale, charge %, T départ, T retour, démarrages (32 bits), heures (32 bits) |
| 500 + 50·i | Circuit : mode, consigne, vanne, bits pompes/relance/ambiance/débit, avance de relance, ambiance, débit, type d'émetteur, type de vanne, groupe. De +10 à +33 : modèle identifié (validité, n, mode, UA, τ, G, Ti, T de non-chauffage, R², courbe proposée ×5, essai au relais état + cause, nombre d'ajustements, K, C, besoin à −7 °C, variation de débit, Kp) |
| 1200 + 20·i | ECS : charge, consigne, état légionelle, priorité, T haut, T bas, T ECS, T bouclage, appoint, chocs réussis, type, groupe |
| 1300 + 10·i | Compteur : type, total ×10 (32 bits), jour ×10, veille ×10, énergie kWh (32 bits) |

**Holding registers (FC03 / 06 / 16)**

| Adresse | Paramètres |
|---|---|
| 0 | Seuil de non-chauffage |
| 99 | Acquittement des alarmes |
| 200 + 10·g | Marge, consigne maxi, bande d'étagement, temporisations d'enclenchement et de déclenchement, permutation (h) |
| 300 + 20·i | Mise hors service (consignation), rang, départ maxi, retour mini, modulation mini, T ext mini (PAC), temps mini de marche / d'arrêt |
| 500 + 50·i | Confort, réduit, mode forcé, courbe x0..x4 (+3) et y0..y4 (+8), correction automatique de la courbe (+13), influence d'ambiance, Kp, Ti, **ambiance de référence (+17)**, **débit (+18)**, lancement de l'essai au relais (+19), n nominal (+20) |
| 1200 + 20·i | Consigne du ballon, priorité ECS, jour et heure du choc légionelle, T légionelle |

## 7. Validation

- `make test` : **266 vérifications unitaires**. Elles couvrent :
  - les conversions Pt1000 et CTN ;
  - la courbe et les réglages par émetteur ;
  - le PI ;
  - les programmes horaires ;
  - la validation des configurations, y compris les configurations invalides et le repli sûr ;
  - les pompes simples et doubles ;
  - les défauts de sondes ;
  - **la cascade** : ordre d'appel, étagement, relève sur défaut, inhibition, déclenchement, temps mini, bivalence PAC, production indisponible ;
  - **les sécurités ciblées** ;
  - l'identification à débit variable, avec et sans débit mesuré ;
  - l'essai au relais, avec échec motivé et relance ;
  - la table Modbus par blocs.
- `make test` lance aussi **149 vérifications du bus d'E/S** (`test/test_iobus.c`) :
  - vecteurs officiels AES et CMAC ;
  - trames altérées, usurpées ou de mauvaise clé ;
  - plan automatique et répartition des voies, plans incohérents refusés ;
  - échange de bout en bout avec les modules simulés : sondes, 4-20 mA, contacts, relais, 0-10 V, compteurs passant de 65535 à 0, forçage manuel ;
  - repli des modules sur CPU muette, replis appliqués à la remise sous tension, reprise des sessions ;
  - module absent : sondes en défaut, sécurité NF déclenchée, alarmes, reprise, modules sains non perturbés ;
  - **attaques** : trame falsifiée, rejeu, trame d'une ancienne session, faux module, fausses entrées. Une contre-épreuve où le contrôle du MAC est désactivé fait échouer 7 de ces tests ;
  - **coffret intégré** (`hw/COFFRET_SPEC.md`) : plan de base (2 UI-8, DI-16, DO-8R, DO-4R, AO-4 aux adresses 1 à 6) complété par l'extension, échange sur les sorties du coffret et de l'extension, puis échange, repli et absence rejoués sur le coffret.
- `make test` lance enfin **43 vérifications du frontal UI-8** (`test/test_ui8.c`), sur un modèle de l'ADS124S08 (registres, commandes SPI) et du circuit de `hw/UI8_SPEC.md` :
  - registres écrits pour chaque mode ;
  - Pt1000, Pt100, CTN, 0-10 V, 4-20 mA sur toute la gamme ;
  - circuit ouvert, court-circuit, surintensité 4-20 mA (ouverture du shunt, nouvel essai après 10 s), délai de l'ADC dépassé ;
  - étalonnage.
  La conformité à la vraie puce se vérifie sur carte (`doc/PLAN_ESSAIS.md` B1). Le portage sur cible (`port/`) n'est pas compilé ici.
- `make runbus SITE=…` : même simulation, mais l'ECU passe par la HAL du bus, le maître CAN FD et des modules simulés exécutant le vrai firmware des modules, branchés sur les bornes du modèle thermique.
  - Transvaal : **9 vérifications sur 9 OK**. Les performances de régulation sont identiques aux E/S directes (écart RMS de 0,55 K).
    - Coupure du 2e module UI-8 pendant 30 min : alarme, sondes en défaut, reprise automatique.
    - **CPU gelée 1 h** : sorties en repli, chauffage de secours, l'ambiance perd au plus 0,19 K, puis reprise des sessions.
  - Démo : **13 vérifications sur 13 OK** (coupure d'un module DO-8R, CPU gelée : −0,26 K). Aucun rejet MAC, 2 sessions par module sur 14 jours.
- `make runbox SITE=…` : idem pour le coffret intégré. Transvaal tient dans le coffret seul (6 modules logiques internes) : **9 sur 9 OK**. Démo : coffret + 9 modules d'extension (15 adresses) : **13 sur 13 OK**.
- `make run SITE=transvaal` (14 jours, débit variable mesuré). Les résultats sont identiques à ceux de la version mono-site :

  | Indicateur | Bât A | Bât B |
  |---|---|---|
  | Ambiance en occupation | 19,8 °C | 19,8 °C |
  | Écart RMS sur le départ | 0,5 K | 0,5 K |
  | UA identifié / vrai | 5,59 / 5,56 kW/K | 3,75 / 3,70 kW/K |
  | Courbe à −7 °C (idéale 72,8 °C) | 72,8 °C | 72,8 °C |

  - Chaudière : 2 démarrages ; ECS ≥ 55 °C ; bouclage ≥ 51 °C.
  - 7 vérifications de scénario sur 7 OK.
- `make run SITE=demo` (14 jours) :
  - **11 vérifications de scénario sur 11 OK** :
    - relève de la biomasse (6 h) puis d'une chaudière gaz (3 h) par la cascade ;
    - détection gaz : seules les 2 chaudières gaz sont coupées ;
    - bivalence PAC : 8 h sous −5 °C, PAC arrêtée, appoint électrique en relais ;
    - permutation de pompe ;
    - mode dégradé sur coupure de sonde ;
    - 2 auto-réglages ;
    - courbe faussée de −6 K corrigée ;
    - chocs légionelle des 2 ballons.
  - Ambiances en occupation de 19,6 à 19,8 °C ; écart RMS de 0,2 à 0,8 K.
  - Modèles identifiés : UA à 1–9 % près, besoin à −7 °C à 1–4 % près.
  - Répartition HT : biomasse 27 %, gaz 70 % (permutés), fioul 3,5 %.
  - Compteurs ECU = modèle.
- Les fichiers `build/sim_<site>.csv` (1 point par minute, colonnes générées selon les objets du site) s'ouvrent dans Excel.

## 8. Limites et points ouverts

1. **Modèles de simulation non calés sur site**, y compris ceux des générateurs : rampe biomasse, COP de PAC, inertie des collecteurs.
2. **Une seule sonde extérieure** et un collecteur par groupe. Les bouteilles de découplage et les échangeurs intermédiaires ne sont pas modélisés en tant que tels : un groupe = un collecteur.
3. **Cascade sans retour de modulation** des générateurs (ni Modbus, ni OpenTherm). L'étagement repose sur la température du collecteur. Si les générateurs remontent leur taux de modulation, l'étagement pourra se faire sur la charge réelle.
4. **Points Transvaal toujours à confirmer** (repris de l'analyse Excel) :
   - emplacement de la sonde extérieure ;
   - échelle 0-10 V de la Varmax ;
   - entrée de choc thermique du Rubis ;
   - contacts de défaut des Magna3 ;
   - module CIM des Magna3 pour le débit ;
   - ambiances de référence.
5. **Configuration en NVM et outil de mise en service** (écriture de `g_inst` hors recompilation) : à réaliser pour la cible. La structure est prête (validation, repli sûr).
