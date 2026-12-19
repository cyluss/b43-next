// SPDX-License-Identifier: GPL-2.0
/* The sizes and offsets that fw.c reads from a firmware file (#263): the file
 * header and the records of the initial values. Each file is a buffer of its
 * exact size, so the address sanitizer faults a read past its end. The register
 * offsets and values are made up.
 */
#include "chip_length.h"

#define THIS_MODULE	NULL
#define modparam_fwpostfix	""

struct b43_request_fw_context {
	struct b43_wldev *dev;
	enum b43_firmware_file_type req_type;
	char errors[B43_NR_FWTYPES][128];
	char fwname[64];
	const struct firmware *blob;
};

static struct firmware file;
static unsigned int released, writes;
static u16 last_reg;
static u32 last_val;

static int request_firmware(const struct firmware **fw, const char *name, void *dev)
{
	*fw = &file;
	return 0;
}

static void release_firmware(const struct firmware *fw) { released++; }
static void b43_do_release_fw(struct b43_firmware_file *fw) { }
static void b43_fw_cb(const struct firmware *firmware, void *context) { }

#define request_firmware_nowait(...)	((void)b43_fw_cb, 0)
#define reinit_completion(c)		((void)(c))
#define wait_for_completion(c)		((void)(c))
#define pr_err(...)			do { } while (0)
#define b43_print_fw_helptext(...)	do { } while (0)

static void b43_write32(struct b43_wldev *dev, u16 reg, u32 val)
{
	writes++;
	last_reg = reg;
	last_val = val;
}

static void b43_write16(struct b43_wldev *dev, u16 reg, u16 val)
{
	b43_write32(dev, reg, val);
}

#include "fw_length.inc"

static struct bus_dev bus;
static struct b43_wldev wldev;

static void dev_init(void)
{
	memset(&wldev, 0, sizeof(wldev));
	wldev.dev = &bus;
	released = writes = errs = 0;
}

static int request(const void *data, size_t size)
{
	struct b43_request_fw_context ctx = { .dev = &wldev };
	struct b43_firmware_file fw = {};
	u8 *blob = malloc(size);
	int err;

	assert(blob);
	memcpy(blob, data, size);
	file = (struct firmware){ .size = size, .data = blob };
	dev_init();
	err = b43_do_request_fw(&ctx, "test", &fw, false);
	assert(released == (err != 0) && (fw.data == NULL) == (err != 0));
	assert((ctx.errors[0][0] != '\0') == (err != 0));
	free(blob);
	return err;
}

static void fw_header_size(void)
{
	static const u8 iv[8] = { B43_FW_TYPE_IV, 1 };

	assert(request(iv, 8) == 0);
	assert(request(iv, 7) == -EPROTO);
	assert(request(iv, 1) == -EPROTO);
}

static void fw_payload_size(void)
{
	u8 ucode[8 + 16] = { B43_FW_TYPE_UCODE, 1, 0, 0, 0, 0, 0, 16 };

	assert(request(ucode, 24) == 0);
	assert(request(ucode, 23) == -EPROTO);	/* cut */
	ucode[7] = 15;
	assert(request(ucode, 24) == -EPROTO);
	ucode[0] = B43_FW_TYPE_PCM;
	assert(request(ucode, 24) == -EPROTO);
	ucode[7] = 0;
	assert(request(ucode, 8) == 0);		/* the smallest */
}

/* The initial values in a file of @size bytes, @count in its header */
static int upload(u32 count, const void *records, size_t size)
{
	static const u8 hdr[8] = { B43_FW_TYPE_IV, 1 };
	struct firmware fw = { .size = sizeof(hdr) + size };
	u8 *blob = malloc(fw.size);
	int err, band_err;

	assert(blob);
	memcpy(blob, hdr, sizeof(hdr));
	((struct b43_fw_header *)blob)->size = cpu_to_be32(count);
	memcpy(blob + sizeof(hdr), records, size);
	fw.data = blob;
	dev_init();
	wldev.fw.initvals_band.data = &fw;
	band_err = b43_upload_initvals_band(&wldev);
	dev_init();
	wldev.fw.initvals.data = &fw;
	err = b43_upload_initvals(&wldev);
	assert(err == band_err && errs == (err != 0));
	free(blob);
	return err;
}

/* One 16-bit record and one 32-bit record */
static const u8 two[] = { 0x01, 0x20, 0xab, 0xcd, 0x81, 0x24, 0x01, 0x02, 0x03, 0x04 };

static void iv_records(void)
{
	assert(upload(0, two, 0) == 0 && !writes);
	assert(upload(1, two, 4) == 0);
	assert(writes == 1 && last_reg == 0x120 && last_val == 0xabcd);
	assert(upload(2, two, sizeof(two)) == 0);
	assert(writes == 2 && last_reg == 0x124 && last_val == 0x01020304);
}

/* More records in the header than in the file, and a file cut in an offset */
static void iv_count_past_file(void)
{
	assert(upload(3, two, sizeof(two)) == -EPROTO && writes == 2);
	assert(upload(0xffffffff, two, sizeof(two)) == -EPROTO && writes == 2);
	assert(upload(2, two, 5) == -EPROTO && writes == 1);
}

static void iv_value16_cut(void)
{
	assert(upload(1, two, 3) == -EPROTO && !writes);
	assert(upload(1, two, 2) == -EPROTO && !writes);
}

static void iv_value32_cut(void)
{
	assert(upload(2, two, sizeof(two) - 1) == -EPROTO && writes == 1);
	assert(upload(2, two, 4 + 2) == -EPROTO && writes == 1);
}

static void iv_offset(void)
{
	static const u8 last[] = { 0x0f, 0xfe, 0, 1 }, past[] = { 0x10, 0x00, 0, 1 };
	static const u8 last32[] = { 0x8f, 0xfc, 0, 0, 0, 1 }, past32[] = { 0x90, 0x00, 0, 0, 0, 1 };

	assert(upload(1, last, 4) == 0 && last_reg == 0xffe);
	assert(upload(1, past, 4) == -EPROTO && !writes);
	assert(upload(1, last32, 6) == 0 && last_reg == 0xffc);
	assert(upload(1, past32, 6) == -EPROTO && !writes);
}

/* Fewer records in the header than in the file */
static void iv_bytes_left(void)
{
	assert(upload(1, two, sizeof(two)) == -EPROTO && writes == 1);
	assert(upload(0, two, 1) == -EPROTO && !writes);
}

static const struct chip_length_test tests[] = {
	TEST(fw_header_size),
	TEST(fw_payload_size),
	TEST(iv_records),
	TEST(iv_count_past_file),
	TEST(iv_value16_cut),
	TEST(iv_value32_cut),
	TEST(iv_offset),
	TEST(iv_bytes_left),
};

int main(void)
{
	return chip_length_run(tests, ARRAY_SIZE(tests));
}
