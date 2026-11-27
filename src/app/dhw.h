/*
 * dhw.h - Productions d'eau chaude sanitaire (N ballons) :
 *  - DHW_PRIMAIRE   : stockage d'eau primaire + préparateur instantané
 *                     (choc thermique demandé au préparateur) ;
 *  - DHW_BALLON_ECS : ballon d'eau sanitaire chauffé par échangeur
 *                     (choc thermique = montée du ballon lui-même).
 * Charge sur sondes haut/bas, priorité ECS sur le chauffage du groupe,
 * anti-légionellose hebdomadaire, bouclage, appoint électrique si le groupe
 * de production n'a plus de générateur disponible.
 */
#ifndef DHW_H
#define DHW_H

#include "ecu_types.h"
#include "pump_pair.h"

typedef enum {
    LEGIO_IDLE = 0,
    LEGIO_CHAUFFE,
    LEGIO_MAINTIEN
} legio_state_t;

typedef struct {
    uint8_t       idx;
    pump_pair_t  *charge;
    pump_pair_t  *bouclage;     /* NULL si pas de bouclage */
    bool          charging;
    bool          prio_active;
    bool          resist_on;
    float         t_cons;
    legio_state_t legio;
    uint32_t      legio_cnt;
    uint32_t      legio_hold;
    uint32_t      legio_last_day;
    bool          legio_done_once;
    bool          legio_failed;
    uint32_t      legio_ok_count;
    uint32_t      charge_s;
    uint32_t      dly_ret_bas;
    uint32_t      dly_trop_chaud;
} dhw_t;

void  dhw_init(dhw_t *d, uint8_t idx, pump_pair_t pumps[]);
/* t_coll : départ du collecteur du groupe ; prod_ok : le groupe a au moins
 * un générateur disponible. Retourne la consigne demandée au groupe. */
float dhw_step(dhw_t *d, const ecu_time_t *now, float t_coll, bool t_coll_ok, bool prod_ok);

#endif /* DHW_H */
