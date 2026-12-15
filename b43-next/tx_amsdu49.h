/* SPDX-License-Identifier: GPL-2.0 */
#ifndef B43_TX_AMSDU49_H_
#define B43_TX_AMSDU49_H_

/*
 * #22: whether mac80211 may add an MSDU of @len bytes to an A-MSDU that
 * already holds @subframes MSDUs. MSDUs below @min_bytes stay out. With
 * @max_count, an A-MSDU holds at most that many MSDUs; 0 sets no limit of
 * the driver (mac80211's max_tx_fragments and the peer still limit it).
 * min_bytes 0 lets TCP ACKs join. Kept free of b43.h so that test/unit can
 * include it.
 */
static inline bool b43_tx_amsdu_may_join(unsigned int len,
					 unsigned int min_bytes,
					 unsigned int subframes,
					 unsigned int max_count)
{
	if (len < min_bytes)
		return false;
	return !max_count || subframes < max_count;
}

#endif /* B43_TX_AMSDU49_H_ */
