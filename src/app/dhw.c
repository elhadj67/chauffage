/*
 * dhw.c - Productions d'ECS.
 */
#include "dhw.h"
#include "installation.h"
#include "sensors.h"
#include "alarms.h"
#include "io.h"
#include "ecu_util.h"
#include <string.h>

static const dhw_cfg_t *dcfg(const dhw_t *d) { return &g_inst.dhw[d->idx]; }

void dhw_init(dhw_t *d, uint8_t idx, pump_pair_t pumps[])
{
    const dhw_cfg_t *c = &g_inst.dhw[idx];
    memset(d, 0, sizeof(*d));
    d->idx = idx;
    d->charge = &pumps[c->pump_charge];
    d->bouclage = (c->pump_boucl != NO_OBJ) ? &pumps[c->pump_boucl] : 0;
    d->t_cons = c->t_cons;
}

/* Choc anti-légionelle. Critère de réussite : retour de bouclage (si mesuré)
 * ou bas du ballon ECS, au-dessus de t_legio_ok pendant legio_hold_min. */
static void legio_step(dhw_t *d, const ecu_time_t *now)
{
    const dhw_cfg_t *c = dcfg(d);
    uint8_t ai_ok = (c->ai_ecs_ret != NO_CH) ? c->ai_ecs_ret : c->ai_bot;
    bool ok_valid = sensor_ok(ai_ok);
    float t_ok = sensor_val(ai_ok);
    uint32_t timeout = (uint32_t)c->legio_timeout_min * 60u;

    switch (d->legio) {
    case LEGIO_IDLE:
        if (c->legio_dow < 7u && now->dow == c->legio_dow && now->hour == c->legio_hour &&
            (!d->legio_done_once || now->day_count != d->legio_last_day)) {
            d->legio = LEGIO_CHAUFFE;
            d->legio_cnt = 0u;
            d->legio_hold = 0u;
            d->legio_last_day = now->day_count;
            d->legio_done_once = true;
        }
        break;
    case LEGIO_CHAUFFE:
        if (ok_valid && t_ok >= c->t_legio_ok) {
            d->legio = LEGIO_MAINTIEN;
        }
        break;
    case LEGIO_MAINTIEN:
        if (ok_valid && t_ok >= c->t_legio_ok - 2.0f) {
            d->legio_hold++;
        }
        if (d->legio_hold >= (uint32_t)c->legio_hold_min * 60u) {
            d->legio = LEGIO_IDLE;
            d->legio_failed = false;
            d->legio_ok_count++;
        }
        break;
    }
    if (d->legio != LEGIO_IDLE && ++d->legio_cnt > timeout) {
        d->legio = LEGIO_IDLE;
        d->legio_failed = true;
    }
    alarm_set(ALC_LEGIO_ECHEC, d->idx, d->legio_failed);
}

float dhw_step(dhw_t *d, const ecu_time_t *now, float t_coll, bool t_coll_ok, bool prod_ok)
{
    const dhw_cfg_t *c = dcfg(d);

    legio_step(d, now);
    d->t_cons = (d->legio != LEGIO_IDLE) ? c->t_legio : c->t_cons;

    /* Sondes ballon : chacune sert de secours à l'autre. */
    bool h_ok = sensor_ok(c->ai_top);
    bool b_ok = sensor_ok(c->ai_bot);
    float t_haut = h_ok ? sensor_val(c->ai_top) : sensor_val(c->ai_bot);
    float t_bas = b_ok ? sensor_val(c->ai_bot) : sensor_val(c->ai_top);

    /* Démarrage : sonde haute (stock d'ECS entamé) ou sonde basse (pré-charge :
     * le ballon est rechargé avant d'être épuisé, le collecteur a le temps de
     * monter en température). L'arrêt se fait sur la sonde basse. */
    bool start = (t_haut < d->t_cons - c->hyst_on) || (t_bas < d->t_cons - c->bas_start);

    if (!h_ok && !b_ok) {
        d->charging = true;    /* aveugle : on maintient le stock chaud */
    } else if (!d->charging && start) {
        d->charging = true;
    } else if (!d->charging && d->legio != LEGIO_IDLE && t_bas < d->t_cons - c->hyst_off) {
        d->charging = true;    /* choc thermique : tout le volume doit monter */
    } else if (d->charging && t_bas >= d->t_cons - c->hyst_off) {
        d->charging = false;
    }

    /* La pompe de charge ne tourne que si le collecteur est plus chaud que le
     * bas du ballon : on évite de déstocker pendant la montée en température. */
    bool pump_req = d->charging && prod_ok &&
                    (!t_coll_ok || !b_ok || t_coll >= t_bas + c->delta_charge);
    (void)pump_pair_step(d->charge, pump_req);

    d->prio_active = (c->prio != 0u) && d->charging && prod_ok && t_coll_ok &&
                     t_coll < d->t_cons + c->delta_charge;

    /* Appoint électrique : seulement si la production du groupe est perdue. */
    d->resist_on = d->charging && !prod_ok && c->do_resist != NO_CH;
    io_do(c->do_resist, d->resist_on);

    alarm_set(ALC_CHARGE_LENTE, d->idx,
              ton(&d->charge_s, d->charging, (uint32_t)c->charge_max_min * 60u));

    /* Préparateur et bouclage. */
    io_do(c->do_valid, true);
    io_do(c->do_choc, d->legio != LEGIO_IDLE);
    bool boucl = false;
    if (d->bouclage != 0) {
        bool req = true;
        if (c->sched_boucl != NO_OBJ) {
            uint16_t minute = (uint16_t)(now->hour * 60u + now->min);
            req = sched_active(&g_inst.sched[c->sched_boucl], now->dow, minute);
        }
        boucl = pump_pair_step(d->bouclage, req);
    }

    /* Surveillance sanitaire (hors choc thermique). */
    bool idle = (d->legio == LEGIO_IDLE);
    alarm_set(ALC_ECS_RETOUR_BAS, d->idx,
              ton(&d->dly_ret_bas, idle && boucl && sensor_ok(c->ai_ecs_ret) &&
                  sensor_val(c->ai_ecs_ret) < c->t_ret_min, 30u * 60u));
    alarm_set(ALC_ECS_TROP_CHAUDE, d->idx,
              ton(&d->dly_trop_chaud, idle && sensor_ok(c->ai_ecs_dep) &&
                  sensor_val(c->ai_ecs_dep) > c->t_dep_max, 5u * 60u));

    return d->charging ? d->t_cons + c->margin : 0.0f;
}
