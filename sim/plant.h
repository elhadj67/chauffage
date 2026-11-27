/*
 * plant.h - Modèle thermique générique d'une chaufferie, construit à partir
 * de la configuration de l'installation (g_inst) : N groupes, N générateurs
 * de tout type, N circuits (bâtiments), N ballons. Couplé à l'image des E/S
 * de la HAL PC comme un banc HIL : il lit les sorties de l'ECU et écrit ses
 * entrées (sondes, contacts, impulsions). Pas de calcul de 1 s.
 */
#ifndef PLANT_H
#define PLANT_H

#include "installation.h"

#define PLANT_NB_NODES 4

/* Origine physique de chaque compteur. */
typedef enum {
    SRC_AUCUNE = 0,
    SRC_GAZ,           /* m3 gaz (toutes chaudières gaz)              */
    SRC_FIOUL,         /* L                                           */
    SRC_ELEC,          /* kWh (PAC + générateurs électriques)         */
    SRC_BOIS,          /* kWh chaleur produite par la biomasse        */
    SRC_SST,           /* kWh livrés par les sous-stations            */
    SRC_ECS,           /* m3 d'eau chaude puisée                      */
    SRC_APPOINT,       /* m3 d'appoint du réseau                      */
    SRC_COUNT
} plant_src_t;

typedef enum {
    PROFIL_LOGEMENT = 0,   /* pointes matin / midi / soir                */
    PROFIL_CUISINE         /* pointe 10 h - 14 h en semaine              */
} ecs_profile_t;

/* Paramètres physiques propres à la simulation (ce que l'ECU ignore). */
typedef struct {
    double  q_design_kw[MAX_CIRCUITS];  /* déperditions à -7 °C          */
    double  tau_room_h[MAX_CIRCUITS];   /* constante de temps bâtiment   */
    double  ecs_peak_kw[MAX_DHW];       /* pointe de puisage             */
    uint8_t ecs_profile[MAX_DHW];
    double  tank_l[MAX_DHW];
    double  resist_kw[MAX_DHW];
    double  group_water_l[MAX_GROUPS];
    uint8_t meter_src[MAX_METERS];
    double  gains_frac;                 /* apports / déperditions de base */
    double  t_trv;                      /* robinets thermostatiques       */
    bool    debit_variable;
} plant_site_t;

typedef struct {
    double q_design_kw, ua, c_room, c_rad, k_em, n, m_nom, gains;
    double t_room, t_rad, t_dep, pos, m_kgs;
} building_t;

typedef struct {
    double p_kw;
    bool   thermostat;     /* régulation interne (consigne)   */
    double energy_kwh;     /* chaleur produite                */
} pgen_t;

typedef struct {
    double t;              /* collecteur                      */
    double t_ret;          /* retour mélangé                  */
    double c;              /* capacité thermique [J/K]        */
} pgroup_t;

typedef struct {
    double node[PLANT_NB_NODES];
    double t_ecs_dep;
    double t_ecs_ret;
    double node_kg;
    double m_charge;       /* primaire : débit de charge      */
    double ua_coil;        /* ballon ECS : échangeur [W/K]    */
} ptank_t;

typedef struct {
    double       t_s;
    double       t_ext;
    plant_site_t site;
    pgroup_t     grp[MAX_GROUPS];
    pgen_t       gen[MAX_GENS];
    building_t   bld[MAX_CIRCUITS];
    ptank_t      tank[MAX_DHW];
    double       src[SRC_COUNT];
    double       pulse_acc[MAX_METERS];
    double       pression_bar;
    /* défauts injectés */
    bool         gen_fault[MAX_GENS];
    bool         head_broken[MAX_PUMPS][2];
    bool         ai_broken[MAX_AI];
    bool         saf_active[MAX_SAFETY];
} plant_t;

void   plant_init(plant_t *p, const plant_site_t *site);
void   plant_inputs(plant_t *p, double noise_k);   /* modèle -> entrées ECU  */
void   plant_step(plant_t *p, double dt);          /* sorties ECU -> modèle  */
double plant_t_ext_profile(double t_s);
double plant_flow_m3h(const plant_t *p, int circ);
bool   plant_pump_running(const plant_t *p, uint8_t pump);

/* Paramètres « vrais » d'un circuit, dans la forme identifiée par l'ECU :
 * K [kW/K^n], n, UA [kW/K], C [kWh/K], G [kW], m.cp nominal [kW/K]. */
void   plant_true_model(const plant_t *p, int circ, double *k_em, double *n, double *ua,
                        double *c_kwh, double *g_kw, double *mcp_kw);

/* Bruit gaussien reproductible. */
double plant_noise(void);

#endif /* PLANT_H */
