// SPDX-License-Identifier: GPL-2.0
/*
 * The TX headers of b43-next/xmit.c for a set of devices, rates and frames.
 * Each case hands out.c b43_generate_txhdr()'s return, the header, the
 * Duration it left in the frame and the rates it left in the TX info.
 */
#include "b43.h"
#include "xmit.h"
#include "phy_ac.h"
#include "phy_ht.h"
#include "dma.h"

void txhdr_emit(const char *name, int ret, const u8 *hdr, unsigned int len,
		const u8 *tail, unsigned int tail_len);
void txhdr_value(const char *name, unsigned int value);
void txhdr_text(const char *name, const char *text);

struct dev_spec {
	const char *name;
	u8 phy_type;
	bool nphy_ht;
	const struct b43_fw_hdr *hdr;
	enum nl80211_band band;
	u16 freq;		/* the primary channel's */
	u16 center;
	enum nl80211_chan_width width;
	u8 txchain, rxchain;
	bool ht, vht;
	u8 core_rev;		/* 0: not checked by xmit.c */
	u8 ampdu49;		/* bcm43602_tx_ampdu_mpdu_count (#16) */
};

static const struct dev_spec devs[] = {
	{ "g-410", B43_PHYTYPE_G, false, &b43_hdr_410, NL80211_BAND_2GHZ,
	  2437, 2437, NL80211_CHAN_WIDTH_20_NOHT, 1, 1 },
	{ "lp-351", B43_PHYTYPE_LP, false, &b43_hdr_351, NL80211_BAND_2GHZ,
	  2412, 2412, NL80211_CHAN_WIDTH_20_NOHT, 1, 1 },
	{ "n-598-5g", B43_PHYTYPE_N, false, &b43_hdr_598, NL80211_BAND_5GHZ,
	  5180, 5180, NL80211_CHAN_WIDTH_20_NOHT, 3, 3 },
	{ "nht-20", B43_PHYTYPE_N, true, &b43_hdr_598, NL80211_BAND_2GHZ,
	  2437, 2437, NL80211_CHAN_WIDTH_20, 3, 3, true },
	{ "nht-40u", B43_PHYTYPE_N, true, &b43_hdr_598, NL80211_BAND_2GHZ,
	  2437, 2447, NL80211_CHAN_WIDTH_40, 3, 3, true },
	{ "nht-40l", B43_PHYTYPE_N, true, &b43_hdr_598, NL80211_BAND_2GHZ,
	  2457, 2447, NL80211_CHAN_WIDTH_40, 3, 3, true },
	{ "nht-1tx", B43_PHYTYPE_N, true, &b43_hdr_598, NL80211_BAND_2GHZ,
	  2437, 2437, NL80211_CHAN_WIDTH_20, 1, 3, true },
	{ "ht-20", B43_PHYTYPE_HT, false, &b43_hdr_598, NL80211_BAND_2GHZ,
	  2462, 2462, NL80211_CHAN_WIDTH_20, 7, 7, true },
	{ "ht-40", B43_PHYTYPE_HT, false, &b43_hdr_598, NL80211_BAND_2GHZ,
	  2437, 2447, NL80211_CHAN_WIDTH_40, 7, 7, true },
	{ "lcn-20", B43_PHYTYPE_LCN, false, &b43_hdr_598, NL80211_BAND_2GHZ,
	  2437, 2437, NL80211_CHAN_WIDTH_20, 1, 1, true },
	{ "ac-2g", B43_PHYTYPE_AC, false, &b43_ac_hdr_784, NL80211_BAND_2GHZ,
	  2437, 2437, NL80211_CHAN_WIDTH_20, 3, 3, true },
	{ "ac-5g80", B43_PHYTYPE_AC, false, &b43_ac_hdr_784, NL80211_BAND_5GHZ,
	  5180, 5210, NL80211_CHAN_WIDTH_80, 3, 3, true, true },
	/* BCM43602, core rev 49 with ucode 937 (#16) */
	{ "ac49", B43_PHYTYPE_AC, false, &b43_ac_hdr_937, NL80211_BAND_5GHZ,
	  5180, 5210, NL80211_CHAN_WIDTH_80, 7, 7, true, true, 49 },
	{ "ac49-ampdu16", B43_PHYTYPE_AC, false, &b43_ac_hdr_937,
	  NL80211_BAND_5GHZ, 5180, 5210, NL80211_CHAN_WIDTH_80, 7, 7, true,
	  true, 49, 16 },
};

#define RATE(_hw, _f) { .bitrate = B43_RATE_TO_BASE100KBPS(_hw), \
			.hw_value = (_hw), .flags = (_f) }
static struct ieee80211_rate rates_g[] = {
	RATE(B43_CCK_RATE_1MB, 0),
	RATE(B43_CCK_RATE_2MB, IEEE80211_RATE_SHORT_PREAMBLE),
	RATE(B43_CCK_RATE_5MB, IEEE80211_RATE_SHORT_PREAMBLE),
	RATE(B43_CCK_RATE_11MB, IEEE80211_RATE_SHORT_PREAMBLE),
	RATE(B43_OFDM_RATE_6MB, 0), RATE(B43_OFDM_RATE_9MB, 0),
	RATE(B43_OFDM_RATE_12MB, 0), RATE(B43_OFDM_RATE_18MB, 0),
	RATE(B43_OFDM_RATE_24MB, 0), RATE(B43_OFDM_RATE_36MB, 0),
	RATE(B43_OFDM_RATE_48MB, 0), RATE(B43_OFDM_RATE_54MB, 0),
};

static struct wiphy wiphy;
static struct ieee80211_hw hw;
static struct b43_wl wl;
static struct b43_wldev dev;
static struct b43_bus_dev busdev;
static struct ssbn_sprom sprom;
static struct b43_phy_ac ac;
static struct b43_phy_ht ht_phy;
static struct ieee80211_channel chan;
static struct cfg80211_chan_def chandef;
static struct ieee80211_supported_band band;
static struct ieee80211_vif vif;
static struct {
	struct ieee80211_sta sta;
	struct b43_sta priv;
} sta;
static struct {
	struct ieee80211_key_conf conf;
	u8 key[32];
} key;
static struct sk_buff skb;
static u8 frame[256];
static u8 txhdr[256];

/* For kstubs.c */
struct ieee80211_sta *txhdr_sta = &sta.sta;

static const struct dev_spec *cur;

static void setup(const struct dev_spec *d)
{
	struct ieee80211_sta_ht_cap *ht = &band.ht_cap;
	unsigned int i, rx_streams = hweight8(d->rxchain);
	unsigned int tx_streams = hweight8(d->txchain);

	cur = d;
	memset(&dev, 0, sizeof(dev));
	memset(&wl, 0, sizeof(wl));
	memset(&band, 0, sizeof(band));
	memset(&ac, 0, sizeof(ac));
	memset(&ht_phy, 0, sizeof(ht_phy));
	memset(&wiphy, 0, sizeof(wiphy));
	memset(&hw, 0, sizeof(hw));

	hw.wiphy = &wiphy;
	hw.priv = &wl;
	hw.conf.long_frame_max_tx_count = 4;
	hw.conf.short_frame_max_tx_count = 7;
	wl.hw = &hw;
	wl.current_dev = &dev;
	for (i = 0; i < B43_QOS_QUEUE_NUM; i++)
		wl.qos_params[i].p.txop = i == 1 ? 94 : 0;

	busdev.bus_sprom = &sprom;
	busdev.core_rev = d->core_rev;
	sprom.txchain = d->txchain;
	dev.dev = &busdev;
	dev.wl = &wl;
	dev.txchain = d->txchain;
	dev.rxchain = d->rxchain;
	dev.fw.layout.hdr = d->hdr;
	dev.bcm43602_tx_ampdu_mpdu_count = d->ampdu49;
	dev.bcm43602_tx_2ss_mcs_max = 9;	/* the default: no limit */
	dev.bcm43602_tx_high_fallback_mcs = -1;	/* the default: none */
	dev.fw.layout.new_kidx_api = d->hdr == &b43_ac_hdr_784;
	dev.fw.layout.sec_algo_d11 = d->hdr == &b43_ac_hdr_784;

	chan.band = d->band;
	chan.center_freq = d->freq;
	chandef.chan = &chan;
	chandef.width = d->width;
	chandef.center_freq1 = d->center;
	dev.phy.type = d->phy_type;
	dev.phy.nphy_ht = d->nphy_ht;
	dev.phy.gmode = d->band == NL80211_BAND_2GHZ;
	dev.phy.chandef = &chandef;
	dev.phy.channel = ieee80211_frequency_to_channel(d->freq);

	band.band = d->band;
	if (d->band == NL80211_BAND_2GHZ) {
		band.bitrates = rates_g;
		band.n_bitrates = ARRAY_SIZE(rates_g);
	} else {
		band.bitrates = rates_g + 4;
		band.n_bitrates = ARRAY_SIZE(rates_g) - 4;
	}
	if (d->ht) {
		ht->ht_supported = true;
		ht->cap = IEEE80211_HT_CAP_SGI_20;
		if (d->width >= NL80211_CHAN_WIDTH_40)
			ht->cap |= IEEE80211_HT_CAP_SUP_WIDTH_20_40 |
				   IEEE80211_HT_CAP_SGI_40;
		for (i = 0; i < rx_streams; i++)
			ht->mcs.rx_mask[i] = 0xff;
		ht->mcs.tx_params = IEEE80211_HT_MCS_TX_DEFINED;
		if (tx_streams != rx_streams)
			ht->mcs.tx_params |= IEEE80211_HT_MCS_TX_RX_DIFF |
				(tx_streams - 1) <<
				IEEE80211_HT_MCS_TX_MAX_STREAMS_SHIFT;
	}
	if (d->vht) {
		u16 map = 0xffff;

		for (i = 0; i < tx_streams; i++)
			map &= ~(3 << (2 * i)) |
			       IEEE80211_VHT_MCS_SUPPORT_0_9 << (2 * i);
		band.vht_cap.vht_supported = true;
		band.vht_cap.vht_mcs.tx_mcs_map = cpu_to_le16(map);
	}
	wiphy.bands[d->band] = &band;

	if (d->phy_type == B43_PHYTYPE_AC) {
		dev.phy.ac = &ac;
		ac.coremask = d->txchain;
		ac.chanspec = 0x1000 | dev.phy.channel |
			      (d->width == NL80211_CHAN_WIDTH_80 ? 0x2c00 : 0);
		for (i = 0; i < B43_PHY_AC_TXCORE_NUM; i++)
			ac.txcore[i] = i & 1 ? 0 : 1 + i % 3;
		for (i = 0; i < 8; i++)
			ac.rate_po_ofdm[i] = 3 * i + 1;
		ac.rate_po_cck = 5;
		for (i = 0; i < B43_PPR_BW_NUM * B43_PPR_MCS_RATES; i++)
			ac.rate_po_vht[i / B43_PPR_MCS_RATES]
				      [i % B43_PPR_MCS_RATES] = 0x40 + i;
	}
	/* Every row of the 6-bit field its own offsets: a wrong row shows */
	if (d->phy_type == B43_PHYTYPE_HT) {
		unsigned int bw, m;

		dev.phy.ht = &ht_phy;
		for (i = 0; i < B43_PPR_CCK_RATES; i++)
			ht_phy.rate_po_cck[i] = 1 + i;
		for (bw = 0; bw < 2; bw++) {
			for (m = 0; m < B43_PPR_OFDM_MODES; m++)
				for (i = 0; i < B43_PPR_OFDM_RATES; i++)
					ht_phy.rate_po_ofdm[bw][m][i] =
						63 - (16 * bw + 8 * m + i);
			for (m = 0; m < B43_PPR_MODE_NUM; m++)
				for (i = 0; i < 8; i++)
					ht_phy.rate_po_mcs[bw][m][i] =
						32 * bw + 8 * m + i;
		}
	}

	memset(&vif, 0, sizeof(vif));
	vif.bss_conf.basic_rates = d->band == NL80211_BAND_2GHZ ?
				   0x0f | BIT(4) | BIT(6) | BIT(8) :
				   BIT(0) | BIT(2) | BIT(4);
	memset(&sta, 0, sizeof(sta));
	sta.sta.deflink.ht_cap = *ht;
	sta.sta.deflink.ht_cap.ampdu_density = 5;
	sta.sta.deflink.ht_cap.ampdu_factor = 3;
	sta.sta.deflink.vht_cap.vht_supported = d->vht;
}

/* A rate is there with an index or flags; P marks legacy rate 0. */
struct tx_rate_spec {
	s8 idx;
	u16 flags;
};

#define P	0x8000

struct tx_case {
	const char *name;
	struct tx_rate_spec r[4];
	u32 info_flags;
	u32 ctl_flags;
	bool morefrags;
	u16 fc;			/* 0: QoS data */
	bool cts_prot, short_preamble;
	u16 ht_op;
	u32 key_cipher;
	const struct b43_txhdr_ampdu *ampdu;
	u8 ampdu_win;
	u8 txbf_slot;
	bool throttled;
};

static void run(const struct tx_case *c)
{
	struct ieee80211_tx_info *info = IEEE80211_SKB_CB(&skb);
	struct ieee80211_hdr *hdr = (struct ieee80211_hdr *)frame;
	u16 fc = c->fc ? c->fc : IEEE80211_FTYPE_DATA |
				 IEEE80211_STYPE_QOS_DATA;
	unsigned int hdrlen, i, len;
	u8 tail[2 + 4 * IEEE80211_TX_MAX_RATES];
	char name[96];
	int ret;

	memset(frame, 0, sizeof(frame));
	hdr->frame_control = cpu_to_le16(fc |
		(c->morefrags ? IEEE80211_FCTL_MOREFRAGS : 0));
	hdr->duration_id = cpu_to_le16(c->fc ? 0 : 44);
	memcpy(hdr->addr1, "\x02\x11\x22\x33\x44\x01", ETH_ALEN);
	memcpy(hdr->addr2, "\x02\xaa\xbb\xcc\xdd\x00", ETH_ALEN);
	memcpy(hdr->addr3, "\x02\xaa\xbb\xcc\xdd\x00", ETH_ALEN);
	hdr->seq_ctrl = cpu_to_le16(0x1230);
	hdrlen = ieee80211_hdrlen(hdr->frame_control);
	if (ieee80211_is_data_qos(hdr->frame_control))
		*ieee80211_get_qos_ctl(hdr) = 5;
	len = hdrlen + 200;
	for (i = hdrlen; i < len; i++)
		frame[i] = i;

	memset(info, 0, sizeof(*info));
	info->band = cur->band;
	info->flags = c->info_flags | IEEE80211_TX_CTL_FIRST_FRAGMENT;
	info->control.vif = &vif;
	info->control.flags = c->ctl_flags;
	for (i = 0; i < IEEE80211_TX_MAX_RATES; i++) {
		const struct tx_rate_spec *s = &c->r[i];
		struct ieee80211_tx_rate *r = &info->control.rates[i];

		if (s->idx < 0 || (!s->idx && !s->flags)) {
			r->idx = -1;
			continue;
		}
		r->idx = s->idx;
		r->flags = s->flags & ~P;
		r->count = 2;
	}

	vif.bss_conf.use_cts_prot = c->cts_prot;
	vif.bss_conf.use_short_preamble = c->short_preamble;
	vif.bss_conf.ht_operation_mode = c->ht_op;

	memset(&key, 0, sizeof(key));
	memset(dev.key, 0, sizeof(dev.key));
	if (c->key_cipher) {
		bool tkip = c->key_cipher == WLAN_CIPHER_SUITE_TKIP;

		key.conf.cipher = c->key_cipher;
		key.conf.hw_key_idx = 5;
		key.conf.iv_len = 8;
		key.conf.icv_len = tkip ? 4 : 8;
		dev.key[5].keyconf = &key.conf;
		dev.key[5].algorithm = tkip ? B43_SEC_ALGO_TKIP :
					      B43_SEC_ALGO_AES;
		info->control.hw_key = &key.conf;
		hdr->frame_control |= cpu_to_le16(IEEE80211_FCTL_PROTECTED);
		memcpy(frame + hdrlen, "\x01\x02\x00\x20\x05\x06\x07\x08", 8);
	}

	sta.priv.ampdu_win[5] = c->ampdu_win;
	sta.priv.txbf_slot = c->txbf_slot;
	dev.txbf_base = c->txbf_slot ? 0x100 : 0;
	ac.thermal_throttled = c->throttled;

	skb.data = frame;
	skb.len = len;
	skb.queue_mapping = 1;

	memset(txhdr, 0xa5, sizeof(txhdr));
	ret = b43_generate_txhdr(&dev, txhdr, &skb, info, 0x4321, c->ampdu);

	memcpy(tail, &hdr->duration_id, 2);
	for (i = 0; i < IEEE80211_TX_MAX_RATES; i++) {
		struct ieee80211_tx_rate *r = &info->control.rates[i];

		tail[2 + 4 * i] = r->idx;
		tail[3 + 4 * i] = r->count;
		tail[4 + 4 * i] = r->flags;
		tail[5 + 4 * i] = r->flags >> 8;
	}
	snprintf(name, sizeof(name), "%s %s", cur->name, c->name);
	txhdr_emit(name, ret, txhdr, cur->hdr->tx_len, tail, sizeof(tail));
}

#define SP	IEEE80211_TX_RC_USE_SHORT_PREAMBLE
#define MCS	IEEE80211_TX_RC_MCS
#define VHT	IEEE80211_TX_RC_VHT_MCS
#define SGI	IEEE80211_TX_RC_SHORT_GI
#define W40	IEEE80211_TX_RC_40_MHZ_WIDTH
#define W80	IEEE80211_TX_RC_80_MHZ_WIDTH
#define RTS	IEEE80211_TX_RC_USE_RTS_CTS
#define CTS	IEEE80211_TX_RC_USE_CTS_PROTECT

static void legacy(void)
{
	unsigned int i;
	char name[32];

	for (i = 0; i < band.n_bitrates; i++) {
		bool sp = band.bitrates[i].flags & IEEE80211_RATE_SHORT_PREAMBLE;
		struct tx_case c = {
			.name = name,
			.r = { { i, P | (sp ? SP : 0) },
			       { i ? i - 1 : -1, P | (i > 1 && sp ? SP : 0) } },
			.short_preamble = sp,
		};

		snprintf(name, sizeof(name), "legacy %u", i);
		run(&c);
		c.r[0].flags |= RTS;
		snprintf(name, sizeof(name), "legacy %u rts", i);
		run(&c);
		c.r[0].flags ^= RTS | CTS;
		snprintf(name, sizeof(name), "legacy %u cts", i);
		run(&c);
		c.r[0].flags &= ~CTS;
		c.fc = IEEE80211_FTYPE_MGMT | IEEE80211_STYPE_PROBE_RESP;
		c.r[1].idx = -1;
		snprintf(name, sizeof(name), "legacy %u mgmt", i);
		run(&c);
	}
}

/* The MCS of up to a stream per TX core, as b43_tx_rates_ok() takes them */
static bool mcs_ok(unsigned int mcs)
{
	return mcs < 8 * hweight8(cur->txchain);
}

static void ht(void)
{
	static const u8 mcs[] = { 0, 1, 4, 7, 8, 11, 15, 16, 19, 23 };
	bool w40 = cur->width >= NL80211_CHAN_WIDTH_40;
	u16 flagsets[] = { 0, SGI, W40, SGI | W40 };
	unsigned int i, f;
	char name[48];

	for (i = 0; i < ARRAY_SIZE(mcs); i++) {
		for (f = 0; f < ARRAY_SIZE(flagsets); f++) {
			u16 fl = MCS | flagsets[f];
			struct tx_case c = {
				.name = name,
				.r = { { mcs[i], fl },
				       { mcs[i] ? mcs[i] - 1 : -1, fl } },
			};

			if (((fl & W40) && !w40) || !mcs_ok(mcs[i]))
				continue;
			snprintf(name, sizeof(name), "mcs %u/%#x", mcs[i], fl);
			run(&c);
			if (mcs[i] < 8) {
				c.info_flags = IEEE80211_TX_CTL_STBC |
					       IEEE80211_TX_CTL_LDPC;
				snprintf(name, sizeof(name),
					 "mcs %u/%#x stbc ldpc", mcs[i], fl);
				run(&c);
			}
		}
	}
}

static void ht_frames(void)
{
	static const struct b43_txhdr_ampdu first = {
		.first = true, .len = 3000, .ndelim = 2, .preload = 0x300,
	}, inter = { .len = 3000, .ndelim = 1 }, last = {
		.last = true, .len = 3000,
	};
	const u8 m = 7, l = cur->band == NL80211_BAND_2GHZ ? 4 : 0;
	const u8 hi = 8 * hweight8(cur->txchain) - 1, mid = hi > 7 ? 12 : 5;
	const u16 w = cur->width >= NL80211_CHAN_WIDTH_40 ? W40 : 0;
	const struct tx_case cases[] = {
		{ "ht legacy-fb", { { m, MCS | SGI }, { l, P } } },
		{ "ht no-fb", { { hi, MCS }, { -1 } } },
		{ "ht rts", { { m, MCS | RTS }, { 3, MCS } } },
		{ "ht cts", { { m, MCS | CTS }, { 3, MCS } } },
		{ "ht rts-on-fb", { { m, MCS }, { 3, MCS | RTS } } },
		{ "ht erp", { { m, MCS }, { 3, MCS } }, .cts_prot = true },
		{ "ht nonmember", { { m, MCS }, { 3, MCS } },
		  .ht_op = IEEE80211_HT_OP_MODE_PROTECTION_NONMEMBER },
		{ "ht 20prot", { { m, MCS | w }, { 3, MCS | w } },
		  .ht_op = IEEE80211_HT_OP_MODE_PROTECTION_20MHZ },
		{ "ht noack", { { m, MCS }, { 3, MCS } },
		  .info_flags = IEEE80211_TX_CTL_NO_ACK },
		{ "ht morefrags", { { m, MCS }, { 3, MCS } }, .morefrags = true },
		{ "ht ccmp", { { m, MCS }, { 3, MCS } },
		  .key_cipher = WLAN_CIPHER_SUITE_CCMP },
		{ "ht tkip", { { m, MCS }, { 3, MCS } },
		  .key_cipher = WLAN_CIPHER_SUITE_TKIP },
		{ "ht ampdu-first", { { m, MCS | SGI }, { 3, MCS } },
		  .ampdu = &first, .ampdu_win = 64 },
		{ "ht ampdu-inter", { { m, MCS }, { 3, MCS } }, .ampdu = &inter,
		  .ampdu_win = 64 },
		{ "ht ampdu-last", { { m, MCS }, { 3, MCS } }, .ampdu = &last,
		  .ampdu_win = 64 },
		{ "ht ampdu-legacy", { { l, P }, { -1 } }, .ampdu = &first },
		{ "ht ampdu-flag", { { m, MCS }, { 3, MCS } },
		  .info_flags = IEEE80211_TX_CTL_AMPDU, .ampdu_win = 32 },
		{ "ht ampdu-flag-nowin", { { m, MCS }, { 3, MCS } },
		  .info_flags = IEEE80211_TX_CTL_AMPDU },
		{ "ht 4rates", { { hi, MCS }, { mid, MCS }, { 3, MCS },
				 { l, P } } },
		{ "ht fastxmit", { { l + 2, P }, { l, P } },
		  .ctl_flags = IEEE80211_TX_CTRL_FAST_XMIT },
		{ "ht txbf", { { m, MCS }, { 3, MCS } }, .txbf_slot = 2 },
		{ "ht throttled", { { hi, MCS }, { mid, MCS }, { 3, MCS } },
		  .throttled = true },
	};
	unsigned int i;

	for (i = 0; i < ARRAY_SIZE(cases); i++)
		run(&cases[i]);
}

static void vht(void)
{
	static const u16 widths[] = { 0, W40, W80 };
	unsigned int mcs, nss, w, sgi;
	char name[48];

	for (nss = 1; nss <= 2; nss++)
		for (w = 0; w < ARRAY_SIZE(widths); w++)
			for (mcs = 0; mcs <= 9; mcs++)
				for (sgi = 0; sgi < 2; sgi++) {
					u16 fl = VHT | widths[w] |
						 (sgi ? SGI : 0);
					struct tx_case c = {
						.name = name,
						.r = { { (nss - 1) << 4 | mcs, fl },
						       { (nss - 1) << 4 |
							 (mcs ? mcs - 1 : 0),
							 fl } },
						.info_flags = mcs & 1 ?
							IEEE80211_TX_CTL_LDPC : 0,
					};

					snprintf(name, sizeof(name),
						 "vht %ux%u/%#x", nss, mcs, fl);
					run(&c);
				}
}

/* Keep the three-chain board out of the unrelated rate sweeps. */
static void vht_rate_limits(void)
{
	struct dev_spec d = {
		"ac-3tx", B43_PHYTYPE_AC, false, &b43_ac_hdr_784,
		NL80211_BAND_5GHZ, 5180, 5210, NL80211_CHAN_WIDTH_80,
		7, 7, true, true,
	};

	setup(&d);
	run(&(struct tx_case){ .name = "80MHz 3ss MCS6 fallback",
		.r = { { 0x27, VHT | W80 }, { 0x26, VHT | W80 } } });
	run(&(struct tx_case){ .name = "80MHz 3ss MCS5 fallback control",
		.r = { { 0x27, VHT | W80 }, { 0x25, VHT | W80 } } });
	run(&(struct tx_case){ .name = "80MHz MCS6 one stream after throttle",
		.r = { { 0x26, VHT | W80 } }, .throttled = true });

	d.width = NL80211_CHAN_WIDTH_40;
	d.center = d.freq + 10;
	setup(&d);
	run(&(struct tx_case){ .name = "80MHz narrowed to 40MHz",
		.r = { { 0x26, VHT | W80 }, { 0x09, VHT | W80 } } });

	d.width = NL80211_CHAN_WIDTH_20;
	d.center = d.freq;
	setup(&d);
	run(&(struct tx_case){ .name = "20MHz 3ss MCS9",
		.r = { { 0x29, VHT } } });
	run(&(struct tx_case){ .name = "20MHz 3ss MCS9 throttled",
		.r = { { 0x29, VHT }, { 0x19, VHT } }, .throttled = true });
	run(&(struct tx_case){ .name = "80MHz narrowed to 20MHz",
		.r = { { 0x19, VHT | W80 }, { 0x09, VHT | W40 } } });
	run(&(struct tx_case){ .name = "20MHz MCS8 control",
		.r = { { 0x18, VHT }, { 0x08, VHT } } });
}

static void ampdu_limits(void)
{
	struct ieee80211_tx_info *info = IEEE80211_SKB_CB(&skb);
	static const u8 mcs[] = { 0, 3, 7, 8, 15, 16, 23 };
	static const unsigned int lens[] = { 1500, 8000, 30000, 65535 };
	bool w40 = cur->width >= NL80211_CHAN_WIDTH_40;
	unsigned int i, f, j;
	char name[64];

	for (i = 0; i < ARRAY_SIZE(mcs); i++)
		for (f = 0; f < 4; f++) {
			u16 fl = MCS | (f & 1 ? SGI : 0) | (f & 2 ? W40 : 0);

			if (((fl & W40) && !w40) || !mcs_ok(mcs[i]))
				continue;
			memset(info, 0, sizeof(*info));
			info->control.rates[0].idx = mcs[i];
			info->control.rates[0].flags = fl;
			info->control.rates[1].idx = -1;
			for (j = 0; j < ARRAY_SIZE(lens); j++) {
				snprintf(name, sizeof(name),
					 "%s fits mcs %u/%#x len %u", cur->name,
					 mcs[i], fl, lens[j]);
				txhdr_value(name,
					    b43_ampdu_tx_fits(&dev, info, lens[j]));
			}
			info->flags = IEEE80211_TX_CTL_STBC;
			snprintf(name, sizeof(name), "%s fits mcs %u/%#x stbc",
				 cur->name, mcs[i], fl);
			txhdr_value(name, b43_ampdu_tx_fits(&dev, info, 30000));
			for (j = 0; j < 8; j++) {
				snprintf(name, sizeof(name),
					 "%s spacing mcs %u/%#x density %u",
					 cur->name, mcs[i], fl, j);
				txhdr_value(name,
					    b43_ampdu_tx_spacing(&dev, info, j));
			}
		}
}

/* Which pairs of a primary and a fallback rate b43_tx_rates_ok() takes. */
static void rates_ok(void)
{
	static const struct tx_rate_spec set[] = {
		{ 0, P }, { 11, P }, { 12, P },
		{ 7, MCS }, { 15, MCS }, { 16, MCS | SGI }, { 23, MCS },
		{ 24, MCS }, { 32, MCS | W40 },
		{ 1 << 4 | 9, VHT }, { 2 << 4 | 9, VHT | W80 },
		{ 3 << 4 | 7, VHT }, { 1 << 4 | 11, VHT },
		{ 1 << 4 | 9, VHT | IEEE80211_TX_RC_160_MHZ_WIDTH },
	};
	struct ieee80211_tx_info *info = IEEE80211_SKB_CB(&skb);
	char line[ARRAY_SIZE(set) + 2], name[48];
	unsigned int i, j;

	for (i = 0; i < ARRAY_SIZE(set); i++) {
		for (j = 0; j <= ARRAY_SIZE(set); j++) {
			struct ieee80211_tx_rate *r = info->control.rates;

			memset(info, 0, sizeof(*info));
			info->band = cur->band;
			r[0].idx = set[i].idx;
			r[0].flags = set[i].flags & ~P;
			r[0].count = 2;
			r[1].idx = j < ARRAY_SIZE(set) ? set[j].idx : -1;
			r[1].flags = j < ARRAY_SIZE(set) ? set[j].flags & ~P : 0;
			r[1].count = 2;
			r[2].idx = -1;
			line[j] = '0' + b43_tx_rates_ok(&dev, info);
		}
		line[j] = 0;
		snprintf(name, sizeof(name), "%s rates_ok %d/%#x", cur->name,
			 set[i].idx, set[i].flags & ~P);
		txhdr_text(name, line);
	}
}

/*
 * #16: TX A-MPDU on core rev 49 with bcm43602_tx_ampdu_mpdu_count. Each
 * failed check prints a FAIL line, and the last line counts them, so that
 * expected.txt holds "ampdu49 failed: 0".
 */
static unsigned int ampdu49_failed;

static void ampdu49_expect(const char *what, bool ok)
{
	if (ok)
		return;
	ampdu49_failed++;
	txhdr_text("ampdu49 FAIL", what);
}

static const struct dev_spec *dev_find(const char *name)
{
	unsigned int i;

	for (i = 0; i < ARRAY_SIZE(devs); i++)
		if (!strcmp(devs[i].name, name))
			return &devs[i];
	return NULL;
}

/* An MPDU of a block ack session at VHT MCS 7, window @win, cap @cap. */
static const struct b43_txhdr_ac *ampdu49_frame(const struct dev_spec *d,
						 u8 cap, u8 win)
{
	static struct dev_spec s;
	char name[48];
	struct tx_case c = {
		.name = name,
		.r = { { 7, VHT | W80 }, { 6, VHT | W80 } },
		.info_flags = IEEE80211_TX_CTL_AMPDU,
		.ampdu_win = win,
	};

	s = *d;
	s.ampdu49 = cap;
	setup(&s);
	snprintf(name, sizeof(name), "ampdu49 cap %u win %u", cap, win);
	run(&c);
	return (const void *)txhdr;
}

static bool bytes_zero(const u8 *p, unsigned int len)
{
	while (len--)
		if (*p++)
			return false;
	return true;
}

/* Whether @a and @b differ only in MAC TX control and bytes 106-111. */
static bool only_ampdu_bytes_differ(const u8 *a, const u8 *b)
{
	unsigned int i;

	for (i = 0; i < sizeof(struct b43_txhdr_ac); i++) {
		if ((i >= 6 && i < 10) || (i >= 106 && i < 112))
			continue;
		if (a[i] != b[i])
			return false;
	}
	return true;
}

static void ampdu49_header_checks(void)
{
	const struct dev_spec *d49 = dev_find("ac49");
	const struct dev_spec *d42 = dev_find("ac-5g80");
	struct ieee80211_tx_info *info = IEEE80211_SKB_CB(&skb);
	const struct b43_txhdr_ac *h;
	u8 off[sizeof(struct b43_txhdr_ac)];
	u16 lo, hi;

	BUILD_BUG_ON(offsetof(struct b43_txhdr_ac, mpdu_max) != 106);
	BUILD_BUG_ON(offsetof(struct b43_txhdr_ac, max_agg_len) != 111);

	/* Off: no AMPDU, the microcode numbers the frame, as before #16 */
	h = ampdu49_frame(d49, 0, 64);
	lo = le16_to_cpu(h->mac_ctl_lo);
	hi = le16_to_cpu(h->mac_ctl_hi);
	ampdu49_expect("off: AMPDU clear", !(lo & B43_TXH_AC_MAC_AMPDU));
	ampdu49_expect("off: ASEQ set", lo & B43_TXH_AC_MAC_ASEQ);
	ampdu49_expect("off: SVHT set", hi & B43_TXH_AC_MAC_SVHT);
	ampdu49_expect("off: bytes 106-111 zero", bytes_zero(txhdr + 106, 6));
	ampdu49_expect("off: TX_CTL_AMPDU cleared",
		       !(info->flags & IEEE80211_TX_CTL_AMPDU));
	memcpy(off, txhdr, sizeof(off));

	/* On, 16 MPDUs at most, window 64 */
	h = ampdu49_frame(d49, 16, 64);
	lo = le16_to_cpu(h->mac_ctl_lo);
	hi = le16_to_cpu(h->mac_ctl_hi);
	ampdu49_expect("on: AMPDU set", lo & B43_TXH_AC_MAC_AMPDU);
	ampdu49_expect("on: ASEQ clear", !(lo & B43_TXH_AC_MAC_ASEQ));
	ampdu49_expect("on: IACK set", lo & B43_TXH_AC_MAC_IACK);
	ampdu49_expect("on: SVHT clear", !(hi & B43_TXH_AC_MAC_SVHT));
	ampdu49_expect("on: mpdu_max 16", txhdr[106] == 16 && txhdr[107] == 16);
	ampdu49_expect("on: ampdu_dur 0x1526",
		       txhdr[108] == 0x26 && txhdr[109] == 0x15);
	ampdu49_expect("on: ba_win 63", txhdr[110] == 63);
	ampdu49_expect("on: max_agg_len",
		       txhdr[111] >= IEEE80211_HT_MAX_AMPDU_FACTOR);
	ampdu49_expect("on: TX_CTL_AMPDU kept",
		       info->flags & IEEE80211_TX_CTL_AMPDU);
	ampdu49_expect("on: other bytes as off",
		       only_ampdu_bytes_differ(off, txhdr));
	ampdu49_expect("on: MAC TX control low as off but AMPDU, ASEQ",
		       (lo | B43_TXH_AC_MAC_ASEQ) ==
		       ((le16_to_cpu(((struct b43_txhdr_ac *)off)->mac_ctl_lo) |
			 B43_TXH_AC_MAC_AMPDU)));

	/* The window is below the cap: the window */
	ampdu49_frame(d49, 16, 8);
	ampdu49_expect("win 8: mpdu_max 8",
		       txhdr[106] == 8 && txhdr[107] == 8 && txhdr[110] == 7);
	/* The cap at its ends */
	ampdu49_frame(d49, 32, 64);
	ampdu49_expect("cap 32: mpdu_max 32", txhdr[106] == 32);
	ampdu49_frame(d49, 1, 64);
	ampdu49_expect("cap 1: mpdu_max 1",
		       txhdr[106] == 1 && (txhdr[6] & B43_TXH_AC_MAC_AMPDU));

	/* No session (window 0): the header of the off case */
	ampdu49_frame(d49, 16, 0);
	ampdu49_expect("no session: header as off",
		       !memcmp(off, txhdr, sizeof(off)));
	ampdu49_expect("no session: TX_CTL_AMPDU cleared",
		       !(info->flags & IEEE80211_TX_CTL_AMPDU));

	/* Another core ignores the value */
	ampdu49_frame(d42, 0, 64);
	memcpy(off, txhdr, sizeof(off));
	ampdu49_frame(d42, 16, 64);
	ampdu49_expect("core rev 42: value ignored",
		       !memcmp(off, txhdr, sizeof(off)));
}

/*
 * The frame ID counters of a ring run 1-63 and wrap to 1 (dma.c,
 * dma_txid49_take()): MPDU k of an A-MPDU whose first MPDU has counter c0
 * has counter b43_txid49_counter_add(c0, k).
 */
static void ampdu49_counter_checks(void)
{
	unsigned int c0, k, next;
	bool ok = true;

	for (c0 = 1; c0 < B43_TXID49_COUNTERS; c0++) {
		next = c0 - 1;
		for (k = 0; k < 128; k++) {
			if (b43_txid49_counter_add(c0, k) != next + 1)
				ok = false;
			next = (next + 1) % (B43_TXID49_COUNTERS - 1);
		}
	}
	ampdu49_expect("counter_add follows dma_txid49_take()", ok);
	ampdu49_expect("counter_add 62+2 = 1", b43_txid49_counter_add(62, 2) == 1);
	ampdu49_expect("counter_add 63+1 = 1", b43_txid49_counter_add(63, 1) == 1);
	ampdu49_expect("counter_add 1+31 = 32",
		       b43_txid49_counter_add(1, 31) == 32);
	ampdu49_expect("counter_add 1+62 = 63",
		       b43_txid49_counter_add(1, 62) == 63);
	ampdu49_expect("counter_add 5+63 = 5", b43_txid49_counter_add(5, 63) == 5);

	/* A status that names a frame past the first used slot (#16, C8) */
	ampdu49_expect("ahead: same slot", !b43_dma_slot_ahead(10, 10, 256, 4));
	ampdu49_expect("ahead: next frame",
		       b43_dma_slot_ahead(10, 12, 256, 4) == 2);
	ampdu49_expect("ahead: past the used slots",
		       !b43_dma_slot_ahead(10, 14, 256, 4));
	ampdu49_expect("ahead: across the ring end",
		       b43_dma_slot_ahead(254, 2, 256, 40) == 4);
	ampdu49_expect("ahead: behind", !b43_dma_slot_ahead(254, 253, 256, 40));
	ampdu49_expect("ahead: 31 frames",
		       b43_dma_slot_ahead(0, 62, 256, 64) == 62);
}

/*
 * #16: the ACK of an AMPDU-marked frame from its TX status. With
 * bcm43602_tx_ampdu_single_ack, a status of one MPDU or none takes the ACK
 * bit of its first word. Without it, and for a status of two MPDUs or more,
 * the block ack bitmap decides.
 */
static void ampdu49_single_ack_checks(void)
{
	static u8 buf[32];
	struct ieee80211_hdr *h = (struct ieee80211_hdr *)buf;
	struct sk_buff s = { .data = buf, .len = sizeof(buf) };
	struct b43_txstatus st;

	h->frame_control = cpu_to_le16(IEEE80211_FTYPE_DATA |
				       IEEE80211_STYPE_QOS_DATA);
	h->seq_ctrl = cpu_to_le16(IEEE80211_SN_TO_SEQ(100));

	/* One MPDU, ACK bit set, no bitmap (H1 of #16) */
	memset(&st, 0, sizeof(st));
	st.mpdus = 1;
	st.acked = 1;
	ampdu49_expect("single ack: rule on, acked",
		       b43_txstatus_ampdu_acked(&st, &s, true));
	ampdu49_expect("single ack: rule off, bitmap says not acked",
		       !b43_txstatus_ampdu_acked(&st, &s, false));
	ampdu49_expect("single ack: rule on, judged single",
		       b43_txstatus_ampdu_single(&st, true));
	ampdu49_expect("single ack: rule off, not judged single",
		       !b43_txstatus_ampdu_single(&st, false));
	st.mpdus = 0;
	ampdu49_expect("single ack: mpdus 0, rule on, acked",
		       b43_txstatus_ampdu_acked(&st, &s, true) &&
		       b43_txstatus_ampdu_single(&st, true));

	/* One MPDU, ACK bit clear: not acked, even with a bitmap bit */
	st.mpdus = 1;
	st.acked = 0;
	st.ba_ssn = 100;
	st.ba_bitmap = 1;
	ampdu49_expect("single nack: rule on, not acked",
		       !b43_txstatus_ampdu_acked(&st, &s, true));
	ampdu49_expect("single nack: rule off, not acked",
		       !b43_txstatus_ampdu_acked(&st, &s, false));

	/* Two MPDUs or more: the bitmap with and without the rule */
	st.mpdus = 8;
	st.acked = 1;
	st.ba_ssn = 98;
	st.ba_bitmap = BIT_ULL(2);
	ampdu49_expect("multi: bit set, rule on, acked",
		       b43_txstatus_ampdu_acked(&st, &s, true));
	ampdu49_expect("multi: bit set, rule off, acked",
		       b43_txstatus_ampdu_acked(&st, &s, false));
	ampdu49_expect("multi: rule on, not judged single",
		       !b43_txstatus_ampdu_single(&st, true));
	st.ba_bitmap = ~BIT_ULL(2);
	ampdu49_expect("multi: bit clear, rule on, not acked",
		       !b43_txstatus_ampdu_acked(&st, &s, true));
	ampdu49_expect("multi: bit clear, rule off, not acked",
		       !b43_txstatus_ampdu_acked(&st, &s, false));
	st.ba_bitmap = BIT_ULL(2);
	st.acked = 0;
	ampdu49_expect("multi: no block ack, rule on, not acked",
		       !b43_txstatus_ampdu_acked(&st, &s, true));
}

/* #22: the helpers behind the per-second RX counter line of core rev 49. */
static unsigned int rx49_failed;

static void rx49_expect(const char *what, bool ok)
{
	if (ok)
		return;
	rx49_failed++;
	txhdr_text("rx49 FAIL", what);
}

static void rx49_counter_checks(void)
{
	struct b43_rxdiag49 d;

	memset(&d, 0, sizeof(d));
	rx49_expect("no drop, total 0", b43_rxdiag49_drop_total(&d) == 0);
	d.drop[B43_RXD49_DMA_LEN0] = 2;
	d.drop[B43_RXD49_DECERR] = 3;
	d.drop[B43_RXD49_BAD_PHYTYPE] = 5;
	rx49_expect("drops summed over every reason",
		    b43_rxdiag49_drop_total(&d) == 10);

	b43_rxdiag49_rx_frame(&d, 1500);
	b43_rxdiag49_rx_frame(&d, 100);
	rx49_expect("two frames counted", d.to_mac80211 == 2);
	rx49_expect("their bytes summed", d.rx_bytes == 1600);

	b43_rxdiag49_ring_used(&d, 4);
	b43_rxdiag49_ring_used(&d, 9);
	b43_rxdiag49_ring_used(&d, 3);
	rx49_expect("ring use keeps the largest run",
		    d.rx_ring_used_max_count == 9);

	b43_rxdiag49_irq_rx_begin(&d);
	b43_rxdiag49_rx_frame(&d, 1550);
	b43_rxdiag49_rx_frame(&d, 1550);
	b43_rxdiag49_rx_frame(&d, 1550);
	b43_rxdiag49_irq_rx_end(&d);
	b43_rxdiag49_irq_rx_begin(&d);
	b43_rxdiag49_rx_frame(&d, 1550);
	b43_rxdiag49_irq_rx_end(&d);
	rx49_expect("frames per irq keeps the largest batch",
		    d.rx_frames_per_irq_max == 3);

	rx49_expect("rx ba accepted",
		    b43_rx_ba_refuse_reason(true, true, false) == NULL);
	rx49_expect("rx ba refused without device",
		    !strcmp(b43_rx_ba_refuse_reason(false, true, false),
			    "no_device"));
	rx49_expect("rx ba refused without fw ampdu",
		    !strcmp(b43_rx_ba_refuse_reason(true, false, false),
			    "fw_layout_no_ampdu"));
	rx49_expect("rx ba refused on pio",
		    !strcmp(b43_rx_ba_refuse_reason(true, true, true),
			    "pio_transfers"));
}

/*
 * #2: bcm43602_txhdr_pwr_ref=1 puts 16 (the reference driver's value) into
 * the TX power offset field of every HT/VHT rate block on core rev 49. Off,
 * and on another core, the header stays as computed.
 */
extern int txhdr_txpwr_field_param;
extern int txhdr_txhdr_pwr_ref_param;

static unsigned int pwr_field(const struct b43_txhdr_ac *h, unsigned int i)
{
	return FIELD_GET(B43_TXH_AC_PHY1_TXPWR_OFFSET,
			 le16_to_cpu(h->rate[i].phy_ctl[1]));
}

static void pwr_ref49_checks(void)
{
	const struct dev_spec *d49 = dev_find("ac49");
	const struct dev_spec *d42 = dev_find("ac-5g80");
	struct b43_txhdr_ac off, on;
	unsigned int i;
	bool same;

	txhdr_txpwr_field_param = 0;
	txhdr_txhdr_pwr_ref_param = 0;
	memcpy(&off, ampdu49_frame(d49, 0, 64), sizeof(off));
	ampdu49_expect("pwr_ref off: field not 16",
		       pwr_field(&off, 0) != 16);
	txhdr_txhdr_pwr_ref_param = 1;
	memcpy(&on, ampdu49_frame(d49, 0, 64), sizeof(on));
	ampdu49_expect("pwr_ref on: rate 0 field 16", pwr_field(&on, 0) == 16);
	for (i = 0; i < ARRAY_SIZE(on.rate); i++) {
		on.rate[i].phy_ctl[1] = off.rate[i].phy_ctl[1];
	}
	same = !memcmp(&on, &off, sizeof(on));
	ampdu49_expect("pwr_ref on: only word 1 differs", same);
	/* bcm43602_txpwr_field wins over the reference value */
	txhdr_txpwr_field_param = 5;
	ampdu49_expect("pwr_ref on, txpwr_field 5: field 5",
		       pwr_field(ampdu49_frame(d49, 0, 64), 0) == 5);
	txhdr_txpwr_field_param = 0;
	/* Another core ignores the value */
	memcpy(&on, ampdu49_frame(d42, 0, 64), sizeof(on));
	txhdr_txhdr_pwr_ref_param = 0;
	memcpy(&off, ampdu49_frame(d42, 0, 64), sizeof(off));
	ampdu49_expect("pwr_ref core rev 42: value ignored",
		       !memcmp(&on, &off, sizeof(on)));
}

/*
 * #35: the RX rate of the AC microcode's HT and VHT frames. On core rev 49
 * the MPDUs of an A-MPDU after the first carry all-zero SIG bytes, which
 * decode as VHT MCS 0, 1 stream, 20 MHz. They take the SIG of the last
 * frame that carried one, on the same channel and of the same frame type.
 */
static unsigned int rxsig_failed;

static void rxsig_expect(const char *what, bool ok)
{
	if (ok)
		return;
	rxsig_failed++;
	txhdr_text("rxsig FAIL", what);
}

static void rxsig_checks(void)
{
	/* VHT-SIG-A1/A2 of MCS 4, 1 stream, 20 MHz, long GI */
	static const u8 vht_mcs4[6] = { 0x00, 0x00, 0x00, 0x40, 0x00, 0x00 };
	/* VHT MCS 7, 2 streams, 80 MHz */
	static const u8 vht_mcs7[6] = { 0x02, 0x04, 0x00, 0x70, 0x00, 0x00 };
	/* HT-SIG of MCS 5 */
	static const u8 ht_mcs5[6] = { 0x05, 0x00, 0x00, 0x00, 0x00, 0x00 };
	static const u8 zero[6];
	const u16 vht = B43_RX_PHYST0_VHT, ht = B43_RX_PHYST0_HT;
	static struct b43_wldev rdev;
	const u8 *p;

	/* No first MPDU seen: no SIG */
	rxsig_expect("zero, nothing cached: NULL",
		     !b43_rx_ac_sig(&rdev, zero, vht, 36));

	/* First MPDU: its own SIG, and it is kept */
	p = b43_rx_ac_sig(&rdev, vht_mcs4, vht, 36);
	rxsig_expect("first: own SIG", p && !memcmp(p, vht_mcs4, 6));

	/* Non-first MPDU: the first MPDU's SIG, not the zeros */
	p = b43_rx_ac_sig(&rdev, zero, vht, 36);
	rxsig_expect("non-first: first's SIG", p && !memcmp(p, vht_mcs4, 6));
	p = b43_rx_ac_sig(&rdev, zero, vht, 36);
	rxsig_expect("non-first again: first's SIG",
		     p && !memcmp(p, vht_mcs4, 6));

	/* A new A-MPDU at another rate replaces it */
	b43_rx_ac_sig(&rdev, vht_mcs7, vht, 36);
	p = b43_rx_ac_sig(&rdev, zero, vht, 36);
	rxsig_expect("next A-MPDU: its SIG", p && !memcmp(p, vht_mcs7, 6));

	/* Another channel or another frame type: no SIG */
	rxsig_expect("other channel: NULL",
		     !b43_rx_ac_sig(&rdev, zero, vht, 40));
	b43_rx_ac_sig(&rdev, vht_mcs7, vht, 36);
	rxsig_expect("other frame type: NULL",
		     !b43_rx_ac_sig(&rdev, zero, ht, 36));

	/* HT the same way */
	b43_rx_ac_sig(&rdev, ht_mcs5, ht, 36);
	p = b43_rx_ac_sig(&rdev, zero, ht, 36);
	rxsig_expect("HT non-first: first's SIG", p && !memcmp(p, ht_mcs5, 6));

	/* Legacy frames pass through and leave the cache alone */
	p = b43_rx_ac_sig(&rdev, zero, B43_RX_PHYST0_OFDM, 36);
	rxsig_expect("OFDM: own bytes", p == zero);
	p = b43_rx_ac_sig(&rdev, zero, ht, 36);
	rxsig_expect("HT after OFDM: first's SIG", p && !memcmp(p, ht_mcs5, 6));

	txhdr_value("rxsig failed", rxsig_failed);
}

/*
 * The rate the AC cores' RX path reads from a received HT-SIG and VHT-SIG-A:
 * HT MCS 77-127 and VHT MCS 10-15 are reserved, and give -1 (the frame is
 * dropped) rather than an index mac80211 warns on.
 */
static void rx_rates(void)
{
	static const u8 ht_mcs[] = { 0, 15, 23, 31, 76, 77, 103, 127 };
	static const u8 vht_mcs[] = { 0, 9, 10, 15 };
	struct ieee80211_rx_status st;
	struct b43_plcp_hdr6 plcp;
	char name[48], text[32];
	unsigned int i;
	int idx;

	for (i = 0; i < ARRAY_SIZE(ht_mcs) + ARRAY_SIZE(vht_mcs); i++) {
		bool vht = i >= ARRAY_SIZE(ht_mcs);
		u8 mcs = vht ? vht_mcs[i - ARRAY_SIZE(ht_mcs)] : ht_mcs[i];

		memset(&plcp, 0, sizeof(plcp));
		memset(&st, 0, sizeof(st));
		if (vht)
			plcp.raw[3] = mcs << 4;
		else
			plcp.raw[0] = mcs;
		idx = b43_ac_hdr_784.rx_rate(&plcp, vht ? B43_RX_PHYST0_VHT :
					     B43_RX_PHYST0_HT, true, &st);
		snprintf(name, sizeof(name), "ac rx_rate %s mcs %u",
			 vht ? "vht" : "ht", mcs);
		snprintf(text, sizeof(text), "%d enc %u", idx, st.encoding);
		txhdr_text(name, text);
	}
}

/*
 * #273: what rate control gets from a TX status of the AC microcode, through
 * b43_fill_txstatus_report(). @rates is the number of rate blocks of the frame.
 */
static unsigned int report_failed;

static void report_expect(const char *what, bool ok)
{
	if (ok)
		return;
	report_failed++;
	txhdr_text("rate report FAIL", what);
}

static bool report_fill(struct ieee80211_tx_info *info,
			const struct b43_txstatus *st, unsigned int rates,
			u32 flags)
{
	unsigned int i;

	memset(info, 0, sizeof(*info));
	info->flags = flags;
	for (i = 0; i < IEEE80211_TX_MAX_RATES; i++) {
		info->status.rates[i].idx = i < rates ? 7 - (int)i : -1;
		info->status.rates[i].count = 2;
		info->status.rates[i].flags = VHT | W80;
	}
	return b43_fill_txstatus_report(&dev, info, st);
}

/* The header of a data frame at VHT rate @idx; @info gets the rates sent. */
static void fallback_frame(struct ieee80211_tx_info *info, s8 idx, u16 flags,
			   s8 fallback, struct b43_txhdr_ac *h)
{
	unsigned int i;

	setup(dev_find("ac49"));
	dev.bcm43602_tx_high_fallback_mcs = fallback;
	memset(info, 0, sizeof(*info));
	info->band = cur->band;
	info->flags = IEEE80211_TX_CTL_FIRST_FRAGMENT;
	info->control.vif = &vif;
	for (i = 0; i < IEEE80211_TX_MAX_RATES; i++)
		info->control.rates[i].idx = -1;
	info->control.rates[0].idx = idx;
	info->control.rates[0].flags = flags;
	info->control.rates[0].count = 2;
	report_expect("fallback: header made",
		      !b43_generate_txhdr(&dev, (u8 *)h, &skb, info, 0x4321, NULL));
}

/* #233: the second rate block of two-stream MCS 8 and 9 */
static void fallback_checks(void)
{
	struct ieee80211_tx_info *info = IEEE80211_SKB_CB(&skb);
	const struct ieee80211_tx_rate *r = info->control.rates;
	const __le16 last = cpu_to_le16(B43_TXH_AC_RTS_LAST_RATE);
	struct b43_txhdr_ac off, on, low;

	fallback_frame(info, 0x14, VHT | W80, -1, &low);
	fallback_frame(info, 0x18, VHT | W80 | SGI, -1, &off);
	report_expect("fallback off: one rate", r[1].idx < 0);
	report_expect("fallback off: first block is the last",
		      off.rate[0].rts_cts_ctl & last);

	fallback_frame(info, 0x18, VHT | W80 | SGI, 4, &on);
	report_expect("fallback 4: the second rate is MCS 4, two streams, long GI",
		      r[1].idx == 0x14 && !(r[1].flags & SGI) &&
		      r[1].flags & W80 && r[2].idx < 0);
	report_expect("fallback 4: first rate kept",
		      r[0].idx == 0x18 && r[0].flags & SGI);
	report_expect("fallback 4: first block is not the last",
		      !(on.rate[0].rts_cts_ctl & last));
	report_expect("fallback 4: second block is that of an MCS 4 frame",
		      !memcmp(&on.rate[1], &low.rate[0], sizeof(on.rate[1])));
	on.rate[0].rts_cts_ctl |= last;
	report_expect("fallback 4: first block as without a fallback",
		      !memcmp(&on.rate[0], &off.rate[0], sizeof(on.rate[0])));

	fallback_frame(info, 0x17, VHT | W80, 4, &on);
	report_expect("fallback 4: none for two-stream MCS 7", r[1].idx < 0);
	fallback_frame(info, 0x09, VHT | W80, 4, &on);
	report_expect("fallback 4: none for one-stream MCS 9", r[1].idx < 0);
}

/* #233: the rates of mac80211 in the rate blocks, MCS 8, 7, 6 and 4 */
static void chain_frame(struct ieee80211_tx_info *info, u8 chain, bool mcast,
			struct b43_txhdr_ac *h)
{
	static const s8 idx[] = { 0x18, 0x17, 0x16, 0x14 };
	struct ieee80211_hdr *hdr = (struct ieee80211_hdr *)frame;
	unsigned int i;

	setup(dev_find("ac49"));
	dev.bcm43602_tx_rate_chain = chain;
	memset(info, 0, sizeof(*info));
	info->band = cur->band;
	info->flags = IEEE80211_TX_CTL_FIRST_FRAGMENT;
	info->control.vif = &vif;
	for (i = 0; i < ARRAY_SIZE(idx); i++) {
		info->control.rates[i].idx = idx[i];
		info->control.rates[i].flags = VHT | W80;
		info->control.rates[i].count = 2;
	}
	hdr->addr1[0] = mcast ? 0x03 : 0x02;
	report_expect("chain: header made",
		      !b43_generate_txhdr(&dev, (u8 *)h, &skb, info, 0x4321, NULL));
	hdr->addr1[0] = 0x02;
}

static unsigned int blocks(const struct b43_txhdr_ac *h)
{
	unsigned int i;

	for (i = 0; i < B43_TXH_AC_RATES; i++)
		if (h->rate[i].rts_cts_ctl & cpu_to_le16(B43_TXH_AC_RTS_LAST_RATE))
			return i + 1;
	return 0;
}

static void chain_checks(void)
{
	struct ieee80211_tx_info *info = IEEE80211_SKB_CB(&skb);
	const struct ieee80211_tx_rate *r = info->control.rates;
	struct ieee80211_tx_info report;
	struct b43_txhdr_ac h, low;
	struct b43_txstatus st;

	fallback_frame(info, 0x14, VHT | W80, -1, &low);
	chain_frame(info, 0, false, &h);
	report_expect("chain 0: one block", blocks(&h) == 1 && r[1].idx < 0);
	chain_frame(info, 1, false, &h);
	report_expect("chain 1: four blocks in order",
		      blocks(&h) == 4 && r[0].idx == 0x18 && r[1].idx == 0x17 &&
		      r[2].idx == 0x16 && r[3].idx == 0x14);
	report_expect("chain 1: last block is that of an MCS 4 frame",
		      !memcmp(&h.rate[3], &low.rate[0], sizeof(low.rate[0])));
	chain_frame(info, 2, false, &h);
	report_expect("chain 2: the first and the last rate",
		      blocks(&h) == 2 && r[0].idx == 0x18 && r[1].idx == 0x14 &&
		      r[2].idx < 0);
	report_expect("chain 2: second block is that of an MCS 4 frame",
		      !memcmp(&h.rate[1], &low.rate[0], sizeof(low.rate[0])));
	chain_frame(info, 1, true, &h);
	report_expect("chain 1: one block for a group frame", blocks(&h) == 1);

	/* A frame that passes at the second block: its attempts stay with it */
	memset(&st, 0, sizeof(st));
	st.mpdus = 1;
	st.acked = 1;
	st.frame_count = 3;
	st.rate_tries[0] = 3;
	st.rate_tries[1] = 1;
	report_fill(&report, &st, 2, 0);
	report_expect("chain report: 3 attempts at the first rate, 1 at the second",
		      report.status.rates[0].count == 3 &&
		      report.status.rates[1].count == 1 &&
		      report.status.rates[2].idx < 0);
}

/* #233: the header of a VHT rate on device @name with the three rate switches */
static void limit_frame(const char *name, s8 idx, u8 mcs_max, s8 fallback,
			u8 chain, struct b43_txhdr_ac *h)
{
	struct ieee80211_tx_info *info = IEEE80211_SKB_CB(&skb);
	unsigned int i;

	setup(dev_find(name));
	dev.bcm43602_tx_2ss_mcs_max = mcs_max;
	dev.bcm43602_tx_high_fallback_mcs = fallback;
	dev.bcm43602_tx_rate_chain = chain;
	memset(info, 0, sizeof(*info));
	memset(h, 0, sizeof(*h));
	info->band = cur->band;
	info->flags = IEEE80211_TX_CTL_FIRST_FRAGMENT;
	info->control.vif = &vif;
	for (i = 0; i < IEEE80211_TX_MAX_RATES; i++)
		info->control.rates[i].idx = -1;
	info->control.rates[0].idx = idx;
	info->control.rates[0].flags = VHT | W80;
	info->control.rates[0].count = 2;
	info->control.rates[1].idx = 0x14;
	info->control.rates[1].flags = VHT | W80;
	info->control.rates[1].count = 2;
	report_expect("limit: header made",
		      !b43_generate_txhdr(&dev, (u8 *)h, &skb, info, 0x4321, NULL));
}

static void limit_checks(void)
{
	struct b43_txhdr_ac a, b;

	limit_frame("ac49", 0x18, 7, -1, 0, &a);
	limit_frame("ac49", 0x17, 9, -1, 0, &b);
	report_expect("limit 7: two-stream MCS 8 goes out as MCS 7",
		      !memcmp(&a.rate[0], &b.rate[0], sizeof(a.rate[0])));
	limit_frame("ac49", 0x18, 9, -1, 0, &a);
	report_expect("limit 9: two-stream MCS 8 stays",
		      memcmp(&a.rate[0], &b.rate[0], sizeof(a.rate[0])));
	limit_frame("ac49", 0x09, 7, -1, 0, &a);
	limit_frame("ac49", 0x09, 9, -1, 0, &b);
	report_expect("limit 7: one-stream MCS 9 stays",
		      !memcmp(a.rate, b.rate, sizeof(a.rate)));

	/* Another AC chip sends the same with each switch set */
	limit_frame("ac-5g80", 0x18, 9, -1, 0, &a);
	limit_frame("ac-5g80", 0x18, 7, -1, 0, &b);
	report_expect("other chip: no MCS limit", !memcmp(a.rate, b.rate, sizeof(a.rate)));
	limit_frame("ac-5g80", 0x18, 9, 2, 0, &b);
	report_expect("other chip: no fallback switch", !memcmp(a.rate, b.rate, sizeof(a.rate)));
	limit_frame("ac-5g80", 0x18, 9, -1, 2, &b);
	report_expect("other chip: no rate chain switch", !memcmp(a.rate, b.rate, sizeof(a.rate)));
}

/* #283: an A-MPDU of which all MPDUs are sent again, the last one too */
static void resend_report_checks(void)
{
	struct ieee80211_tx_info info;
	struct b43_txstatus st;

	memset(&st, 0, sizeof(st));
	st.mpdus = 16;
	st.mpdu_index = 15;
	st.mpdus_lost = 16;
	st.frame_count = 112;
	st.rate_tries[0] = 112;
	report_fill(&info, &st, 1, IEEE80211_TX_CTL_AMPDU);
	report_expect("resend report: 7 attempts of 16 MPDUs, none acknowledged",
		      info.status.rates[0].count == 7 &&
		      info.status.ampdu_len == 16 &&
		      info.status.ampdu_ack_len == 0 &&
		      (info.flags & IEEE80211_TX_STAT_AMPDU));
}

static void rate_report_checks(void)
{
	struct ieee80211_tx_info info;
	const struct ieee80211_tx_rate *r = info.status.rates;
	struct b43_txstatus st;
	bool ok;

	setup(dev_find("ac49"));

	/* One frame, acknowledged at the third attempt */
	memset(&st, 0, sizeof(st));
	st.mpdus = 1;
	st.acked = 1;
	st.frame_count = 3;
	st.rate_tries[0] = 3;
	ok = report_fill(&info, &st, 1, 0);
	report_expect("one frame: success", ok);
	report_expect("one frame: ACK flag", info.flags & IEEE80211_TX_STAT_ACK);
	report_expect("one frame: not an A-MPDU",
		      !(info.flags & IEEE80211_TX_STAT_AMPDU));
	report_expect("one frame: 3 attempts", r[0].count == 3);
	report_expect("one frame: no second rate", r[1].idx < 0);

	/* The same frame, lost */
	st.acked = 0;
	ok = report_fill(&info, &st, 1, 0);
	report_expect("lost frame: no success", !ok);
	report_expect("lost frame: no ACK flag",
		      !(info.flags & IEEE80211_TX_STAT_ACK));
	report_expect("lost frame: 3 attempts", r[0].count == 3);

	/* Three rates: each has the attempts of its own block */
	st.acked = 1;
	st.frame_count = 4;
	st.rate_tries[0] = 4;
	st.rate_tries[1] = 2;
	st.rate_tries[2] = 1;
	report_fill(&info, &st, 3, 0);
	report_expect("fallback rates: 4, 2 and 1 attempts",
		      r[0].count == 4 && r[1].count == 2 && r[2].count == 1);
	report_expect("fallback rates: no fourth rate", r[3].idx < 0);

	/* An A-MPDU of 8 sent two times, 3 of its MPDUs lost: the last MPDU
	 * has the figures for rate control, the others have none. */
	memset(&st, 0, sizeof(st));
	st.mpdus = 8;
	st.acked = 1;
	st.frame_count = 16;
	st.rate_tries[0] = 16;
	st.mpdus_lost = 3;
	st.mpdu_index = 6;
	report_fill(&info, &st, 1, IEEE80211_TX_CTL_AMPDU);
	report_expect("A-MPDU, not the last MPDU: no figures",
		      !(info.flags & IEEE80211_TX_STAT_AMPDU));
	st.mpdu_index = 7;
	report_fill(&info, &st, 1, IEEE80211_TX_CTL_AMPDU);
	report_expect("A-MPDU, last MPDU: figures",
		      info.flags & IEEE80211_TX_STAT_AMPDU);
	report_expect("A-MPDU: 8 MPDUs", info.status.ampdu_len == 8);
	report_expect("A-MPDU: 5 acknowledged", info.status.ampdu_ack_len == 5);
	report_expect("A-MPDU: 2 attempts", r[0].count == 2);

	/*
	 * Known fault (#233): a status that names one MPDU and has the counts of
	 * a whole A-MPDU. The chip counted 16 attempts with 14 acknowledged.
	 * Rate control gets 16 attempts and one success.
	 */
	memset(&st, 0, sizeof(st));
	st.mpdus = 1;
	st.acked = 1;
	st.frame_count = 16;
	st.rate_tries[0] = 16;
	st.raw[2] = 14 << 8 | 16;
	report_fill(&info, &st, 1, 0);
	report_expect("known fault: 16 attempts of one frame",
		      r[0].count == 16 &&
		      !(info.flags & IEEE80211_TX_STAT_AMPDU));

	/* Known fault (#233): count has 5 bits, so 96 lost attempts are 0. */
	st.acked = 0;
	st.frame_count = 96;
	st.rate_tries[0] = 96;
	st.raw[2] = 96;
	report_fill(&info, &st, 1, 0);
	report_expect("known fault: 96 lost attempts are 0", r[0].count == 0);

	/* With bcm43602_tx_mpdu_report the counts of the chip go through */
	st.acked = 1;
	st.frame_count = 16;
	st.rate_tries[0] = 16;
	st.raw[2] = 14 << 8 | 16;
	report_fill(&info, &st, 1, 0);
	b43_txstatus_mpdu_report(&info, &st, 16);
	report_expect("MPDU report: 14 of 16, sent one time",
		      r[0].count == 1 && info.status.ampdu_len == 16 &&
		      info.status.ampdu_ack_len == 14 &&
		      info.flags & IEEE80211_TX_STAT_AMPDU &&
		      info.flags & IEEE80211_TX_STAT_ACK);
	st.acked = 0;
	st.frame_count = 96;
	st.rate_tries[0] = 96;
	st.raw[2] = 96;
	report_fill(&info, &st, 1, 0);
	b43_txstatus_mpdu_report(&info, &st, 16);
	report_expect("MPDU report: 0 of 16, sent 6 times",
		      r[0].count == 6 && info.status.ampdu_len == 16 &&
		      info.status.ampdu_ack_len == 0 &&
		      !(info.flags & IEEE80211_TX_STAT_ACK));
	st.acked = 1;
	st.frame_count = 1;
	st.rate_tries[0] = 1;
	st.raw[2] = 1 << 8 | 1;
	report_fill(&info, &st, 1, 0);
	b43_txstatus_mpdu_report(&info, &st, 16);
	report_expect("MPDU report: 1 of 1, sent one time",
		      r[0].count == 1 && info.status.ampdu_len == 1 &&
		      info.status.ampdu_ack_len == 1);

	fallback_checks();
	chain_checks();
	limit_checks();
	resend_report_checks();
	txhdr_value("rate report failed", report_failed);
}

void txhdr_run(void)
{
	unsigned int i;

	for (i = 0; i < ARRAY_SIZE(devs); i++) {
		setup(&devs[i]);
		legacy();
		if (devs[i].ht) {
			ht();
			ht_frames();
		}
		if (devs[i].vht)
			vht();
		if (devs[i].ht && devs[i].phy_type != B43_PHYTYPE_AC)
			ampdu_limits();
		rates_ok();
	}
	ampdu49_header_checks();
	ampdu49_counter_checks();
	ampdu49_single_ack_checks();
	pwr_ref49_checks();
	txhdr_value("ampdu49 failed", ampdu49_failed);
	rx49_counter_checks();
	txhdr_value("rx49 failed", rx49_failed);
	rxsig_checks();
	vht_rate_limits();
	rx_rates();
	rate_report_checks();
}
