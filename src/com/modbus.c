/*
 * modbus.c - Esclave Modbus RTU, table organisée par blocs d'objets.
 *
 * Températures en 0,1 °C (int16), 0x8000 = valeur invalide (sonde HS).
 * Table complète : doc/ARCHITECTURE.md §6.
 *
 *   Input registers (FC04)           Holding registers (FC03/06/16)
 *   0..63     voies AI               0     seuil de non-chauffage
 *   100..     global                 99    acquittement
 *   120..173  mots d'alarmes         200+10g  groupe g
 *   200+10g   groupe g               300+20i  générateur i
 *   300+20i   générateur i           500+50i  circuit i
 *   500+50i   circuit i (+10 modèle) 1200+20i ECS i
 *   1200+20i  ECS i
 *   1300+10i  compteur i
 */
#include "modbus.h"
#include "ecu.h"
#include "installation.h"
#include "params.h"
#include "sensors.h"
#include "alarms.h"
#include <string.h>

#define MB_EX_ILLEGAL_FUNCTION 0x01u
#define MB_EX_ILLEGAL_ADDRESS  0x02u
#define MB_EX_ILLEGAL_VALUE    0x03u

#define MB_INVALID 0x8000u

#define BASE_GROUP  200u
#define SPAN_GROUP  10u
#define BASE_GEN    300u
#define SPAN_GEN    20u
#define BASE_CIRC   500u
#define SPAN_CIRC   50u
#define OFS_IDENT   10u
#define BASE_DHW    1200u
#define SPAN_DHW    20u
#define BASE_METER  1300u
#define SPAN_METER  10u
#define IR_ALM_LATCHED 120u
#define IR_ALM_ACTIVE  150u
#define ALM_WORDS      24u
#define HR_ACK         99u

/* ------------------------------------------------------------------------ */

uint16_t modbus_crc16(const uint8_t *buf, uint16_t len)
{
    uint16_t crc = 0xFFFFu;
    for (uint16_t i = 0u; i < len; i++) {
        crc ^= buf[i];
        for (int b = 0; b < 8; b++) {
            crc = (crc & 1u) ? (uint16_t)((crc >> 1) ^ 0xA001u) : (uint16_t)(crc >> 1);
        }
    }
    return crc;
}

static uint16_t s16(float v, float scale)
{
    float x = v * scale;
    x = (x > 32767.0f) ? 32767.0f : ((x < -32767.0f) ? -32767.0f : x);
    int16_t i = (int16_t)(x < 0.0f ? x - 0.5f : x + 0.5f);
    return (uint16_t)i;
}

static uint16_t temp(uint8_t ch)
{
    return sensor_ok(ch) ? s16(sensor_val(ch), 10.0f) : MB_INVALID;
}

static uint16_t hi32(uint32_t v) { return (uint16_t)(v >> 16); }
static uint16_t lo32(uint32_t v) { return (uint16_t)(v & 0xFFFFu); }

/* Décompose une adresse en (objet, décalage) dans un bloc ; false si hors bloc. */
static bool in_block(uint16_t a, uint16_t base, uint16_t span, uint8_t count,
                     uint8_t *obj, uint16_t *ofs)
{
    if (a < base || a >= base + (uint16_t)(span * count)) {
        return false;
    }
    *obj = (uint8_t)((a - base) / span);
    *ofs = (uint16_t)((a - base) % span);
    return true;
}

/* ------------------------------------------------------------------------ */
/*  Input registers (lecture seule)                                         */
/* ------------------------------------------------------------------------ */

static bool ir_group(uint8_t i, uint16_t k, uint16_t *v)
{
    const group_t *g = ecu_group(i);
    switch (k) {
    case 0: *v = s16(g->t_set, 10.0f); return true;
    case 1: *v = g->t_coll_ok ? s16(g->t_coll, 10.0f) : MB_INVALID; return true;
    case 2: *v = s16(g->demand_pct, 10.0f); return true;
    case 3: *v = g->n_on; return true;
    case 4: *v = s16(g->p_on_kw, 1.0f); return true;
    case 5: *v = s16(g->p_avail_kw, 1.0f); return true;
    case 6: *v = s16(g->valve_max, 10.0f); return true;
    case 7: *v = (uint16_t)((g->indisponible ? 1u : 0u) | (g->insuffisant ? 2u : 0u)); return true;
    default: return false;
    }
}

static bool ir_gen(uint8_t i, uint16_t k, uint16_t *v)
{
    const gen_t *g = ecu_gen(i);
    const gen_cfg_t *c = &g_inst.gen[i];
    switch (k) {
    case 0:
        *v = (uint16_t)((g->on ? 1u : 0u) | (g->burner ? 2u : 0u) | (g->stage2 ? 4u : 0u) |
                        (g->available ? 8u : 0u) | (g->fault ? 16u : 0u) |
                        (g->overtemp ? 32u : 0u) | (g->inhibited ? 64u : 0u) |
                        (g->ret_cold ? 128u : 0u) | (c->hors_service ? 256u : 0u));
        return true;
    case 1:  *v = c->type; return true;
    case 2:  *v = c->cmd; return true;
    case 3:  *v = c->rank; return true;
    case 4:  *v = s16(c->p_nom_kw, 1.0f); return true;
    case 5:  *v = s16(g->load_pct, 10.0f); return true;
    case 6:  *v = temp(c->ai_dep); return true;
    case 7:  *v = temp(c->ai_ret); return true;
    case 8:  *v = hi32(g->starts); return true;
    case 9:  *v = lo32(g->starts); return true;
    case 10: *v = hi32(g->run_s / 3600u); return true;
    case 11: *v = lo32(g->run_s / 3600u); return true;
    default: return false;
    }
}

static bool ir_ident(const circuit_t *c, uint16_t k, uint16_t *v)
{
    const bld_model_t *m = &c->id.model;
    if (k >= 11u && k < 11u + HC_NB_PTS) {
        *v = s16(m->curve_y[k - 11u], 10.0f);
        return true;
    }
    switch (k) {
    case 0:  *v = m->valid ? 1u : 0u; return true;
    case 1:  *v = m->n; return true;
    case 2:  *v = s16(m->n_exp, 100.0f); return true;
    case 3:  *v = (uint16_t)(m->mode | (m->n_identifie ? 0x100u : 0u)); return true;
    case 4:  *v = s16(m->ua, 1000.0f); return true;
    case 5:  *v = s16(m->tau_h, 10.0f); return true;
    case 6:  *v = s16(m->g, 100.0f); return true;
    case 7:  *v = s16(m->ti_moy, 10.0f); return true;
    case 8:  *v = s16(m->te_equilibre, 10.0f); return true;
    case 9:  *v = s16(m->r2, 1000.0f); return true;
    case 10: *v = s16(m->r2_em, 1000.0f); return true;
    case 16: *v = (uint16_t)(c->id.at.state | (c->id.at.raison << 8)); return true;
    case 17: *v = (uint16_t)c->id.n_fits; return true;
    case 18: *v = (uint16_t)c->id.n_applied; return true;
    case 19: *v = s16(m->k_em, 1000.0f); return true;
    case 20: *v = s16(m->c, 1.0f); return true;
    case 21: *v = s16(m->p_base, 10.0f); return true;
    case 22: *v = s16(m->flow_ratio, 100.0f); return true;
    case 23: *v = s16(g_inst.circ[c->idx].par.pi_kp, 100.0f); return true;
    default: return false;
    }
}

static bool ir_circ(uint8_t i, uint16_t k, uint16_t *v)
{
    const circuit_t *c = ecu_circuit(i);
    const circuit_cfg_t *cfg = &g_inst.circ[i];
    const pump_pair_t *p = c->pumps;
    if (k >= OFS_IDENT) {
        return ir_ident(c, (uint16_t)(k - OFS_IDENT), v);
    }
    switch (k) {
    case 0: *v = (uint16_t)c->mode; return true;
    case 1: *v = s16(c->t_set, 10.0f); return true;
    case 2: *v = s16(c->valve, 10.0f); return true;
    case 3: *v = (uint16_t)((p->out[0] ? 1u : 0u) | (p->out[1] ? 2u : 0u) |
                            (p->fault[0] ? 4u : 0u) | (p->fault[1] ? 8u : 0u) |
                            (c->relance ? 16u : 0u) | (c->room_ok ? 32u : 0u) |
                            (ident_flow_ok(&c->id) ? 64u : 0u));
            return true;
    case 4: *v = s16(c->relance_min, 1.0f); return true;
    case 5: *v = c->room_ok ? s16(c->id.room, 10.0f) : MB_INVALID; return true;
    case 6: *v = ident_flow_ok(&c->id) ? s16(c->id.flow_m3h, 100.0f) : MB_INVALID; return true;
    case 7: *v = cfg->emitter; return true;
    case 8: *v = cfg->act; return true;
    case 9: *v = cfg->group; return true;
    default: return false;
    }
}

static bool ir_dhw(uint8_t i, uint16_t k, uint16_t *v)
{
    const dhw_t *d = ecu_dhw(i);
    const dhw_cfg_t *c = &g_inst.dhw[i];
    switch (k) {
    case 0:  *v = d->charging ? 1u : 0u; return true;
    case 1:  *v = s16(d->t_cons, 10.0f); return true;
    case 2:  *v = (uint16_t)d->legio; return true;
    case 3:  *v = d->prio_active ? 1u : 0u; return true;
    case 4:  *v = temp(c->ai_top); return true;
    case 5:  *v = temp(c->ai_bot); return true;
    case 6:  *v = temp(c->ai_ecs_dep); return true;
    case 7:  *v = temp(c->ai_ecs_ret); return true;
    case 8:  *v = d->resist_on ? 1u : 0u; return true;
    case 9:  *v = (uint16_t)d->legio_ok_count; return true;
    case 10: *v = c->type; return true;
    case 11: *v = c->group; return true;
    default: return false;
    }
}

static bool ir_meter(uint8_t i, uint16_t k, uint16_t *v)
{
    const meter_t *m = &ecu_metering()->m[i];
    uint32_t tot = (uint32_t)(m->total * 10.0);
    uint32_t kwh = (uint32_t)metering_kwh(ecu_metering(), i);
    switch (k) {
    case 0: *v = g_inst.meter[i].type; return true;
    case 1: *v = hi32(tot); return true;
    case 2: *v = lo32(tot); return true;
    case 3: *v = (uint16_t)(m->day * 10.0 > 65535.0 ? 65535u : (uint16_t)(m->day * 10.0)); return true;
    case 4: *v = (uint16_t)(m->yday * 10.0 > 65535.0 ? 65535u : (uint16_t)(m->yday * 10.0)); return true;
    case 5: *v = hi32(kwh); return true;
    case 6: *v = lo32(kwh); return true;
    default: return false;
    }
}

static bool ir_read(uint16_t a, uint16_t *v)
{
    uint8_t o;
    uint16_t k;

    if (a < g_inst.n_ai) {
        const ai_cfg_t *c = &g_inst.ai[a];
        bool temp_type = c->type == AI_PT1000 || c->type == AI_PT100 || c->type == AI_NTC10K;
        *v = sensor_ok((uint8_t)a) ? s16(sensor_val((uint8_t)a), temp_type ? 10.0f : 100.0f)
                                   : MB_INVALID;
        return true;
    }
    switch (a) {
    case 100: *v = g_inst.n_groups; return true;
    case 101: *v = g_inst.n_gens; return true;
    case 102: *v = g_inst.n_circ; return true;
    case 103: *v = g_inst.n_dhw; return true;
    case 104: *v = g_inst.n_meters; return true;
    case 105: *v = s16(ecu_t_ext(), 10.0f); return true;
    case 106: *v = s16(ecu_t_ext_moy(), 10.0f); return true;
    case 107: *v = ecu_ete() ? 1u : 0u; return true;
    case 108: *v = s16(ecu_metering()->dju_total, 10.0f); return true;
    case 109: *v = s16(ecu_metering()->dju_hier, 10.0f); return true;
    case 110: *v = alarm_general() ? 1u : 0u; return true;
    default: break;
    }
    if (a >= IR_ALM_LATCHED && a < IR_ALM_LATCHED + ALM_WORDS) {
        *v = alarm_word((uint8_t)(a - IR_ALM_LATCHED), true);
        return true;
    }
    if (a >= IR_ALM_ACTIVE && a < IR_ALM_ACTIVE + ALM_WORDS) {
        *v = alarm_word((uint8_t)(a - IR_ALM_ACTIVE), false);
        return true;
    }
    if (in_block(a, BASE_GROUP, SPAN_GROUP, g_inst.n_groups, &o, &k)) { return ir_group(o, k, v); }
    if (in_block(a, BASE_GEN, SPAN_GEN, g_inst.n_gens, &o, &k))       { return ir_gen(o, k, v); }
    if (in_block(a, BASE_CIRC, SPAN_CIRC, g_inst.n_circ, &o, &k))     { return ir_circ(o, k, v); }
    if (in_block(a, BASE_DHW, SPAN_DHW, g_inst.n_dhw, &o, &k))        { return ir_dhw(o, k, v); }
    if (in_block(a, BASE_METER, SPAN_METER, g_inst.n_meters, &o, &k)) { return ir_meter(o, k, v); }
    return false;
}

/* ------------------------------------------------------------------------ */
/*  Holding registers (paramètres)                                          */
/* ------------------------------------------------------------------------ */

typedef enum {
    HR_NONE = 0,
    HR_FLOAT,          /* paramètre flottant                              */
    HR_U16,            /* entier 16 bits                                  */
    HR_U8,             /* entier 8 bits                                   */
    HR_CMD             /* commande (écriture seule, relue à 0)            */
} hr_kind_t;

typedef struct {
    hr_kind_t kind;
    float    *f;
    uint16_t *u;
    uint8_t  *b;
    float     scale;
    float     min;
    float     max;
    uint8_t   obj;     /* objet concerné (commandes) */
    uint8_t   cmd;     /* 1 ack, 2 ambiance, 3 débit, 4 auto-réglage */
} hr_def_t;

static void def_f(hr_def_t *d, float *p, float scale, float min, float max)
{
    d->kind = HR_FLOAT; d->f = p; d->scale = scale; d->min = min; d->max = max;
}

static void def_u(hr_def_t *d, uint16_t *p, float min, float max)
{
    d->kind = HR_U16; d->u = p; d->scale = 1.0f; d->min = min; d->max = max;
}

static void def_cmd(hr_def_t *d, uint8_t cmd, uint8_t obj, float scale, float min, float max)
{
    d->kind = HR_CMD; d->cmd = cmd; d->obj = obj; d->scale = scale; d->min = min; d->max = max;
}

static bool hr_def(uint16_t a, hr_def_t *d)
{
    uint8_t o;
    uint16_t k;

    memset(d, 0, sizeof(*d));
    if (a == 0u) {
        def_f(d, &g_par.t_non_chauffage, 10.0f, 10.0f, 22.0f);
        return true;
    }
    if (a == HR_ACK) {
        def_cmd(d, 1u, 0u, 1.0f, 0.0f, 1.0f);
        return true;
    }
    if (in_block(a, BASE_GROUP, SPAN_GROUP, g_inst.n_groups, &o, &k)) {
        group_cfg_t *g = &g_inst.group[o];
        switch (k) {
        case 0: def_f(d, &g->margin, 10.0f, 0.0f, 20.0f); return true;
        case 1: def_f(d, &g->t_max, 10.0f, 40.0f, 95.0f); return true;
        case 2: def_f(d, &g->stage_band, 10.0f, 1.0f, 10.0f); return true;
        case 3: def_u(d, &g->stage_up_s, 60.0f, 3600.0f); return true;
        case 4: def_u(d, &g->stage_down_s, 60.0f, 3600.0f); return true;
        case 5: def_u(d, &g->rotation_h, 0.0f, 2000.0f); return true;
        default: return false;
        }
    }
    if (in_block(a, BASE_GEN, SPAN_GEN, g_inst.n_gens, &o, &k)) {
        gen_cfg_t *g = &g_inst.gen[o];
        switch (k) {
        case 0: def_u(d, &g->hors_service, 0.0f, 1.0f); return true;
        case 1: d->kind = HR_U8; d->b = &g->rank; d->scale = 1.0f; d->max = 9.0f; return true;
        case 2: def_f(d, &g->t_dep_max, 10.0f, 30.0f, 95.0f); return true;
        case 3: def_f(d, &g->t_ret_min, 10.0f, 0.0f, 70.0f); return true;
        case 4: def_f(d, &g->p_min_pct, 10.0f, 0.0f, 100.0f); return true;
        case 5: def_f(d, &g->t_ext_min, 10.0f, -30.0f, 20.0f); return true;
        case 6: def_u(d, &g->min_on_s, 0.0f, 14400.0f); return true;
        case 7: def_u(d, &g->min_off_s, 0.0f, 14400.0f); return true;
        default: return false;
        }
    }
    if (in_block(a, BASE_CIRC, SPAN_CIRC, g_inst.n_circ, &o, &k)) {
        circuit_par_t *p = &g_inst.circ[o].par;
        if (k >= 3u && k < 3u + HC_NB_PTS) {
            def_f(d, &p->curve.x[k - 3u], 10.0f, -30.0f, 30.0f);
            return true;
        }
        if (k >= 8u && k < 8u + HC_NB_PTS) {
            def_f(d, &p->curve.y[k - 8u], 10.0f, 15.0f, 90.0f);
            return true;
        }
        switch (k) {
        case 0:  def_f(d, &p->t_amb_confort, 10.0f, 10.0f, 26.0f); return true;
        case 1:  def_f(d, &p->t_amb_reduit, 10.0f, 5.0f, 24.0f); return true;
        case 2:  def_u(d, &p->forced_mode, 0.0f, (float)MODE_FORCE_CONFORT); return true;
        case 13: def_u(d, &p->ident_auto, 0.0f, 1.0f); return true;
        case 14: def_f(d, &p->k_amb, 10.0f, 0.0f, 10.0f); return true;
        case 15: def_f(d, &p->pi_kp, 100.0f, 0.3f, 30.0f); return true;
        case 16: def_f(d, &p->pi_ti, 1.0f, 20.0f, 1800.0f); return true;
        case 17: def_cmd(d, 2u, o, 10.0f, 0.0f, 40.0f); return true;     /* ambiance */
        case 18: def_cmd(d, 3u, o, 100.0f, 0.0f, 200.0f); return true;   /* débit    */
        case 19: def_cmd(d, 4u, o, 1.0f, 0.0f, 1.0f); return true;       /* relais   */
        case 20: def_f(d, &p->n_emetteur_nom, 100.0f, 1.0f, 1.5f); return true;
        default: return false;
        }
    }
    if (in_block(a, BASE_DHW, SPAN_DHW, g_inst.n_dhw, &o, &k)) {
        dhw_cfg_t *c = &g_inst.dhw[o];
        switch (k) {
        case 0: def_f(d, &c->t_cons, 10.0f, 45.0f, 80.0f); return true;
        case 1: def_u(d, &c->prio, 0.0f, 1.0f); return true;
        case 2: def_u(d, &c->legio_dow, 0.0f, 7.0f); return true;
        case 3: def_u(d, &c->legio_hour, 0.0f, 23.0f); return true;
        case 4: def_f(d, &c->t_legio, 10.0f, 60.0f, 85.0f); return true;
        default: return false;
        }
    }
    return false;
}

static bool hr_read(uint16_t a, uint16_t *v)
{
    hr_def_t d;
    if (!hr_def(a, &d)) {
        return false;
    }
    switch (d.kind) {
    case HR_FLOAT: *v = s16(*d.f, d.scale); return true;
    case HR_U16:   *v = *d.u; return true;
    case HR_U8:    *v = *d.b; return true;
    default:
        if (d.cmd == 2u) {
            const circuit_t *c = ecu_circuit(d.obj);
            *v = c->room_ok ? s16(c->id.room, 10.0f) : MB_INVALID;
        } else if (d.cmd == 3u) {
            const circuit_t *c = ecu_circuit(d.obj);
            *v = ident_flow_ok(&c->id) ? s16(c->id.flow_m3h, 100.0f) : MB_INVALID;
        } else {
            *v = 0u;
        }
        return true;
    }
}

/* Écrit un registre ; MB_EX_* en cas d'erreur, 0 si OK. Toute écriture
 * qui rend la configuration incohérente est annulée (exception 03). */
static uint8_t hr_write(uint16_t a, uint16_t raw)
{
    hr_def_t d;
    char err[8];

    if (!hr_def(a, &d)) {
        return MB_EX_ILLEGAL_ADDRESS;
    }
    bool is_signed = (d.kind == HR_FLOAT) && d.cmd != 3u;
    float val = is_signed ? (float)(int16_t)raw / d.scale : (float)raw / d.scale;
    if (d.kind == HR_CMD && d.cmd == 2u) {
        val = (float)(int16_t)raw / d.scale;
    }
    if (val < d.min || val > d.max) {
        return MB_EX_ILLEGAL_VALUE;
    }
    switch (d.kind) {
    case HR_CMD:
        if (d.cmd == 1u && raw == 1u) {
            ecu_request_ack();
        } else if (d.cmd == 2u) {
            ecu_set_room_temp(d.obj, val);
        } else if (d.cmd == 3u) {
            ecu_set_flow(d.obj, val);
        } else if (d.cmd == 4u && raw == 1u) {
            ecu_request_autotune(d.obj);
        }
        return 0u;
    case HR_FLOAT: {
        float old = *d.f;
        *d.f = val;
        if (!inst_check(&g_inst, err, sizeof(err))) {
            *d.f = old;
            return MB_EX_ILLEGAL_VALUE;
        }
        return 0u;
    }
    case HR_U16: {
        uint16_t old = *d.u;
        *d.u = raw;
        if (!inst_check(&g_inst, err, sizeof(err))) {
            *d.u = old;
            return MB_EX_ILLEGAL_VALUE;
        }
        return 0u;
    }
    case HR_U8:
        *d.b = (uint8_t)raw;
        return 0u;
    default:
        return MB_EX_ILLEGAL_ADDRESS;
    }
}

/* ------------------------------------------------------------------------ */

static uint16_t finish(uint8_t *resp, uint16_t n)
{
    uint16_t crc = modbus_crc16(resp, n);
    resp[n] = (uint8_t)(crc & 0xFFu);
    resp[n + 1u] = (uint8_t)(crc >> 8);
    return (uint16_t)(n + 2u);
}

static uint16_t exception(uint8_t *resp, uint8_t addr, uint8_t fc, uint8_t code)
{
    resp[0] = addr;
    resp[1] = (uint8_t)(fc | 0x80u);
    resp[2] = code;
    return finish(resp, 3u);
}

uint16_t modbus_rtu_process(uint8_t slave_addr, const uint8_t *req, uint16_t len,
                            uint8_t *resp)
{
    if (len < 4u || len > MB_MAX_FRAME) {
        return 0u;
    }
    uint16_t crc = (uint16_t)(req[len - 2u] | ((uint16_t)req[len - 1u] << 8));
    if (crc != modbus_crc16(req, (uint16_t)(len - 2u))) {
        return 0u;
    }
    uint8_t addr = req[0];
    bool broadcast = (addr == 0u);
    if (addr != slave_addr && !broadcast) {
        return 0u;
    }
    uint8_t fc = req[1];
    uint16_t n = 0u;

    if (len < 8u) {
        return broadcast ? 0u : exception(resp, addr, fc, MB_EX_ILLEGAL_VALUE);
    }
    uint16_t start = (uint16_t)((req[2] << 8) | req[3]);
    uint16_t qty = (uint16_t)((req[4] << 8) | req[5]);

    switch (fc) {
    case 0x03:
    case 0x04: {
        if (broadcast) {
            return 0u;
        }
        if (qty == 0u || qty > 125u) {
            return exception(resp, addr, fc, MB_EX_ILLEGAL_VALUE);
        }
        resp[0] = addr;
        resp[1] = fc;
        resp[2] = (uint8_t)(qty * 2u);
        for (uint16_t i = 0u; i < qty; i++) {
            uint16_t v;
            bool ok = (fc == 0x03) ? hr_read((uint16_t)(start + i), &v)
                                   : ir_read((uint16_t)(start + i), &v);
            if (!ok) {
                return exception(resp, addr, fc, MB_EX_ILLEGAL_ADDRESS);
            }
            resp[3u + 2u * i] = (uint8_t)(v >> 8);
            resp[4u + 2u * i] = (uint8_t)(v & 0xFFu);
        }
        n = (uint16_t)(3u + qty * 2u);
        break;
    }
    case 0x06: {
        uint8_t ex = hr_write(start, qty);   /* qty = valeur pour FC06 */
        if (broadcast) {
            return 0u;
        }
        if (ex != 0u) {
            return exception(resp, addr, fc, ex);
        }
        memcpy(resp, req, 6u);
        n = 6u;
        break;
    }
    case 0x10: {
        if (len < 9u || qty == 0u || qty > 123u || req[6] != qty * 2u ||
            len != (uint16_t)(9u + req[6])) {
            return broadcast ? 0u : exception(resp, addr, fc, MB_EX_ILLEGAL_VALUE);
        }
        for (uint16_t i = 0u; i < qty; i++) {
            uint16_t v = (uint16_t)((req[7u + 2u * i] << 8) | req[8u + 2u * i]);
            uint8_t ex = hr_write((uint16_t)(start + i), v);
            if (ex != 0u) {
                return broadcast ? 0u : exception(resp, addr, fc, ex);
            }
        }
        if (broadcast) {
            return 0u;
        }
        memcpy(resp, req, 6u);
        n = 6u;
        break;
    }
    default:
        return broadcast ? 0u : exception(resp, addr, fc, MB_EX_ILLEGAL_FUNCTION);
    }
    return finish(resp, n);
}
