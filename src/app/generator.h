/*
 * generator.h - Production de chaleur : N groupes de production, chacun avec
 * un collecteur et N générateurs de tout type pilotés en cascade.
 *
 * Cascade (par groupe) :
 *  - consigne collecteur = besoin maxi des circuits et ECS du groupe ;
 *  - ordre d'appel : rang croissant (biomasse / PAC en base, gaz, fioul en
 *    secours, électrique en appoint), permutation des générateurs de même
 *    rang selon leurs heures de marche ;
 *  - enclenchement si le collecteur reste sous la consigne - bande pendant
 *    stage_up_s, déclenchement s'il reste au-dessus de consigne + bande
 *    pendant stage_down_s ; temps mini de marche / d'arrêt par générateur ;
 *  - un générateur en défaut, consigné, inhibé par une sécurité, sans débit
 *    (pompe HS) ou hors domaine (PAC sous sa T ext mini, consigne au-delà
 *    de son départ maxi) est retiré et relevé par le suivant ;
 *  - commande selon le type : consigne 0-10 V, puissance 0-10 V (PI du
 *    collecteur), TOR (thermostat sur le collecteur), 2 allures ;
 *  - protection de retour froid (fioul, gaz standard, biomasse) : les vannes
 *    des circuits du groupe sont limitées pour remonter la température.
 */
#ifndef GENERATOR_H
#define GENERATOR_H

#include "ecu_types.h"
#include "control.h"
#include "pump_pair.h"

typedef struct {
    uint8_t      idx;
    pump_pair_t *pump;       /* pompe propre (NULL si aucune)          */
    bool         on;         /* appelé par la cascade                  */
    bool         burner;     /* sortie de validation / allure 1        */
    bool         stage2;
    float        load_pct;   /* puissance demandée (commande puissance) */
    bool         available;
    bool         fault;
    bool         overtemp;
    bool         inhibited;
    bool         ret_cold;
    uint32_t     t_state;    /* temps dans l'état on/off courant [s]   */
    uint32_t     starts;
    uint32_t     run_s;      /* temps de marche brûleur / validation   */
    uint32_t     dly_fault;
    uint32_t     dly_ret;
    uint32_t     dly_s2;
} gen_t;

typedef struct {
    uint8_t  idx;
    float    t_set;          /* consigne collecteur (0 = pas de besoin) */
    float    t_coll;
    bool     t_coll_ok;
    pi_t     pi;
    float    demand_pct;     /* sortie du PI collecteur                 */
    uint32_t t_up;
    uint32_t t_down;
    uint32_t dly_insuff;
    uint8_t  n_on;
    float    p_avail_kw;
    float    p_on_kw;
    float    valve_max;      /* limite imposée aux circuits (retour froid) */
    bool     insuffisant;
    bool     indisponible;
} group_t;

void  generators_init(gen_t gens[], group_t groups[], pump_pair_t pumps[]);
/* demand : consigne demandée par les consommateurs du groupe (0 = aucune) ;
 * inhibit[i] : générateur i coupé par une sécurité. */
void  group_step(group_t *gp, gen_t gens[], float demand, float t_ext, const bool inhibit[]);
void  generators_ack(gen_t gens[]);
bool  group_has_available(const group_t *gp);

#endif /* GENERATOR_H */
