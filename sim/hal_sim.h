/*
 * hal_sim.h - Image des E/S partagée entre le simulateur et la HAL PC.
 */
#ifndef HAL_SIM_H
#define HAL_SIM_H

#include "ecu_types.h"

typedef struct {
    float      ai[MAX_AI];         /* ohm / mA / V   */
    bool       di[MAX_DI];         /* niveau contact */
    uint32_t   pulses[MAX_DI];
    bool       dout[MAX_DO];
    float      ao[MAX_AO];
    ecu_time_t now;
    uint32_t   wdg_kicks;
} sim_io_t;

extern sim_io_t g_sim_io;

#endif /* HAL_SIM_H */
