/*
 * sensors.c - Acquisition des voies analogiques.
 */
#include "sensors.h"
#include "installation.h"
#include "io_hal.h"
#include "alarms.h"
#include "ecu_util.h"
#include <math.h>

/* IEC 60751 (Callendar-Van Dusen), T >= 0 ; l'erreur sous 0 °C reste < 0,02 K
 * jusqu'à -40 °C, négligeable pour une sonde extérieure. */
#define PT_A   3.9083e-3f
#define PT_B   (-5.775e-7f)

#define NTC_R25  10000.0f
#define NTC_B    3977.0f

#define MA_MIN   3.6f      /* NAMUR NE43 */
#define MA_MAX   21.0f
#define V_MIN    -0.2f
#define V_MAX    10.5f

#define FAULT_DELAY_S 3u

typedef struct {
    float    filt;
    bool     init;
    bool     fault;
    uint32_t bad_cnt;
} sensor_t;

static sensor_t s_sens[MAX_AI];

static float cvd_to_celsius(float r_ohm, float r0)
{
    float d = PT_A * PT_A - 4.0f * PT_B * (1.0f - r_ohm / r0);
    if (d < 0.0f) {
        d = 0.0f;
    }
    return (-PT_A + sqrtf(d)) / (2.0f * PT_B);
}

float pt1000_to_celsius(float r_ohm) { return cvd_to_celsius(r_ohm, 1000.0f); }

float celsius_to_pt1000(float t)
{
    return 1000.0f * (1.0f + PT_A * t + PT_B * t * t);
}

float ntc10k_to_celsius(float r_ohm)
{
    if (r_ohm <= 1.0f) {
        r_ohm = 1.0f;
    }
    return 1.0f / (1.0f / 298.15f + logf(r_ohm / NTC_R25) / NTC_B) - 273.15f;
}

float celsius_to_ntc10k(float t)
{
    return NTC_R25 * expf(NTC_B * (1.0f / (t + 273.15f) - 1.0f / 298.15f));
}

/* Conversion selon le type ; *bad = valeur hors plage physique. */
static float convert(const ai_cfg_t *a, float raw, bool *bad)
{
    switch ((ai_type_t)a->type) {
    case AI_PT1000:
        *bad = raw < 800.0f || raw > 1580.0f;          /* -51..+152 °C */
        return pt1000_to_celsius(raw);
    case AI_PT100:
        *bad = raw < 80.0f || raw > 158.0f;
        return cvd_to_celsius(raw, 100.0f);
    case AI_NTC10K:
        *bad = raw < 300.0f || raw > 400000.0f;        /* ~+110..-50 °C */
        return ntc10k_to_celsius(raw);
    case AI_MA_4_20:
        *bad = raw < MA_MIN || raw > MA_MAX;
        return a->lo + (raw - 4.0f) * (a->hi - a->lo) / 16.0f;
    case AI_V_0_10:
        *bad = raw < V_MIN || raw > V_MAX;
        return a->lo + raw * (a->hi - a->lo) / 10.0f;
    default:
        *bad = true;
        return 0.0f;
    }
}

void sensors_init(void)
{
    for (unsigned i = 0u; i < MAX_AI; i++) {
        s_sens[i].filt = 0.0f;
        s_sens[i].init = false;
        s_sens[i].fault = false;
        s_sens[i].bad_cnt = 0u;
    }
}

void sensors_update(float dt)
{
    for (uint8_t i = 0u; i < g_inst.n_ai; i++) {
        const ai_cfg_t *a = &g_inst.ai[i];
        sensor_t *s = &s_sens[i];
        bool bad;
        float val = convert(a, hal_ai_read(i), &bad);

        s->fault = ton(&s->bad_cnt, bad, FAULT_DELAY_S);
        if (!bad) {
            if (!s->init) {
                s->filt = val;
                s->init = true;
            } else {
                s->filt = lowpass(s->filt, val, dt, a->tau_s);
            }
        }
        alarm_set(ALC_CAPTEUR, i, s->fault);
    }
}

float sensor_val(uint8_t ch)
{
    return (ch < MAX_AI) ? s_sens[ch].filt : 0.0f;
}

bool sensor_ok(uint8_t ch)
{
    return ch != NO_CH && ch < g_inst.n_ai && s_sens[ch].init && !s_sens[ch].fault;
}
