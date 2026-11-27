/*
 * hal_sim_common.c - Partie commune des HAL du simulateur : image des bornes
 * (g_sim_io, écrite et lue par le modèle thermique), heure, chien de garde.
 */
#include "io_hal.h"
#include "hal_sim.h"

sim_io_t g_sim_io;

void hal_get_time(ecu_time_t *t)  { *t = g_sim_io.now; }
void hal_watchdog_kick(void)      { g_sim_io.wdg_kicks++; }
