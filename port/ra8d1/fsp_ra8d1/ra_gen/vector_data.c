/* generated vector source file - do not edit */
        #include "bsp_api.h"
        /* Do not build these data structures if no interrupts are currently allocated because IAR will have build errors. */
        #if VECTOR_DATA_IRQ_COUNT > 0
        BSP_DONT_REMOVE const fsp_vector_t g_vector_table[BSP_ICU_VECTOR_NUM_ENTRIES] BSP_PLACE_IN_SECTION(BSP_SECTION_APPLICATION_VECTORS) =
        {
                        [0] = sci_b_uart_rxi_isr, /* SCI1 RXI (Receive data full) */
            [1] = sci_b_uart_txi_isr, /* SCI1 TXI (Transmit data empty) */
            [2] = sci_b_uart_tei_isr, /* SCI1 TEI (Transmit end) */
            [3] = sci_b_uart_eri_isr, /* SCI1 ERI (Receive error) */
            [4] = sci_b_uart_rxi_isr, /* SCI2 RXI (Receive data full) */
            [5] = sci_b_uart_txi_isr, /* SCI2 TXI (Transmit data empty) */
            [6] = sci_b_uart_tei_isr, /* SCI2 TEI (Transmit end) */
            [7] = sci_b_uart_eri_isr, /* SCI2 ERI (Receive error) */
            [8] = sci_b_uart_rxi_isr, /* SCI4 RXI (Receive data full) */
            [9] = sci_b_uart_txi_isr, /* SCI4 TXI (Transmit data empty) */
            [10] = sci_b_uart_tei_isr, /* SCI4 TEI (Transmit end) */
            [11] = sci_b_uart_eri_isr, /* SCI4 ERI (Receive error) */
            [12] = spi_b_rxi_isr, /* SPI1 RXI (Receive buffer full) */
            [13] = spi_b_txi_isr, /* SPI1 TXI (Transmit buffer empty) */
            [14] = spi_b_tei_isr, /* SPI1 TEI (Transmission complete event) */
            [15] = spi_b_eri_isr, /* SPI1 ERI (Error) */
            [16] = iic_master_rxi_isr, /* IIC1 RXI (Receive data full) */
            [17] = iic_master_txi_isr, /* IIC1 TXI (Transmit data empty) */
            [18] = iic_master_tei_isr, /* IIC1 TEI (Transmit end) */
            [19] = iic_master_eri_isr, /* IIC1 ERI (Transfer error) */
            [20] = canfd_error_isr, /* CAN0 CHERR (Channel  error) */
            [21] = canfd_channel_tx_isr, /* CAN0 TX (Transmit interrupt) */
            [22] = canfd_common_fifo_rx_isr, /* CAN0 COMFRX (Common FIFO receive interrupt) */
            [23] = canfd_error_isr, /* CAN GLERR (Global error) */
            [24] = canfd_rx_fifo_isr, /* CAN RXF (Global receive FIFO interrupt) */
            [25] = r_icu_isr, /* ICU IRQ0 (External pin interrupt 0) */
            [26] = r_icu_isr, /* ICU IRQ1 (External pin interrupt 1) */
            [27] = adc_scan_end_isr, /* ADC1 SCAN END (End of A/D scanning operation) */
            [28] = rtc_carry_isr, /* RTC CARRY (Carry interrupt) */
            [29] = glcdc_line_detect_isr, /* GLCDC LINE DETECT (Specified line) */
            [30] = drw_int_isr, /* DRW INT (DRW interrupt) */
            [31] = ether_eint_isr, /* EDMAC0 EINT (EDMAC 0 interrupt) */
            [32] = usbfs_interrupt_handler, /* USBFS INT (USBFS interrupt) */
            [33] = usbfs_resume_handler, /* USBFS RESUME (USBFS resume interrupt) */
            [34] = usbfs_d0fifo_handler, /* USBFS FIFO 0 (DMA/DTC transfer request 0) */
            [35] = usbfs_d1fifo_handler, /* USBFS FIFO 1 (DMA/DTC transfer request 1) */
            [36] = usbhs_interrupt_handler, /* USBHS USB INT RESUME (USBHS interrupt) */
            [37] = usbhs_d0fifo_handler, /* USBHS FIFO 0 (DMA transfer request 0) */
            [38] = usbhs_d1fifo_handler, /* USBHS FIFO 1 (DMA transfer request 1) */
        };
        #if BSP_FEATURE_ICU_HAS_IELSR
        const bsp_interrupt_event_t g_interrupt_event_link_select[BSP_ICU_VECTOR_NUM_ENTRIES] =
        {
            [0] = BSP_PRV_VECT_ENUM(EVENT_SCI1_RXI,GROUP0), /* SCI1 RXI (Receive data full) */
            [1] = BSP_PRV_VECT_ENUM(EVENT_SCI1_TXI,GROUP1), /* SCI1 TXI (Transmit data empty) */
            [2] = BSP_PRV_VECT_ENUM(EVENT_SCI1_TEI,GROUP2), /* SCI1 TEI (Transmit end) */
            [3] = BSP_PRV_VECT_ENUM(EVENT_SCI1_ERI,GROUP3), /* SCI1 ERI (Receive error) */
            [4] = BSP_PRV_VECT_ENUM(EVENT_SCI2_RXI,GROUP4), /* SCI2 RXI (Receive data full) */
            [5] = BSP_PRV_VECT_ENUM(EVENT_SCI2_TXI,GROUP5), /* SCI2 TXI (Transmit data empty) */
            [6] = BSP_PRV_VECT_ENUM(EVENT_SCI2_TEI,GROUP6), /* SCI2 TEI (Transmit end) */
            [7] = BSP_PRV_VECT_ENUM(EVENT_SCI2_ERI,GROUP7), /* SCI2 ERI (Receive error) */
            [8] = BSP_PRV_VECT_ENUM(EVENT_SCI4_RXI,GROUP0), /* SCI4 RXI (Receive data full) */
            [9] = BSP_PRV_VECT_ENUM(EVENT_SCI4_TXI,GROUP1), /* SCI4 TXI (Transmit data empty) */
            [10] = BSP_PRV_VECT_ENUM(EVENT_SCI4_TEI,GROUP2), /* SCI4 TEI (Transmit end) */
            [11] = BSP_PRV_VECT_ENUM(EVENT_SCI4_ERI,GROUP3), /* SCI4 ERI (Receive error) */
            [12] = BSP_PRV_VECT_ENUM(EVENT_SPI1_RXI,GROUP4), /* SPI1 RXI (Receive buffer full) */
            [13] = BSP_PRV_VECT_ENUM(EVENT_SPI1_TXI,GROUP5), /* SPI1 TXI (Transmit buffer empty) */
            [14] = BSP_PRV_VECT_ENUM(EVENT_SPI1_TEI,GROUP6), /* SPI1 TEI (Transmission complete event) */
            [15] = BSP_PRV_VECT_ENUM(EVENT_SPI1_ERI,GROUP7), /* SPI1 ERI (Error) */
            [16] = BSP_PRV_VECT_ENUM(EVENT_IIC1_RXI,GROUP0), /* IIC1 RXI (Receive data full) */
            [17] = BSP_PRV_VECT_ENUM(EVENT_IIC1_TXI,GROUP1), /* IIC1 TXI (Transmit data empty) */
            [18] = BSP_PRV_VECT_ENUM(EVENT_IIC1_TEI,GROUP2), /* IIC1 TEI (Transmit end) */
            [19] = BSP_PRV_VECT_ENUM(EVENT_IIC1_ERI,GROUP3), /* IIC1 ERI (Transfer error) */
            [20] = BSP_PRV_VECT_ENUM(EVENT_CAN0_CHERR,GROUP4), /* CAN0 CHERR (Channel  error) */
            [21] = BSP_PRV_VECT_ENUM(EVENT_CAN0_TX,GROUP5), /* CAN0 TX (Transmit interrupt) */
            [22] = BSP_PRV_VECT_ENUM(EVENT_CAN0_COMFRX,GROUP6), /* CAN0 COMFRX (Common FIFO receive interrupt) */
            [23] = BSP_PRV_VECT_ENUM(EVENT_CAN_GLERR,GROUP7), /* CAN GLERR (Global error) */
            [24] = BSP_PRV_VECT_ENUM(EVENT_CAN_RXF,GROUP0), /* CAN RXF (Global receive FIFO interrupt) */
            [25] = BSP_PRV_VECT_ENUM(EVENT_ICU_IRQ0,GROUP1), /* ICU IRQ0 (External pin interrupt 0) */
            [26] = BSP_PRV_VECT_ENUM(EVENT_ICU_IRQ1,GROUP2), /* ICU IRQ1 (External pin interrupt 1) */
            [27] = BSP_PRV_VECT_ENUM(EVENT_ADC1_SCAN_END,GROUP3), /* ADC1 SCAN END (End of A/D scanning operation) */
            [28] = BSP_PRV_VECT_ENUM(EVENT_RTC_CARRY,GROUP4), /* RTC CARRY (Carry interrupt) */
            [29] = BSP_PRV_VECT_ENUM(EVENT_GLCDC_LINE_DETECT,GROUP5), /* GLCDC LINE DETECT (Specified line) */
            [30] = BSP_PRV_VECT_ENUM(EVENT_DRW_INT,GROUP6), /* DRW INT (DRW interrupt) */
            [31] = BSP_PRV_VECT_ENUM(EVENT_EDMAC0_EINT,GROUP7), /* EDMAC0 EINT (EDMAC 0 interrupt) */
            [32] = BSP_PRV_VECT_ENUM(EVENT_USBFS_INT,FIXED), /* USBFS INT (USBFS interrupt) */
            [33] = BSP_PRV_VECT_ENUM(EVENT_USBFS_RESUME,FIXED), /* USBFS RESUME (USBFS resume interrupt) */
            [34] = BSP_PRV_VECT_ENUM(EVENT_USBFS_FIFO_0,FIXED), /* USBFS FIFO 0 (DMA/DTC transfer request 0) */
            [35] = BSP_PRV_VECT_ENUM(EVENT_USBFS_FIFO_1,FIXED), /* USBFS FIFO 1 (DMA/DTC transfer request 1) */
            [36] = BSP_PRV_VECT_ENUM(EVENT_USBHS_USB_INT_RESUME,FIXED), /* USBHS USB INT RESUME (USBHS interrupt) */
            [37] = BSP_PRV_VECT_ENUM(EVENT_USBHS_FIFO_0,FIXED), /* USBHS FIFO 0 (DMA transfer request 0) */
            [38] = BSP_PRV_VECT_ENUM(EVENT_USBHS_FIFO_1,FIXED), /* USBHS FIFO 1 (DMA transfer request 1) */
        };
        #endif
        #endif
