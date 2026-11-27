/*
 * metering.c - Comptage et DJU (méthode météo : (Tmin + Tmax) / 2).
 */
#include "metering.h"
#include "installation.h"
#include "params.h"
#include "io_hal.h"
#include "alarms.h"
#include <string.h>

void metering_init(metering_t *mt)
{
    memset(mt, 0, sizeof(*mt));
    for (uint8_t i = 0u; i < g_inst.n_meters; i++) {
        mt->m[i].last_cnt = hal_pulse_count(g_inst.meter[i].di);
    }
}

void metering_step(metering_t *mt, const ecu_time_t *now, float t_ext, bool t_ext_ok)
{
    if (!mt->started) {
        mt->day = now->day_count;
        mt->t_min = t_ext;
        mt->t_max = t_ext;
        mt->started = true;
    }

    /* Changement de jour : DJU de la veille, bascule des compteurs journaliers. */
    if (now->day_count != mt->day) {
        float t_moy = 0.5f * (mt->t_min + mt->t_max);
        float dju = g_par.dju_base - t_moy;
        mt->dju_hier = (dju > 0.0f) ? dju : 0.0f;
        mt->dju_total += mt->dju_hier;
        for (uint8_t i = 0u; i < g_inst.n_meters; i++) {
            mt->m[i].yday = mt->m[i].day;
            mt->m[i].day = 0.0;
        }
        mt->day = now->day_count;
        mt->t_min = t_ext;
        mt->t_max = t_ext;
    }
    if (t_ext_ok) {
        if (t_ext < mt->t_min) { mt->t_min = t_ext; }
        if (t_ext > mt->t_max) { mt->t_max = t_ext; }
    }

    for (uint8_t i = 0u; i < g_inst.n_meters; i++) {
        const meter_cfg_t *c = &g_inst.meter[i];
        meter_t *m = &mt->m[i];
        uint32_t cnt = hal_pulse_count(c->di);
        uint32_t delta = cnt - m->last_cnt;       /* gère le débordement */
        m->last_cnt = cnt;
        double v = (double)delta * (double)c->unit_per_imp;
        m->total += v;
        m->day += v;
        /* consommation journalière excessive : fuite d'appoint, dérive... */
        alarm_set(ALC_COMPTAGE_EXCES, i,
                  c->max_per_day > 0.0f && m->day > (double)c->max_per_day);
    }
}

double metering_kwh(const metering_t *mt, uint8_t idx)
{
    return mt->m[idx].total * (double)g_inst.meter[idx].kwh_per_unit;
}
