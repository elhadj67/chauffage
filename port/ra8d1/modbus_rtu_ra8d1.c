/*
 * modbus_rtu_ra8d1.c - Modbus RTU esclave (GTB) sur la carte CPU RA8D1.
 *
 * Instance FSP : g_uart_gtb (r_sci_b_uart, SCI2, 19 200 bit/s 8E1, ligne DE
 * du RS-485 pilotée par le matériel SCI_B sur PA05, rappel uart_gtb_callback).
 * Aucune broche DE n'est donc gérée ici.
 *
 * Fin de trame : silence de 3,5 caractères (1,8 ms à 19 200 bit/s). La date
 * du dernier octet reçu est notée en interruption ; la tâche Modbus scrute
 * toutes les 1 ms et traite la trame après 2 ms de silence. Une version plus
 * fine utilisera un temporisateur GPT monocoup (réserve : GPT2 à GPT13).
 */
#include <string.h>
#include "hal_data.h"
#include "FreeRTOS.h"
#include "task.h"
#include "modbus.h"
#include "port_ra8d1.h"

#define MB_SLAVE_ADDR   1u
#define MB_T35_TICKS    2u                     /* 3,5 caractères arrondis à 2 ms */

static uint8_t           s_rx[MB_MAX_FRAME];
static volatile uint16_t s_rx_len;
static volatile TickType_t s_last_rx;
static uint8_t           s_req[MB_MAX_FRAME];
static uint8_t           s_tx[MB_MAX_FRAME];

/* Rappel UART (interruption) : accumulation des octets reçus. */
void uart_gtb_callback(uart_callback_args_t *p_args)
{
    if (p_args->event == UART_EVENT_RX_CHAR) {
        if (s_rx_len < MB_MAX_FRAME) {
            s_rx[s_rx_len++] = (uint8_t)p_args->data;
        }
        s_last_rx = xTaskGetTickCountFromISR();
    }
}

void modbus_thread(void *arg)
{
    (void)arg;
    (void)R_SCI_B_UART_Open(&g_uart_gtb_ctrl, &g_uart_gtb_cfg);
    for (;;) {
        vTaskDelay(1);
        uint16_t len = 0u;
        taskENTER_CRITICAL();
        if (s_rx_len > 0u && (xTaskGetTickCount() - s_last_rx) >= MB_T35_TICKS) {
            len = s_rx_len;
            memcpy(s_req, s_rx, len);
            s_rx_len = 0u;
        }
        taskEXIT_CRITICAL();
        if (len > 0u) {
            uint16_t n = modbus_rtu_process(MB_SLAVE_ADDR, s_req, len, s_tx);
            if (n > 0u) {
                (void)R_SCI_B_UART_Write(&g_uart_gtb_ctrl, s_tx, n);   /* DE automatique */
            }
        }
    }
}
