// SPDX-License-Identifier: GPL-2.0
/*
 * Run the DMA ring functions of dma.c that take frames off a TX ring, and the
 * RX loop on a device that goes away and then reads as all ones.
 */
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

typedef uint8_t u8;
typedef uint16_t u16, __le16;
typedef uint32_t u32, __le32;
typedef uint64_t u64, dma_addr_t;

#define __packed __attribute__((packed))
#define __counted_by(member)
#define unlikely(x) (x)
#define ERR_PTR(err) ((void *)(long)(err))
#define ETH_ALEN 6
#define wmb() ((void)0)

struct sk_buff {
	char cb[1];
};

struct sk_buff_head {
	unsigned int qlen;
};

struct b43_wldev {
	struct b43_wl *wl;
	struct {
		u8 type;
	} phy;
};

#define RING_SLOTS 256
#define TXHDR_SIZE 128
/* The TX headers are below this bus address, the frames start at it. */
#define PAYLOAD_DMA 0x100000

static struct b43_dmaring *ring;
static u32 rx_status;		/* what the RX status register reads */
static unsigned int header_unmaps, payload_unmaps, bounces_freed, rx_frames;

#define b43_read32(dev, reg) (rx_status)
#define b43_write32(dev, reg, value) ((void)0)

#include "dma_ring_h.inc"

#define b43_txhdr_size(dev) TXHDR_SIZE
#define b43dbg(wl, ...) ((void)(wl))
#define update_max_used_slots(ring, used) ((void)(used))
#define dma_unmap_single_attrs(dev, addr, ...) \
	(header_unmaps += (addr) < PAYLOAD_DMA, \
	 payload_unmaps += (addr) >= PAYLOAD_DMA)
#define ieee80211_free_txskb(hw, skb) ((void)0)
#define dev_kfree_skb_any(skb) ((void)0)
#define IEEE80211_SKB_CB(skb) ((void *)(skb)->cb)
#define __skb_queue_tail(list, skb) ((list)->qlen++)
#define b43_dma_handle_txstatus(dev, status) ((void)0)
#define dma_ampdu_underflow(dev, ring) ((void)0)
#define b43_ampdu_tx_mpdus_adjust(ring, underflow, n) ((void)0)
#define dma_tx_wake(dev, ring) ((void)0)

static bool B43_WARN_ON(bool warn)
{
	return warn;
}

static void kfree(const void *buf)
{
	bounces_freed += buf != NULL;
}

/* The cookie of this test is the slot. */
static struct b43_dmaring *parse_cookie(struct b43_wldev *dev,
					const struct b43_txstatus *status,
					int *slot)
{
	*slot = status->cookie;
	return ring;
}

static bool dma_rx(struct b43_dmaring *ring, int *slot, int current_slot)
{
	/* A loop that does not end fails here. */
	assert(++rx_frames < 2 * RING_SLOTS);
	return true;
}

#include "dma_ring.inc"

static const struct b43_dma_ops ops = {
	.idx2desc = op64_idx2desc,
	.get_current_rxslot = op64_get_current_rxslot,
	.set_current_rxslot = op64_set_current_rxslot,
};

/* Put one A-MPDU on the ring: a header slot and a buffer slot per frame. */
static void fill_ring(unsigned int frames)
{
	static struct sk_buff skbs[RING_SLOTS / 2];
	static char bounces[RING_SLOTS / 2];
	unsigned int i;

	for (i = 0; i < frames; i++) {
		struct b43_dmadesc_meta *hdr = &ring->meta[2 * i];
		struct b43_dmadesc_meta *buf = &ring->meta[2 * i + 1];

		hdr->dmaaddr = ring->txhdr_dma + i * TXHDR_SIZE;
		hdr->len = TXHDR_SIZE;
		buf->dmaaddr = PAYLOAD_DMA + i * 2048;
		buf->len = 1500;
		buf->skb = &skbs[i];
		buf->bounce = &bounces[i];
		buf->ampdu = true;
		buf->ampdu_last = i == frames - 1;
	}
	ring->current_slot = 2 * frames - 1;
	ring->used_slots = 2 * frames;
	header_unmaps = 0;
	payload_unmaps = 0;
	bounces_freed = 0;
}

int main(void)
{
	static struct b43_dmadesc64 descs[RING_SLOTS];
	struct b43_txstatus status = {0};
	struct sk_buff_head mpdus = {0};
	struct b43_wldev dev = {0};

	ring = calloc(1, sizeof(*ring) + RING_SLOTS * sizeof(ring->meta[0]));
	assert(ring);
	ring->ops = &ops;
	ring->dev = &dev;
	ring->descbase = descs;
	ring->nr_slots = RING_SLOTS;
	ring->txhdr_dma = 0x1000;	/* The headers are in coherent memory. */
	ring->tx = true;

	/* The ring is freed with three frames on it. */
	fill_ring(3);
	free_all_descbuffers(ring);
	assert(bounces_freed == 3);
	assert(header_unmaps == 0 && payload_unmaps == 3);

	/* A frame is taken back. */
	fill_ring(1);
	dma_tx_unwind(ring, 0);
	assert(header_unmaps == 0 && ring->used_slots == 0);
	assert(payload_unmaps == 1 && bounces_freed == 1);

	/* A TX status completes an A-MPDU of one frame. */
	fill_ring(1);
	assert(b43_dma_ampdu_complete(&dev, &status, &mpdus));
	assert(header_unmaps == 0 && mpdus.qlen == 1);
	assert(payload_unmaps == 1 && bounces_freed == 1);

	/* Three frames arrive, then the device goes away. */
	ring->tx = false;
	ring->current_slot = 0;
	rx_status = 3 * sizeof(struct b43_dmadesc64);
	b43_dma_rx(ring);
	assert(rx_frames == 3 && ring->current_slot == 3);
	rx_status = 0xFFFFFFFF;
	b43_dma_rx(ring);
	assert(rx_frames == 3 && ring->current_slot == 3);

	free(ring);
	return 0;
}
