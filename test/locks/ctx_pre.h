/* SPDX-License-Identifier: GPL-2.0 */
/* Before the kernel headers: the two lock types are capabilities for clang. */
struct __attribute__((capability("mutex"))) mutex;
struct __attribute__((capability("spinlock"))) spinlock;
