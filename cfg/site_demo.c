/*
 * site_demo.c - Démonstration multi-énergies : groupe scolaire + internat.
 *
 *  Groupe HT (85 °C) : chaudière biomasse 250 kW (base), 2 chaudières gaz à
 *                      condensation 400 kW (permutées), fioul 2 allures 300 kW
 *                      (secours, protection de retour froid)
 *  Groupe BT (55 °C) : PAC air/eau 150 kW (puissance 0-10 V, arrêt sous -5 °C),
 *                      appoint électrique 2 allures 90 kW
 *  Circuits : école radiateurs (V3V 0-10 V), école ancienne aile radiateurs
 *             (V3V 3 points), gymnase aérothermes (direct), internat
 *             ventilo-convecteurs, maternelle plancher chauffant (BT, sonde
 *             d'ambiance filaire, débitmètre)
 *  ECS : ballon 3000 L de la cuisine (appoint électrique), ballon primaire +
 *        préparateur de l'internat avec bouclage
 *  Sécurités : manque d'eau HT et BT, détection gaz (coupe les 2 chaudières
 *              gaz seulement), arrêt d'urgence (tout)
 */
#include "sites.h"

void site_demo(installation_t *in)
{
    sched_week_t ecole = { 0 }, internat = { 0 }, gym = { 0 };

    inst_init(in, "Demo groupe scolaire");
    inst_set_outdoor(in);

    sched_set(&ecole, SCHED_SEMAINE, 0u, 7u * 60u, 18u * 60u);
    sched_set(&internat, SCHED_TOUS, 0u, 0u, 9u * 60u);
    sched_set(&internat, SCHED_TOUS, 1u, 17u * 60u, 24u * 60u);
    sched_set(&gym, 0x3Fu, 0u, 8u * 60u, 22u * 60u);          /* lundi-samedi */
    uint8_t s_ecole = inst_add_sched(in, &ecole);
    uint8_t s_int = inst_add_sched(in, &internat);
    uint8_t s_gym = inst_add_sched(in, &gym);

    uint8_t ht = inst_add_group(in, "HT");
    uint8_t bt = inst_add_group(in, "BT");
    in->group[bt].t_max = 55.0f;

    (void)inst_add_gen(in, "Biomasse", GEN_BIOMASSE, GEN_CMD_CONSIGNE, ht, 250.0f, true);
    uint8_t gaz1 = inst_add_gen(in, "Gaz 1", GEN_GAZ_COND, GEN_CMD_CONSIGNE, ht, 400.0f, false);
    uint8_t gaz2 = inst_add_gen(in, "Gaz 2", GEN_GAZ_COND, GEN_CMD_CONSIGNE, ht, 400.0f, false);
    (void)inst_add_gen(in, "Fioul", GEN_FIOUL, GEN_CMD_2ALLURES, ht, 300.0f, true);
    uint8_t pac = inst_add_gen(in, "PAC", GEN_PAC, GEN_CMD_PUISSANCE, bt, 150.0f, true);
    in->gen[pac].t_ext_min = -5.0f;          /* bascule sur l'appoint en dessous */
    (void)inst_add_gen(in, "Appoint elec", GEN_ELEC, GEN_CMD_2ALLURES, bt, 90.0f, false);

    (void)inst_add_circuit(in, "Ecole", ht, EMIT_RADIATEUR, ACT_0_10V, s_ecole, false, false);
    (void)inst_add_circuit(in, "Ecole aile", ht, EMIT_RADIATEUR, ACT_3POINTS, s_ecole, false, false);
    (void)inst_add_circuit(in, "Gymnase", ht, EMIT_AEROTHERME, ACT_NONE, s_gym, false, false);
    (void)inst_add_circuit(in, "Internat", ht, EMIT_VENTILO, ACT_0_10V, s_int, false, false);
    (void)inst_add_circuit(in, "Maternelle", bt, EMIT_PLANCHER, ACT_0_10V, s_ecole, true, true);

    uint8_t cuisine = inst_add_dhw(in, "ECS cuisine", DHW_BALLON_ECS, ht, false, true);
    in->dhw[cuisine].charge_max_min = 300u;   /* la charge dure tout le service de midi */
    (void)inst_add_dhw(in, "ECS internat", DHW_PRIMAIRE, ht, true, false);

    (void)inst_add_safety(in, "Manque eau HT", true, SAF_GROUPE, ht, 0u, true);
    (void)inst_add_safety(in, "Manque eau BT", true, SAF_GROUPE, bt, 0u, true);
    (void)inst_add_safety(in, "Detection gaz", true, SAF_GENERATEURS, 0u,
                          (uint16_t)((1u << gaz1) | (1u << gaz2)), true);
    (void)inst_add_safety(in, "Arret d'urgence", true, SAF_TOUT, 0u, 0u, true);
    (void)inst_add_pressure(in, "Pression HT", 6.0f, 1.0f, 4.5f);
    (void)inst_add_pressure(in, "Pression BT", 6.0f, 1.0f, 2.5f);

    (void)inst_add_meter(in, "Gaz", MTR_GAZ, 0.01f, 11.2f, 0.0f);
    (void)inst_add_meter(in, "Fioul", MTR_FIOUL, 1.0f, 10.0f, 0.0f);
    (void)inst_add_meter(in, "Electricite", MTR_ELEC, 1.0f, 1.0f, 0.0f);
    (void)inst_add_meter(in, "Calorie bois", MTR_CHALEUR, 1.0f, 1.0f, 0.0f);
    (void)inst_add_meter(in, "Eau ECS", MTR_EAU, 0.01f, 0.0f, 0.0f);
    (void)inst_add_meter(in, "Appoint", MTR_EAU, 0.001f, 0.0f, 0.1f);

    inst_set_alarm_output(in);
}
