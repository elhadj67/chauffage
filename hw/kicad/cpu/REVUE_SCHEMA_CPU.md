# Relecture du schéma de la carte CPU (28/11/2026)

Relecture des points « à vérifier » listés feuille par feuille dans `hw/kicad/README.md`, faite sur les datasheets (copies locales dans `hw/calc/datasheets/` et `hw/calc/ti/`, non versionnées).

Légende : ✔ vérifié et conforme ; ⚠ à faire, avec la décision ou la vérification à prendre ; ✖ défaut trouvé et corrigé.

## Composants passifs

| Point | Résultat | Source |
|---|---|---|
| L2 22 µH, buck 5 V (≥ 1,5 A) | ✔ Bourns SRN6045TA-220M : Isat 3,3 A, Irms 2,3 A, DCR 96 mΩ | Bourns SRN6045TA |
| L 68 µH, rétroéclairage (≥ 0,4 A) | ✔ Bourns SRN6045TA-680M : Isat 1,6 A, Irms 1,1 A, DCR 305 mΩ | Bourns SRN6045TA |
| L3 1 µH, buck 3,3 V (2 A) | ⚠ Coilcraft XAL4020-102MEB : le site du fabricant bloque le téléchargement ; Isat et DCR à relever sur la datasheet avant commande | — |
| Inductance DCDC du RA8D1 | ✔ TDK SPM5020T-2R2M-LR : 2,2 µH, 4,6 A, DCR 37 mΩ ; empreinte conforme au « Recommended Land Pattern » | TDK |

## Cristaux

| Point | Résultat |
|---|---|
| Y1 20 MHz (RA8D1) | ✔ ABM8-20.000MHZ-10-B1U-T (CL 10 pF) avec 2 × 15 pF : 15 × 15 / 30 + ~3 pF de pistes = 10,5 pF. Même référence et mêmes valeurs que le kit EK-RA8D1 |
| Y2 32,768 kHz | ✔ ABS06-32.768KHZ-1-T avec 2 × 27 pF : référence et valeurs du kit |
| Cristal 25 MHz du PHY | ⚠ Microchip demande CL 16 pF, ±50 ppm, ESR ≤ 40 Ω. Les 2 × 27 pF conviennent à un cristal CL 16 pF (27 × 27 / 54 + ~3 pF = 16,5 pF). Choisir une référence de CL 16 pF ; un cristal de CL 18 pF demanderait 2 × 30 pF |

## Écran

| Point | Résultat |
|---|---|
| Connecteur TFT 40 broches | ✔ Réglé le 15/12/2026. Hirose FH12-40S-0.5SH(55), contact dessous, placé **au dos de la carte** : une fois la nappe repliée derrière l'écran, ses contacts regardent la carte. Le Molex 54104-4031 conseillé par Newhaven (contact dessus) ne convient pas à ce montage. À confirmer sur l'écran reçu |
| Connecteur tactile 6 broches | ✔ Réglé le 15/12/2026. TE 84953-6, contacts dessus, au dos de la carte : la nappe tactile a ses contacts sur la face opposée à ceux de la nappe image. À confirmer sur l'écran reçu |
| Isolement de LED-K | ⚠ La datasheet donne LED-K sur une broche séparée des masses (broche 1, masses 3, 29, 36), sans schéma interne. **À mesurer à l'ohmmètre (LED-K ↔ GND) à la réception de l'écran, avant la première mise sous tension.** Le pilote AL8860 fait flotter la chaîne de LED |
| DCLK | ⚠ Front d'échantillonnage descendant (Newhaven) ; FSP déjà réglé ainsi. À confirmer au premier affichage |

## Façade et service

| Point | Résultat |
|---|---|
| ✖ Courant des voyants | **Défaut corrigé.** Les 4 voyants sont sur P009, P010, P011 et P014. Ces ports du domaine AVCC0 sont limités à **2 mA** (R01UH0995 tableau 60.6) et alimentés par la référence analogique +3.3VA. Décision : un MOSFET par voyant sur la carte de façade, commandé par le RA8D1 (niveau 1 = allumé), sans courant pris au RA8D1 ni au +3.3VA |
| LED d'état P404 | ✔ 1 kΩ : (3,3 − 2,0) / 1 kΩ = 1,3 mA, sous la limite de 4 mA |
| Connecteur carte-à-carte J7 | ✔ Décidé le 14/12/2026 : Harwin M50-3101045 (CPU) et M50-3601042 (façade), 6,18 mm entre cartes (entretoises de 6 mm + rondelle de 0,5 mm) ; stock à confirmer |

## Alimentation et interfaces

| Point | Résultat |
|---|---|
| TVS d'entrée SMBJ33CA | ✔ Tension de veille 33 V au-dessus du 24 V régulé de l'IRM-60-24 ; écrêtage sous les 65 V du LMR36510 |
| Réservoir 100 µF / 50 V | ✔ Marge de 2 × sur le 24 V |
| PHY KSZ8091RNB | ✔ Version industrielle (RNBIA) ; points milieux séparés (§11) ; reset relâché au moins 10 ms après la mise sous tension (firmware) |
| RS-485 ADM2587E | ✔ Découplage et ferrites conformes au tableau 10 et au § mise en œuvre d'ADI rév. H |
| USB VBUS sur P407 | ✔ Port tolérant 5 V (R01UH0995, note 1 des caractéristiques électriques) |

## Reste à faire avant le routage définitif

1. ~~Connecteurs de l'écran J2 et J3~~ : fait le 15/12/2026, au dos de la carte.
2. Choisir le cristal 25 MHz de CL 16 pF. ~~Couple de connecteurs de J7~~ : Harwin M50-3101045 / M50-3601042, décidé le 14/12/2026.
3. Relever Isat et DCR de la XAL4020-102 sur la datasheet Coilcraft.
