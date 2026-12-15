/* SPDX-License-Identifier: GPL-2.0 */
#ifndef _STUB_CRYPTO_SHA2_H
#define _STUB_CRYPTO_SHA2_H

#include <linux/types.h>
#include <string.h>

#include "../../../sha256_impl.h"

#define SHA256_DIGEST_SIZE 32

/* A real digest: b43 checks the BCM43602 board files with it. */
static inline void sha256(const u8 *data, size_t len,
			  u8 out[SHA256_DIGEST_SIZE])
{
	b43_test_sha256(data, len, out);
}

#endif
