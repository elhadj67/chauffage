/*
 * params.h - Paramètres de réglage : globaux (g_par) et par circuit
 * (circuit_par_t, stocké dans la configuration de chaque circuit).
 */
#ifndef PARAMS_H
#define PARAMS_H

#include "ecu_types.h"

typedef struct {
    float x[HC_NB_PTS];   /* T extérieure [°C], croissante      */
    float y[HC_NB_PTS];   /* T départ pour 20 °C d'ambiance     */
} heating_curve_t;

typedef enum {
    MODE_AUTO = 0,
    MODE_FORCE_ARRET,
    MODE_FORCE_HORS_GEL,
    MODE_FORCE_REDUIT,
    MODE_FORCE_CONFORT
} forced_mode_t;

/* Type d'émetteurs d'un circuit : fixe les réglages par défaut. */
typedef enum {
    EMIT_RADIATEUR = 0,      /* 75/60 °C, n = 1,3                  */
    EMIT_PLANCHER,           /* 40/33 °C, n = 1,1, sécurité 50 °C  */
    EMIT_VENTILO,            /* ventilo-convecteurs 60/50, n = 1,0 */
    EMIT_AEROTHERME,         /* aérothermes 80/60, n = 1,0         */
    EMIT_COUNT
} emit_type_t;

typedef struct {
    heating_curve_t curve;
    float    t_amb_confort;     /* consigne d'ambiance confort [°C]          */
    float    t_amb_reduit;
    float    t_amb_hors_gel;
    float    k_shift;           /* K de départ par K d'ambiance              */
    float    k_amb;             /* influence d'ambiance mesurée (0 = sans)   */
    float    t_dep_min;
    float    t_dep_max;         /* limite haute de consigne                  */
    float    t_dep_secu;        /* coupure (planchers : 50 °C)               */
    float    pi_kp;             /* %/K                                       */
    float    pi_ti;             /* s                                         */
    float    valve_fallback;    /* % d'ouverture si sonde départ HS          */
    uint16_t forced_mode;       /* forced_mode_t                             */
    uint16_t optim_max_min;     /* avance max de relance à T ext de base     */
    float    pi_dp_ref;         /* Tprim-Tret lors de l'auto-réglage (0 = gain fixe) */
    uint16_t ident_auto;        /* 1 = la courbe suit le modèle identifié    */
    float    n_emetteur_nom;    /* exposant nominal, si n non identifiable   */
} circuit_par_t;

typedef struct {
    /* Température extérieure */
    float    t_non_chauffage;      /* coupure été sur T ext moyenne       */
    float    t_non_chauffage_hyst;
    float    t_ext_hors_gel;       /* mise hors gel des circuits arrêtés  */
    float    t_ext_fallback;       /* valeur de repli si sonde HS         */
    float    t_ext_base;           /* T ext de base (dimensionnement)     */
    float    t_ext_moy_tau_h;      /* constante de temps inertie bâtiment */

    /* Pompes */
    uint16_t pump_postrun_s;
    uint16_t pump_alternate_h;
    uint16_t pump_exercise_s;

    /* Cascade de production */
    float    cascade_kp;           /* %/K                                 */
    float    cascade_ti;           /* s                                   */

    /* Degrés-jours */
    float    dju_base;
} ecu_params_t;

extern ecu_params_t g_par;

void params_set_defaults(ecu_params_t *p);
void circuit_par_defaults(circuit_par_t *c, emit_type_t emitter);
bool circuit_par_valid(const circuit_par_t *c);

#endif /* PARAMS_H */
