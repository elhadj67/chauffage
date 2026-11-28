/*
 * hal_platform_ra8d1.c - Heure et chien de garde de l'ECU sur la carte CPU RA8D1.
 *
 * Instances FSP : g_rtc (r_rtc) et g_wdt (r_wdt). Le chien de garde externe
 * TPS3431 de la carte est rafraîchi en plus par sa broche WDI (P204, voir
 * hw/BROCHAGE_RA8D1.md).
 */
#include "hal_data.h"
#include "io_hal.h"

#define WDI_PIN      BSP_IO_PORT_02_PIN_04   /* TPS3431 WDI  */
#define WDT_SET1_PIN BSP_IO_PORT_04_PIN_08   /* TPS3431 SET1 : 0 = chien de garde désactivé (rappel 10 k vers 0 V) */

/* Nombre de jours depuis le 1er janvier 2024 (lundi). */
static uint32_t days_since_2024(const rtc_time_t *t)
{
    int y = t->tm_year + 1900, m = t->tm_mon + 1, d = t->tm_mday;
    y -= (m <= 2);
    int era = (y >= 0 ? y : y - 399) / 400;
    unsigned yoe = (unsigned)(y - era * 400);
    unsigned doy = (unsigned)((153 * (m + (m > 2 ? -3 : 9)) + 2) / 5 + d - 1);
    unsigned doe = yoe * 365u + yoe / 4u - yoe / 100u + doy;
    long days = (long)era * 146097L + (long)doe - 719468L;     /* depuis 1970-01-01 */
    return (uint32_t)(days - 19723L);                           /* 2024-01-01        */
}

void hal_get_time(ecu_time_t *t)
{
    rtc_time_t now;
    (void)R_RTC_CalendarTimeGet(&g_rtc_ctrl, &now);
    t->day_count = days_since_2024(&now);
    t->dow = (uint8_t)((now.tm_wday + 6) % 7);    /* tm : 0 = dimanche ; ECU : 0 = lundi */
    t->hour = (uint8_t)now.tm_hour;
    t->min = (uint8_t)now.tm_min;
    t->sec = (uint8_t)now.tm_sec;
}

/*
 * Appelée chaque seconde par ecu_step_1s(). Le TPS3431 (CWD non connecté, SET1 = 1)
 * exige un front DESCENDANT sur WDI avant tWD(min) = 1,36 s (fiche SNVSB66A,
 * tableau 8-1) : on émet donc une impulsion complète haut puis bas à chaque appel
 * (largeur mini 50 ns). Une simple bascule ne donnerait qu'un front toutes les 2 s.
 */
void hal_watchdog_kick(void)
{
    /* Le TPS3431 n'est armé qu'au premier rafraîchissement (SET1 = 1) : le démarrage
     * (SDRAM, écran…) et le débogage à l'arrêt ne le déclenchent pas. Après un reset,
     * P408 repasse en entrée et le rappel vers 0 V le désarme. */
    (void)R_IOPORT_PinWrite(&g_ioport_ctrl, WDT_SET1_PIN, BSP_IO_LEVEL_HIGH);
    (void)R_WDT_Refresh(&g_wdt_ctrl);
    (void)R_IOPORT_PinWrite(&g_ioport_ctrl, WDI_PIN, BSP_IO_LEVEL_HIGH);   /* TPS3431 */
    R_BSP_SoftwareDelay(1u, BSP_DELAY_UNITS_MICROSECONDS);
    (void)R_IOPORT_PinWrite(&g_ioport_ctrl, WDI_PIN, BSP_IO_LEVEL_LOW);
}
