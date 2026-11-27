/*
 * sensors.h - Acquisition de toutes les voies analogiques déclarées :
 * conversion selon le type (Pt1000, Pt100, CTN, 4-20 mA, 0-10 V),
 * filtrage, détection de coupure ou court-circuit.
 */
#ifndef SENSORS_H
#define SENSORS_H

#include "ecu_types.h"

void  sensors_init(void);
void  sensors_update(float dt);
float sensor_val(uint8_t ch);      /* valeur filtrée (°C, bar, m3/h...)  */
bool  sensor_ok(uint8_t ch);       /* false si absente ou en défaut       */

float pt1000_to_celsius(float r_ohm);
float celsius_to_pt1000(float t);  /* IEC 60751, utile aux tests/sim */
float ntc10k_to_celsius(float r_ohm);
float celsius_to_ntc10k(float t);

#endif /* SENSORS_H */
