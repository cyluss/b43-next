/* SPDX-License-Identifier: GPL-2.0 */
#ifndef B43_TEST_TX_FRAMES_H_
#define B43_TEST_TX_FRAMES_H_

#include <linux/types.h>

struct ieee80211_vif;

/* tx_frames.c: queues the B43_TX_FRAMES frames on the running interface. */
void b43_test_tx_frames(struct ieee80211_vif *vif);

/*
 * dma_stub.c: the next buffer of this length to map gets an address above
 * 1 GiB, and the length goes back to 0. 0: no such buffer.
 */
extern size_t b43_test_dma_far_len;

#endif
