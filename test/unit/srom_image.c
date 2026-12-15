// SPDX-License-Identifier: GPL-2.0
/*
 * B43_SROM=FILE for the unit suite: the board's SROM image, read with
 * ../sprom/data_load.c's srom_load() and decoded by the tree's extractor
 * (bcma-next/sprom.c's bcmn_sprom_extract_r11() and _r12(), cut out by
 * ../sprom/Makefile into extract_r12_gen.c). The result goes into the unit
 * suite's struct ssbn_sprom, which holds only the fields the driver reads.
 *
 * The two struct ssbn_sprom cannot share a name in one file: the tree's is
 * renamed here to ssbn_sprom_full while its extractor is compiled.
 */
#include <stdio.h>
#include <string.h>
#undef _DEFAULT_SOURCE		/* the unit build's, as kernel_shim.h's */
#include "kernel_shim.h"

#define ssbn_sprom			ssbn_sprom_full
#define ssbn_sprom_core_pwr_info	ssbn_sprom_core_pwr_info_full
#define ssbn_sprom_rxgains		ssbn_sprom_rxgains_full
#define ssbn_sprom_antgain_qdb		ssbn_sprom_antgain_qdb_full
#define bcmn_bus			bcmn_bus_full
#include "ssbn_sprom_gen.h"
#include <ssb-next/ssbn_regs.h>

struct bcmn_bus {
	struct ssbn_sprom sprom;
};

#ifndef min
#define min(a, b)	((a) < (b) ? (a) : (b))
#endif
#ifndef max3
#define max3(a, b, c)	((a) > (b) ? ((a) > (c) ? (a) : (c)) : \
				     ((b) > (c) ? (b) : (c)))
#endif

#include "extract_r12_gen.c"

#undef ssbn_sprom
#undef ssbn_sprom_core_pwr_info
#undef ssbn_sprom_rxgains
#undef ssbn_sprom_antgain_qdb
#undef bcmn_bus
#undef BUILD_BUG_ON		/* kernel_shim.h's; b43.h brings the stub's */

#include "data_load.h"
#include "srom_image.h"

/* A field of the same name and size in both structs. */
#define CP(f) do {							\
	_Static_assert(sizeof(d->f) == sizeof(s->f), #f);		\
	memcpy(&d->f, &s->f, sizeof(d->f));				\
} while (0)

static void copy_rxgains(struct ssbn_sprom_rxgains *d,
			 const struct ssbn_sprom_rxgains_full *s)
{
	CP(elnagain);
	CP(triso);
	CP(trelnabyp);
}

static void copy_sprom(struct ssbn_sprom *d, const struct ssbn_sprom_full *s)
{
	unsigned int i;

	CP(il0mac);
	CP(mcsbw205glpo); CP(mcsbw405glpo); CP(mcsbw805glpo);
	CP(mcsbw205gmpo); CP(mcsbw405gmpo); CP(mcsbw805gmpo);
	CP(mcsbw205ghpo); CP(mcsbw405ghpo); CP(mcsbw805ghpo);
	CP(mcsbw202gpo); CP(mcsbw402gpo); CP(cckbw202gpo);
	CP(pdoffset40ma); CP(pdoffset80ma); CP(pdoffset2g40ma);
	CP(pdoffset2g40mvalid); CP(rpcal2g); CP(rpcal5gb);
	CP(antenna_gain_qdb); CP(mcslr5gpo);
	CP(sb20in40hrpo); CP(sb20in40lrpo);
	CP(sb20in80and160hr5gpo); CP(sb20in80and160lr5gpo);
	CP(sb40and80hr5gpo); CP(sb40and80lr5gpo);
	CP(dot11agduphrpo); CP(dot11agduplrpo);
	CP(maxpwr_bg); CP(maxpwr_al); CP(maxpwr_a); CP(maxpwr_ah);
	CP(cck2gpo); CP(ofdm2gpo); CP(ofdm5glpo); CP(ofdm5gpo); CP(ofdm5ghpo);
	CP(mcs2gpo); CP(mcs5glpo); CP(mcs5gpo); CP(mcs5ghpo);
	CP(cddpo); CP(stbcpo); CP(bw40po);
	CP(legofdmbw202gpo); CP(legofdmbw205glpo);
	CP(legofdmbw205gmpo); CP(legofdmbw205ghpo);
	CP(revision); CP(est_pwr_bw80);
	CP(boardflags_lo); CP(boardflags_hi);
	CP(boardflags2_lo); CP(boardflags2_hi); CP(boardflags3);
	CP(rxchain); CP(txchain); CP(subband5gver);
	CP(gpio0); CP(gpio1); CP(gpio2); CP(gpio3); CP(gpio_ext);
	CP(avvmid); CP(avvmid_valid);
	CP(tssiposslope2g); CP(epagain2g); CP(pdgain2g);
	CP(tworangetssi2g); CP(papdcap2g); CP(femctrl);
	CP(tssiposslope5g); CP(epagain5g); CP(pdgain5g);
	CP(tworangetssi5g); CP(papdcap5g); CP(gainctrlsph);
	CP(tempthresh); CP(tempoffset);
	CP(phycal_tempdelta); CP(temps_period); CP(temps_hysteresis);
	CP(tssifloor2g); CP(tssifloor5g);
	for (i = 0; i < ARRAY_SIZE(d->core_pwr_info); i++) {
		struct ssbn_sprom_core_pwr_info *dp = &d->core_pwr_info[i];
		const struct ssbn_sprom_core_pwr_info_full *sp =
			&s->core_pwr_info[i];

		{
			struct ssbn_sprom_core_pwr_info *d = dp;
			const struct ssbn_sprom_core_pwr_info_full *s = sp;

			CP(itssi_2g); CP(itssi_5g);
			CP(maxpwr_2g); CP(maxpwr_5gl); CP(maxpwr_5g);
			CP(maxpwr_5gh);
			CP(pa_2g); CP(pa_5gl); CP(pa_5g); CP(pa_5gh);
			CP(maxp2ga); CP(maxp5ga); CP(pa2ga); CP(pa5ga);
			CP(pa5ga_r12); CP(pa5ga_r12_bw80);
		}
	}
	copy_rxgains(&d->rxgains_2g, &s->rxgains_2g);
	copy_rxgains(&d->rxgains_5gl, &s->rxgains_5gl);
	copy_rxgains(&d->rxgains_5gm, &s->rxgains_5gm);
	copy_rxgains(&d->rxgains_5gh, &s->rxgains_5gh);
}

int srom_image_extract(const char *path, unsigned int rev,
		       struct ssbn_sprom *out)
{
	static u16 words[SROM_MAX_WORDS];
	static struct bcmn_bus_full bus;
	int n;

	if (rev != 11 && rev != 12) {
		fprintf(stderr, "test: B43_SROM: no extractor for SROM rev %u\n",
			rev);
		return -1;
	}
	n = srom_load(path, words, SROM_MAX_WORDS);
	if (n <= 0) {
		fprintf(stderr, "test: B43_SROM: no words in %s\n", path);
		return -1;
	}
	/*
	 * #66: a rev 12 image is 512 words, and word 511 holds the revision in
	 * its low byte. A 256-word image ending in that word is words 256-511:
	 * its word 85 is not the FEM word (byte 0xAA), and femctrl decodes to
	 * a value of no board.
	 */
	if (rev == 12 && (n != SSBN_SPROMSIZE_WORDS_R12 ||
			  (words[n - 1] & 0xff) != rev)) {
		fprintf(stderr,
			"test: B43_SROM: %s: %d words, want %d with revision %u in the last word%s\n",
			path, n, SSBN_SPROMSIZE_WORDS_R12, rev,
			n == 256 && (words[n - 1] & 0xff) == rev ?
			" (this looks like words 256-511 only)" : "");
		return -1;
	}
	memset(&bus, 0, sizeof(bus));
	/* The revision word is the image's last; a partial image lacks it. */
	bus.sprom.revision = rev;
	if (rev == 12)
		bcmn_sprom_extract_r12(&bus, words);
	else
		bcmn_sprom_extract_r11(&bus, words);
	copy_sprom(out, &bus.sprom);
	fprintf(stderr, "test: B43_SROM: %d words, SROM rev %u\n", n, rev);
	return 0;
}
