/* SPDX-License-Identifier: GPL-2.0
 * Stub linux/moduleparam.h: the harness has no module, a parameter keeps
 * its initial value.
 */
#ifndef _STUB_LINUX_MODULEPARAM_H
#define _STUB_LINUX_MODULEPARAM_H

#define module_param_named(name, value, type, perm) \
	static void *__stub_modparam_##name __attribute__((unused)) = &(value)
#define MODULE_PARM_DESC(name, desc) \
	static const char __stub_modparam_desc_##name[] __attribute__((unused)) = desc

#endif
