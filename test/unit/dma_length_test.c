// SPDX-License-Identifier: GPL-2.0
/* The lengths and indexes that dma.c reads from the chip (#263): the frame
 * length of an RX header, the RX ring index, and the frame ID and MPDU count of
 * a TX status. The receive tests run on the two kinds of RX buffer.
 */
#include <setjmp.h>

#include "chip_length.h"

#define SLOTS	8
#define FO	B43_DMA0_RX_FW598_FO
#define BUFSIZE	B43_DMA0_RX_AC937_BUFSIZE
#define GAP	64			/* poisoned bytes behind each uncached slot */
#define FC_LONGEST	(2 + (unsigned int)B43_DMA_RX_MAX_FRAME_LEN)

static struct bus_dev bus;
static struct ieee80211_hw hw;
static struct b43_wl wl;
static struct b43_wldev wldev;
static struct b43_dmaring *ring;
static bool uncached;
static int rx_index;			/* the ring index the chip reports */
static u32 rx_status;			/* its register, for the real reader */

/* What b43_rx() got */
static unsigned int rx_frames, rx_len;

static unsigned int delays, delays_max;
static jmp_buf endless;

static void udelay(unsigned long us)
{
	if (delays_max && ++delays > delays_max)
		longjmp(endless, 1);
}

#define dma_rmb()	do { } while (0)
#define barrier()	do { } while (0)
#define wmb()		do { } while (0)
#define rcu_read_lock()		do { } while (0)
#define rcu_read_unlock()	do { } while (0)
#define DMA_ATTR_SKIP_CPU_SYNC	0
#define TX_SLOTS_MAX	9
#define kfree(p)	free(p)
#define update_max_used_slots(ring, n)	((void)(n))
#define sync_descbuffer_for_cpu(...)	do { } while (0)
#define sync_descbuffer_for_device(...)	do { } while (0)
#define unmap_descbuffer(...)		do { } while (0)
#define unmap_descbuffer_attrs(...)	do { } while (0)
#define unmap_tx_descbuffer(...)	do { } while (0)
#define dma_tx_wake(...)		do { } while (0)
#define dma_ampdu_underflow(...)	do { } while (0)
#define b43_ampdu_tx_mpdus_adjust(...)	do { } while (0)
#define b43_dma_rx_give(ring, slot)	do { } while (0)
#define b43_ps_tx_status(...)		do { } while (0)
#define b43_controller_restart(...)	do { } while (0)
#define b43_txstatus_dump(...)		do { } while (0)
#define ieee80211_send_bar(...)		do { } while (0)
#define b43_dma_read(ring, reg)		rx_status
#define b43_txstatus_mpdu_report(...)	do { } while (0)
#define ieee80211_tx_rate_update(...)	do { } while (0)
#define ieee80211_get_tid(hdr)		0
#define jiffies				0UL
#define HZ				1000
#define time_after(a, b)		((long)((b) - (a)) < 0)
#define ktime_get()			0LL
#define ktime_to_us(t)			(t)
#define skb_get_queue_mapping(skb)	0
#define ieee80211_sn_less(a, b)		((((a) - (b)) & 0xfff) > 0x800)
#define ieee80211_sn_inc(sn)		(((sn) + 1) & 0xfff)

struct ieee80211_sta { void *drv_priv; };

static struct ieee80211_sta *ieee80211_find_sta(struct ieee80211_vif *vif, const u8 *addr)
{
	return NULL;
}

static void *memchr_inv(const void *p, int c, size_t n)
{
	const u8 *b = p;

	for (; n--; b++)
		if (*b != (u8)c)
			return (void *)b;
	return NULL;
}

static bool b43_dma_ampdu_resend(struct b43_wldev *dev, struct sk_buff *skb) { return false; }

bool b43_txstatus_ampdu_acked(const struct b43_txstatus *status, const struct sk_buff *skb,
			      bool single_ack)
{
	return status->acked;
}

static bool b43_fill_txstatus_report(struct b43_wldev *dev, struct ieee80211_tx_info *info,
				     const struct b43_txstatus *status)
{
	if (status->acked)
		info->flags |= IEEE80211_TX_STAT_ACK;
	return status->acked;
}

/* The content of byte @i of a frame, its RX header included */
static u8 pattern(unsigned int i)
{
	return i * 7 + (i >> 8);
}

static void b43_rx(struct b43_wldev *dev, struct sk_buff *skb, const void *rxhdr)
{
	unsigned int i;

	assert(rxhdr == skb->data - FO);
	for (i = 0; i < skb->len; i++)
		assert(skb->data[i] == pattern(FO + i));
	rx_frames++;
	rx_len = skb->len;
	dev_kfree_skb_any(skb);
}

static int setup_rx_descbuffer(struct b43_dmaring *ring, struct b43_dmadesc_generic *desc,
			       struct b43_dmadesc_meta *meta, gfp_t gfp);

#include "dma_length.inc"

/* A buffer of the ring: all of it is the chip's to fill. */
static int setup_rx_descbuffer(struct b43_dmaring *ring, struct b43_dmadesc_generic *desc,
			       struct b43_dmadesc_meta *meta, gfp_t gfp)
{
	meta->skb = dev_alloc_skb(ring->rx_buffersize);
	__asan_unpoison_memory_region(meta->skb->head, ring->rx_buffersize);
	b43_poison_rx_buffer(ring, meta->skb);
	return 0;
}

static struct b43_dmadesc_generic *idx2desc(struct b43_dmaring *ring, int slot,
					    struct b43_dmadesc_meta **meta)
{
	assert(slot >= 0 && slot < ring->nr_slots);
	*meta = &ring->meta[slot];
	return NULL;
}

static int current_rxslot(struct b43_dmaring *ring) { return rx_index; }

static const struct b43_dma_ops ops = {
	.idx2desc = idx2desc,
	.get_current_rxslot = current_rxslot,
};

static void dev_init(int core_rev)
{
	unsigned int i;

	memset(&wldev, 0, sizeof(wldev));
	memset(&wl, 0, sizeof(wl));
	bus.core_rev = core_rev;
	wl.hw = &hw;
	skb_queue_head_init(&wl.txstatus_queue);
	for (i = 0; i < ARRAY_SIZE(wl.tx_queue); i++)
		skb_queue_head_init(&wl.tx_queue[i]);
	wldev.dev = &bus;
	wldev.wl = &wl;
}

static struct b43_dmaring *ring_new(int nr_slots)
{
	struct b43_dmaring *r = calloc(1, sizeof(*r) + nr_slots * sizeof(r->meta[0]));

	assert(r);
	r->ops = &ops;
	r->dev = &wldev;
	r->nr_slots = nr_slots;
	return r;
}

static u8 *chunk[1];

static void rx_begin(int first)
{
	int i;

	dev_init(49);
	rx_frames = rx_len = delays = delays_max = 0;
	warns = warn_ons = 0;
	ring = ring_new(SLOTS);
	ring->frameoffset = FO;
	ring->rx_buffersize = BUFSIZE;
	ring->current_slot = rx_index = first;
	if (uncached) {
		ring->rx_per_chunk = SLOTS;
		ring->rx_stride = ALIGN(BUFSIZE, 8) + GAP;
		ring->rx_coh = chunk;
		chunk[0] = malloc(SLOTS * ring->rx_stride);
		assert(chunk[0]);
	}
	for (i = 0; i < SLOTS; i++) {
		if (uncached) {
			u8 *buf = b43_rx_slot_buf(ring, i);

			b43_poison_rx_buf(ring, buf);
			__asan_poison_memory_region(buf + BUFSIZE, ring->rx_stride - BUFSIZE);
		} else {
			setup_rx_descbuffer(ring, NULL, &ring->meta[i], 0);
		}
	}
}

static void rx_end(void)
{
	int i;

	if (uncached) {
		__asan_unpoison_memory_region(chunk[0], SLOTS * ring->rx_stride);
		free(chunk[0]);
	} else {
		for (i = 0; i < SLOTS; i++)
			dev_kfree_skb_any(ring->meta[i].skb);
	}
	assert(!skbs_live);
	free(ring);
}

static u8 *slot_buf(int slot)
{
	return uncached ? b43_rx_slot_buf(ring, slot) : ring->meta[slot].skb->data;
}

/* The chip writes a frame of @written bytes and the length @len in its header,
 * from @slot on. Returns the slot after it. */
static int chip_writes(int slot, unsigned int len, unsigned int written)
{
	unsigned int i, n = written ? FO + written : 0;

	for (i = 0; i < n; i++) {
		if (i && i % BUFSIZE == 0)
			slot = (slot + 1) % SLOTS;
		slot_buf(slot)[i % BUFSIZE] = pattern(i);
	}
	if (written <= BUFSIZE - FO)
		put_unaligned_le16(len, slot_buf(slot));
	return (slot + 1) % SLOTS;
}

/* A frame of @len bytes over several buffers: its length is in the first. */
static int chip_writes_frame(int first, unsigned int len)
{
	int next = chip_writes(first, len, len);

	put_unaligned_le16(len, slot_buf(first));
	return next;
}

static void rx_run(int index)
{
	rx_index = index;
	b43_dma_rx(ring);
}

/* Every buffer the driver took back must be ready for the chip again. */
static void assert_recycled(void)
{
	int i;

	for (i = 0; i < SLOTS; i++) {
		assert(!get_unaligned_le16(slot_buf(i)));
		assert(b43_rx_buf_is_poisoned(ring, slot_buf(i)));
	}
}

static void on_both(void (*fn)(void))
{
	for (uncached = false; ; uncached = true) {
		fn();
		if (uncached)
			break;
	}
}

static void len_zero(void)
{
	rx_begin(0);
	rx_run(1);
	assert(!rx_frames && DROPS(&wldev) == 1);
	assert(wldev.rxdiag49.drop[B43_RXD49_DMA_LEN0] == 1);
	assert(ring->current_slot == 1 && !warns && !warn_ons);
	assert_recycled();
	rx_end();
}

static void rx_len_zero(void) { on_both(len_zero); }

static void len_smallest(void)
{
	rx_begin(0);
	chip_writes_frame(0, B43_DMA_RX_MIN_FRAME_LEN);
	rx_run(1);
	assert(rx_frames == 1 && rx_len == B43_DMA_RX_MIN_FRAME_LEN && !DROPS(&wldev));
	rx_end();

	rx_begin(0);
	chip_writes_frame(0, B43_DMA_RX_MIN_FRAME_LEN - 1);
	rx_run(1);
	assert(!rx_frames && DROPS(&wldev) == 1);
	assert(wldev.rxdiag49.drop[B43_RXD49_DMA_SHORT] == 1);
	assert(ring->current_slot == 1 && !warns && !warn_ons);
	assert_recycled();
	rx_end();
}

static void rx_len_smallest(void) { on_both(len_smallest); }

/* The chip gave a length but wrote no frame. */
static void no_frame(void)
{
	rx_begin(0);
	put_unaligned_le16(1500, slot_buf(0));
	rx_run(1);
	assert(!rx_frames && DROPS(&wldev) == 1);
	assert(wldev.rxdiag49.drop[B43_RXD49_DMA_POISON] == 1);
	assert(warns == 1 && !warn_ons);	/* rate-limited */
	assert_recycled();
	rx_end();
}

static void rx_len_without_frame(void) { on_both(no_frame); }

/* The longest frame in one buffer, and one byte more */
static void one_buffer(void)
{
	rx_begin(0);
	rx_run(chip_writes_frame(0, 1500));
	assert(rx_frames == 1 && rx_len == 1500 && ring->current_slot == 1);
	assert(chip_writes_frame(1, BUFSIZE - FO) == 2);
	rx_run(2);
	assert(rx_frames == 2 && rx_len == BUFSIZE - FO && ring->current_slot == 2);
	assert(chip_writes_frame(2, BUFSIZE - FO + 1) == 4);
	rx_run(4);
	assert(rx_frames == 3 && rx_len == BUFSIZE - FO + 1 && ring->current_slot == 4);
	assert(!DROPS(&wldev) && !warns && !warn_ons);
	assert_recycled();
	rx_end();
}

static void rx_len_one_buffer(void) { on_both(one_buffer); }

/* The longest MPDU, with its PLCP header and padding; longer is dropped, with
 * every buffer its length covers. The frames go over the end of the ring. */
static void len_largest(void)
{
	rx_begin(SLOTS - 1);
	assert(chip_writes_frame(SLOTS - 1, FC_LONGEST) == 2);
	rx_run(2);
	assert(rx_frames == 1 && rx_len == FC_LONGEST && !DROPS(&wldev));
	assert(ring->current_slot == 2);

	assert(chip_writes_frame(2, FC_LONGEST + 1) == 5);
	rx_run(5);
	assert(rx_frames == 1 && DROPS(&wldev) == 1);
	assert(wldev.rxdiag49.drop[B43_RXD49_DMA_TOOLONG] == 1);
	assert(ring->current_slot == 5 && !warns && !warn_ons);
	assert(wldev.rxdiag49.desc == 2);
	assert_recycled();
	rx_end();
}

static void rx_len_largest(void) { on_both(len_largest); }

/* A length with more buffers than the ring has: only its first one goes back,
 * and the next frame is received. */
static void longer_than_ring(void)
{
	rx_begin(0);
	chip_writes(0, 0xffff, 1500);
	chip_writes_frame(1, 1500);
	rx_run(2);
	assert(wldev.rxdiag49.drop[B43_RXD49_DMA_TOOLONG] == 1 && DROPS(&wldev) == 1);
	assert(rx_frames == 1 && rx_len == 1500 && ring->current_slot == 2);
	assert(!warns && !warn_ons);
	assert_recycled();
	rx_end();
}

static void rx_len_longer_than_ring(void) { on_both(longer_than_ring); }

/* The chip has not handed back the last buffer of the frame yet. */
static void not_complete(void)
{
	rx_begin(0);
	assert(chip_writes_frame(0, FC_LONGEST) == 3);
	rx_run(2);
	assert(!rx_frames && !DROPS(&wldev) && ring->current_slot == 0);
	assert(wldev.rxdiag49.dma_wait == 1);
	assert(get_unaligned_le16(slot_buf(0)) == FC_LONGEST);
	rx_run(3);
	assert(rx_frames == 1 && rx_len == FC_LONGEST && ring->current_slot == 3);
	assert_recycled();
	rx_end();
}

static void rx_len_not_complete(void) { on_both(not_complete); }

/* The index register has the state of the engine in its upper bits. An index in
 * the ring reads as its slot. */
static void rx_ring_index(void)
{
	dev_init(49);
	ring = ring_new(1);
	ring->index_base = 0x1000;
	rx_status = 0x20001000;
	assert(op64_get_current_rxslot(ring) == 0);
	rx_status = 0x20001000 + (B43_RXRING_SLOTS - 1) * 16;
	assert(op64_get_current_rxslot(ring) == B43_RXRING_SLOTS - 1);
	free(ring);
}

/* PRESENT BEHAVIOUR, a fault: the index field counts 512 descriptors, the ring
 * has 256. b43_dma_rx() only warns about an index outside the
 * ring, and then never reaches it: the loop goes round the ring until something
 * stops it (here udelay()). No access leaves the ring. The fix changes this
 * test: expect one run without an endless loop. */
static void index_outside(void)
{
	rx_begin(0);
	rx_index = SLOTS;
	delays_max = 100 * SLOTS;
	if (!setjmp(endless)) {
		b43_dma_rx(ring);
		assert(!"the loop ended: the fault is fixed, change this test");
	}
	assert(warn_ons == 1 && !rx_frames);
	assert(wldev.rxdiag49.drop[B43_RXD49_DMA_LEN0] > 2 * SLOTS);
	delays_max = 0;
	rx_end();
}

static void present_rx_index_outside_ring(void)
{
	rx_status = 0xffffffff;
	dev_init(49);
	ring = ring_new(1);
	assert(op64_get_current_rxslot(ring) == 511);	/* not below 256 */
	free(ring);
	on_both(index_outside);
}

/* TX rings: each frame is a header slot and a frame slot. */
static struct b43_dmaring *tx_ring(int index, int frames)
{
	struct b43_dmaring *r = ring_new(16);
	int i;

	r->tx = true;
	r->index = index;
	r->current_slot = r->used_slots = 0;
	for (i = 0; i < r->nr_slots; i++)
		r->meta[i].skb = B43_DMA_PTR_POISON;
	for (i = 0; i < frames; i++) {
		struct sk_buff *skb = dev_alloc_skb(24);

		memset(skb_put(skb, 24), 0, 24);
		skb->data[0] = FC_DATA;
		r->meta[2 * i].skb = NULL;
		r->meta[2 * i + 1].skb = skb;
		r->meta[2 * i + 1].is_last_fragment = true;
		if (dma_txid49(r))
			dma_txid49_take(r, 2 * i);
	}
	r->used_slots = 2 * frames;
	r->current_slot = 2 * frames - 1;
	return r;
}

static void tx_ring_free(struct b43_dmaring *r)
{
	int i;

	for (i = 0; i < r->nr_slots; i++)
		if (r->meta[i].skb && !b43_dma_ptr_is_poisoned(r->meta[i].skb))
			dev_kfree_skb_any(r->meta[i].skb);
	skb_queue_purge(&wl.txstatus_queue);
	free(r);
}

#define TXID49(fifo, counter)	((fifo) | (counter) << 9)

static void tx_cookie49_fifo(void)
{
	struct b43_dmaring *r;
	int slot = -1;
	u16 fifo;

	dev_init(49);
	r = tx_ring(4, 1);
	wldev.dma.tx_ring_mcast = r;
	assert(parse_cookie(&wldev, TXID49(4, 1), &slot) == r && slot == 0);
	for (fifo = 0; fifo < 8; fifo++)
		if (fifo != 4)		/* no such FIFO, or no ring for it */
			assert(!parse_cookie(&wldev, TXID49(fifo, 1), &slot));
	assert(warns == 7);
	tx_ring_free(r);
}

static void tx_cookie49_counter(void)
{
	struct b43_dmaring *r;
	int slot = -1;

	dev_init(49);
	r = tx_ring(1, 2);
	wldev.dma.tx_ring_AC_BE = r;
	r->txid49_slot[63] = 15 + 1;
	assert(parse_cookie(&wldev, TXID49(1, 1), &slot) == r && slot == 0);
	assert(parse_cookie(&wldev, TXID49(1, 2), &slot) == r && slot == 2);
	assert(parse_cookie(&wldev, TXID49(1, 63), &slot) == r && slot == 15);
	/* No frame has this counter. */
	assert(!parse_cookie(&wldev, TXID49(1, 3), &slot));
	/* Counter 0 is never one, whatever the table holds. */
	r->txid49_slot[0] = 1;
	assert(!parse_cookie(&wldev, TXID49(1, 0), &slot));
	assert(warns == 2);
	tx_ring_free(r);
}

static void tx_cookie_ring(void)
{
	struct b43_dmaring *r;
	int slot = -1;

	dev_init(42);
	r = tx_ring(1, 1);
	wldev.dma.tx_ring_AC_BE = r;
	assert(parse_cookie(&wldev, 0x2000, &slot) == r && slot == 0);
	assert(!parse_cookie(&wldev, 0x0000, &slot));
	assert(!parse_cookie(&wldev, 0x1000, &slot));	/* no such ring here */
	assert(!parse_cookie(&wldev, 0x6000, &slot));
	assert(!parse_cookie(&wldev, 0xf000, &slot));
	assert(warns == 4);
	tx_ring_free(r);
}

static void tx_cookie_slot(void)
{
	struct b43_dmaring *r;
	int slot = -1;

	dev_init(42);
	r = tx_ring(1, 1);
	wldev.dma.tx_ring_AC_BE = r;
	assert(parse_cookie(&wldev, 0x2000 + r->nr_slots - 1, &slot) == r);
	assert(slot == r->nr_slots - 1);
	assert(!parse_cookie(&wldev, 0x2000 + r->nr_slots, &slot));
	assert(!parse_cookie(&wldev, 0x2fff, &slot));
	assert(warns == 2);
	tx_ring_free(r);
}

static unsigned int frames_done(const struct b43_dmaring *r, int frames)
{
	assert(wl.txstatus_queue.n * 2 + r->used_slots == 2u * frames);
	return wl.txstatus_queue.n;
}

static unsigned int tx_mpdus_run(u8 mpdus, int frames)
{
	struct b43_txstatus status = { .cookie = 0x2000, .acked = 1, .mpdus = mpdus };
	struct b43_dmaring *r;
	unsigned int done;

	dev_init(42);
	r = tx_ring(1, frames);
	wldev.dma.tx_ring_AC_BE = r;
	b43_dma_handle_txstatus(&wldev, &status);
	done = frames_done(r, frames);
	tx_ring_free(r);
	return done;
}

/* A status covers as many frames as it says, one at least, and no more than
 * the ring holds: 127 is the largest count of its field. */
static void tx_status_mpdus(void)
{
	assert(tx_mpdus_run(0, 5) == 1);
	assert(tx_mpdus_run(1, 5) == 1);
	assert(tx_mpdus_run(3, 5) == 3);
	assert(tx_mpdus_run(5, 5) == 5);
	assert(tx_mpdus_run(127, 5) == 5);
	assert(!warns && !warn_ons);
}

static unsigned int tx_mpdus49_run(unsigned int ampdu_max, int break_at)
{
	struct b43_txstatus status = { .cookie = TXID49(1, 1), .acked = 1, .mpdus = 127 };
	struct b43_dmaring *r;
	unsigned int done;

	dev_init(49);
	wldev.bcm43602_tx_ampdu_mpdu_count = ampdu_max;
	r = tx_ring(1, 4);
	if (break_at) {			/* another counter names this frame */
		r->txid49_slot[break_at + 1] = 0;
		r->txid49_slot[40] = 2 * break_at + 1;
	}
	wldev.dma.tx_ring_AC_BE = r;
	b43_dma_handle_txstatus(&wldev, &status);
	done = frames_done(r, 4);
	tx_ring_free(r);
	return done;
}

/* Core rev 49: the frame IDs that follow the first decide, not the count. */
static void tx_status49_mpdus(void)
{
	assert(tx_mpdus49_run(32, 0) == 4);
	assert(!wldev.rxdiag49.tx_ampdu_chain_mismatch_count);
	assert(tx_mpdus49_run(32, 2) == 2);
	assert(wldev.rxdiag49.tx_ampdu_chain_mismatch_count == 1);
	assert(tx_mpdus49_run(0, 0) == 1);	/* no A-MPDUs: one frame each */
	assert(!warns && !warn_ons);
}

/* A status that names a slot outside the used ones completes nothing. */
static void tx_status_slot_order(void)
{
	struct b43_txstatus status = { .acked = 1, .mpdus = 1 };
	struct b43_dmaring *r;

	dev_init(42);
	r = tx_ring(1, 3);
	wldev.dma.tx_ring_AC_BE = r;
	status.cookie = 0x2000 + 10;		/* free */
	b43_dma_handle_txstatus(&wldev, &status);
	assert(!frames_done(r, 3) && warns == 1);
	status.cookie = 0x2000 + 4;		/* two frames missed */
	b43_dma_handle_txstatus(&wldev, &status);
	assert(!frames_done(r, 3) && warns == 2);
	status.cookie = 0x2000 + 2;		/* one missed: both are completed */
	b43_dma_handle_txstatus(&wldev, &status);
	assert(frames_done(r, 3) == 2 && !warn_ons);
	tx_ring_free(r);
}

/* Core rev 49 with A-MPDUs: how many frames a later frame's status skips */
static void tx_status49_slot_ahead(void)
{
	struct b43_txstatus status = { .cookie = TXID49(1, 3), .acked = 1, .mpdus = 1 };
	struct b43_dmaring *r;

	dev_init(49);
	wldev.bcm43602_tx_ampdu_mpdu_count = 32;
	r = tx_ring(1, 4);
	wldev.dma.tx_ring_AC_BE = r;
	b43_dma_handle_txstatus(&wldev, &status);
	assert(frames_done(r, 4) == 3);
	assert(wldev.rxdiag49.tx_status_skip_frame_count == 2);
	/* An ID whose slot is past the used ones skips nothing. */
	r->txid49_slot[50] = 12 + 1;
	status.cookie = TXID49(1, 50);
	b43_dma_handle_txstatus(&wldev, &status);
	assert(frames_done(r, 4) == 3 && !warn_ons);
	tx_ring_free(r);
}

/* A second status for a frame that is done: its slot is empty. */
static void tx_status_empty_ring(void)
{
	struct b43_txstatus status = { .cookie = 0x2000, .acked = 1, .mpdus = 1 };
	struct b43_dmaring *r;

	dev_init(42);
	r = tx_ring(1, 1);
	wldev.dma.tx_ring_AC_BE = r;
	b43_dma_handle_txstatus(&wldev, &status);
	assert(frames_done(r, 1) == 1 && !warns);
	r->meta[2].is_last_fragment = true;	/* left over from an older frame */
	status.cookie = 0x2002;			/* the next slot to be used */
	b43_dma_handle_txstatus(&wldev, &status);
	assert(frames_done(r, 1) == 1 && r->used_slots == 0);
	assert(warns == 1 && !warn_ons);
	tx_ring_free(r);
}

/* The single status of an A-MPDU ends with the ring when no frame is marked
 * as the last one, and does nothing for a slot that is not the first. */
static void tx_ampdu_status_slot(void)
{
	struct b43_txstatus status = { .cookie = 0x2002, .acked = 1 };
	struct sk_buff_head mpdus;
	struct b43_dmaring *r;
	int i;

	dev_init(30);
	skb_queue_head_init(&mpdus);
	r = tx_ring(1, 3);
	for (i = 0; i < 3; i++)
		r->meta[2 * i + 1].ampdu = true;
	wldev.dma.tx_ring_AC_BE = r;
	assert(!b43_dma_ampdu_complete(&wldev, &status, &mpdus));
	assert(!mpdus.n && r->used_slots == 6);
	status.cookie = 0x2000;
	assert(b43_dma_ampdu_complete(&wldev, &status, &mpdus));
	assert(mpdus.n == 3 && r->used_slots == 0);
	status.cookie = 0x2006;			/* nothing is left */
	assert(!b43_dma_ampdu_complete(&wldev, &status, &mpdus));
	assert(mpdus.n == 3 && r->used_slots == 0 && !warns && !warn_ons);
	skb_queue_purge(&mpdus);
	tx_ring_free(r);
}

static const struct chip_length_test tests[] = {
	TEST(rx_len_zero),
	TEST(rx_len_smallest),
	TEST(rx_len_without_frame),
	TEST(rx_len_one_buffer),
	TEST(rx_len_largest),
	TEST(rx_len_longer_than_ring),
	TEST(rx_len_not_complete),
	TEST(rx_ring_index),
	TEST(present_rx_index_outside_ring),
	TEST(tx_cookie49_fifo),
	TEST(tx_cookie49_counter),
	TEST(tx_cookie_ring),
	TEST(tx_cookie_slot),
	TEST(tx_status_mpdus),
	TEST(tx_status49_mpdus),
	TEST(tx_status_slot_order),
	TEST(tx_status49_slot_ahead),
	TEST(tx_status_empty_ring),
	TEST(tx_ampdu_status_slot),
};

int main(void)
{
	return chip_length_run(tests, ARRAY_SIZE(tests));
}
