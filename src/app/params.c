/*
 * params.c - Valeurs par défaut.
 *
 * Courbes recalculées pour 20 °C d'ambiance à T ext de base -7 °C (Paris),
 * à partir du régime nominal et de l'exposant d'émission de chaque type.
 * L'identification automatique (ident.c) les corrige ensuite sur site.
 */
#include "params.h"

ecu_params_t g_par;

typedef struct {
    heating_curve_t curve;
    float t_dep_min;
    float t_dep_max;
    float t_dep_secu;
    float k_shift;
    float n;
} emit_defaults_t;

static const emit_defaults_t s_emit[EMIT_COUNT] = {
    [EMIT_RADIATEUR] = {
        .curve = { .x = { -10, -7, 0, 10, 18 }, .y = { 80, 75, 63, 44, 27 } },
        .t_dep_min = 20, .t_dep_max = 80, .t_dep_secu = 90, .k_shift = 2.5f, .n = 1.3f },
    [EMIT_PLANCHER] = {
        .curve = { .x = { -10, -7, 0, 10, 18 }, .y = { 42, 40, 35, 28, 22 } },
        .t_dep_min = 20, .t_dep_max = 45, .t_dep_secu = 50, .k_shift = 1.0f, .n = 1.1f },
    [EMIT_VENTILO] = {
        .curve = { .x = { -10, -7, 0, 10, 18 }, .y = { 62, 60, 51, 37, 24 } },
        .t_dep_min = 20, .t_dep_max = 70, .t_dep_secu = 80, .k_shift = 2.0f, .n = 1.0f },
    [EMIT_AEROTHERME] = {
        .curve = { .x = { -10, -7, 0, 10, 18 }, .y = { 82, 80, 67, 46, 27 } },
        .t_dep_min = 20, .t_dep_max = 85, .t_dep_secu = 95, .k_shift = 3.0f, .n = 1.0f },
};

void circuit_par_defaults(circuit_par_t *c, emit_type_t emitter)
{
    const emit_defaults_t *e = &s_emit[(emitter < EMIT_COUNT) ? emitter : EMIT_RADIATEUR];

    c->curve          = e->curve;
    c->t_amb_confort  = 20.0f;
    c->t_amb_reduit   = 17.0f;
    c->t_amb_hors_gel = 8.0f;
    c->k_shift        = e->k_shift;
    c->k_amb          = 3.0f;
    c->t_dep_min      = e->t_dep_min;
    c->t_dep_max      = e->t_dep_max;
    c->t_dep_secu     = e->t_dep_secu;
    c->pi_kp          = 3.0f;
    c->pi_ti          = 180.0f;
    c->valve_fallback = 30.0f;
    c->forced_mode    = MODE_AUTO;
    c->optim_max_min  = 120u;
    c->pi_dp_ref      = 0.0f;
    c->ident_auto     = 0u;
    c->n_emetteur_nom = e->n;
}

bool circuit_par_valid(const circuit_par_t *c)
{
    for (unsigned k = 1u; k < HC_NB_PTS; k++) {
        if (c->curve.x[k] <= c->curve.x[k - 1u]) {
            return false;
        }
    }
    return c->t_amb_reduit <= c->t_amb_confort &&
           c->t_amb_hors_gel <= c->t_amb_reduit &&
           c->t_dep_min < c->t_dep_max &&
           c->t_dep_max < c->t_dep_secu &&
           c->forced_mode <= MODE_FORCE_CONFORT &&
           c->n_emetteur_nom >= 1.0f && c->n_emetteur_nom <= 1.5f;
}

void params_set_defaults(ecu_params_t *p)
{
    p->t_non_chauffage      = 17.0f;
    p->t_non_chauffage_hyst = 1.0f;
    p->t_ext_hors_gel       = 3.0f;
    p->t_ext_fallback       = 0.0f;
    p->t_ext_base           = -7.0f;
    p->t_ext_moy_tau_h      = 12.0f;

    p->pump_postrun_s    = 300u;
    p->pump_alternate_h  = 168u;
    p->pump_exercise_s   = 30u;

    p->cascade_kp = 4.0f;
    p->cascade_ti = 600.0f;

    p->dju_base = 18.0f;
}
