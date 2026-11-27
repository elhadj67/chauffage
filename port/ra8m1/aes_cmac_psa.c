/*
 * aes_cmac_psa.c - AES-CMAC par l'API PSA Crypto (TF-M / moteur RSIP du
 * RA8M1). Remplace src/hal/iobus/aes_cmac.c sur la cible (compiler avec
 * -DIOB_CRYPTO_PSA). NON COMPILÉ DANS CE DÉPÔT.
 *
 * Les clés de session sont importées comme clés volatiles et ne restent
 * jamais en clair dans la mémoire applicative. La clé du site, elle, reste
 * dans le stockage protégé de TF-M ; les clés d'appareil en sont dérivées.
 */
#include "aes_cmac.h"
#include <string.h>

void cmac_init(cmac_ctx_t *c, const uint8_t key[16])
{
    psa_key_attributes_t attr = PSA_KEY_ATTRIBUTES_INIT;

    if (c->key != 0u) {
        (void)psa_destroy_key(c->key);     /* nouvelle session : ancienne clé détruite */
        c->key = 0u;
    }
    psa_set_key_type(&attr, PSA_KEY_TYPE_AES);
    psa_set_key_bits(&attr, 128u);
    psa_set_key_usage_flags(&attr, PSA_KEY_USAGE_SIGN_MESSAGE | PSA_KEY_USAGE_VERIFY_MESSAGE);
    psa_set_key_algorithm(&attr, PSA_ALG_CMAC);
    psa_set_key_lifetime(&attr, PSA_KEY_LIFETIME_VOLATILE);
    (void)psa_import_key(&attr, key, 16u, &c->key);
}

void cmac_compute(const cmac_ctx_t *c, const uint8_t *msg, size_t len, uint8_t mac[16])
{
    size_t out = 0u;
    if (psa_mac_compute(c->key, PSA_ALG_CMAC, msg, len, mac, 16u, &out) != PSA_SUCCESS) {
        memset(mac, 0, 16u);               /* trame rejetée de façon sûre */
    }
}

void aes_cmac(const uint8_t key[16], const uint8_t *msg, size_t len, uint8_t mac[16])
{
    cmac_ctx_t c = { 0u };
    cmac_init(&c, key);
    cmac_compute(&c, msg, len, mac);
    (void)psa_destroy_key(c.key);
}
