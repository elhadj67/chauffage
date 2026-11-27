/*
 * usb_descriptor_ra8d1.c - Descripteurs USB de la console de service (USB Full
 * Speed, périphérique, classe CDC-ACM : port série virtuel côté PC).
 * Exigé par r_usb_basic (symbole g_usb_descriptor) ; pile g_pcdc0 / g_basic0.
 *
 * Points d'accès, ceux de la pile PCDC de Renesas : bulk IN 0x81, bulk OUT 0x02,
 * interruption IN 0x83.
 *
 * VID/PID PROVISOIRES (ceux des exemples CDC de Renesas) : un identifiant
 * propre (USB-IF, ou PID attribué par un fournisseur) est nécessaire avant
 * la commercialisation.
 */
#include "r_usb_basic.h"
#include "r_usb_basic_api.h"

#define USB_VID           0x045Bu        /* provisoire */
#define USB_PID           0x5310u        /* provisoire */
#define USB_BCD_DEVICE    0x0100u
#define LO(x)             ((uint8_t)((x) & 0xFFu))
#define HI(x)             ((uint8_t)((x) >> 8))

static uint8_t s_device[18] = {
    18, 0x01,                 /* longueur, DEVICE */
    0x00, 0x02,               /* USB 2.0 */
    0x02, 0x00, 0x00,         /* classe CDC (communication) */
    64,                       /* taille max du paquet EP0 */
    LO(USB_VID), HI(USB_VID), LO(USB_PID), HI(USB_PID), LO(USB_BCD_DEVICE), HI(USB_BCD_DEVICE),
    1, 2, 3,                  /* chaînes : fabricant, produit, numéro de série */
    1                         /* une configuration */
};

#define CFG_TOTAL (9 + 9 + 5 + 4 + 5 + 5 + 7 + 9 + 7 + 7)

static uint8_t s_config_f[CFG_TOTAL] = {
    /* Configuration */
    9, 0x02, LO(CFG_TOTAL), HI(CFG_TOTAL), 2, 1, 0, 0xC0, 50,   /* 2 interfaces, autoalimenté, 100 mA */
    /* Interface 0 : communication (CDC ACM) */
    9, 0x04, 0, 0, 1, 0x02, 0x02, 0x01, 0,
    5, 0x24, 0x00, 0x10, 0x01,             /* en-tête CDC 1.10 */
    4, 0x24, 0x02, 0x02,                   /* ACM : Set/Get Line Coding */
    5, 0x24, 0x06, 0, 1,                   /* union : maître 0, esclave 1 */
    5, 0x24, 0x01, 0x00, 1,                /* gestion d'appel : interface de données 1 */
    7, 0x05, 0x83, 0x03, 16, 0, 0x10,      /* EP3 IN, interruption, 16 octets, 16 ms */
    /* Interface 1 : données */
    9, 0x04, 1, 0, 2, 0x0A, 0x00, 0x00, 0,
    7, 0x05, 0x81, 0x02, 64, 0, 0,         /* EP1 IN, bulk, 64 octets */
    7, 0x05, 0x02, 0x02, 64, 0, 0          /* EP2 OUT, bulk, 64 octets */
};

static uint8_t s_lang[4] = { 4, 0x03, 0x09, 0x04 };            /* anglais (États-Unis) */
static uint8_t s_manuf[2 + 2 * 14] = {
    2 + 2 * 14, 0x03,
    'E', 0, 'C', 0, 'U', 0, ' ', 0, 'C', 0, 'h', 0, 'a', 0, 'u', 0, 'f', 0, 'f', 0, 'e', 0, 'r', 0, 'i', 0, 'e', 0
};
static uint8_t s_product[2 + 2 * 15] = {
    2 + 2 * 15, 0x03,
    'C', 0, 'o', 0, 'n', 0, 's', 0, 'o', 0, 'l', 0, 'e', 0, ' ', 0, 's', 0, 'e', 0, 'r', 0, 'v', 0, 'i', 0, 'c', 0,
    'e', 0
};
static uint8_t s_serial[2 + 2 * 8] = {                         /* remplacé par l'identifiant de la carte */
    2 + 2 * 8, 0x03, '0', 0, '0', 0, '0', 0, '0', 0, '0', 0, '0', 0, '0', 0, '1', 0
};
static uint8_t *s_strings[] = { s_lang, s_manuf, s_product, s_serial };

usb_descriptor_t g_usb_descriptor = {
    .p_device = s_device,
    .p_config_f = s_config_f,
    .p_config_h = NULL,                /* Full Speed uniquement */
    .p_qualifier = NULL,
    .p_string = s_strings,
    .num_string = (uint8_t)(sizeof(s_strings) / sizeof(s_strings[0])),
};
