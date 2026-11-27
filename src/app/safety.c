/*
 * safety.c - Sécurités.
 *
 * Les coupures sont immédiates (sans temps mini de marche). Rappel : elles
 * doublent la chaîne câblée (pressostat en série sur le brûleur, électrovanne
 * gaz sur l'arrêt d'urgence / la détection gaz) sans la remplacer.
 */
#include "safety.h"
#include "installation.h"
#include "sensors.h"
#include "alarms.h"
#include "io.h"
#include "ecu_util.h"
#include <string.h>

#define PRESS_DELAY_S 10u
#define ALARM_ONLY_DELAY_S 5u

void safety_init(safety_t *s)
{
    memset(s, 0, sizeof(*s));
}

void safety_step(safety_t *s)
{
    memset(s->inhibit_gen, 0, sizeof(s->inhibit_gen));

    for (uint8_t i = 0u; i < g_inst.n_safety; i++) {
        const safety_cfg_t *c = &g_inst.saf[i];
        bool act = io_di_active(c->di);

        if (c->action == SAF_ALARME) {
            /* report simple : filtré contre les rebonds */
            alarm_set(ALC_SECURITE, i, ton(&s->dly_alarm[i], act, ALARM_ONLY_DELAY_S));
            continue;
        }
        alarm_set(ALC_SECURITE, i, act);
        if (!act) {
            continue;
        }
        for (uint8_t g = 0u; g < g_inst.n_gens; g++) {
            bool hit = (c->action == SAF_TOUT) ||
                       (c->action == SAF_GROUPE && g_inst.gen[g].group == c->target) ||
                       (c->action == SAF_GENERATEURS && (c->gen_mask & (1u << g)) != 0u);
            if (hit) {
                s->inhibit_gen[g] = true;
            }
        }
    }

    for (uint8_t i = 0u; i < g_inst.n_press; i++) {
        const press_cfg_t *p = &g_inst.press[i];
        bool ok = sensor_ok(p->ai);
        float v = sensor_val(p->ai);
        alarm_set(ALC_PRESSION_BASSE, i, ton(&s->dly_pmin[i], ok && v < p->p_min, PRESS_DELAY_S));
        alarm_set(ALC_PRESSION_HAUTE, i, ton(&s->dly_pmax[i], ok && v > p->p_max, PRESS_DELAY_S));
    }
}
