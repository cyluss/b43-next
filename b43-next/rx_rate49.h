/* SPDX-License-Identifier: GPL-2.0 */
#ifndef B43_RX_RATE49_H_
#define B43_RX_RATE49_H_

/*
 * #22: the rates of the data frames given to mac80211 since the last
 * "rxrate at=" line. Kept free of b43.h and mac80211 so that test/unit can
 * include it. The RX header gives no A-MPDU bit that this driver reads, so
 * there is no A-MPDU count here.
 */
enum b43_rx_rate49_kind {
	B43_RX_RATE49_LEGACY,
	B43_RX_RATE49_HT,
	B43_RX_RATE49_VHT,
};

struct b43_rx_rate49 {
	unsigned long ht_count;
	unsigned long vht_count;
	unsigned long legacy_count;
	unsigned long nss1_count;
	unsigned long nss2_count;
	unsigned long mcs_count[10];	/* HT: MCS of one stream (MCS % 8) */
	unsigned long mcs_bad_count;	/* MCS above 9 */
	unsigned long sgi_count;
	unsigned long bw20_count;
	unsigned long bw40_count;
	unsigned long bw80_count;	/* 80 MHz and wider */
};

/*
 * Count one frame. @mcs is the HT MCS (0-31) or the VHT MCS. @nss is the
 * VHT stream count; for HT the streams come from the MCS. @bw is 0, 1, 2
 * for 20, 40, 80 MHz and above. Legacy frames count only kind and bw.
 */
static inline void b43_rx_rate49_count(struct b43_rx_rate49 *r,
				       enum b43_rx_rate49_kind kind,
				       unsigned int mcs, unsigned int nss,
				       unsigned int bw, bool sgi)
{
	if (bw == 0)
		r->bw20_count++;
	else if (bw == 1)
		r->bw40_count++;
	else
		r->bw80_count++;
	if (kind == B43_RX_RATE49_LEGACY) {
		r->legacy_count++;
		return;
	}
	if (kind == B43_RX_RATE49_HT) {
		r->ht_count++;
		nss = mcs / 8 + 1;
		mcs %= 8;
	} else {
		r->vht_count++;
	}
	if (nss <= 1)
		r->nss1_count++;
	else
		r->nss2_count++;
	if (mcs < 10)
		r->mcs_count[mcs]++;
	else
		r->mcs_bad_count++;
	if (sgi)
		r->sgi_count++;
}

#endif /* B43_RX_RATE49_H_ */
