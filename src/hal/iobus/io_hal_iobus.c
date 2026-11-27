/*
 * io_hal_iobus.c - Implémentation de io_hal.h sur le bus d'E/S CAN FD.
 *
 * Les lectures et écritures de l'applicatif portent sur les caches du maître
 * (iobus.c), échangés avec les modules à chaque cycle. L'heure et le chien de
 * garde (hal_get_time, hal_watchdog_kick) restent fournis par la plateforme.
 *
 * Clé maîtresse du site : sur la cible, elle est conservée dans la partition
 * sécurisée (TF-M / RSIP) et injectée à la mise en service ; iobus_site_key()
 * est alors fournie par la plateforme (ici : clé de démonstration, faible).
 */
#include "io_hal.h"
#include "iobus.h"
#include "installation.h"
#include <stdio.h>
#include <string.h>

/* Clé de démonstration : à remplacer par la clé du site (TF-M). */
static const uint8_t s_demo_key[16] = {
    0x45, 0x43, 0x55, 0x2D, 0x43, 0x48, 0x41, 0x55, 0x46, 0x46, 0x45, 0x52, 0x49, 0x45, 0x2D, 0x31,
};

static iob_plan_t s_plan;
static bool       s_plan_set;
static iob_plan_t s_base;
static bool       s_base_set;
static char       s_err[96];

/* Plan imposé par la configuration du site (sinon plan automatique). */
void iobus_set_plan(const iob_plan_t *plan)
{
    s_plan = *plan;
    s_plan_set = true;
}

/* E/S intégrées du produit, complétées par des modules d'extension. */
void iobus_set_base(const iob_plan_t *base)
{
    s_base = *base;
    s_base_set = true;
}

const char *iobus_config_error(void) { return s_err; }

/* Point d'accroche de la plateforme (pilote CAN FD, modules simulés). */
__attribute__((weak)) void iobus_port_configure(void) { }

void hal_init(void)
{
    iobus_init(s_demo_key);
    s_plan_set = false;
    s_base_set = false;
    s_err[0] = '\0';
}

void hal_configure(void)
{
    if (!s_plan_set && s_base_set) {
        s_plan = s_base;
        iobus_plan_extend(&s_plan);
    } else if (!s_plan_set) {
        iobus_plan_auto(&s_plan);
    }
    if (iobus_configure(&s_plan, s_err, sizeof(s_err))) {
        iobus_port_configure();
    }
}

static const iob_mod_t *slot_module(const iob_slot_t *s)
{
    if (s->mod == NO_OBJ || s->mod >= g_iobus.plan.n) {
        return 0;
    }
    return &g_iobus.mod[s->mod];
}

/* Valeur vue comme un défaut par sensors.c, selon le type de la voie. */
static float fault_value(uint8_t ch)
{
    switch ((ai_type_t)g_inst.ai[ch].type) {
    case AI_PT1000:  return 1.0e6f;
    case AI_PT100:   return 1.0e5f;
    case AI_NTC10K:  return 1.0e7f;
    case AI_MA_4_20: return 0.0f;
    default:         return -1.0f;
    }
}

float hal_ai_read(uint8_t ch)
{
    if (ch >= g_inst.n_ai) {
        return 0.0f;
    }
    const iob_slot_t *s = &g_iobus.slot_ai[ch];
    const iob_mod_t *m = slot_module(s);
    if (m == 0 || m->state != IOB_MST_ONLINE || m->ai_st[s->local] != IOB_ST_OK) {
        return fault_value(ch);
    }
    return m->ai[s->local];
}

bool hal_di_read(uint8_t ch)
{
    if (ch >= g_inst.n_di) {
        return false;
    }
    const iob_slot_t *s = &g_iobus.slot_di[ch];
    const iob_mod_t *m = slot_module(s);
    return m != 0 && m->state == IOB_MST_ONLINE && ((m->di_bits >> s->local) & 1u) != 0u;
}

uint32_t hal_pulse_count(uint8_t ch)
{
    if (ch >= g_inst.n_di) {
        return 0u;
    }
    const iob_slot_t *s = &g_iobus.slot_di[ch];
    const iob_mod_t *m = slot_module(s);
    return (m != 0) ? m->cnt_ext[s->local] : 0u;
}

void hal_do_write(uint8_t ch, bool on)
{
    if (ch >= g_inst.n_do) {
        return;
    }
    const iob_slot_t *s = &g_iobus.slot_do[ch];
    if (s->mod == NO_OBJ || s->mod >= g_iobus.plan.n) {
        return;
    }
    iob_mod_t *m = &g_iobus.mod[s->mod];
    if (on) {
        m->do_cmd |= (uint16_t)(1u << s->local);
    } else {
        m->do_cmd &= (uint16_t)~(1u << s->local);
    }
}

void hal_ao_write(uint8_t ch, float volts)
{
    if (ch >= g_inst.n_ao) {
        return;
    }
    const iob_slot_t *s = &g_iobus.slot_ao[ch];
    if (s->mod == NO_OBJ || s->mod >= g_iobus.plan.n) {
        return;
    }
    float v = (volts < 0.0f) ? 0.0f : ((volts > 10.0f) ? 10.0f : volts);
    g_iobus.mod[s->mod].ao_mv[s->local] = (uint16_t)(v * 1000.0f + 0.5f);
}

int8_t hal_do_override(uint8_t ch)
{
    if (ch >= g_inst.n_do) {
        return -1;
    }
    const iob_slot_t *s = &g_iobus.slot_do[ch];
    const iob_mod_t *m = slot_module(s);
    if (m == 0 || m->state != IOB_MST_ONLINE) {
        return -1;
    }
    uint8_t o = (uint8_t)((m->override >> (2u * s->local)) & 3u);
    return (o == IOB_OVR_ON) ? 1 : ((o == IOB_OVR_OFF) ? 0 : -1);
}

uint8_t hal_io_module_count(void)
{
    return g_iobus.configured ? g_iobus.plan.n : 0u;
}

bool hal_io_module_ok(uint8_t idx)
{
    return idx < g_iobus.plan.n && g_iobus.mod[idx].state == IOB_MST_ONLINE;
}

void hal_io_module_name(uint8_t idx, char *buf, size_t len)
{
    if (idx < g_iobus.plan.n) {
        snprintf(buf, len, "%s @%u", iob_type_name(g_iobus.mod[idx].type), g_iobus.mod[idx].addr);
    } else {
        snprintf(buf, len, "?");
    }
}
