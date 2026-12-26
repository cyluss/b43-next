// SPDX-License-Identifier: GPL-2.0
/*
 * Run bcma-next's core reset and b43's enable callback against a model of the
 * agent registers. The callback must report a core that stays in reset.
 */
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>

typedef uint16_t u16;
typedef uint32_t u32;

struct bcmn_device {
	u32 ioctl, reset_ctl;
	bool stuck;
};

struct b43_bus_dev {
	struct bcmn_device *bdev;
};

static u32 bcmn_aread32(struct bcmn_device *core, u16 reg)
{
	if (reg == BCMN_IOCTL)
		return core->ioctl;
	return reg == BCMN_RESET_CTL ? core->reset_ctl : 0;
}

static void bcmn_awrite32(struct bcmn_device *core, u16 reg, u32 val)
{
	if (reg == BCMN_IOCTL)
		core->ioctl = val;
	else if (reg == BCMN_RESET_CTL && (val || !core->stuck))
		core->reset_ctl = val;
}

static bool bcmn_core_wait_value(struct bcmn_device *core, u16 reg, u32 mask,
				 u32 value, int timeout)
{
	return (bcmn_aread32(core, reg) & mask) == value;
}

static void udelay(unsigned long usecs) { }

#include "core_enable.inc"

int main(void)
{
	struct bcmn_device core = { .reset_ctl = BCMN_RESET_CTL_RESET };
	struct b43_bus_dev dev = { .bdev = &core };

	assert(b43_bus_bcma_device_enable(&dev, 4) == 0);
	assert(core.ioctl == (BCMN_IOCTL_CLK | 4) && !core.reset_ctl);

	core.stuck = true;
	assert(bcmn_core_enable(&core, 4) == 0);
	assert(b43_bus_bcma_device_enable(&dev, 4) == -EIO);
	return 0;
}
