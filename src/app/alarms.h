/*
 * alarms.h - Gestion des alarmes par catégorie et par objet : état actif,
 * mémorisation, acquittement, journal horodaté.
 *
 * Identifiant d'alarme = base de la catégorie + index de l'objet
 * (voie, générateur, circuit, pompe...). Le nom est construit à partir du
 * nom de l'objet dans la configuration de l'installation.
 */
#ifndef ALARMS_H
#define ALARMS_H

#include "ecu_types.h"

typedef enum {
    ALC_CAPTEUR = 0,          /* voie AI en défaut                         */
    ALC_SECURITE,             /* entrée de sécurité active                 */
    ALC_PRESSION_BASSE,
    ALC_PRESSION_HAUTE,
    ALC_GEN_DEFAUT,           /* report de défaut d'un générateur          */
    ALC_GEN_SURCHAUFFE,
    ALC_GEN_RETOUR_FROID,     /* retour sous le mini (corrosion)           */
    ALC_PROD_INDISPONIBLE,    /* besoin et aucun générateur disponible     */
    ALC_PROD_INSUFFISANTE,    /* cascade saturée, consigne non atteinte    */
    ALC_CIRC_SURCHAUFFE,
    ALC_CIRC_ECART,
    ALC_POMPE_TETE,           /* index = 2 * pompe + tête                  */
    ALC_POMPE_HS,             /* toutes les têtes en défaut                */
    ALC_ECS_RETOUR_BAS,
    ALC_ECS_TROP_CHAUDE,
    ALC_LEGIO_ECHEC,
    ALC_CHARGE_LENTE,
    ALC_COMPTAGE_EXCES,       /* consommation journalière (fuite d'appoint) */
    ALC_MODULE_ES,            /* module d'E/S absent ou d'un autre type     */
    ALC_FORCAGE,              /* sortie en forçage manuel (index = voie DO) */
    ALC_COUNT
} alarm_cat_t;

typedef enum {
    ALM_PRIO_MAINT = 0,       /* maintenance, sans report général */
    ALM_PRIO_URGENT           /* active le relais de défaut général */
} alarm_prio_t;

typedef struct {
    uint32_t day;
    uint8_t  hour;
    uint8_t  min;
    uint16_t id;
    bool     on;
} alarm_evt_t;

#define ALM_LOG_SIZE 128u

void         alarms_init(void);
void         alarms_set_time(const ecu_time_t *t);
void         alarm_set(alarm_cat_t cat, uint8_t inst, bool cond);
void         alarm_ack_all(void);
bool         alarm_active(alarm_cat_t cat, uint8_t inst);
bool         alarm_latched(alarm_cat_t cat, uint8_t inst);
uint32_t     alarm_count(alarm_cat_t cat, uint8_t inst);
bool         alarm_general(void);

/* Accès par identifiant global (Modbus, journal). */
uint16_t     alarm_total(void);
uint16_t     alarm_id(alarm_cat_t cat, uint8_t inst);
bool         alarm_id_latched(uint16_t id);
alarm_prio_t alarm_id_prio(uint16_t id);
uint16_t     alarm_word(uint8_t w, bool latched);   /* 16 alarmes par mot */
void         alarm_id_name(uint16_t id, char *buf, size_t len);

/* Journal : idx 0 = événement le plus ancien encore présent. */
uint16_t           alarm_log_size(void);
const alarm_evt_t *alarm_log_get(uint16_t idx);

#endif /* ALARMS_H */
