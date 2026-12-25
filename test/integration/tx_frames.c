// SPDX-License-Identifier: GPL-2.0
/*
 * B43_TX_FRAMES=N: N data frames that wait in the BE ring when the interface
 * goes down. No peripheral sends them, so b43 has to give them back with the
 * ring. Each has a copy in low memory: its own buffer gets an address the
 * engine cannot reach, and the ring takes the 30-bit limit while it is
 * mapped, as on the hosts with such an engine.
 *
 * For the leak check (confirm_dut_leaks.py), not for a score: the frames add
 * operations no capture has.
 */
#include <linux/skbuff.h>
#include <net/mac80211.h>

#include "b43.h"
#include "dma.h"
#include "main.h"
#include "trace_out.h"
#include "tx_frames.h"

#define FRAME_LEN	1000

extern struct ieee80211_hw *b43_test_hw;
void b43_trace_note(const char *fmt, int arg);

/* The caller keeps no pointer to the frame, or the leak check would find it. */
static noinline int queue_frame(struct b43_wldev *dev,
				struct ieee80211_vif *vif)
{
	struct b43_dmaring *ring = dev->dma.tx_ring_AC_BE;
	enum b43_dmatype type = ring->type;
	struct ieee80211_tx_info *info;
	struct ieee80211_hdr *hdr;
	struct sk_buff *skb;
	int i, err;

	skb = __netdev_alloc_skb(NULL, FRAME_LEN +
				 sizeof(struct skb_shared_info), GFP_KERNEL);
	if (!skb)
		return -ENOMEM;
	skb->end = FRAME_LEN;
	hdr = skb_put(skb, FRAME_LEN);
	hdr->frame_control = cpu_to_le16(IEEE80211_FTYPE_DATA);
	skb_set_queue_mapping(skb, IEEE80211_AC_BE);

	info = IEEE80211_SKB_CB(skb);
	info->band = b43_test_hw->conf.chandef.chan->band;
	info->control.vif = vif;
	info->control.rates[0].count = 1;
	for (i = 1; i < IEEE80211_TX_MAX_RATES; i++)
		info->control.rates[i].idx = -1;

	b43_test_dma_far_len = FRAME_LEN;
	ring->type = B43_DMA_30BIT;
	err = b43_dma_tx(dev, skb);
	ring->type = type;
	if (err)
		consume_skb(skb);
	return err;
}

void b43_test_tx_frames(struct ieee80211_vif *vif)
{
	long i, want = b43_test_env_long("B43_TX_FRAMES", 0);
	int queued = 0, copied = 0;

	for (i = 0; i < want; i++) {
		if (queue_frame(hw_to_b43_wl(b43_test_hw)->current_dev, vif))
			break;
		queued++;
		copied += !b43_test_dma_far_len;
	}
	b43_test_dma_far_len = 0;
	if (want) {
		b43_trace_note("tx frames queued: %d\n", queued);
		b43_trace_note("tx frames copied: %d\n", copied);
	}
}
