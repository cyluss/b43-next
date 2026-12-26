// SPDX-License-Identifier: GPL-2.0
/* Run b43_beacon_irq() of beacon.c with and without a beacon and count the
 * uploads of a beacon template.
 */
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

typedef uint16_t u16;
typedef uint32_t u32;

enum {
	NL80211_IFTYPE_ADHOC,
	NL80211_IFTYPE_AP,
	NL80211_IFTYPE_MESH_POINT,
};

struct sk_buff {
	int len;
};

struct b43_tpl_layout {
	u16 bcn_base[2];
};

struct b43_wl {
	int if_type;
	struct sk_buff *current_beacon;
	bool beacon0_uploaded;
	bool beacon1_uploaded;
	bool beacon_templates_virgin;
};

struct b43_wldev {
	struct b43_wl *wl;
	u32 irq_mask;
	struct {
		struct {
			const struct b43_tpl_layout *tpl;
		} layout;
	} fw;
};

static u32 maccmd;
static unsigned int uploads;

#define unlikely(x) (x)
#define b43_is_mode(wl, type) ((wl)->if_type == (type))

static u32 b43_read32(struct b43_wldev *dev, u16 reg)
{
	assert(reg == B43_MMIO_MACCMD);
	return maccmd;
}

static void b43_write32(struct b43_wldev *dev, u16 reg, u32 val)
{
	assert(reg == B43_MMIO_MACCMD);
	maccmd = val;
}

static void b43_write_beacon_template(struct b43_wldev *dev, u16 ram_offset,
				      u16 shm_size_offset)
{
	uploads++;
}

#include "beacon_irq.inc"

int main(void)
{
	const struct b43_tpl_layout tpl = { .bcn_base = { 0x100, 0x200 } };
	struct sk_buff beacon = { .len = 100 };
	/* An AP after a restart: both templates are free and wait for data. */
	struct b43_wl wl = {
		.if_type = NL80211_IFTYPE_AP,
		.beacon_templates_virgin = true,
	};
	struct b43_wldev dev = {
		.wl = &wl,
		.irq_mask = B43_IRQ_BEACON,
		.fw.layout.tpl = &tpl,
	};

	/* The restart freed the beacon. */
	b43_beacon_irq(&dev);
	assert(uploads == 0);
	assert(wl.beacon_templates_virgin && !maccmd);

	/* The same state with a beacon: both templates are written. */
	wl.current_beacon = &beacon;
	b43_beacon_irq(&dev);
	assert(uploads == 2);
	assert(wl.beacon0_uploaded && wl.beacon1_uploaded);
	assert(maccmd == B43_MACCMD_BEACON0_VALID);
	return 0;
}
