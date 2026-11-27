/*
 * iobus_port_ra8m1.c - Plateforme du bus d'E/S sur Renesas RA8M1 (FSP).
 *
 * NON COMPILÉ DANS CE DÉPÔT : nécessite le projet e2 studio / FSP généré
 * (hal_data.h avec l'instance g_canfd0 configurée en CAN FD 500 kbit/s
 * nominal, 2 Mbit/s données, BRS activé, 1 tampon d'émission, FIFO de
 * réception avec interruption). Les noms d'API sont ceux du pilote r_canfd
 * et de l'API PSA ; à valider avec la version de FSP et de TF-M utilisées.
 *
 * Rôle :
 *  - iobus_port_send()   : émission d'une trame CAN FD (identifiant 11 bits) ;
 *  - rappel de réception : chaque trame reçue est passée à iobus_rx() depuis
 *    la tâche du bus (pas depuis l'interruption) via une file ;
 *  - iobus_port_random() : aléa matériel (TRNG du RSIP, via l'API PSA) ;
 *  - tâche 10 ms         : iobus_task(), qui cadence le cycle de 100 ms.
 * La clé du site est lue dans le stockage protégé de TF-M (iobus_init).
 */
#include "hal_data.h"            /* généré par FSP : g_canfd0_ctrl, g_canfd0_cfg */
#include "FreeRTOS.h"
#include "queue.h"
#include "task.h"
#include "psa/crypto.h"
#include "iobus.h"

#define RX_QUEUE_LEN 32

static QueueHandle_t s_rx_queue;

void iobus_port_send(const iob_frame_t *f)
{
    can_frame_t fr = {
        .id = f->id,
        .id_mode = CAN_ID_MODE_STANDARD,
        .type = CAN_FRAME_TYPE_DATA,
        .data_length_code = f->len,
        .options = CANFD_FRAME_OPTION_FD | CANFD_FRAME_OPTION_BRS,
    };
    memcpy(fr.data, f->data, f->len);
    (void)R_CANFD_Write(&g_canfd0_ctrl, CANFD_TX_BUFFER_0, &fr);
}

uint32_t iobus_port_random(void)
{
    uint32_t r = 0u;
    (void)psa_generate_random((uint8_t *)&r, sizeof(r));
    return r;
}

/* Rappel du pilote CAN FD (contexte d'interruption) : mise en file. */
void canfd0_callback(can_callback_args_t *p_args)
{
    if (p_args->event == CAN_EVENT_RX_COMPLETE) {
        iob_frame_t f;
        BaseType_t woken = pdFALSE;
        f.id = (uint16_t)p_args->frame.id;
        f.len = p_args->frame.data_length_code;
        memcpy(f.data, p_args->frame.data, f.len);
        (void)xQueueSendFromISR(s_rx_queue, &f, &woken);
        portYIELD_FROM_ISR(woken);
    }
}

/* Tâche du bus : réception et cycle d'échange. Priorité supérieure à la
 * tâche de régulation (ecu_step_1s), inférieure au Modbus. */
void iobus_thread(void *arg)
{
    (void)arg;
    s_rx_queue = xQueueCreate(RX_QUEUE_LEN, sizeof(iob_frame_t));
    (void)R_CANFD_Open(&g_canfd0_ctrl, &g_canfd0_cfg);
    TickType_t last = xTaskGetTickCount();
    for (;;) {
        iob_frame_t f;
        while (xQueueReceive(s_rx_queue, &f, 0) == pdTRUE) {
            iobus_rx(&f);
        }
        iobus_task((uint32_t)(xTaskGetTickCount() * portTICK_PERIOD_MS));
        vTaskDelayUntil(&last, pdMS_TO_TICKS(10));
    }
}
