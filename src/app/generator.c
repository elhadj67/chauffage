/*
 * generator.c - Groupes de production et cascade de générateurs.
 *
 * Rappel : les sécurités logicielles complètent mais ne remplacent pas la
 * chaîne câblée de chaque générateur (STB, pressostats, électrovanne gaz...).
 */
#include "generator.h"
#include "installation.h"
#include "params.h"
#include "sensors.h"
#include "alarms.h"
#include "io.h"
#include "ecu_util.h"
#include <string.h>

#define FAULT_DELAY_S       5u
#define OVERTEMP_MARGIN_K   5.0f     /* au-delà du départ maxi           */
#define OVERTEMP_RESET_K    10.0f
#define RET_COLD_DELAY_S    60u
#define RET_VALVE_GAIN      10.0f    /* % de fermeture par K sous le mini */
#define RET_VALVE_MIN       20.0f
#define STAGE2_DELAY_S      120u
#define INSUFF_K            10.0f
#define INSUFF_DELAY_S      (30u * 60u)

static const gen_cfg_t *gcfg(const gen_t *g) { return &g_inst.gen[g->idx]; }

void generators_init(gen_t gens[], group_t groups[], pump_pair_t pumps[])
{
    for (uint8_t i = 0u; i < g_inst.n_gens; i++) {
        gen_t *g = &gens[i];
        memset(g, 0, sizeof(*g));
        g->idx = i;
        g->pump = (g_inst.gen[i].pump != NO_OBJ) ? &pumps[g_inst.gen[i].pump] : 0;
        g->t_state = g_inst.gen[i].min_off_s;     /* démarrage immédiat autorisé */
    }
    for (uint8_t i = 0u; i < g_inst.n_groups; i++) {
        group_t *gp = &groups[i];
        memset(gp, 0, sizeof(*gp));
        gp->idx = i;
        gp->valve_max = 100.0f;
        pi_init(&gp->pi, g_par.cascade_kp, g_par.cascade_ti, 0.0f, 100.0f);
    }
}

void generators_ack(gen_t gens[])
{
    (void)gens;   /* les défauts générateurs suivent le report du générateur */
}

bool group_has_available(const group_t *gp)
{
    return gp->p_avail_kw > 0.0f;
}

/* Clé d'ordre d'appel : rang, puis tranche d'heures de marche (permutation),
 * puis index. Plus petite clé = appelé en premier. */
static uint32_t order_key(const gen_t *g, uint16_t rotation_h)
{
    uint32_t slot = 0u;
    if (rotation_h > 0u) {
        slot = g->run_s / ((uint32_t)rotation_h * 3600u);
        if (slot > 999u) {
            slot = 999u;
        }
    }
    return (uint32_t)gcfg(g)->rank * 1000000u + slot * 100u + g->idx;
}

static void update_status(gen_t *g, const group_t *gp, float t_ext, bool inhibit)
{
    const gen_cfg_t *c = gcfg(g);

    if (ton(&g->dly_fault, io_di_active(c->di_fault), FAULT_DELAY_S)) {
        g->fault = true;
    } else if (!io_di_active(c->di_fault)) {
        g->fault = false;      /* réarmé sur le générateur lui-même */
    }
    alarm_set(ALC_GEN_DEFAUT, g->idx, g->fault);

    if (sensor_ok(c->ai_dep)) {
        float t = sensor_val(c->ai_dep);
        if (t > c->t_dep_max + OVERTEMP_MARGIN_K) {
            g->overtemp = true;
        } else if (t < c->t_dep_max - OVERTEMP_RESET_K) {
            g->overtemp = false;
        }
    }
    alarm_set(ALC_GEN_SURCHAUFFE, g->idx, g->overtemp);

    bool pump_hs = (g->pump != 0) && pump_pair_all_failed(g->pump);
    bool domain = true;
    if (c->type == GEN_PAC) {
        domain = t_ext >= c->t_ext_min && (gp->t_set <= 0.0f || gp->t_set <= c->t_dep_max);
    }
    g->inhibited = inhibit;
    g->available = !g->fault && !g->overtemp && !inhibit && !pump_hs && domain &&
                   c->hors_service == 0u;
}

static void switch_gen(gen_t *g, bool on)
{
    if (g->on != on) {
        g->on = on;
        g->t_state = 0u;
        if (on) {
            g->starts++;
        }
    }
}

/* Thermostat interne (TOR, 2 allures) sur le collecteur ou le départ propre. */
static bool thermostat(const gen_t *g, const group_t *gp, float band)
{
    const gen_cfg_t *c = gcfg(g);
    float t;
    if (gp->t_coll_ok) {
        t = gp->t_coll;
    } else if (sensor_ok(c->ai_dep)) {
        t = sensor_val(c->ai_dep);
    } else {
        return true;          /* aveugle : le générateur se limite seul */
    }
    if (g->burner) {
        return t < gp->t_set + band;
    }
    return t < gp->t_set - band;
}

static void drive_outputs(gen_t *g, group_t *gp)
{
    const gen_cfg_t *c = gcfg(g);
    const group_cfg_t *gc = &g_inst.group[gp->idx];
    float set = minf(gp->t_set, c->t_dep_max);

    if (!g->on) {
        g->burner = false;
        g->stage2 = false;
        g->load_pct = 0.0f;
    } else {
        switch ((gen_cmd_t)c->cmd) {
        case GEN_CMD_CONSIGNE:
            g->burner = true;
            g->load_pct = 100.0f;
            break;
        case GEN_CMD_PUISSANCE:
            g->burner = true;
            g->load_pct = clampf(gp->demand_pct, c->p_min_pct, 100.0f);
            break;
        case GEN_CMD_TOR:
            g->burner = thermostat(g, gp, gc->stage_band);
            g->load_pct = g->burner ? 100.0f : 0.0f;
            break;
        case GEN_CMD_2ALLURES:
        default:
            g->burner = thermostat(g, gp, gc->stage_band);
            /* allure 2 si le collecteur reste sous la consigne */
            if (g->burner && gp->t_coll_ok && gp->t_coll < gp->t_set - 1.0f) {
                if (ton(&g->dly_s2, true, STAGE2_DELAY_S)) {
                    g->stage2 = true;
                }
            } else {
                g->dly_s2 = 0u;
                if (!g->burner || !gp->t_coll_ok || gp->t_coll > gp->t_set + 1.0f) {
                    g->stage2 = false;
                }
            }
            g->load_pct = g->burner ? (g->stage2 ? 100.0f : c->p_min_pct) : 0.0f;
            break;
        }
    }
    if (g->burner) {
        g->run_s++;
    }

    io_do(c->do_enable, g->burner);
    io_do(c->do_stage2, g->stage2);
    if (c->cmd == GEN_CMD_CONSIGNE) {
        io_ao(c->ao_cmd, g->on ? set * c->ao_scale : 0.0f);
    } else if (c->cmd == GEN_CMD_PUISSANCE) {
        io_ao(c->ao_cmd, g->burner ? g->load_pct * c->ao_scale : 0.0f);
    }
    if (g->pump != 0) {
        (void)pump_pair_step(g->pump, g->on);
    }
}

/* Protection de retour froid : limitation des vannes du groupe. */
static void return_protection(gen_t *g, group_t *gp, float *valve_max)
{
    const gen_cfg_t *c = gcfg(g);
    const group_cfg_t *gc = &g_inst.group[gp->idx];
    uint8_t ai = sensor_ok(c->ai_ret) ? c->ai_ret : gc->ai_ret;
    bool cold = false;

    if (g->on && c->t_ret_min > 0.0f && sensor_ok(ai)) {
        float deficit = c->t_ret_min - sensor_val(ai);
        if (deficit > 0.0f) {
            *valve_max = minf(*valve_max, clampf(100.0f - RET_VALVE_GAIN * deficit,
                                                 RET_VALVE_MIN, 100.0f));
            cold = true;
        }
    }
    g->ret_cold = ton(&g->dly_ret, cold, RET_COLD_DELAY_S);
    alarm_set(ALC_GEN_RETOUR_FROID, g->idx, g->ret_cold);
}

void group_step(group_t *gp, gen_t gens[], float demand, float t_ext, const bool inhibit[])
{
    const group_cfg_t *gc = &g_inst.group[gp->idx];
    uint8_t members[MAX_GENS];
    uint8_t nm = 0u;

    for (uint8_t i = 0u; i < g_inst.n_gens; i++) {
        if (g_inst.gen[i].group == gp->idx) {
            members[nm++] = i;
        }
    }

    gp->t_set = (demand > 0.0f) ? minf(demand, gc->t_max) : 0.0f;

    /* Température collecteur : sonde du groupe, sinon départs des générateurs. */
    gp->t_coll_ok = sensor_ok(gc->ai_dep);
    gp->t_coll = sensor_val(gc->ai_dep);
    if (!gp->t_coll_ok) {
        for (uint8_t k = 0u; k < nm; k++) {
            const gen_t *g = &gens[members[k]];
            if (g->on && sensor_ok(gcfg(g)->ai_dep)) {
                gp->t_coll = gp->t_coll_ok ? maxf(gp->t_coll, sensor_val(gcfg(g)->ai_dep))
                                           : sensor_val(gcfg(g)->ai_dep);
                gp->t_coll_ok = true;
            }
        }
    }

    /* 1. État des générateurs. */
    gp->p_avail_kw = 0.0f;
    for (uint8_t k = 0u; k < nm; k++) {
        gen_t *g = &gens[members[k]];
        update_status(g, gp, t_ext, inhibit[g->idx]);
        g->t_state++;
        if (g->available) {
            gp->p_avail_kw += gcfg(g)->p_nom_kw;
        } else {
            switch_gen(g, false);          /* retrait immédiat */
        }
    }

    /* 2. Demande de puissance (PI du collecteur). */
    if (gp->t_set <= 0.0f) {
        pi_reset(&gp->pi, 0.0f);
        gp->demand_pct = 0.0f;
    } else if (gp->t_coll_ok) {
        gp->pi.kp = g_par.cascade_kp;
        gp->pi.ti = g_par.cascade_ti;
        gp->demand_pct = pi_step(&gp->pi, gp->t_set - gp->t_coll, 1.0f);
    } else {
        gp->demand_pct = 100.0f;           /* aveugle : chaque générateur se limite */
    }

    /* 3. Ordre d'appel des générateurs disponibles. */
    uint8_t order[MAX_GENS];
    uint8_t no = 0u;
    for (uint8_t k = 0u; k < nm; k++) {
        gen_t *g = &gens[members[k]];
        if (!g->available) {
            continue;
        }
        uint32_t key = order_key(g, gc->rotation_h);
        uint8_t j = no++;
        while (j > 0u && order_key(&gens[order[j - 1u]], gc->rotation_h) > key) {
            order[j] = order[j - 1u];
            j--;
        }
        order[j] = g->idx;
    }

    /* 4. Étagement. */
    gp->n_on = 0u;
    for (uint8_t k = 0u; k < no; k++) {
        if (gens[order[k]].on) {
            gp->n_on++;
        }
    }
    bool below = gp->t_coll_ok && gp->t_coll < gp->t_set - gc->stage_band;
    bool above = gp->t_coll_ok && gp->t_coll > gp->t_set + gc->stage_band;

    if (gp->t_set <= 0.0f) {
        /* plus de besoin : arrêt après le temps mini de marche */
        for (uint8_t k = 0u; k < no; k++) {
            gen_t *g = &gens[order[k]];
            if (g->on && g->t_state >= gcfg(g)->min_on_s) {
                switch_gen(g, false);
            }
        }
        gp->t_up = gp->t_down = 0u;
    } else if (gp->n_on == 0u) {
        /* au moins un générateur dès qu'il y a un besoin */
        for (uint8_t k = 0u; k < no; k++) {
            gen_t *g = &gens[order[k]];
            if (g->t_state >= gcfg(g)->min_off_s) {
                switch_gen(g, true);
                break;
            }
        }
        gp->t_up = gp->t_down = 0u;
    } else {
        if (ton(&gp->t_up, below && gp->demand_pct >= 95.0f, gc->stage_up_s)) {
            for (uint8_t k = 0u; k < no; k++) {
                gen_t *g = &gens[order[k]];
                if (!g->on && g->t_state >= gcfg(g)->min_off_s) {
                    switch_gen(g, true);
                    gp->t_up = 0u;
                    break;
                }
            }
        }
        if (ton(&gp->t_down, above && gp->n_on > 1u, gc->stage_down_s)) {
            for (int k = (int)no - 1; k >= 0; k--) {
                gen_t *g = &gens[order[k]];
                if (g->on && g->t_state >= gcfg(g)->min_on_s) {
                    switch_gen(g, false);
                    gp->t_down = 0u;
                    break;
                }
            }
        }
    }

    /* 5. Commandes, retour froid, puissance engagée. */
    float valve_max = 100.0f;
    gp->p_on_kw = 0.0f;
    gp->n_on = 0u;
    for (uint8_t k = 0u; k < nm; k++) {
        gen_t *g = &gens[members[k]];
        drive_outputs(g, gp);
        return_protection(g, gp, &valve_max);
        if (g->on) {
            gp->n_on++;
            gp->p_on_kw += gcfg(g)->p_nom_kw;
        }
    }
    gp->valve_max = valve_max;

    /* 6. Alarmes du groupe. */
    gp->indisponible = gp->t_set > 0.0f && gp->p_avail_kw <= 0.0f;
    alarm_set(ALC_PROD_INDISPONIBLE, gp->idx, gp->indisponible);
    bool saturated = gp->n_on >= no;
    gp->insuffisant = ton(&gp->dly_insuff,
                          gp->t_set > 0.0f && saturated && gp->t_coll_ok &&
                          gp->t_coll < gp->t_set - INSUFF_K, INSUFF_DELAY_S);
    alarm_set(ALC_PROD_INSUFFISANTE, gp->idx, gp->insuffisant);
}
