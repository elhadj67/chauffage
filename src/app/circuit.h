/*
 * circuit.h - Circuit de chauffage générique (loi d'eau) : vanne de mélange
 * 0-10 V ou 3 points, ou circuit direct ; ambiance de référence filaire ou
 * transmise ; identification du modèle thermique et auto-réglage.
 */
#ifndef CIRCUIT_H
#define CIRCUIT_H

#include "ecu_types.h"
#include "installation.h"
#include "control.h"
#include "pump_pair.h"
#include "ident.h"

typedef enum {
    CM_ARRET = 0,
    CM_HORS_GEL,
    CM_REDUIT,
    CM_CONFORT
} circ_mode_t;

/* Grandeurs communes calculées une fois par cycle. */
typedef struct {
    ecu_time_t now;
    float      t_ext;        /* filtrée, ou valeur de repli          */
    bool       t_ext_ok;
    bool       ete;          /* coupure non-chauffage active         */
    float      valve_max;    /* limite du groupe (priorité ECS, retour froid) */
    float      t_coll;       /* départ collecteur du groupe          */
    bool       t_coll_ok;
} circ_ctx_t;

typedef struct {
    uint8_t      idx;
    pump_pair_t *pumps;
    pi_t         pi;
    circ_mode_t  mode;
    float        t_set;
    float        valve;          /* % ouverture voie directe (consigne)    */
    float        act_pos;        /* position estimée (servomoteur 3 points) */
    bool         overtemp;
    bool         relance;        /* optimiseur actif                        */
    uint32_t     dly_ecart;
    bool         at_req;         /* demande d'essai au relais               */
    bool         room_ok;        /* ambiance de référence à jour            */
    bool         room_call;      /* circuit direct : appel de chaleur       */
    float        relance_min;    /* avance de relance calculée [min]        */
    uint16_t     relance_adv;
    bool         relance_init;
    ident_circ_t id;             /* identification du modèle                */
} circuit_t;

void  circuit_init(circuit_t *c, uint8_t idx, pump_pair_t *pumps);
/* Retourne la température de départ demandée au groupe (0 = aucun besoin). */
float circuit_step(circuit_t *c, const circ_ctx_t *ctx);

#endif /* CIRCUIT_H */
