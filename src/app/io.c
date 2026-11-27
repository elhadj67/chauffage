/*
 * io.c - Polarité des entrées et protection des voies absentes.
 *
 * Les chaînes de sécurité sont câblées en contact NF (à manque de tension) :
 * un fil coupé est vu comme un défaut.
 */
#include "io.h"
#include "io_hal.h"
#include "installation.h"

bool io_di_active(uint8_t ch)
{
    if (ch == NO_CH || ch >= g_inst.n_di) {
        return false;
    }
    return hal_di_read(ch) != g_inst.di[ch].nf;
}

void io_do(uint8_t ch, bool on)
{
    if (ch != NO_CH && ch < g_inst.n_do) {
        hal_do_write(ch, on);
    }
}

void io_ao(uint8_t ch, float volts)
{
    if (ch != NO_CH && ch < g_inst.n_ao) {
        hal_ao_write(ch, (volts < 0.0f) ? 0.0f : ((volts > 10.0f) ? 10.0f : volts));
    }
}
