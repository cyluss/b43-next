"""The pair runs (#267): each legal pair is there, and a held-out run never is a pair run."""
import importlib.util
import pathlib
import unittest

HERE = pathlib.Path(__file__).resolve().parents[2] / "scripts/bcm43602"
spec = importlib.util.spec_from_file_location("new_dut_pair_runs", HERE / "new_dut_pair_runs.py")
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)
TEXT = (HERE / "pairs.pict").read_text()


def missing(runs):
    settings, rules, _, _ = tool.model_read(TEXT)
    # Written here again, so that a fault of the tool does not hide itself.
    want = set()
    for run in tool.legal_runs(settings, rules):
        want |= {(i, run[i], j, run[j]) for i in range(len(run)) for j in range(i)}
    return want - {(i, run[i], j, run[j]) for run in runs for i in range(len(run)) for j in range(i)}


class PairRuns(unittest.TestCase):
    def setUp(self):
        self.rows = tool.table(TEXT, 267)
        self.pairs = [r[1:] for r in self.rows if r[0] == "pair"]

    def test_each_legal_pair_occurs(self):
        for seed in range(20):
            runs = [r[1:] for r in tool.table(TEXT, seed) if r[0] == "pair"]
            self.assertEqual(missing(runs), set(), seed)

    def test_a_removed_run_is_seen(self):
        self.assertTrue(any(missing(self.pairs[:i] + self.pairs[i + 1:]) for i in range(len(self.pairs))))

    def test_no_illegal_run(self):
        for band, channel, width, _, _ in self.pairs:
            self.assertEqual(band == "2g", channel == "6")
            self.assertFalse(band == "2g" and width != "20")

    def test_default_is_first_middle_and_last(self):
        kinds = [r[0] for r in self.rows[1:] if r[0] != "holdout"]
        self.assertEqual((kinds[0], kinds[-1], kinds.count("default")), ("default", "default", 3))

    def test_held_out_80_mhz_channel_is_no_pair_run(self):
        self.assertNotIn(("149", "80"), {r[1:3] for r in self.pairs})
        self.assertIn(("holdout", "5g", "157", "80", "9", "off"), self.rows)

    def test_grid_line_sets_the_station_and_the_access_point(self):
        arms = tool.grid_line(self.rows, ["x=1"]).split("/")
        self.assertEqual(len(arms), len(self.pairs) + 3)
        self.assertEqual(arms[0], "d1=ap:36-80,ps:off,bcm43602_tx_2ss_mcs_max=9,x=1")
        self.assertFalse([arm for arm in arms if "ap:44-" in arm or "ap:157-" in arm])

    def test_channel_44_is_only_held_out(self):
        self.assertEqual({r[0] for r in self.rows if "44" in r}, {"holdout"})
        with self.assertRaises(ValueError):
            tool.table(TEXT.replace("6, 36, 149", "6, 36, 44, 149"), 267)


if __name__ == "__main__":
    unittest.main()
