/*
 * ecu_start_ra8d1.c - Démarrage de l'ECU sur la carte CPU RA8D1.
 *
 * ecu_main_thread() est appelée par new_thread0_entry() du projet FSP (voir
 * port/ra8d1/new_thread0_entry_projet.c). La tâche « new_thread0 » (priorité 1) ouvre les pilotes,
 * crée les tâches de l'ECU en allocation statique (FreeRTOS est configuré
 * sans allocation dynamique), puis surveille la coupure d'alimentation.
 *
 *   iobus   priorité 4, 10 ms  : bus CAN FD des E/S (coffret + extension)
 *   modbus  priorité 3         : Modbus RTU esclave (GTB)
 *   ecu     priorité 2, 1 s    : régulation ecu_step_1s()
 */
#include "hal_data.h"
#include "FreeRTOS.h"
#include "task.h"
#include "port_ra8d1.h"
#include "io_hal.h"
#include "iobus.h"
#include "ecu.h"
#include "params.h"
#include "sites.h"


#define STACK_IOBUS  (2048u / sizeof(StackType_t))
#define STACK_MODBUS (2048u / sizeof(StackType_t))
#define STACK_ECU    (8192u / sizeof(StackType_t))

static StaticTask_t s_iobus_tcb, s_modbus_tcb, s_ecu_tcb;
static StackType_t  s_iobus_stack[STACK_IOBUS];
static StackType_t  s_modbus_stack[STACK_MODBUS];
static StackType_t  s_ecu_stack[STACK_ECU];

static void ecu_thread(void *arg)
{
    (void)arg;
    TickType_t last = xTaskGetTickCount();
    for (;;) {
        ecu_step_1s();
        vTaskDelayUntil(&last, pdMS_TO_TICKS(1000));
    }
}

void ecu_main_thread(void *arg)
{
    (void)arg;

    (void)R_RTC_Open(&g_rtc_ctrl, &g_rtc_cfg);
    (void)R_WDT_Open(&g_wdt_ctrl, &g_wdt_cfg);

    /* PHY Ethernet KSZ8091RNB : RST# (P313, sortie basse à la mise sous tension, rappel 10k vers 0 V)
     * relâché au moins 10 ms après la stabilisation de VDDIO / VDDA_3.3 (tSR, DS00002275C tableau 7-10).
     * Les broches de configuration (CONFIG0 = 1 : RMII, PHYAD = 1) sont lues à ce front montant. */
    vTaskDelay(pdMS_TO_TICKS(20));
    (void)R_IOPORT_PinWrite(&g_ioport_ctrl, BSP_IO_PORT_03_PIN_13, BSP_IO_LEVEL_HIGH);

    /* Configuration de l'installation, avant le démarrage du bus */
    hal_init();
    {
        iob_plan_t base;               /* coffret : E/S intégrées @1..@6, extension au-delà */
        iobus_plan_box(&base);
        iobus_set_base(&base);
    }
    params_set_defaults(&g_par);
    site_transvaal(&g_inst);           /* maquette : configuration compilée */
    (void)ecu_init();                  /* en cas d'échec, l'ECU reste en repli */

    (void)xTaskCreateStatic(iobus_thread, "iobus", STACK_IOBUS, NULL, 4, s_iobus_stack, &s_iobus_tcb);
    (void)xTaskCreateStatic(modbus_thread, "modbus", STACK_MODBUS, NULL, 3, s_modbus_stack, &s_modbus_tcb);
    (void)xTaskCreateStatic(ecu_thread, "ecu", STACK_ECU, NULL, 2, s_ecu_stack, &s_ecu_tcb);

    for (;;) {
        if (g_coupure_alim) {
            /* TODO : sauvegarde de l'état en FRAM (g_spi_fram) */
            g_coupure_alim = false;
        }
        vTaskDelay(pdMS_TO_TICKS(10));
    }
}
