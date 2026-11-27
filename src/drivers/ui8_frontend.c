/*
 * ui8_frontend.c - Mesures du module UI-8.
 */
#include "ui8_frontend.h"
#include <string.h>

#define SAT_CODE 8388000          /* proche de la pleine échelle : saturation */

void ui8_init(ui8_t *u, ads124s08_t *adc, const ui8_switch_t *sw)
{
    memset(u, 0, sizeof(*u));
    u->adc = adc;
    u->sw = *sw;
    for (uint8_t ch = 0u; ch < UI8_CH; ch++) {
        u->cal[ch].gain = 1.0f;
        u->sw.set_switches(u->sw.ctx, ch, 0u);
    }
    u->sw.force_mux(u->sw.ctx, 0xFFu);
}

void ui8_set_mode(ui8_t *u, uint8_t ch, ui8_mode_t mode)
{
    if (ch < UI8_CH) {
        u->mode[ch] = mode;
    }
}

void ui8_tick_1s(ui8_t *u)
{
    for (uint8_t ch = 0u; ch < UI8_CH; ch++) {
        if (u->shunt_lock_s[ch] > 0u) {
            u->shunt_lock_s[ch]--;
        }
    }
}

static bool saturated(int32_t code)
{
    return code >= SAT_CODE || code <= -SAT_CODE;
}

/* Remet toutes les voies au repos (aucun courant injecté dans le bus COM). */
static void all_idle(ui8_t *u)
{
    u->sw.force_mux(u->sw.ctx, 0xFFu);
    for (uint8_t c = 0u; c < UI8_CH; c++) {
        /* les shunts 4-20 mA restent fermés : la boucle doit rester alimentée */
        uint8_t keep = (u->mode[c] == UI8_MODE_MA && u->shunt_lock_s[c] == 0u) ? UI8_SW_SH : 0u;
        u->sw.set_switches(u->sw.ctx, c, keep);
    }
}

float ui8_measure(ui8_t *u, uint8_t ch, bool *fault)
{
    ads_conv_cfg_t cfg;
    int32_t c1 = 0, c2 = 0;
    float v = 0.0f;

    *fault = false;
    if (ch >= UI8_CH || u->adc == 0 || !u->adc->ok) {
        *fault = true;
        return 0.0f;
    }
    all_idle(u);

    switch (u->mode[ch]) {
    case UI8_MODE_PT1000:
    case UI8_MODE_PT100: {
        bool pt100 = (u->mode[ch] == UI8_MODE_PT100);
        float gain = pt100 ? 16.0f : 2.0f;
        u->sw.force_mux(u->sw.ctx, ch);
        cfg.inpmux = ADS_MUX(ch, UI8_AIN_COM);
        cfg.pga = ADS_PGA_GAIN(pt100 ? 4u : 1u);
        cfg.ref = ADS_REF_EXT0;               /* REFP0 = COM, REFN0 = bas de R_REF */
        cfg.idacmag = pt100 ? ADS_IMAG_500UA : ADS_IMAG_250UA;
        cfg.idacmux = ADS_IDACMUX(ADS_IDAC_OFF, UI8_AIN_IDAC);
        if (!ads_convert(u->adc, &cfg, &c1) || saturated(c1)) {
            *fault = true;
        }
        /* ratiométrique : R = R_REF x code / (gain x 2^23), sans dépendre de l'IDAC */
        v = UI8_R_REF * (float)c1 / (gain * ADS_FULL_SCALE) - u->r_lead[ch];
        break;
    }
    case UI8_MODE_NTC:
        u->sw.set_switches(u->sw.ctx, ch, UI8_SW_PU);
        cfg.pga = ADS_PGA_BYPASS;
        cfg.ref = ADS_REF_INT;
        cfg.idacmag = ADS_IMAG_OFF;
        cfg.idacmux = ADS_IDACMUX(ADS_IDAC_OFF, ADS_IDAC_OFF);
        cfg.inpmux = ADS_MUX(ch, UI8_AIN_COM);              /* tension aux bornes de la CTN */
        bool ok1 = ads_convert(u->adc, &cfg, &c1);
        cfg.inpmux = ADS_MUX(UI8_AIN_COM, ADS_AINCOM);      /* tension aux bornes de R_REF  */
        bool ok2 = ads_convert(u->adc, &cfg, &c2);
        if (!ok1 || !ok2) {
            *fault = true;
        } else if (c2 <= 16) {
            v = 1.0e7f;                                     /* circuit ouvert ou contact ouvert */
        } else {
            v = UI8_R_REF * (float)c1 / (float)c2 - u->r_lead[ch];
        }
        break;
    case UI8_MODE_MA:
        if (u->shunt_lock_s[ch] > 0u) {
            *fault = true;                                  /* shunt ouvert après surintensité */
            break;
        }
        u->sw.set_switches(u->sw.ctx, ch, UI8_SW_SH);
        cfg.inpmux = ADS_MUX(ch, ADS_AINCOM);
        cfg.pga = ADS_PGA_BYPASS;
        cfg.ref = ADS_REF_INT;
        cfg.idacmag = ADS_IMAG_OFF;
        cfg.idacmux = ADS_IDACMUX(ADS_IDAC_OFF, ADS_IDAC_OFF);
        if (!ads_convert(u->adc, &cfg, &c1)) {
            *fault = true;
            break;
        }
        v = (float)c1 * UI8_VREF_INT / ADS_FULL_SCALE / UI8_R_SHUNT * 1000.0f;
        if (v > UI8_OVERCURRENT_MA || saturated(c1)) {
            /* 24 V sur la borne : shunt ouvert immédiatement, réessai plus tard */
            u->sw.set_switches(u->sw.ctx, ch, 0u);
            u->shunt_lock_s[ch] = UI8_SHUNT_LOCK_S;
            u->n_overcurrent++;
            *fault = true;
        }
        break;
    case UI8_MODE_V:
        u->sw.set_switches(u->sw.ctx, ch, UI8_SW_DIV);
        cfg.inpmux = ADS_MUX(ch, ADS_AINCOM);
        cfg.pga = ADS_PGA_BYPASS;
        cfg.ref = ADS_REF_INT;
        cfg.idacmag = ADS_IMAG_OFF;
        cfg.idacmux = ADS_IDACMUX(ADS_IDAC_OFF, ADS_IDAC_OFF);
        if (!ads_convert(u->adc, &cfg, &c1) || saturated(c1)) {
            *fault = true;
        }
        v = (float)c1 * UI8_VREF_INT / ADS_FULL_SCALE * (UI8_R_SENSE + UI8_R_DIVLOW) / UI8_R_DIVLOW;
        break;
    default:
        *fault = true;
        break;
    }
    all_idle(u);
    return v * u->cal[ch].gain + u->cal[ch].offset;
}
