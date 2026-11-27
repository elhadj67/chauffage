/*
 * main_module.c - Émulateur de module d'E/S sur un second EK-RA8M1 (maquette).
 * NON COMPILÉ DANS CE DÉPÔT : projet e2 studio / FSP avec g_canfd0 (r_canfd),
 * g_spi0 (r_spi, mode 1, 2 MHz, vers la carte ADS124S08EVM ou la carte
 * d'adaptation UI-2), g_i2c0 (r_iic_master, vers l'expandeur TCA6424A de la
 * carte d'adaptation), et une broche DRDY en entrée.
 *
 * Il exécute le vrai cœur de module (src/iomod) et le vrai pilote du frontal
 * (src/drivers) : c'est ce code qui sera repris dans le microcontrôleur du
 * module UI-8 définitif. Type de module, adresse et clé d'appareil sont fixés
 * ici pour la maquette (appairage manuel).
 */
#include "hal_data.h"
#include "iomod.h"
#include "ui8_frontend.h"
#include "iobus_proto.h"

#define MOD_ADDR   1u
#define DRDY_PIN   BSP_IO_PORT_05_PIN_03      /* à affecter */
#define CS_PIN     BSP_IO_PORT_04_PIN_13      /* à affecter */

uint32_t millis(void);                         /* base de temps 1 ms (GPT), à fournir */

/* Clé d'appareil de la maquette = CMAC(clé de démonstration du site, "DEV"|1),
 * calculée une fois sur PC (iob_derive_device_key) et recopiée ici. */
static const uint8_t s_dev_key[16] = { 0 };   /* à renseigner à l'appairage */

static iomod_t     s_mod;
static ads124s08_t s_adc;
static ui8_t       s_ui;
static volatile bool s_spi_done;

/* Dernières mesures : la scrutation tourne en fond (60 à 120 ms par voie),
 * la trame INPUT renvoie ces valeurs sans attendre de conversion. */
static float   s_val[UI8_CH];
static uint8_t s_st[UI8_CH];

/* File des trames reçues : traitées dans la boucle principale, pas en IT. */
#define RXQ 16u
static iob_frame_t       s_rxq[RXQ];
static volatile uint8_t  s_rx_head, s_rx_tail;

/* ---- SPI vers l'ADS124S08 ---- */
void spi0_callback(spi_callback_args_t *p_args)
{
    if (p_args->event == SPI_EVENT_TRANSFER_COMPLETE) {
        s_spi_done = true;
    }
}

static void spi_xfer(void *ctx, const uint8_t *tx, uint8_t *rx, size_t n)
{
    (void)ctx;
    s_spi_done = false;
    (void)R_IOPORT_PinWrite(&g_ioport_ctrl, CS_PIN, BSP_IO_LEVEL_LOW);
    (void)R_SPI_WriteRead(&g_spi0_ctrl, tx, rx, (uint32_t)n, SPI_BIT_WIDTH_8_BITS);
    while (!s_spi_done) {
    }
    (void)R_IOPORT_PinWrite(&g_ioport_ctrl, CS_PIN, BSP_IO_LEVEL_HIGH);
}

static bool adc_drdy(void *ctx)
{
    bsp_io_level_t l;
    (void)ctx;
    (void)R_IOPORT_PinRead(&g_ioport_ctrl, DRDY_PIN, &l);
    return l == BSP_IO_LEVEL_LOW;
}

static void delay_us(void *ctx, uint32_t us)
{
    (void)ctx;
    R_BSP_SoftwareDelay(us, BSP_DELAY_UNITS_MICROSECONDS);
}

/* ---- Commutateurs du frontal : expandeur TCA6424A (3 bits par voie) ---- */
static uint8_t s_exp[3];

static void set_switches(void *ctx, uint8_t ch, uint8_t bits)
{
    (void)ctx;
    uint32_t all = (uint32_t)s_exp[0] | ((uint32_t)s_exp[1] << 8) | ((uint32_t)s_exp[2] << 16);
    all &= ~(7u << (3u * ch));
    all |= (uint32_t)(bits & 7u) << (3u * ch);
    s_exp[0] = (uint8_t)all;
    s_exp[1] = (uint8_t)(all >> 8);
    s_exp[2] = (uint8_t)(all >> 16);
    uint8_t buf[4] = { 0x84u, s_exp[0], s_exp[1], s_exp[2] };   /* sorties, auto-incrément */
    (void)R_IIC_MASTER_Write(&g_i2c0_ctrl, buf, sizeof(buf), false);
}

static void force_mux(void *ctx, uint8_t ch)
{
    (void)ctx;
    /* TMUX1208 : A0..A2 + EN sur des broches du microcontrôleur (à affecter) */
    (void)ch;
}

/* ---- Accès matériel du cœur de module ---- */
static float hw_read_ai(void *ctx, uint8_t ch, uint8_t mode, uint8_t *status)
{
    (void)ctx;
    ui8_set_mode(&s_ui, ch, (ui8_mode_t)mode);    /* mode téléchargé par CONFIG */
    *status = s_st[ch];
    return s_val[ch];
}

static void can_send(void *ctx, const iob_frame_t *f)
{
    (void)ctx;
    can_frame_t fr = {
        .id = f->id, .id_mode = CAN_ID_MODE_STANDARD, .type = CAN_FRAME_TYPE_DATA,
        .data_length_code = f->len, .options = CANFD_FRAME_OPTION_FD | CANFD_FRAME_OPTION_BRS,
    };
    memcpy(fr.data, f->data, f->len);
    (void)R_CANFD_Write(&g_canfd0_ctrl, CANFD_TX_BUFFER_0, &fr);
}

static uint32_t hw_random(void *ctx)
{
    uint32_t r;
    (void)ctx;
    (void)psa_generate_random((uint8_t *)&r, sizeof(r));
    return r;
}

static const iomod_hw_t s_hw = {
    .read_ai = hw_read_ai,
    .send = can_send,
    .random = hw_random,
    /* read_di / write_do ... : non utilisés par un module UI-8 */
};

void canfd0_callback(can_callback_args_t *p_args)
{
    if (p_args->event == CAN_EVENT_RX_COMPLETE) {
        iob_frame_t f;
        f.id = (uint16_t)p_args->frame.id;
        f.len = p_args->frame.data_length_code;
        memcpy(f.data, p_args->frame.data, f.len);
        uint8_t next = (uint8_t)((s_rx_head + 1u) % RXQ);
        if (next != s_rx_tail) {
            s_rxq[s_rx_head] = f;
            s_rx_head = next;
        }
    }
}

void hal_entry(void)
{
    ads_bus_t bus = { spi_xfer, adc_drdy, delay_us, NULL };
    ui8_switch_t sw = { set_switches, force_mux, NULL };

    (void)R_SPI_Open(&g_spi0_ctrl, &g_spi0_cfg);
    (void)R_IIC_MASTER_Open(&g_i2c0_ctrl, &g_i2c0_cfg);
    (void)R_CANFD_Open(&g_canfd0_ctrl, &g_canfd0_cfg);
    (void)ads_init(&s_adc, &bus);
    ui8_init(&s_ui, &s_adc, &sw);
    iomod_init(&s_mod, MOD_ADDR, IOB_MOD_UI8, s_dev_key, &s_hw, NULL);
    iomod_boot(&s_mod);

    for (uint8_t ch = 0u; ch < UI8_CH; ch++) {
        s_st[ch] = IOB_ST_FAULT;                  /* pas encore mesurée */
    }
    uint8_t ch = 0u;
    uint32_t ms = 0u, last_s = 0u;
    for (;;) {
        /* 1. trames reçues */
        while (s_rx_tail != s_rx_head) {
            iomod_rx(&s_mod, &s_rxq[s_rx_tail]);
            s_rx_tail = (uint8_t)((s_rx_tail + 1u) % RXQ);
        }
        /* 2. une voie mesurée par tour (une ou deux conversions), dans le
         *    mode téléchargé par la CPU (CONFIG, mémorisé par le cœur) */
        ui8_set_mode(&s_ui, ch, (ui8_mode_t)s_mod.mode[ch]);
        if (s_ui.mode[ch] != UI8_MODE_NONE) {
            bool fault;
            s_val[ch] = ui8_measure(&s_ui, ch, &fault);
            s_st[ch] = fault ? IOB_ST_FAULT : IOB_ST_OK;
        }
        ch = (uint8_t)((ch + 1u) % UI8_CH);
        /* 3. temps écoulé (compteur 1 ms du GPT ou du tick, à brancher) */
        uint32_t now = millis();
        iomod_tick(&s_mod, now - ms);
        ms = now;
        if (now - last_s >= 1000u) {
            last_s = now;
            ui8_tick_1s(&s_ui);
        }
    }
}
