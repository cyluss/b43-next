// SPDX-License-Identifier: GPL-2.0
/*
 * Run the A-MSDU join of xmit.c on pieces whose receive header is in the
 * buffer of the piece, as dma.c passes them. A freed buffer reads as 0xFF.
 */
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>

typedef uint8_t u8;
typedef int8_t s8;
typedef uint16_t u16, __le16;
typedef uint32_t u32, __le32;

#define __packed __attribute__((packed))
#define PAD_LINE(line, n) u8 pad##line[n]
#define PAD_AT(line, n) PAD_LINE(line, n)
#define PAD_BYTES(n) PAD_AT(__LINE__, n)
#define BUILD_BUG_ON(x) _Static_assert(!(x), #x)
#define FIELD_GET(mask, val) (((val) & (mask)) >> __builtin_ctz(mask))
#define FIELD_PREP(mask, val) ((u32)(val) << __builtin_ctz(mask))
#define le16_to_cpu(x) (x)
#define le32_to_cpu(x) (x)
#define cpu_to_le32(x) (x)
#define GFP_ATOMIC 0
#define IEEE80211_MAX_MPDU_LEN_VHT_7991 7991
#define b43dbg(wl, ...) ((void)(wl))

struct b43_plcp_hdr6 {
	u8 raw[6];
} __packed;

#define BUF_SIZE 16384
#define HDR_ROOM 40

struct sk_buff {
	u8 *data;
	unsigned int len, end;
	bool freed;
	u8 buf[BUF_SIZE];
};

struct b43_wldev {
	void *wl;
	struct {
		u8 type;
		bool nphy_ht;
	} phy;
	struct sk_buff *rx_amsdu;
	u8 rx_amsdu_hdr[40] __attribute__((aligned(4)));
	u32 rx_amsdu_err;
};

static struct sk_buff skbs[8];
static unsigned int used, freed;

static u16 get_unaligned_le16(const void *p)
{
	const u8 *b = p;

	return b[0] | b[1] << 8;
}

static u32 get_unaligned_le32(const void *p)
{
	const u8 *b = p;

	return get_unaligned_le16(b) | (u32)get_unaligned_le16(b + 2) << 16;
}

static int skb_tailroom(const struct sk_buff *skb)
{
	return skb->end - (skb->data - skb->buf) - skb->len;
}

static int pskb_expand_head(struct sk_buff *skb, int head, int tail, int gfp)
{
	skb->end += tail;
	return skb->end > BUF_SIZE ? -ENOMEM : 0;
}

static void skb_pull(struct sk_buff *skb, unsigned int len)
{
	skb->data += len;
	skb->len -= len;
}

static void skb_put_data(struct sk_buff *skb, const void *data,
			 unsigned int len)
{
	assert(skb_tailroom(skb) >= (int)len);
	memcpy(skb->data + skb->len, data, len);
	skb->len += len;
}

static void dev_kfree_skb_any(struct sk_buff *skb)
{
	assert(!skb->freed);
	skb->freed = true;
	freed++;
	memset(skb->buf, 0xFF, sizeof(skb->buf));
}

#include "rx_amsdu.inc"

/* Receive one piece of @len bytes. Its header goes to @hdr on return. */
static struct sk_buff *receive(struct b43_wldev *dev, unsigned int type,
			       unsigned int len, u16 mac_time,
			       const struct b43_rxhdr_fw4 **hdr)
{
	struct sk_buff *skb = &skbs[used++];
	struct b43_rxhdr_fw4 *rxhdr = (struct b43_rxhdr_fw4 *)skb->buf;
	const void *p = rxhdr;

	memset(skb, 0, sizeof(*skb));
	skb->data = skb->buf + HDR_ROOM;
	skb->len = len;
	skb->end = HDR_ROOM + len;
	rxhdr->phy_status0 = B43_RX_PHYST0_OFDM;
	rxhdr->format_598.mac_status = B43_RX_MAC_AMSDU |
				       FIELD_PREP(B43_RX_MAC_AGGTYPE, type);
	rxhdr->format_598.mac_time = mac_time;
	if (type == B43_RX_AGG_FIRST) {
		/* The OFDM PLCP header of a 300-byte frame */
		skb->data[0] = (300 << 5) & 0xFF;
		skb->data[1] = (300 << 5) >> 8;
	}
	skb = b43_rx_amsdu(dev, skb, &p);
	*hdr = p;
	return skb;
}

/* The frame goes up under the header of its last piece. */
static void test_last_header(void)
{
	struct b43_wldev dev = { .phy.type = B43_PHYTYPE_LCN };
	const struct b43_rxhdr_fw4 *hdr;
	struct sk_buff *skb;

	used = freed = 0;
	assert(!receive(&dev, B43_RX_AGG_FIRST, 6 + 200, 0x1111, &hdr));
	skb = receive(&dev, B43_RX_AGG_LAST, 100, 0x2222, &hdr);
	assert(skb == &skbs[0] && skb->len == 6 + 300 && freed == 1);
	assert(hdr->format_598.mac_time == 0x2222);
	assert(hdr->phy_status0 == B43_RX_PHYST0_OFDM);
}

/* A join of @len bytes on an AC chip. Returns whether it goes up. */
static bool join_ac(unsigned int len)
{
	struct b43_wldev dev = { .phy.type = B43_PHYTYPE_AC };
	const struct b43_rxhdr_fw4 *hdr;
	struct sk_buff *skb;

	used = freed = 0;
	assert(!receive(&dev, B43_RX_AGG_FIRST, 3000, 0x1111, &hdr));
	assert(!receive(&dev, B43_RX_AGG_MIDDLE, 3000, 0, &hdr));
	skb = receive(&dev, B43_RX_AGG_LAST, len - 6000, 0, &hdr);
	assert(!dev.rx_amsdu);
	assert(freed == (skb ? 2 : 3));
	if (!skb)
		return false;
	assert(skb == &skbs[0] && skb->len == len);
	assert(hdr->format_598.mac_time == 0x1111);
	return true;
}

int main(void)
{
	/* The longest frame with its PLCP header and 2 bytes of padding */
	const unsigned int longest = 2 + 6 + 7991;

	test_last_header();
	assert(join_ac(longest));
	assert(!join_ac(longest + 1));
	return 0;
}
