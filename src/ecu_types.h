/*
 * ecu_types.h - Types communs et capacités de l'ECU chaufferie.
 *
 * L'installation (nombre de bâtiments, générateurs, ballons, pompes...) est
 * décrite par une configuration (app/installation.h) : aucune E/S n'est
 * figée dans le code. Les capacités ci-dessous dimensionnent la mémoire
 * statique (pas d'allocation dynamique, compatible cible embarquée).
 */
#ifndef ECU_TYPES_H
#define ECU_TYPES_H

#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>

/* ---- Voies d'E/S ---- */
#define MAX_AI        64u
#define MAX_DI        64u
#define MAX_DO        64u
#define MAX_AO        32u

/* ---- Objets de l'installation ---- */
#define MAX_GROUPS    4u     /* groupes de production (un collecteur chacun) */
#define MAX_GENS      8u     /* générateurs : chaudières, PAC, sous-stations  */
#define MAX_CIRCUITS  12u    /* circuits de chauffage (bâtiments, zones)      */
#define MAX_DHW       4u     /* productions d'ECS (ballons)                   */
#define MAX_PUMPS     32u    /* pompes simples ou doubles                     */
#define MAX_SAFETY    16u    /* entrées de sécurité                           */
#define MAX_PRESS     4u     /* capteurs de pression réseau                   */
#define MAX_METERS    8u     /* compteurs à impulsions                        */
#define MAX_SCHED     8u     /* programmes horaires hebdomadaires             */
#define MAX_IO_MODULES 16u   /* modules d'E/S sur le bus CAN FD               */

#define HC_NB_PTS          5u   /* points de la courbe de chauffe */
#define SCHED_MAX_PERIODS  3u   /* plages d'occupation par jour   */
#define NAME_LEN          32u

#define NO_CH   0xFFu           /* voie d'E/S absente */
#define NO_OBJ  0xFFu           /* objet absent       */

/* Horodatage fourni par la RTC. dow : 0 = lundi ... 6 = dimanche. */
typedef struct {
    uint32_t day_count;  /* jours écoulés depuis la mise en service */
    uint8_t  dow;
    uint8_t  hour;
    uint8_t  min;
    uint8_t  sec;
} ecu_time_t;

#endif /* ECU_TYPES_H */
