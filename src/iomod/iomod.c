/*
 * iomod.c - Cœur du firmware des modules d'E/S.
 */
#include "iomod.h"
#include <string.h>

void iomod_init(iomod_t *m, uint8_t addr, uint8_t type, const uint8_t dev_key[16],
                const iomod_hw_t *hw, void *ctx)
{
    memset(m, 0, sizeof(*m));
    m->addr = addr;
    m->type = type;
    m->n_ch = iob_type_channels(type);
    m->fw_major = 1u;
    m->fw_minor = 0u;
    m->serial = 0x4D000000u | addr;
    memcpy(m->dev_key, dev_key, 16);
    cmac_init(&m->dev, dev_key);
    m->timeout_ms = IOMOD_DEFAULT_TIMEOUT_MS;
    m->hw = hw;
    m->ctx = ctx;
}

/* Sorties effectives : forçage manuel > repli > commande du maître. */
static void apply_outputs(iomod_t *m)
{
    if (iob_type_kind(m->type) == IOB_KIND_DO) {
        uint16_t out = 0u;
        for (uint8_t ch = 0u; ch < m->n_ch; ch++) {
            bool on = (m->do_cmd >> ch) & 1u;
            if (m->fallback) {
                if (m->fb[ch] == IOB_FB_ON) {
                    on = true;
                } else if (m->fb[ch] == IOB_FB_OFF) {
                    on = false;
                }
            }
            uint8_t ovr = m->hw->read_override ? m->hw->read_override(m->ctx, ch) : IOB_OVR_AUTO;
            if (ovr == IOB_OVR_ON) {
                on = true;
            } else if (ovr == IOB_OVR_OFF) {
                on = false;
            }
            if (on) {
                out |= (uint16_t)(1u << ch);
            }
            m->hw->write_do(m->ctx, ch, on);
        }
        m->do_out = out;
    } else if (iob_type_kind(m->type) == IOB_KIND_AO) {
        for (uint8_t ch = 0u; ch < m->n_ch; ch++) {
            uint16_t mv = m->ao_cmd[ch];
            if (m->fallback && m->fb[ch] != IOB_FB_AO_HOLD) {
                mv = (uint16_t)(m->fb[ch] * 100u);
            }
            m->hw->write_ao(m->ctx, ch, mv);
        }
    }
}

static void send_ident(iomod_t *m, bool new_nonce)
{
    uint8_t p[12];
    iob_frame_t f;

    if (new_nonce || !m->nonce_valid) {
        m->nonce_mod = m->hw->random(m->ctx);
    }
    m->nonce_valid = true;
    m->session = false;
    p[0] = m->type;
    p[1] = m->n_ch;
    p[2] = m->fw_major;
    p[3] = m->fw_minor;
    iob_put_u32(&p[4], m->nonce_mod);
    iob_put_u32(&p[8], m->serial);
    iob_seal(&m->dev, &f, IOB_ID(IOB_FN_IDENT, m->addr), 0u, p, sizeof(p));
    m->hw->send(m->ctx, &f);
}

void iomod_boot(iomod_t *m)
{
    m->session = false;
    m->do_cmd = 0u;
    memset(m->ao_cmd, 0, sizeof(m->ao_cmd));
    m->ms_since_rx = 0u;
    /* replis mémorisés : appliqués dès la mise sous tension, sans attendre la CPU */
    m->fallback = m->cfg_valid;
    apply_outputs(m);
    send_ident(m, true);
}

static void send_input(iomod_t *m)
{
    uint8_t p[IOB_PAYLOAD_MAX];
    uint8_t n = 0u;
    iob_frame_t f;

    switch (iob_type_kind(m->type)) {
    case IOB_KIND_AI:
        for (uint8_t ch = 0u; ch < m->n_ch; ch++) {
            uint8_t st = IOB_ST_OK;
            float v = m->hw->read_ai(m->ctx, ch, m->mode[ch], &st);
            iob_put_f32(&p[n], v);
            p[n + 4u] = st;
            n = (uint8_t)(n + 5u);
        }
        break;
    case IOB_KIND_DI: {
        uint16_t bits = 0u;
        for (uint8_t ch = 0u; ch < m->n_ch; ch++) {
            if (m->hw->read_di(m->ctx, ch)) {
                bits |= (uint16_t)(1u << ch);
            }
        }
        iob_put_u16(p, bits);
        n = 2u;
        for (uint8_t ch = 0u; ch < m->n_ch; ch++) {
            /* compteur 16 bits : le maître l'étend à 32 bits (lecture <= 1 s) */
            iob_put_u16(&p[n], (uint16_t)(m->hw->read_count(m->ctx, ch) & 0xFFFFu));
            n = (uint8_t)(n + 2u);
        }
        break;
    }
    case IOB_KIND_DO: {
        uint16_t ovr = 0u;
        for (uint8_t ch = 0u; ch < m->n_ch; ch++) {
            uint8_t o = m->hw->read_override ? m->hw->read_override(m->ctx, ch) : IOB_OVR_AUTO;
            ovr |= (uint16_t)((o & 3u) << (2u * ch));
        }
        p[0] = (uint8_t)(m->do_out & 0xFFu);
        iob_put_u16(&p[1], ovr);
        n = 3u;
        break;
    }
    case IOB_KIND_AO:
        for (uint8_t ch = 0u; ch < m->n_ch; ch++) {
            /* relecture de la sortie (mesurée par l'ADC du module sur la cible) */
            uint16_t mv = (m->fallback && m->fb[ch] != IOB_FB_AO_HOLD) ? (uint16_t)(m->fb[ch] * 100u)
                                                                       : m->ao_cmd[ch];
            iob_put_u16(&p[2u * ch], mv);
        }
        n = (uint8_t)(2u * m->n_ch);
        break;
    default:
        break;
    }
    iob_seal(&m->ses, &f, IOB_ID(IOB_FN_INPUT, m->addr), ++m->tx_cnt, p, n);
    m->hw->send(m->ctx, &f);
}

static void on_config(iomod_t *m, const iob_frame_t *f)
{
    uint8_t key[16];
    cmac_ctx_t ses;
    uint32_t cnt;
    const uint8_t *p;
    uint8_t plen;

    if (!m->nonce_valid || f->len < IOB_HDR_LEN + 4u + IOB_MAC_LEN) {
        return;
    }
    /* nonce maître en clair en tête de charge utile, authentifié par le MAC */
    uint32_t nonce_m = iob_get_u32(&f->data[IOB_HDR_LEN]);
    iob_derive_session_key(m->dev_key, m->nonce_mod, nonce_m, key);
    cmac_init(&ses, key);
    if (!iob_open(&ses, f, &cnt, &p, &plen) || plen < 5u + 2u * m->n_ch) {
        m->n_rej_mac++;
        return;
    }
    m->ses = ses;
    m->session = true;
    m->nonce_valid = false;          /* un CONFIG rejoué ne rouvre pas la session */
    m->rx_cnt = cnt;
    m->tx_cnt = 0u;
    m->timeout_ms = (p[4] > 0u) ? (uint32_t)p[4] * 100u : IOMOD_DEFAULT_TIMEOUT_MS;
    memcpy(m->mode, &p[5], m->n_ch);
    memcpy(m->fb, &p[5u + m->n_ch], m->n_ch);
    m->cfg_valid = true;             /* à écrire en Flash sur la cible */
    m->ms_since_rx = 0u;
    m->n_rx_ok++;

    iob_frame_t ack;
    uint8_t ok = 1u;
    iob_seal(&m->ses, &ack, IOB_ID(IOB_FN_CONFIG_ACK, m->addr), ++m->tx_cnt, &ok, 1u);
    m->hw->send(m->ctx, &ack);
}

static void on_output(iomod_t *m, const iob_frame_t *f)
{
    uint32_t cnt;
    const uint8_t *p;
    uint8_t plen;

    if (!m->session) {
        return;
    }
    if (!iob_open(&m->ses, f, &cnt, &p, &plen)) {
        m->n_rej_mac++;
        return;
    }
    if (cnt <= m->rx_cnt) {
        m->n_rej_replay++;
        return;
    }
    m->rx_cnt = cnt;
    m->n_rx_ok++;
    if (iob_type_kind(m->type) == IOB_KIND_DO && plen >= 1u) {
        m->do_cmd = p[0];
    } else if (iob_type_kind(m->type) == IOB_KIND_AO && plen >= 2u * m->n_ch) {
        for (uint8_t ch = 0u; ch < m->n_ch; ch++) {
            m->ao_cmd[ch] = iob_get_u16(&p[2u * ch]);
        }
    }
    m->ms_since_rx = 0u;
    m->fallback = false;
    apply_outputs(m);
    send_input(m);
}

void iomod_rx(iomod_t *m, const iob_frame_t *f)
{
    uint8_t fn = IOB_ID_FN(f->id);
    uint8_t addr = IOB_ID_ADDR(f->id);

    if (fn == IOB_FN_IDENT_REQ && (addr == IOB_ADDR_BROADCAST || addr == m->addr)) {
        /* nouvelle session demandée (redémarrage du maître) : les sorties
         * restent en l'état jusqu'à la nouvelle session ou au repli. Tant que
         * la session n'est pas ouverte, le même nonce est réémis (pas de course
         * entre l'IDENT spontané de démarrage et celui demandé). */
        send_ident(m, m->session);
        return;
    }
    if (addr != m->addr) {
        return;
    }
    if (fn == IOB_FN_CONFIG) {
        on_config(m, f);
    } else if (fn == IOB_FN_OUTPUT) {
        on_output(m, f);
    }
}

void iomod_tick(iomod_t *m, uint32_t ms)
{
    if (m->ms_since_rx < UINT32_MAX - ms) {
        m->ms_since_rx += ms;
    }
    if (!m->fallback && m->cfg_valid && m->ms_since_rx > m->timeout_ms) {
        m->fallback = true;          /* la CPU se tait : sorties en repli */
    }
    apply_outputs(m);                /* suit aussi les commutateurs de forçage */
}
