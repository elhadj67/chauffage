/*
 * site_transvaal.c - Chaufferie gaz du 20-28 rue du Transvaal, 75020 Paris.
 *
 *   rep. 1      chaudière ATLANTIC Varmax 320 (312 kW), consigne 0-10 V
 *   rep. 5 / 6  V3V SIEMENS VXF 32.40-16 (Bât A) / 32.40-10 (Bât B)
 *   rep. 7      pompes doubles GRUNDFOS Magna3 D 65-150
 *   rep. 12-14  groupe de charge, ballon primaire Corprimo 1500 L,
 *               préparateur ECS Rubis EVO, bouclage (rep. 15)
 *   rep. 3      pressostat manque d'eau, rep. 21 Variomat, compteurs 18/19
 */
#include "sites.h"

void site_transvaal(installation_t *in)
{
    sched_week_t sa = { 0 }, sb = { 0 };

    inst_init(in, "Transvaal 20-28 (Paris 20e)");
    inst_set_outdoor(in);

    /* Bât A : confort 6h-22h tous les jours. */
    sched_set(&sa, SCHED_TOUS, 0u, 6u * 60u, 22u * 60u);
    /* Bât B : 6h30-9h et 17h-23h en semaine, 7h30-23h le week-end. */
    sched_set(&sb, SCHED_SEMAINE, 0u, 6u * 60u + 30u, 9u * 60u);
    sched_set(&sb, SCHED_SEMAINE, 1u, 17u * 60u, 23u * 60u);
    sched_set(&sb, SCHED_WEEKEND, 0u, 7u * 60u + 30u, 23u * 60u);
    uint8_t s_a = inst_add_sched(in, &sa);
    uint8_t s_b = inst_add_sched(in, &sb);

    uint8_t g = inst_add_group(in, "Chaufferie");
    (void)inst_add_gen(in, "Varmax 320", GEN_GAZ_COND, GEN_CMD_CONSIGNE, g, 312.0f, false);

    (void)inst_add_circuit(in, "Bat A", g, EMIT_RADIATEUR, ACT_0_10V, s_a, false, false);
    (void)inst_add_circuit(in, "Bat B", g, EMIT_RADIATEUR, ACT_0_10V, s_b, false, false);

    (void)inst_add_dhw(in, "ECS Corprimo", DHW_PRIMAIRE, g, true, false);

    (void)inst_add_safety(in, "Manque d'eau", true, SAF_TOUT, 0u, 0u, true);
    (void)inst_add_safety(in, "Arret d'urgence", true, SAF_TOUT, 0u, 0u, true);
    (void)inst_add_safety(in, "Def Variomat", false, SAF_ALARME, 0u, 0u, false);
    (void)inst_add_pressure(in, "Pression", 6.0f, 1.0f, 4.5f);   /* soupapes 5 bar */

    (void)inst_add_meter(in, "Gaz", MTR_GAZ, 0.01f, 11.2f, 0.0f);
    (void)inst_add_meter(in, "Eau ECS", MTR_EAU, 0.01f, 0.0f, 0.0f);
    (void)inst_add_meter(in, "Appoint", MTR_EAU, 0.001f, 0.0f, 0.05f);

    inst_set_alarm_output(in);
}
