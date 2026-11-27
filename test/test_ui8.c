/*
 * test_ui8.c - Tests du pilote ADS124S08 et du frontal UI-8 sur un modèle
 * simulé de la puce (registres, commandes SPI) et du circuit (IDAC,
 * multiplexeur, bus COM, R_REF, tirage, diviseur, shunt).
 *
 * Ce modèle vérifie la cohérence du pilote avec le circuit spécifié dans
 * hw/UI8_SPEC.md ; la conformité à la vraie puce se vérifie sur carte
 * (doc/PLAN_ESSAIS.md, B1).
 */
#include <stdio.h>
#include <math.h>
#include <string.h>
#include "ads124s08.h"
#include "ui8_frontend.h"

static int s_fail, s_run;
#define CHECK(cond) do { s_run++; if (!(cond)) { s_fail++; \
    printf("  ECHEC %s:%d : %s\n", __FILE__, __LINE__, #cond); } } while (0)
#define NEAR(a, b, eps) CHECK(fabs((double)(a) - (double)(b)) <= (eps))

/* ======================================================================= */
/*  Modèle de la puce et du circuit                                        */
/* ======================================================================= */

typedef enum { LOAD_NONE = 0, LOAD_RES, LOAD_VSRC, LOAD_ISRC } load_t;

typedef struct {
    uint8_t  reg[ADS_NREGS];
    int32_t  code;
    bool     drdy;
    uint32_t n_start;
    /* circuit */
    uint8_t  sw[UI8_CH];
    uint8_t  mux;
    load_t   load[UI8_CH];
    double   val[UI8_CH];     /* ohms, volts ou mA selon la charge */
} chip_t;

static chip_t s_chip;

static double idac_a(uint8_t mag)
{
    static const double t[10] = { 0, 10e-6, 50e-6, 100e-6, 250e-6, 500e-6, 750e-6, 1e-3, 1.5e-3, 2e-3 };
    return (mag & 0x0Fu) < 10u ? t[mag & 0x0Fu] : 0.0;
}

/* Résolution du bus COM : courants injectés par l'IDAC et les tirages. */
static double v_com(void)
{
    double i_idac = 0.0;
    uint8_t i1 = s_chip.reg[ADS_REG_IDACMUX] & 0x0Fu;
    if (i1 == UI8_AIN_IDAC && s_chip.mux < UI8_CH && s_chip.load[s_chip.mux] == LOAD_RES) {
        i_idac = idac_a(s_chip.reg[ADS_REG_IDACMAG]);
    }
    double v = 0.0;
    for (int it = 0; it < 60; it++) {
        double i = i_idac;
        for (uint8_t k = 0; k < UI8_CH; k++) {
            if ((s_chip.sw[k] & UI8_SW_PU) && s_chip.load[k] == LOAD_RES) {
                i += (2.5 - v) / (10000.0 + s_chip.val[k]);
            }
        }
        v = i * UI8_R_REF;
    }
    return v;
}

static double v_ain(uint8_t ain, double vcom)
{
    if (ain == UI8_AIN_COM) {
        return vcom;
    }
    if (ain == ADS_AINCOM) {
        return 0.0;
    }
    if (ain >= UI8_CH) {
        return 0.0;
    }
    uint8_t k = ain;
    switch (s_chip.load[k]) {
    case LOAD_RES: {
        double i = 0.0;
        if (s_chip.mux == k && (s_chip.reg[ADS_REG_IDACMUX] & 0x0Fu) == UI8_AIN_IDAC) {
            i += idac_a(s_chip.reg[ADS_REG_IDACMAG]);
        }
        if (s_chip.sw[k] & UI8_SW_PU) {
            i += (2.5 - vcom) / (10000.0 + s_chip.val[k]);
        }
        return vcom + i * s_chip.val[k];
    }
    case LOAD_VSRC:
        if (s_chip.sw[k] & UI8_SW_SH) {
            /* tension sur un shunt fermé : courant limité par la source (~10 ohm) */
            double i = s_chip.val[k] / (100.05 + 10.0);
            return fmin(i * 100.05, 5.3);
        }
        if (s_chip.sw[k] & UI8_SW_DIV) {
            return s_chip.val[k] * 3320.0 / (10000.0 + 3320.0);
        }
        return fmin(s_chip.val[k], 5.3);      /* écrêtage sur le rail AVDD */
    case LOAD_ISRC:
        if (s_chip.sw[k] & UI8_SW_SH) {
            return s_chip.val[k] / 1000.0 * 100.05;
        }
        return 5.3;                            /* boucle ouverte : compliance de l'émetteur */
    default:
        return vcom;                           /* borne en l'air */
    }
}

static void convert(void)
{
    uint8_t inp = s_chip.reg[ADS_REG_INPMUX], pga = s_chip.reg[ADS_REG_PGA];
    uint8_t refsel = (uint8_t)((s_chip.reg[ADS_REG_REF] >> 2) & 3u);
    double vc = v_com();
    double vin = v_ain((uint8_t)(inp >> 4), vc) - v_ain((uint8_t)(inp & 0x0Fu), vc);
    double vref = (refsel == 0u) ? vc : 2.5;
    double gain = (pga & 0x08u) ? (double)(1u << (pga & 7u)) : 1.0;
    double c = (vref > 1e-9) ? 8388608.0 * gain * vin / vref : 8388607.0;
    if (c > 8388607.0) c = 8388607.0;
    if (c < -8388608.0) c = -8388608.0;
    s_chip.code = (int32_t)lround(c);
    s_chip.drdy = true;
    s_chip.n_start++;
}

static void xfer(void *ctx, const uint8_t *tx, uint8_t *rx, size_t n)
{
    (void)ctx;
    memset(rx, 0, n);
    uint8_t c = tx[0];
    if (c == ADS_CMD_RESET) {
        memset(s_chip.reg, 0, sizeof(s_chip.reg));
        s_chip.reg[ADS_REG_ID] = 0x00u;
    } else if (c == ADS_CMD_START) {
        convert();
    } else if (c == ADS_CMD_RDATA) {
        uint32_t u = (uint32_t)s_chip.code & 0xFFFFFFu;
        rx[1] = (uint8_t)(u >> 16);
        rx[2] = (uint8_t)(u >> 8);
        rx[3] = (uint8_t)u;
        s_chip.drdy = false;
    } else if ((c & 0xE0u) == ADS_CMD_WREG) {
        for (size_t i = 0; i < (size_t)tx[1] + 1u && 2u + i < n; i++) {
            s_chip.reg[(c & 0x1Fu) + i] = tx[2 + i];
        }
    } else if ((c & 0xE0u) == ADS_CMD_RREG) {
        for (size_t i = 0; i < (size_t)tx[1] + 1u && 2u + i < n; i++) {
            rx[2 + i] = s_chip.reg[(c & 0x1Fu) + i];
        }
    }
}

static bool drdy(void *ctx) { (void)ctx; return s_chip.drdy; }
static void delay_us(void *ctx, uint32_t us) { (void)ctx; (void)us; }
static void set_sw(void *ctx, uint8_t ch, uint8_t bits) { (void)ctx; s_chip.sw[ch] = bits; }
static void fmux(void *ctx, uint8_t ch) { (void)ctx; s_chip.mux = ch; }

/* ======================================================================= */

static ads124s08_t s_adc;
static ui8_t s_ui;

static void setup(void)
{
    ads_bus_t bus = { xfer, drdy, delay_us, 0 };
    ui8_switch_t sw = { set_sw, fmux, 0 };
    memset(&s_chip, 0, sizeof(s_chip));
    CHECK(ads_init(&s_adc, &bus));
    ui8_init(&s_ui, &s_adc, &sw);
}

static float meas(uint8_t ch, bool *fault)
{
    return ui8_measure(&s_ui, ch, fault);
}

static void test_registers(void)
{
    bool f;
    setup();
    s_chip.load[3] = LOAD_RES;
    s_chip.val[3] = 1385.06;
    ui8_set_mode(&s_ui, 3, UI8_MODE_PT1000);
    (void)meas(3, &f);
    CHECK(s_chip.reg[ADS_REG_INPMUX] == 0x38u);         /* AIN3 - AIN8 (COM) */
    CHECK(s_chip.reg[ADS_REG_PGA] == 0x09u);            /* PGA actif, gain 2 */
    CHECK(s_chip.reg[ADS_REG_DATARATE] == 0x34u);
    CHECK(s_chip.reg[ADS_REG_REF] == 0x32u);            /* REFP0/REFN0       */
    CHECK(s_chip.reg[ADS_REG_IDACMAG] == 0x04u);        /* 250 uA            */
    CHECK(s_chip.reg[ADS_REG_IDACMUX] == 0xFBu);        /* IDAC1 sur AIN11   */
    /* après la mesure : multiplexeur désactivé, aucun tirage ni diviseur */
    CHECK(s_chip.mux == 0xFFu);
    for (uint8_t k = 0; k < UI8_CH; k++) {
        CHECK(s_chip.sw[k] == 0u);
    }
}

static void test_modes(void)
{
    bool f;
    setup();
    /* Pt1000 sur 3 voies, dont une seule excitée à la fois */
    const double r[3] = { 1000.0, 1385.06, 1573.25 };
    for (uint8_t k = 0; k < 3; k++) {
        s_chip.load[k] = LOAD_RES;
        s_chip.val[k] = r[k];
        ui8_set_mode(&s_ui, k, UI8_MODE_PT1000);
    }
    for (uint8_t k = 0; k < 3; k++) {
        NEAR(meas(k, &f), r[k], 0.01);
        CHECK(!f);
    }
    /* Pt100 2 fils */
    s_chip.load[3] = LOAD_RES;
    s_chip.val[3] = 138.51;
    ui8_set_mode(&s_ui, 3, UI8_MODE_PT100);
    NEAR(meas(3, &f), 138.51, 0.002);
    /* CTN 10k, et compensation de câble */
    s_chip.load[4] = LOAD_RES;
    s_chip.val[4] = 10000.0;
    ui8_set_mode(&s_ui, 4, UI8_MODE_NTC);
    NEAR(meas(4, &f), 10000.0, 0.5);
    s_ui.r_lead[4] = 2.0f;
    NEAR(meas(4, &f), 9998.0, 0.5);
    s_ui.r_lead[4] = 0.0f;
    s_chip.val[4] = 412000.0;                            /* -40 C */
    NEAR(meas(4, &f), 412000.0, 50.0);
    /* contact fermé / ouvert */
    s_chip.val[4] = 0.5;
    CHECK(meas(4, &f) < 5.0f && !f);
    s_chip.load[4] = LOAD_NONE;
    CHECK(meas(4, &f) > 1.0e6f);
    /* 0-10 V */
    s_chip.load[5] = LOAD_VSRC;
    s_chip.val[5] = 7.5;
    ui8_set_mode(&s_ui, 5, UI8_MODE_V);
    NEAR(meas(5, &f), 7.5, 0.001);
    CHECK(!f);
    /* 4-20 mA, shunt maintenu fermé entre deux mesures (boucle alimentée) */
    s_chip.load[6] = LOAD_ISRC;
    s_chip.val[6] = 12.0;
    ui8_set_mode(&s_ui, 6, UI8_MODE_MA);
    NEAR(meas(6, &f), 12.0 * 100.05 / 100.0, 0.001);    /* Rds(on) : +0,05 %, étalonnable */
    CHECK(s_chip.sw[6] == UI8_SW_SH);
}

static void test_faults(void)
{
    bool f;
    setup();
    /* sonde Pt1000 coupée : saturation -> défaut */
    s_chip.load[0] = LOAD_NONE;
    ui8_set_mode(&s_ui, 0, UI8_MODE_PT1000);
    (void)meas(0, &f);
    CHECK(f);
    /* 0-10 V hors gamme (24 V) : saturation */
    s_chip.load[1] = LOAD_VSRC;
    s_chip.val[1] = 24.0;
    ui8_set_mode(&s_ui, 1, UI8_MODE_V);
    (void)meas(1, &f);
    CHECK(f);
    /* 24 V sur une entrée 4-20 mA : shunt ouvert aussitôt, réessai après 10 s */
    s_chip.load[2] = LOAD_VSRC;
    s_chip.val[2] = 24.0;
    ui8_set_mode(&s_ui, 2, UI8_MODE_MA);
    (void)meas(2, &f);
    CHECK(f && s_ui.n_overcurrent == 1u && s_chip.sw[2] == 0u);
    (void)meas(2, &f);
    CHECK(f && s_ui.n_overcurrent == 1u && s_chip.sw[2] == 0u);   /* pas de nouvel essai */
    for (int i = 0; i < 10; i++) {
        ui8_tick_1s(&s_ui);
    }
    s_chip.load[2] = LOAD_ISRC;
    s_chip.val[2] = 4.0;
    NEAR(meas(2, &f), 4.0 * 100.05 / 100.0, 0.001);
    CHECK(!f);
    /* boucle 4-20 mA ouverte : 0 mA ou saturation */
    s_chip.load[2] = LOAD_NONE;
    float v = meas(2, &f);
    CHECK(f || v < 3.6f);
}

static bool never(void *ctx) { (void)ctx; return false; }

static void test_adc_timeout(void)
{
    bool f;
    setup();
    s_adc.bus.drdy = never;
    s_chip.load[0] = LOAD_RES;
    s_chip.val[0] = 1000.0;
    ui8_set_mode(&s_ui, 0, UI8_MODE_PT1000);
    (void)meas(0, &f);
    CHECK(f && s_adc.n_timeouts == 1u);
}

int main(void)
{
    test_registers();
    test_modes();
    test_faults();
    test_adc_timeout();
    printf("%d verifications (UI-8), %d echec(s)\n", s_run, s_fail);
    return s_fail ? 1 : 0;
}
