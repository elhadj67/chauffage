/*
 * iobus_proto.h - Protocole du bus interne CAN FD entre la CPU (maître) et
 * les modules d'E/S. Partagé par le maître (iobus.c) et le firmware des
 * modules (src/iomod).
 *
 * Identifiant CAN 11 bits : fonction (4 bits) << 7 | adresse du module (1..16).
 *
 *   IDENT_REQ   maître -> tous     (adresse 0)  demande d'identification
 *   IDENT       module -> maître   type, version, nonce module   [MAC clé appareil]
 *   CONFIG      maître -> module   nonce maître, délai de repli, modes et
 *                                  replis des voies              [MAC clé de session]
 *   CONFIG_ACK  module -> maître                                 [MAC clé de session]
 *   OUTPUT      maître -> module   sorties (sert aussi de trame de vie)
 *   INPUT       module -> maître   entrées, compteurs, forçages manuels
 *
 * Trame scellée (longueur CAN FD valide : 8..64 octets) :
 *   [0..3] compteur de fraîcheur (LE) | [4] longueur utile | [5..] charge utile
 *   | bourrage | [len-4..len-1] CMAC AES-128 tronqué à 32 bits, calculé sur
 *   identifiant (2) + longueur (1) + octets [0..len-5].
 *
 * Clés :
 *   clé appareil  = CMAC(clé maîtresse du site, "DEV" | adresse)
 *                   (injectée dans le module à l'appairage, jamais transmise)
 *   clé de session = CMAC(clé appareil, "SES" | nonce module | nonce maître)
 *   Chaque redémarrage (module ou maître) ouvre une nouvelle session : une
 *   trame enregistrée d'une session précédente est rejetée, et dans une
 *   session le compteur doit croître strictement (anti-rejeu).
 */
#ifndef IOBUS_PROTO_H
#define IOBUS_PROTO_H

#include <stdint.h>
#include <stdbool.h>
#include "aes_cmac.h"

#define IOB_MAX_MODULES   16u
#define IOB_MAX_CH        16u
#define IOB_FRAME_MAX     64u
#define IOB_MAC_LEN       4u
#define IOB_HDR_LEN       5u      /* compteur (4) + longueur utile (1) */
#define IOB_PAYLOAD_MAX   (IOB_FRAME_MAX - IOB_HDR_LEN - IOB_MAC_LEN)
#define IOB_ADDR_BROADCAST 0u

typedef enum {
    IOB_FN_IDENT_REQ  = 1,
    IOB_FN_IDENT      = 2,
    IOB_FN_CONFIG     = 3,
    IOB_FN_CONFIG_ACK = 4,
    IOB_FN_OUTPUT     = 5,
    IOB_FN_INPUT      = 6
} iob_fn_t;

#define IOB_ID(fn, addr)  ((uint16_t)(((unsigned)(fn) << 7) | ((unsigned)(addr) & 0x7Fu)))
#define IOB_ID_FN(id)     ((uint8_t)((id) >> 7))
#define IOB_ID_ADDR(id)   ((uint8_t)((id) & 0x7Fu))

/* Nature d'une voie (et des modules qui la portent). */
typedef enum { IOB_KIND_AI = 0, IOB_KIND_DI, IOB_KIND_DO, IOB_KIND_AO, IOB_KIND_COUNT } iob_kind_t;

typedef enum {
    IOB_MOD_NONE = 0,
    IOB_MOD_UI8,       /* 8 entrées universelles                    */
    IOB_MOD_DI16,      /* 16 entrées TOR / comptage                 */
    IOB_MOD_DO8R,      /* 8 relais avec forçage manuel lu           */
    IOB_MOD_AO8,       /* 8 sorties 0-10 V                          */
    IOB_MOD_DO4R,      /* 4 relais : carte de puissance du coffret  */
    IOB_MOD_AO4,       /* 4 sorties 0-10 V : idem                   */
    IOB_MOD_TYPES
} iob_mod_type_t;

/* Repli d'une sortie TOR quand la CPU se tait. */
#define IOB_FB_OFF   0u
#define IOB_FB_ON    1u
#define IOB_FB_HOLD  2u
/* Repli d'une sortie 0-10 V : 0..100 = 0,1 V, IOB_FB_AO_HOLD = maintien. */
#define IOB_FB_AO_HOLD 255u

/* Position du commutateur de forçage d'un relais (2 bits par voie). */
#define IOB_OVR_AUTO 0u
#define IOB_OVR_OFF  1u
#define IOB_OVR_ON   2u

/* État d'une entrée universelle. */
#define IOB_ST_OK    0u
#define IOB_ST_FAULT 1u    /* défaut de mesure signalé par le module */

typedef struct {
    uint16_t id;
    uint8_t  len;
    uint8_t  data[IOB_FRAME_MAX];
} iob_frame_t;

uint8_t     iob_type_channels(uint8_t type);
const char *iob_type_name(uint8_t type);
/* Nature des voies d'un type de module (IOB_KIND_COUNT si aucun). */
iob_kind_t  iob_type_kind(uint8_t type);

/* Longueur CAN FD valide (0..8, 12, 16, 20, 24, 32, 48, 64) >= n. */
uint8_t iob_dlc_len(uint8_t n);

/* Trame authentifiée. */
void iob_seal(const cmac_ctx_t *k, iob_frame_t *f, uint16_t id, uint32_t counter,
              const uint8_t *payload, uint8_t plen);
bool iob_open(const cmac_ctx_t *k, const iob_frame_t *f, uint32_t *counter,
              const uint8_t **payload, uint8_t *plen);

void iob_derive_device_key(const uint8_t master[16], uint8_t addr, uint8_t out[16]);
void iob_derive_session_key(const uint8_t dev[16], uint32_t nonce_mod, uint32_t nonce_master,
                            uint8_t out[16]);

/* Sérialisation little-endian. */
void     iob_put_u16(uint8_t *p, uint16_t v);
void     iob_put_u32(uint8_t *p, uint32_t v);
void     iob_put_f32(uint8_t *p, float v);
uint16_t iob_get_u16(const uint8_t *p);
uint32_t iob_get_u32(const uint8_t *p);
float    iob_get_f32(const uint8_t *p);

#endif /* IOBUS_PROTO_H */
