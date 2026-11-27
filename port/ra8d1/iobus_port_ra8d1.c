/*
 * iobus_port_ra8d1.c - Plateforme du bus d'E/S sur la carte CPU RA8D1 (FSP 6.6.0).
 *
 * Instance FSP : g_canfd0 (r_canfdlite, canal 0, 500 kbit/s / 2 Mbit/s,
 * rappel canfd0_callback), voir port/ra8d1/fsp_ra8d1. Le CAN FD « Lite » du
 * RA8D1 garde l'API R_CANFD_*.
 *
 *  - iobus_port_send()   : émission d'une trame CAN FD (identifiant 11 bits) ;
 *  - canfd0_callback()   : réception en interruption, mise en file ;
 *  - iobus_thread()      : tâche du bus (10 ms) : iobus_rx() puis iobus_task() ;
 *  - iobus_port_random() : aléa des nonces de session.
 *
 * ALÉA PROVISOIRE : tant que le module PSA Crypto (rm_psa_crypto, TRNG du
 * RSIP) n'est pas ajouté au projet FSP, l'aléa est tiré d'un mélange de
 * l'identifiant unique de la puce, du compteur de cycles et de l'instant de
 * chaque appel. Il suffit à rendre les nonces différents d'une session à
 * l'autre, mais n'est pas un aléa cryptographique : à remplacer par
 * psa_generate_random() avant toute mise en service.
 */
#include <string.h>
#include "hal_data.h"
#include "FreeRTOS.h"
#include "queue.h"
#include "task.h"
#include "iobus.h"
#include "port_ra8d1.h"

#define RX_QUEUE_LEN 32u

static QueueHandle_t s_rx_queue;
static StaticQueue_t s_rx_queue_buf;
static uint8_t       s_rx_queue_mem[RX_QUEUE_LEN * sizeof(iob_frame_t)];

/* Filtre d'acceptation du canal 0 (exigé par le pilote) : toutes les trames
 * de données à identifiant standard vont dans la FIFO de réception 0 ; le tri
 * par fonction et par adresse est fait par le protocole (iobus_rx). Les règles
 * suivantes restent nulles. */
const canfd_afl_entry_t p_canfd0_afl[CANFD_CFG_AFL_CH0_RULE_NUM] = {
    {
        .id = { .id = 0u, .frame_type = CAN_FRAME_TYPE_DATA, .id_mode = CAN_ID_MODE_STANDARD },
        .mask = { .mask_id = 0u, .mask_frame_type = 1u, .mask_id_mode = 1u },
        .destination = { .minimum_dlc = CANFD_MINIMUM_DLC_0, .rx_buffer = CANFD_RX_MB_NONE,
                         .fifo_select_flags = CANFD_RX_FIFO_0 },
    },
};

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
    static uint32_t s_state;
    if (s_state == 0u) {
        const bsp_unique_id_t *uid = R_BSP_UniqueIdGet();
        s_state = uid->unique_id_words[0] ^ uid->unique_id_words[1] ^ uid->unique_id_words[2] ^
                  uid->unique_id_words[3] ^ 0x9E3779B9u;
        CoreDebug->DEMCR |= CoreDebug_DEMCR_TRCENA_Msk;     /* compteur de cycles DWT */
        DWT->CTRL |= DWT_CTRL_CYCCNTENA_Msk;
    }
    s_state ^= DWT->CYCCNT;                                  /* gigue de l'instant d'appel */
    s_state ^= s_state << 13;                                /* xorshift32 */
    s_state ^= s_state >> 17;
    s_state ^= s_state << 5;
    return s_state;
}

/* Rappel du pilote CAN FD (contexte d'interruption) : mise en file. */
void canfd0_callback(can_callback_args_t *p_args)
{
    if (p_args->event == CAN_EVENT_RX_COMPLETE && s_rx_queue != NULL) {
        iob_frame_t f;
        BaseType_t woken = pdFALSE;
        f.id = (uint16_t)p_args->frame.id;
        f.len = p_args->frame.data_length_code;
        memcpy(f.data, p_args->frame.data, f.len);
        (void)xQueueSendFromISR(s_rx_queue, &f, &woken);
        portYIELD_FROM_ISR(woken);
    }
}

/* Tâche du bus : réception et cycle d'échange (priorité au-dessus de la
 * régulation, au-dessous du Modbus). */
void iobus_thread(void *arg)
{
    (void)arg;
    s_rx_queue = xQueueCreateStatic(RX_QUEUE_LEN, sizeof(iob_frame_t), s_rx_queue_mem, &s_rx_queue_buf);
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
