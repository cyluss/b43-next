// SPDX-License-Identifier: GPL-2.0
/*
 * Run the TX status loops of main.c on a status queue that ends, and on a
 * device that goes away and then reads as all ones.
 */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>

typedef uint8_t u8;
typedef uint16_t u16;
typedef uint32_t u32;
typedef uint64_t u64;

struct b43_wldev {
	bool ampdu_txstat_pending;
	u32 ampdu_txstat[2];
};

#define ARRAY_SIZE(a) (sizeof(a) / sizeof((a)[0]))
#define FIELD_GET(mask, reg) (((reg) & (mask)) >> __builtin_ctz(mask))
#define IEEE80211_MAX_SN 0xfff
#define IEEE80211_SEQ_TO_SN(seq) ((seq) >> 4)
#define B43_TXH_AC_RATES 4
#define b43dbg(...) ((void)0)

#include "txstatus_struct.inc"

static const u32 *queue;
static unsigned int queued, reads, handled;
static bool gone;

static u32 b43_read32(struct b43_wldev *dev, unsigned int reg)
{
	/* A loop that does not end fails here. */
	assert(++reads < 100);
	if (reg == B43_MMIO_XMITSTAT_0 && queued) {
		queued--;
		return *queue++;
	}
	return gone ? 0xFFFFFFFF : 0;
}

static void b43_handle_txstatus(struct b43_wldev *dev,
				const struct b43_txstatus *status)
{
	handled++;
}

#define read_poll_timeout_atomic(op, val, cond, delay, limit, first, ...) \
	((val) = op(__VA_ARGS__), (cond) ? 0 : -1)

#include "txstatus.inc"

int main(void)
{
	static const struct {
		void (*loop)(struct b43_wldev *dev);
		u32 queue[2];		/* what XMITSTAT_0 reads first */
		unsigned int queued, handled;
	} runs[] = {
		/* One acknowledged frame */
		{ b43_txstatus_poll_fw4, { 0x10030003 }, 1, 1 },
		/* An A-MPDU whose block ack bitmap does not come */
		{ b43_txstatus_poll_fw4, { 0x10030023 }, 1, 0 },
		{ b43_txstatus_drain_fw4, { 0x10030003 }, 1, 0 },
		/* The AC status is two packages. */
		{ b43_txstatus_poll_ac, { 0x10038001, 0x10030001 }, 2, 1 },
		{ b43_txstatus_drain_ac, { 0x10038001, 0x10030001 }, 2, 0 },
	};
	unsigned int i;

	for (i = 0; i < 2 * ARRAY_SIZE(runs); i++) {
		struct b43_wldev dev = {0};

		gone = i % 2;
		queue = runs[i / 2].queue;
		queued = runs[i / 2].queued;
		reads = 0;
		handled = 0;
		runs[i / 2].loop(&dev);
		assert(!queued && handled == runs[i / 2].handled);
	}
	return 0;
}
