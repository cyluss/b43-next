# Upstream form for BCM43602 per-device fixes

Question: how do we put the fixes for the BCM43602 (chip 0xaa52, chip rev 1, D11 core rev 49, AC-PHY rev 18, radio 2069 rev 7, MacBook Pro 2015 board) into upstream `b43-next` in a form that the upstream maintainer accepts?

Sources (local only, read on 2026-12-13):

- Upstream: `origin/main` of `/home/kang/repos/b43-next`, tip `44694c9` (2026-12-11). The local branch `main` (`54d1cfe`) is NOT a pure mirror. It contains fork commits (for example `788d458`, `5751f00`) and the merge `54d1cfe`. All "upstream" citations below are from `origin/main`.
- Fork: branch `backlog` of the same repository.
- Traces: `/home/kang/repos/b43-next-traces`, branches `origin/main` and `origin/backlog`.

Line numbers are of `git show origin/main:PATH` or `git show backlog:PATH`.

## 1. How upstream branches per device (observed)

Counts are from `git grep` on `origin/main`, files `b43-next/{phy_ac,radio_2069,tables_phy_ac,main}.c` (109 matching lines).

| Key | Hits | Examples |
|---|---|---|
| SROM boardflags (`boardflags`, `boardflags2`, `boardflags3`) | 35 | `main.c:3043`, `main.c:3570-3573`, `main.c:6555-6587`, `phy_ac.c:3226`, `phy_ac.c:4203` |
| `chip_id` | 33 | `phy_ac.c:1597`, `phy_ac.c:6569`, `phy_ac.c:6606`, `phy_ac.c:9541`, `main.c:3272-3304` |
| radio rev / radio ver | 25 + 17 | `phy_ac.c:868`, `phy_ac.c:10530-10533`, `main.c:7927-7932` |
| SROM fields read in `phy_ac.c` (`sprom->`) | 33 | `phy_ac.c:3170` (`femctrl`, `boardflags3` sub), `phy_ac.c:9538` (`tempthresh`) |
| PHY rev | few | `phy_ac.c:3206`, `phy_ac.c:3956-3979`, `phy_ac.c:5619` ("verified only on phy rev 1") |
| `board_type` | 2 | `phy_ac.c:3236`, `main.c:7880` |
| board vendor | 0 | none |

Observed patterns:

1. Board-dependent front-end data is a table keyed by SROM values, not by chip. `b43_phy_ac_fems[]` (`phy_ac.c:3154-3165`) is keyed by `{femctrl, boardflags3 femctrl_sub}`, and `b43_phy_ac_fem_lookup()` (`phy_ac.c:3167-3178`) selects the row. An unknown pair loads nothing and warns that "another board's table could damage the front end" (`phy_ac.c:3194-3202`).
2. Chip-dependent constants use explicit `chip_id` checks, mostly a 2-way `0x4360` against `0x4352` (`phy_ac.c:1597`, `6606`, `9541`). `main.c:3272-3304` (`b43_mac_switch_freq`) uses named `BCMN_CHIP_ID_*` constants in one if/else chain per clock family.
3. The AC-PHY entry points refuse chips outside a list: `phy_ac.c:6569-6573` (op_init, "not in the implemented acphychipid dispatch {0x4352,0x4360}"), `phy_ac.c:6908` (software_rfkill), `phy_ac.c:10549`. Radio 2069 is required at `phy_ac.c:6914` and `phy_ac.c:10530`, radio rev 4 at `phy_ac.c:10533`.
4. Code that is verified on one revision only says so and is gated on that revision: `phy_ac.c:3205-3207` ("Verified only on phy rev 1"), `phy_ac.c:3932`.
5. `board_type` is used only where the reference driver itself excludes boards. `phy_ac.c:3231-3238` excludes board types `0xa9c6` and `0xaa52` from the RFSEQ cell 0x80 write. This line came with the first AC-PHY import, `d0b317e` (2026-11-10). It is a board-type value, not the chip id, although the number is the same.
6. Test board profiles are per board, keyed by chip id and radio rev: `test/board_profile.h:146-669` (`d6220`, `agcombo`, `macbook` (a 4360), `r7000-2g`, `hp2230`, and others).

Conclusion (observed): the dominant form for board data is SROM-keyed tables and SROM-flag checks. For per-chip constants, upstream accepts explicit `chip_id` checks with named constants. The `0xaa52` chip id has no named constant upstream (`git grep 43602` on `origin/main` finds nothing).

## 2. Shape of upstream commits that add a chip or board (observed)

- New chip support is a series of small, separate commits, each about one subsystem. The BCM43142 series: `8a3376a` (bcma: board id, 1 line), `b538b69` (bcma: ALP clock, 67+/19-), `cd86caf` (OTP read order), `0e2bbb1` (PHY clock and PLL), `5eaecc5` (new PHY, 2427+), `664b1ef` (PHY harness test), `57cf4dc` (integration test), `3bc9e86` (kbus map, 1 line).
- Titles: `area: what it does on which device`, lower case, no period. Examples: `b43: advertise HT20 on the BCM4716/BCM4718` (`d3e7dd4`), `b43: N-PHY: up to four APs on the BCM43217` (`7dac14d`), `b43: AC-PHY: chipcontrol bit 4 only on femctrl 3 sub 0` (`1d67527`).
- Bodies give the device by chip, core rev, PHY rev and radio rev (`d3e7dd4`), name the capture file and record numbers of the evidence (`1d67527`: `router-data/r7000/...`, "records #6822-#6824"; `9117fd3`: "#2342, #24112"), say what was NOT checked ("only pin 10 was checked", "without a retest"), and give a measured test on named hardware with numbers (`d3e7dd4`, `38b6d30`).
- Code carries `[capture-ref: router-data/<board>/<file>; <records>]` comments above functions: 209 in `phy_ac.c`, for example `phy_ac.c:3180-3186`, `phy_ac.c:6896-6900`. Boards cited: d6220 (193), r7000 (16), rt-ac66u-b1 (4), macbookair6-1 (2).
- A board-specific fix updates `docs/driver-status.md` in the same commit (`1d67527`).
- Contributor PRs are merged as small branches (`git log origin/main --merges`: 41 merges, for example `norator42/mbss-bcm43217` with 2 commits of 17+ and 71+ lines).
- `Signed-off-by` is present in most contributor commits. `Co-Authored-By` or `Assisted-by` for the AI tool is accepted (`7dac14d`, `38b6d30`).

## 3. Our `0xaa52` checks, by preferred form

From `git grep 0xaa52 backlog` (about 25 code sites). Classification is my estimate unless the line says "observed".

### 3a. Can be SROM-keyed or rev-keyed (no chip id)

| Site (backlog) | Now | Upstream form (estimate) |
|---|---|---|
| `phy_ac.c:5118-5125` rpcal table load also on 0xaa52 | chip id exception | Key on SROM revision: the rev 12 parse does not fill the rpcal words (comment says so). Fix the rev 12 parse, or gate on `sprom->revision >= 12`. |
| `phy_ac.c:2884` est_pwr from rev 12 PA coefficients | already `sprom->revision >= 12` | Already in the upstream form. Upstream `eebe504` style. Drop the `bcm43602_` modparam name before submit. |
| `phy_ac.c:5446` AGC words (d6220 against SROM) | chip id + modparam arm | SROM computation is the upstream way. The 2.4 GHz SROM result matched the reference reads (comment, ajob 13952/13960). Submit only the SROM path. 5 GHz has no capture yet. |
| FEM control table, `B43_AC_43602_FW_FEMTABLE` (`phy_ac.c:136`) | file loaded on 0xaa52 | Add a row to `b43_phy_ac_fems[]` (`origin/main phy_ac.c:3154`) for this board's `{femctrl, sub}`. The file name says femctrl 2. Upstream already has `{2, 1}`. Estimate: needs a new row or proof that the existing row matches. |
| `phy_ac.c:3696` RFSEQ cell 0x80 skip | upstream line, board type | Nothing to do. Upstream already excludes board type 0xaa52. |
| `phy_ac.c:11262-11301` skip table 0x15 | chip id | Estimate: may be PHY-rev keyed (rev 18 has no such table). Needs a readback of table 0x15 on rev 18 to decide. |
| core rev 49 modparams in `main.c:122-172`, `xmit.c:2150` | `core_rev == 49` | Core-rev keyed already. Upstream style keys MAC/ucode behaviour on core rev (`94099d1`, `de1b13b`). Diagnostic switches (`bcm43602_legacy`, `bcm43602_vht`, `bcm43602_tx`) should not go upstream. |

### 3b. Need a per-chip entry (no SROM value explains them)

| Site (backlog) | What | Form |
|---|---|---|
| `phy_ac.c:7125-7130`, `7492-7495`, `11151-11153`, `939` | add 0xaa52 to the chip list of op_init, rfkill, rccal and one more | Add a named constant `BCMN_CHIP_ID_BCM43602` and extend the lists. This is the first upstream commit. |
| `phy_ac.c:7172` PMU regctl field [21:17] from OTP word 0x10 | per chip | New branch next to `origin/main phy_ac.c:6606`, as a separate `bcma`/PHY commit. Upstream does the same for 43142 (`0e2bbb1`). |
| `phy_ac.c:3936` radar config off pair | per chip | Chip branch. |
| `phy_ac.c:6306-6327` chanspec tail values | `chip_id == 0xaa52 && phy.rev == 18` | Per-chip table. The comment states one card was seen, and the values are constant over about 70 setups. Key on PHY rev 18 + radio rev 7 if possible. |
| `phy_ac.c:5777-5782` adc_reset from TX gain entry 0x40 | per chip, needs the TX gain table | Per chip. |
| `phy_ac.c:127-275`, `phy_ac.h:643` board data from two files of the user's own driver copy | per board | Problem for upstream: upstream has no external board-data files for AC-PHY. Its board data comes from SROM/NVRAM (`README.md:49`, `README.md:153`). Estimate: the maintainer will want the values derived from SROM rev 12 or written as a table with capture refs, not a firmware blob of the stock driver. Open question for the maintainer before submit. |
| `main.c:3800-3808` BMC init params file | per core rev 49 | Same open question as above. |

## 4. Recommended submit path (estimate, based on sections 1-2)

1. Traces first, in `b43-next-traces`. Upstream layout is `bcm<chip>-rev<chip rev>/<board>/` with `srom.txt` or `nvram.txt`, `wl-revinfo.txt` and `traces/<kind>/` (observed: `bcm43142-rev1/hp-2230/`, `bcm4360-rev3/r7000/`). Our `origin/backlog` has `bcm43602-rev1/macbook-pro-2015/traces/{vfio-attach,vfio-cold-5g40-20,vfio-sta-5g40-20,vfio-traffic-5g40-20-redacted}` and a README. It lacks `srom.txt` and `wl-revinfo.txt`. Add both, with the MAC address and other per-unit identifiers removed. Use `bcm43602-rev1` (chip rev), not `bcm43602-rev49` (core rev). Readback and read-perturbation results go in `read-perturbation/` as in `bcm43142-rev1/hp-2230/`.
2. Commit 1 (`bcma:`): board id and chip constant for the BCM43602, as `8a3376a`. Then the SROM rev 12 parse (`f4e2657` in the fork) as its own commit with a `test/sprom` case.
3. Commit 2 (`b43:`): accept core rev 49 and its ucode (fork `5751f00`), RX header layout (`792666b`, `9c79de1`), each with a measured result.
4. Commit 3 (`b43: AC-PHY:`): add 0xaa52 to the chip lists, gate the unverified paths with "verified on PHY rev 18 only" in the upstream style (`origin/main phy_ac.c:3205`).
5. One commit per behaviour from section 3b, each with `[capture-ref: ...]` comments that point at the trace folder of step 1 and record numbers. Put SROM-keyed fixes from 3a in their own commits before the chip-keyed ones.
6. A `test/board_profile.h` entry for the board (the fork has one at `backlog:test/board_profile.h:679-693`) and a harness test, as `664b1ef` and `57cf4dc` do.
7. Each commit body: device line (chip, core rev, PHY rev, radio rev), capture file and records, what was not checked (one card, 5 GHz only, no 2.4 GHz capture), measured test with numbers, `docs/driver-status.md` line. Remove modparams that exist only for our test arms (`B43_ARM_*`, `bcm43602_agc_sprom`, `bcm43602_afe728`, `bcm43602_legacy`, `bcm43602_vht`) and references to our private repos (`bcm43602_min`, `local-0001b`, `rule 0001-chip-id`), because upstream cannot read them.
8. Ask the maintainer before the board-data-file commits (3b, last two rows). That is the main risk of refusal.

## Observed against estimated

- Observed: all counts, file:line references, commit shapes, trace folder layout, and the fact that local `main` is not the mirror.
- Estimated: the classification in section 3 (which sites can be SROM-keyed), the order in section 4, and the maintainer's likely response to external board-data files. Not checked: the maintainer's stated policy (no CONTRIBUTING file in `origin/main`; `README.md` was searched only for the words contrib, pull request, trace, capture, evidence, board).
