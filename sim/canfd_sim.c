/*
 * canfd_sim.c - Bus CAN FD simulé (délai nul) et modules d'E/S simulés.
 */
#include "canfd_sim.h"
#include "hal_sim.h"
#include "sensors.h"
#include <string.h>

#define QUEUE_LEN 256u

typedef struct {
    iob_frame_t f[QUEUE_LEN];
    unsigned    head;
    unsigned    n;
} queue_t;

typedef struct {
    uint8_t  idx;                /* index dans le plan        */
    bool     powered;
    uint32_t rnd;
} mod_ctx_t;

static iomod_t           s_mod[IOB_MAX_MODULES];
static mod_ctx_t         s_ctx[IOB_MAX_MODULES];
static queue_t           s_to_mod, s_to_master;
static canfd_sim_stats_t s_stats;
static uint8_t           s_ovr[MAX_DO];
static iob_frame_t       s_last[8][IOB_MAX_MODULES + 1u];
static bool              s_last_ok[8][IOB_MAX_MODULES + 1u];
static uint32_t          s_now_ms;
static uint32_t          s_master_rnd = 0x1234567u;

static void push(queue_t *q, const iob_frame_t *f)
{
    if (q->n < QUEUE_LEN) {
        q->f[(q->head + q->n) % QUEUE_LEN] = *f;
        q->n++;
        s_stats.frames++;
    }
}

static bool pop(queue_t *q, iob_frame_t *f)
{
    if (q->n == 0u) {
        return false;
    }
    *f = q->f[q->head];
    q->head = (q->head + 1u) % QUEUE_LEN;
    q->n--;
    return true;
}

/* ---- Plateforme du maître ---- */

void iobus_port_send(const iob_frame_t *f)
{
    uint8_t fn = IOB_ID_FN(f->id), addr = IOB_ID_ADDR(f->id);
    if (fn < 8u && addr <= IOB_MAX_MODULES) {
        s_last[fn][addr] = *f;
        s_last_ok[fn][addr] = true;
    }
    s_stats.frames_to_modules++;
    push(&s_to_mod, f);
}

uint32_t iobus_port_random(void)
{
    s_master_rnd = s_master_rnd * 1664525u + 1013904223u;
    return s_master_rnd;
}

/* ---- Matériel des modules : bornes = image g_sim_io ---- */

static float hw_read_ai(void *ctx, uint8_t ch, uint8_t mode, uint8_t *status)
{
    const mod_ctx_t *c = ctx;
    uint8_t vc;
    (void)mode;
    *status = IOB_ST_OK;
    if (iobus_channel_of(c->idx, ch, IOB_KIND_AI, &vc)) {
        return g_sim_io.ai[vc];
    }
    return celsius_to_pt1000(20.0f);     /* borne libre */
}

static bool hw_read_di(void *ctx, uint8_t ch)
{
    const mod_ctx_t *c = ctx;
    uint8_t vc;
    return iobus_channel_of(c->idx, ch, IOB_KIND_DI, &vc) && g_sim_io.di[vc];
}

static uint32_t hw_read_count(void *ctx, uint8_t ch)
{
    const mod_ctx_t *c = ctx;
    uint8_t vc;
    return iobus_channel_of(c->idx, ch, IOB_KIND_DI, &vc) ? g_sim_io.pulses[vc] : 0u;
}

static void hw_write_do(void *ctx, uint8_t ch, bool on)
{
    const mod_ctx_t *c = ctx;
    uint8_t vc;
    if (iobus_channel_of(c->idx, ch, IOB_KIND_DO, &vc)) {
        g_sim_io.dout[vc] = on;
    }
}

static void hw_write_ao(void *ctx, uint8_t ch, uint16_t mv)
{
    const mod_ctx_t *c = ctx;
    uint8_t vc;
    if (iobus_channel_of(c->idx, ch, IOB_KIND_AO, &vc)) {
        g_sim_io.ao[vc] = (float)mv / 1000.0f;
    }
}

static uint8_t hw_read_override(void *ctx, uint8_t ch)
{
    const mod_ctx_t *c = ctx;
    uint8_t vc;
    return iobus_channel_of(c->idx, ch, IOB_KIND_DO, &vc) ? s_ovr[vc] : IOB_OVR_AUTO;
}

static void hw_send(void *ctx, const iob_frame_t *f)
{
    (void)ctx;
    s_stats.frames_to_master++;
    push(&s_to_master, f);
}

static uint32_t hw_random(void *ctx)
{
    mod_ctx_t *c = ctx;
    c->rnd = c->rnd * 1103515245u + 12345u;
    return c->rnd ^ (c->rnd >> 13);
}

static const iomod_hw_t s_hw = {
    .read_ai = hw_read_ai,
    .read_di = hw_read_di,
    .read_count = hw_read_count,
    .write_do = hw_write_do,
    .write_ao = hw_write_ao,
    .read_override = hw_read_override,
    .send = hw_send,
    .random = hw_random,
};

/* Appelée par la HAL une fois le plan appliqué : un module simulé par entrée
 * du plan, appairé avec la clé appareil dérivée de la clé du site. */
void iobus_port_configure(void)
{
    memset(&s_to_mod, 0, sizeof(s_to_mod));
    memset(&s_to_master, 0, sizeof(s_to_master));
    memset(&s_stats, 0, sizeof(s_stats));
    memset(s_ovr, IOB_OVR_AUTO, sizeof(s_ovr));
    memset(s_last_ok, 0, sizeof(s_last_ok));
    s_now_ms = 0u;
    for (uint8_t i = 0u; i < g_iobus.plan.n; i++) {
        uint8_t key[16];
        iob_derive_device_key(g_iobus.site_key, g_iobus.plan.mod[i].addr, key);
        s_ctx[i].idx = i;
        s_ctx[i].powered = true;
        s_ctx[i].rnd = 0xC0FFEEu + 7919u * i;
        iomod_init(&s_mod[i], g_iobus.plan.mod[i].addr, g_iobus.plan.mod[i].type, key,
                   &s_hw, &s_ctx[i]);
        iomod_boot(&s_mod[i]);
    }
}

/* Livraison des trames en attente jusqu'à épuisement (délai nul). */
static void deliver(void)
{
    iob_frame_t f;
    for (unsigned guard = 0u; guard < 64u && (s_to_mod.n > 0u || s_to_master.n > 0u); guard++) {
        while (pop(&s_to_mod, &f)) {
            for (uint8_t i = 0u; i < g_iobus.plan.n; i++) {
                if (s_ctx[i].powered) {
                    iomod_rx(&s_mod[i], &f);
                }
            }
        }
        while (pop(&s_to_master, &f)) {
            iobus_rx(&f);
        }
    }
}

void canfd_sim_run(uint32_t ms, bool cpu_alive)
{
    const uint32_t step = 100u;
    for (uint32_t t = 0u; t < ms; t += step) {
        s_now_ms += step;
        if (cpu_alive) {
            iobus_task(s_now_ms);
        } else {
            s_to_master.n = 0u;          /* CPU gelée : plus rien n'est lu */
        }
        deliver();
        if (!cpu_alive) {
            s_to_master.n = 0u;
        }
        for (uint8_t i = 0u; i < g_iobus.plan.n; i++) {
            if (s_ctx[i].powered) {
                iomod_tick(&s_mod[i], step);
            }
        }
    }
}

void canfd_sim_module_power(uint8_t idx, bool on)
{
    if (idx >= g_iobus.plan.n || s_ctx[idx].powered == on) {
        return;
    }
    s_ctx[idx].powered = on;
    if (!on) {
        /* module hors tension : relais retombés, sorties 0-10 V à 0 */
        iomod_t *m = &s_mod[idx];
        for (uint8_t l = 0u; l < m->n_ch; l++) {
            if (iob_type_kind(m->type) == IOB_KIND_DO) {
                hw_write_do(&s_ctx[idx], l, false);
            } else if (iob_type_kind(m->type) == IOB_KIND_AO) {
                hw_write_ao(&s_ctx[idx], l, 0u);
            }
        }
    } else {
        iomod_boot(&s_mod[idx]);         /* replis mémorisés puis IDENT */
    }
}

bool canfd_sim_module_powered(uint8_t idx) { return idx < IOB_MAX_MODULES && s_ctx[idx].powered; }

void canfd_sim_set_override(uint8_t do_ch, uint8_t ovr)
{
    if (do_ch < MAX_DO) {
        s_ovr[do_ch] = ovr;
    }
}

iomod_t *canfd_sim_module(uint8_t idx) { return &s_mod[idx % IOB_MAX_MODULES]; }

const canfd_sim_stats_t *canfd_sim_stats(void) { return &s_stats; }

bool canfd_sim_last_master_frame(uint8_t fn, uint8_t addr, iob_frame_t *f)
{
    if (fn >= 8u || addr > IOB_MAX_MODULES || !s_last_ok[fn][addr]) {
        return false;
    }
    *f = s_last[fn][addr];
    return true;
}

void canfd_sim_inject_to_modules(const iob_frame_t *f)
{
    push(&s_to_mod, f);
    deliver();
}

void canfd_sim_inject_to_master(const iob_frame_t *f)
{
    push(&s_to_master, f);
    deliver();
}
