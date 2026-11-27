/*
 * iobus.h - Maître du bus d'E/S CAN FD (côté CPU).
 *
 *  - plan des modules : automatique à partir du nombre de voies de
 *    l'installation (UI-8 pour les AI, DI-16, DO-8R, AO-8), ou imposé ;
 *  - répartition des voies : la voie k d'un type va au (k / n)-ième module de
 *    ce type, sur sa borne k % n (plan de câblage) ;
 *  - session authentifiée par module, cycle d'échange OUTPUT -> INPUT,
 *    caches des entrées et des sorties, extension des compteurs 16 -> 32 bits ;
 *  - détection des modules absents, du mauvais type, des redémarrages ;
 *  - téléchargement des modes des voies et des états de repli.
 *
 * Intégration : iobus_task() est appelée périodiquement (10 ms sur la cible),
 * iobus_rx() pour chaque trame reçue. La plateforme fournit
 * iobus_port_send() et iobus_port_random().
 */
#ifndef IOBUS_H
#define IOBUS_H

#include "iobus_proto.h"
#include "ecu_types.h"

typedef enum {
    IOB_MST_ABSENT = 0,     /* pas de réponse                     */
    IOB_MST_CONFIG,         /* identifié, configuration en cours  */
    IOB_MST_ONLINE          /* session ouverte, échange cyclique  */
} iob_mstate_t;

typedef struct {
    uint8_t addr;
    uint8_t type;
} iob_plan_entry_t;

typedef struct {
    uint8_t          n;
    iob_plan_entry_t mod[IOB_MAX_MODULES];
} iob_plan_t;

typedef struct {
    uint8_t  addr;
    uint8_t  type;
    uint8_t  n_ch;
    uint8_t  state;              /* iob_mstate_t                       */
    bool     type_error;         /* module présent mais d'un autre type */
    uint8_t  dev_key[16];
    cmac_ctx_t dev;
    cmac_ctx_t ses;
    uint32_t nonce_mod;
    uint32_t nonce_m;
    uint32_t tx_cnt;
    uint32_t rx_cnt;
    uint32_t last_rx_ms;
    uint32_t cfg_sent_ms;
    uint8_t  mode[IOB_MAX_CH];
    uint8_t  fb[IOB_MAX_CH];
    /* entrées */
    float    ai[IOB_MAX_CH];
    uint8_t  ai_st[IOB_MAX_CH];
    uint16_t di_bits;
    uint16_t cnt_raw[IOB_MAX_CH];
    uint32_t cnt_ext[IOB_MAX_CH];
    bool     cnt_init;
    uint16_t do_state;           /* état réel des relais               */
    uint16_t override;           /* forçages manuels (2 bits / voie)   */
    /* sorties */
    uint16_t do_cmd;
    uint16_t ao_mv[IOB_MAX_CH];
    /* identification et diagnostic */
    uint8_t  fw_major;
    uint8_t  fw_minor;
    uint32_t serial;
    uint32_t n_online;
    uint32_t n_offline;
    uint32_t n_rej_mac;
    uint32_t n_rej_replay;
    uint32_t n_rx;
} iob_mod_t;

typedef struct {
    uint8_t mod;     /* index dans le plan (NO_OBJ = non affectée) */
    uint8_t local;   /* borne du module                             */
} iob_slot_t;

typedef struct {
    iob_plan_t plan;
    iob_mod_t  mod[IOB_MAX_MODULES];
    iob_slot_t slot_ai[MAX_AI];
    iob_slot_t slot_di[MAX_DI];
    iob_slot_t slot_do[MAX_DO];
    iob_slot_t slot_ao[MAX_AO];
    uint8_t    site_key[16];
    uint32_t   now_ms;
    uint32_t   cycle_ms;         /* période d'échange (100 ms sur la cible) */
    uint32_t   last_cycle_ms;
    uint32_t   last_req_ms;
    uint32_t   offline_ms;       /* module déclaré absent après ce délai    */
    uint8_t    mod_timeout_100ms;/* délai de repli téléchargé aux modules   */
    bool       configured;
    bool       started;
    uint32_t   n_tx;
    uint32_t   n_frames_cycle;   /* trames du dernier cycle (charge du bus) */
    uint32_t   bits_cycle;
} iobus_t;

extern iobus_t g_iobus;

void iobus_init(const uint8_t site_key[16]);
void iobus_set_timing(uint32_t cycle_ms, uint32_t offline_ms, uint8_t mod_timeout_100ms);

/* Plan automatique : nombre minimal de modules pour les voies de g_inst. */
void iobus_plan_auto(iob_plan_t *plan);
/* Complète un plan (ex. E/S du coffret) par les modules d'extension
 * nécessaires, aux adresses suivant la plus haute du plan. */
void iobus_plan_extend(iob_plan_t *plan);
/* E/S intégrées du coffret : 2 x UI-8, DI-16, DO-8R, DO-4R, AO-4 (adresses
 * 1 à 6) = 16 entrées universelles, 16 TOR, 12 relais, 4 sorties 0-10 V. */
#define IOB_BOX_MODULES 6u
void iobus_plan_box(iob_plan_t *plan);
/* Applique un plan, répartit les voies, calcule modes et replis. */
bool iobus_configure(const iob_plan_t *plan, char *err, size_t err_len);
/* Redémarrage du maître : tous les modules repassent par l'identification. */
void iobus_restart(void);

void iobus_task(uint32_t now_ms);
void iobus_rx(const iob_frame_t *f);

const iob_mod_t *iobus_module(uint8_t idx);
/* Voie de l'installation reliée à la borne local du module idx (plan de câblage). */
bool iobus_channel_of(uint8_t idx, uint8_t local, iob_kind_t kind, uint8_t *ch);
/* Charge du bus estimée [%] pour un cycle de cycle_ms à 500 kbit/s / 2 Mbit/s. */
float iobus_load_pct(uint32_t cycle_ms);

/* Politique de repli (iobus_fallback.c) : état de chaque sortie de
 * l'installation quand la CPU se tait (chauffage de secours). */
void iobus_fallback_policy(uint8_t fb_do[MAX_DO], uint8_t fb_ao[MAX_AO]);

/* io_hal_iobus.c : plan imposé par le site (sinon automatique), erreur.
 * iobus_set_base() déclare les E/S intégrées du produit (coffret) : le plan
 * automatique les complète alors par des modules d'extension. */
void        iobus_set_plan(const iob_plan_t *plan);
void        iobus_set_base(const iob_plan_t *base);
const char *iobus_config_error(void);

/* À fournir par la plateforme (pilote CAN FD, TRNG). iobus_port_configure()
 * est appelée une fois le plan appliqué (définition faible par défaut). */
void     iobus_port_send(const iob_frame_t *f);
uint32_t iobus_port_random(void);
void     iobus_port_configure(void);

#endif /* IOBUS_H */
