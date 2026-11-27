/*
 * ads124s08.h - Pilote du convertisseur TI ADS124S08 (24 bits, 12 entrées,
 * 2 sources de courant), indépendant du microcontrôleur.
 *
 * Accès matériel par fonctions de rappel : transfert SPI (mode 1, CS géré
 * par l'appelant autour de chaque trame), lecture de la broche DRDY, attente.
 * Les codes de registres suivent la datasheet SBAS660 ; à revérifier lors
 * de la mise en service sur carte (plan d'essais, étape B1).
 */
#ifndef ADS124S08_H
#define ADS124S08_H

#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>

/* Commandes */
#define ADS_CMD_NOP     0x00u
#define ADS_CMD_WAKEUP  0x02u
#define ADS_CMD_PWRDOWN 0x04u
#define ADS_CMD_RESET   0x06u
#define ADS_CMD_START   0x08u
#define ADS_CMD_STOP    0x0Au
#define ADS_CMD_RDATA   0x12u
#define ADS_CMD_RREG    0x20u
#define ADS_CMD_WREG    0x40u

/* Registres */
#define ADS_REG_ID       0x00u
#define ADS_REG_STATUS   0x01u
#define ADS_REG_INPMUX   0x02u
#define ADS_REG_PGA      0x03u
#define ADS_REG_DATARATE 0x04u
#define ADS_REG_REF      0x05u
#define ADS_REG_IDACMAG  0x06u
#define ADS_REG_IDACMUX  0x07u
#define ADS_REG_VBIAS    0x08u
#define ADS_REG_SYS      0x09u
#define ADS_NREGS        0x12u

/* Champs utiles */
#define ADS_AINCOM          12u
#define ADS_MUX(p, n)       ((uint8_t)(((p) << 4) | (n)))
#define ADS_PGA_BYPASS      0x00u
#define ADS_PGA_GAIN(g)     ((uint8_t)(0x08u | (g)))   /* g : 0=1, 1=2, 2=4, 3=8, 4=16 ... */
#define ADS_DR_20SPS_1SHOT  0x34u   /* conversion unique, filtre faible latence, 20 éch./s */
#define ADS_REF_EXT0        0x32u   /* REFP0/REFN0, tampons coupés, réf. interne active */
#define ADS_REF_INT         0x3Au   /* référence interne 2,5 V, active en permanence    */
#define ADS_IMAG_OFF        0x00u
#define ADS_IMAG_250UA      0x04u
#define ADS_IMAG_500UA      0x05u
#define ADS_IDACMUX(i2, i1) ((uint8_t)(((i2) << 4) | (i1)))
#define ADS_IDAC_OFF        0x0Fu

#define ADS_FULL_SCALE      8388608.0f      /* 2^23 */

typedef struct {
    /* Transfert SPI plein duplex de n octets (CS actif pendant la trame). */
    void (*xfer)(void *ctx, const uint8_t *tx, uint8_t *rx, size_t n);
    bool (*drdy)(void *ctx);            /* true = conversion prête (DRDY bas) */
    void (*delay_us)(void *ctx, uint32_t us);
    void *ctx;
} ads_bus_t;

typedef struct {
    ads_bus_t bus;
    bool      ok;
    uint32_t  n_timeouts;
} ads124s08_t;

typedef struct {
    uint8_t inpmux;
    uint8_t pga;
    uint8_t ref;
    uint8_t idacmag;
    uint8_t idacmux;
} ads_conv_cfg_t;

bool ads_init(ads124s08_t *d, const ads_bus_t *bus);
void ads_wreg(ads124s08_t *d, uint8_t reg, const uint8_t *val, uint8_t n);
void ads_rreg(ads124s08_t *d, uint8_t reg, uint8_t *val, uint8_t n);
/* Configure, lance une conversion unique, attend DRDY et lit le code signé. */
bool ads_convert(ads124s08_t *d, const ads_conv_cfg_t *cfg, int32_t *code);

#endif /* ADS124S08_H */
