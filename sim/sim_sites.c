/*
 * sim_sites.c - Sites simulables.
 */
#include "sim_sites.h"
#include "sites.h"
#include <string.h>

static const sim_site_t s_sites[] = {
    {
        .key = "transvaal",
        .build = site_transvaal,
        .plant = {
            .q_design_kw = { 150.0, 100.0 },
            .tau_room_h = { 50.0, 50.0 },
            .ecs_peak_kw = { 60.0 },
            .ecs_profile = { PROFIL_LOGEMENT },
            .tank_l = { 1500.0 },
            .group_water_l = { 800.0 },
            .meter_src = { SRC_GAZ, SRC_ECS, SRC_APPOINT },
            .gains_frac = 0.05,
            .t_trv = 20.5,
            .debit_variable = true,
        },
        .ev = {
            { EV_COURBE_FAUSSE, 1, 0, 0, 0, 0, 0, -6.0f },
            { EV_POMPE_CIRCUIT, 0, 0, 0, 10, 0, 0, 0.0f },
            { EV_AUTOTUNE, 0, 0, 0, 14, 0, 0, 0.0f },
            { EV_AUTOTUNE, 1, 0, 0, 16, 0, 0, 0.0f },
            { EV_SONDE_DEPART, 1, 0, 1, 14, 0, 60, 0.0f },
            { EV_SECURITE, 0, 0, 2, 12, 0, 10, 0.0f },       /* manque d'eau */
            { EV_ACQUIT, 0, 0, 2, 18, 0, 0, 0.0f },
            { EV_MODULE_HS, 1, 0, 3, 10, 0, 30, 0.0f },      /* 2e module UI-8 */
            { EV_CPU_HS, 0, 0, 4, 8, 0, 60, 0.0f },          /* CPU gelée 1 h  */
        },
        .n_ev = 9,
    },
    {
        .key = "demo",
        .build = site_demo,
        .plant = {
            /* Ecole, Ecole aile, Gymnase, Internat, Maternelle */
            .q_design_kw = { 180.0, 120.0, 120.0, 100.0, 80.0 },
            .tau_room_h = { 50.0, 60.0, 20.0, 40.0, 80.0 },
            /* ECS cuisine (ballon 3000 L), ECS internat (primaire 1500 L) */
            .ecs_peak_kw = { 80.0, 50.0 },
            .ecs_profile = { PROFIL_CUISINE, PROFIL_LOGEMENT },
            .tank_l = { 3000.0, 1500.0 },
            .resist_kw = { 30.0, 0.0 },
            .meter_src = { SRC_GAZ, SRC_FIOUL, SRC_ELEC, SRC_BOIS, SRC_ECS, SRC_APPOINT },
            .gains_frac = 0.05,
            .t_trv = 20.5,
            .debit_variable = true,
        },
        .ev = {
            { EV_COURBE_FAUSSE, 1, 0, 0, 0, 0, 0, -6.0f },   /* Ecole aile */
            { EV_AUTOTUNE, 0, 0, 0, 14, 0, 0, 0.0f },        /* Ecole      */
            { EV_AUTOTUNE, 4, 0, 0, 15, 0, 0, 0.0f },        /* Maternelle */
            { EV_DEFAUT_GEN, 0, 0, 1, 6, 0, 360, 0.0f },     /* Biomasse   */
            { EV_SECURITE, 2, 0, 2, 10, 0, 30, 0.0f },       /* gaz        */
            { EV_POMPE_CIRCUIT, 3, 0, 2, 14, 0, 0, 0.0f },   /* Internat   */
            { EV_SONDE_DEPART, 4, 0, 3, 3, 0, 60, 0.0f },    /* Maternelle */
            { EV_DEFAUT_GEN, 1, 0, 5, 8, 0, 180, 0.0f },     /* Gaz 1      */
            { EV_ACQUIT, 0, 0, 4, 18, 0, 0, 0.0f },
            { EV_MODULE_HS, 9, 0, 6, 14, 0, 20, 0.0f },      /* un module DO-8R */
            { EV_CPU_HS, 0, 0, 7, 9, 0, 60, 0.0f },          /* CPU gelée 1 h   */
        },
        .n_ev = 11,
    },
};

const sim_site_t *sim_site_find(const char *key)
{
    for (unsigned i = 0u; i < sizeof(s_sites) / sizeof(s_sites[0]); i++) {
        if (strcmp(s_sites[i].key, key) == 0) {
            return &s_sites[i];
        }
    }
    return 0;
}

const char *sim_site_list(void)
{
    return "transvaal | demo";
}
