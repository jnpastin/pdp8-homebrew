"""Tests for the timing budget, run on the repository's v2 artifacts.

They need a v2 pipeline run first (the packer and extractor outputs under build/), and are skipped
without one.
"""

from __future__ import annotations

import io
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import timing_budget as T  # noqa: E402

HAVE_BUILD = (Path(T.BUILD) / "control-store-packer" / "control-store-packing.json").exists()


@unittest.skipUnless(HAVE_BUILD, "needs a v2 pipeline run (build/ outputs)")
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

    def test_all_three_worse_assumptions_fail(self):
        status, _ = self.run_budget("--oc-load", "300", "--crossing", "10", "--driver-slack", "2")
        self.assertEqual(status, 1)

    def test_options_do_not_leak_into_the_next_run(self):
        self.run_budget("--driver-slack", "2")
        self.assertEqual(self.run_budget()[0], 0)
        self.assertEqual(T.BUF, T.BASE["BUF"])


if __name__ == "__main__":
    unittest.main()
