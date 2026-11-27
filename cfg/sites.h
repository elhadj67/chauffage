/*
 * sites.h - Configurations de site disponibles.
 *
 * Une configuration de site décrit l'installation avec les fonctions
 * inst_add_*() (app/installation.h). Pour un nouveau site : copier un
 * fichier cfg/site_*.c, décrire les équipements, ajouter la fonction ici.
 */
#ifndef SITES_H
#define SITES_H

#include "installation.h"

/* Chaufferie gaz du 20-28 rue du Transvaal (schéma EXE du 28/02/2024). */
void site_transvaal(installation_t *in);

/* Démonstration multi-énergies : groupe scolaire + internat, 2 groupes de
 * production, 6 générateurs de 5 types, 5 circuits, 2 ballons. */
void site_demo(installation_t *in);

#endif /* SITES_H */
