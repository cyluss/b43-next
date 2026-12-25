// SPDX-License-Identifier: GPL-2.0
/*
 * Run the controller restart of main.c with a model of the shared memory and
 * the address match table. The memory must be the same before and after it.
 * Then run it while the device is down, and remove the device.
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
#define BIT(n)				(1u << (n))
#define GENMASK(h, l)			((BIT(h) << 1) - BIT(l))
#define FIELD_PREP(mask, val)		((u32)(val) << __builtin_ctz(mask))
#define READ_ONCE(x)			(x)
#define WRITE_ONCE(x, val)		((x) = (val))
#define hweight8(x)			__builtin_popcount(x)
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
enum { B43_PHYTYPE_AC = 11 };
enum { NL80211_BAND_5GHZ = 1 };
enum nl80211_chan_width { NL80211_CHAN_WIDTH_20, NL80211_CHAN_WIDTH_40, NL80211_CHAN_WIDTH_80 };
#define IEEE80211_KEY_FLAG_PAIRWISE	8
#define IEEE80211_VHT_CAP_SU_BEAMFORMEE_CAPABLE	0x1000

struct work_struct { int unused; };
struct mutex { int unused; };
struct ieee80211_hw {
	struct { struct { enum nl80211_chan_width width; } chandef; } conf;
};
struct ieee80211_sta {
	u8 addr[ETH_ALEN];
	struct { struct { bool vht_supported; u32 cap; } vht_cap; } deflink;
	u8 drv_priv[8] __aligned(8);
};
struct b43_sta { u8 txbf_slot; };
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
	struct work_struct firmware_load;
	bool hw_registered;
};
struct b43_bus_dev { int core_rev; };
struct bcmn_device { struct b43_wldev *drvdata; };
struct b43_wldev {
	struct b43_bus_dev *dev;
	struct b43_wl *wl;
	struct work_struct restart_work;
	struct {
		struct {
			bool new_kidx_api, kidx_empty_zero, hw_tkip, txbf;
			u16 keyidxblock;
		} layout;
	} fw;
	struct b43_key key[B43_NR_GROUP_KEYS * 2 + B43_NR_PAIRWISE_KEYS];
	struct { int type; } phy;
	struct b43_txbf_link txbf[B43_TXBF_SLOTS];
	u16 ktp, txbf_base;
	u8 txchain;
	int status;
};

static u16 shared[0x1000];
static u32 rows[2 * B43_AMT_WIDE_ENTRIES];
static unsigned int warnings, config_loads, hw_unregisters;
static int init_err;
static int modparam_hwtkip, modparam_txbf = 1;

#define B43_WARN_ON(x)		({ bool w = !!(x); warnings += w; w; })
#define b43warn(...)		(++warnings)
#define b43err_restart(...)	(++warnings)
#define b43info(...)		do { } while (0)
#define b43dbg(...)		do { } while (0)
#define b43_debug(dev, what)	false
#define b43_status(d)		((d)->status)
#define b43_current_band(wl)	NL80211_BAND_5GHZ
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

static u16 b43_shm_read16(struct b43_wldev *dev, u16 routing, u16 off)
{
	assert(routing == B43_SHM_SHARED && off / 2 < ARRAY_SIZE(shared));
	return shared[off / 2];
}

static void b43_mac_suspend(struct b43_wldev *dev) { }
static void b43_mac_enable(struct b43_wldev *dev) { }
static void b43_dma_ac_epoch_invalidate(struct b43_wldev *dev) { }
static void b43_op_config(struct ieee80211_hw *hw, int radio_idx, u32 changed) { config_loads++; }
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

static struct b43_wldev *bcmn_get_drvdata(struct bcmn_device *core) { return core->drvdata; }
static void cancel_work_sync(struct work_struct *work) { }
static void ieee80211_unregister_hw(struct ieee80211_hw *hw) { hw_unregisters++; }
static void ieee80211_free_hw(struct ieee80211_hw *hw) { }
static void b43_leds_stop(struct b43_wldev *dev) { }
static void b43_leds_unregister(struct b43_wl *wl) { }
static void b43_rng_exit(struct b43_wl *wl) { }
static void b43_one_core_detach(struct b43_bus_dev *dev) { }

#include "restart_funcs.inc"

/* The part of the core init that clears the state. A failed one leaves the device down. */
static int b43_wireless_core_init(struct b43_wldev *dev)
{
	if (init_err)
		return init_err;
	memset(shared, 0, sizeof(shared));
	memset(rows, 0, sizeof(rows));
	/* The microcode writes this one */
	shared[B43_SHM_SH_TXBF_BLK / 2] = 0x0406;
	b43_clear_keys(dev);
	b43_txbf_init(dev);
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

static struct ieee80211_sta stations[2] = {
	{ .deflink.vht_cap = { true, IEEE80211_VHT_CAP_SU_BEAMFORMEE_CAPABLE } },
	{ .deflink.vht_cap = { true, IEEE80211_VHT_CAP_SU_BEAMFORMEE_CAPABLE } },
};

/* How often a restart loads the configuration */
static unsigned int restart_loads(struct b43_wldev *dev)
{
	config_loads = 0;
	b43_chip_reset(&dev->restart_work);
	return config_loads;
}

static u8 txbf_slot(int n)
{
	return ((struct b43_sta *)stations[n].drv_priv)->txbf_slot;
}

int main(void)
{
	static const u8 zero[ETH_ALEN], a[ETH_ALEN] = { 2, 1 }, b[ETH_ALEN] = { 2, 2 };
	static u16 shared_before[ARRAY_SIZE(shared)];
	static u32 rows_before[ARRAY_SIZE(rows)];
	static struct ieee80211_hw hw = { .conf.chandef.width = NL80211_CHAN_WIDTH_80 };
	static struct ieee80211_vif vif = { .addr = { 2, 0, 0, 0, 0, 3 } };
	static struct b43_bus_dev bus = { .core_rev = 42 };
	static struct b43_wl wl = { .hw = &hw, .vif = &vif };
	static struct b43_wldev dev = {
		.dev = &bus, .wl = &wl, .ktp = 0x1000,
		.fw.layout = { .new_kidx_api = true, .kidx_empty_zero = true,
			       .txbf = true, .keyidxblock = 0x100 },
		.phy.type = B43_PHYTYPE_AC, .txchain = 3,
	};
	static struct bcmn_device core = { .drvdata = &dev };
	unsigned int loads_after_failure, loads_after_stop;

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
	/* One station with its key, one that has no key here */
	b43_txbf_link(&dev, &vif, &stations[0],
		      keys[3].hw_key_idx - B43_NR_GROUP_KEYS);
	b43_txbf_link(&dev, &vif, &stations[1], B43_TXBF_NO_ROW);
	assert(txbf_slot(0) == 1 && txbf_slot(1) == 2);
	memcpy(shared_before, shared, sizeof(shared));
	memcpy(rows_before, rows, sizeof(rows));

	assert(restart_loads(&dev) == 1);
	assert(dev.status == B43_STAT_STARTED);
	assert(rows[3] == (u32)B43_AMT_F_KEY << 16);
	assert(keys[0].hw_key_idx == 1 && keys[2].hw_key_idx == 5);
	assert(keys[3].hw_key_idx == 6);
	assert(txbf_slot(0) == 1 && txbf_slot(1) == 2);
	assert(!memcmp(rows_before, rows, sizeof(rows)));
	assert(!memcmp(shared_before, shared, sizeof(shared)));
	assert(!warnings);

	/* A restart that fails, and one that waited behind it */
	init_err = -ENODEV;
	b43_chip_reset(&dev.restart_work);
	assert(!wl.current_dev && dev.status == B43_STAT_UNINIT);
	loads_after_failure = restart_loads(&dev);
	assert(loads_after_failure == 0);

	/* The unload after the failed restart */
	wl.hw_registered = true;
	b43_bcma_remove(&core);
	assert(hw_unregisters == 1);

	/* A restart that runs after b43_op_stop() */
	wl.current_dev = &dev;
	dev.status = B43_STAT_UNINIT;
	loads_after_stop = restart_loads(&dev);
	assert(loads_after_stop == 0);
	return 0;
}
