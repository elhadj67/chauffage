/*
 * installation.c - Construction et vérification de la description de
 * l'installation. Les voies d'E/S sont allouées dans l'ordre d'ajout.
 */
#include "installation.h"
#include <stdio.h>
#include <string.h>

installation_t g_inst;

static const char *const s_gen_type[GEN_TYPE_COUNT] = {
    "Gaz condensation", "Gaz standard", "Fioul", "Biomasse",
    "PAC", "Electrique", "Sous-station",
};
static const char *const s_gen_cmd[GEN_CMD_COUNT] = {
    "consigne 0-10V", "puissance 0-10V", "TOR", "2 allures",
};
static const char *const s_emit[EMIT_COUNT] = {
    "radiateurs", "plancher", "ventilo-convecteurs", "aerothermes",
};

const char *gen_type_name(uint8_t t)   { return (t < GEN_TYPE_COUNT) ? s_gen_type[t] : "?"; }
const char *gen_cmd_name(uint8_t c)    { return (c < GEN_CMD_COUNT) ? s_gen_cmd[c] : "?"; }
const char *emit_type_name(uint8_t e)  { return (e < EMIT_COUNT) ? s_emit[e] : "?"; }

static void name2(char *dst, const char *prefix, const char *name)
{
    snprintf(dst, NAME_LEN, "%s%s", prefix, name);
}

void inst_init(installation_t *in, const char *site)
{
    memset(in, 0, sizeof(*in));
    snprintf(in->site, sizeof(in->site), "%s", site);
    in->ai_text = NO_CH;
    in->do_alarme = NO_CH;
}

/* ======================================================================= */
/*  Voies                                                                  */
/* ======================================================================= */

uint8_t inst_add_ai(installation_t *in, const char *name, ai_type_t type, float lo, float hi)
{
    if (in->n_ai >= MAX_AI) {
        in->overflow = true;
        return NO_CH;
    }
    ai_cfg_t *a = &in->ai[in->n_ai];
    snprintf(a->name, NAME_LEN, "%s", name);
    a->type = (uint8_t)type;
    a->lo = lo;
    a->hi = hi;
    a->tau_s = 2.0f;
    return in->n_ai++;
}

uint8_t inst_add_di(installation_t *in, const char *name, bool nf)
{
    if (in->n_di >= MAX_DI) {
        in->overflow = true;
        return NO_CH;
    }
    snprintf(in->di[in->n_di].name, NAME_LEN, "%s", name);
    in->di[in->n_di].nf = nf;
    return in->n_di++;
}

uint8_t inst_add_do(installation_t *in, const char *name)
{
    if (in->n_do >= MAX_DO) {
        in->overflow = true;
        return NO_CH;
    }
    snprintf(in->dout[in->n_do].name, NAME_LEN, "%s", name);
    return in->n_do++;
}

uint8_t inst_add_ao(installation_t *in, const char *name)
{
    if (in->n_ao >= MAX_AO) {
        in->overflow = true;
        return NO_CH;
    }
    snprintf(in->aout[in->n_ao].name, NAME_LEN, "%s", name);
    return in->n_ao++;
}

static uint8_t add_temp(installation_t *in, const char *prefix, const char *name)
{
    char n[NAME_LEN];
    name2(n, prefix, name);
    return inst_add_ai(in, n, AI_PT1000, 0.0f, 0.0f);
}

uint8_t inst_add_sched(installation_t *in, const sched_week_t *w)
{
    if (in->n_sched >= MAX_SCHED) {
        in->overflow = true;
        return NO_OBJ;
    }
    in->sched[in->n_sched] = *w;
    return in->n_sched++;
}

uint8_t inst_add_pump(installation_t *in, const char *name, uint8_t heads)
{
    if (in->n_pumps >= MAX_PUMPS) {
        in->overflow = true;
        return NO_OBJ;
    }
    pump_cfg_t *p = &in->pump[in->n_pumps];
    char n[NAME_LEN];
    snprintf(p->name, NAME_LEN, "%s", name);
    for (unsigned h = 0u; h < 2u; h++) {
        if (h < heads) {
            snprintf(n, NAME_LEN, "%s t%u", name, h + 1u);
            p->do_h[h] = inst_add_do(in, n);
            snprintf(n, NAME_LEN, "Def %s t%u", name, h + 1u);
            p->di_fault[h] = inst_add_di(in, n, false);
        } else {
            p->do_h[h] = NO_CH;
            p->di_fault[h] = NO_CH;
        }
    }
    return in->n_pumps++;
}

void inst_set_outdoor(installation_t *in)
{
    in->ai_text = inst_add_ai(in, "T exterieure", AI_PT1000, 0.0f, 0.0f);
    if (in->ai_text != NO_CH) {
        in->ai[in->ai_text].tau_s = 60.0f;   /* rafales, soleil */
    }
}

void inst_set_alarm_output(installation_t *in)
{
    in->do_alarme = inst_add_do(in, "Defaut general");
}

/* ======================================================================= */
/*  Objets                                                                 */
/* ======================================================================= */

uint8_t inst_add_group(installation_t *in, const char *name)
{
    if (in->n_groups >= MAX_GROUPS) {
        in->overflow = true;
        return NO_OBJ;
    }
    group_cfg_t *g = &in->group[in->n_groups];
    snprintf(g->name, NAME_LEN, "%s", name);
    g->ai_dep = add_temp(in, "T dep ", name);
    g->ai_ret = add_temp(in, "T ret ", name);
    g->margin = 5.0f;
    g->t_max = 85.0f;
    g->stage_band = 3.0f;
    g->stage_up_s = 300u;
    g->stage_down_s = 600u;
    g->rotation_h = 168u;
    return in->n_groups++;
}

typedef struct {
    float    t_dep_max;
    float    t_ret_min;
    float    p_min;
    uint16_t min_on_s;
    uint16_t min_off_s;
    uint8_t  rank;
} gen_defaults_t;

static const gen_defaults_t s_gen_def[GEN_TYPE_COUNT] = {
    [GEN_GAZ_COND]     = { 85.0f,  0.0f, 20.0f,  300u,  180u, 1u },
    [GEN_GAZ_STD]      = { 90.0f, 50.0f, 30.0f,  300u,  180u, 1u },
    [GEN_FIOUL]        = { 90.0f, 55.0f, 50.0f,  600u,  300u, 2u },
    [GEN_BIOMASSE]     = { 90.0f, 60.0f, 30.0f, 7200u, 3600u, 0u },
    [GEN_PAC]          = { 55.0f,  0.0f, 30.0f,  600u,  600u, 0u },
    [GEN_ELEC]         = { 85.0f,  0.0f,  0.0f,   60u,   60u, 3u },
    [GEN_SOUS_STATION] = { 90.0f,  0.0f,  0.0f,   60u,   60u, 0u },
};

uint8_t inst_add_gen(installation_t *in, const char *name, gen_type_t type, gen_cmd_t cmd,
                     uint8_t group, float p_nom_kw, bool own_pump)
{
    if (in->n_gens >= MAX_GENS || type >= GEN_TYPE_COUNT || cmd >= GEN_CMD_COUNT) {
        in->overflow = true;
        return NO_OBJ;
    }
    gen_cfg_t *g = &in->gen[in->n_gens];
    const gen_defaults_t *d = &s_gen_def[type];
    char n[NAME_LEN];

    memset(g, 0, sizeof(*g));
    snprintf(g->name, NAME_LEN, "%s", name);
    g->type = (uint8_t)type;
    g->cmd = (uint8_t)cmd;
    g->group = group;
    g->p_nom_kw = p_nom_kw;
    g->p_min_pct = (cmd == GEN_CMD_2ALLURES) ? 50.0f : d->p_min;
    name2(n, (cmd == GEN_CMD_2ALLURES) ? "Allure 1 " : "Marche ", name);
    g->do_enable = inst_add_do(in, n);
    if (cmd == GEN_CMD_2ALLURES) {
        name2(n, "Allure 2 ", name);
        g->do_stage2 = inst_add_do(in, n);
    } else {
        g->do_stage2 = NO_CH;
    }
    if (cmd == GEN_CMD_CONSIGNE || cmd == GEN_CMD_PUISSANCE) {
        name2(n, (cmd == GEN_CMD_CONSIGNE) ? "Cons " : "Puiss ", name);
        g->ao_cmd = inst_add_ao(in, n);
    } else {
        g->ao_cmd = NO_CH;
    }
    g->ao_scale = 0.1f;   /* 10 V = 100 °C ou 100 % */
    name2(n, "Def ", name);
    g->di_fault = inst_add_di(in, n, false);
    g->ai_dep = add_temp(in, "T dep ", name);
    g->ai_ret = add_temp(in, "T ret ", name);
    g->pump = own_pump ? inst_add_pump(in, name, 1u) : NO_OBJ;
    g->t_dep_max = d->t_dep_max;
    g->t_ret_min = d->t_ret_min;
    g->t_ext_min = (type == GEN_PAC) ? -10.0f : -99.0f;
    g->min_on_s = d->min_on_s;
    g->min_off_s = d->min_off_s;
    g->rank = d->rank;
    g->hors_service = 0u;
    return in->n_gens++;
}

uint8_t inst_add_circuit(installation_t *in, const char *name, uint8_t group,
                         emit_type_t emitter, act_type_t act, uint8_t sched,
                         bool room_sensor, bool flow_sensor)
{
    if (in->n_circ >= MAX_CIRCUITS) {
        in->overflow = true;
        return NO_OBJ;
    }
    circuit_cfg_t *c = &in->circ[in->n_circ];
    char n[NAME_LEN];

    memset(c, 0, sizeof(*c));
    snprintf(c->name, NAME_LEN, "%s", name);
    c->group = group;
    c->emitter = (uint8_t)emitter;
    c->act = (uint8_t)act;
    c->ai_dep = add_temp(in, "T dep ", name);
    c->ai_ret = add_temp(in, "T ret ", name);
    c->ai_room = room_sensor ? add_temp(in, "T amb ", name) : NO_CH;
    if (flow_sensor) {
        name2(n, "Debit ", name);
        c->ai_flow = inst_add_ai(in, n, AI_MA_4_20, 0.0f, 50.0f);   /* m3/h */
    } else {
        c->ai_flow = NO_CH;
    }
    c->ao_valve = c->do_open = c->do_close = NO_CH;
    if (act == ACT_0_10V) {
        name2(n, "V3V ", name);
        c->ao_valve = inst_add_ao(in, n);
    } else if (act == ACT_3POINTS) {
        name2(n, "V3V ouvre ", name);
        c->do_open = inst_add_do(in, n);
        name2(n, "V3V ferme ", name);
        c->do_close = inst_add_do(in, n);
    }
    c->travel_s = 150u;
    c->pump = inst_add_pump(in, name, 2u);
    c->sched = sched;
    circuit_par_defaults(&c->par, emitter);
    return in->n_circ++;
}

uint8_t inst_add_dhw(installation_t *in, const char *name, dhw_type_t type, uint8_t group,
                     bool bouclage, bool resistance)
{
    if (in->n_dhw >= MAX_DHW) {
        in->overflow = true;
        return NO_OBJ;
    }
    dhw_cfg_t *d = &in->dhw[in->n_dhw];
    char n[NAME_LEN];

    memset(d, 0, sizeof(*d));
    snprintf(d->name, NAME_LEN, "%s", name);
    d->type = (uint8_t)type;
    d->group = group;
    d->ai_top = add_temp(in, "T haut ", name);
    d->ai_bot = add_temp(in, "T bas ", name);
    d->ai_ecs_dep = add_temp(in, "T ECS ", name);
    d->ai_ecs_ret = bouclage ? add_temp(in, "T boucl ", name) : NO_CH;
    name2(n, "Charge ", name);
    d->pump_charge = inst_add_pump(in, n, 2u);
    if (bouclage) {
        name2(n, "Boucl ", name);
        d->pump_boucl = inst_add_pump(in, n, 2u);
    } else {
        d->pump_boucl = NO_OBJ;
    }
    d->sched_boucl = NO_OBJ;
    if (type == DHW_PRIMAIRE) {
        name2(n, "Valid ", name);
        d->do_valid = inst_add_do(in, n);
        name2(n, "Choc ", name);
        d->do_choc = inst_add_do(in, n);
    } else {
        d->do_valid = NO_CH;
        d->do_choc = NO_CH;
    }
    if (resistance) {
        name2(n, "Resist ", name);
        d->do_resist = inst_add_do(in, n);
    } else {
        d->do_resist = NO_CH;
    }
    /* ballon primaire : stockage à 65 °C pour une ECS à 55 °C ;
     * ballon ECS : l'eau sanitaire elle-même, à 60 °C mini. */
    d->t_cons = (type == DHW_PRIMAIRE) ? 65.0f : 60.0f;
    d->hyst_on = 5.0f;
    /* primaire stratifié : recharge avant épuisement ; ballon ECS à échangeur
     * bas : la sonde basse pilote la charge */
    d->bas_start = (type == DHW_PRIMAIRE) ? 20.0f : 10.0f;
    d->hyst_off = 5.0f;
    d->delta_charge = 5.0f;
    d->margin = 10.0f;
    d->prio = 1u;
    d->prio_valve_max = 50.0f;
    d->t_legio = (type == DHW_PRIMAIRE) ? 75.0f : 70.0f;
    d->t_legio_ok = 60.0f;
    d->legio_dow = 1u;
    d->legio_hour = 2u;
    d->legio_hold_min = 30u;
    d->legio_timeout_min = 180u;
    d->charge_max_min = 180u;
    d->t_ret_min = 50.0f;
    d->t_dep_max = 65.0f;
    return in->n_dhw++;
}

uint8_t inst_add_safety(installation_t *in, const char *name, bool nf, saf_action_t action,
                        uint8_t target, uint16_t gen_mask, bool urgent)
{
    if (in->n_safety >= MAX_SAFETY) {
        in->overflow = true;
        return NO_OBJ;
    }
    safety_cfg_t *s = &in->saf[in->n_safety];
    snprintf(s->name, NAME_LEN, "%s", name);
    s->di = inst_add_di(in, name, nf);
    s->action = (uint8_t)action;
    s->target = target;
    s->gen_mask = gen_mask;
    s->urgent = urgent;
    return in->n_safety++;
}

uint8_t inst_add_pressure(installation_t *in, const char *name, float p_full_bar,
                          float p_min, float p_max)
{
    if (in->n_press >= MAX_PRESS) {
        in->overflow = true;
        return NO_OBJ;
    }
    press_cfg_t *p = &in->press[in->n_press];
    snprintf(p->name, NAME_LEN, "%s", name);
    p->ai = inst_add_ai(in, name, AI_MA_4_20, 0.0f, p_full_bar);
    p->p_min = p_min;
    p->p_max = p_max;
    return in->n_press++;
}

uint8_t inst_add_meter(installation_t *in, const char *name, mtr_type_t type,
                       float unit_per_imp, float kwh_per_unit, float max_per_day)
{
    if (in->n_meters >= MAX_METERS) {
        in->overflow = true;
        return NO_OBJ;
    }
    meter_cfg_t *m = &in->meter[in->n_meters];
    snprintf(m->name, NAME_LEN, "%s", name);
    m->di = inst_add_di(in, name, false);
    m->type = (uint8_t)type;
    m->unit_per_imp = unit_per_imp;
    m->kwh_per_unit = kwh_per_unit;
    m->max_per_day = max_per_day;
    return in->n_meters++;
}

/* ======================================================================= */
/*  Vérification                                                           */
/* ======================================================================= */

#define FAIL(...) do { snprintf(err, err_len, __VA_ARGS__); return false; } while (0)

static bool ch_ok(uint8_t ch, uint8_t n)  { return ch == NO_CH || ch < n; }
static bool obj_ok(uint8_t o, uint8_t n)  { return o == NO_OBJ || o < n; }

bool inst_check(const installation_t *in, char *err, size_t err_len)
{
    bool gen_in_group[MAX_GROUPS] = { false };

    if (in->overflow) {
        FAIL("capacite depassee (voir MAX_* dans ecu_types.h)");
    }
    if (in->ai_text == NO_CH) {
        FAIL("sonde exterieure non declaree");
    }
    if (in->n_groups == 0u) {
        FAIL("aucun groupe de production");
    }
    for (unsigned i = 0u; i < in->n_gens; i++) {
        const gen_cfg_t *g = &in->gen[i];
        if (g->group >= in->n_groups) {
            FAIL("generateur %s : groupe %u inexistant", g->name, g->group);
        }
        if (!ch_ok(g->do_enable, in->n_do) || g->do_enable == NO_CH ||
            !ch_ok(g->do_stage2, in->n_do) || !ch_ok(g->ao_cmd, in->n_ao) ||
            !ch_ok(g->di_fault, in->n_di) || !ch_ok(g->ai_dep, in->n_ai) ||
            !ch_ok(g->ai_ret, in->n_ai) || !obj_ok(g->pump, in->n_pumps)) {
            FAIL("generateur %s : voie d'E/S invalide", g->name);
        }
        if ((g->cmd == GEN_CMD_CONSIGNE || g->cmd == GEN_CMD_PUISSANCE) && g->ao_cmd == NO_CH) {
            FAIL("generateur %s : sortie 0-10 V manquante", g->name);
        }
        if (g->cmd == GEN_CMD_2ALLURES && g->do_stage2 == NO_CH) {
            FAIL("generateur %s : sortie allure 2 manquante", g->name);
        }
        if (g->p_nom_kw <= 0.0f) {
            FAIL("generateur %s : puissance nulle", g->name);
        }
        gen_in_group[g->group] = true;
    }
    for (unsigned i = 0u; i < in->n_groups; i++) {
        if (!gen_in_group[i]) {
            FAIL("groupe %s : aucun generateur", in->group[i].name);
        }
        if (!ch_ok(in->group[i].ai_dep, in->n_ai) || in->group[i].ai_dep == NO_CH) {
            FAIL("groupe %s : sonde de depart manquante", in->group[i].name);
        }
    }
    for (unsigned i = 0u; i < in->n_circ; i++) {
        const circuit_cfg_t *c = &in->circ[i];
        if (c->group >= in->n_groups || c->pump >= in->n_pumps ||
            !obj_ok(c->sched, in->n_sched) || c->sched == NO_OBJ) {
            FAIL("circuit %s : groupe, pompe ou programme invalide", c->name);
        }
        if ((c->act == ACT_0_10V && c->ao_valve == NO_CH) ||
            (c->act == ACT_3POINTS && (c->do_open == NO_CH || c->do_close == NO_CH))) {
            FAIL("circuit %s : commande de vanne manquante", c->name);
        }
        if (!circuit_par_valid(&c->par)) {
            FAIL("circuit %s : reglages incoherents", c->name);
        }
        if (c->par.t_dep_max > in->group[c->group].t_max) {
            FAIL("circuit %s : t_dep_max superieure au maxi du groupe", c->name);
        }
    }
    for (unsigned i = 0u; i < in->n_dhw; i++) {
        const dhw_cfg_t *d = &in->dhw[i];
        if (d->group >= in->n_groups || d->pump_charge >= in->n_pumps ||
            !obj_ok(d->pump_boucl, in->n_pumps) || !obj_ok(d->sched_boucl, in->n_sched)) {
            FAIL("ECS %s : groupe, pompe ou programme invalide", d->name);
        }
        if (d->t_cons >= d->t_legio || d->legio_dow > 7u || d->bas_start <= d->hyst_off) {
            FAIL("ECS %s : reglages incoherents", d->name);
        }
    }
    for (unsigned i = 0u; i < in->n_pumps; i++) {
        const pump_cfg_t *p = &in->pump[i];
        if (p->do_h[0] == NO_CH || !ch_ok(p->do_h[0], in->n_do) || !ch_ok(p->do_h[1], in->n_do) ||
            !ch_ok(p->di_fault[0], in->n_di) || !ch_ok(p->di_fault[1], in->n_di)) {
            FAIL("pompe %s : voie invalide", p->name);
        }
    }
    for (unsigned i = 0u; i < in->n_safety; i++) {
        const safety_cfg_t *s = &in->saf[i];
        if (s->di == NO_CH || (s->action == SAF_GROUPE && s->target >= in->n_groups)) {
            FAIL("securite %s : entree ou cible invalide", s->name);
        }
    }
    for (unsigned i = 0u; i < in->n_meters; i++) {
        if (in->meter[i].di == NO_CH || in->meter[i].unit_per_imp <= 0.0f) {
            FAIL("compteur %s : invalide", in->meter[i].name);
        }
    }
    snprintf(err, err_len, "ok");
    return true;
}
