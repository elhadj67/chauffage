/*
 * modbus.h - Esclave Modbus RTU (RS485) pour la GTB / supervision.
 *
 * Fonctions supportées : 03 (holding), 04 (input), 06, 16.
 * Table des registres : doc/ARCHITECTURE.md §6.
 */
#ifndef MODBUS_H
#define MODBUS_H

#include <stdint.h>

#define MB_MAX_FRAME 256u

uint16_t modbus_crc16(const uint8_t *buf, uint16_t len);

/* Traite une trame complète reçue. Retourne la longueur de la réponse écrite
 * dans resp (0 = pas de réponse : autre esclave, broadcast, CRC faux). */
uint16_t modbus_rtu_process(uint8_t slave_addr, const uint8_t *req, uint16_t len,
                            uint8_t *resp);

#endif /* MODBUS_H */
