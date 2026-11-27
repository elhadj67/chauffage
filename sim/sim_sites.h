/*
 * sim_sites.h - Pour chaque site : configuration ECU, paramètres physiques
 * du modèle et scénario d'événements (défauts injectés, commandes).
 */
#ifndef SIM_SITES_H
#define SIM_SITES_H

#include "plant.h"

typedef enum {
    EV_COURBE_FAUSSE = 0,  /* t = 0 : courbe du circuit obj décalée de val K  */
    EV_POMPE_CIRCUIT,      /* tête sub de la pompe du circuit obj en panne     */
    EV_SONDE_DEPART,       /* coupure de la sonde départ du circuit obj        */
    EV_SECURITE,           /* entrée de sécurité obj active                    */
    EV_DEFAUT_GEN,         /* générateur obj en défaut                         */
    EV_AUTOTUNE,           /* essai au relais sur le circuit obj               */
    EV_ACQUIT,             /* acquittement des alarmes                          */
    EV_MODULE_HS,          /* module d'E/S obj hors tension (simulation bus)    */
    EV_CPU_HS              /* CPU gelée puis redémarrée (simulation bus)        */
} sim_ev_type_t;

typedef struct {
    sim_ev_type_t type;
    uint8_t  obj;
    uint8_t  sub;
    uint8_t  day;
    uint8_t  hour;
    uint8_t  min;
    uint16_t dur_min;      /* 0 = permanent / instantané */
    float    val;
} sim_event_t;

#define SIM_MAX_EVENTS 16u

typedef struct {
    const char  *key;
    void       (*build)(installation_t *in);
    plant_site_t plant;
    sim_event_t  ev[SIM_MAX_EVENTS];
    uint8_t      n_ev;
} sim_site_t;

const sim_site_t *sim_site_find(const char *key);
const char       *sim_site_list(void);

#endif /* SIM_SITES_H */
