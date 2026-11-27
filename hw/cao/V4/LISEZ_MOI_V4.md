# Coffret ECU Chaufferie — révision V4 (avant-projet)

Généré par `hw/cao/build_v4.py` (CadQuery 2.8). Pour régénérer : `python build_v4.py` dans `hw/cao/`. Le script contrôle lui-même les interférences, porte fermée, et les débattements. Le résultat est dans `CONTROLE_V4.txt`.

**Statut : avant-projet.** Ce n'est ni un plan de moule ni un produit certifié. Ne pas mettre de prototype imprimé sous 230 V.

## Contenu

| Fichier | Contenu |
|---|---|
| `ASSEMBLAGE_V4.step` | Assemblage complet, porte fermée, 92 solides nommés et colorés |
| `PIECES_STEP/` | Un fichier STEP par pièce |
| `NOMENCLATURE_V4.csv` | Repère, désignation, encombrement, volume, notes |
| `CONTROLE_V4.txt` | Interférences, débattements, jeux, masses |
| `VUE_*.svg` | Vues filaires : face, face sans porte ni panneau, dessous, profil |

## Cotes principales

- **Hors tout** : 380 × 280 × 160 mm.
- **Pattes de fixation** : entraxe 338 × 306 mm.
- **Presse-étoupes** : 18 à 21 mm sous le coffret.
- **Masses estimées** (PC/ABS) : coque 1 040 g, porte 210 g, panneau 270 g.

## Corrections par rapport au V3 et au kit V2

| # | Sujet | V4 |
|---|---|---|
| 1 | Étanchéité | Gorge de 4 × 4 mm sur le chant des parois, cordon continu de 4 × 5 mm, nervure de compression sous la porte : **compression de 30 %** |
| 2 | Épaisseurs | Parois et fond de **3 mm**, nervures latérales et de fond, bossages d'inserts M3 intégrés (9 sous les cartes, 6 au dos du panneau) |
| 3 | Écran | Fenêtre de **158 × 90 mm** ; module tenu par l'arrière par deux brides vissées sur des bossages |
| 4 | Commandes | **Deux cartes au dos du panneau** : carte CPU de 6 couches, 200 × 140 mm, avec le RA8D1 **R7FA8D1AHECBD en BGA-224**, et **carte de façade de 2 couches en L** (touches, codeur à canon M9, voyants par guides de lumière). Elles sont reliées par un **connecteur carte-à-carte de 5 mm** et 2 entretoises. Aucune nappe ne traverse la charnière |
| 5 | Presse-étoupes | Perçages de 20,5 et 25,5 mm ; **contre-écrous à l'intérieur**, écartés des arrondis d'angle |
| 6 | Empilement | Panneau 120–123 → écran 114,75–120 → brides 111,75–114,75 → carte de façade 110,6–112,2 (hors de la zone de l'écran) → carte CPU 104–105,6 : aucune interférence |
| 7 | Borniers | 230 V : 27 × 5,08 = 137,2 mm ; TBTS : 2 étages de 40 × 3,5 mm |
| 8 | Cloison | Glissée entre des glissières moulées. Nervures du fond interrompues à son passage |
| 9 | Articulations | Porte : charnière extérieure gauche, axe Ø 3 ; panneau : charnière intérieure gauche, axe Ø 3 ; 2 vis quart de tour à droite |

## Résultats du contrôle

- **Porte fermée** : aucune collision. La seule interpénétration est la compression voulue du joint par la nervure.
- **Porte** : ouverture libre de 0 à 120°.
- **Panneau intérieur** : ouverture libre jusqu'à 92°. **Prévoir une butée à 90°** (tirant ou ergot).

**Jeux :**

| Jeu | Valeur |
|---|---|
| Bouton du codeur → vitre | **10 mm** |
| Carte CPU (face arrière) → alimentation 230 V | **50 mm** |
| Bas des cartes → paroi (câblage) | **39 mm** |
| Cartes → cloison | **8,5 mm** de chaque côté |

## Choix électroniques reportés dans le dossier

- **Microcontrôleur : RA8D1 R7FA8D1AHECBD** (BGA-224, 13 × 13 mm, pas de 0,8 mm, sans MIPI, 2 Mo de Flash, 175 E/S). En LQFP-176, les broches de données de l'écran (LCD_DATA0 à 17, groupe _A) sont les mêmes que celles de la SDRAM : l'écran RGB et la SDRAM ne peuvent pas fonctionner ensemble. En BGA-224, l'écran passe sur le groupe _B (P902–P915, P711–P715, PB07, P805–P807, P513) et la SDRAM garde le groupe _A. Ce point est vérifié sur le tableau des broches de la datasheet R01DS0416, rév. 1.40. Le brochage final est à figer avec le FSP Configurator.
- **Carte CPU** de 6 couches, 200 × 140 mm ; **carte de façade** de 2 couches en L (bande de 255 × 55 mm + colonne de 80 × 125 mm).
- **Faisceau de charnière** (connecteur à 16 points au dos de la CPU) : 24 V, 0 V, CAN FD (2), 2 × RS-485 isolées (2 × 3), chien de garde et réinitialisation, contact d'ouverture, plus un câble Ethernet séparé. Les deux passent par une boucle à la charnière.

## Encore à faire (bureau d'études / mouleur)

- Dépouilles (1° minimum), plan de joint, rayons de raccordement, analyse de fabricabilité et simulation d'injection.
- Référence du cordon de joint, puis dimensionnement final de la gorge d'après sa fiche technique. Fixation et étanchéité de la vitre (silicone ou adhésif VHB).
- Butée du panneau à 90°, maintien de la porte ouverte.
- Distances d'isolement 230 V / TBTS selon EN 60730-1 et IEC 60664 ; matières V-0 et fil incandescent 750/850 °C ; essais IP65 et IK08.
- Remplacer les volumes d'encombrement par les vrais modèles STEP des composants (écran Newhaven, IRM-60-24, relais, borniers, presse-étoupes).
