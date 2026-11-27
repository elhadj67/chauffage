/*
 * io.h - Accès logique aux E/S : polarité NO/NF des entrées, voies absentes
 * (NO_CH) ignorées. Les modules applicatifs n'appellent pas la HAL directement.
 */
#ifndef IO_H
#define IO_H

#include "ecu_types.h"

/* true = information active (défaut présent, manque d'eau, AU enclenché...). */
bool io_di_active(uint8_t ch);
void io_do(uint8_t ch, bool on);
void io_ao(uint8_t ch, float volts);

#endif /* IO_H */
