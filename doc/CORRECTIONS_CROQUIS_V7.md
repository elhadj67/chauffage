# Corrections pour régénérer le croquis du coffret (référence CAO V7)

Conserver la mise en page actuelle : vue extérieure, vue intérieure, vue de côté, vue éclatée, vue de dessous, vue arrière, 6 détails et tableau des dimensions. Ne modifier que les points suivants.

1. **Fixation de la vitre** (vue éclatée et détail « Fixation vitre ») :
   - la vitre polycarbonate de 3 mm se trouve **à l'intérieur** de la porte, derrière la façade, et non devant ;
   - elle est plaquée contre la façade par **4 réglettes noires** (haut, bas, gauche, droite), vissées sur **10 bossages** avec inserts laiton M3 ;
   - un joint plat noir de 5 mm sépare la façade de la vitre ;
   - **la vitre n'a aucun trou** et aucune vis ne traverse la façade ou la vitre ;
   - détail à montrer : coupe du bord de porte, dans l'ordre façade, joint plat, vitre, réglette, vis M3 dans un insert laiton.
2. **Vue arrière** : entraxe des pattes **338 mm (horizontal) × 306 mm (vertical)**, au lieu de 340 × 240. Les 4 pattes dépassent en haut et en bas ; hauteur totale avec les pattes ≈ 340 mm ; trous Ø 7,4 mm.
3. **LED de façade**, de gauche à droite :
   - Marche (vert) ;
   - Alarme (rouge) ;
   - Bus (jaune) ;
   - Défaut (rouge).

   Pas de LED bleue « Service ».
4. **Prise USB-C de service** : ajouter sur le panneau, en bas à droite près de la touche F4, une petite embase USB-C étanche avec capuchon vissé, légendée « USB service ».
5. **Vue éclatée** :
   - fusionner « Panneau interface locale » et « Capot intermédiaire » en **une seule pièce** : le **capot-panneau à charnière (gauche)**, qui porte l'écran, les LED, le codeur et les touches en façade, et la **carte CPU au dos** ;
   - ordre de l'avant vers l'arrière : porte transparente (avec vitre et réglettes à l'intérieur), capot-panneau avec carte CPU, cartes d'E/S et alimentation, cloison isolante, boîtier arrière.
6. **Carte d'entrées (zone TBTS, verte)** :
   - retirer le gros processeur central et le lecteur de carte SD ;
   - mettre à la place **un petit circuit carré** (co-processeur 12 × 12 mm), des composants de conditionnement d'entrées et les borniers en bas ;
   - la CPU principale n'est visible que sur la carte au dos du capot-panneau.
7. **Presse-étoupes** : dessiner exactement **8 × M20 à gauche** (sous la zone TBTS) et **5 × M25 à droite** (sous la zone 230 V), soit 13 au total, de façon identique dans les vues extérieure, intérieure, de côté et de dessous.
8. **Détail « Jonction (section imprimée) »** :
   - remplacer le tenon par une **plaquette plate vissée à cheval sur la ligne de coupe** de deux morceaux de coque, avec 2 vis M3 ;
   - légende : « Prototype imprimé uniquement ».
9. **Charnières et fermetures** : elles restent **à l'extérieur** de la paroi, à gauche pour les charnières et à droite pour les 2 fermetures quart de tour, avec le joint de porte continu à l'intérieur. Ne pas les dessiner sur le joint.
10. **Écran** : laisser la date vide ou mettre une date générique, et remplacer le mot « Chaufferie » par « ECU Chaufferie ».

Optionnel, uniquement si la décision est prise : déplacer « 4 AO » de la carte de puissance vers la carte d'entrées. Les légendes deviennent alors « 16 AI + 16 DI + 4 AO » (TBTS) et « 12 relais + alim 24 V » (230 V).

Tableau des dimensions : ajouter « Fixation : entraxe 338 × 306 mm » et « Service : USB-C en façade ».
