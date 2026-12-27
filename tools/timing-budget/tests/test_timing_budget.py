"""Tests for the timing budget, run on the repository's artifacts.

They need a pipeline run first (the packer and extractor outputs under build/), and are skipped
without one.
"""

from __future__ import annotations

import io
import re
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import timing_budget as T  # noqa: E402

HAVE_BUILD = (Path(T.BUILD) / "control-store-packer" / "control-store-packing.json").exists()


@unittest.skipUnless(HAVE_BUILD, "needs a pipeline run (build/ outputs)")
class Budget(unittest.TestCase):
    def run_budget(self, *flags):
        with redirect_stdout(io.StringIO()) as out:
            status = T.main(list(flags))
        T.configure()                                   # restore the design's assumptions
        return status, out.getvalue()

    def test_every_path_meets_its_limit(self):
        status, out = self.run_budget()
        self.assertEqual(status, 0)
        self.assertRegex(out, r"\d+ checks, \d+ distinct paths, 0 failing")

    def test_a_removed_correction_fails(self):
        status, out = self.run_budget("--weak-pullup")
        self.assertEqual(status, 1)
        self.assertNotRegex(out, r", 0 failing")

    def test_one_worse_assumption_still_fits(self):
        self.assertEqual(self.run_budget("--crossing", "10")[0], 0)

    def test_a_10_ns_crossing_fits_only_statistically(self):
        status, out = self.run_budget("--crossing", "10")
        self.assertEqual(status, 0)
        over = re.search(r"0 failing \((\d+) over the stacked maximum, (\d+) of them passing statistically\)", out)
        self.assertIsNotNone(over)
        self.assertGreater(int(over.group(1)), 0)
        self.assertEqual(over.group(1), over.group(2))
        self.assertNotRegex(out, r"\| fails \|")

    def test_global_fraction_1_is_the_stacked_maximum(self):
        T.configure(global_fraction=1.0)
        try:
            rows, _ = T.budget(T.PULL_STRONG, True)
            rows += T.edge_checks()
            for r in rows:                              # the statistical figure is read at G = 1
                self.assertAlmostEqual(r.stat_margin, r.margin, places=6, msg=r.path)
        finally:
            T.configure()

    def test_statistical_figure_never_exceeds_the_stacked_maximum(self):
        rows, _ = T.budget(T.PULL_STRONG, True)
        rows += T.edge_checks()
        for r in rows:
            self.assertGreaterEqual(r.stat_margin, r.margin - 1e-9, r.path)
            if not r.statistical:
                self.assertEqual(r.stat_margin, r.margin, r.path)

    def test_one_part_alone_is_at_its_maximum(self):
        self.assertAlmostEqual(T.stat(T.COUNT), T.wc(T.COUNT))
        self.assertAlmostEqual(T.stat(3 * T.GATE), 3 * T.wc(T.GATE))    # one package type: correlated
        two = T.COUNT + T.EQ
        self.assertLess(T.stat(two), T.wc(two))

    def test_all_three_worse_assumptions_fail(self):
        status, _ = self.run_budget("--oc-load", "300", "--crossing", "10", "--driver-slack", "2")
        self.assertEqual(status, 1)

    def test_options_do_not_leak_into_the_next_run(self):
        self.run_budget("--driver-slack", "2")
        self.assertEqual(self.run_budget()[0], 0)
        self.assertEqual(T.BUF, T.BASE["BUF"])


if __name__ == "__main__":
    unittest.main()
