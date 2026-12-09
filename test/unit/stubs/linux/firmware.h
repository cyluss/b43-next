/* SPDX-License-Identifier: GPL-2.0 */
#ifndef _STUB_LINUX_FIRMWARE_H
#define _STUB_LINUX_FIRMWARE_H

#include <linux/types.h>
#include <linux/errno.h>

struct device;

struct firmware {
	size_t size;
	const u8 *data;
};

/* The host harness has no firmware files: every request fails. */
static inline int request_firmware(const struct firmware **fw,
				   const char *name __attribute__((unused)),
				   struct device *dev __attribute__((unused)))
{
	*fw = NULL;
	return -ENOENT;
}

static inline void release_firmware(const struct firmware *fw
				    __attribute__((unused)))
{
}

#endif
