/*
 * Job-local stand-ins for Northstar platform symbols that the HND shared
 * code references, for a QEMU virt build without arch/arm/mach-brcm-hnd.
 * Types follow the DD-WRT r64764 definitions (board_ns.c, cache-l310.c,
 * gpio.c, nvram_linux.c).
 */
#include <linux/module.h>
#include <linux/spinlock.h>

/* 0: no address is treated as inside the ACP-coherent window, so the
 * OSL cache helpers always flush and invalidate. */
unsigned int ns_acp_win_size;
EXPORT_SYMBOL(ns_acp_win_size);

DEFINE_SPINLOCK(l2x0_reg_lock);
EXPORT_SYMBOL(l2x0_reg_lock);

/* nvramstubs.o has no nvram_match; no nvram value matches. */
int nvram_match(char *name, char *match)
{
	return 0;
}
EXPORT_SYMBOL(nvram_match);

/* board_ns.c: ctf_attach_t ctf_attach_fn = NULL. The router module reads
 * it as a function pointer and skips CTF when it is NULL. */
void *ctf_attach_fn;
EXPORT_SYMBOL(ctf_attach_fn);

/* linux_osl.h CTFPOOL API (built only with CONFIG_BCM_CTF). No pool:
 * init reports success with nothing allocated, add returns no buffer. */
struct osl_info;
int osl_ctfpool_init(struct osl_info *osh, unsigned int numobj, unsigned int size)
{
	return 0;
}
EXPORT_SYMBOL(osl_ctfpool_init);
void *osl_ctfpool_add(struct osl_info *osh)
{
	return NULL;
}
EXPORT_SYMBOL(osl_ctfpool_add);
void osl_ctfpool_replenish(struct osl_info *osh, unsigned int thresh)
{
}
EXPORT_SYMBOL(osl_ctfpool_replenish);
void osl_ctfpool_cleanup(struct osl_info *osh)
{
}
EXPORT_SYMBOL(osl_ctfpool_cleanup);

/* arch/arm/mm/flush.c defines this only with CONFIG_ARM_HEAVY_MB (outer
 * L2 cache sync). virt has no outer cache: a full barrier is enough. */
#ifndef CONFIG_ARM_HEAVY_MB
void arm_heavy_mb(void)
{
	dsb(sy);
}
EXPORT_SYMBOL(arm_heavy_mb);
#endif

/* DD-WRT board flags (int variables in gpio.c): no known board. */
int isdefault;
int isbuffalo;
int isbuffalowxr;
int isac68;
int isac66;
EXPORT_SYMBOL(isdefault);
EXPORT_SYMBOL(isbuffalo);
EXPORT_SYMBOL(isbuffalowxr);
EXPORT_SYMBOL(isac68);
EXPORT_SYMBOL(isac66);
