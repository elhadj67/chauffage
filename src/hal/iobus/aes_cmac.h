/*
 * aes_cmac.h - AES-128 (FIPS-197) et AES-CMAC (RFC 4493), implémentation
 * logicielle portable de référence.
 *
 * Sur la cible RA8M1, ces deux fonctions sont remplacées par le moteur
 * cryptographique matériel (RSIP-E51A), avec des clés qui ne quittent pas
 * la partition sécurisée ; l'API reste la même.
 */
#ifndef AES_CMAC_H
#define AES_CMAC_H

#include <stdint.h>
#include <stddef.h>

#define AES_BLOCK 16u

typedef struct {
    uint8_t rk[176];          /* clés de ronde (11 x 16 octets) */
} aes128_t;

void aes128_init(aes128_t *ctx, const uint8_t key[16]);
void aes128_encrypt(const aes128_t *ctx, const uint8_t in[16], uint8_t out[16]);

#ifdef IOB_CRYPTO_PSA
/* Cible : clé importée dans le moteur crypto (TF-M / RSIP), jamais en clair
 * en mémoire applicative. Implémentation : port/ra8m1/aes_cmac_psa.c. */
#include "psa/crypto.h"
typedef struct {
    psa_key_id_t key;
} cmac_ctx_t;
#else
/* Contexte CMAC précalculé pour une clé (expansion + sous-clés K1/K2). */
typedef struct {
    aes128_t aes;
    uint8_t  k1[16];
    uint8_t  k2[16];
} cmac_ctx_t;
#endif

void cmac_init(cmac_ctx_t *c, const uint8_t key[16]);
void cmac_compute(const cmac_ctx_t *c, const uint8_t *msg, size_t len, uint8_t mac[16]);

/* CMAC complet (16 octets) d'un message de longueur quelconque. */
void aes_cmac(const uint8_t key[16], const uint8_t *msg, size_t len, uint8_t mac[16]);

#endif /* AES_CMAC_H */
