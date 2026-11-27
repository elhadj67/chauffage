/*
 * alarms.c - Gestion des alarmes.
 *
 * Une alarme est "active" tant que sa condition est présente et "mémorisée"
 * jusqu'à acquittement ET disparition de la condition.
 */
#include "alarms.h"
#include "installation.h"
#include "io_hal.h"
#include <stdio.h>
#include <string.h>

/* Nombre d'instances par catégorie (dimensionnement statique). */
static const uint16_t s_cat_max[ALC_COUNT] = {
    [ALC_CAPTEUR]           = MAX_AI,
    [ALC_SECURITE]          = MAX_SAFETY,
    [ALC_PRESSION_BASSE]    = MAX_PRESS,
    [ALC_PRESSION_HAUTE]    = MAX_PRESS,
    [ALC_GEN_DEFAUT]        = MAX_GENS,
    [ALC_GEN_SURCHAUFFE]    = MAX_GENS,
    [ALC_GEN_RETOUR_FROID]  = MAX_GENS,
    [ALC_PROD_INDISPONIBLE] = MAX_GROUPS,
    [ALC_PROD_INSUFFISANTE] = MAX_GROUPS,
    [ALC_CIRC_SURCHAUFFE]   = MAX_CIRCUITS,
    [ALC_CIRC_ECART]        = MAX_CIRCUITS,
    [ALC_POMPE_TETE]        = 2u * MAX_PUMPS,
    [ALC_POMPE_HS]          = MAX_PUMPS,
    [ALC_ECS_RETOUR_BAS]    = MAX_DHW,
    [ALC_ECS_TROP_CHAUDE]   = MAX_DHW,
    [ALC_LEGIO_ECHEC]       = MAX_DHW,
    [ALC_CHARGE_LENTE]      = MAX_DHW,
    [ALC_COMPTAGE_EXCES]    = MAX_METERS,
    [ALC_MODULE_ES]         = MAX_IO_MODULES,
    [ALC_FORCAGE]           = MAX_DO,
};

static const char *const s_cat_txt[ALC_COUNT] = {
    [ALC_CAPTEUR]           = "Defaut sonde",
    [ALC_SECURITE]          = "Securite",
    [ALC_PRESSION_BASSE]    = "Pression basse",
    [ALC_PRESSION_HAUTE]    = "Pression haute",
    [ALC_GEN_DEFAUT]        = "Defaut generateur",
    [ALC_GEN_SURCHAUFFE]    = "Surchauffe generateur",
    [ALC_GEN_RETOUR_FROID]  = "Retour froid generateur",
    [ALC_PROD_INDISPONIBLE] = "Production indisponible",
    [ALC_PROD_INSUFFISANTE] = "Production insuffisante",
    [ALC_CIRC_SURCHAUFFE]   = "Surchauffe depart",
    [ALC_CIRC_ECART]        = "Ecart regulation",
    [ALC_POMPE_TETE]        = "Defaut pompe",
    [ALC_POMPE_HS]          = "Pompes HS",
    [ALC_ECS_RETOUR_BAS]    = "Bouclage ECS < 50 C",
    [ALC_ECS_TROP_CHAUDE]   = "ECS trop chaude",
    [ALC_LEGIO_ECHEC]       = "Echec choc legionelle",
    [ALC_CHARGE_LENTE]      = "Charge ECS trop longue",
    [ALC_COMPTAGE_EXCES]    = "Consommation excessive",
    [ALC_MODULE_ES]         = "Module E/S absent",
    [ALC_FORCAGE]           = "Forcage manuel",
};

#define ALM_TOTAL ((uint16_t)(MAX_AI + MAX_SAFETY + 2u * MAX_PRESS + 3u * MAX_GENS + \
                              2u * MAX_GROUPS + 2u * MAX_CIRCUITS + 3u * MAX_PUMPS + \
                              4u * MAX_DHW + MAX_METERS + MAX_IO_MODULES + MAX_DO))

typedef struct {
    bool     active;
    bool     latched;
    uint32_t count;
} alarm_t;

static alarm_t     s_alm[ALM_TOTAL];
static uint16_t    s_base[ALC_COUNT];
static alarm_evt_t s_log[ALM_LOG_SIZE];
static uint16_t    s_log_head;
static uint16_t    s_log_n;
static ecu_time_t  s_now;

static void log_event(uint16_t id, bool on)
{
    alarm_evt_t *e = &s_log[s_log_head];
    e->day  = s_now.day_count;
    e->hour = s_now.hour;
    e->min  = s_now.min;
    e->id   = id;
    e->on   = on;
    s_log_head = (uint16_t)((s_log_head + 1u) % ALM_LOG_SIZE);
    if (s_log_n < ALM_LOG_SIZE) {
        s_log_n++;
    }
}

void alarms_init(void)
{
    uint16_t b = 0u;
    for (unsigned c = 0u; c < ALC_COUNT; c++) {
        s_base[c] = b;
        b = (uint16_t)(b + s_cat_max[c]);
    }
    memset(s_alm, 0, sizeof(s_alm));
    s_log_head = 0u;
    s_log_n = 0u;
}

void alarms_set_time(const ecu_time_t *t)
{
    s_now = *t;
}

uint16_t alarm_total(void) { return ALM_TOTAL; }

uint16_t alarm_id(alarm_cat_t cat, uint8_t inst)
{
    if (cat >= ALC_COUNT || inst >= s_cat_max[cat]) {
        return UINT16_MAX;
    }
    return (uint16_t)(s_base[cat] + inst);
}

void alarm_set(alarm_cat_t cat, uint8_t inst, bool cond)
{
    uint16_t id = alarm_id(cat, inst);
    if (id >= ALM_TOTAL) {
        return;
    }
    alarm_t *a = &s_alm[id];
    if (cond && !a->active) {
        a->latched = true;
        a->count++;
        log_event(id, true);
    } else if (!cond && a->active) {
        log_event(id, false);
    }
    a->active = cond;
}

void alarm_ack_all(void)
{
    for (unsigned i = 0u; i < ALM_TOTAL; i++) {
        if (!s_alm[i].active) {
            s_alm[i].latched = false;
        }
    }
}

bool alarm_active(alarm_cat_t cat, uint8_t inst)
{
    uint16_t id = alarm_id(cat, inst);
    return id < ALM_TOTAL && s_alm[id].active;
}

bool alarm_latched(alarm_cat_t cat, uint8_t inst)
{
    uint16_t id = alarm_id(cat, inst);
    return id < ALM_TOTAL && s_alm[id].latched;
}

uint32_t alarm_count(alarm_cat_t cat, uint8_t inst)
{
    uint16_t id = alarm_id(cat, inst);
    return (id < ALM_TOTAL) ? s_alm[id].count : 0u;
}

bool alarm_id_latched(uint16_t id)
{
    return id < ALM_TOTAL && s_alm[id].latched;
}

static alarm_cat_t id_cat(uint16_t id, uint8_t *inst)
{
    for (int c = (int)ALC_COUNT - 1; c >= 0; c--) {
        if (id >= s_base[c]) {
            *inst = (uint8_t)(id - s_base[c]);
            return (alarm_cat_t)c;
        }
    }
    *inst = 0u;
    return ALC_CAPTEUR;
}

alarm_prio_t alarm_id_prio(uint16_t id)
{
    uint8_t inst;
    switch (id_cat(id, &inst)) {
    case ALC_SECURITE:
        return (inst < g_inst.n_safety && g_inst.saf[inst].urgent) ? ALM_PRIO_URGENT
                                                                    : ALM_PRIO_MAINT;
    case ALC_CAPTEUR:
        /* sondes de départ des groupes : la cascade est en mode dégradé */
        for (unsigned g = 0u; g < g_inst.n_groups; g++) {
            if (g_inst.group[g].ai_dep == inst) {
                return ALM_PRIO_URGENT;
            }
        }
        return ALM_PRIO_MAINT;
    case ALC_PRESSION_BASSE:
    case ALC_GEN_SURCHAUFFE:
    case ALC_PROD_INDISPONIBLE:
    case ALC_PROD_INSUFFISANTE:
    case ALC_CIRC_SURCHAUFFE:
    case ALC_POMPE_HS:
    case ALC_LEGIO_ECHEC:
    case ALC_MODULE_ES:
        return ALM_PRIO_URGENT;
    default:
        /* un générateur en défaut est relevé par la cascade : maintenance */
        return ALM_PRIO_MAINT;
    }
}

bool alarm_general(void)
{
    for (uint16_t i = 0u; i < ALM_TOTAL; i++) {
        if (s_alm[i].latched && alarm_id_prio(i) == ALM_PRIO_URGENT) {
            return true;
        }
    }
    return false;
}

uint16_t alarm_word(uint8_t w, bool latched)
{
    uint16_t v = 0u;
    for (unsigned b = 0u; b < 16u; b++) {
        unsigned id = (unsigned)w * 16u + b;
        if (id < ALM_TOTAL) {
            bool on = latched ? s_alm[id].latched : s_alm[id].active;
            if (on) {
                v |= (uint16_t)(1u << b);
            }
        }
    }
    return v;
}

static const char *obj_name(alarm_cat_t cat, uint8_t inst, char *tmp, size_t len)
{
    const installation_t *in = &g_inst;
    switch (cat) {
    case ALC_CAPTEUR:          return (inst < in->n_ai) ? in->ai[inst].name : "?";
    case ALC_SECURITE:         return (inst < in->n_safety) ? in->saf[inst].name : "?";
    case ALC_PRESSION_BASSE:
    case ALC_PRESSION_HAUTE:   return (inst < in->n_press) ? in->press[inst].name : "?";
    case ALC_GEN_DEFAUT:
    case ALC_GEN_SURCHAUFFE:
    case ALC_GEN_RETOUR_FROID: return (inst < in->n_gens) ? in->gen[inst].name : "?";
    case ALC_PROD_INDISPONIBLE:
    case ALC_PROD_INSUFFISANTE: return (inst < in->n_groups) ? in->group[inst].name : "?";
    case ALC_CIRC_SURCHAUFFE:
    case ALC_CIRC_ECART:       return (inst < in->n_circ) ? in->circ[inst].name : "?";
    case ALC_POMPE_TETE:
        if (inst / 2u < in->n_pumps) {
            snprintf(tmp, len, "%s t%u", in->pump[inst / 2u].name, (inst % 2u) + 1u);
            return tmp;
        }
        return "?";
    case ALC_POMPE_HS:         return (inst < in->n_pumps) ? in->pump[inst].name : "?";
    case ALC_COMPTAGE_EXCES:   return (inst < in->n_meters) ? in->meter[inst].name : "?";
    case ALC_MODULE_ES:
        hal_io_module_name(inst, tmp, len);
        return tmp;
    case ALC_FORCAGE:          return (inst < in->n_do) ? in->dout[inst].name : "?";
    default:                   return (inst < in->n_dhw) ? in->dhw[inst].name : "?";
    }
}

void alarm_id_name(uint16_t id, char *buf, size_t len)
{
    uint8_t inst;
    char tmp[NAME_LEN + 4];
    alarm_cat_t c = id_cat(id, &inst);
    snprintf(buf, len, "%s %s", s_cat_txt[c], obj_name(c, inst, tmp, sizeof(tmp)));
}

uint16_t alarm_log_size(void) { return s_log_n; }

const alarm_evt_t *alarm_log_get(uint16_t idx)
{
    if (idx >= s_log_n) {
        return 0;
    }
    uint16_t first = (uint16_t)((s_log_head + ALM_LOG_SIZE - s_log_n) % ALM_LOG_SIZE);
    return &s_log[(first + idx) % ALM_LOG_SIZE];
}
