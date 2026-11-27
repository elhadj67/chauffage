/*
 * port_ra8d1.h - Points d'entrée du portage de l'ECU sur la carte CPU RA8D1.
 */
#ifndef PORT_RA8D1_H
#define PORT_RA8D1_H

#include <stdbool.h>

/* Tâches FreeRTOS (créées par ecu_main_thread) */
void iobus_thread(void *arg);
void modbus_thread(void *arg);

/* Tâche principale : à appeler depuis new_thread0_entry() du projet FSP. */
void ecu_main_thread(void *arg);

/* Levé par l'interruption de coupure d'alimentation (IRQ1). */
extern volatile bool g_coupure_alim;

#endif /* PORT_RA8D1_H */
