/*
 * io_hal.h - Interface matérielle de l'ECU, par numéro de voie.
 *
 * L'affectation des voies aux équipements est faite par la configuration
 * de l'installation (app/installation.h). Implémentations :
 *  - sim/hal_sim.c          E/S directes sur l'image du simulateur (PC) ;
 *  - hal/iobus/io_hal_iobus.c  E/S réparties sur les modules du bus CAN FD
 *                           (cible, et simulateur avec modules simulés).
 * L'heure et le chien de garde sont fournis par la plateforme.
 */
#ifndef IO_HAL_H
#define IO_HAL_H

#include "ecu_types.h"

void     hal_init(void);

/* Appelée par ecu_init() une fois la configuration validée : répartition
 * des voies sur le matériel (modules d'E/S, plan de câblage). */
void     hal_configure(void);

/* Entrée analogique : ohms (Pt100/Pt1000/CTN), mA (4-20 mA) ou V (0-10 V)
 * selon le type déclaré pour la voie. Voie indisponible (module absent) :
 * valeur hors plage, vue comme un défaut de sonde. */
float    hal_ai_read(uint8_t ch);

/* Niveau électrique de l'entrée TOR : true = contact fermé. Module absent :
 * contact vu ouvert (une sécurité NF déclenche : repli sûr). */
bool     hal_di_read(uint8_t ch);

/* Compteur d'impulsions cumulé (entrées de comptage). */
uint32_t hal_pulse_count(uint8_t ch);

void     hal_do_write(uint8_t ch, bool on);
void     hal_ao_write(uint8_t ch, float volts);   /* 0..10 V */

/* Forçage manuel d'une sortie TOR : -1 automatique, 0 forcée à l'arrêt,
 * 1 forcée en marche. */
int8_t   hal_do_override(uint8_t ch);

/* Diagnostic des modules d'E/S (0 module pour des E/S directes). */
uint8_t  hal_io_module_count(void);
bool     hal_io_module_ok(uint8_t idx);
void     hal_io_module_name(uint8_t idx, char *buf, size_t len);

void     hal_get_time(ecu_time_t *t);
void     hal_watchdog_kick(void);

#endif /* IO_HAL_H */
