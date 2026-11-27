# Analyse CAO Coffret V6 — interférences / presse-étoupes / sectionnement impression
Généré le 2026-10-28 à partir des STEP unitaires (coords globales) via CadQuery 2.8 / OCP 7.9.
Source : `COFFRET_V6_BUREAU_ETUDES_PROTOTYPAGE.zip`.

## 1. Contrôle d'interférences volumétriques
151 pièces, 212 paires AABB en contact, **97 interpénétrations réelles > 0,5 mm³**.
Classées : **64 attendues** (joint/charnière/visserie/inserts/même pièce) · **33 à examiner**.

### Vrais points à traiter (hors placeholders documentés)
| Priorité | Paires | Volume | Problème |
|---|---|---|---|
| Haute | COM1..COM4 ↔ E006 (PCB CPU) | 326–384 mm³ | Les 4 connecteurs de service pénètrent la carte CPU : implantation à revoir |
| Haute | D001 (cadre porte) ↔ HD1A/HD2A (charnières corps) | 2277 mm³ | Porte et barillet charnière fixe s'interpénètrent → vérifier la cinématique/position fermée |
| Haute | HDxA ↔ J001 (joint) & D003 (nervure) ; VDx ↔ D003 | 81–108 mm³ | Charnières et fermetures quart-de-tour coupent les circuits d'étanchéité → risque IP65 |
| Moyenne | PLG1..3 ↔ E001 (PCB TBT) | 10–12 mm³ | Les plaquettes de jonction gauche mordent le coin du PCB TBT (keep-out) |
| Moyenne | E003 (alim) ↔ U002 (coproc puissance) | 84 mm³ | Recouvrement de placeholders, à réimplanter |
| Nettoyage | TL01..TL05 ↔ TL079 | 3700–3920 mm³ | Doublon **connu** (borniers legacy conservés) → supprimer de la nomenclature |

### Attendues (normal au stade proto, pour information)
presse-étoupe↔coque (13), patte↔coque (4), plaquette↔coque (6), charnière↔axe (4),
bague↔charnière (8), bride_vitre↔vis (10), insert↔vis (10), cadre↔nervure/joint/fermeture,
module écran↔dalle, brides écran↔module.

Détail complet : `interferences.json`, `interf_classed.txt`.

## 2. Presse-étoupes — CONFORME
- 13/13 corps **traversent la coque** (chemin câble réel : 144,5 mm³ M20 / 223,8 mm³ M25).
- Coaxialité corps/écrou/perçage : **écart max 0,0000 mm** (parfaitement concentriques).
- Aucune collision d'écrous. Jeu bord-à-bord mini **11 mm (M20) / 14 mm (M25)**.
- ⚠ Réserve : calculé sur écrous nominaux Ø30 (M20) / Ø36 (M25). Les écrous de
  presse-étoupe réels sont plus gros → revalider l'accès au serrage sur datasheet.

## 3. Sectionnement pour impression (plateau 220 × 220)
M001 et D001 (380 × 280) découpés en 4 quadrants (coupe X=0 / Y=0), trous de repérage
pour pions d'alignement ajoutés sur les lignes de coupe (Ø2 fond de coque, Ø3 montants porte).

| Pièce | Section | X | Y | Z | Plateau 220 |
|---|---|---|---|---|---|
| M001 | ×4 quadrants | 190 | 140 | 134 | OK |
| D001 | ×4 quadrants | 190 | 140 | 20 | OK |

Cohérence volumétrique : Σ sections = pièce entière − trous (−0,08 % M001, −0,21 % D001).
Fichiers : `out/sections/*.step` + `*.stl` + `_SECTIONS_RAPPORT.csv`.
Jonction : utiliser les plaquettes PLG/PLD déjà présentes + collage, ou pions dans les trous de repérage.
