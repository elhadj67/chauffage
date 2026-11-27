/*
 * ui8_frontend.h - Frontal analogique du module UI-8 (hw/UI8_SPEC.md).
 *
 * Par voie k (bornes IN+k / IN-k) :
 *   - excitation : source de courant IDAC1 (broche AIN11) -> multiplexeur
 *     8:1 -> R_FORCE 2,2 k -> IN+k ;
 *   - mesure     : IN+k -> R_SENSE 10 k -> filtre -> AINk (k = 0..7) ;
 *   - retour     : tous les IN- reliés au bus COM -> R_REF 5,11 k -> AGND ;
 *                  COM mesuré sur AIN8 et utilisé comme REFP0 (ratiométrique) ;
 *   - S_PU   : tirage 10 k de IN+k vers REFOUT 2,5 V (CTN, contact) ;
 *   - S_DIV  : bas de diviseur 3,32 k de AINk vers AGND (0-10 V) ;
 *   - Q_SH   : shunt 100 ohm de IN+k vers AGND (4-20 mA).
 * Les commandes S_PU / S_DIV / Q_SH passent par un expandeur d'E/S 24 bits.
 *
 * Modes (= types de voie de l'installation, ai_type_t) :
 *   1 Pt1000 (IDAC 250 uA, gain 2), 2 Pt100 2 fils (IDAC 500 uA, gain 16),
 *   3 CTN 10k et contact (deux conversions, rapport à R_REF),
 *   4 4-20 mA (shunt), 5 0-10 V (diviseur).
 * Valeurs rendues : ohms (1, 2, 3), mA (4), V (5) - le contrat de io_hal.h.
 */
#ifndef UI8_FRONTEND_H
#define UI8_FRONTEND_H

#include "ads124s08.h"

#define UI8_CH        8u
#define UI8_AIN_COM   8u        /* bus de retour COM (haut de R_REF)  */
#define UI8_AIN_IDAC  11u       /* sortie IDAC vers le multiplexeur   */

#define UI8_R_REF     5110.0f
#define UI8_R_SENSE   10000.0f
#define UI8_R_DIVLOW  3320.0f
#define UI8_R_SHUNT   100.0f
#define UI8_VREF_INT  2.5f

typedef enum {
    UI8_MODE_NONE = 0,
    UI8_MODE_PT1000,
    UI8_MODE_PT100,
    UI8_MODE_NTC,
    UI8_MODE_MA,
    UI8_MODE_V
} ui8_mode_t;

typedef struct {
    /* bits : S_PU = 1, S_DIV = 2, Q_SH = 4 pour la voie ch */
    void (*set_switches)(void *ctx, uint8_t ch, uint8_t bits);
    /* multiplexeur d'excitation : voie 0..7, ou 0xFF = désactivé */
    void (*force_mux)(void *ctx, uint8_t ch);
    void *ctx;
} ui8_switch_t;

typedef struct {
    float gain;        /* correction de gain (étalonnage, 1 par défaut) */
    float offset;      /* correction d'offset dans l'unité de la voie   */
} ui8_cal_t;

typedef struct {
    ads124s08_t  *adc;
    ui8_switch_t  sw;
    ui8_mode_t    mode[UI8_CH];
    ui8_cal_t     cal[UI8_CH];
    float         r_lead[UI8_CH];      /* compensation de câble (ohms)        */
    uint16_t      shunt_lock_s[UI8_CH];/* shunt ouvert après surintensité     */
    uint32_t      n_overcurrent;
} ui8_t;

#define UI8_SW_PU   1u
#define UI8_SW_DIV  2u
#define UI8_SW_SH   4u
#define UI8_OVERCURRENT_MA 25.0f
#define UI8_SHUNT_LOCK_S   10u

void  ui8_init(ui8_t *u, ads124s08_t *adc, const ui8_switch_t *sw);
void  ui8_set_mode(ui8_t *u, uint8_t ch, ui8_mode_t mode);
/* Mesure d'une voie ; *fault = true si saturation, surintensité, ADC muet. */
float ui8_measure(ui8_t *u, uint8_t ch, bool *fault);
/* Appel 1 s : réarmement des shunts après surintensité. */
void  ui8_tick_1s(ui8_t *u);

#endif /* UI8_FRONTEND_H */
