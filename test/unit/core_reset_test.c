// SPDX-License-Identifier: GPL-2.0
/* Run the core reset of main.c (#215) against a core that comes out of reset
 * and against one that does not. The second must see no access after the test
 * of its state.
 */
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>

typedef uint32_t u32;
typedef uint16_t u16;

struct b43_phy_operations;
struct bus { int bus_type, chip_id; void *bdev; };
struct b43_wldev {
	struct bus *dev;
	void *wl;
	struct { const struct b43_phy_operations *ops; } phy;
};
struct b43_phy_operations { void (*switch_analog)(struct b43_wldev *dev, bool on); };

enum { B43_BUS_BCMA };
#define BCMN_CHIP_ID_BCM43142 43142
#define BCMN_IOCTL 0x408
#define BCMN_CLKCTLST 0x1e0
#define BCMN_CLKMODE_FAST 0
#define B43_BCMA_CLKCTLST_80211_PLL_REQ 1
#define B43_BCMA_CLKCTLST_PHY_PLL_REQ 2
#define B43_BCMA_CLKCTLST_80211_PLL_ST 4
#define B43_BCMA_CLKCTLST_PHY_PLL_ST 8
#define B43_BCMA_IOCTL_PHY_CLKEN 0x04
#define B43_BCMA_IOCTL_GMODE 0x2000
#define B43_BCMA_IOCTL_DAC 0x300
#define B43_MMIO_PSM_PHY_HDR 0x492
#define B43_PSM_HDR_MAC_PHY_CLOCK_EN 2
#define B43_SHM_HW 0
#define B43_MMIO_MACCTL 0x120
#define B43_MACCTL_GMODE 0x80000000u
#define B43_MACCTL_IHR_ENABLED 0x400
#define B43_MACCTL_AWAKE 0x04000000

static bool comes_up, enabled;
static unsigned int accesses, errors;
static u32 macctl;

#define b43err(...) (++errors)

static void b43_device_enable(struct b43_wldev *dev, u32 flags) { enabled = comes_up; }
static int b43_device_is_enabled(struct b43_wldev *dev) { return enabled; }
static bool b43_is_ac_core(struct b43_wldev *dev) { return true; }
static u32 bcmn_aread32(void *core, u16 reg) { accesses++; return 0; }
static void bcmn_awrite32(void *core, u16 reg, u32 val) { accesses++; }
static u32 bcmn_read32(void *core, u16 reg) { accesses++; return 0; }
static void bcmn_core_set_clockmode(void *core, int mode) { accesses++; }
static void bcmn_core_pll_ctl(void *core, u32 req, u32 st, bool on) { accesses++; }
static void b43_bcma_phy_reset(struct b43_wldev *dev) { accesses++; }
static void b43_bcm43142_phy_pll_ctl(struct b43_wldev *dev, bool on) { accesses++; }
static void b43_shm_write16(struct b43_wldev *dev, u16 r, u16 o, u16 v) { accesses++; }
static u32 b43_read32(struct b43_wldev *dev, u16 reg) { accesses++; return macctl; }
static void b43_macctl_write(struct b43_wldev *dev, u32 val) { accesses++; macctl = val; }
static void analog(struct b43_wldev *dev, bool on) { accesses++; }

#define CONFIG_B43_NEXT_BCMA
#include "core_reset.inc"

int main(void)
{
	static const struct b43_phy_operations ops = { .switch_analog = analog };
	struct bus bus = { .bus_type = B43_BUS_BCMA };
	struct b43_wldev dev = { .dev = &bus, .phy.ops = &ops };

	assert(b43_wireless_core_reset(&dev, true) == -EIO);
	assert(accesses == 0 && errors == 1 && macctl == 0);

	comes_up = true;
	assert(b43_wireless_core_reset(&dev, true) == 0);
	assert(accesses > 0 && errors == 1);
	assert(macctl == (B43_MACCTL_GMODE | B43_MACCTL_IHR_ENABLED | B43_MACCTL_AWAKE));
	return 0;
}
