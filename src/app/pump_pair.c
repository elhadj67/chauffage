/*
 * pump_pair.c - Gestion des pompes simples et doubles.
 */
#include "pump_pair.h"
#include "installation.h"
#include "alarms.h"
#include "io.h"
#include "ecu_util.h"
#include <string.h>

void pump_pair_init(pump_pair_t *p, uint8_t idx)
{
    memset(p, 0, sizeof(*p));
    p->idx = idx;
    p->heads = (g_inst.pump[idx].do_h[1] != NO_CH) ? 2u : 1u;
}

bool pump_pair_all_failed(const pump_pair_t *p)
{
    return p->fault[0] && (p->heads < 2u || p->fault[1]);
}

bool pump_pair_step(pump_pair_t *p, bool request)
{
    const pump_cfg_t *cfg = &g_inst.pump[p->idx];
    uint8_t other;

    /* 1. Défauts : surveillés uniquement sur une tête commandée. */
    for (uint8_t h = 0u; h < p->heads; h++) {
        bool f = p->out[h] && io_di_active(cfg->di_fault[h]);
        if (ton(&p->fault_dly[h], f, PUMP_FAULT_DELAY_S)) {
            p->fault[h] = true;
        }
        alarm_set(ALC_POMPE_TETE, (uint8_t)(2u * p->idx + h), p->fault[h]);
    }
    alarm_set(ALC_POMPE_HS, p->idx, pump_pair_all_failed(p));

    /* 2. Permutation sur défaut. */
    other = (uint8_t)(1u - p->active);
    if (p->heads == 2u && p->fault[p->active] && !p->fault[other]) {
        p->active = other;
        p->run_s = 0u;
    }

    /* 3. Demande et post-fonctionnement (évacuation de la chaleur). */
    bool run;
    if (request) {
        p->postrun_cnt = g_par.pump_postrun_s;
        run = true;
    } else if (p->postrun_cnt > 0u) {
        p->postrun_cnt--;
        run = true;
    } else {
        run = false;
    }

    /* 4. Permutation périodique pour équilibrer l'usure. */
    if (run) {
        p->idle_s = 0u;
        p->run_s++;
        other = (uint8_t)(1u - p->active);
        if (p->heads == 2u && p->run_s >= (uint32_t)g_par.pump_alternate_h * 3600u &&
            !p->fault[other]) {
            p->active = other;
            p->run_s = 0u;
        }
    } else {
        p->idle_s++;
    }

    /* 5. Dégommage : après 24 h d'arrêt, chaque tête tourne quelques secondes. */
    bool exo[2] = { false, false };
    if (run) {
        p->exo_step = 0u;
    } else {
        if (p->exo_step == 0u && p->idle_s >= PUMP_EXERCISE_IDLE_S) {
            p->exo_step = 1u;
            p->exo_cnt = 0u;
        }
        if (p->exo_step != 0u) {
            uint8_t h = (uint8_t)(p->exo_step - 1u);
            exo[h] = !p->fault[h];
            if (++p->exo_cnt >= g_par.pump_exercise_s) {
                p->exo_cnt = 0u;
                p->exo_step++;
                if (p->exo_step > p->heads) {
                    p->exo_step = 0u;
                    p->idle_s = 0u;
                }
            }
        }
    }

    for (uint8_t h = 0u; h < 2u; h++) {
        p->out[h] = h < p->heads &&
                    ((run && p->active == h && !p->fault[h]) || exo[h]);
        if (p->out[h]) {
            p->hours_s[h]++;
        }
        io_do(cfg->do_h[h], p->out[h]);
    }
    return p->out[0] || p->out[1];
}

void pump_pair_ack(pump_pair_t *p)
{
    p->fault[0] = false;
    p->fault[1] = false;
}

bool pump_pair_running(const pump_pair_t *p)
{
    return p->out[0] || p->out[1];
}
