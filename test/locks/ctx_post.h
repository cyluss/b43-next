/* SPDX-License-Identifier: GPL-2.0 */
/*
 * After the kernel headers: the lock calls of the driver tell clang what they
 * take and give back. For -fsyntax-only, so the functions are empty. The
 * marks are those of Linux 7.0, which older headers do not have.
 */
#include <linux/mutex.h>
#include <linux/spinlock.h>
#include <linux/cleanup.h>
#include <linux/skbuff.h>
#include <linux/workqueue.h>
#include <net/mac80211.h>

#undef __must_hold
#undef __guarded_by
#define __must_hold(...)	__attribute__((requires_capability(__VA_ARGS__)))
#define __guarded_by(...)	__attribute__((guarded_by(__VA_ARGS__)))
#define CTX_OFF			__attribute__((no_thread_safety_analysis))
#undef __no_context_analysis
#define __no_context_analysis	CTX_OFF

static inline void ctx_lock_m(struct mutex *l) __attribute__((acquire_capability(*l)));
static inline CTX_OFF void ctx_lock_m(struct mutex *l) { }
static inline void ctx_unlock_m(struct mutex *l) __attribute__((release_capability(*l)));
static inline CTX_OFF void ctx_unlock_m(struct mutex *l) { }
static inline void ctx_end_m(struct mutex *const *p) __attribute__((release_capability(**p)));
static inline CTX_OFF void ctx_end_m(struct mutex *const *p) { }
static inline void ctx_held_m(const struct mutex *l) __attribute__((assert_capability(*l)));
static inline CTX_OFF void ctx_held_m(const struct mutex *l) { }
static inline void ctx_lock_s(spinlock_t *l) __attribute__((acquire_capability(*l)));
static inline CTX_OFF void ctx_lock_s(spinlock_t *l) { }
static inline void ctx_unlock_s(spinlock_t *l) __attribute__((release_capability(*l)));
static inline CTX_OFF void ctx_unlock_s(spinlock_t *l) { }
static inline void ctx_end_s(spinlock_t *const *p) __attribute__((release_capability(**p)));
static inline CTX_OFF void ctx_end_s(spinlock_t *const *p) { }
static inline void ctx_held_s(const spinlock_t *l) __attribute__((assert_capability(*l)));
static inline CTX_OFF void ctx_held_s(const spinlock_t *l) { }

#undef mutex_lock
#undef mutex_unlock
#undef spin_lock_irqsave
#undef spin_unlock_irqrestore
#define mutex_lock(l)			ctx_lock_m(l)
#define mutex_unlock(l)			ctx_unlock_m(l)
#define spin_lock(l)			ctx_lock_s(l)
#define spin_unlock(l)			ctx_unlock_s(l)
#define spin_lock_irq(l)		ctx_lock_s(l)
#define spin_unlock_irq(l)		ctx_unlock_s(l)
#define spin_lock_irqsave(l, f)		do { (f) = 0; ctx_lock_s(l); } while (0)
#define spin_unlock_irqrestore(l, f)	do { (void)(f); ctx_unlock_s(l); } while (0)
#undef lockdep_assert_held
#define lockdep_assert_held(l)	_Generic((l), struct mutex *: ctx_held_m, spinlock_t *: ctx_held_s)(l)

#define CTX_CAT_(a, b)	a##b
#define CTX_CAT(a, b)	CTX_CAT_(a, b)
#define CTX_GUARD(type, s, l) \
	type *const CTX_CAT(ctx_g, __LINE__) __attribute__((cleanup(ctx_end_##s), unused)) = (l); \
	ctx_lock_##s(l)
#define CTX_SCOPED(type, s, l) \
	for (type *const ctx_s __attribute__((cleanup(ctx_end_##s), unused)) = (ctx_lock_##s(l), (l)), *ctx_once = ctx_s; \
	     ctx_once; ctx_once = NULL)
#undef guard
#undef scoped_guard
#define guard(name)			CTX_G_##name
#define scoped_guard(name, l)		CTX_S_##name(l)
#define CTX_G_mutex(l)			CTX_GUARD(struct mutex, m, l)
#define CTX_G_spinlock(l)		CTX_GUARD(spinlock_t, s, l)
#define CTX_G_spinlock_irq(l)		CTX_GUARD(spinlock_t, s, l)
#define CTX_G_spinlock_irqsave(l)	CTX_GUARD(spinlock_t, s, l)
#define CTX_S_mutex(l)			CTX_SCOPED(struct mutex, m, l)
#define CTX_S_spinlock_irqsave(l)	CTX_SCOPED(spinlock_t, s, l)
#define CTX_S_spinlock_irq(l)		CTX_SCOPED(spinlock_t, s, l)
