// SPDX-License-Identifier: GPL-2.0
/* The lengths, offsets and indexes that xmit.c reads from a receive header and
 * from a TX status (#263), and the beacon length in main.c. A frame is a buffer
 * of its exact size: the address sanitizer faults a read past its end. The frame
 * contents are made up.
 */
#include "chip_length.h"

#define FO	B43_DMA0_RX_FW598_FO
#define AMSDU(type)	(B43_RX_MAC_AMSDU | (u32)(type) << 17)
#define TRAILER	2		/* core rev 49: behind each frame and piece */
#define MIN_LEN	((unsigned int)B43_DMA_RX_MIN_FRAME_LEN)

static struct bus_dev bus;
static struct channel chan = { .center_freq = 5180 };
static struct chandef chandef = { .chan = &chan, .center_freq1 = 5180 };
static struct ieee80211_hw hw = { .conf.chandef.chan = &chan };
static struct ieee80211_vif vif;
static struct b43_wl wl;
static struct b43_wldev wldev;
static struct b43_fw_hdr fw_hdr;
static bool ht_on;
static unsigned int tims, polls;

static const u8 b43_cck_rates[4];

#define jiffies		0UL
#define b43_ht_enabled(dev)		ht_on
#define b43_nphy_ht_enabled(dev)	((dev)->phy.nphy_ht)
#define b43_ht_core(dev)		false
#define b43_is_40mhz(dev)		false
#define b43_current_band(wl)		NL80211_BAND_5GHZ
#define b43_rssi_postprocess(...)	0
#define b43_tsf_read(dev, tsf)		((void)(*(tsf) = 0))
#define ieee80211_channel_to_frequency(chan, band)	(chan)
#define b43_plcp_get_bitrate_idx_ofdm(plcp, ghz5)	(-1)
#define b43_plcp_get_bitrate_idx_cck(plcp)		(-1)
#define ktime_get_ns()			0
#define b43_read32(dev, reg)		0
#define B43_MMIO_REV3PLUS_TSF_LOW	0
#define B43_MMIO_TSF_CFP_START		0
#define hweight8(v)			__builtin_popcount(v)
#define B43_DEBUG			0

/* Station power save (main.c, b43_ps_rx()) */
#define b43_sta_next_tbtt(dev, bi)	0
#define b43_set_sta_tbtt(dev, bi)	do { } while (0)
#define b43_ps_timeout(wl)		0
#define b43_power_saving_ctl_bits(...)	do { } while (0)
#define b43_ps_send_null(...)		do { } while (0)
#define schedule_delayed_work(...)	do { } while (0)
#define ieee80211_pspoll_get(hw, vif)	NULL
#define b43_ps_send(...)		((void)polls++)

static const struct element *cfg80211_find_elem(u8 id, const u8 *p, unsigned int len)
{
	while (len >= 2 && len - 2 >= p[1]) {
		if (*p == id)
			return (const struct element *)p;
		len -= 2 + p[1];
		p += 2 + p[1];
	}
	return NULL;
}

static bool ieee80211_check_tim(const void *tim, u8 len, u16 aid, bool s1g)
{
	tims++;
	return len >= 4;
}

static void b43_ps_rx(struct b43_wldev *dev, struct sk_buff *skb);

#include "rx_length.inc"

/* Core rev 49 with its AC-PHY */
static void dev_init(void)
{
	memset(&wldev, 0, sizeof(wldev));
	memset(&wl, 0, sizeof(wl));
	memset(&vif, 0x22, sizeof(vif));
	skb_queue_head_init(&wl.rx_queue);
	fw_hdr = (struct b43_fw_hdr){
		.rx_rate = b43_rx_rate_ac,
		.rx_frame_offset = FO,
		.rx_mac_status = offsetof(struct b43_rxhdr_fw4, format_598.mac_status),
		.rx_mac_time = offsetof(struct b43_rxhdr_fw4, format_598.mac_time),
		.rx_channel = offsetof(struct b43_rxhdr_fw4, format_598.channel),
		.rx_amsdu = true,
	};
	bus.core_rev = 49;
	ht_on = false;
	wl.hw = &hw;
	wl.vif = &vif;
	wldev.dev = &bus;
	wldev.wl = &wl;
	wldev.phy.type = B43_PHYTYPE_AC;
	wldev.phy.chandef = &chandef;
	wldev.fw.layout.hdr = &fw_hdr;
	wldev.fw.layout.new_kidx_api = true;
	tims = polls = 0;
	warns = warn_ons = 0;
}

/* The same microcode header on an N-PHY with HT: no trailer, each A-MSDU piece
 * with its own padding, the MPDU under the last piece's status */
static void dev_init_nphy_ht(void)
{
	dev_init();
	bus.core_rev = 30;
	wldev.phy.type = B43_PHYTYPE_N;
	wldev.phy.nphy_ht = ht_on = true;
	wldev.rxchain = 3;
	fw_hdr.rx_rate = NULL;
	fw_hdr.rx_amsdu_ht_only = fw_hdr.rx_ht_plcp = true;
}

static void dev_end(void)
{
	skb_queue_purge(&wl.rx_queue);
	b43_rx_amsdu_free(&wldev);
	assert(!skbs_live);
}

/* One frame through b43_rx(), as dma_rx_deliver() passes it: the RX header in
 * front of @len bytes, the last PLCP bytes and the 802.11 header at @plcp. */
static void rx(u32 macstat, u16 phystat0, unsigned int len, int plcp_off, const u8 *plcp, u16 fc)
{
	struct sk_buff *skb = dev_alloc_skb(FO + len);
	u8 *p = skb_put(skb, FO + len);
	struct b43_rxhdr_fw4 *h = (struct b43_rxhdr_fw4 *)p;
	unsigned int i;

	memset(p, 0x11, FO + len);
	memset(h, 0, sizeof(*h));
	h->frame_len = len;
	h->phy_status0 = phystat0;
	h->format_598.mac_status = macstat;
	h->format_598.channel = B43_PHYTYPE_N;
	for (i = 0; plcp && i < 6 && plcp_off + i < len; i++)
		p[FO + plcp_off + i] = plcp[i];
	if (len >= plcp_off + 6u + 2)
		put_unaligned_le16(fc, p + FO + plcp_off + 6);
	skb_pull(skb, FO);
	b43_rx(&wldev, skb, h);
}

/* A data frame on core rev 49: with PADDING the PLCP is at byte 0, without it
 * its first two bytes are the last of the RX header. */
static void rx49(u32 macstat, unsigned int len, u16 fc)
{
	rx(macstat, B43_RX_PHYST0_OFDM, len, macstat & B43_RX_MAC_PADDING ? 0 : -2, NULL, fc);
}

#define DROPPED(why)	(wldev.rxdiag49.drop[why] == 1 && DROPS(&wldev) == 1 && !wl.rx_queue.n)

/* (c) of #263: the copy of a receive header stays inside the bytes in front of
 * the frame at every frame offset, so it reads only what the chip wrote. */
static void rx_header_size(void)
{
	struct b43_rxhdr_fw4 *h;

	_Static_assert(sizeof(*h) <= B43_DMA0_RX_FW351_FO, "RX header");
	_Static_assert(sizeof(*h) <= B43_DMA0_RX_FW598_FO, "RX header");
	_Static_assert(sizeof(*h) <= B43_DMA0_RX_AC_FO, "RX header");

	/* An A-MSDU piece of no bytes behind the header: only FO bytes exist. */
	dev_init();
	rx(AMSDU(B43_RX_AGG_FIRST), 0, 0, 0, NULL, 0);
	assert(DROPPED(B43_RXD49_AMSDU_HELD));
	dev_end();
}

/* The trailer cut. PRESENT BEHAVIOUR, a fault: the frame is dropped, but no
 * drop is counted. dma.c passes no frame this short. The fix changes the count
 * here. */
static void present_rx_trailer_short(void)
{
	unsigned int len;

	for (len = 0; len < TRAILER; len++) {
		dev_init();
		rx49(0, len, FC_DATA);
		assert(!wl.rx_queue.n && wldev.rxdiag49.rx_calls == 1);
		assert(DROPS(&wldev) == 0);	/* 1 after the fix */
		dev_end();
	}
}

/* The shortest frame, without and with the padding in front of its PLCP */
static void rx_frame_short(void)
{
	dev_init();
	rx49(0, MIN_LEN, FC_DATA);
	assert(wl.rx_queue.n == 1 && wl.rx_queue.first->len == 14 && !DROPS(&wldev));
	dev_end();
	dev_init();
	rx49(0, MIN_LEN - 1, FC_DATA);
	assert(DROPPED(B43_RXD49_SHORT));
	dev_end();

	dev_init();
	rx49(B43_RX_MAC_PADDING, MIN_LEN + TRAILER, FC_DATA);
	assert(wl.rx_queue.n == 1 && wl.rx_queue.first->len == 14 && !DROPS(&wldev));
	dev_end();
	dev_init();
	rx49(B43_RX_MAC_PADDING, MIN_LEN + TRAILER - 1, FC_DATA);
	assert(DROPPED(B43_RXD49_SHORT));
	dev_end();
	assert(!warns && !warn_ons);
}

/* The longest frame, as long as dma.c passes one */
static void rx_frame_long(void)
{
	dev_init();
	rx49(B43_RX_MAC_PADDING, 2 + B43_DMA_RX_MAX_FRAME_LEN, FC_QOS_DATA);
	assert(wl.rx_queue.n == 1 && !DROPS(&wldev));
	assert(wl.rx_queue.first->len == IEEE80211_MAX_MPDU_LEN_VHT_7991);
	dev_end();
}

static void rx_key(u32 idx)
{
	dev_init();
	wldev.key[ARRAY_SIZE(wldev.key) - 1].algorithm = B43_SEC_ALGO_AES;
	rx49(B43_RX_MAC_DEC | FIELD_PREP(B43_RX_MAC_KEYIDX, idx), 200, FC_DATA);
}

static void rx_key_index(void)
{
	static const u8 mcs7[6] = { 7 };

	rx_key(ARRAY_SIZE(wldev.key) - 1);
	assert(wl.rx_queue.n == 1);
	assert(IEEE80211_SKB_RXCB(wl.rx_queue.first)->flag & RX_FLAG_DECRYPTED);
	dev_end();

	/* One WARN_ON() for each such frame, when the driver has debugging. */
	rx_key(ARRAY_SIZE(wldev.key));
	assert(DROPPED(B43_RXD49_KEYIDX) && warn_ons == 1);
	dev_end();
	rx_key(63);
	assert(DROPPED(B43_RXD49_KEYIDX) && warn_ons == 1);
	dev_end();

	/* The HT N-PHY: index 63 is a decrypted frame, not read from the table. */
	dev_init_nphy_ht();
	rx(B43_RX_MAC_DEC | B43_RX_MAC_KEYIDX | B43_RX_MAC_RXST_VALID, B43_RX_PHYST0_PRE_N, 200, 0,
	   mcs7, FC_DATA);
	assert(wl.rx_queue.n == 1 && !warn_ons);
	assert(IEEE80211_SKB_RXCB(wl.rx_queue.first)->flag & RX_FLAG_DECRYPTED);
	dev_end();
}

static void rx_encrypted(u16 fc, unsigned int len, bool ok)
{
	dev_init();
	wldev.key[5].algorithm = B43_SEC_ALGO_AES;
	rx49(B43_RX_MAC_DEC | FIELD_PREP(B43_RX_MAC_KEYIDX, 5), 4 + len + TRAILER, fc);
	assert(ok ? wl.rx_queue.n == 1 && wl.rx_queue.first->len == len && !DROPS(&wldev) :
		    DROPPED(B43_RXD49_SHORT3));
	assert(!warns && !warn_ons);
	dev_end();
}

/* A decrypted frame has its 802.11 header and three bytes of the cipher's. */
static void rx_cipher_header_short(void)
{
	rx_encrypted(FC_DATA, 24 + 3, true);
	rx_encrypted(FC_DATA, 24 + 2, false);
	rx_encrypted(FC_QOS_DATA, 26 + 3, true);
	rx_encrypted(FC_QOS_DATA, 26 + 2, false);
	rx_encrypted(FC_QOS_DATA | FC_A4 | FC_ORDER, 36 + 3, true);
	rx_encrypted(FC_QOS_DATA | FC_A4 | FC_ORDER, 36 + 2, false);
}

/* The HT-SIG in front of a pre-standard N frame is read only when it is there. */
static void rx_ht_sig_short(void)
{
	static const u8 mcs7[6] = { 7 };
	unsigned int len;

	for (len = 0; len < 8; len++) {
		dev_init_nphy_ht();
		rx(B43_RX_MAC_PADDING | B43_RX_MAC_RXST_VALID, B43_RX_PHYST0_PRE_N, len, 2, mcs7, 0);
		assert(!wl.rx_queue.n);
		dev_end();
	}
	dev_init_nphy_ht();
	rx(B43_RX_MAC_PADDING | B43_RX_MAC_RXST_VALID, B43_RX_PHYST0_PRE_N, 100, 2, mcs7, FC_DATA);
	assert(wl.rx_queue.n == 1 && IEEE80211_SKB_RXCB(wl.rx_queue.first)->rate_idx == 7);
	dev_end();
	assert(!warns && !warn_ons);
}

/* The bytes 6 and 7 of the LLC header, for frames of @len bytes */
static void rx_eapol_length(void)
{
	unsigned int len;

	dev_init();
	for (len = 0; len <= 34; len++) {
		struct sk_buff *skb = dev_alloc_skb(len);
		u8 *p = skb_put(skb, len);

		memset(p, 0, len);
		if (len)
			p[0] = FC_QOS_DATA;
		if (len == 34) {
			p[32] = 0x88;
			p[33] = 0x8e;
		}
		assert(b43_skb_is_eapol49(skb) == (len == 34));
		dev_kfree_skb_any(skb);
	}
}

/* The second address is read only in a frame that has one. */
static void rx_bssid_length(void)
{
	dev_init();
	wl.ps_enabled = true;
	memset(wl.bssid, 0x11, ETH_ALEN);
	memset(vif.addr, 0x11, ETH_ALEN);
	wldev.ps = wldev.ps_tbtt = true;
	rx49(0, MIN_LEN, FC_DATA | FC_MOREDATA);	/* no second address */
	assert(wl.rx_queue.n == 1 && !polls);
	rx49(0, 4 + 24 + TRAILER - 1, FC_DATA | FC_MOREDATA);
	assert(wl.rx_queue.n == 2 && !polls);
	rx49(0, 4 + 24 + TRAILER, FC_DATA | FC_MOREDATA);
	assert(wl.rx_queue.n == 3 && polls == 1);
	dev_end();
}

static void beacon(unsigned int len, const u8 *elems)
{
	struct sk_buff *skb;
	u8 *p;

	dev_init();
	wldev.ps = true;
	skb = dev_alloc_skb(len);
	p = skb_put(skb, len);
	memset(p, 0, len);
	p[0] = FC_BEACON;
	if (elems)
		memcpy(p + 36, elems, len - 36 - FCS_LEN);
	b43_ps_rx(&wldev, skb);
	dev_kfree_skb_any(skb);
}

/* A beacon of power save: 36 bytes, its elements and the FCS */
static void rx_beacon_length(void)
{
	static const u8 tim[6] = { WLAN_EID_TIM, 4, 0, 1, 0, 2 };

	beacon(36 + FCS_LEN - 1, NULL);
	assert(!wldev.ps_tbtt && !tims);
	beacon(24, NULL);
	assert(!wldev.ps_tbtt && !tims);
	beacon(36 + FCS_LEN, NULL);
	assert(wldev.ps_tbtt && !tims);
	beacon(36 + sizeof(tim) + FCS_LEN, tim);
	assert(wldev.ps_tbtt && tims == 1 && polls == 1);
}

static void rx_piece(u32 type, unsigned int len)
{
	rx(AMSDU(type), B43_RX_PHYST0_OFDM, len, -2, NULL, FC_QOS_DATA);
}

/* Core rev 49: the pieces without their trailers, over every size of a piece */
static void amsdu49_join(void)
{
	dev_init();
	rx_piece(B43_RX_AGG_FIRST, 4 + 1500 + TRAILER);
	assert(wldev.rx_amsdu->len == 4 + 1500 && !wl.rx_queue.n);
	rx_piece(B43_RX_AGG_MIDDLE, 1500 + TRAILER);
	rx_piece(B43_RX_AGG_LAST, 100 + TRAILER);
	assert(wl.rx_queue.n == 1 && wl.rx_queue.first->len == 3100 && !wldev.rx_amsdu);
	dev_end();

	dev_init();
	rx_piece(B43_RX_AGG_FIRST, 4 + 14 + TRAILER);	/* the smallest */
	rx_piece(B43_RX_AGG_LAST, TRAILER);
	assert(wl.rx_queue.n == 1 && wl.rx_queue.first->len == 14);
	dev_end();

	dev_init();					/* too short once joined */
	rx_piece(B43_RX_AGG_FIRST, 4 + 13 + TRAILER);
	rx_piece(B43_RX_AGG_LAST, TRAILER);
	assert(!wl.rx_queue.n && wldev.rxdiag49.drop[B43_RXD49_SHORT] == 1);
	dev_end();

	dev_init();					/* a piece without its first */
	rx_piece(B43_RX_AGG_MIDDLE, 200);
	rx_piece(B43_RX_AGG_LAST, 200);
	assert(!wl.rx_queue.n && !wldev.rx_amsdu);
	assert(wldev.rxdiag49.drop[B43_RXD49_AMSDU_HELD] == 2);
	dev_end();
	assert(!warns && !warn_ons);
}

/* A piece shorter than its trailer. PRESENT BEHAVIOUR, (b) of #263: a piece
 * that is dropped counts as one that is held. */
static void amsdu49_first_short(void)
{
	unsigned int len;

	for (len = 0; len < TRAILER; len++) {
		dev_init();
		rx_piece(B43_RX_AGG_FIRST, len);
		assert(!wldev.rx_amsdu && !skbs_live && DROPPED(B43_RXD49_AMSDU_HELD));
		dev_end();
	}
}

static void amsdu49_later_short(void)
{
	unsigned int len;

	for (len = 0; len < TRAILER; len++) {
		dev_init();
		rx_piece(B43_RX_AGG_FIRST, 200);
		rx_piece(B43_RX_AGG_LAST, len);
		assert(!wldev.rx_amsdu && !skbs_live && !wl.rx_queue.n);
		assert(wldev.rxdiag49.drop[B43_RXD49_AMSDU_HELD] == 2);
		dev_end();
	}
}

/* (a) of #263, #279: on core rev 49 no join is longer than the longest MPDU.
 * The piece that would take the join past it is dropped with the join, and
 * counted. The pieces after it have no first piece and count as held.
 */
static void amsdu49_no_limit(void)
{
	const unsigned int piece = IEEE80211_MAX_MPDU_LEN_VHT_3895;

	dev_init();
	rx_piece(B43_RX_AGG_FIRST, 4 + 1500 + TRAILER);
	rx_piece(B43_RX_AGG_MIDDLE, piece + TRAILER);
	assert(wldev.rx_amsdu->len == 4 + 1500 + piece);
	rx_piece(B43_RX_AGG_MIDDLE, piece + TRAILER);	/* 9.3 kB: past it */
	assert(!wldev.rx_amsdu && !skbs_live);
	assert(wldev.rxdiag49.drop[B43_RXD49_AMSDU_LONG] == 1);
	rx_piece(B43_RX_AGG_MIDDLE, piece + TRAILER);
	rx_piece(B43_RX_AGG_LAST, 100 + TRAILER);
	assert(!wl.rx_queue.n && !wldev.rx_amsdu);
	assert(wldev.rxdiag49.drop[B43_RXD49_AMSDU_LONG] == 1);
	dev_end();

	dev_init();				/* exactly the limit stays */
	rx_piece(B43_RX_AGG_FIRST, 4 + 1500 + TRAILER);
	rx_piece(B43_RX_AGG_MIDDLE,
		 IEEE80211_MAX_MPDU_LEN_VHT_7991 - 4 - 1500 - 100 + TRAILER);
	rx_piece(B43_RX_AGG_LAST, 100 + TRAILER);
	assert(wl.rx_queue.n == 1);
	assert(!wldev.rxdiag49.drop[B43_RXD49_AMSDU_LONG]);
	dev_end();
}

/* The HT N-PHY: an HT-SIG with the length @psdu, then a first and a last piece */
static void amsdu_psdu(unsigned int psdu, unsigned int first, unsigned int last, u32 last_stat)
{
	u8 sig[6] = { 7, psdu, psdu >> 8 };

	dev_init_nphy_ht();
	rx(AMSDU(B43_RX_AGG_FIRST) | B43_RX_MAC_RXST_VALID, B43_RX_PHYST0_PRE_N, first, 0, sig,
	   FC_QOS_DATA);
	rx(AMSDU(B43_RX_AGG_LAST) | B43_RX_MAC_RXST_VALID | last_stat, B43_RX_PHYST0_PRE_N, last, 0,
	   NULL, 0);
	assert(!wldev.rx_amsdu);
}

static void amsdu_psdu_length(void)
{
	amsdu_psdu(1000, 6 + 600, 400, 0);
	assert(wl.rx_queue.n == 1 && wl.rx_queue.first->len == 1000);
	dev_end();
	amsdu_psdu(7991, 6 + 3991, 4000, 0);		/* the longest */
	assert(wl.rx_queue.n == 1 && wl.rx_queue.first->len == 7991);
	dev_end();
	amsdu_psdu(7992, 6 + 3992, 4000, 0);
	assert(!wl.rx_queue.n);
	dev_end();
	amsdu_psdu(0, 6 + 600, 400, 0);
	assert(!wl.rx_queue.n);
	dev_end();
	assert(!warns && !warn_ons);
}

static void amsdu_psdu_longer(void)
{
	static const u8 sig[6] = { 7, 1000 & 0xff, 1000 >> 8 };

	amsdu_psdu(1000, 6 + 600, 401, 0);
	assert(!wl.rx_queue.n);
	dev_end();

	/* Middle pieces past the PLCP's length are not kept. */
	dev_init_nphy_ht();
	rx(AMSDU(B43_RX_AGG_FIRST), B43_RX_PHYST0_PRE_N, 6 + 600, 0, sig, FC_QOS_DATA);
	rx(AMSDU(B43_RX_AGG_MIDDLE), B43_RX_PHYST0_PRE_N, 400, 0, NULL, 0);
	assert(wldev.rx_amsdu->len == 1006);
	rx(AMSDU(B43_RX_AGG_MIDDLE), B43_RX_PHYST0_PRE_N, 1, 0, NULL, 0);
	assert(!wldev.rx_amsdu && !wl.rx_queue.n);
	dev_end();
}

static void amsdu_psdu_shorter(void)
{
	amsdu_psdu(1000, 6 + 600, 399, 0);
	assert(!wl.rx_queue.n);
	dev_end();
}

/* A later piece with the padding flag and without the padding bytes */
static void amsdu_padding_short(void)
{
	amsdu_psdu(601, 6 + 600, 2 + 1, B43_RX_MAC_PADDING);
	assert(wl.rx_queue.n == 1 && wl.rx_queue.first->len == 601);
	dev_end();
	amsdu_psdu(601, 6 + 600, 1, B43_RX_MAC_PADDING);
	assert(!wl.rx_queue.n);
	dev_end();
}

/* A first piece too short for the PLCP header that gives the length */
static void amsdu_plcp_short(void)
{
	amsdu_psdu(1000, 5, 400, 0);
	assert(!wl.rx_queue.n);
	dev_end();
	amsdu_psdu(1000, 0, 400, 0);
	assert(!wl.rx_queue.n);
	dev_end();
}

/* A CCK PLCP header with the length 0 and its extension bit: 0 - 1 */
static void amsdu_psdu_length_cck(void)
{
	static const u8 zero[6] = { 110, 0x80 }, us800[6] = { 110, 0, 800 & 0xff, 800 >> 8 };

	dev_init_nphy_ht();
	rx(AMSDU(B43_RX_AGG_FIRST), B43_RX_PHYST0_CCK, 6 + 600, 0, zero, FC_QOS_DATA);
	rx(AMSDU(B43_RX_AGG_MIDDLE), B43_RX_PHYST0_CCK, 400, 0, NULL, 0);
	assert(!wldev.rx_amsdu);
	rx(AMSDU(B43_RX_AGG_FIRST), B43_RX_PHYST0_CCK, 6 + 600, 0, us800, FC_QOS_DATA);
	rx(AMSDU(B43_RX_AGG_MIDDLE), B43_RX_PHYST0_CCK, 500, 0, NULL, 0);
	assert(wldev.rx_amsdu && wldev.rx_amsdu->len == 1106);
	dev_end();
}

static void rx_mcs(u16 ftype, const u8 *sig, bool ok)
{
	dev_init();
	rx(B43_RX_MAC_PADDING, ftype, 200, 0, sig, FC_DATA);
	assert(ok ? wl.rx_queue.n == 1 && !DROPS(&wldev) : DROPPED(B43_RXD49_BAD_RATE));
	assert(!warns && !warn_ons);
	dev_end();
}

static void rx_mcs_index(void)
{
	static const u8 vht9[6] = { 1, 0, 0, 9 << 4 }, vht10[6] = { 1, 0, 0, 10 << 4 };
	static const u8 ht76[6] = { 76, 1 }, ht77[6] = { 77, 1 };

	rx_mcs(B43_RX_PHYST0_VHT, vht9, true);
	rx_mcs(B43_RX_PHYST0_VHT, vht10, false);
	rx_mcs(B43_RX_PHYST0_HT, ht76, true);
	rx_mcs(B43_RX_PHYST0_HT, ht77, false);
}

static void rx_rate_count_index(void)
{
	struct b43_rx_rate49 *r = calloc(1, sizeof(*r));

	assert(r);
	b43_rx_rate49_count(r, B43_RX_RATE49_VHT, 9, 8, 2, false);
	assert(r->mcs_count[9] == 1 && !r->mcs_bad_count);
	b43_rx_rate49_count(r, B43_RX_RATE49_VHT, 10, 8, 2, false);
	b43_rx_rate49_count(r, B43_RX_RATE49_VHT, 15, 8, 2, false);
	assert(r->mcs_bad_count == 2);
	b43_rx_rate49_count(r, B43_RX_RATE49_HT, 76, 0, 0, false);
	assert(r->mcs_count[4] == 1 && r->mcs_bad_count == 2);
	free(r);
}

/* The LCN-PHY's gain index is six bits wide, the table has 38 entries. */
static void rx_gain_index(void)
{
	unsigned int gidx;

	for (gidx = 0; gidx < 64; gidx++) {
		struct sk_buff *skb;
		struct b43_rxhdr_fw4 *h;

		dev_init();
		bus.core_rev = 24;
		wldev.phy.type = B43_PHYTYPE_LCN;
		skb = dev_alloc_skb(FO + 100);
		h = memset(skb_put(skb, FO + 100), 0, FO + 100);
		h->phy_status0 = B43_RX_PHYST0_VHT;
		h->phy_status2 = gidx << 10;
		h->jssi = (u8)-60;
		h->format_598.mac_status = B43_RX_MAC_RXST_VALID;
		((u8 *)h)[FO] = 1;
		skb_pull(skb, FO);
		b43_rx(&wldev, skb, h);
		assert(wl.rx_queue.n == 1);
		if (gidx >= 34)
			assert(IEEE80211_SKB_RXCB(wl.rx_queue.first)->signal == -58);
		dev_end();
	}
}

static bool ba_acked(u16 sn, u64 bitmap)
{
	struct b43_txstatus status = { .acked = 1, .ba_ssn = 4090, .ba_bitmap = bitmap };
	struct sk_buff *skb = dev_alloc_skb(24);
	bool acked;

	memset(skb_put(skb, 24), 0, 24);
	((struct ieee80211_hdr *)skb->data)->seq_ctrl = IEEE80211_SN_TO_SEQ(sn);
	acked = b43_txstatus_mpdu_acked(&status, skb);
	dev_kfree_skb_any(skb);
	return acked;
}

/* The block ack bitmap has 64 bits from its first sequence number, 4090. */
static void tx_block_ack_bit(void)
{
	assert(ba_acked(4090, 1) && !ba_acked(4091, 1));
	assert(ba_acked((4090 + 63) & 0xfff, 1ULL << 63));
	assert(!ba_acked((4090 + 64) & 0xfff, ~0ULL));
	assert(!ba_acked(4089, ~0ULL));
}

/* An MPDU count of 0 is one MPDU. */
static void tx_status_rate_mpdus(void)
{
	struct ieee80211_tx_info info = { .flags = IEEE80211_TX_CTL_AMPDU };
	struct b43_txstatus status = { .acked = 1, .frame_count = 4 };

	info.status.rates[1].idx = -1;
	b43_fill_txstatus_rates_ac(&info, &status);
	assert(info.status.rates[0].count == 4 && info.status.ampdu_len == 1);
	assert(info.status.ampdu_ack_len == 1);
	status.mpdus = 127;
	status.mpdu_index = 126;
	status.mpdus_lost = 27;
	b43_fill_txstatus_rates_ac(&info, &status);
	assert(info.status.rates[0].count == 1);
	assert(info.status.ampdu_len == 127 && info.status.ampdu_ack_len == 100);
}

static const struct chip_length_test tests[] = {
	TEST(rx_eapol_length),
	TEST(rx_header_size),
	TEST(present_rx_trailer_short),
	TEST(rx_frame_short),
	TEST(rx_frame_long),
	TEST(rx_key_index),
	TEST(rx_cipher_header_short),
	TEST(rx_ht_sig_short),
	TEST(rx_bssid_length),
	TEST(rx_beacon_length),
	TEST(amsdu49_join),
	TEST(amsdu49_first_short),
	TEST(amsdu49_later_short),
	TEST(amsdu49_no_limit),
	TEST(amsdu_psdu_length),
	TEST(amsdu_psdu_longer),
	TEST(amsdu_psdu_shorter),
	TEST(amsdu_padding_short),
	TEST(amsdu_plcp_short),
	TEST(amsdu_psdu_length_cck),
	TEST(rx_mcs_index),
	TEST(rx_rate_count_index),
	TEST(rx_gain_index),
	TEST(tx_block_ack_bit),
	TEST(tx_status_rate_mpdus),
};

int main(void)
{
	return chip_length_run(tests, ARRAY_SIZE(tests));
}
