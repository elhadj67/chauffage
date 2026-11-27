/*
 * installation.h - Description de la chaufferie pilotée par l'ECU.
 *
 * Tout est paramétrable : nombre de groupes de production, de générateurs
 * (de tout type), de circuits, de ballons, de pompes, de sécurités, de
 * compteurs. Une configuration de site (cfg/site_*.c) construit la
 * description avec les fonctions inst_add_*() : les voies d'E/S sont
 * allouées automatiquement et la liste des points en découle.
 *
 * Topologie :
 *   groupe de production (collecteur) <- N générateurs en cascade
 *        |-> N circuits de chauffage (V3V 0-10 V, 3 points, ou direct)
 *        |-> N productions d'ECS (ballon primaire + préparateur, ballon ECS)
 */
#ifndef INSTALLATION_H
#define INSTALLATION_H

#include "ecu_types.h"
#include "params.h"
#include "control.h"

/* ---- Voies d'E/S ---- */
typedef enum {
    AI_NONE = 0,
    AI_PT1000,
    AI_PT100,
    AI_NTC10K,     /* CTN 10 kOhm à 25 °C, B = 3977          */
    AI_MA_4_20,    /* mise à l'échelle lo..hi                */
    AI_V_0_10      /* mise à l'échelle lo..hi                */
} ai_type_t;

typedef struct {
    char    name[NAME_LEN];
    uint8_t type;      /* ai_type_t                          */
    float   lo;        /* échelle 4-20 mA / 0-10 V           */
    float   hi;
    float   tau_s;     /* constante de filtrage              */
} ai_cfg_t;

typedef struct {
    char name[NAME_LEN];
    bool nf;           /* contact normalement fermé (sécurités) */
} di_cfg_t;

typedef struct {
    char name[NAME_LEN];
} out_cfg_t;

/* ---- Pompes (simples ou doubles) ---- */
typedef struct {
    char    name[NAME_LEN];
    uint8_t do_h[2];       /* tête 2 = NO_CH pour une pompe simple */
    uint8_t di_fault[2];
} pump_cfg_t;

/* ---- Groupes de production ---- */
typedef struct {
    char     name[NAME_LEN];
    uint8_t  ai_dep;       /* départ collecteur (régulé)            */
    uint8_t  ai_ret;       /* retour général (optionnel)            */
    float    margin;       /* surélévation sur le besoin [K]        */
    float    t_max;        /* consigne maxi du groupe [°C]          */
    float    stage_band;   /* écart collecteur/consigne d'étagement [K] */
    uint16_t stage_up_s;   /* temporisation d'enclenchement         */
    uint16_t stage_down_s; /* temporisation de déclenchement        */
    uint16_t rotation_h;   /* permutation des générateurs de même rang (0 = non) */
} group_cfg_t;

/* ---- Générateurs ---- */
typedef enum {
    GEN_GAZ_COND = 0,      /* chaudière gaz à condensation          */
    GEN_GAZ_STD,           /* chaudière gaz basse température       */
    GEN_FIOUL,
    GEN_BIOMASSE,          /* bois granulés / plaquettes            */
    GEN_PAC,               /* pompe à chaleur                       */
    GEN_ELEC,              /* chaudière / résistance électrique     */
    GEN_SOUS_STATION,      /* échangeur sur réseau de chaleur       */
    GEN_TYPE_COUNT
} gen_type_t;

typedef enum {
    GEN_CMD_CONSIGNE = 0,  /* validation + consigne 0-10 V (module seule)   */
    GEN_CMD_PUISSANCE,     /* validation + puissance 0-10 V (0-100 %)       */
    GEN_CMD_TOR,           /* marche/arrêt                                   */
    GEN_CMD_2ALLURES,      /* allure 1 + allure 2                            */
    GEN_CMD_COUNT
} gen_cmd_t;

typedef struct {
    char     name[NAME_LEN];
    uint8_t  type;         /* gen_type_t                              */
    uint8_t  cmd;          /* gen_cmd_t                               */
    uint8_t  group;
    float    p_nom_kw;
    float    p_min_pct;    /* modulation minimale [%]                 */
    uint8_t  do_enable;    /* validation / allure 1                   */
    uint8_t  do_stage2;    /* allure 2 (2 allures)                    */
    uint8_t  ao_cmd;       /* consigne ou puissance 0-10 V            */
    uint8_t  di_fault;     /* report de défaut / verrouillage         */
    uint8_t  ai_dep;       /* départ générateur                       */
    uint8_t  ai_ret;       /* retour générateur                       */
    uint8_t  pump;         /* pompe de recyclage / de charge (opt.)   */
    float    ao_scale;     /* V par °C (consigne) ou V par % (puissance) */
    float    t_dep_max;    /* température maxi de départ              */
    float    t_ret_min;    /* retour mini (0 = condensation admise)   */
    float    t_ext_min;    /* PAC : T ext mini de fonctionnement      */
    uint16_t min_on_s;
    uint16_t min_off_s;
    uint8_t  rank;         /* ordre d'appel en cascade (0 = premier)  */
    uint16_t hors_service; /* 1 = consigné pour maintenance           */
} gen_cfg_t;

/* ---- Circuits de chauffage ---- */
typedef enum {
    ACT_NONE = 0,          /* circuit direct (pas de vanne)          */
    ACT_0_10V,             /* servomoteur 0-10 V                      */
    ACT_3POINTS            /* servomoteur 3 points (ouvre / ferme)    */
} act_type_t;

typedef struct {
    char     name[NAME_LEN];
    uint8_t  group;
    uint8_t  emitter;      /* emit_type_t                             */
    uint8_t  act;          /* act_type_t                              */
    uint8_t  ai_dep;
    uint8_t  ai_ret;
    uint8_t  ai_room;      /* ambiance de référence filaire (opt.)    */
    uint8_t  ai_flow;      /* débitmètre 4-20 mA (opt.)               */
    uint8_t  ao_valve;
    uint8_t  do_open;
    uint8_t  do_close;
    uint16_t travel_s;     /* course du servomoteur 3 points          */
    uint8_t  pump;
    uint8_t  sched;
    circuit_par_t par;     /* réglages (modifiables en Modbus)        */
} circuit_cfg_t;

/* ---- Productions d'ECS ---- */
typedef enum {
    DHW_PRIMAIRE = 0,      /* stockage d'eau primaire + préparateur instantané */
    DHW_BALLON_ECS         /* ballon d'eau sanitaire chauffé par échangeur     */
} dhw_type_t;

typedef struct {
    char     name[NAME_LEN];
    uint8_t  type;         /* dhw_type_t                              */
    uint8_t  group;
    uint8_t  ai_top;
    uint8_t  ai_bot;
    uint8_t  ai_ecs_dep;   /* départ ECS (opt.)                       */
    uint8_t  ai_ecs_ret;   /* retour de bouclage (opt.)               */
    uint8_t  pump_charge;
    uint8_t  pump_boucl;   /* bouclage (opt.)                         */
    uint8_t  sched_boucl;  /* NO_OBJ = bouclage permanent             */
    uint8_t  do_valid;     /* validation préparateur (opt.)           */
    uint8_t  do_choc;      /* demande de choc au préparateur (opt.)   */
    uint8_t  do_resist;    /* appoint électrique (opt.)               */
    float    t_cons;
    float    hyst_on;      /* démarrage : sonde haute < cons - hyst_on   */
    float    bas_start;    /* ou sonde basse < cons - bas_start (pré-charge) */
    float    hyst_off;
    float    delta_charge; /* primaire mini au-dessus du bas du ballon */
    float    margin;       /* surélévation demandée au groupe         */
    uint16_t prio;         /* priorité ECS sur le chauffage du groupe */
    float    prio_valve_max;
    float    t_legio;
    float    t_legio_ok;   /* retour bouclage, ou bas du ballon       */
    uint16_t legio_dow;    /* 0 = lundi, 7 = désactivé                */
    uint16_t legio_hour;
    uint16_t legio_hold_min;
    uint16_t legio_timeout_min;
    uint16_t charge_max_min;
    float    t_ret_min;    /* 50 °C (arrêté du 30/11/2005)            */
    float    t_dep_max;    /* risque de brûlure                       */
} dhw_cfg_t;

/* ---- Sécurités ---- */
typedef enum {
    SAF_ALARME = 0,        /* report seul                              */
    SAF_TOUT,              /* coupe toute la production                */
    SAF_GROUPE,            /* coupe un groupe (target)                 */
    SAF_GENERATEURS        /* coupe les générateurs du masque (bits)   */
} saf_action_t;

typedef struct {
    char     name[NAME_LEN];
    uint8_t  di;
    uint8_t  action;       /* saf_action_t                            */
    uint8_t  target;       /* groupe (SAF_GROUPE)                     */
    uint16_t gen_mask;     /* générateurs (SAF_GENERATEURS)           */
    bool     urgent;
} safety_cfg_t;

typedef struct {
    char    name[NAME_LEN];
    uint8_t ai;            /* 4-20 mA, échelle en bar                 */
    float   p_min;
    float   p_max;
} press_cfg_t;

/* ---- Compteurs ---- */
typedef enum {
    MTR_GAZ = 0,           /* m3                                       */
    MTR_FIOUL,             /* L                                        */
    MTR_EAU,               /* m3 (ECS, appoint...)                     */
    MTR_ELEC,              /* kWh                                      */
    MTR_CHALEUR,           /* kWh (calorimètre, sous-station, bois)    */
    MTR_TYPE_COUNT
} mtr_type_t;

typedef struct {
    char    name[NAME_LEN];
    uint8_t di;
    uint8_t type;          /* mtr_type_t                              */
    float   unit_per_imp;  /* unité du compteur par impulsion         */
    float   kwh_per_unit;  /* 11,2 kWh/m3 gaz PCS, 10 kWh/L fioul...  */
    float   max_per_day;   /* 0 = pas de surveillance                 */
} meter_cfg_t;

/* ---- Installation complète ---- */
typedef struct {
    char site[32];

    uint8_t   n_ai, n_di, n_do, n_ao;
    ai_cfg_t  ai[MAX_AI];
    di_cfg_t  di[MAX_DI];
    out_cfg_t dout[MAX_DO];
    out_cfg_t aout[MAX_AO];

    uint8_t ai_text;       /* sonde extérieure                        */
    uint8_t do_alarme;     /* report de défaut général                */

    uint8_t n_groups, n_gens, n_circ, n_dhw, n_pumps, n_safety, n_press, n_meters, n_sched;
    group_cfg_t   group[MAX_GROUPS];
    gen_cfg_t     gen[MAX_GENS];
    circuit_cfg_t circ[MAX_CIRCUITS];
    dhw_cfg_t     dhw[MAX_DHW];
    pump_cfg_t    pump[MAX_PUMPS];
    safety_cfg_t  saf[MAX_SAFETY];
    press_cfg_t   press[MAX_PRESS];
    meter_cfg_t   meter[MAX_METERS];
    sched_week_t  sched[MAX_SCHED];

    bool overflow;         /* une capacité MAX_* a été dépassée       */
} installation_t;

extern installation_t g_inst;

/* ---- Construction (configuration de site) ---- */
void    inst_init(installation_t *in, const char *site);
uint8_t inst_add_ai(installation_t *in, const char *name, ai_type_t type, float lo, float hi);
uint8_t inst_add_di(installation_t *in, const char *name, bool nf);
uint8_t inst_add_do(installation_t *in, const char *name);
uint8_t inst_add_ao(installation_t *in, const char *name);
uint8_t inst_add_sched(installation_t *in, const sched_week_t *w);
uint8_t inst_add_pump(installation_t *in, const char *name, uint8_t heads);
void    inst_set_outdoor(installation_t *in);
void    inst_set_alarm_output(installation_t *in);
uint8_t inst_add_group(installation_t *in, const char *name);
uint8_t inst_add_gen(installation_t *in, const char *name, gen_type_t type, gen_cmd_t cmd,
                     uint8_t group, float p_nom_kw, bool own_pump);
uint8_t inst_add_circuit(installation_t *in, const char *name, uint8_t group,
                         emit_type_t emitter, act_type_t act, uint8_t sched,
                         bool room_sensor, bool flow_sensor);
uint8_t inst_add_dhw(installation_t *in, const char *name, dhw_type_t type, uint8_t group,
                     bool bouclage, bool resistance);
uint8_t inst_add_safety(installation_t *in, const char *name, bool nf, saf_action_t action,
                        uint8_t target, uint16_t gen_mask, bool urgent);
uint8_t inst_add_pressure(installation_t *in, const char *name, float p_full_bar,
                          float p_min, float p_max);
uint8_t inst_add_meter(installation_t *in, const char *name, mtr_type_t type,
                       float unit_per_imp, float kwh_per_unit, float max_per_day);

/* Vérifie la cohérence de la configuration. Retourne false et un message
 * dans err en cas d'erreur (référence hors limites, capacité dépassée...). */
bool    inst_check(const installation_t *in, char *err, size_t err_len);

const char *gen_type_name(uint8_t type);
const char *gen_cmd_name(uint8_t cmd);
const char *emit_type_name(uint8_t emitter);

#endif /* INSTALLATION_H */
