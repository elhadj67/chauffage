/*
 * pump_pair.h - Gestion d'une pompe simple ou double (deux têtes ou deux
 * pompes en secours) : permutation sur défaut, équilibrage des heures de
 * marche, post-fonctionnement et dégommage anti-blocage.
 */
#ifndef PUMP_PAIR_H
#define PUMP_PAIR_H

#include "ecu_types.h"

typedef struct {
    uint8_t  idx;           /* pompe dans la configuration           */
    uint8_t  heads;         /* 1 ou 2                                */
    uint8_t  active;        /* tête en service                       */
    bool     fault[2];      /* défaut mémorisé jusqu'acquittement    */
    bool     out[2];
    uint32_t fault_dly[2];
    uint32_t postrun_cnt;
    uint32_t run_s;         /* marche depuis la dernière permutation */
    uint32_t idle_s;
    uint8_t  exo_step;      /* 0 = pas de dégommage, 1/2 = tête 1/2  */
    uint32_t exo_cnt;
    uint32_t hours_s[2];    /* compteurs horaires par tête [s]       */
} pump_pair_t;

#define PUMP_FAULT_DELAY_S 5u
#define PUMP_EXERCISE_IDLE_S (24u * 3600u)

void pump_pair_init(pump_pair_t *p, uint8_t idx);
/* Appel toutes les secondes. Retourne true si une tête est commandée. */
bool pump_pair_step(pump_pair_t *p, bool request);
void pump_pair_ack(pump_pair_t *p);
bool pump_pair_running(const pump_pair_t *p);
bool pump_pair_all_failed(const pump_pair_t *p);

#endif /* PUMP_PAIR_H */
