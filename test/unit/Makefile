# SPDX-License-Identifier: GPL-2.0
#
# Userspace build of the b43 AC-PHY driver, with a linker-time
# --wrap shim (wrap.c) that replaces every low-level HW accessor with a
# tracer that emits wl-diag-style lines on stdout. No source file under
# repository root is modified.
#
# Targets:
#   make          build the trace binary
#   make trace    run it (D6220 rxiq_est_debug) and dump to trace.out
#   make clean

# The AC-PHY files of ../../b43 are copied into build/b43 and compiled from
# there. A quoted #include looks in the including file's own directory first,
# and ../../b43 also holds the real b43.h, main.h and phy_common.h, which
# would win over the stubs without a word.
B43     := ../../b43-next
include $(B43)/files.mk
SCRATCH := build/b43
STUBS   := stubs
AC_HDRS := $(addprefix $(SCRATCH)/,phy_ac.h tables_phy_ac.h radio_2069.h \
            ppr.h radar_ac.h fw_layout.h calstat.h \
            calibrate.h)
AC_HDRS += $(SCRATCH)/rates.h

# We include our stubs FIRST (via -I) so kernel headers <linux/*.h> and
# the b43 project headers resolve to our minimal versions. The copied AC-PHY
# directory comes next for its own headers ("phy_ac.h" etc.).
CFLAGS  := -O0 -g -Wall -Werror -Wno-unused-parameter \
           -Wno-pointer-sign -Wno-sign-compare -DCONFIG_B43_NEXT_CALSTAT=1 \
           -include ../ac_trace.h -include core_sites.h \
           -I$(STUBS) -I$(SCRATCH) \
           -include stubs/linux/types.h \
           -include stubs/linux/errno.h \
           -include stubs/linux/delay.h
# #163: extra flags for an arm build of the harness, for example
# AC_EXTRA_CFLAGS=-DB43_PWRDET_RESET_MACOS_DEFAULT=1. Empty by default.
CFLAGS  += $(AC_EXTRA_CFLAGS)

# Every symbol below is replaced at link time: callers see __wrap_<sym>,
# and __real_<sym> resolves to the original implementation (only useful
# for actab_* which we compile from tables_phy_ac.c).
WRAP_SYMS := \
    b43_phy_read b43_phy_write b43_phy_mask b43_phy_set \
    b43_phy_maskset b43_phy_force_clock \
    b43_radio_read b43_radio_write b43_radio_mask b43_radio_set \
    b43_radio_maskset \
    b43_read16 b43_write16 b43_write16f \
    b43_mac_enable b43_mac_try_suspend b43_mac_suspend b43_mac_suspend_enable \
    b43_mac_bw_set \
    b43_mac_phy_clock_set \
    b43_phyop_switch_analog_generic \
    b43_current_band b43_phy_init \
    b43_actab_read_bulk b43_actab_write_bulk \
    b43_actab_write_bulk_scoped b43_actab_zerofill \
    b43_actab_write_bulk_locked b43_actab_zerofill_locked

LDFLAGS := $(foreach s,$(WRAP_SYMS),-Wl,--wrap=$(s))

# --- Source lists --------------------------------------------------------
# The AC-PHY files of the driver, copied into $(SCRATCH).
SCRATCH_SRCS_FULL := $(addprefix $(SCRATCH)/, \
    $(filter-out phy_ac.c,$(b43n-phy-ac)) \
    $(filter-out phy_common.c,$(b43n-phy)) fw_layout.c $(b43n-calstat))

# phy_ac_test.c compiles the driver's phy_ac.c together with what only the
# harness needs: its RX-IQ estimator (rxiqcal_phy_ac.c), which validates the
# solve against the captures, and the PHY's share of the core writes it emits.
SRCS := $(SCRATCH_SRCS_FULL) phy_ac_test.c wrap.c main.c
OBJS := $(patsubst %.c,build/%.o,$(notdir $(SRCS)))

# B43_SROM=FILE: the SROM image through bcma-next/sprom.c's extractor, with
# ../sprom's loader and the extractor that ../sprom/Makefile cuts out.
SPROM := ../sprom
SPROM_GEN := $(SPROM)/extract_r12_gen.c $(SPROM)/ssbn_sprom_gen.h
OBJS += build/srom_image.o build/data_load.o

$(SPROM_GEN): ../../bcma-next/sprom.c ../../include/ssb-next/ssbn.h
	$(MAKE) -C $(SPROM) $(notdir $@)

build/srom_image.o: srom_image.c srom_image.h $(SPROM_GEN) $(AC_HDRS) | build
	$(CC) $(CFLAGS) -I$(SPROM) -I../../include -MMD -MP -c $< -o $@

build/data_load.o: $(SPROM)/data_load.c $(SPROM)/data_load.h | build
	$(CC) -O0 -g -Wall -Werror -I$(SPROM) -c $< -o $@

vpath %.c .

BIN := ac_trace

all: $(BIN)

build:
	mkdir -p build

$(SCRATCH)/%: $(B43)/%
	@mkdir -p $(SCRATCH)
	cp $< $@

# b43_mac_bw_set() is the capture's MAC.BW, which wrap.c emits for it, and
# phy_ac.c calls it within its own object too: the copy declares it instead
# of defining it, so that the call reaches the wrap.
MACBW = /^static void b43_mac_bw_set\(/ { skip = 1; \
	print "void b43_mac_bw_set(struct b43_wldev *dev, u32 bw);" } \
	!skip { print } \
	skip && /^\}/ { skip = 0 }

# b43_phy_ac_43602_attach() is renamed to b43_phy_ac_43602_attach_board()
# in the copy: phy_ac_test.c defines the attach op_init calls, which falls
# back to zero board tables when the board files are missing (#75).
ATTACH = /^static int b43_phy_ac_43602_attach\(struct b43_wldev \*dev\)$$/ { \
	print "static int b43_phy_ac_43602_attach(struct b43_wldev *dev);"; \
	sub(/_attach\(/, "_attach_board(") }

$(SCRATCH)/phy_ac.c: $(B43)/phy_ac.c Makefile
	@mkdir -p $(SCRATCH)
	awk '$(MACBW)' $< | awk '$(ATTACH) { print }' > $@

# The copies are what the objects and gdb point at: not intermediates.
.PRECIOUS: $(SCRATCH)/%

build/%.o: $(SCRATCH)/%.c $(AC_HDRS) | build
	$(CC) $(CFLAGS) -MMD -MP -c $< -o $@

build/%.o: %.c $(AC_HDRS) | build
	$(CC) $(CFLAGS) -MMD -MP -c $< -o $@

build/phy_ac_test.o: $(SCRATCH)/phy_ac.c

$(BIN): $(OBJS)
	$(CC) $(LDFLAGS) $^ -o $@

-include $(OBJS:.o=.d)

trace: $(BIN)
	./$(BIN) rxiq_est_debug d6220 > trace.d6220.out
	@echo "wrote trace.d6220.out ($$(wc -l < trace.d6220.out) lines)"

# The self-tests of ac_trace, which fail with a non-zero exit.
# Build the production helpers with a register model in place of the bus.
build/mac_suspend.inc: $(B43)/main.c | build
	sed -n '/^static void b43_mac_resume(/,/^void b43_mac_suspend(/{ /^void b43_mac_suspend(/!p; }' $< > $@

build/mac_suspend_test: mac_suspend_test.c build/mac_suspend.inc $(B43)/b43.h
	awk '/^#define B43_(MACCTL_ENABLED|IRQ_MAC_SUSPENDED|MMIO_MACCTL|MMIO_GEN_IRQ_REASON)[[:space:]]/' $(B43)/b43.h > build/mac_regs.h
	$(CC) -Wall -Werror -Ibuild -include build/mac_regs.h $< -o $@

build/core_reset.inc: $(B43)/main.c | build
	echo '#ifdef CONFIG_B43_NEXT_BCMA' > $@
	sed -n '/^static int b43_bcma_wireless_core_reset(/,/^#define B43_TXST_AC_INTERMEDIATE/{ /^#define B43_TXST_AC_INTERMEDIATE/!p; }' $< >> $@

build/core_reset_test: core_reset_test.c build/core_reset.inc
	$(CC) -Wall -Werror -Ibuild $< -o $@

build/pmu_resources.inc: ../../bcma-next/driver_chipcommon_pmu.c | build
	sed -n '/^static void bcmn_pmu_resources_init(/,/^}/p' $< > $@

build/pmu_log_test: pmu_log_test.c build/pmu_resources.inc
	$(CC) -Wall -Werror -Ibuild $< -o $@

# The lengths, offsets and indexes the driver reads from the chip (#263): the
# driver's functions with its own record structures, under the address sanitizer.
CUT = sed -n -e '/$(1)/,/$(2)/{ /$(2)/!p; }' $(3) >> $@
FUNC = sed -n -e '/^[a-z].*\b$(1)(/,/^}/p' $(2) >> $@
# An open parenthesis in an argument of CUT
LP := (
LENGTH_INC := build/chip_defs.inc build/chip_inline.inc

build/chip_defs.inc: $(addprefix $(B43)/,xmit.h dma.h b43.h fw_layout.h) Makefile | build
	: > $@
	sed -n -e '/^#define B43_TXH_AC_RATES/p' $(B43)/xmit.h >> $@
	$(call CUT,^struct b43_txstatus {,^u16 b43_ofdm_airtime,$(B43)/xmit.h)
	sed -n -e '/^#define.*B43_DMA64_RXSTATDPTR/p' -e '/^struct b43_dmadesc64 {/,/^}/p' $(B43)/dma.h >> $@
	$(call CUT,^#define B43_DMA0_RX_FW598_FO,^static inline u32 b43_dma_read,$(B43)/dma.h)
	$(call CUT,^struct b43_fw_hdr {,^struct b43_fw_range,$(B43)/fw_layout.h)
	$(call CUT,^#define B43_NR_GROUP_KEYS,^struct b43_dmaring;,$(B43)/b43.h)
	$(call CUT,^#define B43_FW_TYPE_UCODE,^struct b43_pio_txqueue;,$(B43)/b43.h)
	$(call CUT,^#define B43_AMPDU_RESEND_MAX,^struct b43_sta {,$(B43)/b43.h)
	echo 'struct b43_sta { struct b43_ampdu_bar ampdu_bar[IEEE80211_NUM_TIDS]; };' >> $@
	$(call CUT,^struct b43_key {,^#define B43_QOS_PARAMS,$(B43)/b43.h)
	$(call CUT,^enum b43_rxdiag49_drop {,^\/\* #22: an RX interrupt.s ring run starts,$(B43)/b43.h)

build/chip_inline.inc: $(B43)/b43.h $(B43)/xmit.h Makefile | build
	: > $@
	sed -n -e '/^b43_rxdiag49_drop_total(/,/^}/p' $(B43)/b43.h | sed '1s/^/static inline unsigned long /' >> $@
	$(call FUNC,b43_rxdiag49_rx_frame,$(B43)/b43.h)
	$(call FUNC,b43_rxdiag49_ring_used,$(B43)/b43.h)
	$(call FUNC,b43_bcm43602_ampdu_mpdu_count,$(B43)/b43.h)
	$(call FUNC,b43_rxdiag49_drop,$(B43)/b43.h)
	$(call FUNC,b43_kidx_to_raw,$(B43)/xmit.h)

build/dma_length.inc: $(B43)/dma.c Makefile | build
	: > $@
	$(call FUNC,op64_get_current_rxslot,$<)
	$(call FUNC,next_slot,$<)
	sed -n -e '/^static u8 \*b43_rx_slot_buf(/,/^}/p' $< >> $@
	$(call CUT,^#define B43_RX_POISON_LEN,^#if IS_ENABLED,$<)
	$(call CUT,^static bool dma_txid49$(LP),^\/\* Whether @buf goes into one,$<)
	$(call CUT,^struct b43_dma_ampdu_sta {,^static bool b43_dma_ampdu_resend$(LP),$<)
	$(call CUT,^static int first_used_slot$(LP),^static void dma_tx_wake$(LP),$<)
	$(call CUT,^bool b43_dma_ampdu_complete$(LP),^void b43_dma_rx$(LP),$<)
	$(call FUNC,b43_dma_rx,$<)

build/rx_length.inc: $(B43)/xmit.c $(B43)/main.c Makefile | build
	: > $@
	sed -n -e '/^static const s8 b43_lcn_rssi_gain_offset/,/^};/p' $< >> $@
	$(call CUT,^#define B43_HT_SIG_CRC_POLY,^void b43_rx$(LP),$<)
	$(call FUNC,b43_rx,$<)
	$(call FUNC,b43_txstatus_mpdu_acked,$<)
	$(call FUNC,b43_fill_txstatus_rates_ac,$<)
	$(call FUNC,b43_ps_rx,$(B43)/main.c)

build/fw_length.inc: $(B43)/fw.c Makefile | build
	: > $@
	$(call FUNC,b43_do_request_fw,$<)
	$(call FUNC,b43_write_initvals,$<)
	$(call FUNC,b43_upload_initvals,$<)
	$(call FUNC,b43_upload_initvals_band,$<)

build/%_length_test: %_length_test.c build/%_length.inc chip_length.h $(B43)/rx_rate49.h $(LENGTH_INC)
	$(CC) -O0 -g -fsanitize=address -Wall -Werror -Wno-unused-function -Wno-unused-variable \
		-Wno-unused-but-set-variable -Wno-address-of-packed-member -Ibuild $< -o $@

LENGTH_TESTS := $(addprefix build/,dma_length_test rx_length_test fw_length_test)

check-lengths: $(LENGTH_TESTS)
	./build/dma_length_test
	./build/rx_length_test
	./build/fw_length_test

check: $(BIN) build/mac_suspend_test build/core_reset_test build/pmu_log_test check-lengths
	./build/mac_suspend_test
	./build/core_reset_test
	./build/pmu_log_test
	./$(BIN) periodic-suspend-timeout > /dev/null
	./$(BIN) crsmin d6220 > /dev/null
	./$(BIN) capdiff d6220 > /dev/null
	./$(BIN) rx_lazy d6220
	./$(BIN) tx_amsdu d6220
	./$(BIN) rx_rate d6220
	./$(BIN) dma0_stock d6220
	./bcm43602_check.sh

clean:
	rm -rf build $(BIN) trace.*.out

.PHONY: all check check-lengths clean trace
