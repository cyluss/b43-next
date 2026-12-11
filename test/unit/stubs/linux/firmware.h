/* SPDX-License-Identifier: GPL-2.0 */
#ifndef _STUB_LINUX_FIRMWARE_H
#define _STUB_LINUX_FIRMWARE_H

#include <linux/types.h>
#include <linux/errno.h>
#include <stdio.h>
#include <stdlib.h>

struct device;

struct firmware {
	size_t size;
	const u8 *data;
};

/*
 * The board files b43 asks for (the BCM43602's two), from the directory
 * B43_FW_DIR names, with @name relative to it as under /lib/firmware. They
 * are never in the tree. Without B43_FW_DIR every request fails, and the run
 * says that it skipped the file.
 */
static inline int request_firmware(const struct firmware **fw,
				   const char *name,
				   struct device *dev __attribute__((unused)))
{
	const char *dir = getenv("B43_FW_DIR");
	struct firmware *f;
	char path[512];
	u8 *data;
	long len;
	FILE *fp;

	*fw = NULL;
	if (!dir || !*dir) {
		fprintf(stderr, "test: board files skipped: B43_FW_DIR is not set (%s)\n",
			name);
		return -ENOENT;
	}
	snprintf(path, sizeof(path), "%s/%s", dir, name);
	fp = fopen(path, "rb");
	if (!fp) {
		fprintf(stderr, "test: board file %s not in B43_FW_DIR\n", name);
		return -ENOENT;
	}
	fseek(fp, 0, SEEK_END);
	len = ftell(fp);
	rewind(fp);
	f = calloc(1, sizeof(*f));
	data = malloc(len > 0 ? len : 1);
	if (!f || !data || fread(data, 1, len, fp) != (size_t)len) {
		fclose(fp);
		free(f);
		free(data);
		return -EIO;
	}
	fclose(fp);
	f->size = len;
	f->data = data;
	*fw = f;
	return 0;
}

static inline void release_firmware(const struct firmware *fw)
{
	if (fw) {
		free((void *)fw->data);
		free((void *)fw);
	}
}

#endif
