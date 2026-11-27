/*
 * metering.h - Comptage (N compteurs à impulsions : gaz, fioul, eau,
 * électricité, chaleur) et degrés-jours (DJU).
 */
#ifndef METERING_H
#define METERING_H

#include "ecu_types.h"

typedef struct {
    uint32_t last_cnt;
    double   total;          /* unité du compteur (m3, L, kWh)  */
    double   day;
    double   yday;
} meter_t;

typedef struct {
    meter_t  m[MAX_METERS];
    float    t_min;
    float    t_max;
    float    dju_total;
    float    dju_hier;
    uint32_t day;
    bool     started;
} metering_t;

void   metering_init(metering_t *mt);
void   metering_step(metering_t *mt, const ecu_time_t *now, float t_ext, bool t_ext_ok);
double metering_kwh(const metering_t *mt, uint8_t idx);

#endif /* METERING_H */
