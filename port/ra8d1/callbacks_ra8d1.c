/*
 * callbacks_ra8d1.c - Rappels des pilotes FSP de la carte CPU RA8D1 qui ne sont
 * pas encore utilisés par l'ECU. Ils doivent exister pour l'édition de liens
 * (noms déclarés dans port/ra8d1/fsp_ra8d1/configuration.xml).
 *
 * Seule la coupure d'alimentation a déjà un rôle : elle lève un drapeau lu par
 * la tâche de régulation pour sauver l'état en FRAM avant l'extinction.
 */
#include "hal_data.h"
#include "port_ra8d1.h"

volatile bool g_coupure_alim;                 /* lu par la tâche ECU */

void irq_coupure_callback(external_irq_callback_args_t *p_args)
{
    (void)p_args;
    g_coupure_alim = true;
}

void irq_tactile_callback(external_irq_callback_args_t *p_args)    { (void)p_args; }   /* IHM : à venir */
void uart_console_callback(uart_callback_args_t *p_args)           { (void)p_args; }   /* console : à venir */
void uart_terrain_callback(uart_callback_args_t *p_args)           { (void)p_args; }   /* RS-485 terrain */
void spi_fram_callback(spi_callback_args_t *p_args)                { (void)p_args; }   /* FRAM : à venir */
void i2c_ihm_callback(i2c_master_callback_args_t *p_args)          { (void)p_args; }   /* tactile, SE */
void adc1_callback(adc_callback_args_t *p_args)                    { (void)p_args; }   /* tensions carte */
void display_callback(display_callback_args_t *p_args)             { (void)p_args; }   /* LVGL : à venir */
