/* SPDX-License-Identifier: GPL-2.0 */
#ifndef B43_DMA0_STOCK49_H_
#define B43_DMA0_STOCK49_H_

/*
 * BCM43602 (#22): the DMA0 interrupt mask and the DMA0 reason ack, from the
 * bcm43602_dma0_irq_mask_stock parameter. Port of bcm43602-driver
 * d11_chip_init.c dma0_irq_mask_stock and d11_irq.c dma0_ack_stock: on core
 * rev 49 with the parameter set, the mask leaves out RDESC_UFLOW (0x2000)
 * and the ack writes back only RX_DONE (0x10000), as stock.
 * Kept free of b43.h so that test/unit can include it.
 */
#define B43_DMA0_IRQ_MASK_DEFAULT	0x0001FC00U
#define B43_DMA0_IRQ_MASK_STOCK		0x0001DC00U
#define B43_DMA0_ACK_STOCK		0x00010000U

static inline u32 b43_bcm43602_dma0_irq_mask(unsigned int core_rev, bool stock)
{
	return (core_rev == 49 && stock) ? B43_DMA0_IRQ_MASK_STOCK
					 : B43_DMA0_IRQ_MASK_DEFAULT;
}

static inline u32 b43_bcm43602_dma0_ack(unsigned int core_rev, bool stock,
					u32 reason)
{
	return (core_rev == 49 && stock) ? (reason & B43_DMA0_ACK_STOCK)
					 : reason;
}

#endif /* B43_DMA0_STOCK49_H_ */
