/* SPDX-License-Identifier: GPL-2.0 */
#ifndef SROM_IMAGE_H
#define SROM_IMAGE_H

#include "b43.h"

/*
 * Fill @out from the SROM image at @path (lines "srom[N]: 0xWWWW ..." or
 * "0xBYTE: WWWW ..."), decoded as SROM revision @rev (11 or 12) by the
 * tree's extractor. Words the image lacks read as 0. Returns 0, or -1 with
 * a message on stderr.
 */
int srom_image_extract(const char *path, unsigned int rev,
		       struct ssbn_sprom *out);

#endif
