/*
 * plant.c - Modèle thermique générique de chaufferie.
 *
 *  Groupe       : collecteur = un noeud d'eau (capacité), alimenté par ses
 *                 générateurs, prélevé par ses circuits et ses ballons.
 *  Générateurs  : chaudières gaz / fioul (consigne interne, puissance,
 *                 TOR, 2 allures), biomasse (rampe lente, inertie du foyer),
 *                 PAC (puissance fonction de T ext, coupure HP, COP),
 *                 électrique, sous-station.
 *  Circuits     : émetteurs (radiateurs, plancher, ventilo, aérothermes)
 *                 + bâtiment du 1er ordre, vanne 0-10 V / 3 points / direct,
 *                 robinets thermostatiques et ralenti de nuit (débit variable).
 *  Ballons      : primaire 4 couches + préparateur instantané, ou ballon ECS
 *                 4 couches à échangeur, appoint électrique, bouclage.
 *  Ordres de grandeur réalistes, sans prétention de calage fin.
 */
#include "plant.h"
#include "hal_sim.h"
#include "sensors.h"
#include <math.h>
#include <string.h>

#define CP          4186.0
#define PI_D        3.14159265358979
#define VALVE_0_10_STROKE_S 90.0
#define T_PRIM_RET_ECS 25.0
#define T_EAU_FROIDE   10.0

typedef struct {
    double tdep, tret, n, water_l_kw, inertia;
} emit_design_t;

static const emit_design_t s_em[EMIT_COUNT] = {
    [EMIT_RADIATEUR]  = { 75.0, 60.0, 1.3, 12.0, 1.0 },
    [EMIT_PLANCHER]   = { 40.0, 33.0, 1.1, 15.0, 8.0 },   /* inertie de la dalle */
    [EMIT_VENTILO]    = { 60.0, 50.0, 1.0,  4.0, 1.0 },
    [EMIT_AEROTHERME] = { 80.0, 60.0, 1.0,  3.0, 1.0 },
};

static double clampd(double v, double lo, double hi)
{
    return v < lo ? lo : (v > hi ? hi : v);
}

double plant_noise(void)
{
    static uint32_t st = 12345u;
    st = st * 1664525u + 1013904223u;
    double u1 = ((st >> 8) + 1.0) / 16777217.0;
    st = st * 1664525u + 1013904223u;
    double u2 = (st >> 8) / 16777216.0;
    return sqrt(-2.0 * log(u1)) * cos(6.283185307 * u2);
}

/* Hiver parisien sur 14 jours (puis répété) : froid sec, vague de froid, redoux... */
#define NB_JOURS_METEO 14
double plant_t_ext_profile(double t_s)
{
    static const double mean[NB_JOURS_METEO] = {
        3.0, -5.0, 9.0, 6.0, 1.0, -2.0, 4.0, 8.0, 11.0, 5.0, 0.0, -3.0, 2.0, 7.0 };
    static const double amp[NB_JOURS_METEO] = {
        4.0, 3.0, 3.0, 5.0, 4.0, 3.0, 4.0, 5.0, 4.0, 3.0, 4.0, 3.0, 5.0, 4.0 };
    double h = fmod(t_s / 3600.0, 24.0);
    double dd = clampd(fmod(t_s / 86400.0, (double)NB_JOURS_METEO) - 0.5, 0.0, NB_JOURS_METEO - 1.0);
    int i = (int)dd;
    if (i > NB_JOURS_METEO - 2) {
        i = NB_JOURS_METEO - 2;
    }
    double fr = dd - i;
    double m = mean[i] + fr * (mean[i + 1] - mean[i]);
    double a = amp[i] + fr * (amp[i + 1] - amp[i]);
    /* minimum vers 6 h, maximum vers 15 h */
    double phase = (h < 15.0 && h >= 6.0) ? (h - 6.0) / 9.0 * PI_D
                                          : PI_D + fmod(h + 24.0 - 15.0, 24.0) / 15.0 * PI_D;
    return m - a * cos(phase);
}

/* Profil de puisage ECS [W] pour une pointe de peak_kw. */
static double ecs_draw_w(const plant_t *p, int i)
{
    double peak = p->site.ecs_peak_kw[i] * 1000.0;
    double h = fmod(p->t_s / 3600.0, 24.0);
    int dow = (int)(p->t_s / 86400.0) % 7;
    if (p->site.ecs_profile[i] == PROFIL_CUISINE) {
        if (dow >= 5) {
            return 0.03 * peak;
        }
        double g = (h - 11.5) / 1.3;
        return 0.03 * peak + peak * exp(-g * g);
    }
    double g1 = (h - 7.5) / 1.0, g2 = (h - 12.5) / 0.8, g3 = (h - 20.0) / 1.3;
    return peak / 60.0 * (3.0 + 60.0 * exp(-g1 * g1) + 25.0 * exp(-g2 * g2) +
                          45.0 * exp(-g3 * g3));
}

bool plant_pump_running(const plant_t *p, uint8_t pump)
{
    if (pump == NO_OBJ || pump >= g_inst.n_pumps) {
        return true;
    }
    const pump_cfg_t *c = &g_inst.pump[pump];
    for (unsigned h = 0u; h < 2u; h++) {
        if (c->do_h[h] != NO_CH && g_sim_io.dout[c->do_h[h]] && !p->head_broken[pump][h]) {
            return true;
        }
    }
    return false;
}

static bool dout(uint8_t ch) { return ch != NO_CH && g_sim_io.dout[ch]; }
static double aout(uint8_t ch) { return (ch != NO_CH) ? g_sim_io.ao[ch] : 0.0; }

void plant_init(plant_t *p, const plant_site_t *site)
{
    memset(p, 0, sizeof(*p));
    p->site = *site;
    p->t_ext = plant_t_ext_profile(0.0);
    p->pression_bar = 1.8;

    for (unsigned g = 0u; g < g_inst.n_groups; g++) {
        double water = site->group_water_l[g];
        if (water <= 0.0) {
            water = 400.0;
            for (unsigned i = 0u; i < g_inst.n_gens; i++) {
                if (g_inst.gen[i].group == g) {
                    water += 1.5 * g_inst.gen[i].p_nom_kw;
                }
            }
        }
        p->grp[g].c = water * CP;
        p->grp[g].t = 45.0;
        p->grp[g].t_ret = 40.0;
    }
    for (unsigned i = 0u; i < g_inst.n_circ; i++) {
        building_t *b = &p->bld[i];
        const emit_design_t *e = &s_em[g_inst.circ[i].emitter];
        double q = site->q_design_kw[i] * 1000.0;
        double tm = 0.5 * (e->tdep + e->tret);
        double tau = (site->tau_room_h[i] > 0.0) ? site->tau_room_h[i] : 50.0;
        b->q_design_kw = site->q_design_kw[i];
        b->n = e->n;
        b->k_em = q / pow(tm - 20.0, e->n);
        b->m_nom = q / (CP * (e->tdep - e->tret));
        b->ua = q / 27.0;                       /* 20 °C - (-7 °C) */
        b->c_room = b->ua * tau * 3600.0;
        b->c_rad = site->q_design_kw[i] * e->water_l_kw * CP * e->inertia;
        b->gains = site->gains_frac * q;
        b->t_room = 19.5;
        b->t_rad = 30.0;
        b->t_dep = 30.0;
    }
    for (unsigned i = 0u; i < g_inst.n_dhw; i++) {
        ptank_t *t = &p->tank[i];
        double peak = site->ecs_peak_kw[i] * 1000.0;
        t->node_kg = site->tank_l[i] / PLANT_NB_NODES;
        t->m_charge = 1.3 * peak / (CP * 20.0);
        t->ua_coil = peak / 15.0;       /* échangeur dimensionné pour la pointe */
        for (int k = 0; k < PLANT_NB_NODES; k++) {
            t->node[k] = 60.0;
        }
        t->t_ecs_dep = 52.0;
        t->t_ecs_ret = 50.0;
    }
}

/* ======================================================================= */
/*  Entrées de l'ECU                                                       */
/* ======================================================================= */

static void write_ai(const plant_t *p, uint8_t ch, double val, double noise_k)
{
    if (ch == NO_CH || ch >= g_inst.n_ai) {
        return;
    }
    const ai_cfg_t *a = &g_inst.ai[ch];
    bool broken = p->ai_broken[ch];
    float v;
    switch ((ai_type_t)a->type) {
    case AI_PT1000:
        v = broken ? 1.0e6f : celsius_to_pt1000((float)(val + noise_k * plant_noise()));
        break;
    case AI_PT100:
        v = broken ? 1.0e5f : 0.1f * celsius_to_pt1000((float)(val + noise_k * plant_noise()));
        break;
    case AI_NTC10K:
        v = broken ? 1.0e7f : celsius_to_ntc10k((float)(val + noise_k * plant_noise()));
        break;
    case AI_MA_4_20:
        v = broken ? 0.0f : (float)(4.0 + 16.0 * (val - a->lo) / (a->hi - a->lo));
        break;
    case AI_V_0_10:
        v = broken ? -1.0f : (float)(10.0 * (val - a->lo) / (a->hi - a->lo));
        break;
    default:
        v = 0.0f;
        break;
    }
    g_sim_io.ai[ch] = v;
}

void plant_inputs(plant_t *p, double noise_k)
{
    const installation_t *in = &g_inst;

    write_ai(p, in->ai_text, p->t_ext, noise_k);
    for (unsigned g = 0u; g < in->n_groups; g++) {
        write_ai(p, in->group[g].ai_dep, p->grp[g].t, noise_k);
        write_ai(p, in->group[g].ai_ret, p->grp[g].t_ret, noise_k);
    }
    for (unsigned i = 0u; i < in->n_gens; i++) {
        const gen_cfg_t *c = &in->gen[i];
        const pgroup_t *gr = &p->grp[c->group];
        /* le générateur régule son propre départ : faible écart avec le collecteur */
        write_ai(p, c->ai_dep, gr->t + 2.0 * p->gen[i].p_kw / c->p_nom_kw, noise_k);
        /* boucle anti-condensation (pompe de recyclage + vanne thermostatique) :
         * le retour vu par le générateur est relevé au-dessus de son mini */
        double t_ret = gr->t_ret;
        if (c->pump != NO_OBJ && c->t_ret_min > 0.0 && plant_pump_running(p, c->pump)) {
            t_ret = fmax(t_ret, c->t_ret_min + 3.0);
        }
        write_ai(p, c->ai_ret, t_ret, noise_k);
        g_sim_io.di[c->di_fault] = p->gen_fault[i];
    }
    for (unsigned i = 0u; i < in->n_circ; i++) {
        const circuit_cfg_t *c = &in->circ[i];
        const building_t *b = &p->bld[i];
        write_ai(p, c->ai_dep, b->t_dep, noise_k);
        write_ai(p, c->ai_ret, b->t_rad, noise_k);
        write_ai(p, c->ai_room, b->t_room, noise_k);
        write_ai(p, c->ai_flow, plant_flow_m3h(p, (int)i), 0.0);
    }
    for (unsigned i = 0u; i < in->n_dhw; i++) {
        const dhw_cfg_t *c = &in->dhw[i];
        const ptank_t *t = &p->tank[i];
        write_ai(p, c->ai_top, t->node[0], noise_k);
        write_ai(p, c->ai_bot, t->node[PLANT_NB_NODES - 1], noise_k);
        write_ai(p, c->ai_ecs_dep, t->t_ecs_dep, noise_k);
        write_ai(p, c->ai_ecs_ret, t->t_ecs_ret, noise_k);
    }
    for (unsigned i = 0u; i < in->n_press; i++) {
        write_ai(p, in->press[i].ai, p->pression_bar, 0.0);
    }
    for (unsigned i = 0u; i < in->n_pumps; i++) {
        const pump_cfg_t *c = &in->pump[i];
        for (unsigned h = 0u; h < 2u; h++) {
            if (c->di_fault[h] != NO_CH) {
                g_sim_io.di[c->di_fault[h]] = dout(c->do_h[h]) && p->head_broken[i][h];
            }
        }
    }
    for (unsigned i = 0u; i < in->n_safety; i++) {
        const safety_cfg_t *s = &in->saf[i];
        g_sim_io.di[s->di] = g_inst.di[s->di].nf ? !p->saf_active[i] : p->saf_active[i];
    }
    for (unsigned i = 0u; i < in->n_meters; i++) {
        const meter_cfg_t *m = &in->meter[i];
        double total = p->src[p->site.meter_src[i]];
        while (total - p->pulse_acc[i] >= m->unit_per_imp) {
            p->pulse_acc[i] += m->unit_per_imp;
            g_sim_io.pulses[m->di]++;
        }
    }
}

/* ======================================================================= */
/*  Pas de calcul                                                          */
/* ======================================================================= */

static void step_gen(plant_t *p, unsigned i, double dt)
{
    const gen_cfg_t *c = &g_inst.gen[i];
    pgen_t *g = &p->gen[i];
    double t = p->grp[c->group].t;
    double pmin = c->p_min_pct / 100.0;
    bool en = dout(c->do_enable) && !p->gen_fault[i] && plant_pump_running(p, c->pump);
    double target = 0.0;

    if (en) {
        switch ((gen_cmd_t)c->cmd) {
        case GEN_CMD_CONSIGNE: {
            double set = aout(c->ao_cmd) / c->ao_scale;
            if (t < set - 3.0) {
                g->thermostat = true;
            } else if (t > set + 3.0) {
                g->thermostat = false;
            }
            target = g->thermostat ? clampd((set + 3.0 - t) / 8.0, pmin, 1.0) : 0.0;
            break;
        }
        case GEN_CMD_PUISSANCE:
            target = clampd(aout(c->ao_cmd) / c->ao_scale / 100.0, pmin, 1.0);
            break;
        case GEN_CMD_TOR:
            target = 1.0;
            break;
        default:
            target = dout(c->do_stage2) ? 1.0 : pmin;
            break;
        }
    } else {
        g->thermostat = false;
    }
    target *= c->p_nom_kw;

    if (c->type == GEN_PAC) {
        double cap = c->p_nom_kw * clampd(1.0 + 0.025 * (p->t_ext - 7.0), 0.4, 1.2);
        target = (t >= c->t_dep_max - 0.5) ? 0.0 : fmin(target, cap);   /* coupure HP */
    }
    if (c->type == GEN_BIOMASSE) {
        /* foyer : montée et extinction lentes (~20 min) */
        double rate = c->p_nom_kw / 1200.0 * dt;
        g->p_kw += clampd(target - g->p_kw, -rate, rate);
    } else {
        g->p_kw += (target - g->p_kw) * fmin(dt / 30.0, 1.0);
    }
    if (g->p_kw < 0.0) {
        g->p_kw = 0.0;
    }

    double kwh = g->p_kw * dt / 3600.0;
    g->energy_kwh += kwh;
    switch ((gen_type_t)c->type) {
    case GEN_GAZ_COND:  p->src[SRC_GAZ] += kwh / (0.92 * 11.2); break;
    case GEN_GAZ_STD:   p->src[SRC_GAZ] += kwh / (0.85 * 11.2); break;
    case GEN_FIOUL:     p->src[SRC_FIOUL] += kwh / (0.87 * 10.0); break;
    case GEN_BIOMASSE:  p->src[SRC_BOIS] += kwh; break;
    case GEN_ELEC:      p->src[SRC_ELEC] += kwh; break;
    case GEN_SOUS_STATION: p->src[SRC_SST] += kwh; break;
    case GEN_PAC: {
        double cop = clampd(0.45 * (t + 273.15) / fmax(t - p->t_ext, 5.0), 1.5, 6.0);
        p->src[SRC_ELEC] += kwh / cop;
        break;
    }
    default:
        break;
    }
}

static void step_circuit(plant_t *p, unsigned i, double dt, double *q_out, double *m_ret,
                         double *mt_ret)
{
    const circuit_cfg_t *c = &g_inst.circ[i];
    building_t *b = &p->bld[i];
    double tg = p->grp[c->group].t;

    double frac = 1.0;
    if (p->site.debit_variable) {
        double h = fmod(p->t_s / 3600.0, 24.0);
        if (c->emitter == EMIT_RADIATEUR) {
            frac *= clampd(0.5 + (p->site.t_trv - b->t_room) / 1.0, 0.15, 1.0);
        }
        if (h >= 22.0 || h < 6.0) {
            frac *= 0.65;
        }
    }
    double m = plant_pump_running(p, c->pump) ? b->m_nom * frac : 0.0;
    b->m_kgs = m;

    if (c->act == ACT_0_10V) {
        double step = dt / VALVE_0_10_STROKE_S;
        b->pos += clampd(aout(c->ao_valve) / 10.0 - b->pos, -step, step);
    } else if (c->act == ACT_3POINTS) {
        double dir = (dout(c->do_open) ? 1.0 : 0.0) - (dout(c->do_close) ? 1.0 : 0.0);
        b->pos = clampd(b->pos + dir * dt / (double)c->travel_s, 0.0, 1.0);
    } else {
        b->pos = 1.0;
    }

    if (m > 0.0) {
        double t_mix = b->pos * tg + (1.0 - b->pos) * b->t_rad;
        b->t_dep += (t_mix - b->t_dep) * dt / 15.0;
        *q_out += b->pos * m * CP * (tg - b->t_rad);
        *m_ret += b->pos * m;
        *mt_ret += b->pos * m * b->t_rad;
    } else {
        b->t_dep += (b->t_rad - b->t_dep) * dt / 600.0;
    }
    /* émission sur la température moyenne entrée/sortie de l'émetteur */
    double d = 0.5 * (b->t_dep + b->t_rad) - b->t_room;
    double q_em = d > 0.0 ? b->k_em * pow(d, b->n) : 0.0;
    b->t_rad += (m * CP * (b->t_dep - b->t_rad) - q_em) / b->c_rad * dt;
    b->t_room += (q_em + b->gains - b->ua * (b->t_room - p->t_ext)) / b->c_room * dt;
}

static void step_tank(plant_t *p, unsigned i, double dt, double *q_out, double *m_ret,
                      double *mt_ret)
{
    const dhw_cfg_t *c = &g_inst.dhw[i];
    ptank_t *t = &p->tank[i];
    double tg = p->grp[c->group].t;
    const int last = PLANT_NB_NODES - 1;
    double src[PLANT_NB_NODES] = { 0 };     /* W par couche */
    double tn[PLANT_NB_NODES];
    bool charging = plant_pump_running(p, c->pump_charge);
    bool boucl = c->pump_boucl != NO_OBJ && plant_pump_running(p, c->pump_boucl);
    bool valid = (c->do_valid == NO_CH) || dout(c->do_valid);
    double loop_w = boucl ? 0.1 * p->site.ecs_peak_kw[i] * 1000.0 : 0.0;
    double draw_w = valid ? ecs_draw_w(p, (int)i) : 0.0;

    if (dout(c->do_resist)) {
        src[last] += p->site.resist_kw[i] * 1000.0;
        p->src[SRC_ELEC] += p->site.resist_kw[i] * dt / 3600.0;
    }

    if (c->type == DHW_PRIMAIRE) {
        /* eau primaire : chargée par le haut, puisée par le préparateur */
        double set_ecs = dout(c->do_choc) ? 70.0 : 55.0;
        double p_draw = draw_w * (set_ecs - T_EAU_FROIDE) / 45.0;
        double p_ecs = p_draw + loop_w;
        double top = t->node[0];
        double m_dis = (top > T_PRIM_RET_ECS + 5.0) ? p_ecs / (CP * (top - T_PRIM_RET_ECS)) : 0.0;
        double m_ch = charging ? t->m_charge : 0.0;
        double f = m_ch - m_dis;           /* > 0 : écoulement vers le bas */
        for (int k = 0; k < PLANT_NB_NODES; k++) {
            double in = 0.0, tk = t->node[k];
            if (k == 0) {
                in += m_ch * (tg - tk);
            }
            if (k == last) {
                in += m_dis * (T_PRIM_RET_ECS - tk);
            }
            if (f > 0.0 && k > 0) {
                in += f * (t->node[k - 1] - tk);
            }
            if (f < 0.0 && k < last) {
                in += -f * (t->node[k + 1] - tk);
            }
            tn[k] = tk + (in + src[k] / CP) / t->node_kg * dt;
        }
        *q_out += m_ch * CP * (tg - t->node[last]);
        *m_ret += m_ch;
        *mt_ret += m_ch * t->node[last];
        double tgt = valid ? fmin(set_ecs, top - 3.0) : 20.0;
        t->t_ecs_dep += (tgt - t->t_ecs_dep) * dt / 60.0;
        p->src[SRC_ECS] += p_draw / (CP * (set_ecs - T_EAU_FROIDE)) * dt / 1000.0;
    } else {
        /* ballon d'eau sanitaire : échangeur en partie basse, puisage en haut */
        if (charging) {
            double tl = 0.5 * (t->node[2] + t->node[last]);
            double pc = fmax(t->ua_coil * (tg - tl), 0.0);
            src[2] += 0.5 * pc;
            src[last] += 0.5 * pc;
            *q_out += pc;
            double mc = pc / (CP * 15.0);
            *m_ret += mc;
            *mt_ret += mc * (tg - 15.0);
        }
        double top = t->node[0];
        double m_tank = (top > T_EAU_FROIDE + 5.0) ? draw_w / (CP * (top - T_EAU_FROIDE)) : 0.0;
        src[0] -= loop_w;
        for (int k = 0; k < PLANT_NB_NODES; k++) {
            double tk = t->node[k];
            double t_in = (k == last) ? T_EAU_FROIDE : t->node[k + 1];
            tn[k] = tk + (m_tank * (t_in - tk) + src[k] / CP) / t->node_kg * dt;
        }
        double tgt = fmin(55.0, top);       /* mitigeur thermostatique */
        t->t_ecs_dep += (tgt - t->t_ecs_dep) * dt / 60.0;
        p->src[SRC_ECS] += draw_w / (CP * 45.0) * dt / 1000.0;
    }
    /* convection naturelle : une couche plus chaude que celle du dessus
     * remonte (mélange des deux) */
    for (int pass = 0; pass < PLANT_NB_NODES; pass++) {
        for (int k = last; k > 0; k--) {
            if (tn[k] > tn[k - 1]) {
                double mix = 0.5 * (tn[k] + tn[k - 1]);
                tn[k] = mix;
                tn[k - 1] = mix;
            }
        }
    }
    memcpy(t->node, tn, sizeof(tn));

    double ret_tgt = boucl ? t->t_ecs_dep - 4.0 : 20.0;
    t->t_ecs_ret += (ret_tgt - t->t_ecs_ret) * dt / (boucl ? 300.0 : 3600.0);
}

void plant_step(plant_t *p, double dt)
{
    double q_out[MAX_GROUPS] = { 0 }, m_ret[MAX_GROUPS] = { 0 }, mt_ret[MAX_GROUPS] = { 0 };
    double p_in[MAX_GROUPS] = { 0 };

    p->t_ext = plant_t_ext_profile(p->t_s);

    for (unsigned i = 0u; i < g_inst.n_gens; i++) {
        step_gen(p, i, dt);
        p_in[g_inst.gen[i].group] += p->gen[i].p_kw * 1000.0 - 500.0;   /* pertes */
    }
    for (unsigned i = 0u; i < g_inst.n_circ; i++) {
        uint8_t g = g_inst.circ[i].group;
        step_circuit(p, i, dt, &q_out[g], &m_ret[g], &mt_ret[g]);
    }
    for (unsigned i = 0u; i < g_inst.n_dhw; i++) {
        uint8_t g = g_inst.dhw[i].group;
        step_tank(p, i, dt, &q_out[g], &m_ret[g], &mt_ret[g]);
    }
    for (unsigned g = 0u; g < g_inst.n_groups; g++) {
        pgroup_t *gr = &p->grp[g];
        gr->t += (p_in[g] - q_out[g]) / gr->c * dt;
        gr->t_ret = (m_ret[g] > 1e-6) ? mt_ret[g] / m_ret[g] : gr->t;
    }
    p->t_s += dt;
}

double plant_flow_m3h(const plant_t *p, int circ)
{
    return p->bld[circ].m_kgs / 980.0 * 3600.0;
}

void plant_true_model(const plant_t *p, int circ, double *k_em, double *n, double *ua,
                      double *c_kwh, double *g_kw, double *mcp_kw)
{
    const building_t *b = &p->bld[circ];
    *k_em = b->k_em / 1000.0;
    *n = b->n;
    *ua = b->ua / 1000.0;
    *c_kwh = b->c_room / 3.6e6;
    *g_kw = b->gains / 1000.0;
    *mcp_kw = b->m_nom * CP / 1000.0;
}
