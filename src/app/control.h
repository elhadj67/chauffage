/*
 * control.h - Briques de régulation : PI, courbe de chauffe, programme horaire.
 */
#ifndef CONTROL_H
#define CONTROL_H

#include "ecu_types.h"
#include "params.h"

/* ---- Régulateur PI avec anti-emballement (clamping) ---- */
typedef struct {
    float kp;       /* gain [sortie/K]      */
    float ti;       /* temps intégral [s]   */
    float out_min;
    float out_max;
    float integ;
    float out;
} pi_t;

void  pi_init(pi_t *pi, float kp, float ti, float out_min, float out_max);
void  pi_reset(pi_t *pi, float out);
float pi_step(pi_t *pi, float err, float dt);

/* ---- Courbe de chauffe (interpolation linéaire, bornée aux extrémités) ---- */
float hc_eval(const heating_curve_t *c, float t_ext);

/* ---- Programme hebdomadaire ---- */
typedef struct {
    uint16_t start_min;   /* minutes depuis 00:00                 */
    uint16_t end_min;     /* exclu ; end <= start = plage vide    */
} sched_period_t;

typedef struct {
    sched_period_t day[7][SCHED_MAX_PERIODS];
} sched_week_t;

bool sched_active(const sched_week_t *w, uint8_t dow, uint16_t minute);
/* Construction : plage period des jours du masque (bit 0 = lundi) en minutes. */
#define SCHED_SEMAINE  0x1Fu
#define SCHED_WEEKEND  0x60u
#define SCHED_TOUS     0x7Fu
void sched_set(sched_week_t *w, uint8_t day_mask, uint8_t period, uint16_t start, uint16_t end);
/* Actif maintenant ou dans moins de ahead_min minutes (optimiseur de relance). */
bool sched_active_ahead(const sched_week_t *w, const ecu_time_t *t, uint16_t ahead_min);

#endif /* CONTROL_H */
