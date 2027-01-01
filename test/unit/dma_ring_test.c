// SPDX-License-Identifier: GPL-2.0
/*
 * Run the RX loop of dma.c on a device that goes away and then reads as all
 * ones.
 */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>

typedef uint8_t u8;
typedef uint16_t u16, __le16;
typedef uint32_t u32, __le32;
typedef uint64_t u64, dma_addr_t;

#define __packed __attribute__((packed))
#define __counted_by(member)
#define ETH_ALEN 6
#define wmb() ((void)0)

struct sk_buff_head;

#define RING_SLOTS 256

static struct b43_dmaring *ring;
static u32 rx_status;		/* what the RX status register reads */
static unsigned int rx_frames;

#define b43_read32(dev, reg) (rx_status)
#define b43_write32(dev, reg, value) ((void)0)

#include "dma_ring_h.inc"

#define update_max_used_slots(ring, used) ((void)(used))

static bool B43_WARN_ON(bool warn)
{
	return warn;
}

static bool dma_rx(struct b43_dmaring *ring, int *slot, int current_slot)
{
	/* A loop that does not end fails here. */
	assert(++rx_frames < 2 * RING_SLOTS);
	return true;
}

#include "dma_ring.inc"

static const struct b43_dma_ops ops = {
	.get_current_rxslot = op64_get_current_rxslot,
	.set_current_rxslot = op64_set_current_rxslot,
};

int main(void)
{
	ring = calloc(1, sizeof(*ring));
	assert(ring);
	ring->ops = &ops;
	ring->nr_slots = RING_SLOTS;

	/* Three frames arrive, then the device goes away. */
	rx_status = 3 * sizeof(struct b43_dmadesc64);
	b43_dma_rx(ring);
	assert(rx_frames == 3 && ring->current_slot == 3);
	rx_status = 0xFFFFFFFF;
	b43_dma_rx(ring);
	assert(rx_frames == 3 && ring->current_slot == 3);

	free(ring);
	return 0;
}
