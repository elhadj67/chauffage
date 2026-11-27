/*
 * hal_platform_ra8m1.c - Heure et chien de garde de l'ECU sur RA8M1 (FSP).
 * NON COMPILÉ DANS CE DÉPÔT : instances FSP attendues g_rtc0 (r_rtc) et
 * g_wdt0 (r_wdt, ou r_iwdt pour un chien de garde indépendant de l'horloge
 * principale). Le chien de garde externe TPS3431 de la carte CPU est
 * rafraîchi en plus par une broche (WDI).
 */
#include "hal_data.h"
#include "io_hal.h"

#define WDI_PIN BSP_IO_PORT_06_PIN_00        /* à affecter avec FSP Configurator */

/* Jour julien simplifié depuis le 1er janvier 2024 (lundi) : day_count. */
static uint32_t days_since_2024(const rtc_time_t *t)
{
    int y = t->tm_year + 1900, m = t->tm_mon + 1, d = t->tm_mday;
    /* algorithme de calendrier civil -> nombre de jours */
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
    (void)R_RTC_CalendarTimeGet(&g_rtc0_ctrl, &now);
    t->day_count = days_since_2024(&now);
    t->dow = (uint8_t)((now.tm_wday + 6) % 7);    /* tm : 0 = dimanche ; ECU : 0 = lundi */
    t->hour = (uint8_t)now.tm_hour;
    t->min = (uint8_t)now.tm_min;
    t->sec = (uint8_t)now.tm_sec;
}

void hal_watchdog_kick(void)
{
    static bsp_io_level_t level = BSP_IO_LEVEL_LOW;
    (void)R_WDT_Refresh(&g_wdt0_ctrl);
    level = (level == BSP_IO_LEVEL_LOW) ? BSP_IO_LEVEL_HIGH : BSP_IO_LEVEL_LOW;
    (void)R_IOPORT_PinWrite(&g_ioport_ctrl, WDI_PIN, level);   /* TPS3431 */
}
