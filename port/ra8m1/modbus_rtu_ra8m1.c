/*
 * modbus_rtu_ra8m1.c - Modbus RTU esclave sur RS485 (ADM2587E) pour RA8M1.
 * NON COMPILÉ DANS CE DÉPÔT : instances FSP attendues g_uart0 (r_sci_uart,
 * 19200 bit/s 8E1 par défaut) et g_timer_t35 (r_gpt, monocoup, période
 * 3,5 caractères = 2 ms à 19200 bit/s). La broche DE/RE du transceiver est
 * pilotée autour de l'émission.
 *
 * Fin de trame : silence de 3,5 caractères (relance du temporisateur à
 * chaque octet reçu). La trame est traitée par modbus_rtu_process() dans la
 * tâche Modbus, jamais en interruption.
 */
#include "hal_data.h"
#include "FreeRTOS.h"
#include "semphr.h"
#include "modbus.h"

#define MB_SLAVE_ADDR 1u
#define DE_PIN        BSP_IO_PORT_01_PIN_15     /* à affecter avec FSP Configurator */

static uint8_t           s_rx[MB_MAX_FRAME];
static volatile uint16_t s_rx_len;
static uint8_t           s_tx[MB_MAX_FRAME];
static SemaphoreHandle_t s_frame_sem;

/* Rappel UART (interruption) : accumulation et relance du délai t3,5. */
void uart0_callback(uart_callback_args_t *p_args)
{
    if (p_args->event == UART_EVENT_RX_CHAR) {
        if (s_rx_len < MB_MAX_FRAME) {
            s_rx[s_rx_len++] = (uint8_t)p_args->data;
        }
        (void)R_GPT_Reset(&g_timer_t35_ctrl);
        (void)R_GPT_Start(&g_timer_t35_ctrl);
    } else if (p_args->event == UART_EVENT_TX_COMPLETE) {
        (void)R_IOPORT_PinWrite(&g_ioport_ctrl, DE_PIN, BSP_IO_LEVEL_LOW);   /* réception */
    }
}

/* Rappel du temporisateur t3,5 : trame complète. */
void timer_t35_callback(timer_callback_args_t *p_args)
{
    if (p_args->event == TIMER_EVENT_CYCLE_END) {
        BaseType_t woken = pdFALSE;
        (void)R_GPT_Stop(&g_timer_t35_ctrl);
        xSemaphoreGiveFromISR(s_frame_sem, &woken);
        portYIELD_FROM_ISR(woken);
    }
}

void modbus_thread(void *arg)
{
    (void)arg;
    s_frame_sem = xSemaphoreCreateBinary();
    (void)R_SCI_UART_Open(&g_uart0_ctrl, &g_uart0_cfg);
    (void)R_GPT_Open(&g_timer_t35_ctrl, &g_timer_t35_cfg);
    for (;;) {
        (void)xSemaphoreTake(s_frame_sem, portMAX_DELAY);
        uint16_t len = s_rx_len;
        uint16_t n = modbus_rtu_process(MB_SLAVE_ADDR, s_rx, len, s_tx);
        s_rx_len = 0u;
        if (n > 0u) {
            (void)R_IOPORT_PinWrite(&g_ioport_ctrl, DE_PIN, BSP_IO_LEVEL_HIGH);   /* émission */
            (void)R_SCI_UART_Write(&g_uart0_ctrl, s_tx, n);
        }
    }
}
