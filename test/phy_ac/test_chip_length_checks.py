"""Each length check of the driver has a unit test that fails without it (#263).

The check is taken out in a copy of the tree, one at a time. The copy must still build, and the failure must be in
the named test of test/unit/*_length_test.c.
"""

import dataclasses
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
DMA = "b43-next/dma.c"
XMIT = "b43-next/xmit.c"
B43 = "b43-next/b43.h"
FW = "b43-next/fw.c"


@dataclasses.dataclass(frozen=True)
class Check:
    """The text of a check, the text without it, and the test that must fail. @nth of @count equal texts."""

    file: str
    check: str
    without: str
    binary: str
    test: str
    nth: int = 0
    count: int = 1


def both_rx_paths(*, check: str, without: str, test: str) -> tuple[Check, Check]:
    """dma.c receives into uncached slots or into mapped buffers, each with its own checks."""
    return (
        Check(DMA, check, without, "dma", test, nth=0, count=2),
        Check(DMA, check, without, "dma", test, nth=1, count=2),
    )


def dropped(*, file: str, check: str, part: str, binary: str, test: str) -> Check:
    """One part of a condition taken out."""
    return Check(file, check, check.replace(part, ""), binary, test)


LEN0 = "if (unlikely(len == 0)) {\n\t\tb43_rxdiag49_drop"
LEN0_MAPPED = "if (unlikely(len == 0)) {\n\t\t\tb43_rxdiag49_drop"
COOKIE49 = "if (unlikely(!ring || !c || !ring->txid49_slot[c])) {"
COOKIE = "if (unlikely(!ring || *slot < 0 || *slot >= ring->nr_slots)) {"
RX_INDEX = "if (current_slot < 0 || current_slot >= ring->nr_slots) {"
MPDUS = "if (!ring || mpdu.mpdu_index + 1 >= status->mpdus ||"
RING_EMPTY = "!ring->used_slots || (dma_txid49(ring) && !ampdu49))"
CHAIN = "if (dma_txid49(ring) &&\n\t\t    mpdu.cookie !="
POISONED = 'if (b43_dma_ptr_is_poisoned(meta->skb)) {\n\t\t\tb43warn(dev->wl, "Poisoned TX slot'
AMPDU_SLOT = "if (unlikely(slot != firstused || ring->used_slots < 2)) {"
EAPOL = "if (skb->len < 24 || !ieee80211_is_data("
TRAILER = "if (skb->len < 2) {\n\t\t\tdev_kfree_skb_any(skb);\n\t\t\treturn;"
TRAILER_FIRST = "if (skb->len < 2) {\n\t\t\t\tdev_kfree_skb_any(skb);"
TRAILER_LATER = "if (skb->len < 2)\n\t\t\tgoto drop;\n\t\tskb_trim"
PIECE_PADDING = "if (skb->len < 2)\n\t\t\t\tgoto drop;\n\t\t\tskb_pull"
KEY_WARN = "if (B43_WARN_ON(keyidx >= ARRAY_SIZE(dev->key) &&\n\t\t\t\t!dev->phy.nphy_ht)) {"
KEY_TABLE = "if (keyidx >= ARRAY_SIZE(dev->key) ||\n\t\t    dev->key"
AMSDU_LONG = "if (head->len + skb->len > IEEE80211_MAX_MPDU_LEN_VHT_7991) {"

CHECKS = (
    Check(DMA, LEN0, LEN0.replace("unlikely(len == 0)", "false"), "dma", "rx_len_zero"),
    Check(DMA, LEN0_MAPPED, LEN0_MAPPED.replace("unlikely(len == 0)", "false"), "dma", "rx_len_zero"),
    *both_rx_paths(
        check="if (unlikely(len < B43_DMA_RX_MIN_FRAME_LEN)) {", without="if (false) {", test="rx_len_smallest"
    ),
    Check(DMA, "if (unlikely(b43_rx_buf_is_poisoned(ring, buf))) {", "if (false) {", "dma", "rx_len_without_frame"),
    Check(DMA, "if (unlikely(b43_rx_buffer_is_poisoned(ring, skb))) {", "if (false) {", "dma", "rx_len_without_frame"),
    *both_rx_paths(
        check="if (unlikely(len + ring->frameoffset > ring->rx_buffersize)) {",
        without="if (false) {",
        test="rx_len_one_buffer",
    ),
    *both_rx_paths(
        check="bool keep = len <= 2 + B43_DMA_RX_MAX_FRAME_LEN;", without="bool keep = true;", test="rx_len_largest"
    ),
    *both_rx_paths(
        check="dma_rx_frame_slots(ring, len) >= ring->nr_slots) {", without="false) {", test="rx_len_longer_than_ring"
    ),
    Check(DMA, "return need <= done;", "return true;", "dma", "rx_len_not_complete"),
    dropped(
        file=DMA,
        check="val = (val - ring->index_base) & B43_DMA64_RXSTATDPTR;",
        part=" & B43_DMA64_RXSTATDPTR",
        binary="dma",
        test="rx_ring_index",
    ),
    dropped(file=DMA, check=COOKIE49, part="!ring || ", binary="dma", test="tx_cookie49_fifo"),
    dropped(file=DMA, check=COOKIE49, part="!c || ", binary="dma", test="tx_cookie49_counter"),
    dropped(file=DMA, check=COOKIE49, part=" || !ring->txid49_slot[c]", binary="dma", test="tx_cookie49_counter"),
    dropped(file=DMA, check=COOKIE, part="!ring || ", binary="dma", test="tx_cookie_ring"),
    dropped(file=DMA, check=COOKIE, part=" || *slot >= ring->nr_slots", binary="dma", test="tx_cookie_slot"),
    dropped(
        file=DMA, check=MPDUS, part=" mpdu.mpdu_index + 1 >= status->mpdus ||", binary="dma", test="tx_status_mpdus"
    ),
    dropped(file=DMA, check=RING_EMPTY, part="!ring->used_slots || ", binary="dma", test="tx_status_mpdus"),
    dropped(
        file=DMA,
        check=RING_EMPTY,
        part=" || (dma_txid49(ring) && !ampdu49)",
        binary="dma",
        test="tx_status49_mpdus",
    ),
    Check(DMA, CHAIN, CHAIN.replace("dma_txid49(ring)", "false"), "dma", "tx_status49_mpdus"),
    Check(DMA, "if (unlikely(slot != firstused)) {", "if (false) {", "dma", "tx_status_slot_order"),
    Check(DMA, RX_INDEX, "if (false) {", "dma", "rx_index_outside_ring"),
    Check("b43-next/dma.h", "return d < used_slots ? d : 0;", "return d;", "dma", "tx_status49_slot_ahead"),
    Check(
        DMA,
        POISONED,
        POISONED.replace("b43_dma_ptr_is_poisoned(meta->skb)", "false"),
        "dma",
        "tx_status_empty_ring",
    ),
    dropped(file=DMA, check=AMPDU_SLOT, part="slot != firstused || ", binary="dma", test="tx_ampdu_status_slot"),
    dropped(file=DMA, check=AMPDU_SLOT, part=" || ring->used_slots < 2", binary="dma", test="tx_ampdu_status_slot"),
    dropped(file=B43, check=EAPOL, part="skb->len < 24 || ", binary="rx", test="rx_eapol_length"),
    Check(B43, "if (skb->len < hl + 8)", "if (false)", "rx", "rx_eapol_length"),
    Check(XMIT, TRAILER, TRAILER.replace("skb->len < 2", "false"), "rx", "present_rx_trailer_short"),
    Check(
        XMIT,
        "if (unlikely(skb->len < B43_DMA_RX_MIN_FRAME_LEN + padding)) {",
        "if (false) {",
        "rx",
        "rx_frame_short",
    ),
    Check(XMIT, KEY_WARN, "if (false) {", "rx", "rx_key_index"),
    Check(XMIT, KEY_TABLE, "if (dev->key", "rx", "rx_key_index"),
    Check(XMIT, "if (unlikely(skb->len < (wlhdr_len + 3))) {", "if (false) {", "rx", "rx_cipher_header_short"),
    Check(XMIT, "skb->len >= sizeof(struct b43_plcp_hdr6) + padding)", "true)", "rx", "rx_ht_sig_short"),
    Check(XMIT, "skb->len >= sizeof(struct ieee80211_hdr_3addr) &&", "true &&", "rx", "rx_bssid_length"),
    Check("b43-next/main.c", "if (!dev->ps || len < 0)", "if (!dev->ps)", "rx", "rx_beacon_length"),
    Check(XMIT, TRAILER_FIRST, TRAILER_FIRST.replace("skb->len < 2", "false"), "rx", "amsdu49_first_short"),
    Check(XMIT, TRAILER_LATER, TRAILER_LATER.replace("skb->len < 2", "false"), "rx", "amsdu49_later_short"),
    Check(XMIT, AMSDU_LONG, "if (false) {", "rx", "amsdu49_no_limit"),
    Check(XMIT, "if (!len || len > IEEE80211_MAX_MPDU_LEN_VHT_7991)", "if (!len)", "rx", "amsdu_psdu_length"),
    Check(XMIT, "if (head->len + skb->len > b43_rx_amsdu_len(head, first))", "if (false)", "rx", "amsdu_psdu_longer"),
    Check(XMIT, "if (head->len != b43_rx_amsdu_len(head, first))", "if (false)", "rx", "amsdu_psdu_shorter"),
    Check(XMIT, PIECE_PADDING, PIECE_PADDING.replace("skb->len < 2", "false"), "rx", "amsdu_padding_short"),
    Check(XMIT, "if (head->len >= padding + sizeof(struct b43_plcp_hdr6))", "if (true)", "rx", "amsdu_plcp_short"),
    Check(XMIT, "if (mcs > 9)", "if (false)", "rx", "rx_mcs_index"),
    Check(XMIT, "if ((p[0] & 0x7f) > 76)", "if (false)", "rx", "rx_mcs_index"),
    Check("b43-next/rx_rate49.h", "if (mcs < 10)", "if (true)", "rx", "rx_rate_count_index"),
    Check(XMIT, "if (gidx < ARRAY_SIZE(b43_lcn_rssi_gain_offset))", "if (true)", "rx", "rx_gain_index"),
    Check(XMIT, "status->acked && off < 64 && (", "status->acked && (", "rx", "tx_block_ack_bit"),
    Check(
        XMIT,
        "mpdus = max_t(unsigned int, status->mpdus, 1);",
        "mpdus = status->mpdus;",
        "rx",
        "tx_status_rate_mpdus",
    ),
    Check(FW, "if (ctx->blob->size < sizeof(struct b43_fw_header))", "if (false)", "fw", "fw_header_size"),
    Check(FW, "if (size != ctx->blob->size - sizeof(struct b43_fw_header))", "if (false)", "fw", "fw_payload_size"),
    Check(FW, "if (array_size < sizeof(iv->offset_size))", "if (false)", "fw", "iv_count_past_file"),
    Check(FW, "if (array_size < sizeof(iv->data.d16))", "if (false)", "fw", "iv_value16_cut"),
    Check(FW, "if (array_size < sizeof(iv->data.d32))", "if (false)", "fw", "iv_value32_cut"),
    Check(FW, "if (offset >= 0x1000)", "if (false)", "fw", "iv_offset"),
    Check(FW, "if (array_size)\n", "if (false)\n", "fw", "iv_bytes_left"),
)


@pytest.fixture(scope="module")
def tree(tmp_path_factory: pytest.TempPathFactory) -> Path:
    copy = tmp_path_factory.mktemp("lengths") / "src"
    skip = shutil.ignore_patterns(".git", "build", "build-*", "*.o", "*.ko", "ac_trace", "txhdr.bin", "__pycache__")
    shutil.copytree(REPO, copy, ignore=skip, symlinks=True)
    return copy


def build_and_run(tree: Path, *, binary: str) -> subprocess.CompletedProcess[str]:
    name = f"build/{binary}_length_test"
    folder = tree / "test/unit"
    shutil.rmtree(folder / "build", ignore_errors=True)
    built = subprocess.run(["make", name], cwd=folder, capture_output=True, text=True, check=False)
    assert built.returncode == 0, built.stdout[-2000:] + built.stderr[-2000:]
    return subprocess.run([f"./{name}"], cwd=folder, capture_output=True, text=True, check=False, timeout=60)


def without_check(text: str, *, check: Check) -> str:
    parts = text.split(check.check)
    assert len(parts) == check.count + 1, "the check has moved, update this list"
    head = check.check.join(parts[: check.nth + 1])
    return head + check.without + check.check.join(parts[check.nth + 1 :])


@pytest.mark.parametrize("binary", ["dma", "rx", "fw"])
def test_driver_passes(tree: Path, binary: str) -> None:
    done = build_and_run(tree, binary=binary)
    assert done.returncode == 0, done.stdout[-2000:] + done.stderr[-2000:]


@pytest.mark.parametrize("check", CHECKS, ids=lambda check: f"{check.test}-{check.nth}")
def test_named_test_fails_without_the_check(tree: Path, check: Check) -> None:
    source = tree / check.file
    text = source.read_text()
    source.write_text(without_check(text, check=check))
    try:
        done = build_and_run(tree, binary=check.binary)
    finally:
        source.write_text(text)
    assert done.returncode != 0
    assert done.stdout.split()[-1] == check.test, done.stdout[-500:] + done.stderr[-2000:]
