# Plan d'essais matériel

Ce plan couvre les prototypes de la carte CPU et des modules d'E/S (UI-8 en priorité). Il précède la présérie et la production. Chaque essai a un identifiant, un moyen d'essai, une procédure et un critère. Les résultats se notent dans le formulaire du §7.

Ordre : **A** (mise sous tension) → **B** (fonctions de base) → **C** (précision) → **D** (système) → **E** (pré-CEM et environnement) → **P** (production).

## A — Mise sous tension (chaque carte, avant tout logiciel applicatif)

| Id | Essai | Procédure | Critère |
|---|---|---|---|
| A1 | Inspection | Contrôle visuel ou AOI ; résistance entre chaque rail et la masse, carte hors tension | Pas de court-circuit ; rails > 1 kΩ |
| A1b | Radiographie du BGA (carte CPU) | Contrôle aux rayons X du RA8D1 R7FA8D1AHECBD (BGA-224, pas de 0,8 mm), fait chez l'assembleur, sur chaque prototype | Pas de court-circuit ni de bille manquante ; vides < 25 % par bille (IPC-7095) ; rapport joint à la livraison |
| A2 | Première mise sous tension | Alimentation limitée à 50 mA, montée progressive de 0 à 24 V | Courant à vide conforme (UI-8 < 40 mA sous 24 V) ; aucun échauffement (contrôle au doigt ou à la caméra) |
| A3 | Rails | Mesure de 5,6 V, AVDD 5,0 V, 3,3 V ; ondulation à l'oscilloscope (20 MHz) | ±2 % ; ondulation sur AVDD < 1 mV crête à crête |
| A4 | Polarité inversée | −24 V sur l'entrée du bus pendant 1 min | Aucun dommage, rien ne démarre |
| A5 | Plage d'alimentation | 18 V → 30 V | Fonctionnement normal ; pas de réinitialisation |
| A6 | Programmation | Flashage par SWD | Identifiant du composant lu ; LED d'état clignotante |

## B — Fonctions de base

| Id | Essai | Procédure | Critère |
|---|---|---|---|
| **B1** | Registres de l'ADS124S08 | `ads_init`, puis relecture de tous les registres après chaque `ads_convert` dans les 5 modes (journal SPI) | Valeurs relues = valeurs du tableau `hw/UI8_SPEC.md` §4 ; ID de la puce correct ; DRDY < 60 ms |
| B2 | Commutateurs | Pour chaque voie et chaque mode : états S_PU, S_DIV, Q_SH et position du multiplexeur (mesure à l'ohmmètre, hors tension capteur) | Conforme à la table de vérité ; shunts fermés au repos |
| **B3** | Branchement erroné | 24 V AC (transformateur, sans limitation) puis +30 V DC et −30 V DC sur chaque borne IN+, IN−, en mode Pt1000, CTN, 0-10 V et 4-20 mA, pendant 10 min chacun. Thermocouple sur R_FORCE et R_SH | Aucun dommage ; R_FORCE < 90 °C ; ouverture du shunt < 100 ms ; mesure revenue à ± 0,1 K 30 s après retrait ; les autres voies restent justes (± 0,2 K) pendant le défaut |
| B4 | Court-circuit et ouverture | Chaque voie en court-circuit, puis circuit ouvert, dans chaque mode | Défaut signalé (statut FAULT) en moins de 2 scrutations ; alarme sur la CPU |
| B5 | 24 V capteurs | Court-circuit de chaque borne +24 V capteurs | Ouverture de la CTP ; les autres bornes et le module restent en service |
| B6 | CAN FD | Bus de 50 m, 16 nœuds (modules ou PCAN) ; débit 500 k / 2 M | Zéro erreur en 1 h ; diagramme de l'œil propre sur la phase de données |
| B7 | Relais (DO) | Charge nominale 230 V AC, 10 000 manœuvres accélérées | Pas de collage ; diagnostic de retour conforme |
| B8 | Chien de garde | Blocage volontaire de la tâche ecu | Réinitialisation < 4 s ; sorties au repos puis en repli conforme |

## C — Précision (UI-8)

Moyens : décade ou étalons 0,01 %, bain thermostaté et sonde de référence (C4), sources de tension et de courant de précision.

| Id | Essai | Points | Critère (après étalonnage) |
|---|---|---|---|
| C1 | Pt1000 | Résistances équivalentes à −30, 0, 20, 50, 80, 120 °C, sur chaque voie | ± 0,05 K (hors câble) |
| C2 | CTN 10 kΩ | Résistances équivalentes à −20, 0, 25, 60, 90 °C | ± 0,1 K de 0 à 60 °C ; ± 0,5 K ailleurs |
| C3 | 0-10 V / 4-20 mA | 0 ; 0,5 ; 5 ; 9,5 ; 10 V — 0, 4, 12, 20, 24 mA | ± 10 mV ; ± 0,02 mA |
| C4 | Chaîne complète | Sonde Pt1000 réelle en bain à 20 °C et 60 °C, câble de 10 m en 0,75 mm² | Écart avec la référence ≤ 0,2 K (dont +0,12 K de câble, compensable par `r_lead`) |
| C5 | Dérive en température | Module en étuve de 0 à 50 °C, étalons à 25 °C hors étuve | Dérive ≤ 0,1 K sur toute la plage (calcul : 54 mK pour 30 K) |
| C6 | Bruit et rejet du secteur | 100 mesures sur une résistance fixe ; puis 1 V 50 Hz en mode commun sur l'entrée | Écart type ≤ 5 mK ; décalage ≤ 20 mK |
| C7 | Diaphonie | Voie k en défaut 24 V AC (B3) et mesure sur les voies voisines | ≤ 0,2 K |
| C8 | Temps de scrutation | 8 Pt1000, puis 8 CTN | ≤ 0,5 s ; ≤ 1 s (calcul : 0,48 s / 0,96 s) |

## D — Essais système (boucle matérielle)

| Id | Essai | Critère |
|---|---|---|
| D1 | Configuration Transvaal complète (CPU + modules réels ou émulés), simulateur de chaufferie en boucle | Régulation identique à la simulation tout-PC (`sim/`), à ± 0,2 K près |
| D2 | Débranchement et rebranchement à chaud de chaque module | Repli < 500 ms ; alarme ALC_MODULE_ES ; reprise automatique < 2 s |
| D3 | Coupure secteur de 1 cycle, puis de 10 s, puis de 5 min | Pas de perte de paramètres ; redémarrage dans le bon état ; horodatage RTC conservé |
| D4 | Sécurité du bus | Rejeu, MAC faux, usurpation d'adresse, inondation (PCAN) | Trames refusées ; compteurs incrémentés ; aucune sortie modifiée |
| D5 | Endurance | 7 jours en boucle avec le simulateur | Pas de réinitialisation, pas de fuite de ressources ; journal propre |

## E — Pré-CEM et environnement (sur table, avant un laboratoire accrédité)

Normes de référence :
- immunité : EN 61000-6-2, environnement industriel, par prudence en chaufferie ;
- émissions : EN 61000-6-3, résidentiel ;
- produit : EN 60730-1, régulateurs automatiques électriques.

| Id | Essai | Niveau visé | Critère |
|---|---|---|---|
| E1 | Décharges électrostatiques (EN 61000-4-2) | ± 4 kV au contact, ± 8 kV dans l'air, sur les bornes et la face avant | Critère B (perturbation temporaire, reprise seule) |
| E2 | Transitoires rapides en salves (EN 61000-4-4) | ± 2 kV sur l'alimentation, ± 1 kV sur les E/S et le CAN (pince) | Critère B ; pas de sortie intempestive |
| E3 | Ondes de choc (EN 61000-4-5) | ± 1 kV entre lignes et la terre sur le 24 V ; ± 1 kV sur les E/S de plus de 30 m | Critère B ; protections intactes |
| E4 | Perturbations conduites (EN 61000-4-6) | 10 V, de 150 kHz à 80 MHz | Critère A : mesure Pt1000 dans ± 0,5 K |
| E5 | Immunité rayonnée (EN 61000-4-3) | 10 V/m | Critère A |
| E6 | Émissions conduites et rayonnées (EN 61000-6-3) | Pré-scan avec RSIL et sonde de champ proche | Marge ≥ 6 dB sous la limite |
| E7 | Diélectrique des relais | 1 500 V AC (isolement double : 3 000 V AC) entre contacts et basse tension | Pas de claquage ; fuite < 1 mA |
| E8 | Climatique | −10 / +55 °C en fonctionnement, 95 % HR sans condensation | Fonctionnement et précision C5 |

Pré-CEM sur table : générateur de décharges, générateur de salves et de chocs loué si besoin, RSIL et analyseur de spectre. Corriger les faiblesses avant de réserver le laboratoire accrédité.

## P — Test de production (chaque carte)

| Id | Étape | Moyen | Critère |
|---|---|---|---|
| P0 | Radiographie du BGA (carte CPU) | Rayons X chez l'assembleur : 100 % des cartes en présérie, puis par échantillonnage selon le taux de défauts | Comme A1b |
| P1 | Test électrique | Lit à pointes sur les points de test (`hw/UI8_SPEC.md` §7) : rails, consommation | Comme A2/A3 |
| P2 | Programmation | Image signée du firmware de test, puis de l'image finale (MCUboot) | Vérification de la signature |
| **P3** | Injection des clés | Le banc calcule la clé d'appareil = CMAC(clé du site ou du lot, "DEV"\|adresse), l'écrit en zone protégée et verrouille le débogage (protection des identifiants) | Relecture impossible par SWD ; établissement de session correct avec la CPU de test |
| P4 | Étalonnage | Procédure `hw/UI8_SPEC.md` §8 : 2 points par voie et par mode, coefficients en mémoire non volatile avec CRC | Contrôle à un 3e point dans la tolérance C1 à C3 |
| P5 | Test fonctionnel | Chaque voie et chaque mode ; CAN FD ; LED ; roue codeuse | Tous les points OK |
| P6 | Traçabilité | Étiquette (numéro de série, version matérielle et logicielle, date) ; enregistrement des résultats et des coefficients | Fiche archivée |

Durée cible du test de production : moins de 3 min par module UI-8.

## 7. Formulaire de résultats

```
Carte : ____  N° série : ____  Version HW : ____  Version FW : ____  Date : ____  Opérateur : ____
| Id | Résultat mesuré | Critère | OK / NOK | Remarque |
|----|-----------------|---------|----------|----------|
|    |                 |         |          |          |
Écarts ouverts : ____     Décision : ☐ accepté  ☐ accepté avec réserves  ☐ refusé
```
