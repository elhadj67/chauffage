/*
 * canfd_sim.h - Bus CAN FD simulé et modules d'E/S simulés.
 *
 * Les modules exécutent le vrai cœur de firmware (src/iomod) ; leurs bornes
 * sont l'image g_sim_io (sondes, contacts, relais, sorties 0-10 V) que le
 * modèle thermique lit et écrit, selon le plan de câblage du maître. On peut
 * couper un module, faire taire la CPU, actionner un commutateur de forçage,
 * espionner ou injecter des trames (tests de sécurité).
 */
#ifndef CANFD_SIM_H
#define CANFD_SIM_H

#include "iobus.h"
#include "iomod.h"

typedef struct {
    uint32_t frames;            /* trames transmises sur le bus     */
    uint32_t frames_to_master;
    uint32_t frames_to_modules;
} canfd_sim_stats_t;

/* Fait avancer le bus de ms millisecondes. cpu_alive = false : le maître
 * ne parle plus (CPU gelée), les modules continuent seuls. */
void canfd_sim_run(uint32_t ms, bool cpu_alive);

void canfd_sim_module_power(uint8_t idx, bool on);
bool canfd_sim_module_powered(uint8_t idx);
void canfd_sim_set_override(uint8_t do_ch, uint8_t ovr);   /* IOB_OVR_* */

iomod_t *canfd_sim_module(uint8_t idx);
const canfd_sim_stats_t *canfd_sim_stats(void);

/* Tests : dernière trame émise par le maître pour (fonction, adresse),
 * injection d'une trame vers les modules ou vers le maître. */
bool canfd_sim_last_master_frame(uint8_t fn, uint8_t addr, iob_frame_t *f);
void canfd_sim_inject_to_modules(const iob_frame_t *f);
void canfd_sim_inject_to_master(const iob_frame_t *f);

#endif /* CANFD_SIM_H */
