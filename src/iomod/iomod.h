/*
 * iomod.h - Cœur du firmware des modules d'E/S (UI-8, DI-16, DO-8R, AO-8).
 *
 * Code portable : le même cœur tourne dans le microcontrôleur de chaque
 * module (avec ses pilotes : CAN ADS124S08, ISO1212, relais, CNA) et dans le
 * simulateur PC. Le matériel est accessible par les fonctions de iomod_hw_t.
 *
 * Comportement :
 *  - mise sous tension : sorties au repos, ou dans leur état de repli si une
 *    configuration a déjà été reçue (mémorisée en Flash sur la cible) ;
 *    trame IDENT avec un nonce aléatoire ;
 *  - session ouverte par la trame CONFIG du maître (clé de session dérivée
 *    des deux nonces), puis échange OUTPUT -> INPUT ;
 *  - trame non authentique ou rejouée : ignorée et comptée ;
 *  - plus de trame valide du maître pendant le délai de repli : chaque sortie
 *    passe dans son état de repli (arrêt, marche, maintien, valeur 0-10 V) ;
 *  - commutateur de forçage d'un relais : prioritaire, position remontée.
 */
#ifndef IOMOD_H
#define IOMOD_H

#include "iobus_proto.h"

typedef struct {
    float    (*read_ai)(void *ctx, uint8_t ch, uint8_t mode, uint8_t *status);
    bool     (*read_di)(void *ctx, uint8_t ch);
    uint32_t (*read_count)(void *ctx, uint8_t ch);       /* comptage matériel */
    void     (*write_do)(void *ctx, uint8_t ch, bool on);
    void     (*write_ao)(void *ctx, uint8_t ch, uint16_t mv);
    uint8_t  (*read_override)(void *ctx, uint8_t ch);    /* IOB_OVR_*          */
    void     (*send)(void *ctx, const iob_frame_t *f);
    uint32_t (*random)(void *ctx);                        /* TRNG sur la cible  */
} iomod_hw_t;

#define IOMOD_DEFAULT_TIMEOUT_MS 2000u

typedef struct {
    uint8_t  addr;
    uint8_t  type;
    uint8_t  n_ch;
    uint8_t  fw_major;
    uint8_t  fw_minor;
    uint32_t serial;

    cmac_ctx_t dev;            /* clé appareil (injectée à l'appairage) */
    uint8_t    dev_key[16];
    cmac_ctx_t ses;            /* clé de session                         */
    bool       nonce_valid;
    bool       session;
    uint32_t   nonce_mod;
    uint32_t   tx_cnt;
    uint32_t   rx_cnt;

    uint32_t ms_since_rx;
    uint32_t timeout_ms;
    bool     fallback;
    bool     cfg_valid;        /* replis connus (mémorisés)              */
    uint8_t  mode[IOB_MAX_CH];
    uint8_t  fb[IOB_MAX_CH];

    uint16_t do_cmd;           /* bits commandés par le maître           */
    uint16_t ao_cmd[IOB_MAX_CH];
    uint16_t do_out;           /* état réel des relais (après forçage)   */

    uint32_t n_rx_ok;
    uint32_t n_rej_mac;
    uint32_t n_rej_replay;

    const iomod_hw_t *hw;
    void             *ctx;
} iomod_t;

void iomod_init(iomod_t *m, uint8_t addr, uint8_t type, const uint8_t dev_key[16],
                const iomod_hw_t *hw, void *ctx);
void iomod_boot(iomod_t *m);
void iomod_rx(iomod_t *m, const iob_frame_t *f);
void iomod_tick(iomod_t *m, uint32_t ms);

#endif /* IOMOD_H */
