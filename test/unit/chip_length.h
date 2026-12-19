/* SPDX-License-Identifier: GPL-2.0 */
/* What the functions of dma.c, xmit.c, main.c and fw.c call in the length tests
 * (#263). The structures and constants of the chip's records come from the
 * driver (build/chip_defs.inc), the kernel's are stand-ins. An sk_buff here is
 * as long as it was asked for, and the address sanitizer faults every access
 * past its tail.
 */
#ifndef CHIP_LENGTH_H_
#define CHIP_LENGTH_H_

#include <assert.h>
#include <errno.h>
#include <limits.h>
#include <sanitizer/asan_interface.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifndef __SANITIZE_ADDRESS__
#error "build this test with -fsanitize=address"
#endif

typedef uint8_t u8;
typedef uint16_t u16, __le16, __be16;
typedef uint32_t u32, __le32, __be32;
typedef uint64_t u64, dma_addr_t;
typedef int8_t s8;
typedef int gfp_t;

/* The checks of the tests must stay in the build. */
#ifdef NDEBUG
#error "assert() is off"
#endif

#define __packed		__attribute__((packed))
#define __aligned(n)		__attribute__((aligned(n)))
#define __counted_by(n)
#define likely(x)		(x)
#define unlikely(x)		(x)
#define fallthrough		__attribute__((fallthrough))
#define BUILD_BUG_ON(x)		_Static_assert(!(x), #x)
#define READ_ONCE(x)		(*(volatile typeof(x) *)&(x))
#define ARRAY_SIZE(a)		(sizeof(a) / sizeof((a)[0]))
#define DIV_ROUND_UP(n, d)	(((n) + (d) - 1) / (d))
#define ALIGN(x, a)		(((x) + (a) - 1) / (a) * (a))
#define BIT_ULL(n)		(1ULL << (n))
#define GENMASK(h, l)		((~0u >> (31 - (h))) & (~0u << (l)))
#define FIELD_GET(m, v)		(((v) & (m)) >> __builtin_ctz(m))
#define FIELD_PREP(m, v)	(((v) << __builtin_ctz(m)) & (m))
#define min_t(t, a, b)		((t)(a) < (t)(b) ? (t)(a) : (t)(b))
#define max_t(t, a, b)		((t)(a) > (t)(b) ? (t)(a) : (t)(b))
#define max(a, b)		((a) > (b) ? (a) : (b))
#define ERR_PTR(e)		((void *)(long)(e))
#define PAD_BYTES_(n, line)	u8 __pad##line[n]
#define PAD_BYTES__(n, line)	PAD_BYTES_(n, line)
#define PAD_BYTES(n)		PAD_BYTES__(n, __LINE__)
#define GFP_ATOMIC		0
#define GFP_KERNEL		0
#define ETH_ALEN		6
#define FCS_LEN			4
#define NSEC_PER_MSEC		1000000L
#define module_param_named(...)	_Static_assert(1, "")
#define MODULE_PARM_DESC(...)	_Static_assert(1, "")

#define le16_to_cpu(x)		((u16)(x))
#define le32_to_cpu(x)		((u32)(x))
#define cpu_to_le16(x)		((u16)(x))
#define cpu_to_le32(x)		((u32)(x))
#define be16_to_cpu(x)		__builtin_bswap16(x)
#define be32_to_cpu(x)		__builtin_bswap32(x)
#define cpu_to_be16(x)		__builtin_bswap16(x)
#define cpu_to_be32(x)		__builtin_bswap32(x)

static inline u16 get_unaligned_le16(const void *p)
{
	const u8 *b = p;

	return b[0] | b[1] << 8;
}

static inline u32 get_unaligned_le24(const void *p)
{
	const u8 *b = p;

	return b[0] | b[1] << 8 | b[2] << 16;
}

static inline u32 get_unaligned_le32(const void *p)
{
	return get_unaligned_le24(p) | (u32)((const u8 *)p)[3] << 24;
}

static inline u32 get_unaligned_be32(const void *p)
{
	return __builtin_bswap32(get_unaligned_le32(p));
}

static inline void put_unaligned_le16(u16 v, void *p)
{
	memcpy(p, &v, sizeof(v));
}

static inline void put_unaligned_le32(u32 v, void *p)
{
	memcpy(p, &v, sizeof(v));
}

/* mac80211 and cfg80211: the part of the kernel's headers that is used */
#define IEEE80211_MAX_FRAME_LEN		2352
#define IEEE80211_MAX_MPDU_LEN_VHT_3895	3895
#define IEEE80211_MAX_MPDU_LEN_VHT_7991	7991
#define IEEE80211_NUM_TIDS		16
#define IEEE80211_MAX_SN		0xfff
#define IEEE80211_SEQ_TO_SN(seq)	(((seq) & 0xfff0) >> 4)
#define IEEE80211_SN_TO_SEQ(sn)		(((sn) << 4) & 0xfff0)

/* Frame control: the type with its subtype, and flags */
#define FC_MGMT			0x0000
#define FC_BEACON		0x0080
#define FC_DATA			0x0008
#define FC_QOS_DATA		0x0088
#define FC_A4			0x0300
#define FC_RETRY		0x0800
#define FC_MOREDATA		0x2000
#define FC_ORDER		0x8000

struct ieee80211_hdr {
	__le16 frame_control;
	__le16 duration_id;
	u8 addr1[ETH_ALEN];
	u8 addr2[ETH_ALEN];
	u8 addr3[ETH_ALEN];
	__le16 seq_ctrl;
	u8 addr4[ETH_ALEN];
} __packed;

struct ieee80211_hdr_3addr {
	u8 raw[24];
};

struct ieee80211_mgmt {
	__le16 frame_control;
	__le16 duration;
	u8 da[ETH_ALEN], sa[ETH_ALEN], bssid[ETH_ALEN];
	__le16 seq_ctrl;
	union {
		struct {
			u8 fixed[12];
			u8 variable[];
		} __packed beacon;
	} u;
} __packed;

struct element {
	u8 id;
	u8 datalen;
	u8 data[];
};

#define WLAN_EID_TIM		5

static inline bool ieee80211_is_data(__le16 fc) { return (fc & 0x0c) == 0x08; }
static inline bool ieee80211_is_mgmt(__le16 fc) { return (fc & 0x0c) == 0x00; }
static inline bool ieee80211_is_ctl(__le16 fc) { return (fc & 0x0c) == 0x04; }
static inline bool ieee80211_is_data_qos(__le16 fc) { return (fc & 0x8c) == 0x88; }
static inline bool ieee80211_is_beacon(__le16 fc) { return (fc & 0xfc) == FC_BEACON; }
static inline bool ieee80211_has_retry(__le16 fc) { return fc & FC_RETRY; }
static inline bool ieee80211_has_moredata(__le16 fc) { return fc & FC_MOREDATA; }
static inline bool ieee80211_has_morefrags(__le16 fc) { return fc & 0x0400; }

static inline unsigned int ieee80211_hdrlen(__le16 fc)
{
	unsigned int len = 24;

	if (ieee80211_is_ctl(fc))
		return 16;
	if (!ieee80211_is_data(fc))
		return len;
	if ((fc & FC_A4) == FC_A4)
		len += ETH_ALEN;
	if (ieee80211_is_data_qos(fc))
		len += fc & FC_ORDER ? 6 : 2;
	return len;
}

static inline bool ether_addr_equal(const u8 *a, const u8 *b)
{
	return !memcmp(a, b, ETH_ALEN);
}

enum { RX_ENC_LEGACY, RX_ENC_HT, RX_ENC_VHT };
enum { RATE_INFO_BW_20, RATE_INFO_BW_40, RATE_INFO_BW_80, RATE_INFO_BW_160 };
enum { NL80211_BAND_2GHZ, NL80211_BAND_5GHZ };
#define RX_FLAG_FAILED_FCS_CRC	0x01
#define RX_FLAG_FAILED_PLCP_CRC	0x02
#define RX_FLAG_DECRYPTED	0x04
#define RX_FLAG_NO_SIGNAL_VAL	0x08
#define RX_FLAG_MACTIME_START	0x10
#define RX_ENC_FLAG_SHORTPRE	0x01
#define RX_ENC_FLAG_SHORT_GI	0x02
#define RX_ENC_FLAG_LDPC	0x04
#define RX_ENC_FLAG_STBC_MASK	0x18
#define FIF_PLCPFAIL		1

struct ieee80211_rx_status {
	u64 mactime;
	u32 flag;
	u16 freq;
	u8 enc_flags, encoding, bw, band, nss, antenna, chains;
	int rate_idx, signal;
	s8 chain_signal[4];
};

#define IEEE80211_TX_CTL_AMPDU		0x01
#define IEEE80211_TX_STAT_ACK		0x02
#define IEEE80211_TX_STAT_AMPDU		0x04

struct ieee80211_tx_rate {
	s8 idx;
	u16 count, flags;
};

#define IEEE80211_TX_RC_VHT_MCS	0x100

static inline u8 ieee80211_rate_get_vht_mcs(const struct ieee80211_tx_rate *r) { return r->idx & 0xf; }
static inline u8 ieee80211_rate_get_vht_nss(const struct ieee80211_tx_rate *r) { return (r->idx >> 4) + 1; }

struct ieee80211_vif;
struct ieee80211_tx_info {
	u32 flags;
	struct { struct ieee80211_vif *vif; } control;
	struct {
		struct ieee80211_tx_rate rates[4];
		u8 ampdu_len, ampdu_ack_len;
	} status;
};

/* The sk_buff: no head room, no slack behind the length asked for */
struct sk_buff {
	struct sk_buff *next;
	u8 *data;
	unsigned int len;
	u8 *head, *tail, *end;
	u8 cb[128] __aligned(8);
};

struct sk_buff_head {
	struct sk_buff *first, **last;
	unsigned int n;
};

#define IEEE80211_SKB_CB(skb)	((struct ieee80211_tx_info *)(skb)->cb)
#define IEEE80211_SKB_RXCB(skb)	((struct ieee80211_rx_status *)(skb)->cb)

/* Buffers allocated and not freed; the driver must free each frame it drops. */
static int skbs_live;

static inline void skb_guard(struct sk_buff *skb)
{
	__asan_unpoison_memory_region(skb->head, skb->end - skb->head);
	__asan_poison_memory_region(skb->tail, skb->end - skb->tail);
}

static inline struct sk_buff *dev_alloc_skb(unsigned int size)
{
	struct sk_buff *skb = calloc(1, sizeof(*skb));

	assert(skb);
	skb->head = malloc(size);
	assert(skb->head);
	skb->data = skb->tail = skb->head;
	skb->end = skb->head + size;
	skb_guard(skb);
	skbs_live++;
	return skb;
}

#define __dev_alloc_skb(size, gfp)	dev_alloc_skb(size)

static inline void dev_kfree_skb_any(struct sk_buff *skb)
{
	__asan_unpoison_memory_region(skb->head, skb->end - skb->head);
	free(skb->head);
	free(skb);
	skbs_live--;
}

static inline int skb_tailroom(const struct sk_buff *skb)
{
	return skb->end - skb->tail;
}

static inline void *skb_put(struct sk_buff *skb, unsigned int len)
{
	u8 *tail = skb->tail;

	assert(len <= (unsigned int)skb_tailroom(skb));	/* skb_over_panic() */
	skb->tail += len;
	skb->len += len;
	skb_guard(skb);
	return tail;
}

static inline void skb_put_data(struct sk_buff *skb, const void *data, unsigned int len)
{
	memcpy(skb_put(skb, len), data, len);
}

static inline void *skb_pull(struct sk_buff *skb, unsigned int len)
{
	if (len > skb->len)
		return NULL;
	skb->len -= len;
	return skb->data += len;
}

static inline void skb_trim(struct sk_buff *skb, unsigned int len)
{
	if (len >= skb->len)
		return;
	skb->len = len;
	skb->tail = skb->data + len;
	skb_guard(skb);
}

static inline int pskb_expand_head(struct sk_buff *skb, int nhead, int ntail, gfp_t gfp)
{
	size_t size = skb->end - skb->head, data = skb->data - skb->head;
	size_t tail = skb->tail - skb->head;
	u8 *head = malloc(size + ntail);

	assert(head && !nhead);
	memcpy(head, skb->head, tail);
	__asan_unpoison_memory_region(skb->head, size);
	free(skb->head);
	skb->head = head;
	skb->data = head + data;
	skb->tail = head + tail;
	skb->end = head + size + ntail;
	skb_guard(skb);
	return 0;
}

static inline void skb_queue_head_init(struct sk_buff_head *q)
{
	q->first = NULL;
	q->last = &q->first;
	q->n = 0;
}

static inline void skb_queue_tail(struct sk_buff_head *q, struct sk_buff *skb)
{
	skb->next = NULL;
	*q->last = skb;
	q->last = &skb->next;
	q->n++;
}

#define __skb_queue_tail(q, skb)	skb_queue_tail(q, skb)

static inline bool skb_queue_empty(const struct sk_buff_head *q)
{
	return !q->n;
}

static inline void skb_queue_purge(struct sk_buff_head *q)
{
	struct sk_buff *skb, *next;

	for (skb = q->first; skb; skb = next) {
		next = skb->next;
		dev_kfree_skb_any(skb);
	}
	skb_queue_head_init(q);
}

/* The log: b43warn() is rate-limited by the driver, WARN_ON() is not. */
static unsigned int warns, warn_ons, errs;

#define b43warn(wl, ...)	((void)warns++)
#define b43err(wl, ...)		((void)errs++)
#define b43info(wl, ...)	do { } while (0)
#define b43dbg(wl, ...)		do { } while (0)
#define wiphy_info(wiphy, ...)	do { } while (0)
#define B43_WARN_ON(x)		({ bool __w = !!(x); warn_ons += __w; __w; })

/* The driver's own structures, and those of its that only these tests fill */
struct b43_wldev;
struct b43_tpl_layout;
struct b43_shm_layout;
struct b43_txhdr;
struct b43_txhdr_ampdu;
struct page_pool;

struct b43_plcp_hdr4 {
	u8 raw[4];
};

struct b43_plcp_hdr6 {
	u8 raw[6];
};

#include "../../b43-next/rx_rate49.h"
#include "chip_defs.inc"

struct firmware {
	size_t size;
	const u8 *data;
};

enum b43_firmware_file_type {
	B43_FWTYPE_PROPRIETARY,
	B43_FWTYPE_OPENSOURCE,
	B43_NR_FWTYPES,
};

struct b43_firmware_file {
	const char *filename;
	const struct firmware *data;
	enum b43_firmware_file_type type;
};

struct b43_firmware {
	struct b43_firmware_file initvals, initvals_band;
	struct b43_fw_layout layout;
	bool opensource;
};

struct channel { int center_freq; };
struct chandef { struct channel *chan; int center_freq1; };

struct ieee80211_vif {
	struct { int beacon_int; } bss_conf;
	struct { int aid; } cfg;
	u8 addr[ETH_ALEN];
};

struct ieee80211_hw {
	void *wiphy;
	struct { struct chandef chandef; } conf;
};

struct b43_wl {
	struct ieee80211_hw *hw;
	struct ieee80211_vif *vif;
	struct { unsigned int dot11FCSErrorCount; } ieee_stats;
	struct sk_buff_head rx_queue, txstatus_queue, tx_queue[B43_QOS_QUEUE_NUM];
	unsigned int filter_flags;
	bool radiotap_enabled, ps_enabled;
	unsigned long ps_last;
	int ps_work;
	u8 mac_addr[ETH_ALEN], bssid[ETH_ALEN];
};

enum {
	B43_PHYTYPE_B = 1, B43_PHYTYPE_G = 2, B43_PHYTYPE_N = 4, B43_PHYTYPE_LP = 5,
	B43_PHYTYPE_HT = 7, B43_PHYTYPE_LCN = 8, B43_PHYTYPE_LCN40 = 10, B43_PHYTYPE_AC = 11,
};

struct bus_dev { int core_rev; void *dev; };

struct b43_wldev {
	struct bus_dev *dev;
	struct b43_wl *wl;
	struct { int type; bool nphy_ht; struct chandef *chandef; } phy;
	struct b43_dma dma;
	struct b43_firmware fw;
	struct b43_key key[B43_NR_GROUP_KEYS * 2 + B43_NR_PAIRWISE_KEYS];
	struct b43_rxdiag49 rxdiag49;
	struct sk_buff *rx_amsdu;
	u8 rx_amsdu_hdr[40] __aligned(4);
	u32 rx_amsdu_err;
	u8 rxchain;
	u64 rx_ht_deadline;
	u32 rx_ht_tsf;
	u16 rx_ht_channel;
	u8 rx_ht_plcp[6];
	bool rx_ht_valid;
	u8 rx_ac_sig[6];
	u16 rx_ac_sig_ftype, rx_ac_sig_channel;
	bool rx_ac_sig_valid;
	bool ps, ps_tbtt, ps_poll;
	unsigned int rx_count, bcm43602_tx_ampdu_mpdu_count;
	bool bcm43602_tx_ampdu_single_ack, bcm43602_tx_ampdu_single_resend;
	bool bcm43602_tx_mpdu_report, bcm43602_tx_resend_report;
	int fw_load_complete;
};

#include "chip_inline.inc"

const u8 *b43_rx_ac_sig(struct b43_wldev *dev, const u8 *plcp, u16 phystat0, u16 channel);
bool b43_txstatus_mpdu_acked(const struct b43_txstatus *status, const struct sk_buff *skb);
void b43_dma_handle_txstatus(struct b43_wldev *dev, const struct b43_txstatus *status);

/* The frames the driver dropped, all reasons */
#define DROPS(dev)	b43_rxdiag49_drop_total(&(dev)->rxdiag49)

/* Each test is a function with the name of the check. */
struct chip_length_test {
	const char *name;
	void (*run)(void);
};

#define TEST(fn)	{ #fn, fn }

static inline int chip_length_run(const struct chip_length_test *t, unsigned int n)
{
	unsigned int i;

	for (i = 0; i < n; i++) {
		printf("  %s\n", t[i].name);
		fflush(stdout);		/* the last name is the failed test */
		skbs_live = 0;
		warns = warn_ons = errs = 0;
		t[i].run();
		assert(!skbs_live);	/* each frame was passed on or freed */
	}
	printf("  %u tests passed\n", n);
	return 0;
}

/* The tests count their frames; the leak check cannot run in a sandbox. */
const char *__asan_default_options(void);
const char *__asan_default_options(void)
{
	return "detect_leaks=0";
}

#endif /* CHIP_LENGTH_H_ */
