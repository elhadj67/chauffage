/*
 * control.c - Briques de régulation.
 */
#include "control.h"
#include "ecu_util.h"

void pi_init(pi_t *pi, float kp, float ti, float out_min, float out_max)
{
    pi->kp = kp;
    pi->ti = ti;
    pi->out_min = out_min;
    pi->out_max = out_max;
    pi_reset(pi, out_min);
}

void pi_reset(pi_t *pi, float out)
{
    pi->out = clampf(out, pi->out_min, pi->out_max);
    pi->integ = pi->out;
}

float pi_step(pi_t *pi, float err, float dt)
{
    float p = pi->kp * err;

    if (pi->ti > 0.0f) {
        pi->integ += pi->kp * err * dt / pi->ti;
    }
    pi->integ = clampf(pi->integ, pi->out_min, pi->out_max);

    float u = p + pi->integ;
    /* Anti-emballement : l'intégrale est ramenée pour que la sortie reste
     * sur la butée, ce qui permet de quitter la saturation sans retard. */
    if (u > pi->out_max) {
        if (pi->integ > pi->out_max - p) {
            pi->integ = maxf(pi->out_max - p, pi->out_min);
        }
        u = pi->out_max;
    } else if (u < pi->out_min) {
        if (pi->integ < pi->out_min - p) {
            pi->integ = clampf(pi->out_min - p, pi->out_min, pi->out_max);
        }
        u = pi->out_min;
    }
    pi->out = u;
    return u;
}

float hc_eval(const heating_curve_t *c, float t_ext)
{
    if (t_ext <= c->x[0]) {
        return c->y[0];
    }
    for (unsigned k = 1u; k < HC_NB_PTS; k++) {
        if (t_ext <= c->x[k]) {
            float f = (t_ext - c->x[k - 1u]) / (c->x[k] - c->x[k - 1u]);
            return c->y[k - 1u] + f * (c->y[k] - c->y[k - 1u]);
        }
    }
    return c->y[HC_NB_PTS - 1u];
}

void sched_set(sched_week_t *w, uint8_t day_mask, uint8_t period, uint16_t start, uint16_t end)
{
    if (period >= SCHED_MAX_PERIODS) {
        return;
    }
    for (unsigned d = 0u; d < 7u; d++) {
        if ((day_mask & (1u << d)) != 0u) {
            w->day[d][period].start_min = start;
            w->day[d][period].end_min = end;
        }
    }
}

bool sched_active(const sched_week_t *w, uint8_t dow, uint16_t minute)
{
    for (unsigned p = 0u; p < SCHED_MAX_PERIODS; p++) {
        const sched_period_t *pp = &w->day[dow % 7u][p];
        if (pp->end_min > pp->start_min &&
            minute >= pp->start_min && minute < pp->end_min) {
            return true;
        }
    }
    return false;
}

bool sched_active_ahead(const sched_week_t *w, const ecu_time_t *t, uint16_t ahead_min)
{
    int32_t now = (int32_t)t->hour * 60 + (int32_t)t->min;

    if (sched_active(w, t->dow, (uint16_t)now)) {
        return true;
    }
    for (int32_t d = 0; d < 2; d++) {
        uint8_t dow = (uint8_t)((t->dow + d) % 7);
        for (unsigned p = 0u; p < SCHED_MAX_PERIODS; p++) {
            const sched_period_t *pp = &w->day[dow][p];
            if (pp->end_min <= pp->start_min) {
                continue;
            }
            int32_t start = (int32_t)pp->start_min + d * 1440;
            if (start > now && start <= now + (int32_t)ahead_min) {
                return true;
            }
        }
    }
    return false;
}
