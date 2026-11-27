/*
 * iobus_proto.c - Fonctions communes du protocole du bus d'E/S.
 */
#include "iobus_proto.h"
#include <string.h>

static const uint8_t s_channels[IOB_MOD_TYPES] = { 0u, 8u, 16u, 8u, 8u, 4u, 4u };
static const char *const s_names[IOB_MOD_TYPES] = { "-", "UI-8", "DI-16", "DO-8R", "AO-8",
                                                    "DO-4R", "AO-4" };
static const uint8_t s_kinds[IOB_MOD_TYPES] = { IOB_KIND_COUNT, IOB_KIND_AI, IOB_KIND_DI,
                                                IOB_KIND_DO, IOB_KIND_AO, IOB_KIND_DO, IOB_KIND_AO };

uint8_t iob_type_channels(uint8_t type)
{
    return (type < IOB_MOD_TYPES) ? s_channels[type] : 0u;
}

const char *iob_type_name(uint8_t type)
{
    return (type < IOB_MOD_TYPES) ? s_names[type] : "?";
}

iob_kind_t iob_type_kind(uint8_t type)
{
    return (type < IOB_MOD_TYPES) ? (iob_kind_t)s_kinds[type] : IOB_KIND_COUNT;
}

uint8_t iob_dlc_len(uint8_t n)
{
    static const uint8_t lens[] = { 8u, 12u, 16u, 20u, 24u, 32u, 48u, 64u };
    for (unsigned i = 0u; i < sizeof(lens); i++) {
        if (n <= lens[i]) {
            return lens[i];
        }
    }
    return 0u;    /* trop long */
}

void iob_put_u16(uint8_t *p, uint16_t v)
{
    p[0] = (uint8_t)(v & 0xFFu);
    p[1] = (uint8_t)(v >> 8);
}

void iob_put_u32(uint8_t *p, uint32_t v)
{
    for (unsigned i = 0u; i < 4u; i++) {
        p[i] = (uint8_t)((v >> (8u * i)) & 0xFFu);
    }
}

void iob_put_f32(uint8_t *p, float v)
{
    uint32_t u;
    memcpy(&u, &v, 4);
    iob_put_u32(p, u);
}

uint16_t iob_get_u16(const uint8_t *p)
{
    return (uint16_t)(p[0] | ((uint16_t)p[1] << 8));
}

uint32_t iob_get_u32(const uint8_t *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

float iob_get_f32(const uint8_t *p)
{
    uint32_t u = iob_get_u32(p);
    float v;
    memcpy(&v, &u, 4);
    return v;
}

/* CMAC sur identifiant + longueur + octets [0..len-5], tronqué à 32 bits. */
static void frame_mac(const cmac_ctx_t *k, const iob_frame_t *f, uint8_t mac[IOB_MAC_LEN])
{
    uint8_t buf[3u + IOB_FRAME_MAX];
    uint8_t full[16];
    uint8_t n = (uint8_t)(f->len - IOB_MAC_LEN);

    iob_put_u16(buf, f->id);
    buf[2] = f->len;
    memcpy(&buf[3], f->data, n);
    cmac_compute(k, buf, (size_t)n + 3u, full);
    memcpy(mac, full, IOB_MAC_LEN);
}

void iob_seal(const cmac_ctx_t *k, iob_frame_t *f, uint16_t id, uint32_t counter,
              const uint8_t *payload, uint8_t plen)
{
    if (plen > IOB_PAYLOAD_MAX) {
        plen = IOB_PAYLOAD_MAX;
    }
    memset(f, 0, sizeof(*f));
    f->id = id;
    f->len = iob_dlc_len((uint8_t)(IOB_HDR_LEN + plen + IOB_MAC_LEN));
    iob_put_u32(f->data, counter);
    f->data[4] = plen;
    if (plen > 0u) {
        memcpy(&f->data[IOB_HDR_LEN], payload, plen);
    }
    frame_mac(k, f, &f->data[f->len - IOB_MAC_LEN]);
}

bool iob_open(const cmac_ctx_t *k, const iob_frame_t *f, uint32_t *counter,
              const uint8_t **payload, uint8_t *plen)
{
    uint8_t mac[IOB_MAC_LEN];
    uint8_t diff = 0u;

    if (f->len < IOB_HDR_LEN + IOB_MAC_LEN || f->len > IOB_FRAME_MAX ||
        f->data[4] > f->len - IOB_HDR_LEN - IOB_MAC_LEN) {
        return false;
    }
    frame_mac(k, f, mac);
    for (unsigned i = 0u; i < IOB_MAC_LEN; i++) {
        diff |= (uint8_t)(mac[i] ^ f->data[f->len - IOB_MAC_LEN + i]);   /* temps constant */
    }
    if (diff != 0u) {
        return false;
    }
    *counter = iob_get_u32(f->data);
    *plen = f->data[4];
    *payload = &f->data[IOB_HDR_LEN];
    return true;
}

void iob_derive_device_key(const uint8_t master[16], uint8_t addr, uint8_t out[16])
{
    const uint8_t msg[4] = { 'D', 'E', 'V', addr };
    aes_cmac(master, msg, sizeof(msg), out);
}

void iob_derive_session_key(const uint8_t dev[16], uint32_t nonce_mod, uint32_t nonce_master,
                            uint8_t out[16])
{
    uint8_t msg[11] = { 'S', 'E', 'S' };
    iob_put_u32(&msg[3], nonce_mod);
    iob_put_u32(&msg[7], nonce_master);
    aes_cmac(dev, msg, sizeof(msg), out);
}
