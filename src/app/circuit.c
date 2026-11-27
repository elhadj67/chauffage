/*
 * circuit.c - Circuit de chauffage générique.
 *
 *  T départ consigne = courbe(T ext) + k_shift * (T amb consigne - 20 °C)
 *                      (+ influence d'ambiance / relance accélérée)
 *  Vanne de mélange : PI sur T départ mesurée, commande 0-10 V ou 3 points.
 *  Circuit direct    : pas de vanne, la consigne est demandée au groupe.
 */
#include "circuit.h"
#include "params.h"
#include "sensors.h"
#include "io.h"
#include "alarms.h"
#include "ecu_util.h"
#include <string.h>

#define ECART_MAX_K       10.0f
#define ECART_DELAY_S     (30u * 60u)
#define SURCHAUFFE_HYST   5.0f
#define AMB_CORR_MAX_K    10.0f
#define RELANCE_MARGE_MIN 15.0f
#define RELANCE_FIN_K     0.3f
#define ACT3_DEADBAND     1.0f     /* % */
#define ROOM_HYST_K       0.3f     /* circuit direct : tout-ou-rien sur l'ambiance */

static circuit_cfg_t *cfg_of(const circuit_t *c) { return &g_inst.circ[c->idx]; }

void circuit_init(circuit_t *c, uint8_t idx, pump_pair_t *pumps)
{
    memset(c, 0, sizeof(*c));
    c->idx = idx;
    c->pumps = pumps;
    pi_init(&c->pi, g_inst.circ[idx].par.pi_kp, g_inst.circ[idx].par.pi_ti, 0.0f, 100.0f);
    c->mode = CM_ARRET;
    ident_init(&c->id);
}

/* Avance de relance : prédite par le modèle identifié si l'ambiance de
 * référence est disponible, sinon proportionnelle au froid extérieur. */
static uint16_t relance_advance(circuit_t *c, const circuit_par_t *cp, float t_ext)
{
    if (c->id.model.valid && c->room_ok) {
        float m = ident_relance_min(&c->id.model, c->id.room, t_ext, cp->t_amb_confort - 0.2f,
                                    cp->t_dep_max);
        c->relance_min = (m < 0.0f) ? 0.0f : m + RELANCE_MARGE_MIN;
        return (uint16_t)c->relance_min;
    }
    c->relance_min = 0.0f;
    float span = cp->t_amb_confort - g_par.t_ext_base;
    float f = (span > 1.0f) ? (cp->t_amb_confort - t_ext) / span : 0.0f;
    return (uint16_t)(clampf(f, 0.0f, 1.0f) * (float)cp->optim_max_min);
}

static circ_mode_t select_mode(circuit_t *c, const circuit_cfg_t *cfg, const circ_ctx_t *ctx)
{
    const circuit_par_t *cp = &cfg->par;
    const sched_week_t *sched = &g_inst.sched[cfg->sched];
    circ_mode_t m;

    c->relance = false;
    switch ((forced_mode_t)cp->forced_mode) {
    case MODE_FORCE_ARRET:    m = CM_ARRET;    break;
    case MODE_FORCE_HORS_GEL: m = CM_HORS_GEL; break;
    case MODE_FORCE_REDUIT:   m = CM_REDUIT;   break;
    case MODE_FORCE_CONFORT:  m = CM_CONFORT;  break;
    default:
        if (ctx->ete) {
            m = CM_ARRET;
        } else {
            uint16_t now = (uint16_t)(ctx->now.hour * 60u + ctx->now.min);
            if (sched_active(sched, ctx->now.dow, now)) {
                m = CM_CONFORT;
            } else if (sched_active_ahead(sched, &ctx->now, c->relance_adv)) {
                m = CM_CONFORT;
                c->relance = true;
            } else {
                m = CM_REDUIT;
            }
        }
        break;
    }
    /* Protection antigel : jamais d'arrêt complet par grand froid. */
    if (m == CM_ARRET && ctx->t_ext < g_par.t_ext_hors_gel) {
        m = CM_HORS_GEL;
    }
    return m;
}

/* Identification : moyennes horaires, modèle recalculé chaque nuit. */
static void circuit_ident(circuit_t *c, const circ_ctx_t *ctx, bool usable,
                          float t_dep, float t_ret)
{
    circuit_par_t *cpw = &cfg_of(c)->par;
    bld_model_t *m = &c->id.model;

    if (!ident_collect(&c->id, &ctx->now, usable, ctx->t_ext, t_dep, t_ret) ||
        ctx->now.hour != 0u) {
        return;
    }
    (void)ident_fit(c->id.buf, c->id.count, cpw->n_emetteur_nom, m);
    c->id.n_fits++;
    if (m->ua > 0.0f && m->k_em > 0.0f && m->r_nom > 0.0f) {
        /* La courbe est définie pour 20 °C d'ambiance (décalage k_shift ensuite). */
        ident_curve(m, 20.0f, &cpw->curve, m->curve_y);
    }
    if (cpw->ident_auto != 0u && ident_apply_curve(m, cpw)) {
        c->id.n_applied++;
    }
}

/* Servomoteur 3 points : position estimée par intégration du temps de
 * manoeuvre ; en butée, la commande est maintenue (recalage). */
static void drive_3points(circuit_t *c, const circuit_cfg_t *cfg)
{
    float speed = 100.0f / (float)((cfg->travel_s > 0u) ? cfg->travel_s : 150u);
    float err = c->valve - c->act_pos;
    bool open = (c->valve >= 100.0f) || err > ACT3_DEADBAND;
    bool close = !open && ((c->valve <= 0.0f) || err < -ACT3_DEADBAND);

    if (open) {
        c->act_pos = minf(c->act_pos + speed, 100.0f);
    } else if (close) {
        c->act_pos = maxf(c->act_pos - speed, 0.0f);
    }
    io_do(cfg->do_open, open);
    io_do(cfg->do_close, close);
}

/* Mise à jour des mesures externes : ambiance et débit filaires. */
static void read_optional_inputs(circuit_t *c, const circuit_cfg_t *cfg)
{
    if (sensor_ok(cfg->ai_room)) {
        ident_set_room(&c->id, sensor_val(cfg->ai_room));
    }
    if (sensor_ok(cfg->ai_flow)) {
        ident_set_flow(&c->id, maxf(sensor_val(cfg->ai_flow), 0.0f));
    }
}

float circuit_step(circuit_t *c, const circ_ctx_t *ctx)
{
    circuit_cfg_t *cfg = cfg_of(c);
    const circuit_par_t *cp = &cfg->par;
    bool has_valve = (cfg->act != ACT_NONE);
    bool dep_ok = sensor_ok(cfg->ai_dep);
    bool ret_ok = sensor_ok(cfg->ai_ret);
    float t_dep = sensor_val(cfg->ai_dep);
    float t_ret = sensor_val(cfg->ai_ret);
    float demand = 0.0f;

    read_optional_inputs(c, cfg);

    /* Le gain de la vanne de mélange est proportionnel à Tcollecteur - Tret :
     * le gain du PI est adapté pour garder une boucle homogène. */
    bool dp_ok = ret_ok && ctx->t_coll_ok;
    float dp = dp_ok ? ctx->t_coll - t_ret : 0.0f;
    float sched = 1.0f;
    if (cp->pi_dp_ref > 0.0f && dp_ok) {
        sched = clampf(cp->pi_dp_ref / maxf(dp, 3.0f), 0.5f, 2.0f);
    }
    c->pi.kp = cp->pi_kp * sched;
    c->pi.ti = cp->pi_ti;
    c->room_ok = c->id.room_age_s <= IDENT_ROOM_MAX_AGE_S;
    if (ctx->now.sec == 0u || !c->relance_init) {
        c->relance_adv = relance_advance(c, cp, ctx->t_ext);
        c->relance_init = true;
    }
    c->mode = select_mode(c, cfg, ctx);

    float t_amb;
    switch (c->mode) {
    case CM_CONFORT:  t_amb = cp->t_amb_confort;  break;
    case CM_REDUIT:   t_amb = cp->t_amb_reduit;   break;
    case CM_HORS_GEL: t_amb = cp->t_amb_hors_gel; break;
    default:          t_amb = 0.0f;               break;
    }

    /* Sécurité surchauffe (planchers, émetteurs) avec hystérésis. */
    if (dep_ok && t_dep > cp->t_dep_secu) {
        c->overtemp = true;
    } else if (!dep_ok || t_dep < cp->t_dep_secu - SURCHAUFFE_HYST) {
        c->overtemp = false;
    }
    alarm_set(ALC_CIRC_SURCHAUFFE, c->idx, c->overtemp);

    /* Circuit direct : pas de vanne, l'ambiance est tenue en tout-ou-rien sur
     * la pompe (aérothermes...) quand elle est connue. En surchauffe, seul
     * l'arrêt de la pompe protège. */
    if (!has_valve && c->room_ok && c->mode != CM_ARRET) {
        if (c->id.room < t_amb - ROOM_HYST_K) {
            c->room_call = true;
        } else if (c->id.room > t_amb + ROOM_HYST_K) {
            c->room_call = false;
        }
    } else {
        c->room_call = true;
    }
    bool want_pump = (c->mode != CM_ARRET) && (has_valve || (!c->overtemp && c->room_call));
    bool flow = pump_pair_step(c->pumps, want_pump);
    bool loop_ok = flow && dep_ok && !c->overtemp && c->mode != CM_ARRET;

    /* Essai au relais : demandé par l'exploitant, suspendu si les conditions
     * se dégradent (débit, sonde, vanne limitée par la priorité ECS ou le
     * retour froid), relancé automatiquement 30 min après un échec. */
    autotune_t *at = &c->id.at;
    if (c->at_req) {
        c->at_req = false;
        if (has_valve) {
            autotune_start(at);
        }
    }
    if (!has_valve) {
        autotune_abort(at);
    } else if (!loop_ok || ctx->valve_max < 99.0f) {
        autotune_fail(at, AT_RAISON_CONDITIONS);
    } else if (at->state == AT_ECHEC && at->essais_restants > 0u &&
               ++at->relance_cnt >= AT_RELANCE_S) {
        at->essais_restants--;
        autotune_restart(at);
    }

    if (c->mode == CM_ARRET) {
        c->t_set = 0.0f;
        c->valve = 0.0f;
        pi_reset(&c->pi, 0.0f);
    } else {
        c->t_set = hc_eval(&cp->curve, ctx->t_ext) + cp->k_shift * (t_amb - 20.0f);
        if (c->room_ok && c->mode == CM_CONFORT) {
            if (c->relance && c->id.model.valid && c->id.room < t_amb - RELANCE_FIN_K) {
                /* relance accélérée, durée calculée par le modèle */
                c->t_set = cp->t_dep_max;
            } else {
                /* influence d'ambiance en occupation */
                c->t_set += clampf(cp->k_amb * (t_amb - c->id.room), -AMB_CORR_MAX_K, AMB_CORR_MAX_K);
            }
        }
        c->t_set = clampf(c->t_set, cp->t_dep_min, cp->t_dep_max);
        /* une vanne de mélange a besoin d'un collecteur plus chaud que son départ ;
         * un circuit direct sans appel de chaleur ne retient pas le groupe */
        if (has_valve) {
            demand = c->t_set + g_inst.group[cfg->group].margin;
        } else if (c->room_call) {
            demand = c->t_set;
        }

        c->pi.out_max = clampf(ctx->valve_max, 0.0f, 100.0f);
        if (!has_valve) {
            c->valve = flow ? 100.0f : 0.0f;
        } else if (!flow || c->overtemp) {
            /* Pas de débit ou surchauffe : vanne fermée, intégrale recalée. */
            c->valve = 0.0f;
            pi_reset(&c->pi, 0.0f);
        } else if (!dep_ok) {
            /* Mode dégradé : ouverture fixe, l'alarme sonde est déjà levée. */
            c->valve = clampf(cp->valve_fallback, 0.0f, c->pi.out_max);
            pi_reset(&c->pi, c->valve);
        } else {
            c->valve = pi_step(&c->pi, c->t_set - t_dep, 1.0f);
            bool in_test = (at->state == AT_ESSAI);
            if (autotune_running(at)) {
                float u = autotune_step(at, c->t_set, t_dep, c->valve, dp, dp_ok && dp > 5.0f);
                if (at->state == AT_ESSAI) {
                    c->valve = u;
                    pi_reset(&c->pi, at->u0);
                } else if (in_test) {
                    /* fin d'essai : reprise sans à-coup sur l'ouverture d'équilibre */
                    c->valve = at->u0;
                    pi_reset(&c->pi, at->u0);
                    if (at->state == AT_OK) {
                        cfg->par.pi_kp = at->kp;
                        cfg->par.pi_ti = at->ti;
                        cfg->par.pi_dp_ref = at->dp_ref;
                    }
                }
            }
        }
    }

    /* Écart de régulation persistant : production insuffisante, vanne bloquée... */
    bool ecart = flow && dep_ok && !c->overtemp && c->mode != CM_ARRET &&
                 !autotune_running(&c->id.at) &&
                 (c->t_set - t_dep > ECART_MAX_K || (has_valve && t_dep - c->t_set > ECART_MAX_K));
    alarm_set(ALC_CIRC_ECART, c->idx, ton(&c->dly_ecart, ecart, ECART_DELAY_S));

    circuit_ident(c, ctx, loop_ok && ret_ok && ctx->t_ext_ok && !autotune_running(&c->id.at),
                  t_dep, t_ret);

    if (cfg->act == ACT_0_10V) {
        io_ao(cfg->ao_valve, c->valve * 0.1f);
    } else if (cfg->act == ACT_3POINTS) {
        drive_3points(c, cfg);
    }
    return demand;
}
