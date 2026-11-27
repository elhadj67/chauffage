/*
 * main_sim.c - Simulation en boucle fermée : ECU + modèle de chaufferie,
 * pour n'importe quel site décrit dans cfg/ et sim/sim_sites.c.
 *
 * Usage : ecu_sim [site] [fichier.csv] [jours] [var|const] [mesure|sans] [T_robinets]
 *         ecu_sim [site] --io        liste des points d'E/S générée
 *         ecu_sim_bus [site] ...     même simulation, l'ECU passant par le bus
 *                                    CAN FD et des modules d'E/S simulés
 *         ecu_sim_bus [site] --cablage   plan des modules et plan de câblage
 *         ecu_sim_bus ... --boitier  produit « coffret » : E/S intégrées
 *                                    (adresses 1 à 6) + modules d'extension
 *   site         : transvaal (défaut) | demo
 *   var/const    : débit des circuits variable (robinets thermostatiques +
 *                  ralenti de nuit) ou constant
 *   mesure/sans  : débit communiqué à l'ECU (pompes communicantes) ou non
 *   T_robinets   : consigne des robinets thermostatiques (20,5 °C)
 *
 * Bruit de mesure 0,1 K ; ambiance de référence transmise par radio
 * (1 mesure / min) pour les circuits sans sonde filaire ; identification
 * automatique activée sur tous les circuits.
 */
#include <stdio.h>
#include <math.h>
#include <string.h>
#include <stdlib.h>
#include "plant.h"
#include "sim_sites.h"
#include "hal_sim.h"
#include "io_hal.h"
#include "ecu.h"
#include "params.h"
#include "sensors.h"
#include "alarms.h"
#include "control.h"
#ifdef SIM_BUS
#include "canfd_sim.h"
#include "iobus.h"
#define BUS_CYCLE_MS      1000u   /* 100 ms sur la cible ; 1 s suffit ici */
#define BUS_OFFLINE_MS    3000u
#define BUS_MOD_TIMEOUT   50u     /* repli des modules après 5 s de silence */
#endif

#define SIM_DAYS_DEF   14
#define NOISE_K        0.1
#define ROOM_PERIOD_S  60
#define FLOW_PERIOD_S  10
#define FLOW_NOISE     0.03
#define LOG_PERIOD_S   60
#define SETTLE_S       900

typedef struct {
    double room_day[60];
    long   n_day[60];
    double sq_err;
    long   n_err;
    float  prev_set;
    long   settle;
} circ_stats_t;

typedef struct {
    bool   seen;          /* condition de réussite observée */
    bool   violated;      /* condition d'échec observée     */
} ev_check_t;

static circ_stats_t s_cs[MAX_CIRCUITS];
static ev_check_t   s_ck[SIM_MAX_EVENTS];
static double       s_ecs_ret_min[MAX_DHW], s_ecs_dep_min[MAX_DHW];
static bool         s_pac_violation;
static long         s_pac_cold_s;
#ifdef SIM_BUS
static bool         s_cpu_alive = true;
static bool         s_ev_recovered[SIM_MAX_EVENTS];
#endif
static double       s_ev_room_drop[SIM_MAX_EVENTS];
static double       s_ev_room_start[SIM_MAX_EVENTS][MAX_CIRCUITS];

static const char *const s_ai_type[] = { "-", "Pt1000", "Pt100", "CTN10k", "4-20mA", "0-10V" };

/* ======================================================================= */
/*  Liste des points d'E/S                                                 */
/* ======================================================================= */

static void print_io(void)
{
    const installation_t *in = &g_inst;
    printf("=== Liste des points : %s ===\n", in->site);
    printf("%u groupes, %u generateurs, %u circuits, %u ECS, %u pompes, %u securites, "
           "%u pressions, %u compteurs\n",
           in->n_groups, in->n_gens, in->n_circ, in->n_dhw, in->n_pumps, in->n_safety,
           in->n_press, in->n_meters);
    printf("E/S : %u AI, %u DI, %u DO, %u AO\n\n", in->n_ai, in->n_di, in->n_do, in->n_ao);
    for (unsigned i = 0; i < in->n_gens; i++) {
        const gen_cfg_t *g = &in->gen[i];
        printf("  Generateur %u : %-14s %-16s %-15s %5.0f kW groupe %s rang %u\n", i, g->name,
               gen_type_name(g->type), gen_cmd_name(g->cmd), g->p_nom_kw,
               in->group[g->group].name, g->rank);
    }
    for (unsigned i = 0; i < in->n_circ; i++) {
        const circuit_cfg_t *c = &in->circ[i];
        static const char *const act[] = { "direct", "V3V 0-10V", "V3V 3 points" };
        printf("  Circuit %u    : %-14s %-20s %-12s groupe %s\n", i, c->name,
               emit_type_name(c->emitter), act[c->act], in->group[c->group].name);
    }
    for (unsigned i = 0; i < in->n_dhw; i++) {
        printf("  ECS %u        : %-14s %s groupe %s\n", i, in->dhw[i].name,
               in->dhw[i].type == DHW_PRIMAIRE ? "ballon primaire + preparateur" : "ballon ECS",
               in->group[in->dhw[i].group].name);
    }
    printf("\n  AI  type     nom\n");
    for (unsigned i = 0; i < in->n_ai; i++) {
        printf("  %2u  %-8s %s\n", i, s_ai_type[in->ai[i].type], in->ai[i].name);
    }
    printf("\n  DI  cont nom\n");
    for (unsigned i = 0; i < in->n_di; i++) {
        printf("  %2u  %-4s %s\n", i, in->di[i].nf ? "NF" : "NO", in->di[i].name);
    }
    printf("\n  DO  nom\n");
    for (unsigned i = 0; i < in->n_do; i++) {
        printf("  %2u  %s\n", i, in->dout[i].name);
    }
    printf("\n  AO  nom (0-10 V)\n");
    for (unsigned i = 0; i < in->n_ao; i++) {
        printf("  %2u  %s\n", i, in->aout[i].name);
    }
}

#ifdef SIM_BUS
static bool s_boitier;

static void print_cablage(void)
{
    static const char *const kind_txt[] = { "AI", "DI", "DO", "AO" };
    printf("=== Plan des modules et de cablage : %s ===\n", g_inst.site);
    printf("%u modules sur le bus CAN FD\n", g_iobus.plan.n);
    for (uint8_t i = 0; i < g_iobus.plan.n; i++) {
        const iob_mod_t *m = iobus_module(i);
        printf("\nModule %u : %s, adresse %u%s\n", i, iob_type_name(m->type), m->addr,
               (s_boitier && i < IOB_BOX_MODULES) ? (i < 3u ? "  [coffret, carte d'entrees]"
                                                             : "  [coffret, carte de puissance]")
               : (s_boitier ? "  [extension]" : ""));
        for (uint8_t l = 0; l < m->n_ch; l++) {
            uint8_t ch;
            bool used = false;
            for (unsigned k = 0; k < IOB_KIND_COUNT && !used; k++) {
                if (iobus_channel_of(i, l, (iob_kind_t)k, &ch)) {
                    const char *nm = (k == IOB_KIND_AI) ? g_inst.ai[ch].name
                                   : (k == IOB_KIND_DI) ? g_inst.di[ch].name
                                   : (k == IOB_KIND_DO) ? g_inst.dout[ch].name : g_inst.aout[ch].name;
                    const char *extra = (k == IOB_KIND_AI) ? s_ai_type[g_inst.ai[ch].type]
                                      : (k == IOB_KIND_DI) ? (g_inst.di[ch].nf ? "NF" : "NO") : "";
                    printf("  borne %2u : %s %2u  %-24s %s\n", l + 1, kind_txt[k], ch, nm, extra);
                    used = true;
                }
            }
            if (!used) {
                printf("  borne %2u : (libre)\n", l + 1);
            }
        }
    }
}
#endif

/* ======================================================================= */
/*  Scénario                                                               */
/* ======================================================================= */

static long ev_start(const sim_event_t *e)
{
    return (long)e->day * 86400L + e->hour * 3600L + e->min * 60L;
}

static bool ev_active(const sim_event_t *e, long t)
{
    long s = ev_start(e);
    return t >= s && (e->dur_min == 0u || t < s + (long)e->dur_min * 60L);
}

static bool gen_hit_by_safety(uint8_t saf, uint8_t g)
{
    const safety_cfg_t *c = &g_inst.saf[saf];
    return c->action == SAF_TOUT ||
           (c->action == SAF_GROUPE && g_inst.gen[g].group == c->target) ||
           (c->action == SAF_GENERATEURS && (c->gen_mask & (1u << g)) != 0u);
}

static void apply_events(const sim_site_t *site, plant_t *pl, long t)
{
    for (unsigned k = 0; k < site->n_ev; k++) {
        const sim_event_t *e = &site->ev[k];
        bool act = ev_active(e, t);
        switch (e->type) {
        case EV_POMPE_CIRCUIT:
            pl->head_broken[g_inst.circ[e->obj].pump][e->sub] = act;
            break;
        case EV_SONDE_DEPART:
            pl->ai_broken[g_inst.circ[e->obj].ai_dep] = act;
            break;
        case EV_SECURITE:
            pl->saf_active[e->obj] = act;
            break;
        case EV_DEFAUT_GEN:
            pl->gen_fault[e->obj] = act;
            break;
        case EV_AUTOTUNE:
            if (t == ev_start(e)) {
                ecu_request_autotune(e->obj);
            }
            break;
        case EV_ACQUIT:
            if (t == ev_start(e)) {
                ecu_request_ack();
            }
            break;
#ifdef SIM_BUS
        case EV_MODULE_HS:
            canfd_sim_module_power(e->obj, !act);
            break;
        case EV_CPU_HS:
            if (t == ev_start(e)) {
                s_cpu_alive = false;
                for (uint8_t i = 0; i < g_inst.n_circ; i++) {
                    s_ev_room_start[k][i] = pl->bld[i].t_room;
                }
            } else if (!act && !s_cpu_alive && t == ev_start(e) + (long)e->dur_min * 60L) {
                s_cpu_alive = true;
                iobus_restart();             /* redémarrage par le chien de garde */
            }
            break;
#endif
        default:
            break;
        }
    }
}

/* Vérifications génériques, évaluées à chaque seconde. */
static void check_events(const sim_site_t *site, long t)
{
    for (unsigned k = 0; k < site->n_ev; k++) {
        const sim_event_t *e = &site->ev[k];
        ev_check_t *ck = &s_ck[k];
        if (!ev_active(e, t)) {
            continue;
        }
        long since = t - ev_start(e);
        switch (e->type) {
        case EV_POMPE_CIRCUIT: {
            const pump_cfg_t *p = &g_inst.pump[g_inst.circ[e->obj].pump];
            uint8_t other = p->do_h[1u - e->sub];
            if (other != NO_CH && g_sim_io.dout[other]) {
                ck->seen = true;
            }
            break;
        }
        case EV_SONDE_DEPART: {
            const circuit_t *c = ecu_circuit(e->obj);
            if (g_inst.circ[e->obj].act == ACT_NONE ||
                fabsf(c->valve - g_inst.circ[e->obj].par.valve_fallback) < 0.01f) {
                ck->seen = true;
            }
            break;
        }
        case EV_SECURITE:
            for (uint8_t g = 0; g < g_inst.n_gens; g++) {
                if (since > 1 && gen_hit_by_safety(e->obj, g) &&
                    (g_sim_io.dout[g_inst.gen[g].do_enable] ||
                     (g_inst.gen[g].do_stage2 != NO_CH && g_sim_io.dout[g_inst.gen[g].do_stage2]))) {
                    ck->violated = true;
                }
            }
            if (alarm_active(ALC_SECURITE, e->obj)) {
                ck->seen = true;
            }
            break;
        case EV_DEFAUT_GEN: {
            const gen_cfg_t *gc = &g_inst.gen[e->obj];
            if (since > 10 && g_sim_io.dout[gc->do_enable]) {
                ck->violated = true;
            }
            for (uint8_t g = 0; g < g_inst.n_gens; g++) {
                if (g != e->obj && g_inst.gen[g].group == gc->group && ecu_gen(g)->on &&
                    since > 600) {
                    ck->seen = true;
                }
            }
            break;
        }
#ifdef SIM_BUS
        case EV_MODULE_HS:
            if (since > (long)(BUS_OFFLINE_MS / 1000u) + 3 && alarm_active(ALC_MODULE_ES, e->obj)) {
                ck->seen = true;
            }
            break;
        case EV_CPU_HS: {
            /* sorties dans l'état de repli calculé (après le délai des modules) */
            if (since > (long)(BUS_MOD_TIMEOUT / 10u) + 3) {
                static uint8_t fb_do[MAX_DO], fb_ao[MAX_AO];
                iobus_fallback_policy(fb_do, fb_ao);
                bool all = true;
                for (uint8_t ch = 0; ch < g_inst.n_do; ch++) {
                    if (fb_do[ch] != IOB_FB_HOLD && g_sim_io.dout[ch] != (fb_do[ch] == IOB_FB_ON)) {
                        all = false;
                    }
                }
                for (uint8_t ch = 0; ch < g_inst.n_ao; ch++) {
                    if (fb_ao[ch] != IOB_FB_AO_HOLD && fabsf(g_sim_io.ao[ch] - fb_ao[ch] / 10.0f) > 0.05f) {
                        all = false;
                    }
                }
                if (all) {
                    ck->seen = true;
                } else {
                    ck->violated = true;
                }
            }
            break;
        }
#endif
        default:
            break;
        }
    }
#ifdef SIM_BUS
    /* retour à la normale après une panne du bus : tous les modules en ligne */
    for (unsigned k = 0; k < site->n_ev; k++) {
        const sim_event_t *e = &site->ev[k];
        long end = ev_start(e) + (long)e->dur_min * 60L;
        if ((e->type == EV_MODULE_HS || e->type == EV_CPU_HS) && t == end + 20) {
            bool ok = true;
            for (uint8_t i = 0; i < hal_io_module_count(); i++) {
                ok = ok && hal_io_module_ok(i);
            }
            s_ev_recovered[k] = ok;
        }
    }
#endif
    /* PAC : jamais en marche sous sa température extérieure mini */
    for (uint8_t g = 0; g < g_inst.n_gens; g++) {
        const gen_cfg_t *gc = &g_inst.gen[g];
        if (gc->type == GEN_PAC && ecu_t_ext() < gc->t_ext_min - 0.3f) {
            s_pac_cold_s++;
            if (g_sim_io.dout[gc->do_enable]) {
                s_pac_violation = true;
            }
        }
    }
}

/* ======================================================================= */
/*  Programme principal                                                    */
/* ======================================================================= */

static void csv_header(FILE *f)
{
    const installation_t *in = &g_inst;
    fprintf(f, "t_h;T_ext");
    for (unsigned g = 0; g < in->n_groups; g++) {
        fprintf(f, ";Tcoll_%s;Cons_%s;P_%s_kW", in->group[g].name, in->group[g].name,
                in->group[g].name);
    }
    for (unsigned i = 0; i < in->n_gens; i++) {
        fprintf(f, ";P_%s_kW", in->gen[i].name);
    }
    for (unsigned i = 0; i < in->n_circ; i++) {
        const char *n = in->circ[i].name;
        fprintf(f, ";Tdep_%s;Cons_%s;V3V_%s;Tamb_%s", n, n, n, n);
    }
    for (unsigned i = 0; i < in->n_dhw; i++) {
        const char *n = in->dhw[i].name;
        fprintf(f, ";Thaut_%s;Tbas_%s;Tecs_%s;Tboucl_%s", n, n, n, n);
    }
    fprintf(f, ";Alarme\n");
}

static void csv_line(FILE *f, const plant_t *pl, long t)
{
    const installation_t *in = &g_inst;
    fprintf(f, "%.3f;%.2f", t / 3600.0, pl->t_ext);
    for (unsigned g = 0; g < in->n_groups; g++) {
        double p = 0.0;
        for (unsigned i = 0; i < in->n_gens; i++) {
            if (in->gen[i].group == g) {
                p += pl->gen[i].p_kw;
            }
        }
        fprintf(f, ";%.2f;%.1f;%.1f", pl->grp[g].t, ecu_group((uint8_t)g)->t_set, p);
    }
    for (unsigned i = 0; i < in->n_gens; i++) {
        fprintf(f, ";%.1f", pl->gen[i].p_kw);
    }
    for (unsigned i = 0; i < in->n_circ; i++) {
        const circuit_t *c = ecu_circuit((uint8_t)i);
        fprintf(f, ";%.2f;%.1f;%.1f;%.2f", pl->bld[i].t_dep, c->t_set, c->valve, pl->bld[i].t_room);
    }
    for (unsigned i = 0; i < in->n_dhw; i++) {
        const ptank_t *tk = &pl->tank[i];
        fprintf(f, ";%.2f;%.2f;%.2f;%.2f", tk->node[0], tk->node[PLANT_NB_NODES - 1],
                tk->t_ecs_dep, tk->t_ecs_ret);
    }
    fprintf(f, ";%d\n", in->do_alarme != NO_CH && g_sim_io.dout[in->do_alarme] ? 1 : 0);
}

static void stats_step(const plant_t *pl, const sim_site_t *site, long t, int sim_days)
{
    for (unsigned k = 0; k < site->n_ev; k++) {
        const sim_event_t *e = &site->ev[k];
        if (e->type == EV_CPU_HS && ev_active(e, t)) {
            for (uint8_t i = 0; i < g_inst.n_circ; i++) {
                double drop = s_ev_room_start[k][i] - pl->bld[i].t_room;
                if (drop > s_ev_room_drop[k]) {
                    s_ev_room_drop[k] = drop;
                }
            }
        }
    }
    long day = t / 86400L, sod = t % 86400L;
    uint16_t minute = (uint16_t)(sod / 60L);

    for (unsigned i = 0; i < g_inst.n_circ; i++) {
        const circuit_t *c = ecu_circuit((uint8_t)i);
        const sched_week_t *w = &g_inst.sched[g_inst.circ[i].sched];
        circ_stats_t *s = &s_cs[i];
        /* confort mesuré 1 h après le début de la plage d'occupation */
        bool occ = sched_active(w, g_sim_io.now.dow, minute) &&
                   sched_active(w, g_sim_io.now.dow, (uint16_t)(minute >= 60u ? minute - 60u : 0u));
        if (occ && day < 60) {
            s->room_day[day] += pl->bld[i].t_room;
            s->n_day[day]++;
        }
        /* erreur de départ en régime établi : 15 min après un saut de consigne */
        if (fabsf(c->t_set - s->prev_set) > 1.0f) {
            s->settle = SETTLE_S;
        } else if (s->settle > 0) {
            s->settle--;
        }
        s->prev_set = c->t_set;
        if (day >= sim_days - 4 && s->settle == 0 && c->mode != CM_ARRET &&
            g_inst.circ[i].act != ACT_NONE && sensor_ok(g_inst.circ[i].ai_dep) &&
            pump_pair_running(c->pumps) && c->valve > 1.0f && c->valve < 99.0f) {
            double e = c->t_set - pl->bld[i].t_dep;
            s->sq_err += e * e;
            s->n_err++;
        }
    }
    /* ECS : minima hors événements, hors choc thermique, après la 1re heure */
    bool event_on = false;
    for (unsigned k = 0; k < site->n_ev; k++) {
        const sim_event_t *e = &site->ev[k];
        if ((e->type == EV_SECURITE || e->type == EV_DEFAUT_GEN) &&
            t >= ev_start(e) && t < ev_start(e) + (long)e->dur_min * 60L + 5400L) {
            event_on = true;
        }
    }
    for (unsigned i = 0; i < g_inst.n_dhw; i++) {
        const dhw_cfg_t *dc = &g_inst.dhw[i];
        if (t > 3600 && !event_on && ecu_dhw((uint8_t)i)->legio == LEGIO_IDLE) {
            if (dc->ai_ecs_ret != NO_CH && pl->tank[i].t_ecs_ret < s_ecs_ret_min[i]) {
                s_ecs_ret_min[i] = pl->tank[i].t_ecs_ret;
            }
            if (pl->tank[i].t_ecs_dep < s_ecs_dep_min[i]) {
                s_ecs_dep_min[i] = pl->tank[i].t_ecs_dep;
            }
        }
    }
}

/* Ambiance moyenne d'occupation sur les 2 premiers (first) ou 2 derniers
 * jours occupés. */
static double room_avg(const circ_stats_t *s, int sim_days, bool first)
{
    double sum = 0.0;
    long n = 0;
    int found = 0;
    for (int k = 0; k < sim_days && k < 60 && found < 2; k++) {
        int d = first ? k : sim_days - 1 - k;
        if (s->n_day[d] > 0) {
            sum += s->room_day[d];
            n += s->n_day[d];
            found++;
        }
    }
    return n ? sum / n : 0.0;
}

static double ideal_curve_m7(const plant_t *pl, int i)
{
    double k, n, ua, c, g, mcp;
    plant_true_model(pl, i, &k, &n, &ua, &c, &g, &mcp);
    double p = ua * 27.0 - g;
    return 20.0 + pow(p / k, 1.0 / n) + 0.5 * p / mcp;
}

static void report(const plant_t *pl, const sim_site_t *site, int sim_days, bool var,
                   bool mesure, const heating_curve_t *curve0, const char *csv_path)
{
    const installation_t *in = &g_inst;
    static const char *const mode_txt[3] = { "-", "debit", "sans debit" };
    char buf[96];

    printf("=== Simulation ECU : %s, %d jours, pas 1 s ===\n", in->site, sim_days);
    printf("%u groupes, %u generateurs, %u circuits, %u ECS ; E/S %u AI %u DI %u DO %u AO\n",
           in->n_groups, in->n_gens, in->n_circ, in->n_dhw, in->n_ai, in->n_di, in->n_do, in->n_ao);
    printf("Debit des circuits %s (robinets %.1f C), %s a l'ECU\n\n",
           var ? "variable" : "constant", pl->site.t_trv, mesure ? "communique" : "non communique");

    printf("--- Circuits ---\n");
    printf("%-12s %-11s %13s %6s | %-10s %11s %11s %13s | %13s %11s\n", "circuit", "emetteurs",
           "Tamb occ C", "RMS K", "modele", "UA id/vrai", "tau id/vrai", "P-7 kW id/vrai",
           "courbe -7 C", "Kp / Ti");
    for (unsigned i = 0; i < in->n_circ; i++) {
        const circuit_t *c = ecu_circuit((uint8_t)i);
        const circuit_cfg_t *cc = &in->circ[i];
        const bld_model_t *m = &c->id.model;
        const circ_stats_t *s = &s_cs[i];
        double k, n, ua, cap, g, mcp;
        plant_true_model(pl, (int)i, &k, &n, &ua, &cap, &g, &mcp);
        bool kw = (m->mode == IDENT_MODE_DEBIT);
        double ua_true = kw ? ua : ua / k;
        double p7_true = kw ? ua * 27.0 - g : (ua * 27.0 - g) / k;
        printf("%-12s %-11.11s %5.2f->%5.2f %6.2f | %-10s %5.2f/%5.2f %5.1f/%5.1f %6.1f/%6.1f | "
               "%5.1f->%5.1f %5.2f/%4.0f\n",
               cc->name, emit_type_name(cc->emitter),
               room_avg(s, sim_days, true), room_avg(s, sim_days, false),
               s->n_err ? sqrt(s->sq_err / s->n_err) : 0.0,
               m->valid ? mode_txt[m->mode] : (snprintf(buf, sizeof(buf), "inv %.2f/%.2f", m->r2, m->r2_em), buf),
               m->ua, ua_true, m->tau_h, cap / ua, m->p_base, p7_true,
               curve0[i].y[1], cc->par.curve.y[1], cc->par.pi_kp, cc->par.pi_ti);
    }
    printf("  (courbe -7 C : initiale -> finale ; ideale :");
    for (unsigned i = 0; i < in->n_circ; i++) {
        printf(" %s %.1f", in->circ[i].name, ideal_curve_m7(pl, (int)i));
    }
    printf(")\n\n");

    printf("--- Generateurs ---\n");
    printf("%-14s %-16s %-15s %-5s %4s %8s %8s %10s %7s\n", "generateur", "type", "commande",
           "grp", "rang", "demarr.", "heures", "MWh", "part %");
    for (unsigned i = 0; i < in->n_gens; i++) {
        const gen_cfg_t *gc = &in->gen[i];
        const gen_t *g = ecu_gen((uint8_t)i);
        double tot = 0.0;
        for (unsigned j = 0; j < in->n_gens; j++) {
            if (in->gen[j].group == gc->group) {
                tot += pl->gen[j].energy_kwh;
            }
        }
        printf("%-14s %-16s %-15s %-5s %4u %8lu %8.1f %10.2f %7.1f\n", gc->name,
               gen_type_name(gc->type), gen_cmd_name(gc->cmd), in->group[gc->group].name,
               gc->rank, (unsigned long)g->starts, g->run_s / 3600.0, pl->gen[i].energy_kwh / 1000.0,
               tot > 0.0 ? 100.0 * pl->gen[i].energy_kwh / tot : 0.0);
    }
    printf("\n--- ECS ---\n");
    for (unsigned i = 0; i < in->n_dhw; i++) {
        const dhw_t *d = ecu_dhw((uint8_t)i);
        printf("%-14s %-9s depart ECS min %5.1f C, retour bouclage min %s, chocs legionelle "
               "reussis %lu, echecs %lu\n", in->dhw[i].name,
               in->dhw[i].type == DHW_PRIMAIRE ? "primaire" : "ballon",
               s_ecs_dep_min[i],
               in->dhw[i].ai_ecs_ret != NO_CH ? (snprintf(buf, sizeof(buf), "%5.1f C", s_ecs_ret_min[i]), buf) : "  sans",
               (unsigned long)d->legio_ok_count, (unsigned long)alarm_count(ALC_LEGIO_ECHEC, (uint8_t)i));
    }
    printf("\n--- Compteurs (ECU / modele) ---\n");
    for (unsigned i = 0; i < in->n_meters; i++) {
        printf("%-14s %10.1f / %10.1f\n", in->meter[i].name, ecu_metering()->m[i].total,
               pl->src[pl->site.meter_src[i]]);
    }
    printf("DJU cumules %.1f\n", ecu_metering()->dju_total);

    printf("\n--- Verifications du scenario ---\n");
    for (unsigned k = 0; k < site->n_ev; k++) {
        const sim_event_t *e = &site->ev[k];
        const ev_check_t *ck = &s_ck[k];
        const char *ok = (ck->seen && !ck->violated) ? "OK" : "KO";
        switch (e->type) {
        case EV_POMPE_CIRCUIT:
            printf("  [%s] J%u %02u:%02u panne tete %u pompe %s -> permutation\n", ok, e->day + 1,
                   e->hour, e->min, e->sub + 1, in->circ[e->obj].name);
            break;
        case EV_SONDE_DEPART:
            printf("  [%s] J%u %02u:%02u sonde depart %s coupee -> mode degrade\n", ok, e->day + 1,
                   e->hour, e->min, in->circ[e->obj].name);
            break;
        case EV_SECURITE:
            printf("  [%s] J%u %02u:%02u securite '%s' %u min -> generateurs vises coupes\n", ok,
                   e->day + 1, e->hour, e->min, in->saf[e->obj].name, e->dur_min);
            break;
        case EV_DEFAUT_GEN:
            printf("  [%s] J%u %02u:%02u defaut %s %u min -> releve par la cascade\n", ok,
                   e->day + 1, e->hour, e->min, in->gen[e->obj].name, e->dur_min);
            break;
        case EV_AUTOTUNE:
            printf("  [%s] J%u %02u:%02u auto-reglage V3V %s\n",
                   ecu_circuit(e->obj)->id.at.state == AT_OK ? "OK" : "KO", e->day + 1, e->hour,
                   e->min, in->circ[e->obj].name);
            break;
        case EV_MODULE_HS:
        case EV_CPU_HS:
#ifdef SIM_BUS
        {
            char nm[32];
            hal_io_module_name(e->obj, nm, sizeof(nm));
            bool ok2 = ck->seen && !ck->violated && s_ev_recovered[k];
            if (e->type == EV_MODULE_HS) {
                printf("  [%s] J%u %02u:%02u module %s hors tension %u min -> alarme, "
                       "puis reprise automatique\n", ok2 ? "OK" : "KO", e->day + 1, e->hour,
                       e->min, nm, e->dur_min);
            } else {
                printf("  [%s] J%u %02u:%02u CPU gelee %u min -> sorties en repli (chauffage "
                       "de secours), ambiance -%.2f K maxi, reprise des sessions\n",
                       ok2 ? "OK" : "KO", e->day + 1, e->hour, e->min, e->dur_min,
                       s_ev_room_drop[k]);
            }
            break;
        }
#else
            printf("  [--] J%u %02u:%02u %s : ignore en E/S directes (voir ecu_sim_bus)\n",
                   e->day + 1, e->hour, e->min,
                   e->type == EV_MODULE_HS ? "module HS" : "CPU gelee");
            break;
#endif
        case EV_COURBE_FAUSSE:
            printf("  [%s] courbe %s faussee de %+.0f K -> corrigee a moins de 2 K de l'ideale "
                   "a -7 C\n",
                   fabs(in->circ[e->obj].par.curve.y[1] - ideal_curve_m7(pl, e->obj)) < 2.0 ? "OK" : "KO",
                   in->circ[e->obj].name, e->val);
            break;
        default:
            break;
        }
    }
    for (unsigned i = 0; i < in->n_dhw; i++) {
        bool ok = ecu_dhw((uint8_t)i)->legio_ok_count > 0u &&
                  alarm_count(ALC_LEGIO_ECHEC, (uint8_t)i) == 0u;
        printf("  [%s] choc anti-legionelle %s\n", ok ? "OK" : "KO", in->dhw[i].name);
    }
    if (s_pac_cold_s > 0) {
        printf("  [%s] PAC arretee sous sa T ext mini (%.1f h concernees)\n",
               s_pac_violation ? "KO" : "OK", s_pac_cold_s / 3600.0);
    }

#ifdef SIM_BUS
    printf("\n--- Bus CAN FD (cycle simule %u ms ; cible 100 ms) ---\n", BUS_CYCLE_MS);
    printf("%-10s %4s %-8s %10s %8s %8s %8s %8s\n", "module", "adr", "etat", "trames rx",
           "sessions", "pertes", "rej.MAC", "rejeux");
    static const char *const st_txt[] = { "absent", "config", "en ligne" };
    for (uint8_t i = 0; i < g_iobus.plan.n; i++) {
        const iob_mod_t *m = iobus_module(i);
        const iomod_t *mm = canfd_sim_module(i);
        printf("%-10s %4u %-8s %10lu %8lu %8lu %8lu %8lu\n", iob_type_name(m->type), m->addr,
               st_txt[m->state], (unsigned long)m->n_rx, (unsigned long)m->n_online,
               (unsigned long)m->n_offline, (unsigned long)(m->n_rej_mac + mm->n_rej_mac),
               (unsigned long)(m->n_rej_replay + mm->n_rej_replay));
    }
    printf("Trames : %lu ; charge estimee a 100 ms de cycle (500 k / 2 Mbit/s) : %.1f %%\n",
           (unsigned long)canfd_sim_stats()->frames, iobus_load_pct(100u));
#endif
    printf("\n--- Journal d'alarmes (%u evenements) ---\n", alarm_log_size());
    for (uint16_t i = 0; i < alarm_log_size() && i < 60u; i++) {
        const alarm_evt_t *e = alarm_log_get(i);
        alarm_id_name(e->id, buf, sizeof(buf));
        printf("  J%lu %02u:%02u  %-4s %s\n", (unsigned long)e->day + 1u, e->hour, e->min,
               e->on ? "ON" : "off", buf);
    }
    printf("Alarmes encore memorisees : ");
    int n = 0;
    for (uint16_t i = 0; i < alarm_total(); i++) {
        if (alarm_id_latched(i)) {
            alarm_id_name(i, buf, sizeof(buf));
            printf("%s%s", n++ ? ", " : "", buf);
        }
    }
    printf("%s\nCSV : %s\n", n ? "" : "aucune", csv_path);
}

int main(int argc, char **argv)
{
    const char *pos[6] = { "transvaal", 0, 0, "var", "mesure", 0 };
    bool io_only = false, cablage = false, boitier = false;
    int np = 0;
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--io") == 0) {
            io_only = true;
        } else if (strcmp(argv[i], "--cablage") == 0) {
            cablage = true;
        } else if (strcmp(argv[i], "--boitier") == 0) {
            boitier = true;
        } else if (np < 6) {
            pos[np++] = argv[i];
        }
    }
    const sim_site_t *site = sim_site_find(pos[0]);
    if (!site) {
        fprintf(stderr, "site inconnu '%s' (disponibles : %s)\n", pos[0], sim_site_list());
        return 1;
    }
    char csv_default[64];
    snprintf(csv_default, sizeof(csv_default), "sim_%s.csv", site->key);
    const char *csv_path = pos[1] ? pos[1] : csv_default;
    int sim_days = pos[2] ? atoi(pos[2]) : SIM_DAYS_DEF;
    if (sim_days < 3 || sim_days > 60) {
        sim_days = SIM_DAYS_DEF;
    }
    bool var = strcmp(pos[3], "const") != 0;
    bool mesure = strcmp(pos[4], "sans") != 0;

    hal_init();
#ifdef SIM_BUS
    iobus_set_timing(BUS_CYCLE_MS, BUS_OFFLINE_MS, BUS_MOD_TIMEOUT);
    s_boitier = boitier;
    if (boitier) {
        iob_plan_t base;
        iobus_plan_box(&base);
        iobus_set_base(&base);
    }
#else
    (void)boitier;
#endif
    params_set_defaults(&g_par);
    site->build(&g_inst);
    if (!ecu_init()) {
        fprintf(stderr, "configuration invalide : %s\n", ecu_config_error());
        return 2;
    }
    if (io_only) {
        print_io();
        return 0;
    }
    if (cablage) {
#ifdef SIM_BUS
        print_cablage();
        return 0;
#else
        fprintf(stderr, "--cablage : utiliser ecu_sim_bus\n");
        return 1;
#endif
    }

    plant_site_t ps = site->plant;
    ps.debit_variable = var;
    if (pos[5]) {
        ps.t_trv = atof(pos[5]);
    }
    plant_t *pl = calloc(1, sizeof(plant_t));
    plant_init(pl, &ps);

    /* Mise en service : identification automatique, courbes faussées. */
    heating_curve_t curve0[MAX_CIRCUITS];
    for (unsigned k = 0; k < site->n_ev; k++) {
        const sim_event_t *e = &site->ev[k];
        if (e->type == EV_COURBE_FAUSSE) {
            for (unsigned j = 0; j < HC_NB_PTS; j++) {
                g_inst.circ[e->obj].par.curve.y[j] += e->val;
            }
            s_ck[k].seen = true;
        }
    }
    for (unsigned i = 0; i < g_inst.n_circ; i++) {
        g_inst.circ[i].par.ident_auto = 1u;
        curve0[i] = g_inst.circ[i].par.curve;
        s_cs[i].prev_set = 0.0f;
    }
    for (unsigned i = 0; i < MAX_DHW; i++) {
        s_ecs_ret_min[i] = 99.0;
        s_ecs_dep_min[i] = 99.0;
    }

    FILE *csv = fopen(csv_path, "w");
    if (!csv) {
        fprintf(stderr, "impossible d'ouvrir %s\n", csv_path);
        return 1;
    }
    csv_header(csv);

    const long t_end = sim_days * 86400L;
    for (long t = 0; t < t_end; t++) {
        long day = t / 86400L, sod = t % 86400L;
        g_sim_io.now.day_count = (uint32_t)day;
        g_sim_io.now.dow = (uint8_t)(day % 7);
        g_sim_io.now.hour = (uint8_t)(sod / 3600L);
        g_sim_io.now.min = (uint8_t)((sod / 60L) % 60L);
        g_sim_io.now.sec = (uint8_t)(sod % 60L);

        apply_events(site, pl, t);

        /* Mesures transmises : débit des pompes communicantes, ambiance radio. */
        for (unsigned i = 0; i < g_inst.n_circ; i++) {
            const circuit_cfg_t *c = &g_inst.circ[i];
            if (mesure && c->ai_flow == NO_CH && t % FLOW_PERIOD_S == 0) {
                ecu_set_flow((uint8_t)i,
                             (float)(plant_flow_m3h(pl, (int)i) * (1.0 + FLOW_NOISE * plant_noise())));
            }
            if (c->ai_room == NO_CH && t % ROOM_PERIOD_S == 0) {
                ecu_set_room_temp((uint8_t)i, (float)(pl->bld[i].t_room + NOISE_K * plant_noise()));
            }
        }

        plant_inputs(pl, NOISE_K);
#ifdef SIM_BUS
        /* bus : sorties du pas précédent vers les modules, entrées fraîches */
        canfd_sim_run(1000u, s_cpu_alive);
        if (s_cpu_alive) {
            ecu_step_1s();
        }
#else
        ecu_step_1s();
#endif
        plant_step(pl, 1.0);

        check_events(site, t);
        stats_step(pl, site, t, sim_days);
        if (t % LOG_PERIOD_S == 0) {
            csv_line(csv, pl, t);
        }
    }
    fclose(csv);

    report(pl, site, sim_days, var, mesure, curve0, csv_path);
    free(pl);
    return 0;
}
