# Coffret ECU Chaufferie — révision V7 (avant-projet)

**V7 = V4 + apports du V6 externe, sans ses conflits.** C'est désormais le **modèle de référence** : le V4 est conservé pour l'historique, le V6 n'est plus suivi.

| Fichier | Contenu |
|---|---|
| `../build_v7.py` | Script CadQuery, **modèle de référence modifié directement**. Il a été créé par `../V6/make_v7.py` à partir de `../build_v4.py`, mais ce générateur ne doit plus être relancé : il effacerait les corrections du 28/10/2026 |
| `../section_v7.py` | Découpe pour plateau de 220 mm : coque, porte et panneau |
| `ASSEMBLAGE_V7.step` | Assemblage complet, porte fermée, 254 pièces |
| `PIECES_STEP/` | Un STEP par pièce |
| `NOMENCLATURE_V7.csv` | Nomenclature |
| `CONTROLE_V7.txt` | Contrôle intégré : interférences, débattements, jeux, masses |
| `controle/` | Contrôles indépendants (scripts de l'autre session + montage des presse-étoupes) |
| `sections_220/` | 12 quadrants imprimables (coque, porte et panneau) en STEP et STL ; trous de pions sur la coque et la porte |
| `VUE_*.svg` | Vues filaires |
| `VUE_3D_V7.html` | Vue 3D interactive autonome (three.js intégré), générée par `../vue3d_v7.py` |

Régénération (CadQuery installé dans `.venv` à la racine du projet) :
```
.venv\Scripts\python.exe hw\cao\build_v7.py
.venv\Scripts\python.exe hw\cao\vue3d_v7.py
.venv\Scripts\python.exe hw\cao\section_v7.py hw\cao\V7\PIECES_STEP hw\cao\V7\sections_220 220
```

## Mise à jour du 13/12/2026 : cartes réelles
- Les composants des cartes sont placés d'après les circuits KiCad : `../extraire_cartes.py` (Python de KiCad) écrit `../cartes.json`, relu par `build_v7.py`. À relancer après tout déplacement de composant.
- **Bossages des cartes du fond déplacés sous les trous réels** (4 pour la TBTS, 3 pour la puissance). Les anciens étaient aux coins : sans trou en face, et certains sous des soudures de borniers. Trois appuis sans vis de Ø4 complètent le maintien.
- **Entretoises hautes de la CPU** recalées de 2 mm sur ses trous H1 et H2, Ø7 au lieu de Ø8 pour ne pas toucher la carte de façade.
- **Plaquette PLD2** descendue sous la carte TBTS, à l'écart du nouveau bossage.
- Borniers, fiches branchées, leviers des commutateurs, broches soudées et fiches de la CPU ajoutés au contrôle.
- **Collision corrigée sur le circuit CPU** : la prise USB-C J6 était en retrait de 3,3 mm et la fiche butait sur la carte. J6 est maintenant au bord.
- **Relais 7 à 12** (14/12/2026) : embases verticales MSTBVA, fils vers la porte. Les fiches coudées ne convenaient pas : 18,3 mm de dépassement pour 20,5 mm disponibles, sans la course de débranchement.
- **Câblage 230 V modélisé** (14/12/2026) : fils, goulotte isolante contre la cloison (G001, G002), cavalier (G003) et liaison TBTS entre cartes (W20). Le contrôle mesure la distance de chaque fil et fiche 230 V à la TBTS : 9,3 mm au minimum pour un objectif de 8 mm. Les rayons de cintrage ne sont pas modélisés ; câbles TBTS de terrain non plus.
- **Barrette de terre placée** (14/12/2026) : PE01 (Legrand 0 048 35), plat PE02 et supports isolants PE03 et PE04, le long de la paroi droite, avec les 14 fils de terre (W31 à W36). La coque reçoit deux colonnes à inserts M3 borgnes (x 177 à 187, y −77 et 82) ; la nervure droite à y = −60 s'arrête à z = 50 pour laisser passer les fils ; PLG2 descend à z = 30. **Les deux quadrants droits de la coque (M001_X+Y+ et M001_X+Y−) sont à réimprimer.**
- **Presse-étoupes des relais** : encombrement du modèle OBO V-TEC TB25 à trois câbles (Ø39, 41 mm de dépassement). Perçages de la coque inchangés.
- **Cartes CPU et façade écartées de 6,5 mm** au lieu de 5 (14/12/2026) : couple Harwin M50-3101045 / M50-3601042, entretoises de 6 mm et rondelle M3 de 0,5 mm.
- **Nappes de l'écran modélisées** (15/12/2026) : connecteurs C.J2 et C.J3 au dos de la CPU, nappes N.J2 et N.J3 repliées derrière l'écran. Mou une fois branchées : 3,0 et 2,7 mm, aucune collision. À vérifier sur l'écran reçu : sens des contacts, hauteur des connecteurs et profondeur d'insertion.
- Sections de la coque et du haut du panneau régénérées. **Un kit d'impression créé avant cette date est périmé** pour ces pièces.
- Hauteurs estimées, faute de plan : Micro-Fit, RJ45, self, fusible ; dépassement des fiches MSTB (10 mm).

## Corrections du 28/10/2026, issues du kit d'impression Flashforge
- **Bossages de la vitre renforcés** :
  - 12 bossages de Ø10 au lieu de 10 de Ø7, noyés de 0,5 mm dans la paroi ;
  - logement d'insert M3 de Ø4,0 sur 5 mm de profondeur, dont 1 mm dans la façade (il reste 2 mm de peau) ;
  - insert court à choisir : longueur ≤ 4 mm, Ø extérieur 4,5 à 5 mm. Valider le perçage avec l'éprouvette `ESSAIS_INSERTS_M3` du kit avant d'imprimer la porte ;
  - aucun bossage sur les lignes de coupe X = 0 et Y = 0 : avant, les bossages centraux étaient à x = 0, donc coupés en deux par la découpe.
- **Réglettes de vitre RV01 à RV04 en plat d'aluminium de 16 × 3 mm**, coupé et percé. Elles ne sont plus imprimées : plus besoin de jonction, plus de souci de longueur sur le plateau, et la rigidité est meilleure.
- **Panneau P001 découpé en 4 quadrants** (≤ 184 × 126 mm), reliés par **4 plaquettes PLP1 à PLP4** au dos du panneau :
  - placées hors écran, touches, brides, bossages et voyants ;
  - fixées par des vis M3 à tête fraisée côté face, avec écrou ; trous à percer ;
  - collage conseillé en plus.

## Ce que le V7 reprend du V6
- **Vitre retenue de l'intérieur**, au lieu d'être collée :
  - 4 réglettes vissées sur 12 bossages moulés dans la porte, avec inserts laiton M3 et vis M3 ;
  - joint plat EPDM de 5 × 1 mm entre la façade et la vitre ;
  - aucun trou dans la vitre, aucune vis traversant la façade, donc l'étanchéité est conservée.
- **8 plaquettes de jonction** pour le prototype imprimé, **à cheval sur les lignes de coupe** X = 0 et Y = 0 (fond, côtés, haut, bas), à l'écart des cartes, des bossages et de la cloison.
- **Co-processeurs** T.U1 (carte TBTS) et H.U1 (carte 230 V). H.U1 est placé hors de l'alimentation : c'était un conflit du V6.
- **Bornier TBTS sur deux étages** (6 embases MCDN, repères T.X1 à T.X6). Les borniers TL01 à TL05 du V6, en double, sont supprimés.
- **Connecteurs de service** :
  - **RJ45 (C.J5)** au dos de la carte CPU ;
  - **COM2 (USB-C)** : embase étanche vissée sur le panneau, reliée à la CPU par un câble court ;
  - **RS-485 et CAN d'extension (ex-COM3 / COM4)** sur le bornier TBTS fixe, puis vers la CPU par le faisceau de charnière. Dans le V6, ils traversaient la carte CPU.

## Ce que le V7 garde du V4, et qui corrige le V6
- **Charnières de porte à l'extérieur** de la paroi (axe à x = −194 mm) et joint à x = ±186 mm : les charnières et les fermetures ne coupent plus le joint (IP65).
- **Carte CPU de 200 × 140 mm** (RA8D1 en BGA-224) et **carte de façade en L**, reliées par un connecteur carte-à-carte (6,5 mm entre cartes), au lieu de la carte de 200 × 120 mm et de la carte d'interface sur nappe du V6.
- Écran tenu par 2 brides ; gorge et cordon de joint ; parois de 3 mm ; bossages d'inserts.

## Résultats des contrôles

| Contrôle | V6 | V7 |
|---|---|---|
| Interférences > 0,5 mm³ (`interference.py`) | 97, dont **33 à examiner** | **1**, la compression voulue du joint ; **0 à examiner** (contrôle du 28/10/2026, non relancé) |
| Contrôle intégré, porte fermée (13/12/2026) | — | Aucune collision |
| Ouverture de la porte / du panneau | Non vérifiée | Libre jusqu'à 120° / 90° (butée à prévoir à 90°) |
| Presse-étoupes : coaxialité, jeu entre écrous | Conforme | Conforme : écart d'axe 0 mm, jeu entre bords ≥ 10 mm (M20) et 15 mm (M25) ; 11 mm avec les OBO à trois câbles (entraxe 50 mm, Ø39) |
| Presse-étoupes : montage dans la paroi | — | 13 / 13 : traversent la paroi, passage libre, jeu radial < 0,5 mm |
| Découpe pour plateau de 220 mm | 8 sections | 12 sections OK : coque en 4 × 198 × 170 × 136 mm, porte en 4 × 198 × 140 × 24,5 mm, panneau en 4 × ≤ 184 × 126 × ≤ 20 mm |
| Validité des solides (coque, porte, panneau) | — | Valides |

**Note sur `gland_check.py`.** Il signale « ne traverse pas la coque » pour les 13 presse-étoupes du V7. C'est une fausse alerte : le script cherche un recouvrement entre le corps et la coque, comme dans le V6. Le V7 modélise un perçage à la cote (Ø20,5 et Ø25,5) avec un filetage sans recouvrement. Le montage réel est vérifié par `../V6/gland_fit_check.py` (`controle/presse_etoupes_montage.txt`).

## Jeux principaux
- Bouton du codeur → vitre : 9 mm.
- Bouton du codeur → plan des têtes de vis de la vitre : 4,4 mm. Les têtes sont en bordure, loin du codeur.
- Carte CPU → alimentation 230 V : 48 mm.
- Câblage sous les cartes : 39 mm, dont 23 mm libres sous les fiches TBTS et 29 mm sous les fiches 230 V.
- Cartes → cloison : 8,5 mm de chaque côté.
- Compression du joint : 30 %.

## Encore à faire (bureau d'études / mouleur)
- Dépouilles, plan de joint, analyse de fabricabilité, simulation d'injection.
- Référence du cordon de joint et des inserts M3.
- Butée du panneau à 90°.
- Vrais modèles STEP des composants : écran, AC/DC, relais, borniers, presse-étoupes réels (dont l'accès à la clé de serrage).
- Distances d'isolement selon EN 60730-1.
- Pour le **prototype imprimé** :
  - percer les trous M3 des plaquettes de jonction (PLD, PLG, PLP) dans les quadrants ;
  - ne pas imprimer les touches, les guides de lumière, la cloison ni les réglettes : ce sont des pièces achetées ou découpées ;
  - ne pas mettre le 230 V sous tension dans un boîtier imprimé.
