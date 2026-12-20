// SPDX-License-Identifier: GPL-2.0-or-later
/*
 * The driver's phy_ac.c, with what only the harness needs and the static
 * helpers it reads:
 *
 *   - the RX-IQ estimator of rxiqcal_phy_ac.c, which takes the per-width RX
 *     gain fields from b43_phy_ac_rxgain_bw();
 *   - the PHY's share of three core writes the stock driver makes and b43
 *     does not: shm 0x00cc and 0x00ce of the BSS configuration and the
 *     probe-response PLCP of every template load (emit_core_bss_config()
 *     and the conf_tx passes in main.c). b43 leaves probe responses to
 *     mac80211, so its microcode never sends one from the template.
 */
#include "phy_ac.c"
#include "rxiqcal_phy_ac.c"
#include "test_harness.h"

/*
 * The board files are not public (#75). When one is missing, the harness
 * goes on with zero txgain and femtable tables so that op_init reaches
 * mode_init, tables_init and init_regs. A size or SHA-256 mismatch still
 * fails. The driver's attach is unchanged: the copy calls it
 * b43_phy_ac_43602_attach_board().
 */
static int b43_phy_ac_43602_attach(struct b43_wldev *dev)
{
	struct b43_phy_ac_43602 *t;
	int err, w;

	err = b43_phy_ac_43602_attach_board(dev);
	if (err != -ENOENT)
		return err;
	t = kzalloc(sizeof(*t), GFP_KERNEL);
	if (!t)
		return -ENOMEM;
	w = b43_phy_ac_43602_otp_word16(dev);
	t->otp_word16 = w < 0 ? 0 : w;
	fprintf(stderr, "test: board files missing: zero txgain and femtable, OTP word 0x10 = 0x%04x\n",
		t->otp_word16);
	dev->phy.ac->bcm43602 = t;
	return 0;
}

/*
 * shm 0x00cc as the BSS configuration writes it: the chain mask of the setup
 * site in bits 8:6 and the constant 0x0004; see b43_phy_ac_bss_cc_update().
 */
u16 b43_phy_ac_bss_cc(struct b43_wldev *dev)
{
	u16 pair[2];

	b43_phy_ac_chain_pair(dev, B43_PHY_AC_CHAIN_SETUP, dev->phy.ac->cal_width,
			      pair);
	return (u16)(pair[0] << 6 | 0x0004);
}

/* shm 0x00ce of the BSS configuration, at the setup site. */
u16 b43_phy_ac_bss_beacon_phyctl1(struct b43_wldev *dev)
{
	return b43_phy_ac_beacon_phyctl1(dev, B43_PHY_AC_CHAIN_SETUP);
}

/*
 * Probe response length plus FCS: a fixed part that grows with the width
 * (the HT/VHT elements), plus the SSID. The same length also sets 0x001e and
 * the BTL cells of the core's copy.
 */
static u16 b43_phy_ac_prb_rsp_len(enum nl80211_chan_width width,
				  unsigned int ssid_len)
{
	u16 fixed;

	switch (width) {
	case NL80211_CHAN_WIDTH_80:
		fixed = 279;
		break;
	case NL80211_CHAN_WIDTH_40:
		fixed = 278;
		break;
	default:
		fixed = 277;
		break;
	}
	return (u16)(fixed + ssid_len);
}

/*
 * Probe-response PLCP and its duration, for each of the eight OFDM rates,
 * with the arithmetic of brcms_c_compute_ofdm_plcp() and
 * brcms_c_calc_frame_time():
 *
 *   SIGNAL:   tmp = len << 5, plcp[0] = nibble_rate | (tmp & 0xff),
 *             plcp[1] = tmp >> 8, plcp[2] = tmp >> 16
 *   duration: 20 + ceil((len * 8 + 22) / NDBPS) * 4 + SIFS
 *
 * With len = 284 and SIFS = 16 this gives the 420, 292, 228, 164, 132, 100,
 * 84 and 80 us of cold01.
 *
 * @len is the probe response plus FCS. On hardware it should come from
 * B43_SHM_SH_PRTLEN (0x004a), where the core writes the template length
 * (0x0118 = 280 in the capture). The +1 per width doubling in
 * b43_phy_ac_prb_rsp_len() is unexplained: at 40 MHz the template measures
 * 284 bytes while SIGNAL says 285.
 */
static void b43_phy_ac_prb_rsp_plcp(struct b43_wldev *dev, u16 len)
{
	static const u16 ndbps[8] = { 24, 36, 48, 72, 96, 144, 192, 216 };
	unsigned int i;
	u32 tmp = (u32)(len & 0xfff) << 5;

	for (i = 0; i < ARRAY_SIZE(ndbps); i++) {
		u16 block = b43_rate_block(dev, b43_phy_ac_ofdm_rates[i]);
		u16 nsym = DIV_ROUND_UP(len * 8 + 22, ndbps[i]);
		u16 plcp01 = (u16)((b43_phy_ac_ofdm_slot(i) | (tmp & 0xff)) |
				   ((tmp >> 8 & 0xff) << 8));

		b43_shm_write16(dev, B43_SHM_SHARED,
				block + B43_AC_RT_PLCP, plcp01);
		b43_shm_write16(dev, B43_SHM_SHARED,
				block + B43_AC_RT_PLCP + 2,
				(u16)(tmp >> 16 & 0xff));
		b43_shm_write16(dev, B43_SHM_SHARED,
				block + B43_AC_RT_PLCP + 4,
				(u16)(20 + nsym * 4 + 16));
	}
}

/*
 * Self-test of the #229 arm (bcm43602_lut80): which SROM block the est_pwr
 * tables take. Returns the count of failures.
 */
static int b43_phy_ac_lut80_selftest(void)
{
	static const struct {
		bool on;
		enum nl80211_chan_width width;
		u16 freq;
		unsigned int block;
	} c[] = {
		{ false, NL80211_CHAN_WIDTH_80, 5180, 0 },
		{ true, NL80211_CHAN_WIDTH_20, 5180, 0 },
		{ true, NL80211_CHAN_WIDTH_40, 5190, 0 },
		{ true, NL80211_CHAN_WIDTH_80, 5180, 1 },
		{ true, NL80211_CHAN_WIDTH_80, 5210, 1 },
		{ true, NL80211_CHAN_WIDTH_80, 5240, 1 },
		{ true, NL80211_CHAN_WIDTH_80, 5260, 0 },
		{ true, NL80211_CHAN_WIDTH_80, 5530, 0 },
		{ true, NL80211_CHAN_WIDTH_80, 5720, 0 },
		{ true, NL80211_CHAN_WIDTH_80, 5745, 2 },
		{ true, NL80211_CHAN_WIDTH_80, 5775, 2 },
		{ true, NL80211_CHAN_WIDTH_80, 5805, 2 },
		{ true, NL80211_CHAN_WIDTH_80, 2437, 0 },
	};
	unsigned int i;
	int fails = 0;

	for (i = 0; i < ARRAY_SIZE(c); i++) {
		if (b43_phy_ac_est_pwr_bw80_block(c[i].on, c[i].width,
						  c[i].freq) != c[i].block) {
			fprintf(stderr, "capdiff: lut80 case %u FAIL\n", i);
			fails++;
		}
	}
	if (!getenv("AC_LUT80") && modparam_bcm43602_lut80) {
		fprintf(stderr, "capdiff: lut80 default not off FAIL\n");
		fails++;
	}
	return fails;
}

/*
 * Replay of #14: on SROM revision 12 the 5 GHz est_pwr table comes from the
 * rev 12 coefficients, on revision 11 it does not. The coefficients here are
 * made-up test patterns. Returns the count of failures.
 */
static int b43_phy_ac_est_pwr_r12_selftest(void)
{
	static struct ssbn_sprom sprom = {
		.revision = 12,
		.subband5gver = 5,
		.core_pwr_info[0].pa5ga_r12 = { 0x2000, 0x1800, 0x0100, 0x0040 },
	};
	struct b43_bus_dev bus = { .bus_sprom = &sprom };
	struct b43_phy_ac ac = { .cal_width = NL80211_CHAN_WIDTH_20 };
	struct b43_wldev dev = { .dev = &bus };
	const u16 *w = sprom.core_pwr_info[0].pa5ga_r12;
	u16 want[128], got[128];
	int fails = 0;

	dev.phy.ac = &ac;
	b43_phy_ac_est_pwr_lut_r12((s16)w[0], (s16)w[1], (s16)w[2], (s16)w[3],
				   b43_phy_ac_est_pwr_fit_r12(0), want);
	if (!b43_phy_ac_est_pwr_lut(&dev, 0, 0, 5180, got) ||
	    memcmp(got, want, sizeof(want))) {
		fprintf(stderr, "capdiff: est_pwr rev 12 FAIL\n");
		fails++;
	}
	sprom.revision = 11;
	if (b43_phy_ac_est_pwr_lut(&dev, 0, 0, 5180, got) ||
	    !memcmp(got, want, sizeof(want))) {
		fprintf(stderr, "capdiff: est_pwr rev 11 FAIL\n");
		fails++;
	}
	sprom.revision = 12;
	return fails;
}

/*
 * Self-test of the #142 arm (bcm43602_tpc80_macos). The parameter here is a
 * made-up test pattern, not a captured value. Off, or not core rev 49, or
 * not 80 MHz: the fields keep the driver's values. On: 0x0071 bits 7:0 and
 * 0x1641 bits 7:0 come from the parameter, 0x1641 bits 15:8 stay, and
 * 0x0070 bit 10 is clear. Returns the count of failures.
 */
static int b43_phy_ac_tpc80_selftest(void)
{
	static const struct {
		unsigned int param;
		u16 core_rev;
		enum nl80211_chan_width width;
		bool on;
	} gate[] = {
		{ 0, 49, NL80211_CHAN_WIDTH_80, false },
		{ 0xa55a, 49, NL80211_CHAN_WIDTH_80, true },
		{ 0xa55a, 49, NL80211_CHAN_WIDTH_40, false },
		{ 0xa55a, 49, NL80211_CHAN_WIDTH_20, false },
		{ 0xa55a, 42, NL80211_CHAN_WIDTH_80, false },
	};
	unsigned int i;
	int fails = 0;

	for (i = 0; i < ARRAY_SIZE(gate); i++) {
		if (b43_phy_ac_tpc80_on(gate[i].param, gate[i].core_rev,
					gate[i].width) != gate[i].on) {
			fprintf(stderr, "capdiff: tpc80 gate case %u FAIL\n", i);
			fails++;
		}
	}
	/* Off: the driver's fields, whatever the parameter. */
	if (b43_phy_ac_tpc80_target(0xa55a, false) != 0x00c8 ||
	    b43_phy_ac_tpc80_gain(0xa55a, false) != 0x7f18 ||
	    b43_phy_ac_tpc80_ctl_bit10(false) != 0x0400) {
		fprintf(stderr, "capdiff: tpc80 off FAIL\n");
		fails++;
	}
	/* On: the parameter's bytes, bits 15:8 of 0x1641 kept, bit 10 clear. */
	if (b43_phy_ac_tpc80_target(0xa55a, true) != 0x005a ||
	    b43_phy_ac_tpc80_gain(0xa55a, true) != 0x7fa5 ||
	    b43_phy_ac_tpc80_ctl_bit10(true) != 0) {
		fprintf(stderr, "capdiff: tpc80 on FAIL\n");
		fails++;
	}
	return fails;
}

/*
 * Self-test of the #148 arm (bcm43602_r08ec_macos). The parameters are
 * made-up test patterns, not captured values. Off (bit 3 clear), or not
 * chip 0xaa52 PHY rev 18: no write. On: bits 6:4 take bits 2:0 of the
 * parameter. Returns the count of failures.
 */
static int b43_phy_ac_r08ec_selftest(void)
{
	static const struct {
		unsigned int param;
		u16 chip;
		u8 rev;
		bool on;
	} gate[] = {
		{ 0, 0xaa52, 18, false },
		{ 0x7, 0xaa52, 18, false },
		{ 0x8, 0xaa52, 18, true },
		{ 0xd, 0xaa52, 18, true },
		{ 0xd, 0xaa52, 17, false },
		{ 0xd, 0x4360, 18, false },
	};
	unsigned int i;
	int fails = 0;

	for (i = 0; i < ARRAY_SIZE(gate); i++) {
		if (b43_phy_ac_r08ec_on(gate[i].param, gate[i].chip,
					gate[i].rev) != gate[i].on) {
			fprintf(stderr, "capdiff: r08ec gate case %u FAIL\n", i);
			fails++;
		}
	}
	if (b43_phy_ac_r08ec_field(0x8) != 0x0000 ||
	    b43_phy_ac_r08ec_field(0xd) != 0x0050 ||
	    b43_phy_ac_r08ec_field(0xf) != 0x0070 ||
	    (b43_phy_ac_r08ec_field(0xff) & ~B43_R08EC_FIELD_MASK) != 0) {
		fprintf(stderr, "capdiff: r08ec field FAIL\n");
		fails++;
	}
	return fails;
}

/*
 * Self-test of the #144 arm (bcm43602_r33_macos). The parameters are
 * made-up test patterns, not captured values. Off (bit 16 clear), or not
 * chip 0xaa52 PHY rev 18: the driver's field [15:12] and no other write.
 * On: field [15:12] and bits 8, 7:4, 0 come from the parameter, nothing
 * else. Returns the count of failures.
 */
static int b43_phy_ac_r33_selftest(void)
{
	static const struct {
		unsigned int param;
		u16 chip;
		u8 rev;
		bool on;
	} gate[] = {
		{ 0, 0xaa52, 18, false },
		{ 0xffff, 0xaa52, 18, false },
		{ 0x10000, 0xaa52, 18, true },
		{ 0x15a5a, 0xaa52, 18, true },
		{ 0x15a5a, 0xaa52, 17, false },
		{ 0x15a5a, 0x4360, 18, false },
	};
	unsigned int i;
	int fails = 0;

	for (i = 0; i < ARRAY_SIZE(gate); i++) {
		if (b43_phy_ac_r33_on(gate[i].param, gate[i].chip,
				      gate[i].rev) != gate[i].on) {
			fprintf(stderr, "capdiff: r33 gate case %u FAIL\n", i);
			fails++;
		}
	}
	if (b43_phy_ac_r33_hi(0x15a5a, false, 0x4000) != 0x4000 ||
	    b43_phy_ac_r33_hi(0x15a5a, true, 0x4000) != 0x5000 ||
	    b43_phy_ac_r33_hi(0x10000, true, 0x4000) != 0x0000) {
		fprintf(stderr, "capdiff: r33 hi FAIL\n");
		fails++;
	}
	if (b43_phy_ac_r33_lo(0x15a5a) != 0x0050 ||
	    b43_phy_ac_r33_lo(0x1ffff) != 0x01f1 ||
	    b43_phy_ac_r33_lo(0x1fe0e) != 0x0000) {
		fprintf(stderr, "capdiff: r33 lo FAIL\n");
		fails++;
	}
	return fails;
}

/*
 * Self-test of the #145 arm (bcm43602_clip_macos). The parameters are
 * made-up test patterns, not captured values. Off (bit 8 clear), or not
 * chip 0xaa52 PHY rev 18: the driver's clip mask. On: bits 4:3 from the
 * parameter, the other bits from the driver. Returns the count of failures.
 */
static int b43_phy_ac_clip_selftest(void)
{
	static const struct {
		unsigned int param;
		u16 chip;
		u8 rev;
		bool on;
	} gate[] = {
		{ 0, 0xaa52, 18, false },
		{ 0x00ff, 0xaa52, 18, false },
		{ 0x0100, 0xaa52, 18, true },
		{ 0x0118, 0xaa52, 18, true },
		{ 0x0118, 0xaa52, 17, false },
		{ 0x0118, 0x4360, 18, false },
	};
	unsigned int i;
	int fails = 0;

	for (i = 0; i < ARRAY_SIZE(gate); i++) {
		if (b43_phy_ac_clip_on(gate[i].param, gate[i].chip,
				       gate[i].rev) != gate[i].on) {
			fprintf(stderr, "capdiff: clip gate case %u FAIL\n", i);
			fails++;
		}
	}
	if (b43_phy_ac_clip_lo(0x01ff, false, 0x0055) != 0x0055 ||
	    b43_phy_ac_clip_lo(0x0100, true, 0x00ff) != 0x00e7 ||
	    b43_phy_ac_clip_lo(0x01e7, true, 0x0000) != 0x0000 ||
	    b43_phy_ac_clip_lo(0x0108, true, 0x0000) != 0x0008 ||
	    b43_phy_ac_clip_lo(0x0110, true, 0x0000) != 0x0010) {
		fprintf(stderr, "capdiff: clip lo FAIL\n");
		fails++;
	}
	return fails;
}

/*
 * Self-test of the #143 arm (bcm43602_lpf49_macos). The parameters are
 * made-up test patterns, not captured values. Off (bit 16 clear), or not
 * chip 0xaa52 PHY rev 18, or not 5 GHz 80 MHz: no extra write. On: the
 * written word is bits 15:0 of the parameter. The parameter starts at 0.
 * Returns the count of failures.
 */
static int b43_phy_ac_lpf49_selftest(void)
{
	static const struct {
		unsigned int param;
		u16 chip;
		u8 rev;
		enum nl80211_band band;
		enum nl80211_chan_width width;
		bool on;
	} gate[] = {
		{ 0, 0xaa52, 18, NL80211_BAND_5GHZ, NL80211_CHAN_WIDTH_80, false },
		{ 0xffff, 0xaa52, 18, NL80211_BAND_5GHZ, NL80211_CHAN_WIDTH_80, false },
		{ 0x10000, 0xaa52, 18, NL80211_BAND_5GHZ, NL80211_CHAN_WIDTH_80, true },
		{ 0x15a5a, 0xaa52, 18, NL80211_BAND_5GHZ, NL80211_CHAN_WIDTH_80, true },
		{ 0x15a5a, 0xaa52, 18, NL80211_BAND_5GHZ, NL80211_CHAN_WIDTH_40, false },
		{ 0x15a5a, 0xaa52, 18, NL80211_BAND_5GHZ, NL80211_CHAN_WIDTH_20, false },
		{ 0x15a5a, 0xaa52, 18, NL80211_BAND_2GHZ, NL80211_CHAN_WIDTH_80, false },
		{ 0x15a5a, 0xaa52, 17, NL80211_BAND_5GHZ, NL80211_CHAN_WIDTH_80, false },
		{ 0x15a5a, 0x4360, 18, NL80211_BAND_5GHZ, NL80211_CHAN_WIDTH_80, false },
	};
	unsigned int i;
	int fails = 0;

	for (i = 0; i < ARRAY_SIZE(gate); i++) {
		if (b43_phy_ac_afe_arm_on(gate[i].param, gate[i].chip, gate[i].rev,
					  gate[i].band, gate[i].width) != gate[i].on) {
			fprintf(stderr, "capdiff: lpf49 gate case %u FAIL\n", i);
			fails++;
		}
	}
	if (b43_phy_ac_lpf49_word(0x15a5a) != 0x5a5a ||
	    b43_phy_ac_lpf49_word(0x10000) != 0x0000) {
		fprintf(stderr, "capdiff: lpf49 word FAIL\n");
		fails++;
	}
	if (modparam_bcm43602_lpf49_macos != 0) {
		fprintf(stderr, "capdiff: lpf49 default not off FAIL\n");
		fails++;
	}
	return fails;
}

/*
 * Self-test of the second #143 arm (bcm43602_afe728_macos). The parameters
 * are made-up test patterns, not captured values. It has the gate of the
 * bcm43602_lpf49_macos arm. Off: the driver's field. On: bits 13:11 of the
 * parameter and nothing else. The parameter starts at 0. Returns the count
 * of failures.
 */
static int b43_phy_ac_afe728_selftest(void)
{
	static const struct {
		unsigned int param;
		u16 chip;
		u8 rev;
		enum nl80211_band band;
		enum nl80211_chan_width width;
		u16 want;
	} field[] = {
		{ 0, 0xaa52, 18, NL80211_BAND_5GHZ, NL80211_CHAN_WIDTH_80, 0x2000 },
		{ 0x1000, 0xaa52, 18, NL80211_BAND_5GHZ, NL80211_CHAN_WIDTH_80, 0x2000 },
		{ 0x11000, 0xaa52, 18, NL80211_BAND_5GHZ, NL80211_CHAN_WIDTH_80, 0x1000 },
		{ 0x10000, 0xaa52, 18, NL80211_BAND_5GHZ, NL80211_CHAN_WIDTH_80, 0x0000 },
		{ 0x1d7ff, 0xaa52, 18, NL80211_BAND_5GHZ, NL80211_CHAN_WIDTH_80, 0x1000 },
		{ 0x11000, 0xaa52, 18, NL80211_BAND_5GHZ, NL80211_CHAN_WIDTH_40, 0x2000 },
		{ 0x11000, 0xaa52, 18, NL80211_BAND_5GHZ, NL80211_CHAN_WIDTH_20, 0x2000 },
		{ 0x11000, 0xaa52, 18, NL80211_BAND_2GHZ, NL80211_CHAN_WIDTH_80, 0x2000 },
		{ 0x11000, 0xaa52, 17, NL80211_BAND_5GHZ, NL80211_CHAN_WIDTH_80, 0x2000 },
		{ 0x11000, 0x4360, 18, NL80211_BAND_5GHZ, NL80211_CHAN_WIDTH_80, 0x2000 },
	};
	unsigned int i;
	int fails = 0;

	for (i = 0; i < ARRAY_SIZE(field); i++) {
		bool on = b43_phy_ac_afe_arm_on(field[i].param, field[i].chip,
						field[i].rev, field[i].band,
						field[i].width);

		if (b43_phy_ac_afe728_field(field[i].param, on, 0x2000) != field[i].want) {
			fprintf(stderr, "capdiff: afe728 case %u FAIL\n", i);
			fails++;
		}
	}
	if (modparam_bcm43602_afe728_macos != 0) {
		fprintf(stderr, "capdiff: afe728 default not off FAIL\n");
		fails++;
	}
	return fails;
}

/*
 * Self-test of the #163 arm (bcm43602_pwrdet_reset_macos). Off (bit 0
 * clear), or not chip 0xaa52 PHY rev 18: the block does not run. On: it
 * runs. In a build without B43_PWRDET_RESET_MACOS_DEFAULT the parameter
 * starts at 0 (off). Returns the count of failures.
 */
static int b43_phy_ac_pwrdet_reset_selftest(void)
{
	static const struct {
		unsigned int param;
		u16 chip;
		u8 rev;
		bool on;
	} gate[] = {
		{ 0, 0xaa52, 18, false },
		{ 0xfffe, 0xaa52, 18, false },
		{ 1, 0xaa52, 18, true },
		{ 0xffff, 0xaa52, 18, true },
		{ 1, 0xaa52, 17, false },
		{ 1, 0xaa52, 1, false },
		{ 1, 0x4360, 18, false },
	};
	unsigned int i;
	int fails = 0;

	for (i = 0; i < ARRAY_SIZE(gate); i++) {
		if (b43_phy_ac_pwrdet_reset_on(gate[i].param, gate[i].chip,
					       gate[i].rev) != gate[i].on) {
			fprintf(stderr, "capdiff: pwrdet_reset gate case %u FAIL\n", i);
			fails++;
		}
	}
#if B43_PWRDET_RESET_MACOS_DEFAULT == 0
	if (modparam_bcm43602_pwrdet_reset_macos != 0) {
		fprintf(stderr, "capdiff: pwrdet_reset default not off FAIL\n");
		fails++;
	}
#endif
	return fails;
}

/*
 * Self-test of the #294 arm (bcm43602_txcal_rfctl_macos). Off (bit 0 clear),
 * or not chip 0xaa52 PHY rev 18: every entry of b43_phy_ac_b2j_ops. On: all
 * but the four writes of 0x?727 and 0x?73c that macOS does not make, and no
 * other entry writes those bits. Returns the count of failures.
 */
static int b43_phy_ac_txcal_rfctl_selftest(void)
{
	static const struct {
		unsigned int param;
		u16 chip;
		u8 rev;
		bool on;
	} gate[] = {
		{ 0, 0xaa52, 18, false },
		{ 0xfffe, 0xaa52, 18, false },
		{ 1, 0xaa52, 18, true },
		{ 0xffff, 0xaa52, 18, true },
		{ 1, 0xaa52, 17, false },
		{ 1, 0xaa52, 1, false },
		{ 1, 0x4360, 18, false },
	};
	static const struct {
		u16 reg, mask;
	} left_out[] = {
		{ 0x0727, 0x0002 }, { 0x073c, 0x000e },
		{ 0x0727, 0x0001 }, { 0x073c, 0x0001 },
	};
	const unsigned int all = ARRAY_SIZE(b43_phy_ac_b2j_ops);
	unsigned int n = b43_phy_ac_txcal_rfctl_count(all, true);
	unsigned int i;
	int fails = 0;

	for (i = 0; i < ARRAY_SIZE(gate); i++) {
		if (b43_phy_ac_txcal_rfctl_on(gate[i].param, gate[i].chip,
					      gate[i].rev) != gate[i].on) {
			fprintf(stderr, "capdiff: txcal_rfctl gate case %u FAIL\n", i);
			fails++;
		}
	}
	if (b43_phy_ac_txcal_rfctl_count(all, false) != all ||
	    n + ARRAY_SIZE(left_out) != all) {
		fprintf(stderr, "capdiff: txcal_rfctl count FAIL\n");
		return fails + 1;
	}
	for (i = 0; i < ARRAY_SIZE(left_out); i++) {
		if (b43_phy_ac_b2j_ops[n + i].reg_off != left_out[i].reg ||
		    b43_phy_ac_b2j_ops[n + i].mask_bits != left_out[i].mask) {
			fprintf(stderr, "capdiff: txcal_rfctl entry %u FAIL\n", i);
			fails++;
		}
	}
	for (i = 0; i < n; i++) {
		u16 reg = b43_phy_ac_b2j_ops[i].reg_off;
		u16 mask = b43_phy_ac_b2j_ops[i].mask_bits;

		if ((reg == 0x0727 && (!mask || mask & 0x0003)) ||
		    (reg == 0x073c && (!mask || mask & 0x000f))) {
			fprintf(stderr, "capdiff: txcal_rfctl kept entry %u FAIL\n", i);
			fails++;
		}
	}
#if B43_TXCAL_RFCTL_MACOS_DEFAULT == 0
	if (modparam_bcm43602_txcal_rfctl_macos != 0) {
		fprintf(stderr, "capdiff: txcal_rfctl default not off FAIL\n");
		fails++;
	}
#endif
	return fails;
}

/*
 * Self-test of the #300 arm (bcm43602_idle_tssi_macos). Off (bit 0 clear), or
 * not chip 0xaa52 PHY rev 18 on 5 GHz: the measured index of every core. On:
 * the macOS index of cores 0 to 2, and the measured one for any other core.
 * Returns the count of failures.
 */
static int b43_phy_ac_idle_tssi_macos_selftest(void)
{
	static const struct {
		unsigned int param;
		u16 chip;
		u8 rev;
		bool band_5g;
		bool on;
	} gate[] = {
		{ 0, 0xaa52, 18, true, false },
		{ 0xfffe, 0xaa52, 18, true, false },
		{ 1, 0xaa52, 18, true, true },
		{ 0xffff, 0xaa52, 18, true, true },
		{ 1, 0xaa52, 18, false, false },
		{ 1, 0xaa52, 17, true, false },
		{ 1, 0x4360, 18, true, false },
	};
	static const u16 macos[] = { 0x0249, 0x0254, 0x024c };
	const u16 measured = 0x03a0;
	unsigned int i, core;
	int fails = 0;

	for (i = 0; i < ARRAY_SIZE(gate); i++) {
		for (core = 0; core < 4; core++) {
			u16 got = b43_phy_ac_idle_tssi_macos_index(
				gate[i].param, gate[i].chip, gate[i].rev,
				gate[i].band_5g, core, measured);
			u16 want = gate[i].on && core < ARRAY_SIZE(macos) ?
					   macos[core] :
					   measured;

			if (got != want) {
				fprintf(stderr,
					"capdiff: idle_tssi_macos case %u core %u FAIL\n",
					i, core);
				fails++;
			}
		}
	}
	if (modparam_bcm43602_idle_tssi_macos != 0) {
		fprintf(stderr,
			"capdiff: idle_tssi_macos default not off FAIL\n");
		fails++;
	}
	return fails;
}

/* Reads up to @size words from W1,W2,... in the environment. Returns the count. */
static unsigned int b43_test_env_words(const char *name, ushort *words,
				       unsigned int size)
{
	const char *p = getenv(name);
	unsigned int n = 0;
	char *end;

	while (p && *p && n < size) {
		words[n++] = (u16)strtoul(p, &end, 0);
		p = *end == ',' ? end + 1 : NULL;
	}
	return n;
}

/*
 * These set the parameters of the #166, #167 and #175 to #179 arms
 * before
 * main(), as the module load line does. run_trace_match.py --ana-reset,
 * --reg-reset, --r176, --chan-setup, --radio-3c, --radio-65d, --reset-init
 * and --phy0020 give them. AC_LUT80=1 (--lut80) turns the #229 arm on.
 * Unset: the arm stays off.
 */
__attribute__((constructor)) static void b43_test_array_params_env(void)
{
	ushort word;

	if (b43_test_env_words("AC_RADIO_INIT_3C", &word, 1))
		modparam_bcm43602_radio_init_3c = word;
	if (b43_test_env_words("AC_TXPWR_RADIO_65D", &word, 1))
		modparam_bcm43602_txpwr_radio_65d = word;
	if (b43_test_env_words("AC_RESET_INIT_MACOS", &word, 1))
		modparam_bcm43602_reset_init_macos = word;
	if (b43_test_env_words("AC_PHY0020_MACOS", &word, 1))
		modparam_bcm43602_phy0020_macos = word;
	if (b43_test_env_words("AC_LUT80", &word, 1))
		modparam_bcm43602_lut80 = word;
	modparam_bcm43602_ana_reset_macos_count =
		b43_test_env_words("AC_ANA_RESET_MACOS",
				   modparam_bcm43602_ana_reset_macos,
				   ARRAY_SIZE(modparam_bcm43602_ana_reset_macos));
	modparam_bcm43602_reg_reset_macos_count =
		b43_test_env_words("AC_REG_RESET_MACOS",
				   modparam_bcm43602_reg_reset_macos,
				   ARRAY_SIZE(modparam_bcm43602_reg_reset_macos));
	modparam_bcm43602_r176_macos_count =
		b43_test_env_words("AC_R176_MACOS",
				   modparam_bcm43602_r176_macos,
				   ARRAY_SIZE(modparam_bcm43602_r176_macos));
	modparam_bcm43602_chan_setup_macos_count =
		b43_test_env_words("AC_CHAN_SETUP_MACOS",
				   modparam_bcm43602_chan_setup_macos,
				   ARRAY_SIZE(modparam_bcm43602_chan_setup_macos));
}

/*
 * Self-test of the #175 arm (bcm43602_ana_reset_macos). The counts are
 * made-up test patterns. Fewer than 18 words, or not chip 0xaa52 PHY rev 18,
 * or not 5 GHz 80 MHz: no write. The table has 18 writes to 13 registers.
 * Without AC_ANA_RESET_MACOS the parameter has no words (off). Returns the
 * count of failures.
 */
static int b43_phy_ac_ana_reset_selftest(void)
{
	static const struct {
		unsigned int count;
		u16 chip;
		u8 rev;
		enum nl80211_band band;
		enum nl80211_chan_width width;
		bool on;
	} gate[] = {
		{ 0, 0xaa52, 18, NL80211_BAND_5GHZ, NL80211_CHAN_WIDTH_80, false },
		{ 1, 0xaa52, 18, NL80211_BAND_5GHZ, NL80211_CHAN_WIDTH_80, false },
		{ 17, 0xaa52, 18, NL80211_BAND_5GHZ, NL80211_CHAN_WIDTH_80, false },
		{ 18, 0xaa52, 18, NL80211_BAND_5GHZ, NL80211_CHAN_WIDTH_80, true },
		{ 18, 0xaa52, 18, NL80211_BAND_5GHZ, NL80211_CHAN_WIDTH_40, false },
		{ 18, 0xaa52, 18, NL80211_BAND_5GHZ, NL80211_CHAN_WIDTH_20, false },
		{ 18, 0xaa52, 18, NL80211_BAND_2GHZ, NL80211_CHAN_WIDTH_80, false },
		{ 18, 0xaa52, 17, NL80211_BAND_5GHZ, NL80211_CHAN_WIDTH_80, false },
		{ 18, 0x4360, 18, NL80211_BAND_5GHZ, NL80211_CHAN_WIDTH_80, false },
	};
	unsigned int i, j, regs = 0;
	int fails = 0;

	for (i = 0; i < ARRAY_SIZE(gate); i++) {
		if (b43_phy_ac_ana_reset_on(gate[i].count, gate[i].chip, gate[i].rev,
					    gate[i].band, gate[i].width) != gate[i].on) {
			fprintf(stderr, "capdiff: ana_reset gate case %u FAIL\n", i);
			fails++;
		}
	}
	for (i = 0; i < ARRAY_SIZE(b43_phy_ac_ana_reset_regs); i++) {
		for (j = 0; j < i; j++)
			if (b43_phy_ac_ana_reset_regs[j] == b43_phy_ac_ana_reset_regs[i])
				break;
		regs += j == i;
	}
	if (ARRAY_SIZE(b43_phy_ac_ana_reset_regs) != 18 || regs != 13) {
		fprintf(stderr, "capdiff: ana_reset table FAIL\n");
		fails++;
	}
	if (!getenv("AC_ANA_RESET_MACOS") && modparam_bcm43602_ana_reset_macos_count != 0) {
		fprintf(stderr, "capdiff: ana_reset default not off FAIL\n");
		fails++;
	}
	return fails;
}

/*
 * Self-test of the #176 arms (bcm43602_reg_reset_macos, bcm43602_r176_macos).
 * The counts and words are made-up test patterns. Fewer words than the
 * parameter has, or not chip 0xaa52 PHY rev 18: no access. Each register of
 * the block has a word, the first arm leaves the two bits of the second arm
 * alone, and the second arm sets one bit at a time. Without the environment
 * words the parameters have no words (off). Returns the count of failures.
 */
static int b43_phy_ac_reg_reset_selftest(void)
{
	static const struct {
		unsigned int count;
		unsigned int want;
		u16 chip;
		u8 rev;
		bool on;
	} gate[] = {
		{ 0, 10, 0xaa52, 18, false },
		{ 1, 10, 0xaa52, 18, false },
		{ 9, 10, 0xaa52, 18, false },
		{ 10, 10, 0xaa52, 18, true },
		{ 10, 10, 0xaa52, 17, false },
		{ 10, 10, 0xaa52, 1, false },
		{ 10, 10, 0x4360, 18, false },
		{ 0, 2, 0xaa52, 18, false },
		{ 1, 2, 0xaa52, 18, false },
		{ 2, 2, 0xaa52, 18, true },
		{ 2, 2, 0xaa52, 17, false },
		{ 2, 2, 0x4360, 18, false },
	};
	static const ushort words[2] = { 0xffdf, 0x0020 };
	unsigned int i, j, found = 0;
	int fails = 0;

	for (i = 0; i < ARRAY_SIZE(gate); i++) {
		if (b43_phy_ac_reg_reset_on(gate[i].count, gate[i].want, gate[i].chip,
					    gate[i].rev) != gate[i].on) {
			fprintf(stderr, "capdiff: reg_reset gate case %u FAIL\n", i);
			fails++;
		}
	}
	for (i = 0; i < ARRAY_SIZE(b43_phy_ac_reg_reset_block); i++)
		for (j = 0; j < ARRAY_SIZE(b43_phy_ac_reg_reset_regs); j++)
			found += b43_phy_ac_reg_reset_regs[j] == b43_phy_ac_reg_reset_block[i];
	if (ARRAY_SIZE(b43_phy_ac_reg_reset_regs) != 10 ||
	    ARRAY_SIZE(b43_phy_ac_reg_reset_block) != 19 || found != 19) {
		fprintf(stderr, "capdiff: reg_reset table FAIL\n");
		fails++;
	}
	if (b43_phy_ac_reg_reset_bits(0x0176) != 0xffdd ||
	    b43_phy_ac_reg_reset_bits(0x0836) != 0xffff) {
		fprintf(stderr, "capdiff: reg_reset bits FAIL\n");
		fails++;
	}
	if (b43_phy_ac_r176_set(words, B43_R176_BAND_BIT, false) != 0x0002 ||
	    b43_phy_ac_r176_set(words, B43_R176_BAND_BIT, true) != 0x0000 ||
	    b43_phy_ac_r176_set(words, B43_R176_WIDTH_BIT, false) != 0x0000 ||
	    b43_phy_ac_r176_set(words, B43_R176_WIDTH_BIT, true) != 0x0020) {
		fprintf(stderr, "capdiff: r176 set FAIL\n");
		fails++;
	}
	if ((!getenv("AC_REG_RESET_MACOS") && modparam_bcm43602_reg_reset_macos_count != 0) ||
	    (!getenv("AC_R176_MACOS") && modparam_bcm43602_r176_macos_count != 0)) {
		fprintf(stderr, "capdiff: reg_reset default not off FAIL\n");
		fails++;
	}
	return fails;
}

/*
 * Self-test of the #177 arm (bcm43602_chan_setup_macos). The counts and group
 * bits are made-up test patterns. Fewer than 9 elements, or the bit of the
 * group clear, or not chip 0xaa52 PHY rev 18: no access. Each group has its
 * own bit, and each width has its own 0x0d32 word. Without AC_CHAN_SETUP_MACOS
 * the parameter has no elements (off). Returns the count of failures.
 */
static int b43_phy_ac_chan_setup_selftest(void)
{
	static const struct {
		unsigned int count;
		u16 groups;
		u16 group;
		u16 chip;
		u8 rev;
		bool on;
	} gate[] = {
		{ 0, 7, B43_CHSET_AFE, 0xaa52, 18, false },
		{ 1, 7, B43_CHSET_AFE, 0xaa52, 18, false },
		{ 8, 7, B43_CHSET_FARROW, 0xaa52, 18, false },
		{ 9, 0, B43_CHSET_AFE, 0xaa52, 18, false },
		{ 9, 1, B43_CHSET_AFE, 0xaa52, 18, true },
		{ 9, 1, B43_CHSET_TABLE, 0xaa52, 18, false },
		{ 9, 1, B43_CHSET_FARROW, 0xaa52, 18, false },
		{ 9, 2, B43_CHSET_AFE, 0xaa52, 18, false },
		{ 9, 2, B43_CHSET_TABLE, 0xaa52, 18, true },
		{ 9, 2, B43_CHSET_FARROW, 0xaa52, 18, false },
		{ 9, 4, B43_CHSET_AFE, 0xaa52, 18, false },
		{ 9, 4, B43_CHSET_TABLE, 0xaa52, 18, false },
		{ 9, 4, B43_CHSET_FARROW, 0xaa52, 18, true },
		{ 9, 7, B43_CHSET_FARROW, 0xaa52, 17, false },
		{ 9, 7, B43_CHSET_TABLE, 0xaa52, 1, false },
		{ 9, 7, B43_CHSET_AFE, 0x4360, 18, false },
	};
	unsigned int i;
	int fails = 0;

	for (i = 0; i < ARRAY_SIZE(gate); i++) {
		if (b43_phy_ac_chan_setup_on(gate[i].count, gate[i].groups, gate[i].group,
					     gate[i].chip, gate[i].rev) != gate[i].on) {
			fprintf(stderr, "capdiff: chan_setup gate case %u FAIL\n", i);
			fails++;
		}
	}
	if (ARRAY_SIZE(modparam_bcm43602_chan_setup_macos) != 9 ||
	    b43_phy_ac_chan_setup_0d32(NL80211_CHAN_WIDTH_20) != B43_CHSET_W_0D32_20 ||
	    b43_phy_ac_chan_setup_0d32(NL80211_CHAN_WIDTH_40) != B43_CHSET_W_0D32_40 ||
	    b43_phy_ac_chan_setup_0d32(NL80211_CHAN_WIDTH_80) != B43_CHSET_W_0D32_80) {
		fprintf(stderr, "capdiff: chan_setup words FAIL\n");
		fails++;
	}
	if (!getenv("AC_CHAN_SETUP_MACOS") && modparam_bcm43602_chan_setup_macos_count != 0) {
		fprintf(stderr, "capdiff: chan_setup default not off FAIL\n");
		fails++;
	}
	return fails;
}

/*
 * Self-test of the #178 arm (bcm43602_radio_init_3c). Off (bit 0 clear), or
 * not chip 0xaa52 PHY rev 18: no write. In a build without B43_ARM_96E and
 * without AC_RADIO_INIT_3C the parameter starts at 0 (off). Returns the count
 * of failures.
 */
static int b43_phy_ac_radio_init_3c_selftest(void)
{
	static const struct {
		unsigned int param;
		u16 chip;
		u8 rev;
		bool on;
	} gate[] = {
		{ 0, 0xaa52, 18, false },
		{ 0xfffe, 0xaa52, 18, false },
		{ 1, 0xaa52, 18, true },
		{ 1, 0xaa52, 17, false },
		{ 1, 0xaa52, 1, false },
		{ 1, 0x4360, 18, false },
	};
	unsigned int i;
	int fails = 0;

	for (i = 0; i < ARRAY_SIZE(gate); i++) {
		if (b43_phy_ac_radio_init_3c_on(gate[i].param, gate[i].chip,
						gate[i].rev) != gate[i].on) {
			fprintf(stderr, "capdiff: radio_init_3c gate case %u FAIL\n", i);
			fails++;
		}
	}
	if (!getenv("AC_RADIO_INIT_3C") &&
	    modparam_bcm43602_radio_init_3c != B43_RADIO_INIT_3C_DEFAULT) {
		fprintf(stderr, "capdiff: radio_init_3c default FAIL\n");
		fails++;
	}
	return fails;
}

/*
 * Self-test of the #179 arm (bcm43602_txpwr_radio_65d). Off (bit 0 clear), or
 * not chip 0xaa52 PHY rev 18, or 5 GHz: no write. Without AC_TXPWR_RADIO_65D
 * the parameter starts at 0 (off). Returns the count of failures.
 */
static int b43_phy_ac_txpwr_radio_65d_selftest(void)
{
	static const struct {
		unsigned int param;
		u16 chip;
		u8 rev;
		enum nl80211_band band;
		bool on;
	} gate[] = {
		{ 0, 0xaa52, 18, NL80211_BAND_2GHZ, false },
		{ 0xfffe, 0xaa52, 18, NL80211_BAND_2GHZ, false },
		{ 1, 0xaa52, 18, NL80211_BAND_2GHZ, true },
		{ 1, 0xaa52, 18, NL80211_BAND_5GHZ, false },
		{ 1, 0xaa52, 1, NL80211_BAND_2GHZ, false },
		{ 1, 0x4360, 18, NL80211_BAND_2GHZ, false },
	};
	unsigned int i;
	int fails = 0;

	for (i = 0; i < ARRAY_SIZE(gate); i++) {
		if (b43_phy_ac_txpwr_radio_65d_on(gate[i].param, gate[i].chip,
						  gate[i].rev, gate[i].band) != gate[i].on) {
			fprintf(stderr, "capdiff: txpwr_radio_65d gate case %u FAIL\n", i);
			fails++;
		}
	}
	if (!getenv("AC_TXPWR_RADIO_65D") && modparam_bcm43602_txpwr_radio_65d != 0) {
		fprintf(stderr, "capdiff: txpwr_radio_65d default not off FAIL\n");
		fails++;
	}
	return fails;
}

/*
 * Self-test of the #166 arm (bcm43602_reset_init_macos). PHY rev 1 always runs
 * the 0x0026 write. Else only bit 0 on chip 0xaa52 PHY rev 18 does. Without
 * AC_RESET_INIT_MACOS the parameter starts at 0 (off). Returns the count of
 * failures.
 */
static int b43_phy_ac_reset_init_selftest(void)
{
	static const struct {
		unsigned int param;
		u16 chip;
		u8 rev;
		bool on;
	} gate[] = {
		{ 0, 0xaa52, 18, false },
		{ 0xfffe, 0xaa52, 18, false },
		{ 1, 0xaa52, 18, true },
		{ 1, 0x4360, 18, false },
		{ 1, 0xaa52, 3, false },
		{ 0, 0x4360, 1, true },
		{ 1, 0x4360, 1, true },
	};
	unsigned int i;
	int fails = 0;

	for (i = 0; i < ARRAY_SIZE(gate); i++) {
		if (b43_phy_ac_reset_init_on(gate[i].param, gate[i].chip,
					     gate[i].rev) != gate[i].on) {
			fprintf(stderr, "capdiff: reset_init gate case %u FAIL\n", i);
			fails++;
		}
	}
	if (!getenv("AC_RESET_INIT_MACOS") && modparam_bcm43602_reset_init_macos != 0) {
		fprintf(stderr, "capdiff: reset_init default not off FAIL\n");
		fails++;
	}
	return fails;
}

/*
 * Self-test of the #167 arm (bcm43602_phy0020_macos). Off (bit 0 clear), or not
 * chip 0xaa52 PHY rev 18: no write. Without AC_PHY0020_MACOS the parameter
 * starts at 0 (off). Returns the count of failures.
 */
static int b43_phy_ac_phy0020_selftest(void)
{
	static const struct {
		unsigned int param;
		u16 chip;
		u8 rev;
		bool on;
	} gate[] = {
		{ 0, 0xaa52, 18, false },
		{ 0xfffe, 0xaa52, 18, false },
		{ 1, 0xaa52, 18, true },
		{ 1, 0xaa52, 1, false },
		{ 1, 0x4360, 18, false },
	};
	unsigned int i;
	int fails = 0;

	for (i = 0; i < ARRAY_SIZE(gate); i++) {
		if (b43_phy_ac_phy0020_on(gate[i].param, gate[i].chip,
					  gate[i].rev) != gate[i].on) {
			fprintf(stderr, "capdiff: phy0020 gate case %u FAIL\n", i);
			fails++;
		}
	}
	if (!getenv("AC_PHY0020_MACOS") && modparam_bcm43602_phy0020_macos != 0) {
		fprintf(stderr, "capdiff: phy0020 default not off FAIL\n");
		fails++;
	}
	return fails;
}

/*
 * Self-test of the #49 arms: the table 0x11 gate and the 0xaa52 RX gain
 * words for each bcm43602_rxgain arm. Returns the count of failures.
 */
int b43_phy_ac_capdiff_selftest(void)
{
	static const struct {
		bool rpcal;
		u16 chip;
		bool load;
		bool want;
	} gate[] = {
		{ false, 0xaa52, true, true },
		{ false, 0xaa52, false, false },
		{ true, 0xaa52, false, false },
		{ true, 0x4360, false, true },
		{ false, 0x4360, true, false },
	};
	static const struct {
		int arm;
		bool band2g;
		u16 w1, w2, w4, w5, w7, w9, tbl;
	} rx[] = {
		{ 0, false, 0x0604, 0x015a, 0x016a, 0x0018, 0x0008, 0x0008, 0xc0b5 },
		{ 1, false, 0x0614, 0x015a, 0x016a, 0x0018, 0x0008, 0x0008, 0xc4b5 },
		{ 2, false, 0x0614, 0x015a, 0x016a, 0x0028, 0x0018, 0x0018, 0xc4b5 },
		{ 0, true, 0x0604, 0x014a, 0x014a, 0x0018, 0x0008, 0x0008, 0xc0b5 },
	};
	unsigned int i;
	int fails = 0;

	for (i = 0; i < ARRAY_SIZE(gate); i++) {
		bool got = b43_phy_ac_tbl11_wanted(gate[i].rpcal, gate[i].chip,
						   gate[i].load);

		if (got != gate[i].want) {
			fprintf(stderr, "capdiff: tbl11 case %u FAIL\n", i);
			fails++;
		}
	}
	for (i = 0; i < ARRAY_SIZE(rx); i++) {
		u16 w[10], tbl;

		b43_phy_ac_rxgain_aa52(rx[i].arm, rx[i].band2g, w, &tbl);
		if (w[1] != rx[i].w1 || w[2] != rx[i].w2 ||
		    w[4] != rx[i].w4 || w[5] != rx[i].w5 ||
		    w[7] != rx[i].w7 || w[9] != rx[i].w9 || tbl != rx[i].tbl) {
			fprintf(stderr, "capdiff: rxgain case %u FAIL\n", i);
			fails++;
		}
	}
	fails += b43_phy_ac_tpc80_selftest();
	fails += b43_phy_ac_lut80_selftest();
	fails += b43_phy_ac_est_pwr_r12_selftest();
	fails += b43_phy_ac_r08ec_selftest();
	fails += b43_phy_ac_r33_selftest();
	fails += b43_phy_ac_clip_selftest();
	fails += b43_phy_ac_lpf49_selftest();
	fails += b43_phy_ac_afe728_selftest();
	fails += b43_phy_ac_pwrdet_reset_selftest();
	fails += b43_phy_ac_txcal_rfctl_selftest();
	fails += b43_phy_ac_idle_tssi_macos_selftest();
	fails += b43_phy_ac_ana_reset_selftest();
	fails += b43_phy_ac_reg_reset_selftest();
	fails += b43_phy_ac_chan_setup_selftest();
	fails += b43_phy_ac_radio_init_3c_selftest();
	fails += b43_phy_ac_txpwr_radio_65d_selftest();
	fails += b43_phy_ac_reset_init_selftest();
	fails += b43_phy_ac_phy0020_selftest();
	return fails;
}

/* One probe-response PLCP pass, for an SSID of @ssid_len bytes. */
void b43_phy_ac_prb_rsp_plcp_pass(struct b43_wldev *dev, unsigned int ssid_len)
{
	b43_phy_ac_prb_rsp_plcp(dev,
			b43_phy_ac_prb_rsp_len(dev->phy.ac->cal_width, ssid_len));
}

/*
 * The block after rfseq_tbl_init alone, with its table-write gate released:
 * the `post_rfseq` flow, whose chip 0xaa52 branch bcm43602_check.sh checks.
 */
void b43_test_post_rfseq(struct b43_wldev *dev)
{
	b43_phy_ac_tbl_write_unlock(dev, b43_phy_ac_post_rfseq_misc_setup(dev));
}
