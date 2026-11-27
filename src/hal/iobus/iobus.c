/*
 * iobus.c - Maître du bus d'E/S CAN FD.
 */
#include "iobus.h"
#include "installation.h"
#include <stdio.h>
#include <string.h>

iobus_t g_iobus;

#define IDENT_REQ_PERIOD_MS 1000u

void iobus_init(const uint8_t site_key[16])
{
    memset(&g_iobus, 0, sizeof(g_iobus));
    memcpy(g_iobus.site_key, site_key, 16);
    g_iobus.cycle_ms = 100u;
    g_iobus.offline_ms = 500u;
    g_iobus.mod_timeout_100ms = 20u;          /* repli après 2 s de silence */
}

void iobus_set_timing(uint32_t cycle_ms, uint32_t offline_ms, uint8_t mod_timeout_100ms)
{
    g_iobus.cycle_ms = cycle_ms;
    g_iobus.offline_ms = offline_ms;
    g_iobus.mod_timeout_100ms = mod_timeout_100ms;
}

/* ======================================================================= */
/*  Plan et répartition des voies                                          */
/* ======================================================================= */

static const uint8_t s_kind_type[IOB_KIND_COUNT] = {
    [IOB_KIND_AI] = IOB_MOD_UI8,
    [IOB_KIND_DI] = IOB_MOD_DI16,
    [IOB_KIND_DO] = IOB_MOD_DO8R,
    [IOB_KIND_AO] = IOB_MOD_AO8,
};

static uint8_t kind_count(iob_kind_t k)
{
    switch (k) {
    case IOB_KIND_AI: return g_inst.n_ai;
    case IOB_KIND_DI: return g_inst.n_di;
    case IOB_KIND_DO: return g_inst.n_do;
    default:          return g_inst.n_ao;
    }
}

static iob_slot_t *kind_slots(iob_kind_t k)
{
    switch (k) {
    case IOB_KIND_AI: return g_iobus.slot_ai;
    case IOB_KIND_DI: return g_iobus.slot_di;
    case IOB_KIND_DO: return g_iobus.slot_do;
    default:          return g_iobus.slot_ao;
    }
}

void iobus_plan_auto(iob_plan_t *plan)
{
    memset(plan, 0, sizeof(*plan));
    iobus_plan_extend(plan);
}

void iobus_plan_extend(iob_plan_t *plan)
{
    uint8_t addr = 1u;
    unsigned have[IOB_KIND_COUNT] = { 0u };
    for (uint8_t m = 0u; m < plan->n; m++) {
        iob_kind_t k = iob_type_kind(plan->mod[m].type);
        if (k < IOB_KIND_COUNT) {
            have[k] += iob_type_channels(plan->mod[m].type);
        }
        if (plan->mod[m].addr >= addr) {
            addr = (uint8_t)(plan->mod[m].addr + 1u);
        }
    }
    for (unsigned k = 0u; k < IOB_KIND_COUNT; k++) {
        uint8_t type = s_kind_type[k];
        uint8_t per = iob_type_channels(type);
        unsigned n = kind_count((iob_kind_t)k);
        unsigned need = (n > have[k]) ? (n - have[k] + per - 1u) / per : 0u;
        for (unsigned i = 0u; i < need && plan->n < IOB_MAX_MODULES; i++) {
            plan->mod[plan->n].addr = addr++;
            plan->mod[plan->n].type = type;
            plan->n++;
        }
    }
}

/* E/S intégrées du coffret, adresses fixes 1 à 6 : carte d'entrées
 * (co-processeur n°1 : @1, @2, @3 et @6 AO-4) et carte de puissance
 * (co-processeur n°2 : @4, @5). */
void iobus_plan_box(iob_plan_t *plan)
{
    static const uint8_t types[IOB_BOX_MODULES] = {
        IOB_MOD_UI8, IOB_MOD_UI8, IOB_MOD_DI16, IOB_MOD_DO8R, IOB_MOD_DO4R, IOB_MOD_AO4,
    };
    memset(plan, 0, sizeof(*plan));
    for (uint8_t i = 0u; i < IOB_BOX_MODULES; i++) {
        plan->mod[i].addr = (uint8_t)(i + 1u);
        plan->mod[i].type = types[i];
    }
    plan->n = IOB_BOX_MODULES;
}

/* Mode de mesure d'une voie universelle : le type de sonde déclaré. */
static uint8_t ai_mode(uint8_t ch)
{
    return (ch < g_inst.n_ai) ? g_inst.ai[ch].type : 0u;
}

bool iobus_configure(const iob_plan_t *plan, char *err, size_t err_len)
{
    uint8_t fb_do[MAX_DO], fb_ao[MAX_AO];

    g_iobus.plan = *plan;
    g_iobus.configured = false;
    for (unsigned k = 0u; k < IOB_KIND_COUNT; k++) {
        iob_slot_t *slots = kind_slots((iob_kind_t)k);
        uint8_t n = kind_count((iob_kind_t)k);
        uint8_t type = s_kind_type[k];
        unsigned ch = 0u;
        for (uint8_t m = 0u; m < plan->n && ch < n; m++) {
            if (iob_type_kind(plan->mod[m].type) != (iob_kind_t)k) {
                continue;
            }
            uint8_t per = iob_type_channels(plan->mod[m].type);
            for (uint8_t l = 0u; l < per && ch < n; l++, ch++) {
                slots[ch].mod = m;
                slots[ch].local = l;
            }
        }
        if (ch < n) {
            snprintf(err, err_len, "plan d'E/S insuffisant : %u voie(s) %s sans module",
                     n - ch, iob_type_name(type));
            return false;
        }
        for (unsigned c = n; c < ((k == IOB_KIND_AO) ? MAX_AO : MAX_AI); c++) {
            slots[c].mod = NO_OBJ;
        }
    }
    for (uint8_t i = 0u; i < plan->n; i++) {
        for (uint8_t j = (uint8_t)(i + 1u); j < plan->n; j++) {
            if (plan->mod[i].addr == plan->mod[j].addr) {
                snprintf(err, err_len, "adresse de module %u en double", plan->mod[i].addr);
                return false;
            }
        }
        if (plan->mod[i].addr == 0u || plan->mod[i].addr > IOB_MAX_MODULES ||
            plan->mod[i].type == IOB_MOD_NONE || plan->mod[i].type >= IOB_MOD_TYPES) {
            snprintf(err, err_len, "module %u : adresse ou type invalide", i);
            return false;
        }
    }

    iobus_fallback_policy(fb_do, fb_ao);
    for (uint8_t i = 0u; i < plan->n; i++) {
        iob_mod_t *m = &g_iobus.mod[i];
        memset(m, 0, sizeof(*m));
        m->addr = plan->mod[i].addr;
        m->type = plan->mod[i].type;
        m->n_ch = iob_type_channels(m->type);
        iob_kind_t kind = iob_type_kind(m->type);
        iob_derive_device_key(g_iobus.site_key, m->addr, m->dev_key);
        cmac_init(&m->dev, m->dev_key);
        for (uint8_t l = 0u; l < m->n_ch; l++) {
            uint8_t ch;
            m->fb[l] = (kind == IOB_KIND_AO) ? IOB_FB_AO_HOLD : IOB_FB_OFF;
            if (kind == IOB_KIND_AI && iobus_channel_of(i, l, IOB_KIND_AI, &ch)) {
                m->mode[l] = ai_mode(ch);
            }
            if (kind == IOB_KIND_DO && iobus_channel_of(i, l, IOB_KIND_DO, &ch)) {
                m->fb[l] = fb_do[ch];
            }
            if (kind == IOB_KIND_AO && iobus_channel_of(i, l, IOB_KIND_AO, &ch)) {
                m->fb[l] = fb_ao[ch];
            }
        }
    }
    g_iobus.configured = true;
    snprintf(err, err_len, "ok");
    return true;
}

bool iobus_channel_of(uint8_t idx, uint8_t local, iob_kind_t kind, uint8_t *ch)
{
    const iob_slot_t *slots = kind_slots(kind);
    uint8_t n = kind_count(kind);
    for (uint8_t c = 0u; c < n; c++) {
        if (slots[c].mod == idx && slots[c].local == local) {
            *ch = c;
            return true;
        }
    }
    return false;
}

const iob_mod_t *iobus_module(uint8_t idx)
{
    return &g_iobus.mod[idx % IOB_MAX_MODULES];
}

void iobus_restart(void)
{
    for (uint8_t i = 0u; i < g_iobus.plan.n; i++) {
        g_iobus.mod[i].state = IOB_MST_ABSENT;
    }
    g_iobus.started = false;
}

/* ======================================================================= */
/*  Émission                                                               */
/* ======================================================================= */

/* Durée d'une trame sur le bus (en temps-bit à 500 kbit/s) : arbitrage à
 * 500 kbit/s, phase de données à 2 Mbit/s. */
static void account(const iob_frame_t *f)
{
    g_iobus.bits_cycle += 32u + ((uint32_t)f->len * 8u + 50u) / 4u;
    g_iobus.n_frames_cycle++;
}

static void send(const iob_frame_t *f)
{
    account(f);
    g_iobus.n_tx++;
    iobus_port_send(f);
}

static void send_config(iob_mod_t *m)
{
    uint8_t p[5u + 2u * IOB_MAX_CH];
    uint8_t key[16];
    iob_frame_t f;

    m->nonce_m = iobus_port_random();
    iob_derive_session_key(m->dev_key, m->nonce_mod, m->nonce_m, key);
    cmac_init(&m->ses, key);
    m->tx_cnt = 0u;
    m->rx_cnt = 0u;
    iob_put_u32(p, m->nonce_m);
    p[4] = g_iobus.mod_timeout_100ms;
    memcpy(&p[5], m->mode, m->n_ch);
    memcpy(&p[5u + m->n_ch], m->fb, m->n_ch);
    iob_seal(&m->ses, &f, IOB_ID(IOB_FN_CONFIG, m->addr), ++m->tx_cnt, p,
             (uint8_t)(5u + 2u * m->n_ch));
    m->state = IOB_MST_CONFIG;
    m->cfg_sent_ms = g_iobus.now_ms;
    send(&f);
}

static void send_output(iob_mod_t *m)
{
    uint8_t p[2u * IOB_MAX_CH];
    uint8_t n = 0u;
    iob_frame_t f;

    if (iob_type_kind(m->type) == IOB_KIND_DO) {
        p[0] = (uint8_t)(m->do_cmd & 0xFFu);
        n = 1u;
    } else if (iob_type_kind(m->type) == IOB_KIND_AO) {
        for (uint8_t l = 0u; l < m->n_ch; l++) {
            iob_put_u16(&p[2u * l], m->ao_mv[l]);
        }
        n = (uint8_t)(2u * m->n_ch);
    }
    /* trame envoyée même sans sortie : c'est la trame de vie du module */
    iob_seal(&m->ses, &f, IOB_ID(IOB_FN_OUTPUT, m->addr), ++m->tx_cnt, p, n);
    send(&f);
}

void iobus_task(uint32_t now_ms)
{
    g_iobus.now_ms = now_ms;
    if (!g_iobus.configured) {
        return;
    }
    if (g_iobus.started && now_ms - g_iobus.last_cycle_ms < g_iobus.cycle_ms) {
        return;
    }
    bool ident_due = !g_iobus.started;
    g_iobus.started = true;
    g_iobus.last_cycle_ms = now_ms;
    g_iobus.n_frames_cycle = 0u;
    g_iobus.bits_cycle = 0u;

    bool req_due = ident_due || now_ms - g_iobus.last_req_ms >= IDENT_REQ_PERIOD_MS;
    bool any_absent = false;
    for (uint8_t i = 0u; i < g_iobus.plan.n; i++) {
        iob_mod_t *m = &g_iobus.mod[i];
        if (m->state != IOB_MST_ABSENT && now_ms - m->last_rx_ms > g_iobus.offline_ms &&
            !(m->state == IOB_MST_CONFIG && now_ms - m->cfg_sent_ms <= g_iobus.offline_ms)) {
            m->state = IOB_MST_ABSENT;         /* plus de réponse : module absent */
            m->n_offline++;
        }
        if (m->state == IOB_MST_ONLINE) {
            send_output(m);
        } else if (m->state == IOB_MST_ABSENT && req_due && !ident_due) {
            /* demande adressée au seul module absent : les modules en ligne
             * ne sont pas perturbés */
            iob_frame_t f;
            memset(&f, 0, sizeof(f));
            f.id = IOB_ID(IOB_FN_IDENT_REQ, m->addr);
            f.len = 8u;
            send(&f);
            any_absent = true;
        } else if (m->state == IOB_MST_ABSENT) {
            any_absent = true;
        }
    }
    if (any_absent && req_due) {
        g_iobus.last_req_ms = now_ms;
    }
    if (ident_due) {
        /* démarrage du maître : une seule diffusion, toutes les sessions repartent */
        iob_frame_t f;
        memset(&f, 0, sizeof(f));
        f.id = IOB_ID(IOB_FN_IDENT_REQ, IOB_ADDR_BROADCAST);
        f.len = 8u;
        g_iobus.last_req_ms = now_ms;
        send(&f);
    }
}

/* ======================================================================= */
/*  Réception                                                              */
/* ======================================================================= */

static iob_mod_t *find(uint8_t addr)
{
    for (uint8_t i = 0u; i < g_iobus.plan.n; i++) {
        if (g_iobus.mod[i].addr == addr) {
            return &g_iobus.mod[i];
        }
    }
    return 0;
}

static void parse_input(iob_mod_t *m, const uint8_t *p, uint8_t plen)
{
    switch (iob_type_kind(m->type)) {
    case IOB_KIND_AI:
        for (uint8_t l = 0u; l < m->n_ch && 5u * l + 5u <= plen; l++) {
            m->ai[l] = iob_get_f32(&p[5u * l]);
            m->ai_st[l] = p[5u * l + 4u];
        }
        break;
    case IOB_KIND_DI:
        if (plen >= 2u + 2u * m->n_ch) {
            m->di_bits = iob_get_u16(p);
            for (uint8_t l = 0u; l < m->n_ch; l++) {
                uint16_t raw = iob_get_u16(&p[2u + 2u * l]);
                if (m->cnt_init) {
                    m->cnt_ext[l] += (uint16_t)(raw - m->cnt_raw[l]);   /* modulo 2^16 */
                }
                m->cnt_raw[l] = raw;
            }
            m->cnt_init = true;
        }
        break;
    case IOB_KIND_DO:
        if (plen >= 3u) {
            m->do_state = p[0];
            m->override = iob_get_u16(&p[1]);
        }
        break;
    default:
        break;
    }
}

void iobus_rx(const iob_frame_t *f)
{
    uint8_t fn = IOB_ID_FN(f->id);
    iob_mod_t *m = find(IOB_ID_ADDR(f->id));
    uint32_t cnt;
    const uint8_t *p;
    uint8_t plen;

    if (!g_iobus.configured) {
        return;
    }
    account(f);
    if (m == 0) {
        return;
    }
    switch (fn) {
    case IOB_FN_IDENT:
        if (!iob_open(&m->dev, f, &cnt, &p, &plen) || plen < 12u) {
            m->n_rej_mac++;                     /* faux module ou clé erronée */
            return;
        }
        m->type_error = (p[0] != m->type);
        if (m->type_error) {
            m->state = IOB_MST_ABSENT;
            return;
        }
        if (m->state == IOB_MST_CONFIG && iob_get_u32(&p[4]) == m->nonce_mod) {
            return;                             /* IDENT en double : CONFIG déjà envoyé */
        }
        m->fw_major = p[2];
        m->fw_minor = p[3];
        m->nonce_mod = iob_get_u32(&p[4]);
        m->serial = iob_get_u32(&p[8]);
        m->cnt_init = false;                    /* compteurs du module remis à zéro */
        m->last_rx_ms = g_iobus.now_ms;
        send_config(m);
        break;
    case IOB_FN_CONFIG_ACK:
    case IOB_FN_INPUT:
        if (m->state == IOB_MST_ABSENT) {
            return;
        }
        if (!iob_open(&m->ses, f, &cnt, &p, &plen)) {
            m->n_rej_mac++;
            return;
        }
        if (cnt <= m->rx_cnt) {
            m->n_rej_replay++;
            return;
        }
        m->rx_cnt = cnt;
        m->last_rx_ms = g_iobus.now_ms;
        m->n_rx++;
        if (fn == IOB_FN_CONFIG_ACK) {
            if (m->state == IOB_MST_CONFIG) {
                m->state = IOB_MST_ONLINE;
                m->n_online++;
                send_output(m);                 /* premières entrées sans attendre le cycle */
            }
        } else if (m->state == IOB_MST_ONLINE) {
            parse_input(m, p, plen);
        }
        break;
    default:
        break;
    }
}

float iobus_load_pct(uint32_t cycle_ms)
{
    /* bits_cycle est exprimé en temps-bit à 500 kbit/s */
    if (cycle_ms == 0u) {
        return 0.0f;
    }
    return 100.0f * (float)g_iobus.bits_cycle / (500.0f * (float)cycle_ms);
}
