// SPDX-License-Identifier: GPL-2.0
/*
 * Run the controller restart of main.c with a model of the shared memory and
 * the address match table. The memory must be the same before and after it.
 */
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

typedef uint8_t u8;
typedef uint16_t u16;
typedef uint32_t u32;

#define ETH_ALEN			6
#define ENODEV				19
#define EINVAL				22
#define ENOSPC				28
#define GFP_KERNEL			0
#define __aligned(n)			__attribute__((aligned(n)))
#define ARRAY_SIZE(a)			(sizeof(a) / sizeof((a)[0]))
#define container_of(p, type, member)	((type *)((char *)(p) - offsetof(type, member)))

#include "restart_state.inc"

enum { B43_SHM_SHARED, B43_SHM_RCMTA };
enum { B43_SEC_ALGO_NONE, B43_SEC_ALGO_TKIP = 2, B43_SEC_ALGO_AES };
enum { B43_STAT_UNINIT, B43_STAT_INITIALIZED, B43_STAT_STARTED };
#define IEEE80211_KEY_FLAG_PAIRWISE	8

struct work_struct { int unused; };
struct mutex { int unused; };
struct ieee80211_hw { int unused; };
struct ieee80211_bss_conf { int unused; };
struct ieee80211_vif {
	u8 addr[ETH_ALEN];
	struct ieee80211_bss_conf bss_conf;
};
struct ieee80211_key_conf {
	u32 flags;
	u8 hw_key_idx, keylen, key[B43_SEC_KEYSIZE];
};
struct b43_wl {
	struct b43_wldev *current_dev;
	struct ieee80211_hw *hw;
	struct ieee80211_vif *vif;
	struct ieee80211_vif *sta_vif;
	struct mutex mutex;
};
struct bus { int core_rev; };
struct b43_wldev {
	struct bus *dev;
	struct b43_wl *wl;
	struct work_struct restart_work;
	struct {
		struct {
			bool new_kidx_api, kidx_empty_zero, hw_tkip;
			u16 keyidxblock;
		} layout;
	} fw;
	struct b43_key key[B43_NR_GROUP_KEYS * 2 + B43_NR_PAIRWISE_KEYS];
	u16 ktp;
	int status;
};

static u16 shared[0x1000];
static u32 rows[2 * B43_AMT_WIDE_ENTRIES];
static unsigned int warnings;
static int modparam_hwtkip;

#define B43_WARN_ON(x)		({ bool w = !!(x); warnings += w; w; })
#define b43warn(...)		(++warnings)
#define b43err_restart(...)	(++warnings)
#define b43info(...)		do { } while (0)
#define b43dbg(...)		do { } while (0)
#define b43_debug(dev, what)	false
#define b43_status(d)		((d)->status)
#define b43_kidx_to_fw(d, i)	(i)
#define b43_sec_algo_fw(d, a)	(a)

static void mutex_lock(struct mutex *l) { }
static void mutex_unlock(struct mutex *l) { }
static void kfree(void *p) { free(p); }
static void *kmemdup(const void *p, size_t len, int gfp) { return memcpy(malloc(len), p, len); }
static void ether_addr_copy(u8 *to, const u8 *from) { memcpy(to, from, ETH_ALEN); }
static void eth_zero_addr(u8 *addr) { memset(addr, 0, ETH_ALEN); }
static u32 get_unaligned_le16(const u8 *p) { return p[0] | p[1] << 8; }
static u32 get_unaligned_le32(const u8 *p)
{
	return get_unaligned_le16(p) | get_unaligned_le16(p + 2) << 16;
}

static u32 b43_shm_read32(struct b43_wldev *dev, u16 routing, u16 off)
{
	assert(routing == B43_SHM_RCMTA && off < ARRAY_SIZE(rows));
	return rows[off];
}

static void b43_shm_write32(struct b43_wldev *dev, u16 routing, u16 off, u32 val)
{
	assert(routing == B43_SHM_RCMTA && off < ARRAY_SIZE(rows));
	rows[off] = val;
}

static void b43_shm_write16(struct b43_wldev *dev, u16 routing, u16 off, u16 val)
{
	assert(routing == B43_SHM_SHARED && off / 2 < ARRAY_SIZE(shared));
	shared[off / 2] = val;
}

static void b43_dma_ac_epoch_invalidate(struct b43_wldev *dev) { }
static void b43_op_config(struct ieee80211_hw *hw, int radio_idx, u32 changed) { }
static void b43_op_bss_info_changed(struct ieee80211_hw *hw, struct ieee80211_vif *vif,
				    struct ieee80211_bss_conf *conf, uint64_t changed) { }

static struct b43_wldev *b43_wireless_core_stop(struct b43_wldev *dev)
{
	dev->status = B43_STAT_INITIALIZED;
	return dev;
}

static void b43_wireless_core_exit(struct b43_wldev *dev) { dev->status = B43_STAT_UNINIT; }

static int b43_wireless_core_start(struct b43_wldev *dev)
{
	dev->status = B43_STAT_STARTED;
	return 0;
}

static int b43_wireless_core_init(struct b43_wldev *dev);

#include "restart_funcs.inc"

/* The part of the core init that clears the state */
static int b43_wireless_core_init(struct b43_wldev *dev)
{
	memset(shared, 0, sizeof(shared));
	memset(rows, 0, sizeof(rows));
	b43_clear_keys(dev);
	dev->status = B43_STAT_INITIALIZED;
	return 0;
}

static struct ieee80211_key_conf keys[4] = {
	{ .keylen = 16, .key = "first AP group" },
	{ .keylen = 16, .key = "station A", .flags = IEEE80211_KEY_FLAG_PAIRWISE },
	{ .keylen = 16, .key = "second AP group" },
	{ .keylen = 16, .key = "station B", .flags = IEEE80211_KEY_FLAG_PAIRWISE },
};

static void set_key(struct b43_wldev *dev, int index, int n, const u8 *addr)
{
	assert(!b43_key_write(dev, index, B43_SEC_ALGO_AES, keys[n].key,
			      keys[n].keylen, addr, &keys[n]));
}

int main(void)
{
	static const u8 zero[ETH_ALEN], a[ETH_ALEN] = { 2, 1 }, b[ETH_ALEN] = { 2, 2 };
	static u16 shared_before[ARRAY_SIZE(shared)];
	static u32 rows_before[ARRAY_SIZE(rows)];
	static struct ieee80211_hw hw;
	static struct ieee80211_vif vif;
	static struct bus bus = { .core_rev = 42 };
	static struct b43_wl wl = { .hw = &hw, .vif = &vif };
	static struct b43_wldev dev = {
		.dev = &bus, .wl = &wl, .ktp = 0x1000,
		.fw.layout = { .new_kidx_api = true, .kidx_empty_zero = true,
			       .keyidxblock = 0x100 },
	};

	wl.current_dev = &dev;
	b43_wireless_core_init(&dev);
	b43_wireless_core_start(&dev);

	/* As b43_op_set_key() does for two APs. Then station A leaves. */
	set_key(&dev, 1, 0, NULL);
	set_key(&dev, -1, 1, a);
	set_key(&dev, -1, 2, zero);
	set_key(&dev, -1, 3, b);
	b43_key_clear(&dev, keys[1].hw_key_idx);
	assert(keys[2].hw_key_idx == 5 && keys[3].hw_key_idx == 6);
	assert(rows[3] == (u32)B43_AMT_F_KEY << 16);
	memcpy(shared_before, shared, sizeof(shared));
	memcpy(rows_before, rows, sizeof(rows));

	b43_chip_reset(&dev.restart_work);
	assert(dev.status == B43_STAT_STARTED);
	assert(rows[3] == (u32)B43_AMT_F_KEY << 16);
	assert(keys[0].hw_key_idx == 1 && keys[2].hw_key_idx == 5);
	assert(keys[3].hw_key_idx == 6);
	assert(!memcmp(rows_before, rows, sizeof(rows)));
	assert(!memcmp(shared_before, shared, sizeof(shared)));
	assert(!warnings);
	return 0;
}
