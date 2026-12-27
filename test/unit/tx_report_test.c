// SPDX-License-Identifier: GPL-2.0
/* The figures that xmit.c gives rate control for the TX statuses of the AC
 * microcode. The numbers of the A-MPDU cases have the form seen on a
 * BCM43602: a status with few MPDUs holds the attempts of many.
 */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>

typedef uint8_t u8;

#define IEEE80211_TX_CTL_AMPDU	0x1
#define IEEE80211_TX_STAT_AMPDU	0x2
#define B43_TXH_AC_RATES	4
#define DIV_ROUND_UP(n, d)	(((n) + (d) - 1) / (d))
#define min(a, b)		((a) < (b) ? (a) : (b))
#define max(a, b)		((a) > (b) ? (a) : (b))
#define max_t(t, a, b)		max((t)(a), (t)(b))

struct ieee80211_tx_rate {
	int idx, count;
};

struct ieee80211_tx_info {
	unsigned int flags;
	struct {
		struct ieee80211_tx_rate rates[B43_TXH_AC_RATES];
		u8 ampdu_len, ampdu_ack_len;
	} status;
};

struct b43_txstatus {
	u8 frame_count, acked, rate_tries[B43_TXH_AC_RATES], rate0_acked;
	u8 mpdus, mpdu_index;
};

#include "tx_report.inc"

/* What minstrel_ht adds up: attempts and successes at the first rate */
static unsigned int attempts, successes;

static struct ieee80211_tx_info fill(unsigned int flags, unsigned int blocks,
				     struct b43_txstatus st)
{
	struct ieee80211_tx_info info = { .flags = flags };
	unsigned int i;

	for (i = 0; i < B43_TXH_AC_RATES; i++)
		info.status.rates[i].idx = i < blocks ? 7 - (int)i : -1;
	st.frame_count = st.rate_tries[0];
	b43_fill_txstatus_rates_ac(&info, &st);
	if (info.flags & IEEE80211_TX_STAT_AMPDU) {
		attempts += info.status.rates[0].count * info.status.ampdu_len;
		successes += info.status.ampdu_ack_len;
	}
	return info;
}

int main(void)
{
	const unsigned int ampdu = IEEE80211_TX_CTL_AMPDU;
	struct ieee80211_tx_info r;

	/* Only the last MPDU of a status has figures. */
	r = fill(ampdu, 4, (struct b43_txstatus){ .mpdus = 50, .mpdu_index = 48,
		 .acked = 1, .rate_tries = { 51 }, .rate0_acked = 50 });
	assert(!(r.flags & IEEE80211_TX_STAT_AMPDU) && !attempts);

	/* One of 50 MPDUs sent again is 51 attempts, and not 100. */
	fill(ampdu, 4, (struct b43_txstatus){ .mpdus = 50, .mpdu_index = 49,
	     .acked = 1, .rate_tries = { 51 }, .rate0_acked = 50 });
	assert(attempts == 51 && successes == 50);

	/* Two statuses whose attempts are booked in one of them */
	attempts = successes = 0;
	fill(ampdu, 4, (struct b43_txstatus){ .mpdus = 60, .mpdu_index = 59,
	     .acked = 1, .rate_tries = { 4 }, .rate0_acked = 3 });
	fill(ampdu, 4, (struct b43_txstatus){ .mpdus = 3, .mpdu_index = 2,
	     .acked = 1, .rate_tries = { 62 }, .rate0_acked = 60 });
	assert(attempts == 66 && successes == 63);

	/* What a fallback rate sent is no success of the first rate. */
	attempts = successes = 0;
	r = fill(ampdu, 4, (struct b43_txstatus){ .mpdus = 40, .mpdu_index = 39,
		 .acked = 1, .rate_tries = { 40, 10 }, .rate0_acked = 30 });
	assert(attempts == 40 && successes == 30);
	assert(r.status.rates[1].idx < 0);

	/* No attempt at the first rate: nothing to learn about it */
	attempts = successes = 0;
	fill(ampdu, 4, (struct b43_txstatus){ .mpdus = 2, .mpdu_index = 1,
	     .acked = 1, .rate_tries = { 0, 2 } });
	assert(!attempts && !successes);

	/* A status of one MPDU, with its own counts and with those of many */
	fill(ampdu, 1, (struct b43_txstatus){ .mpdus = 1, .acked = 1,
	     .rate_tries = { 1 } });
	assert(attempts == 1 && successes == 1);
	attempts = successes = 0;
	fill(ampdu, 1, (struct b43_txstatus){ .mpdus = 1, .acked = 1,
	     .rate_tries = { 16 }, .rate0_acked = 14 });
	assert(attempts == 16 && successes == 14);

	/* A frame outside an A-MPDU keeps the attempts of each block. */
	r = fill(0, 3, (struct b43_txstatus){ .mpdus = 1, .acked = 1,
		 .rate_tries = { 4, 2, 1 } });
	assert(!(r.flags & IEEE80211_TX_STAT_AMPDU));
	assert(r.status.rates[0].count == 4 && r.status.rates[1].count == 2 &&
	       r.status.rates[2].count == 1 && r.status.rates[3].idx < 0);
	return 0;
}
