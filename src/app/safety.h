/*
 * safety.h - Entrées de sécurité (manque d'eau, arrêt d'urgence, détection
 * gaz, thermostat de sécurité...) avec leur action, et surveillance des
 * pressions réseau.
 */
#ifndef SAFETY_H
#define SAFETY_H

#include "ecu_types.h"

typedef struct {
    bool     inhibit_gen[MAX_GENS];   /* générateurs coupés */
    uint32_t dly_pmin[MAX_PRESS];
    uint32_t dly_pmax[MAX_PRESS];
    uint32_t dly_alarm[MAX_SAFETY];
} safety_t;

void safety_init(safety_t *s);
void safety_step(safety_t *s);

#endif /* SAFETY_H */
