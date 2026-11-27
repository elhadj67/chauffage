/*
 * test_iobus.c - Tests du bus d'E/S CAN FD : crypto, trames, plan et
 * répartition des voies, échange de bout en bout avec les modules simulés,
 * compteurs, forçages, repli des modules, détection des absences, attaques
 * (falsification, rejeu, ancienne session, faux module).
 */
#include <stdio.h>
#include <math.h>
#include <string.h>
#include "hal_sim.h"
#include "io_hal.h"
#include "ecu.h"
#include "installation.h"
#include "params.h"
#include "sensors.h"
#include "sites.h"
#include "iobus.h"
#include "iomod.h"
#include "canfd_sim.h"
#include "aes_cmac.h"
#include "alarms.h"

static int s_fail, s_run;
static bool s_box;            /* produit « coffret » : E/S intégrées + extension */

#define CHECK(cond) do { s_run++; if (!(cond)) { s_fail++; \
    printf("  ECHEC %s:%d : %s\n", __FILE__, __LINE__, #cond); } } while (0)
#define NEAR(a, b, eps) CHECK(fabs((double)(a) - (double)(b)) <= (eps))

static bool hex_eq(const uint8_t *b, const char *hex)
{
    for (unsigned i = 0; i < 16; i++) {
        unsigned v;
        sscanf(&hex[2 * i], "%2x", &v);
        if (b[i] != (uint8_t)v) {
            return false;
        }
    }
    return true;
}

/* ======================================================================= */

static void test_crypto(void)
{
    uint8_t k[16], p[16], o[16];
    for (unsigned i = 0; i < 16; i++) {
        k[i] = (uint8_t)i;
        p[i] = (uint8_t)(i * 0x11u);
    }
    aes128_t c;
    aes128_init(&c, k);
    aes128_encrypt(&c, p, o);
    CHECK(hex_eq(o, "69c4e0d86a7b0430d8cdb78070b4c55a"));          /* FIPS-197 C.1 */

    static const uint8_t K[16] = { 0x2b, 0x7e, 0x15, 0x16, 0x28, 0xae, 0xd2, 0xa6,
                                   0xab, 0xf7, 0x15, 0x88, 0x09, 0xcf, 0x4f, 0x3c };
    static const uint8_t M[64] = {
        0x6b, 0xc1, 0xbe, 0xe2, 0x2e, 0x40, 0x9f, 0x96, 0xe9, 0x3d, 0x7e, 0x11, 0x73, 0x93, 0x17, 0x2a,
        0xae, 0x2d, 0x8a, 0x57, 0x1e, 0x03, 0xac, 0x9c, 0x9e, 0xb7, 0x6f, 0xac, 0x45, 0xaf, 0x8e, 0x51,
        0x30, 0xc8, 0x1c, 0x46, 0xa3, 0x5c, 0xe4, 0x11, 0xe5, 0xfb, 0xc1, 0x19, 0x1a, 0x0a, 0x52, 0xef,
        0xf6, 0x9f, 0x24, 0x45, 0xdf, 0x4f, 0x9b, 0x17, 0xad, 0x2b, 0x41, 0x7b, 0xe6, 0x6c, 0x37, 0x10 };
    aes_cmac(K, M, 0, o);
    CHECK(hex_eq(o, "bb1d6929e95937287fa37d129b756746"));          /* RFC 4493 ex. 1 */
    aes_cmac(K, M, 16, o);
    CHECK(hex_eq(o, "070a16b46b4d4144f79bdd9dd04a287c"));          /* ex. 2 */
    aes_cmac(K, M, 40, o);
    CHECK(hex_eq(o, "dfa66747de9ae63030ca32611497c827"));          /* ex. 3 */
    aes_cmac(K, M, 64, o);
    CHECK(hex_eq(o, "51f0bebf7e3b9d92fc49741779363cfe"));          /* ex. 4 */
}

static void test_frames(void)
{
    cmac_ctx_t k1, k2;
    uint8_t key[16] = { 1 }, key2[16] = { 2 };
    iob_frame_t f;
    uint32_t cnt;
    const uint8_t *p;
    uint8_t plen;
    const uint8_t data[40] = { 9, 8, 7 };

    cmac_init(&k1, key);
    cmac_init(&k2, key2);
    CHECK(iob_dlc_len(3) == 8 && iob_dlc_len(13) == 16 && iob_dlc_len(49) == 64 &&
          iob_dlc_len(65) == 0);

    iob_seal(&k1, &f, IOB_ID(IOB_FN_INPUT, 3), 42u, data, 40);
    CHECK(f.len == 64 && IOB_ID_FN(f.id) == IOB_FN_INPUT && IOB_ID_ADDR(f.id) == 3);
    CHECK(iob_open(&k1, &f, &cnt, &p, &plen) && cnt == 42u && plen == 40 && p[0] == 9);
    CHECK(!iob_open(&k2, &f, &cnt, &p, &plen));                     /* mauvaise clé */
    iob_frame_t g = f;
    g.data[10] ^= 1u;
    CHECK(!iob_open(&k1, &g, &cnt, &p, &plen));                     /* donnée altérée */
    g = f;
    g.id = IOB_ID(IOB_FN_INPUT, 4);
    CHECK(!iob_open(&k1, &g, &cnt, &p, &plen));                     /* identifiant usurpé */
    g = f;
    g.data[4] = 60;
    CHECK(!iob_open(&k1, &g, &cnt, &p, &plen));                     /* longueur incohérente */

    /* clés : une par appareil, une par session */
    uint8_t site[16] = { 7 }, d1[16], d2[16], s1[16], s2[16];
    iob_derive_device_key(site, 1, d1);
    iob_derive_device_key(site, 2, d2);
    CHECK(memcmp(d1, d2, 16) != 0);
    iob_derive_session_key(d1, 100u, 200u, s1);
    iob_derive_session_key(d1, 100u, 201u, s2);
    CHECK(memcmp(s1, s2, 16) != 0);
}

/* ======================================================================= */

static void boot_site(void (*build)(installation_t *))
{
    memset(&g_sim_io, 0, sizeof(g_sim_io));
    hal_init();
    if (s_box) {
        iob_plan_t base;
        iobus_plan_box(&base);
        iobus_set_base(&base);
    }
    iobus_set_timing(100u, 500u, 20u);
    params_set_defaults(&g_par);
    build(&g_inst);
    for (unsigned i = 0; i < g_inst.n_ai; i++) {
        g_sim_io.ai[i] = (g_inst.ai[i].type == AI_MA_4_20) ? 12.0f : celsius_to_pt1000(20.0f);
    }
    for (unsigned i = 0; i < g_inst.n_di; i++) {
        g_sim_io.di[i] = g_inst.di[i].nf;
    }
    CHECK(ecu_init());
}

static void test_plan(void)
{
    char err[96];
    iob_plan_t plan;

    boot_site(site_transvaal);
    CHECK(g_iobus.plan.n == 6);
    CHECK(g_iobus.plan.mod[0].type == IOB_MOD_UI8 && g_iobus.plan.mod[1].type == IOB_MOD_UI8 &&
          g_iobus.plan.mod[2].type == IOB_MOD_DI16 && g_iobus.plan.mod[3].type == IOB_MOD_DO8R &&
          g_iobus.plan.mod[4].type == IOB_MOD_DO8R && g_iobus.plan.mod[5].type == IOB_MOD_AO8);
    CHECK(g_iobus.slot_ai[9].mod == 1 && g_iobus.slot_ai[9].local == 1);   /* voie 9 -> UI-8 #2, borne 2 */
    CHECK(g_iobus.slot_do[11].mod == 4 && g_iobus.slot_do[11].local == 3);
    uint8_t ch;
    CHECK(iobus_channel_of(1, 1, IOB_KIND_AI, &ch) && ch == 9);
    CHECK(!iobus_channel_of(1, 7, IOB_KIND_AI, &ch));                      /* borne libre */
    CHECK(hal_io_module_count() == 6);

    boot_site(site_demo);
    CHECK(g_iobus.plan.n == 14);

    /* plan imposé insuffisant ou incohérent : refusé */
    plan = g_iobus.plan;
    plan.n = 13;                                   /* sans le module AO-8 */
    CHECK(!iobus_configure(&plan, err, sizeof(err)));
    plan = g_iobus.plan;
    plan.mod[3].addr = plan.mod[2].addr;
    CHECK(!iobus_configure(&plan, err, sizeof(err)));
}

/* Coffret : E/S intégrées (adresses 1 à 6), extension au-delà. */
static void test_box_plan(void)
{
    s_box = true;
    boot_site(site_transvaal);                     /* 14 AI, 15 DI, 12 DO, 3 AO */
    CHECK(g_iobus.plan.n == IOB_BOX_MODULES);       /* tout tient dans le coffret */
    CHECK(g_iobus.plan.mod[4].type == IOB_MOD_DO4R && g_iobus.plan.mod[5].type == IOB_MOD_AO4);
    CHECK(g_iobus.slot_do[11].mod == 4 && g_iobus.slot_do[11].local == 3);   /* relais 12 = DO-4R borne 4 */
    CHECK(g_iobus.slot_ao[2].mod == 5 && g_iobus.slot_ao[2].local == 2);
    CHECK(g_iobus.mod[4].n_ch == 4 && g_iobus.mod[5].n_ch == 4);

    boot_site(site_demo);                          /* 38 AI, 35 DI, 33 DO, 7 AO */
    CHECK(g_iobus.plan.n == 15);                   /* 6 internes + 3 UI-8, 2 DI-16, 3 DO-8R, 1 AO-8 */
    CHECK(g_iobus.plan.mod[6].addr == 7 && g_iobus.plan.mod[6].type == IOB_MOD_UI8);
    CHECK(g_iobus.slot_ai[16].mod == 6 && g_iobus.slot_ai[16].local == 0);   /* 17e sonde : extension */
    CHECK(g_iobus.slot_do[12].mod == 11 && g_iobus.slot_do[12].local == 0);  /* 13e relais : 1er DO-8R ext. */
    CHECK(g_iobus.slot_ao[4].mod == 14 && g_iobus.slot_ao[4].local == 0);
    canfd_sim_run(500u, true);
    bool all = true;
    for (uint8_t i = 0; i < hal_io_module_count(); i++) {
        all = all && hal_io_module_ok(i);
    }
    CHECK(all);
    /* sorties portées par le coffret et par l'extension */
    hal_do_write(11, true);
    hal_do_write(12, true);
    hal_ao_write(3, 7.5f);
    hal_ao_write(4, 2.5f);
    canfd_sim_run(200u, true);
    CHECK(g_sim_io.dout[11] && g_sim_io.dout[12]);
    NEAR(g_sim_io.ao[3], 7.5f, 1e-3);
    NEAR(g_sim_io.ao[4], 2.5f, 1e-3);
}

static void test_exchange(void)
{
    boot_site(site_transvaal);
    canfd_sim_run(500u, true);
    for (uint8_t i = 0; i < hal_io_module_count(); i++) {
        CHECK(hal_io_module_ok(i));
    }

    /* entrées : sonde, pression 4-20 mA, contact */
    uint8_t ai = g_inst.circ[1].ai_dep, pr = g_inst.press[0].ai, di = g_inst.saf[0].di;
    g_sim_io.ai[ai] = 1234.5f;
    g_sim_io.ai[pr] = 9.0f;
    g_sim_io.di[di] = false;
    canfd_sim_run(200u, true);
    NEAR(hal_ai_read(ai), 1234.5f, 1e-3);
    NEAR(hal_ai_read(pr), 9.0f, 1e-6);
    CHECK(!hal_di_read(di));
    g_sim_io.di[di] = true;
    canfd_sim_run(200u, true);
    CHECK(hal_di_read(di));

    /* sorties : relais et 0-10 V jusqu'aux bornes */
    uint8_t dop = g_inst.pump[g_inst.circ[0].pump].do_h[1], ao = g_inst.circ[0].ao_valve;
    hal_do_write(dop, true);
    hal_ao_write(ao, 4.5f);
    canfd_sim_run(200u, true);
    CHECK(g_sim_io.dout[dop]);
    NEAR(g_sim_io.ao[ao], 4.5f, 1e-3);
    hal_do_write(dop, false);
    canfd_sim_run(200u, true);
    CHECK(!g_sim_io.dout[dop]);

    /* compteurs 16 bits étendus à 32 bits, passage de 65535 à 0 */
    uint8_t cnt = g_inst.meter[0].di;
    g_sim_io.pulses[cnt] = 65530u;
    canfd_sim_run(200u, true);
    uint32_t c0 = hal_pulse_count(cnt);
    g_sim_io.pulses[cnt] = 65540u;
    canfd_sim_run(200u, true);
    CHECK(hal_pulse_count(cnt) - c0 == 10u);

    /* forçage manuel : prioritaire et remonté */
    canfd_sim_set_override(dop, IOB_OVR_ON);
    canfd_sim_run(200u, true);
    CHECK(g_sim_io.dout[dop] && hal_do_override(dop) == 1);
    canfd_sim_set_override(dop, IOB_OVR_AUTO);
    canfd_sim_run(200u, true);
    CHECK(!g_sim_io.dout[dop] && hal_do_override(dop) == -1);
}

static void test_fallback(void)
{
    uint8_t fb_do[MAX_DO], fb_ao[MAX_AO];

    boot_site(site_transvaal);
    canfd_sim_run(500u, true);
    for (uint8_t ch = 0; ch < g_inst.n_do; ch++) {
        hal_do_write(ch, false);
    }
    canfd_sim_run(200u, true);

    /* politique : pompes de circuits (tête 1), chaudière, défaut général */
    iobus_fallback_policy(fb_do, fb_ao);
    const pump_cfg_t *pa = &g_inst.pump[g_inst.circ[0].pump];
    CHECK(fb_do[pa->do_h[0]] == IOB_FB_ON && fb_do[pa->do_h[1]] == IOB_FB_OFF);
    CHECK(fb_do[g_inst.gen[0].do_enable] == IOB_FB_ON);
    CHECK(fb_do[g_inst.do_alarme] == IOB_FB_ON);
    CHECK(fb_ao[g_inst.gen[0].ao_cmd] == 60u);                 /* 6,0 V = 60 °C */
    CHECK(fb_ao[g_inst.circ[0].ao_valve] == 30u);              /* 3,0 V = 30 %  */

    /* CPU muette : avant le délai rien ne bouge, après les modules sont en repli */
    canfd_sim_run(1500u, false);
    CHECK(!g_sim_io.dout[pa->do_h[0]]);
    canfd_sim_run(1000u, false);
    CHECK(g_sim_io.dout[pa->do_h[0]] && !g_sim_io.dout[pa->do_h[1]]);
    CHECK(g_sim_io.dout[g_inst.gen[0].do_enable] && g_sim_io.dout[g_inst.do_alarme]);
    NEAR(g_sim_io.ao[g_inst.circ[0].ao_valve], 3.0f, 1e-3);
    NEAR(g_sim_io.ao[g_inst.gen[0].ao_cmd], 6.0f, 1e-3);

    /* reprise du maître : nouvelles sessions, la CPU reprend la main */
    iobus_restart();
    canfd_sim_run(500u, true);
    for (uint8_t i = 0; i < hal_io_module_count(); i++) {
        CHECK(hal_io_module_ok(i));
    }
    canfd_sim_run(200u, true);
    CHECK(!g_sim_io.dout[pa->do_h[0]]);

    /* module remis sous tension sans CPU : replis mémorisés appliqués d'emblée */
    uint8_t mdo = g_iobus.slot_do[pa->do_h[0]].mod;
    canfd_sim_module_power(mdo, false);
    CHECK(!g_sim_io.dout[pa->do_h[0]]);
    canfd_sim_module_power(mdo, true);
    CHECK(g_sim_io.dout[pa->do_h[0]]);
    canfd_sim_run(1500u, true);
    CHECK(hal_io_module_ok(mdo));
}

static void test_absence(void)
{
    boot_site(site_transvaal);
    canfd_sim_run(500u, true);
    uint8_t ai = g_inst.dhw[0].ai_top;                         /* sur le 2e UI-8 */
    uint8_t m_ai = g_iobus.slot_ai[ai].mod;
    uint8_t di = g_inst.saf[0].di;                             /* manque d'eau, NF */
    uint8_t m_di = g_iobus.slot_di[di].mod;

    canfd_sim_module_power(m_ai, false);
    canfd_sim_module_power(m_di, false);
    canfd_sim_run(1000u, true);
    CHECK(!hal_io_module_ok(m_ai) && !hal_io_module_ok(m_di));
    CHECK(hal_ai_read(ai) > 1.0e5f);                           /* vu comme une coupure */
    CHECK(!hal_di_read(di));                                   /* NF ouvert : sécurité */
    CHECK(hal_io_module_ok(0));                                /* les autres continuent */

    /* l'ECU lève l'alarme module et les défauts de sondes */
    for (int i = 0; i < 5; i++) {
        ecu_step_1s();
        canfd_sim_run(1000u, true);
    }
    CHECK(alarm_active(ALC_MODULE_ES, m_ai));
    CHECK(alarm_active(ALC_CAPTEUR, ai));
    CHECK(alarm_active(ALC_SECURITE, 0));

    canfd_sim_module_power(m_ai, true);
    canfd_sim_module_power(m_di, true);
    canfd_sim_run(1500u, true);
    CHECK(hal_io_module_ok(m_ai) && hal_io_module_ok(m_di));
    CHECK(hal_ai_read(ai) < 2000.0f);
    const iob_mod_t *m = iobus_module(0);
    CHECK(m->n_online == 1u);                                  /* modules sains non perturbés */
}

static void test_attacks(void)
{
    iob_frame_t f, old;

    boot_site(site_transvaal);
    canfd_sim_run(500u, true);
    uint8_t dop = g_inst.pump[g_inst.circ[0].pump].do_h[1];
    uint8_t mi = g_iobus.slot_do[dop].mod;
    uint8_t addr = g_iobus.plan.mod[mi].addr;
    iomod_t *mod = canfd_sim_module(mi);

    hal_do_write(dop, false);
    canfd_sim_run(200u, true);
    CHECK(canfd_sim_last_master_frame(IOB_FN_OUTPUT, addr, &f));

    /* 1. trame falsifiée : mettre la pompe en marche sans connaître la clé */
    iob_frame_t forged = f;
    forged.data[IOB_HDR_LEN] |= (uint8_t)(1u << g_iobus.slot_do[dop].local);
    iob_put_u32(forged.data, iob_get_u32(f.data) + 1000u);
    uint32_t rej = mod->n_rej_mac;
    canfd_sim_inject_to_modules(&forged);
    CHECK(mod->n_rej_mac == rej + 1u && !g_sim_io.dout[dop]);

    /* 2. rejeu d'une trame authentique */
    uint32_t rep = mod->n_rej_replay;
    canfd_sim_inject_to_modules(&f);
    CHECK(mod->n_rej_replay == rep + 1u);

    /* 3. trame d'une session précédente, rejouée après redémarrage du module */
    hal_do_write(dop, true);
    canfd_sim_run(200u, true);
    CHECK(canfd_sim_last_master_frame(IOB_FN_OUTPUT, addr, &old));   /* pompe en marche */
    hal_do_write(dop, false);
    canfd_sim_module_power(mi, false);
    canfd_sim_module_power(mi, true);
    canfd_sim_run(1500u, true);
    CHECK(hal_io_module_ok(mi) && !g_sim_io.dout[dop]);
    rej = mod->n_rej_mac;
    canfd_sim_inject_to_modules(&old);
    CHECK(mod->n_rej_mac == rej + 1u && !g_sim_io.dout[dop]);

    /* 4. faux module (pas la clé de l'appareil) : IDENT refusé par le maître */
    uint8_t bad_key[16] = { 0xBA, 0xD0 };
    cmac_ctx_t bk;
    uint8_t p[12] = { IOB_MOD_DO8R, 8, 1, 0 };
    cmac_init(&bk, bad_key);
    iob_seal(&bk, &f, IOB_ID(IOB_FN_IDENT, addr), 0u, p, sizeof(p));
    uint32_t mrej = iobus_module(mi)->n_rej_mac;
    canfd_sim_inject_to_master(&f);
    CHECK(iobus_module(mi)->n_rej_mac == mrej + 1u && hal_io_module_ok(mi));

    /* 5. fausses entrées injectées vers le maître : rejetées */
    const iob_mod_t *mm = iobus_module(0);
    uint8_t vals[40] = { 0 };
    iob_seal(&bk, &f, IOB_ID(IOB_FN_INPUT, mm->addr), 0xFFFFFFF0u, vals, 40);
    mrej = mm->n_rej_mac;
    canfd_sim_inject_to_master(&f);
    CHECK(mm->n_rej_mac == mrej + 1u);
}

int main(void)
{
    test_crypto();
    test_frames();
    test_plan();
    test_exchange();
    test_fallback();
    test_absence();
    test_attacks();
    test_box_plan();               /* s_box reste vrai : mêmes essais sur le coffret */
    test_exchange();
    test_fallback();
    test_absence();
    s_box = false;
    printf("%d verifications (bus), %d echec(s)\n", s_run, s_fail);
    return s_fail ? 1 : 0;
}
