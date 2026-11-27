/*
 * ads124s08.c - Pilote ADS124S08.
 */
#include "ads124s08.h"
#include <string.h>

#define DRDY_TIMEOUT_US  200000u    /* 4 périodes à 20 éch./s */
#define DRDY_POLL_US     500u

static void cmd(ads124s08_t *d, uint8_t c)
{
    uint8_t rx;
    d->bus.xfer(d->bus.ctx, &c, &rx, 1u);
}

void ads_wreg(ads124s08_t *d, uint8_t reg, const uint8_t *val, uint8_t n)
{
    uint8_t tx[2u + ADS_NREGS], rx[2u + ADS_NREGS];
    if (n == 0u || n > ADS_NREGS) {
        return;
    }
    tx[0] = (uint8_t)(ADS_CMD_WREG | (reg & 0x1Fu));
    tx[1] = (uint8_t)(n - 1u);
    memcpy(&tx[2], val, n);
    d->bus.xfer(d->bus.ctx, tx, rx, (size_t)n + 2u);
}

void ads_rreg(ads124s08_t *d, uint8_t reg, uint8_t *val, uint8_t n)
{
    uint8_t tx[2u + ADS_NREGS] = { 0 }, rx[2u + ADS_NREGS];
    if (n == 0u || n > ADS_NREGS) {
        return;
    }
    tx[0] = (uint8_t)(ADS_CMD_RREG | (reg & 0x1Fu));
    tx[1] = (uint8_t)(n - 1u);
    d->bus.xfer(d->bus.ctx, tx, rx, (size_t)n + 2u);
    memcpy(val, &rx[2], n);
}

bool ads_init(ads124s08_t *d, const ads_bus_t *bus)
{
    uint8_t id = 0u, sys = 0x10u;     /* SYS par défaut, délai de stabilisation conservé */

    d->bus = *bus;
    d->n_timeouts = 0u;
    cmd(d, ADS_CMD_RESET);
    d->bus.delay_us(d->bus.ctx, 2200u);           /* >= 4096 tCLK après RESET */
    ads_rreg(d, ADS_REG_ID, &id, 1u);
    ads_wreg(d, ADS_REG_SYS, &sys, 1u);
    /* l'identifiant de famille (bits 2..0) vaut 0 pour l'ADS124S08 */
    d->ok = (id & 0x07u) == 0u;
    return d->ok;
}

bool ads_convert(ads124s08_t *d, const ads_conv_cfg_t *cfg, int32_t *code)
{
    /* INPMUX, PGA, DATARATE, REF, IDACMAG, IDACMUX en une écriture groupée */
    const uint8_t regs[6] = { cfg->inpmux, cfg->pga, ADS_DR_20SPS_1SHOT, cfg->ref,
                              cfg->idacmag, cfg->idacmux };
    uint8_t tx[4] = { ADS_CMD_RDATA, 0u, 0u, 0u }, rx[4];
    uint32_t waited = 0u;

    ads_wreg(d, ADS_REG_INPMUX, regs, sizeof(regs));
    cmd(d, ADS_CMD_START);
    while (!d->bus.drdy(d->bus.ctx)) {
        if (waited >= DRDY_TIMEOUT_US) {
            d->n_timeouts++;
            return false;
        }
        d->bus.delay_us(d->bus.ctx, DRDY_POLL_US);
        waited += DRDY_POLL_US;
    }
    d->bus.xfer(d->bus.ctx, tx, rx, sizeof(tx));
    uint32_t raw = ((uint32_t)rx[1] << 16) | ((uint32_t)rx[2] << 8) | rx[3];
    *code = (raw & 0x800000u) ? (int32_t)(raw | 0xFF000000u) : (int32_t)raw;
    return true;
}
