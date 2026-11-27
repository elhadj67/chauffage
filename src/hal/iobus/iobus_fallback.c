/*
 * iobus_fallback.c - Politique de repli des sorties quand la CPU se tait
 * (panne, redémarrage, mise à jour) : « chauffage de secours ».
 *
 * Calculée automatiquement à partir de la description de l'installation,
 * puis téléchargée dans chaque module (CONFIG) et mémorisée par lui :
 *  - par groupe de production, le premier générateur dans l'ordre d'appel
 *    (rang, puis index, hors générateurs consignés) est validé et fonctionne
 *    sur sa propre régulation : consigne 60 °C en 0-10 V, ou 50 % en
 *    commande de puissance, allure 1 seule ; sa pompe propre tourne ;
 *  - les autres générateurs sont arrêtés ;
 *  - pompes de circuits (tête 1), de charge ECS et de bouclage en marche ;
 *  - vannes 0-10 V à leur ouverture de repli (30 % par défaut) ;
 *    vannes 3 points immobiles ;
 *  - préparateurs ECS validés, choc thermique et appoint électrique arrêtés ;
 *  - défaut général activé.
 * Les sécurités câblées de chaque générateur restent actives.
 */
#include "iobus.h"
#include "installation.h"
#include <string.h>

#define FB_CONSIGNE_C   60.0f
#define FB_PUISSANCE_PC 50.0f

static void set_do(uint8_t fb_do[MAX_DO], uint8_t ch, uint8_t v)
{
    if (ch != NO_CH && ch < MAX_DO) {
        fb_do[ch] = v;
    }
}

static void set_ao(uint8_t fb_ao[MAX_AO], uint8_t ch, float volts)
{
    if (ch != NO_CH && ch < MAX_AO) {
        float v = (volts < 0.0f) ? 0.0f : ((volts > 10.0f) ? 10.0f : volts);
        fb_ao[ch] = (uint8_t)(v * 10.0f + 0.5f);
    }
}

static void pump_on(uint8_t fb_do[MAX_DO], uint8_t pump)
{
    if (pump != NO_OBJ && pump < g_inst.n_pumps) {
        set_do(fb_do, g_inst.pump[pump].do_h[0], IOB_FB_ON);
    }
}

void iobus_fallback_policy(uint8_t fb_do[MAX_DO], uint8_t fb_ao[MAX_AO])
{
    const installation_t *in = &g_inst;

    memset(fb_do, IOB_FB_OFF, MAX_DO);
    memset(fb_ao, 0, MAX_AO);

    for (uint8_t g = 0u; g < in->n_groups; g++) {
        uint8_t best = NO_OBJ;
        for (uint8_t i = 0u; i < in->n_gens; i++) {
            const gen_cfg_t *c = &in->gen[i];
            if (c->group == g && c->hors_service == 0u &&
                (best == NO_OBJ || c->rank < in->gen[best].rank)) {
                best = i;
            }
        }
        if (best == NO_OBJ) {
            continue;
        }
        const gen_cfg_t *c = &in->gen[best];
        set_do(fb_do, c->do_enable, IOB_FB_ON);
        if (c->cmd == GEN_CMD_CONSIGNE) {
            set_ao(fb_ao, c->ao_cmd, FB_CONSIGNE_C * c->ao_scale);
        } else if (c->cmd == GEN_CMD_PUISSANCE) {
            set_ao(fb_ao, c->ao_cmd, FB_PUISSANCE_PC * c->ao_scale);
        }
        pump_on(fb_do, c->pump);
    }

    for (uint8_t i = 0u; i < in->n_circ; i++) {
        const circuit_cfg_t *c = &in->circ[i];
        pump_on(fb_do, c->pump);
        if (c->act == ACT_0_10V) {
            set_ao(fb_ao, c->ao_valve, c->par.valve_fallback * 0.1f);
        }
        /* 3 points : ouvre / ferme au repos, la vanne reste où elle est */
    }

    for (uint8_t i = 0u; i < in->n_dhw; i++) {
        const dhw_cfg_t *d = &in->dhw[i];
        pump_on(fb_do, d->pump_charge);
        pump_on(fb_do, d->pump_boucl);
        set_do(fb_do, d->do_valid, IOB_FB_ON);
    }

    set_do(fb_do, in->do_alarme, IOB_FB_ON);
}
