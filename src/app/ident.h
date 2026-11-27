/*
 * ident.h - Identification automatique du modèle thermique de l'installation
 * à partir des mesures de l'ECU, raccordé à la chaufferie.
 *
 * 1) Modèle émetteurs + bâtiment, par circuit (boîte grise, moyennes horaires).
 *    Nécessite une température d'ambiance de référence Ti par bâtiment : sonde
 *    filaire ou sans fil (via Modbus), permanente ou posée seulement pendant
 *    la mise en service ; le modèle identifié est conservé ensuite.
 *
 *    Le débit du circuit peut varier (robinets thermostatiques, pompe en
 *    pression proportionnelle, ralenti de nuit). La puissance émise P est
 *    obtenue selon les mesures disponibles :
 *      - mode DEBIT     : débit mesuré (pompe Magna3 + module CIM, compteur
 *                         d'énergie M-Bus...) -> P = qv.rho.cp.dT  [kW]
 *                         émetteurs  P = K (Tm - Ti)^n   (K et n identifiés)
 *      - mode SANS_DEBIT: P = (Tm - Ti)^n, puissance relative (K = 1),
 *                         indépendante du débit ; n identifié si possible,
 *                         sinon valeur nominale des émetteurs.
 *    Bâtiment (1R1C) :      P = UA (Ti - Te) + C dTi/dt - G  (+ C_em dTm/dt
 *                           en mode DEBIT : stockage dans la dalle d'un plancher)
 *    Hydraulique apprise :  r = dT / P (inverse du débit). La courbe est
 *                           calculée pour r_nom = r aux heures de plus fort
 *                           débit (robinets ouverts) : eau la plus froide
 *                           possible, les robinets ne font qu'affiner. Avec
 *                           l'hydraulique moyenne, des robinets qui étranglent
 *                           feraient monter la courbe, qui les ferait étrangler
 *                           davantage (dérive vérifiée en simulation).
 *    Tm = (Tdép + Tret) / 2, dT = Tdép - Tret.
 *    Le modèle donne la courbe de chauffe idéale et la durée de relance.
 *    Sans ambiance de référence, Tm, dT et Te sont liés par la loi d'eau
 *    elle-même (boucle fermée) : le modèle n'est pas identifiable et l'ECU
 *    ne propose rien (vérifié en simulation).
 *
 * 2) Boucle V3V : essai au relais (Åström-Hägglund) -> gain et période
 *    critiques -> réglage PI (Tyreus-Luyben), avec adaptation du gain à
 *    l'écart Tprim - Tret (le gain de la vanne de mélange lui est proportionnel).
 */
#ifndef IDENT_H
#define IDENT_H

#include "ecu_types.h"
#include "params.h"

#define IDENT_NB_SAMPLES 336u          /* 14 jours de moyennes horaires */
#define IDENT_MIN_SAMPLES 48u

#define IDENT_ROOM_MAX_AGE_S 900u       /* ambiance de référence périmée */
#define IDENT_FLOW_MAX_AGE_S 120u       /* mesure de débit périmée       */

/* Eau à ~60 °C : rho.cp / 3600 -> kW par (m3/h . K) */
#define IDENT_KW_PER_M3H_K 1.1406f

typedef struct {
    uint32_t hour;    /* index horaire absolu (jour * 24 + heure) */
    float    te;
    float    tm;
    float    dt;
    float    ti;      /* ambiance de référence                     */
    float    q;       /* puissance mesurée [kW], < 0 si débit inconnu */
} ident_sample_t;

typedef enum {
    IDENT_MODE_AUCUN = 0,
    IDENT_MODE_DEBIT,        /* débit mesuré : modèle physique en kW   */
    IDENT_MODE_SANS_DEBIT    /* puissance relative (Tm - Ti)^n          */
} ident_mode_t;

typedef struct {
    bool     valid;
    uint8_t  mode;           /* ident_mode_t                         */
    bool     n_identifie;    /* false : n nominal utilisé            */
    uint16_t n;              /* échantillons modèle bâtiment         */
    uint16_t n_em;           /* échantillons stabilisés émetteurs    */
    float    n_exp;          /* exposant d'émission                  */
    float    k_em;           /* kW/K^n (1 en mode sans débit)        */
    float    ua;             /* kW/K (relatif en mode sans débit)    */
    float    c;              /* kWh/K (idem)                         */
    float    g;              /* apports gratuits, kW (idem)          */
    float    c_em;           /* inertie de l'émetteur, kWh/K (dalle) */
    float    tau_h;          /* constante de temps bâtiment [h]      */
    float    ti_moy;         /* ambiance moyenne mesurée [°C]        */
    float    te_equilibre;   /* T ext de non-chauffage [°C]          */
    float    p_base;         /* besoin à T ext de base, 20 °C [kW]   */
    float    r_nom;          /* dT / P à débit nominal (robinets ouverts) */
    float    flow_ratio;     /* variation de débit observée (max / min)   */
    float    r2;             /* modèle bâtiment                      */
    float    r2_em;          /* loi d'émission (mode débit)          */
    float    te_span;        /* étendue de T ext couverte [K]        */
    float    curve_y[HC_NB_PTS];   /* courbe proposée */
} bld_model_t;

typedef enum {
    AT_IDLE = 0,
    AT_ATTENTE,       /* attente de stabilité avant l'essai */
    AT_ESSAI,
    AT_OK,
    AT_ECHEC
} autotune_state_t;

/* Cause d'échec de l'essai au relais (diagnostic, Modbus). */
typedef enum {
    AT_RAISON_AUCUNE = 0,
    AT_RAISON_CONDITIONS,   /* débit, sonde, surchauffe, vanne limitée...   */
    AT_RAISON_DELAI,        /* oscillation non obtenue dans le temps imparti */
    AT_RAISON_IRREGULIER,   /* périodes trop dispersées (perturbations)     */
    AT_RAISON_AMPLITUDE     /* amplitude dans l'hystérésis du relais         */
} at_raison_t;

#define AT_ESSAIS_AUTO   2u      /* relances automatiques après un échec */
#define AT_RELANCE_S     1800u

typedef struct {
    autotune_state_t state;
    uint8_t  raison;        /* at_raison_t du dernier échec            */
    uint8_t  essais_restants;
    uint32_t relance_cnt;
    float    u0;
    float    sp;
    float    d;
    float    eps;
    bool     hi;
    uint32_t t;
    uint32_t t_stable;
    uint32_t t_last_hi;
    float    ymax;
    float    ymin;
    uint8_t  n_cycles;
    float    amp[6];
    float    per[6];
    float    dp_sum;
    uint32_t dp_n;
    float    ku;
    float    pu;
    float    kp;
    float    ti;
    float    dp_ref;
} autotune_t;

typedef struct {
    /* accumulation de l'heure en cours */
    double   s_te, s_tm, s_dt, s_ti, s_q;
    uint32_t n_ok;
    uint32_t n_q;
    uint32_t n_bad;
    uint32_t cur_hour;
    bool     started;
    /* ambiance de référence (sonde ou passerelle sans fil) */
    float    room;
    uint32_t room_age_s;
    /* débit du circuit (pompe communicante, compteur d'énergie) */
    float    flow_m3h;
    uint32_t flow_age_s;
    /* historique, du plus ancien au plus récent */
    ident_sample_t buf[IDENT_NB_SAMPLES];
    uint16_t count;
    bld_model_t model;
    uint32_t    n_fits;
    uint32_t    n_applied;
    autotune_t  at;
} ident_circ_t;

void ident_init(ident_circ_t *id);

/* Nouvelle mesure de l'ambiance de référence du bâtiment. */
void ident_set_room(ident_circ_t *id, float t_room);

/* Nouvelle mesure du débit du circuit [m3/h]. */
void ident_set_flow(ident_circ_t *id, float m3h);
bool ident_flow_ok(const ident_circ_t *id);

/* Appel 1 s. Retourne true quand une nouvelle heure vient d'être clôturée
 * (au changement de jour, le modèle est recalculé). */
bool ident_collect(ident_circ_t *id, const ecu_time_t *now, bool usable,
                   float te, float tdep, float tret);

/* Ajuste le modèle sur les échantillons (fonction pure, testable).
 * n_nom : exposant nominal des émetteurs, utilisé si n n'est pas identifiable. */
bool ident_fit(const ident_sample_t *s, uint16_t n, float n_nom, bld_model_t *out);

/* Courbe idéale pour une ambiance visée, à partir du modèle. */
void ident_curve(const bld_model_t *m, float ti_target,
                 const heating_curve_t *ref, float *y_out);

/* Durée de relance prédite par le modèle [min] pour passer de ti à
 * ti_target avec un départ à t_dep_boost (relance accélérée), T ext te. */
float ident_relance_min(const bld_model_t *m, float ti, float te, float ti_target,
                        float t_dep_boost);

/* Rapproche la courbe paramétrée de la courbe proposée (pas limité). */
bool ident_apply_curve(const bld_model_t *m, circuit_par_t *cp);

/* ---- Essai au relais ---- */
void  autotune_start(autotune_t *at);          /* demande : 1 essai + relances */
void  autotune_restart(autotune_t *at);        /* relance automatique          */
void  autotune_fail(autotune_t *at, at_raison_t raison);
void  autotune_abort(autotune_t *at);
bool  autotune_running(const autotune_t *at);
/* Retourne l'ouverture V3V à appliquer pendant l'essai. */
float autotune_step(autotune_t *at, float sp, float y, float u_pi, float dp,
                    bool usable);

#endif /* IDENT_H */
