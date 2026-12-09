/* SPDX-License-Identifier: GPL-2.0 */
#ifndef _STUB_CRYPTO_SHA2_H
#define _STUB_CRYPTO_SHA2_H

#include <linux/types.h>
#include <string.h>

#define SHA256_DIGEST_SIZE 32

/* Not a real digest: the host harness never loads firmware files. */
static inline void sha256(const u8 *data __attribute__((unused)),
			  size_t len __attribute__((unused)),
			  u8 out[SHA256_DIGEST_SIZE])
{
	memset(out, 0, SHA256_DIGEST_SIZE);
}

#endif
