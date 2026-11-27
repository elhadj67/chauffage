/*
 * ecu.c - Orchestration de la tâche 1 s pour une installation quelconque.
 *
 *  sondes -> sécurités -> T ext -> ECS -> circuits -> groupes (cascade)
 *         -> comptage -> alarmes -> défaut général
 */
#include "ecu.h"
#include "params.h"
#include "sensors.h"
#include "alarms.h"
#include "safety.h"
#include "io.h"
#include "io_hal.h"
#include "ecu_util.h"
#include <string.h>

static pump_pair_t s_pumps[MAX_PUMPS];
static circuit_t   s_circ[MAX_CIRCUITS];
static gen_t       s_gens[MAX_GENS];
static group_t     s_groups[MAX_GROUPS];
static dhw_t       s_dhw[MAX_DHW];
static safety_t    s_safety;
static metering_t  s_meter;

static float s_t_ext;
static float s_t_ext_moy;
static bool  s_t_ext_moy_init;
static bool  s_ete;
static bool  s_cfg_ok;
static char  s_cfg_err[96];
static volatile bool s_ack_req;

static void outputs_off(void)
{
    for (uint8_t i = 0u; i < g_inst.n_do; i++) {
        hal_do_write(i, false);
    }
    for (uint8_t i = 0u; i < g_inst.n_ao; i++) {
        hal_ao_write(i, 0.0f);
    }
}

bool ecu_init(void)
{
    alarms_init();
    sensors_init();
    s_cfg_ok = inst_check(&g_inst, s_cfg_err, sizeof(s_cfg_err));
    if (s_cfg_ok) {
        hal_configure();          /* répartition des voies sur le matériel */
    }

    for (uint8_t i = 0u; i < g_inst.n_pumps && i < MAX_PUMPS; i++) {
        pump_pair_init(&s_pumps[i], i);
    }
    for (uint8_t i = 0u; i < g_inst.n_circ && i < MAX_CIRCUITS; i++) {
        circuit_init(&s_circ[i], i, &s_pumps[g_inst.circ[i].pump]);
    }
    generators_init(s_gens, s_groups, s_pumps);
    for (uint8_t i = 0u; i < g_inst.n_gens; i++) {
        /* disponibilité supposée avant le premier cycle */
        s_groups[g_inst.gen[i].group].p_avail_kw += g_inst.gen[i].p_nom_kw;
    }
    for (uint8_t i = 0u; i < g_inst.n_dhw && i < MAX_DHW; i++) {
        dhw_init(&s_dhw[i], i, s_pumps);
    }
    safety_init(&s_safety);
    metering_init(&s_meter);

    s_t_ext = g_par.t_ext_fallback;
    s_t_ext_moy_init = false;
    s_ete = false;
    s_ack_req = false;
    outputs_off();
    return s_cfg_ok;
}

const char *ecu_config_error(void) { return s_cfg_err; }

void ecu_request_ack(void) { s_ack_req = true; }

void ecu_request_autotune(uint8_t circ)
{
    if (circ < g_inst.n_circ) {
        s_circ[circ].at_req = true;
    }
}

void ecu_set_room_temp(uint8_t circ, float t_room)
{
    if (circ < g_inst.n_circ) {
        ident_set_room(&s_circ[circ].id, t_room);
    }
}

void ecu_set_flow(uint8_t circ, float m3h)
{
    if (circ < g_inst.n_circ && m3h >= 0.0f) {
        ident_set_flow(&s_circ[circ].id, m3h);
    }
}

static void update_outdoor(bool *t_ext_ok)
{
    *t_ext_ok = sensor_ok(g_inst.ai_text);
    s_t_ext = *t_ext_ok ? sensor_val(g_inst.ai_text) : g_par.t_ext_fallback;
    if (!s_t_ext_moy_init) {
        s_t_ext_moy = s_t_ext;
        s_t_ext_moy_init = true;
    } else {
        s_t_ext_moy = lowpass(s_t_ext_moy, s_t_ext, 1.0f, g_par.t_ext_moy_tau_h * 3600.0f);
    }
    if (!s_ete && s_t_ext_moy > g_par.t_non_chauffage + g_par.t_non_chauffage_hyst) {
        s_ete = true;
    } else if (s_ete && s_t_ext_moy < g_par.t_non_chauffage - g_par.t_non_chauffage_hyst) {
        s_ete = false;
    }
}

void ecu_step_1s(void)
{
    ecu_time_t now;
    float demand[MAX_GROUPS] = { 0.0f };
    float vmax[MAX_GROUPS];
    bool t_ext_ok;

    if (!s_cfg_ok) {
        /* configuration incohérente : repli sûr, défaut général */
        outputs_off();
        io_do(g_inst.do_alarme, true);
        hal_watchdog_kick();
        return;
    }

    hal_get_time(&now);
    alarms_set_time(&now);

    /* Acquittement : les verrous internes sont libérés avant le cycle, les
     * alarmes mémorisées après, une fois leurs conditions réévaluées. */
    bool ack = s_ack_req;
    s_ack_req = false;
    if (ack) {
        for (uint8_t i = 0u; i < g_inst.n_pumps; i++) {
            pump_pair_ack(&s_pumps[i]);
        }
        for (uint8_t i = 0u; i < g_inst.n_dhw; i++) {
            s_dhw[i].legio_failed = false;
        }
        generators_ack(s_gens);
    }

    sensors_update(1.0f);
    safety_step(&s_safety);
    update_outdoor(&t_ext_ok);

    /* Limite de vanne par groupe : protection de retour froid (cycle précédent). */
    for (uint8_t g = 0u; g < g_inst.n_groups; g++) {
        vmax[g] = s_groups[g].valve_max;
    }

    /* ECS d'abord : elle fixe la priorité appliquée aux circuits du groupe. */
    for (uint8_t i = 0u; i < g_inst.n_dhw; i++) {
        uint8_t g = g_inst.dhw[i].group;
        float d = dhw_step(&s_dhw[i], &now, s_groups[g].t_coll, s_groups[g].t_coll_ok,
                           group_has_available(&s_groups[g]));
        demand[g] = maxf(demand[g], d);
        if (s_dhw[i].prio_active) {
            vmax[g] = minf(vmax[g], g_inst.dhw[i].prio_valve_max);
        }
    }

    for (uint8_t i = 0u; i < g_inst.n_circ; i++) {
        uint8_t g = g_inst.circ[i].group;
        circ_ctx_t ctx = {
            .now = now,
            .t_ext = s_t_ext,
            .t_ext_ok = t_ext_ok,
            .ete = s_ete,
            .valve_max = vmax[g],
            .t_coll = s_groups[g].t_coll,
            .t_coll_ok = s_groups[g].t_coll_ok,
        };
        demand[g] = maxf(demand[g], circuit_step(&s_circ[i], &ctx));
    }

    for (uint8_t g = 0u; g < g_inst.n_groups; g++) {
        group_step(&s_groups[g], s_gens, demand[g], s_t_ext, s_safety.inhibit_gen);
    }

    metering_step(&s_meter, &now, s_t_ext, t_ext_ok);

    /* Diagnostic du matériel : modules d'E/S, forçages manuels des sorties. */
    for (uint8_t i = 0u; i < hal_io_module_count() && i < MAX_IO_MODULES; i++) {
        alarm_set(ALC_MODULE_ES, i, !hal_io_module_ok(i));
    }
    for (uint8_t ch = 0u; ch < g_inst.n_do; ch++) {
        alarm_set(ALC_FORCAGE, ch, hal_do_override(ch) >= 0);
    }

    if (ack) {
        alarm_ack_all();
    }
    io_do(g_inst.do_alarme, alarm_general());
    hal_watchdog_kick();
}

const circuit_t   *ecu_circuit(uint8_t idx) { return &s_circ[idx % MAX_CIRCUITS]; }
const gen_t       *ecu_gen(uint8_t idx)     { return &s_gens[idx % MAX_GENS]; }
const group_t     *ecu_group(uint8_t idx)   { return &s_groups[idx % MAX_GROUPS]; }
const dhw_t       *ecu_dhw(uint8_t idx)     { return &s_dhw[idx % MAX_DHW]; }
const pump_pair_t *ecu_pump(uint8_t idx)    { return &s_pumps[idx % MAX_PUMPS]; }
const metering_t  *ecu_metering(void)       { return &s_meter; }
float              ecu_t_ext(void)          { return s_t_ext; }
float              ecu_t_ext_moy(void)      { return s_t_ext_moy; }
bool               ecu_ete(void)            { return s_ete; }
