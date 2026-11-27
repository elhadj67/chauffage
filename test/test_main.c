/*
 * test_main.c - Tests unitaires des briques de l'ECU (sans framework).
 */
#include <stdio.h>
#include <math.h>
#include <string.h>
#include "hal_sim.h"
#include "io_hal.h"
#include "ecu.h"
#include "installation.h"
#include "params.h"
#include "sensors.h"
#include "control.h"
#include "pump_pair.h"
#include "generator.h"
#include "safety.h"
#include "alarms.h"
#include "modbus.h"
#include "ident.h"
#include "sites.h"

static int s_fail, s_run;

#define CHECK(cond) do { s_run++; if (!(cond)) { s_fail++; \
    printf("  ECHEC %s:%d : %s\n", __FILE__, __LINE__, #cond); } } while (0)
#define NEAR(a, b, eps) CHECK(fabs((double)(a) - (double)(b)) <= (eps))

/* Toutes les voies à un état « normal » : sondes à t_c, 4-20 mA à mi-échelle,
 * contacts NF fermés. */
static void io_nominal(float t_c)
{
    for (unsigned i = 0; i < g_inst.n_ai; i++) {
        g_sim_io.ai[i] = (g_inst.ai[i].type == AI_MA_4_20) ? 12.0f : celsius_to_pt1000(t_c);
    }
    for (unsigned i = 0; i < g_inst.n_di; i++) {
        g_sim_io.di[i] = g_inst.di[i].nf;
    }
}

static void load_site(void (*build)(installation_t *))
{
    hal_init();
    params_set_defaults(&g_par);
    build(&g_inst);
    io_nominal(20.0f);
}

/* ======================================================================= */

static void test_conversions(void)
{
    NEAR(pt1000_to_celsius(1000.0f), 0.0f, 0.01f);
    NEAR(pt1000_to_celsius(1385.06f), 100.0f, 0.05f);
    NEAR(pt1000_to_celsius(1077.94f), 20.0f, 0.02f);
    NEAR(pt1000_to_celsius(921.60f), -20.0f, 0.05f);
    for (float t = -30.0f; t <= 120.0f; t += 7.5f) {
        NEAR(pt1000_to_celsius(celsius_to_pt1000(t)), t, 0.01f);
        NEAR(ntc10k_to_celsius(celsius_to_ntc10k(t)), t, 0.02f);
    }
    NEAR(celsius_to_ntc10k(25.0f), 10000.0f, 1.0f);
}

static void test_curve(void)
{
    heating_curve_t c = { .x = { -10, -7, 0, 10, 18 }, .y = { 80, 75, 63, 44, 27 } };
    NEAR(hc_eval(&c, -20.0f), 80.0f, 1e-4);
    NEAR(hc_eval(&c, -7.0f), 75.0f, 1e-4);
    NEAR(hc_eval(&c, 5.0f), 53.5f, 1e-4);
    NEAR(hc_eval(&c, 30.0f), 27.0f, 1e-4);

    /* réglages par type d'émetteur */
    circuit_par_t p;
    circuit_par_defaults(&p, EMIT_PLANCHER);
    CHECK(p.t_dep_secu <= 50.0f && p.curve.y[1] <= 40.0f);
    NEAR(p.n_emetteur_nom, 1.1f, 1e-6);
    CHECK(circuit_par_valid(&p));
    p.curve.x[2] = -20.0f;
    CHECK(!circuit_par_valid(&p));
}

static void test_pi(void)
{
    pi_t pi;
    pi_init(&pi, 3.0f, 100.0f, 0.0f, 100.0f);
    /* saturation haute prolongée, puis inversion de l'erreur : la sortie doit
     * quitter la butée immédiatement (pas d'emballement de l'intégrale). */
    for (int i = 0; i < 1000; i++) {
        pi_step(&pi, 20.0f, 1.0f);
    }
    NEAR(pi.out, 100.0f, 1e-4);
    float u = pi_step(&pi, -2.0f, 1.0f);
    CHECK(u < 100.0f);
    CHECK(pi.integ <= 100.0f);
    /* réponse intégrale : erreur constante 1 K, kp 3, ti 100 -> +0,03 %/s */
    pi_reset(&pi, 50.0f);
    float u0 = pi_step(&pi, 1.0f, 1.0f);
    float u1 = pi_step(&pi, 1.0f, 1.0f);
    NEAR(u1 - u0, 0.03f, 1e-4);
}

static void test_schedule(void)
{
    sched_week_t w;
    memset(&w, 0, sizeof(w));
    sched_set(&w, 0x03u, 0u, 6 * 60, 22 * 60);          /* lundi, mardi */
    CHECK(sched_active(&w, 0, 6 * 60));
    CHECK(!sched_active(&w, 0, 22 * 60));
    CHECK(!sched_active(&w, 2, 12 * 60));
    ecu_time_t t = { .dow = 0, .hour = 23, .min = 0 };
    CHECK(!sched_active_ahead(&w, &t, 60));
    CHECK(sched_active_ahead(&w, &t, 7 * 60));           /* passe minuit */
    t.hour = 4; t.min = 30;
    CHECK(sched_active_ahead(&w, &t, 90));
    CHECK(!sched_active_ahead(&w, &t, 89));
    sched_set(&w, SCHED_WEEKEND, 1u, 8 * 60, 9 * 60);
    CHECK(sched_active(&w, 6, 8 * 60 + 30) && !sched_active(&w, 4, 8 * 60 + 30));
}

/* ======================================================================= */
/*  Configuration                                                          */
/* ======================================================================= */

static void test_installation(void)
{
    char err[96];

    load_site(site_transvaal);
    CHECK(inst_check(&g_inst, err, sizeof(err)));
    CHECK(g_inst.n_groups == 1 && g_inst.n_gens == 1 && g_inst.n_circ == 2 && g_inst.n_dhw == 1);
    /* allocation automatique : voies distinctes, pompes doubles */
    CHECK(g_inst.circ[0].ai_dep != g_inst.circ[1].ai_dep);
    CHECK(g_inst.pump[g_inst.circ[0].pump].do_h[1] != NO_CH);
    CHECK(g_inst.gen[0].ao_cmd != NO_CH && g_inst.gen[0].do_stage2 == NO_CH);

    load_site(site_demo);
    CHECK(inst_check(&g_inst, err, sizeof(err)));
    CHECK(g_inst.n_groups == 2 && g_inst.n_gens == 6 && g_inst.n_circ == 5 && g_inst.n_dhw == 2);
    CHECK(g_inst.circ[2].act == ACT_NONE && g_inst.circ[2].ao_valve == NO_CH);
    CHECK(g_inst.circ[1].do_open != NO_CH && g_inst.circ[1].do_close != NO_CH);
    CHECK(g_inst.gen[3].do_stage2 != NO_CH);                 /* fioul 2 allures */
    CHECK(g_inst.gen[0].rank < g_inst.gen[1].rank);           /* biomasse en base */

    /* configurations incohérentes détectées */
    installation_t bad = g_inst;
    bad.circ[0].group = 7;
    CHECK(!inst_check(&bad, err, sizeof(err)));
    bad = g_inst;
    bad.gen[2].p_nom_kw = 0.0f;
    CHECK(!inst_check(&bad, err, sizeof(err)));
    bad = g_inst;
    (void)inst_add_group(&bad, "Vide");                       /* groupe sans générateur */
    CHECK(!inst_check(&bad, err, sizeof(err)));
    bad = g_inst;
    bad.circ[4].par.t_dep_max = 60.0f;                        /* > maxi du groupe BT */
    CHECK(!inst_check(&bad, err, sizeof(err)));
    bad = g_inst;
    for (int i = 0; i < 40; i++) {
        (void)inst_add_ai(&bad, "x", AI_PT1000, 0.0f, 0.0f);  /* dépassement MAX_AI */
    }
    CHECK(bad.overflow && !inst_check(&bad, err, sizeof(err)));

    /* ECU en repli sur configuration invalide : sorties au repos, défaut général */
    load_site(site_transvaal);
    g_inst.circ[0].pump = 50;
    CHECK(!ecu_init());
    g_sim_io.dout[0] = true;
    ecu_step_1s();
    CHECK(!g_sim_io.dout[0]);
    CHECK(g_sim_io.dout[g_inst.do_alarme]);
}

/* ======================================================================= */
/*  Pompes, sondes                                                         */
/* ======================================================================= */

static void test_pump_pair(void)
{
    load_site(site_transvaal);
    alarms_init();
    const pump_cfg_t *c = &g_inst.pump[g_inst.circ[0].pump];
    pump_pair_t p;
    pump_pair_init(&p, g_inst.circ[0].pump);
    CHECK(p.heads == 2u);

    CHECK(pump_pair_step(&p, true));
    CHECK(p.out[0] && !p.out[1]);

    /* défaut tête 1 -> permutation après la temporisation */
    g_sim_io.di[c->di_fault[0]] = true;
    for (unsigned i = 0; i < PUMP_FAULT_DELAY_S + 1u; i++) {
        pump_pair_step(&p, true);
    }
    g_sim_io.di[c->di_fault[0]] = false;
    pump_pair_step(&p, true);
    CHECK(p.fault[0]);
    CHECK(!p.out[0] && p.out[1]);
    CHECK(g_sim_io.dout[c->do_h[1]]);
    CHECK(alarm_active(ALC_POMPE_TETE, (uint8_t)(2u * p.idx)));
    CHECK(!alarm_active(ALC_POMPE_HS, p.idx));

    /* post-fonctionnement */
    pump_pair_step(&p, false);
    CHECK(pump_pair_running(&p));
    for (unsigned i = 0; i < g_par.pump_postrun_s; i++) {
        pump_pair_step(&p, false);
    }
    CHECK(!pump_pair_running(&p));

    /* dégommage après 24 h d'arrêt : seule la tête saine tourne */
    for (unsigned i = 0; i < PUMP_EXERCISE_IDLE_S; i++) {
        pump_pair_step(&p, false);
    }
    bool exo1 = false;
    for (unsigned i = 0; i < 2u * g_par.pump_exercise_s + 2u; i++) {
        pump_pair_step(&p, false);
        exo1 |= p.out[1];
        CHECK(!p.out[0]);
    }
    CHECK(exo1);

    /* pompe simple (recyclage d'un générateur) */
    load_site(site_demo);
    pump_pair_t ps;
    pump_pair_init(&ps, g_inst.gen[0].pump);
    CHECK(ps.heads == 1u);
    g_sim_io.di[g_inst.pump[ps.idx].di_fault[0]] = true;
    for (unsigned i = 0; i < PUMP_FAULT_DELAY_S + 2u; i++) {
        pump_pair_step(&ps, true);
    }
    CHECK(pump_pair_all_failed(&ps) && !pump_pair_running(&ps));
}

static void test_sensor_fault(void)
{
    load_site(site_transvaal);
    uint8_t ch = g_inst.circ[0].ai_dep;
    uint8_t pch = g_inst.press[0].ai;
    io_nominal(50.0f);
    alarms_init();
    sensors_init();
    sensors_update(1.0f);
    CHECK(sensor_ok(ch));
    CHECK(!sensor_ok(NO_CH));
    NEAR(sensor_val(pch), 3.0f, 1e-4);                /* 12 mA sur 0-6 bar */
    g_sim_io.ai[ch] = 1.0e6f;                         /* coupure */
    sensors_update(1.0f);
    sensors_update(1.0f);
    CHECK(sensor_ok(ch));                             /* filtrage 3 s */
    NEAR(sensor_val(ch), 50.0f, 0.01f);               /* dernière valeur gardée */
    sensors_update(1.0f);
    CHECK(!sensor_ok(ch));
    CHECK(alarm_active(ALC_CAPTEUR, ch));
    g_sim_io.ai[pch] = 2.0f;                          /* boucle 4-20 mA ouverte */
    for (int i = 0; i < 3; i++) {
        sensors_update(1.0f);
    }
    CHECK(!sensor_ok(pch));
}

/* ======================================================================= */
/*  Cascade et sécurités                                                   */
/* ======================================================================= */

static void build_cascade_site(installation_t *in)
{
    sched_week_t w = { 0 };
    inst_init(in, "test cascade");
    inst_set_outdoor(in);
    sched_set(&w, SCHED_TOUS, 0u, 0u, 24u * 60u);
    uint8_t s = inst_add_sched(in, &w);
    uint8_t g = inst_add_group(in, "G");
    (void)inst_add_gen(in, "Bio", GEN_BIOMASSE, GEN_CMD_CONSIGNE, g, 100.0f, false);   /* 0 */
    (void)inst_add_gen(in, "Gaz1", GEN_GAZ_COND, GEN_CMD_CONSIGNE, g, 200.0f, false);  /* 1 */
    (void)inst_add_gen(in, "Gaz2", GEN_GAZ_COND, GEN_CMD_CONSIGNE, g, 200.0f, false);  /* 2 */
    uint8_t pac = inst_add_gen(in, "PAC", GEN_PAC, GEN_CMD_PUISSANCE, g, 50.0f, false); /* 3 */
    in->gen[pac].t_ext_min = -5.0f;
    (void)inst_add_circuit(in, "C", g, EMIT_RADIATEUR, ACT_0_10V, s, false, false);
    (void)inst_add_safety(in, "Gaz", true, SAF_GENERATEURS, 0u, (1u << 1) | (1u << 2), true);
    inst_set_alarm_output(in);
}

/* Température collecteur imposée, filtre de sonde convergé. */
static void set_coll(float t)
{
    g_sim_io.ai[g_inst.group[0].ai_dep] = celsius_to_pt1000(t);
    for (int i = 0; i < 20; i++) {
        sensors_update(1.0f);
    }
}

static void run_group(group_t *gp, gen_t *gens, float demand, float t_ext, const bool *inhib,
                      unsigned seconds)
{
    for (unsigned i = 0; i < seconds; i++) {
        group_step(gp, gens, demand, t_ext, inhib);
    }
}

static void test_cascade(void)
{
    static gen_t gens[MAX_GENS];
    static group_t groups[MAX_GROUPS];
    static pump_pair_t pumps[MAX_PUMPS];
    bool inhib[MAX_GENS] = { false };
    char err[96];

    load_site(build_cascade_site);
    CHECK(inst_check(&g_inst, err, sizeof(err)));
    alarms_init();
    sensors_init();
    for (uint8_t i = 0; i < g_inst.n_pumps; i++) {
        pump_pair_init(&pumps[i], i);
    }
    generators_init(gens, groups, pumps);
    group_t *gp = &groups[0];

    /* collecteur froid, besoin 70 °C : la biomasse (rang 0) démarre seule ;
     * la PAC (rang 0) est hors domaine (consigne > 55 °C) */
    set_coll(40.0f);
    run_group(gp, gens, 70.0f, 0.0f, inhib, 1);
    CHECK(gens[0].on && !gens[1].on && !gens[2].on && !gens[3].on);
    CHECK(!gens[3].available);
    NEAR(g_sim_io.ao[g_inst.gen[0].ao_cmd], 7.0f, 1e-3);     /* consigne 70 °C */

    /* consigne non atteinte : étagement après stage_up_s */
    run_group(gp, gens, 70.0f, 0.0f, inhib, g_inst.group[0].stage_up_s - 10u);
    CHECK(!gens[1].on);
    run_group(gp, gens, 70.0f, 0.0f, inhib, 20u);
    CHECK(gens[1].on && !gens[2].on);

    /* défaut Gaz1 : retrait immédiat, relève par Gaz2 */
    g_sim_io.di[g_inst.gen[1].di_fault] = true;
    run_group(gp, gens, 70.0f, 0.0f, inhib, 10u);
    CHECK(!gens[1].on && !g_sim_io.dout[g_inst.gen[1].do_enable]);
    CHECK(alarm_active(ALC_GEN_DEFAUT, 1));
    run_group(gp, gens, 70.0f, 0.0f, inhib, g_inst.group[0].stage_up_s + 5u);
    CHECK(gens[2].on);
    g_sim_io.di[g_inst.gen[1].di_fault] = false;

    /* inhibition par sécurité : coupure immédiate */
    inhib[2] = true;
    run_group(gp, gens, 70.0f, 0.0f, inhib, 1u);
    CHECK(!gens[2].on && !g_sim_io.dout[g_inst.gen[2].do_enable]);
    inhib[2] = false;

    /* collecteur trop chaud avec 2 générateurs : déclenchement du dernier appelé */
    run_group(gp, gens, 70.0f, 0.0f, inhib, g_inst.group[0].stage_up_s + 5u);
    CHECK(gens[0].on && (gens[1].on || gens[2].on));
    set_coll(80.0f);
    /* un déclenchement par temporisation : jusqu'à 2 générateurs à retirer */
    run_group(gp, gens, 70.0f, 0.0f, inhib, 2u * (g_inst.group[0].stage_down_s + 10u));
    CHECK(gens[0].on && !gens[1].on && !gens[2].on);

    /* plus de besoin : la biomasse respecte son temps mini de marche */
    run_group(gp, gens, 0.0f, 0.0f, inhib, 10u);
    CHECK(gens[0].on);
    run_group(gp, gens, 0.0f, 0.0f, inhib, g_inst.gen[0].min_on_s);
    CHECK(!gens[0].on);

    /* PAC : appelée en base à 45 °C (biomasse consignée), arrêtée sous -5 °C */
    g_inst.gen[0].hors_service = 1u;
    set_coll(40.0f);
    run_group(gp, gens, 45.0f, 2.0f, inhib, g_inst.gen[3].min_off_s + 1u);
    CHECK(gens[3].on && !gens[0].on);
    CHECK(g_sim_io.ao[g_inst.gen[3].ao_cmd] > 0.0f);          /* puissance 0-10 V */
    run_group(gp, gens, 45.0f, -8.0f, inhib, 1u);
    CHECK(!gens[3].on && (gens[1].on || gens[2].on));         /* relève immédiate */
    g_inst.gen[0].hors_service = 0u;

    /* aucun générateur disponible : alarme urgente */
    for (unsigned i = 0; i < 4; i++) {
        inhib[i] = true;
    }
    run_group(gp, gens, 45.0f, -8.0f, inhib, 1u);
    CHECK(alarm_active(ALC_PROD_INDISPONIBLE, 0) && gp->n_on == 0u);
}

static void test_safety(void)
{
    safety_t s;
    load_site(site_demo);
    alarms_init();
    sensors_init();
    safety_init(&s);
    safety_step(&s);
    for (unsigned g = 0; g < g_inst.n_gens; g++) {
        CHECK(!s.inhibit_gen[g]);
    }
    /* détection gaz (NF ouvert) : seules les deux chaudières gaz sont coupées */
    g_sim_io.di[g_inst.saf[2].di] = false;
    safety_step(&s);
    CHECK(s.inhibit_gen[1] && s.inhibit_gen[2]);
    CHECK(!s.inhibit_gen[0] && !s.inhibit_gen[3] && !s.inhibit_gen[4]);
    CHECK(alarm_active(ALC_SECURITE, 2));
    g_sim_io.di[g_inst.saf[2].di] = true;
    /* manque d'eau BT : groupe BT seulement */
    g_sim_io.di[g_inst.saf[1].di] = false;
    safety_step(&s);
    CHECK(s.inhibit_gen[4] && s.inhibit_gen[5] && !s.inhibit_gen[0]);
    /* arrêt d'urgence : tout */
    g_sim_io.di[g_inst.saf[3].di] = false;
    safety_step(&s);
    for (unsigned g = 0; g < g_inst.n_gens; g++) {
        CHECK(s.inhibit_gen[g]);
    }
}

/* ======================================================================= */
/*  Identification                                                         */
/* ======================================================================= */

/* Données synthétiques : émetteurs + bâtiment 1R1C de paramètres connus,
 * débit VARIABLE (ralenti de nuit + étranglement aléatoire), loi d'eau avec
 * réduit de nuit, mesures bruitées. */
#define SYN_K    0.99      /* kW/K^n           */
#define SYN_N    1.3
#define SYN_UA   5.56      /* kW/K             */
#define SYN_TAU  50.0      /* h                */
#define SYN_G    7.5       /* kW               */
#define SYN_Q    8.8       /* m3/h nominal     */

static void synth_samples(ident_sample_t *s, bool flow_known)
{
    const double c_kwh = SYN_UA * SYN_TAU;
    heating_curve_t curve = { .x = { -10, -7, 0, 10, 18 }, .y = { 80, 75, 63, 45, 27 } };
    uint32_t rnd = 1u;
    double ti = 19.0;

    for (uint16_t h = 0; h < IDENT_NB_SAMPLES; h++) {
        double day = h / 24.0;
        double te = 3.0 + 6.0 * sin(day * 0.9) - 4.0 * cos(6.2831853 * (h % 24) / 24.0);
        bool confort = (h % 24) >= 6 && (h % 24) < 22;
        double tdep = hc_eval(&curve, (float)te) - (confort ? 0.0 : 7.5);
        rnd = rnd * 1103515245u + 12345u;
        double frac = (confort ? 1.0 : 0.6) * (0.75 + 0.25 * (((rnd >> 16) % 1000u) / 1000.0));
        double mcp = SYN_Q * frac * IDENT_KW_PER_M3H_K;
        double acc_dt = 0.0, acc_ti = 0.0, acc_q = 0.0;
        for (int k = 0; k < 60; k++) {          /* pas de 1 min */
            /* P tel que Tdép = Ti + (P/K)^(1/n) + P / (2 m.cp) (bissection) */
            double lo = 0.0, hi = 500.0;
            for (int it = 0; it < 50; it++) {
                double mid = 0.5 * (lo + hi);
                if (ti + pow(mid / SYN_K, 1.0 / SYN_N) + 0.5 * mid / mcp > tdep) hi = mid; else lo = mid;
            }
            double p = (tdep > ti) ? 0.5 * (lo + hi) : 0.0;
            ti += (p - SYN_UA * (ti - te) + SYN_G) / c_kwh / 60.0;
            acc_dt += p / mcp;
            acc_ti += ti;
            acc_q += p;
        }
        rnd = rnd * 1103515245u + 12345u;
        double bruit = ((int)((rnd >> 16) % 1000u) - 500) / 500.0 * 0.02;   /* +-0,02 K */
        s[h].hour = h;
        s[h].te = (float)te;
        s[h].dt = (float)(acc_dt / 60.0 + bruit);
        s[h].ti = (float)(acc_ti / 60.0 + bruit);
        s[h].tm = (float)(tdep - 0.5 * acc_dt / 60.0);
        s[h].q = flow_known ? (float)(acc_q / 60.0 * (1.0 + bruit)) : -1.0f;
    }
}

static void test_ident(void)
{
    static ident_sample_t s[IDENT_NB_SAMPLES];
    heating_curve_t curve = { .x = { -10, -7, 0, 10, 18 }, .y = { 80, 75, 63, 45, 27 } };
    /* départ idéal à -7 °C, robinets ouverts (débit nominal) */
    double p7 = SYN_UA * 27.0 - SYN_G;
    double y7 = 20.0 + pow(p7 / SYN_K, 1.0 / SYN_N) + 0.5 * p7 / (SYN_Q * IDENT_KW_PER_M3H_K);
    bld_model_t m;
    float y[HC_NB_PTS];

    params_set_defaults(&g_par);

    /* --- débit variable mesuré : modèle physique en kW --- */
    synth_samples(s, true);
    CHECK(ident_fit(s, IDENT_NB_SAMPLES, 1.3f, &m));
    CHECK(m.mode == IDENT_MODE_DEBIT);
    NEAR(m.n_exp, SYN_N, 0.05);
    NEAR(m.k_em, SYN_K, 0.12);
    NEAR(m.ua, SYN_UA, 0.3);
    NEAR(m.tau_h, SYN_TAU, 5.0);
    NEAR(m.g, SYN_G, 1.5);
    NEAR(m.p_base, SYN_UA * 27.0 - SYN_G, 6.0);
    CHECK(m.flow_ratio > 1.5f);                     /* variation détectée */
    ident_curve(&m, 20.0f, &curve, y);
    NEAR(y[1], y7, 1.0);
    for (unsigned k = 1; k < HC_NB_PTS; k++) {
        CHECK(y[k] < y[k - 1]);
    }

    /* --- débit variable non mesuré : unités relatives, n nominal --- */
    synth_samples(s, false);
    CHECK(ident_fit(s, IDENT_NB_SAMPLES, 1.3f, &m));
    CHECK(m.mode == IDENT_MODE_SANS_DEBIT);
    NEAR(m.n_exp, SYN_N, 0.05);
    NEAR(m.ua, SYN_UA / SYN_K, 0.4);                /* UA / K */
    NEAR(m.tau_h, SYN_TAU, 5.0);
    NEAR(m.g / m.ua, SYN_G / SYN_UA, 0.3);          /* écart de non-chauffage [K] */
    ident_curve(&m, 20.0f, &curve, y);
    NEAR(y[1], y7, 1.5);

    /* trop peu de données -> modèle refusé */
    bld_model_t m2;
    CHECK(!ident_fit(s, 30, 1.3f, &m2));

    /* application progressive, limitée à 3 K par jour */
    circuit_par_t cp;
    circuit_par_defaults(&cp, EMIT_RADIATEUR);
    for (unsigned k = 0; k < HC_NB_PTS; k++) {
        cp.curve.y[k] -= 10.0f;
        m.curve_y[k] = y[k];
    }
    float y0 = cp.curve.y[2];
    CHECK(ident_apply_curve(&m, &cp));
    NEAR(cp.curve.y[2] - y0, 3.0f, 1e-4);

    /* relance prédictive : plus longue par grand froid, nulle si déjà chaud */
    float r0 = ident_relance_min(&m, 17.0f, 5.0f, 19.8f, 80.0f);
    float r1 = ident_relance_min(&m, 17.0f, -7.0f, 19.8f, 80.0f);
    CHECK(r0 > 0.0f && r1 > r0);
    NEAR(ident_relance_min(&m, 20.0f, 0.0f, 19.8f, 80.0f), 0.0f, 1e-4);
}

static void test_autotune(void)
{
    /* procédé du 1er ordre + retard : K = 0,3 K/%, T = 40 s, retard 10 s */
    autotune_t at;
    float y = 50.0f, buf[10] = { 0 };
    autotune_start(&at);
    CHECK(at.essais_restants == AT_ESSAIS_AUTO);
    for (int t = 0; t < 3000 && autotune_running(&at); t++) {
        float u = autotune_step(&at, 50.0f, y, 50.0f, 20.0f, true);
        float ud = buf[t % 10];
        buf[t % 10] = u;
        y += (35.0f + 0.3f * ud - y) / 40.0f;
    }
    CHECK(at.state == AT_OK);
    CHECK(at.kp > 1.0f && at.kp < 20.0f);
    CHECK(at.ti > 20.0f && at.ti < 400.0f);
    NEAR(at.dp_ref, 20.0f, 1e-3);

    /* conditions dégradées : échec motivé, relance possible */
    autotune_start(&at);
    (void)autotune_step(&at, 50.0f, 50.0f, 50.0f, 20.0f, false);
    CHECK(at.state == AT_ECHEC && at.raison == AT_RAISON_CONDITIONS);
    autotune_restart(&at);
    CHECK(autotune_running(&at) && at.essais_restants == AT_ESSAIS_AUTO);
}

/* ======================================================================= */
/*  Modbus                                                                 */
/* ======================================================================= */

static uint16_t mb_req(uint8_t *f, uint16_t n)
{
    uint16_t crc = modbus_crc16(f, n);
    f[n] = (uint8_t)(crc & 0xFF);
    f[n + 1] = (uint8_t)(crc >> 8);
    return (uint16_t)(n + 2);
}

static uint16_t mb(uint8_t fc, uint16_t addr, uint16_t val, uint8_t *resp)
{
    uint8_t req[MB_MAX_FRAME];
    req[0] = 5; req[1] = fc;
    req[2] = (uint8_t)(addr >> 8); req[3] = (uint8_t)addr;
    req[4] = (uint8_t)(val >> 8);  req[5] = (uint8_t)val;
    return modbus_rtu_process(5, req, mb_req(req, 6), resp);
}

static uint16_t reg(const uint8_t *resp, unsigned i)
{
    return (uint16_t)((resp[3 + 2 * i] << 8) | resp[4 + 2 * i]);
}

static void test_modbus(void)
{
    uint8_t req[MB_MAX_FRAME], resp[MB_MAX_FRAME];
    uint16_t n;

    /* vecteur de référence : 01 03 00 00 00 01 -> CRC 0x0A84 (84 0A) */
    const uint8_t ref[] = { 0x01, 0x03, 0x00, 0x00, 0x00, 0x01 };
    CHECK(modbus_crc16(ref, 6) == 0x0A84u);

    load_site(site_transvaal);
    g_sim_io.ai[g_inst.press[0].ai] = 4.0f + 16.0f * 1.5f / 6.0f;
    CHECK(ecu_init());
    ecu_step_1s();

    /* voies AI : T ext en 0,1 °C, pression en 0,01 bar */
    n = mb(0x04, 0, 1, resp);
    CHECK(n == 7 && reg(resp, 0) == 200);
    n = mb(0x04, g_inst.press[0].ai, 1, resp);
    CHECK(n == 7 && reg(resp, 0) == 150);

    /* global : nombre d'objets */
    n = mb(0x04, 100, 4, resp);
    CHECK(n == 13 && reg(resp, 0) == 1 && reg(resp, 1) == 1 && reg(resp, 2) == 2 && reg(resp, 3) == 1);

    /* bloc circuit 1 : consigne confort, hors plage, courbe non croissante */
    n = mb(0x06, 550, 210, resp);
    CHECK(n == 8);
    NEAR(g_inst.circ[1].par.t_amb_confort, 21.0f, 1e-4);
    n = mb(0x06, 550, 300, resp);
    CHECK(n == 5 && resp[1] == 0x86 && resp[2] == 0x03);
    n = mb(0x06, 554, (uint16_t)(int16_t)-120, resp);         /* x1 = -12 < x0 */
    CHECK(n == 5 && resp[2] == 0x03);
    NEAR(g_inst.circ[1].par.curve.x[1], -7.0f, 1e-4);

    /* FC16 : réduit = 16,0 et mode forcé confort (4) sur le circuit 0 */
    uint8_t w[] = { 0x05, 0x10, 0x01, 0xF5, 0x00, 0x02, 0x04, 0x00, 160, 0x00, 0x04 };
    memcpy(req, w, sizeof(w));
    n = modbus_rtu_process(5, req, mb_req(req, sizeof(w)), resp);
    CHECK(n == 8);
    NEAR(g_inst.circ[0].par.t_amb_reduit, 16.0f, 1e-4);
    CHECK(g_inst.circ[0].par.forced_mode == MODE_FORCE_CONFORT);

    /* ambiance radio et débit de pompe écrits par la GTB, relus en IR */
    CHECK(mb(0x06, 567, 195, resp) == 8);
    CHECK(mb(0x06, 568, 880, resp) == 8);
    ecu_step_1s();
    CHECK(ecu_circuit(1)->room_ok);
    n = mb(0x04, 555, 2, resp);
    CHECK(n == 9 && reg(resp, 0) == 195 && reg(resp, 1) == 880);
    n = mb(0x06, 567, 512, resp);                             /* 51,2 °C */
    CHECK(n == 5 && resp[2] == 0x03);

    /* générateur consigné pour maintenance */
    CHECK(mb(0x06, 300, 1, resp) == 8 && g_inst.gen[0].hors_service == 1u);
    CHECK(mb(0x06, 300, 2, resp) == 5);
    CHECK(mb(0x06, 300, 0, resp) == 8);

    /* acquittement, ECS */
    CHECK(mb(0x06, 99, 1, resp) == 8);
    CHECK(mb(0x06, 1200, 620, resp) == 8);
    NEAR(g_inst.dhw[0].t_cons, 62.0f, 1e-4);
    CHECK(mb(0x06, 1200, 800, resp) == 5);                    /* >= T légionelle */

    /* adresse non mappée, objet inexistant, autre esclave, CRC faux, fonction */
    CHECK(mb(0x04, 600, 1, resp) == 5 && resp[2] == 0x02);    /* circuit 2 absent */
    CHECK(mb(0x03, 1100, 1, resp) == 5 && resp[2] == 0x02);
    memcpy(req, ref, 6);
    n = mb_req(req, 6);
    CHECK(modbus_rtu_process(7, req, n, resp) == 0);
    req[n - 1] ^= 0xFF;
    CHECK(modbus_rtu_process(1, req, n, resp) == 0);
    CHECK(mb(0x2B, 0, 1, resp) == 5 && resp[1] == 0xAB && resp[2] == 0x01);
}

int main(void)
{
    test_conversions();
    test_curve();
    test_pi();
    test_schedule();
    test_installation();
    test_pump_pair();
    test_sensor_fault();
    test_cascade();
    test_safety();
    test_ident();
    test_autotune();
    test_modbus();
    printf("%d verifications, %d echec(s)\n", s_run, s_fail);
    return s_fail ? 1 : 0;
}
