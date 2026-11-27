/*
 * ecu_util.h - Petites fonctions utilitaires (tâche cyclique 1 s).
 */
#ifndef ECU_UTIL_H
#define ECU_UTIL_H

#include <stdint.h>
#include <stdbool.h>

static inline float clampf(float v, float lo, float hi)
{
    return (v < lo) ? lo : ((v > hi) ? hi : v);
}

static inline float maxf(float a, float b) { return (a > b) ? a : b; }
static inline float minf(float a, float b) { return (a < b) ? a : b; }

/* Temporisation à l'enclenchement, appelée toutes les secondes. */
static inline bool ton(uint32_t *cnt, bool in, uint32_t delay_s)
{
    if (!in) {
        *cnt = 0u;
        return false;
    }
    if (*cnt < delay_s) {
        (*cnt)++;
    }
    return *cnt >= delay_s;
}

/* Filtre passe-bas du premier ordre. */
static inline float lowpass(float y, float x, float dt, float tau)
{
    if (tau <= dt) {
        return x;
    }
    return y + (x - y) * dt / tau;
}

#endif /* ECU_UTIL_H */
