"""Unit tests of equiv.py on small synthetic ops.

  python3 -m unittest discover -s test/phy_ac -p 'test_*.py'
"""
import contextlib
import io
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import equiv  # noqa: E402


def vendor(lines):
    """Numbered vendor-style op lines (#N cpu0 ...)."""
    return [f"0.0 #{i + 1} cpu0 {s}" for i, s in enumerate(lines)]


def port(lines):
    return [f"cpu1 {s}" for s in lines]


class MaskedWrites(unittest.TestCase):
    def test_wr_then_mod_keeps_all_bits_known(self):
        m = equiv.replay(port(['PHY.WR addr=0x0400 val=0x1234',
                               'PHY.MOD addr=0x0400 val=0x00f0 mask=0x00ff']))
        self.assertEqual(m.reg[('PHY', 0x400)], (0x12f0, 0xffff))

    def test_mod_only_knows_masked_bits(self):
        m = equiv.replay(port(['PHY.MOD addr=0x0400 val=0x0f00 mask=0x3f00']))
        self.assertEqual(m.reg[('PHY', 0x400)], (0x0f00, 0x3f00))

    def test_or_and_known_bits(self):
        m = equiv.replay(port(['PHY.OR addr=0x0401 val=0x0011',
                               'PHY.AND addr=0x0401 val=0xfffe',
                               'RAD.MOD addr=0x0010 val=0x0002 mask=0x0006']))
        self.assertEqual(m.reg[('PHY', 0x401)], (0x0010, 0x0011))
        self.assertEqual(m.reg[('RAD', 0x10)], (0x0002, 0x0006))

    def test_classify_written_bits(self):
        self.assertEqual(equiv.classify((0x1234, 0xffff), 0x1234), 'equal')
        self.assertEqual(equiv.classify((0x0030, 0x00f0), 0x1234), 'equal-written-bits')
        self.assertEqual(equiv.classify((0x0040, 0x00f0), 0x1234), 'different')
        self.assertEqual(equiv.classify(None, 0x1234), 'missing')

    def test_wr_only_mode_ignores_masked_ops(self):
        m = equiv.replay(port(['PHY.MOD addr=0x0400 val=0x0f00 mask=0x3f00']), mods=False)
        self.assertNotIn(('PHY', 0x400), m.reg)


class ReadsBackClear(unittest.TestCase):
    """#146: bits that read back clear on the chip. The port trace has only the mask operation."""

    SAMPLE, MODE = ('PHY', 0x0460), ('PHY', 0x0410)

    def classify(self, reg, ours, macos):
        ref = equiv.full(equiv.replay(vendor(macos)))[reg]
        return equiv.classify(equiv.replay(port(ours)).reg.get(reg), ref)

    def test_table_has_two_registers_only(self):
        self.assertEqual(equiv.READS_BACK_CLEAR, {self.SAMPLE: 0x0003, self.MODE: 0x0077})

    def test_start_and_stop_do_not_stay_set(self):
        play = ['PHY.AND addr=0x0460 val=0xfffb', 'PHY.OR addr=0x0460 val=0x0001',
                'PHY.OR addr=0x0460 val=0x0002', 'PHY.AND addr=0x0460 val=0xfffb']
        self.assertEqual(self.classify(self.SAMPLE, play, ['PHY.WR addr=0x0460 val=0x0000']), 'equal-written-bits')
        # the rule is for both sides: a macOS START write as the last write
        self.assertEqual(self.classify(self.SAMPLE, play, ['PHY.WR addr=0x0460 val=0x0001']), 'equal-written-bits')

    def test_sample_play_bit_2_on_one_side_is_different(self):
        clear, bit2 = 'PHY.WR addr=0x0460 val=0x0000', 'PHY.WR addr=0x0460 val=0x0004'
        self.assertEqual(self.classify(self.SAMPLE, ['PHY.OR addr=0x0460 val=0x0004'], [clear]), 'different')
        self.assertEqual(self.classify(self.SAMPLE, ['PHY.AND addr=0x0460 val=0xfffb'], [bit2]), 'different')

    def test_mode_word_then_two_clears_is_equal(self):
        clears = ['PHY.MOD addr=0x0410 val=0x0000 mask=0x0008', 'PHY.MOD addr=0x0410 val=0x0000 mask=0x0380']
        macos = ['PHY.WR addr=0x0410 val=0x0000']
        self.assertEqual(self.classify(self.MODE, ['PHY.WR addr=0x0410 val=0x0077', *clears], macos), 'equal')
        self.assertEqual(self.classify(self.MODE, ['PHY.WR addr=0x0410 val=0x1077', *clears], macos), 'different')
        self.assertEqual(self.classify(self.MODE, clears, ['PHY.WR addr=0x0410 val=0x0008']), 'different')

    def test_other_registers_and_the_radio_keep_the_bits(self):
        m = equiv.replay(port(['PHY.WR addr=0x0461 val=0x0003', 'RAD.WR addr=0x0460 val=0x0003',
                               'RAD.WR addr=0x0410 val=0x0077']))
        self.assertEqual(m.reg, {('PHY', 0x461): (3, 0xffff), ('RAD', 0x460): (3, 0xffff),
                                 ('RAD', 0x410): (0x77, 0xffff)})

    def test_chip_reads_are_not_changed(self):
        m = equiv.replay(port(['PHY.RD addr=0x0460 val=0x0001']))
        self.assertEqual(m.epochs[-1].rd, {self.SAMPLE: 1})


class TablePort(unittest.TestCase):
    def test_port_registers_not_state(self):
        for a in (0x0d, 0x0e, 0x0f, 0x10, 0x11):
            self.assertIn(('PHY', a), equiv.TABLE_PORT)
        m = equiv.replay(port(['PHY.WR addr=0x0010 val=0x0001']))
        self.assertNotIn(('PHY', 0x10), m.reg)

    def test_cells_by_id_and_offset(self):
        m = equiv.replay(port(['PHY.WR addr=0x000d val=0x0004',
                               'PHY.WR addr=0x000e val=0x0010',
                               'PHY.WR addr=0x000f val=0x00aa',
                               'PHY.WR addr=0x000f val=0x00bb',
                               'PHY.WR addr=0x0010 val=0x0001',
                               'PHY.WR addr=0x000f val=0x0002']))
        self.assertEqual(m.tbl, {(4, 0x10): (0xaa,), (4, 0x11): (0xbb,), (4, 0x12): (1, 2)})

    def test_wide_cell_words(self):
        m = equiv.replay(port(['PHY.WR addr=0x000d val=0x0002',
                               'PHY.WR addr=0x000e val=0x0000',
                               'PHY.WR addr=0x0011 val=0x0001',
                               'PHY.WRW val=0x0002',
                               'PHY.WRW val=0x0003',
                               'PHY.WR addr=0x0011 val=0x0004']))
        self.assertEqual(m.tbl, {(2, 0): (1, 2, 3), (2, 1): (4,)})

    def test_read_advances_offset(self):
        m = equiv.replay(port(['PHY.WR addr=0x000d val=0x0001',
                               'PHY.WR addr=0x000e val=0x0005',
                               'PHY.RD addr=0x000f val=0x0000',
                               'PHY.WR addr=0x000f val=0x0009']))
        self.assertEqual(m.tbl, {(1, 6): (9,)})


class Epochs(unittest.TestCase):
    def test_reset_starts_new_epoch(self):
        m = equiv.replay(vendor(['PHY.WR addr=0x0400 val=0x0001',
                                 'WRAP.WR off=0x0800 val=0x00000001',
                                 'PHY.WR addr=0x0401 val=0x0002']))
        self.assertEqual(m.epoch, 1)
        self.assertEqual(len(m.epochs), 2)
        self.assertEqual(m.epochs[0].reg, {('PHY', 0x400): (1, 0xffff)})
        self.assertEqual(m.epochs[1].reg, {('PHY', 0x401): (2, 0xffff)})
        # the whole-range state still holds both
        self.assertEqual(set(m.reg), {('PHY', 0x400), ('PHY', 0x401)})

    def test_reset_release_is_not_epoch(self):
        m = equiv.replay(vendor(['WRAP.WR off=0x0800 val=0x00000000']))
        self.assertEqual(m.epoch, 0)


class ReadAfterWrite(unittest.TestCase):
    def test_classes(self):
        m = equiv.replay(vendor(['PHY.WR addr=0x0400 val=0x0001',
                                 'PHY.RD addr=0x0400 val=0x0001',
                                 'PHY.WR addr=0x0401 val=0x0002',
                                 'PHY.RD addr=0x0401 val=0x0003',
                                 'PHY.WR addr=0x0402 val=0x0004',
                                 'WRAP.WR off=0x0800 val=0x00000001',
                                 'PHY.RD addr=0x0402 val=0x0000']))
        self.assertEqual(equiv.raw_class(m, ('PHY', 0x400)), 'confirmed')
        self.assertEqual(equiv.raw_class(m, ('PHY', 0x401)), 'mismatch')
        # a read after a later reset does not confirm the write
        self.assertEqual(equiv.raw_class(m, ('PHY', 0x402)), 'never-read')
        self.assertEqual(m.raw[('PHY', 0x402)][3], 1)


class ChipReads(unittest.TestCase):
    """#79: reads of our driver on the chip against the macOS reads."""

    def setUp(self):
        # two macOS phases (ops 1-3 and 4-6)
        self.mac = vendor(['PHY.RD addr=0x0400 val=0x0011', 'PHY.RD addr=0x0401 val=0x0022',
                           'RAD.RD addr=0x0010 val=0x0033',
                           'PHY.RD addr=0x0400 val=0x0011', 'PHY.RD addr=0x0401 val=0x0029',
                           'RAD.RD addr=0x0010 val=0x0033'])

    def test_last_read_of_last_epoch(self):
        m = equiv.replay(vendor(['PHY.RD addr=0x0400 val=0x0001',
                                 'WRAP.WR off=0x0800 val=0x00000001',
                                 'PHY.RD addr=0x0400 val=0x0002',
                                 'PHY.RD addr=0x0400 val=0x0003']))
        self.assertEqual(m.epochs[-1].rd, {('PHY', 0x400): 3})
        self.assertEqual(m.epochs[0].rd, {('PHY', 0x400): 1})

    def test_table_port_reads_not_state(self):
        m = equiv.replay(port(['PHY.RD addr=0x000f val=0x0001']))
        self.assertEqual(m.epochs[-1].rd, {})

    def test_classes(self):
        hw = port(['PHY.RD addr=0x0400 val=0x0011', 'RAD.RD addr=0x0010 val=0x0034'])
        r = equiv.read_compare(self.mac, hw, [(1, 3), (4, 6)])
        # 0x401 reads differ between the macOS phases: not invariant
        self.assertEqual(r['invariant'], 2)
        self.assertEqual(r['classes'], {'equal': 1, 'different': 1, 'missing': 0})
        c = {row['reg']: row['class'] for row in r['rows']}
        self.assertEqual(c[('PHY', 0x400)], 'equal')
        self.assertEqual(c[('RAD', 0x10)], 'different')

    def test_cli_counts_only(self):
        with tempfile.TemporaryDirectory() as d:
            mac, hw = os.path.join(d, 'mac.ops'), os.path.join(d, 'hw.ops')
            with open(mac, 'w') as f:
                f.write('\n'.join(self.mac) + '\n')
            with open(hw, 'w') as f:
                f.write('\n'.join(port(['PHY.RD addr=0x0400 val=0x0011'])) + '\n')
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                equiv.main([mac, hw, '1:3', '4:6', '--hw', hw])
        text = buf.getvalue()
        self.assertIn('chip reads invariant 2: equal 1, different 0, missing 1', text)
        self.assertNotIn('0x0400', text)

    def test_hw_epoch_with_most_reads(self):
        # a core reset after the init (interface down) leaves an empty last epoch
        hw = port(['PHY.RD addr=0x0400 val=0x0011', 'RAD.RD addr=0x0010 val=0x0033',
                   'WRAP.WR off=0x0800 val=0x00000001'])
        r = equiv.read_compare(self.mac, hw, [(1, 3), (4, 6)])
        self.assertEqual(r['classes'], {'equal': 2, 'different': 0, 'missing': 0})

    def test_port_writes_from_fullest_epoch(self):
        with tempfile.TemporaryDirectory() as d:
            mac = os.path.join(d, 'mac.ops')
            with open(mac, 'w') as f:
                f.write('\n'.join(vendor(['PHY.WR addr=0x0400 val=0x0001',
                                          'PHY.WR addr=0x0400 val=0x0001'])) + '\n')
            hw = port(['PHY.WR addr=0x0400 val=0x0001', 'WRAP.WR off=0x0800 val=0x00000001'])
            r = equiv.analyse(mac, hw, [(1, 1), (2, 2)])
        self.assertEqual(r['rows'][0]['port_class'], 'equal')

    def test_missing(self):
        r = equiv.read_compare(self.mac, port(['PHY.RD addr=0x0400 val=0x0011']), [(1, 3), (4, 6)])
        self.assertEqual(r['classes']['missing'], 1)


class ThreeWay(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        d = self.dir.name

        def w(name, lines):
            p = os.path.join(d, name)
            with open(p, 'w') as f:
                f.write('\n'.join(lines) + '\n')
            return p
        # two macOS phases (ops 1-4 and 5-8): 0x400..0x403 invariant
        mac = vendor(['PHY.WR addr=0x0400 val=0x0001', 'PHY.WR addr=0x0401 val=0x0002',
                      'PHY.WR addr=0x0402 val=0x0003', 'PHY.WR addr=0x0403 val=0x0004',
                      'PHY.WR addr=0x0400 val=0x0001', 'PHY.WR addr=0x0401 val=0x0002',
                      'PHY.WR addr=0x0402 val=0x0003', 'PHY.WR addr=0x0403 val=0x0004'])
        self.mac = w('mac.ops', mac)
        self.port = w('port.trace', port(['PHY.WR addr=0x0400 val=0x0001',
                                          'PHY.MOD addr=0x0401 val=0x0002 mask=0x000f',
                                          'PHY.WR addr=0x0402 val=0x0009']))
        self.wl1 = w('wl1.ops', vendor(['PHY.WR addr=0x0400 val=0x0001', 'PHY.WR addr=0x0401 val=0x0005',
                                        'PHY.WR addr=0x0402 val=0x0003']))
        self.wl2 = w('wl2.ops', vendor(['PHY.WR addr=0x0400 val=0x0001', 'PHY.WR addr=0x0401 val=0x0005',
                                        'PHY.WR addr=0x0402 val=0x0007']))
        self.out = os.path.join(d, 'out')

    def tearDown(self):
        self.dir.cleanup()

    def run_main(self, extra):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            equiv.main([self.mac, self.port, '1:4', '5:8', '--out', self.out] + extra)
        return buf.getvalue()

    def test_register_counts(self):
        text = self.run_main([])
        self.assertIn('registers invariant 4: equal 1, equal-written-bits 1, different 1, missing 1', text)

    def test_wl_classes(self):
        r = equiv.analyse(self.mac, self.port, [(1, 4), (5, 8)], [self.wl1, self.wl2])
        w = {row['reg']: row['wl'] for row in r['rows']}
        self.assertEqual(w[('PHY', 0x400)], 'M==W')
        self.assertEqual(w[('PHY', 0x401)], 'M!=W')
        self.assertEqual(w[('PHY', 0x402)], 'W-varies')
        self.assertEqual(w[('PHY', 0x403)], 'W-none')
        text = self.run_main(['--wl', self.wl1, '--wl', self.wl2])
        self.assertIn('M==W', text)

    def test_stdout_counts_only_and_tsv(self):
        text = self.run_main([])
        self.assertNotIn('0x0400', text)
        with open(os.path.join(self.out, 'triage.tsv')) as f:
            rows = f.read().splitlines()
        self.assertEqual(rows[0].split('\t')[0], 'register')
        self.assertEqual(len(rows), 1 + 4)


if __name__ == '__main__':
    unittest.main()
