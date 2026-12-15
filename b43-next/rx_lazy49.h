/* SPDX-License-Identifier: GPL-2.0 */
#ifndef B43_RX_LAZY49_H_
#define B43_RX_LAZY49_H_

/*
 * BCM43602 (#22): the RX lazy word (0x100) to write on core rev 49, from the
 * bcm43602_rx_lazy_reg_value parameter; 0 means no write. Port of
 * bcm43602-driver d11_chip_init.c rx_lazy_reg_value (stock 0x20000064).
 * Kept free of b43.h so that test/unit can include it.
 */
static inline u32 b43_bcm43602_rx_lazy_word(unsigned int core_rev, u32 param)
{
	return core_rev == 49 ? param : 0;
}

#endif /* B43_RX_LAZY49_H_ */
