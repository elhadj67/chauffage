/*
 * main_ra8m1.c - Démarrage de l'ECU sur RA8M1 (carte CPU, ou EK-RA8M1 pour
 * la maquette). NON COMPILÉ DANS CE DÉPÔT : projet e2 studio / FSP avec
 * FreeRTOS (voir port/ra8m1/README_FSP.md).
 *
 * Tâches :
 *   iobus   (priorité 4, 10 ms) : bus CAN FD des modules d'E/S
 *   modbus  (priorité 3)        : Modbus RTU esclave (GTB)
 *   ecu     (priorité 2, 1 s)   : régulation ecu_step_1s()
 * La configuration du site est construite par une fonction de cfg/ (phase
 * maquette), puis relue en FRAM une fois l'outil de mise en service réalisé.
 */
#include "hal_data.h"
#include "FreeRTOS.h"
#include "task.h"
#include "io_hal.h"
#include "iobus.h"
#include "ecu.h"
#include "params.h"
#include "sites.h"

void iobus_thread(void *arg);
void modbus_thread(void *arg);

static void ecu_thread(void *arg)
{
    (void)arg;
    hal_init();
    {
        iob_plan_t base;               /* coffret : E/S intégrées @1..@6, extension au-delà */
        iobus_plan_box(&base);
        iobus_set_base(&base);
    }
    params_set_defaults(&g_par);
    site_transvaal(&g_inst);           /* maquette : configuration compilée */
    if (!ecu_init()) {
        /* configuration incohérente : l'ECU reste en repli (sorties au repos,
         * défaut général) ; la cause est lisible par la console de service */
    }
    TickType_t last = xTaskGetTickCount();
    for (;;) {
        ecu_step_1s();
        vTaskDelayUntil(&last, pdMS_TO_TICKS(1000));
    }
}

void hal_entry(void)                  /* point d'entrée FSP */
{
    (void)R_RTC_Open(&g_rtc0_ctrl, &g_rtc0_cfg);
    (void)R_WDT_Open(&g_wdt0_ctrl, &g_wdt0_cfg);
    (void)xTaskCreate(iobus_thread, "iobus", 1024, NULL, 4, NULL);
    (void)xTaskCreate(modbus_thread, "modbus", 1024, NULL, 3, NULL);
    (void)xTaskCreate(ecu_thread, "ecu", 4096, NULL, 2, NULL);
    vTaskStartScheduler();
}
