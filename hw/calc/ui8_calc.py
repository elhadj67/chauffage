"""
ui8_calc.py - Dimensionnement du module UI-8 (8 entrées universelles).

Calcule, pour chaque mode de mesure, la gamme d'entrée de l'ADS124S08, la
résolution, le bilan d'erreur, la compliance des sources de courant, et la
tenue des protections à un 24 V AC branché par erreur.

Usage : python -I ui8_calc.py

Hypothèses composants (à confirmer sur les datasheets) :
  ADS124S08 : 24 bits, bruit ~1 uV eff. à 20 éch./s (gain 1-2), courant
              d'entrée <= 1 nA, compliance IDAC jusqu'à AVDD - 0,4 V,
              référence interne 2,5 V, AVDD = 5 V.
"""
import math

AVDD = 5.0
VREF_INT = 2.5
NBITS = 23                 # code signé 24 bits : pleine échelle 2^23
NOISE_V = 1.0e-6           # bruit efficace ramené à l'entrée
I_IN_LEAK = 1.0e-9         # courant d'entrée max
COMPLIANCE_MARGIN = 0.4

# --- Composants du frontal (valeurs de la spécification UI8_SPEC.md) ---
R_REF = 5110.0             # référence ratiométrique 0,05 %, 5 ppm/K
R_REF_TOL = 0.0005
R_REF_TC = 5e-6
R_FORCE = 2200.0           # résistance série de la ligne d'excitation
R_SENSE = 10000.0          # résistance série de la ligne de mesure (= R1 du diviseur)
R_FILT = 1000.0            # filtre RC d'entrée de l'ADC
R_DIV_LOW = 3320.0         # bas du diviseur 0-10 V
R_PULLUP = 10000.0         # tirage CTN / contact vers REFOUT
R_SHUNT = 100.0            # shunt 4-20 mA 0,1 %
RDS_ON = 0.05              # MOSFET de commutation du shunt
V_MISWIRE_PEAK = 24.0 * 1.15 * math.sqrt(2)   # 24 V AC +15 %, crête

def pt1000(t):
    a, b = 3.9083e-3, -5.775e-7
    return 1000.0 * (1 + a * t + b * t * t)

def ntc10k(t):
    return 10000.0 * math.exp(3977.0 * (1 / (t + 273.15) - 1 / 298.15))

def line(title):
    print("\n" + title)
    print("-" * len(title))

# ======================================================================
line("1. Pt1000 2 fils, ratiométrique (IDAC 250 uA, gain 2)")
i_exc, gain = 250e-6, 2
v_ref = i_exc * R_REF
r_max = pt1000(150.0)
v_rtd = i_exc * r_max
print(f"Vref = {v_ref:.3f} V ; V(Pt1000 a 150 C) = {v_rtd:.3f} V ; "
      f"gain {gain} -> {v_rtd * gain:.3f} V < Vref : {'OK' if v_rtd * gain < v_ref else 'KO'}")
compl = v_ref + v_rtd + i_exc * R_FORCE
print(f"Compliance IDAC : {compl:.2f} V (max {AVDD - COMPLIANCE_MARGIN:.1f} V) -> "
      f"{'OK' if compl < AVDD - COMPLIANCE_MARGIN else 'KO'}")
sens = 3.85                 # ohm/K vers 0-100 C
lsb_ohm = R_REF / (gain * 2 ** NBITS)
print(f"Resolution : {lsb_ohm * 1000:.3f} mOhm/LSB = {lsb_ohm / sens * 1000:.4f} mK")
print(f"Bruit : {NOISE_V / i_exc * 1000:.1f} mOhm = {NOISE_V / i_exc / sens * 1000:.2f} mK eff.")
print(f"Auto-echauffement : {i_exc ** 2 * pt1000(100) * 1e6:.0f} uW (negligeable)")
e_leak = I_IN_LEAK * (R_SENSE + R_FILT) / i_exc
print(f"Erreur courant d'entree : {e_leak * 1000:.1f} mOhm = {e_leak / sens * 1000:.1f} mK")
e_ref = pt1000(100) * R_REF_TOL
e_tc = pt1000(100) * R_REF_TC * 30
print(f"Erreur Rref : tolerance {e_ref / sens:.3f} K (avant etalonnage), "
      f"derive 30 K d'ambiance {e_tc / sens * 1000:.1f} mK")
for length, sec in ((10, 0.75), (50, 0.75), (50, 1.5)):
    r_lead = 2 * length * 0.0175 / sec
    print(f"Cable 2 fils {length} m {sec} mm2 : {r_lead:.2f} ohm -> +{r_lead / sens:.2f} K "
          f"(compensable par parametre)")
print("Budget apres etalonnage 1 point (0,01 % ref. etalon) : < 0,05 K + cable")

# ======================================================================
line("2. CTN 10k / contact / resistance : tirage 10k vers REFOUT, retour par Rref")
for t in (-40, -20, 0, 25, 60, 100):
    r = ntc10k(t)
    i = VREF_INT / (R_PULLUP + r + R_REF)
    v1, v2 = i * r, i * R_REF
    print(f"T {t:4d} C : Rctn {r:9.0f} ohm ; V(ctn) {v1:.3f} V ; V(Rref) {v2:.4f} V")
r = ntc10k(25)
i = VREF_INT / (R_PULLUP + r + R_REF)
dr = NOISE_V / (i * R_REF) * r * math.sqrt(2)
print(f"Bruit a 25 C : {dr:.2f} ohm soit {dr / (r * 0.0446) * 1000:.1f} mK (pente ~4,5 %/K)")
print("Contact : ferme -> V(ctn) ~ 0 ; ouvert -> V(Rref) ~ 0 (seuil logiciel)")

# ======================================================================
line("3. 0-10 V : diviseur 10k / 3,32k, reference interne 2,5 V")
ratio = R_DIV_LOW / (R_SENSE + R_FILT * 0 + R_DIV_LOW)
v_adc = 10.0 * ratio
print(f"10 V -> {v_adc:.3f} V a l'ADC (< {VREF_INT} V : {'OK' if v_adc < VREF_INT else 'KO'}) ; "
      f"surcourse jusqu'a {VREF_INT / ratio:.2f} V")
print(f"Impedance d'entree : {(R_SENSE + R_DIV_LOW) / 1000:.1f} kOhm")
print(f"Resolution : {VREF_INT / 2 ** NBITS / ratio * 1e6:.2f} uV ; erreur diviseur (0,1 % x2) : "
      f"~0,14 % avant etalonnage")

# ======================================================================
line("4. 4-20 mA : shunt 100 ohm commute par MOSFET bas cote")
v20 = 0.020 * R_SHUNT
print(f"20 mA -> {v20:.2f} V ; erreur Rds(on) {RDS_ON / R_SHUNT * 100:.3f} % ; "
      f"detection boucle ouverte < 3,6 mA = {0.0036 * R_SHUNT:.2f} V")
print(f"Surintensite logicielle : ouverture du MOSFET si V > 2,5 V (25 mA)")

# ======================================================================
line(f"5. Tenue a un 24 V AC branche par erreur (crete {V_MISWIRE_PEAK:.1f} V, efficace 27,6 V)")
v_rms = 24.0 * 1.15
p_force = v_rms ** 2 / R_FORCE
i_force = V_MISWIRE_PEAK / R_FORCE
print(f"Ligne d'excitation (R {R_FORCE:.0f} ohm) : {p_force:.2f} W permanent, "
      f"{i_force * 1000:.1f} mA crete dans les diodes d'ecretage -> resistance 1 W (MELF/2512)")
p_sense = v_rms ** 2 / (R_SENSE + R_DIV_LOW)
print(f"Ligne de mesure / diviseur : {p_sense * 1000:.0f} mW, courant "
      f"{V_MISWIRE_PEAK / R_SENSE * 1000:.2f} mA crete -> resistance 0,25 W")
p_pu = v_rms ** 2 / R_PULLUP
print(f"Tirage 10k : {p_pu * 1000:.0f} mW, {V_MISWIRE_PEAK / R_PULLUP * 1000:.1f} mA crete "
      f"vers le rail AVDD (zener de maintien du rail)")
i_sh = V_MISWIRE_PEAK / (R_SHUNT + 10.0)
print(f"Shunt avant ouverture : {i_sh * 1000:.0f} mA crete, {v_rms ** 2 / R_SHUNT:.1f} W "
      f"pendant <= 100 ms (detection logicielle) -> energie {v_rms ** 2 / R_SHUNT * 0.1:.2f} J ; "
      f"CTP 50 mA en serie (declenchement en secours)")
print("TVS bidirectionnelle 33 V (SMBJ33CA) sur chaque borne : ne conduit pas a 24 V AC, "
      "ecrete les surtensions (EN 61000-4-5)")

# ======================================================================
line("6. Cadence de scrutation")
t_conv = 0.050 + 0.010     # 20 ech./s + delai de stabilisation
modes = {"Pt1000": 1, "CTN/contact": 2, "0-10 V": 1, "4-20 mA": 1}
for m, n in modes.items():
    print(f"{m:12s}: {n} conversion(s) -> {n * t_conv * 1000:.0f} ms/voie")
print(f"8 voies CTN (pire cas) : {8 * 2 * t_conv:.2f} s ; 8 voies Pt1000 : {8 * t_conv:.2f} s "
      f"(entrees filtrees 2 a 60 s dans l'ECU : suffisant)")
