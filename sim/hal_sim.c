/*
 * hal_sim.c - E/S directes du simulateur : l'ECU lit et écrit directement
 * l'image des bornes (sans modules d'E/S).
 */
#include "io_hal.h"
#include "hal_sim.h"
#include <stdio.h>
#include <string.h>

void hal_init(void)
{
    memset(&g_sim_io, 0, sizeof(g_sim_io));
}

void hal_configure(void) { }

float hal_ai_read(uint8_t ch)              { return (ch < MAX_AI) ? g_sim_io.ai[ch] : 0.0f; }
bool hal_di_read(uint8_t ch)               { return (ch < MAX_DI) && g_sim_io.di[ch]; }
uint32_t hal_pulse_count(uint8_t ch)       { return (ch < MAX_DI) ? g_sim_io.pulses[ch] : 0u; }
int8_t hal_do_override(uint8_t ch)         { (void)ch; return -1; }
uint8_t hal_io_module_count(void)          { return 0u; }
bool hal_io_module_ok(uint8_t idx)         { (void)idx; return true; }

void hal_io_module_name(uint8_t idx, char *buf, size_t len)
{
    snprintf(buf, len, "direct %u", idx);
}

void hal_do_write(uint8_t ch, bool on)
{
    if (ch < MAX_DO) {
        g_sim_io.dout[ch] = on;
    }
}

void hal_ao_write(uint8_t ch, float volts)
{
    if (ch < MAX_AO) {
        g_sim_io.ao[ch] = volts;
    }
}
