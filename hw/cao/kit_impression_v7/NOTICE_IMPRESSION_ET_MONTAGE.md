# Kit d'impression — coffret ECU Chaufferie V7 — Flashforge Adventurer 5M Pro

**Prototype de maquettage mécanique, pas un produit fini.** Ce kit ne garantit ni l'IP65, ni la classe II, ni la tenue au feu. **Ne jamais mettre le 230 V sous tension dans un boîtier imprimé.**

Ce kit est généré par `hw/cao/kit_impression_v7.py` à partir du modèle de référence `hw/cao/build_v7.py` (136 pièces), après les corrections du 28/10/2026 :
- bossages de vitre renforcés ;
- réglettes de vitre en aluminium ;
- jonctions du panneau.

Il **remplace le kit précédent**, dont les fichiers de porte, de panneau et de réglettes sont périmés.

## 1. Contenu

| Dossier | Contenu |
|---|---|
| `STL/01_COQUE_4_SECTIONS/` | Coque en 4 quadrants, avec trous de pions d'alignement sur les coupes |
| `STL/02_PORTE_4_SECTIONS/` | Cadre de porte en 4 quadrants, avec trous de pions et 12 bossages Ø10 pour inserts M3 |
| `STL/03_PANNEAU_4_SECTIONS/` | Panneau intérieur en 4 quadrants, à relier par les plaquettes PLP1 à PLP4 |
| `STL/04_PETITES_PIECES/` | Pièces posées à plat : 12 plaquettes de jonction (PLD, PLG, PLP), 2 brides d'écran, bouton du codeur |
| `ESSAIS_INSERTS_M3/` | Éprouvettes du kit précédent et 4 **calibres reproduisant le bossage de porte V7** (Ø3,9 à 4,2) |
| `STEP_ORIGINAUX/` | STEP du V7 : 136 pièces, assemblage et 12 sections |
| `DOCUMENTATION/` | Cette notice, l'inventaire des STL, la nomenclature d'achat et les contrôles |

**Pièces à ne pas imprimer** (elles sont achetées ou découpées) :
- les réglettes de vitre, en plat d'aluminium ;
- la cloison, en feuille isolante ;
- les touches et les guides de lumière ;
- la vitre et la visserie.

## 2. Contrôles effectués à la génération

Tous les STL sont des maillages fermés et tiennent sur le plateau de 220 mm. Le détail figure dans `INVENTAIRE_STL.csv` et `CONTROLES_DIMENSIONS.json`.

Contrôles CAO du modèle :
- aucune collision, porte fermée ;
- ouverture libre jusqu'à 120° pour la porte et 90° pour le panneau ;
- 13 presse-étoupes correctement montés ;
- solides de la coque, de la porte et du panneau valides.

Les rapports sont dans `CONTROLE_ASSEMBLAGE_V7.txt` et `CONTROLE_SECTIONS_V7.txt`.

**Non vérifié** : le tranchage, les supports, la tenue mécanique, les jeux réels après impression et l'étanchéité.

## 3. Ordre conseillé

1. **Calibres de bossage de porte**, `ESSAIS_INSERTS_M3/STL/CALIBRE_BOSSAGE_PORTE_V7_D*.stl`. Le nombre d'encoches sur un bord donne le diamètre : 1 = Ø3,9 ; 2 = Ø4,0 ; 3 = Ø4,1 ; 4 = Ø4,2.
   - Imprimer bossage vers le haut, avec les mêmes réglages que la porte.
   - Poser un insert M3 court dans chaque calibre : longueur ≤ 4 mm, Ø extérieur 4,5 à 5 mm.
   - Retenir le diamètre où l'insert tient sans fendre le bossage et sans traverser la peau de 2 mm.
   - **La porte est dessinée avec un perçage de Ø4,0.** Si un autre diamètre est retenu, il faut le reporter dans `build_v7.py` (`GLASS_PTS`, logement `cyl_z(2, ...)`) et régénérer le kit.
2. **Éprouvette de jonction** (`JOINT_G`, `JOINT_D`, `ECLISSE_4_VIS_M3`) : voir `ESSAIS_INSERTS_M3/NOTICE_TEST.md`.
3. **Une section de coque**, puis une plaquette PLD. Vérifier les supports, la planéité et l'alignement des pions.
4. **Les 4 sections de coque.** Les assembler à blanc avec des pions Ø2 (tige ou clou) et les plaquettes PLD et PLG.
5. **Les 4 sections de porte.** Contrôler l'alignement avec des pions Ø3, puis la charnière et la fermeture à blanc.
6. **Les 4 sections du panneau et les plaquettes PLP1 à PLP4.**
7. **Le bouton du codeur et les brides d'écran.**

## 4. Réglages de départ (PETG 1,75 mm, buse 0,4 mm)

Ces réglages ne sont pas un G-code validé : suivre le profil PETG d'Orca-Flashforge pour la bobine utilisée.
- Couche de 0,20 mm.
- 4 périmètres.
- 5 à 6 couches dessus et dessous.
- Remplissage gyroïde de 25 à 35 %, et 40 % pour les plaquettes et les calibres.
- Bordure (brim) de 5 à 8 mm sur les grandes pièces. Les sections de coque et de porte font 198 mm : il reste 11 mm de chaque côté.

**Orientation** :
- **Coque** : le fond sur le plateau, sur une hauteur de 136 mm.
- **Porte** : la façade sur le plateau. Les bossages et les charnons sont alors vers le haut, sans support.
- **Panneau** : la face avant sur le plateau. Les bossages des cartes sont alors vers le haut.
- **Plaquettes** : à plat.
- **Bouton** : face supérieure sur le plateau.

Contrôler l'aperçu des couches et les supports dans Orca-Flashforge avant de lancer l'impression.

## 5. Assemblage des sections

- **Pions d'alignement** : les trous sur les coupes servent au centrage.
  - Coque : Ø2, tige acier ou clou.
  - Porte : Ø3, tige de 3 mm.
- **Plaquettes** : percer à Ø3,4 les trous en face de ceux de la plaquette. Visser en M3 avec un écrou, tête fraisée côté visible pour le panneau.
- **Collage conseillé en plus**, sur les faces de coupe : colle cyanoacrylate ou époxy pour le PETG.
- **Joint de porte** : prévoir un cordon de 4 × 5 mm dans la gorge de 4 × 4 mm. Sur un boîtier imprimé et collé, l'étanchéité n'est pas garantie.

## 6. Vitre et réglettes

- **Vitre** : polycarbonate de 348 × 248 × 3 mm, sans trou.
- **Joint plat** : EPDM cellulaire de 5 × 1 mm, collé sur la façade autour de la fenêtre.
- **Réglettes** : plat d'aluminium de 16 × 3 mm.
  - 2 réglettes de 352 mm (haut et bas) et 2 de 220 mm (gauche et droite).
  - Percer à Ø3,3 au droit des bossages, en reportant les cotes depuis les STEP RV01 à RV04.
- **Vis** : inox M3 × 8 mm, tête cylindrique, dans les inserts.
- **Serrage** : modéré, en croix, pour comprimer le joint sans voiler la vitre.

## 7. Matière (estimation grossière)

Volume plein des STL × 1,27 g/cm³ × 0,6. Les supports, la bordure et les ratés ne sont pas comptés. Le détail par pièce est dans `INVENTAIRE_STL.csv`. **Prévoir 2 bobines de 1 kg de PETG.** Seul le trancheur donne une valeur fiable.

## 8. Avant tout usage réel

Un boîtier imprimé ne sert qu'à vérifier les volumes, les jeux, le câblage et l'ergonomie. Le produit final suppose :
- un boîtier injecté en PC/ABS V-0 ;
- une cloison isolante validée ;
- des distances d'isolement justifiées selon l'EN 60730-1 ;
- des essais IP65, IK et diélectriques.
