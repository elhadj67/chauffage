/*
 * Contenu à placer dans src/new_thread0_entry.c du projet FSP (fichier créé une
 * seule fois par RASC, jamais écrasé ensuite). Il délègue le démarrage à l'ECU.
 */
#include "new_thread0.h"
#include "port_ra8d1.h"

void new_thread0_entry(void *pvParameters)
{
    ecu_main_thread(pvParameters);
}
