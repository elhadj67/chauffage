/*
 * ecu.h - Point d'entrée applicatif de l'ECU chaufferie.
 *
 * Séquence de démarrage sur la cible :
 *   hal_init();
 *   params_set_defaults(&g_par);
 *   <configuration du site> (cfg/site_*.c, ou relecture NVM de g_inst/g_par)
 *   ecu_init();              -> false si la configuration est incohérente :
 *                               l'ECU reste en repli (sorties au repos,
 *                               défaut général) et ecu_config_error() l'explique
 * Puis :
 *   ecu_step_1s()            tâche cyclique 1 s (priorité basse)
 *   modbus_rtu_process()     sur réception d'une trame (silence 3,5 car.)
 */
#ifndef ECU_H
#define ECU_H

#include "ecu_types.h"
#include "installation.h"
#include "circuit.h"
#include "generator.h"
#include "dhw.h"
#include "metering.h"

bool        ecu_init(void);
const char *ecu_config_error(void);
void        ecu_step_1s(void);
void        ecu_request_ack(void);

/* Commandes par circuit. */
void ecu_request_autotune(uint8_t circ);
void ecu_set_room_temp(uint8_t circ, float t_room);   /* sonde radio, GTB */
void ecu_set_flow(uint8_t circ, float m3h);            /* pompe CIM, compteur M-Bus */

/* Accès en lecture pour la supervision / Modbus / journalisation. */
const circuit_t   *ecu_circuit(uint8_t idx);
const gen_t       *ecu_gen(uint8_t idx);
const group_t     *ecu_group(uint8_t idx);
const dhw_t       *ecu_dhw(uint8_t idx);
const pump_pair_t *ecu_pump(uint8_t idx);
const metering_t  *ecu_metering(void);
float              ecu_t_ext(void);
float              ecu_t_ext_moy(void);
bool               ecu_ete(void);

#endif /* ECU_H */
