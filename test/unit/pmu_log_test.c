// SPDX-License-Identifier: GPL-2.0
/* Run bcmn_pmu_resources_init() of driver_chipcommon_pmu.c (#12) on a chip
 * without a resource table and on one with a table. The log names a written
 * mask only when the function writes it. The constants are made up.
 */
#include <assert.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

typedef uint32_t u32;
typedef uint16_t u16;

struct bcmn_bus { struct { u16 id; } chipinfo; };
struct core { struct bcmn_bus *bus; };
struct bcmn_drv_cc { struct core *core; };

enum { BCMN_CHIP_ID_BCM4313 = 1, BCMN_CHIP_ID_BCM43142, BCMN_CHIP_ID_BCM4352, BCMN_CHIP_ID_BCM4360 };
enum { BCMN_CC_PMU_MINRES_MSK = 1, BCMN_CC_PMU_MAXRES_MSK };
enum {
	BCMN_RES_4314_LPLDO_PU = 1, BCMN_RES_4314_PMU_SLEEP_DIS = 1, BCMN_RES_4314_PMU_BG_PU = 1,
	BCMN_RES_4314_CBUCK_LPOM_PU = 1, BCMN_RES_4314_CBUCK_PFM_PU = 1, BCMN_RES_4314_CLDO_PU = 1,
	BCMN_RES_4314_LPLDO2_LVM = 1, BCMN_RES_4314_WL_PMU_PU = 1, BCMN_RES_4314_LDO3P3_PU = 1,
	BCMN_RES_4314_OTP_PU = 1, BCMN_RES_4314_WL_PWRSW_PU = 1, BCMN_RES_4314_LQ_AVAIL = 1,
	BCMN_RES_4314_LOGIC_RET = 1, BCMN_RES_4314_MEM_SLEEP = 1, BCMN_RES_4314_MACPHY_RET = 1,
	BCMN_RES_4314_WL_CORE_READY = 1,
};

static char log_text[1024];
static unsigned int writes;

static void log_add(const char *fmt, ...)
{
	size_t n = strlen(log_text);
	va_list ap;

	va_start(ap, fmt);
	vsnprintf(log_text + n, sizeof(log_text) - n, fmt, ap);
	va_end(ap);
}

#define bcmn_info(bus, ...) log_add(__VA_ARGS__)
#define bcmn_debug(bus, ...) do { } while (0)

static u32 bcmn_pmu_read32(struct bcmn_drv_cc *cc, u16 reg) { return 0x1234; }
static void bcmn_pmu_write32(struct bcmn_drv_cc *cc, u16 reg, u32 val) { writes++; }
static u32 bcmn_pmu_4360_resources_init(struct bcmn_drv_cc *cc) { return 0x1ff; }
static void fsleep(unsigned long us) { }

#include "pmu_resources.inc"

static void run(u16 chip)
{
	struct bcmn_bus bus = { .chipinfo.id = chip };
	struct core core = { .bus = &bus };
	struct bcmn_drv_cc cc = { .core = &core };

	log_text[0] = '\0';
	writes = 0;
	bcmn_pmu_resources_init(&cc);
}

int main(void)
{
	run(0xaa52);
	assert(writes == 0 && !strstr(log_text, "writing") && strstr(log_text, "no write"));

	run(BCMN_CHIP_ID_BCM4360);
	assert(writes == 1 && strstr(log_text, "writing max=0x000001ff") && !strstr(log_text, "writing min"));

	run(BCMN_CHIP_ID_BCM4313);
	assert(writes == 2 && strstr(log_text, "writing min") && strstr(log_text, "writing max"));
	return 0;
}
